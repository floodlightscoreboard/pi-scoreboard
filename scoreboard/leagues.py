# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""ESPN league registry.

Short names you can use as `league:` in config.yaml. Anything not listed can be
added in config with `sport:` and `espnLeague:` (see README). Rugby leagues use
numeric ESPN ids; run `python3 tools/find_leagues.py rugby` for the full list.
"""
from __future__ import annotations

from typing import Dict, NamedTuple, Optional


class League(NamedTuple):
    sport: str          # ESPN sport path, e.g. "soccer"
    espn: str           # ESPN league slug or numeric id
    name: str           # display name
    short: str          # short label for the panel
    home_first: bool    # UK convention (home on the left) vs US (away on the left)
    weekly: bool = False  # NFL / college football: ESPN returns the current week by default


LEAGUES: Dict[str, League] = {
    # --- Rugby union (ESPN numeric ids, checked Oct 2026) ---
    "prem":            League("rugby", "267979", "Gallagher Premiership", "PREM", True),
    "urc":             League("rugby", "270557", "United Rugby Championship", "URC", True),
    "championscup":    League("rugby", "271937", "Champions Cup", "CHAMPS CUP", True),
    "challengecup":    League("rugby", "272073", "Challenge Cup", "CHALL CUP", True),
    "top14":           League("rugby", "270559", "Top 14", "TOP 14", True),
    "sixnations":      League("rugby", "180659", "Six Nations", "6 NATIONS", True),
    "nationschamp":    League("rugby", "17567", "Nations Championship", "NATIONS", True),
    "tests":           League("rugby", "289234", "International Tests", "TESTS", True),
    "rugbychamp":      League("rugby", "244293", "The Rugby Championship", "RUGBY CHAMP", True),
    "superrugby":      League("rugby", "242041", "Super Rugby Pacific", "SUPER RUGBY", True),
    "rwc":             League("rugby", "164205", "Rugby World Cup", "RWC", True),
    "wrwc":            League("rugby", "289237", "Women's Rugby World Cup", "WRWC", True),
    "lions":           League("rugby", "268565", "British & Irish Lions", "LIONS", True),
    "npc":             League("rugby", "270563", "NPC", "NPC", True),
    "mlr":             League("rugby", "289262", "Major League Rugby", "MLR", False),
    # --- Football (soccer) ---
    "epl":             League("soccer", "eng.1", "Premier League", "EPL", True),
    "efl":             League("soccer", "eng.2", "Championship", "EFL", True),
    "league1":         League("soccer", "eng.3", "League One", "LGE 1", True),
    "league2":         League("soccer", "eng.4", "League Two", "LGE 2", True),
    "facup":           League("soccer", "eng.fa", "FA Cup", "FA CUP", True),
    "eflcup":          League("soccer", "eng.league_cup", "Carabao Cup", "EFL CUP", True),
    "spfl":            League("soccer", "sco.1", "Scottish Premiership", "SPFL", True),
    "laliga":          League("soccer", "esp.1", "La Liga", "LALIGA", True),
    "bundesliga":      League("soccer", "ger.1", "Bundesliga", "BUNDES", True),
    "bundesliga2":     League("soccer", "ger.2", "2. Bundesliga", "BUNDES 2", True),
    "dfbpokal":        League("soccer", "ger.dfb_pokal", "DFB Pokal", "POKAL", True),
    "seriea":          League("soccer", "ita.1", "Serie A", "SERIE A", True),
    "ligue1":          League("soccer", "fra.1", "Ligue 1", "LIGUE 1", True),
    "ucl":             League("soccer", "uefa.champions", "Champions League", "UCL", True),
    "europa":          League("soccer", "uefa.europa", "Europa League", "UEL", True),
    "conference":      League("soccer", "uefa.europa.conf", "Conference League", "UECL", True),
    "euro":            League("soccer", "uefa.euro", "UEFA Euro", "EURO", True),
    "nationsleague":   League("soccer", "uefa.nations", "Nations League", "NATIONS LGE", True),
    "worldcup":        League("soccer", "fifa.world", "FIFA World Cup", "WORLD CUP", True),
    "euroq":           League("soccer", "uefa.euroq", "Euro Qualifying", "EURO Q", True),
    "friendlies":      League("soccer", "fifa.friendly", "International Friendly", "FRIENDLY", True),
    "wwc":             League("soccer", "fifa.wwc", "Women's World Cup", "WWC", True),
    "mls":             League("soccer", "usa.1", "MLS", "MLS", False),
    # --- US sports ---
    "nfl":             League("football", "nfl", "NFL", "NFL", False, weekly=True),
    "ncaaf":           League("football", "college-football", "College Football", "NCAAF", False, weekly=True),
    "ufl":             League("football", "ufl", "UFL", "UFL", False, weekly=True),
    "nba":             League("basketball", "nba", "NBA", "NBA", False),
    "wnba":            League("basketball", "wnba", "WNBA", "WNBA", False),
    "ncaam":           League("basketball", "mens-college-basketball", "NCAA Men's Basketball", "NCAAM", False),
    "ncaaw":           League("basketball", "womens-college-basketball", "NCAA Women's Basketball", "NCAAW", False),
    "nhl":             League("hockey", "nhl", "NHL", "NHL", False),
    "mlb":             League("baseball", "mlb", "MLB", "MLB", False),
}

# Golf / racing use the leaderboard board instead
LEADERBOARDS: Dict[str, League] = {
    "pga":    League("golf", "pga", "PGA Tour", "PGA", False),
    "liv":    League("golf", "liv", "LIV Golf", "LIV", False),
    "dpwt":   League("golf", "eur", "DP World Tour", "DPWT", False),
    "lpga":   League("golf", "lpga", "LPGA", "LPGA", False),
    "f1":     League("racing", "f1", "Formula 1", "F1", False),
    "indycar": League("racing", "irl", "IndyCar", "INDY", False),
    "nascar": League("racing", "nascar-premier", "NASCAR Cup", "NASCAR", False),
}


# Fight night (Dec 2026, W33): the cards ESPN carries, one event at a time.
FIGHTS: Dict[str, League] = {
    "ufc":    League("mma", "ufc", "UFC", "UFC", False),
}


# Tennis (Dec 2026, W28): the tours' scoreboards (the Grand Slams are on both).
TENNIS: Dict[str, League] = {
    "atp":    League("tennis", "atp", "ATP Tour", "ATP", False),
    "wta":    League("tennis", "wta", "WTA Tour", "WTA", False),
}


WOMENS = {"wrwc", "wwc", "wnba", "ncaaw", "wta"}


def womens(key: str, *names: str) -> bool:
    """A women's competition: one of the board's own, or a league or team that says so (England Women)."""
    return str(key or "").lower() in WOMENS or any("women" in str(n or "").lower() for n in (key,) + names)


def of_address(url: str) -> Optional[League]:
    """The competition an ESPN address is about, or None: .../sports/rugby/17567/scoreboard, .../sports/soccer/leagues/eng.1/..."""
    bits = [b for b in str(url or "").split("?")[0].split("/") if b]
    if "sports" not in bits:
        return None
    bits = [b for b in bits[bits.index("sports") + 1:] if b != "leagues"]
    if len(bits) < 2:
        return None
    return next((lg for table in (LEAGUES, LEADERBOARDS, FIGHTS, TENNIS) for lg in table.values()
                 if (lg.sport, lg.espn) == (bits[0], bits[1])), None)


def resolve(cfg: dict, table: Dict[str, League]) -> League:
    key = str(cfg.get("league", "")).lower()
    if key in table:
        lg = table[key]
        # allow overriding the label / orientation from config
        return lg._replace(
            name=cfg.get("name", lg.name),
            short=cfg.get("shortName", lg.short),
            home_first=cfg.get("homeFirst", lg.home_first),
        )
    if cfg.get("sport") and cfg.get("espnLeague"):
        return League(
            str(cfg["sport"]), str(cfg["espnLeague"]), cfg.get("name", str(cfg["espnLeague"])),
            cfg.get("shortName", cfg.get("name", str(cfg["espnLeague"]))[:10].upper()),
            bool(cfg.get("homeFirst", True)), bool(cfg.get("weekly", False)),
        )
    raise ValueError("Unknown league %r - use one of: %s, or give sport + espnLeague"
                     % (key, ", ".join(sorted(table))))
