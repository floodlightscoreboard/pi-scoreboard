# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Scoreboard for any team sport ESPN covers: rugby, football, NFL, NBA..."""
from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta
from typing import Dict, List, Optional, Tuple

from PIL import Image

from .. import datefmt
from .. import compact, design, fonts, premium, render, style

tall = premium.module("tall")          # 128x64 full-height designs (premium: bigger panels)
from ..config import duration
from ..espn import Game, Team
from ..leagues import LEAGUES, League, resolve
from ..matchdetail import ticker_strip
from ..scenes import BoxScroll, HScroll, Scene, Static, StopGo, VScroll, pages
from .base import Board

log = logging.getLogger(__name__)

FORM_COLORS = {"W": render.GREEN, "L": render.RED, "D": render.GREY, "T": render.GREY}


class LeagueBoard(Board):
    kind = "league"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        self.lg: League = resolve(cfg, LEAGUES)
        self.key = str(cfg.get("league", self.lg.espn)).lower()
        self.name = cfg.get("name", self.lg.name)
        self.tight = bool(cfg.get("tightScroll", True))
        self.watch = [str(t) for t in (cfg.get("watchTeams") or ["ALL"])]
        # your teams in this board's sport (a team with no sport counts in all): England (football)
        # isn't picked out on the Six Nations board, nor England (rugby) on the Nations League's
        self.favs = [t if isinstance(t, str) else str(t) for t in (cfg.get("favoriteTeams") or [])
                     if getattr(t, "sport", "") in ("", self.lg.sport)]
        yt = getattr(ctx, "yourteams", None)          # Your teams (P1.3): each team's switches
        self.live_favs = [f for f in self.favs if yt is None or yt.on(f, "live")]
        self.spoiler_favs = [f for f in self.favs if yt is None or yt.on(f, "spoiler")]
        self._hide_cfg = bool(cfg.get("hideFavoriteScore", False))
        self.fav_sticky = bool(cfg.get("favoriteSticky", False))
        self.sticky_delay = duration(cfg.get("stickyDelay"), 0)
        self.sticky_break = str(cfg.get("stickyBreak", "live")).lower()   # live | one | all
        self.show_record = bool(cfg.get("showRecord", True))
        self.show_logo_card = bool(cfg.get("showLeagueLogo", True))
        self.show_not_sched = bool(cfg.get("showNotScheduled", False))
        self.highlight_repeat = int(cfg.get("scoreHighlightRepeat", 3))
        self.gradient = bool(cfg.get("useGradient", True))
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.prev_days = int(cfg.get("previousDays", 0) or 0)
        self.adv_days = int(cfg.get("advanceDays", 0) or 0)
        self.live_only = bool(cfg.get("liveOnly", False))
        self.dynamic = duration(cfg.get("dynamicEnable"), 0)
        self.headlines_cfg = cfg.get("headlines") or {}
        # football: the Golden Boot race and the top scorers with the table (scorers.py, W24)
        self.top_scorers = bool(cfg.get("topScorers", True)) and self.lg.sport == "soccer"
        self.standings_cfg = cfg.get("standings") or {}
        # League card: "auto" = logo if there is one, otherwise the name;
        # "logo", "text", or "both" (logo + name side by side)
        self.card_style = str(cfg.get("leagueCard", "auto")).lower()
        self.logo_url = str(cfg.get("logo") or "")  # optional logo image address
        self._scores: Dict[str, Tuple[str, str]] = {}
        self._highlight: Dict[Tuple[str, str], int] = {}
        self._track_lock = threading.Lock()
        self.pin_style = str(cfg.get("pinStyle", "logo")).lower()   # logo | text (pinned layout)
        # the football tournaments: the Women's World Cup, the Euros and their qualifying (tournament.py, premium, W110 W38)
        tm = premium.module("tournament") if cfg.get("tournamentMode", True) is not False else None
        self.cup = tm.cup_for(self.key, self.lg.espn, ctx.clock.now()) if tm is not None else None
        # only around the tournament (on by default for the Six Nations) - see sixnations.py
        from ..seasonwindow import Season
        self.season_only = bool(cfg.get("seasonOnly", self.key in ("sixnations", "rwc") or self.cup is not None))
        self.season = Season(ctx, self.lg, duration(cfg.get("seasonBefore"),
                                                    (self.cup.before if self.cup is not None else
                                                     60 if self.key == "rwc" else 14) * 86400.0),
                             duration(cfg.get("seasonAfter"), 7 * 86400.0))
        if self.cup is not None:
            self.season.fixed = (self.cup.first, self.cup.last)       # (ESPN goes on giving the last one's dates)
        self.six = bool(cfg.get("sixNationsMode", self.key == "sixnations")) and self.lg.sport == "rugby" \
            and premium.module("sixnations") is not None            # (Six Nations mode: premium)
        # Rugby World Cup mode (strategy step 3.5): pools, the bracket, the overnight recap - see rwc.py
        self.world_cup = bool(cfg.get("worldCupMode", self.key == "rwc")) and self.lg.espn == "164205" \
            and premium.module("rwc") is not None                   # (World Cup mode: premium)
        if self.world_cup:
            from .. import rwc
            self.season.fixed = (rwc.FIRST, rwc.LAST)     # every four years: ESPN's old dates are no guide
        self.six_team = str((cfg.get("sixNations") or {}).get("myTeam") or getattr(ctx, "six_team", "England"))

    def active(self) -> bool:
        if not super().active():
            return False
        if self.season_only and not self.season.on():
            return False                  # out of season: the board stays out of the way
        return True

    def spoils(self, g) -> bool:
        """Hide this game's score: Spoiler mode (or hideFavoriteScore) and one of your teams
        with its Spoiler switch on."""
        return bool(self.hide_fav and self.spoiler_favs and g.involves(self.spoiler_favs))

    @property
    def hide_fav(self) -> bool:
        """hideFavoriteScore in config.yaml, or spoiler mode from the control page."""
        sp = getattr(self.ctx, "spoiler", None)
        return self._hide_cfg or bool(sp and sp())

    # ---------------------------------------------------------------- data
    def _scoreboard(self):
        return self.ctx.espn.scoreboard(self.lg, self.prev_days, self.adv_days)

    def _filter(self, games: List[Game]) -> List[Game]:
        out = []
        now = self.ctx.clock.now()
        watch_all = any(w.upper() == "ALL" for w in self.watch)
        top25 = any(w.upper() == "TOP25" for w in self.watch)
        named = [w for w in self.watch if w.upper() not in ("ALL", "TOP25")]
        for g in games:
            fav = g.involves(self.favs) if self.favs else False
            ok = watch_all or fav or (named and g.involves(named)) or (
                top25 and (g.home.rank or g.away.rank))
            if not ok:
                continue
            if self.live_only and not g.live:
                continue
            if self.dynamic and g.state == "pre" and g.start and g.start - now > timedelta(seconds=self.dynamic):
                continue
            out.append(g)
        return out

    def prefetch(self):
        sb = self._scoreboard()
        size = (self._logo_size(), self.height)
        for g in self._filter(sb.games):
            for t in (g.home, g.away):
                self.ctx.logos.get(t.logo, (size[0], size[0]), self.key, t.abbr, t.id, name=t.name)
        if self.headlines_cfg.get("enabled"):
            self.ctx.espn.headlines(self.lg, int(self.headlines_cfg.get("max", 3)))
        if self.standings_cfg.get("enabled"):
            self.ctx.espn.standings(self.lg)
        if self.top_scorers:
            from ..scorers import scorers
            scorers(self.ctx).refresh(self.lg)

    def _track_scores(self, games: List[Game]):
        """Highlight changed scores, and hand the reading to the live event engine
        (celebrations and alerts fire from its events, once, whoever saw it first)."""
        with self._track_lock:
            for g in games:
                new = (g.home.score, g.away.score)
                old = self._scores.get(g.id)
                if old and g.state != "pre":
                    for side, a, b in (("home", old[0], new[0]), ("away", old[1], new[1])):
                        if a != b and b:
                            self._highlight[(g.id, side)] = self.highlight_repeat
                self._scores[g.id] = new
        ev = getattr(self.ctx, "events", None)
        if ev is not None and games:
            ev.feed(self.key, self.lg, games)

    def check_favourites(self):
        """Look at this league now (the event engine does this on its own schedule)."""
        ev = getattr(self.ctx, "events", None)
        if ev is not None and self.favs and self.active():
            ev.poll_league(self.key, self.lg)

    # -------------------------------------------------------------- scenes
    def scenes(self) -> List[Scene]:
        out = self._league_scenes()
        if self.lg.sport == "football" and self.lg.espn == "nfl":
            sbw = premium.module("superbowl")         # Super Bowl week (premium, Dec 2026)
            if sbw is not None:
                try:
                    out = sbw.week_scenes(self.ctx, self.lg, self.width, self.height) + out
                except Exception as e:
                    log.debug("super bowl week: %s", e)
        md = getattr(self.ctx, "matchday", None)
        if self.lg.sport == "rugby" and getattr(md, "road", False) and design.floodlight() and not self.hide_fav:
            rt = premium.module("roadto")             # the road to Twickenham (premium, W82)
            try:
                out = (rt.board_scenes(self, self.live_table()) if rt is not None else []) + out
            except Exception as e:
                log.debug("road to the final: %s", e)
        if self.lg.sport == "soccer" and getattr(md, "two_legs", False) and design.floodlight() and not self.hide_fav:
            from .. import legs                       # second legs: the aggregate and who's through (W86)
            try:
                out = out + legs.board_scenes(self)
            except Exception as e:
                log.debug("two legs: %s", e)
        if self.lg.sport in ("basketball", "hockey") and getattr(getattr(self.ctx, "matchday", None), "playoffs", False):
            po = premium.module("playoffs")           # the NBA and NHL playoffs (premium, W74-W79)
            if po is not None and not self.hide_fav:
                try:
                    out = out + po.board_scenes(self)
                except Exception as e:
                    log.debug("playoffs: %s", e)
        return out

    def _league_scenes(self) -> List[Scene]:
        if self.six:
            return self._six_scenes()
        from .. import design
        if self.world_cup and design.floodlight() and self.width >= 128:
            return self._rwc_scenes()
        if self.cup is not None and design.floodlight() and self.width >= 128:
            from .. import tournament
            return tournament.scenes(self, self._todays_games() if tournament.begun(self) else [])
        sb = self._scoreboard()
        if not sb.ok:
            return []  # no data (network/ESPN problem) - skip rather than claim "no games"
        games = self._filter(sb.games)
        self._track_scores(games)
        out: List[Scene] = []
        asked = getattr(self, "asked", False)          # Show now: everything the board has
        if not games and getattr(self.ctx, "smart", False) and not asked:
            # smartRotation: nothing on - skip this league, but bring its news and
            # table round every third rotation so they aren't forgotten
            if getattr(self.ctx, "rotation", 0) % 3:
                return []
            for want, make in ((self.headlines_cfg.get("enabled"), lambda: self._headlines_scene(sb.league_logo)),
                               (self.standings_cfg.get("enabled"), self._standings_scene)):
                if want:
                    s = make()
                    if s:
                        out.append(s)
            out += self._scorer_scenes()
            return out
        rec = getattr(self.ctx, "recording", None)
        if any(self.spoils(g) and g.state != "pre" for g in sb.games) or \
                (rec is not None and rec.hides_league(self.key)):
            news, table = False, False        # spoiler / recording: the news and table could give it away
            top = False
        else:
            news, table = self.headlines_cfg.get("enabled"), self.standings_cfg.get("enabled")
            from .base import rotation_opt
            rot = getattr(self.ctx, "rotation", 0)
            ne, te = int(rotation_opt(self.ctx, "newsEvery") or 1), int(rotation_opt(self.ctx, "tablesEvery") or 1)
            news = news and rot % max(1, ne) == 0
            table = table and rot % max(1, te) == (1 % max(1, te))      # tables and news take turns
            top = rot % max(1, te) == (1 % max(1, te)) or asked           # the top scorers come with the table
            if asked:
                news, table = self.headlines_cfg.get("enabled"), self.standings_cfg.get("enabled")
        live = self.live_table() if table is not False and self.standings_cfg.get("enabled") and not (
            any(self.spoils(g) and g.state != "pre" for g in sb.games)) else None
        if live is not None:
            table = True                      # As It Stands: the live table every time round
        occ = self._occasion()
        if occ is not None:
            from ..occasion import occasion_card
            out.append(Static(occasion_card(self.ctx, occ, self.width, self.height), 4.0))   # the day's card
        elif self.show_logo_card and (games or self.show_not_sched):
            out.append(Static(self._league_card(sb.league_logo, games), 2.0))
        if games and compact.on(self.width):                 # one 64x32 panel: a game a frame
            out += compact.games_scenes(self, games, max(2.5, self.scroll_pause))
        elif games and (tall is not None and tall.on(self.ctx)):                    # 128x64: a game a frame, full height
            out += tall.games_scenes(self, games, max(4.0, self.scroll_pause * 1.6))
        elif games and self.layout == "pinned" and self.width >= 96:
            out.append(self._pinned_scene(games, sb.league_logo))
        elif games:
            tiles = [self.draw_game(g) for g in games]
            if self.scroll_mode and self.tight:
                out.append(HScroll(render.hstack(tiles, self.padding, self.height), self.scroll_delay))
            elif self.scroll_mode:
                out.extend(HScroll(t, self.scroll_delay) for t in tiles)
            else:
                out.extend(Static(t, self.board_delay) for t in tiles)
        elif self.show_not_sched:
            out.append(Static(self._message_card("NO GAMES"), 3.0))
        if news:
            s = self._headlines_scene(sb.league_logo)
            if s:
                out.append(s)
        if table:
            s = self._standings_scene(live)
            if s:
                out.append(s)
        if top:
            out += self._scorer_scenes()
        return out

    def _scorer_scenes(self) -> List[Scene]:
        if not self.top_scorers:
            return []
        try:
            from ..scorers import FRAME, scorers
            return [Static(f, FRAME) for f in scorers(self.ctx).frames(self.lg, self.favs, self.width, self.height)]
        except Exception as e:
            log.debug("top scorers %s: %s", self.key, e)
            return []

    def _six_scenes(self) -> List[Scene]:
        """Six Nations: the games, then the title race and the bonus-point table
        (or a countdown before it starts)."""
        from .. import sixnations
        sb = self._scoreboard()
        games = self._filter(sb.games) if sb.ok else []
        self._track_scores(games)
        gs: List[Scene] = []
        if games:
            if self.show_logo_card:
                gs.append(Static(self._league_card(sb.league_logo, games), 2.0))
            if compact.on(self.width):
                gs += compact.games_scenes(self, games, max(2.5, self.scroll_pause))
            elif self.layout == "pinned" and self.width >= 96:
                gs.append(self._pinned_scene(games, sb.league_logo))
            else:
                gs.append(HScroll(render.hstack([self.draw_game(g) for g in games], self.padding, self.height),
                                  self.scroll_delay))
        occ = self._occasion()
        if occ is not None:
            from ..occasion import occasion_card, race_card
            gs = [Static(occasion_card(self.ctx, occ, self.width, self.height), 4.0)] + gs + race_card(occ)
        out = sixnations.scenes(self, gs)
        if self.headlines_cfg.get("enabled") and self.season.phase() != "before" and not self.hide_fav:
            s = self._headlines_scene(sb.league_logo)
            if s:
                out.append(s)
        return out

    def _rwc_scenes(self) -> List[Scene]:
        """Rugby World Cup: the recap, the games, the pools, the bracket (rwc.py)."""
        from .. import rwc
        return rwc.scenes(self, self._todays_games() if rwc.phase(self.ctx) != "before" else [])

    def _todays_games(self) -> List[Scene]:
        """A tournament's games, as any league's are drawn, after the day's card if it's a big one."""
        gs: List[Scene] = []
        sb = self._scoreboard()
        games = self._filter(sb.games) if sb.ok else []
        self._track_scores(games)
        if games:
            if self.layout == "pinned":
                gs.append(self._pinned_scene(games, sb.league_logo))
            else:
                gs.append(HScroll(render.hstack([self.draw_game(g) for g in games], self.padding, self.height),
                                  self.scroll_delay))
        occ = self._occasion()
        if occ is not None:
            from ..occasion import occasion_card
            gs.insert(0, Static(occasion_card(self.ctx, occ, self.width, self.height), 4.0))
        return gs

    def fav_live(self) -> List[Game]:
        """Favourites' games in progress right now."""
        if not (self.fav_sticky and self.live_favs and self.active()):
            return []
        sb = self._scoreboard()
        live = [g for g in sb.games if g.live and g.involves(self.live_favs)]
        self._track_scores(live)
        guests = getattr(self.ctx, "guests", None)
        if live and guests is not None and guests.aside():       # yours is on: a guest's goes in the corner (corner.py)
            live = [g for g in live if guests.theirs(g) is None]
        return live

    def sticky_scenes(self) -> List[Scene]:
        """A favourite's live game: the score card, then the match ticker."""
        out: List[Scene] = []
        md = getattr(self.ctx, "match_detail", None)
        mday = getattr(self.ctx, "matchday", None)
        new_card = mday is not None and mday.live_card and self.width >= 128
        for g in self.fav_live():
            before = len(out)
            hide = self.hide_fav or getattr(g, "hidden", False)          # spoiler mode, or recorded
            summ = {}
            if new_card or (md is not None and md.wants(g) and not hide):
                try:
                    summ = self.ctx.espn.summary(self.lg, g.id, ttl=30)
                except Exception as e:
                    log.debug("summary %s: %s", g.id, e)
            plays = [] if hide else (summ.get("plays") or g.plays)
            tv = getattr(self.ctx, "tvsync", None)
            if tv is not None:
                plays = tv.filter_plays(g, plays)
            tl = getattr(self.ctx, "touchline", None)
            if tl is not None and new_card and not hide:       # the sub board, added time, the crowd (W01/W02/W04)
                try:
                    out.extend(tl.scenes(g, self.lg.sport, summ, self.live_favs, tv, hide, self.width, self.key))
                except Exception as e:
                    log.debug("touchline %s: %s", g.id, e)
            if new_card and not hide and self.lg.sport == "rugby" and getattr(mday, "bin_clock", False):     # W131 (Premium)
                from .. import premium
                sb_ = premium.module("sinbin")
                try:
                    out.extend(sb_.due(mday, g, self.key, self.lg, plays, self.live_favs))
                except Exception as e:
                    log.warning("sin bin %s: %s", g.id, e)
            if new_card and (tall is not None and tall.on(self.ctx)):              # 128x64: your game full height
                out.append(tall.live_scene(self, g, plays, mday, mday.live_time, hide))
            elif new_card:
                card = mday.live_scene(g, self.key, self.lg, plays, self.favs, mday.live_time, hide)
                guests = getattr(self.ctx, "guests", None)
                out.append(card if guests is None else guests.tag(card, g))      # TOM'S TEAM (W164)
                d = getattr(self.ctx, "director", None)
                partner = d.split_partner(g) if d is not None and not hide else None
                if partner is not None:
                    from ..director import split_frame
                    me = d.score_of(g) or d.rate(g, self.key, self.lg)
                    d.note("split screen: " + partner.label)
                    secs = min(8.0, mday.live_time)
                    d.shown(partner.game, secs, "split", partner)
                    out.append(Static(split_frame(self.ctx, me, partner, self.width, self.height), secs))
            if compact.on(self.width):                           # one 64x32 panel: the compact card
                out.append(Static(compact.league_game(self, g), min(self.board_delay, 8.0)))
            elif mday is not None and mday.stats_card and not hide:
                from ..stats import is_half_time, stats_scene
                from .. import ussports
                interval = ussports.clock_text(g, "hockey") if self.lg.sport == "hockey" and g.state == "in" else ""
                if is_half_time(g) or interval.startswith("END"):          # (the NHL: each intermission)
                    sc = stats_scene(g, self.lg, plays, self.width, self.height,
                                     (interval + " · STATS") if interval else "HALF TIME · STATS",
                                     self.scroll_pause, self.scroll_delay)
                    if sc is not None:
                        out.append(sc)
                    if design.floodlight() and self.width >= 128 and mday.pulse and not interval:
                        from ..pulse import for_game
                        from ..cards import match_length
                        pu = for_game(self.ctx, g, self.lg, plays, "HALF TIME", match_length(self.lg.sport) / 2,
                                      self.width, self.height)
                        if pu is not None and (tall is not None and tall.on(self.ctx)):     # the chart, who scored underneath
                            pu = tall.Mapped(pu, lambda im, g=g, plays=plays: tall.pulse_tall(im, g, self.lg, plays))
                        if pu is not None:
                            out.append(pu)
            else:
                out.append(Static(self.draw_game(g), min(self.board_delay, 8.0)))
            from .. import feed, shootout
            et = premium.module("extratime") if self.lg.sport == "rugby" and getattr(mday, "road", False) and not hide \
                else None
            settle = et.scenes(self.ctx, g, self.lg, plays, self.live_favs, self.width, self.height) if et is not None else []
            out.extend(settle)                          # extra time: what settles it, then the kicks (W83)
            if not hide and self.lg.sport == "soccer" and self.width >= 128 and shootout.on(g, plays):
                # a penalty shoot-out: kick by kick, in place of the match feed (code review, 16 Nov 2026)
                out.append(shootout.scene(self.ctx, g, self.lg, plays, self.favs,
                                          max(6.0, md.feed_time if md is not None else 8.0)))
            elif settle:
                pass
            elif md is not None and md.wants(g) and not hide and feed.wanted(self.ctx) and self.width >= 128:
                # the Floodlight match feed (audit P1.1): the last three events, still
                secs = mday._game_secs(g) if mday is not None else None
                fs = feed.live_scene(self.ctx, g, self.lg, plays, self.favs, md.tv_for(self.key, summ),
                                     md.feed_time, secs)
                if fs is not None:
                    out.append(fs)
            elif md is not None and md.wants(g) and not hide:
                live_text = g.clock if "'" in g.clock else (g.detail or g.clock)
                strip = ticker_strip(g, self.lg.short, md.tv_for(self.key, summ), plays,
                                     self.lg.home_first, self.height, live_text.upper())
                out.append(HScroll(strip, md.delay))
            if len(out) == before:
                # nothing for this game (the live card switched off, with the stats card on, outside half
                # time, before the first score): its plain score card - a live game always has something,
                # or the board had nothing to show and went round and round without drawing a frame
                out.append(Static(self.draw_game(g), min(self.board_delay, 8.0)))
        return out

    def live_others(self) -> list:
        """Everyone else's live games in this league, as other_live_scenes shows them."""
        if not self.active():
            return []
        sb = self._scoreboard()
        if not sb.ok:
            return []
        return [g for g in self._filter(sb.games) if g.live and not (self.live_favs and g.involves(self.live_favs))]

    def other_live_scenes(self) -> List[Scene]:
        """Everyone else's live games in this league (for the break from a favourite's game)."""
        if not self.active():
            return []
        sb = self._scoreboard()
        if not sb.ok:
            return []
        games = [g for g in self._filter(sb.games) if g.live and not (self.live_favs and g.involves(self.live_favs))]
        if not games:
            return self._live_table_scenes()       # only your game on: still the table as it stands
        self._track_scores(games)
        out: List[Scene] = []
        if self.show_logo_card:
            out.append(Static(self._league_card(sb.league_logo, games), 2.0))
        if compact.on(self.width):
            return out + compact.games_scenes(self, games, max(2.5, self.scroll_pause)) + self._live_table_scenes()
        if (tall is not None and tall.on(self.ctx)):
            return out + tall.games_scenes(self, games, max(4.0, self.scroll_pause * 1.6)) + self._live_table_scenes()
        if self.layout == "pinned" and self.width >= 96:
            out.append(self._pinned_scene(games, sb.league_logo))
            return out + self._live_table_scenes()
        tiles = [self.draw_game(g) for g in games]
        if self.scroll_mode:
            out.append(HScroll(render.hstack(tiles, self.padding, self.height), self.scroll_delay))
        else:
            out.extend(Static(t, self.board_delay) for t in tiles)
        out += self._live_table_scenes()
        return out

    def _live_table_scenes(self) -> List[Scene]:
        """As It Stands after the other live scores, while the round is on."""
        if self.six or self.world_cup:
            return []
        live = self.live_table()
        if live is None or not live.live:
            return []
        s = self._standings_scene(live)
        return [s] if s else []

    # ------------------------------------------------------------- drawing
    def _logo_size(self) -> int:
        w, h = self.width, self.height
        return h if w - 2 * h >= 56 else max(12, (w - 56) // 2)

    def _logo(self, t: Team, size: int, fade_right: bool) -> Image.Image:
        box = render.canvas(size, self.height)
        from .. import looks
        if looks.on():                   # a retro look: the crest as a block in the club's colour
            from ..cards import club_colour
            blk = looks.crest(size, size, t.abbr, club_colour(t, self.lg.sport))
            if blk is not None:
                box.paste(blk, (0, (self.height - size) // 2))
                return box
        logo = self.ctx.logos.get(t.logo, (size, size), self.key, t.abbr, t.id, name=t.name)
        if logo is None:
            badge = render.draw_box_badge(size, min(size, self.height), t.abbr,
                                          render.hex_color(t.color))
            box.paste(badge, (0, (self.height - badge.height) // 2))
            return box
        render.paste(box, logo, ((size - logo.width) // 2, (self.height - logo.height) // 2))
        if self.gradient:
            fade = min(8, size // 4)
            px = box.load()
            for i in range(fade):
                k = 0.35 + 0.65 * (i / fade)  # darker towards the scores
                x = size - 1 - i if fade_right else i
                for y in range(self.height):
                    r, g, b = px[x, y]
                    px[x, y] = (int(r * k), int(g * k), int(b * k))
        return box

    def _status(self, g: Game, now) -> Tuple[str, tuple]:
        if g.state == "pre":
            if not g.start:
                return "TBC", render.WHITE
            local = self.ctx.clock.local(g.start)
            d = (local.date() - now.date()).days
            if d == 0:
                return "TODAY", render.WHITE
            if d == 1:
                return "TOMORROW", render.WHITE
            if d == -1:
                return "YESTERDAY", render.WHITE
            return datefmt.wdm(local).upper(), render.WHITE
        if g.state == "in":
            if self.lg.sport in ("football", "basketball", "hockey"):     # "Q2 10:08", "HALF", "END Q3", "OT 4:12"
                from .. import ussports
                return ussports.clock_text(g, self.lg.sport), render.GREEN
            txt = g.detail or g.clock
            if len(txt) > 12 and g.clock:
                txt = g.clock
            return txt.upper(), render.GREEN
        txt = g.detail or "FT"
        if txt.lower() == "final" and self.lg.home_first:
            txt = "FT"
        return txt.upper(), render.GREY

    def _kickoff(self, g: Game) -> str:
        if not g.start:
            return "TBC"
        local = self.ctx.clock.local(g.start)
        if self.h24:
            return local.strftime("%H:%M")
        return local.strftime("%I:%M%p").lstrip("0").lower()

    def draw_game(self, g: Game) -> Image.Image:
        W, H = self.width, self.height
        L = self._logo_size()
        x0, x1 = L, W - L
        cw = x1 - x0
        img = render.canvas(W, H)
        left, right = (g.home, g.away) if self.lg.home_first else (g.away, g.home)
        lside, rside = ("home", "away") if self.lg.home_first else ("away", "home")
        img.paste(self._logo(left, L, True), (0, 0))
        img.paste(self._logo(right, L, False), (W - L, 0))
        now = self.ctx.clock.now()

        # top line: status / date
        status, scol = self._status(g, now)
        f_top = fonts.fit(status, cw - 2, ("6x10", "5x7", "4x6"))
        status = render.truncate(status, f_top, cw - 2)
        render.text_centered(img, 0, status, f_top, scol, x0, x1)
        top_h = f_top.height

        # bottom line: records/form or team abbreviations
        f_bot = fonts.font("4x6")
        if self.show_record and (left.record or right.record):
            ltxt, rtxt = left.record, right.record
        else:
            ltxt, rtxt = left.abbr, right.abbr
        max_each = (cw - 4) // 2
        ltxt, rtxt = render.truncate(ltxt, f_bot, max_each), render.truncate(rtxt, f_bot, max_each)
        by = H - f_bot.height
        self._draw_record(img, x0 + 1, by, ltxt, f_bot)
        self._draw_record(img, x1 - 1 - f_bot.width(rtxt), by, rtxt, f_bot)

        # middle: kick-off time or score
        band_top, band_bot = top_h, by
        if g.state == "pre":
            txt = self._kickoff(g)
            f = fonts.fit(txt, cw - 2, ("9x18B", "7x13B", "6x10", "5x7"))
            y = band_top + (band_bot - band_top - f.height) // 2 + 1
            render.text_centered(img, y, txt, f, render.WHITE, x0, x1)
            return img

        ls, rs = left.score or "0", right.score or "0"
        if self.spoils(g):
            ls = rs = "?"
        parts = [ls, "-", rs]
        f = fonts.fit("".join(parts), cw - 2, ("9x18B", "7x13B", "6x10", "5x7"))
        total_w = f.width("".join(parts))
        x = x0 + (cw - total_w) // 2
        y = band_top + (band_bot - band_top - f.height) // 2 + 1
        cols = [self._score_color(g, lside, left, right), render.GREY,
                self._score_color(g, rside, right, left)]
        for p, c in zip(parts, cols):
            x = f.draw(img, (x, y), p, c)
        return img

    def _score_color(self, g: Game, side: str, me: Team, other: Team):
        key = (g.id, side)
        if self._highlight.get(key, 0) > 0:
            self._highlight[key] -= 1
            return render.RED
        if g.state == "post":
            try:
                if float(me.score) < float(other.score):
                    return render.GREY
            except ValueError:
                if other.winner:
                    return render.GREY
        return render.WHITE

    def _draw_record(self, img, x, y, txt, f):
        if txt and set(txt) <= set("WDLT"):
            for ch in txt:  # colour-coded form guide, e.g. WWLDW
                x = f.draw(img, (x, y), ch, FORM_COLORS.get(ch, render.GREY))
        else:
            f.draw(img, (x, y), txt, render.GREY)

    def _league_logo(self, espn_url: str, w: int, h: int):
        """Logo from logos/override, then the config `logo:` address, then ESPN."""
        url = self.logo_url or espn_url or None
        return self.ctx.logos.get(url, (w, h), "league", self.key, "")

    def _league_card(self, logo_url: str, games=None) -> Image.Image:
        if design.floodlight() and self.width >= 128:
            from .. import cards
            return cards.league_card(self, logo_url, games)
        W, H = self.width, self.height
        img = render.canvas(W, H)
        style = self.card_style
        if style in ("auto", "logo"):
            logo = self._league_logo(logo_url, W - 4, H - 2)
            if logo is not None:
                render.paste(img, logo, ((W - logo.width) // 2, (H - logo.height) // 2))
                return img
        x0 = 0
        if style in ("both", "auto", "logo"):
            logo = self._league_logo(logo_url, H, H) if style == "both" else None
            if logo is not None:
                render.paste(img, logo, ((H - logo.width) // 2, (H - logo.height) // 2))
                x0 = H + 2
        name = self.name.upper()
        f = fonts.fit(name, W - x0 - 2, ("7x13B", "6x10", "5x7"))
        if f.width(name) > W - x0 - 2:
            name = self.lg.short
            f = fonts.fit(name, W - x0 - 2, ("9x18B", "7x13B", "6x10", "5x7"))
        render.text_centered(img, (H - f.height) // 2, name, f, render.YELLOW, x0, W)
        return img

    def _message_card(self, msg: str) -> Image.Image:
        if design.floodlight() and self.width >= 128:
            from .. import cards
            return cards.message_card(self, msg)
        W, H = self.width, self.height
        img = render.canvas(W, H)
        f1 = fonts.fit(self.lg.short, W - 4, ("7x13B", "6x10", "5x7"))
        f2 = fonts.font("6x10")
        render.text_centered(img, 3, self.lg.short, f1, render.YELLOW)
        render.text_centered(img, H - f2.height - 2, msg, f2, render.GREY)
        return img

    def _headlines_scene(self, logo_url: str) -> Optional[Scene]:
        hc = self.headlines_cfg
        if design.floodlight() and self.width >= 128:
            from .. import others
            heads = self.ctx.espn.headlines(self.lg, int(hc.get("max", 3)))
            sc = others.news_scenes(self, heads) if heads else []
            return (sc[0] if len(sc) == 1 else _Chain(sc)) if sc else None
        if str(hc.get("layout") or ("line" if self.layout == "pinned" else "")).lower() == "line":
            return self._headlines_line(logo_url)
        heads = self.ctx.espn.headlines(self.lg, int(hc.get("max", 3)))
        if not heads:
            return None
        H = self.height
        f = fonts.font(str(hc.get("font", "7x13B")))
        pieces = []
        logo = None
        if hc.get("useLogos", True):
            logo = self._league_logo(logo_url, H, H)
        for h in heads:
            if logo is not None:
                box = render.canvas(H, H)
                render.paste(box, logo, ((H - logo.width) // 2, (H - logo.height) // 2))
                pieces.append(box)
            else:
                pieces.append(render.text_strip([(self.lg.short, render.YELLOW)], f, H))
            pieces.append(render.text_strip([(h, render.WHITE)], f, H))
        strip = render.hstack(pieces, int(hc.get("tightScrollPadding", 6)) + 4, H)
        return HScroll(strip, duration(hc.get("scrollDelay"), 0.03))

    def _occasion(self):
        """Today's occasion in this competition (Floodlight), unless spoiler mode hides your game."""
        occ_ = getattr(self.ctx, "occasions", None)
        if occ_ is None or not design.floodlight() or self.width < 128:
            return None
        o = occ_.for_key(self.key)
        if o is not None and o.mine and self.hide_fav:
            return None
        return o

    def live_table(self):
        """As It Stands (Floodlight): the table live during a round, else None."""
        if not (self.standings_cfg.get("enabled") and design.floodlight() and self.width >= 128):
            return None
        from .. import tables
        return tables.live_result(self)

    def _standings_scene(self, live="ask") -> Optional[Scene]:
        sc = self.standings_cfg
        groups = self.ctx.espn.standings(self.lg)
        if not groups:
            return None
        table = str(sc.get("layout") or ("table" if self.layout == "pinned" else "")).lower() == "table"
        if compact.on(self.width):
            return _Chain(compact.standings_scenes(self, groups))
        if (tall is not None and tall.on(self.ctx)):                                # 128x64: seven rows a page, full names
            return _Chain(tall.standings_scenes(self, groups, self.live_table() if live == "ask" else live))
        if design.floodlight() and self.width >= 128:
            from .. import tables
            if live == "ask":
                live = self.live_table()
            return tables.standings_scene(self, groups, live)
        if table and self.width >= 128:
            return self._standings_table(groups)
        limit = int(sc.get("limitPlayers", sc.get("limit", 0)) or 0)
        W = self.width
        f = fonts.font("5x8")
        rh = f.height
        lines: List[Image.Image] = []
        if sc.get("headerText", True):
            hdr = render.canvas(W, rh)
            render.text_centered(hdr, 0, (self.lg.short + " TABLE").upper(), f, render.YELLOW)
            lines.append(hdr)
        # column positions as fractions of the width so it works on 64 or 128 wide panels
        c_rank, c_team, c_p, c_diff, c_pts = int(W * 0.10), int(W * 0.13), int(W * 0.55), int(W * 0.77), W - 2
        show_p = W >= 96
        for gi, grp in enumerate(groups):
            if len(groups) > 1 and grp["name"]:
                gh = render.canvas(W, rh)
                render.text_centered(gh, 0, grp["name"].upper()[:W // 5], f, render.CYAN)
                lines.append(gh)
            col = render.canvas(W, rh)
            f.draw(col, (c_team, 0), "TEAM", render.DIM)
            if show_p:
                render.text_right(col, 0, "P", f, render.DIM, c_p)
            render.text_right(col, 0, "PD" if self.lg.sport in ("rugby", "soccer") else "DIFF", f, render.DIM, c_diff)
            render.text_right(col, 0, "PTS", f, render.DIM, c_pts)
            lines.append(col)
            rows = grp["rows"][:limit] if limit else grp["rows"]
            for r in rows:
                row = render.canvas(W, rh)
                fav = any(k.strip().lower() in (r["abbr"].lower(), r["name"].lower(), r.get("full_name", "").lower())
                          for k in self.favs)
                c = render.YELLOW if fav else render.WHITE
                render.text_right(row, 0, str(r["rank"]), f, render.GREY, c_rank)
                f.draw(row, (c_team, 0), r["abbr"], c)
                if show_p:
                    render.text_right(row, 0, str(r["played"]), f, render.GREY, c_p)
                diff = str(r["diff"])
                try:
                    if float(diff) > 0 and not diff.startswith("+"):
                        diff = "+" + diff
                except ValueError:
                    pass
                render.text_right(row, 0, diff, f, render.GREY, c_diff)
                pts = str(r["points"]) or ("%s-%s" % (r["won"], r["lost"]))
                render.text_right(row, 0, pts, f, c, c_pts)
                lines.append(row)
        stack = render.vstack(lines, W)
        return VScroll(stack, duration(sc.get("scrollDelay"), 0.05),
                       hold=2.0, duration=duration(sc.get("boardDelay"), 10.0))


    # ------------------------------------------------- redesign (Oct 2026)
    # layout: pinned  -> league tag fixed on the left, each game slides in and
    # holds for scrollPause; big crests either side of a 2x score.
    PIN_W = 20          # pinned league column
    CARD_W = 108        # one game

    def _pin_column(self, logo_url: str) -> Image.Image:
        H = self.height
        img = render.canvas(self.width, H)
        logo = None
        if self.pin_style != "text":
            logo = style.lift(self._league_logo(logo_url, self.PIN_W - 1, 20), 95)
        f = style.label_font()
        if logo is not None:
            render.paste(img, logo, ((self.PIN_W - 1 - logo.width) // 2, 1 + (20 - logo.height) // 2))
        else:
            words = self.lg.short.upper().split()[:3]
            for i, w in enumerate(words):
                w = style.clip(w, f, self.PIN_W - 2)
                render.text_centered(img, 2 + i * 7, w, f, style.AMBER, 0, self.PIN_W - 1)
        style.vline(img, self.PIN_W - 1, 0, H, style.LINE)
        return img

    def _crest(self, t: Team, w: int, h: int) -> Image.Image:
        return style.logo_box(self.ctx.logos, t.logo, w, h, self.key, t.abbr, t.id,
                              fallback_text=t.abbr, fallback_color=render.hex_color(t.color))

    def _form(self, img, x: int, y: int, rec: str):
        if not rec or not set(rec) <= set("WDLT"):
            return
        for i, ch in enumerate(rec[-5:]):
            img.paste(FORM_COLORS.get(ch, render.GREY), (x + i * 3, y, x + i * 3 + 2, y + 2))

    def _pinned_card(self, g: Game) -> Image.Image:
        W, H = self.CARD_W, self.height
        img = render.canvas(W, H)
        style.vline(img, 0, 4, H - 4)
        left, right = (g.home, g.away) if self.lg.home_first else (g.away, g.home)
        lside, rside = ("home", "away") if self.lg.home_first else ("away", "home")
        cw, ch = 24, 30                       # crests fill the height of each side
        img.paste(self._crest(left, cw, ch), (2, 1))
        img.paste(self._crest(right, cw, ch), (W - cw - 2, 1))
        x0, x1 = cw + 3, W - cw - 3           # middle section
        mid_w = x1 - x0
        fl = style.label_font()
        now = self.ctx.clock.now()
        if g.state == "pre":
            txt = self._kickoff(g)
            f = fonts.fit(txt, mid_w, ("9x18B", "7x13B", "6x10"))
            render.text_centered(img, 3 + (18 - f.height) // 2, txt, f, render.WHITE, x0, x1)
            day, _ = self._status(g, now)
            fd = style.fit_font(day, mid_w, bold=True)
            render.text_centered(img, 20 if fd is not fl else 21, style.clip(day, fd, mid_w), fd, style.AMBER, x0, x1)
            if self.show_record:
                cx = (x0 + x1) // 2
                self._form(img, cx - 16, 28, left.record)
                self._form(img, cx + 2, 28, right.record)
            return img
        ls, rs = left.score or "0", right.score or "0"
        if self.spoils(g):
            ls = rs = "?"
        f = fonts.fit(ls + " - " + rs, mid_w, ("9x18B", "7x13B", "6x10"))
        gap = 3
        widths = [f.width(ls), f.width("-"), f.width(rs)]
        x = x0 + (mid_w - sum(widths) - 2 * gap) // 2
        y = 3 + (18 - f.height) // 2
        cols = [self._score_color(g, lside, left, right), render.GREY, self._score_color(g, rside, right, left)]
        for txt, c, wdt in zip((ls, "-", rs), cols, widths):
            f.draw(img, (x, y), txt, c)
            x += wdt + gap
        status, scol = self._status(g, now)
        big = style.role("status")                      # bold, same weight as the score
        if big.width(status) <= mid_w - 5 and all(not hasattr(big, "glyphs") or ord(c) in big.glyphs
                                                   for c in status):
            fs, sy = big, (19 if big.height >= 12 else 21)
        else:
            fs = style.fit_font(status, mid_w - 5, bold=True)
            sy = 21 if fs.height >= 8 else 22
        status = style.clip(status, fs, mid_w - 5)
        if g.state == "in":
            sw = fs.width(status) + 4
            sx = x0 + (mid_w - sw) // 2
            style.live_dot(img, sx, sy + fs.ascent - 4)
            fs.draw(img, (sx + 4, sy), status, render.GREEN)
        else:
            render.text_centered(img, sy, status, fs, render.GREY, x0, x1)
        return img

    def _pinned_scene(self, games: List[Game], logo_url: str) -> Scene:
        if design.floodlight() and self.width >= 128:
            from .. import cards as fl_cards
            return fl_cards.score_scene(self, games, logo_url)
        cards = [self._pinned_card(g) for g in games]
        strip = render.canvas(self.CARD_W * len(cards), self.height)
        for i, c in enumerate(cards):
            strip.paste(c, (i * self.CARD_W, 0))
        base = self._pin_column(logo_url)
        n = len(cards)
        fl = style.label_font()
        P = self.PIN_W

        def overlay(img, idx):
            if n > 1:
                txt = "%d/%d" % (min(idx, n - 1) + 1, n)
                img.paste(render.BLACK, (0, 24, P - 1, 32))
                render.text_centered(img, 25, txt, fl, render.WHITE, 0, P - 1)

        return StopGo(strip, [i * self.CARD_W for i in range(n)], self.scroll_delay, self.scroll_pause,
                      "x", box=(P, 0, self.width - P, self.height), base=base, overlay=overlay)

    def _standings_table(self, groups) -> Scene:
        """Paged table: fixed column header, four rows at a time, your team in yellow."""
        sc = self.standings_cfg
        W, H = self.width, self.height
        f = style.label_font()
        rh = f.height
        limit = int(sc.get("limitPlayers", sc.get("limit", 0)) or 0)
        rugby_soccer = self.lg.sport in ("rugby", "soccer")
        scenes = []
        for grp in groups:
            rows = grp["rows"][:limit] if limit else grp["rows"]
            if not rows:
                continue

            def has(key):
                return any(str(r.get(key) or "") not in ("",) for r in rows)
            keys = [("P", "played"), ("W", "won"), ("D", "drawn"), ("L", "lost"),
                    ("PD" if rugby_soccer else "DIFF", "diff")]
            keys = [k for k in keys if has(k[1])]
            if not any(str(r.get("drawn") or "0") != "0" for r in rows) and self.lg.sport != "soccer":
                keys = [k for k in keys if k[1] != "drawn"]
            def colw(lab, key):
                vals = [str(r.get(key, "") or "-") for r in rows]
                if key == "diff":
                    vals = [("+" + v) if v[:1].isdigit() and v != "0" else v for v in vals]
                return max([f.width(v) for v in vals] + [f.width(lab)])

            def layout(keys):
                # right-aligned columns ending at PTS, each as wide as its widest value
                cols, x = [("PTS", 127, "points")], 127 - max(colw("PTS", "points"), 11) - 4
                for lab, key in reversed(keys):
                    cols.insert(0, (lab, x, key))
                    x -= max(colw(lab, key), 6) + 4
                name_w = cols[0][1] - colw(cols[0][0], cols[0][2]) - 3 - 17
                return cols, name_w

            # team names: "Bristol Bears" -> "BRISTOL" (nickname dropped) when the
            # first word is unique in the table, else the full name if it fits, else the code
            firsts = [((r.get("name") or "").split() or [""])[0].upper() for r in rows]

            def naming(name_w):
                out, short = [], 0
                for r, first in zip(rows, firsts):
                    full = (r.get("name") or r["abbr"]).upper()
                    if f.width(full) <= name_w and len(full.split()) == 1:
                        nm = full
                    elif len(first) >= 4 and firsts.count(first) == 1 and f.width(first) <= name_w:
                        nm = first
                    elif f.width(full) <= name_w:
                        nm = full
                    else:
                        nm, short = r["abbr"], short + 1
                    out.append(nm)
                return out, short

            cols, name_w = layout(keys)
            names, short = naming(name_w)
            if short and any(k[1] == "played" for k in keys) and any(k[1] == "won" for k in keys):
                # names don't fit: drop the Played column (W/D/L already add up to it)
                k2 = [k for k in keys if k[1] != "played"]
                c2, w2 = layout(k2)
                n2, s2 = naming(w2)
                if s2 < short:
                    keys, cols, names = k2, c2, n2
            show_d = True
            head = render.canvas(W, H)
            style.band(head, 0, 7, style.AMBER, 0.35)
            title = (grp["name"] if len(groups) > 1 and grp["name"] else self.lg.short).upper()
            f.draw(head, (2, 1), style.clip(title, f, 50), render.WHITE)
            for lab, x, key in cols:
                if key == "drawn" and not show_d:
                    continue
                render.text_right(head, 1, lab, f, render.WHITE, x)
            kit = [self._team_kit(r) for r in rows]
            body = render.canvas(W, max(rh, len(rows) * rh))
            for i, r in enumerate(rows):
                y = i * rh
                fav = any(k.strip().lower() in (r["abbr"].lower(), r["name"].lower(),
                                                r.get("full_name", "").lower()) for k in self.favs)
                c = style.FAV if fav else render.WHITE
                sub = style.FAV if fav else render.GREY
                if fav:
                    body.paste(style.FAV, (0, y, 2, y + rh - 1))
                render.text_right(body, y, str(r["rank"]), f, sub, 10)
                style.colour_bar(body, 12, y, rh - 1, kit[i])
                f.draw(body, (17, y), names[i], c)
                for lab, x, key in cols:
                    if key == "drawn" and not show_d:
                        continue
                    v = str(r.get(key, "") or "")
                    if key == "diff":
                        try:
                            if float(v) > 0 and not v.startswith("+"):
                                v = "+" + v
                        except ValueError:
                            pass
                    if key == "points" and not v:
                        v = "%s-%s" % (r.get("won", ""), r.get("lost", ""))
                    render.text_right(body, y, v or "-", f, c if key == "points" else sub, x)
            stops = pages(body.height, 4 * rh)
            scenes.append(StopGo(body, stops, duration(sc.get("scrollDelay"), 0.05), self.scroll_pause, "y",
                                 box=(0, 8, W, 4 * rh), base=head))
        if len(scenes) == 1:
            return scenes[0]
        return _Chain(scenes)

    def _team_kit(self, r: dict):
        """A table row's team colours: yours (Colours page / teamColours), else the
        built-in ones, else ESPN's team colours (from the table or this league's
        games), else the two main colours of the club logo."""
        cache = self.__dict__.setdefault("_kits", {})
        key = r.get("abbr", "") + "|" + r.get("name", "")
        if key in cache:
            return cache[key]
        cols, src = style.kit_source(r.get("full_name"), r.get("name"), r.get("abbr"), sport=self.lg.sport)
        if not cols:
            hexes = [r.get("color"), r.get("alt_color")]
            src = "espn"
            if not any(hexes):
                try:
                    for g in self._scoreboard().games:
                        for t in (g.home, g.away):
                            same = str(t.id) == str(r.get("id")) if t.id and r.get("id") else (
                                t.abbr == r.get("abbr") or (r.get("name") and t.short_name == r.get("name")))
                            if same:          # by team id first: STA is three Top 14 clubs
                                hexes = [t.color, t.alt_color]
                except Exception:
                    pass
            raw = [c for c in (render.hex_color(h, None) for h in hexes if h) if c]
            if not raw and r.get("logo"):
                raw = style.logo_colours(self.ctx.logos.get(r["logo"], (32, 32), self.key, r.get("abbr", ""),
                                                            str(r.get("id") or ""), name=r.get("full_name") or ""))
                src = "logo"
            cols = style.team_colours(raw)
            if not raw:
                src = "none"
        cache[key] = cols
        reg = getattr(self.ctx, "kits", None)
        if reg is not None:
            reg.note(self.lg.sport, self.lg.short, r.get("full_name") or r.get("name") or r.get("abbr", ""),
                     r.get("name") or "", r.get("abbr") or "", cols, src)
        return cols

    def _headlines_line(self, logo_url: str) -> Optional[Scene]:
        """League label pinned top-left, headlines through the middle with the
        league logo between each story."""
        hc = self.headlines_cfg
        heads = self.ctx.espn.headlines(self.lg, int(hc.get("max", 3)))
        if not heads:
            return None
        W, H = self.width, self.height
        fl = style.label_font()
        base = render.canvas(W, H)
        fl.draw(base, (2, 1), (self.lg.short + " NEWS").upper(), style.AMBER)
        render.text_right(base, 1, "ESPN", fl, render.GREY, W - 2)
        base.paste(style.dim(style.AMBER, 0.4), (0, 28, W, 29))
        bh = 20
        f = fonts.font(str(hc.get("font", "7x13B")))
        if f.height > bh:
            f = fonts.font("6x10")
        logo = self._league_logo(logo_url, 30, bh) if hc.get("useLogos", True) else None
        pieces = []
        for h in heads:
            if logo is not None:
                box = render.canvas(logo.width, bh)
                render.paste(box, logo, (0, (bh - logo.height) // 2))
                pieces.append(box)
            else:
                pieces.append(render.text_strip([(self.lg.short, style.AMBER)], f, bh))
            pieces.append(render.text_strip([(h, render.WHITE)], f, bh))
        strip = render.hstack(pieces, 12, bh)
        return BoxScroll(strip, duration(hc.get("scrollDelay"), 0.03), (0, 8, W, bh), base)


class _Chain(Scene):
    """Several scenes played one after another as one."""

    def __init__(self, scenes):
        self.scenes = scenes

    def frames(self, w, h):
        for sc in self.scenes:
            yield from sc.frames(w, h)
