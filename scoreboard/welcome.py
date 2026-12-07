# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The title page (control-site redesign step 5): "You're all set." after Finish setup, replayable from Setup.

`summary(app)` gives the page its few facts (teams followed, boards in the loop, when night begins, the welcome
message), the LED player for your first team's sport (`static/players/<sport>.json`: a footballer, a rugby player,
a quarterback, a basketball player, a hockey player, a batter, a golfer or a racing driver) and the kit to dress
them in: your first team's colours as the league tables have them (yours from Setup › Colours, else the board's
built-in club colours), else read from its crest.
"""
from __future__ import annotations

import io
import json
import logging
import os
from typing import Dict, List, Optional, Tuple

from . import design

log = logging.getLogger(__name__)

RED = design.ident("PLAYER_RED")
# one LED player per sport the board covers, by ESPN's sport name ("soccer" is football, "football" is American)
SPORTS = ("soccer", "rugby", "football", "basketball", "hockey", "baseball", "golf", "racing")
_ART: Dict[str, dict] = {}


def player(sport: str) -> dict:
    """The LED player for a sport (soccer if it's one the board has no player for): {"sport", "label", "roles",
    "levels", "base", "kit"}; `base` gives this sport's fixed colours (the ball, the stick), `kit` says how its kit
    differs (basketball shorts match the vest, hockey breezers are dark)."""
    sport = sport if sport in SPORTS else "soccer"
    if sport not in _ART:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "players", sport + ".json"),
                  encoding="utf-8") as f:
            _ART[sport] = json.load(f)
    return _ART[sport]


def _sport_of(key: str) -> Optional[str]:
    from .leagues import LEADERBOARDS, LEAGUES
    lg = LEAGUES.get(key) or LEADERBOARDS.get(key)
    return lg.sport if lg else None


def team_sport(app, name: str) -> Optional[str]:
    """The sport one of your teams plays: from its countdown board's competitions, else from the competition the
    board last saw it in on ESPN. None if the board can't tell yet."""
    from . import espn
    n = " ".join(str(name or "").lower().split())
    for b in app.boards:
        if getattr(b, "kind", "") == "countdown" and " ".join(str(getattr(b, "team", "")).lower().split()) == n:
            for _k, lg in getattr(b, "leagues", []) or []:
                return lg.sport
    v = espn.CLUBS.get(n)
    if v is None:                                   # "Saints" for "Northampton Saints"
        for k2, v2 in list(espn.CLUBS.items()):
            if k2.startswith(n + " ") or n.startswith(k2 + " ") or k2 == n.replace(" fc", ""):
                v = v2
                break
    return _sport_of(v[1]) if v else None


def main_sport(app, mine: List[dict], golfers: List[str]) -> str:
    """Your first team's sport; with no team, golf if you follow golfers, else the first sport in the rotation;
    else football."""
    if mine:
        sp = team_sport(app, str(mine[0].get("name", "")))
        if sp:
            return sp
    elif golfers:
        return "golf"
    for b in app.boards:
        lg = getattr(b, "lg", None)
        if getattr(b, "enabled", True) and lg is not None and getattr(lg, "sport", "") in SPORTS:
            return lg.sport
    return "soccer"
WHITE = design.ident("PLAYER_WHITE")


def _sat(c) -> float:
    mx, mn = max(c), min(c)
    return 0.0 if mx == 0 else (mx - mn) / mx


