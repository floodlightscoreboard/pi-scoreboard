# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Team / league logos: download once, shrink for the LEDs, cache on disk.

Drop your own PNG into logos/override/ to replace any logo. File names tried,
in order: <LEAGUE>_<ABBR>.png, <ABBR>.png, <teamid>.png  (e.g. prem_BAT.png,
BAT.png). Logos are the property of their clubs/leagues - fine for a personal
display, don't redistribute them.

Team crests can be drawn three ways (crestStyle in config.yaml, or per club on
the control page's Crests page): smooth (soft shrink, the default), sharp
(sharpened, hard edge) or crisp (pixel art: solid colours - see crisp.py).
Crests touched up on the Crests page are saved in logos/override/pixel/ and
used exactly as drawn.

ESPN sometimes gives a club a country's flag as its logo (Perpignan, code USA: the US
flag; Vannes, VAN: Vanuatu's). Outside international competitions a flag is ignored,
so the club shows its code badge until you add its crest (Crests page, Replace).
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import threading
import time
from collections import OrderedDict
from typing import Dict, Optional, Tuple

from PIL import Image

from . import badges
from . import crisp as crispmod

log = logging.getLogger(__name__)


# competitions between countries, where a country's flag is the right picture
INTERNATIONAL = {"sixnations", "nationschamp", "tests", "rugbychamp", "rwc", "wrwc", "lions", "euro",
                 "nationsleague", "worldcup", "wwc", "euroq", "friendlies"}


def flag_for_club(url: Optional[str], league: str) -> bool:
    """ESPN's country-flag logo given to a club (not in an international competition)."""
    return bool(url) and "/teamlogos/countries/" in str(url) and (league or "").lower() not in INTERNATIONAL \
        and (league or "").lower() not in LogoStore.NOT_CRESTS


RECENT_DAYS = 30          # the Crests page lists clubs the board drew in the last 30 days...
MEM_MAX = 700             # drawn crests kept in memory (6 Dec 2026: 466 after a quiet spell, 809 after a busy week)
FORGET_DAYS = 120         # ...and forgets a club not drawn for 120 (unless you touched it up or replaced it)


def today() -> int:
    return int(time.time() // 86400)


def made_up(url, team_id) -> bool:
    """A club from a test card, the showcase or a Show me: no picture, and not one of ESPN's numbers for an id.
    It's drawn as a letter badge and kept off the Crests page."""
    return not url and bool(team_id) and not str(team_id).lstrip("-").isdigit()


def tidy_seen(seen: Dict[str, dict]) -> Dict[str, dict]:
    """Drop crests recorded without a team id when the same club (competition and code) is also
    recorded with one: the table colour bars drew crests without the id until 2026.10.24.5, so
    every club with a table showed twice on the Crests page."""
    seen = {k: v for k, v in seen.items() if not made_up(v.get("url"), v.get("id"))}
    with_id = {(v.get("league"), v.get("abbr")) for v in seen.values() if v.get("id")}
    return {k: v for k, v in seen.items() if v.get("id") or (v.get("league"), v.get("abbr")) not in with_id}


class NotYet(Exception):
    """A picture the panel's own thread asked for that isn't on the Pi yet: it's being fetched in the background."""


class LogoStore:
    NOT_CRESTS = ("league", "spotify")

    def __init__(self, http, cache_dir: str, override_dir: str, prefer_dark: bool = True,
                 style: str = "crisp"):
        self.http = http
        self.cache_dir = cache_dir
        self.override_dir = override_dir
        self.pixel_dir = os.path.join(override_dir, "pixel")
        self.prefer_dark = prefer_dark
        self.style = style
        self.small = "badge"                    # 16 dots and below: badges.py's shield (smallCrests)
        self.seen: Dict[str, dict] = {}         # crests drawn so far, for the Crests page
        self._warned = set()
        self._leagues_file = os.path.join(os.path.dirname(cache_dir), "leagues_seen.json")
        self.leagues_seen: Dict[str, str] = {}  # league logos drawn so far (key -> ESPN address)
        from . import statefile as sf
        self.leagues_seen = {k: v for k, v in sf.read(self._leagues_file).items() if isinstance(v, str)}
        self.styles: Dict[str, str] = {}       # per-club choice from the Crests page
        self._styles_file = os.path.join(os.path.dirname(cache_dir), "crest_styles.json")
        self.styles = {k: v for k, v in sf.read(self._styles_file).items()
                       if isinstance(v, str) and v in crispmod.STYLES}
        self._seen_file = os.path.join(os.path.dirname(cache_dir), "crests_seen.json")
        self.seen = {}
        for k, v in sf.dicts(sf.read(self._seen_file)).items():
            names = ("league", "abbr", "id", "url", "name")
            if all(v.get(f) is None or isinstance(v.get(f), (str, int)) for f in names):
                v.update({f: "" if v.get(f) is None else str(v.get(f)) for f in names})
                self.seen[k] = v
        if isinstance(self.seen, dict):
            tidied = tidy_seen(self.seen)
            for v in tidied.values():     # recorded before 2026.10.24.6: "not drawn lately" until drawn again
                v.setdefault("drawn", today() - RECENT_DAYS - 1)
                v["drawn"] = int(sf.number(v.get("drawn"), today() - RECENT_DAYS - 1))
            gone = [k for k, v in tidied.items() if today() - int(v.get("drawn") or 0) > FORGET_DAYS
                    and not self.has_override(v.get("league", ""), v.get("abbr", ""), v.get("id", ""))
                    and not any(os.path.exists(self.pixel_path(v.get("league", ""), v.get("abbr", ""),
                                                               v.get("id", ""), w, h)) for w, h in ((30, 30), (24, 30)))
                    and k not in self.styles]
            for k in gone:
                del tidied[k]
            self.seen = tidied
            self._write_seen()
        else:
            self.seen = {}
        self._seen_dirty = 0.0
        # drawn crests in memory, the least recently used dropped past MEM_MAX (6 Dec 2026: with no
        # limit they grew all week, 466 to 809, stepping up each weekend as new clubs were drawn)
        self._mem: "OrderedDict[Tuple, Optional[Image.Image]]" = OrderedDict()
        self._lock = threading.Lock()
        self._override_stamp = None
        self._checked = 0.0
        os.makedirs(cache_dir, exist_ok=True)
        os.makedirs(override_dir, exist_ok=True)

    # -- raw image -------------------------------------------------------
    def _cache_path(self, url: str) -> str:
        h = hashlib.sha1(url.encode()).hexdigest()[:16]
        return os.path.join(self.cache_dir, h + ".png")

    def _download(self, url: str, quiet: bool = False) -> Optional[Image.Image]:
        path = self._cache_path(url)
        miss = path + ".missing"
        if os.path.exists(path):
            try:
                return Image.open(path).convert("RGBA")
            except Exception:
                pass
        if os.path.exists(miss) and time.time() - os.path.getmtime(miss) < 86400:
            return None  # retry missing logos once a day
        if getattr(self.http, "_on_display", lambda: False)():
            self.http.later("logo " + url, lambda: self._download(url, quiet))     # drawn without it this once
            raise NotYet(url)
        data = self.http.get_bytes(url, quiet=quiet)
        if not data:
            open(miss, "w").close()
            return None
        try:
            img = Image.open(io.BytesIO(data)).convert("RGBA")
            img.save(path)
            return img
        except Exception as e:
            log.warning("bad logo image %s: %s", url, e)
            open(miss, "w").close()
            return None

    def override_name(self, league: str, abbr: str, team_id: str) -> str:
        """File name for a logo replaced on the Crests & logos page: rugby_25907
        for a club (every competition it plays in), league_prem for a league."""
        if league == "league":
            return "league_%s" % "".join(ch for ch in abbr.lower() if ch.isalnum() or ch in "._-")
        who = "".join(ch for ch in (team_id or abbr) if ch.isalnum())
        if team_id:
            return "%s_%s" % (self._sport(league), who)
        return "%s_%s" % (league, who)

    def has_override(self, league: str, abbr: str, team_id: str) -> Optional[str]:
        for name in self._override_names(league, abbr, team_id):
            p = os.path.join(self.override_dir, name + ".png")
            if os.path.exists(p):
                return p
        return None

    def _override_names(self, league, abbr, team_id):
        names = []
        if team_id and league != "league":
            names.append("%s_%s" % (self._sport(league), team_id))
        names += ["%s_%s" % (league, abbr), abbr, team_id]
        return [n for n in names if n and not n.endswith("_")]

    def _override(self, league: str, abbr: str, team_id: str) -> Optional[Image.Image]:
        for name in self._override_names(league, abbr, team_id):
            if not name:
                continue
            p = os.path.join(self.override_dir, name + ".png")
            if os.path.exists(p):
                try:
                    return Image.open(p).convert("RGBA")
                except Exception as e:
                    log.warning("can't read override %s: %s", p, e)
        return None

    def _watch_overrides(self):
        """Forget processed logos when files are added to logos/override."""
        now = time.monotonic()
        if now - self._checked < 10:
            return
        self._checked = now
        try:
            stamp = os.stat(self.override_dir).st_mtime
        except OSError:
            return
        if stamp != self._override_stamp:
            with self._lock:
                self._override_stamp = stamp
                self._mem.clear()

    # -- crests touched up by hand ----------------------------------------
    @staticmethod
    def crest_key(league: str, abbr: str, team_id: str) -> str:
        return "%s|%s|%s" % (league, abbr, team_id)

    @staticmethod
    def _sport(league: str) -> str:
        from .leagues import LEAGUES
        lg = LEAGUES.get((league or "").lower())
        return lg.sport if lg else (league or "x")

    def pixel_path(self, league: str, abbr: str, team_id: str, w: int, h: int) -> str:
        """logos/override/pixel/rugby_25907_30x30.png - one file per club and size,
        shared by every competition the club plays in."""
        who = "".join(ch for ch in (team_id or abbr) if ch.isalnum()) or "x"
        return os.path.join(self.pixel_dir, "%s_%s_%dx%d.png" % (self._sport(league), who, w, h))

    def _pixel(self, league, abbr, team_id, size) -> Optional[Image.Image]:
        w, h = size
        tries = [(w, h)]
        if (w, h) != (30, 30) and w >= 30 and h >= 30:
            tries.append((30, 30))               # a 30x30 edit also serves the 32x32 boxes
        for tw, th in tries:
            p = self.pixel_path(league, abbr, team_id, tw, th)
            if os.path.exists(p):
                try:
                    img = Image.open(p).convert("RGBA")
                    bb = img.getchannel("A").getbbox()
                    return img.crop(bb) if bb else img
                except Exception as e:
                    log.warning("can't read %s: %s", p, e)
        return None

    def _badge(self, url, size, league, abbr, team_id) -> Optional[Image.Image]:
        """A club's small badge in its crest's colours (None: no crest, or no colour in it)."""
        from .style import logo_colours
        src = self.source(url, league, abbr, team_id)
        cols = logo_colours(src) if src is not None else []
        return badges.shield(size, cols, abbr) if cols else None

    def set_small(self, setting: Optional[str]):
        v = "crest" if str(setting or "").lower() == "crest" else "badge"
        if v != self.small:
            self.small = v
            with self._lock:
                self._mem.clear()

    def forget(self, crest: Optional[str] = None):
        """Drop processed logos (after a crest is edited or the style changes): one club's
        (`crest`, its key) or all of them."""
        with self._lock:
            if crest is None:
                self._mem.clear()
                return
            for k in [k for k in self._mem if self.crest_key(k[2], k[3], k[4]) == crest]:
                del self._mem[k]

    def forget_club(self, league: str, abbr: str, team_id: str):
        """A crest (or competition logo) replaced or put back on the Crests page: drop that club's
        processed pictures - in every competition its replacement serves - and nobody else's. Every
        crest used to go, and the board redrew them all from full size as it next drew them, mid-
        scroll (the 72-hour run, Fri 13 Nov 2026: frames up to 843 ms late)."""
        sport = self._sport(league)
        with self._lock:
            for k in list(self._mem):
                lg, ab, tid = k[2], k[3], k[4]
                if (lg == league and ab == abbr) or (league != "league" and team_id and tid == team_id
                                                      and lg != "league" and self._sport(lg) == sport):
                    del self._mem[k]
            try:
                self._override_stamp = os.stat(self.override_dir).st_mtime   # (our own change: no need to drop the rest)
            except OSError:
                pass

    def held(self) -> int:
        return len(self._mem)

    @staticmethod
    def _save_json(path, obj):
        try:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f)
            os.replace(tmp, path)
        except OSError:
            pass

    def set_crest_style(self, key: str, style: str):
        """One club's style from the Crests page ("" = use the main setting)."""
        if style in crispmod.STYLES:
            self.styles[key] = style
        else:
            self.styles.pop(key, None)
        try:
            tmp = self._styles_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.styles, f)
            os.replace(tmp, self._styles_file)
        except OSError:
            pass
        self.forget(key)

    def set_style(self, style: str):
        style = str(style or "smooth").lower()
        style = style if style in crispmod.STYLES else "smooth"
        if style != self.style:
            self.style = style
            self.forget()

    def _remember(self, url, league, abbr, team_id, name: str = ""):
        if made_up(url, team_id):
            return
        k = self.crest_key(league, abbr, team_id)
        old = self.seen.get(k, {})
        if old.get("url") == url and (not name or old.get("name") == name):
            return
        self.seen[k] = {"url": url, "league": league, "abbr": abbr, "id": team_id,
                        "name": name or old.get("name", ""), "drawn": old.get("drawn", today())}
        self._write_seen()

    def _drawn(self, k: str):
        """The board drew this crest today (for the Crests page's "lately"); saved at most once a minute."""
        v = self.seen.get(k)
        d = today()
        if v is not None and v.get("drawn") != d:
            v["drawn"] = d
            self._seen_dirty = self._seen_dirty or time.monotonic()
        if self._seen_dirty and time.monotonic() - self._seen_dirty > 60:
            self._seen_dirty = 0.0
            self._write_seen()

    def _write_seen(self):
        try:
            tmp = self._seen_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.seen, f)
            os.replace(tmp, self._seen_file)
        except OSError:
            pass

    def source(self, url: Optional[str], league: str = "", abbr: str = "", team_id: str = "") -> Optional[Image.Image]:
        """The full-size picture (your own override file first, then ESPN's)."""
        src = self._override(league, abbr, team_id)
        if src is None and url:
            if self.prefer_dark and "/500/" in url:
                src = self._download(url.replace("/500/", "/500-dark/"), quiet=True)
            if src is None:
                src = self._download(url)
        return src

    def is_crest(self, league: str, abbr: str, team_id: str) -> bool:
        return league not in self.NOT_CRESTS and bool(abbr or team_id)

    def build(self, src: Image.Image, size: Tuple[int, int], style: str) -> Image.Image:
        if style == "crisp":
            return crispmod.crisp(src, size[0], size[1])
        if style == "sharp":
            return crispmod.sharp(src, size[0], size[1])
        return crispmod.smooth(src, size[0], size[1])

    # -- processed -------------------------------------------------------
    def get(self, url: Optional[str], size: Tuple[int, int], league: str = "", abbr: str = "",
            team_id: str = "", style: Optional[str] = None, name: str = "") -> Optional[Image.Image]:
        """RGBA image fitted inside size, or None if there is no logo. `name`: the club's name,
        for the Crests page (several clubs can share ESPN's code: STA is three Top 14 clubs)."""
        crest = self.is_crest(league, abbr, team_id)
        if crest and flag_for_club(url, league):
            url = None                    # a country's flag given to a club: no crest, not the flag
        if league == "league" and abbr and self.leagues_seen.get(abbr) != (url or ""):
            self.leagues_seen[abbr] = url or ""
            self._save_json(self._leagues_file, self.leagues_seen)
        asked = style                     # a set style skips hand edits (Crests page comparisons)
        if not style:
            style = (self.styles.get(self.crest_key(league, abbr, team_id)) or self.style) if crest else "smooth"
        key = (url, size, league, abbr, team_id, style, asked, self.small)
        if crest and asked is None:
            self._drawn(self.crest_key(league, abbr, team_id))
        self._watch_overrides()
        with self._lock:
            if key in self._mem:
                self._mem.move_to_end(key)
                return self._mem[key]
        try:
            out = self._draw(url, size, league, abbr, team_id, style, asked, crest, name)
        except NotYet:                    # on its way: not kept, so the next time it's drawn it's there
            return None
        with self._lock:
            self._mem[key] = out
            while len(self._mem) > MEM_MAX:
                self._mem.popitem(last=False)          # the one drawn longest ago
        return out

    def _draw(self, url, size, league: str, abbr: str, team_id: str, style: str, asked, crest: bool, name: str):
        out = None
        if crest:
            self._remember(url, league, abbr, team_id, name)
            if asked is None:
                out = self._pixel(league, abbr, team_id, size)
        if out is None and crest and asked is None and badges.wanted(size, self.small):
            out = self._badge(url, size, league, abbr, team_id)
        if out is None:
            src = self.source(url, league, abbr, team_id)
            if src is not None:
                try:
                    out = self.build(src, size, style)
                except Exception as e:  # never let a strange image stop the board
                    if url not in self._warned:   # once per logo, not every time it's drawn
                        self._warned.add(url)
                        log.warning("crest %s drawn the old way: %s", url, e)
                    out = crispmod.smooth(src, size[0], size[1])
        return out
