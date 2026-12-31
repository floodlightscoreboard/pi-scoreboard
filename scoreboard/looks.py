# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The retro looks (W47/W48, Premium): Teletext, amber dot-matrix and split-flap.

A look is for the whole board, chosen in Settings › Look next to Floodlight and Classic, and drawn
on top of the Floodlight layouts. The drawing is the premium pack's (retro.py); this file is the
free board's side of it: which look is on, and the places the board asks the look first.

  * the label line becomes Teletext's page header (design.label);
  * the finished frame goes through the look's colours (Teletext's eight, or amber);
  * some boards have the look's own pages: the clock, the weather, your live game, the table...;
  * crests become blocks in club colours;
  * Teletext's page search ("P300... P302") when a board starts, and split-flap's flips when a
    tile's character changes.

Celebrations, your GIFs and Spotify stay as they are. Without the pack, or with the look off,
every hook here answers "no" and the board draws as before. Nothing here ever stops a board: a
look that fails to draw is logged and the board's own drawing is used.
"""
import logging
from typing import List, Optional

log = logging.getLogger(__name__)

LOOKS = (("none", "Off (Floodlight or Classic)"), ("teletext", "Teletext"),
         ("amber", "Amber dot-matrix"), ("splitflap", "Split-flap"))
NAMES = tuple(k for k, _ in LOOKS)
LEFT_ALONE = ("gifs", "spotify")              # boards drawn as they are in every look

# Teletext page numbers: each board gets its own (the clock is the index page)
PAGES = {"clock": 100, "text": 101, "fixtures": 310, "fpl": 320, "weather": 401, "stocks": 220,
         "countdown": 150, "fights": 390, "tennis": 380, "cricket": 360, "leaderboard": 370}
SPORT_PAGES = {"soccer": 302, "rugby": 330, "football": 340, "basketball": 345, "hockey": 350,
               "baseball": 355, "cricket": 360, "racing": 365, "golf": 370}

_state = {"look": "none", "page": 100, "title": "", "sub": (0, 0), "prev": 100}


def _pack():
    from . import premium
    return premium.module("retro")


def set_look(name) -> str:
    """The look in force: 'none' unless it's one we know and the pack can draw it."""
    from . import design
    name = str(name or "none").lower()
    if name not in NAMES or name == "none" or _pack() is None:
        name = "none"
    _state["look"] = name
    design._look_label = _label if name == "teletext" else None
    return name


def configure(cfg: dict) -> str:
    return set_look((cfg.get("display") or {}).get("retroLook", "none"))


def look() -> str:
    return _state["look"]


def on() -> bool:
    return _state["look"] != "none"


def _call(fn: str, *args, **kw):
    """The pack's fn(*args) for the look in force, or None (no pack, an older pack, or it failed)."""
    if not on():
        return None
    mod = _pack()
    f = getattr(mod, fn, None) if mod is not None else None
    if f is None:
        return None
    try:
        return f(_state["look"], *args, **kw)
    except Exception as e:
        log.warning("retro look %s: %s failed: %s", _state["look"], fn, e)
        return None


# ------------------------------------------------------------------ pages (Teletext)
def page_for(board) -> int:
    kind = getattr(board, "kind", "")
    if kind == "league":
        lg = getattr(board, "lg", None)
        return SPORT_PAGES.get(getattr(lg, "sport", ""), 303)
    return PAGES.get(kind, 199)


def title_for(board) -> str:
    kind = getattr(board, "kind", "")
    if kind == "league":
        lg = getattr(board, "lg", None)
        return str(getattr(lg, "short", "") or getattr(board, "name", "")).upper()
    return {"clock": "INDEX", "text": "NEWS", "fixtures": "COMING UP", "weather": "WEATHER", "fpl": "FPL",
            "stocks": "MARKETS", "countdown": "COUNTDOWN"}.get(kind, str(getattr(board, "name", "")).upper())


def page() -> int:
    return _state["page"]


def sub() -> tuple:
    return _state["sub"]


def set_sub(i: int, n: int) -> None:
    """The page being shown, for Teletext's 1/4 counter."""
    _state["sub"] = (int(i), int(n))


def begin(now, scenes: list, why, W: int, H: int, ctx=None) -> list:
    """A board (or anything else) is about to play: its page number, and in Teletext the page
    search in front of a board from the rotation. Returns the scenes to play."""
    if not on():
        return scenes
    board = now[1] if now and now[0] == "board" else None
    prev = _state["page"]
    if board is not None:
        _state["page"], _state["title"] = page_for(board), title_for(board)
    elif now and now[0] == "live":
        _state["page"], _state["title"] = 302, "LIVE"
    _state["sub"] = (0, len(scenes))
    if board is None or _state["look"] != "teletext" or not why or why[0] not in ("rotation", "between"):
        return scenes
    if getattr(board, "kind", "") in LEFT_ALONE or prev == _state["page"]:
        return scenes
    intro = _call("intro", prev, _state["page"], W, H, ctx)
    _state["prev"] = prev
    return list(intro or []) + list(scenes)


def _label(img, left: str, right: str, right_col, right_role: str) -> bool:
    """design.label in the Teletext look: the page header. True when it drew it."""
    return bool(_call("header", img, _state["page"], left or _state["title"], right, right_col))


# ------------------------------------------------------------------ the frame
def frame(img, kind: str = ""):
    """The finished frame in the look's colours (Teletext's eight, or amber). Unchanged when no
    look is on, for boards left alone, and if the pack can't."""
    if not on() or kind in LEFT_ALONE:
        return img
    out = _call("colours", img)
    return img if out is None else out


def flips(prev, img) -> list:
    """Split-flap: the in-between frames for tiles whose character changed since `prev`."""
    if _state["look"] != "splitflap" or prev is None:
        return []
    return list(_call("flips", prev, img) or [])


# ------------------------------------------------------------------ the boards' hooks
def board_scenes(board) -> Optional[List]:
    """The look's own pages for this board, or None for the board's own."""
    if not on() or getattr(board, "kind", "") in LEFT_ALONE:
        return None
    return _call("board_scenes", board)


def prefetch(board) -> None:
    """Before a board: anything its page in the look needs from the internet (the P401 map's places)."""
    _call("prefetch", board)


def live_card(mday, g, key: str, lg, favs, t: float, hide: bool):
    return _call("live_card", mday, g, key, lg, favs, t, hide)


def table(board, groups, live):
    return _call("table", board, groups, live)


def crest(w: int, h: int, text: str, colour):
    """A crest as a block in the club's colour, or None to draw the crest."""
    return _call("crest", w, h, text, colour)
