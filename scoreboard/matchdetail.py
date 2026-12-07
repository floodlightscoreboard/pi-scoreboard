# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Match detail for chosen teams: a live ticker (score, TV channel, scorers, cards)
and the line-ups before kick-off.

config.yaml:
    matchDetail:
      enabled: true
      teams: [Northampton Saints, Manchester United]   # default: your favoriteTeams
      lineups: true          # line-ups on the countdown board once announced
      lineupSubs: false      # include the bench / replacements
      feed: pages            # your game's events as still pages (Floodlight); scroll = the old ticker
      tickerDelay: "30ms"
      tv:                    # UK channel per competition - ESPN only lists US channels
        prem: TNT SPORTS
        ucl: TNT SPORTS
"""
from __future__ import annotations

from typing import Dict, List, Optional

from PIL import Image, ImageDraw

from . import design, fonts, render
from .config import duration
from .espn import Game, Team


class MatchDetail:
    def __init__(self, cfg: Optional[dict], favourites: List[str]):
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", True))
        self.teams = [str(t) for t in (cfg.get("teams") or favourites or [])]
        self.lineups = bool(cfg.get("lineups", True))
        self.subs = bool(cfg.get("lineupSubs", False))
        self.delay = duration(cfg.get("tickerDelay"), 0.03)
        self.feed = "scroll" if str(cfg.get("feed", "pages")).lower() in ("scroll", "ticker") else "pages"   # P1.1
        self.feed_time = duration(cfg.get("feedTime"), 6.0)
        self.tv: Dict[str, str] = {str(k).lower(): str(v) for k, v in (cfg.get("tv") or {}).items() if v}
        self.espn_tv = bool(cfg.get("useEspnTv", False))

    def wants(self, g: Game) -> bool:
        return self.enabled and bool(self.teams) and g.involves(self.teams)

    def tv_for(self, league_key: str, summary: Optional[dict] = None) -> str:
        tv = self.tv.get(league_key.lower(), "")
        if not tv and self.espn_tv and summary and summary.get("tv"):
            tv = summary["tv"][0]
        return tv.upper()


# ------------------------------------------------------------------ icons
def _sprite(w, h):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


BALL = ("..WWWWW..",
        ".WWWGWWW.",
        "WWWGGGWWW",
        "WGWGGGWGW",
        "GGWWWWWGG",
        "WWWWWWWWW",
        "WWGWWWGWW",
        ".WGGWGGW.",
        "..WWWWW..")


def icon(kind: str) -> Image.Image:
    if kind in ("goal", "own_goal"):
        # a pixel-art football: white with a centre panel and part-panels round the edge,
        # in grey rather than black so the ball keeps its round outline on an unlit panel
        s, _ = _sprite(9, 9)
        for y, row in enumerate(BALL):
            for x, ch in enumerate(row):
                if ch != ".":
                    s.putpixel((x, y), (240, 240, 240, 255) if ch == "W" else (70, 70, 70, 255))
        return s
    if kind == "try":
        s, d = _sprite(12, 8)
        d.ellipse([0, 0, 11, 7], fill=(150, 75, 30, 255))
        d.line([(4, 3), (7, 3)], fill=(255, 255, 255, 255))
        return s
    if kind in ("yellow", "red"):
        s, d = _sprite(6, 9)
        d.rectangle([0, 0, 5, 8], fill=design.ident("CARD_YELLOW" if kind == "yellow" else "CARD_RED_ICON") + (255,))
        return s
    if kind == "tv":
        s, d = _sprite(11, 9)
        d.rectangle([0, 0, 10, 6], outline=(0, 172, 240, 255))
        d.line([(3, 8), (7, 8)], fill=(0, 172, 240, 255))
        d.point((5, 7), fill=(0, 172, 240, 255))
        return s
    return _sprite(1, 1)[0]


KICK_TAG = {"penalty": "PEN", "drop_goal": "DG", "conversion": "CON"}


def _surname(name: str) -> str:
    return (name or "").strip().split(" ")[-1].upper() if name else ""


def _piece(parts, H, f, lead: Optional[Image.Image] = None, gap=3) -> Image.Image:
    """An optional icon followed by coloured text segments, centred vertically."""
    strip = render.text_strip(parts, f, H)
    if lead is None:
        return strip
    out = render.canvas(lead.width + gap + strip.width, H)
    render.paste(out, lead, (0, (H - lead.height) // 2))
    out.paste(strip, (lead.width + gap, 0))
    return out


def team_colour(t: Team):
    return render.brighten(render.hex_color(t.color, render.GREY), 110)


# ----------------------------------------------------------------- ticker
def ticker_strip(g: Game, league_short: str, tv: str, plays: List[dict], home_first: bool,
                 H: int, live_text: str) -> Image.Image:
    """UCL  [tv] TNT SPORTS  ATM 1-2 MUN 67'  (ball) MUN FERNANDES 23'  (card) ATM KOKE 31' ..."""
    f = fonts.font("7x13B")
    left, right = (g.home, g.away) if home_first else (g.away, g.home)
    pieces = [_piece([(league_short, render.YELLOW)], H, f)]
    if tv:
        pieces.append(_piece([(tv, render.CYAN)], H, f, icon("tv")))
    pieces.append(_piece([(left.abbr + " ", render.WHITE), (left.score or "0", render.WHITE), ("-", render.GREY),
                          (right.score or "0", render.WHITE), (" " + right.abbr, render.WHITE),
                          ("  " + live_text, render.GREEN)], H, f))
    teams = {g.home.id: g.home, g.away.id: g.away}
    rugby = any(p.get("kind") in ("try", "conversion", "penalty", "drop_goal") for p in plays)
    for p in plays:
        kind = p.get("kind")
        if rugby and kind == "conversion":
            continue          # keeps the ticker short: tries, kicks at goal and cards
        t = teams.get(p.get("team"))
        abbr = t.abbr if t else ""
        col = team_colour(t) if t else render.GREY
        name = _surname(p.get("player")) or ("OWN GOAL" if kind == "own_goal" else "")
        parts = [(abbr + " ", col)]
        if kind in KICK_TAG:
            parts.append((KICK_TAG[kind] + " ", render.YELLOW))
        parts += [(name, render.WHITE)]
        if kind == "own_goal" and name != "OWN GOAL":
            parts.append((" (OG)", render.GREY))
        parts.append((" " + p.get("clock", ""), render.GREY))
        lead = icon(kind) if kind in ("goal", "own_goal", "try", "yellow", "red") else None
        pieces.append(_piece(parts, H, f, lead))
    return render.hstack(pieces, 14, H)


