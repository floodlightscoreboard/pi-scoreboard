# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The premium pack: what it adds, whether it's here, and how the free board asks for it.

The free board is complete without the pack. The pack is a folder next to scoreboard/:

    premium/
      PACK.json           {"name": "pi-scoreboard-premium", "version": "2026.11.18.2",
                           "requires": "2026.11.18.2"}   # the oldest free version it works with
      scoreboard/         more modules for the scoreboard package (tvsync.py, director.py...)
      tests/              its own checks and golden pictures

When the pack is here and fits the installed version, its modules join the `scoreboard` package
(scoreboard/__init__.py), after the free ones: a pack can add modules but never replace a free one.
Free code asks for a premium module with `module("tvsync")`, which is None without the pack, and the
board's shared services fall back to stand-ins (absent.py) that do nothing.

`SCOREBOARD_NO_PREMIUM=1` runs the free board even with the pack installed (the free tests use it).
"""
from __future__ import annotations

import importlib
import json
import os
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK_DIR = os.path.join(ROOT, "premium")
MANIFEST = "PACK.json"

# What the pack adds (roadmap 45, agreed 26 Oct 2026; tiers of later features decided 18 Nov).
# key: feature id; modules: its code in the pack; settings: config keys (and the Settings fields)
# that belong to it; boards: board types or board options only the pack has.
FEATURES = [
    {"key": "matchday", "label": "The match-day show and What it means", "modules": ["matchshow", "whatitmeans"],
     "settings": ["matchDay.startBefore", "matchDay.keepAfter", "matchDay.autoMode", "matchDay.cardTime",
                  "matchDay.groundWeather", "matchDay.otherBoards"],
     "about": "before kick-off: the kick-off clock, the match card, form, the last meetings, the weather at the "
              "ground and the line-ups; after the final whistle, the full-time report and the table"},
    {"key": "arc", "label": "The match-day arc and your highlights",
     "modules": ["arc", "story", "highlights", "grounds", "teamwalk", "usshow"],
     "settings": ["matchDay.sharePanel", "matchDay.tellOnce", "matchDay.highlights", "matchDay.highlightsAt"],
     "about": "two hours that build in five chapters, half time and full time each told as a story, and your own "
              "highlights show at 22:30"},
    {"key": "director", "label": "The Director", "modules": ["director"], "settings": ["director"],
     "about": "decides what deserves the screen: split screen for two big games, corner scores"},
    {"key": "tvsync", "label": "TV Sync", "modules": ["tvsync"], "settings": ["tvSync"],
     "about": "your games' scores shown when your TV shows them, never before"},
    {"key": "livetable", "label": "As It Stands and What You Need", "modules": ["livetable"],
     "settings": ["liveTables"], "about": "the table as it stands during a round, and what your team needs"},
    {"key": "pulse", "label": "The Pulse and match stats", "modules": ["pulse", "stats"], "settings": ["pulse"],
     "about": "the story of a match on a chart, and the half-time and full-time stats cards"},
    {"key": "occasion", "label": "Occasions and Rival watch", "modules": ["occasion", "rivalwatch", "confetti"], "settings": ["occasions"],
     "about": "finals, title deciders and derbies feel like big days"},
    {"key": "sixnations", "label": "Six Nations, World Cup and Euros modes", "modules": ["sixnations", "rwc", "cups", "cupscreens", "tournament"],
     "settings": ["sixNations", "worldCup"], "about": "the title race, the permutations, the groups, your team on the map and the bracket"},
    {"key": "cricket", "label": "Cricket celebrations and the Ashes", "modules": ["cricketart", "cricketpeople", "cricketgrounds", "cricketpast", "cricketshow"], "settings": [],
     "about": "wickets, hundreds and sixes over whatever's on, a Test's day over by over, lunch, tea and stumps, the series, and what happened last time"},
    {"key": "raceweek", "label": "F1 race week", "modules": ["raceweek"], "settings": [],
     "about": "from the Monday: a lap of the circuit, past winners, where they started, and your driver's record there"},
    {"key": "golf", "label": "Golf extras", "modules": ["golf", "rydercup"], "settings": ["golfPlayers"],
     "about": "majors, your players picked out, and the Ryder Cup: the pairs, the board as it stands, the winning flag"},
    {"key": "almanac", "label": "The Almanac", "modules": ["almanac", "almanac_page", "season", "reel"],
     "settings": ["almanac", "seasonReel", "matchDay.championsReel"],
     "about": "a board with a memory: on this day, records, the season reel and the champions' reel"},
    {"key": "party", "label": "Watch party and predictions", "modules": ["party", "party_page", "predictions"],
     "settings": ["party", "predictions"], "about": "guests predict the score on their phones; a household league"},
    {"key": "profiles", "label": "Profiles, schedules and Recording mode", "modules": ["profiles", "recording"],
     "settings": ["profiles", "profileSchedule"], "about": "Match day, Work, Night...; and \"I'm recording the 3pm\""},
    {"key": "radar", "label": "The rain radar", "modules": ["h5lite", "radar", "radarcards"], "settings": ["rainRadar"],
     "about": "the last hour's rain crossing a map of where you live, how long you've got, and the rain at the ground"},
    {"key": "prodarts", "label": "Last night's darts", "modules": ["prodarts", "dartnight"], "settings": ["proDarts"],
     "about": "the PDC's results the morning after: flags, set by set, and the world rankings, with your own free key"},
    {"key": "scenes", "label": "More quiet scenes", "modules": ["quietscenes"], "settings": [],
     "about": "a window with your own sky and weather, an aquarium in your team's colours, and the northern lights"},
    {"key": "programme", "label": "The Programme and While You Were Out", "modules": ["programme", "whileout", "walkout"],
     "settings": ["programme", "whileOut", "walkout"], "about": "Today, Tonight, This weekend; what you missed while out"},
    {"key": "celebrations", "label": "Full celebrations", "modules": ["fullcelebrate", "helmets"], "settings": ["celebrations.helmets", "celebrations.replayBanner",
                                                                                   "celebrations.scale"],
     "about": "tries, goals and wins animated in your club's style, scorer banners and big finales"},
    {"key": "nfl", "label": "NFL drive tracker and Super Bowl week", "modules": ["drivetracker", "superbowl"],
     "settings": [], "about": "a pitch that follows your team's drive, and the countdown and road to the Super Bowl"},
    {"key": "matchextras", "label": "Kicker's tee, tale of the tape, clinched and VAR",
     "modules": ["kicktee", "tape", "clinched", "varscreen"],
     "settings": ["matchDay.kickersTee", "matchDay.taleOfTheTape", "matchDay.clinched", "matchDay.varScreen"],
     "about": "the kicker's record after each kick, the sides face to face before kick-off, clinched and safe, "
              "and VAR decisions"},
    {"key": "goalreplay", "label": "Goal replay, shot map and pixel kits", "modules": ["goalreplay", "kits"],
     "settings": ["matchDay.goalReplay", "matchDay.shotMap", "matchDay.pixelKits"],
     "about": "each goal on a mini pitch, every shot at half time and full time, and the scorer's shirt"},
    {"key": "theatre", "label": "Match-day theatre", "modules": ["theatre"],
     "settings": ["matchDay.stadium", "matchDay.duel", "matchDay.playerCards", "matchDay.weatherEffects",
                  "matchDay.bigMoments"],
     "about": "the pixel stadium filling up, the head-to-head duel, player cards, the weather at the ground "
              "animated, and the big moment gallery: the scorer, penalties and red cards"},
    {"key": "seasonstory", "label": "The story of the season", "modules": ["seasonstory"],
     "settings": ["matchDay.titleRace", "matchDay.finalDay", "matchDay.recordWatch", "matchDay.rivalry"],
     "about": "the title race and the run-in, the final day pressure room, record watch and HISTORY MADE, and "
              "the rivalry index before a derby"},
    {"key": "cupdraw", "label": "The cup draw reveal", "modules": ["cupdraw"], "settings": ["matchDay.cupDraw"],
     "about": "your next cup tie drawn from the pot on the panel: the balls, the crests, WILL PLAY, the tie"},
    {"key": "diamond", "label": "The MLB diamond", "modules": ["diamond"], "settings": ["matchDay.diamond"],
     "about": "baseball's bases, count and pitches in the strike zone, a home run in the ballpark, the line score"},
    {"key": "premfinal", "label": "The road to the Prem final", "modules": ["roadto", "extratime"],
     "settings": ["matchDay.roadToFinal"],
     "about": "the semi-finals as they stand, each side's bus to Twickenham, extra time and the kicking competition"},
    {"key": "mascot", "label": "The board's mascot", "modules": ["mascot"], "settings": ["display.mascot"],
     "about": "a pixel fox, owl, dog or robot in your colours, whose mood follows your team's results"},
    {"key": "collection", "label": "Stickers, the scrapbook and your year in sport",
     "modules": ["stickers", "scrapbook", "wrapped", "collection_page"],
     "settings": ["matchDay.stickers", "matchDay.scrapbook", "matchDay.yearInSport"],
     "about": "a sticker for every scorer, each celebration as a clip to share, and your year (and season) played back"},
    {"key": "matchmoments", "label": "Scorer facts, table shuffle, tifo and breaking news",
     "modules": ["scorerfacts", "tableshuffle", "tifo", "breaking"],
     "settings": ["matchDay.scorerFacts", "matchDay.tableShuffle", "matchDay.tifo", "matchDay.tifoAlways",
                  "matchDay.tifoMessage", "matchDay.breakingNews"],
     "about": "the commentator's line after a goal, the table moving at full time, your message held up by the "
              "crowd before a big game, and big news about your clubs"},
    {"key": "turning", "label": "The sin bin clock and the turning point", "modules": ["sinbin", "turning"],
     "settings": ["matchDay.sinBinClock", "matchDay.turningPoint"],
     "about": "ten minutes a man down and what they cost, and the moment the game turned"},
    {"key": "slept", "label": "While you slept", "modules": ["slept"], "settings": ["matchDay.whileYouSlept"],
     "about": "last night's results in the morning: the score, who did it, and the series in the play-offs"},
    {"key": "deadline", "label": "Deadline day", "modules": ["deadline"], "settings": ["matchDay.deadlineDay"],
     "about": "the transfer window closing through the day, and your club's deals as they're done"},
    {"key": "yourgames", "label": "When you watch and I was there", "modules": ["seen", "sofa", "ticket", "games_page"],
     "settings": ["matchDay.whenYouWatch", "matchDay.iWasThere"],
     "about": "your team's record with you watching and without, and a ticket for every game you go to"},
    {"key": "seasonchart", "label": "The season chart", "modules": ["seasonchart", "yourseason"],
     "settings": ["matchDay.seasonChart"],
     "about": "your place after every round as one line, with the sides you're up against"},
    {"key": "whatif", "label": "What if?", "modules": ["whatif", "whatif_page"], "settings": [],
     "about": "tap the results you'd like on your phone, and the board plays the table out"},
    {"key": "gamesroom", "label": "The games room",
     "modules": ["gamekit", "gamepages", "dartshow", "cuetable", "tabletennis", "arcade", "penalties"], "settings": [],
     "about": "pool, table tennis, an arcade and penalties with your phone as the controller, and darts that fly into the board"},
    {"key": "gamenight", "label": "Draft night and the sweepstake", "modules": ["draftnight", "sweepstake", "flags"], "settings": [],
     "about": "a fantasy draft with the clock on the wall, and a sweepstake drawn on the board that follows everyone's team"},
    {"key": "guests", "label": "Guest mode", "modules": ["guests"], "settings": [],
     "about": "a visitor scans the board and picks their club, and it's their board as well until midnight"},
    {"key": "zonelines", "label": "Promotion and relegation lines", "modules": ["zonelines"],
     "settings": ["matchDay.zoneLines"],
     "about": "the lines on the football tables, each one up close in the run-in, and the last day's flips"},
    {"key": "playoffs", "label": "The NBA and NHL playoffs", "modules": ["playoffs"], "settings": ["matchDay.playoffs"],
     "about": "each series game by game, the bracket, win or go home, sudden-death overtime and the handshake line"},
    {"key": "idents", "label": "Station idents", "modules": ["idents"], "settings": ["display.idents"],
     "about": "on the hour, the floodlights clunk on and FLOODLIGHT lights up, like a TV channel's ident"},
    {"key": "showme", "label": "Show me, the tour and how much of a show", "modules": ["samples", "tour"], "settings": [],
     "about": "Essential, Recommended or Full show in one tap, a 60-second tour, and every extra played on the "
              "panel with made-up teams"},
    {"key": "retro", "label": "Retro looks and the half-time board", "modules": ["retro", "halftime"],
     "settings": ["display.retroLook", "halfTimeBoard"],
     "about": "the whole board as Teletext, an amber dot-matrix or split-flaps, and the half-time scores slotted in"},
    {"key": "panels", "label": "Bigger panels", "modules": ["zones", "tall"], "settings": [],
     "about": "2x2 and 128x64 layouts with companions or full-height designs"},
]

STATE = {"installed": False, "version": None, "problem": None, "off": False}


def _vkey(v) -> tuple:
    v = str(v or "").strip().lstrip("vV").split("-")[0]
    try:
        return tuple(int(p) for p in v.split(".") if p)
    except ValueError:
        return ()


def read_manifest(folder: str = PACK_DIR) -> Optional[dict]:
    try:
        with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def attach() -> Optional[str]:
    """Called once by scoreboard/__init__.py: the folder to add to the package, or None."""
    STATE.update(installed=False, version=None, problem=None, off=False)
    if os.environ.get("SCOREBOARD_NO_PREMIUM"):
        STATE["off"] = True
        return None
    code = os.path.join(PACK_DIR, "scoreboard")
    if not os.path.isdir(code):
        return None
    m = read_manifest()
    if m is None:
        STATE["problem"] = "The premium pack's PACK.json is missing or damaged; reinstall the pack."
        return None
    STATE["version"] = str(m.get("version") or "?")
    from .version import version
    need, have = _vkey(m.get("requires")), _vkey(version())
    if need and have and have < need:
        STATE["problem"] = ("Premium pack %s needs board version %s or later (this is %s): update the board."
                            % (STATE["version"], m.get("requires"), version()))
        return None
    STATE["installed"] = True
    return code


def installed() -> bool:
    return bool(STATE["installed"])


def module(name: str):
    """scoreboard.<name> from the pack, or None without it."""
    if not STATE["installed"]:
        return None
    full = "scoreboard." + name
    try:
        return importlib.import_module(full)
    except ModuleNotFoundError as e:
        if e.name == full:
            return None
        raise


def attr(name: str, what: str):
    m = module(name)
    return getattr(m, what, None) if m is not None else None


def feature_of(module_name: str) -> Optional[dict]:
    return next((f for f in FEATURES if module_name in f["modules"]), None)


def info() -> dict:
    """For Health, the control pages and `scoreboard status`."""
    return {"installed": installed(), "version": STATE["version"], "problem": STATE["problem"],
            "off": STATE["off"],
            "features": [{"key": f["key"], "label": f["label"], "about": f["about"], "settings": f["settings"]}
                         for f in FEATURES]}
