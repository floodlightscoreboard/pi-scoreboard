# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The user guide: the control page's Guide (/guide, the ? at the top right), and a copy to download.

Every setting on the Settings page has an entry here, built from settings.SECTIONS
and settings.BOARD_FIELDS, so the guide can't fall behind the page:
tests/check_pages.py fails if a setting has no explanation.

Text is written in a small Markdown subset (paragraphs, - lists, 1. lists,
| tables |, ``` code blocks, `code`, **bold**, *italic*, [link](#anchor)).
"""
from __future__ import annotations

import html
import re
from typing import Dict, List, Optional, Sequence, Tuple

from . import settings as S
from .version import version

# ---------------------------------------------------------------------------
# Start-here topics
# ---------------------------------------------------------------------------

START: List[Tuple[str, str, str]] = [
    ("welcome", "Welcome", """
Your scoreboard is a Raspberry Pi driving an LED panel (128x32 dots: two 64x32 panels side by side).
It cycles through **boards**: live scores, league tables, countdowns to your team's next match, golf
and F1 leaderboards, weather, Fantasy Premier League, Spotify, stocks, a clock, your own messages and GIFs.

You control everything from the **control page**, a web page served by the Pi. Open it on any phone or
computer on the same Wi-Fi:

- `http://raspberrypi.local/` (or the Pi's address, e.g. `http://192.168.1.50/`)

Nothing needs a keyboard or the Pi's terminal for day-to-day use.

**New here?** Until Setup is finished, the panel shows **SET ME UP** with a QR code: scan it with your phone, or open the address under it. Or tap **Setup**, then **Run setup again** (or the welcome banner on Home): pick your teams, your town and the boards you want. Then see [Setting it up for a new owner](#t-newowner) for the finishing touches.
"""),
    ("tabs", "The control page tabs", """
Three places: **Home**, **Setup** and **Health**, along the bottom of the screen on a phone and along the
top on a computer. **Search** (the magnifier at the top right, or **/** on a keyboard) finds any board to
show now, anything to do now, any setting, and the answers in this guide.

**Search** — type a word or two: *table*, *night*, *spoiler*, *PIN*, *why is it dim*. Boards come with
**Show now**, modes and actions with a button that does it straight away, switches can be flipped right there,
other settings open in Setup, and the guide's answers open to read. On a computer, ↑ ↓ move and Enter does it.

| Place | What it's for |
|---|---|
| **Home** | What matters now in one line, the panel as it looks right now, and the remote: Next, Hold, Spoilers, brightness, a message, the mode and Screen off. Your game while it's live (Just saw it, Pause, Back 30 s), your next game (Recording, Watch party). See [Home](#t-home). **Almanac** (underneath) holds the board's memory: today's moments, your memories, the history import and the backup. **[On a call](#t-oncall)** is a light for the study door, **[Scenes](#t-scenes)** are for quiet evenings, and **Games** has the [darts scorer](#t-play), quiz night and the rest of the games room. |
| **Setup** | The rules the board keeps, in eight groups: **Teams**, **Boards and rotation** (your boards first, each competition with its crest: **+ Add a board**, ▲ ▼ to reorder, open one for its options, **Duplicate** or **Remove** it; a removal can be undone for ten minutes), **Modes** (what each does, and the schedule), **TV Sync**, **Panel look** (the style, calibration with a preview, test cards, and links to **Crests**, **Colours and tests** and the **Gallery**), **Match day and alerts**, **Night and power** and **Advanced** (the PIN, the panel's size, wiring and refresh). Each group says what it's set to, saves as you change it, and has a **?**; tap a section's heading to fold it away (the board remembers which are open on that phone or computer). **Run setup again** walks through your panel, teams, town and boards in five steps. See [Setup](#t-setup). |
| **Health** | Three tabs. **Status**: the board's status as the title (*All good*, or what's wrong now, with a line saying why and what the board does meanwhile), temperature and power, the data sources (one line when they're all answering; one that isn't gets its own row), recent problems and the log, what the board showed, the Pi, the backup, and the restart buttons at the bottom. **Updates**: install a new version (from GitHub or a zip), go back one, What's new and Premium. **Checks**: results and tables, smoothness and its panel tests, the 72-hour run, the Director, match recordings and the phone shortcuts, each one line with its result; tap it for the detail. The tab gets a dot when a check needs a look. The small light beside search at the top of every page shows the same status: green, amber or red; tap it to open Health. |

The pages kept their addresses, so bookmarks and Shortcuts still work.

**Add it to your home screen** so it opens like an app: on iPhone, Share → *Add to Home Screen*;
on Android, ⋮ → *Add to Home screen*.
"""),
    ("home", "Home", """
Home answers *what's happening, and what's on the panel?* before anything else.

- **The headline** says it in a line: *Saints lead Bath*, *Saints host Bath on Saturday*, *Nothing of yours
  this week*. Your team's name is in yellow. It never gives away a score the board is holding back: with
  Spoiler mode on, a game you're recording, or a competition whose scores are hidden, it says the game is on
  or has finished, not who's winning.
- **The panel view** is the panel as it looks right now, dot for dot, at the panel's brightness. If the Pi
  stops answering, the line under it says how long ago the last picture came, and the headline says *The
  board isn't answering*.
- **The rail** under it is the rotation: the board before, the one on now (its line fills as its time runs)
  and the next few. Tap one to show it now. **Rotation** (folded, near the bottom) lists what's coming up
  with a **Show now** on each, then every board, including ones not in the rotation.
- **While your team is live**, your game comes first: the score as the panel has it (after the TV Sync
  delay), **Just saw it on TV**, **Pause**, **Back 30 s** and **Catch up** (see [TV Sync](#t-tvsync)), then
  the remote.
- **The remote:** **Next**, **Hold** (keeps the board on; the message after says how long, with other
  choices) and **Spoilers**, then brightness. A key's small light comes on only once the Pi says it's done; a
  dashed edge means it's on its way; if the Pi doesn't answer within 4 seconds the key goes red, it says
  *The Pi didn't answer. Nothing changed*, and nothing did. **Screen off** sits beside the brightness; it lasts
  until you turn it on, and the message after has an **Undo**.
- **Your next game** shows the countdown with **I'm recording this** and **Watch party** on it.
- **This week**: the next seven days in the competitions you follow. A yellow dot is one of your teams' games, a
  grey one other games; tap a day for its fixtures and **Show board** to put that competition up now. It lists
  fixtures only, never scores, so it can't spoil anything.
- **Message the panel:** type it and Send. A **|** starts the second line. The menu beside it (*Usual*, 1, 5 or 15
  min) picks how long.
- **Mode:** one menu under the remote: Match day, Work, Watch party, Night, Weekday or Normal (see
  [Modes](#t-profiles)); the message after offers *For 3 h* or *Until morning*. **Edit modes** opens Setup › Modes.
- **Extras** (folded, at the bottom): the Almanac (its line says when there's something *On this day*), the
  prediction league, a watch party for another game, Recording and the Showcase. **TV Sync settings** is under it.
- **While your team is live** This week steps aside until full time, so the game and the remote are all you see.

On a computer Home is two columns: the headline, panel and remote on the left; your games, what's coming
up and the rest on the right.
"""),
    ("setup", "Setup", """
Setup holds the rules the board keeps. On a phone it lists eight groups, each with a line saying what it's set
to now; tap one to open it, **‹ Setup** to go back. On a computer the groups run down the left, the open group
sits in the middle and the panel's preview is docked on the right, so a change and its effect are on screen
together.

- **Teams** - your clubs and national teams, rivals and golfers, each with its crest once the board has met
  the club. Each team lists what it switches on (Live game, Match day, Celebrations, TV Sync, Spoiler mode); tap
  one to switch it off for that team only.
- **Boards and rotation** - what comes round and how often, the league defaults, the Director and the Almanac,
  then **Your boards**: switch one off, move it with ▲ ▼, open it for its options, **+ Add a board**.
- **Modes** - what each mode does and when it switches on by itself. Switching is on Home.
- **TV Sync** - what you watch on, the delay each competition has learned, and which games wait for your TV.
- **Panel look** - Floodlight or Classic, the lettering and crests, and calibration: the preview changes as
  you drag, the panel when you let go. Test cards show on the panel with a light that comes on once the Pi
  has done it. **Club crests**, **Colours and tests** and the **Gallery** open from here.
- **Match day and alerts** - your teams' live games, the match-day show, celebrations, banners, the ticker
  and TV channels.
- **Night and power** - brightness by day and night, when night starts, and the Ember clock.
- **Advanced** - the control page PIN, the panel's size and wiring, and how it's refreshed.

Every setting has a line saying what it does, and saves as you change it: the line under the group's name
says *Saving…*, then *Saved*. The **?** beside a group opens its help; **Run setup again** is at the bottom of
the list, with **Replay the title page**. On a phone, Setup reopens the group you were in if you come back
within half an hour (on that phone only). Links to the old pages (`/profiles` and the rest) still work.
"""),
    ("saving", "How settings save", """
- Changes in Setup save **as you make them**. The line under the group's name says *Saving…*, then *Saved
  a few seconds ago*; if something's wrong it says what, and nothing is changed. If the Pi doesn't answer, it
  says so and the setting goes back.
- They show on the panel **after the current board** finishes. A few panel settings (Panel refresh and the
  *Custom* timings) restart the board instead, which takes about 15 seconds.
- Everything is stored in one file on the Pi, `config.yaml`. The page keeps the comments in it, and saves the
  version before each change as `config.yaml.bak`.
- Some less common options are only in `config.yaml`. They're listed under
  [Settings only in config.yaml](#t-advanced).
- Updates never overwrite `config.yaml`. New settings are added to it with their defaults.
"""),
    ("formats", "Writing times, durations and lists", """
| Kind | How to write it | Examples |
|---|---|---|
| Duration | a number and a unit: `ms` milliseconds, `s` seconds, `m` minutes, `h` hours, `d` days | `50ms`, `2.5s`, `10s`, `2m`, `1h`, `14d` |
| Speed | a duration per step, so **lower = faster** | `30ms` is faster than `50ms` |
| Time of day | 24-hour clock | `21:30`, `07:00` |
| List | separate with commas | `epl, ucl, prem` |
| Team names | full names work best; ESPN abbreviations also work | `Northampton Saints`, `ARS` |
| On/off | the switch on the page; `true` / `false` in `config.yaml` | |

`0` for a duration usually means *never* or *until you say so*. Each setting's entry says which.
"""),
]

# ---------------------------------------------------------------------------
# Settings page sections and fields
# ---------------------------------------------------------------------------

SECTION_HELP: Dict[str, str] = {
    "Prediction league": "A season-long predictor for your teams' games: everyone at home scans the code on the "
                         "panel (or taps **Predict** on Home) and predicts the score; points at full time, a table "
                         "on the board, on Home and in Friday's THIS WEEKEND card.",
    "While You Were Out": "What you missed, when your phone says you're home, and the morning after a big win. "
                          "Set up each phone in **Setup › Phones** ([While You Were Out](#t-whileout)).",
    "Your teams": "The clubs and nations the board picks out: in tables and scores, with celebrations, a countdown "
                  "and the match-day show for each favourite that has a **countdown** board, and the Director's "
                  "extra time. Rivals feed Rival watch and derby days.",
    "Brightness and night": "How bright the panel is by day, when it dims (fixed times, or from sunset), the "
                            "night palette, and the optional Ember clock after midnight.",
    "What's shown and how often": "The rotation: which boards come round when they've something to show, how often "
                                  "news and tables appear, how long messages and holds last, and when data counts "
                                  "as out of date.",
    "Scores and tables": "Defaults for every league board. A league board's own settings (under Boards) override "
                         "these for that league.",
    "Your teams' live games": "What happens while one of your favourite teams is playing.",
    "Celebrations and alerts": "Animations when one of your favourite teams scores or wins; a slim banner over "
                               "whatever is showing when someone scores in other games; and Rival watch.",
    "Match day": "The match-day show around your teams' games: the teams that have a **countdown** board.",
    "Darts": "The PDC's results the morning after, with your own free key. For a game at home, see Darts on Home, Games.",
    "Around the house": "Weather warnings and floods, the rain radar, On a call, quiet scenes, On this day in sport and Big events "
                        "ahead. Bin night and Quiz night are on Home, and Your calendar is a board.",
    "Smart features": "The Director (airtime follows stakes), big days (finals, derbies, deciders) and the Almanac "
                      "(the board's memory - memories are added on the Almanac page, under Board).",
    "Ticker, line-ups and TV": "The match's events during your teams' games, line-ups, and UK TV channels "
                               "(ESPN only lists US ones).",
    "Look": "The style of every board (Floodlight or Classic), the lettering and how club crests are drawn. In "
            "Setup these are under **Panel look**, with the preview beside them.",
    "Calibration": "Colour correction for this panel, under **Panel look** in Setup. Show the grey steps on the panel, "
                   "move *Gamma* until they look evenly spaced and the darkest is just visible, then lower a colour "
                   "until white looks white. The preview in Setup changes as you drag; the panel takes it when you "
                   "let go. **Colours and tests** (from Panel look) has the test cards and the team colours.",
    "Your panel": "The LED panel's size and wiring, under **Advanced** in Setup. *Run setup again › Your panel* is "
                  "the easy way. The board restarts when any of these changes.",
    "Panel refresh": "How the LED panel is driven, under **Advanced** in Setup. Most boards never need these.",
}

FIELD_HELP: Dict[str, str] = {
    # Display
    "display.brightness": "Daytime brightness. 60-80 suits most rooms; 100 is very bright and makes the Pi work "
                          "harder. The Home page's brightness slider changes it until the next day/night switch.",
    "display.nightBrightness": "Brightness between *Night starts* and *Night ends*.",
    "display.nightFrom": "When the panel dims to *Night brightness*. Leave both night times empty for no dimming.",
    "display.nightTo": "When full brightness comes back.",
    "display.nightMode": "When night starts. **The times above** uses *Night starts* and *Night ends*. **Sunset** dims "
                         "30 minutes after sunset and brightens at sunrise, so it follows the seasons; it uses the "
                         "weather board's location and falls back to the fixed times if that isn't set.",
    "display.nightLift": "The night palette: at night, dim colours (grey labels, rules, secondary text) are lifted so "
                         "they don't vanish at low brightness. Black stays black. 1.0 turns it off; 0.75-0.85 suits "
                         "most rooms. Check it with test card T2 (Setup › Panel look).",
    "ember.enabled": "After *Ember starts*, the board shows only a dim clock until morning: no rotation, no glare. "
                     "Your team's live games, held boards and messages still show.",
    "ember.from": "When the Ember clock takes over, e.g. `00:00`. It ends when night ends.",
    "ember.brightness": "How bright the Ember clock is. 5-15 is a glow in a dark room.",
    "display.boardStyle": "The look of the boards. **Floodlight** is the new design: black background with no lit "
                          "header bands, yellow only for your team, club colours as thin marks down the edges, and "
                          "a line along the bottom (the Rail) for match time or the page you're on. **Classic** is "
                          "the 2026 look. Every board now has a Floodlight version; the celebrations, your GIFs and the welcome message look the same in both styles. Golf and F1 use their table and timing-tower layouts in Floodlight whatever *layout* is set, and F1 keeps its sideways timing tower. "
                          "Test card **T4** on the Colours page shows the main match cards both ways, and **PH** "
                          "(the photo card) the main screens with made-up clubs, for taking pictures of your board.",
    "display.rows": "LEDs from top to bottom on one panel: 32 for the usual 64x32 panels, 64 for 64x64 (those need "
                    "the HAT's E line connected - see *Your panel* below). The easy way to set the panel up is "
                    "**Setup > Your panel**; the board restarts when any panel setting changes.",
    "display.cols": "LEDs from side to side on one panel, usually 64. (Two 64-wide panels can also be set as one "
                    "128-wide panel with 1 in the chain - the same thing to the library.)",
    "display.chainLength": "How many panels are connected one after another from the same output, e.g. 2 for two "
                           "panels side by side.",
    "display.parallel": "Separate chains on adapters with more than one output (the Adafruit HAT has one; some "
                        "adapter boards have two or three). Each chain sits below the one before.",
    "display.pixelMapperConfig": "How the library arranges the chain into a picture. `U-mapper` folds a chain in two "
                                 "(4 panels in a 2x2 square, or 2 stacked); `V-mapper` stacks the chain; "
                                 "`Rotate:180` turns everything round for panels mounted upside down; several are "
                                 "joined with `;`, e.g. `U-mapper;Rotate:180`. *Run setup again › Your panel* fills this in.",
    "display.hardwareMapping": "How the panel is wired to the Pi: an **Adafruit RGB Matrix HAT or Bonnet** (most "
                               "common), the **HAT with the PWM jumper** soldered (smoother, less flicker), or "
                               "**wired straight** to the Pi's pins / a generic adapter.",
    "display.pitchMm": "The distance between LEDs, in millimetres: a 64x32 panel 256 mm wide is 4 (P4), 192 mm is 3 "
                       "(P3). The design uses it to keep anything you need from the sofa big enough to read.",
    "display.companion": "Only matters on a panel bigger than 128x32. The boards keep a 128x32 area (64x32 on a "
                         "64-wide panel) and the rest of the panel shows companions: **live scores** (two games "
                         "side by side, paging every few seconds), **the clock** with the weather and your next "
                         "game, and **your next games**. *Automatic* shows live scores while anything is on, then "
                         "the clock, then your next games, and never repeats the clock beside the clock board. "
                         "*Nothing* leaves the extra space dark with the boards in the middle.",
    "display.tallLayouts": "On a 128x64 panel (a 2x2 square, or two 64x64): a few boards use the whole panel "
                           "instead of the top half - the **table** seven rows a page with full club names, "
                           "played, difference and points; **each match** with big crests, both names and the "
                           "last scorers; **your live game** with the minute, sin-bin timers and red cards; the "
                           "half-time **Pulse** with every scorer underneath; the **clock** twice the size; and "
                           "the **countdown** with both crests. Everything else keeps the top half, with the "
                           "companion strip below. Off = always the top half and the strip.",
    "display.companionSide": "Where the boards sit on a bigger panel: top left (the extra space is below and to "
                             "the right) or bottom right (above and to the left), whichever suits where the "
                             "panel hangs.",
    "transitions": "Between boards: in the Floodlight style a band of light sweeps across (about a third of a "
                   "second), with the next board behind it; in the Classic style a quick slide up. Off = a "
                   "straight cut. (Also Floodlight: when your team scores, the new digits roll up on the live "
                   "card and the scorer's touchline flares for a moment.)",
    "messageTime": "How long a message typed on Home (or sent from a Shortcut) stays on the panel.",
    "smartRotation": "Skips leagues with no games in their date window, so the rotation isn't full of "
                     "*NO GAMES* cards. Their news and table still come round every third time. While games are "
                     "live, a quick pass over the live scores comes round more often.",
    "rotation.weatherWhenItMatters": "In the Floodlight style the clock already shows the weather now (or a rain "
                                     "warning), so the full weather board only comes round when it matters: rain "
                                     "on the way or likely today, wind of 30 mph or more, frost or heat. Otherwise "
                                     "it shows every fourth time round. Off = every time.",
    "rotation.newsEvery": "League news comes round every this many times (1 = every time). With tables on 2 as "
                          "well, news and tables take turns.",
    "rotation.tablesEvery": "League tables come round every this many times (1 = every time). Your team's table "
                            "still shows after its games on match day.",
    "rotation.reportTimes": "On the day of your team's game, the Coming up board's full match report (scorers and "
                            "stats) shows this many times; after that just the full-time result. 0 = always the "
                            "full report.",
    "rotation.fplWeekends": "The FPL board only from Friday to Monday, plus midweek while a gameweek is being "
                            "played.",
    "rotation.fplLeaguesTakeTurns": "With more than one mini-league, show one each time round instead of all of "
                                    "them.",
    "rotation.stocksMarketHours": "The stocks board only on weekdays between 8am and 9pm, when the markets are "
                                  "moving.",
    "staleAfter": "If the board can't refresh some data (the internet or ESPN is down), it keeps showing the last "
                  "data it had - even after a restart, as a copy is kept on the Pi. Once data is this long past "
                  "its refresh time, the board shows its age in small grey letters top right (e.g. *12M*) and, in "
                  "the Floodlight style, the line along the bottom turns grey. Live scores are stricter: "
                  "a minute without an answer from ESPN (or this setting, if shorter) and your live game, the "
                  "live round and the Director's extra showings show their age too, so a frozen score never "
                  "looks live.",
    "display.panelMode": "How fast the panel redraws itself.\n\n"
                         "- **Standard:** the most shades of colour.\n"
                         "- **Steady:** about 4x faster refresh; steadier to the eye, very slightly fewer dark shades.\n"
                         "- **Phone photos:** fastest, with dithering, so photos and videos don't show rolling bands.\n"
                         "- **Custom:** uses the four *Custom* settings below.\n\n"
                         "The board restarts to apply it (about 15 seconds).",
    "display.pwmBits": "Only for *Panel refresh: Custom*. Colour depth: 11 = most shades; each step lower roughly "
                       "doubles the refresh rate.",
    "display.pwmLsbNanoseconds": "Only for *Custom*. The shortest light pulse. Lower = faster refresh, but too low "
                                 "can leave faint ghosts.",
    "display.pwmDitherBits": "Only for *Custom*. Dithering recovers shades lost by fewer PWM bits. 0-1 is usual.",
    "display.limitRefreshRateHz": "Caps the refresh rate. A cap slightly below the normal rate (shown on the Health "
                                  "page) can make it steadier. 0 = no cap.",
    "display.gpioSlowdown": "Timing for the Pi model. Pi 4: 4. If the picture is glitchy, garbled or blank, try 3 or 5.",
    "display.gamma": "Deepens mid-tones so dark colours (claret, navy, brown) don't look washed out. 1.0 = no change; "
                     "1.6-2.2 is typical for LEDs. Easiest in Setup › Panel look, with the grey steps on the panel and the preview beside it.",
    "display.redLevel": "White balance. Lower a colour if white looks tinted (e.g. lower blue if white looks blue).",
    "display.greenLevel": "White balance. See *Red level*.",
    "display.blueLevel": "White balance. See *Red level*.",
    "crestStyle": "How club crests are shrunk to the panel.\n\n"
                  "- **Smooth:** a soft shrink of the real crest. Best for detailed crests.\n"
                  "- **Sharp:** less blur and a hard edge, so no dim rim of half-lit dots.\n"
                  "- **Pixel art:** solid colours. Suits simple crests; loses fine lettering.\n\n"
                  "Any club can be set differently on the Crests page (under Setup).",
    "dateFormat": "How dates are written on the panel and these pages.\n\n"
                  "- **Automatic** (default): the US way (SAT OCT 24, 10/24) for a place in the US, the UK way "
                  "(SAT 24 OCT, 24/10) anywhere else, and the UK way when no place is set. The place is the one "
                  "chosen in Setup › Where you are.\n"
                  "- **UK** or **US**: that way, wherever you are.\n\n"
                  "Times (24 or 12 hour) are set on each board.",
    "smallCrests": "What a club looks like at 16 dots and under: the split screen, the corner badge during your "
                   "game and the one-panel boards. A real crest shrunk that far is a smudge.\n\n"
                   "- **Badges in club colours** (default): one shield shape for every club, in the colours of its "
                   "crest, with the first letter of its code. A crest you've drawn by hand at that size on the Crests "
                   "page still wins.\n"
                   "- **The crest, shrunk:** as before.",
    "holdTime": "How long **Hold this board** on Home keeps the current board on. `0` = until you press "
                "Release or Next board.",
    "fontSet": "The lettering on the boards: four styles. It shows after the current board, so try each one.",
    # Sports
    "yourTeams": "Every team the board follows, in one list. Each has a role:\n"
                 "- **Club** and **National team** are your teams: picked out in yellow in tables and scores, and "
                 "followed by the Director, occasions, the Almanac and the Pulse in every league and cup. Your "
                 "first rugby national team is your Six Nations and World Cup team. A team can have a **sport**: "
                 "England (football) and England (rugby) are then two teams, each with its own switches, and you "
                 "can follow either or both (searching *England* in **Add** asks which). Without one, the name "
                 "matches in any sport. Each has five switches, all on "
                 "unless you tap one off: **Live game** (the board locks onto its live game: live card and match "
                 "feed), **Celebrations** (animations and fireworks instead of an alert banner), **TV Sync** "
                 "(shown as your TV has it), **Spoiler mode** (its scores hidden when Spoiler mode is on) and "
                 "**Match day** (its countdown board and the match-day show; a national team gets a countdown "
                 "board for the Six Nations, the Nations Championship, tests and the World Cup - or, in football, "
                 "the Nations League, the Euros and their qualifiers, the World Cup and friendlies).\n"
                 "- **Rival**: makes it a derby when one of your teams plays them, gets Rival watch banners and "
                 "the Director's rival bonus.\n"
                 "- **Golfer**: picked out on the golf leaderboards, with their own *Your players* card.\n"
                 "In config.yaml: `yourTeams: [{name: England, role: national, sport: rugby, without: [matchDay]}, "
                 "{name: England, role: national, sport: soccer}, ...]` (sports: soccer, rugby, football (the NFL), "
                 "basketball, hockey, baseball). "
                 "Full names, as ESPN writes them.",
    "sportsDefaults.favoriteTeams": "Your teams. They're picked out in yellow in tables and scores, get the "
                                    "celebrations, and the board can stay on their live games. They apply in every "
                                    "league and cup. Full names, e.g. `Northampton Saints, Manchester United`.",
    "sixNationsTeam": "The nation picked out in the Six Nations table, e.g. `England`, `Wales`, `Scotland`, "
                      "`Ireland`, `France`, `Italy`.",
    "worldCupTeam": "The nation picked out on the Rugby World Cup 2027 board - in the pools, the race for the "
                    "best third places and the bracket, and shown first in the morning recap. Blank = your Six "
                    "Nations team. Any of the 24, e.g. `England`, `Wales`, `Scotland`, `Ireland`.",
    "golfPlayers": "Golfers picked out on the golf leaderboards, with their own *Your players* card. Full names; a "
                   "surname on its own works when only one player in the field has it.",
    "sportsDefaults.layout": "- **Pinned:** the league's logo stays on the left and each game slides in and holds "
                             "still, with big crests and score.\n"
                             "- **Classic scroll:** games scroll continuously across the panel.",
    "sportsDefaults.scrollPause": "How long each game, table page or card holds still in the pinned layout.",
    "sportsDefaults.scrollDelay": "Speed of scrolling scores (lower = faster). 30-60ms reads well.",
    "sportsDefaults.boardDelay": "Time per game when games are shown one at a time rather than scrolled.",
    "sportsDefaults.previousDays": "How many days of results to show. `1` = yesterday and today.",
    "sportsDefaults.advanceDays": "How many days of upcoming fixtures to show.",
    "sportsDefaults.showRecord": "Shows each team's recent form (coloured W D L) before kick-off.",
    "sportsDefaults.headlines.enabled": "ESPN news headlines after each league's games. Each league board can turn "
                                        "its own off.",
    "sportsDefaults.headlines.scrollDelay": "Speed of the headlines (lower = faster).",
    # Your teams live
    "sportsDefaults.favoriteSticky": "While one of your teams is playing, the board stays on their game instead of "
                                     "rotating.",
    "sportsDefaults.stickyDelay": "How long it stays on your team's game before a short break. `0` = no breaks.",
    "sportsDefaults.stickyBreak": "What the break shows: just the other live scores; those and then one of your own boards; or one pass "
                                  "through every board. Your boards take turns, a different one each break, for 20 seconds at "
                                  "most; a longer board carries on from its next page when its turn comes round. "
                                  "With the Director on, *the other live scores* means the best two or three other "
                                  "games, at most a minute (and at most a third of `stickyDelay`), and no break when "
                                  "nothing elsewhere has changed since it was last shown.",
    "sportsDefaults.hideFavoriteScore": "Always hides your teams' scores (shown as ?-?) and their celebrations. For a "
                                        "one-off, use **Spoiler mode** on Home instead: it switches itself off.",
    "spoilerTime": "How long Home's **Spoiler mode** lasts before switching itself off. While it's on, your "
                   "teams' scores show as ?-?, with no celebrations, match-day show, news or tables in their leagues.",
    # Celebrations
    "celebrations.enabled": "An animation when one of your favourite teams scores: a try dive, a goal in the net, "
                            "penalties, conversions and drop goals. Test them on Setup › Colours and tests.",
    "celebrations.opposition": "A sad ball with the new score when the other side scores against your team.",
    "celebrations.wins": "Fireworks at full time when your team wins.",
    "celebrations.replayBanner": "After each score, the scorer and minute big (e.g. *TRY · 51'* / *FREEMAN*), then "
                                 "the new score.",
    "celebrations.missedConversions": "Rugby: about two match minutes after a try with no conversion, the ball "
                                      "drifts wide of the posts.",
    # Alerts
    "alerts.enabled": "A slim banner slides over whatever is showing when someone scores in the chosen leagues, "
                      "e.g. *EPL [GOAL] ARS 2-1 CHE SAKA 67'*. Your own teams' games use the celebrations instead. "
                      "A goal or try taken off by VAR or the TMO gets a red *NO GOAL* / *NO TRY* banner with the "
                      "score as it now stands, in these leagues and in your own teams' games (not in Spoiler mode); "
                      "a celebration still waiting for it is taken back.",
    "alerts.leagues": "Which leagues give alerts: the short names from [League short names](#t-leagues), or `all`.",
    "alerts.time": "How long each banner stays up. Long ones scroll.",
    "alerts.position": "Top or bottom of the panel.",
    "alerts.duringYourGame": "While the board is on your own live game: **A corner badge for big moments** (the "
                             "default) - the Director shows a small badge in the corner when something big happens "
                             "elsewhere, and other games' banners wait; or **Every banner, as usual** - every goal "
                             "and try banner from your alert leagues slides over your game too (no corner badge). "
                             "A goal or try of your own game that's ruled out shows its banner either way.",
    "alerts.rugbyKicks": "Penalties and drop goals give a banner too, not just tries.",
    "alerts.rugbyConversions": "A separate banner for each conversion.",
    "alerts.kickOffMoved": "**Kick-off moved**: when one of your teams' fixtures changes its kick-off time (a TV "
                           "pick, a police request), a banner: *MOVED NOR V BAT  SUN 16:30*. Read from the fixtures "
                           "your countdown and Coming up boards already show; the board has to have seen the old "
                           "time first, and a time ESPN hadn't set yet (midnight) moving isn't called a move.",
    "alerts.fullTime": "A banner with every final score in those leagues.",
    # Match day
    "matchDay.enabled": "From shortly before your team's kick-off, the board runs a match-day show: kick-off clock, "
                        "match card (ground, competition, TV), form and table, last five meetings, weather at the "
                        "ground and line-ups. Then the live game, then the full-time report. Applies to teams that "
                        "have a countdown board.",
    "matchDay.startBefore": "How long before kick-off the show takes over.",
    "matchDay.keepAfter": "How long the full-time report, form and table stay after the final whistle.",
    "matchDay.sharePanel": "**Until the last 30 minutes** (Premium): *Share the panel* keeps your boards and other "
                           "live games going, with a match-day visit every few minutes; *All match day* is match-day "
                           "pages only. See [the match-day show](#t-matchday).",
    "matchDay.tellOnce": "**Half time and full time** (Premium): *Told once* plays each as a story, then your boards, "
                         "with the score every few minutes; *Keep going* goes round and round. "
                         "See [the match-day show](#t-matchday).",
    "matchDay.highlights": "**Highlights at night** (Premium): on a day one of your teams played, every goal again "
                           "with the score as it was, the other results and tomorrow's games. Once, about a minute. "
                           "See [the match-day show](#t-matchday).",
    "matchDay.highlightsAt": "When the highlights start, 22:30 to begin with. If your team is still playing, it waits.",
    "celebrations.helmets": "**NFL: the helmet style** (Premium). An extra style for your NFL team's touchdowns and "
                            "field goals: two helmets in the team's own helmet colour with the crest on the side "
                            "slide in, TOUCHDOWN (or the ball through the posts, then FIELD GOAL) between them; then "
                            "the team's name in big outlined letters with the crest on top; then the scorer, the "
                            "score and the clock. The helmet colours are each team's main helmet (alternates "
                            "aren't followed); the crests are the board's own. Off: the usual celebration.",
    "celebrations.scale": "**Big moments look big.** Your celebrations follow the moment: a consolation (still more "
                          "than one score behind, or the game already won) plays faster; a goal or try that levels "
                          "it or takes the lead late on (football 75', rugby 65'), or any score in a derby, a final or "
                          "on a big day, gets an extra fireworks finale; everything else plays as normal. The live card's touchline flares once or three times to "
                          "match, and other games' banners don't flash for a dead game and flash five times for a "
                          "big one. Nothing is brighter at night, only longer.",
    "matchDay.walkOut": "**The kick-off walk-out**: 8 seconds as your game kicks off - both clubs' colours sweep "
                        "in, the crests slide in from the edges, *KICK-OFF* with the competition and ground, then "
                        "the live card. It follows TV Sync, so it plays as your stream kicks off. Never after a "
                        "restart mid-game, in Spoiler mode, for a game you're recording, or at night.",
    "matchDay.kickersTee": "**The kicker's tee** (Premium, rugby): after each kick in your games, the posts, the "
                           "kicker and their conversions today. See [match-day extras](#t-matchextras).",
    "matchDay.taleOfTheTape": "**Tale of the tape** (Premium): the two sides' seasons face to face before kick-off. "
                              "See [match-day extras](#t-matchextras).",
    "matchDay.clinched": "**Clinched and safe** (Premium): PLAY-OFF PLACE CLINCHED, SAFE and the like, once the table "
                         "makes it certain. See [match-day extras](#t-matchextras).",
    "matchDay.stadium": "**The pixel stadium** (Premium): your ground filling up before kick-off. "
                        "See [match-day theatre](#t-theatre).",
    "matchDay.duel": "**Head-to-head duel** (Premium, football): a scorer against the keeper he faces, before "
                     "kick-off. See [match-day theatre](#t-theatre).",
    "matchDay.playerCards": "**Player cards** (Premium): a trading card for every starter, keeper to forwards, "
                            "in the last 20 minutes. See [match-day theatre](#t-theatre).",
    "matchDay.weatherEffects": "**Animated weather** (Premium): the flag in the wind, and rain, "
                               "snow or fog on your live card. See [match-day theatre](#t-theatre).",
    "matchDay.bigMoments": "**Big moment gallery** (Premium, football): goals, penalties and red cards told in "
                           "pictures. See [match-day theatre](#t-theatre).",
    "matchDay.titleRace": "**The title race** (Premium): the race at the top and bottom in the run-in. "
                          "See [the story of the season](#t-seasonstory).",
    "matchDay.finalDay": "**The final day pressure room** (Premium): the last day's table as it stands. "
                         "See [the story of the season](#t-seasonstory).",
    "matchDay.recordWatch": "**Record watch** (Premium): club records in reach, and HISTORY MADE. "
                            "See [the story of the season](#t-seasonstory).",
    "matchDay.cupDraw": "**The cup draw reveal** (Premium): when your next cup tie appears, the draw on the panel, "
                        "then the tie once an hour for 24 hours. See [the draw, the diamond and lights out](#t-drawdiamond).",
    "matchDay.diamond": "**MLB: the diamond** (Premium): your baseball games with the bases, the count, each pitch in "
                        "the strike zone, a home run in the ballpark and the line score. "
                        "See [the draw, the diamond and lights out](#t-drawdiamond).",
    "matchDay.twoLegs": "**Two-legged ties**: the aggregate and who's going through, on a second leg. "
                        "See [the end of the football season](#t-runin).",
    "matchDay.zoneLines": "**Promotion and relegation lines** (Premium): on the tables, up close in the run-in, and a "
                          "flash when one flips on the last day. See [the end of the football season](#t-runin).",
    "display.mascot": "A small pixel pet in your club's colours, on the quiet boards wherever there's room. See "
                      "[the mascot](#t-mascot).",
    "matchDay.scorerFacts": "One or two lines about the scorer, straight after your team's goal or try. See "
                            "[scorer facts](#t-matchmoments).",
    "matchDay.stickers": "*GOT IT!* on the panel when a player first scores for your team, and a shiny sticker for three in "
                         "a game. See [the collection](#t-collection).",
    "matchDay.scrapbook": "Each celebration kept as the panel played it, to share from your phone. The latest 300 are kept, "
                          "about 100 KB each. See [the collection](#t-collection).",
    "matchDay.yearInSport": "Your year played back on 31 December and New Year's Day, and each club's season after its "
                            "reel. See [the collection](#t-collection).",
    "matchDay.tableShuffle": "The table moves from how it stood at kick-off to how it stands now, once, in the full-time "
                             "report. See [the table shuffle](#t-matchmoments).",
    "matchDay.tifo": "At 30, 15 and 5 minutes before a final, a derby, a decider or a knockout tie. See "
                     "[the tifo](#t-matchmoments).",
    "matchDay.tifoAlways": "Needs *The tifo, big games* on too.",
    "matchDay.tifoMessage": "Ten letters or so fit on a line, two lines at a time; a longer message takes turns.",
    "matchDay.breakingNews": "Read from ESPN's news for each of your clubs every 15 minutes. See "
                             "[breaking news](#t-matchmoments).",
    "matchDay.cornerScore": "**Your score in the corner** of whatever else is on while your game is live. It doesn't change what's "
                            "shown or for how long. See [your score in the corner](#t-corner).",
    "matchDay.typedResults": "**The results, typed out**: the afternoon's football or rugby, once, letter by letter. See "
                             "[the results, typed out](#t-corner).",
    "matchDay.sinBinClock": "**The sin bin clock** (Premium, rugby): the card, the clock and the score while he was off. See "
                            "[the sin bin clock](#t-turning).",
    "matchDay.turningPoint": "**The turning point** (Premium): the score or the card that settled your game, in the full-time "
                             "report. See [the turning point](#t-turning).",
    "matchDay.whileYouSlept": "**While you slept** (Premium): your teams' games that finished after 23:00, shown in the morning. See "
                              "[while you slept](#t-slept).",
    "matchDay.deadlineDay": "**Deadline day** (Premium): the window closing, and your club's deals as they're done. See "
                            "[deadline day](#t-deadline).",
    "matchDay.whenYouWatch": "**When you watch** (Premium): your team's record in the games you saw, and in the ones you "
                             "missed. See [your games](#t-yourgames).",
    "matchDay.iWasThere": "**I was there** (Premium): a ticket for every game you go to, stamped and torn. See "
                          "[your games](#t-yourgames).",
    "matchDay.seasonChart": "**The season chart** (Premium): your place after every round, as one line. See "
                            "[the season chart](#t-seasonchart).",
    "matchDay.roadToFinal": "**The Prem final** (Premium): the semi-finals as they stand, the road to Twickenham, extra "
                            "time and the kicking competition. See [the Prem final](#t-premfinal).",
    "matchDay.championsReel": "**The champions' reel** (Premium): your team's season straight after it wins something. "
                              "See [the Prem final](#t-premfinal).",
    "matchDay.playoffs": "**The NBA and NHL playoffs** (Premium): each series, the bracket, sudden death and the "
                         "handshake line, from mid-April. See [the playoffs](#t-playoffs).",
    "matchDay.lightsOut": "**F1: lights out**: the start of each Grand Prix, then who gained on lap 1. "
                          "See [the draw, the diamond and lights out](#t-drawdiamond).",
    "matchDay.lightsOutAfter": "How long after the race's start time the lights go out, 150 s by default (the "
                               "formation lap); your TV Sync delay is added. If the panel's lights go out before "
                               "the TV's, make it longer.",
    "matchDay.rivalry": "**The rivalry index** (Premium): before a derby, how heated it is. "
                        "See [the story of the season](#t-seasonstory).",
    "matchDay.varScreen": "**VAR decisions** (Premium, football): the decision on the big screen when ESPN reports it. "
                          "See [match-day extras](#t-matchextras).",
    "matchDay.goalReplay": "**Goal replay** (Premium, football): each goal in your games drawn on a mini pitch, "
                           "the ball from where it was struck into the net, then the scorer, the distance and the "
                           "foot. Goals against too. See [goal replays and shot maps](#t-replays).",
    "matchDay.shotMap": "**Shot map** (Premium, football): every shot in your games at half time and full time, each "
                        "team's end side by side. See [goal replays and shot maps](#t-replays).",
    "matchDay.pixelKits": "**Shirts on the scorer banners** (Premium): the scorer's shirt from the back, with the "
                          "number, in the kit worn that day. Set a club's stripes, hoops or halves on the Colours "
                          "page. See [goal replays and shot maps](#t-replays).",
    "display.retroLook": "**Retro look** (Premium): the whole board as **Teletext**, an **amber dot-matrix** or "
                         "**split-flaps**, on the Floodlight layouts. Celebrations, your GIFs and Spotify stay in "
                         "full colour; crests become blocks in club colours. See [the retro looks](#t-retro).",
    "halfTimeBoard": "**Half-time and full-time boards** (Premium): when two or more other games in your football "
                     "and rugby leagues are at half time, the old ground's board with the scores slotted in by "
                     "hand, lettered A-H; after your own half-time card, the same for the others; and the "
                     "full-time scores when a round of games has finished. Never your game, never in Spoiler mode. "
                     "See [the retro looks](#t-retro).",
    "matchDayColours": "**Your club's colours on match day**: on a day one of your teams plays, the Rail along the "
                       "bottom of every board and its page marks take that team's colour, from the morning to "
                       "midnight (Floodlight style). A final or another big day keeps its gold. With two of your "
                       "teams playing, the one that's live, or next to kick off, sets the colour.",
    "display.motion": "**Crest spins and score glints**: on your live card, both crests spin in like coins at "
                      "kick-off, and when a goal goes in the scorer's crest spins and a glint of light runs across "
                      "the score as it rolls over. The NFL, NBA, NHL and MLB cards too: at the kickoff, tip-off, "
                      "puck drop or first pitch, and on every score (the NFL drive tracker and the MLB diamond step "
                      "aside for the second the crests spin; the diamond only at the first pitch).",
    "display.colourBlind": "**Colour-blind mode**: about 1 in 12 men have red-green colour blindness, which turns "
                           "the board's green (a win, good news) and red (a loss) into the same olive. This swaps the "
                           "green for a blue, gives the form pips shapes (a win solid, a draw a bar, a loss hollow), "
                           "and when two teams' shirts would look alike, the away side's colour on the live card "
                           "turns white.",
    "display.idents": "**Station idents** (Premium): once an hour, in the first ten minutes past, by day, the board "
                      "shows a few seconds of its own ident, like a TV channel's: two floodlights clunk on and "
                      "FLOODLIGHT lights up, with the time underneath. In December it snows; on match day it's in "
                      "your club's colour with the kick-off time. Never during your game.",
    "seasonal.snow": "**Snow in December**: from 1 December to 6 January, snow falls on the quiet boards - the "
                     "clock, the weather and *Coming up* - with a bank of snow along the bottom edge. It never "
                     "falls on live scores, tables or celebrations, and it's drawn behind the board, so the time "
                     "and words stay sharp. The Ember clock stays plain at night. Switch it off here if you'd "
                     "rather not have it.",
    "seasonal.newYear": "**New Year's Eve**: 30 seconds before midnight on 31 December a countdown cuts in "
                        "(*NEW YEAR IN 0:30*, then the last ten seconds in big digits), and at midnight *HAPPY NEW "
                        "YEAR* with the year in gold and about 20 seconds of fireworks. Not on a dark screen, and "
                        "not while one of your own games is live.",
    "glance.enabled": "**Glance colours** (Floodlight style): while one of your games is on, the panel's two "
                      "outside edges glow **green** if you're winning, **red** if you're losing and **dim grey** "
                      "if it's level, over every board, so you can tell how it's going from across the room. A "
                      "**gold** dot top and bottom marks a big day (a derby or a final). Two of your games at once: "
                      "the left edge is the earlier kick-off. It follows the score as the board shows it (after "
                      "TV Sync), stays off in Spoiler mode and for a game you're recording, and holds the result "
                      "through the full-time show. Test card **G** (Colours and tests) shows every state at day, "
                      "night and Ember brightness.",
    "matchDay.autoMode": "**Match day starts itself.** From the start of your match-day show (`startBefore`, 2 hours "
                         "before kick-off) until 20 minutes after full time, the board is in the **Match day** mode: "
                         "everything on, with the Director, banners and celebrations. It takes over from a "
                         "scheduled mode such as Work, but never from Night (a late game keeps Night's "
                         "brightness) and never from a mode you picked on Home. Home says when it's on and why "
                         "(*Match day by itself, for Saints v Gloucester, 17:30*). Off = modes only change when "
                         "you or the schedule change them.",
    "matchDay.cardTime": "Time on each card of the show.",
    "matchDay.groundWeather": "A weather card for the ground at kick-off time.",
    "matchDay.otherBoards": "Boards that keep showing during the show, by type or name, e.g. `clock, spotify`. "
                            "Empty = only the show.",
    "matchDay.liveCard": "During the game, a card with both crests, the score, the minute and any cards.",
    "matchDay.liveCardTime": "Time on the live card each time round.",
    "matchDay.subsBoard": "**The substitution board**: when one of your team's subs comes on, the panel becomes the "
                          "fourth official's board for about 5 seconds: *SUBSTITUTION* and the minute, the number "
                          "going off in red with a down arrow, the number coming on in green with an up arrow, and "
                          "both surnames. Football only, from the line-ups on the match page. With TV Sync it waits "
                          "for the TV, and it never shows in Spoiler or Recording mode.",
    "matchDay.addedTimeBoard": "**The added-time board**: when the fourth official announces the added time at the "
                               "end of each half, a framed board with *ADDED TIME* and *+4* in big green digits, "
                               "for about 4 seconds. Football only, from the match commentary; with TV Sync it "
                               "waits for the TV.",
    "matchDay.crowdCard": "**The crowd and the referee**: once at half time of your game, *TODAY'S CROWD* with "
                          "the attendance in big digits and the referee underneath. Football only; nothing shows "
                          "when ESPN has neither.",
    "matchDay.pulse": "**The Pulse** (Floodlight style), after the stats card at half time and in the full-time "
                      "report: the whole panel becomes the match. Left to right is the match clock (a dotted line "
                      "at half time); above the centre line is the left-hand team, below it the right-hand team, "
                      "in their colours. Rugby: the score margin through the game, worked out from the scores "
                      "(try 5, conversion 2, penalty and drop goal 3, penalty try 7). Football: pressure - shots "
                      "and corners in a rolling 5 minutes, from readings the board takes during your team's "
                      "game; where it has none (it was off, or started late) the line is dotted, never filled "
                      "in. Scores and cards are ticked underneath at their minute, and the top line pages "
                      "through the scorers (*TRY 52' FREEMAN*), lighting each one's tick.",
    "director.enabled": "**The Director** (Floodlight style) decides what deserves the screen. Every 15 seconds "
                        "it scores each live game in the competitions you have a board for: your team +50, live "
                        "+10, a competition your teams play in +15 (another football or rugby league you follow "
                        "+5, US sports 0), close late on +20 (football a goal after 60', rugby 7 points after "
                        "50'), a rival level or behind +15, a title, top-four, play-off or relegation place at "
                        "stake +15 (only once a third of the season is played; in Europe's league phase the "
                        "lines are 8th and 24th, and cups have none), a final or derby +10; decided -10 (rugby "
                        "21+ after 50', football 3+ after 60'), nothing new since last shown -10. Then: live "
                        "games come first on each league board, each held for its airtime (3 s for a dead game, "
                        "about 7 s at 30, up to 15 s); the best live game that isn't yours (30+) gets extra "
                        "showings between boards, more often the higher it scores, but a game with nothing new "
                        "since it was last shown waits 10 minutes; during the match-day show before your game, "
                        "big games (50+) and games in your competition get extra showings too, and a board kept "
                        "in the show with nothing live and nothing new comes round once every 30 minutes; the "
                        "break from your game (`stickyBreak: live`) is the best two or three other games, at "
                        "most a minute and at most a third of the time on your game, and no break when nothing "
                        "elsewhere has changed; when your game is on and another scores 70+ (your other team's "
                        "game, say) the screen splits into two mini cards; a score in a big game elsewhere "
                        "shows as a small badge top right instead of a banner across your game; and a league "
                        "board with nothing live and nothing new is shown two times in three. The **Health** "
                        "page lists each game's score with its reasons and the latest decisions (quiet boards "
                        "skipped are counted), and *What the board showed* lists the live games with the most "
                        "time. Off = the rotation as before, with the old break (every live game in every "
                        "league).",
    "occasions.enabled": "**Big days** (Floodlight style). Each morning the board picks out the day's occasion "
                         "in the competitions it follows: a **cup final** (ESPN marks the match as the final), "
                         "**Grand Slam day** (the Six Nations final round with a team on four wins), **Super "
                         "Saturday** (the final round with the title open), a **title decider** (the leader "
                         "can't be caught if they win today) or a **derby** (your team against a club on your "
                         "Rivals list). From 9am the Rail turns gold on every board and the league board (and "
                         "your countdown, if it's your game) opens with the day's card - *GRAND SLAM DAY* in "
                         "gold, *FRA V ENG · 20:10* under it. On Six Nations final day the title race is spelled "
                         "out: *FRA: WIN = SLAM*, *IRE: BP WIN = TITLE*, *ENG: NEEDS HELP* (from every "
                         "combination of the day's results; clear on points only - level would come down to "
                         "points difference). At the final whistle of the deciding game: ten seconds of gold - "
                         "*GRAND SLAM*, *CHAMPIONS* or *CUP WINNERS* with the winner's badge, then the final "
                         "table with a trophy over the winner. If the winner is your team, your club's own "
                         "celebration plays instead. Spoiler mode hides your games' occasions.",
    "alerts.rivals": "**Rival watch**: when a club on your Rivals list falls behind, is pegged back, loses or "
                     "draws, a banner in a cooler blue with a little grin: *LEI LOSING 10-24*, *LEI LOST "
                     "10-24 FT*. Their good news isn't shown. From any competition the board follows, "
                     "whether or not it's an alert league (and not when they're playing your team).",
    "weatherWarnings.enabled": "**Weather warnings and floods** (UK): Met Office Weather Warnings for your region "
                               "(checked every 5 minutes) and Environment Agency flood warnings near the board "
                               "(every 15). A banner when one is issued or upgraded, then a card every half hour "
                               "while it's in force. See [Weather warnings and floods](#t-warnings).",
    "weatherWarnings.region": "Which Met Office region: worked out from the weather board's place, or chosen here.",
    "weatherWarnings.county": "Keep only warnings that list this county or area (as the Met Office names it, e.g. "
                              "*Northamptonshire*). Blank: every warning for the region.",
    "weatherWarnings.floods": "Environment Agency flood warnings and alerts (England only).",
    "weatherWarnings.floodRadius": "How far from the weather board's place to look for flood warnings.",
    "proDarts.enabled": "**Last night's darts**: the PDC's results in the morning, between boards. All of it the first time round, then a couple of "
                        "matches an hour until 18:00. Nothing when there was no darts, during your team's game, or while scores are hidden. It "
                        "needs a key. See [Last night's darts](#t-prodarts).",
    "proDarts.key": "Your own key from dartsapi.com, which is free. It's sent to them and nobody else, and it's never in the log or the support info. "
                    "The line underneath says whether it's working. See [Last night's darts](#t-prodarts).",
    "proDarts.player": "A surname, or the full name if there are two of them (*Ada Hart*). Their match comes first, set by set, and they're in "
                       "yellow in the rankings, wherever they are in them.",
    "rainRadar.enabled": "**The rain radar** (UK): the last hour of rain crossing a map of where you live, then how long "
                         "you've got and the next two hours as bars. Between boards every 20 minutes while it's raining or on "
                         "its way; nothing when it's dry. The place is the weather board's. See [The rain radar](#t-radar).",
    "rainRadar.headsUp": "The radar comes up once, straight after the board that's on, when rain is first seen half an hour "
                         "away. Off: it only comes round every 20 minutes.",
    "rainRadar.ground": "In the two hours before your team's game: the rain across the match at the ground, from kick-off to "
                        "full time, if any's likely. Football, rugby and cricket in the UK.",
    "onCall.words": "What [On a call](#t-oncall) says: ON A CALL, or your own words, such as *Recording*, *Revising* or *Baby asleep*.",
    "onCall.meetings": "[On a call](#t-oncall) comes on by itself for the meetings in your Calendar board's calendars: timed "
                       "events that aren't marked as free. The meeting's name is never shown.",
    "onCall.calendars": "The names of the calendars that count, as you gave them on the Calendar board. Easier to tick on **Home › On a call**.",
    "onCall.comeIn": "The sign turns green and says COME IN for a minute when you finish. If your team's playing it's ten seconds, then the game.",
    "onCall.holdGoals": "Your teams' goals, and everybody else's banners, wait while you're on a call. When you finish, each game "
                        "you missed something in is shown once: the score as it stands, and who scored. Off: they come up over the sign as usual.",
    "quietScenes.show": "**[Quiet scenes](#t-scenes)**: an empty floodlit ground, a log fire and, with Premium, a window on your own "
                        "sky, an aquarium and the northern lights. *Now and then*: one for 45 seconds between boards, on evenings "
                        "with nothing on. *Then more later on*: from 21:30 they have two minutes each, with the clock and Coming up "
                        "in between, until Night mode.",
    "quietScenes.from": "When they start coming round, on evenings with nothing live and none of your teams about to play.",
    "quietScenes.late": "When they get most of the evening, once an hour has gone by without a game.",
    "quietScenes.every": "The gap between scenes earlier in the evening.",
    "quietScenes.scenes": "The scenes that take turns. Easier to tick on **Home › Scenes**.",
    "onThisDay.enabled": "**On this day in sport**: once a day the board picks a sporting moment and a sportsperson "
                         "born today from Wikipedia, preferring your sports and British and Irish names. See "
                         "[On this day](#t-onthisday).",
    "bigEvents.enabled": "**Big events ahead**: countdowns to the big days in the sports on your boards - the Six "
                         "Nations, the Super Bowl, the Masters, cup finals and more. A card for each of the next "
                         "three (the days to go ticking over), then COMING UP: all three as bars, nearest first. "
                         "Only sports you have a board for; the dates come with board updates.",
    "bigEvents.every": "How often it can come round, between 08:30 and 22:00.",
    "onThisDay.every": "How often it can come round, between 08:30 and 22:00 (the moment and the birthday take turns).",
    "almanac.enabled": "**The Almanac**: the board keeps every final result it sees (and every score, card "
                       "and full time for 60 days) in `data/almanac.db`, and turns it into moments on a card "
                       "with a gold Rail: *100TH GAME ON THIS BOARD*, *5 WINS IN A ROW*, the last meeting with "
                       "today's opponent, your record against them, *ON THIS DAY · 2014 PREMIERSHIP FINAL*, and "
                       "the board's own birthday. Match-day moments join the match-day show; the rest appear "
                       "between boards. **So far:** the morning after each of your teams' league games, once, "
                       "*SAINTS SO FAR · 2026-27* with the record and place, then the best win, the longest run "
                       "of wins, home and away, and how it compares with last season at the same point (when the "
                       "Almanac has last season's games: import them as a CSV to have it now). **The season "
                       "reel:** the morning after each of your teams' last game of the season (England's after "
                       "each tournament) the board plays the season back, one game a beat: the result and its "
                       "biggest moment. The Almanac page has *Play on the panel* and *Download GIF* for every season it "
                       "has. See *The Almanac* in the features below.",
    "programme.enabled": "**The Programme** (Floodlight style): the fixtures that matter, ranked, at the moments "
                         "you'd want them. **TODAY** (08:00-13:00, today's games still to come), **TONIGHT** "
                         "(from 16:00, games kicking off from 17:00) and **THIS WEEKEND** (Friday 18:00 until "
                         "Saturday 08:00, Saturday's and Sunday's games). A title card, then one frame a game, up "
                         "to five: both crests, the kick-off big (yellow for your games), the competition and TV "
                         "channel above, and underneath the big day in gold (*DERBY DAY*, *CUP FINAL*) or what's "
                         "at stake (*PLAY-OFF RACE*, *TOP OF THE TABLE*), with the chance of rain at the ground "
                         "for your games when it's 40% or more. Games are ranked by the Director before kick-off "
                         "(your team, your competition, a rival, table stakes, a top-of-the-table clash, a big "
                         "day); your games come first, and a card only comes round when a game is worth it. "
                         "Never in Night or Work, never during your game or your match-day show, and fixtures "
                         "only, so it never spoils a score. Channels are the ones you set under *Ticker, line-ups "
                         "and TV* (ESPN only lists US channels).",
    "predictions.enabled": "**The prediction league** (off until you switch it on): from three days before each of "
                           "your teams' games until kick-off, the match-day show has **PREDICT: SCAN** with a QR "
                           "code, and Home has a **Predict** button. On the phone: a name (remembered on that phone) "
                           "and the score; you can change it until kick-off as your TV shows it, then it's locked. "
                           "**Points:** football 3 for the exact score, 1 for the right result; rugby 3 for the "
                           "right result with the winning margin within 5, 1 for the right result. At half time the "
                           "panel shows who has gone for what; at full time who got it right (the best in gold) and "
                           "the season table (August to June). A game you're recording, or any game in Spoiler mode, "
                           "isn't scored until you can see it. Guests on your Wi-Fi only reach the prediction page, "
                           "never the control page, even with a PIN set. Everything stays on the board.",
    "predictions.teams": "The teams whose games count. Empty means your teams (the ones with countdown boards and "
                         "your favourites); add England, say, to count their games too.",
    "matchDay.pulseCaptions": "**Captions on the Pulse**: under the chart, the top line pages through up to three "
                              "captions between the scorers - each side's longest spell in front (*SAINTS AHEAD "
                              "20'-50'*), a comeback from two scores down (*BATH COMEBACK 60'-75'*), a run of three "
                              "or more unanswered scores (*LEICESTER 25-0 RUN 44'-72'*), a late winner (*BATH WON IT "
                              "LATE 79'*), a late equaliser (*UNITED LEVELLED IT LATE 90+6'*), *LEVEL AT HALF TIME* and the "
                              "lead changing hands (*UNITED AHEAD 61'*). A team that comes back twice gets the later "
                              "comeback; stoppage time reads as ESPN gives it (90+6'). Your "
                              "teams go by the last word of their name as you typed it (SAINTS, UNITED), in yellow; "
                              "other teams by ESPN's short name; the minutes in white. They follow the score, even "
                              "for football, where the chart itself shows pressure. A game whose scores don't add up "
                              "yet, or that never changed hands and stayed within a score, has none.",
    "whileOut.enabled": "**While You Were Out:** when a phone says it's home (Setup › Phones), the board shows what "
                        "you missed since it left - your results, big days, rivals' bad news. See "
                        "[While You Were Out](#t-whileout).",
    "whileOut.minAway": "A trip shorter than this gets no recap (10 minutes at least, so a Wi-Fi drop never "
                        "counts).",
    "whileOut.nothingMissed": "When nothing happened while you were out: one *NOTHING MISSED* frame, or nothing.",
    "whileOut.morningAfter": "**The morning after** a big win (derby, final, into the top two or a play-off place, "
                             "or a big margin): the full-time card and What it means once Night is over, and once "
                             "more before 11:00.",
    "programme.every": "How long before the Programme comes round again (5 minutes at least). When two cards' "
                       "times overlap (Friday evening: TONIGHT and THIS WEEKEND) they take turns.",
    "almanac.every": "How long before the same Almanac moment can come round again. Moments only appear "
                     "between 08:30 and 23:00, and at least 15 minutes apart. `24h` = once a day.",
    "almanac.catchUpDays": "When it starts (and after the board has been off), the Almanac fetches the results "
                           "it missed in your teams' competitions, one ESPN day every 20 seconds, back this many "
                           "days - so streaks and last meetings are right from the start. `0` = only log what "
                           "the board sees.",
    "occasions.rivals": "Clubs that make it a derby when one of your teams plays them, e.g. *Leicester Tigers, "
                        "Bath Rugby, Manchester City, Liverpool*. Names as ESPN writes them (short names and "
                        "codes like LEI work too).",
    "matchDay.whatItMeans": "After each of your teams' games, in the full-time report: a card headed *WHAT IT "
                            "MEANS* with the consequence (*UP TO 2ND*), the gap (*1 PT OFF TOP*) and one fact, "
                            "from the board's own memory or ESPN's head-to-heads (*FIRST WIN V BAT SINCE 2019*, "
                            "*BIGGEST WIN ON THIS BOARD*). Off = the full-time card, scorers and stats only.",
    "matchDay.statsCard": "A stats card at half time and full time. Football: possession, shots, corners, fouls, "
                          "cards. Rugby: tries, conversions, penalties, drop goals, cards.",
    "matchDay.sinBin": "Rugby: a 10-minute countdown for each yellow card, on the match clock (pauses at half time).",
    "matchDay.redCardTime": "Rugby: `20m` for competitions with 20-minute red cards (a countdown like the sin bin). "
                            "`0` = red cards are just marked on the crest.",
    # Ticker
    "matchDetail.enabled": "During your teams' games, the match's events after the live card: every score, kick and "
                           "card with the player and minute, with the competition and TV channel.",
    "matchDetail.feed": "How those events are shown. **Still pages** (the default): the last three events, newest "
                        "first - TRY FREEMAN 51' - with a chip in the club's colour, your team's names in yellow and "
                        "the match time along the bottom; nothing moves, so it reads at a glance. At full time, every "
                        "event in order, three a page. **The scrolling ticker**: the competition, TV channel, score "
                        "and minute, then every event, scrolling past (the board before October 2026). The Classic "
                        "style and a single 64x32 panel always use the ticker.",
    "matchDetail.lineups": "On match day, both line-ups once ESPN has them (about an hour before for football; "
                           "rugby usually earlier). In the Floodlight style they're shown in formation, a page at a "
                           "time: shirts in club colours with the numbers (rugby 1-5, 6-10, 11-15; football keeper "
                           "and defence, midfield, attack, with the formation), your team first. Classic scrolls "
                           "them.",
    "matchDetail.lineupSubs": "Include the bench / replacements in the line-ups.",
    "matchDetail.tickerDelay": "Speed of the scrolling ticker (lower = faster).",
    "matchDetail.tv.*": "The UK channel shown on match cards and the ticker for this competition, e.g. `TNT SPORTS`, "
                        "`SKY SPORTS`, `BBC`. Leave empty if it varies; Premier League games change week to week.",
}

# ---------------------------------------------------------------------------
# Board types
# ---------------------------------------------------------------------------

BOARD_ON = ("Every board has an **On** switch, ▲ ▼ to move it in the running order, and a **?** that opens its "
            "entry here. Boards show top to bottom, and each can also have a `name:` (shown in Show now and used "
            "by `/api/show?name=`) and its own `onTimes` / `offTimes` schedule in `config.yaml`.")

BOARDS: Dict[str, Tuple[str, str, List[Tuple[str, str]]]] = {
    "league": ("Scores (league boards)", """
One board per competition: today's games (live, results and fixtures), then the league table and news if
they're on. Live games come round more often. Which competition is set by `league:`, using a
[short name](#t-leagues). Settings left blank here use *Scores and tables* (Setup › Boards and rotation).
""", [
        ("standings: limitPlayers", "Rows in the table (0 = all). Your team is always included."),
        ("watchTeams", "Only show these teams' games, e.g. `[BAT, LEI]`. `ALL` = everything; `TOP25` for US college."),
        ("liveOnly", "`true` = only show the league while it has a live game."),
        ("pinStyle", "`text` shows the league's short name in the pinned column instead of a hard-to-read logo."),
        ("leagueCard", "The card before the games: `auto` (logo if there is one), `logo`, `text` or `both`."),
        ("sixNationsMode", "`false` turns off the Six Nations title race and bonus-point table on that board."),
        ("sport / espnLeague / name", "Any ESPN competition that isn't in the list: see [League short names](#t-leagues)."),
    ]),
    "countdown": ("Countdown to your team's next match", """
Your team's next match: the date and kick-off time, then **N DAYS** to go, **TOMORROW**, and a ticking clock on
match day. It hides itself while the game is live and when there's no match within *Look ahead*. Teams with a
countdown board also get the match-day show, the Coming up board and the line-ups.
""", [
        ("leagues", "The competitions to look in, e.g. `[prem, championscup, challengecup]`."),
    ]),
    "calendar": ("Your calendar", """
Today's and tomorrow's events from your own calendars, three a page: a chip in each calendar's colour, the
time and the title, all-day events in gold. Over events drop off; with nothing left the board steps aside.
A banner comes up before each timed event. See [Your calendar](#t-calendar) for finding the private links.
""", []),
    "tennis": ("Tennis", """
Singles scores from ESPN while a tournament is on: one match a frame, two rows, each with the player's
country, name and set scores. The set in play is bold green, tiebreaks are in small figures. Live
matches come first (your players first, then the latest rounds), then the day's results; at a final
the winner turns gold and the top line says CHAMPION. ESPN gives sets and games only, so there are no
points within a game (15-30-40) and no serving dot. Hidden in [spoiler mode](#set-spoilerTime). Add it in
Setup › Boards and rotation, **+ Add a board**, *Tennis*.
""", [("tours", "`atp`, `wta` or both (the Grand Slams are on both)."),
      ("majorsOnly", "On: the Grand Slams only. Off: every tournament on the tours.")]),
    "cricket": ("Cricket", """
England, your county or both, from Tests to the Hundred, as far as ESPN has the scores. **On:** the total and the overs, both
batters (the green arrow is on the one facing), the bowler's figures and this over ball by ball; what's needed and from how many when
somebody's chasing; and the old scoreboard, its tins turning over as the overs go by. **Before:** today's match and its start in
your time. **After:** the result, until the next evening. Nothing on: the board steps aside. With Premium it does a lot more: see
[Cricket and the Ashes](#t-cricket). Hidden in [spoiler mode](#set-spoilerTime). Add it in Setup › Boards and rotation,
**+ Add a board**, *Cricket*.
""", [("england", "`false` leaves out England's men."),
      ("englandWomen", "`false` leaves out England's women."),
      ("county", "One of the eighteen counties, e.g. `Surrey`."),
      ("teams", "Any other teams by name, e.g. `[Trent Rockets, Surrey Women]`.")]),
    "fights": ("Fight night (UFC)", """
A UFC card from ESPN, shown only in fight week. **Before:** the main event, with the red and blue corners,
each fighter's record, the weight class and the rounds, then the running order in your time (early prelims,
prelims, main card). **During:** the fight on now with the round and the round clock counting down, the
last result (*OLIVEIRA WINS · KO/TKO · R2 3:41*), the fight up next, and the results so far, three a page.
**After:** the main event's result and every result, until the next evening. Results are hidden in
[spoiler mode](#set-spoilerTime). To stay on the fights all night, **Hold this board** on Home. Add it in
Setup › Boards and rotation, **+ Add a board**, *Fight night (UFC)*.
""", [("league", "`ufc` (the only one for now).")]),
    "fixtures": ("Coming up", """
Today's results for your teams as full-time cards with the scorers, then every fixture in the next few days
across all their competitions, with kick-off time, competition and TV channel. It uses the teams and
competitions from your countdown boards.
""", [("teams", "List teams here to use different ones from the countdown boards.")]),
    "leaderboard": ("Golf and motor racing leaderboards", """
Golf (`pga`, `liv`, `dpwt`, `lpga`) and racing (`f1`, `indycar`, `nascar`). A logo and event card, then the
leaderboard. Golf majors get a gold **MAJOR** tag; your [favourite golfers](#set-golfPlayers) are picked out; the
Ryder, Presidents and Solheim Cups get a match-play board: the score, the matches out on the course as a row of lights, each
pair and its hole, and the closest match on its own page. When the cup's won or kept, the winners' flag fills the panel.
""", [
        ("onTimes / offTimes", "Show it only on tournament days, e.g. Thursday 07:00 to Sunday 23:00: "
                               "`onTimes: [\"0 7 * * 4\"]`, `offTimes: [\"0 23 * * 0\"]`."),
        ("limitPlayers", "Rows in the leaderboard (0 = all). Your players are always included."),
        ("showLogo", "F1: the full-height logo before the race name."),
    ]),
    "clock": ("Clock", """
The time and date. *Clock + next fixtures* ticks your next matches underneath, with a rain warning when rain
is due in the next two hours.
""", [("rainWarning", "`false` turns off the *RAIN FROM 18:45* warning.")]),
    "text": ("Message", """
Your own words, e.g. a welcome sign. Use `|` where the second line should start. For one-off messages, type
them on Home instead.
""", [("textColor", "e.g. `{red: 0, green: 172, blue: 240}`."), ("font", "e.g. `9x18B` for the scrolling style.")]),
    "weather": ("Weather", """
Now and the next few days. Weather data from MET Norway (free, no account; CC BY 4.0). Place names from
OpenStreetMap (© OpenStreetMap contributors). The place is set in Setup or `config.yaml`.
""", [
        ("latitude / longitude", "Where to forecast. Find them by long-pressing the place in Google Maps."),
        ("location", "Or a town name instead of latitude and longitude."),
        ("currentForecast / dailyForecast", "Turn the *Now* card or the daily forecast off."),
    ]),
    "stocks": ("Stocks", """
Market indexes and shares, with a small chart. Symbols: `S&P500`, `NASDAQ`, `DOW`, `FTSE`, `FTSE250`, or any
Yahoo Finance symbol such as `AAPL` or `BARC.L`.
""", [("updateInterval", "How often prices are fetched, e.g. `5m`.")]),
    "spotify": ("Spotify now playing", """
Cover art, title, artist and progress of what's playing. It needs a one-off login, done on the Pi with
`python3 tools/spotify_auth.py`, and a Spotify Premium account (Spotify's rule for developer apps).
""", []),
    "fpl": ("Fantasy Premier League", """
Your gameweek points, mini-league tables with you picked out, and your team on the pitch in club shirts
(captain marked, auto-subs in blue).
""", [
        ("teamId", "**Required.** The number in the address of your FPL *Points* page: "
                   "`fantasy.premierleague.com/entry/1234567/event/7` → `1234567`."),
        ("leagues", "Empty = all your private mini-leagues, or list names or numbers."),
        ("pitchLines", "Faint pitch markings behind the team."),
    ]),
    "gifs": ("Your GIFs", """
Animated GIFs from the `gifs` folder play between boards, shuffled. 128x32 is the ideal size; others are scaled.
They never interrupt your team's live game. Some original retro animations are in `extras/retro` to copy in.
""", [("folder", "Where the GIFs are, `gifs` by default.")]),
}

BOARD_HELP: Dict[str, str] = {
    "league:scrollDelay": "Scroll speed for this league (lower = faster).",
    "league:previousDays": "Days of results for this league.",
    "league:advanceDays": "Days of fixtures for this league. Tournaments with weekly rounds suit 7.",
    "league:showNotScheduled": "Shows a *NO GAMES* card when there's nothing in the date window. Off = the league is "
                               "skipped instead (with Smart rotation, it's skipped either way).",
    "league:topScorers": "Football only. When the table comes round: the **Golden Boot** card (the leader, their goals "
                         "and the gap) and the top six scorers, three a page, each with their club's colour and your "
                         "team's players in yellow. From ESPN's leaders, fetched in the background every six hours; a "
                         "competition ESPN keeps no scorers for shows nothing.",
    "league:headlines.enabled": "ESPN news headlines for this league.",
    "league:standings.asItStands": "**As It Stands** (Floodlight style): while games are on, the table is worked out "
                                   "live from the scores - 3 points a win in football; 4 a win, 2 a draw plus try "
                                   "and losing bonus points in rugby (counted from the tries as they're scored). "
                                   "The Ladder's columns slide when the order changes and a gold pip drops in when "
                                   "a team earns a try bonus; bigger tables get green and red arrows for places "
                                   "gained or lost since kick-off. It starts when two or more games are on in the "
                                   "league, or one of your teams', and is shown every time round until ESPN's "
                                   "table has the results. Marked *PROVISIONAL* when two teams can't be separated "
                                   "from what ESPN gives (head-to-head, say). Off = the table as ESPN has it.",
    "league:standings.whatYouNeed": "A card after the live table for each of your teams in it: the place big "
                                    "(*SAINTS 2ND*), then the gaps - *1 PT OFF TOP*, *3 CLEAR OF 3RD* - and, if "
                                    "your game is today, what a win would do (*WIN = 1ST*; in rugby also *BP WIN* "
                                    "when a bonus-point win would do better). Late in the season: *2 TO PLAY*. "
                                    "Always the table as it stands, never a prediction. The same card shows on "
                                    "the countdown board and in the match-day show.",
    "league:standings.enabled": "The league table after the games, your team in yellow. Rugby tables include bonus "
                                "points.",
    "league:standings.view": "How the table is shown in the Floodlight style. **Glance, then the full table**: a "
                             "competition of up to 8 teams (the Six Nations) is shown as a Ladder: one column per "
                             "team with its points big, wins-losses underneath, then bonus points (or goal "
                             "difference). A bigger league shows the top three beside the three around your team "
                             "(or the bottom three), then the whole table three rows a page. **Glance only** stops "
                             "after the Ladder or that first view; **Full table only** skips it. In the Classic "
                             "style the table is always the four-rows-a-page list.",
    "league:seasonOnly": "Only show this board around the tournament, from *starting this long before* the first "
                         "match to *until this long after* the last. On by default for the Six Nations; useful for "
                         "World Cups too. Dates come from ESPN's fixture calendar (estimated from last year's until "
                         "the new fixtures are out).",
    "league:seasonBefore": "How long before the first match the board appears (with a countdown card for the Six "
                           "Nations).",
    "league:seasonAfter": "How long after the last match the final table stays.",
    "countdown:team": "The team, by full name, e.g. `Northampton Saints`.",
    "countdown:style": "- **Crests:** both crests, days to go in amber, and a ticking kick-off clock with the TV "
                       "channel on match day.\n- **Classic:** text only.",
    "countdown:lookAheadDays": "How far ahead to look for the next match. Beyond this the board hides itself.",
    "countdown:boardDelay": "Time on screen.",
    "leaderboard:layout": "- **Table:** logo and event card, then the leaderboard four rows a page (golf).\n"
                          "- **Timing tower:** logo and race card, then positions with team colours and gaps (F1).\n"
                          "- **Classic scroll:** one long scroll.",
    "leaderboard:scrollDelay": "Scroll speed (lower = faster).",
    "leaderboard:driverTeams": "F1 only. ESPN doesn't say which team each driver drives for, so the 2026 grid is "
                               "built in for the colour bars. If a driver changes team, add a line like "
                               "`Herta = Cadillac` (surname = team), separated by commas. Leave it empty otherwise.",
    "calendar:calendars": "Each calendar as *Name = private iCal link*, e.g. *Family = https://calendar.google.com/"
                          "...basic.ics*, separated by commas. The link is never shown back in full.",
    "calendar:days": "Today only, or today and tomorrow.",
    "calendar:busyOnly": "Show BUSY instead of each event's name. Events marked private are always BUSY.",
    "calendar:reminder": "Minutes before a timed event for the reminder banner. 0: no reminders.",
    "calendar:pageDelay": "How long each page stays.",
    "tennis:tours": "Which tours: `atp` (men), `wta` (women) or both. The Grand Slams are on both.",
    "tennis:majorsOnly": "On: the four Grand Slams only. Off: every tournament the tours play that ESPN carries. "
                         "Your players are shown wherever they play.",
    "tennis:players": "Surnames of players to show first, at any tournament: *Draper, Raducanu*.",
    "tennis:liveMatches": "How many live matches each time round (your players and the latest rounds first).",
    "tennis:results": "How many of the day's results after the live matches (0: none).",
    "tennis:pageDelay": "How long each match stays.",
    "cricket:england": "England's men, in every form of the game. Not the Lions or the under-19s.",
    "cricket:englandWomen": "England's women.",
    "cricket:county": "Your county's men. For the women's side add its name under Other teams: *Surrey Women*.",
    "cricket:teams": "Any other team ESPN covers, by its full name: *Trent Rockets, Sydney Thunder, Australia*.",
    "cricket:oldScoreboard": "White numbers on black tins, after the live scores. It comes round when something's changed, and what's "
                             "changed turns over. Not for the Hundred.",
    "cricket:moments": "Premium: a wicket, a fifty, a hundred or a win comes up over whatever's on. The other side's hundreds count too, but not "
                       "its fifties. Never during your own team's live game in another sport. Turning off *When the other side scores* in "
                       "Celebrations leaves out the ones that go against you.",
    "cricket:boundaries": "Premium: a short one for each of your team's fours and sixes, in T20s and the Hundred only.",
    "cricket:matchPages": "Premium: how the series stands, the day over by over, lunch, tea, stumps and rain. See "
                          "[Cricket and the Ashes](#t-cricket).",
    "cricket:history": "Premium: the day before a Test, and each morning until play starts, a picture of the ground and what's happened there: the last time these two "
                       "met there, your side's last four results, a big innings somebody's played for you, and a player close to a landmark. All of "
                       "it once an hour, a page at a time in between. While they're playing, a landmark comes round once it's nearly there.",
    "cricket:pageDelay": "How long the live scores stay up. What's needed in a chase stays for a bit less.",
    "fights:daysAhead": "How many days before fight night the card starts showing (5: from the Monday of fight "
                        "week for a Saturday card). Outside that the board isn't shown and asks ESPN only twice an "
                        "hour.",
    "fights:pageDelay": "How long each card stays: the main event, the running order, a result, a page of results.",
    "fights:liveTime": "How long the live round stays each time round. To stay on it, **Hold this board** on Home.",
    "leaderboard:tyreStints": "F1 only, on the weekend card after the race (until the day after): the winner's "
                              "tyres with the laps they pitted on, then every driver's stints as a strip, three a "
                              "page in finishing order: red soft, yellow medium, white hard, green intermediate, "
                              "blue wet, a gap at each stop. From OpenF1 (api.openf1.org), whose race data is free "
                              "once the race is over, from two and a half hours after the start: about six requests a "
                              "race. Tyre data from OpenF1 (openf1.org).",
    "leaderboard:weekendCard": "F1 only. The board opens with its title page. Then, from the day before practice, the weekend: a page "
                               "a day with every session in your time (the next one bold), and the grid after qualifying. Once the race is in, "
                               "how it was won and the standings take their place, until the day after. Then the timing tower. The race "
                               "also gets a line on Friday evening's THIS WEEKEND card. The times, grid and standings "
                               "come from Jolpica, a free F1 data service run by volunteers, asked about 55 times in a "
                               "race week. Data provided by jolpica-f1 API (github.com/jolpica/jolpica-f1). It doesn't have practice results. If it "
                               "doesn't answer, the tower carries on as before. Floodlight style, 128 wide and up.",
    "leaderboard:raceStory": "F1 only, once the race is in and until the day after: the top eight lap by lap with the winner's line kept bright, who "
                             "led and for how long, the pass that won it, who gained the most places, and the fastest lap round the circuit. About 45 "
                             "seconds, in full the first time and then once an hour. While scores are hidden it waits. See "
                             "[F1: race week and how it was won](#t-f1week).",
    "leaderboard:raceWeek": "Premium, F1 only. From the Monday of a race week until the race: a lap of the circuit from above, the last three winners "
                            "there, where on the grid its winners started, and whoever won from furthest back. All of it once an hour, a page at a time "
                            "in between.",
    "leaderboard:driver": "Premium, F1 only: in race week, a page on how this driver has done at the circuit, a bar for each race. Gold is a win, "
                          "silver second, bronze third.",
    "clock:style": "Big clock, or clock with your next fixtures ticking underneath.",
    "clock:boardDelay": "Time on screen.",
    "clock:enable24Hour": "Off = 12-hour clock.",
    "text:text": "The message. `|` starts the second line, e.g. `Welcome to|The Den`.",
    "text:style": "Two still lines with sparkles, or one scrolling line.",
    "text:scrollDelay": "Scroll speed for the scrolling style (lower = faster).",
    "weather:label": "The place name shown on the board, e.g. your village.",
    "weather:currentStyle": "Big icon and temperature (coloured by how warm it is), or the classic layout.",
    "weather:animatedIcons": "Moving sun, cloud and rain icons.",
    "weather:boardDelay": "Time on each weather card.",
    "weather:dailyNumber": "How many days of forecast.",
    "weather:metricUnits": "On: °C. Off: °F. Wind is in mph either way.",
    "stocks:symbols": "What to show, separated by commas, e.g. `FTSE, S&P500, AAPL`.",
    "stocks:layout": "One index per screen with a chart, or the classic scroll.",
    "stocks:scrollPause": "How long each index holds.",
    "stocks:scrollDelay": "Scroll speed (lower = faster).",
    "fixtures:days": "How many days ahead to list.",
    "fixtures:pageDelay": "Time on each page (two fixtures a page).",
    "fixtures:matchReport": "A full-time card with the scorers for your teams' games today.",
    "fixtures:reportDelay": "Time on the full-time card.",
    "spotify:boardDelay": "Time on screen. Longer if titles need to scroll.",
    "spotify:trackPause": "Pause before a long title starts scrolling.",
    "spotify:layout": "Cover art with title, artist and progress, or the classic layout.",
    "spotify:showBetween": "While music is playing, show it between every other board, not just in its turn.",
    "fpl:layout": "Gameweek points with each mini-league, then your team on the pitch; or the classic layout.",
    "fpl:gameweek": "The current gameweek (live while it's on) or the previous one.",
    "fpl:liveAlerts": "**FPL live.** During a live gameweek the board checks your team every minute and slides "
                      "a green banner in when your points go up: *FPL +6 SALAH (C) · 54 PTS*. The board itself "
                      "(Floodlight style) adds your captain's card - points so far, PLAYING NOW, or *BLANKED* "
                      "in red when his match is over with 2 or fewer - a green/red arrow beside your rank "
                      "against last gameweek, and in the two days before a deadline a countdown with a "
                      "captain reminder (it then shows even midweek).",
    "fpl:scrollDelay": "Speed of the team scroll (lower = faster).",
    "fpl:tableScrollDelay": "Speed of the mini-league tables (lower = faster).",
    "fpl:limitRows": "Rows of each mini-league (0 = all). Your team is always included.",
    "gifs:every": "1 = a GIF after every board, 2 = after every other board, and so on.",
    "gifs:fit": "Whole picture (black bars if it isn't panel-shaped), or fill the panel (cropping top and bottom).",
    "gifs:minLength": "Short GIFs loop until at least this long.",
    "gifs:maxLength": "Long GIFs stop here.",
}

# ---------------------------------------------------------------------------
# Feature how-tos, advanced settings, new owner, troubleshooting
# ---------------------------------------------------------------------------

FEATURES: List[Tuple[str, str, str]] = [
    ("warnings", "Weather warnings and floods", """
Switch on **Weather warnings and floods** in Setup › Boards and rotation › Around the house (UK only).

- **Met Office Weather Warnings** for your region, checked every 5 minutes: yellow, amber or red, the weather, and
  when, then when it was issued. Set **Only warnings for** to your county to skip warnings for other parts of the
  region.
- **Environment Agency flood warnings** within 10 km (England): severe flood warnings and flood warnings in red,
  flood alerts in amber, with the area.

A banner comes up when a warning is issued or upgraded (and for a flood warning); while any is in force, a card comes
round between boards every half hour. Nothing shows when all is quiet.

Contains Met Office Weather Warnings: © Crown copyright 2026, Met Office, used under the National Severe Weather
Warning Service Open Licence. Warnings on the board can be a few minutes behind: always check the latest at
https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings. This uses Environment Agency flood and river level
data from the real-time data API (Beta).
"""),
    ("oncall", "On a call", """
A light for the study door. **Home › On a call**: tap 15 minutes, 30 minutes, 1 hour or **Until I stop**. The panel says **ON A
CALL**, when you're free and how long that is, over everything, your team's game included. It turns amber, **NEARLY**, for the
last two minutes, and green, **COME IN**, for a minute afterwards (Next skips that).

- **Your own words**: type them under *What it says*: *Recording*, *Revising*, *Baby asleep*.
- **For meetings**: tick *Come on for meetings*. It reads the calendars on your [Calendar board](#t-calendar): timed events that aren't
  marked as free. Meetings that run straight on count as one. **Stop** switches it off for that meeting only.
- **Goals wait.** Your teams' games are shown once when you finish: the score, and who scored.
- **At night**: one that you start lights the panel even when it's off for the night, and it goes off again afterwards. A
  meeting doesn't. *Until I stop* gives up after eight hours, in case you forget.
- **A Shortcut or an iPhone Focus**: POST to `/api/oncall` when it turns on (add `?minutes=30` or `?until=11:30` if you know how
  long, `&words=Recording` for your own words) and to `/api/oncall?off=1` when it turns off. **Home › On a call** has the exact addresses.
"""),
    ("scenes", "Quiet scenes", """
For evenings with nothing on: a floodlit ground after everyone's gone home, where it rains when it's raining outside, and a
log fire. With Premium, the view from a window with your own sky (the sun and the moon where they really are, and this hour's
weather), an aquarium whose striped fish wear your team's colours, and the northern lights. The time stays in the corner.

- **By themselves**: from 19:00, one for 45 seconds every ten minutes, between your boards. From 21:30 they have two minutes
  each, with the clock and Coming up in between, until Night mode, the Ember clock or the screen going off.
- **Only when it's quiet**: nothing live on your league boards, and none of your teams playing in the next two hours. A kick-off
  or a goal ends the scene there and then.
- **All evening**: **Home › Scenes**, then **Put it on**. It stays until 5am or you stop it. Your team's game takes over ten
  minutes before kick-off, and the scene comes back after full time. Bins and weather warnings still come round.
- **Off, or your own times**: at the bottom of the same page. Untick a scene to leave it out. The fire takes its turn from
  October to April.

The window and the rain need the weather board to have a place.
"""),
    ("radar", "The rain radar", """
Switch on **Rain radar** in Setup › Boards and rotation › Around the house. It uses the weather board's place, and covers the UK.

- **The map**: the last hour of rain around you, a dot to a kilometre (two when it's coming from the north or south), light blue
  for drizzle up to red for a downpour. The white dot is you. Then it carries on, dimmer, until the rain reaches you.
- **How long you've got**: *RAIN IN 20 MIN*, or *DRY IN 35 MIN* once it's raining, and the next two hours as bars.
- **When**: between boards every 20 minutes while it's raining or due within an hour and a half, and once straight away when rain
  is first seen half an hour off. Nothing when it's dry, and never during your team's game.
- **At the ground**: in the two hours before your game, the rain from kick-off to full time, if any's likely.

**How it works it out:** a picture comes every quarter of an hour, and is about six minutes old when it does. The board slides the
last few over each other to find which way the rain's moving, and carries it on from there. It's good to a few minutes for a band
of rain. Showers that grow and fade on the spot can't be timed, so it only shows the map.

The radar is the Met Office's: British Crown copyright, the Met Office, used under CC BY-SA 4.0. The rain further ahead at the
ground is MET Norway's forecast (CC BY 4.0). The map: coast and roads from Natural Earth (public domain), towns from GeoNames (CC BY 4.0).
"""),
    ("prodarts", "Last night's darts", """
The PDC's results, the morning after. Setup › Boards and rotation › Darts.

**Setting it up** takes about two minutes. The results come from Darts API (dartsapi.com), and each owner has their own free key:

1. Tap **Get your free key** there (it opens dartsapi.com/free-api-key) and sign in with Google. There's no card to give.
2. Copy the key from your dashboard there.
3. Paste it into **Your Darts API key** and switch on **Last night's darts**.

The line under the key says how it's getting on. When it works, the board plays the darts once straight away.

**In the morning,** the first time round:

- **Where it was:** Alexandra Palace and a hill full of fancy dress for the World Championship, or three darts in the treble twenty and which
  tournament it was.
- **Up to five matches,** the final first and back from there, each with the players' flags. The sets count up as they were won, with the
  legs in the corner. The Premier League and others are played in legs, so those count up instead.
- **One of them set by set:** the legs in every set, whoever won it in orange. A long final goes over two screens.
- **The world rankings:** the top six and their prize money.

After that it's a couple of matches at a time, once an hour until 18:00.

- **Your player:** put a surname in and their match comes first, set by set. They're in yellow in the rankings, even outside the top six.
- **What's covered:** the World Championship and the other majors, the Premier League, the World Series, the European Tour and the Players
  Championships. If there are two in a day, it's the bigger one, and your player's matches from either.
- **What isn't:** live scores, fixtures, averages and 180s. The free key doesn't have them.
- **Something missing?** If they don't have the order the sets were won in, you get the final score. The set-by-set page only shows when every
  set adds up.
- **Your key:** the board uses a few of its 50 calls a day. It's kept in your settings, so it's in a backup you download. If somebody else gets
  hold of it, make a new one on your dashboard and the old one stops working.

Darts API is independent, and isn't connected with the PDC. Test card **T18** (Colours page) plays it with made-up players.
"""),
    ("onthisday", "On this day in sport", """
Switch on **On this day in sport** in Setup › Boards and rotation › Around the house. Once a day the board reads
Wikipedia's lists for today's date and picks a sporting moment (*2021 · Verstappen wins in Abu Dhabi to take his first
world title*) and a sportsperson born today (*Will Carling · rugby · 61 today*), preferring the sports on your boards
and British and Irish names. They take turns between boards, at most every 3 hours, from 08:30 to 22:00. Most dates
have only one or two sporting moments, so on some days it's only the birthday.

Text from Wikipedia, under CC BY-SA 4.0.
"""),
    ("play", "Home › Games: how it works, and the darts scorer", """
**Home › Games** turns the board into the scoreboard for whatever you're playing at home. Add the names of everybody who
plays at your house, tap who's playing (in the order they'll throw), and **Start**. It stays on the panel until you end it.

- **Other phones** join by scanning the code on the board: no app, on your Wi-Fi, and nothing leaves the house. A scanned
  phone sees the game and nothing else of the control page. With a [Control page PIN](#t-pin) the code is its pass. Each
  code is good for 12 hours.
- **Your team comes first.** When their game kicks off, yours waits; it's back at half time (once the first half's story
  has been told) and after the full-time report. *Put it on now anyway* overrules that.
- **Leave it for 25 minutes** and the board goes back to its boards. The game is kept: tap anything and it's back. A
  restart doesn't lose it either.
- **Still playing when the screen's due to go off?** It stays on until you've finished.
- **House table**: won and lost at each game this year, at the bottom of the page. *Undo* takes a result out again.
  Taking a name off the list keeps its results.

**Darts** (free): start from 501, 301, 701 or 170, best of any number of legs, for one to four players. Tap every dart, or
switch to **Just the total** and type what the three came to. The phone says the way out whenever there is one, and works it
out again after each dart. A bust, a double to finish and whose throw it is are all looked after. If you finish on a typed
total, say how many darts it took and the average is right. The board keeps everybody's average, best checkout and maximums.

**Quiz night** is on the same page: see [Quiz night](#t-quiz).
"""),
    ("playmore", "Pool, table tennis, the arcade and penalties", """
All on **Home › Games**, beside [darts](#t-play).

- **Darts that fly.** Tap a dart and it goes in where you said, with the way out beside the board. GAME SHOT, BUST and 180
  are given their due.
- **Pool.** First to however many frames. Tap whoever won the frame: the board breaks off for the next one and says whose
  break it is (take turns, or winner breaks). At one frame each to play it's BLACK BALL GAME. Say who's on reds if you like.
- **Table tennis.** To 11, 15 or 21. Tap who won the point; the serve, deuce, game point and match point are worked out.
- **Something else.** Cornhole, table football, shuffleboard: anything you play to a number, by its own name, with its own
  column in the house table.
- **The arcade.** *Keepers*: a goal each to guard and a ball that gets quicker, first to three, against the board or each
  other. *Snake*: it's a scarf, in your club's colours. *Keepy-uppy*: tap as the ring closes. The best three on each are kept.
- **Penalties.** One shoots, one's in goal, and both pick a spot on their phones: then 3, 2, 1 and look up. Two against each
  other, one against the board, or up to eight taking turns at the board's keeper. Best of five, then sudden death. Tick
  *Bring it up at half time of your game* and the code goes up for a minute at half time. It gives way for the second half,
  and what isn't finished is there after the game.

**Is it quick enough?** Tap *Arcade* on Home › Games, then **Time a tap from your thumb to the panel**. It measures your
Wi-Fi there and back, then twelve taps until their picture is up. Under 80 thousandths of a second is quick, under 130 you
won't notice. If it's over 200, stand nearer the router or put the phone on the 5 GHz Wi-Fi.

The games are drawn for a panel of 128 by 32. A bigger one shows them larger.
"""),
    ("gamenight", "Draft night and the sweepstake", """
Both are under *For a night, or a season* on **Home › Games**. Tap the names in first.

**Draft night** is a fantasy draft with everyone in the room, for football or the NFL. Choose how many places each squad has
and how long a pick can take, then **Draw the order**: the board draws it, and it goes back and forth each round. **Start the
clock** when you're ready.

- Each pick is typed: a name, a position and the club, on the manager's own phone or yours. THE PICK IS IN, the shirt, then
  everybody's squad filling up, a colour for each position.
- Run out of time and it moves on. You can come back to the pick you missed.
- *Hold the clock*, *Skip this pick* and *Undo* are on the phone running it.
- At any time, **Copy the whole list** to put in your fantasy site.

**The sweepstake** puts everybody's name in and draws a team for each: the Six Nations, a World Cup, the Euros and more. The
board fills in the teams once they're known, and you can change the list. More teams than people and everyone gets two or
three; more people than teams and some share.

From then on, while the competition is being played, the board shows it between boards: who plays who among you, the real
table with your names on it, and in a knockout who's STILL IN IT. It spots the winner. If it ever gets that wrong, put it
right on Home › Games. Up to four sweepstakes at once.

For **the Grand National**, or any race, type in the runners, then say who won.
"""),
    ("guests", "Guest mode: a visitor's team", """
**Home › Games**, *Guests*, **Show** puts a code on the board. A visitor scans it, says who they are and picks their club.
Until midnight the board follows that club as well: its league's scores, its live game with *TOM'S TEAM* on it, and the same
celebrations yours get. The code also comes round by itself while a [watch party](#t-party) is on.

- **Yours come first.** If both are playing, yours has the panel and theirs is in the corner.
- **Nothing is kept.** Your settings aren't touched, and none of it goes in your almanac, stickers, scrapbook or tickets.
- Up to four guests at once. After midnight it says goodnight and forgets them; if their game is still on, once it's over.
- Send somebody home early with *Say goodnight*.
"""),
    ("quiz", "Quiz night", """
**Home › Games › Quiz night** turns the board into a quiz or games-night scoreboard, run from your phone. Type in two to six teams and
the number of rounds, then **Start the quiz**: the panel shows the scores (the leader in gold) until you end it.

- **+1, +2, +3, −1** by each team; a team's name flashes gold when it scores.
- **Round**: ‹ and › move on a round; give it a name (*Music*) for the header.
- **Timer**: 30 seconds to 3 minutes, in big digits with the Rail emptying, then TIME'S UP.
- **Show the winners** for QUIZ CHAMPIONS; **End the quiz** to go back to the rotation.

Your team's live game still takes over; the quiz comes back after it. The scores survive a restart.
"""),
    ("calendar", "Your calendar", """
Add the **Your calendar** board (Setup › Boards and rotation › + Add a board) to show today's and tomorrow's events
from your own calendars, three to a page: a chip in each calendar's colour, the time, and the title (all-day events
in gold). Events drop off once they're over, and with nothing left the board steps aside. A banner comes up
**30 minutes** before each timed event (set **Reminder**, 0 for none).

The board reads each calendar's **private iCal link** every 15 minutes:

- **Google Calendar:** on a computer, open Google Calendar's settings, pick your calendar, then Integrate calendar: **Secret address in iCal format**.
- **Apple (iCloud):** share the calendar as a Public Calendar and copy its webcal link (the board reads webcal links).
- **Outlook:** in Outlook's settings, Calendar, Shared calendars, Publish a calendar: the ICS link.

Paste each into **Your calendars** as *Name = link* (Family = https://...). The link is a key to your calendar, so
the board never shows it back in full, never writes it to its log, and hides it in the support report. **Just say
BUSY** hides every event's name on the panel; events marked private are always BUSY. Repeats, moved or cancelled
meetings and holidays that last several days are all understood.
"""),
    ("bins", "Bin night", """
**Home › Bins** reminds the house to put the bins out. The day before a collection, from 6pm (or the time you set
in **Remind from**: midday, say, to see it on your phone at work) until 11pm, the board shows **BINS TONIGHT** between boards, every ten minutes, with each bin drawn in its own
colour; on the morning, **BIN DAY** until 9am. Tap **Bins out** on Home › Bins and the reminders stop for that
collection.

Councils rarely publish a calendar the board can read, so you type your bins in once:

- **Name and colour.** Black bins are drawn dark grey (LEDs can't show black).
- **How often** (every week, or every 2, 3 or 4 weeks) and **any one collection date**: the rest follow from it.
- **A change from a date**, for when your council changes the pattern (fortnightly to three-weekly, say). If the
  council hasn't published the new dates yet, leave the first collection blank: that bin stops showing from the
  change until you add it, and the page reminds you.
- **Moved collections** for Christmas and bank holidays: the usual date and the new one (blank if it's skipped).

**Coming up** lists the next collections, so you can check them against the council's calendar. Nothing is fetched:
the board works it all out. Remind from, Out by and the switch are at the top of the page.
"""),
    ("matchday", "Match day", """
For each team with a **countdown** board, match day builds from [Show starts before kick-off](#set-matchDay-startBefore)
(two hours) in five chapters. With *The pixel stadium* on, the ground opens each one, fuller every time:

1. **The build-up**, 2 hours to 1: a visit every four minutes, with the kick-off clock, the match card, the weather
   at the ground, the last meetings and more, two pages at a time.
2. **Team news**, the moment ESPN has the line-ups, once: your side on a pitch with every shirt's number, then a walk
   along the team, one line at a time with full names. Rugby goes front row, second row, back row and on to the bench.
3. **Head to head**, 1 hour to 30 minutes: form, the tale of the tape, the duel, the rivalry, the title race. Three
   pages every two and a half minutes.
4. **The ground fills**, 30 minutes to 5: match day has the panel, with the line-ups, player cards and the tifo between.
5. **The last five**: a full ground, the clock ticking on the big screen, and the tifo. Then the walk-out.

Between visits your other boards and other live games carry on. For match-day pages only, all the way, set
[Until the last 30 minutes](#set-matchDay-sharePanel) to *All match day*. Home lists the chapters with their times,
and **Show now** plays one.

At kick-off it switches to the live game: the live card (score, minute, cards, rugby sin-bin timers), the ticker and
the score card.

**Half time and full time are each told once.** Half time: how it happened, the one number that tells the half, the shot
map, the table if it stays like this, and when the second half starts. Then your boards, with the score and the countdown
every few minutes. (The second-half time is worked out: 15 minutes from when the half ended, 13 in the NFL.) Full time: the
result, how it happened, the star when there is one, what it means, the table moving, and who's next, then a recap every
five minutes. For the old way, round and round, set [Half time and full time](#set-matchDay-tellOnce) to *Keep going*.

**Highlights at night** (Premium): at 22:30 on a day one of your teams played, the floodlights come on, every goal of your
game is replayed with the score as it was, then the other results and tomorrow's games, and the lights go out. Once, about
a minute. It waits for a game that's still on, and stays quiet with spoilers hidden or the screen off. All the options are
in Setup › *Match day and alerts* › *Timing*.
"""),
    ("tvsync", "TV Sync", """
Streams (and to a lesser extent Sky) show the match later than ESPN reports it, so the board can tell you
about a try before you see it. **TV Sync** holds back the games you're watching so they
land just after your TV: the score cards, live card, minute, tables, alerts, celebrations and full-time report
all wait. The aim is never before your TV, usually a few seconds after it.

1. In **Setup › TV Sync**, pick what you're **Watching on**: Aerial (no delay to start with), Sky (5 s) or Streaming (30 s), or
   Custom and type the seconds.
2. During a game, the moment you see a try, penalty or goal on TV, tap **Just saw it** (not conversions:
   they follow the try too closely to tell apart). The board matches the tap to the score ESPN sent nearest
   to it in time - one it already had, up to 3 minutes before, or the next one it sends, up to 4 minutes
   after - so the result can take a moment to appear. A second tap within 45 seconds counts once.
   It keeps your last five taps and sets the delay to the longest of them plus 3 seconds, so scores arrive
   just after the TV rather than some of them just before it. A tap far longer than the others (you were
   out of the room) is ignored. Typing a delay replaces the taps.
3. **Each competition gets its own delay**, because ESPN is quicker with some than others. A competition
   you haven't tapped in yet uses the delay for what you're watching on. **Setup › TV Sync** lists each one.
4. **When ESPN is behind your TV** (it can be for rugby: a minute or more), the delay is 0. The board can't
   show a score before ESPN sends it, so scores land as soon as ESPN has them, still after your TV.
   **Setup › TV Sync** says how far behind ESPN is.
5. Each tap also says how the board did on that score: **+4** means it let the score through 4 seconds after
   your TV, **-2** two seconds before. **Setup › TV Sync** shows the last five.

**Paused or rewound your stream?** On your game on Home (while it's live): **Pause** holds every game you're
watching where it is (the minute stops, the hourglass becomes a pause sign) until you press **Resume**, which
adds the time you were paused to the delay. **Back 30 s** adds 30 seconds; a score already on the board stays
up, and the next ones wait for your TV. **Catch up** goes back to the normal delay. It works with TV Sync off,
survives a restart, and clears itself once your games are over. Taps on **Just saw it** while paused or rewound
are measured against your TV. The league table waits too: it stays as it was until you've seen your game out. Shortcuts: POST `/api/tvsync/pause`, `/api/tvsync/resume`,
`/api/tvsync/back?seconds=30` and `/api/tvsync/live`.

**What's delayed:** your teams, your Six Nations and World Cup teams (Setup › Teams), the watch-party game, and
any game you add under **Also delay** (on now or in the next three days; it stays for 12 hours, tap x to
remove it). **Setup › TV Sync** lists them under *Games that wait for your TV*. Other games run in real time.

While a game you're watching is live and a delay is set, the board reads ESPN every 5 seconds (10 without a
delay), so it knows when each score arrived to within 5 seconds. The readings behind the delay are kept on
disk, so a restart mid-match doesn't show the latest score early; a game first seen already under way shows
**?** until the delay has passed. A small hourglass top left of the live card and score card shows a game is
being held back. The setting is kept through restarts and updates. Siri Shortcuts / Home Assistant: POST
`/api/tvsync/saw` taps the button; POST `/api/tvsync?source=stream&seconds=40` sets it.
"""),
    ("wifi", "Wi-Fi: taking the board somewhere else", """
Plug the board in at a friend's house and you can put it on their Wi-Fi from your phone. There's nothing to do before you go.

1. **Wait half a minute.** The panel says **LOOKING FOR WI-FI**. When there's nothing it knows, the board makes its own small
   hotspot and shows a code.
2. **Scan the code** with your phone's camera and join. A page opens by itself. On Android you may have to tap *Sign in to
   network* first. If your phone says there's no internet, stay on it: there isn't meant to be any.
3. **Pick the Wi-Fi**, type its password and tap **Join**.
4. **Look at the board.** It says **CONNECTED**, then shows the control page's new address with a code to scan. Put your phone
   back on the same Wi-Fi first.

If it doesn't work the panel says why (**WRONG PASSWORD**, **COULDN'T JOIN**, **CAN'T SEE IT**, **NO ANSWER**) and the hotspot comes back, with the same
code. If your phone won't scan, the panel shows the hotspot's name and password every few seconds instead.

**The same thing works at home** when you change your router, or its password.

- **Before you go:** if you know their Wi-Fi's name and password, add them in **Setup › Advanced › Wi-Fi**. The board then joins by
  itself when it gets there. **Forget** is on the same page for afterwards. (A router that only speaks WPA3 has to be picked from the
  hotspot instead.)
- **To see how it goes first:** *Try the hotspot now*, on that page.
- **On somebody else's Wi-Fi the control page asks each new phone for the code on the panel**, once, unless you've set a
  [PIN](#t-pin). The phone that scans the new address is let in without it. Home is the first Wi-Fi the board was on. If you've
  moved or changed your router, tap *This is home*.
- **The hotspot** has a new password every time, shown on the panel and nowhere else, and no internet. None of the control page is on
  it but the page that picks a Wi-Fi. It goes off after 15 minutes with nobody on it. Unplug the board and plug it in to have it back.
- **After a power cut** your router may take longer to start than the board. The hotspot comes up meanwhile, and the board goes back to your
  Wi-Fi by itself within a few minutes. In the hours the screen is off, the panel stays dark for the first four minutes of that.
- **While it's running,** the board waits until it's been without Wi-Fi for 20 minutes.
- **Your Wi-Fi's password** goes into the Pi's own settings, in a file only the Pi itself can read: where the router allows it, as a key
  worked out from the password and not as you typed it. It's never in the log, a backup or the support info.

**It can't join** Wi-Fi that wants a username, or that opens a sign-in page, as hotels have. On some guest networks your phone can't
reach the board: [Tailscale](#t-away) gets round that. On Raspberry Pi OS Bullseye it can't join a network that only speaks WPA3. A board
set to run without root (`sudo scoreboard run-as`) can't change its Wi-Fi at all.
"""),
    ("away", "Away from home: the control page on 4G", """
The control page normally only works on your home WiFi. To use it anywhere - on 4G, at a mate's house -
use **Tailscale** (free for personal use). It makes a private link between your phone and the Pi; only
devices signed in to your account can reach it.

1. **On the Pi** (keyboard and screen, or SSH): run `curl -fsSL https://tailscale.com/install.sh | sh`, then
   `sudo tailscale up`. Open the link it prints and sign in (Google, Apple, Microsoft or GitHub account).
2. **On your phone:** install the Tailscale app and sign in with the same account. Leave it switched on.
3. **Open the control page** with the Pi's Tailscale name or its 100.x.x.x address (both shown in the app),
   e.g. `http://raspberrypi/` - add `:8080` if your board uses port 8080. Add it to your home screen as a
   second icon.

Siri Shortcuts and Home Assistant requests (Spoiler mode, Just saw it, Show now) then work away from home too:
use the Tailscale address in them.

**Don't** open a port on your router instead: the page is plain HTTP with, at most, a short PIN, so anyone who
found it could try to change your board.
"""),
    ("flight", "What the board showed, and match recordings", """
Two records on the **Health** page help judge the board on evidence rather than memory.

**What the board showed** (the flight recorder) logs everything the panel shows: when, for how long, where it came
from (the rotation, your live game, a Director spot, an Almanac moment, a celebration, a message...), the reason,
and how old its data was. Banners over a board, the corner badge when it's drawn over your game, boards the
Director skipped and the Director's decisions are logged too, and so is every live game shown - on its board's turn,
as an extra showing, in the break from your game or the split - with its seconds and score. Pick a day to see where
the time went, the boards with the most time, the live games with the most time and anything shown again within 10
minutes. **Download the log** gives the last 7 days as a spreadsheet. Kept 30 days.

**Match recordings** keep ESPN's live data while one of your teams is playing (from about 15 minutes before kick-off
until half an hour after), so a real match can be replayed later to test the board. Only ESPN's data is kept -
never FPL, Spotify or the weather. **Record the next 3 hours** records another round by hand. Recordings are kept
30 days and 500 MB at most, oldest first, and can be downloaded from the list. On a computer,
`python3 tools/replay.py RECORDING.jsonl.gz --frames out/` replays one and shows what the board did.

Both stay on the Pi (in `data/`) and are never part of an update. `flight: {enabled: false}` or
`recorder: {enabled: false}` in config.yaml switches them off.
"""),
    ("party", "The watch-party predictor", """
Friends round for a game? On Home, tap **Watch party** on your next game, or open *Watch party for another
game* and pick one (on now or in
the next three days in the competitions the board follows, your teams first) and tap **Start**. It can switch
to the Watch party mode at the same time.

- **Before kick-off** the panel shows a QR code with *SCAN TO PREDICT* every couple of minutes, then who has
  gone for what. Guests point their phone camera at the code, type a name and a score, and can change it until
  kick-off. *Show it now* on Home puts the code up straight away.
- **At half time** the panel shows the leaderboard as it stands; **at full time** the winner gets fireworks and
  their name in gold, then the final table comes round every few minutes for 45 minutes. Then it ends by
  itself (or tap *End the party*).
- **Who wins:** getting the result right comes first (home win, away win or draw), then the fewest points (or
  goals) out in total, then whoever predicted first.
- **Guests** only see the guest page - never Setup or the rest of the control page. With a
  [Control page PIN](#t-pin) set, the code on the panel is their pass for that game only. Phones need to be on
  your WiFi.
- **Will phones read it?** Try **Q** on *Colours and tests* first: two phones' cameras from a metre or two.
  On a 128x64 panel the code is twice the size. If they struggle, turn the brightness down a little or step
  closer; the guest link is also shown on Home to share in a group chat.
- The address in the code is the Pi's own (e.g. *http://192.168.1.20/p/AB12*). If it's wrong (two network
  connections, say), set `party: {address: 192.168.1.20}` in config.yaml.
"""),
    ("pin", "Control page PIN", """
Off unless you set one (Setup › Advanced, *Control page PIN*). With a PIN of 4 to 8 digits, each phone or computer
asks for it once and is then remembered for 180 days. **Lock this device** forgets the one you're using;
changing the PIN makes every other device ask again.

- **Shortcuts and Home Assistant:** add a header `X-PIN` with your PIN to each request (in Shortcuts, *Get
  Contents of URL*, *Headers*).
- **Wrong guesses:** after five, that phone or computer waits a minute before the next try, then longer each
  time (up to 15 minutes).
- **Forgotten it?** On the Pi (SSH, or a keyboard and screen) open `config.yaml` with
  `nano ~/pi-scoreboard/config.yaml`, delete the `controlPin:` line and the two lines under it, and save. The
  page is open again straight away.

**Without a PIN** anyone on your WiFi can still use the page, but some things ask for **the code on the board**:
installing a file, going back a version, restoring or downloading a backup, restarting the board or the Pi, unlinking
Premium, running Setup again, changing how the panel is driven, deleting a recording, seeing your calendars' private
links or your darts key, and setting the first PIN. The phone that first set the board up is remembered already. Six digits light up on the panel for two minutes; type them once and that phone or computer is
remembered for 180 days. It shows you're in the room. *Check for updates* never asks, because it only installs our own
releases. If the panel can't be read, use `sudo scoreboard update` on the Pi (SSH) instead.

**Away from home, without a PIN,** the whole page asks a phone it doesn't know for that code: see
[Wi-Fi](#t-wifi).

The PIN is stored only as a salted hash. It keeps visitors on your WiFi out; it doesn't make it safe to put
the page on the internet - use Tailscale (above) for that.
"""),
    ("profiles", "Modes: Match day, Work, Watch party, Night, Weekday", """
A mode changes what the board does for a while without touching your settings. Pick one under
**Mode** on Home (until the schedule next changes or your next match-day show starts, for 3 hours or until morning):

- **Match day** - everything, with the Director, goal alerts and celebrations.
- **Work** - the clock, Coming up, countdowns, weather and stocks; no goal banners.
- **Watch party** - live sport only (league boards, countdowns, Coming up) at full brightness.
- **Night** - just the clock, dimmed; no banners or celebrations.
- **Weekday** - a short loop for working days: the clock, Coming up, your countdowns, your clubs' home leagues
  (the first competition on each countdown; not the US leagues, whose games are overnight), weather, FPL, your
  message and stocks. Every other league and golf / F1 shows its results until 10:00, then only while a game is
  live. Goal and try banners and celebrations stay on. Schedule it under **Setup › Modes**, e.g. Mon-Fri
  08:00-17:30.
- **Normal** - your settings as they are. *Back to the schedule* hands over to the schedule below.

Your team's live game still takes over in any mode.

**Changing them:** *Edit modes* (beside Mode on Home) opens
**Setup › Modes**. For each mode choose its boards (all of them, kinds of board, or single boards), whether goal and
try banners, the Director and celebrations are on, off or as usual, and a brightness. Type a name under the modes
and **Add** to make your own (e.g. Sunday). Under **Schedule**, add times when a mode switches on by itself, with the
days it applies; times can run past midnight. Every change saves by itself. In config.yaml the same thing looks like this:

```
profiles:
  work: {boards: [clock, fixtures, countdown, weather], brightness: 50}
  sunday: {name: Sunday, boards: [league, countdown], alerts: false}
  schedule:
    - {profile: work, days: [mon, tue, wed, thu, fri], from: "09:00", to: "17:30"}
    - {profile: night, from: "23:00", to: "07:00"}
```

`boards` takes board types (clock, fixtures, countdown, league, weather, stocks, fpl, spotify,
leaderboard, gifs, text), board names or league codes (prem, epl), `yourleagues` (your clubs' home leagues) or
`all`; `liveAfter: "10:00"` shows the other leagues and leaderboards only while live from that time; a mode can also set
`brightness` (1-100), `alerts`, `director` and `celebrations` (true/false). Siri Shortcuts / Home
Assistant: POST `/api/profile?name=night` (add `&hours=3` for a while; `name=normal` or `name=auto` to
go back).
"""),
    ("whileout", "While You Were Out and the morning after", """
Your phone tells the board when you come home, and the board shows what you missed. Set it up in **Setup › Phones**.

**How it knows you're home.** An automation on your phone sends one request when the phone joins your home Wi-Fi
(`POST http://<board>/api/hello?who=jack`) and, optionally, one when it leaves (`/api/bye?who=jack`), which makes
"since you left" exact. Setup › Phones shows both addresses with your phone's name filled in.

- **Android:** the **MacroDroid** app. A macro with the trigger *Connectivity › Wifi State Change › Connected to
  Network* (your home Wi-Fi) and the action *Web Interactions › HTTP Request*, method POST, the arrive address; a
  second with *Disconnected from Network* and the leave address. MacroDroid needs Location (and location on) to see
  which Wi-Fi you joined - that's an Android rule - and works best with battery optimisation off for it.
  Tasker or the Home Assistant app can send the same request.
- **iPhone** (iOS 17 or later): **Shortcuts › Automation › + › Wi-Fi**, your network, **Joins**, **Run
  Immediately**; the action *Get Contents of URL* with the arrive address, method POST. A second automation with
  **Leaves** and the leave address.
- **With a control-page PIN:** add a header `X-PIN` with your PIN to both requests.
- **Several phones:** give each its own name; each gets a recap of what *it* missed.

**What you see.** Within a couple of seconds: **WHILE YOU WERE OUT** and up to six frames, newest first - your
teams' results first (the full-time card, with the table move), then big days (the winner in gold) and rivals' bad
news (*RIVAL WATCH · LEI LOST*, in blue). If nothing happened, one *NOTHING MISSED*
frame ([When nothing happened](#set-whileOut-nothingMissed)).

- No recap for a trip shorter than [Only after being out for](#set-whileOut-minAway) (30 minutes); a Wi-Fi drop
  of under 10 minutes is ignored. If a phone only sends "arrive", the recap covers at most the last 12 hours.
- Not while your game is live (the live card is what you want), not at night (the Ember clock or Night), and
  never a result Spoiler mode or Recording mode is hiding: those are counted (*1 HIDDEN*), not shown.
- **Test arrival** in Setup › Phones plays the recap now, as if you'd been out since 08:00.

**The morning after.** When one of your teams wins a big game - a derby, a final, a win that takes them into the
top two or a play-off place, or a win by 20+ (rugby) or 3+ (football) - the board shows it the next morning once
Night is over, and once more at least 90 minutes later, before 11:00: the full-time card, then What it means.
"""),
    ("recording", "Recording mode: \"I'm recording the 3pm\"", """
Recording a game hides its result everywhere on the board until you've watched it - even days later.
On Home, tap **I'm recording this** on your next game (or under **Recording** for another of your teams' games). From then
on the board shows it as ?-?: no score cards, celebrations, goal alerts, full-time report, Coming up
result, Director spots or big-day finale for it, and that competition's table, news and What You Need
card stay away (they could give the result away). When you've watched it, tap **Watched** and everything
comes back.

Unlike Spoiler mode (all your teams, for a few hours) it's one game, for as long as it takes; games are
forgotten 14 days after you marked them. Shortcut: POST `/api/watched` (the oldest recorded game, or add
`?game=` with its id).
"""),
    ("showlevel", "How much of a show: Essential, Recommended or Full", """
Premium adds 41 extras to your teams' games, and they start switched off. One choice sets them all, at the top of
**Setup › Match day and alerts** (and on the page that opens when Premium is installed):

- **Essential**: none of them. The score, the live card, celebrations and the full-time report.
- **Recommended**: 33 of them - the big moments, without filling every minute. It leaves off animated weather, the
  tifo before every game, breaking news, record watch, saved clips, deadline day, station idents and the half-time board.
- **Full show**: all 41.

It saves at once, with **Undo**. Recommended and Full also switch on *Two-legged ties*, *Your score in the corner* and
*F1: lights out*, and Full *The results, typed out*. An update never switches a new extra on: pick your level again to get them. You can still switch any extra
on or off yourself: that's *your own mix*, and it stays as it is until you pick one of the three again. If you'd
already switched some on, nothing changes until you pick.

The switches are in groups, each on its own page: before kick-off, during the game, half time and full time, the
season, your collection, US sports and F1, and timing. **Show me** beside a switch plays that feature on your panel
with made-up teams, and shows the same picture on your phone. **Stop** ends it. It doesn't work while your own team is
playing.

**Play the 60-second tour** shows eight of them on the panel in a minute: it plays once by itself when Premium first
starts, and any time you press it. It never cuts into your live game.
"""),
    ("showcase", "Showcase: a one-minute reel for filming", """
Home › More › **Showcase** plays a one-minute reel of the board's best moments, for a video, a shop window or a
stand: the kick-off countdown, the line-up and the walk-out, a goal and its replay, the fourth official's board, a
late winner, full time and the table, a rugby try and the kicker's tee, an NFL drive and a touchdown, snow on the
clock and the retro looks. It ends with a QR code to the project on GitHub.

Every club, player and competition in it is made up, so the video can go anywhere. **Play once** counts down
3, 2, 1 first, so you can start recording; **Loop** runs it until you tap **Next**. Nothing else goes over it while
it plays (no banners, no retro look), and nothing in it is remembered by the Almanac or the season reel.

The Premium moments open with a gold PREMIUM card and have a gold line along the top while they're up. Without the
Premium pack they're left out, and the reel is about half as long.
"""),
    ("rwc", "Rugby World Cup 2027", """
Australia, 1 October to 13 November 2027: 24 teams in six pools of four; the top two in each pool and the
four best third-placed teams go into a round of 16, then quarter-finals, semi-finals and the final in Sydney.
Most games kick off between about 2am and noon UK time, so the board is built around the morning.

The **Rugby World Cup** board (added next to your Six Nations board by the update; it's an ordinary league
board with `league: rwc`) stays out of the way until 60 days before the start, then:

- **Before:** a countdown with your team's pool, and the draw - all six pools.
- **Each morning (5am to 2pm):** *OVERNIGHT* - every result since 8pm the night before, three to a page,
  your team's first.
- **The pools:** your pool as it stands (live while games are on), the pools with games today, two of the
  others in turn, and the race for the four best third places. In each pool a solid line follows second
  place (through) and a dotted one third (might be). Third places are ranked on points, then points
  difference; ESPN's table doesn't have tries against, so a tie on both is shown in red as level.
- **Your path:** the quarter of the bracket your team would be in if the pools ended now (*AS IT STANDS*).
- **The knockouts:** the bracket a quarter at a time - two round-of-16 matches on the left, the
  quarter-final they make in the middle, who goes through on the right - then the semi-finals and the final.
  Your team's quarter comes first. Until a match is known, its places show where they come from: *A1* (winner
  of Pool A), *C2* (runner-up), *3C/E/F* (a third place).
- **After:** the champions, and the final bracket, for a week.

When the best third places include teams from both Pool E and Pool F, which of them meets which pool winner
comes from World Rugby's table of combinations; until ESPN lists the match those places read *3E/F* rather
than guess. As soon as ESPN lists a knockout match with its teams, the board uses ESPN's.

A game you're recording stays hidden here too (*RECORDED* in the morning recap, no score on the bracket), and
Spoiler mode hides your favourite teams' results. Test card **T9** (Colours page) shows every card with a
made-up tournament. Your team: Setup › Teams.
"""),
    ("cricket", "Cricket and the Ashes", """
Add the board in **Setup › Boards**, *Cricket*, and choose England, your county or both. The live scores are free. These are the
Premium parts.

**Over whatever's on, when they happen:**

- **A wicket:** the stumps flying, a catch at full stretch, or the ball into the pad and the line it was on. Then the finger, who's
  out, and for how many.
- **A fifty or a hundred:** the bat goes up.
- **A four or a six:** your team's, in T20s and the Hundred only.
- **A win:** your country's flag, or your county's colours, over the whole panel.

**In a Test or a county match:**

- **The day, over by over:** a bar for each over, as tall as its runs, in the colour of the side batting. A red dot is a wicket, and the
  gaps are lunch and tea.
- **Lunch, tea and stumps:** the score, who's ahead, and when they're due back in your time.
- **Rain:** the covers go on.
- **The last innings:** the runs one side needs and the wickets the other does.
- **The series** (Tests): how it stands, with a flag for each match won and a dash for a draw.

**Before a Test,** from the day before and each morning until play starts:

- **Last time here:** the last time these two met at the ground, or your side's last Test there against anybody. Eleven grounds have their own
  picture, with something in it that moves: Trent Bridge, Lord's, Edgbaston, Southampton, the Oval, Headingley, Old Trafford, the MCG,
  Mirpur, Sylhet and Cape Town. Anywhere else is an old pavilion with trees.
- **First time here:** when the two sides have never played a Test there. It only says so at newer grounds, where the records are complete.
- **When there's nothing to say about it,** just the ground and its name.
- **150 years of Tests:** a page of its own for the Test at the MCG in March 2027.
- **On the old tin plates:** your side's last four results there.
- **A big innings** somebody's played for your side there, ball by ball. Gold is a six, green a four.
- **A landmark in reach:** a thousand runs, fifty wickets, or the most anybody's ever made. While they're playing, it comes round again
  once it's nearly there.

All of it comes round once an hour, and a page at a time in between. *What happened last time* in the board's settings turns it off. The
men's Tests go back to 2001, so it never says "ever" about a ground. A player's total is only shown when the board knows it hasn't
missed a match: it needs to have been on since about when the update came out, or the tour to have been under way by then.

**The Ashes** (England v Australia) has its own name on the series page, and *ASHES WON* or *ASHES RETAINED* over the flag on the day
it's settled. The women's is played for points over three kinds of match: four for the Test and two for each of the others, and more
than eight wins it. The men's starts at Trent Bridge on 18 June 2027.

- **When there's a gap in the scores.** The board works out the series from ESPN's results. If it can't find one of them, it shows
  which match this is instead of a score that might be wrong.
- **How quick it is** depends on ESPN. The score comes 15 to 40 seconds after the ball, and who's batting, bowling or out up to
  half a minute after that. A wicket waits for the name, so the total never gives it away before the celebration.
- **TV Sync** takes that into account, and only holds cricket back when your TV is further behind.

The past comes from Cricsheet (cricsheet.org), under the Open Data Commons Attribution License.

Test card **T15** (Colours page) shows it all with made-up players, and **T17** the grounds.
"""),
    ("cups", "The Women's World Cup and Euro 2028", """
Follow your country through a tournament. Add a board for it in **Setup › Boards**, and pick your team in
**Setup › Teams** as a football team (England for football is separate from England for rugby). There are three:

- **Women's World Cup** (`wwc`): Brazil, 24 June to 25 July 2027. It comes round from 100 days before.
- **Euro Qualifying** (`euroq`): 26 March to 16 November 2027, from 30 days before.
- **UEFA Euro** (`euro`): Britain and Ireland, 9 June to 9 July 2028, from 100 days before.

Outside those dates each board stays out of the way, so you can add them now.

- **Before it starts:** how long to go, your team's games on a map (the World Cup), and the groups.
- **Each morning (5am to 2pm):** *WHILE YOU SLEPT*, every result since 8pm the night before, your team's first.
- **Your next game:** the town on the map, joined up with the ones you've already played in. With no team picked it's
  today's games instead, one town at a time.
- **The groups:** yours as it stands, live while games are on, then today's, and two others in turn. The green line is
  after the places that go through. When a goal changes the order, the columns cross over. In qualifying the green line is
  after first place and the dotted one after second.
- **The Euros:** four of the six third places go through as well, so there's a table of those, and the dotted line in a group is
  after third.
- **The home nations** (qualifying): where all five stand in their groups, if yours is one of them or you haven't picked one.
- **The knockouts:** everybody left on one screen, in flags. Winners step in and get bigger, beaten teams fade, and your
  team's way through is in yellow. Then the round's games, with the score or the kick-off time.
- **Going through:** *INTO THE LAST 16* over your flag, between boards, once each round. It's only said when nobody can
  catch you, so level on points doesn't count until the group's over.
- **The winners:** their flag over the whole panel at the final whistle, and on the board for a week after.

**IN THE EUROS** comes up when your team can't be caught for first place in its group, or once it's in the draw for the
finals. Going through as one of the best runners-up, or in one of the places kept for the hosts, waits for the draw, because
the scores don't say who has one of those.

The scores, tables and teams are ESPN's as soon as it has them. Until then the World Cup's groups, times and towns come from the
published schedule. A game you're recording and Spoiler mode keep the tables and the bracket back as well as the score.
Test card **T14** (Colours page) shows it all with made-up results. For an ordinary league board instead, put
`tournamentMode: false` on it in `config.yaml`.
"""),
    ("ussports", "US sports: the NFL, the NBA and the NHL", """
Pick an NFL, NBA or NHL team in **Setup › Teams** (the *US sports* group) and it gets the same match day as your
rugby and football clubs: a countdown, the show from two hours before, your game's live card, celebrations, TV Sync,
Spoiler and Recording mode. MLB teams can be picked too; for now they get score cards and the basics.

- **The NFL live card:** the quarter and clock (*Q2 10:08*), the score, a small ball by the team that has it, the
  down and distance with the spot (*2ND & 10 MIN 20*) - in the red zone with a red mark and the spot in red - and
  three dots under each crest for the timeouts left. Between drives, at half time and at the end of a quarter it
  shows the last score instead (*TD LATU Q2 0:44*).
- **The NBA live card:** the quarter and clock and the score; underneath, in turn, a run of 6-0 or more
  (*LAL 10-0 RUN*) and the game's top scorer (*DONCIC 30 PTS*).
- **NFL celebrations:** a touchdown (*TOUCHDOWN!*, then the scorer and the yards), a field goal (the ball through the
  posts), a safety and a two-point try. The extra point is quiet - the score just goes up - and a missed one gets
  *PAT NO GOOD*. A late score that levels it or takes the lead is a big moment.
- **NBA celebrations:** not every basket (your team scores about sixty a game) - a run of 8-0 or more, a
  buzzer-beater (checked against ESPN's play-by-play first, so it can come up to a minute after the basket) and the
  win. A run of 10-0 or more against you gets the sad ball.
- **The NHL live card:** the period and clock (*P2 14:00*, *END P2*, *OT 3:12*, *SHOOTOUT*) and the score. During a
  power play the bottom line counts it down (*PP PIT 1:42*; *5 ON 3*, *4 ON 4*), ended early when the power play
  scores on a minor; otherwise the last goal (*PPG KINDEL P3 16:32*). In a shootout, a dot for each attempt either
  side of *SO*, green for scored, grey for missed. Times are as the TV clock showed them.
- **NHL celebrations:** every goal - the puck into the net and the red goal light, then *GOAL!* (*PP GOAL!* on a
  power play) and the scorer; the sad puck for theirs; the win. A shootout's winning point isn't a goal: the win
  says it. ESPN sometimes takes a goal off for a minute while it's checked and puts it back, so *NO GOAL* waits
  two and a half minutes to be sure. The stats card comes up at each intermission (shots, the power play, faceoffs,
  hits, blocked shots, penalty minutes), and places go by points (*8-11-2 · 6TH PACIFIC*).
- **Before the game:** *KICKOFF IN* / *TIP-OFF IN* / *PUCK DROP IN*, the match card, **RECORDS** (each team's record and division
  place; the NBA's season series too) and, for an NFL ground without a roof, the weather. With Premium,
  [match day](#t-matchday) builds in the same five chapters as football: *TEAM NEWS* is who's out (ESPN has no line-ups
  before a US game), then the last five with their scores, points scored and allowed, star against star, cards for the
  men who lead your team, *GET LOUD*, and in the NFL the run-out.
- **Half time** (Premium): the NFL's scoring plays and every drive of the half on the field (yellow a touchdown, white a
  field goal, red a turnover); the NBA's game flow (your lead above the line, theirs below) and the quarters.
- **At the end** (Premium): how the scores came, your last scoring drive play by play or the NBA's biggest run, the star,
  and the division moving. It waits for ESPN when a tie-break decides a place.
- **After the game:** *FINAL* with the new record and division place (*7-1 · 1ST AFC EAST*), then *What it means*
  with the playoff seed or conference place once a third of the season is played (*NO. 3 SEED · AFC*,
  *9TH IN THE AFC*; *4TH IN THE EAST*, *8TH EAST · PLAY-IN*) and your leaders (*ALLEN 243 YDS 2 TD*,
  *DONCIC 31 PTS 9 AST*), and the half-time and full-time stats card
  (NFL yards, third downs, turnovers and time of possession; NBA shooting, threes, rebounds, assists).
- **Other panel sizes:** on one 64x32 panel the game card shows *Q3 6:11*, the ball in the top corner of the
  side that has it and the down and distance between the team codes (*3RD&4*, red in the red zone). On a 128x64
  panel your game gets the live card with the **line score** underneath: each side's points by quarter, the
  quarter being played in green, overtime in one column.
- **Big days:** the Super Bowl, and any NBA Finals, Stanley Cup Final or World Series game that can win the
  title, get the gold Rail; the champions' finale plays in whichever game it's won - with the premium pack, confetti in the winners' colours (see [the NFL extras](#t-nflextras)). Your
  team's other playoff games get the gold Rail (*PLAYOFFS*, *ELIMINATION GAME*, *GAME 7*). In the NHL playoffs
  overtime is 20 minutes and there's no shootout: the clock reads *OT*, *2OT*, *3OT* and every goal is celebrated.

The celebration tests on the Colours and tests page have NFL, NBA and NHL buttons. ESPN's win probability is left out:
it reads like betting odds. Health › Match recordings › **Record US sports** keeps every live game on your US
boards (their match pages too) until the last final whistle, for testing.
"""),
    ("nflextras", "The NFL extras: the drive tracker, Super Bowl week and the confetti", """
- **The drive tracker.** While your NFL team has the ball, its live card becomes a pitch: the clock and the score
  along the top (yours in yellow), the down and distance and the spot along the bottom (*1ST & 10 · PHI 39*, the
  spot red in the red zone), and in between the field - sidelines, a yard line every five yards, the two rows of
  hash marks, the end zones striped in each team's colours with the goalposts at the back, the ball, the line of
  scrimmage in blue, the line to gain in yellow and your drive so far. Your team always attacks to the right. When
  the other side has the ball, at half time and between quarters you get the usual live card; at a Super Bowl
  without your team the two take turns.
- **Super Bowl week.** From the conference finals until kick-off, your NFL board opens with the Super Bowl: the two
  crests, *SUPER BOWL LXI*, the countdown (*5 DAYS*, *TOMORROW*), the kick-off in your time and the stadium; then
  each team's road there (*WILD CARD · BYE*, *DIVISIONAL · W 24-20 HOU*, *AFC CHAMP · W 27-24 BUF*). On the day the
  big-day card takes over from the countdown.
- **The confetti.** When a final is won - the Super Bowl, a cup or league final, the NBA Finals, the Stanley Cup - confetti in
  the winners' colours falls round the final's name, the winners and *CHAMPIONS*. When the winners are your team,
  your own celebration plays first and ends with the confetti in your colours.
"""),
    ("corner", "Your score in the corner, and the results typed out", """
Two switches under **Setup › Match day and alerts**. Both start off.

**Your score in the corner.** While your team is playing, whatever else is on the panel carries the score and the minute:
the other boards in a break from the game, a board you've held, a message. It doesn't add any boards or change how long
anything stays. To see more of your own boards during a game, see [What the break shows](#set-sportsDefaults-stickyBreak).

- It finds a clear corner, and moves if the board needs it. On a board with no room, the score slides up along the bottom for
  three seconds, then goes away, every 20 seconds.
- When your team scores it flashes, grows into the celebration and shrinks back.
- It isn't on the live card, the match-day show, or the same competition's board, which have the score already.
- It keeps to TV Sync's time. There's nothing in Spoiler mode, or for a game you're recording.

**The results, typed out.** When a football or rugby league's afternoon is over, the scores come up a letter at a time, two
lines each, then all of them on a page. Your team is in yellow, and seven goals or more are spelt out: *7 (SEVEN)*. It plays
once, when three or more games that kicked off between 11:00 and 17:00 have all finished, and your team's league goes first.
"""),
    ("matchextras", "The kicker's tee, tale of the tape, clinched and VAR", """
Four Premium extras for your games, each switched on under **Setup › Match day**:

- **The kicker's tee** (rugby). After a conversion, penalty goal or drop goal in your games, the
  celebration ends on the tee instead of the scorer banner: the ball flies end over end through the
  posts and they light up in the club's colours, then the kicker and their conversions today - a pip a
  conversion, lit when it went over, and 4/5. Penalty goals are counted (2 TODAY). A missed conversion
  shows the ball going wide and the posts red. About five seconds. The other side's kicks show in
  their colours if you have their celebrations on. ESPN doesn't report missed penalties, so they
  aren't counted.
- **Tale of the tape**, in the match-day show before kick-off, in place of the form card: the two crests,
  then the sides face to face - points, scored and conceded a game, tries a game (rugby) or how often
  they win (football) - and the last five. The last five's crests follow **Small crests** under Panel
  look.
- **Clinched and safe**: CHAMPIONS, TOP SPOT CLINCHED, a play-off or European place CLINCHED, SAFE, OUT
  OF THE TITLE RACE, RELEGATED - once the table makes it certain. It's worked out from the most points
  each team can still get, so it's never early (it can be a game later than the experts say). It shows
  at full time the first time it's true, and before the league's table once a day for a week.
- **VAR decisions** (football): VAR DECISION and the decision - GOAL, NO GOAL, PENALTY, NO PENALTY, RED
  CARD, GOAL STANDS - when ESPN's commentary reports it, a minute or two after it's made. ESPN only
  reports decisions that changed something (and goals that stood after a check), so checks that
  changed nothing aren't shown, and there's no live "VAR CHECK" while it happens.
"""),
    ("f1week", "F1: race week and how it was won", """
Add the F1 board in **Setup › Boards** and it follows the season by itself. It always opens with the title page.

**From the Monday of a race week** (Premium)

- **A lap of the circuit** from above, then the whole of it, with the day and the time.
- **Past winners:** the last three to win on this circuit.
- **Where winners started:** the grid place is under each car, and how many have won from there is under that.
- **The one from furthest back,** when somebody's won from sixth or lower.
- **Your driver** there, a bar for each race. Pick one in the board's settings, *F1: your driver*.

It goes by the circuit, not the name of the race: the 2026 Bahrain Grand Prix was run in Malaysia, so it isn't one of Bahrain's.

**From the day before practice:** the session times in your time, a page a day, and the grid once qualifying's over.

**Once the race is in, until the day after:** how it was won, in about 45 seconds.

- **The top eight, lap by lap,** with the winner's line kept bright and the leader's name as the laps go by.
- **Who led,** and for how long.
- **The pass that won it,** when it was on the track. A lead won in the pits doesn't get one.
- **The biggest climb** from the grid, when somebody gained three places or more.
- **The fastest lap,** round the real circuit.

You get all of it the first time round, then once an hour. If you've hidden scores, it waits until they're back. The standings and the
tyres follow it.

- **When it comes.** The board looks for the result two and a half hours after the start, then every hour. The laps arrive over the
  next half hour, a few pages at a time, so the service isn't rushed.
- **Not there?** *F1: weekend card* and *F1: how it was won* both need to be on. If some laps are missing, the board waits rather than
  tell half the race.

The past comes from F1DB (github.com/f1db/f1db, CC BY 4.0), and so do the circuits' outlines, resampled. The race itself: Data provided by
jolpica-f1 API.

Test card **T16** (Colours page) plays it with a made-up race.
"""),
    ("drawdiamond", "The cup draw, the MLB diamond and F1 lights out", """
Two Premium extras and, with F1 lights out, a free one. Each is switched on under **Setup › Match day and alerts**:

- **The cup draw reveal.** When your team's next tie appears in a cup on its countdown board (the FA Cup, the
  Carabao Cup, the Champions Cup...), the panel stages the draw: the pot, a numbered ball that opens on the home
  club's crest, WILL PLAY . . ., the second ball, then the tie with home or away and the date. Against a club on
  your rivals list the second ball rings blue and it says A DERBY. A two-legged tie is one reveal with both dates.
  Afterwards the tie comes round once an hour for 24 hours. It can't play with the TV draw: the board looks at
  your cups every 15 minutes for three weeks after one of your ties (every six hours otherwise) and plays it
  when ESPN adds the fixture, which can be minutes or hours later. It waits for daytime and never interrupts
  your game. The first look only notes what's there, so turning it on doesn't replay old ties, and a whole
  fixture list at once (a league phase, the pools) isn't a draw.
- **The MLB diamond.** Your baseball game's live card: the scorebug in team colours (the side batting lit, with
  the batter's name; the other with the pitcher's), the diamond with the bases lit gold and runners moving round
  them, the inning, the outs as dots, a strike zone with this at-bat's pitches (green a ball, amber a strike,
  blue in play), the count and the last pitch's speed and type (98 MPH, 84 SL). After a hit the batter's line
  says what happened. Your home run is a celebration in a night ballpark (GRAND SLAM and WALK-OFF get their own
  words), and after the game the match-day show has the line score with R H E. The pitches come from the match
  page and never show more than the (TV-synced) count. Without the diamond, runs now say RUN SCORES and a home
  run HOME RUN, not GOAL.
- **F1 lights out.** With the F1 board on, each Grand Prix starts on the panel: FORMATION LAP with the front of
  the grid, the five red lights one a second, a held breath, LIGHTS OUT and the cars away. About two and a half
  minutes later, LAP 1: the top three with the places they gained or lost, and the best start. ESPN doesn't send
  the moment the lights go out, so it's the start time plus *F1: lights out after the start time* (150 s) plus
  your TV Sync delay; if it's early or late against your TV, change that setting.
"""),
    ("runin", "The end of the football season: two legs, the lines and the play-off finals", """
Test card **T11** on the Colours and tests page plays these with made-up clubs.

- **Two-legged ties** (Setup › Match day, off to start with). On a second leg - the Carabao Cup semi-finals,
  Europe's knockouts, the EFL play-offs - your live card's bottom line takes turns with *AGG 3-2* and who's going
  *THROUGH* as it stands, and the competition's board and your match-day show get a card for the tie: the aggregate
  big, then the two legs. At the final whistle going through is celebrated even if you lost on the night, and a win
  that isn't enough isn't. ESPN gives the aggregate on second legs only.
- **Promotion and relegation lines** (Premium, Setup › Match day). Dotted lines on the full football tables: green
  for going up, gold for the play-offs, red for going down, blue for Europe. In the last 12 games, while a round is
  on, each line comes up close: the side just above and just below it, the gap, and their games. On the last day,
  when a goal sends a side over a line, the board says so there and then: *HAR GOING UP*, *IRO PLAY-OFFS*. During your
  own game only your own division's flips cut in. The Championship has six play-off places (3rd to 8th) from
  2026-27.
- **The play-off finals.** The three EFL play-off finals are treated as finals: the gold Rail and the day's card,
  and with the premium pack the confetti finale says *PROMOTED!*
"""),
    ("collection", "Stickers, the scrapbook and your year in sport", """
**Home › Collection** keeps what your season has given you, with a link to [your games](#t-yourgames). Three switches, all under **Setup › Match day** and off to
start with. Test card **T13** plays samples with made-up clubs.

- **The sticker album**: the first time a player scores for your team, *GOT IT!* deals his sticker on to the panel: his
  shirt, number and name. Three in one game makes it shiny. The album has a gap for every player in your team sheets
  who hasn't scored yet. It's filled from what the board has celebrated since 8 November 2026, whether or not the
  switch was on; a goal ruled out takes its sticker back.
- **Share this goal**: each celebration of yours is kept as the panel played it. For 45 minutes **Home** offers *Share
  this goal*; after that it's in the scrapbook. Open one and it's a clip drawn in LED dots with the score underneath:
  on a phone, press and hold it, then choose Share. The board keeps the latest 300. Nothing leaves it until you share
  it. A test celebration is kept too, marked as a test, so you can try it; only the latest one stays.
- **Your year in sport**: on 31 December from 10:00 and on New Year's Day, every two hours: the games and how they went,
  the tries and goals you celebrated, your star, the best win, your busiest month, your hour and a superfan level.
  The day after a club's season reel, the same for its season. The page has a picture to share, and plays either any
  time. It counts results from the Almanac and celebrations from the board's own notes; where those began part-way
  through, the page says *SINCE 8 NOV*.
"""),
    ("matchmoments", "Scorer facts, the table shuffle, the tifo and breaking news", """
Four switches under **Setup › Match day**, off to start with. Test card **T13** plays them all.

- **Scorer facts**: straight after your team's goal or try, one or two lines about the scorer: *HAT-TRICK*, *SCORED IN 3
  GAMES RUNNING*, *HIS 9TH LEAGUE GOAL*. A season total is only said when ESPN keeps one (football's top scorers);
  otherwise it's what this board has celebrated, and says so: *HIS 5TH ON THIS BOARD*.
- **The table shuffle**: in the full-time report, once your result counts: the points tick up and every row slides to its
  new place, following your club. The board needs to have been on when the game kicked off. Football and rugby leagues.
- **The tifo**: at 30, 15 and 5 minutes before a final, a derby, a decider or a knockout tie, a stand full of fans holds up
  cards that spell your message, a Mexican wave goes round, and it turns to your club's stripes. Type your own message,
  or leave it blank for *COME ON* and your team. *The tifo, every game* does it for all of them.
- **Breaking news**: a red *BREAKING* strap when ESPN reports something that has happened at one of your clubs: a manager
  gone, a signing confirmed, a new ground. Nothing about a match, never rumours, never during your live game, never in spoiler mode. It plays
  when it breaks and twice more, an hour apart.
"""),
    ("turning", "The sin bin clock and the turning point", """
Two Premium extras for your games, switched on under **Setup › Match day and alerts**.

**The sin bin clock** (rugby). When either side has a card, the panel holds it up: SIN BIN, ten minutes counting down, his
name and how many are left. The small card on the live card empties as the time goes. Two off at once share a page. When
he's back: the score while he was off, in green if it went your way and red if it didn't. A red card has the clock only
when [Red-card timer](#set-matchDay-redCardTime) is set. If you turn the board on more than three minutes after a card,
its page isn't played.

**The turning point** (football and rugby). One page in the full-time report: the score that put the winners ahead for
good, or the card just before it, with the whole match along the bottom in the leader's colour. It comes from the match
events by fixed rules. There's no page when the game was one-sided, when it was settled in the first ten minutes, or when
ESPN's events don't add up to the result.
"""),
    ("slept", "While you slept", """
A Premium extra: **Setup › Match day and alerts › The season**. For teams who play in the night, like the NFL and the NBA.

In the morning the panel goes from night to sunrise, then shows each of your teams' games that finished between 23:00 and
08:00: the score, and who did it if ESPN says. In the NBA and NHL play-offs the series comes next, with the time of the
next game.

- It plays once, as [Night mode](#t-profiles) ends, or from 07:00 if you don't use it, and never after noon.
- Opening the control page plays it straight away, once: before the board has, or again afterwards.
- A game you're recording says *HIDDEN* until you tap **Watched**. Nothing is shown in Spoiler mode.
- Nothing plays on a morning with no games.
"""),
    ("deadline", "Deadline day", """
A Premium extra for your English football clubs: **Setup › Match day and alerts › The season**.

On the day the transfer window closes, a shutter comes down through the day with the time left beside it, and your club's
deals in and out. It comes round every 20 minutes from 08:00, every 10 in the last five hours and every 5 in the last
one. The last 40 seconds take the panel, unless your team is playing.

**DONE DEAL.** ESPN's news for your clubs is read every ten minutes. When a deal is done, the shirt goes on the hanger, or
comes off it, with his name and the other club. Rumours and talks don't count, and if the headline doesn't name the other
club the page leaves it out. If *Breaking news* is on as well, a deal gets this page and not the strap.

The next one is Monday 1 February 2027, at 23:00. Later windows are added in updates, once the league has set the date.
"""),
    ("yourgames", "Your games: when you watch, and I was there", """
Two switches under **Setup › Match day and alerts › Your collection**, off to start with.

After your game, **Home** asks *How did you see it?*: *I was there*, *Watched it* or *Missed it*. The board guesses when it
has something to go on, and says why: a watch party, a tap on *Just saw it*, a recording you marked as watched, or your
phone being home during the game (that needs [While You Were Out](#t-whileout)). With nothing to go on it asks and
doesn't guess. Change it with one tap. It all stays on your board.

- **When you watch**: your team's record with you on the sofa, then without you, and what the board makes of it. It plays
  once the morning after a game, when there are five of each. Before your next game it says what run you're on, once
  you've watched five. Games you went to count as watched; old games you add don't count here.
- **I was there**: your ticket is stamped and torn, with your number for that team on the stub. A scarf goes up for your
  10th, 25th, 50th, 75th and 100th and then every hundred. Your record at that ground comes next, and the first time you
  go somewhere, the league's grounds with the new one lit. Tap **I'm going** on Home and the ticket is up every two hours
  on the day, until kick-off.

**Home › Collection › Your games** lists every game, with the grounds you've been to. *Add an old game* takes them one at a
time. *Games before this* is a starting number for a ground, such as 212 games since 2009.

Nothing is asked in Spoiler mode, or about a game you're recording until you tap **Watched**.
"""),
    ("seasonchart", "The season chart", """
A Premium extra: **Setup › Match day and alerts › The season**.

Your place after every round, drawn as one line with first at the top. The two sides nearest you in the table are there
too, dimmer and in their own colours, with dotted lines for the top places and the drop. Then whose line is whose, and
the best and worst it's been.

- It plays once, the morning after each of your league games, between 07:00 and noon.
- **Home › Extras › Season chart** plays it any time.
- It needs four rounds, and every result of the season. The first time, the board reads them in the background: a few
  minutes for football, longer for rugby because of the bonus points.
- The NFL, NBA, NHL and MLB have no one table to climb, so theirs is wins above or below level.
- The last point is the real table, with any points taken off. Earlier ones are worked out from the results.
"""),
    ("whatif", "What if?", """
**Home › Extras › What if?** (Premium). Tap who wins and the table moves; *Play it on the board* sends it to the panel,
a round at a time. It's purple with a moving dashed line, because none of it has happened. There's no switch: it only
plays when you send it, and it never changes the real table.

- It starts with your team winning every game. *Clear* empties it, and it remembers your last one.
- It has the next ten rounds. When that reaches the last day it says how it ends: *CHAMPIONS*, *PLAY-OFFS*, or how far
  short you are. Before that it says where you'd be after that round.
- A game you haven't tapped gives nobody a point. If that leaves it open, the board says what it takes instead: *WIN ALL
  4*, *IRO DROP 5 POINTS*.
- In the table, sides level on points are split by today's goal difference, or wins first in rugby. How it ends isn't: a win
  can be 1-0 or 6-0, so it says *LEVEL AT THE TOP* and *GOAL DIFFERENCE DECIDES IT* until nothing can change it.
- It's hidden while you're recording a game in that league.
- In rugby each side can have a bonus point, and the Premiership's top four go on to the semi-finals.
- It works for football and rugby leagues where everyone plays the same number of games.
"""),
    ("mascot", "The board's mascot", """
**Setup › Look › The board's mascot**: a fox, an owl, a dog or a robot, in your first club's colours. It lives on the
clock, the weather and Coming up, and only where there's room, so it never covers anything; the clock moves its second
line over to give it a corner.

Its mood is your team's: arms up and backflips for six hours after a win; under its own rain cloud after a defeat, until
nine the next morning; a scarf on match day; asleep at night. The rest of the time it goes by your last five results. In
spoiler mode, or with a recorded game still to watch, it gives nothing away. After your goals it does a backflip twice
the size.
"""),
    ("premfinal", "The Prem final, extra time and the champions' reel", """
Test card **T12** on the Colours and tests page plays all of this with made-up clubs. Two switches, both under
**Setup › Match day** and off to start with.

*The Prem final: the road, extra time and the kicks*:

- **The last four rounds**: the Prem's board opens with the semi-finals as they stand - first against fourth, second
  against third - and who's fifth and how far off. While a round is on it moves with the live table.
- **Semi-finals and final week**: the two semi-finals with their scores and the finalists as they come through. Then
  the countdown to the final, and each finalist's team bus down the road to Twickenham, past its season's signs: the
  league, the semi-final, and *THE HOLDERS · BACK-TO-BACK?* for the champions. On the day both buses are in the
  match-day show. The board knows Saints won in June 2026 and remembers each final it sees after that.
- **Extra time**: a level semi-final or final plays ten minutes each way, then the side with more tries goes through,
  then a kicking competition. The board shows *WHAT SETTLES IT* with the try count, and your live card takes turns
  with *TRIES 4-3* and who'd win on them.
- **The kicks**: three kickers and six kicks a side, then sudden death. ESPN isn't known to send them, so once the
  game's level in extra time, your game on the **Home** page gets **Good** and **Missed** buttons for each side. Tap
  each kick as you see it: the panel plays it, then shows both sides' kicks and whose is next. **Undo the last kick**
  takes a slip back.

*The champions' reel*: when your team wins a final or a title, the celebration runs straight into about a minute of
the season: the cup in your colours, the wins at pace with their biggest moments, the road to the trophy, and the
confetti. It needs the Almanac, which has the results.

Finals are called what they are: *PREM FINAL*, *GRAND FINAL*, *EUROPEAN FINAL*, and league winners are *CHAMPIONS*,
not cup winners.
"""),
    ("playoffs", "The NBA and NHL playoffs", """
One Premium switch, *The NBA and NHL playoffs* under **Setup › Match day and alerts**. It works from 14 April to
1 July; until then, test card **T10** on the Colours and tests page plays every card with made-up teams.

- **The series**, on the NBA and NHL boards and in your match-day show: the two crests, each side's wins and a
  pip a game in the winner's colour, lighting one by one, with the next game in your time along the top. Under it,
  what that game can do: *MIA CAN CLINCH*, *MIA MUST WIN* in red, *WINNER TAKES ALL*. A 4-0 brings out the broom.
  The boards show your team's series, then the conference finals and the final whoever's in them.
- **The bracket**: two series, the one they feed, and who came through; your team's page first, then one of the
  others each time round. On a 128x64 panel a whole conference is on one page. ESPN doesn't say which series meet,
  so the board works it out from who's at home in Game 1; if it can't, the page has no joining lines until the
  next round starts.
- **Win or go home**: on the day of a game that can end your team's series (or anyone's Finals), the day's card
  says so - *MIA CAN WIN IT* - and the Director gives the game more time.
- **Sudden death** (NHL): as each overtime starts in your game, *SUDDEN DEATH · NEXT GOAL WINS* takes over for a
  few seconds; the live card's bottom line says it in red until the goal. Your winner gets *OT WINNER!*, or
  *SERIES WINNER!*.
- **The handshake line** (NHL): when a series ends, the two sides file past each other shaking hands. After your
  own game it's in the match-day show; the NHL board shows it for any series for the rest of the day.

The live card's bottom line takes turns with the series (*GAME 6 · MIA 3-2*); a power play's clock is never
covered. Recorded games and spoiler mode keep a series hidden until you've watched.
"""),
    ("seasonstory", "The story of the season", """
Four Premium extras about the season as a whole, each switched on under **Setup › Match day**:

- **The title race**, in the run-in (12 games or fewer left) while two or more sides can still finish top: on
  the league boards (at most every half hour) and in the match-day show. Each contender's points as a bar, with
  a dotted line on to the most it can still reach; THE RUN-IN, each side's games left, away games in red and
  home games in grey; WHAT IT TAKES, the leader's wins that settle it whatever the others do (plain maths, no
  odds); and THE SURVIVAL RACE at the bottom with the safety line, where the league has relegation. The
  fixtures come from ESPN in the background; until they're in, the run-in page is left out.
- **The final day pressure room**: on a league's last day, while its games are on, the league board leads with
  IF IT STAYS LIKE THIS - the sides in the race, their live points and their own game's score. When a goal
  changes the order the rows slide into place, then who's champion (or staying up) as it stands.
- **Record watch**, in the match-day show: RECORD WATCH when one of your club's records is within two, and
  HISTORY MADE the first time the board sees it broken, with the old record crossed out. A few records are built
  in (Manchester United's 32 league goals in a season and 14 league clean sheets in a row, checked December
  2026). Add your own in `data/records.csv` (in the board's folder, usually `~/pi-scoreboard/data/`), one a
  line: `team,kind,value,holder,when`. The team is its name as ESPN gives it (as in Setup › Teams). A line for a
  team and kind that's built in replaces the built-in one. The kinds:
  - `league_goals_season` - a player's league goals in a season (football; he must be in the league's top six
    scorers);
  - `league_touchdowns_season` - a player's touchdowns in a season (NFL), and `league_tries_season` - a
    player's league tries in a season (rugby): the board counts them from each of your games' match pages, in
    the background (one page a game, the first time);
  - `league_wins_row` and `league_clean_sheets_row` - runs, counted from the games the Almanac has.
- **The rivalry index**, in the match-day show before a game against a club on your rivals list: a score out of
  100 - how even the record is, how close the last six were and how near you are in the table - and why; the
  head-to-head in league games since ESPN's records begin (2004 at the earliest) with the biggest win each way;
  and the last six meetings. The first time, the past seasons take a minute or so to come in, a request every
  two seconds; after that they're kept.
"""),
    ("theatre", "Match-day theatre", """
Five Premium extras that tell your games in pictures, each switched on under **Setup › Match day**. Everything
is drawn by the board: no real grounds, logos drawn by hand, mascots or players' faces.

- **The pixel stadium** opens each chapter of [match day](#t-matchday), in the home club's colours: seats, roof, big
  screen and the boards round the pitch. Empty, the seats spell the club's name; people sit on it as the ground fills.
  About two hours out the groundsman mows the stripes, an hour out the sprinklers are on, then the mascot waddles past and
  the banner counts down: *14 MINS*. In the last five minutes the clock ticks on the big screen. Away from home the ground is
  theirs, and the banner and the away end are yours. The NFL plays in a bowl, the NBA in an arena, the NHL on the ice
  and MLB in a ballpark. Day, dusk or night is worked out from the kick-off time and the sunset at the ground.
- **Head-to-head duel** (football), before kick-off only: the board picks it - your scorer (from the league's
  top scorers) against the keeper he faces (from the team sheet), or theirs against yours. They square up, VS,
  then their numbers: goals and his rank among the scorers, against what his side has let in this
  season. No duel when the board hasn't the scorer, the team sheet or the table.
- **Player cards**: in the last 20 minutes, once the team sheet is out, STARTING XI, then a trading card
  for every starter with their shirt (keeper to forwards; 1 to 15 in rugby), then the team. The captain has a C,
  and any of the league's top six scorers shows their goals. US sports: cards for the men who lead your team this season,
  in that sport's own jersey (the NBA's come out to a spotlight).
- **Animated weather**: the weather card shows your club's flag blowing (harder in a wind) and
  the rain or snow falling; during your game, rain, snow or fog falls behind the score on your live card. Only
  empty dots are used, so nothing is covered.
- **Big moment gallery** (football), in your live game: after a goal's replay, the camera zooms to the
  scorer's shirt, then the scorer and the shots so far. A penalty plays in three beats - taker v keeper, the
  kick from behind the taker, then SCORED, SAVED or MISSED and which side (ESPN gives the side of the goal, not
  the height). A red card turns over, then the team's shape loses a player: 10 MEN.

VAR decisions (under [match-day extras](#t-matchextras)) now play as the VAR room: the review, the referee's
signal, then the decision with CONFIRMED stamped on.
"""),
    ("replays", "Goal replays, shot maps and shirts", """
Three Premium extras for your games, each switched on under **Setup › Match day**:

- **Goal replay** (football). Each goal is drawn on the attacking end of a mini pitch: the ball flies from where
  it was struck into the net, which bulges, and the path stays dotted. Then the scorer, the distance (in yellow
  from 25 yards out) and the foot, or PENALTY. It shows in your live game once ESPN's commentary has the shot,
  usually a minute or two after the goal, and never before your TV has shown it with TV Sync on. Goals against
  are replayed too, in the other side's colours; own goals aren't.
- **Shot map** (football), at half time in your live game and at full time in Coming up's report: each team's
  end side by side, a white plus for a goal, a square for a shot on target, a dot for one off target or blocked,
  with the number of shots.
- **Shirts on the scorer banners** (football and rugby): the scorer's shirt from the back, with the number from
  the line-up and the name across the shoulders when it fits, in the kit worn that day. On stripes, hoops and
  halves the number is white with a black outline. Under **Setup › Colours and tests** you can set a club's
  shirt to stripes, hoops or halves; the long-standing striped and hooped shirts are set already, and some
  clubs (Saints' black with green and gold hoops) have their full kit built in. No number in the line-up, no shirt: the banner keeps the crest.

The shot positions come from ESPN's commentary, which has them for the Premier League and the other big
leagues. Where it hasn't, there's no replay or map. There's no xG: the replay shows the distance instead.
"""),
    ("retro", "The retro looks and the half-time board", """
Choose a look under **Setup › Panel look › Retro look**. It's for the whole board, drawn on the Floodlight layouts;
**Off** gives you Floodlight or Classic as before.

- **Teletext.** Every board has its own page and a header in Teletext's blue: *P302* football, *P330* rugby,
  *P324* tables, *P401* weather, *P101* messages, and the clock as the index page *P100*. A board starts with the
  page search (the number counting up to it), pages with more than one screen count *1/4, 2/4...*, and only
  Teletext's eight colours are used. The clock has double-height time and the four coloured links; a football or
  rugby board is results pages, three games a page (live scores in green, yours in yellow), then its table; the
  weather is the map with Scotland, the North and the South (in the UK; elsewhere your own place), then your
  forecast.
- **Amber dot-matrix.** Every board in amber. The clock, your live score (with the minute taking its turn), the
  countdown and short messages are in big dots, one lit LED in every other; longer messages scroll.
- **Split-flap.** The clock, your live score, *Coming up* and the tables are on flap tiles that flip over when a
  character changes - the minute on the clock, a goal. The other boards keep their own colours.

In every look celebrations, your GIFs and Spotify stay in full colour, and crests become blocks in club colours.
US sports keep their own live cards (and the NFL drive tracker) in the look's colours.

**The half-time board** (switch it on with **Half-time and full-time boards**, also under Panel look) is the old
ground's scoreboard in green paint: first which letter is which match, then the scores slotted in one game at a
time, as by hand. It shows between boards when two or more other games in your football and rugby leagues are at
half time, and after your own half-time card as a round-up of the others - once each half-time. When a round of
games that kicked off together has finished, the full-time board shows once. Your own games are never on it, and
it's never shown in Spoiler mode. It looks the same in every look.
"""),
    ("panel", "Your panel: sizes, wiring and the panel test", """
The board is designed on two 64x32 panels side by side (128x32), and it runs on other layouts too. Set yours
under **Setup › Run setup again**, step 1 *Your panel*: pick the layout (each box is one panel, as you look at the
front), what the panel plugs into, the Pi and the LED pitch, and tick *upside down* if the picture comes out the
wrong way up. Save, and the board restarts.

| Layout | Picture | How it's wired |
|---|---|---|
| One 64x32 | 64x32 | one panel |
| Two side by side | 128x32 | a chain of 2 |
| Three or four side by side | 192x32, 256x32 | a chain of 3 or 4 |
| One 64x64 | 64x64 | one panel (needs the E line) |
| Two 64x32 stacked | 64x64 | a chain of 2, U-mapper |
| Four 64x32 in a square | 128x64 | a chain of 4, U-mapper |
| Two 64x64 side by side | 128x64 | a chain of 2 (needs the E line) |

**The panel test** (on the Setup step, and *P* on Setup › Colours and tests) outlines each panel in its own
colour, numbers them left to right and top to bottom, and puts an arrow pointing up in each, with the size in the
bottom corner. If the numbers are out of order, swap the ribbon cables or pick the other stacked layout; if the
arrows point down, tick *upside down*. For a 2x2 square (or two stacked) the chain runs in a U shape, so one row
of panels is mounted the other way up - the LED library's notes on the U-mapper show the cable route, and the
panel test shows straight away whether it's right.

**64x64 panels** use five address lines (A-E). On the Adafruit HAT or Bonnet, solder the E jumper to pin 8 or 16
to match the panel (see Adafruit's guide). The **Raspberry Pi 5** isn't supported by the LED library yet; a Pi 4,
Pi 3 or Pi Zero 2 W works (the Pi setting picks the timing).

**Pitch** is the distance between LEDs: measure one 64x32 panel's width - 128 mm is P2, 160 mm P2.5, 192 mm P3,
256 mm P4, 320 mm P5. The board uses it to judge what's readable from the sofa.

**Bigger panels.** The boards are designed for 128x32 and keep a 128x32 area; the rest of a bigger panel
shows companions (Setup › Advanced, *Bigger panels: the extra space*):

| Panel | The boards | The extra space |
|---|---|---|
| 128x32, 160x32 | the whole panel | - |
| 192x32 (three wide) | the left 128 | a compact 64x32 area on the right |
| 256x32 (four wide) | the left 128 | a 128x32 area on the right |
| 128x64 (2x2, or two 64x64) | the top half | a 128x32 strip below |
| 64x64 | the top 64x32 | a compact 64x32 strip below |
| 256x64 | top left | three 128x32 areas |

With *full-height designs* on (the default), a 128x64 panel also gives the table, each match, your live game,
the half-time Pulse, the clock and the countdown the whole panel.

The companions are **live scores** (two games side by side; your own game is left out while it's on the main
board, and so are your teams in spoiler mode and games you're recording), **the clock** (with the weather and
your next game) and **your next games**. They use what the board already fetches, so they add nothing to the
data calls. When your team scores, the celebration fills the whole panel. The panel test uses the whole panel
too, and the live view on Home shows all of it.

**One 64x32 panel** (or the boards' 64x32 area on a 64x64) gets the **compact** Floodlight designs: one game a
frame (14px crests, the score big, the minute in green with match time on the Rail), the table four rows a
frame (your team's rows first), your countdown with the days to go big, a clock with your next game, Coming
up one game at a time, the full-time card and *What it means*, the match-day card and form, golf and racing
leaderboards and FPL mini-leagues four rows a frame, Six Nations, banners and celebrations. Weather, stocks,
messages, Spotify, the news and the line-ups scroll as before. Left out at this size: the match stats card,
the Pulse, As It Stands, What You Need, the split screen, the head-to-head card and the weather at the ground.
"""),
    ("almanac", "The Almanac: a board with a memory", """
Every final result the board sees is kept - from the league boards, the live events and a slow catch-up of
the last few months in your teams' competitions (Setup › Boards and rotation, *The Almanac*). It gets more interesting the longer
the board runs. From what it remembers it picks out moments, each on its own card with a gold Rail:

- **100TH GAME** (10th, 25th, 50th, 100th...) for one of your teams *on this board*, on match day.
- **5 WINS IN A ROW**, **UNBEATEN IN 7**, **3 DEFEATS IN A ROW**, **4 WITHOUT A WIN** going into a game.
- **LAST MEETING**: *WON 31-24 · V BATH · MAR 2026*, only when the board knows nothing has happened since.
- Your record against today's opponent *on this board*, once you've met them three times.
- **ON THIS DAY · 2014**: your own memories, and wins the board logged in earlier years.
- **THIS BOARD 1 YEAR OLD**, with how many results it remembers.
- At full time, the *What it means* card can say *100TH GAME ON THIS BOARD* or *BIGGEST WIN ON THIS BOARD*.

Match-day moments join the match-day show before kick-off; the others appear between boards from 08:30 to
23:00, each at most every two hours (Setup › Boards and rotation). Spoiler mode keeps back the ones that would give a recent
result away, and a game you're recording isn't remembered until you've watched it.

**Season reels.** The morning after each of your teams' last game of the season (England's after each tournament;
the Heat's after the last playoff game), the board plays the season back: a title, then one beat a game - the date and
competition, the result in your colour for a win, and the game's biggest moment (*TRY HENDY 79'*; *AT HOME* / *AWAY* for
games before the board began noting celebrations on 8 Nov 2026) - and the final record and place, about a minute in
all. A season longer than 36 games keeps the wins and the games with a moment. It plays by itself once; on the
Almanac page, *Season reels* has **Play on the panel** and **Download GIF** (the panel's dots enlarged, to send on) for
every season the Almanac has.

**Your memories.** On the **Almanac** page (under Home), *Add a memory* takes a date, a team and what
happened (*PREMIERSHIP FINAL*, optionally the score) - it comes up as *ON THIS DAY* every year. The page lists
today's moments, then your latest five memories (**Show all** for the rest), then the season reels; *Add a memory*
and *Import and backup* are folded at the bottom. To add a lot at once, import a CSV (a spreadsheet saved as CSV;
*Download an example file* gives one to copy) with this first line:

```
date,team,opponent,for,against,competition,note,kind
2014-05-31,Northampton Saints,Saracens,24,20,Premiership,PREMIERSHIP FINAL,memory
2025-09-27,Northampton Saints,Bath Rugby,31,24,Premiership,,result
```

`date` (YYYY-MM-DD) and `team` are needed; the rest are optional. Rows are **memories** (On this day) unless
`kind` is `result`: results also count towards streaks, so import whole seasons that way rather than just
the famous games (a streak never runs across a gap of more than 150 days, in case). The last meeting and
the head-to-head only ever use what the board saw itself. Importing the same file twice doesn't double
anything up. **Download everything as a CSV** gives a backup (memories, imports and the board's own
results for your teams) that imports straight back - worth keeping a copy, since it all lives on the SD card.
"""),
    ("events", "Live events: how the board keeps up", """
One background poller looks after every competition the board cares about - league boards with your teams,
the alert leagues, and your countdown teams' competitions - at a pace that follows what's on: every 10
seconds while one of your teams is playing (or about to kick off), every 30 seconds while other games are
live, every minute when something kicks off soon, and every 10 minutes when nothing's on.

Each change becomes one event - kick-off, score, card, half time, full time - that the celebrations, goal and
try alerts and the Pulse all react to, so they never disagree or fire twice. If ESPN briefly drops a score
and puts it back, nothing fires again. With TV Sync on, the events follow your TV.

The **Health** page shows each competition's pace, when ESPN last answered with its scores, and the most
recent events under *Live events*. A competition with no answer for a minute longer than its pace is shown in
red ("no answer for 4m"); the time is ESPN's last real answer, not the board's last try.

If ESPN stops answering in the middle of your game, the board keeps showing the last score it had, and after
a minute your live card shows how old it is in small grey letters top right (*3M*) with a grey line along the
bottom, and the match minute stops where ESPN last left it (it carries on again with ESPN's next answer). The same goes for the live round and the Director's extra showings. The line at the very top of the
Health page says what's wrong right now, e.g. *ESPN: no answer for 3 min*, or *All good*.

**If ESPN says "too many requests".** ESPN's data isn't an official service and publishes no limit, but if it ever
answers with "too many requests" (HTTP 429) the board eases off by itself. It stops asking for a minute (longer if ESPN
says how long), then 2, 4, 8 and at most 10 minutes if it keeps refusing. While it is easing off, your live game's
competition is still asked for, just a little less often; everything else (other leagues, tables, fixtures, the
Almanac's backfill and the table checks) waits. After a few good answers it comes back one step at a time,
which takes about two minutes a step. You'll see it on the Health page: the headline says *ESPN: asked us to slow down -
easing off until 21:40*, the ESPN source shows how many times that happened in the last 24 hours, and your live card
shows the age of its score as it does in any ESPN stall. It is remembered if the board restarts.

A site the board doesn't keep asking - one you gave a picture address for on the Crests page, say - can't answer well
again to clear that, so an hour after the board last asked it anything it stops easing off, and Health shows it grey:
*Last asked 3h ago, no answer · not needed since*. Some sites, Wikimedia among them, turn programs like the board
away; save the picture and upload it on the Crests page instead.
"""),
    ("results", "Results and tables you can trust", """
ESPN's data isn't always right. In October 2026 its Top 14 table was still the 2022-23 season, and some of its
answers came back as an old copy: every Premiership team on 0 games, played games still "Scheduled 0-0". So the
board checks before it shows anything:

- **A game still "scheduled" after kick-off** (or "in progress" hours after it) is read from its match page
  instead, which has the real minute, score and scorers. Your live game, TV Sync, celebrations and alerts work
  even when the fixture list is stuck. A final is read once and kept.
- **Every table is checked against the results** the board has seen: a table from another season, every team on
  0 games after the season has started, or a team with fewer games than the board saw it finish (12 hours after
  the game, so ESPN has time to update) means the table can't be trusted.
- **Then the board works the table out itself** from the season's results, with the same maths as As It Stands
  (bonus points from the tries on each match page, each competition's tie-breakers). It reads the season in the
  background, a little at a time; until every result is in, the table isn't shown at all - no table is better
  than a wrong one. When ESPN's own table agrees with the results again, it's used again (it knows about points
  deductions, which the board can't).

The **Health** page card *Results and tables* says which table each competition is using and why, and lists the
games read from match pages. Results are kept in `data/results.json`.
"""),
    ("asitstands", "As It Stands: live tables", """
While games are on, the league tables (Floodlight style) work themselves out live from the scores:

- **Football:** 3 points a win, 1 a draw; sorted by points, goal difference, goals scored. Serie A and La
  Liga separate teams level on points by their head-to-head results, so there teams level on points stay in
  ESPN's order.
- **Rugby:** 4 a win, 2 a draw, plus bonus points counted as the tries go in - a try bonus for 4 tries
  (Top 14: a win by 3 tries more) and a losing bonus within 7 (Top 14: 5). Sorted by points, then wins,
  points difference and points scored (Six Nations: points difference, then tries; a Grand Slam adds 3).

The Six Nations Ladder slides its columns when the order changes, and a gold pip drops in when a team earns
its try bonus; each team in a game shows its live score (or the margin, when the column's narrow). Bigger
tables show green ▲ / red ▼ for places gained or lost since kick-off and *AS IT STANDS* in the label.
Then a **What You Need** card for your team: *SAINTS 2ND*, *1 PT OFF TOP*, *WIN = 1ST*.

It starts when two or more games in a league are on, or one of your teams', and shows every time round
(and in the break from your team's live game) until ESPN's table includes the results - so a finished game
is never dropped or counted twice. With TV Sync on, the table waits for your TV too. Spoiler mode hides it.

**Checking it's right:** after each round the board compares its live table with ESPN's once ESPN updates,
and lists the result on the **Health** page under *Live tables*: points and bonus points team by team,
and the order. When they differ, *Which teams* shows each team's place and points on both. Switch it off
per league in Setup › Boards and rotation (open the league's board, *As It Stands*).
"""),
    ("buttons", "Next board, Show now, Hold and Spoiler mode", """
On Home (and from Search):

- **Next board** skips to the next board (it also releases a hold).
- **Show now**: tap a board on the rail under the panel, a row in *Coming up on the panel*, one under *All boards*, or search for it. It shows straight away, all of it (a league board includes its table and news, which otherwise take turns in the rotation); the rotation carries on after it.
- **Hold this board** keeps what's on: a board, your team's live game (no breaks), or the match-day show.
  Choose how long, or *until I release it*. A banner shows what's held, with **Release**.
- **Spoiler mode** hides your teams' scores, celebrations and match-day show while you watch a recording.
  It switches itself off after [Spoilers lasts](#set-spoilerTime).
- **Messages** show your text on the panel straight away (`|` starts the second line).
- **Screen** turns the panel off and on; the slider beside it sets the brightness.
- The celebration tests (each celebration for one of your teams, and the alert banner) are on **Setup › Colours
  and tests**, so you can see them without a live game.
"""),
    ("sixnations", "Six Nations", """
The Six Nations board only appears around the tournament (usually late January to mid March):

- **Before:** from two weeks before, a countdown card: days to go, the holders and the opening match.
- **During:** the games, a **title race** card (Grand Slam: teams still unbeaten; Triple Crown: home nations
  still in it, e.g. *SCO 2/3*; leaders) and the **bonus-point table** with [your nation](#set-sixNationsTeam)
  picked out.
- **After:** a week of the final table and champions.
- **Rest of the year:** skipped.

The same before/after window works on any league board with [Only around the tournament](#board-league-seasonOnly).
"""),
    ("logos", "Logos and crests", """
Logos download from ESPN automatically. The **Crests** page (under Setup) has one line per club: the crest
the panel uses, its competition and **Change**. Find a club by name, or pick a competition from the menu
beside the search.

- **Smooth / Sharp / Pixel art:** tap a club to see its versions, then tap the one you like. Clubs you haven't
  picked use the menu at the top ([Club crests](#set-crestStyle)).
- **Touch up:** fix a crest dot by dot (paint, fill, pick colour, undo), see it on the panel, then **Save**.
- **Replace:** use your own picture for a club crest or competition logo, from your phone or a web address.
  PNG or JPG; plain white or black backgrounds are cleared.
- **Back to automatic / Back to ESPN's** undoes either.
- **Competition logos** are folded at the bottom, each with its own **Replace**.

Your touch-ups and pictures are kept through updates. Club crests belong to their clubs: fine for your own
display, but don't pass the pictures on.
"""),
    ("colours", "Colours", """
On the **Colours** page:

1. Tap **Show test card on the panel**.
2. Move **Gamma** until the grey steps look evenly spaced, the darkest just visible.
3. Lower **Red**, **Green** or **Blue** until the white bars look white.

Below that, every club seen in a league table is listed with its colour bar. Tap a colour to change it,
**+** / **−** for stripes, **Show** to see it on the panel, **Save** to keep it, **Automatic** to undo.
"""),
    ("flicker", "Flicker and smooth scrolling", """
The **Health** page's *Smooth & flicker-free* card shows whether scrolling keeps up, the
[Panel refresh](#set-display-panelMode) mode, and two Pi fixes (a CPU core reserved for the panel, and the
Pi's sound turned off) with the commands to run if either is missing. **Show smoothness test** puts a test
pattern on the panel for 30 seconds. If your phone camera shows rolling bands, choose *Phone photos*.

The card also times the **transitions between boards** (the sweep of light): every frame of every sweep since
the board started, and the last **Transition test**, which runs 20 sweeps in a row (about 20 seconds). 97% of
frames on time or better is smooth; the slowest frame is shown too.

Test card **N** (Night pairs, on the Colours page) checks the colours that sit side by side on real boards in a
dark room: 30 seconds at your night brightness, then 30 at the Ember clock's.
"""),
    ("phone", "Phone app, Siri Shortcuts and Home Assistant", """
Each of these is a **POST** request to `http://<pi address>`. In Shortcuts use *Get Contents of URL*,
Method **POST**. They only work on your home Wi-Fi (or over Tailscale). If you've set a
[Control page PIN](#t-pin), add a header `X-PIN` with it.

| Action | Address |
|---|---|
| Message | `/api/message` with JSON body `{"text": "Dinner's ready", "seconds": 20}` |
| Next board | `/api/next` |
| Show a board | `/api/show?name=weather` (any part of a board's name) |
| Hold / release | `/api/hold`, `/api/hold?minutes=30`, `/api/hold?off=1` |
| Spoiler mode | `/api/spoiler`, `/api/spoiler?hours=6`, `/api/spoiler?off=1` |
| Screen off / on | `/api/screen?on=0`, `/api/screen?on=1` |
| On a call | `/api/oncall?minutes=30`, `/api/oncall?until=11:30`, `/api/oncall`, `/api/oncall?off=1` |
| A scene | `/api/scenes?scene=fire` (or `ground`, `window`, `aquarium`, `aurora`), `/api/scenes?off=1` |
| Brightness | `/api/brightness?value=40` |

The Health page lists the exact addresses for your Pi, plus a Home Assistant example.
"""),
    ("updates", "Updating", """
Under **Health › Updates**, tap **Check for updates** and then **Install**. Or choose a `pi-scoreboard.zip` file there; on
a phone the board doesn't know yet, that asks for [the code on the board](#t-pin). Each step shows as it
happens: it checks the file, backs up the current version, installs, adds any new settings to `config.yaml`,
checks your settings still load, and restarts (about 20 seconds). If anything fails it puts the old version back
by itself. **Go back to** (the previous version) goes back one version, after a confirm. **What's new** is
under Updates too. Your settings, GIFs, logos and Spotify login are never touched.

A new version is also watched for its first minute and a half. If it falls over or freezes three times in a
row, the board puts the previous version and your settings back by itself and starts that instead, so the
control page comes back without anyone needing a keyboard or SSH. A frozen version takes longest: about
20 minutes, because the board waits five each time to be sure. A Premium update is watched the same way.
The Health page then says which version was undone.

**Only ours.** Each release is signed, and the board refuses a zip without our signature or one that's been changed since,
whether it comes from GitHub, the Premium server or your phone.

**Your own version.** If you've changed the code, copy your zip to the Pi and run `sudo scoreboard install my.zip`. It
asks before installing one that isn't signed by us.

**Premium updates.** A board linked to a Patreon membership (Health › Premium) gets new versions of the premium
pack while the membership is active. It asks the licence server once a day by itself, and whenever you press
Check for updates. If the membership ends (after a week's grace for a failed payment), **the pack keeps working**:
only new versions stop. Health › Premium then says *Premium updates paused*, and the board shows a short reminder
between boards - *PREMIUM UPDATES PAUSED · RENEW ON PATREON*, with a QR code for the Patreon page - for five seconds
at most once an hour, from 8am to 10pm, never during your live game, a celebration, spoiler mode or with the screen
off. Tick **Remind me less** there for once a day. Renewing stops it at the next check; unlinking the board stops
it too.
"""),
]

ADVANCED = """
These are set by editing `config.yaml` on the Pi (e.g. `nano ~/pi-scoreboard/config.yaml`), then they're picked up
after the current board. Indentation matters: two spaces per level.

| Setting | What it does |
|---|---|
| `timezone` | e.g. `Europe/London`. Kick-off times and the clock use it. It also picks ESPN's edition (below). |
| `espnRegion` | Which ESPN edition the board asks for: `gb`, `us`, `au`, or `off` for ESPN's default. Left out, it follows `timezone` (UK zones `gb`, US zones `us`, Australian zones `au`, anywhere else ESPN's default). The edition can change TV channels and news; scores and tables are the same. Asking for one also avoids old copies ESPN sometimes serves for its plain addresses. Takes effect after a restart. Health shows it under *The Pi*. |
| `display: rows / cols / chainLength` | Panel size. Two 64x32 side by side: `rows: 32`, `cols: 128`, `chainLength: 1`. If the halves are swapped, try `cols: 64`, `chainLength: 2`. |
| `display: hardwareMapping` | `adafruit-hat` for the Adafruit HAT or Bonnet. |
| `screenOnTimes` / `screenOffTimes` | Switch the whole panel on and off on a schedule, cron style (`minute hour day month weekday`), e.g. `["0 19 * * *"]` on at 19:00, `["0 0 * * *"]` off at midnight. None = always on. |
| `webUI: port` | The control page's port, 80 by default. Use 8080 if 80 is taken (then add `:8080` to the address). |
| `webUI: allowOrigins` | Only needed if you reach the control page by a web address of your own (through a proxy, or your own domain name) and it says the board only answers to its own address, or buttons stop working: a list of the addresses you use, e.g. `[scoreboard.example.com]`. The board answers to its IP address, raspberrypi.local and other home-network names, and Tailscale names without this. It ignores changes sent from any other website. |
| `liveEvery` | With Smart rotation, a pass over live scores after this many boards (default 4). |
| `teamColours` | Club colours in tables, set for you by the Colours page, e.g. `Saracens: ["#e8202e"]`. |
| `preferDarkLogos` | Use ESPN's dark-background logos where they exist (better on LEDs). |
| `watchdog` | `false` turns off the automatic restart if the board ever freezes for 5 minutes. |
| `celebrations: themes` | Branded animations for some clubs, e.g. `Northampton Saints: saints`, `Manchester United: united`. Other teams use their own colours. |
| `matchDetail: teams` | The teams that get the match ticker. |
| `party: address` | The address in the watch-party predictor's QR code, if the Pi's own isn't right, e.g. `192.168.1.20` or `scoreboard.local`. |
| `flight: enabled / keepDays` | The flight recorder: what the panel showed and why (Health, *What the board showed*). On by default, 30 days. |
| `recorder: enabled / keepDays / maxMB` | Match recordings of ESPN's live data during your games (Health, *Match recordings*). On by default, 30 days, 500 MB. |
| `alerts`, `matchDay`, `sportsDefaults`, ... | Everything in Setup lives in `config.yaml` too, under the names shown at the bottom of each entry in this guide. |
| Any board: `name` | A name of your own, shown in Show now. |
| Any board: `onTimes` / `offTimes` | A schedule for just that board, same format as `screenOnTimes`. |
"""

LEAGUES_TEXT = """
Use these in `league:` on a league board, and in alert and countdown lists.

| Rugby | Football | Other |
|---|---|---|
| `prem` Premiership, `urc`, `championscup`, `challengecup`, `top14`, `superrugby` | `epl`, `efl` Championship, `league1`, `league2`, `conference` | `nfl`, `ncaaf`, `nba`, `wnba`, `nhl`, `mlb` |
| `sixnations`, `nationschamp`, `tests` internationals, `rugbychamp`, `lions` | `ucl`, `europa`, `facup`, `eflcup`, `spfl` | `ncaam`, `ncaaw` |
| `rwc`, `wrwc` World Cups, `npc`, `mlr` | `laliga`, `seriea`, `ligue1`, `bundesliga`, `bundesliga2`, `dfbpokal`, `mls` | Leaderboards: `pga`, `liv`, `dpwt`, `lpga`, `f1`, `indycar`, `nascar` |
| | `euro`, `euroq`, `worldcup`, `wwc`, `nationsleague` | |

Any other ESPN competition can be added. Find its number with `python3 tools/find_leagues.py rugby` (or
`soccer`, `rugby-league`...), then add a league board with `sport:`, `espnLeague:` and a `name:` of your own.
"""

NEW_OWNER = """
Start with **Setup › Run setup again** (or the welcome banner on Home). In five steps it sets:

1. **Your panel:** the layout of your LED panels, the adapter, the Pi and the pitch, with a panel test to check
   the wiring (see [Your panel](#t-panel)).
2. **Your teams and rivals:** pick them from a competition's list. Each of your teams gets a countdown board
   covering the competitions it plays in, which also drives the match-day show, the Coming up board, the
   match ticker and the celebrations. Switch to *Add to rivals* for the clubs you love to see lose: playing
   one is a derby, and Rival watch gives you a blue banner when one falls behind or loses.
3. **Where you are:** search for your town. This sets the weather board and the time zone.
4. **What to show:** tick the leagues and boards you want. Your teams' competitions are ticked for you.
5. **Extras:** your Fantasy Premier League team ID, the welcome message and your Six Nations team.

**Save and finish** ends on the title page: *You're all set.*, a player in LED dots from your first team's
sport (football, rugby, American football, basketball, ice hockey, baseball, golf or motor racing) in that team's
colours (the ones the league tables use; set your own on the Colours page), and what the board now knows. Look up: the panel shows your welcome message once, then starts the rotation. Watch
it again any time from **Setup › Replay the title page**.

Then, if you like:

- **More boards:** Setup › Boards and rotation, **+ Add a board** - a competition Setup doesn't list (the Lions, a
  women's World Cup, the NFL...), golf or racing, a second weather board, a message of your own. New boards
  start with the same settings a new install has, and go next to boards of the same sort; move them with the
  arrows.
- **Setup:** night dimming and [Screen times](#t-advanced), speeds, alerts, the match day options, and
  [TV channels](#sec-ticker-line-ups-and-tv) for your teams' competitions.
- **Panel look:** show the grey steps once and calibrate your panel.
- **Golf:** add your [Favourite golfers](#set-golfPlayers).
- **Spotify:** run `python3 tools/spotify_auth.py` on the Pi once (needs Spotify Premium), then switch the
  board on.
- **Your GIFs:** copy them into the `gifs` folder, or some from `extras/retro`.
"""


TROUBLE = """
| Problem | What to try |
|---|---|
| Panel blank, but Home's live view is fine | Check `screenOnTimes` / `screenOffTimes` and Home's *Screen on*. Then the Health page. |
| Flicker, shimmer or rolling bands in photos | Health page → *Smooth & flicker-free*, then [Panel refresh](#set-display-panelMode). |
| Garbled or glitchy picture | [GPIO slowdown](#set-display-gpioSlowdown): try 3 or 5. |
| Halves of the panel swapped or mirrored | `display: cols: 64` and `chainLength: 2` (see [Settings only in config.yaml](#t-advanced)). |
| Colours look wrong | Setup › Colours and tests: test card first, then each club's colours. |
| A crest looks poor | Setup › Crests: try Sharp or Pixel art, touch it up, or replace it. |
| A league never shows | It may have no games in its date window. Turn on its *Show a 'no games' card* to check it's loading. |
| The board restarted by itself | Health page: the reason and recent problems are listed. |
| An update was undone by itself | The new version fell over or froze three times, so the previous one is back (Health says which). Send the Health page's recent problems. |
| Control page won't open | Check the Pi is on and on Wi-Fi; try its number address instead of raspberrypi.local. |
| The panel says SET UP WI-FI | The board can't find a Wi-Fi it knows. Scan the code and pick one: see [Wi-Fi](#t-wifi). After a power cut, give your router a few minutes first. |
| A setting won't save | The red **!** says why, e.g. a duration without a unit. |

The scores come from ESPN's free (unofficial) feed. If ESPN changes something, a board shows less or skips
until it's fixed; the rest keeps running.
"""


# ---------------------------------------------------------------------------
# Anchors (shared with the Settings page) and lookups
# ---------------------------------------------------------------------------

def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def setting_anchor(path: Sequence) -> str:
    return "set-" + "-".join(str(p) for p in path)


def board_anchor(kind: str, sub: Sequence = ()) -> str:
    return "board-" + kind + ("-" + "-".join(str(p) for p in sub) if sub else "")


def section_anchor(title: str) -> str:
    return "sec-" + slug(title)


def field_help(path: Sequence) -> Optional[str]:
    key = ".".join(str(p) for p in path)
    if key in FIELD_HELP:
        return FIELD_HELP[key]
    parent = ".".join(str(p) for p in path[:-1]) + ".*"
    return FIELD_HELP.get(parent)


def board_help(kind: str, sub: Sequence) -> Optional[str]:
    return BOARD_HELP.get(kind + ":" + ".".join(str(p) for p in sub))


def missing() -> List[str]:
    """Settings-page entries with no explanation (should be empty)."""
    out = []
    for title, fields in S.SECTIONS:
        if title not in SECTION_HELP:
            out.append("section " + title)
        for p, label, kind, extra in fields:
            if not field_help(p):
                out.append(".".join(p))
    for kind, fields in S.BOARD_FIELDS.items():
        if kind not in BOARDS:
            out.append("board " + kind)
        for p, label, k, extra in fields:
            if not board_help(kind, S._path(p)):
                out.append(kind + ":" + ".".join(S._path(p)))
    return out


# ---------------------------------------------------------------------------
# A small Markdown subset to HTML
# ---------------------------------------------------------------------------

def inline(text: str) -> str:
    parts = text.split("`")
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append("<code>%s</code>" % html.escape(part))
            continue
        s = html.escape(part, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
        s = re.sub(r"\[([^\]]+)\]\((#[\w-]+)\)", r'<a href="\2">\1</a>', s)
        out.append(s)
    return "".join(out)


def md(text: str) -> str:
    lines = text.strip("\n").split("\n")
    out: List[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        if not st:
            i += 1
            continue
        if st.startswith("```"):
            j = i + 1
            code = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            out.append("<pre>%s</pre>" % html.escape("\n".join(code)))
            i = j + 1
            continue
        if st.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, body = rows[0], rows[1:]
            t = ["<div class=\"tw\"><table><thead><tr>"] + ["<th>%s</th>" % inline(c) for c in head]
            t.append("</tr></thead><tbody>")
            for r in body:
                t.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in r) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue
        m = re.match(r"(- |\d+\. )", st)
        if m:
            ordered = m.group(1) != "- "
            items: List[str] = []
            while i < len(lines):
                s2 = lines[i]
                mm = re.match(r"\s*(- |\d+\. )(.*)", s2)
                if mm and (mm.group(1) == "- ") != ordered and not s2.startswith("  "):
                    items.append(mm.group(2))
                elif s2.startswith("  ") and s2.strip() and items:
                    items[-1] += " " + s2.strip()
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(t) for t in items), tag))
            continue
        para = [st]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"\s*(- |\d+\. |\||```)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return "\n".join(out)


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

def _fmt_default(kind: str, extra: dict) -> List[str]:
    meta = []
    d = extra.get("default")
    if "options" in extra:
        labels = {v: t for v, t in extra["options"]}
        if d is not None and d in labels:
            meta.append("Default: <b>%s</b>" % html.escape(labels[d].split(" (")[0]))
    elif d is not None and d != "":
        if kind == "bool":
            meta.append("Default: <b>%s</b>" % ("on" if d else "off"))
        else:
            meta.append("Default: <b>%s</b>" % html.escape(str(d)))
    if "min" in extra and "max" in extra:
        meta.append("Range: %s to %s" % (extra["min"], extra["max"]))
    return meta


def _yaml_path(path: Sequence) -> str:
    return " › ".join(str(p) for p in path)


def _entry(anchor: str, label: str, body: str, where: str, meta: List[str], extra_q: str = "") -> str:
    q = html.escape((label + " " + re.sub(r"<[^>]+>", " ", body) + " " + extra_q).lower(), quote=True)
    return ('<div class="e" id="%s" data-q="%s"><div class="eh"><h4>%s</h4>'
            '<a class="pl" href="#%s" aria-label="Link to %s">#</a></div>%s%s%s</div>'
            % (anchor, q, html.escape(label), anchor, html.escape(label), body,
               '<div class="meta">%s</div>' % " · ".join(meta) if meta else "",
               '<div class="where">%s</div>' % where if where else ""))


# Guide topics about the premium pack's features (marked "Premium" in the Guide)
PREMIUM_TOPICS = {"prodarts", "radar", "playmore", "gamenight", "guests", "yourgames", "seasonchart", "whatif", "turning", "slept", "deadline", "collection", "matchmoments", "mascot", "playoffs", "premfinal", "drawdiamond", "tvsync", "party", "profiles", "whileout", "recording", "rwc", "cups", "cricket", "almanac", "asitstands", "sixnations",
                  "nflextras", "retro", "replays", "matchextras",
                  "theatre", "seasonstory"}


def _topic(anchor: str, title: str, text: str) -> str:
    body = md(text)
    if anchor.startswith("t-") and anchor[2:] in PREMIUM_TOPICS:
        body = '<p class="meta"><b>Premium</b>: part of the premium pack.</p>' + body
    return _entry(anchor, title, body, "", [])


def _ordered_sections():
    """SECTIONS in Setup's order: group by group, each group's sections as the group lists them."""
    by = dict(S.SECTIONS)
    out = [(g, t, by[t]) for g in S.GROUPS for t in g["sections"] if t in by]
    seen = {t for _, t, _ in out}
    return out + [({"name": "Setup"}, t, f) for t, f in S.SECTIONS if t not in seen]


def _settings_html() -> str:
    out = []
    for group, title, fields in _ordered_sections():
        if out:
            out.append("</section>")
        out.append('<section class="g"><h3 id="%s">%s</h3><p class="lead">%s</p>' % (
            section_anchor(title), html.escape(title), inline(SECTION_HELP.get(title, ""))))
        for p, label, kind, extra in fields:
            body = md(field_help(p) or "")
            meta = _fmt_default(kind, extra)
            if "options" in extra:
                meta.append("Choices: " + ", ".join(html.escape(t.split(" (")[0]) for _, t in extra["options"]))
            where = "Setup › %s › %s &nbsp;·&nbsp; config.yaml: <code>%s</code>" % (
                html.escape(group["name"]), html.escape(title), html.escape(_yaml_path(p)))
            out.append(_entry(setting_anchor(p), label, body, where, meta, ".".join(p)))
    out.append("</section>")
    return "\n".join(out)


def _boards_html() -> str:
    out = ['<p class="lead">%s</p>' % inline(BOARD_ON)]
    for kind, (title, intro, extras) in BOARDS.items():
        if len(out) > 1:
            out.append("</section>")
        out.append('<section class="g"><h3 id="%s">%s <span class="kind">type: %s</span></h3>' % (
            board_anchor(kind), html.escape(title), kind))
        out.append(_entry(board_anchor(kind, ["about"]), "About this board", md(intro), "", [], kind))
        for p, label, k, extra in S.BOARD_FIELDS.get(kind, []):
            sub = S._path(p)
            meta = _fmt_default(k, extra)
            if "options" in extra:
                meta.append("Choices: " + ", ".join(html.escape(t.split(" (")[0]) for _, t in extra["options"]))
            where = "Setup › Boards and rotation › %s &nbsp;·&nbsp; on the board: <code>%s</code>" % (
                html.escape(title), html.escape(_yaml_path(sub)))
            out.append(_entry(board_anchor(kind, sub), label, md(board_help(kind, sub) or ""), where, meta,
                              kind + " " + ".".join(sub)))
        if extras:
            rows = "".join("<li><code>%s</code> %s</li>" % (html.escape(k), inline(v)) for k, v in extras)
            out.append(_entry(board_anchor(kind, ["more"]), "Also in config.yaml",
                              '<ul class="kv">%s</ul>' % rows, "", [], kind))
    out.append("</section>")
    return "\n".join(out)


PART_TOC = [("start", "Start here"), ("settings", "Settings"), ("boards", "Boards"), ("features", "How to"),
            ("t-leagues", "League short names"), ("t-advanced", "Only in config.yaml"),
            ("t-newowner", "Setting up for a new owner"), ("t-trouble", "Troubleshooting")]

CSS = """
:root{--bg:#111;--card:#1b1b1b;--line:#2c2c2c;--text:#ddd;--dim:#8a8a8a;--accent:#2fb36b;--link:#7cc4ff}
*{box-sizing:border-box}
html{scroll-padding-top:70px}
body{background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif;margin:0;
 padding:max(16px,env(safe-area-inset-top)) 16px 60px;max-width:760px}
h1{font-size:20px;margin:0 0 2px} h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);
 margin:30px 0 10px;padding-top:6px;border-top:1px solid var(--line)}
h3{font-size:16px;margin:22px 0 4px;color:#fff} h3 .kind{font-weight:normal;color:var(--dim);font-size:12px;
 border:1px solid var(--line);border-radius:10px;padding:1px 8px;margin-left:6px;vertical-align:2px;white-space:nowrap}
h4{font-size:15px;margin:0;color:#fff;flex:1}
a{color:var(--link)} p{margin:6px 0} ul,ol{margin:6px 0;padding-left:22px} li{margin:2px 0}
.sub{color:var(--dim);font-size:13px;margin-bottom:12px}
.lead{color:#bbb;margin:2px 0 8px}
.e{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin-bottom:8px}
.e:target{outline:2px solid var(--accent);animation:glow 2s ease-out}
@keyframes glow{from{background:#1f3326}to{background:var(--card)}}
.eh{display:flex;align-items:baseline;gap:8px}
.pl{color:var(--t3);text-decoration:none;font-size:13px;display:inline-grid;place-items:center;min-width:44px;min-height:44px;margin:-12px -10px} .pl:hover{color:var(--link)}
.meta{color:#bbb;font-size:13px;margin-top:6px} .meta b{color:#fff;font-weight:600}
.where{color:var(--dim);font-size:12px;margin-top:4px;overflow-wrap:anywhere}
code{background:#0c0c0c;border:1px solid #2c2c2c;border-radius:4px;padding:0 4px;font-size:13px;overflow-wrap:anywhere}
pre{background:#0c0c0c;border:1px solid #2c2c2c;border-radius:6px;padding:10px;white-space:pre-wrap;overflow-wrap:anywhere;overflow-x:auto;max-width:100%;font-size:13px}
.tw{overflow-x:auto;margin:6px 0}
ul.kv{list-style:none;padding:0} ul.kv li{padding:5px 0;border-top:1px solid var(--line)} ul.kv li:first-child{border-top:0}
ul.kv code{margin-right:4px}
table{border-collapse:collapse;font-size:14px;width:100%}
th,td{border-top:1px solid var(--line);padding:6px 8px 6px 0;text-align:left;vertical-align:top}
th{color:var(--dim);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.03em;border-top:0}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);padding:8px 0;display:flex;gap:8px;align-items:center}
#q{flex:1;background:#0d0d0d;color:var(--text);border:1px solid #3a3a3a;border-radius:6px;padding:9px 10px;font-size:15px;min-width:0}
#q:focus{outline:2px solid #3d7bd9;border-color:transparent}
.btn{background:var(--s1);color:var(--ink);border:1px solid var(--rule2);border-radius:10px;padding:8px 14px;font-size:14px;font-weight:600;min-height:44px;display:inline-flex;align-items:center;
 text-decoration:none;white-space:nowrap}
#n{color:var(--dim);font-size:13px;white-space:nowrap}
.toc{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 6px}
.toc a{display:inline-flex;align-items:center;min-height:44px;color:var(--ink);text-decoration:none;border:1px solid var(--rule2);border-radius:999px;padding:0 14px;font-size:14px;font-weight:600}
.toc a:hover{border-color:#666}
.none{display:none;color:var(--dim);padding:20px 0}
.hide{display:none!important}
@media print{.bar,.nav,.toc{display:none}body{background:#fff;color:#000;max-width:none}
 .e{background:#fff;border-color:#ccc;break-inside:avoid}h3,h4{color:#000}.meta,.lead{color:#333}code,pre{background:#f4f4f4}}
"""

JS = r"""
const q=document.getElementById('q'),n=document.getElementById('n'),none=document.getElementById('none');
const entries=[...document.querySelectorAll('.e')];
function run(){
 const words=q.value.toLowerCase().split(/\s+/).filter(Boolean);let shown=0;
 for(const e of entries){const ok=words.every(w=>e.dataset.q.includes(w));e.classList.toggle('hide',!ok);if(ok)shown++}
 for(const g of document.querySelectorAll('.g,.p'))g.classList.toggle('hide',!g.querySelector('.e:not(.hide)'));
 document.querySelectorAll('.toc,.p>.lead').forEach(t=>t.classList.toggle('hide',words.length>0));
 n.textContent=words.length?shown+' found':'';none.style.display=words.length&&!shown?'block':'none'}
q.oninput=run;
q.onkeydown=e=>{if(e.key==='Escape'){q.value='';run()}};
if(location.hash){const t=document.getElementById(location.hash.slice(1));if(t)setTimeout(()=>t.scrollIntoView(),50)}
try{const u=new URLSearchParams(location.search).get('q');if(u){q.value=u;run()}}catch(e){}
"""


def build(standalone: bool = False) -> str:
    from .web_pages import APP_HEAD, NAV_CSS, nav
    ver = html.escape(version())
    head = ('<!doctype html><html lang="en-GB"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<title>Scoreboard guide</title>')
    if not standalone:
        head += APP_HEAD
    head += "<style>" + CSS + ("" if standalone else NAV_CSS) + "</style></head><body>"
    parts = [head]
    if not standalone:
        parts.append(nav("/guide"))
    parts.append('<h1>Scoreboard guide</h1><div class="sub">What every setting does and how to use each feature. '
                 'Version %s.%s</div>' % (ver, "" if standalone else
                                          ' Search (the magnifier at the top) finds any setting, board or answer in here.'))
    parts.append('<div class="bar"><input id="q" type="search" placeholder="Search the guide, e.g. brightness, '
                 'spoiler, sin bin" aria-label="Search the guide"><span id="n"></span>%s</div>'
                 % ("" if standalone else '<a class="btn" href="/guide/download">Download</a>'))
    parts.append('<nav class="toc" aria-label="Contents">%s</nav>' % "".join(
        '<a href="#%s">%s</a>' % (a, t) for a, t in PART_TOC))
    parts.append('<section class="p"><h2 id="start">Start here</h2>')
    parts += [_topic("t-" + a, t, x) for a, t, x in START]
    parts.append('</section><section class="p"><h2 id="settings">Settings</h2>'
                 '<p class="lead">In Setup\'s groups, in the order Setup lists them.</p>')
    parts.append('<nav class="toc">%s</nav>' % "".join(
        '<a href="#%s">%s</a>' % (section_anchor(t), html.escape(t)) for _, t, _ in _ordered_sections()))
    parts.append(_settings_html())
    parts.append('</section><section class="p"><h2 id="boards">Boards</h2>')
    parts.append('<nav class="toc">%s</nav>' % "".join(
        '<a href="#%s">%s</a>' % (board_anchor(k), html.escape(v[0])) for k, v in BOARDS.items()))
    parts.append(_boards_html())
    parts.append('</section><section class="p"><h2 id="features">How to</h2>')
    parts += [_topic("t-" + a, t, x) for a, t, x in FEATURES]
    parts.append('</section><section class="p"><h2 id="reference">Reference</h2>')
    parts.append(_topic("t-leagues", "League short names", LEAGUES_TEXT))
    parts.append(_topic("t-advanced", "Settings only in config.yaml", ADVANCED))
    parts.append(_topic("t-newowner", "Setting it up for a new owner", NEW_OWNER))
    parts.append(_topic("t-trouble", "Troubleshooting", TROUBLE))
    parts.append("</section>")
    parts.append('<div id="none" class="none">Nothing found. Try a different word, or clear the search.</div>')
    parts.append("<script>" + JS + "</script></body></html>")
    return "\n".join(parts)


_cache: Dict[bool, str] = {}


def page(standalone: bool = False) -> str:
    if standalone not in _cache:
        _cache[standalone] = build(standalone)
    return _cache[standalone]
