# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The main loop: rotate through boards, honour schedules, drive the display."""
from __future__ import annotations

import itertools
import logging
import os
import threading
import time
from datetime import timedelta
from typing import List, Optional

from . import config as cfgmod
from . import design, premium
from .boards import BOARD_TYPES, Board
from .alerts import Alerts
from .celebrate import Celebrations
from .cron import Schedule
from .display import Display
from .espn import ESPN
from .faults import fault
from .logos import LogoStore
from .matchdetail import MatchDetail
from .matchday import MatchDay
from .net import Http

log = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AHEAD = 0.1        # frames this short (scrolling, rolls) have the next one drawn during their wait
SNOW_TICK = 0.08   # December: a new frame of the snow loop under a held quiet board this often


def premium_tv(ctx) -> bool:
    """TV Sync is the pack's: a delay only counts when it's installed."""
    from . import premium
    return premium.installed() and getattr(ctx, "tvsync", None) is not None


class Context:
    """Shared services handed to every board."""

    def __init__(self, cfg: dict, width: int, height: int):
        self.width, self.height = width, height
        self.data_dir = os.path.abspath(os.path.expanduser(cfg.get("dataDir") or os.path.join(ROOT, "data")))
        os.makedirs(self.data_dir, exist_ok=True)
        self.clock = cfgmod.Clock(cfg.get("timezone", ""))
        self.http = Http()
        self.http.set_disk(os.path.join(self.data_dir, "http_cache"))
        if cfg.get("slimAnswers", True) is not False:
            from . import slim
            self.http.slim = slim.answer                       # ESPN's answers without what's never read
        self.espn = ESPN(self.http, self.clock)
        from .espn import region_for
        self.espn.region = region_for(cfg.get("timezone", ""), cfg["espnRegion"] if "espnRegion" in cfg else None)
        from . import absent, premium
        TVSync = premium.attr("tvsync", "TVSync") or absent.TVSync      # (the pack's, or a stand-in: absent.py)
        self.tvsync = TVSync(self.data_dir)                    # TV Sync: your games as your TV has them
        self.espn.tvsync = self.tvsync if premium.installed() else None
        from .results import ResultBook
        self.results = ResultBook(self, self.data_dir)        # results and tables you can trust (audit P0.7)
        self.espn.results = self.results

        def make(module, cls, *args):                          # a premium service, or None without the pack
            c = premium.attr(module, cls)
            return c(*args) if c is not None else None
        self.livetables = make("livetable", "LiveTables", self, self.data_dir)     # As It Stands (2.3)
        self.occasions = make("occasion", "Occasions", self)   # big days (strategy step 2.6)
        self.director = make("director", "Director", self) or absent.Director()   # airtime follows stakes (3.1)
        self.programme = make("programme", "Programme", self)  # TODAY / TONIGHT / THIS WEEKEND (audit P2.2)
        self.whileout = make("whileout", "WhileOut", self, self.data_dir)   # While You Were Out (P2.3)
        self.profiles = make("profiles", "Profiles", self, self.data_dir) or absent.Profiles()   # (3.2)
        self.recording = make("recording", "Recording", self.data_dir) or absent.Recording()     # (3.2)
        self.espn.recording = self.recording if premium.installed() else None
        self.pulse = make("pulse", "PulseLog", self.data_dir)  # the Pulse (strategy step 2.4)
        self.almanac = make("almanac", "Almanac", self, self.data_dir)      # a board with a memory (3.4)
        self.party = make("party", "Party", self, self.data_dir)            # the watch-party predictor (#34)
        self.predictions = make("predictions", "Predictions", self, self.almanac) if self.almanac else None
        self.season = make("season", "SeasonNotes", self, self.almanac) if self.almanac else None
        self.reels = make("reel", "Reels", self)               # the season reel (decided 11 Nov 2026)
        self.mascot = make("mascot", "Mascot", self)           # the board's mascot (W88)
        self.scrapbook = make("scrapbook", "Scrapbook", self, os.path.join(self.data_dir, "scrapbook"))    # W90
        self.breaking = make("breaking", "Breaking", self, os.path.join(self.data_dir, "breaking.json"))   # W160
        self.yearly = make("wrapped", "Wrapped", self)         # your year in sport (W91)
        self.slept = make("slept", "Slept", self, self.data_dir)            # while you slept (W80)
        self.prodarts = make("prodarts", "ProDarts", self, self.data_dir)   # last night's darts (W29)
        self.deadline = make("deadline", "DeadlineDay", self, self.data_dir)    # deadline day (W39)
        self.seen = make("seen", "Seen", self, self.data_dir)               # how you saw each game (W25, W26)
        self.yours = make("yourseason", "YourSeason", self)                 # when those and the season chart play (W22)
        self.sweeps = make("sweepstake", "Sweeps", self, self.data_dir)     # who drew who (W40)
        self.guests = make("guests", "Guests", self, self.data_dir)         # a visitor's club, till midnight (W164)
        self.cups = make("tournament", "Cups", self, self.data_dir)         # a World Cup or a Euros: your team going through (W110, W38)
        from .cricket import Cricket
        self.cricket = Cricket(self, self.data_dir)            # your county, England, or both (W27)
        from .flight import FlightRecorder
        self.flight = FlightRecorder(self.data_dir)            # what was shown, and why (audit P0.1)
        self.flight.ctx = self
        import atexit
        atexit.register(self.flight.close)                     # the last minute's log on the way out
        atexit.register(self.results.save)
        atexit.register(self.tvsync.save_history)              # TV Sync v2: the delay survives a restart
        from .recorder import Recorder
        self.recorder = Recorder(self.data_dir)                # real ESPN feeds for replay tests (audit P0.2)
        self.recorder.ctx = self
        self.http.tap = self.recorder.tap
        atexit.register(self.recorder.stop_session)
        from .events import EventEngine, celebrations, pulse_readings
        self.events = EventEngine(self)                        # the live event engine (strategy step 2.1)
        self.events.subscribe(celebrations(self), ("reading", "score", "final", "ruled_out", "correction"))
        self.events.subscribe(pulse_readings(self), ("reading",))
        from . import cards as _fl
        self.events.subscribe(_fl.on_event(self), ("kickoff", "reading"))     # the table before each of your games
        self.logos = LogoStore(self.http, os.path.join(self.data_dir, "logo_cache"),
                               os.path.join(ROOT, "logos", "override"),
                               prefer_dark=bool(cfg.get("preferDarkLogos", True)),
                               style=str(cfg.get("crestStyle") or "smooth").lower())
        self.celebrations = Celebrations(self)
        self.matchday = (premium.attr("matchshow", "MatchShow") or MatchDay)(self)   # the show: premium
        self.alerts = Alerts(self)
        from .colours import KitRegistry
        self.kits = KitRegistry(self.data_dir)
        self.boards = []
        self._spoiler_file = os.path.join(self.data_dir, "spoiler.json")
        self.spoiler_until = 0.0              # spoiler mode: hide your teams' scores until then
        try:
            import json
            with open(self._spoiler_file, encoding="utf-8") as f:
                self.spoiler_until = float(json.load(f).get("until", 0))
        except (OSError, ValueError, TypeError, AttributeError, RecursionError):
            pass

    def spoiler(self) -> bool:
        """Spoiler mode is on (survives a restart or an update)."""
        return time.time() < self.spoiler_until

    def set_spoiler(self, seconds: float):
        from . import statefile
        self.spoiler_until = time.time() + seconds if seconds > 0 else 0.0
        try:
            statefile.save(self._spoiler_file, {"until": self.spoiler_until})
        except OSError:
            pass
        if seconds > 0:
            self.celebrations.clear()


COMING_MOST = 6    # boards got ready ahead of their turns, at most
LAST_GOOD = "config.last-good.yaml"       # in the data folder: the settings as they last loaded
_GOOD_OF = "# last good copy of %s\n"


def _keep_last_good(config_path: str, data_dir: str):
    """Keep a copy of settings that have just loaded (start-up, and each change that loads)."""
    try:
        dst = os.path.join(data_dir, LAST_GOOD)
        tmp = dst + ".tmp"
        with open(config_path, encoding="utf-8") as f:
            text = f.read()
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(_GOOD_OF % os.path.abspath(config_path) + text)     # (whose settings these are: first line)
        os.replace(tmp, dst)
    except (OSError, ValueError) as e:
        log.debug("last good settings: %s", e)


def _load_or_last_good(config_path: str):
    """The settings - or, when config.yaml can't be read at start-up (a slip while editing it by hand,
    a file damaged by a power cut), the last ones that loaded, with the problem said on Health.

    Before (code review, 16 Nov 2026) a config.yaml that couldn't be read meant the board couldn't
    start at all, and as the control page is part of the board there was no page to put it right
    from. Returns (settings, problem)."""
    try:
        cfg = cfgmod.load(config_path)
        if not cfg.get("boards"):
            with open(config_path, encoding="utf-8", errors="replace") as f:
                if not f.read().strip("\x00 \t\r\n"):
                    raise ValueError("config.yaml is empty")      # (what a power cut mid-save leaves)
        return cfg, ""
    except Exception as e:
        first = e
    for folder in (os.path.join(os.path.dirname(os.path.abspath(config_path)), "data"), os.path.join(ROOT, "data")):
        good = os.path.join(folder, LAST_GOOD)
        if os.path.exists(good):
            try:
                with open(good, encoding="utf-8") as f:
                    if f.readline() != _GOOD_OF % os.path.abspath(config_path):
                        continue                    # another config.yaml's copy (a test's, a second board's)
                cfg = cfgmod.load(good)
            except Exception:
                continue
            log.error("config.yaml has a problem (%s) - started with the last good settings", first)
            return cfg, str(first)
    raise first


def build_boards(cfg: dict, ctx: Context, strict: bool = True) -> List[Board]:
    """`strict` False (start-up only): a board that can't be made is left out and said
    (ctx.board_errors), so one bad entry doesn't stop the board starting."""
    defaults = cfg.get("sportsDefaults") or {}
    ctx.board_errors = []
    from . import yourteams
    ctx.yourteams = yourteams.from_config(cfg)          # Your teams (P1.3): one list, roles and switches
    ctx.golf_players = [str(p) for p in (cfg.get("golfPlayers") or [])]
    ctx.six_team = str(cfg.get("sixNationsTeam", "England") or "")
    ctx.rwc_team = str(cfg.get("worldCupTeam") or ctx.six_team or "")
    boards: List[Board] = []
    for i, item in enumerate(cfg.get("boards") or []):
        try:
            if not isinstance(item, dict):
                raise ValueError("boards entry %d should be a mapping" % (i + 1))
            kind = str(item.get("type", "")).lower()
            if kind not in BOARD_TYPES:
                raise ValueError("boards entry %d: unknown type %r (choose from %s)"
                                 % (i + 1, kind, ", ".join(BOARD_TYPES)))
            merged = cfgmod.deep_merge(defaults, item) if kind == "league" else item
            boards.append(BOARD_TYPES[kind](merged, ctx))
        except Exception as e:
            if strict:
                raise
            ctx.board_errors.append("boards entry %d left out: %s" % (i + 1, e))
            log.error("config.yaml: boards entry %d left out: %s", i + 1, e)
    # the clock's "next up" ticker reads the fixtures the countdown boards find,
    # and its rain warning reads the weather board
    ctx.countdowns = [b for b in boards if b.kind == "countdown" and b.enabled]
    ctx.weather = next((b for b in boards if b.kind == "weather" and b.enabled), None)
    ctx.smart = bool(cfg.get("smartRotation", True))
    ctx.boards = boards
    return boards


