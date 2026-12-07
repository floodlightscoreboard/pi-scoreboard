#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Bring an existing config.yaml up to date with the newer features, keeping
everything else as it is. Safe to run more than once.

    python3 tools/update_config.py

  - Saints and United countdown boards
  - score celebration settings
  - live games: 2 minutes on Saints/United, then the other live scores
  - match ticker (scorers, cards, TV channel) and line-ups
  - your own GIFs between boards
  - match day: the pre-match show, sin-bin timers, scorer banners
  - crisp crests and the Hold-this-board time
  - goal and try alerts, spoiler mode time, match stats card
  - the October 2026 board redesign (pinned scores, paged tables, clock with
    next fixtures, crest countdowns, golf/F1 cards, animated weather, stock
    cards, Spotify cover art, two-line welcome message, FPL team on the pitch)

A backup is saved as config.yaml.bak.

Configs made from the starter config (config.starter.yaml, with `configVersion`)
skip the steps above, which only bring the original 2026 config up to date:
they would otherwise add the original owner's teams to someone else's board.
Later additions for every config go in `current()`.
"""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from add_countdowns import CELEBRATIONS, SAINTS, UNITED, insert_before_league  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
CFG = os.path.join(ROOT, "config.yaml")

MATCH_DETAIL = """
# ---------------------------------------------------------------------
# Match detail for Saints and United: a ticker with the score, TV channel,
# scorers and cards during the game, and the line-ups before kick-off.
# ---------------------------------------------------------------------
matchDetail:
  enabled: true
  teams: [Northampton Saints, Manchester United]
  lineups: true             # on the countdown board on match day, once announced
  lineupSubs: false         # true = include the bench / replacements
  tickerDelay: "30ms"       # scroll speed (lower = faster)
  # UK TV channel per competition. ESPN only lists US channels, so these are
  # typed in here. Premier League games vary week to week (Sky / TNT / not on TV),
  # so add e.g.  epl: SKY SPORTS  for a weekend and change it as needed.
  tv:
    prem: TNT SPORTS
    ucl: TNT SPORTS
"""


MATCH_DAY = """
# ---------------------------------------------------------------------
# Match day for Saints and United (the teams with a countdown board):
# a match-day show before kick-off (kick-off clock, venue and TV, form and
# table, last 5 meetings, weather at the ground, line-ups), sin-bin timers
# during the game, and the full-time report and table afterwards.
# ---------------------------------------------------------------------
matchDay:
  enabled: true
  startBefore: "2h"         # the show starts this long before kick-off
  keepAfter: "20m"          # full-time report and table stay this long after
  otherBoards: []           # boards to keep in the match-day loop, e.g. [clock, spotify]
  cardTime: "6s"            # time on each match-day card
  groundWeather: true       # weather at the ground at kick-off
  liveCard: true            # live score card with the minute, cards and sin-bin timers
  liveCardTime: "10s"
  statsCard: true           # stats at half time and full time
  sinBin: true              # 10-minute yellow-card countdowns (rugby)
  sinBinTime: "10m"
  redCardTime: "0"          # "20m" for 20-minute red cards; 0 = red cards just stay marked
"""


ALERTS = """
# ---------------------------------------------------------------------
# Goal and try alerts from other games: a slim banner slides over whatever
# is showing, e.g.  EPL [GOAL] ARS 2-1 CHE SAKA 67'
# (Saints and United games use the celebrations instead.)
# ---------------------------------------------------------------------
alerts:
  enabled: true
  leagues: [epl, ucl, prem, championscup]   # or [all] for every league board
  time: "6s"                # how long each banner stays up
  position: bottom          # or top
  rugbyKicks: true          # penalties and drop goals as well as tries
  rugbyConversions: false   # conversions on their own
  fullTime: false           # a banner with each final score
"""


OLD_CREST_NOTE = ("# Club crests: crisp (solid colours, sharp edges) or smooth (the old soft shrink).\n"
                  "# Touch any crest up dot by dot on the control page's Crests page.\n")
CREST_NOTE = ("\n# Club crests: smooth (soft shrink), sharp (less blur) or crisp (pixel art).\n"
              "# Pick per club, or touch one up dot by dot, on the control page's Crests page.\n")


GIFS = """  # Your own animated GIFs between boards - put them in the pi-scoreboard/gifs folder
  - type: gifs
    folder: gifs
    showBetween: true
    every: 1                   # 1 = after every board, 2 = every other board
    minLength: "4s"            # short GIFs loop until at least this long
    maxLength: "10s"           # long ones are cut off here