# ---------------------------------------------------------------- line-ups
def lineup_strip(teams: List[Team], lineups: dict, logo, subs: bool, H: int) -> Optional[Image.Image]:
    """[logo] MAN UTD 4-2-3-1  1 ONANA  2 DALOT ... for each team that has a team sheet."""
    f, fn = fonts.font("7x13B"), fonts.font("6x10")
    pieces = []
    for t in teams:
        lu = lineups.get(t.id)
        if not lu:
            continue
        lg = logo(t)
        if lg is not None:
            box = render.canvas(H, H)
            render.paste(box, lg, ((H - lg.width) // 2, (H - lg.height) // 2))
            pieces.append(box)
        title = (t.short_name or t.name or t.abbr).upper()
        if lu["formation"]:
            title += " " + lu["formation"]
        pieces.append(_piece([(title, render.YELLOW)], H, f))
        groups = [(lu["starters"], render.WHITE)]
        if subs and lu["subs"]:
            groups.append((lu["subs"], render.GREY))
        for gi, (players, col) in enumerate(groups):
            if gi:
                pieces.append(_piece([("SUBS", render.DIM)], H, f))
            for p in players:
                num = render.text_strip([(str(p["jersey"]) if p["jersey"] else "", render.GREY)], fn, H)
                name = [(p["name"], col)] + ([(" (C)", render.YELLOW)] if p["captain"] else [])
                nm = render.text_strip(name, f, H)
                pieces.append(render.hstack([num, nm], 3, H) if p["jersey"] else nm)
    if not pieces:
        return None
    return render.hstack(pieces, 9, H)
