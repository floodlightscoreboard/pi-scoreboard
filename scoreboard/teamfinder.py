# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Find teams by name across ESPN's club competitions - for the Setup page and the
celebration test buttons. Team lists are cached for a day."""
from __future__ import annotations

from typing import Dict, List, Optional

from .espn import Team
from .leagues import LEAGUES

# Where to look for a club, and which competitions its countdown should cover.
# key: (sport, home league) -> competitions for the countdown board
CLUB_LEAGUES = {
    "rugby": ["prem", "urc", "top14", "superrugby", "championscup", "challengecup"],
    "soccer": ["epl", "efl", "league1", "league2", "spfl", "laliga", "seriea", "bundesliga", "ligue1", "mls",
               "ucl", "europa"],
    "intl-rugby": ["sixnations", "nationschamp", "tests"],
    "intl-soccer": ["nationsleague", "euro", "worldcup", "euroq"],       # national football teams (12 Nov 2026)
    # the US sports (us-sports-design.md): ESPN's sport names
    "football": ["nfl"],
    "basketball": ["nba", "wnba"],
    "hockey": ["nhl"],
    "baseball": ["mlb"],
}
COUNTDOWN_LEAGUES: Dict[str, List[str]] = {
    "prem": ["prem", "championscup", "challengecup"],
    "urc": ["urc", "championscup", "challengecup"],
    "top14": ["top14", "championscup", "challengecup"],
    "superrugby": ["superrugby"],
    "epl": ["epl", "ucl", "europa", "conference", "facup", "eflcup"],
    "efl": ["efl", "facup", "eflcup"],
    "league1": ["league1", "facup", "eflcup"],
    "league2": ["league2", "facup", "eflcup"],
    "spfl": ["spfl", "ucl", "europa", "conference"],
    "laliga": ["laliga", "ucl", "europa"],
    "seriea": ["seriea", "ucl", "europa"],
    "bundesliga": ["bundesliga", "ucl", "europa", "dfbpokal"],
    "ligue1": ["ligue1", "ucl", "europa"],
    "mls": ["mls"],
    "sixnations": ["sixnations", "nationschamp", "tests"],
    "nationschamp": ["sixnations", "nationschamp", "tests"],
    "tests": ["sixnations", "nationschamp", "tests"],
    "nationsleague": ["nationsleague", "worldcup", "euro", "euroq", "friendlies"],
    "euro": ["nationsleague", "worldcup", "euro", "euroq", "friendlies"],
    "worldcup": ["nationsleague", "worldcup", "euro", "euroq", "friendlies"],
    "euroq": ["nationsleague", "worldcup", "euro", "euroq", "friendlies"],
}
# words that say which sport is meant: "England football", "England rugby", "Giants NFL"
SPORT_WORDS = {"football": "soccer", "soccer": "soccer", "fc": "soccer", "rugby": "rugby", "union": "rugby",
               "nfl": "football", "american": "football", "nba": "basketball", "basketball": "basketball",
               "nhl": "hockey", "hockey": "hockey", "ice": "hockey", "mlb": "baseball", "baseball": "baseball"}
GROUPS_FOR = {"soccer": ("soccer", "intl-soccer"), "rugby": ("rugby", "intl-rugby"), "football": ("football",),
              "basketball": ("basketball",), "hockey": ("hockey",), "baseball": ("baseball",)}


def split_sport(text: str):
    """("England", "soccer") from "England football"; the name as typed and "" when no sport word."""
    words = (text or "").split()
    sport = ""
    while len(words) > 1 and words[-1].lower().strip("()") in SPORT_WORDS:
        w = words.pop().lower().strip("()")
        if w == "fc" and not sport:                  # "Crawley Town FC" is a name, not a sport
            words.append(w.upper())
            break
        sport = sport or SPORT_WORDS[w]
    return " ".join(words), sport


def find_all(ctx, text: str) -> List[dict]:
    """Every team of that name, one per sport (for Setup › Teams: "England" is England (football) and
    England (rugby)): [{"team", "league", "sport", "national"}]. A sport word in the text narrows it.
    The US sports only when asked for (a name like "Giants" or "Kings" would match the wrong club)."""
    name, sport = split_sport(text)
    key = name.strip().lower()
    if not key:
        return []
    groups = GROUPS_FOR[sport] if sport else ("rugby", "intl-rugby", "soccer", "intl-soccer")
    out, sports = [], set()
    for group in groups:
        for lg in CLUB_LEAGUES.get(group, []):
            if LEAGUES.get(lg) is None or LEAGUES[lg].sport in sports:
                continue
            hit = next((t for t in teams(ctx, lg) if t.matches(key)), None)
            if hit is not None:
                sports.add(LEAGUES[lg].sport)
                out.append({"team": hit, "league": lg, "sport": LEAGUES[lg].sport, "national": group.startswith("intl-")})
                break
    return out


def teams(ctx, league: str) -> List[Team]:
    lg = LEAGUES.get(league)
    if not lg:
        return []
    try:
        return ctx.espn.teams(lg)
    except Exception:
        return []


def countdown_leagues(league: str) -> List[str]:
    return [k for k in COUNTDOWN_LEAGUES.get(league, [league]) if k in LEAGUES]


def find(ctx, name: str, sport: str = "") -> Optional[dict]:
    """{'team': Team, 'league': key, 'sport': 'rugby'|'soccer'|'football'...} for the first match, or None.
    Without a sport, the US sports aren't searched (a name like "Giants" or "Kings" would match the wrong club)."""
    name, said = split_sport(name)
    sport = sport or said
    key = name.strip().lower()
    if not key:
        return None
    if sport in ("football", "basketball", "hockey", "baseball"):
        order = (sport,)
    else:
        order = ("soccer", "intl-soccer", "rugby", "intl-rugby") if sport == "soccer" else \
            (("rugby", "intl-rugby") if sport == "rugby" else ("rugby", "intl-rugby", "soccer", "intl-soccer"))
    groups = list(order)
    for group in groups:
        for lg in CLUB_LEAGUES.get(group, []):
            for t in teams(ctx, lg):
                if t.matches(key):
                    return {"team": t, "league": lg, "sport": LEAGUES[lg].sport}
    return None
