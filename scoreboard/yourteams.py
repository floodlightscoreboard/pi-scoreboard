# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your teams (audit P1.3): one list of every team the board follows, each with a role
and per-feature switches, instead of five separate settings that each did something
different (England, as your Six Nations team, was delayed by TV Sync but not
celebrated, locked onto or hidden by Spoiler mode).

    yourTeams:
      - {name: Northampton Saints, role: club}
      - {name: Manchester United, role: club}
      - {name: England, role: national, sport: rugby}
      - {name: England, role: national, sport: soccer}      # England's football team too
      - {name: Leicester Tigers, role: rival}
      - {name: Rory McIlroy, role: golfer}
      - {name: Bath Rugby, role: club, without: [matchDay]}     # a switch turned off

Roles:
- **club** and **national** are your teams: picked out in yellow everywhere, followed
  by the Director, occasions, the Almanac and the Pulse, and each switch below is on
  unless listed under `without` (not `off`, which YAML reads as false). The first national team is your Six Nations and World
  Cup team.
- **rival**: Rival watch banners, derbies and the Director's rival bonus.
- **golfer**: picked out on golf leaderboards, with their own card.

`sport` (optional): soccer, rugby, football (NFL), basketball, hockey or baseball. A team with
its sport only matches that sport's games, so England (football) and England (rugby) are
two teams you can follow either or both of (12 Nov 2026); without it a name matches in any
sport, as it always did.