"""


def insert_before_type(lines, kind, block):
    pat = re.compile(r"^\s*-\s*type:\s*%s\b" % re.escape(kind))
    for i, line in enumerate(lines):
        if pat.match(line):
            j = i
            while j > 0 and lines[j - 1].lstrip().startswith("#") and lines[j - 1].startswith("  "):
                j -= 1                     # keep the board's own comment above it
            lines[j:j] = block.splitlines(True)
            return True
    return False


# Settings added for each board type by the redesign (only where not already set)
REDESIGN = {
    "clock": [("style", "nextUp")],
    "countdown": [("style", "crests")],
    "stocks": [("layout", "cards"), ("scrollPause", "3s")],
    "weather": [("currentStyle", "big"), ("animatedIcons", True)],
    "text": [("style", "static")],
    "spotify": [("layout", "art")],
    "fpl": [("layout", "split")],
}


def redesign(text):
    """Switch every board to the redesigned look, leaving anything already set."""
    import yaml
    from scoreboard import yamledit
    data = yaml.safe_load(text) or {}
    changes = []
    sd = data.get("sportsDefaults")
    if isinstance(sd, dict):
        for key, val in (("layout", "pinned"), ("scrollPause", "2.5s")):
            if key not in sd:
                changes.append((["sportsDefaults", key], val))
    for i, b in enumerate(data.get("boards") or []):
        if not isinstance(b, dict):
            continue
        kind = str(b.get("type", "")).lower()
        wanted = list(REDESIGN.get(kind, []))
        if kind == "leaderboard":
            wanted = [("layout", "tower" if str(b.get("league", "")).lower() in ("f1", "indycar", "nascar")
                       else "table")]
        if kind == "text" and "|" not in str(b.get("text", "")) and "style" not in b:
            words = str(b.get("text", "")).split()
            if len(words) > 2 and words[0].lower() == "welcome" and words[1].lower() == "to":
                wanted.append(("text", "Welcome to|" + " ".join(words[2:])))
        for key, val in wanted:
            if key not in b or key == "text":
                changes.append((["boards", i, key], val))
    hw = data.get("display")
    if isinstance(hw, dict) and "nightBrightness" not in hw:
        changes += [(["display", "nightBrightness"], 35), (["display", "nightFrom"], "21:30"),
                    (["display", "nightTo"], "07:00")]
    # edits by position first, while the board numbers still match
    if changes:
        text = yamledit.apply(text, changes)
    did = bool(changes)
    kinds = [str((b or {}).get("type", "")).lower() for b in data.get("boards") or [] if isinstance(b, dict)]
    if "fixtures" not in kinds:
        lines = text.splitlines(True)
        block = ("  # Saints & United: today's results (match report) and every fixture coming up\n"
                 "  - type: fixtures\n    name: Coming up\n    days: 7\n\n")
        if not insert_before_type(lines, "countdown", block):
            insert_before_type(lines, "league", block)
        text = "".join(lines)
        did = True
    extra = ""
    for key, val, note in (("transitions", "true", "quick slide between boards"),
                           ("smartRotation", "true", "skip leagues with nothing on; live games come round more often"),
                           ("liveEvery", "4", "a pass over live scores after every 4 boards")):
        if key not in data:
            extra += "%s: %s   # %s\n" % (key, val, note)
    if "messageTime" not in data:
        extra += 'messageTime: "30s"   # how long a message from the control page stays up\n'
    if "teamColours" not in data:
        extra += ("\n# Club colours in league tables (top to bottom of the little bar). Built in for the\n"
                  "# Premiership; add or change any club here.\nteamColours:\n"
                  '  Harlequins: ["#2e9b48", "#4d8bff", "#8a5a2b"]\n  Saracens: ["#e8202e"]\n'
                  '  Gloucester: ["#e8202e", "#ffffff"]\n  Bristol: ["#1f3fbf", "#ffffff"]\n')
    if "crestStyle" not in data:
        extra += CREST_NOTE + "crestStyle: smooth\n"
    if "sixNationsTeam" not in data:
        extra += ("\n# Six Nations: shown only from 2 weeks before the first match until a week after\n"
                  "# the last (seasonOnly on the board), with the title race and bonus-point table.\n"
                  "sixNationsTeam: England    # picked out in the table\n")
    if "golfPlayers" not in data:
        extra += ("\n# Your golfers: picked out in yellow on the golf leaderboards, with their own card\n"
                  "# (position, score, holes played). Full names, e.g. [Rory McIlroy, Tommy Fleetwood]\n"
                  "golfPlayers: []\n")
    if "spoilerTime" not in data:
        extra += '\n# The Spoiler mode button on the control page lasts this long\nspoilerTime: "3h"\n'
    if "holdTime" not in data:
        extra += '\n# "Hold this board" on the control page lasts this long ("0" = until you release it)\nholdTime: "1h"\n'
    if "fontSet" not in data:
        extra += "\n# Lettering for the redesigned boards: brochure, arcade, silkscreen or classic\nfontSet: brochure\n"
    if extra:
        text = text.rstrip("\n") + "\n\n" + extra
        did = True
    return text, did


CONFIG_VERSION = 2


RWC_BOARD = """
  # Rugby World Cup 2027 in Australia (1 October - 13 November). Shows from 60 days
  # before: a countdown and the draw, then the pools as they stand, the race for the
  # best third places, the bracket, and each morning the overnight results.
  - type: league
    league: rwc
    showNotScheduled: false
    previousDays: 1
    advanceDays: 1
    standings: {enabled: true}