def _lum(c) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def crest_colours(png: bytes) -> List[Tuple[int, int, int]]:
    """The crest's main colours, most used first (opaque pixels only, near-identical shades merged)."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGBA").resize((48, 48))
    px = [p[:3] for p in im.getdata() if p[3] > 200]
    if not px:
        return []
    q = Image.new("RGB", (len(px), 1))
    q.putdata(px)
    pal = q.quantize(colors=6, method=Image.MEDIANCUT)
    counts = sorted(pal.getcolors() or [], reverse=True)
    p = pal.getpalette() or []
    out: List[Tuple[int, int, int]] = []
    for n, i in counts:
        c = tuple(p[i * 3:i * 3 + 3])
        if len(c) == 3 and all(sum(abs(a - b) for a, b in zip(c, o)) > 60 for o in out):
            out.append(c)
    return out


def _hue(c) -> float:
    import colorsys
    return colorsys.rgb_to_hsv(*(v / 255.0 for v in c))[0]


def kit_from(colours: List[Tuple[int, int, int]]) -> dict:
    """Shirt (S), trim (H), shorts (W), socks (D), sock band (O) from a crest's colours: the strongest colour is
    the shirt; the trim is the next colour of a clearly different hue (gold on green, white on red), else white;
    shorts are white unless the shirt is."""
    vivid = [c for c in colours if _sat(c) > 0.35 and 40 < _lum(c) < 235]
    if not vivid:
        return {}
    shirt = vivid[0]
    trim = WHITE
    for c in colours:
        if c == shirt or _lum(c) < 35:                 # black outlines aren't a trim colour
            continue
        dh = abs(_hue(c) - _hue(shirt))
        dh = min(dh, 1 - dh)
        if _sat(c) > 0.35 and dh > 0.09:              # a different colour, not a lighter or darker shade
            trim = c
            break
    light = _lum(shirt) > 200
    return {"S": list(shirt), "H": list(trim), "W": list(trim if light else WHITE),
            "D": [int(v * 0.85) for v in shirt], "O": list(trim)}


def kit_of(cols) -> dict:
    """The kit from a club's colours listed shirt first (yours from the Colours page, or the board's built-in
    list): the first is the shirt, the next clearly different one the trim, else white."""
    cols = [tuple(int(v) for v in c) for c in cols or [] if c]
    if not cols:
        return {}
    shirt = cols[0]
    light = _lum(shirt) > 200
    trim = next((c for c in cols[1:] if sum(abs(a - b) for a, b in zip(c, shirt)) > 60),
                design.ident("PLAYER_TRIM") if light else WHITE)
    return {"S": list(shirt), "H": list(trim), "W": list(trim if light else WHITE),
            "D": [int(v * 0.85) for v in shirt], "O": list(trim)}


def team_kit(app, name: str, sport: str) -> dict:
    """A team's kit for the title page, the way the league tables colour it: yours (Setup › Colours, teamColours
    in config.yaml), else the board's built-in club colours (shirt first: Northampton green with gold), else read
    from the crest (its main colour as the shirt, which a gold-backed crest can get wrong)."""
    from . import home, style
    try:
        cols, _src = style.kit_source(name, sport=sport)
    except Exception:
        cols = None
    if cols:
        return kit_of(cols)
    k = home.crest_for_name(app, name)
    png = home.crest_png(app, k) if k else None
    if png:
        try:
            return kit_from(crest_colours(png))
        except Exception as ex:
            log.debug("kit from crest %s: %s", k, ex)
    return {}


def summary(app, cfg: dict) -> dict:
    from .yourteams import from_config
    ents = from_config(cfg).to_config()
    mine = [e for e in ents if e.get("role") in ("club", "national")]
    sport = main_sport(app, mine, [str(e.get("name", "")) for e in ents if e.get("role") == "golfer"])
    kit, team = {}, ""
    for i, e in enumerate(mine[:3]):                   # your first team's colours (the next if none are known yet)
        name = str(e.get("name", ""))
        kit = team_kit(app, name, sport if i == 0 else (team_sport(app, name) or sport))
        if kit:
            team = name
            break
    disp = cfg.get("display") or {}
    night = "sunset" if str(disp.get("nightMode", "fixed")) == "sunset" else str(disp.get("nightFrom") or "")
    text = next((b for b in (cfg.get("boards") or []) if isinstance(b, dict) and str(b.get("type", "")).lower() == "text"
                 and b.get("enabled", True) is not False), None)
    boards = sum(1 for b in app.boards if b.enabled)
    return {"teams": len(mine), "names": [str(e.get("name", "")) for e in mine][:3], "boards": boards,
            "night": night, "welcome": str((text or {}).get("text") or "").replace("|", " "), "kit": kit,
            "kitTeam": team, "done": cfg.get("setupDone", True) is not False, "sport": sport, "art": player(sport)}