Switches (club and national): `live` (the board locks onto the live game: live card
and match feed), `celebrate` (animations and fireworks instead of an alert banner),
`tvSync` (shown as your TV has it), `spoiler` (hidden by Spoiler mode and "Hide their
scores") and `matchDay` (the countdown board and match-day show).

The old settings (sportsDefaults.favoriteTeams, the countdown boards' teams,
occasions.rivals, sixNationsTeam, worldCupTeam, golfPlayers) are what a config
without `yourTeams` still uses, read the way they always were; tools/update_config.py
moves them into `yourTeams` (configVersion 3). With `yourTeams`, `effective()` fills
the old settings in from it when the config is loaded, so everything that reads them
agrees with the list.
"""
from __future__ import annotations

import copy
from typing import Dict, Iterable, List, Optional

ROLES = ("club", "national", "rival", "golfer")
SPORTS = ("soccer", "rugby", "football", "basketball", "hockey", "baseball")
MINE = ("club", "national")
SWITCHES = {
    "live": "Lock onto the live game",
    "celebrate": "Celebrations",
    "tvSync": "TV Sync",
    "spoiler": "Hidden by Spoiler mode",
    "matchDay": "Match day show",
}
# the competitions a national team's match day covers when it has no countdown board yet
NATIONAL_LEAGUES = ["sixnations", "nationschamp", "tests", "rwc"]                    # rugby
NATIONAL_SOCCER = ["nationsleague", "worldcup", "euro", "euroq", "friendlies"]       # football
NATIONAL_BY_SPORT = {"rugby": NATIONAL_LEAGUES, "soccer": NATIONAL_SOCCER}


def national_leagues(sport: str = "") -> List[str]:
    return NATIONAL_BY_SPORT.get(sport or "rugby", NATIONAL_LEAGUES)


def is_national_league(key: str) -> bool:
    return key in NATIONAL_LEAGUES or key in NATIONAL_SOCCER


def key(name: str, sport: str = ""):
    """A team's name as the board matches it: with its sport when it has one (espn.TeamKey)."""
    if not sport:
        return name
    from .espn import TeamKey
    return TeamKey(name, sport)
# before yourTeams, your Six Nations / World Cup team only had TV Sync (P0.3)
LEGACY_NATIONAL_OFF = ["live", "celebrate", "spoiler", "matchDay"]


def _key(name: str) -> str:
    return " ".join(str(name or "").lower().split())


class YourTeams:
    def __init__(self, entries: Iterable[dict] = (), from_list: bool = True):
        self.from_list = from_list                 # False: worked out from the old settings
        self.entries: List[dict] = []
        seen = set()
        for e in entries or []:
            if isinstance(e, str):
                e = {"name": e, "role": "club"}
            if not isinstance(e, dict):
                continue
            name = str(e.get("name") or "").strip()
            role = str(e.get("role") or "club").strip().lower()
            sport = str(e.get("sport") or "").strip().lower()
            sport = sport if sport in SPORTS else ""
            if not name or role not in ROLES or (_key(name), role, sport) in seen:
                continue
            seen.add((_key(name), role, sport))
            raw = e.get("without") or e.get("off") or e.get(False) or []     # (YAML reads a bare off: as false)
            off = [s for s in raw if s in SWITCHES] if role in MINE and isinstance(raw, list) else []
            self.entries.append({"name": name, "role": role, "off": off, "sport": sport})

    # ------------------------------------------------------------- reading
    def names(self, *roles: str) -> List[str]:
        """The names, each with its sport where it has one (TeamKey: matched in that sport only)."""
        return [key(e["name"], e.get("sport", "")) for e in self.entries if e["role"] in roles]

    def mine(self) -> List[str]:
        """Your teams: clubs and national teams."""
        return self.names(*MINE)

    def clubs(self) -> List[str]:
        return self.names("club")

    def nationals(self) -> List[str]:
        return self.names("national")

    def rivals(self) -> List[str]:
        return self.names("rival")

    def golfers(self) -> List[str]:
        return self.names("golfer")

    def with_switch(self, switch: str) -> List[str]:
        """Your teams with this switch on."""
        return [key(e["name"], e.get("sport", "")) for e in self.entries if e["role"] in MINE and switch not in e["off"]]

    def entry(self, name: str) -> Optional[dict]:
        """Your team by name (and sport, when the name carries one: England football, not rugby)."""
        k, sport = _key(name), getattr(name, "sport", "")
        hits = [e for e in self.entries if e["role"] in MINE and _key(e["name"]) == k]
        if sport:   # the team in this sport, else one of that name in any sport - never another sport's
            hits = ([e for e in hits if e.get("sport", "") == sport]
                    or [e for e in hits if not e.get("sport", "")])
        return hits[0] if hits else None

    def on(self, name: str, switch: str) -> bool:
        """Is this switch on for the team? A team not in the list (a board's own favouriteTeams,
        say) keeps the old behaviour: everything on."""
        e = self.entry(name)
        return True if e is None else switch not in e["off"]

    def team_on(self, team, switch: str) -> bool:
        """For an ESPN team (matched by code, name or id, as everywhere): on unless it's one of
        yours with the switch off."""
        mine = sorted((e for e in self.entries if e["role"] in MINE), key=lambda e: not e.get("sport", ""))
        hit = next((e for e in mine if team.matches(key(e["name"], e.get("sport", "")))), None)   # its own sport first
        return True if hit is None else switch not in hit["off"]

    def to_config(self) -> List[dict]:
        out = []
        for e in self.entries:
            d = {"name": e["name"], "role": e["role"]}
            if e.get("sport"):
                d["sport"] = e["sport"]
            if e["off"]:
                d["without"] = list(e["off"])
            out.append(d)
        return out


# ===================================================================== from the config
def countdown_teams(cfg: dict) -> List[str]:
    return [str(b.get("team")) for b in (cfg.get("boards") or [])
            if isinstance(b, dict) and str(b.get("type", "")).lower() == "countdown" and b.get("team")]


def legacy(cfg: dict, national_off: Optional[List[str]] = None) -> YourTeams:
    """The list as the old settings describe it. `national_off`: the switches a national team
    starts with off (the old behaviour by default; None in a migration = everything on)."""
    entries: List[dict] = []
    for t in list((cfg.get("sportsDefaults") or {}).get("favoriteTeams") or []) + countdown_teams(cfg):
        entries.append({"name": str(t), "role": "club"})
    six = str(cfg.get("sixNationsTeam", "England") or "")
    rwc = str(cfg.get("worldCupTeam") or "")
    for t in (six, rwc):
        if t and _key(t) not in {_key(e["name"]) for e in entries}:
            entries.append({"name": t, "role": "national",
                            "off": list(LEGACY_NATIONAL_OFF if national_off is None else national_off)})
    for r in ((cfg.get("occasions") or {}).get("rivals") or []):
        entries.append({"name": str(r), "role": "rival"})
    for g in cfg.get("golfPlayers") or []:
        entries.append({"name": str(g), "role": "golfer"})
    return YourTeams(entries, from_list=False)


def from_config(cfg: dict) -> YourTeams:
    if isinstance(cfg.get("yourTeams"), list):
        return YourTeams(cfg["yourTeams"])
    return legacy(cfg)


def effective(cfg: dict) -> dict:
    """The config as the rest of the board reads it: with `yourTeams`, the old settings are
    filled in from the list (the file itself isn't touched)."""
    if not isinstance(cfg.get("yourTeams"), list):
        return cfg
    yt = YourTeams(cfg["yourTeams"])
    out = copy.copy(cfg)
    sd = dict(out.get("sportsDefaults") or {})
    sd["favoriteTeams"] = yt.mine()
    out["sportsDefaults"] = sd
    occ = dict(out.get("occasions") or {})
    occ["rivals"] = yt.rivals()
    out["occasions"] = occ
    nat = [n for n in yt.nationals() if getattr(n, "sport", "") in ("", "rugby")]     # (the rugby ones)
    out["sixNationsTeam"] = nat[0] if nat else ""
    out["worldCupTeam"] = nat[0] if nat else ""
    out["golfPlayers"] = yt.golfers()
    md = out.get("matchDetail")
    if isinstance(md, dict) and "teams" not in md:
        md = dict(md)
        md["teams"] = yt.with_switch("matchDay")
        out["matchDetail"] = md
    # a team's match day off: its countdown board off too
    off = {_key(n) for n in yt.mine() if not yt.on(n, "matchDay")}
    if off and isinstance(out.get("boards"), list):
        boards = []
        for b in out["boards"]:
            if isinstance(b, dict) and str(b.get("type", "")).lower() == "countdown" and _key(b.get("team", "")) in off:
                b = dict(b, enabled=False)
            boards.append(b)
        out["boards"] = boards
    return out


def _countdown_sports(cfg: dict) -> set:
    """(name, sport) for each countdown board, its sport from its competitions."""
    from .leagues import LEAGUES
    out = set()
    for b in cfg.get("boards") or []:
        if isinstance(b, dict) and str(b.get("type", "")).lower() == "countdown" and b.get("team"):
            lgs = [LEAGUES.get(str(k).lower()) for k in b.get("leagues") or []]
            sport = next((lg.sport for lg in lgs if lg is not None), "")
            out.add((_key(b["team"]), sport))
    return out


def missing_countdowns(cfg: dict) -> List[str]:
    """National teams with their match day on but no countdown board in their sport (a board is
    added for them: England (football) gets its own beside England (rugby))."""
    yt = from_config(cfg)
    have = _countdown_sports(cfg)
    out = []
    for n in yt.nationals():
        sport = getattr(n, "sport", "") or "rugby"
        if yt.on(n, "matchDay") and (_key(n), sport) not in have and not (sport == "rugby" and (_key(n), "") in have):
            out.append(n)
    return out


def countdown_block(team: str, indent: str = "  ") -> str:
    """The countdown board for a national team (its sport's competitions), as config.yaml text."""
    return ("%s# Countdown to %s's next match (and the match-day show)\n"
            "%s- type: countdown\n"
            "%s  team: %s\n"
            "%s  style: crests\n"
            "%s  leagues: [%s]\n"
            "%s  lookAheadDays: 14\n"
            '%s  boardDelay: "8s"\n') % (indent, team, indent, indent, team, indent, indent,
                                        ", ".join(NATIONAL_LEAGUES), indent, indent)


def list_text(entries: List[dict]) -> str:
    """The list as config.yaml text: one team a line."""
    from .yamledit import fmt
    if not entries:
        return "yourTeams: []\n"
    return "yourTeams:\n" + "".join("  - %s\n" % fmt(e) for e in entries)


def write(text: str, entries: List[dict]) -> str:
    """config.yaml text with the yourTeams list replaced (added before sportsDefaults if missing),
    every other line left as it was."""
    import re as _re
    from .yamledit import _compose, _line_start
    from yaml.nodes import MappingNode, ScalarNode
    new = list_text(YourTeams(entries).to_config())
    root = _compose(text)
    if isinstance(root, MappingNode):
        for k, v in root.value:
            if isinstance(k, ScalarNode) and k.value == "yourTeams":
                start = _line_start(text, k.start_mark.index)
                end = v.end_mark.index
                if not v.flow_style and v.value:
                    last = v.value[-1]
                    end = last.end_mark.index
                nl = text.find("\n", end - 1 if end and text[end - 1] == "\n" else end)
                end = len(text) if nl < 0 else nl + 1
                return text[:start] + new + text[end:]
    m = _re.search(r"^sportsDefaults:", text, _re.M)
    at = m.start() if m else len(text)
    return text[:at] + new + "\n" + text[at:]


def summary(yt: YourTeams) -> Dict[str, List[str]]:
    return {"clubs": yt.clubs(), "nationals": yt.nationals(), "rivals": yt.rivals(), "golfers": yt.golfers()}
