# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""First-run Setup page (/setup): pick your teams, where you are and what to show,
written into config.yaml in one go. It can be run again at any time; it only
changes the things it asks about."""
from __future__ import annotations

import re
from typing import Any, Dict, List

from . import datefmt, metno, pimodel, settings, teamfinder, yamledit, yourteams
from .leagues import LEAGUES


# Competitions offered in the team picker, by group
PICKER = [
    ("Rugby clubs", ["prem", "urc", "top14", "superrugby"]),
    ("Rugby nations", ["sixnations", "tests"]),
    ("Football", ["epl", "efl", "league1", "league2", "spfl", "laliga", "seriea", "bundesliga", "ligue1", "mls"]),
    ("Football nations", ["nationsleague", "euro", "worldcup"]),            # England (football), 12 Nov 2026
    ("US sports", ["nfl", "nba", "nhl", "mlb"]),            # NHL and MLB: score cards and the basics for now
]
SIX = ["England", "France", "Ireland", "Italy", "Scotland", "Wales"]


def _boards(cfg: dict) -> List[dict]:
    return [b if isinstance(b, dict) else {} for b in cfg.get("boards") or []]


def _group(b: dict) -> str:
    kind = str(b.get("type", "")).lower()
    if kind == "league":
        lg = LEAGUES.get(str(b.get("league", "")).lower())
        sport = lg.sport if lg else str(b.get("sport", ""))
        return {"rugby": "Rugby", "soccer": "Football"}.get(sport, "US sports")
    if kind == "leaderboard":
        return "Golf and racing"
    return "Other boards"


def _pin_set(cfg: dict) -> bool:
    from . import pin
    return pin.enabled(cfg)


def state(app) -> dict:
    with open(app.config_path, encoding="utf-8") as f:
        cfg = yamledit._load(f) or {}
    boards = _boards(cfg)
    teams = []
    for b in boards:
        if str(b.get("type", "")).lower() == "countdown" and b.get("team"):
            lgs = [str(x) for x in b.get("leagues") or []]
            lg = LEAGUES.get(lgs[0].lower()) if lgs else None
            teams.append({"name": str(b["team"]), "league": lgs[0] if lgs else "", "sport": lg.sport if lg else ""})
    listed_mode = isinstance(cfg.get("yourTeams"), list)        # Your teams (P1.3)
    yt = yourteams.from_config(cfg)
    six = (yt.nationals() or [""])[0] if listed_mode else str(cfg.get("sixNationsTeam", "England") or "")
    def is_six(name, sport):
        return name.lower() == str(six).lower() and sport in ("", "rugby")
    if listed_mode:
        teams = [t for t in teams if not is_six(t["name"], t["sport"])]
    for t in (yt.mine() if listed_mode else (cfg.get("sportsDefaults") or {}).get("favoriteTeams") or []):
        sp = getattr(t, "sport", "")
        if not is_six(str(t), sp) and not any(x["name"].lower() == str(t).lower() and
                                              (not sp or not x["sport"] or x["sport"] == sp) for x in teams):
            teams.append({"name": str(t), "league": "", "sport": sp})
    weather = next((b for b in boards if str(b.get("type", "")).lower() == "weather"), None)
    fpl = next((b for b in boards if str(b.get("type", "")).lower() == "fpl"), None)
    text = next((b for b in boards if str(b.get("type", "")).lower() == "text"), None)
    listed = []
    for i, b in enumerate(boards):
        kind = str(b.get("type", "")).lower()
        if kind in ("countdown",):
            continue
        listed.append({"index": i, "title": settings.board_title(b), "kind": kind, "group": _group(b),
                       "league": str(b.get("league", "")).lower(), "on": b.get("enabled", True) is not False})
    return {
        "done": cfg.get("setupDone", True) is not False,
        "teams": teams,
        "picker": [{"group": g, "leagues": [{"key": k, "name": LEAGUES[k].name} for k in ks if k in LEAGUES]}
                   for g, ks in PICKER],
        "countdownLeagues": {k: teamfinder.countdown_leagues(k) for _, ks in PICKER for k in ks},
        "place": {"label": str((weather or {}).get("label") or ""), "lat": (weather or {}).get("latitude"),
                  "lon": (weather or {}).get("longitude"), "timezone": str(cfg.get("timezone") or "")},
        "boards": listed,
        "fpl": str((fpl or {}).get("teamId") or "") if fpl and (fpl.get("enabled", True) is not False) else "",
        "hasFpl": fpl is not None,
        "welcome": str((text or {}).get("text") or "") if text else "",
        "hasWelcome": text is not None,
        "rivals": yt.rivals() if listed_mode else
        [str(r) for r in ((cfg.get("occasions") or {}).get("rivals") or []) if str(r).strip()],
        "six": six,
        "sixTeams": SIX,
        "panel": panel_state(cfg),
        "pinSet": _pin_set(cfg),
        "dateFormat": str(cfg.get("dateFormat") or "auto"),
        "dateAuto": "us" if datefmt.order_for(dict(cfg, dateFormat="auto")) == "mdy" else "uk",
    }


PITCHES = [2.0, 2.5, 3.0, 4.0, 5.0, 6.0]


def panel_state(cfg: dict) -> dict:
    """The Your panel step: which layout the settings match, the adapter, Pi, pitch, upside down."""
    from . import panels as zones
    from .display import HATS, PI_SLOWDOWN, PRESETS, logical_size, preset_of
    hw = dict(cfg.get("display") or {})
    maps = [m.strip().lower() for m in str(hw.get("pixelMapperConfig") or "").split(";")]
    slow = int(hw.get("gpioSlowdown", 4) or 0)
    pi = "pi5" if pimodel.is_pi5() else \
        next((k for k, v in PI_SLOWDOWN.items() if v == slow), "pi4" if slow >= 3 else "pi3")
    presets = []
    for key, p in PRESETS.items():
        w, h = logical_size({"rows": p["rows"], "cols": p["cols"], "chainLength": p["chainLength"],
                             "parallel": p["parallel"], "pixelMapperConfig": p["map"]})
        presets.append({"key": key, "label": p["label"], "w": w, "h": h, "pw": p["cols"], "ph": p["rows"],
                        "use": zones.short(w, h)})
    w, h = logical_size(hw)
    return {"preset": preset_of(hw), "presets": presets, "size": "%dx%d" % (w, h),
            "hat": str(hw.get("hardwareMapping") or "adafruit-hat"), "hats": HATS, "pi": pi,
            "pitch": float(hw.get("pitchMm", 4) or 4), "pitches": PITCHES, "upside": "rotate:180" in maps}


def panel_changes(cfg: dict, panel: dict) -> List[tuple]:
    """config.yaml changes for the Your panel step (only what's different)."""
    from .display import HATS, PI_SLOWDOWN, PRESETS, apply_preset
    hw = dict(cfg.get("display") or {})
    out: List[tuple] = []
    key = str(panel.get("preset") or "")
    upside = bool(panel.get("upside"))
    if key and key not in PRESETS:
        raise ValueError("pick a panel layout")
    from .display import preset_of
    if key and preset_of(hw) == key:
        key = ""                            # already set up that way (maybe written differently): keep it
    if key:
        for k, v in apply_preset(hw, key, upside).items():
            cur = hw.get(k, {"pixelMapperConfig": "", "parallel": 1, "chainLength": 1}.get(k))
            if v == "" and k == "pixelMapperConfig" and not cur:
                continue
            if cur != v:
                out.append((("display", k), v))
    else:                                   # a layout of your own: only turn it round if asked
        maps = [m.strip() for m in str(hw.get("pixelMapperConfig") or "").split(";") if m.strip()]
        has = any(m.lower() == "rotate:180" for m in maps)
        if upside != has:
            maps = [m for m in maps if m.lower() != "rotate:180"] + (["Rotate:180"] if upside else [])
            out.append((("display", "pixelMapperConfig"), ";".join(maps)))
    hat = str(panel.get("hat") or "")
    if hat:
        if hat not in [h for h, _ in HATS]:
            raise ValueError("pick the board the panel plugs into")
        if hat != hw.get("hardwareMapping"):
            out.append((("display", "hardwareMapping"), hat))
    pi = str(panel.get("pi") or "")
    if pi:
        if pi not in PI_SLOWDOWN:
            raise ValueError("pick the Pi")
        if int(hw.get("gpioSlowdown", -1) if hw.get("gpioSlowdown") is not None else -1) != PI_SLOWDOWN[pi]:
            out.append((("display", "gpioSlowdown"), PI_SLOWDOWN[pi]))
    if panel.get("pitch") not in (None, ""):
        pitch = float(panel["pitch"])
        if pitch not in PITCHES:
            raise ValueError("pick the panel pitch")
        if float(hw.get("pitchMm", 4) or 4) != pitch:
            out.append((("display", "pitchMm"), pitch))
    return out


def team_list(app, league: str) -> List[dict]:
    return [{"name": t.name, "abbr": t.abbr, "id": t.id} for t in teamfinder.teams(app.ctx, league) if t.name]


def places(app, q: str) -> List[dict]:
    """Towns and villages for the place search (OpenStreetMap's Nominatim, via metno.places): only
    when the Search button is pressed, never as you type, as its usage policy asks."""
    return metno.places(app.ctx, q, n=8)


_NAME = re.compile(r"^[A-Za-z0-9 .&'()\-]{2,60}$")
_TZ = re.compile(r"^[A-Za-z_]+(/[A-Za-z0-9_+\-]+){0,2}$")


def _countdown_block(indent: int, team: str, leagues: List[str]) -> str:
    pad = " " * indent
    return ("%s# Countdown to the next %s match (also drives the match-day show)\n"
            "%s- type: countdown\n"
            "%s  team: %s\n"
            "%s  style: crests\n"
            "%s  leagues: [%s]\n"
            "%s  lookAheadDays: 14\n"
            '%s  boardDelay: "8s"\n\n') % (pad, team, pad, pad, yamledit.fmt(team), pad, pad,
                                            ", ".join(leagues), pad, pad)


def apply(app, body: Dict[str, Any], validate=None) -> dict:
    """Write the Setup page's answers. Returns {'restart': bool}."""
    teams = body.get("teams") or []
    if not isinstance(teams, list) or len(teams) > 8:
        raise ValueError("pick up to 8 teams")
    clean_teams = []
    for t in teams:
        name = str((t or {}).get("name") or "").strip()
        league = str((t or {}).get("league") or "").strip().lower()
        if not _NAME.match(name):
            raise ValueError("unusual team name: %s" % name[:30])
        if league and league not in LEAGUES:
            raise ValueError("unknown competition for %s" % name)
        clean_teams.append((name, league))
    place = body.get("place") or None
    if place is not None:
        try:
            lat, lon = float(place["lat"]), float(place["lon"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("pick a place from the list")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("pick a place from the list")
        label = str(place.get("label") or "").strip()[:24]
        tz = str(place.get("timezone") or "").strip()
        if tz and not _TZ.match(tz):
            tz = ""
        country = str(place.get("country") or "").strip().upper()
        if not re.match(r"^[A-Z]{2}$", country):
            country = ""
    fpl = str(body.get("fpl") or "").strip()
    if fpl and not fpl.isdigit():
        raise ValueError("the FPL team ID is a number, e.g. 1234567")
    welcome = body.get("welcome")
    if welcome is not None:
        welcome = str(welcome).strip()[:60]
    datef = body.get("dateFormat")
    if datef is not None and datef not in datefmt.CHOICES:
        raise ValueError("pick how dates are written")
    six = body.get("six")
    if six is not None and six not in SIX + [""]:
        raise ValueError("pick a Six Nations team")
    on = body.get("boards") or {}
    panel = body.get("panel") if isinstance(body.get("panel"), dict) else None
    rivals = body.get("rivals")
    if rivals is not None:
        if not isinstance(rivals, list) or len(rivals) > 8:
            raise ValueError("pick up to 8 rivals")
        mine = {n.lower() for n, _ in clean_teams}
        seen, clean_rivals = set(), []
        for r in rivals:
            name = str(r or "").strip()
            if not _NAME.match(name):
                raise ValueError("unusual rival name: %s" % name[:30])
            if name.lower() in mine:
                raise ValueError("%s is one of your teams - it can't be a rival too" % name)
            if name.lower() not in seen:
                seen.add(name.lower())
                clean_rivals.append(name)
        rivals = clean_rivals

    with settings._lock:
        text = open(app.config_path, encoding="utf-8").read()
        cfg = yamledit._load(text) or {}
        boards = _boards(cfg)
        old_tz = str(cfg.get("timezone") or "")
        changes: List[tuple] = []
        names = [n for n, _ in clean_teams]
        listed_mode = isinstance(cfg.get("yourTeams"), list)        # Your teams (P1.3): one list
        if not listed_mode:
            changes.append((("sportsDefaults", "favoriteTeams"), names))
            if rivals is not None and rivals != [str(r) for r in ((cfg.get("occasions") or {}).get("rivals") or [])]:
                changes.append((("occasions", "rivals"), rivals))     # derbies, Rival watch, the Director
            if isinstance(cfg.get("matchDetail"), dict):
                changes.append((("matchDetail", "teams"), names))
        for k, v in (on.items() if isinstance(on, dict) else []):
            i = int(k)
            if 0 <= i < len(boards) and str(boards[i].get("type", "")).lower() != "countdown":
                changes.append((("boards", i, "enabled"), bool(v)))
        for i, b in enumerate(boards):
            kind = str(b.get("type", "")).lower()
            if kind == "weather" and place is not None:
                changes += [(("boards", i, "latitude"), lat), (("boards", i, "longitude"), lon),
                            (("boards", i, "location"), ""), (("boards", i, "enabled"), True)]
                if label:
                    changes.append((("boards", i, "label"), label))
            if kind == "fpl":
                changes.append((("boards", i, "enabled"), bool(fpl)))
                if fpl:
                    changes.append((("boards", i, "teamId"), int(fpl)))
            if kind == "text" and welcome:
                changes.append((("boards", i, "text"), welcome))
        if place is not None and tz:
            changes.append((("timezone",), tz))
        if place is not None and country:
            changes.append((("country",), country))      # for dates: month first in the US (datefmt.py)
        if datef is not None:
            changes.append((("dateFormat",), datef))
        if six is not None and not listed_mode:
            changes.append((("sixNationsTeam",), six))
        changes.append((("setupDone",), True))
        panel_ch = panel_changes(cfg, panel) if panel is not None else []
        changes += panel_ch
        new = yamledit.apply(text, changes)
        nationals: List[str] = []
        if listed_mode:
            old = yourteams.YourTeams(cfg["yourTeams"])
            entries = []

            keep = {(e["name"].lower(), e["role"], e.get("sport", "")): e for e in old.entries}

            def add(name, role, sport=""):
                e = keep.get((name.lower(), role, sport)) or keep.get((name.lower(), role, ""))
                d = {"name": name, "role": role, "without": list(e["off"]) if e else []}
                if sport:
                    d["sport"] = sport
                entries.append(d)
            old_six = str((old.nationals() or [""])[0])
            six_now = old_six if six is None else six
            for n, lg in clean_teams:
                sport = LEAGUES[lg].sport if lg in LEAGUES else ""
                if n.lower() == six_now.lower() and sport in ("", "rugby"):
                    continue
                national = yourteams.is_national_league(lg) or (not lg and n in old.nationals())
                add(n, "national" if national else "club", sport)
                if national:
                    nationals.append(yourteams.key(n, sport))
            if six_now:                           # your Six Nations team: the first national team
                was = keep.get((six_now.lower(), "national", "rugby")) or keep.get((six_now.lower(), "national", "")) or {}
                entries.insert(next((i for i, e in enumerate(entries) if e["role"] == "national"), len(entries)),
                               {"name": six_now, "role": "national", "sport": "rugby",   # the Six Nations: rugby
                                "without": list(was.get("off") or [])})
                nationals.insert(0, yourteams.key(six_now, "rugby"))
            for r in (old.rivals() if rivals is None else rivals):
                add(r, "rival")
            for g in old.golfers():
                add(g, "golfer")
            new = yourteams.write(new, entries)

        # countdown boards: one per team, where the first one was (or before the first league)
        data = yamledit._load(new) or {}
        bl = _boards(data)
        old = [i for i, b in enumerate(bl) if str(b.get("type", "")).lower() == "countdown"]
        if old:
            at = old[0]
        else:
            at = next((i for i, b in enumerate(bl) if str(b.get("type", "")).lower() == "league"), len(bl))
        indent = yamledit.item_indent(new, ["boards"])
        new = yamledit.remove_items(new, ["boards"], old)
        boards_for = list(clean_teams)
        for n in nationals:                       # your national team's match day (P1.3)
            sp = getattr(n, "sport", "")
            if not any(str(n).lower() == t.lower() and (not sp or not lg or LEAGUES[lg].sport == sp)
                       for t, lg in boards_for):
                boards_for.append((str(n), ""))
        for k, (name, league) in enumerate(boards_for):
            sp = LEAGUES[league].sport if league in LEAGUES else ""
            if name in nationals and (not league or yourteams.is_national_league(league)):
                nat_sport = sp or next((getattr(n, "sport", "") for n in nationals if str(n).lower() == name.lower()), "")
                new = yamledit.insert_item(new, ["boards"], at + k,
                                           _countdown_block(indent, name, yourteams.national_leagues(nat_sport)))
                continue
            lgs = teamfinder.countdown_leagues(league) if league else []
            if not lgs:
                hit = teamfinder.find(app.ctx, name)
                lgs = teamfinder.countdown_leagues(hit["league"]) if hit else []
            if not lgs:
                continue
            new = yamledit.insert_item(new, ["boards"], at + k, _countdown_block(indent, name, lgs))
        new = re.sub(r"\n{3,}", "\n\n", new)
        if validate is not None:
            validate(yamledit._load(new))
        if new != text:
            settings._write(app.config_path, new)
    return {"restart": bool(place is not None and tz and tz != old_tz) or bool(panel_ch),
            "panel": bool(panel_ch)}