class _Under:
    """The snow with the mascot standing in it (W49, W88): what the display loop lays with a held frame."""

    def __init__(self, snow, pet, problem):
        self.snow, self.pet, self.problem = snow, pet, problem

    def under(self, img, i: int):
        out = img
        try:
            out = self.pet.under(img, i // 2)               # (its own pace: half the snow's)
        except Exception:
            self.problem("the mascot")
        return self.snow.under(out, i) if self.snow is not None else out


class _Turn:
    """One page of a board that has only so long (App._own_turn): it's left out once the time's up, and a long
    scroll ends where the page holds still."""

    def __init__(self, scene, clock: dict):
        self.scene, self.clock = scene, clock

    def frames(self, w, h):
        clock = self.clock
        if clock["left"] <= 0:
            return
        clock["played"] += 1
        for img, delay in self.scene.frames(w, h):
            yield img, delay
            clock["left"] -= delay
            if clock["left"] <= 0 and (delay >= 1.0 or clock["left"] < -App.OWN_TURN / 2):
                return


class App:
    _clean = False            # the showcase is up: no banners, looks, dressing or cut-ins over it (showcase.py)
    CLEAN = ("showcase", "showme", "tour")        # what's played that way
    showing_me = ""           # the setting whose Show me is up (showme.py), or "tour"
    _tour_due = False

    # What's on the panel: (board | live | matchday | ember, Board). Every change counts up now_seq and notes
    # the time, so the control page can tell that Next or Show now took effect, and how far into a board it is.
    @property
    def _now(self):
        return self.__dict__.get("_now_v", ("board", None))

    @_now.setter
    def _now(self, value):
        old = self.__dict__.get("_now_v")
        if old is None or old[0] != value[0] or old[1] is not value[1]:
            self.__dict__["now_seq"] = self.__dict__.get("now_seq", 0) + 1
            self.__dict__["now_since"] = time.time()
        self.__dict__["_now_v"] = value

    def __init__(self, config_path: str, preview: bool = False):
        self.config_path = config_path
        self.cfg, self.config_error = _load_or_last_good(config_path)
        self._mtime = os.path.getmtime(config_path)
        hw = self.cfg.get("display") or {}
        from .panels import wrap
        self.display = wrap(Display(hw, preview_only=preview), self.cfg)    # bigger panels: companions
        if not preview:                          # the panel is set up: no more root needed (privs.py)
            from . import privs
            privs.drop(self.cfg)
        self.ctx = Context(self.cfg, self.display.width, self.display.height)
        self.ctx.full_size = (getattr(self.display, "full_width", self.display.width),      # the whole panel
                              getattr(self.display, "full_height", self.display.height))
        try:                                     # What's new: settle "new install or update?" at start-up
            from . import whatsnew
            whatsnew.state(self.ctx.data_dir)
        except Exception:
            pass
        from . import premium, showlevel
        self._tour_due = showlevel.first_unlock(self.ctx.data_dir, premium.installed())    # Premium's just arrived
        if self.ctx.guests is not None:
            self.ctx.guests.app = self
            self.cfg = self.ctx.guests.overlay(self.cfg)         # whoever was here when it restarted still is
        self.boards = build_boards(self.cfg, self.ctx, strict=False)
        if self.ctx.board_errors and not self.config_error:
            self.config_error = "; ".join(self.ctx.board_errors)
        if not self.config_error and self.boards:
            _keep_last_good(config_path, self.ctx.data_dir)
        self._apply_global()
        self.wake = threading.Event()
        self.skip = False
        self.screen_override: Optional[bool] = None
        self._override_base: Optional[bool] = None
        self.current: str = ""
        self.stopping = False
        self._celebrating = False
        self._celebrations = 0                                  # how many have played: scenes made before one are stale
        self._watcher = None
        self._break_all = False
        self._message = None          # (text, seconds) sent from the control page
        self.heartbeat = time.monotonic()
        from .health import Pacing
        self.pacing = Pacing()
        self.sweep_pacing = Pacing()          # the board-to-board sweeps (audit P0.6)
        self.sweep_meters = []                # extra meters while a transition test runs
        self._auto_bright = None
        self.ctx.rotation = 0
        self._show_req: Optional[int] = None    # "Show now" from the control page
        self._resume_from: Optional[int] = None
        self._passed: set = set()             # boards that didn't show the last time round (nothing to show, left out)
        self._slept = False                   # the screen has been off: the first boards' data is hours old
        self.hold: Optional[dict] = None         # "Hold this board"
        self._now = ("board", None)              # what's on: (board | live | matchday, Board)
        from .gallery import Gallery
        self.gallery = Gallery()                 # each board as last shown, for the control page

    def _apply_global(self):
        from . import style
        style.set_font_set(self.cfg.get("fontSet"))
        style.set_team_colours(self.cfg.get("teamColours"))
        style.set_team_shirts(self.cfg.get("teamShirts"))
        self.ctx.logos.set_style(self.cfg.get("crestStyle") or "smooth")
        self.ctx.logos.set_small(self.cfg.get("smallCrests"))
        from .colours import settings_from
        cal = settings_from(self.cfg.get("display") or {})
        self.display.set_calibration(cal["gamma"], cal["red"], cal["green"], cal["blue"])
        self.screen_schedule = Schedule(self.cfg.get("screenOnTimes"), self.cfg.get("screenOffTimes"))
        self._auto_bright = None
        from . import datefmt, design
        datefmt.configure(self.cfg)              # day-month or month-day (Setup › Where you are)
        design.set_pitch((self.cfg.get("display") or {}).get("pitchMm", 4))
        design.set_colour_blind(bool((self.cfg.get("display") or {}).get("colourBlind", False)))     # W161
        from . import motion
        motion.configure(self.cfg.get("display"))                                                     # W148
        design.set_style((self.cfg.get("display") or {}).get("boardStyle", "floodlight"))
        from . import looks
        if looks.configure(self.cfg) != "none":
            design.set_style("floodlight")        # the retro looks are drawn on the Floodlight layouts
        from .config import duration as _dur
        self.ctx.stale_after = _dur(self.cfg.get("staleAfter"), 300.0)
        from .freshness import limits
        self.ctx.espn.live_limit = limits(self.ctx)[1]     # stale live readings keep their minute (P0.4)
        self.ctx.rotation_cfg = dict(self.cfg.get("rotation") or {})
        self.ctx.tall_ok = (self.cfg.get("display") or {}).get("tallLayouts", True) is not False    # tall.py
        if self.ctx.party is not None:
            self.ctx.party.configure(self.cfg.get("party"), (self.cfg.get("webUI") or {}).get("port", 80))
        self.ctx.celebrations.configure(self.cfg.get("celebrations") or {})
        self.ctx.flight.configure(self.cfg.get("flight"))
        self.ctx.recorder.configure(self.cfg.get("recorder"))
        if not getattr(self, "_recorder_subscribed", False):
            self.ctx.events.subscribe(self.ctx.recorder.note_event, ("kickoff", "score", "ruled_out", "correction",
                                                                     "card", "halftime", "period",
                                                                     "final"))
            self._recorder_subscribed = True
        favs = list((self.cfg.get("sportsDefaults") or {}).get("favoriteTeams") or [])
        yt = self.ctx.yourteams
        # Your teams (P1.3). With the list, your national teams are your teams like your clubs;
        # without it (an old config) they keep the old behaviour: TV Sync only.
        guests = self.ctx.guests.keys() if self.ctx.guests is not None else []
        mine = list(dict.fromkeys([t for t in favs if t not in guests] + [b.team for b in self.boards if b.kind == "countdown"
                                                                          and getattr(b, "team", "")]))
        if not yt.from_list:
            mine = [t for t in mine if t not in yt.nationals()]
        self._mine = self.ctx.mine = mine                      # (yours: a guest's club isn't kept in anything)
        self.ctx.tvsync.set_favourites([t for t in mine if yt.on(t, "tvSync")] + guests)
        self.ctx.tvsync.set_watching([] if yt.from_list else
                                     [getattr(self.ctx, "six_team", ""), getattr(self.ctx, "rwc_team", "")])
        self.ctx.tvsync.party = self.ctx.party
        self.ctx.tvsync.note = self.ctx.recorder.note          # a tap's result goes in the match recording
        self.ctx.events.watching = self.ctx.tvsync.watching
        self.ctx.events.tv_pace = self.ctx.tvsync.pace
        if self.ctx.pulse is not None:
            self.ctx.pulse.favs = list(mine)
        self.ctx.match_detail = MatchDetail(self.cfg.get("matchDetail"), favs)
        self.ctx.matchday.configure(self.cfg.get("matchDay"))
        self._extras_config()
        cel = self.ctx.celebrations                          # the home run in the ballpark (MLB diamond, W34)
        cel.artist.diamond = bool(self.ctx.matchday.diamond and getattr(cel, "full", None) is not None)
        self.ctx.alerts.configure(self.cfg.get("alerts"),
                                  [b.key for b in self.boards if b.kind == "league" and b.enabled],
                                  [t for t in favs if yt.on(t, "celebrate")])      # celebrated: no banner
        self._watch_list()
        rivals = []
        if self.ctx.occasions is not None:
            self.ctx.occasions.configure(self.cfg.get("occasions"), list(mine))
            self.ctx.occasions.show = self.show_scene
            rivals = list(self.ctx.occasions.rivals)
        self.ctx.director.configure(self.cfg.get("director"), list(mine) + guests, rivals)
        self.ctx.alerts.rivals = list(rivals)                  # rival watch (premium: rivals come with Occasions)
        self.ctx.events.rivals = list(rivals)
        self.ctx.profiles.configure(self.cfg.get("profiles"))
        self._base = {"alerts": self.ctx.alerts.enabled, "director": self.ctx.director.enabled,
                      "celebrations": self.ctx.celebrations.enabled}
        self._apply_profile()
        if not getattr(self, "_director_subscribed", False):
            self.ctx.events.subscribe(self.ctx.director.on_event, ("score",))
            self._director_subscribed = True
        if not getattr(self, "_occasions_subscribed", False) and self.ctx.occasions is not None:
            self.ctx.events.subscribe(self.ctx.occasions.on_event, ("final",))
            self._occasions_subscribed = True
        teams = list(mine)
        for b in self.boards:
            t = getattr(b, "team", "") if b.kind == "countdown" else ""
            if t and t not in teams:
                teams.append(t)
        if self.ctx.almanac is not None:
            self.ctx.almanac.configure(self.cfg.get("almanac"), teams)
        if self.ctx.predictions is not None:
            self.ctx.predictions.configure(self.cfg.get("predictions"), teams)
        if not getattr(self, "_predictions_subscribed", False) and self.ctx.predictions is not None:
            self.ctx.events.subscribe(self.ctx.predictions.on_event, ("final",))
            self._predictions_subscribed = True
        if self.ctx.programme is not None:
            self.ctx.programme.configure(self.cfg.get("programme"))
        if self.ctx.whileout is not None:
            self.ctx.whileout.configure(self.cfg.get("whileOut"))
        if getattr(self, "glance", None) is None:
            from .glance import Glance
            self.glance = Glance(self)                   # how your game is going, from across the room (P3)
        self.glance.configure(self.cfg.get("glance"))
        if getattr(self.ctx, "kickoffs", None) is None:
            from .kickoffs import Kickoffs
            self.ctx.kickoffs = Kickoffs(self.ctx, os.path.join(self.ctx.data_dir, "kickoffs.json"))   # W16
        self.ctx.kickoffs.configure(self.cfg.get("alerts"))
        if getattr(self.ctx, "bins", None) is None:
            from .bins import Bins
            self.ctx.bins = Bins(self.ctx, os.path.join(self.ctx.data_dir, "bins.json"))   # bin night (W59)
        self.ctx.bins.configure(self.cfg.get("bins"))
        if getattr(self.ctx, "oncall", None) is None:
            from .oncall import OnCall
            self.ctx.oncall = OnCall(self.ctx, os.path.join(self.ctx.data_dir, "oncall.json"),
                                     lambda: [b for b in self.boards if getattr(b, "kind", "") == "calendar"])   # W61
            self.ctx.events.subscribe(self.ctx.oncall.on_event, ("score", "final", "reading"))
        self.ctx.oncall.configure(self.cfg.get("onCall"))
        if getattr(self.ctx, "wifi", None) is None:
            from .wifi import Wifi
            self.ctx.wifi = Wifi(os.path.join(self.ctx.data_dir, "wifi.json"), lambda: self.wake.set())     # Wi-Fi anywhere (W165)
        if getattr(self.ctx, "wxwarn", None) is None:
            from .wxwarn import Warnings
            self.ctx.wxwarn = Warnings(self.ctx, os.path.join(self.ctx.data_dir, "warnings.json"))   # W57
        self.ctx.wxwarn.configure(self.cfg.get("weatherWarnings"), self.cfg)
        if getattr(self.ctx, "radar", None) is None:
            mod = premium.module("radar")
            self.ctx.radar = mod.Radar(self.ctx) if mod is not None else None                 # the rain radar (W119)
        if self.ctx.radar is not None:
            self.ctx.radar.configure(self.cfg.get("rainRadar"), self.cfg)
        if getattr(self.ctx, "prodarts", None) is not None:
            self.ctx.prodarts.configure(self.cfg.get("proDarts"))                    # last night's darts (W29)
        if getattr(self, "quiet", None) is None:
            from .quiet import QuietScenes
            self.quiet = QuietScenes(self, os.path.join(self.ctx.data_dir, "quiet.json"))    # quiet scenes (W50)
            self.ctx.events.subscribe(self.quiet.on_event, ("kickoff", "score"))
        self.quiet.configure(self.cfg.get("quietScenes"), self.cfg)
        if getattr(self.ctx, "onthisday", None) is None:
            from .onthisday import OnThisDay
            self.ctx.onthisday = OnThisDay(self.ctx, os.path.join(self.ctx.data_dir, "onthisday.json"))   # W65
        self.ctx.onthisday.configure(self.cfg.get("onThisDay"), self.cfg)
        if getattr(self.ctx, "typed", None) is None:
            from .typedresults import TypedResults
            self.ctx.typed = TypedResults(self)                          # the results, typed out (W15)
        self.ctx.typed.configure(self.cfg.get("matchDay"))
        if getattr(self.ctx, "bigevents", None) is None:
            from .bigevents import BigEvents
            self.ctx.bigevents = BigEvents(self.ctx)                     # big events ahead (W151)
        self.ctx.bigevents.configure(self.cfg.get("bigEvents"), self.cfg)
        if getattr(self.ctx, "quiz", None) is None:
            from .quiz import Quiz
            self.ctx.quiz = Quiz(os.path.join(self.ctx.data_dir, "quiz.json"))                   # W44
        if getattr(self.ctx, "room", None) is None:
            from .room import Room
            self.ctx.room = Room(self, self.ctx.data_dir)        # the games room: darts, pool, the arcade (round 3)
        if getattr(self.ctx, "touchline", None) is None:
            from .touchline import Touchline
            self.ctx.touchline = Touchline()             # the sub board, added time, the crowd (W01/W02/W04)
        self.ctx.touchline.configure(self.cfg.get("matchDay"))
        if getattr(self, "corner", None) is None:
            from .corner import Corner
            self.corner = Corner(self)                       # your score on whatever else is on (W144)
        self.corner.configure(self.cfg.get("matchDay"))
        if getattr(self, "seasonal", None) is None:
            from .seasonal import Seasonal
            self.seasonal = Seasonal(self.ctx.clock)     # snow in December, New Year's Eve (W49)
        self.seasonal.configure(self.cfg.get("seasonal"))
        WalkOut = premium.attr("walkout", "WalkOut")
        if getattr(self, "walkout", None) is None and WalkOut is not None:
            self.walkout = WalkOut(self)                 # 8 seconds as your stream kicks off (P3)
            self.ctx.events.subscribe(self.walkout.on_event, ("kickoff",))
        if getattr(self, "walkout", None) is not None:
            self.walkout.configure(self.cfg.get("matchDay"))
        if not getattr(self, "_whileout_subscribed", False) and self.ctx.whileout is not None:
            self.ctx.events.subscribe(self.ctx.whileout.on_event, ("final",))
            self._whileout_subscribed = True
        self._auto_on = (self.cfg.get("matchDay") or {}).get("autoMode", True) is not False
        if not getattr(self, "_almanac_subscribed", False) and self.ctx.almanac is not None:
            self.ctx.events.subscribe(self.ctx.almanac.on_event, ("result", "final", "kickoff", "score", "card",
                                                                  "ruled_out", "correction"))
            self._almanac_subscribed = True
        self._md_retry = 0.0
        self.sticky_delay = 0.0
        self.sticky_break_mode = "live"
        for b in self.boards:
            d = getattr(b, "sticky_delay", 0)
            if getattr(b, "fav_sticky", False) and d:
                self.sticky_delay = d if not self.sticky_delay else min(self.sticky_delay, d)
                self.sticky_break_mode = getattr(b, "sticky_break", "live")

    # ----------------------------------------------------------- control
    def send_message(self, text: str, seconds: float = 0):
        """Show a message from the control page straight away."""
        from .config import duration
        text = (text or "").strip()[:120]
        if not seconds:
            seconds = duration(self.cfg.get("messageTime"), 30.0)
        if text:
            self._message = (text, max(5.0, min(1800.0, float(seconds))))

    def show_scene(self, scene, label: str = "preview", source: str = "message"):
        """Put something on the panel straight away (e.g. a crest check)."""
        self._message = (label, 0, scene, source)

    def _show_message(self):
        msg, self._message = self._message, None
        if not msg:
            return
        from .boards.simple import message_scene
        previous, self.current = self.current, "message"
        if len(msg) >= 3:
            self.current = msg[0]
            scene = msg[2]
            source = msg[3] if len(msg) > 3 else "message"
            why = (source, msg[0], "", "put on the panel from the control page or a feature")
            self._clean = source in self.CLEAN          # the showcase and samples: nothing over them
        else:
            try:
                scene = message_scene(self.display.width, self.display.height, msg[0], msg[1])
            except Exception:
                self._problem("a message")
                self.current = previous
                return
            why = ("message", "message", "", "sent from the control page")
        self._messaging = True
        try:
            self.play([scene], transition=True, why=why)
        finally:
            self._messaging = False
            self._clean = False
        self.current = previous

    @staticmethod
    def _hm(value, default: str) -> int:
        try:
            h, m = (int(x) for x in str(value or default).split(":")[:2])
            return h * 60 + m
        except ValueError:
            h, m = (int(x) for x in default.split(":"))
            return h * 60 + m

    @staticmethod
    def _within(mins: int, a: int, b: int) -> bool:
        return (a <= mins < b) if a < b else (mins >= a or mins < b)

    def _period(self) -> str:
        """'day', 'night' or 'ember' (the dim clock after midnight).

        display: nightMode fixed  - nightFrom / nightTo, as before
                 nightMode sunset - from 30 minutes after sunset until sunrise
        ember: enabled / from / brightness - only clock after `from` until morning"""
        hw = self.cfg.get("display") or {}
        if hw.get("nightBrightness") in (None, "") and not (self.cfg.get("ember") or {}).get("enabled"):
            return "day"
        now = self.ctx.clock.now()
        mins = now.hour * 60 + now.minute
        start, end = self._hm(hw.get("nightFrom"), "21:30"), self._hm(hw.get("nightTo"), "07:00")
        if str(hw.get("nightMode", "fixed")).lower() == "sunset":
            try:
                from . import sun
                st = sun.times(self.ctx, self.cfg)
            except Exception:
                st = None
            if st:
                rise, sset = st
                start = (sset.hour * 60 + sset.minute + 30) % 1440
                end = rise.hour * 60 + rise.minute
        if not self._within(mins, start, end):
            return "day"
        em = self.cfg.get("ember") or {}
        if em.get("enabled") and self._within(mins, self._hm(em.get("from"), "00:00"), end):
            return "ember"
        return "night"

    def _night_brightness(self):
        """The panel brightness for the time of day (day / night / ember)."""
        hw = self.cfg.get("display") or {}
        day = int(hw.get("brightness", 70))
        try:
            pb = self.ctx.profiles.setting("brightness", None)     # a profile's brightness (Night, Watch party)
            if pb is not None:
                return max(1, min(100, int(pb)))
        except (TypeError, ValueError):
            pass
        p = self._period()
        try:
            if p == "ember":
                return int((self.cfg.get("ember") or {}).get("brightness", 10))
            if p == "night" and hw.get("nightBrightness") not in (None, ""):
                return int(hw.get("nightBrightness"))
        except (TypeError, ValueError):
            pass
        return day

    def _apply_brightness(self):
        """Change brightness only when the day/night setting changes, so a manual
        change from the control page stays until the next switch-over. The night
        palette (lifted dim colours) follows the same switch."""
        target = self._night_brightness()
        period = self._period()
        if target != self._auto_bright or period != getattr(self, "_auto_period", None):
            self._auto_bright, self._auto_period = target, period
            self.display.set_brightness(target)
            from . import design
            design.set_mode(period)
            hw = self.cfg.get("display") or {}
            try:
                lift = float(hw.get("nightLift", 0.85))
            except (TypeError, ValueError):
                lift = 0.85
            self.display.set_night(period != "day", lift)

    def _ember(self):
        """After midnight: a dim clock and nothing else, until morning or until a
        favourite kicks off."""
        from .scenes import Live
        from . import design
        self.current = "ember clock"
        self._now = ("ember", None)
        W, H = self.display.width, self.display.height
        h24 = bool((self.cfg.get("sportsDefaults") or {}).get("enable24Hour", True))

        def draw(t):
            from .render import canvas
            img = canvas(W, H)
            now = self.ctx.clock.now()
            s = now.strftime("%H:%M" if h24 else "%I:%M").lstrip("0" if not h24 else "")
            design.text_centre(img, 0, W - 1, 9, s, "display_xl", design.c("QUIET"))
            return img
        self.play([Live(draw, 60.0, 1.0)], why=("ember", "ember clock", "", "after midnight"))

    def next_board(self):
        self.hold = None                     # Next also lets go of a held board
        if getattr(self.ctx, "oncall", None) is not None:
            self.ctx.oncall.next()           # ...and of COME IN
        self.skip = True
        self.wake.set()

    # -- show now / hold --------------------------------------------------
    def board_list(self) -> List[dict]:
        from .settings import board_title
        return [{"i": i, "title": board_title(b.cfg), "kind": b.kind, "on": b.enabled}
                for i, b in enumerate(self.boards)]

    def find_board(self, name: str) -> Optional[int]:
        """Board number from a name typed in a Shortcut: 'weather', 'Premiership', 'prem'..."""
        name = (name or "").strip().lower()
        if not name:
            return None
        if name.isdigit() and int(name) < len(self.boards):
            return int(name)
        items = self.board_list()
        keys = []
        for it in items:
            b = self.boards[it["i"]]
            keys.append((it, [it["title"].lower(), b.name.lower(), b.kind.lower(),
                              str(b.cfg.get("league") or "").lower()]))
        for test in (lambda k: name in k, lambda k: any(x.startswith(name) for x in k if x),
                     lambda k: any(name in x for x in k if x)):
            hits = [it for it, k in keys if test(k)]
            on = [it for it in hits if it["on"]]
            if on or hits:
                return (on or hits)[0]["i"]
        return None

    # -- after Finish setup: the owner's welcome message once, then the rotation (brief 8.1 step 5) ----------
    def welcome_after_setup(self):
        """Show the welcome message board once, as Show now does. Kept in a file so it still happens when
        setup restarts the board (a new panel or time zone)."""
        try:
            with open(os.path.join(self.ctx.data_dir, "welcome_once"), "w") as f:
                f.write(str(time.time()))
        except OSError as e:
            log.debug("welcome once: %s", e)
        self.wake.set()

    def _welcome_once(self):
        path = os.path.join(self.ctx.data_dir, "welcome_once")
        if not os.path.exists(path):
            return
        try:
            with open(path) as f:
                asked = float(f.read().strip() or 0)
            os.remove(path)
        except (OSError, ValueError):
            return
        if time.time() - asked > 600:                # an old request (the board was off): not news any more
            return
        for i, b in enumerate(self.boards):
            if b.kind == "text" and b.enabled:
                self.show_now(i)
                log.info("setup finished: showing the welcome message once")
                return

    def _tour_once(self):
        """The 60-second tour, once, the first time the board starts with Premium. Never over your game: after it."""
        if not self._tour_due or self._fav_playing():
            return
        self._tour_due = False
        from . import showme
        try:
            showme.tour(self)
        except ValueError as e:                          # (a small panel)
            log.info("the tour: %s", e)
            return
        self._show_message()
        self.wake.clear()

    def show_now(self, index: int) -> bool:
        if not 0 <= index < len(self.boards):
            return False
        self.hold = None
        self._show_req = index
        self.wake.set()
        return True

    def hold_board(self, seconds: Optional[float] = None) -> dict:
        """Keep showing what's on now. seconds: None = the holdTime setting, 0 = until released."""
        from .config import duration
        if seconds is None:
            seconds = duration(self.cfg.get("holdTime"), 3600.0)
        what, board = self._now
        if what == "board" and board is None:
            raise ValueError("nothing on screen to hold yet")
        from .settings import board_title
        label = {"live": "the live game", "matchday": "the match-day show"}.get(what) or board_title(board.cfg)
        self.hold = {"what": what, "board": board, "label": label, "empty": 0,
                     "until": (time.monotonic() + seconds) if seconds else None,
                     "until_text": (self.ctx.clock.now() + timedelta(seconds=seconds)).strftime("%H:%M")
                     if seconds else ""}
        log.info("holding %s for %s", label, ("%d min" % (seconds // 60)) if seconds else "until released")
        return self.hold

    def release_hold(self):
        if self.hold:
            log.info("hold released: %s", self.hold["label"])
        self.hold = None

    def spoiler_on(self, seconds: Optional[float] = None):
        from .config import duration
        if seconds is None:
            seconds = duration(self.cfg.get("spoilerTime"), 3 * 3600.0)
        self.ctx.set_spoiler(seconds)
        if self.hold and self.hold["what"] in ("live", "matchday"):
            self.hold = None
        log.info("spoiler mode on for %d min", seconds // 60)
        from .boards.simple import message_scene
        self.show_scene(message_scene(self.display.width, self.display.height,
                                      "Spoiler mode on|scores hidden", 5), "message")
        self.wake.set()

    def spoiler_off(self):
        self.ctx.set_spoiler(0)
        log.info("spoiler mode off")

    def spoiler_info(self) -> Optional[dict]:
        if not self.ctx.spoiler():
            return None
        end = self.ctx.clock.now() + timedelta(seconds=self.ctx.spoiler_until - time.time())
        return {"until": end.strftime("%H:%M")}

    def hold_info(self) -> Optional[dict]:
        h = self.hold
        if not h:
            return None
        return {"label": h["label"], "until": h.get("until_text", "")}

    def _interrupt(self) -> bool:
        """Leave the current loop for a Show now / Hold, for On a call, the Wi-Fi or a scene that's been picked."""
        return self._show_req is not None or self.hold is not None or self._call_on() or self._wifi_on() \
            or self._quiet_waiting()

    # ---- no Wi-Fi it knows (W165, wifi.py)
    def _wifi_on(self) -> bool:
        w = getattr(self.ctx, "wifi", None)
        return w is not None and w.showing()

    def _wifi_round(self) -> bool:
        """Looking for a Wi-Fi, the board's own hotspot, joining, and the new address: over everything, because with
        no network there's nothing else worth showing."""
        if not self._wifi_on():
            return False
        from .wificard import WifiScene
        self.ctx.alerts.clear()
        self.current = "Wi-Fi"
        self._now = ("wifi", None)
        self.skip = False
        self.wake.clear()
        self._clean = True                              # (no corner, banner or snow over a code to scan)
        try:
            self.play([WifiScene(self.ctx.wifi, int((self.cfg.get("webUI") or {}).get("port", 8080) or 80))],
                      why=("wifi", "Wi-Fi", "", "getting on to a Wi-Fi"))
        finally:
            self._clean = False
        return True

    # ---- on a call (W61, oncall.py)
    def _call_on(self) -> bool:
        call = getattr(self.ctx, "oncall", None)
        return call is not None and call.active()

    def call_start(self, **how) -> dict:
        """From a phone, a Shortcut or a Focus: the sign's up within a quarter of a second."""
        r = self.ctx.oncall.start(**how)
        self.wake.set()
        return r

    def _call_tick(self):
        """From the poller: a meeting in your calendar has started, or finished early."""
        call = self.ctx.oncall
        before = call.active()
        call.tick()
        if call.active() and not before and self.screen_on():
            self.wake.set()

    def _call_round(self) -> bool:
        """The sign, over everything, for as long as it's on; then what your teams did meanwhile, once."""
        call = getattr(self.ctx, "oncall", None)
        if call is None or not call.active():
            return False
        from .bins import Frames
        from .oncall import Sign
        self.current = "on a call"
        self._now = ("oncall", None)
        self.skip = False
        self.wake.clear()
        if self._message and not self._room_quiet():
            self._show_message()
            self.current = "on a call"
        held = call.hold

        def state():
            if held:
                self._goals_wait()
            s = call.state()
            if s is not None and s["phase"] == "in" and self._own_live():
                call.hurry()
                s = call.state()
            return s
        self._clean = held                              # no banner, corner or celebration gives the goal away
        try:
            self.play([Sign(state, self.ctx.clock.local)], why=("oncall", "on a call", "oncall", "from a phone or the calendar"))
        finally:
            self._clean = False
        if call.active() or self.stopping:
            self.wake.clear()
            return True
        if not self.wake.is_set():
            seq = call.take(list(getattr(self, "_mine", None) or self.ctx.tvsync.favs), self.display.width, self.display.height)
            if seq:
                self.current = "while on your call"
                self.play([Frames(seq)], transition=True, why=("oncall", "while on your call", "oncall", "your teams scored"))
        return True

    def _goals_wait(self):
        """While you're on a call: celebrations are ticked off without being played, and banners dropped."""
        try:
            self.ctx.alerts.clear()
            if self.ctx.celebrations.pending():
                self.ctx.celebrations.pop_scenes()
                self._celebrated(list(self.ctx.celebrations.played))
        except Exception as e:
            fault(log, "on a call", e)

    def _play_requested(self):
        idx, self._show_req = self._show_req, None
        self.skip = False
        self.wake.clear()
        if idx is None or idx >= len(self.boards):
            return
        b = self.boards[idx]
        self._now = ("board", b)
        self.__dict__["now_seq"] = self.now_seq + 1          # even when it's the board already on
        self.__dict__["now_since"] = time.time()
        self.current = b.name + " (show now)"
        b.asked = True                        # asked for: the whole board, news and table too (not taking turns)
        try:
            scenes = b.safe_scenes()
        finally:
            b.asked = False
        if not scenes:
            from .boards.simple import message_scene
            scenes = [message_scene(self.display.width, self.display.height,
                                    "Nothing on|%s right now" % b.name.upper()[:20], 4)]
        self.play(scenes, transition=True, why=("show_now", b.name, b.name, "Show now", getattr(b, "data_age", None)))
        self._resume_from = idx + 1           # then carry on from the next board

    def _hold_round(self):
        h = self.hold
        if not h:
            return
        if h["until"] is not None and time.monotonic() >= h["until"]:
            self.release_hold()
            return
        self.skip = False
        self.wake.clear()
        self._celebrate()
        if self._message:
            self._show_message()
        scenes = []
        if h["what"] == "live":
            scenes = self._sticky()
        elif h["what"] == "matchday":
            hit = self.ctx.matchday.current()
            if hit and hit[0] == "live":
                scenes = self._sticky()
            elif hit:
                scenes = self.ctx.matchday.scenes(*hit)
        elif h["board"] is not None:
            scenes = h["board"].safe_scenes()
            self._now = ("board", h["board"])
        if not scenes:
            h["empty"] += 1
            if h["empty"] >= 3:               # e.g. the game has finished
                self.release_hold()
            else:
                self._sleep(5)
            return
        h["empty"] = 0
        self.current = h["label"] + " (held)"
        self.play(scenes, why=("hold", h["label"], h["label"], "Hold this board"))

    def set_screen(self, on: bool):
        self.screen_override = on
        if not on and getattr(self.ctx, "oncall", None) is not None:
            self.ctx.oncall.screen_off()
        self._override_base = self.screen_schedule.active(self.ctx.clock.now())
        self.wake.set()

    def screen_on(self) -> bool:
        call = getattr(self.ctx, "oncall", None)
        if call is not None and call.lights():          # On a call, from your phone: lit whatever the time
            return True
        w = getattr(self.ctx, "wifi", None)
        if w is not None and w.lights():                # somebody's getting the board on to a Wi-Fi
            return True
        sched = self.screen_schedule.active(self.ctx.clock.now())
        if self.screen_override is not None:
            if sched != self._override_base:  # schedule moved on: drop the manual override
                self.screen_override = None
            else:
                return self.screen_override
        if not sched:
            room = getattr(self.ctx, "room", None)      # still playing at closing time: the last leg gets finished
            return room is not None and room.on()
        return sched

    def _maybe_reload(self):
        try:
            m = os.path.getmtime(self.config_path)
        except OSError:
            return
        if m == self._mtime:
            return False
        self._mtime = m
        try:
            new = cfgmod.load(self.config_path)
            if self.ctx.guests is not None:
                new = self.ctx.guests.overlay(new)           # guest mode: their clubs beside yours, never in the file
            boards = build_boards(new, self.ctx)
        except Exception as e:
            log.error("config.yaml has a problem, keeping the old settings: %s", e)
            self.config_error = str(e)
            return False
        self.config_error = ""
        if boards:
            _keep_last_good(self.config_path, self.ctx.data_dir)
        if self.hold and self.hold.get("board") is not None:
            old = self.hold["board"]
            self.hold["board"] = next((b for b in boards if b.name == old.name and b.kind == old.kind), None)
            if self.hold["board"] is None:
                self.hold = None
        self.cfg, self.boards = new, boards
        self._apply_global()
        if "brightness" in (new.get("display") or {}):
            self.display.set_brightness(new["display"]["brightness"])
        log.info("config reloaded: %d boards", len(boards))
        return True

    # ------------------------------------------------------------- loop
    def _sleep(self, seconds: float) -> bool:
        """Sleep, returning True if interrupted (skip / screen change)."""
        if seconds <= 0:
            return self.wake.is_set()
        return self.wake.wait(seconds)

    def _look_kind(self) -> str:
        now = getattr(self, "_now", None)
        return getattr(now[1], "kind", "") if now and now[0] == "board" and now[1] is not None else ""

    def _look_frame(self, img):
        """The frame in the retro look's colours (looks.py, W47/W48). Celebrations, your GIFs and
        Spotify stay in full colour."""
        from . import looks
        if not looks.on() or getattr(self, "_celebrating", False) or self._clean:
            return img
        now = getattr(self, "_now", None)
        if now and now[0] in ("halftime", "room", "oncall", "quiet", "wifi"):      # (red means red; a fire isn't one colour)
            return img
        return looks.frame(img, self._look_kind())

    def _flip_in(self, state: dict, base, img, banner) -> bool:
        """Split-flap: the flaps whose character changed since the last frame of this board fall
        over before the frame goes up (about 0.2 s). True when the board was asked to move on."""
        from . import looks
        if looks.look() != "splitflap" or getattr(self, "_celebrating", False) or self._clean:
            return False
        prev, state["flap_prev"] = state.get("flap_prev"), base
        for f in looks.flips(prev, base):
            out = self._dress(f)
            self.display.show(self._look_frame(self._with_banner(out) if banner else out))
            self.heartbeat = time.monotonic()
            if self.wake.wait(0.06):
                return True
        return False

    def _slide(self, new_img):
        """Floodlight: the sweep (a band of light crosses, about 300 ms). Classic:
        a quick slide-up from what's on the panel to the next board's first frame."""
        old = self.display.last_frame
        H = self.display.height
        new_img = self._look_frame(new_img)       # (the retro look's colours, W47/W48)
        if old is not None and old.size != new_img.size:
            return                               # a whole-panel picture (the panel test)
        from . import design
        meters = [self.sweep_pacing] + list(self.sweep_meters)
        for m in meters:                        # timed frame to frame within the sweep (audit P0.6)
            m.last = None
            m.runs += 1

        def shown(step):
            now = time.monotonic()
            for m in meters:
                m.frame(now, step)
        if design.floodlight() and old is not None:
            due = time.monotonic()
            for img in design.sweep_frames(old, new_img):
                if self.wake.is_set() or self.stopping:
                    return
                left = due - time.monotonic()
                if left > 0:
                    time.sleep(left)              # timed from the last deadline, not the last show
                self.display.show(img)
                self.heartbeat = now = time.monotonic()
                shown(0.035)
                due = due + 0.035 if now - due < 0.035 else now + 0.035
            left = due - time.monotonic()
            if left > 0:
                time.sleep(left)                  # the last step's time, as before
            return
        if old is None:
            return
        for off in range(4, H, 4):
            if self.wake.is_set() or self.stopping:
                return
            img = old.copy()
            img.paste(old.crop((0, off, old.width, H)), (0, 0))
            img.paste(new_img.crop((0, 0, new_img.width, off)).convert("RGB"), (0, H - off))
            self.display.show(img)
            shown(0.016)
            time.sleep(0.016)

    def play(self, scenes, transition: bool = False, why: Optional[tuple] = None) -> None:
        """Show these scenes. `why` = (source, name, subject, reason[, data age]) for the
        flight recorder (flight.py): where they came from and why they're on."""
        if why is None:
            why = ("rotation" if self._now[0] == "board" else self._now[0], self.current or "", "", "")
        tok = self.ctx.flight.begin(*why[:5])
        corner = getattr(self, "corner", None)
        before = corner.source if corner is not None else ""
        if corner is not None:
            corner.begin(why[0] or "?")
        try:
            from . import looks
            if looks.on() and not self._clean and why[0] != "room":   # Teletext's page number and page search (W47)
                scenes = looks.begin(self._now, list(scenes), why, self.display.width, self.display.height, self.ctx)
            self._play(scenes, transition)
        finally:
            self.ctx.flight.end(tok)
            if corner is not None:
                corner.begin(before or "?")

    def _play(self, scenes, transition: bool = False) -> None:
        """Each frame goes up, then waits out its time. Short animation frames (scrolling,
        the score roll: AHEAD s or less) have the next frame drawn during that wait and are
        timed from the last deadline, so the drawing, and anything else Python was busy with
        meanwhile, no longer makes the next frame late (audit part 1: pacing on the Pi).

        A scene that fails while it is being drawn is left out and the next one plays (code
        review, 15 Nov 2026): many scenes draw each frame as it's needed - the clock, the
        forecast, the live card - so a value they can't draw (a missing temperature from the
        weather service, say) used to end the whole board, which systemd then restarted into
        the same answer."""
        state = {"prev_delay": None}
        from . import looks
        n = len(scenes) if isinstance(scenes, (list, tuple)) else 0
        for i, scene in enumerate(scenes):
            looks.set_sub(i, n)                   # Teletext's 1/4
            if getattr(self, "corner", None) is not None:
                self.corner.begin()
            try:
                if self._play_scene(i, scene, transition and i == 0, state):
                    return
            except Exception:
                self._problem("a scene of %s" % (self.current or "the board"), mark=True)
                time.sleep(0.25)                  # (never a tight loop, if every scene fails)

    CUT_IN_EVERY = 15.0       # how often a long board asks the Director, at most (seconds)

    def _cut_in(self, state: dict, delay) -> bool:
        """Between the pages of a board in the rotation (once a page, a frame that holds still,
        has had its time): a big game elsewhere unseen for 3 minutes gets its showing, then the
        board carries on (flight log, 30 Nov: the NHL board's 5-minute turns hid 60+ games).
        `delay` is the frame just shown."""
        if delay is None or delay < 1.0 or not state.get("shown") or self.__dict__.get("_cutting") or self._clean:
            return False
        if not self._now or self._now[0] != "board" or self._celebrating:
            return False
        now = time.monotonic()
        if now - state.get("asked", -1e9) < self.CUT_IN_EVERY:
            return False
        state["asked"] = now
        board, current = self._now[1], self.current
        self.__dict__["_cutting"] = True
        try:
            played = self._director_spot(getattr(board, "key", "") or "", cut_in=True)
        finally:
            self.__dict__["_cutting"] = False
            self.current = current
            self._now = ("board", board)
        return played

    def _play_scene(self, i: int, scene, transition: bool, state: dict) -> bool:
        """One scene's frames. True when the board was asked to move on (Next, Show now, stopping)."""
        W, H = self.display.width, self.display.height
        prev_delay = state["prev_delay"]
        done = object()
        last = time.monotonic()
        frames = scene.frames(W, H)
        if transition and self.cfg.get("transitions", True):
            first = next(frames, None)
            if first is None:
                return False
            self._slide(first[0])
            frames = itertools.chain([first], frames)
            last = time.monotonic()
        noted = False
        ahead = None
        snow = self._under_scene(W, H)               # the mascot (W88); December: snow under the quiet boards (W49)
        while True:
            t0 = time.monotonic()
            if ahead is not None:
                item, ahead = ahead, None
            else:
                item = next(frames, done)
            if item is done:
                break
            img, delay = item
            if self.wake.is_set() or self.stopping:
                return True
            if self._cut_in(state, prev_delay):             # a big game elsewhere, after a page
                if self.wake.is_set() or self.stopping:
                    return True
                self._slide(img)                            # and back to the board
                last = time.monotonic()
                state["prev_delay"] = prev_delay = None     # (the pause isn't a late frame)
            state["shown"] = True
            if not noted:
                noted = True
                self._note_gallery(i, img)
            banner = self._banner()
            base = img
            img = self._dress(snow.under(base, self._snow_tick()) if snow else base)
            out = self._with_banner(img) if banner else img
            drawn = time.monotonic() - t0            # this frame's drawing, if not drawn ahead
            if self._flip_in(state, base, img, banner):
                return True
            self.display.show(self._look_frame(out))
            self.heartbeat = time.monotonic()
            self.pacing.frame(self.heartbeat, prev_delay, busy=drawn)
            state["prev_delay"] = prev_delay = delay
            # wait out the frame, but break off for a goal / try celebration
            end = last + delay
            quick = delay is not None and delay <= AHEAD
            direct = getattr(scene, "direct", False)      # a game: never a picture ahead of the taps
            corner = getattr(self, "corner", None)
            bug = corner.tick() if corner is not None else ()
            if quick and not direct:
                ahead = next(frames, done)           # draw the next frame while this one is up
            while True:
                left = end - time.monotonic()
                if left <= 0:
                    break
                if self.wake.wait(min(left, 0.04 if banner or (bug and corner.moving()) else (SNOW_TICK if snow else 0.25))):
                    return True
                self.heartbeat = time.monotonic()
                on = self._banner()
                falling = snow is not None and not quick
                turned = False
                if bug and not quick:     # the minute's gone by, or it's sliding: your score in the corner (W144)
                    now_ = corner.tick()
                    bug, turned = now_, now_ != bug
                if falling or turned:     # the next frame of the snow loop under the held frame
                    img = self._dress(snow.under(base, self._snow_tick()) if snow else base)
                if on or banner or falling or turned:   # (and another league's goal sliding over this frame)
                    self.display.show(self._look_frame(self._with_banner(img) if on else img))
                    banner = on
                if not self._celebrating and not self._clean and self.ctx.celebrations.pending():
                    self._celebrate()
                    break
                if self._message and self.current not in ("message", "preview") and not self._room_quiet():
                    self._show_message()
                    break
            now = time.monotonic()
            # quick frames keep to the deadline (no drift); a frame held up longer than
            # its own length starts afresh rather than rushing to catch up
            last = end if quick and now - end < delay else now
        return False

    def _team_theme(self):
        """Your team plays today (W51): its colour for the Rail and page marks, all day. The game
        that's live first, else the next to kick off, else the last; None when none of yours plays
        today, the setting is off or the style is Classic."""
        from . import design as _d
        md = getattr(self.ctx, "matchday", None)
        if not _d.floodlight() or self.cfg.get("matchDayColours", True) is False or md is None:
            return None
        today = self.ctx.clock.local(self.ctx.clock.now()).date()
        mine = [fx for fx in md._candidates()
                if fx.game.start is not None and self.ctx.clock.local(fx.game.start).date() == today]
        if not mine:
            return None
        order = {"in": 0, "pre": 1, "post": 2}
        fx = min(mine, key=lambda f: (order.get(f.game.state, 3), f.game.start))
        from .cards import club_colour
        return club_colour(fx.mine, fx.lg.sport)

    def _snow_for_scene(self, W: int, H: int):
        """The snow loop when a quiet board (clock, weather, Coming up) is up in December, else None."""
        sea = getattr(self, "seasonal", None)
        now = getattr(self, "_now", None)
        if sea is None or getattr(self, "_messaging", False) or getattr(self, "_celebrating", False) \
                or not now or now[0] != "board":
            return None
        try:
            return sea.snow(W, H) if sea.snowing(now[1]) else None
        except Exception:
            self._problem("the snow")
            return None

    def _under_scene(self, W: int, H: int):
        """What moves behind (or beside) a quiet board: the snow, the mascot, or both; None for neither."""
        snow = self._snow_for_scene(W, H)
        pet, now = self.ctx.mascot, getattr(self, "_now", None)
        if pet is None or pet.kind == "none" or getattr(self, "_messaging", False) or getattr(self, "_celebrating", False) \
                or not now or now[0] != "board" or not pet.on(now[1]):
            return snow
        return _Under(snow, pet, self._problem)

    @staticmethod
    def _snow_tick() -> int:
        return int(time.monotonic() / SNOW_TICK)

    def _new_year(self):
        """From 30 seconds before midnight on 31 December: the countdown, then fireworks (W49)."""
        sea = getattr(self, "seasonal", None)
        if sea is None or (self._now and self._now[0] == "live"):
            return
        midnight = sea.new_year_due()
        if midnight is None:
            return
        from .seasonal import NewYear
        scene = NewYear(self.ctx.clock, midnight, self.display.width, self.display.height)
        self.show_scene(scene, "new year", "seasonal")

    # -- what goes on top of every frame: each layer on its own, so one that fails is left off
    #    (and said once) and the frame still goes up
    def _dress(self, img):
        if self._clean:
            return img
        try:
            if design.occasion():
                img = design.occasion_rail(img)
        except Exception:
            self._problem("the big-day Rail")
        corner = getattr(self, "corner", None)
        if corner is not None:
            try:
                img = corner.overlay(img)      # your score, on whatever else is on (W144)
            except Exception:
                self._problem("the score in the corner")
        glance = getattr(self, "glance", None)
        if glance is not None:
            try:
                img = glance.overlay(img)       # your live game's state on the edges
            except Exception:
                self._problem("the glance edges")
        try:
            if self._now and self._now[0] == "live" and self.ctx.director.bug \
                    and self.ctx.alerts.during_yours == "corner":
                img = self.ctx.director.corner(img)      # a big score elsewhere, while your game is on
        except Exception:
            self._problem("the corner badge")
        return img

    def _banner(self) -> bool:
        try:
            return self._banner_on()
        except Exception:
            self._problem("a banner")
            return False

    def _with_banner(self, img):
        try:
            return self.ctx.alerts.compose(img)
        except Exception:
            self._problem("a banner")
            try:
                self.ctx.alerts.clear()          # the banner that can't be drawn goes; the next one may be fine
            except Exception:
                pass
            return img

    def _problem(self, what: str, mark: bool = False):
        """Something failed inside the display loop and was left out: say so - once every five
        minutes for the same thing in the same place, with the traceback, on Health's recent
        problems - and carry on. Call it from an `except` block."""
        import sys
        import traceback
        et, ev, tb = sys.exc_info()
        where = traceback.extract_tb(tb)[-1] if tb is not None else None
        key = (what, getattr(et, "__name__", ""), where.filename if where else "", where.lineno if where else 0)
        seen = self.__dict__.setdefault("_problems", {})
        now = time.monotonic()
        n = seen.get(key, (None, 0))[1] + 1
        if seen.get(key, (None, 0))[0] is None or now - seen[key][0] >= 300:
            seen[key] = (now, n)
            log.error("%s failed and was left out (%s: %s)%s", what, getattr(et, "__name__", "error"), str(ev)[:160],
                      "" if n == 1 else " - %d times so far" % n, exc_info=True)
        else:
            seen[key] = (seen[key][0], n)
        if len(seen) > 200:
            seen.clear()
        self.problem_count = self.__dict__.get("problem_count", 0) + 1
        self.__dict__.setdefault("problem_times", []).append(time.time())       # (Health: how many in the last hour)
        del self.problem_times[:-500]
        self.problem_last = "%s: %s: %s" % (what, getattr(et, "__name__", "error"), str(ev)[:160])
        if mark:
            try:
                self.ctx.flight.mark("skip", self.current or "", "%s failed and was left out: %s: %s"
                                     % (what, getattr(et, "__name__", "error"), str(ev)[:120]))
            except Exception:
                pass

    def _note_gallery(self, scene_no: int, img):
        what, board = self._now
        if getattr(self, "_messaging", False) or getattr(self, "_celebrating", False):
            return
        try:
            if what == "board" and board is not None:
                from .settings import board_title
                title = board_title(board.cfg)
                idx = self.boards.index(board) if board in self.boards else -1
                self.gallery.note("%s|%s" % (board.kind, title), title, board.kind, idx, scene_no, img)
            elif what in ("matchday", "live") and self.current != "celebration!":
                title = "Match day" if what == "matchday" else "Your live game"
                self.gallery.note(what, title, what, -1, scene_no, img)
        except Exception:
            pass

    def _auto_mode(self):
        """Match day starts itself (audit P2.2): from the start of your match-day show until
        20 minutes after full time (profiles.py decides what it may override)."""
        pr = self.ctx.profiles
        want, why = None, ""
        if getattr(self, "_auto_on", True) and "matchday" in pr.profiles:
            try:
                hit = self.ctx.matchday.current()
            except Exception as e:
                fault(log, "auto mode", e)
                hit = None
            if hit is not None:
                fx = hit[1]
                g = fx.game
                left, right = (g.home, g.away) if fx.lg.home_first else (g.away, g.home)
                ko = self.ctx.clock.local(g.start).strftime("%H:%M") if g.start else ""
                want = "matchday"
                why = "%s v %s%s" % (left.short_name or left.name or left.abbr, right.short_name or right.name or
                                     right.abbr, ", " + ko if ko else "")
        if pr.set_auto(want, why):
            self._auto_bright = None                  # brightness follows straight away

    def _apply_profile(self):
        """The profile in force (profiles.py) over your settings: alerts, the Director, celebrations."""
        base = getattr(self, "_base", None)
        if not base:
            return
        try:
            self._auto_mode()
        except Exception as e:
            fault(log, "auto mode", e)
        pr = self.ctx.profiles
        self.ctx.alerts.enabled = bool(pr.setting("alerts", base["alerts"]))
        self.ctx.director.enabled = bool(pr.setting("director", base["director"]))
        self.ctx.celebrations.enabled = bool(pr.setting("celebrations", base["celebrations"]))

    def set_profile(self, key: str, seconds: float = 0.0) -> bool:
        ok = self.ctx.profiles.choose(key, seconds)
        if ok:
            self._apply_profile()
            self._auto_bright = None                  # brightness follows the new profile straight away
            self.wake.set()                           # start showing it now
        return ok

    def recordable(self) -> list:
        """Your teams' games today and coming up, to mark as recorded. Worked out once a minute, in the background: the
        control page asks every two seconds, and on a board that's just started ESPN could take 20 to answer."""
        hit = getattr(self, "_recordable", None)
        if hit and time.monotonic() - hit[0] < 60:
            return hit[1]
        if self.ctx.http.override is not None:               # (a pretend feed: nothing to wait for)
            return self._find_recordable()
        t = getattr(self, "_recordable_job", None)
        if t is None or not t.is_alive():
            self._recordable_job = threading.Thread(target=self._find_recordable, daemon=True, name="recordable")
            self._recordable_job.start()
        return hit[1] if hit else []

    def _find_recordable(self) -> list:
        mono = time.monotonic()
        out, seen = [], set()
        favs = list(getattr(self, "_mine", None) or self.ctx.tvsync.favs)
        now = self.ctx.clock.now()
        cands = []
        for b in self.boards:
            if b.kind == "countdown" and b.enabled:
                try:
                    nxt = b._next()
                except Exception:
                    nxt = None
                if nxt:
                    cands.append(nxt)
        try:
            with self.ctx.events.lock:
                comps = [(k, c["lg"]) for k, c in self.ctx.events._comps.items()]
            for key, lg in comps:
                for g in self.ctx.espn.day(lg, now.date(), 600.0).games:
                    if favs and g.involves(favs):
                        cands.append((g, key, lg))
        except Exception as e:
            fault(log, "recordable", e)
        for g, key, lg in cands:
            if g.id in seen:
                continue
            seen.add(g.id)
            left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
            if g.state == "pre" and g.start:
                when = self.ctx.clock.local(g.start).strftime("%a %H:%M").upper()
            else:
                when = "LIVE" if g.state == "in" else "FINISHED"
            out.append({"id": g.id, "key": key, "name": "%s v %s" % (left.abbr, right.abbr) + " (%s)" % lg.short,
                        "when": when, "start": g.start.timestamp() if g.start else 0})
        out.sort(key=lambda x: x["start"])
        self._recordable = (mono, out[:8])
        return out[:8]

    def _director_spot(self, just_shown: str = "", matchday: bool = False, cut_in: bool = False):
        """The Director's extra showing for a big live game elsewhere, between boards
        (and, for the biggest ones, between the cards of your match-day show). `cut_in`:
        between the pages of a long board, only for a big game (60+) unseen for 3 minutes;
        between boards that same game comes first if the usual extra has nothing (30 Nov)."""
        d = self.ctx.director
        urgent = getattr(d, "urgent", None)
        try:
            r = None if cut_in else d.spot(just_shown, matchday=matchday)
            if r is None and urgent is not None and not matchday:
                r = urgent(just_shown)
        except Exception as e:
            fault(log, "director spot", e)
            return False
        if r is None or self.wake.is_set():
            return False
        board = self._league_board(r.key)
        if board is None or (board.hide_fav and r.mine):
            return False
        from . import cards
        from .scenes import Static
        g = r.game
        secs = d.airtime(r.score)

        def make():
            board._scoreboard()      # how fresh ESPN's reading of that competition is (audit P0.4)
            return [Static(cards.score_card(board, g), secs)]
        try:
            scenes = board.fresh(make, " (Director spot)")
        except Exception as e:
            fault(log, "director spot", e)
            return False
        self.current = "director: " + r.label
        d.shown(g, secs, "cut_in" if cut_in else "spot", r)
        self.play(scenes, transition=True,
                  why=("director", "%s v %s (%s)" % (g.home.abbr, g.away.abbr, board.lg.short), "game:" + str(g.id),
                       ("match day: " if matchday else "") + r.label, getattr(board, "data_age", 0)))
        return True

    # ------------------------------------------------------------- one scheduler (audit guardrail)
    BETWEEN = ("champions", "breaking", "deadline", "warnings", "radar", "through", "cupdraw", "bins", "ident", "onthisday", "bigevents", "reel", "yearly", "slept", "prodarts", "typed", "morning", "yours", "sweep", "guests", "programme", "almanac", "paused", "halftime", "quiet")

    def _between(self, just_shown: str = "") -> Optional[str]:
        """What goes on between two boards: at most one extra, chosen in one place.

        The watch party (or the prediction league's half-time card) comes first, as it's tied
        to the game's clock. Otherwise the Director's extra showing for a big live game, unless
        the morning-after card, the Programme or an Almanac moment has already waited a gap,
        in which case that goes first (so the Director never starves them on a busy day).
        Returns what played, or None."""
        now = time.monotonic()
        waiting = self.__dict__.setdefault("_waiting", {})
        for k in self.BETWEEN:
            try:
                due = getattr(self, "_%s_due" % k)()
            except Exception as e:
                fault(log, "%s due" % k, e)
                due = False
            if due:
                waiting.setdefault(k, now)
            else:
                waiting.pop(k, None)
        if self._offline_spot():
            return "offline"                         # no internet: say so, plainly (offline.py)
        if self._party_spot():
            return "party"                           # (what's due keeps its place in the queue)
        older = [k for t, i, k in sorted((t, self.BETWEEN.index(k), k) for k, t in waiting.items()) if t < now]
        order = older + ["director"] + [k for k in self.BETWEEN if k in waiting and k not in older]
        for k in order:
            if self.wake.is_set() or self.stopping:
                return None
            played = self._director_spot(just_shown) if k == "director" else getattr(self, "_%s_spot" % k)()
            if played:
                waiting.pop(k, None)
                return k
        return None

    def _offline_spot(self) -> bool:
        """NO INTERNET between boards, every ten minutes while nothing answers (code review, 16 Nov 2026)."""
        off = self.__dict__.get("offline")
        if off is None:
            from .offline import Offline
            off = self.__dict__["offline"] = Offline(self.ctx)
        try:
            if self.wake.is_set() or not off.due():
                return False
            sc = off.scene(self.display.width, self.display.height)
        except Exception as e:
            fault(log, "offline card", e)
            return False
        if sc is None:
            return False
        self.current = "no internet"
        self.play([sc], transition=True, why=("offline", "no internet", "offline", "nothing has answered for a while"))
        return True

    def _reel_due(self) -> bool:
        if self.ctx.reels is None or self._period() == "ember" or self.ctx.profiles.current() == "night":
            return False
        self.__dict__["_reel"] = self.ctx.reels.due()
        return self._reel is not None

    def _reel_spot(self):
        """The season reel, the morning after your team's last game of the season (or tournament)."""
        if self.ctx.reels is None:
            return False
        u = self.__dict__.pop("_reel", None) or self.ctx.reels.due()
        if u is None or self.wake.is_set():
            return False
        from . import reel
        try:
            scenes = reel.scenes(self.ctx, u, self.display.width, self.display.height)
        except Exception as e:
            log.warning("season reel: %s", e)
            return False
        self.ctx.reels.mark(u["key"])
        self.current = "season reel"
        self.play(scenes, transition=True, why=("reel", u["team"], u["key"], "the season is over"))
        return True

    def _morning_due(self) -> bool:
        if self.ctx.whileout is None or self._period() == "ember" or self.ctx.profiles.current() == "night":
            return False
        return bool(self.ctx.whileout.morning_due())

    def _programme_due(self) -> bool:
        pg = self.ctx.programme
        if pg is None:
            return False

        class _Kind:
            kind = name = key = "programme"
        return bool(pg.enabled and self.ctx.profiles.allows(_Kind()) and pg.due())

    def _almanac_due(self) -> bool:
        al = self.ctx.almanac
        if al is None:
            return False

        class _Kind:
            kind = name = key = "almanac"
        return bool(al.enabled and self.ctx.profiles.allows(_Kind()) and al.spot(self.ctx.spoiler()) is not None)

    # ---- the games room (room.py) and quiz night (W44, quiz.py): yours until you end it, or your team kicks off
    def _own_live(self) -> list:
        """(board, game) for each of your teams' games being played (not a guest's)."""
        out, guests = [], getattr(self.ctx, "guests", None)
        for b in self._sticky_boards():
            try:
                out += [(b, g) for g in b.fav_live() if guests is None or guests.theirs(g) is None]
            except Exception as e:
                fault(log, "live check %s" % b.name, e)
        return out

    def _all_half_time(self, live=None) -> bool:
        from .cards import is_half_time
        live = self._own_live() if live is None else live
        return bool(live) and all(is_half_time(g) for _, g in live)

    def room_waits(self) -> bool:
        """A game you're playing at home waits while your team plays: until half time (once its story has been
        told) or full time. Not when it was asked for anyway, or the score's hidden."""
        room = getattr(self.ctx, "room", None)
        if self.ctx.spoiler() or (room is not None and room.anyway()):
            return False
        live = self._own_live()
        if not live:
            return False
        if self._all_half_time(live):
            br = self._break()
            return br is not None and not self._break_state(br[0].game)["told"]
        return True

    def room_break(self) -> bool:
        """Something the display loop itself has to do: settings saved, the screen switched off, a board asked
        for. The game on the panel steps aside for it and comes straight back."""
        if self._interrupt() or self.stopping or not self.screen_on():
            return True
        self._apply_brightness()
        try:
            return os.path.getmtime(self.config_path) != self._mtime
        except OSError:
            return False

    def room_ready(self) -> bool:
        """Is there a game (or a quiz) to put on the panel now?"""
        room, quiz = getattr(self.ctx, "room", None), getattr(self.ctx, "quiz", None)
        return ((room is not None and room.on()) or (quiz is not None and quiz.on)) and not self.room_waits()

    def _room_quiet(self) -> bool:
        """A game of reactions is on: nothing goes over it, and news waits. On a call: only what you send yourself."""
        if self._now and self._now[0] == "oncall" and self.ctx.oncall.busy() and self.ctx.oncall.hold:
            msg = self._message
            if msg is None or len(msg) < 3 or (msg[3] if len(msg) > 3 else "message") in self.CLEAN + ("message",):
                return False
            self._message = None                        # (the board's own news: it isn't kept for afterwards)
            return True
        room = getattr(self.ctx, "room", None)
        return bool(self._now and self._now[0] == "room" and room is not None and room.game is not None and room.game.quiet)

    def _half_time_offer(self) -> None:
        """Penalties at half time of your game, if that's switched on (Home › Games) and nothing else is being
        played: the code goes up for a minute, and it starts when somebody scans it (W42)."""
        room = self.ctx.room
        if room.game is not None or not room.d["prefs"].get("pensHalfTime") or not premium.installed() or self.display.width < 128:
            return
        live = self._own_live()
        if not self._all_half_time(live) or self.room_waits():
            return
        gid = live[0][1].id
        if room.d["prefs"].get("pensOffered") == gid:
            return
        room.d["prefs"]["pensOffered"] = gid
        room.start("pens", [], {"lobby": True})

    def _through_due(self) -> bool:
        """Your team going through in a World Cup or a Euros, over its flag (the pack's tournament.py, W110 and W38)."""
        cu = self.ctx.cups
        return cu is not None and self.display.width >= 128 and self.screen_on() and not self.ctx.spoiler() and cu.due()

    def _through_spot(self) -> bool:
        if self.wake.is_set() or not self._through_due():
            return False
        got = self.ctx.cups.take()
        if got is None:
            return False
        self.current = got[0]
        self.play([got[1]], transition=True, why=("through", got[0], "through", got[0]))
        return True

    def _sweep_due(self) -> bool:
        """Your sweepstake (W40): who plays who, the table with your names on it, who's still in."""
        sw = self.ctx.sweeps
        return sw is not None and self.display.width >= 128 and self._period() != "ember" and sw.due() is not None

    def _sweep_spot(self) -> bool:
        sw = self.ctx.sweeps.due()
        if sw is None or self.wake.is_set():
            return False
        from .gamekit import Paged
        self.ctx.sweeps.shown(sw)
        self.current = "your sweepstake"
        self.play([Paged(self.ctx.sweeps.pages(sw))], transition=True, why=("sweep", "your sweepstake", "sweep:" + sw["id"], sw["name"]))
        return True

    def _guests_due(self) -> bool:
        g = self.ctx.guests
        return g is not None and self.display.width >= 128 and self._period() != "ember" and g.due()

    def _guests_spot(self) -> bool:
        if self.wake.is_set():
            return False
        self.current = "guests"
        self.play(self.ctx.guests.scenes(), transition=True, why=("guests", "guests", "guests", "guest mode"))
        return True

    def _room_round(self) -> bool:
        if getattr(self.ctx, "room", None) is not None:
            self._half_time_offer()
        room, quiz = getattr(self.ctx, "room", None), getattr(self.ctx, "quiz", None)
        playing = room is not None and room.on()
        if not playing and not (quiz is not None and quiz.on):
            self.__dict__["_room_was"] = None
            return False
        if self.room_waits():
            self.__dict__["_room_was"] = "waiting"          # your team's on
            return False
        if self.__dict__.get("_room_was") == "waiting" and self._match_day_due():
            hit = self.ctx.matchday.takeover()
            if hit and hit[0] == "post":
                self.__dict__["_room_was"] = "reported"     # the full-time report has its go, then the game's back
                return False
        what = room.label() if playing else "quiz night"
        fresh, self.__dict__["_room_was"] = self.__dict__.get("_room_was") != what, what
        self.current = what
        self._now = ("room", None)
        self.skip = False
        self.wake.clear()
        self._celebrate()
        if self._message and not self._room_quiet():
            self._show_message()
            self.current = what
        if playing:
            from .room import RoomScene
            scene, why = RoomScene(self, room), ("room", what, "room", "run from a phone")
        else:
            from .quiz import QuizScene
            scene, why = QuizScene(quiz, self), ("quiz", "quiz night", "quiz", "run from a phone")
        self.play([scene], transition=fresh, why=why)
        self.wake.clear()
        return True

    def _warnings_due(self) -> bool:
        w = getattr(self.ctx, "wxwarn", None)
        return w is not None and self.screen_on() and self._period() != "ember" and w.card_due(time.monotonic())

    def _warnings_spot(self) -> bool:
        if self.wake.is_set() or not self._warnings_due():
            return False
        from .bins import Frames
        w = self.ctx.wxwarn
        try:
            seq = w.frames(self.display.width, self.display.height)
        except Exception as e:
            fault(log, "warnings card", e)
            return False
        if not seq:
            return False
        w.shown(time.monotonic())
        self.current = "weather warnings"
        self.play([Frames(seq)], transition=True, why=("warnings", "weather warnings", "warnings", "in force"))
        return True

    # ---- station idents (W147, the pack's idents.py): on the hour, a few seconds of FLOODLIGHT
    def _ident_due(self) -> bool:
        if not bool((self.cfg.get("display") or {}).get("idents", False)):
            return False
        if not self.screen_on() or self._period() != "day":
            return False
        now = self.ctx.clock.local(self.ctx.clock.now())
        if now.minute >= 10 or self.__dict__.get("_ident_hour") == (now.date(), now.hour):
            return False
        from . import premium
        if premium.module("idents") is None:
            return False
        md = self.ctx.matchday.current() if getattr(self.ctx, "matchday", None) else None
        return not (md and md[0] == "live")                  # never during your game

    def _ident_spot(self) -> bool:
        if self.wake.is_set() or not self._ident_due():
            return False
        from . import premium, seasonal
        from .bins import Frames
        now = self.ctx.clock.local(self.ctx.clock.now())
        h24 = bool((self.cfg.get("sportsDefaults") or {}).get("enable24Hour", True))

        def hour(t) -> str:
            return t.strftime("%H:%M") if h24 else (t.strftime("%I%p").lstrip("0") if t.minute == 0
                                                     else t.strftime("%I:%M%p").lstrip("0"))
        from .datefmt import wdm
        variant, colour = "plain", None
        sub = "%s · %s" % (hour(now.replace(minute=0)), wdm(now.date(), zero=False))
        md = self.ctx.matchday.current() if getattr(self.ctx, "matchday", None) else None
        if md and md[0] == "pre":
            fx = md[1]
            from .cards import club_colour
            mine = next((t for t in (fx.game.home, fx.game.away) if t.matches(fx.team)), fx.game.home)
            variant, colour = "match", club_colour(mine, fx.lg.sport)
            sub = "MATCH DAY · %s" % hour(self.ctx.clock.local(fx.game.start))
        elif self.seasonal.snow_enabled and seasonal.snow_season(now.date()):
            variant = "december"
        try:
            seq = premium.module("idents").frames(variant, self.display.width, self.display.height, sub.upper(),
                                                  colour)
        except Exception as e:
            fault(log, "ident", e)
            return False
        self._ident_hour = (now.date(), now.hour)
        if not seq:
            return False
        self.current = "ident"
        self.play([Frames(seq)], transition=True, why=("ident", variant, "ident", sub))
        return True

    # ---- the cup draw reveal (W153, the pack's cupdraw.py): a new tie for one of your teams
    def _cupdraw_due(self) -> bool:
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "cup_draw", False):
            return False
        if not self.screen_on() or self._period() != "day":
            return False
        now = md.current()
        if now and now[0] == "live":
            return False                                     # never during your game
        from . import premium
        cd = premium.module("cupdraw")
        return cd is not None and cd.watcher(self.ctx).due() is not None

    def _cupdraw_spot(self) -> bool:
        if self.wake.is_set() or not self._cupdraw_due():
            return False
        from . import premium
        from .bins import Frames
        cd = premium.module("cupdraw")
        w = cd.watcher(self.ctx)
        tie = w.due()
        if tie is None:
            return False
        rivals = list(getattr(self.ctx.occasions, "rivals", None) or []) if getattr(self.ctx, "occasions", None) else []
        try:
            seq = cd.frames(self.ctx, tie, self.display.width, self.display.height, rivals)
        except Exception as e:
            fault(log, "cup draw", e)
            return False
        first = not tie.get("revealed")
        w.shown(tie)
        if not seq:
            return False
        self.current = "cup draw"
        what = "%s %s v %s" % (tie.get("cup", ""), tie["home"].get("abbr", ""), tie["away"].get("abbr", ""))
        self.play([Frames(seq)], transition=True, why=("cupdraw", "the draw" if first else "the tie", "cupdraw", what))
        return True

    def _cupdraw_tick(self):
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "cup_draw", False):
            return
        from . import premium
        cd = premium.module("cupdraw")
        if cd is not None:
            cd.watcher(self.ctx).tick(self.boards)

    # ---- your team has just won something (W84, reel.champion_frames): the season, straight after the celebration
    def _champions_due(self) -> bool:
        occ, md = self.ctx.occasions, getattr(self.ctx, "matchday", None)
        crown = getattr(occ, "crowned", None) if occ is not None else None
        if not crown or md is None or not getattr(md, "champions_reel", False):
            return False
        if time.monotonic() - crown["at"] > 3 * 3600:
            occ.crowned = None
            return False
        return self.screen_on() and not self.ctx.spoiler() and self.display.width >= 128

    def _champions_spot(self) -> bool:
        if self.wake.is_set() or not self._champions_due():
            return False
        from . import reel
        from .bins import Frames
        crown, self.ctx.occasions.crowned = self.ctx.occasions.crowned, None
        try:
            seq = reel.champion_frames(self.ctx, crown, 128, 32)
            from .playoffs import _centre
            seq = _centre(seq, self.display.width, self.display.height)
        except Exception as e:
            log.warning("champions' reel: %s", e)
            return False
        self.current = "champions' reel"
        self.play([Frames(seq)], transition=True, why=("reel", crown["team"], "champions", crown["title"]))
        return True

    # ---- the season's collection and the match's extras (W88-W91, W95, W104, W114, W160; the pack's)
    def _extras_config(self):
        """The switches, and what listens to the games. Every one of them is off until it's switched on."""
        md, ctx = self.ctx.matchday, self.ctx
        if ctx.mascot is not None:
            ctx.mascot.configure(self.cfg)
        if ctx.scrapbook is not None:
            ctx.scrapbook.on = bool(md.scrapbook)
        if ctx.breaking is not None:
            ctx.breaking.on = bool(md.breaking_news)
        if ctx.deadline is not None:
            ctx.deadline.on = bool(getattr(md, "deadline", False))
        if ctx.yours is not None:
            ctx.yours.configure(md)
            if not getattr(self, "_seen_subscribed", False):
                ctx.events.subscribe(ctx.seen.on_event, ("final",))
                self._seen_subscribed = True
        from . import premium
        shuffle = premium.module("tableshuffle")
        if shuffle is not None and not getattr(self, "_extras_subscribed", False):
            ctx.events.subscribe(shuffle.on_event(ctx), ("kickoff", "reading"))
            ctx.events.subscribe(self._totals_event, ("kickoff", "reading"))
            self._extras_subscribed = True

    def _totals_event(self, e):
        """Your football game kicks off: the scorers' totals as they stand (scorerfacts.py)."""
        if e.mine and getattr(self.ctx.matchday, "scorer_facts", False):
            from . import scorerfacts
            scorerfacts.note_totals(self.ctx, e.game, e.lg)

    def _keep_clip(self, scenes):
        """With the scrapbook on, the celebration's frames are kept as they go up (W90)."""
        book = self.ctx.scrapbook
        if book is None or not book.on or self.display.width < 64:
            return scenes, None
        from .scrapbook import Tee
        kept: list = []
        return [Tee(s, kept) for s in scenes], kept

    def _after_celebration(self, played, kept):
        """Straight after it: the clip into the scrapbook, a fact about the scorer with the mascot's backflip,
        and a new sticker."""
        md, ctx = self.ctx.matchday, self.ctx
        guests = ctx.guests
        for ev in played if guests is not None else ():       # a guest's club: said so, and nothing of theirs is kept
            r = guests.of_event(ev)
            if r is not None and ev.kind in ("score", "win"):
                from .gamekit import Shown
                from .guests import colour, thats_for
                word = "WINNERS" if ev.kind == "win" else (ev.what or "SCORE").split("+")[0]
                self.play([Shown(lambda: thats_for(r["name"], colour(r), word if len(word) < 9 else "SCORE"))],
                          why=("celebration", "for a guest", "", "guest mode"))
                return
        mine = [ev for ev in played if ev.kind == "score"]
        clip = None
        try:
            if kept and ctx.scrapbook is not None and not self.wake.is_set():
                clip = ctx.scrapbook.keep(ctx.scrapbook.worth(played), kept)
        except Exception:
            self._problem("the scrapbook")
        if not mine or self.wake.is_set() or self.stopping:
            return
        ev = mine[-1]
        done = True
        stickers = None
        if ctx.season is not None and (md.stickers or md.scorer_facts or clip):
            from . import stickers
            for e in mine:
                try:
                    done = stickers.complete(ctx, e) and done
                except Exception:
                    self._problem("a sticker")
        if not done or (clip and not ev.scorer):             # ESPN hasn't named him, or his number: keep looking
            self.__dict__.setdefault("_unnamed", []).append({"t": time.monotonic(), "events": mine, "clip": clip})
        if self.display.width < 128:
            return
        from .bins import Frames
        extra = []
        try:
            pet = ctx.mascot.the_pet() if ctx.mascot is not None and ctx.mascot.kind != "none" else None
            lines = []
            if md.scorer_facts and ev.key:
                from . import scorerfacts
                lines = scorerfacts.facts(ctx, ev)
            if lines or (pet is not None and ev.key and ev.what in ("GOAL", "TRY", "TRY+CONV", "TD", "PPG", "HOME RUN")):
                from . import scorerfacts
                day = ctx.clock.local(ctx.clock.now()).date()
                extra.append(Frames(scorerfacts.frames(ctx, ev, lines, pet, self.display.width, self.display.height,
                                                       day.month == 12 and day.day <= 26)))
        except Exception:
            self._problem("a scorer's fact")
        if md.stickers and stickers is not None:
            extra += self._sticker_scenes(mine)
        if extra:
            self.play(extra, why=("celebration", "after the celebration", "", "the scorer: a fact, or his sticker"))

    def _sticker_scenes(self, events) -> list:
        from . import stickers
        from .bins import Frames
        out = []
        for e in events:
            try:
                got = stickers.earned(self.ctx, e)
                if got and not getattr(e, "stuck", False):
                    e.stuck = True
                    out.append(Frames(stickers.got_it_frames(self.ctx, got, self.display.width, self.display.height)))
            except Exception:
                self._problem("a sticker")
        return out

    def _extras_tick(self):
        """In the poller: scorers ESPN names late (for ten minutes), and the news."""
        waiting = self.__dict__.get("_unnamed") or []
        for w in list(waiting):
            from . import stickers
            if time.monotonic() - w["t"] > 600:
                waiting.remove(w)
                continue
            if time.monotonic() - w.get("last", w["t"]) < 20:
                continue
            w["last"] = time.monotonic()
            done = all([stickers.complete(self.ctx, e) for e in w["events"]])
            named = [e for e in w["events"] if e.scorer]
            if w["clip"] and named:
                self.ctx.scrapbook.name(w["clip"], named[-1].scorer, named[-1].minute)
                w["clip"] = None
            if named and self.ctx.matchday.stickers and self.display.width >= 128 and not self.ctx.spoiler():
                for sc in self._sticker_scenes(named):
                    self.show_scene(sc, "a new sticker", "stickers")
            if done:
                waiting.remove(w)
        br = self.ctx.breaking
        if br is not None and br.on:
            br.tick()
            item = br.take() if self.screen_on() and self.display.width >= 128 and self._period() != "ember" else None
            if item is not None and self.ctx.deadline is not None and self.ctx.deadline.claims(item):
                br.again = [(t, i) for t, i in br.again if i is not item]        # deadline day: the shirt, not the strap
                item = None
            if item is not None:
                from . import breaking
                from .bins import Frames
                self.show_scene(Frames(breaking.frames(self.ctx, item, self.display.width, self.display.height)),
                                "breaking news", "breaking")

        self._deadline_tick()
        if self.ctx.yours is not None:
            self.ctx.yours.tick()
        if self.ctx.sweeps is not None:
            self.ctx.sweeps.tick()
        if self.ctx.guests is not None:
            self.ctx.guests.tick()
        if self.ctx.cups is not None:
            self.ctx.cups.tick()
        self._cricket_tick()

    def _cricket_tick(self):
        """Your cricket (W27): the scores, read in the background; and with Premium a wicket, a hundred, a six in a T20 or a
        win comes up over whatever's on. Never over your own team's live game, and never with the scores hidden."""
        ck = self.ctx.cricket
        if not self.screen_on() or not ck.boards():
            return
        ck.tick()
        news = ck.take()
        show = premium.module("cricketshow")
        if not news or show is None or self.display.width < 128 or self._period() == "ember" or self.ctx.spoiler() \
                or not self.ctx.celebrations.enabled or self._own_live():
            return
        scene = show.moment(self.ctx, news)
        if scene is not None:
            self.show_scene(scene, "cricket", "cricket")

    # ---- your ticket on the day, the season chart and when you watch (W22, W25, W26: the pack's yourseason.py)
    def _yours_due(self) -> bool:
        y, md = self.ctx.yours, self.ctx.matchday
        if y is None or self.display.width < 128 or not self.screen_on() or self._period() == "ember":
            return False
        now = md.current()
        if now and now[0] == "live":
            return False
        night = (self.cfg.get("display") or {}).get("nightBrightness") not in (None, "")
        over = self.ctx.profiles.current() != "night" and not (night and self._period() != "day")
        return y.due(over) is not None

    def _yours_spot(self) -> bool:
        if self.wake.is_set() or not self._yours_due():
            return False
        from .bins import Frames
        what, seq = self.ctx.yours.take(self.display.width, self.display.height)
        if not seq:
            return False
        self.current = what
        self.play([Frames(seq)], transition=True, why=("yours", what, "yours", what))
        return True

    def saw_game(self, gid: str, how: str) -> Optional[dict]:
        """How you saw it, tapped on the phone; "I was there" plays its ticket (the pack's ticket.py, W26)."""
        ctx = self.ctx
        r = ctx.seen.set(gid, how) if ctx.seen is not None else None
        if r is not None and how == "there":
            self.play_ticket(r)
        return r

    def play_ticket(self, r: dict) -> bool:
        ctx = self.ctx
        if not ctx.matchday.was_there or self.display.width < 128 or ctx.spoiler():
            return False
        from . import sofa, ticket
        from .bins import Frames
        from .yourseason import club
        if not str(r["id"]).startswith("old"):
            ctx.seen.place(r)
        col = sofa.colour(club(ctx, r["team"]), r.get("sport") or "soccer")
        self.show_scene(Frames(ticket.frames(ctx.seen, r, col, self.display.width, self.display.height)), "I was there", "yours")
        return True

    # ---- deadline day (W39, the pack's deadline.py)
    def _deadline_tick(self) -> None:
        dd = self.ctx.deadline
        if dd is None or not dd.on:
            return
        dd.tick()
        if self.screen_on() and self.display.width >= 128:
            for sc, what in ((dd.closing(self.display.width, self.display.height), "the window's shutting"),
                             (dd.take(self.display.width, self.display.height), "a deal's been done")):
                if sc is not None:
                    self.show_scene(sc, what, "deadline")
                    return

    def _deadline_due(self) -> bool:
        dd = self.ctx.deadline
        return dd is not None and dd.on and self.display.width >= 128 and self.screen_on() and self._period() != "ember" and dd.due()

    def _deadline_spot(self) -> bool:
        if self.wake.is_set() or not self._deadline_due():
            return False
        scenes = self.ctx.deadline.scenes(self.display.width, self.display.height)
        if not scenes:
            return False
        self.current = "deadline day"
        self.play(scenes, transition=True, why=("deadline", "deadline day", "deadline", "the transfer window's closing"))
        return True

    def _breaking_due(self) -> bool:
        br = self.ctx.breaking
        return br is not None and br.on and self.display.width >= 128 and self.screen_on() \
            and self._period() != "ember" and br.due() is not None

    def _breaking_spot(self) -> bool:
        item = self.ctx.breaking.due() if not self.wake.is_set() and self._breaking_due() else None
        if item is None:
            return False
        from . import breaking
        from .bins import Frames
        seq = breaking.frames(self.ctx, item, self.display.width, self.display.height)
        self.ctx.breaking.shown(item)
        self.current = "breaking news"
        self.play([Frames(seq)], transition=True, why=("breaking", item["team"], "breaking", item["head"][:80]))
        return True

    def _yearly_due(self) -> bool:
        y, md = self.ctx.yearly, self.ctx.matchday
        if y is None or not md.year_in_sport or self.display.width < 128 or not self.screen_on() \
                or self._period() == "ember":
            return False
        now = md.current()
        return not (now and now[0] == "live") and y.due() is not None

    def _yearly_spot(self) -> bool:
        w = self.ctx.yearly.due() if not self.wake.is_set() and self._yearly_due() else None
        if w is None:
            return False
        from . import wrapped
        self.ctx.yearly.played(w)
        self.current = "your year in sport" if w["key"].startswith("year:") else "your season"
        self.play(wrapped.scenes(w, self.display.width, self.display.height), transition=True,
                  why=("yearly", w["title"], w["key"], "the year, or the season, is over"))
        return True

    # ---- the road to the Prem final (W82, the pack's roadto.py): its knockouts, read in the background
    def _road_tick(self):
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "road", False):
            return
        from . import premium
        rt = premium.module("roadto")
        if rt is None:
            return
        lgs = {}
        for b in self.boards:
            if not getattr(b, "enabled", True):
                continue
            pairs = [(b.key, b.lg)] if getattr(b, "kind", "") == "league" else (
                list(getattr(b, "leagues", []) or []) if getattr(b, "kind", "") == "countdown" else [])
            lgs.update({lg.espn: lg for _, lg in pairs if lg.espn in rt.COMPS})
        if lgs:
            rt.knockouts(self.ctx).tick(list(lgs.values()))

    def kick(self, side: str = "", made: bool = False, undo: bool = False) -> dict:
        """A kick in the kicking competition, tapped on the phone (W83): kept, and shown on the panel."""
        from . import premium
        et = premium.module("extratime")
        md = getattr(self.ctx, "matchday", None)
        now = md.current() if md is not None else None
        if et is None or not getattr(md, "road", False) or not now or now[0] != "live":
            return {"ok": False, "error": "There's no kicking competition on."}
        fx = now[1]
        if et.phone(self.ctx, fx.game, fx.lg, self._game_plays(fx)) is None:
            return {"ok": False, "error": "The kicks start once it's level after extra time."}
        ks = et.tap(self.ctx, fx.game.id, side, made, undo)
        from . import home
        home.clear_cache()                                       # or the page's next look puts the old count back
        if ks and not undo and not self.ctx.spoiler() and self.display.width >= 128:
            from .bins import Frames
            seq = et.fit(et.kick_frames(fx.game, fx.lg, ks, [fx.team]), self.display.width, self.display.height)
            self.show_scene(Frames(seq), "the kicks", "extratime")
        return {"ok": True, "kicks": et.phone(self.ctx, fx.game, fx.lg, self._game_plays(fx))}

    def _game_plays(self, fx) -> list:
        held = getattr(self.ctx.espn, "summary_held", None)
        try:
            data = held(fx.lg, fx.game.id) if held else {}
            from .espn import _plays
            comp = (((data.get("header") or {}).get("competitions") or [{}])[0]) or {}
            return _plays({"keyEvents": data.get("keyEvents")} if data.get("keyEvents") else comp) or fx.game.plays
        except Exception:
            return fx.game.plays

    # ---- the last day's lines (W87, the pack's zonelines.py): a side crosses one, there and then
    def _lines_tick(self):
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "zone_lines", False) or self.ctx.spoiler() or self.display.width < 128:
            return
        from . import premium
        zl = premium.module("zonelines")
        if zl is None:
            return
        now = md.current()
        mine = now[1].key if now and now[0] == "live" else ""
        for b in self.boards:
            if getattr(b, "kind", "") != "league" or not getattr(b, "enabled", True) or b.lg.sport != "soccer":
                continue
            if mine and mine != b.key:
                continue                              # your own game's on in another competition: it keeps the panel
            seq = zl.flip_due(self.ctx, b)
            if seq:
                from .bins import Frames
                self.show_scene(Frames(zl.fit(seq, self.display.width, self.display.height)), "the line", "zonelines")
                return

    # ---- the NBA and NHL playoffs (W74-W79, the pack's playoffs.py)
    def _playoffs_tick(self):
        """A background look at the playoffs for an NBA or NHL board that's on, and SUDDEN DEATH as each
        playoff overtime starts in your NHL game (W77)."""
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "playoffs", False):
            return
        from . import premium
        po = premium.module("playoffs")
        if po is None:
            return
        pairs = {b.key: b.lg for b in self.boards if getattr(b, "kind", "") == "league" and getattr(b, "enabled", True)}
        for b in self.boards:                         # your team's countdown counts too: the match-day show uses it
            if getattr(b, "kind", "") == "countdown" and getattr(b, "enabled", True):
                pairs.update({k: lg for k, lg in getattr(b, "leagues", []) or []})
        po.store(self.ctx).tick(sorted(pairs.items()))
        now = md.current()
        if not (now and now[0] == "live" and now[1].lg.espn == "nhl" and self.screen_on()):
            return
        g = now[1].game
        if self.ctx.spoiler() or getattr(g, "hidden", False):
            return
        if po.overtime_due(g, self.__dict__.setdefault("_sudden", {})):
            from .bins import Frames
            seq = po._centre(po.sudden_death_frames(g), self.display.width, self.display.height)
            if self.display.width >= 128:
                self.show_scene(Frames(seq), "sudden death", "playoffs")

    # ---- F1 lights out (W101, lightsout.py): the start, at the start
    def _lights_out(self):
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "lights_out", False) or (self._now and self._now[0] == "live"):
            return
        if self._lights_board() is None:
            return
        from . import lightsout as lo
        st = self.__dict__.setdefault("_lights", {})
        try:
            plan = self._lights_plan(lo, md)
        except Exception as e:
            fault(log, "lights out", e)
            return
        if not plan:
            return
        key, race, lights_at = plan
        now = self.ctx.clock.now().timestamp()
        hold = 0.6 + (int(lights_at) % 17) / 10.0             # the held breath: 0.6-2.2 s, like the real thing
        start_at = lights_at - lo.FORMATION_CARD - 4.6 - hold
        if st.get("start") != key and start_at <= now < start_at + 6:
            st["start"] = key
            front = self._lights_front()
            lead = max(0.0, now - start_at)
            seq = lo.start_frames(race, front, hold, "", max(0.5, lo.FORMATION_CARD - lead))
            seq = lo.fit(seq, self.display.width, self.display.height)
            if seq:
                from .bins import Frames
                self.show_scene(Frames(seq), "lights out", "lightsout")
        if st.get("lap1") != key and lights_at + lo.LAP1_AFTER <= now < lights_at + lo.LAP1_AFTER + 60:
            st["lap1"] = key
            seq = lo.fit(self._lap1(lo), self.display.width, self.display.height)
            if seq:
                from .bins import Frames
                self.show_scene(Frames(seq), "lap 1", "lightsout")

    def _lights_plan(self, lo, md):
        """(race key, its name, when the lights go out as a timestamp) for a race starting within the hour."""
        from .f1weekend import F1Weekend, sessions, short_name
        wk = F1Weekend(self.ctx, tyres=False)
        race = wk.weekend()
        if not race:
            return None
        start = next((t for label, t in sessions(race) if label == "RACE"), None)
        if start is None:
            return None
        delay = 0.0
        try:
            delay = float(self.ctx.tvsync.delay("f1")) if premium_tv(self.ctx) else 0.0
        except Exception:
            delay = 0.0
        at = start.timestamp() + md.lights_after + delay
        now = self.ctx.clock.now().timestamp()
        if not (at - 3600 <= now <= at + lo.LAP1_AFTER + 120):
            return None
        name = (race.get("raceName") or short_name(race) or "GRAND PRIX").upper()
        return "%s-%s" % (race.get("season", ""), race.get("round", "")), name, at

    def _lights_board(self):
        return next((b for b in self.boards if getattr(b, "kind", "") == "leaderboard" and getattr(b, "enabled", True)
                     and getattr(getattr(b, "lg", None), "espn", "") == "f1"), None)

    def _lights_front(self):
        """The front of the grid (Jolpica's qualifying), as codes."""
        from .f1weekend import F1Weekend
        wk = F1Weekend(self.ctx, tyres=False)
        race = wk.weekend()
        out = []
        for r in (wk.grid(race) if race else [])[:5]:
            d = r.get("Driver") or {}
            out.append(str(d.get("code") or d.get("familyName", "")[:3]).upper())
        return out

    def _lap1(self, lo):
        """LAP 1: ESPN's running order against the qualifying order."""
        from .f1weekend import F1Weekend
        from .boards.leaderboard import f1_colour, _plain, _surname
        wk = F1Weekend(self.ctx, tyres=False)
        race = wk.weekend()
        if not race:
            return []
        grid = {}
        by_name = {}
        for r in wk.qualifying(race):
            dv = r.get("Driver") or {}
            code = str(dv.get("code") or "").upper()
            try:
                pos = int(r.get("position"))
            except (TypeError, ValueError):
                continue
            if code:
                grid[code] = pos
            by_name[_plain(str(dv.get("familyName") or "")).split()[-1:][0] if dv.get("familyName") else ""] = pos
        b = self._lights_board()
        if b is None:
            return []
        data = self.ctx.espn.leaderboard(b.lg)
        comps = ((data.get("events") or [{}])[0] or {}).get("competitions") or []
        live = [cp for cp in comps if ((cp.get("status") or {}).get("type") or {}).get("state") == "in"]
        if not live:
            return []
        order, cols = [], {}
        for cpt in live[-1].get("competitors") or []:
            code, col = f1_colour(cpt, getattr(b, "driver_teams", None))
            try:
                pos = int(cpt.get("order"))
            except (TypeError, ValueError):
                continue
            code = str(code or "").upper()[:3]
            sur = _plain(_surname(cpt.get("athlete") or {})).split()[-1:] if cpt.get("athlete") else []
            if code not in grid and sur and sur[0] in by_name:
                grid[code] = by_name[sur[0]]
            order.append((code, pos))
            cols[code] = col
        if not order or not grid:
            return []
        rows, best = lo.gains(order, grid)
        for r in rows:
            r["colour"] = cols.get(r["code"]) or design.c("QUIET")
        laps = ""
        return lo.lap1_frames(rows, best, laps)

    # ---- the results, typed out (W15, typedresults.py)
    def _typed_due(self) -> bool:
        t = getattr(self.ctx, "typed", None)
        return t is not None and t.enabled and self.screen_on() and self._period() != "ember" \
            and self.ctx.profiles.current() != "night" and t.due() is not None

    def _typed_spot(self) -> bool:
        if self.wake.is_set() or not self._typed_due():
            return False
        from .bins import Frames
        try:
            name = self.ctx.typed.due()[0].lg.short
            seq = self.ctx.typed.take(self.display.width, self.display.height)
        except Exception as e:
            log.warning("typed results: %s", e)
            return False
        if not seq:
            return False
        self.current = "the results, typed out"
        self.play([Frames(seq)], transition=True, why=("typed", name, "typed", "the afternoon's games are over"))
        return True

    # ---- big events ahead (W151, bigevents.py)
    def _bigevents_due(self) -> bool:
        b = getattr(self.ctx, "bigevents", None)
        return b is not None and self.screen_on() and self._period() == "day" and b.due(time.monotonic())

    def _bigevents_spot(self) -> bool:
        if self.wake.is_set() or not self._bigevents_due():
            return False
        from .bins import Frames
        try:
            seq = self.ctx.bigevents.next_frames(self.display.width, self.display.height)
        except Exception as e:
            fault(log, "big events", e)
            return False
        if not seq:
            return False
        self.current = "big events"
        self.play([Frames(seq)], transition=True, why=("bigevents", "big events ahead", "bigevents", ""))
        return True

    # ---- the rain radar (W119, the pack's radar.py)
    def _radar_due(self) -> bool:
        r = getattr(self.ctx, "radar", None)
        return r is not None and self.display.width >= 128 and self.screen_on() and self._period() != "ember" \
            and not (self.ctx.profiles.current() == "night") and r.due(time.monotonic()) and not self._own_live()

    def _radar_spot(self) -> bool:
        if self.wake.is_set() or not self._radar_due():
            return False
        r = self.ctx.radar
        try:
            scenes = r.scenes()
        except Exception as e:
            fault(log, "rain radar", e)
            scenes = []
        r.shown(time.monotonic())
        if not scenes:
            return False
        self.current = "rain radar"
        self.play(scenes, transition=True, why=("radar", "rain radar", "radar", r.info().get("say", "")))
        return True

    # ---- last night's darts (W29, the pack's prodarts.py)
    def _prodarts_due(self) -> bool:
        d = getattr(self.ctx, "prodarts", None)
        return d is not None and d.enabled and self.display.width >= 128 and self.screen_on() and self._period() != "ember" \
            and self.ctx.profiles.current() != "night" and not self.ctx.spoiler() and d.due() and not self._own_live()

    def _prodarts_spot(self) -> bool:
        if self.wake.is_set() or not self._prodarts_due():
            return False
        try:
            scenes = self.ctx.prodarts.scenes()
        except Exception as e:
            fault(log, "last night's darts", e)
            return False
        if not scenes:
            return False
        self.current = "last night's darts"
        self.play(scenes, transition=True, why=("prodarts", "last night's darts", "prodarts", self.ctx.prodarts.info().get("say", "")))
        return True

    # ---- quiet scenes (W50, quiet.py)
    def _quiet_fits(self) -> bool:
        return self.display.width >= 128 and self.screen_on() and self._period() != "ember" and self.ctx.profiles.current() != "night"

    def _quiet_due(self) -> bool:
        return self._quiet_fits() and self.quiet.due()

    def _quiet_spot(self) -> bool:
        """Now and then: one scene between two boards."""
        if self.wake.is_set() or not self._quiet_due():
            return False
        from .quiet import SHORT
        self._quiet_play(self.quiet.next(), SHORT, lambda: self.quiet.calm)
        return True

    def _quiet_play(self, key: str, seconds, still):
        from .quiet import NAMES
        try:
            scene = self.quiet.scene(key, seconds, still)
        except Exception as e:
            fault(log, "quiet scene %s" % key, e)
            return
        self.current = "quiet scene: " + NAMES[key]
        self._now = ("quiet", None)                       # (no snow, mascot or corner over it)
        self.play([scene], transition=True, why=("quiet", NAMES[key], "quiet:" + key, "nothing on" if seconds else "picked on the phone"))

    def _quiet_picked(self) -> bool:
        """One that's been left on for the evening: until ten minutes before your team kicks off, and again afterwards."""
        q = self.quiet
        if not self._quiet_waiting():
            return False
        if q.now() >= q.picked["until"]:
            q.stop()
            return False
        key, asked = q.picked["scene"], [time.monotonic()]

        def still() -> bool:
            if q.picked is None or q.picked["scene"] != key:
                return False
            if time.monotonic() - asked[0] < 5.0:
                return True
            asked[0] = time.monotonic()                   # (your games are looked up every five seconds, not twice a second)
            return not self._yours_on()
        self.skip = False
        self.wake.clear()
        self._celebrate()
        if self._message:
            self._show_message()
        self._quiet_play(key, 600.0, still)
        for k in ("warnings", "bins", "radar"):           # what the house still needs to know
            try:
                if not self.wake.is_set() and getattr(self, "_%s_due" % k)():
                    getattr(self, "_%s_spot" % k)()
            except Exception as e:
                fault(log, "%s spot" % k, e)
        return True

    def _quiet_waiting(self) -> bool:
        q = getattr(self, "quiet", None)
        return q is not None and q.picked is not None and self.display.width >= 128 and self.screen_on() and not self._yours_on()

    def _yours_on(self) -> bool:
        """Your team's on, or about to be (ten minutes), or its full-time show is due."""
        if self._fav_playing():
            return True
        try:
            hit = self.ctx.matchday.current()
        except Exception:
            return False
        if not hit:
            return False
        start = getattr(hit[1].game, "start", None)
        return hit[0] != "pre" or (start is not None and (start - self.ctx.clock.now()).total_seconds() <= 600)

    def _quiet_late(self) -> bool:
        """Late on, with nothing left to play: a couple of minutes of a scene, then the clock and Coming up, and round again."""
        q = self.quiet
        if not self._quiet_fits() or not q.settled():
            return False
        from .quiet import LONG
        self.skip = False
        self.wake.clear()
        self._celebrate()
        if self._message:
            self._show_message()
        self._quiet_play(q.next(), LONG, q.settled)
        for b in [b for b in self.boards if getattr(b, "kind", "") in ("clock", "countdown", "fixtures") and b.enabled]:
            if self.wake.is_set() or self.stopping or self._interrupt() or not q.settled():
                break
            if not b.active() or not self.ctx.profiles.allows(b):
                continue
            scenes = b.safe_scenes()
            if scenes:
                self.current = b.name
                self._now = ("board", b)
                self.play(scenes, transition=True, why=("rotation", b.name, b.name, "between quiet scenes", getattr(b, "data_age", None)))
        if not self.wake.is_set():
            self._between("")
        return True

    # ---- on this day in sport (W65, onthisday.py)
    def _onthisday_due(self) -> bool:
        o = getattr(self.ctx, "onthisday", None)
        return o is not None and self.screen_on() and self._period() == "day" and o.due(time.monotonic())

    def _onthisday_spot(self) -> bool:
        if self.wake.is_set() or not self._onthisday_due():
            return False
        from .bins import Frames
        try:
            seq = self.ctx.onthisday.next_frames(self.display.width, self.display.height)
        except Exception as e:
            fault(log, "on this day", e)
            return False
        if not seq:
            return False
        self.current = "on this day"
        self.play([Frames(seq)], transition=True, why=("onthisday", "on this day", "onthisday", "wikipedia"))
        return True

    # ---- bin night (W59, bins.py)
    def _bins_due(self) -> bool:
        b = getattr(self.ctx, "bins", None)
        if b is None or not b.enabled or not self.screen_on() or self._period() == "ember":
            return False
        return b.spot_due(self.ctx.clock.local(self.ctx.clock.now()), time.monotonic())

    def _bins_spot(self) -> bool:
        if self.wake.is_set() or not self._bins_due():
            return False
        from . import bins
        b = self.ctx.bins
        due = b.due(self.ctx.clock.local(self.ctx.clock.now()))
        if due is None:
            return False
        try:
            seq = bins.frames(due[0], due[1], due[2], b.out_by, self.display.width, self.display.height)
        except Exception as e:
            fault(log, "bins card", e)
            return False
        b.shown(time.monotonic())
        names = " + ".join(x.name.lower() for x in due[2])
        self.current = "bins " + due[0]
        self.play([bins.Frames(seq)], transition=True, why=("bins", names, "bins:" + due[1].isoformat(), due[0]))
        return True

    def _paused_due(self) -> bool:
        """Premium updates paused (membership.py): the reminder is due, and nothing it would interrupt is on."""
        from . import membership
        if self.ctx.spoiler() or getattr(self, "_celebrating", False) or not self.screen_on():
            return False
        if not membership.reminder_due(self.ctx.clock.local(self.ctx.clock.now()).hour):
            return False
        return not self._fav_playing()

    def _paused_spot(self) -> bool:
        if self.wake.is_set() or not self._paused_due():
            return False
        from . import membership
        from .scenes import Static
        try:
            sc = Static(membership.card(self.display.width, self.display.height), membership.CARD_TIME)
        except Exception as e:
            fault(log, "paused card", e)
            return False
        membership.shown()
        self.play([sc], transition=True, why=("paused", "premium updates paused", "premium", "between boards"))
        return True

    # ---- the half-time board (W48, premium halftime.py)
    HT_LOOK_EVERY = 60.0         # seconds between looks at the leagues' games
    FT_WINDOW = 30 * 60.0        # the full-time board: within half an hour of a round finishing

    def _halftime_on(self):
        from . import premium
        if not self.cfg.get("halfTimeBoard", False) or self.ctx.spoiler():
            return None
        return premium.module("halftime")

    def _halftime_games(self) -> dict:
        """{"ht": [...], "ft": [...], "mine_ht": bool}: games in the football and rugby leagues on your
        boards at half time, and the last round (games that kicked off together today, two or more)
        if it has all finished - never your own games, nor any the spoiler rules would give away.
        Worked out at most once a minute."""
        now = time.monotonic()
        held = self.__dict__.get("_ht_held")
        if held and now - held[0] < self.HT_LOOK_EVERY:
            return held[1]
        from .cards import is_half_time
        mine = list(getattr(self, "_mine", []) or [])
        ht, rounds, seen, mine_ht = [], {}, set(), False
        today = self.ctx.clock.local(self.ctx.clock.now()).date()
        for b in self.boards:
            lg = getattr(b, "lg", None)
            if getattr(b, "kind", "") != "league" or not b.enabled or lg is None or lg.sport not in ("soccer", "rugby"):
                continue
            try:
                sb = b._scoreboard()
            except Exception as e:
                fault(log, "half-time board %s" % b.name, e)
                continue
            if not sb.ok:
                continue
            rec = getattr(self.ctx, "recording", None)
            if rec is not None and rec.hides_league(b.key):
                continue
            for g in sb.games:
                if g.id in seen or g.start is None:
                    continue
                seen.add(g.id)
                yours = g.involves(mine + list(getattr(b, "favs", []) or []))
                if yours:
                    mine_ht = mine_ht or (g.state == "in" and is_half_time(g))
                    continue
                if getattr(g, "hidden", False) or b.spoils(g):
                    continue
                left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
                row = {"id": g.id, "start": g.start, "home": left.short_name or left.abbr, "away": right.short_name or right.abbr,
                       "hs": left.score or "0", "as": right.score or "0", "state": g.state}
                if g.state == "in" and is_half_time(g):
                    ht.append(row)
                if self.ctx.clock.local(g.start).date() == today:
                    rounds.setdefault(g.start, []).append(row)
        ht.sort(key=lambda r: (r["start"], r["home"]))
        ft = []
        done = [k for k, rs in rounds.items() if len(rs) >= 2 and all(r["state"] == "post" for r in rs)]
        if done:
            last = max(done)
            seen_at = self.__dict__.setdefault("_ft_seen", {})
            first = seen_at.setdefault(last, now)
            if now - first <= self.FT_WINDOW and last not in self.__dict__.setdefault("_ft_shown", set()):
                ft = [dict(r, key=last) for r in sorted(rounds[last], key=lambda r: r["home"])]
        out = {"ht": ht, "ft": ft, "mine_ht": mine_ht}
        self.__dict__["_ht_held"] = (now, out)
        return out

    def _halftime_due(self, own: bool = False) -> bool:
        if self._halftime_on() is None or getattr(self, "_celebrating", False) or not self.screen_on():
            return False
        got = self._halftime_games()
        new_ht = [r for r in got["ht"] if r["id"] not in self.__dict__.get("_ht_shown", set())]
        if own:
            return got["mine_ht"] and bool(new_ht)
        return len(got["ht"]) >= 2 and bool(new_ht) or bool(got["ft"])

    def _halftime_spot(self, own: bool = False) -> bool:
        """The half-time board between boards (two or more other games at half time), after your own
        half-time card (one or more), and the full-time board once per round. Once per half-time spell."""
        try:
            if self.wake.is_set() or not self._halftime_due(own):
                return False
            mod = self._halftime_on()
            got = self._halftime_games()
            W, H = self.display.width, self.display.height
            shown = self.__dict__.setdefault("_ht_shown", set())
            if (own or len(got["ht"]) >= 2) and any(r["id"] not in shown for r in got["ht"]):
                rows, full = got["ht"], False
                shown.update(r["id"] for r in rows)
            elif got["ft"] and not own:
                rows, full = got["ft"], True
                self.__dict__.setdefault("_ft_shown", set()).add(rows[0]["key"])
            else:
                return False
            scenes = mod.scenes(rows, full, W, H)
        except Exception as e:
            log.warning("half-time board: %s", e)
            return False
        if not scenes:
            return False
        what = "full-time scores" if full else "half-time scores"
        was = (self.current, getattr(self, "_now", None))
        self.current = what
        self._now = ("halftime", None)       # (its own paint in every retro look)
        try:
            self.play(scenes, transition=True, why=("between", what, "halftime",
                                                    "after your half-time card" if own else "between boards"))
        finally:
            if own:
                self.current, self._now = was
        return True

    def _league_board(self, key: str):
        """The league board for a competition, if it's on."""
        return next((b for b in self.boards if getattr(b, "kind", "") == "league" and b.key == key
                     and getattr(b, "enabled", True)), None)

    def _director_break(self) -> bool:
        """The break from your game, Director v2: the best two or three other live games,
        at most a minute (and at most a third of the time just spent on your game).
        Returns False when there was nothing worth a break."""
        from .director import BREAK_MAX, BREAK_SHARE
        from . import cards
        from .scenes import Static
        d = self.ctx.director
        cap = min(BREAK_MAX, self.sticky_delay * BREAK_SHARE) if self.sticky_delay else BREAK_MAX
        try:
            picks = d.break_games(cap)
        except Exception as e:
            log.warning("break: %s", e)
            return False
        shown = False
        self.current = "other live scores"
        for r, secs in picks:
            if self.wake.is_set() or self.stopping:
                break
            board = self._league_board(r.key)
            if board is None:
                continue
            g = r.game

            def make(board=board, g=g, secs=secs):
                board._scoreboard()
                return [Static(cards.score_card(board, g), secs)]
            try:
                scenes = board.fresh(make, " (break)")
            except Exception as e:
                fault(log, "break %s" % board.name, e)
                continue
            d.shown(g, secs, "break", r)
            shown = True
            self.play(scenes, transition=True,
                      why=("other_live", "%s v %s (%s)" % (g.home.abbr, g.away.abbr, board.lg.short),
                           "game:" + str(g.id), "break from your game: " + r.label, getattr(board, "data_age", 0)))
        return shown

    def _programme_spot(self):
        """The Programme between boards (audit P2.2): TODAY, TONIGHT or THIS WEEKEND, every
        30 minutes inside its window, where the mode allows it (not Night, Work)."""
        pg = self.ctx.programme

        class _Kind:
            kind = name = key = "programme"
        if pg is None or not pg.enabled or self.wake.is_set() or not self.ctx.profiles.allows(_Kind()):
            return False
        try:
            kind = pg.due()
            scenes, picks = pg.scenes(kind) if kind else ([], [])
        except Exception as e:
            log.warning("programme: %s", e)
            return False
        if not scenes:
            return False
        from .programme import FRAME_TIME, TITLES
        pg.shown(kind, picks)
        d = self.ctx.director
        for p in picks:
            d.shown(p.game, FRAME_TIME, "programme", p.rated)
        d.note("programme: %s, %d game%s" % (TITLES[kind], len(picks), "" if len(picks) == 1 else "s"))
        self.current = "programme: " + TITLES[kind].lower()
        self.play(scenes, transition=True, why=("programme", TITLES[kind].title(), "programme:" + kind,
                                                "%d games" % len(picks)))
        return True

    # ------------------------------------------------------------- While You Were Out (audit P2.3)
    def hello(self, who: str, test: bool = False) -> dict:
        """A phone came home (POST /api/hello): the recap of what it missed, straight away.
        `test`: as if you'd been out since 08:00 today (Setup › Phones › Test arrival)."""
        wo = self.ctx.whileout
        if wo is None:
            return {"ok": True, "shown": False, "why": "While You Were Out is part of Premium"}
        if not wo.enabled and not test:
            return {"ok": True, "shown": False, "why": "While You Were Out is switched off"}
        if test:
            who = wo.name(who)
            local = self.ctx.clock.local(self.ctx.clock.now())
            since = local.replace(hour=8, minute=0, second=0, microsecond=0).timestamp()
            if since > time.time() - 3600:
                since = time.time() - 12 * 3600
            why = ""
        else:
            got = wo.arrive(who)                    # (a pack from before 24 Dec 2026 has the FPL points in the middle)
            since, why = got[0], got[-1]
            who = wo.name(who)
        if since is None:
            wo.note_last(who, "arrived: no recap (%s)" % why)
            return {"ok": True, "shown": False, "why": why}
        if not test and (self._period() == "ember" or self.ctx.profiles.current() == "night"):
            wo.note_last(who, "arrived at night: no recap (the morning after covers big wins)")
            return {"ok": True, "shown": False, "why": "night"}
        if self._now and self._now[0] == "live" or self._fav_playing():
            wo.note_last(who, "arrived during your game: the live card instead")
            return {"ok": True, "shown": False, "why": "your game is on"}
        scenes = wo.scenes(since, W=self.display.width, H=self.display.height)
        if not scenes:
            wo.note_last(who, "arrived: nothing missed")
            return {"ok": True, "shown": False, "why": "nothing missed"}
        from .boards.sports import _Chain
        self.show_scene(_Chain(scenes), "while you were out", "whileout")   # (cuts in within a quarter second)
        self.ctx.director.note("while you were out: %s, %d frames" % (who, len(scenes)))
        wo.note_last(who, ("test: " if test else "arrived: ") + "recap shown (%d frame%s)" % (
            len(scenes), "" if len(scenes) == 1 else "s"))
        return {"ok": True, "shown": True, "frames": len(scenes)}

    def bye(self, who: str) -> dict:
        if self.ctx.whileout is None:
            return {"ok": True, "who": who, "why": "While You Were Out is part of Premium"}
        r = self.ctx.whileout.bye(who)
        self.ctx.whileout.note_last(r["who"], "left")
        return r

    # ---- while you slept (W80, the pack's slept.py)
    def _slept_due(self) -> bool:
        sl, md = getattr(self.ctx, "slept", None), self.ctx.matchday
        if sl is None or not getattr(md, "slept", False) or self.display.width < 128 or not self.screen_on() \
                or self._period() == "ember" or self.ctx.profiles.current() == "night":
            return False
        night = (self.cfg.get("display") or {}).get("nightBrightness") not in (None, "")
        if night and self._period() != "day":
            return False                                 # Night mode isn't over
        now = md.current()
        return not (now and now[0] == "live") and sl.due(self.display.width, self.display.height, night)

    def _slept_spot(self) -> bool:
        if self.wake.is_set() or not self._slept_due():
            return False
        scenes = self.ctx.slept.take("night")
        if not scenes:
            return False
        self.current = "while you slept"
        self.play(scenes, transition=True, why=("slept", "while you slept", "slept", "the night's over"))
        return True

    def opened(self) -> None:
        """The control page has been opened: the first time in a morning, last night's results go straight up."""
        sl, md = getattr(self.ctx, "slept", None), self.ctx.matchday
        if sl is None or not getattr(md, "slept", False) or self.display.width < 128 or not sl.morning() \
                or not self.screen_on() or self.__dict__.get("_opening"):
            return
        now = md.current()
        if now and now[0] == "live":
            return
        self.__dict__["_opening"] = True

        def go():
            try:
                scenes = sl.opened(self.display.width, self.display.height)
                if scenes:
                    from .boards.sports import _Chain
                    self.show_scene(_Chain(scenes), "while you slept", "slept")
            except Exception as e:
                log.warning("while you slept: %s", e)
            finally:
                self.__dict__["_opening"] = False
        threading.Thread(target=go, name="opened", daemon=True).start()

    def _morning_spot(self):
        """The morning after a big win (audit P2.3): once Night is over, again 90 minutes later."""
        wo = self.ctx.whileout
        if wo is None:
            return False

        class _Kind:
            kind = name = key = "morning"
        if self.wake.is_set() or self._period() == "ember" or self.ctx.profiles.current() == "night":
            return False
        try:
            e = wo.morning_due()
            scenes = wo.morning_scenes(e, self.display.width, self.display.height) if e else []
        except Exception as ex:
            log.warning("morning after: %s", ex)
            return False
        if not scenes:
            return False
        wo.morning_shown(e)
        g = "%s v %s" % (e["home"]["abbr"], e["away"]["abbr"])
        self.current = "the morning after"
        self.play(scenes, transition=True, why=("morning", g, "morning:" + e["id"], e.get("why", "")))
        return True

    def _almanac_spot(self):
        """An Almanac moment between boards (each at most every couple of hours, 08:30-23:00)."""
        al = self.ctx.almanac
        if al is None:
            return False

        class _Kind:
            kind = name = key = "almanac"
        if not al.enabled or self.wake.is_set() or not self.ctx.profiles.allows(_Kind()):
            return False
        try:
            m = al.spot(self.ctx.spoiler())
        except Exception as e:
            fault(log, "almanac spot", e)
            return False
        if m is None:
            return False
        from .almanac import almanac_scenes
        self.current = "almanac: " + m.title.lower()
        al.shown(m)
        self.play(almanac_scenes(m, self.ctx.width, self.ctx.height), transition=True,
                  why=("almanac", m.title, "almanac:" + str(getattr(m, "key", m.title)), getattr(m, "kind", "")))
        return True

    def _party_spot(self):
        """The watch-party predictor between boards: the code and the predictions before
        kick-off, the leaderboard at half time, the winner at full time (party.py)."""
        p = getattr(self.ctx, "party", None)
        if p is None or self.wake.is_set():
            return False
        try:
            scenes = p.scenes_now(self.ctx.width, self.ctx.height, getattr(self.ctx, "full_size", None))
        except Exception as e:
            log.warning("watch party: %s", e)
            return False
        if scenes:
            self.current = "watch party"
            self.play(scenes, transition=True, why=("party", "watch party", "party", "between boards"))
            return True
        pr = getattr(self.ctx, "predictions", None)     # the prediction league's half-time card
        try:
            scenes = pr.scenes_now(self.ctx.width, self.ctx.height) if pr is not None else []
        except Exception as e:
            log.warning("prediction league: %s", e)
            return False
        if scenes:
            self.current = "prediction league"
            self.play(scenes, transition=True, why=("predictions", "prediction league", "predictions:ht",
                                                    "half time"))
            return True
        return False

    def show_party(self) -> bool:
        """'Show it now' from the Board page."""
        p = getattr(self.ctx, "party", None)
        scenes = p.scenes_now(self.ctx.width, self.ctx.height, getattr(self.ctx, "full_size", None), force=True) \
            if p is not None else []
        if not scenes:
            return False
        from .boards.sports import _Chain
        self.show_scene(_Chain(scenes), "watch party")
        return True

    def _banner_on(self) -> bool:
        if self._clean or self._room_quiet():
            return False
        if self._now and self._now[0] == "live" and self.ctx.director.on() \
                and self.ctx.alerts.during_yours == "corner":
            al = self.ctx.alerts
            if any(not a.mine for a in al.queue) or (al._now and not al._now["a"].mine):
                al.clear(keep_mine=True)      # the Director: a corner bug, not a banner across your game...
            if not (al.queue or al._now):
                return False                  # ...but NO GOAL / NO TRY about your own game still shows (P1.5)
        return (not self._celebrating and self.current not in ("message", "preview")
                and self.ctx.alerts.active())

    def _celebrate(self):
        """Play any queued score celebrations right now."""
        if self._celebrating:
            return
        self._celebrating = True
        try:
            while self.ctx.celebrations.pending() and not self.stopping and not self.wake.is_set():
                try:
                    scenes = self.ctx.celebrations.pop_scenes()
                except Exception:
                    self._problem("a celebration", mark=True)    # (it has left the queue: the next one may be fine)
                    continue
                if not scenes:
                    break
                previous, self.current = self.current, "celebration!"
                takeover = getattr(self.display, "set_takeover", None)
                if takeover:
                    takeover(True)               # bigger panels: the celebration fills it all
                played = list(self.ctx.celebrations.played)
                scenes, kept = self._keep_clip(scenes)
                self._grow_corner()
                try:
                    self.play(scenes, why=("celebration", "celebration", "", "your team scored or won"))
                    self._celebrated(played)
                    self._after_celebration(played, kept)
                finally:
                    if takeover:
                        takeover(False)
                self.current = previous
        finally:
            self._celebrating = False
        if self.ctx.occasions is not None and getattr(self.ctx.occasions, "crowned", None):
            self._champions_spot()                   # you've just won something: straight into the reel (W84)

    def _grow_corner(self):
        """Your score was in the corner of another board: it grows into the celebration (W144)."""
        corner = getattr(self, "corner", None)
        if corner is None or not corner.enabled:
            return
        try:
            for img in corner.grow(self.display.last_frame):
                self.display.show(img)
                if self.wake.wait(0.05):
                    return
            corner.grew()
        except Exception:
            self._problem("the score in the corner")

    def _celebrated(self, played):
        """What the celebration has just said is true from here on: the live card comes back with that score, and
        after a win the full-time report is due at once."""
        from . import cards
        self._celebrations += 1
        for ev in played:
            if ev.key:
                cards.settle(str(ev.key[0]), (ev.lscore or "0", ev.rscore or "0"))
        if any(ev.kind == "win" for ev in played):
            self.ctx.matchday.look_again()

    def _watch_list(self):
        """What the live event engine looks after: league boards with your teams,
        alert leagues, and your countdown teams' competitions."""
        ev = self.ctx.events
        ev.favs = list(getattr(self, "_mine", None) or self.ctx.tvsync.favs)
        if self.ctx.guests is not None:
            ev.favs = list(dict.fromkeys(ev.favs + self.ctx.guests.keys()))
        ev.reset_watch()
        for b in self.boards:
            if not b.enabled:
                continue
            if b.kind == "league" and (getattr(b, "favs", None) or getattr(b, "six", False)
                                       or getattr(b, "world_cup", False)):
                ev.watch(b.key, b.lg, "board")              # (Six Nations / World Cup: your national team, TV Sync)
            elif b.kind == "countdown":
                for key, lg in getattr(b, "leagues", []):
                    ev.watch(key, lg, "countdown")
        for key, lg in self.ctx.alerts.leagues if self.ctx.alerts.enabled else []:
            ev.watch(key, lg, "alerts")
        self._watch_tv_games()

    def _watch_tv_games(self):
        """TV Sync v2: the competitions of games you marked "Also delay" and the watch-party game,
        so they're read at the watched pace."""
        from .leagues import LEAGUES
        ev = self.ctx.events
        keys = [m.get("key") for m in self.ctx.tvsync.marked.values()]
        st = getattr(self.ctx.party, "state", None)
        if isinstance(st, dict):
            keys.append(st.get("key"))
        for key in keys:
            lg = LEAGUES.get(str(key or ""))
            if lg is not None:
                ev.watch(key, lg, "tv sync")
        if not getattr(self, "_alerts_subscribed", False):
            ev.subscribe(self.ctx.alerts.on_event, ("score", "final", "ruled_out"))
            self._alerts_subscribed = True

    def _watch_favourites(self):
        """The live event engine's poller: each competition at its own pace (10 s
        during your games, 30 s for other live games, 10 minutes when quiet)."""
        last_forget = time.monotonic()
        last_fpl = 0.0
        while not self.stopping:
            self.poller_beat = time.monotonic()          # (the watchdog checks this thread is still going)
            try:
                last_forget, last_fpl = self._watch_once(last_forget, last_fpl)
            except Exception as e:
                # nothing in here may end this thread: without it there are no live scores, celebrations,
                # alerts or recordings, and the display would carry on as if all was well
                log.warning("live events: %s: %s", type(e).__name__, e, exc_info=True)
            try:
                wait = max(1.0, min(5.0, float(self.ctx.events.due())))
            except Exception:
                wait = 5.0
            time.sleep(wait)

    def _watch_once(self, last_forget: float, last_fpl: float):
        """One round of the poller's work."""
        try:
            self.ctx.kickoffs.save()
        except Exception as e:
            fault(log, "kick-offs", e)
        try:
            from . import membership
            membership.tick(lambda: self.cfg)        # the daily look at the Premium membership
        except Exception as e:
            fault(log, "membership", e)
        try:
            self._cupdraw_tick()                     # the cup draw (W153): a background look at your cups
        except Exception as e:
            fault(log, "cup draw", e)
        try:
            self._road_tick()                        # the road to the Prem final (W82)
        except Exception as e:
            fault(log, "road to the final", e)
        try:
            self._extras_tick()                      # late scorers' stickers, breaking news (W89, W160)
        except Exception as e:
            fault(log, "match extras", e)
        try:
            self._playoffs_tick()                    # the NBA and NHL playoffs (W74-W79)
        except Exception as e:
            fault(log, "playoffs", e)
        if self.screen_on():
            try:
                self._lines_tick()                   # a promotion or relegation line flips (W87)
            except Exception as e:
                fault(log, "zone lines", e)
            try:
                self._new_year()
            except Exception as e:
                fault(log, "new year", e)
            try:
                self._lights_out()                   # F1 lights out (W101)
            except Exception as e:
                fault(log, "lights out", e)
            try:
                hl = premium.module("highlights")    # your highlights show, at night (release 2)
                if hl is not None and getattr(self.ctx.matchday, "highlights", False):
                    hl.tick(self)
            except Exception as e:
                log.warning("highlights: %s: %s", type(e).__name__, e)
            try:
                self.ctx.events.poll()
            except Exception as e:
                log.warning("events: %s", e)
            try:
                self.ctx.recorder.poll()                     # record your games' feeds (audit P0.2)
            except Exception as e:
                fault(log, "recorder", e)
            for name in ("wxwarn", "onthisday"):              # warnings and floods (W57), on this day (W65)
                try:
                    getattr(self.ctx, name).tick()
                except Exception as e:
                    fault(log, name, e)
            for name, what in (("rain radar", getattr(self.ctx, "radar", None)), ("last night's darts", getattr(self.ctx, "prodarts", None)), ("quiet scenes", getattr(self, "quiet", None))):
                if what is not None:
                    try:
                        what.tick()                          # (W119 and W50)
                    except Exception as e:
                        fault(log, name, e)
            for b in list(self.boards):                      # your calendar: fetch and remind (W59)
                if getattr(b, "kind", "") == "calendar" and b.enabled:
                    try:
                        b.tick()
                    except Exception as e:
                        fault(log, "calendar", e)
            try:
                self._call_tick()                            # your meetings (W61): after the calendars have been read
            except Exception as e:
                fault(log, "on a call", e)
            if time.monotonic() - last_fpl >= 60:            # FPL points as they come in
                last_fpl = time.monotonic()
                for b in list(self.boards):
                    if getattr(b, "kind", "") == "fpl":
                        try:
                            b.check_live()
                        except Exception as e:
                            fault(log, "fpl live", e)
            try:
                if self.ctx.almanac is not None:
                    self.ctx.almanac.catch_up()                   # the last few months, a day at a time
            except Exception as e:
                fault(log, "almanac catch-up", e)
            try:
                self.ctx.results.step()                       # tables worked out from results (audit P0.7)
            except Exception as e:
                fault(log, "results", e)
        if time.monotonic() - last_forget > 3600:
            last_forget = time.monotonic()
            self.ctx.events.forget()
            try:
                from . import tidy
                tidy.run(self)                       # the small per-game memories, kept small
            except Exception as e:
                fault(log, "tidy", e)
            if self.ctx.almanac is not None:
                self.ctx.almanac.prune()
        return last_forget, last_fpl

    def _prefetch(self, *boards):
        """Get these boards' data in the background, ready for their turns."""
        boards = [b for b in boards if b is not None]
        if not boards:
            return None

        def run():
            for board in boards:
                try:
                    board.prefetch()
                except Exception as e:
                    log.warning("prefetch %s: %s", board.name, e)

        t = threading.Thread(target=run, daemon=True, name="prefetch")
        t.start()
        return t

    def _coming(self, rotation: list, idx: int) -> list:
        """The boards to get ready while this one is up: the next, and the ones after it for as long as the one before
        might not show. (It was the next one only, so golf, F1 and stocks, which follow boards that often have nothing
        to show, came up with their last turn's data, marked 20 minutes old: the owner's log, 25 Dec 2026.)"""
        out = []
        for b in rotation[idx + 1:] + rotation[:idx]:
            if not b.enabled:
                continue
            out.append(b)
            if len(out) >= COMING_MOST or not (b.name in self._passed or getattr(b, "kind", "") == "league"):
                break                         # (a league board can be left out by the Director any time round)
        return out

    def _sticky_boards(self):
        return [b for b in self.boards if getattr(b, "fav_sticky", False)]

    def _sticky(self):
        """Your live game's scenes, marked if ESPN's data stopped coming (audit P0.4)."""
        out = []
        self._sticky_age = 0
        if self.ctx.spoiler():
            return out
        for b in self._sticky_boards():
            try:
                out.extend(b.fresh(b.sticky_scenes, " (your live game)"))
                self._sticky_age = max(self._sticky_age, getattr(b, "data_age", 0) or 0)
            except Exception as e:
                log.warning("sticky %s: %s", b.name, e)
        return out

    # ---- your game at half time: its story once, then your boards (Premium, story.py)
    BREAK_EVERY = 180.0          # the score and the second-half countdown come back this often

    def _break(self):
        """(Fixture, seconds into the break) while your team's game is at half time and the story is told
        once, else None - also when another of your teams is playing on, or the score is hidden."""
        md = getattr(self.ctx, "matchday", None)
        if md is None or not getattr(md, "tell_once", False) or not md.live_card or self.ctx.spoiler() \
                or not getattr(md, "arc", None) or not md.arc.on():
            return None
        from .cards import is_half_time
        from .matchday import Fixture
        hit = None
        for b in self._sticky_boards():
            for g in b.fav_live():
                if g.state != "in" or not is_half_time(g) or b.hide_fav or getattr(g, "hidden", False) \
                        or b.lg.sport not in ("soccer", "rugby", "football", "basketball"):
                    return None
                hit = hit or (b, g)
        if hit is None:
            return None
        b, g = hit
        team = next((f for f in b.live_favs if g.home.matches(f)), None) or \
            next((f for f in b.live_favs if g.away.matches(f)), "")
        cd = next((x for x in getattr(self.ctx, "countdowns", []) or [] if x.team and g.involves([x.team])), None)
        fx = Fixture(g, b.key, b.lg, team, cd)
        return fx, time.monotonic() - self._break_state(g)["began"]

    def _break_state(self, g) -> dict:
        """What's been shown this half time. The board notes when it began; started during one, it works it
        out from the kick-off."""
        held = self.__dict__.setdefault("_breaks", {})
        st = held.get(g.id)
        if st is None:
            now, gone = time.monotonic(), 0.0
            if g.id not in self.ctx.matchday._was_live and g.start is not None:
                played = (self.ctx.clock.now() - g.start).total_seconds()
                gone = max(0.0, min(840.0, played - 48 * 60)) if played < 70 * 60 else 0.0
            if len(held) > 8:
                held.clear()
            st = held[g.id] = {"began": now - gone, "told": False, "last": -1e9}
        return st

    def _break_due(self, fx) -> bool:
        st = self._break_state(fx.game)
        return not st["told"] or time.monotonic() - st["last"] >= self.BREAK_EVERY

    def _break_round(self, fx, since: float) -> bool:
        """The story of the half, or the score and the countdown; then the rotation carries on."""
        st = self._break_state(fx.game)
        if not self._break_due(fx):
            return False
        scenes = self.ctx.matchday.half_time(fx, since, st["told"])
        first, st["told"], st["last"] = not st["told"], True, time.monotonic()
        if not scenes:
            return False
        self.current = "half time"
        self._now = ("live", None)
        self.skip = False
        self.wake.clear()
        for i, sc in enumerate(scenes):
            if self.stopping or not self.screen_on() or self._interrupt() or self._break() is None:
                break                            # (the second half: straight back to the game)
            self._celebrate()
            self.play([sc], transition=(i == 0), why=("live", "half time", "live", "your game at half time",
                                                      getattr(self, "_sticky_age", 0)))
            if self.wake.is_set():
                break
        else:
            self._party_spot()
            if first:
                self._halftime_spot(own=True)    # the other half-time scores, after yours (W48)
        self.wake.clear()
        return True

    def _fav_playing(self) -> bool:
        if self.ctx.spoiler():
            return False
        try:
            br = self._break()
        except Exception as e:
            fault(log, "half time", e)
            br = None
        if br is not None:
            return self._break_due(br[0])        # between its visits the panel is your boards'
        for b in self._sticky_boards():
            try:
                if b.fav_live():
                    return True
            except Exception as e:
                log.warning("live check %s: %s", b.name, e)
        return False

    def _live_mode(self) -> bool:
        """A favourite is playing: stay on their game for stickyDelay, then show the
        other live scores once (stickyBreak: live; "one" adds a board of yours) and come back. Returns True if it
        showed anything."""
        br = self._break()
        if br is not None:
            return self._break_round(*br)
        sticky = self._sticky()
        if not sticky:
            return False
        started = time.monotonic()
        while sticky and not self.stopping and self.screen_on():
            if self._interrupt():
                return True
            self.current = "favourite live game"
            self._now = ("live", None)
            self.skip = False
            self.wake.clear()
            seen = self._celebrations
            self._celebrate()
            done = False
            self._half_time_offer()
            if self._break() is not None or self.room_ready():
                return True                  # half time: its story (the next pass), then your boards (or your game)
            for scene in sticky:             # score card, then the match ticker
                if self._celebrations != seen:
                    break                    # made before the goal, or before the final whistle: make them again
                self.play([scene], why=("live", "your live game", "live", "a favourite is playing",
                                        getattr(self, "_sticky_age", 0)))
                self._party_spot()           # the predictor's half-time table
                self._halftime_spot(own=True)  # the other half-time scores, after yours (W48)
                if self.wake.is_set():       # "Next board" pressed: take the break now
                    self.skip = False
                    self.wake.clear()
                    done = True
                    break
                if self.sticky_delay and time.monotonic() - started >= self.sticky_delay:
                    done = True
                    break
            if done:
                break
            if self._maybe_reload():
                return True
            sticky = self._sticky()
        if not sticky or self.stopping or not self.screen_on():
            self.ctx.matchday.look_again()   # game over: straight into its full-time report, won or lost
            return True
        if self.sticky_break_mode == "all":
            self._break_all = True           # one full pass through every board
            return False
        if self.ctx.director.on():
            self._director_break()           # the top two or three other games, a minute at most
            self._own_turn()
            self.wake.clear()
            return True
        self.current = "other live scores"
        for b in list(self.boards):
            if self.wake.is_set() or self.stopping:
                break
            other = getattr(b, "other_live_scenes", None)
            if other is None or not b.enabled:
                continue
            try:
                scenes = b.fresh(other, " (live scores)")
            except Exception as e:
                log.warning("live scores %s: %s", b.name, e)
                continue
            if scenes:
                self.play(scenes, why=("other_live", b.name + " live", b.name + " live",
                                       "break from your game (stickyBreak)", getattr(b, "data_age", 0)))
        self._own_turn()
        self.wake.clear()
        return True

    OWN_TURN = 20.0                          # seconds a board of yours has in a break from your game

    def _own_turn(self) -> bool:
        """stickyBreak: one - after the other live scores, one of your own boards, a different one each break
        (23 Dec 2026). Twenty seconds at most: a longer board carries on from the next page when its turn
        comes round again. Not the board of the game you're watching, nor one the mode in force leaves out."""
        if self.sticky_break_mode != "one" or self.wake.is_set() or self.stopping:
            return False
        own = [b for b in self.boards if not b.show_between]
        turn = self.__dict__.setdefault("_own", {"next": 0, "page": {}})
        for k in range(len(own)):
            i = (turn["next"] + k) % len(own)
            board = own[i]
            try:
                if not board.active() or not self.ctx.profiles.allows(board) or (hasattr(board, "fav_live") and board.fav_live()):
                    continue
                scenes = board.safe_scenes()
            except Exception as e:
                log.warning("a board in the break, %s: %s", board.name, e)
                continue
            if not scenes:
                continue
            turn["next"] = i + 1
            at = turn["page"].get(board.name, 0)
            at = at if at < len(scenes) else 0
            clock = {"left": self.OWN_TURN, "played": 0}
            before = self.current
            self.current = board.name
            self._now = ("board", board)
            cutting = self.__dict__.get("_cutting")
            self.__dict__["_cutting"] = True             # (the break has had its other games)
            try:
                self.play([_Turn(s, clock) for s in scenes[at:]], transition=True,
                          why=("rotation", board.name, board.name, "its turn in the break from your game",
                               getattr(board, "data_age", None)))
            finally:
                self.__dict__["_cutting"] = cutting
                self.current = before
            turn["page"][board.name] = at + clock["played"]
            return True
        return False

    def show_match_day(self, what: str) -> bool:
        """Home's "Show now" on a chapter of match day, or on tonight's highlights."""
        md = getattr(self.ctx, "matchday", None)
        if what == "highlights":
            hl = premium.module("highlights")
            ok = hl is not None and not self.ctx.spoiler() and hl.play(self)
        else:
            arc, hit = getattr(md, "arc", None), md.current() if md is not None else None
            ok = arc is not None and bool(hit) and hit[0] == "pre" and arc.ask(what)
        if ok:
            self._md_retry = 0.0
            self.wake.set()
        return bool(ok)

    def _come_back_to(self, board) -> None:
        """A visit from match day (or half time) breaks the rotation here: carry on from this board after it,
        or the boards at the end would never come round."""
        try:
            self._resume_from = self.boards.index(board)
        except ValueError:
            self._resume_from = None

    def _match_day_due(self) -> bool:
        if self._break_all or time.monotonic() < getattr(self, "_md_retry", 0.0):
            return False
        return self.ctx.matchday.takeover() is not None

    def _match_day(self) -> bool:
        """Match-day show for your team: from a couple of hours before kick-off,
        and for a while after full time. Returns True if it showed anything."""
        if not self._match_day_due():
            return False
        md = self.ctx.matchday
        phase, fx = md.takeover()
        scenes = md.scenes(phase, fx)
        if not scenes:
            self._md_retry = time.monotonic() + 300     # nothing to show (no data): try later
            return False
        label = "match day" if phase == "pre" else "full time"
        keep = [b for b in self.boards if b.enabled and not b.show_between
                and (b.kind.lower() in md.other_boards or b.name.lower() in md.other_boards)]
        for i, item in enumerate(scenes + keep):
            if self.stopping or not self.screen_on() or self._interrupt():
                break
            self._now = ("matchday", None)
            self.skip = False
            self.wake.clear()
            self._celebrate()
            if self._fav_playing():
                return True                  # kick-off: over to the live game
            if self._message:
                self._show_message()
            if isinstance(item, Board):
                if not item.active():
                    continue
                try:
                    if not self.ctx.director.keep_matchday(item):
                        self.ctx.flight.mark("skip", item.name, "the Director: nothing live, nothing new (match day)")
                        continue
                except Exception as e:
                    fault(log, "director", e)
                self.current = item.name + " (" + label + ")"
                sc = item.safe_scenes()
                if sc:
                    self.play(sc, transition=True, why=("matchday", item.name, item.name, label,
                                                        getattr(item, "data_age", None)))
            else:
                self.current = label
                self.play([item], transition=(i == 0), why=("matchday", label, "matchday:%d" % i, label))
            if phase == "pre":
                self._director_spot(matchday=True)   # a big game elsewhere, or one in your competition
            self._party_spot()
            if self._maybe_reload():
                return True
        else:
            if phase == "post":
                self._halftime_spot()            # your report has played: now the other full-time scores
        self.wake.clear()
        return True

    def run_forever(self):
        self.ctx.http.display_thread = threading.current_thread()     # the display never waits on ESPN (net.py)
        if getattr(self, "_watchdog", None) is None and self.cfg.get("watchdog", True):
            from .health import Watchdog
            self._watchdog = Watchdog(self)
            self._watchdog.start()
        if getattr(self, "longrun", None) is None:
            from .longrun import LongRun
            self.longrun = LongRun(self, self.ctx.data_dir)   # the 72-hour run (audit part 1)
            self.longrun.start()
            from .health import GC
            GC.install()                                    # times Python's memory tidy-ups

            def settle():
                # what the board has built up by now (fonts, crests, settings, caches) lives as long
                # as it does: set it aside, so later tidy-ups don't walk through it all each time
                import gc
                gc.collect()
                gc.freeze()
            t = threading.Timer(300, settle)
            t.daemon = True
            t.start()
        if self._watcher is None:
            self._watcher = threading.Thread(target=self._watch_favourites, daemon=True, name="live events")
            self._watcher.start()
        Companions = premium.attr("zones", "Companions")          # (the pack's: bigger panels)
        if getattr(self.display, "slots", None) and getattr(self, "companions", None) is None and Companions:
            self.companions = Companions(self, self.display)
            self.companions.start()
        fails = 0
        while not self.stopping:
            try:
                began, drawn = time.monotonic(), self.heartbeat
                self._pass()
                fails = 0
                if not self.stopping and self.heartbeat == drawn and time.monotonic() - began < 0.05:
                    # a pass that drew nothing and took no time: never go round like that flat out
                    # (a pegged processor, a frozen panel and a log filling the card)
                    self.idle_passes = getattr(self, "idle_passes", 0) + 1
                    if self._sleep(1.0):
                        time.sleep(0.05)              # (asked to move on: still never flat out)
            except Exception:
                # one pass failed somewhere nobody expected (code review, 15 Nov 2026): say so and go
                # round again rather than end the board. If it keeps failing with nothing shown, the
                # watchdog restarts the board after five minutes, as before.
                fails += 1
                self._problem("a pass of the display loop", mark=True)
                self.wake.clear()
                self._sleep(min(30.0, 2.0 * fails))

    def _setup_card(self) -> bool:
        """A new board, until Setup is finished: the set-up card instead of the starter boards - a QR code
        and the address to open on a phone (setupcard.py, 30 Nov 2026). True when it was shown."""
        from . import setupcard
        if not setupcard.needed(self.cfg):
            return False
        self.ctx.alerts.clear()                           # no goal banners over it
        self.current = "set-up card"
        self._now = ("setup", None)
        port = int((self.cfg.get("webUI") or {}).get("port", 8080) or 80)
        self.play([setupcard.SetupCard(setupcard.address(), port)], transition=True,
                  why=("setup", "set-up card", "", "Setup isn't finished yet"))
        return True

    def _pass(self):
        """One pass of the display loop: your live game, the match-day show, or the rotation."""
        self._maybe_reload()
        self._welcome_once()
        self._apply_profile()            # (Match day starts itself before your game: audit P2.2)
        self._apply_brightness()
        if not self.screen_on():
            self.current = "(screen off)"
            self._slept = True
            self.ctx.celebrations.clear()
            self.ctx.alerts.clear()
            self.display.blank()
            self.heartbeat = time.monotonic()
            self.wake.clear()
            tok = self.ctx.flight.begin("screen_off", "screen off")
            self._sleep(15)
            self.ctx.flight.end(tok)
            return
        if self._slept and not self._call_on():  # good morning: this morning's data, not last night's
            self._slept = False
            t = self._prefetch(*self._coming([b for b in self.boards if not b.show_between], -1))
            if t is not None:
                t.join(2.0)
        if self._show_req is not None:
            self._play_requested()
            return
        if self._wifi_round():                   # no Wi-Fi it knows: its hotspot, and getting on to another
            return
        if self._call_round():                   # On a call: over everything, your live game included
            return
        if self._setup_card():
            return
        if self.hold:
            self._hold_round()
            return
        self._tour_once()
        try:
            if self._room_round():               # darts, pool, the arcade, quiz night: until your team plays
                return
        except Exception:
            self._problem("the games room", mark=True)
            self._sleep(2.0)
        # a favourite playing live takes over (see _live_mode)
        try:
            if not self._break_all:
                if self._live_mode():
                    return
                if not self._break_all and self._fav_playing():
                    # your game is on but nothing could be made to show for it (ESPN sent something
                    # the live card can't use): the rotation - the league's score cards have the score -
                    # and another go in half a minute. Without this the rotation broke off for "your
                    # game" at once, every time, and the board span on the spot showing nothing
                    # (code review, 16 Nov 2026)
                    self._live_retry = time.monotonic() + 30.0
        except Exception:
            self._problem("your live game", mark=True)
            self._break_all = True                           # one pass of the rotation (its score cards), then try again
        try:
            if self._quiet_picked():                         # a scene left on for the evening (W50)
                return
        except Exception:
            self._problem("the quiet scene", mark=True)
        try:
            if self._match_day():
                return
        except Exception:
            self._problem("the match-day show", mark=True)
            self._md_retry = time.monotonic() + 60
        if self._period() == "ember":
            self._ember()
            return
        try:
            if self._quiet_late():                           # late on, with nothing left to play (W50)
                return
        except Exception:
            self._problem("the quiet scenes", mark=True)
        rotation = [b for b in self.boards if not b.show_between]
        between = [b for b in self.boards if b.show_between]
        shown_anything = False
        live_every = int(self.cfg.get("liveEvery", 4) or 0)
        since_live = 0
        resume, self._resume_from = self._resume_from, None
        for idx, board in enumerate(rotation):
            if self.stopping or not self.screen_on():
                break
            if resume is not None and self.boards.index(board) < resume:
                continue                  # carrying on after a "Show now"
            if self._interrupt():
                shown_anything = True
                break
            if idx and self._maybe_reload():
                shown_anything = True
                break  # start the rotation again with the new config
            if self.skip:
                self.skip = False
            self.wake.clear()
            self._celebrate()
            if not self._break_all and time.monotonic() >= getattr(self, "_live_retry", 0.0) and self._fav_playing():
                shown_anything = True
                self._come_back_to(board)
                break  # kick-off for a favourite: switch to their game
            if self._match_day_due():
                shown_anything = True
                self._come_back_to(board)
                break  # match day: switch to the match-day show
            self._passed.add(board.name)                 # (until it's shown)
            if not board.active():
                continue
            self._apply_profile()
            if not self.ctx.profiles.allows(board):
                continue                  # not in the profile in force (Work, Night...)
            try:
                if not self.ctx.director.keep_board(board):
                    self.ctx.flight.mark("skip", board.name, "the Director: nothing live, nothing new")
                    continue              # the Director: nothing live, nothing new - every other time
            except Exception as e:
                fault(log, "director", e)
            self._prefetch(*self._coming(rotation, idx))
            for b in between:
                if b.active():            # a board switched off isn't asked for anything (a new board's Spotify)
                    self._prefetch(b)
            self.current = board.name
            self._now = ("board", board)
            self._apply_brightness()
            if self._message:
                self._show_message()
            scenes = board.safe_scenes()
            if scenes:
                shown_anything = True
                self._passed.discard(board.name)
                self.play(scenes, transition=True, why=("rotation", board.name, board.name, "rotation",
                                                        getattr(board, "data_age", None)))
                since_live += 1
                if live_every and since_live >= live_every and self.ctx.smart:
                    since_live = 0
                    self._live_round(skip=board)
                self._between(getattr(board, "key", ""))
            for b in between:
                if self.wake.is_set() or not b.active():
                    continue
                sc = b.safe_scenes()
                if sc:
                    self.current = b.name
                    self._now = ("board", b)
                    self.play(sc, transition=True, why=("between", b.name, b.name, "shown between boards"))
        self._break_all = False
        self.ctx.rotation += 1
        try:
            from . import design as _d
            _d.set_occasion(_d.floodlight() and self.ctx.occasions is not None
                            and self.ctx.occasions.active() is not None)
        except Exception as e:
            fault(log, "occasions", e)
        try:
            from . import design as _d
            _d.set_team_theme(self._team_theme())
        except Exception as e:
            fault(log, "team theme", e)
        if not shown_anything:
            # nothing to show at all (e.g. network down on first boot)
            self.current = "(nothing to show)"
            self.display.blank()
            self.wake.clear()
            self._celebrate()
            tok = self.ctx.flight.begin("idle", "nothing to show")
            self._sleep(10)
            self.ctx.flight.end(tok)

    def _live_round(self, skip=None):
        """smartRotation: games in progress come round more often - every few
        boards, a quick pass over the live scores (favourites have their own mode)."""
        for b in list(self.boards):
            if b is skip or self.wake.is_set() or self.stopping or not b.enabled:
                continue
            other = getattr(b, "other_live_scenes", None)
            if other is None:
                continue
            d = self.ctx.director
            games = []
            if d.on() and hasattr(b, "live_others"):
                try:
                    games = b.live_others()
                except Exception as e:
                    fault(log, "live round %s" % b.name, e)
                if games and all(d.stale(g) for g in games):
                    # the ledger: every game here was shown in the last 10 minutes, by any path,
                    # and nothing has changed since (the guardrail's "nothing repeats without news")
                    self.ctx.flight.mark("skip", b.name + " live", "live round: nothing new since shown")
                    continue
            try:
                scenes = b.fresh(other, " (live round)")
            except Exception as e:
                log.warning("live round %s: %s", b.name, e)
                continue
            if scenes:
                for g in games:
                    d.shown(g, 0.0, "live_round")
                previous, self.current = self.current, b.name + " (live)"
                self.play(scenes, transition=True, why=("live_round", b.name + " live", b.name + " live",
                                                        "live games come round every %s boards"
                                                        % self.cfg.get("liveEvery", 4), getattr(b, "data_age", 0)))
                self.current = previous

    def start_web(self):
        web = self.cfg.get("webUI") or {}
        if not web.get("enabled", True):
            return
        from .web import serve
        port = int(web.get("port", 8080))
        threading.Thread(target=serve, args=(self, port), daemon=True, name="control page").start()
