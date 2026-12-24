# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How much of a show: Essential, Recommended or Full (23 Dec 2026).

The Premium pack's extras are all off until someone switches them on, one at a time, in a long list:
owners bought a show and got a scoreboard. One choice now sets the lot:

    Essential     none of the 41 extras: the board as it comes
    Recommended   33 of them: the big moments, without filling every minute
    Full show     all 41

It's asked once Premium unlocks (/show), offered on Home to owners who haven't picked, and lives at
the top of Setup › Match day and alerts. It saves the settings themselves, so any of them can still be
switched on its own afterwards (that's "your own mix"), and nothing changes until somebody picks.

    state(cfg)              the level the settings add up to, how many are on, whether to ask
    pick(app, level)        save it (all in one go); the settings as they were are kept for Undo
    undo(app)
    first_unlock(dir, on)   the first start with the pack: the 60-second tour plays once

data/showlevel.json: {"pack": true, "picked": "recommended", "later": false, "toured": true, "before": {...}}
"""
from __future__ import annotations

import json
import logging
import os
import threading
from typing import Dict, List, Optional

from . import premium, statefile, yamledit

log = logging.getLogger(__name__)

EXTRAS = ["celebrations.helmets"] + ["matchDay." + k for k in (
    "goalReplay", "shotMap", "kickersTee", "taleOfTheTape", "clinched", "varScreen", "stadium", "duel", "playerCards",
    "weatherEffects", "bigMoments", "titleRace", "finalDay", "recordWatch", "rivalry", "zoneLines", "roadToFinal",
    "championsReel", "scorerFacts", "stickers", "scrapbook", "yearInSport", "tableShuffle", "tifo", "tifoAlways",
    "highlights", "breakingNews", "cupDraw", "diamond", "playoffs", "pixelKits", "sinBinClock", "turningPoint",
    "whileYouSlept", "deadlineDay", "whenYouWatch", "iWasThere", "seasonChart")] + ["halfTimeBoard", "display.idents"]
FULL_ONLY = ("matchDay.weatherEffects", "matchDay.tifoAlways", "matchDay.breakingNews", "matchDay.recordWatch",
             "matchDay.scrapbook", "matchDay.deadlineDay", "display.idents", "halfTimeBoard")
ALSO = ("matchDay.twoLegs", "matchDay.cornerScore", "matchDay.lightsOut")      # free, and off by default: on with Recommended and Full
ALSO_FULL = ("matchDay.typedResults",)       # ...and with Full only

LEVELS = [
    {"id": "essential", "name": "Essential", "count": "No extras",
     "line": "The score, the live card, celebrations and the full-time report.",
     "pick": "The score, the live card and the celebrations you have now."},
    {"id": "recommended", "name": "Recommended", "count": "%d of %d extras" % (len(EXTRAS) - len(FULL_ONLY), len(EXTRAS)),
     "line": "The big moments, without filling every minute.",
     "pick": "Adds goal replays, player cards, the stadium, stickers and the moving table."},
    {"id": "full", "name": "Full show", "count": "All %d extras" % len(EXTRAS),
     "line": "Everything, including breaking news and a tifo before every game.",
     "pick": "Adds breaking news, saved clips, live weather and a tifo before every game."},
]
NAMES = {lv["id"]: lv["name"] for lv in LEVELS}

# Setup › Match day and alerts: the long Match day list in groups, each on its own page. `paths` are settings
# (from any section); `sections` are whole Setup sections.
GROUPS = [
    {"id": "before", "name": "Before kick-off", "what": "Player cards, the stadium, the tifo",
     "paths": ["matchDay." + k for k in ("walkOut", "groundWeather", "taleOfTheTape", "duel", "playerCards", "stadium",
                                         "rivalry", "weatherEffects", "tifo", "tifoAlways", "tifoMessage")]},
    {"id": "during", "name": "During the game", "what": "Goal replays, scorer facts, VAR",
     "paths": ["matchDay.liveCard", "matchDay.liveCardTime", "glance.enabled", "matchDay.cornerScore"] + ["matchDay." + k for k in (
         "subsBoard", "addedTimeBoard", "goalReplay", "bigMoments", "varScreen", "scorerFacts", "pixelKits",
         "kickersTee", "sinBin", "sinBinClock", "redCardTime")]},
    {"id": "fulltime", "name": "Half time and full time", "what": "Stats, shot map, the table moving",
     "paths": ["matchDay." + k for k in ("crowdCard", "statsCard", "pulse", "pulseCaptions", "shotMap", "whatItMeans",
                                         "clinched", "tableShuffle", "turningPoint", "typedResults")]},
    {"id": "season", "name": "The season", "what": "Title race, final day, cup draws",
     "paths": ["matchDay." + k for k in ("titleRace", "finalDay", "seasonChart", "zoneLines", "twoLegs", "cupDraw", "roadToFinal",
                                         "championsReel", "recordWatch", "breakingNews",
                                         "whileYouSlept", "deadlineDay")]},
    {"id": "collection", "name": "Your collection", "what": "Stickers, your tickets, your year in sport",
     "paths": ["matchDay." + k for k in ("stickers", "whenYouWatch", "iWasThere", "yearInSport", "scrapbook")]},
    {"id": "us", "name": "US sports and F1", "what": "Diamond, play-offs, lights out",
     "paths": ["celebrations.helmets", "matchDay.diamond", "matchDay.playoffs", "matchDay.lightsOut",
               "matchDay.lightsOutAfter"]},
    {"id": "timing", "name": "Timing", "what": "When it starts and how long it stays", "timing": True,
     "paths": ["matchDay." + k for k in ("enabled", "startBefore", "sharePanel", "tellOnce", "keepAfter", "highlights",
                                         "highlightsAt", "cardTime", "autoMode", "otherBoards")]},
]
ALSO_HERE = [
    {"id": "live", "name": "Your teams' live games", "sections": ["Your teams' live games"]},
    {"id": "celebrations", "name": "Celebrations and alerts", "sections": ["Celebrations and alerts"]},
    {"id": "predictions", "name": "Prediction league", "sections": ["Prediction league"]},
    {"id": "ticker", "name": "Ticker, line-ups and TV", "sections": ["Ticker, line-ups and TV"]},
]

_lock = threading.Lock()


def _path(key: str) -> tuple:
    return tuple(key.split("."))


def wants(level: str) -> Dict[str, bool]:
    """Every setting a level touches, and whether it's on."""
    if level not in NAMES:
        raise ValueError("pick Essential, Recommended or Full show")
    on = {k: level == "full" or (level == "recommended" and k not in FULL_ONLY) for k in EXTRAS}
    on.update({k: level != "essential" for k in ALSO})
    on.update({k: level == "full" for k in ALSO_FULL})
    return on


def values(cfg: dict) -> Dict[str, bool]:
    return {k: yamledit.get_value(cfg or {}, _path(k)) is True for k in EXTRAS + list(ALSO + ALSO_FULL)}


def level_of(cfg: dict) -> str:
    """essential, recommended or full when the extras add up to one; "own" when they don't."""
    now = values(cfg)
    return next((lv for lv in NAMES if all(now[k] == v for k, v in wants(lv).items() if k in EXTRAS)), "own")


# ------------------------------------------------------------------ what's remembered
def _file(data_dir: str) -> str:
    return os.path.join(data_dir, "showlevel.json")


def _load(data_dir: str) -> dict:
    return statefile.read(_file(data_dir))


def _save(data_dir: str, d: dict) -> None:
    path = _file(data_dir)
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(path + ".tmp", path)
    except OSError as e:
        log.warning("the show level couldn't be remembered: %s", e)


def note(data_dir: str, **kw) -> dict:
    with _lock:
        d = _load(data_dir)
        d.update(kw)
        _save(data_dir, d)
        return d


def first_unlock(data_dir: str, installed: bool) -> bool:
    """Called at every start. True once: the first start with the pack on a board that ran without it."""
    was = _load(data_dir).get("pack")
    if was is not installed:
        note(data_dir, pack=bool(installed))
    return bool(installed) and was is False


def state(cfg: dict, data_dir: str) -> dict:
    """For Setup, Home and /show. `ask`: Home's card, for an owner who hasn't picked and hasn't said Not now."""
    d = _load(data_dir)
    now = values(cfg)
    on, lv = sum(now[k] for k in EXTRAS), level_of(cfg)
    here = premium.installed()
    return {"here": here, "level": lv, "on": on, "of": len(EXTRAS), "picked": d.get("picked") or "",
            "ask": bool(here and not d.get("picked") and not d.get("later") and on < len(EXTRAS)),
            "undo": bool(d.get("before")), "levels": LEVELS,
            "extras": EXTRAS}


# ------------------------------------------------------------------ picking one
def _write(config_path: str, want: Dict[str, bool], validate=None) -> Dict[str, bool]:
    """Save these switches in one go. Returns the ones that changed, as they were."""
    import yaml
    from . import settings
    with settings._lock:
        with open(config_path, encoding="utf-8") as f:
            text = f.read()
        cfg = yaml.safe_load(text) or {}
        now = values(cfg)
        diff = {k: now[k] for k, v in want.items() if now.get(k, False) != v}
        if diff:
            new = yamledit.apply(text, [(_path(k), want[k]) for k in diff])
            if validate is not None:
                validate(yaml.safe_load(new))
            settings._write(config_path, new)
    return diff


def pick(config_path: str, data_dir: str, level: str, validate=None) -> Dict[str, bool]:
    before = _write(config_path, wants(level), validate)
    note(data_dir, picked=level, before={"values": before, "picked": _load(data_dir).get("picked") or ""})
    log.info("the show: %s (%d settings changed)", NAMES[level], len(before))
    return before


def undo(config_path: str, data_dir: str, validate=None) -> None:
    b = statefile.dict_of(_load(data_dir).get("before"))
    known = set(EXTRAS) | set(ALSO) | set(ALSO_FULL)
    want = {k: v is True for k, v in statefile.dict_of(b.get("values")).items() if k in known}
    if want:
        _write(config_path, want, validate)
    note(data_dir, picked=b.get("picked") or "", before=None)
    log.info("the show: put back as it was (%d settings)", len(want))


def groups() -> List[dict]:
    return [dict(g) for g in GROUPS] + [dict(g, also=True) for g in ALSO_HERE]


def group_with(key: str) -> Optional[str]:
    return next((g["id"] for g in GROUPS if key in g["paths"]), None)