"""


def add_rwc(text, changes):
    """A Rugby World Cup board right after the Six Nations board, if there isn't one yet."""
    import yaml
    data = yaml.safe_load(text) or {}
    boards = [b for b in data.get("boards") or [] if isinstance(b, dict)]
    if any(str(b.get("league", "")).lower() == "rwc" for b in boards):
        return text
    if not any(str(b.get("league", "")).lower() == "sixnations" for b in boards):
        return text
    lines = text.splitlines(True)
    pat = re.compile(r"^\s*league:\s*sixnations\b")
    at = next((i for i, ln in enumerate(lines) if pat.match(ln)), None)
    if at is None:
        return text
    j = at + 1
    while j < len(lines) and not re.match(r"^  (-|#)|^\S", lines[j]):
        j += 1                                   # the end of the Six Nations board's settings
    block = RWC_BOARD.lstrip("\n").splitlines(True)
    if j < len(lines) and lines[j].strip():
        block.append("\n")                     # a blank line before the next board
    lines[j:j] = block
    if j > 0 and lines[j - 1].strip():
        lines.insert(j, "\n")
    changes.append("added a Rugby World Cup 2027 board (hidden until August 2027)")
    return "".join(lines)


YOUR_TEAMS_HEAD = """# ---------------------------------------------------------------------
# Your teams: every team the board follows, in one list (Setup and Settings).
#   role: club, national (your country), rival or golfer
#   without: switches turned off for that team - live (lock onto its live game),
#            celebrate, tvSync, spoiler (hidden by Spoiler mode) or matchDay
# ---------------------------------------------------------------------
"""


def your_teams_text(entries):
    from scoreboard.yamledit import fmt
    if not entries:
        return YOUR_TEAMS_HEAD + "yourTeams: []\n"
    rows = []
    for e in entries:
        bits = ["name: %s" % fmt(e["name"]), "role: %s" % e["role"]]
        if e.get("without"):
            bits.append("without: [%s]" % ", ".join(e["without"]))
        rows.append("  - {%s}\n" % ", ".join(bits))
    return YOUR_TEAMS_HEAD + "yourTeams:\n" + "".join(rows)


