# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The touchline boards during your game (Dec 2026, wishlist W01, W02, W04).

- **The substitution board** (W02): when one of your team's subs comes on, the panel becomes the
  fourth official's board for a few seconds - SUBSTITUTION and the minute on the label line, the
  number going off in red with a down arrow, the number coming on in green with an up arrow,
  both surnames underneath. The numbers flash on, as a real board does.
- **The added-time board** (W01): when the fourth official announces the added time (at 45' and
  90'), a framed board with ADDED TIME and "+4" in big green digits, flashing on.
- **The crowd and the referee** (W04): at half time, once, TODAY'S CROWD with the attendance in
  big digits and the referee underneath (either alone if ESPN has only one).

All from the match page the live card already reads every 30 s (`espn.summary`: the line-ups say
who came off for whom, and when; the commentary's added-time lines are kept when the rest of the
commentary is dropped). No new requests. TV Sync holds back a sub or an announcement until the
TV has reached its minute (`filter_plays`), and nothing shows in Spoiler or Recording mode. A sub
or announcement already more than 3 minutes old when the board first sees the game (a restart,
or switching on mid-game) isn't replayed. Settings: `matchDay: {subsBoard, addedTimeBoard,
crowdCard}`, all on. Football only (ESPN's rugby line-ups don't mark replacements this way).
"""
from __future__ import annotations

import logging
import re
from typing import Dict, Iterator, List, Optional, Set, Tuple

from PIL import Image

from . import design, render
from .cards import play_secs, surname

log = logging.getLogger(__name__)

STALE = 180.0          # a sub or announcement this old when first seen isn't shown
SPORTS = ("soccer",)


def _arrow(img, cx: int, y: int, up: bool, col):
    """An arrow 5 dots wide and 8 high (a head of 3 rows on a shaft), pointing up or down."""
    head = [(0, 0), (1, 1), (2, 2)]                     # half-widths, tip first
    rows = [w for _, w in head] + [0] * 5
    if not up:
        rows = rows[::-1]
    for i, half in enumerate(rows):
        design.box(img, cx - half, y + i, cx + half, y + i, col)


def _half(img, x0: int, x1: int, number: str, name: str, col, up: bool, lit: bool):
    mid = (x0 + x1) // 2
    if lit:
        if number:
            w = design.font("display_xl").width(number)
            nx = mid - (w + 7) // 2
            _arrow(img, nx + 2, 12, up, col)
            design.text(img, nx + 7, 9, number, "display_xl", col)
        else:
            _arrow(img, mid - 12, 11, up, col)
            design.text(img, mid - 7, 11, "ON" if up else "OFF", "data_bold", col)
    nm = design.fit(surname(name), "data", x1 - x0 - 1)
    design.text_centre(img, x0, x1, 25, nm, "data", design.c("INK"))


def _ease_back(t: float) -> float:
    """0 to 1 with a slight overshoot: the board pushed up a touch too far, then settling."""
    t = min(1.0, max(0.0, t))
    s = 1.4
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def _shifted(img: Image.Image, dy: int) -> Image.Image:
    out = render.canvas(img.width, img.height)
    out.paste(img, (0, dy))
    return out


def _rise(img: Image.Image, n: int = 12, step: float = 0.045) -> List[Tuple[Image.Image, float]]:
    """The board held up into view from below the panel (W141)."""
    h = img.height
    return [(_shifted(img, int(round((1 - _ease_back(i / (n - 1))) * h))), step) for i in range(n)]


def _drop(img: Image.Image, n: int = 8, step: float = 0.04) -> List[Tuple[Image.Image, float]]:
    """...and lowered away."""
    h = img.height
    return [(_shifted(img, int(round((i / (n - 1)) ** 2 * h))), step) for i in range(1, n)]


def _roll_in(dark: Image.Image, lit: Image.Image, y0: int, y1: int, n: int = 12,
             step: float = 0.05) -> List[Tuple[Image.Image, float]]:
    """The lit digits rolling up into place between rows y0 and y1 (a mechanical board's numbers)."""
    out = []
    band = lit.crop((0, y0, lit.width, y1))
    hh = y1 - y0
    for i in range(n):
        t = 1 - (1 - i / (n - 1)) ** 2
        img = dark.copy()
        sh = int(round((1 - t) * hh))
        if hh - sh > 0:
            img.paste(band.crop((0, 0, band.width, hh - sh)), (0, y0 + sh))
        out.append((img, step))
    return out


def sub_frames(sub: dict, abbr: str, w: int = 128, h: int = 32) -> List[Tuple[Image.Image, float]]:
    """One substitution as the fourth official's board (W141): it rises into view, the numbers roll up,
    flash once, hold, then the board is lowered away."""
    red, green = design.ident("CARD_RED"), design.c("LIVE")
    minute = (sub.get("clock") or "").strip()

    def frame(lit: bool) -> Image.Image:
        img = render.canvas(w, h)
        design.label(img, "SUBSTITUTION", ("%s %s" % (abbr, minute)).strip(), right_col=design.c("INK"),
                     right_role="label" if w < 96 else "data")
        _half(img, 0, w // 2 - 2, sub.get("off_no") or "", sub.get("off") or "", red, False, lit)
        _half(img, w // 2 + 1, w - 1, sub.get("on_no") or "", sub.get("on") or "", green, True, lit)
        return img

    on, off = frame(True), frame(False)
    return (_rise(off) + _roll_in(off, on, 8, 24) + [(off, 0.15), (on, 4.0)] + _drop(on))


def added_frames(minutes: int, w: int = 128, h: int = 32) -> List[Tuple[Image.Image, float]]:
    """The added-time board (W141): framed, ADDED TIME; it rises into view, the digits roll from +0 up to
    +minutes, flash on, hold, then it's lowered away."""
    x0, x1 = w // 2 - 34, w // 2 + 33

    def frame(n: Optional[int]) -> Image.Image:
        img = render.canvas(w, h)
        design.box(img, x0, 1, x1, h - 2, design.c("RULE"))
        design.box(img, x0 + 1, 2, x1 - 1, h - 3, (0, 0, 0))
        design.text_centre(img, x0, x1, 4, "ADDED TIME", "label", design.c("QUIET"))
        if n is not None:
            design.text_centre(img, x0, x1, 12, "+%d" % n, "display_xl", design.c("LIVE"))
        return img

    off = frame(None)
    out = _rise(frame(0))
    steps = list(range(0, minutes + 1))
    for a, b in zip(steps, steps[1:]):                       # +0 -> +1 -> ... rolling up, quicker each time
        pair = render.canvas(w, h * 2)
        pair.paste(frame(a), (0, 0))
        pair.paste(frame(b), (0, h))
        n = 4 if minutes > 6 else 6
        for i in range(1, n + 1):
            sh = int(round(i / n * h))
            img = frame(None)
            img.paste(pair.crop((x0 + 2, 12 + sh, x1 - 1, 26 + sh)), (x0 + 2, 12))
            out.append((img, 0.03 if minutes > 6 else 0.04))
    on = frame(minutes)
    return out + [(off, 0.15), (on, 0.35), (off, 0.15), (on, 2.5)] + _drop(on)


def crowd_frames(attendance: Optional[int], referee: str, w: int = 128, h: int = 32) -> List[Tuple[Image.Image, float]]:
    """Half time: the attendance in big digits and the referee underneath."""
    img = render.canvas(w, h)
    if attendance:
        design.label(img, "TODAY'S CROWD", "")
        design.text_centre(img, 0, w - 1, 9, "{:,}".format(attendance), "display_xl", design.c("INK"))
        if referee:
            design.text_centre(img, 0, w - 1, 25, design.fit("REF " + _ref(referee), "data", w - 2), "data",
                               design.c("QUIET"))
    else:
        design.label(img, "REFEREE", "")
        design.text_centre(img, 0, w - 1, 13, design.fit(_ref(referee), "data_bold", w - 2), "data_bold",
                           design.c("INK"))
    return [(img, 6.0)]


def _ref(name: str) -> str:
    """'Anthony Taylor' -> 'A. TAYLOR'."""
    parts = (name or "").strip().split()
    if len(parts) >= 2:
        return "%s. %s" % (parts[0][0].upper(), " ".join(parts[1:]).upper())
    return (name or "").upper()


class Frames:
    """A scene of frames drawn beforehand."""

    def __init__(self, frames: List[Tuple[Image.Image, float]], why: str):
        self._frames, self.why = frames, why

    def frames(self, W, H) -> Iterator[Tuple[Image.Image, float]]:
        for img, d in self._frames:
            yield img, d


def _half_time(g) -> bool:
    d = (getattr(g, "detail", "") or "").upper().replace(" ", "").replace("-", "")
    return d in ("HT", "HALFTIME") or "HALFTIME" in d


REPLAY_STALE = 420.0   # a goal this old when its shot reaches ESPN's commentary isn't replayed


class Touchline:
    """What's new on the touchline in your games, each shown once."""

    def __init__(self):
        self.subs_on = self.added_on = self.crowd_on = True
        self.replay_on = self.shotmap_on = self.var_on = self.moments_on = False
        self._seen: Dict[str, Set] = {}
        self._first: Dict[str, float] = {}

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.subs_on = cfg.get("subsBoard", True) is not False
        self.added_on = cfg.get("addedTimeBoard", True) is not False
        self.crowd_on = cfg.get("crowdCard", True) is not False
        self.replay_on = cfg.get("goalReplay", False) is True          # W08, Premium (goalreplay.py)
        self.shotmap_on = cfg.get("shotMap", False) is True            # W11, Premium
        self.var_on = cfg.get("varScreen", False) is True                # W05, Premium (varscreen.py)
        self.moments_on = cfg.get("bigMoments", False) is True          # W137, Premium (theatre.py)
        from . import premium
        for name in ("kits", "kicktee"):                                 # W18 shirts, W06 the kicker's tee
            k = premium.module(name)
            if k is not None:
                k.configure(cfg)

    def scenes(self, g, sport: str, summ: dict, favs, tv=None, hide: bool = False, w: int = 128, key: str = "") -> list:
        """The touchline boards due in this game now (each once), for the front of its live card."""
        if hasattr(g, "women"):
            from .leagues import womens
            g.women = g.women or womens(key, g.home.name or "", g.away.name or "")
        if hide or sport not in SPORTS or not summ or w < 128:
            return []
        gid = str(getattr(g, "id", ""))
        seen = self._seen.setdefault(gid, set())
        first = gid not in self._first
        now = getattr(g, "clock_secs", None) or play_secs({"clock": getattr(g, "clock", "") or ""}) or 0.0
        if first:
            self._first[gid] = now
        fresh = lambda p: (play_secs(p) or 0) >= now - STALE  # noqa: E731
        out = []
        mine = {}
        for side in (g.home, g.away):
            if any(side.matches(k) for k in favs):
                mine[str(side.id)] = side.abbr
        if self.subs_on and mine:
            subs = [s for s in summ.get("subs") or [] if s.get("team") in mine]
            if tv is not None:
                subs = tv.filter_plays(g, subs)
            for s in subs:
                key = ("sub", s.get("team"), s.get("off"), s.get("on"))
                if key in seen:
                    continue
                seen.add(key)
                if fresh(s):
                    out.append(Frames(sub_frames(s, mine[s["team"]]), "substitution"))
        if self.added_on:
            ann = [dict(a, kind="added") for a in summ.get("added_time") or []]
            if tv is not None:
                ann = tv.filter_plays(g, ann)
            for a in ann:
                key = ("added", a.get("period"))
                if key in seen:
                    continue
                seen.add(key)
                if fresh(a) and a.get("minutes"):
                    out.append(Frames(added_frames(int(a["minutes"])), "added time"))
        if self.crowd_on and _half_time(g) and ("crowd",) not in seen:
            seen.add(("crowd",))
            if summ.get("attendance") or summ.get("referee"):
                out.append(Frames(crowd_frames(summ.get("attendance"), summ.get("referee") or ""), "the crowd"))
        if (self.replay_on or self.shotmap_on or self.moments_on) and sport == "soccer":
            out += self._replays(g, summ, tv, seen, now, mine)
        if self.moments_on and sport == "soccer":
            out += self._red_cards(g, summ, tv, seen, now, mine)
        if self.var_on and sport == "soccer":
            out += self._var(g, summ, tv, seen, now)
        if len(self._seen) > 20:                 # games long over
            for k in list(self._seen)[:-10]:
                self._seen.pop(k, None)
                self._first.pop(k, None)
        return out

    def _replays(self, g, summ: dict, tv, seen: set, now: float, mine=None) -> list:
        """Premium (goalreplay.py): each goal in the game on a mini pitch once its shot is in ESPN's
        commentary (W08), and every shot at half time (W11). Goals against too, in their colours.
        With the big moment gallery (theatre.py, W137): a penalty in three beats in place of the replay
        (saved and missed ones too), and after a goal's replay the scorer's shirt, the scorer and the shots."""
        from . import premium
        rp = premium.module("goalreplay")
        th = premium.module("theatre") if self.moments_on else None
        shots = summ.get("shots") or []
        if rp is None or not shots:
            return []
        if tv is not None:
            shots = tv.filter_plays(g, shots)        # never ahead of the score on your TV
        out = []
        ids = set((mine or {}).keys())
        if self.replay_on or th is not None:
            for s in shots:
                pen = th is not None and s.get("pen") and s.get("kind") in ("goal", "on", "off")
                if (s.get("kind") != "goal" and not pen) or not s.get("id"):
                    continue
                key = ("replay", s["id"])
                if key in seen:
                    continue
                seen.add(key)
                if (play_secs(s) or 0) >= now - REPLAY_STALE:
                    got = []
                    try:
                        if pen:
                            got = [th.penalty_scene(g, s, summ, ids)]
                        else:
                            got = [rp.replay_scene(g, s, summ)]
                            if th is not None:
                                got.append(th.goal_story(g, s, summ, ids))
                    except Exception as e:
                        log.warning("goal replay: %s", e)
                    out += [sc for sc in got if sc is not None]
        if self.shotmap_on and _half_time(g) and ("shotmap",) not in seen:
            seen.add(("shotmap",))
            try:
                sc = rp.shotmap_scene(g, shots, "HALF TIME")
            except Exception as e:
                log.warning("shot map: %s", e)
                sc = None
            if sc is not None:
                out.append(sc)
        return out

    def _red_cards(self, g, summ: dict, tv, seen: set, now: float, mine=None) -> list:
        """Premium (theatre.py, W137): a red card in the game - the card, then the team's shape a man down."""
        from . import premium
        th = premium.module("theatre")
        reds = [p for p in summ.get("plays") or [] if p.get("kind") == "red"]
        if th is None or not reds:
            return []
        if tv is not None:
            reds = tv.filter_plays(g, reds)
        out = []
        for p in reds:
            key = ("red", p.get("team"), p.get("player"), p.get("clock"))
            if key in seen:
                continue
            seen.add(key)
            if (play_secs(p) or 0) < now - REPLAY_STALE:
                continue
            try:
                sc = th.red_card_scene(g, p, summ, set((mine or {}).keys()))
            except Exception as e:
                log.warning("red card: %s", e)
                sc = None
            if sc is not None:
                out.append(sc)
        return out

    def _var(self, g, summ: dict, tv, seen: set, now: float) -> list:
        """Premium (varscreen.py, W05): each VAR decision ESPN reports in the game, once, when it
        reaches the commentary (and your TV, with TV Sync on)."""
        from . import premium
        vs = premium.module("varscreen")
        calls = summ.get("var") or []
        if vs is None or not calls:
            return []
        if tv is not None:
            calls = tv.filter_plays(g, calls)
        out = []
        for c in calls:
            key = ("var", c.get("id") or c.get("clock"))
            if key in seen:
                continue
            seen.add(key)
            if (play_secs(c) or 0) < now - REPLAY_STALE:
                continue
            try:
                sc = vs.scene(g, c)
            except Exception as e:
                log.warning("VAR screen: %s", e)
                sc = None
            if sc is not None:
                out.append(sc)
        return out