def to_v3(text, changes):
    """Your teams (audit P1.3, configVersion 3): the old team settings - favourite teams, the
    countdown boards' teams, rivals, the Six Nations and World Cup team and golfers - become one
    `yourTeams` list. National teams get everything your clubs get (TV Sync, celebrations, the
    live game, Spoiler mode, match day), with a countdown board for their match day."""
    import yaml
    from scoreboard import yourteams
    from scoreboard.yamledit import delete_key
    data = yaml.safe_load(text) or {}
    if int(data.get("configVersion") or 0) >= 3 or "yourTeams" in data:
        return text
    yt = yourteams.legacy(data, national_off=[])
    old_favs = [str(t) for t in ((data.get("sportsDefaults") or {}).get("favoriteTeams") or [])]
    md_teams = (data.get("matchDetail") or {}).get("teams")
    same = md_teams is not None and {yourteams._key(t) for t in md_teams} == \
        {yourteams._key(t) for t in old_favs + yourteams.countdown_teams(data)}
    for path in (("sportsDefaults", "favoriteTeams"), ("occasions", "rivals"), ("sixNationsTeam",),
                 ("worldCupTeam",), ("golfPlayers",)) + ((("matchDetail", "teams"),) if same else ()):
        text = delete_key(text, list(path))
    block = your_teams_text(yt.to_config())
    lines = text.splitlines(True)
    at = next((i for i, ln in enumerate(lines) if re.match(r"^sportsDefaults:", ln)), None)
    if at is None:
        text = text.rstrip("\n") + "\n\n" + block
    else:
        while at > 0 and lines[at - 1].startswith("#"):
            at -= 1                                   # before the section's own heading
        lines[at:at] = block.splitlines(True) + ["\n"]
        text = "".join(lines)
    # a countdown (and match day) for each national team
    new_data = yourteams.effective(dict(yaml.safe_load(text) or {}))
    for team in yourteams.missing_countdowns(new_data):
        lines = text.splitlines(True)
        if not any(insert_before_league(lines, lg, yourteams.countdown_block(team) + "\n")
                   for lg in ("nationschamp", "tests", "sixnations", "rwc")):
            lines.append("\n" + yourteams.countdown_block(team).replace("  - ", "  - ", 1))
        text = "".join(lines)
        changes.append("added a countdown board for %s" % team)
    text = re.sub(r"^configVersion:\s*\d+", "configVersion: 3", text, flags=re.M)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    changes.append("your teams in one list (%s)" % (", ".join(
        "%s %s" % (len(v), k) for k, v in yourteams.summary(yt).items() if v) or "empty"))
    return text


def to_v4(text, changes):
    """A team carries its sport (configVersion 4, 12 Nov 2026): each national team in the list
    without one gets the sport of its countdown board's competitions - until now a national team
    was your Six Nations / World Cup team, so rugby - and so stops matching another sport's team of
    the same name (England's football team can then be added as England (football))."""
    import yaml
    from scoreboard import yourteams
    from scoreboard.espn import SPORT_WORD
    data = yaml.safe_load(text) or {}
    if int(data.get("configVersion") or 0) >= 4 or not isinstance(data.get("yourTeams"), list):
        return text
    boards = yourteams._countdown_sports(data)
    entries, named = [], []
    for e in yourteams.YourTeams(data["yourTeams"]).to_config():
        if e["role"] == "national" and not e.get("sport"):
            sport = next((sp for n, sp in boards if n == yourteams._key(e["name"]) and sp), "rugby")
            e = dict(e, sport=sport)
            named.append("%s (%s)" % (e["name"], SPORT_WORD.get(sport, sport)))
        entries.append(e)
    if named:
        text = yourteams.write(text, entries)
        changes.append("national teams now have their sport: %s" % ", ".join(named))
    text = re.sub(r"^configVersion:\s*\d+", "configVersion: 4", text, flags=re.M)
    return text


def current(text, changes):
    """Additions for every config from configVersion 2 on. Keep them neutral: no
    team, place or person in them."""
    text = add_rwc(text, changes)
    text = to_v3(text, changes)
    text = to_v4(text, changes)
    return text


def main():
    text = open(CFG, encoding="utf-8").read()
    before = text
    changes = []
    import yaml
    if "configVersion" in (yaml.safe_load(text) or {}):
        text = current(text, changes)
        finish(text, before, changes)
        return
    text = legacy(text, changes)
    text = current(text, changes)
    finish(text, before, changes)


def legacy(text, changes):
    """The original config's history (October 2026), then mark it configVersion 2."""

    if "type: countdown" not in text:
        lines = text.splitlines(True)
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        for league, block in (("prem", SAINTS), ("epl", UNITED)):
            if not insert_before_league(lines, league, block):
                lines.append("\n" + block)
        text = "".join(lines)
        changes.append("added the Saints and United countdowns")

    if "type: gifs" not in text:
        lines = text.splitlines(True)
        if not insert_before_type(lines, "spotify", GIFS) and not insert_before_type(lines, "fpl", GIFS):
            insert_before_league(lines, "prem", GIFS)
        text = "".join(lines)
        changes.append("added the GIF board")

    if not re.search(r"^celebrations:", text, re.M):
        text += CELEBRATIONS
        changes.append("added celebration settings")

    m = re.search(r'^(\s+)stickyDelay:\s*"?[^"\n#]*"?(.*)$', text, re.M)
    if m:
        new = '%sstickyDelay: "2m"          # 2 minutes on a Saints/United live game...' % m.group(1)
        if "stickyBreak:" not in text:
            new += '\n%sstickyBreak: live          # ...then the other live scores (or: all)' % m.group(1)
        if text[m.start():m.end()] != new:
            text = text[:m.start()] + new + text[m.end():]
            changes.append("live games: 2 minutes, then other live scores")

    if not re.search(r"^matchDetail:", text, re.M):
        text += MATCH_DETAIL
        changes.append("added the match ticker and line-ups")

    if not re.search(r"^alerts:", text, re.M):
        text = text.rstrip("\n") + "\n" + ALERTS
        changes.append("added goal and try alerts")

    if not re.search(r"^matchDay:", text, re.M):
        text = text.rstrip("\n") + "\n" + MATCH_DAY
        changes.append("added match day")

    import yaml
    from scoreboard import yamledit
    mday = (yaml.safe_load(text) or {}).get("matchDay")
    if isinstance(mday, dict) and "statsCard" not in mday:
        text = yamledit.apply(text, [(["matchDay", "statsCard"], True)])
        changes.append("match stats card")
    cel = (yaml.safe_load(text) or {}).get("celebrations")
    if isinstance(cel, dict):
        adds = [(["celebrations", k], True) for k in ("replayBanner", "missedConversions") if k not in cel]
        if adds:
            text = yamledit.apply(text, adds)
            changes.append("scorer banners after celebrations")

    # 2026.10.16.3 switched crests to pixel art by default; it doesn't suit every
    # club, so go back to smooth (each club can be picked on the Crests page)
    old = OLD_CREST_NOTE + "crestStyle: crisp"
    if old in text:
        text = text.replace(old, CREST_NOTE.lstrip("\n") + "crestStyle: smooth")
        changes.append("crests back to smooth")
    elif OLD_CREST_NOTE in text:
        text = text.replace(OLD_CREST_NOTE, CREST_NOTE.lstrip("\n"))

    # "Bristol" in teamColours was meant for the rugby club, but would also colour
    # Bristol City now football tables have colours too
    if re.search(r"^teamColours:", text, re.M) and re.search(r"^  Bristol: \[", text, re.M):
        text = re.sub(r"^  Bristol: \[", "  Bristol Bears: [", text, count=1, flags=re.M)
        changes.append("Bristol's colours kept to Bristol Bears")

    old_six = "showNotScheduled: false    # only appears Feb-March when there are games"
    if old_six in text:
        text = text.replace(old_six, "showNotScheduled: false    # Six Nations mode: from 2 weeks before to a week after")
        changes.append("Six Nations mode")

    text, did = redesign(text)
    if did:
        changes.append("added settings for the new features")
    changes.append("marked as config version %d" % CONFIG_VERSION)
    text = text.rstrip("\n") + ("\n\n# Config format version, used by updates. Leave it as it is.\n"
                                "configVersion: %d\n" % CONFIG_VERSION)
    return text


def finish(text, before, changes):
    if text == before:
        print("config.yaml is already up to date.")
        return
    try:
        import yaml
        yaml.safe_load(text)
    except Exception as e:
        print("Something went wrong, config.yaml not changed:", e)
        sys.exit(1)
    shutil.copy(CFG, CFG + ".bak")
    open(CFG, "w", encoding="utf-8").write(text)
    print("Updated config.yaml: " + "; ".join(changes) + ". Backup saved as config.yaml.bak")


if __name__ == "__main__":
    main()
