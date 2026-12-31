# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""What's new (review W10): a few lines in plain English for each version, shown once
on Home after an update and kept under Health › Updates. A new install starts
with nothing unseen, so it doesn't greet a new owner with a history lesson."""
from __future__ import annotations

import json
import os
from typing import List, Tuple

from .version import version as installed

# Newest first. Keep each line short enough to read on a phone; no internal names.
NOTES: List[Tuple[str, str, List[str]]] = [
    ("2026.12.31.1", "Last night's darts, how the race was won, and cricket with a memory", [
        "**Last night's darts** (Premium): the PDC's results the morning after, with flags, the sets counting up, the legs in every set and the world "
        "rankings. The World Championship opens at Ally Pally. It needs your own free key: Setup, Boards and rotation, Darts has the link.",
        "**F1: how it was won.** Once a race is in, about 45 seconds on it: the top eight lap by lap, who led, the pass that won it, the biggest "
        "climb and the fastest lap round the real circuit. In full once an hour until the day after. If you've hidden scores, it waits.",
        "**The F1 board always opens with its title page now.** It used to come after the session times on a race weekend.",
        "**The session times are bigger,** a page a day. Once the race is in, they and the grid make way for how it was won.",
        "**F1 race week** (Premium): from the Monday, a lap of the circuit from above, the last three winners there, where on the grid its "
        "winners started, and whoever won from furthest back.",
        "**Your driver** (Premium): pick one in the F1 board's settings, and race week shows how they've done at each circuit.",
        "**Cricket with a memory** (Premium): the day before a Test and each morning until play, the last time the two sides met at the ground, "
        "your side's last four results there on tin plates, and a big innings there ball by ball.",
        "**Eleven grounds have their own picture** (Premium): all the Ashes grounds, Headingley, Old Trafford, the MCG, Mirpur, Sylhet and Cape Town. "
        "Look out for Old Father Time at Lord's and the beer snake at Edgbaston.",
        "**Landmarks in reach** (Premium): a player close to a thousand runs, fifty wickets or the most anybody's made. It comes round again while "
        "they're batting or bowling and nearly there.",
        "**A Test of yours that starts tomorrow** is on the cricket board the day before.",
        "**If a router turns the board away,** the panel says to check the password, and your phone asks for it again even when it's a Wi-Fi the board knows.",
        "**See them now** with made-up races and players: **T16** (F1) and **T15** (cricket) on the Colours page. **T17** is the grounds and **T18** the darts. The first race is on 14 March.",
    ]),
    ("2026.12.30.1", "Take the board anywhere", [
        "**Put the board on a friend's Wi-Fi from your phone.** Plug it in: when there's no Wi-Fi it knows, it makes its own small hotspot "
        "and shows a code. Scan it, pick their Wi-Fi, type the password, and the panel says CONNECTED with the control page's new address.",
        "**The same at home** when you change your router or its password. No laptop needed.",
        "**Going somewhere you know?** Add their Wi-Fi first in Setup, Advanced, Wi-Fi, and forget it afterwards. *Try the hotspot now* "
        "is there too, so you can see how it goes.",
        "**On somebody else's Wi-Fi** the control page asks each new phone for the code on the panel, once. At home nothing changes.",
    ]),
    ("2026.12.29.1", "Cricket, the rain radar, On a call and quiet evenings", [
        "**On a call.** A light for the study door: Home, On a call, and tap how long you'll be. It counts down, turns amber, then says COME IN. "
        "It can come on by itself for the meetings in your calendar. Goals wait, and show once when you've finished.",
        "**Quiet scenes.** On evenings with nothing on, an empty floodlit ground or a log fire comes round between your boards, and has "
        "most of the evening from 21:30. Leave one on from Home, Scenes. You can change the times or switch them off there.",
        "**Premium has three more scenes:** a window with your own sky, moon and weather, an aquarium in your team's colours, and the northern lights.",
        "**The rain radar** (Premium, UK): the last hour of rain crossing a map of where you live, how long until it reaches you, and the rain at "
        "the ground on match day. Switch it on in Setup, Boards and rotation, Around the house.",
        "**Cricket.** England, your county or both: the score, both batters, the bowler and this over ball by ball, what's needed in a chase, "
        "and an old scoreboard whose numbers turn over. Add it in Setup, Boards.",
        "**Wickets, hundreds and wins** (Premium) come up over whatever's on, and so do your team's fours and sixes in T20s and the Hundred.",
        "**A Test match, properly** (Premium): the day over by over, lunch, tea, rain and stumps, the last day as runs against wickets, and how "
        "the series stands. The Ashes starts on 18 June 2027. **T15** on the Colours page shows it now, with made-up players.",
        "**The Women's World Cup** (Premium): your team's games on a map of Brazil, the group moving as goals go in, everybody left on one "
        "screen in flags, and a morning round-up of the late games. It comes round from 16 March 2027.",
        "**Euro 2028** (Premium): qualifying from March 2027 with all five home nations on one screen, then the host cities on a map and the "
        "best third places.",
        "**Your team going through** (Premium) gets its flag over the whole panel, once each round, and so do the winners.",
        "**To have them,** add the boards in Setup, Boards: Women's World Cup, Euro Qualifying, UEFA Euro. They stay out of the way until "
        "they're needed. **T14** on the Colours page shows them now, with made-up results.",
        "**F1's times, grid and results** are kept once they're in, even after a restart, so the board asks the volunteers who provide them "
        "about 40 times in a race week, not nearly 300.",
    ]),
    ("2026.12.28.1", "One broken page no longer holds up the scores", [
        "**Smoother scrolling during your team's game.** The board was reading every competition's scores twice a second while you played. Now "
        "it reads the one your game's in, once.",
        "**When one of ESPN's pages breaks, only that page waits.** ESPN's list of a rugby club's fixtures gives an error every "
        "time, and each one used to stop the board asking for anything, live scores included, for up to 20 seconds.",
        "**Golf, F1, stocks and others come round up to date.** They were often marked about 20 minutes old, because the board only "
        "got the very next one ready.",
        "**The first board of the day** has this morning's data, not last night's.",
        "**The log you can download** no longer shows any part of a calendar's private address, or a calendar's name. If you've shared a log and you use "
        "the calendar board, make a new private address for it in your calendar's settings.",
        "**Recent problems** (Health) says which of ESPN's pages had the trouble.",
        "**Premium: rugby cups get their draw,** and the title race shows rugby's run-in. Both relied on that broken page. Cups are now "
        "looked at once a day, just after 9pm, not every 15 minutes.",
        "**A game you're recording** (Premium) stays hidden in What if? and the season chart too. Both used a table with the result in it.",
        "**Pause and Rewind** (Premium) hold the league table back as well as the scores, and the half-time pages stop at half time.",
        "**What if?** (Premium) no longer says CHAMPIONS when goal difference or head to head could still change it, and doesn't ask a "
        "side that has finished its season to drop points.",
        "**Rugby's play-offs** (Premium) don't count in the league table, and breaking news doesn't give you the other club's story.",
        "**A full or failing SD card** stops an update before anything is replaced, and says so.",
    ]),
    ("2026.12.24.5", "When ESPN takes a competition down", [
        "**A competition ESPN stops carrying is left alone.** ESPN took the Nations Championship down after it finished, and the board "
        "kept asking for it every few minutes. Now it says so once, asks again every hour or so, and picks it up when it's back.",
        "**The clock and Coming up** are no longer marked as days out of date because of a competition that's gone.",
        "**Recent problems** (Health) names the competition when ESPN refuses something, and says it once a day instead of every "
        "five minutes, so a real problem isn't lost among them.",
    ]),
    ("2026.12.24.4", "Right facts, and a tidier board", [
        "**Facts put right** (Premium): What if? no longer says CHAMPIONS while an unbeaten side can still catch you with its Grand Slam "
        "bonus. An abandoned game doesn't count in As It Stands. Two players with the same surname don't both get the goals. NHL "
        "records show overtime losses.",
        "**TV Sync** (Premium) holds back red cards and substitutions at half time and in added time too, not just goals and tries.",
        "**Breaking news** (Premium) only shows your own club's: another United or City doesn't count, and neither does talk of a move.",
        "**The panel doesn't stop** to fetch a new crest or ask Spotify what's playing. Both arrive in the background.",
        "**Health says more:** when your calendars, weather warnings or flood warnings stop answering, when a feature has gone wrong and "
        "been left out, and when the SD card is nearly full.",
        "**Setup** waits for the board to restart and tells you why, and reminds you if you typed a town but didn't pick it.",
        "**The Almanac** (Premium) asks for the code on the board before deleting or importing, if you have no PIN.",
        "**The control page opens straight away** after a restart, and a week without internet no longer clears the scores it has kept.",
    ]),
    ("2026.12.24.3", "Safer updates, and a better lock", [
        "**An update that freezes is undone by itself.** The board already went back to the old version if a new one fell over. Now it "
        "does if the new one gets stuck too, and it looks after Premium updates the same way.",
        "**More things ask for the code on the board** when you have no PIN: restarting the board or the Pi, unlinking Premium, "
        "running Setup again, and changing how the panel is driven. Type it once and your phone is remembered. Next, Hold, Spoiler "
        "mode, brightness and the games work as before, with no code.",
        "**Your address stays private.** A phone the board doesn't know can no longer read your location from Setup.",
        "**Guessing is slowed down**, for the PIN and for the codes in the games room.",
        "**Logos:** a picture's address has to be on the web, not something in your home, and very large pictures are turned down "
        "instead of holding the board up.",
    ]),
    ("2026.12.24.2", "Signed updates", [
        "**Updates are signed.** The board now checks that an update really came from Floodlight Scoreboard, and refuses one that "
        "didn't or that has been changed. There's nothing for you to do.",
        "**If you change the code yourself**, install your zip on the Pi with *sudo scoreboard install my.zip*. It asks before "
        "installing one that isn't ours.",
    ]),
    ("2026.12.24.1", "The code on the board, and F1 and FPL extras free", [
        "**A code on the board** now guards the things a visitor on your Wi-Fi shouldn't do: installing a file, going back a "
        "version, restoring or downloading a backup, and setting the first PIN. Six digits light up on the panel, you type "
        "them once, and that phone is remembered.",
        "**Check for updates** works as before, with no code. If you have a PIN, nothing changes.",
        "**Your calendars' private links** are hidden in Setup until a phone has typed the code or the PIN.",
        "**FPL live banners** are free for everyone: *FPL +6 SALAH (C)* when your points go up in a live gameweek. If you've "
        "set an FPL team they're on; the switch is in Setup, under your FPL board.",
        "**F1 lights out** is free too: Setup › Match day, *F1: lights out*. Switched off until you choose, and ready for "
        "Bahrain on 14 March.",
        "**This weekend** (Premium) no longer has a line for the Grand Prix. The F1 board's weekend card shows the same race "
        "and time.",
        "**While You Were Out** (Premium) no longer has a page for your FPL points. The FPL board and its banners show them.",
        "**sudo scoreboard install** puts in a zip that's on the Pi, for anyone who changes the code.",
    ]),
    ("2026.12.23.7", "The games room", [
        "**Home \u203a Games** is new. Put in who's playing and start a game: the board keeps the score, and other phones join by "
        "scanning a code on it. Your team's live game still comes first; yours waits and carries on after.",
        "**Darts** is free for everyone: 501 or 301, up to four players, every dart or just the total, and the way out worked out "
        "for you. Averages, best checkouts and maximums are kept.",
        "**Darts that fly** (Premium): each one goes in where you tapped it, with Game shot and a proper 180.",
        "**Pool, table tennis and anything else to a number** (Premium): one big button each, a break to open every frame, "
        "deuce and game point worked out, and a house table all year.",
        "**The arcade** (Premium): Keepers, Snake and Keepy-uppy, with your phone as the controller. *Time a tap* tells you how "
        "quick your Wi-Fi is.",
        "**Penalties** (Premium): one shoots, one's in goal. It can offer itself at half time of your game.",
        "**Draft night** and **the sweepstake** (Premium): the pick clock on the wall, and a draw that follows everyone's team "
        "until somebody wins.",
        "**Guest mode** (Premium): a visitor scans the board, picks their club, and it's their board as well until midnight.",
        "**Backups** now keep your tickets and old games, the house table, your sweepstakes and your bins. They were being "
        "left out: make a new one in Health \u203a Status.",
        "**Quiz night** has moved into Home \u203a Games. It now makes way for your team's live game, as it always should have.",
    ]),
    ("2026.12.23.6", "When you watch, I was there, the season chart and What if?", [
        "**When you watch** (Premium): your team's record with you on the sofa, and without you. Home asks how you saw each "
        "game, and guesses if it can.",
        "**I was there** (Premium): a ticket for every game you go to, stamped and torn, with a scarf for the round numbers. "
        "Add your old games in Home › Collection › Your games.",
        "**The season chart** (Premium): your place after every round as one line, the morning after a league game or any "
        "time from Home.",
        "**What if?** (Premium): tap the results you'd like on Home › Extras › What if? and the board plays the table out.",
        "**The cup draw reveal** (Premium) looks for your tie another way: ESPN may not answer the way it asked before.",
        "The first three are in Setup › Match day, each with *Show me*, and switched off until you choose. Picking "
        "Recommended again switches them on.",
        "**The break from your live game** can show the other live scores and then one of your own boards, a different one "
        "each time. Twenty seconds at most, and a longer board carries on from its next page.",
        "Choose it in Setup › Your teams' live games, *The break shows*. It stays as it was until you do.",
    ]),
    ("2026.12.23.5", "Your score in the corner, while you slept and deadline day", [
        "**Your score in the corner**: while your team plays, whatever else is on carries the score. It finds a clear corner, "
        "and a goal grows out of it.",
        "**While you slept** (Premium): last night's results in the morning, sunrise and all. For the NFL, the NBA and any "
        "game that finishes after 23:00.",
        "**The sin bin clock** (Premium): the card, ten minutes, and what it cost when he comes back.",
        "**The turning point** (Premium): the moment the game turned, in the full-time report.",
        "**Deadline day** (Premium): the transfer window closing on 1 February, and your club's deals as they're done.",
        "**The results, typed out**: Saturday's scores letter by letter, seven goals spelt out.",
        "**The Ryder Cup** (Premium) is ready for 2027: every pair, the board as it stands, and the winners' flag over the "
        "whole panel.",
        "All in Setup › Match day, each with *Show me*, and all switched off until you choose. Picking Recommended again "
        "switches on the first four.",
    ]),
    ("2026.12.23.4", "Match day builds, and your own highlights", [
        "**Two hours that build** (Premium): the build-up, team news, head to head, the ground fills, the last five. Your "
        "other boards and live games carry on until 30 minutes to go.",
        "**Walk along the team** (Premium): the whole side on a pitch, then one line at a time with full names. Rugby goes "
        "front row to bench.",
        "**The pixel stadium** (Premium) is in the home club's colours, and the empty seats spell its name.",
        "**Half time and full time** (Premium) are each told once, then your boards come back. Half time counts down to the "
        "second half.",
        "**Highlights at night** (Premium): your goals again at 22:30, the other results, tomorrow's games, lights out. "
        "Switch it on in Setup › Match day › Timing.",
        "**US sports** (Premium) get their own grounds, player cards and stories: every NFL drive drawn on the field, the "
        "NBA's whole game in one picture.",
        "**Home** lists match day in order, with *Show now* on each part.",
        "Shirt numbers are bigger and sit in the middle of the shirt.",
        "To have match day as it was, see *Until the last 30 minutes* and *Half time and full time* in Timing.",
    ]),
    ("2026.12.23.3", "Pick your show, Show me, and a smoother match day", [
        "**How much of a show?** (Premium): Essential, Recommended or Full in one tap, at the top of Setup › Match day. "
        "If you've switched extras on yourself, they stay as they are until you pick.",
        "**Show me** beside every match-day switch plays it on the panel with made-up teams.",
        "**The 60-second tour** (Premium) of the extras, from the same page.",
        "The long Match day list is now in groups: before kick-off, during the game, half time and full time, the season.",
        "**Full time** goes straight into the report. It used to wait up to 28 seconds.",
        "After a goal, the live card comes back with the new score.",
        "**The tifo** (Premium) plays before derbies and deciders too, at 30, 15 and 5 minutes to go.",
        "**Breaking news** (Premium) is club news only now, nothing about a match.",
        "**The pixel stadium** (Premium) counts down (*14 MINS*); KICK-OFF is for the last minute.",
        "Text on three-line pages has a clear line above the bar at the bottom.",
    ]),
    ("2026.12.23.2", "A mascot, stickers, goals to share, and the finals", [
        "**The board's mascot** (Premium, Setup › Look): a fox, owl, dog or robot in your colours. It backflips when you "
        "win and sulks when you lose.",
        "**Home › Collection** (Premium): a sticker for every scorer, each celebration as a clip to share, and your year in "
        "sport on New Year's Eve. Switch them on in Setup › Match day.",
        "**Scorer facts, the table shuffle, the tifo and breaking news** (Premium, Setup › Match day). Test card T13.",
        "**The Prem final** (Premium, Setup › Match day): the semi-finals as they stand, each side's team bus to "
        "Twickenham, and what settles a level final. Test card T12.",
        "**The kicking competition**: tap each kick on Home and the panel plays it.",
        "**The champions' reel** (Premium): win something, and the celebration runs into your season.",
        "League finals now say *CHAMPIONS*, not cup winners.",
        "**Two-legged ties** (Setup › Match day): the aggregate and who's going through, in time for the Carabao Cup "
        "semi-finals. Going through is celebrated even if you lose on the night.",
        "**Promotion and relegation lines** (Premium, Setup › Match day): on the football tables, up close in the "
        "run-in, and a flash when one flips on the last day.",
        "**The EFL play-off finals** are finals now: gold on the day, and *PROMOTED!* at the end (Premium).",
        "Test card T11 shows the football ones with made-up clubs.",
    ]),
    ("2026.12.23.1", "The NBA and NHL playoffs, ready for April", [
        "**The NBA and NHL playoffs** (Premium, Setup › Match day): each series game by game, the bracket, "
        "win-or-go-home cards, sudden-death overtime and the handshake line. See it now with test card T10.",
        "**The champions' finale** plays in whichever game wins the NBA Finals, the Stanley Cup or the World Series, "
        "not only a Game 7.",
        "NHL playoff overtime is read properly: 20-minute periods, *2OT* and *3OT*, never a shootout, and a goal in "
        "second overtime is celebrated.",
        "**Player cards** (Premium) are one for every starter now.",
    ]),
    ("2026.12.20.2", "Crest spins for the US sports", [
        "With *Crest spins and score glints* on (Setup › Look), the NFL, NBA, NHL and MLB live cards spin both "
        "crests in at the start and the scorer's crest on a score, like football and rugby. The NFL drive "
        "tracker and the MLB diamond (Premium) step aside for the second the crests spin.",
    ]),
    ("2026.12.20.1", "Fixes: the NFL walk-out and stadium, Top scorers", [
        "The kick-off walk-out now plays at NFL, NBA and NHL games too: their clock counts down from 15:00, "
        "which the board read as 15 minutes in.",
        "**The pixel stadium** (Premium) is in the NFL and MLB match-day show, with KICKOFF or FIRST PITCH.",
        "Setup's *Top scorers* option is called that, and only football league boards offer it (ESPN has them "
        "for football only).",
    ]),
    ("2026.12.19.1", "The cup draw, the MLB diamond and F1 lights out", [
        "**The cup draw reveal** (Premium, Setup › Match day): your next cup tie drawn from the pot on the panel, "
        "then the tie once an hour for 24 hours.",
        "**MLB: the diamond** (Premium): the bases, the count, each pitch in the strike zone, a home run in the "
        "ballpark and the line score at the end.",
        "**F1: lights out** (Premium): the five red lights at the start of each Grand Prix, the cars away, then "
        "who gained on lap 1.",
        "Baseball runs now say RUN SCORES and a home run HOME RUN, never GOAL.",
    ]),
    ("2026.12.18.1", "A tidier Home, Health in three tabs, and a shorter Crests page", [
        "**Home**: Screen off sits beside the brightness, Mode is one menu, and the message's time is a menu "
        "beside Send. What's coming up and every board fold into **Rotation**; the Almanac, the prediction "
        "league, watch party, recording and the showcase fold into **Extras**.",
        "**Health** has three tabs: **Status**, **Updates** and **Checks**. Each check is one line with its "
        "result, and the data sources are one line while they're all answering.",
        "**Crests** is one line per club with **Change**, and a competition menu beside the search.",
        "**Almanac** (Premium): the season reels' two buttons line up, and adding a memory and importing fold "
        "away at the bottom, with an example file to copy.",
    ]),
    ("2026.12.17.2", "The helmet celebration, and a tidier Setup page", [
        "**NFL: the helmet style** (Premium, Setup › Match day and alerts): touchdowns and field goals with two "
        "helmets in your team's colours, the crest over the team's name, then the scorer.",
        "**Setup › Boards and rotation** starts with your boards, each competition with its crest (and a countdown "
        "with its team's). Every section folds away: tap its heading.",
    ]),
    ("2026.12.17.1", "Record watch: touchdowns, tries, and your own records first", [
        "**Record watch** (Premium) now tracks touchdowns in an NFL season and tries in a rugby league season, "
        "counted from your games' match pages.",
        "A record in your `data/records.csv` now replaces the built-in one for the same team, so nothing shows "
        "twice.",
    ]),
    ("2026.12.16.4", "The story of the season: the title race, the final day, record watch, rivalries", [
        "**The title race** (Premium, Setup › Match day): in the run-in, the race at the top and the bottom on "
        "your league boards and in the match-day show, with each side's run-in and what the leader needs.",
        "**The final day pressure room** (Premium): IF IT STAYS LIKE THIS, with the table moving as the goals go in.",
        "**Record watch** (Premium): RECORD WATCH when a club record is in reach, HISTORY MADE when it falls.",
        "**The rivalry index** (Premium): before a derby, how heated it is out of 100, the head-to-head and the "
        "last six meetings.",
    ]),
    ("2026.12.16.3", "Match-day theatre: the stadium, the duel, player cards, weather and big moments", [
        "**The pixel stadium** (Premium, Setup › Match day): before kick-off the groundsman mows, the sprinklers "
        "come on, then the ground fills, the mascot waddles past and it's KICK-OFF.",
        "**Head-to-head duel** and **player cards** (Premium): a scorer against the keeper he faces, and the "
        "keeper, captain and top scorer as trading cards in the last 20 minutes.",
        "**Weather at the ground, animated** (Premium): the flag blowing and the rain falling, and rain, snow or "
        "fog behind the score on your live card.",
        "**Big moment gallery** (Premium, football): the scorer's shirt after a goal, penalties in three beats, "
        "red cards and the team a man down. VAR decisions now play out in the VAR room.",
    ]),
    ("2026.12.16.2", "Shop window: spins, idents, the fourth official, colour-blind mode, big events", [
        "**Crest spins and score glints** (Settings › Look): at kick-off both crests spin in; on a goal the "
        "scorer's crest spins and a glint runs across the score.",
        "**The fourth official's board** now rises into view, the numbers roll on, and it's lowered away.",
        "**Colour-blind mode** (Settings › Look): blue for wins instead of green, shapes on the form pips, and "
        "red v green shirts told apart.",
        "**Big events ahead** (Settings › Around the house): countdowns to the Six Nations, the Super Bowl, the "
        "Masters, the cup finals and more, for the sports on your boards.",
        "**Station idents** (Premium, Settings › Look): a few seconds of FLOODLIGHT on the hour.",
    ]),
    ("2026.12.16.1", "Showcase: a one-minute reel for filming", [
        "**Showcase** (Home › More): a one-minute reel of the board's best moments with made-up clubs, for a video, "
        "a shop window or a stand. Play once counts down 3, 2, 1 so you can start recording; Loop runs until Next. "
        "It ends with a QR code to the project on GitHub.",
        "The Premium moments are marked with a gold PREMIUM card and a gold line along the top.",
    ]),
    ("2026.12.13.8", "Fixes from a board's log: private links, old data and ESPN warnings", [
        "**Private links stay private**: calendar links, your FPL team number, your location and anything like a "
        "key are never written to the log, and Download the log now takes personal details out, like the "
        "support report does.",
        "**No more \"days old\" after a restart**: a league whose table hadn't changed for a few days was marked "
        "as out of date when the board read its saved copy (Top 14 and Super Rugby, say). Fixed.",
        "**Quieter log**: a competition ESPN keeps no scorers list for is asked once a day, not every few "
        "minutes, and \"working the table out from the results\" is now a note, not a warning.",
    ]),
    ("2026.12.13.7", "Home boards: bins, your calendar, warnings, on this day and quiz night", [
        "**Weather warnings and floods** (UK, switch on in Around the house): Met Office warnings and Environment "
        "Agency flood warnings near you, with a banner when one's issued and a card while it's in force.",
        "**On this day in sport**: a sporting moment and a sportsperson born today, from Wikipedia.",
        "**Quiz night**: Home \u203a Quiz turns the board into a quiz scoreboard you run from your phone.",
        "**Your calendar**: a new board with today's and tomorrow's events from Google, Apple or Outlook calendars "
        "(by their private iCal link), and a banner 30 minutes before each one. Add it from Boards and rotation.",
        "**Bin night**: BINS TONIGHT the evening before collection and BIN DAY on the morning, each bin in its "
        "own colour, until you tap Bins out. Add your bins under Home \u203a Bins: how often, a collection date, "
        "a change of pattern from a date (three-weekly, say) and moved Christmas collections.",
    ]),
    ("2026.12.13.6", "Neater shirts and a new kicker's tee", [
        "**Shirts on the scorer banners** (Premium) are drawn smoothly now, like the crests, with a collar, "
        "cuffs and shading. On stripes, hoops and halves the number is white with a black outline. Saints "
        "wear black with green and gold hoops. Set a club's pattern under Setup \u203a Colours and tests.",
        "**The kicker's tee** (Premium, rugby) is now about five seconds: the ball sits on the tee, flies "
        "end over end through the posts, the posts light up in the club's colours (red when it goes wide), "
        "then the kicker and today's record a pip at a time.",
    ]),
    ("2026.12.13.5", "The kicker's tee, tale of the tape, clinched and VAR", [
        "**The kicker's tee** (Premium, rugby). After each kick in your games: the posts, the kicker and "
        "their conversions today.",
        "**Tale of the tape** (Premium). The two sides' seasons face to face before kick-off.",
        "**Clinched and safe** (Premium). PLAY-OFF PLACE CLINCHED, SAFE and the like, once the table makes "
        "it certain.",
        "**VAR decisions** (Premium, football). The decision on the big screen when ESPN reports it. All four "
        "are under Setup \u203a Match day.",
    ]),
    ("2026.12.13.4", "Easier on ESPN", [
        "**Fewer requests to ESPN.** Your game's competition is still read every 10 seconds while you're "
        "playing, but the others keep their usual pace, and a competition with nothing on today is read "
        "every 15 minutes until 45 minutes before its next kick-off. About a third of the requests on a busy "
        "Saturday afternoon, and a third on a quiet morning.",
        "**Health** shows how many requests each site had in the last hour.",
    ]),
    ("2026.12.13.3", "Goal replays, shot maps and shirts", [
        "**Goal replay** (Premium, football). Each goal in your games on a mini pitch, from where it was "
        "struck into the net, with the scorer, the distance and the foot. Setup \u203a Match day.",
        "**Shot map** (Premium, football). Every shot at half time and full time, each team's end side by side.",
        "**Shirts on the scorer banners** (Premium). The scorer's shirt and number in the kit worn that day; "
        "set stripes, hoops or halves on the Colours page.",
    ]),
    ("2026.12.13.2", "Retro looks and the half-time board", [
        "**Retro looks** (Premium). The whole board as Teletext (page numbers, the page search, results pages "
        "and the weather map), an amber dot-matrix with big dots, or split-flaps that flip when a score "
        "changes. Setup \u203a Panel look \u203a Retro look.",
        "**The half-time board** (Premium). The other half-time scores in your leagues, slotted in by hand on "
        "the old ground's board, and the full-time scores when a round finishes. Switch it on under Panel look.",
    ]),
    ("2026.12.13.1", "Premium updates paused", [
        "**A friendly reminder when a Premium membership ends.** The pack keeps working; only new versions stop. "
        "Health \u203a Premium says so, and the board shows a short reminder with a QR code for Patreon at most once "
        "an hour from 8am to 10pm (never during your game). **Remind me less** makes it once a day.",
        "The board now checks its Premium membership by itself once a day.",
    ]),
    ("2026.12.12.2", "A fix for live matches", [
        "**Celebrations and live events are back.** Since 2026.12.10.1 a slip in the board's background work "
        "stopped the live event engine (goal and try celebrations, live alerts), match recordings, FPL live "
        "points and the Almanac catch-up from running. This puts them back.",
    ]),
    ("2026.12.12.1", "Super Bowl season", [
        "**The drive tracker** (Premium). While your NFL team has the ball, the live card becomes a pitch with the "
        "line of scrimmage, the line to gain, the hash marks, both end zones and your drive so far.",
        "**Super Bowl week** (Premium). From the conference finals, your NFL board counts down to the Super Bowl "
        "with both crests, the kick-off in your time and each team's road to the final.",
        "**Confetti for the champions** (Premium). Every final's winners get confetti in their colours; when it's "
        "your team, your celebration ends with it.",
    ]),
    ("2026.12.11.1", "Fight night, F1 tyres, top scorers and tennis", [
        "**Fight night (UFC).** A new board for fight week: the main event with the red and blue corners, then "
        "the running order in your time. On the night, the fight on now with the round and the round clock, "
        "each result as it comes in (OLIVEIRA WINS · KO/TKO · R2 3:41) and what's up next.",
        "Add it in **Setup \u203a Boards and rotation \u203a + Add a board \u203a Fight night (UFC)**. To stay on "
        "the fights all night, **Hold this board** on Home. Results are hidden in spoiler mode.",
        "**F1 tyres after the race.** The weekend card now ends with the winner's strategy and the lap they "
        "pitted on, then every driver's tyre stints as a strip: red soft, yellow medium, white hard, a gap at "
        "each stop. Switch it off on the F1 board: **F1: tyres after the race**.",
        "**Top scorers.** Football boards now bring the Golden Boot race round with the table: the leader and "
        "the gap, then the top six with their club's colours and your team's players in yellow. Switch it off "
        "on the league board: **Football: top scorers**.",
        "**Tennis.** A new board for the Grand Slams (or every tournament): live set scores with the set in play "
        "in green, tiebreaks, the day's results, and CHAMPION at the final. Add it in **+ Add a board \u203a "
        "Tennis**, and list your players to see them first.",
    ]),
    ("2026.12.10.1", "On the touchline", [
        "**Substitutions on the board.** When your team makes a change, a substitution board like the fourth "
        "official's: the number coming off in red, the number going on in green, and their names.",
        "**Added time.** When the board goes up at the end of each half, so does yours: +4 in big green figures.",
        "**Today's crowd** and the referee, once at half time.",
        "**Your club's colours on match day.** On days your team plays, the line along the bottom of the board "
        "takes their colour. Switch it off in **Settings \u203a Look**.",
        "**Kick-off moved.** If one of your fixtures changes its kick-off time, a banner tells you: "
        "MOVED NOR V BAT  SUN 16:30.",
        "Each can be switched off in **Settings \u203a Match day** and **Settings \u203a Alerts**.",
    ]),
    ("2026.12.09.1", "Snow, New Year's Eve, and a lighter load on the Pi", [
        "**Snow in December.** Until 6 January, snow falls on the clock, the weather and Coming up, with a bank "
        "of snow along the bottom. Never on live scores or celebrations. Switch it off in **Settings \u203a Look**.",
        "**New Year's Eve:** a countdown from 30 seconds before midnight, then HAPPY NEW YEAR and fireworks.",
        "**The glance edges now rest when none of your games is on**, instead of checking every second all day, "
        "and the club crests kept in memory are capped. Both leave more of the Pi for smooth scrolling.",
    ]),
    ("2026.12.08.1", "Premium is here", [
        "**Premium is now on Patreon** (\u00a34 a month): the build-up and the story after the game, full "
        "celebrations, As It Stands, TV Sync, the Director, the Almanac, the watch party and more, with new "
        "Premium features and members-only help on Discord. Unlock it from **Health \u203a Premium**. One "
        "membership covers up to 3 boards, and if you cancel your board keeps what it has.",
        "**Everything on the free board stays free.** Premium only adds extras.",
        "A Premium page you don't have yet now says how to get it, with a link.",
    ]),
    ("2026.12.01.2", "The photo card's football and rugby scores add up", [
        "**Test cards P and 4 now tell one consistent story.** The winning goal is at 52', not 67' with the clock "
        "on 52', and the GOAL and TRY banners list the teams in the same order as the score above them, lit on "
        "the side that scored.",
    ]),
    ("2026.12.01.1", "A new board says SET ME UP", [
        "**Until Setup is finished, a new board shows a set-up card instead of the starter boards:** a QR code "
        "that opens Setup on your phone, and the board's address in big type for anyone who'd rather type it "
        "(CONNECTING TO WI-FI until it has one). It goes as soon as you finish Setup. Boards that are already "
        "set up never see it.",
    ]),
    ("2026.11.30.2", "Health stays calm about things you haven't set up yet", [
        "**A board that's switched on but not set up yet (Spotify, say) no longer turns Health red.** The top line "
        "still says *All good*, with a short note underneath (*Spotify: needs a one-off sign-in*) pointing to the "
        "Guide, or to Settings to switch it off. Found on a brand-new install, 30 Nov.",
    ]),
    ("2026.11.30.1", "Big games aren't kept waiting, fewer repeats, and FPL rests between matches", [
        "**A big game elsewhere is never out of sight for long.** With Premium's Director, a close, late game "
        "rated 60 or more that hasn't been on screen for 3 minutes now gets a showing between boards, or "
        "between the pages of a long board (the NHL and NBA boards' turns run 3-5 minutes), and then the board "
        "carries on where it was. A month of your board's log found such games unseen for 5-15 minutes.",
        "**Fewer repeats.** An extra showing of a minor game (rated under 40) with nothing new since it was last "
        "on is left out; last month a third of extra showings were these.",
        "**Fantasy Premier League reads its live points every minute only while a match is on** (from just before "
        "kick-off to 4 hours after, for the bonus points), and every 30 minutes otherwise. Reading them every "
        "minute all gameweek made the panel's scrolling stutter now and then, Sunday and Monday mornings included.",
        "The 72-hour report's busy-parts column now lists five parts of the board, with the panel's own driver "
        "(always about half a processor core) last as \"panel\".",
    ]),
    ("2026.11.27.3", "FPL: the live gameweek reads cleanly", [
        "**Fantasy Premier League's mini-league card:** from gameweek 10, the word *LIVE* was drawn over "
        "the end of the gameweek (\"GW12\"). While a gameweek is live, the gameweek now shows in green with "
        "a small green live dot beside it, the board's usual sign for live.",
    ]),
    ("2026.11.27.2", "A photo card, and US score banners that say TD", [
        "**Banners for other NFL, NHL and MLB games now use their own words.** A touchdown elsewhere in the "
        "NFL says *TD* with the quarter's clock (\"TD GBP 17-24 RPC Q3 6:11\"), not *GOAL*; a field goal says "
        "*FG*, and an extra point stays quiet. The NHL says *GOAL* with the period, MLB *RUN*. The NBA no "
        "longer puts up a banner for every basket: the score cards keep up, and full time still gets one.",
        "**New test card PH, the photo card** (Setup › Colours and tests): the board's main screens with "
        "made-up clubs, 8 seconds each so you can take pictures. Football, then the NFL, then rugby. It's a "
        "quick way to check a new board, too.",
    ]),
    ("2026.11.27.1", "Goal scorers by name, and a sharper 72-hour report", [
        "**Football: the scorer's name, not the word GOAL.** When your live card's bottom line is full, it now "
        "shows \"KANE 88'\" (with the scoring club's colour beside it) rather than \"GOAL 88'\" with the "
        "name left off.",
        "**The 72-hour report names the busy parts of the board:** each 10-minute reading now lists which "
        "parts used the processor most, so slow moments can be pinned down rather than guessed.",
        "`scoreboard premium status` without sudo now tells you to use sudo, and `sudo scoreboard update "
        "--premium` says where the pack came from.",
    ]),
    ("2026.11.22.3", "The control page only answers to the board's own address, and fewer connection warnings", [
        "**A safety fix for the control page.** A web page open on a phone or laptop in the house could, with "
        "some effort, point its own web address at the board and then use the control page as if it were you. "
        "The board now only answers to its own addresses: its IP address, raspberrypi.local and other "
        "home-network names, and Tailscale names. If you reach it by a web address of your own, add that "
        "address to `webUI: allowOrigins` in config.yaml (see the Guide).",
        "**A new board no longer warns about Spotify** in Recent problems while the Spotify board is switched off.",
        "**Far fewer \"Retrying ... Connection reset by peer\" lines in Recent problems.** Something on the way "
        "to the sites was forgetting connections the board left idle between readings (one league read every "
        "ten minutes), so the next reading was reset. The board now keeps them alive with a tiny signal every "
        "30 seconds. When a retry is still needed and works, it's noted in the log, not shown as a problem. "
        "Spotify's hourly sign-in is tried once more after a reset, too. And a site that's simply slow (the F1 "
        "data, some days) now says *Timed out*, rather than telling you to check the Pi's internet connection.",
    ]),
    ("2026.11.22.2", "Check for updates works again", [
        "**Health › Updates › Check for updates works again.** Since 2026.11.18.1 the button shared its "
        "name with the \"Checked a few seconds ago\" line above it, so tapping it did nothing. "
        "`sudo scoreboard update` was never affected.",
        "**`scoreboard update --check` without sudo** now says to use sudo, rather than that GitHub has no "
        "releases: only root can read the board's GitHub token.",
    ]),
    ("2026.11.22.1", "Fewer false alarms, and the half-time stats card back", [
        "**Fewer \"Couldn't connect\" warnings.** Now and then a site quietly closes a connection the board was "
        "keeping open, and the next request failed. The board now tries again at once, so these blips no longer "
        "show in Recent problems. When a site really can't be reached, the warning says why (for example "
        "*connection reset* or *address lookup failed*).",
        "**Updates now clear out old files.** An update used to leave behind files the new version no longer has. "
        "On a board updated across the change to Free and Premium, an old copy of the stats card was still being "
        "used, so the half-time stats card and Coming up could fail to draw. Those old files are now taken out "
        "when the board starts. Your settings, data, GIFs, logos and the premium pack are never touched.",
    ]),
    ("2026.11.19.1", "Weather from MET Norway, dates your way, support info and readable minutes", [
        "**Weather now comes from MET Norway** (the Norwegian Meteorological Institute, free for any use). It "
        "covers the weather board, the clock's weather line, the weather at the ground on match day and the "
        "Programme's rain chance. Sunrise and sunset are worked out on the Pi itself. **Place search** in Setup now "
        "uses OpenStreetMap. Your saved place doesn't change.",
        "**Minutes and scores you can read from the sofa.** On your live card, the full-time card, the match "
        "feed, the Pulse, the split screen and the prediction league, minutes and scores are now in the bigger "
        "letters. A long name is shortened before the minute is.",
        "**Get support info** (Health › Recent problems): one paste with the version, the Pi, the panel, the data "
        "sources and the recent log for whoever is helping. Email and IP addresses, tokens, your location, FPL ID "
        "and welcome message are taken out, and you can read it before you send it.",
        "**A PIN in Setup.** The last step of Setup offers the control page's PIN, so visitors on your Wi-Fi "
        "can't change the board.",
        "**Dates your way.** Setup › Where you are (and Settings › Panel look) has *Dates*: automatic, UK "
        "(SAT 24 OCT, 24/10) or US (SAT OCT 24, 10/24). Automatic goes by your place: the US way in the US, "
        "the UK way anywhere else or with no place set.",
        "**For the careful: run without root.** `sudo scoreboard run-as scoreboard` makes the board give up root "
        "once the panel is set up. It's off unless you turn it on.",
    ]),
    ("2026.11.18.2", "Free and Premium", [
        "**The board now comes in two parts.** The free board is a complete scoreboard: every league's scores, "
        "fixtures, tables and news, your team's live card, countdowns, alerts, spoiler mode, Setup and Health. "
        "The **Premium pack** adds the features that understand the match: the match-day show, the Director, "
        "TV Sync, As It Stands and What it means, the Pulse and stats, Occasions and Rival watch, full "
        "celebrations, the Six Nations and World Cup modes, the Almanac, the watch party, Modes and Recording, "
        "FPL live banners and bigger-panel layouts.",
        "**Nothing changes on a board with the pack.** Health › Updates says whether it's installed and which "
        "version; Settings marks premium options when it isn't.",
        "**Scores never step backwards.** On every board, free or Premium, an older reading of a game never "
        "replaces a newer score.",
    ]),
    ("2026.11.18.1", "Updates from GitHub", [
        "**Check for updates.** Health › Updates › *Check for updates* says whether there's a newer version and "
        "what's in it; *Install* puts it on the board. No zip to download and send any more (that still works).",
        "**On the Pi:** `sudo scoreboard update` does the same from a terminal, `sudo scoreboard rollback` goes back "
        "a version, and `scoreboard status` says what's running.",
        "**Checked before it's installed.** Every download must match its published checksum and its own version "
        "number, and then goes through the usual test start and backup. If the new version can't start, the "
        "previous one comes back by itself.",
        "**Free software.** The board's code is now licensed under the GNU GPL (version 2 or later); see LICENSE.",
    ]),
    ("2026.11.16.6", "The visitor glance test", [
        "**Test card V: the glance test.** Colours & tests › V runs a \"read it from the sofa\" test on the "
        "panel: ten made-up live games with your own teams' crests, each on show for exactly two seconds, with time to "
        "write down who's winning (left, right or level) and the clock. About two minutes; the answer sheet is the same "
        "on every board.",
    ]),
    ("2026.11.16.5", "The display never waits, backups, shoot-outs", [
        "**The panel never waits for ESPN.** When a board's turn comes it draws from what it already has and "
        "fetches the new answer in the background, ready for the next frame. A slow ESPN used to hold the panel still "
        "for up to ten seconds. Data that really is out of date still shows its age.",
        "**Penalty shoot-outs, kick by kick.** In a shoot-out in your game, the live card's second page shows each "
        "side's kicks as they're taken (green scored, red missed, grey still to come), the shoot-out score and "
        "*SUDDEN DEATH* or *MUN WIN*. Shoot-out kicks no longer count as goals in the match feed and stats.",
        "**Backup and restore.** Health › Backup › Download gives one file with your settings, the Almanac, your "
        "crests and logos and TV Sync's calibration. Keep it on your phone or computer; if the SD card ever fails, "
        "restore it on the new card from the same place.",
        "**NO INTERNET.** When nothing has answered for five minutes, a plain card says so every ten minutes, with "
        "the time of the last update. The boards carry on in between with what they have.",
        "**ESPN early warning.** Health says *ESPN changed something* when the games ESPN sends start arriving "
        "without what the board relies on (team codes, scores, the clock), before it shows up as odd boards.",
        "**Tidier for long runs.** The small things the board remembers about each game are trimmed each hour, and "
        "saving a setting no longer touches the running board until it reloads.",
    ]),
    ("2026.11.16.4", "The 72-hour run judges memory like with like", [
        "**Memory is compared day against day.** The 72-hour run used to compare memory now with memory an hour "
        "after the board started. A board started on a quiet morning always needs more on a busy evening, and what "
        "it has once used the Pi doesn't take back, so a healthy board that levelled off was failing. It now "
        "compares the busiest moment of each day with the busiest of the day before (within 5%), from two days "
        "in. Memory that has doubled since the first hour still fails at once.",
    ]),
    ("2026.11.16.2", "Less memory, and a score that never steps back", [
        "**Much less memory on a busy night.** ESPN's page for one live NFL game is about 600 KB, most of it "
        "every play of every drive, and the board kept all of it, for every game it had looked at in the last six "
        "hours. It now keeps only the parts it reads, and drops an answer nobody has asked for in 45 minutes. "
        "Replayed from Sunday's US recording, the answers held fell by about two thirds. Recordings still keep "
        "everything.",
        "**A score never steps back.** ESPN has two lists of NFL scores and one runs minutes behind the other. In "
        "Bills @ Jets a board reading the slower one was handed 9-10 after the board had shown 9-17, three times, "
        "and the quarter flickered between 3rd and 4th. An older reading of a game no longer replaces a newer one; "
        "a score really taken off after a review still shows.",
    ]),
    ("2026.11.16.1", "Harder to stop: fixes from a full code review", [
        "**Nothing the board reads can stop it now.** A code review fed the board thousands of damaged files and "
        "odd answers. Before, one value it couldn't draw (the weather service leaving out a temperature, say) ended "
        "the whole board, and it restarted into the same answer. Now that one scene is left out, the rest carries "
        "on, and Health says *Part of the board couldn't be drawn*.",
        "**Your live game can't freeze the board.** If ESPN sent something the live card couldn't use while your "
        "team was playing, the board went round on the spot showing nothing until the watchdog restarted it. Now it "
        "shows the rotation (the league's score card has the score) and tries your game again every half minute.",
        "**A power cut can't leave a board that won't start.** Every saved file is checked as it's read: a damaged "
        "one is started afresh instead of stopping the board. A damaged Almanac is kept beside the new one, and "
        "Health tells you to import your last CSV backup. An update cut off half-way is put back at the next start. "
        "And if config.yaml itself can't be read when the board starts (a slip while editing it by hand, say), the "
        "board starts with the last settings that worked and Health shows what's wrong.",
        "**One odd game doesn't take the rest with it.** A game in ESPN's list that can't be read is left out and "
        "the others, yours among them, still show. One competition failing no longer holds up the others' live "
        "scores, and the part that watches for goals and tries is restarted if it ever stops.",
        "**A missing page isn't an outage.** When ESPN said *not found* for one address, the board treated the whole "
        "site as down for 20 seconds, which could delay your live score. Now only that address is left alone.",
        "**A win on penalties is a win.** A cup tie your team won in a shootout (the score stays 1-1) now gets the "
        "full-time celebration.",
        "**Only the control page can change the board.** Changes sent by any other website open on a phone or "
        "laptop in the house are ignored. Shortcuts work as before.",
    ]),
    ("2026.11.15.1", "The NHL, season reels, Weekday mode, England in each sport", [
        "**A team in each sport.** A team can now carry its sport, so England's football team and its rugby team are "
        "two teams: follow either or both, each with its own switches and its own countdown. Searching *England* in "
        "**Setup › Teams › Add** asks *England (football)*, *England (rugby)* or both. Your England so far was your "
        "Six Nations team, so the update marks it England (rugby).",
        "**Health tidies up after one-off pictures.** A picture address pasted on the Crests page that a site turned "
        "down (Wikimedia refuses programs like the board) no longer stays red on Health for ever: an hour after the "
        "board last asked, it's shown grey as *not needed since*, and the site isn't eased off any more.",
        "**Replacing a crest no longer stutters the scroll.** Replace on the Crests page used to throw away every "
        "crest the board had drawn, so it redrew them all from full size mid-scroll (frames up to 0.8 s late in the "
        "72-hour run). Now only that club's crest is redrawn.",
        "**The 72-hour run says what it found.** When a run has finished and failed, Health says *Didn't pass* and "
        "which checks, instead of *Not passed yet*. It goes on checking the latest 72 hours. Each reading in the "
        "CSV now also notes where the memory is (the answers and crests held, Python's own count) after the board "
        "asks the system to take back memory it has freed.",
        "**The NHL.** Pick an NHL team in **Setup › Teams**: every goal gets the puck, the net and the red goal light "
        "(*PP GOAL!* on a power play), the live card counts down power plays (*PP PIT 1:42*) and shows the shootout "
        "shot by shot, the stats card comes up at each intermission, and places go by points. Try it from the NHL "
        "buttons under Celebrations and alerts.",
        "**Season reels.** The morning after your team's last game of the season (England's after each tournament), "
        "the board plays the season back: one beat a game with the result and its biggest moment, then the final "
        "record and place. **Play the reel** and **Download GIF** are on the Almanac page, for every season it has.",
        "**Weekday mode.** A short loop for working days: the clock, Coming up, your countdowns, your clubs' home "
        "leagues, weather, FPL, your message and stocks. Every other league shows its results until 10:00, then only "
        "while a game is live; goal banners and celebrations stay on. Schedule it in **Setup › Modes** (e.g. Mon-Fri "
        "08:00-17:30).",
        "**US games on every panel.** One 64x32 panel shows *Q3 6:11*, the ball and the down and distance; a 128x64 "
        "panel adds the line score, quarter by quarter. After the game, *What it means* adds the NFL playoff seed "
        "or the NBA conference place (*8TH EAST · PLAY-IN*) once a third of the season is played.",
    ]),
    ("2026.11.11.2", "Smoother scrolling", [
        "**Smoother scrolling.** Once a second the board checked how your live games stand, for the glance "
        "colours on the edges, in the middle of drawing the scroll, and sometimes waited for ESPN while it did. "
        "On the Pi that made about 3 frames in 100 late, and the odd one by up to a second. The check now runs "
        "alongside, so the scroll never waits for it.",
    ]),
    ("2026.11.11.1", "The NFL and the NBA", [
        "**US teams get a match day.** Pick an NFL or NBA team in **Setup › Teams** (the new *US sports* group) and it "
        "gets a countdown, the show from two hours before (records, who's out, the weather at open-air NFL grounds), "
        "its own live card, celebrations, the stats card and What it means after the game. NHL and MLB teams can be "
        "picked too, with score cards and the basics for now.",
        "**The NFL live card** shows the quarter and clock, the down and distance with the yard line (red in the red "
        "zone), who has the ball and the timeouts left; between drives, the last score. **TOUCHDOWN!** with the scorer "
        "and the yards, the ball through the posts for a field goal, a quiet extra point and *PAT NO GOOD* for a miss.",
        "**The NBA live card** shows scoring runs and the top scorer. Celebrations are for runs of 8-0 or more, "
        "buzzer-beaters (checked against ESPN's play-by-play first) and the win - not every basket.",
        "**Big days:** the Super Bowl and a deciding Finals Game 7 get the gold Rail and the champions' finale; your "
        "team's other playoff games get the gold Rail. Try every new celebration from the NFL and NBA buttons under "
        "Celebrations and alerts.",
        "**Fresher NFL scores everywhere.** The board now reads the NFL's week list for live scores; the list it read "
        "before ran up to 7 minutes behind. **Record US sports** now carries on to the last final whistle.",
        "**Steadier memory.** The 72-hour run found the board holding on to every day's fixtures and every match "
        "page it had ever read (+27% in three days). Answers nobody has asked for in 6 hours are now let go. The "
        "run's download also says why frames were late, reading by reading, ready for the next 72 hours.",
    ]),
    ("2026.11.08.5", "Recording US sports", [
        "**Record US sports.** Health › Match recordings has a new button: for the next 4 hours the board reads "
        "every live game on your NFL, NBA, NHL or MLB boards closely, match pages included, and keeps it all in a "
        "recording. Send one from an NFL evening and one from an NBA night: they're what the US sports match "
        "day will be built from.",
    ]),
    ("2026.11.08.4", "Smoother scrolling, one scheduler, badges for small crests", [
        "**Smoother scrolling.** Each scrolling frame is now drawn while the one before is still up, and timed "
        "from when it was due, so a moment's work elsewhere in the board no longer makes a frame late. Health › "
        "Smooth and flicker-free says why any frame still was: Python tidying its memory, the drawing itself, or "
        "the board busy elsewhere.",
        "**One thing at a time between boards.** After each board at most one extra goes on: the watch party first, "
        "then the Director's big game, unless the morning-after card, the Programme or an Almanac moment has "
        "already waited, which then goes first. The live round skips a league whose live games were all shown in "
        "the last 10 minutes with nothing new.",
        "**Badges for small crests.** At 16 dots and under (the split screen, one-panel boards) a club is now a "
        "shield in its crest's colours with its initial, instead of a shrunk crest. A crest you've drawn by hand at "
        "that size still wins; Setup › Panel look › Small crests puts the shrunk crests back.",
    ]),
    ("2026.11.08.3", "The 72-hour run", [
        "**The board keeps an eye on itself.** Every 10 minutes it notes its memory, temperature, frame pacing "
        "and restarts. Health has a new 72-hour run section: leave the board on for three days and it checks "
        "memory grows less than 10%, 97% of frames are on time, the watchdog never had to restart it and the Pi "
        "stayed under 80°C. Download the readings from the same section.",
        "**Real matches checked before every release.** The derby, United v Roma and England v Australia are "
        "now replayed through the board before each update, along with the audit's 12 match-day situations, so "
        "a change that alters what the board does on a match day is caught before it reaches you.",
    ]),
    ("2026.11.08.2", "Season so far", [
        "**How the season's going.** The morning after each of your teams' league games, the Almanac shows "
        "SAINTS SO FAR: the record and the place in the table, then the best win, the longest run of wins, home "
        "and away, and - once the Almanac has last season's games - how it compares with this time last year.",
        "**Every celebration kept for the season reel.** From now on, each celebration the board plays for your "
        "teams is noted, so at the end of the season it can play them all back in a minute. The Almanac page "
        "shows how many it has.",
    ]),
    ("2026.11.08.1", "Fixes from England v Australia and United v Villa", [
        "**Big moments are big again.** Every score of your teams' was getting the biggest celebration. Now the "
        "fireworks finale is for a late lead or equaliser, a derby, a final or a big day; the rest play as normal.",
        "**The Pulse tells a late fight-back.** A team that comes back twice gets the later comeback (UNITED "
        "COMEBACK 90+2'-90+6'), a late equaliser gets its own caption (LEVELLED IT LATE), and stoppage time reads "
        "90+6', not 91'.",
        "**No false age on the F1 board.** When the F1 timetable service is slow to answer, the board no longer "
        "marks the F1 board as out of date; Health still says if it stops answering.",
    ]),
    ("2026.11.04.2", "Pulse captions and the prediction league", [
        "**The Pulse says what it shows.** Under the half-time and full-time chart, the top line now pages through "
        "up to three captions between the scorers: who was ahead and when, a comeback, a scoring run, a late "
        "winner, level at half time (SAINTS AHEAD 7'-44', LEICESTER 28-0 RUN 19'-72'). Your team in yellow. Switch "
        "them off under **Setup › Match day and alerts**.",
        "**A prediction league for the house.** Switch it on under **Setup › Match day and alerts › Prediction "
        "league**. Before each of your teams' games the match-day show has **PREDICT: SCAN**, and Home has a "
        "**Predict** button; everyone puts in a score on their phone until kick-off. Points at full time (football: "
        "3 exact, 1 result; rugby: 3 for the result within 5 points, 1 result), and a season table on the board, "
        "on Home and on Friday's THIS WEEKEND card.",
    ]),
    ("2026.11.03.1", "Glance colours, the walk-out, big moments and the F1 weekend", [
        "**How your game is going, from across the room.** While your team plays, the board's two edges glow "
        "green when you're winning, red when you're losing and grey when level, over everything it shows, with "
        "gold dots on a big day. Two of your games at once: one edge each. Never in Spoiler mode or for a game "
        "you're recording. Test card **G** shows every state.",
        "**The walk-out.** As your game kicks off (on your stream, with TV Sync), 8 seconds of both clubs' colours "
        "and crests and KICK-OFF, then the live card. Not at night.",
        "**Big moments look big.** A late leveller or winner, a derby or a final gets a longer celebration with "
        "fireworks and a pulsing flare; a consolation gets a quick one. Other games' banners flash more for a big "
        "moment and not at all for a dead game. Switch it off under **Setup › Celebrations**.",
        "**The F1 weekend card.** From the day before practice to the day after the race, the F1 board starts with "
        "every session in your time, the grid after qualifying and the standings after the race. The race also "
        "gets a line on THIS WEEKEND.",
        "**Fixes from Tuesday's United game.** A mode you pick by hand now lasts until the schedule changes or your "
        "next game starts (a Normal picked last week had kept Night and Match day off). TONIGHT never shows a game "
        "that has already kicked off; the break from your game only shows games worth seeing; and a Programme card "
        "with nothing new waits an hour. MacroDroid's HTTP Request is under **Web Interactions**.",
    ]),
    ("2026.11.02.3", "While You Were Out", [
        "**What you missed, when you walk in.** Your phone tells the board when it joins your Wi-Fi, and the board "
        "shows your results, big days, rivals' bad news and your FPL points since you left. Set it up in **Setup › "
        "Phones**: Android with MacroDroid, iPhone with Shortcuts, one name per phone, and **Test arrival** to see it.",
        "**The morning after.** After a big win the board shows it again the next morning, once Night is over.",
    ]),
    ("2026.11.02.2", "The Programme", [
        "**TODAY, TONIGHT and THIS WEEKEND.** Between boards, the board now shows the fixtures that matter, best "
        "first: today's games each morning, the evening's games from 16:00, and the weekend's from Friday at 18:00. "
        "Kick-off times, the channel when you've set one, what's at stake, big days in gold, and the chance of rain "
        "at the ground for your games. Never in Night or Work, and never a score.",
        "**Match day starts itself.** Two hours before your game the board switches to Match day, and back 20 "
        "minutes after full time. It never overrides Night or a mode you picked. Switch it off under **Setup › "
        "Match day and alerts**.",
        "**Two big days at once.** A derby on cup final day now gets its card and the Director's attention, and so "
        "does the final.",
    ]),
    ("2026.11.02.1", "The Director, after its two-week trial", [
        "**Your game keeps the screen.** The break from your live game is now the best two or three other games for "
        "a minute at most (it used to run through every live game in every league: 8 minutes at a time on derby "
        "day). When nothing has changed elsewhere, there's no break at all.",
        "**Big games get seen before your kick-off too.** During the match-day show, games in your teams' "
        "competitions and the biggest games elsewhere get an extra showing, and a board kept in the show with "
        "nothing live and nothing new comes round once every half hour.",
        "**Sharper choices.** Your teams' competitions count for more and US sports for less; a game is only "
        "*close* late on; a rival only counts while level or behind; table stakes wait until a third of the season "
        "is played (Europe uses its real lines, 8th and 24th); and a game with nothing new since it was shown waits "
        "10 minutes for another showing. Boards you've switched off no longer get extra showings.",
        "**Health shows the decisions.** The Director card lists its latest choices with the quiet boards it "
        "skipped counted, *What the board showed* lists the live games with the most time, and the download has a "
        "row for every game shown.",
    ]),
    ("2026.10.28.8", "Your team's real colours on the title page", [
        "The title page's player now wears your team's colours the way the league tables show them, so Northampton "
        "Saints are a green shirt with gold hoops (it had read the mostly gold crest the other way round). Colours "
        "you set on the **Colours** page come first.",
    ]),
    ("2026.10.28.7", "A player for your sport", [
        "The title page after setup now draws a player from your **first team's sport**: a rugby player, a "
        "footballer, a quarterback, a basketball player, an ice hockey player, a batter, a golfer or a racing "
        "driver, in your team's colours.",
    ]),
    ("2026.10.28.6", "This week fills in", [
        "Home's **This week** was empty: it asked ESPN for the whole week in one request, which didn't come back "
        "with fixtures. It now reads each day the way the league boards do (most of those are already on the Pi), "
        "a little apart so ESPN isn't rushed.",
        "If ESPN hasn't answered yet, the strip says so and tries again in a couple of minutes, instead of saying "
        "there's nothing you follow.",
    ]),
    ("2026.10.28.5", "You're all set, and this week at a glance", [
        "Finishing setup now ends on a **title page**: *You're all set.*, a footballer drawn in LED dots in your "
        "club's colours, and what the board now knows. The panel shows your welcome message once, then starts the "
        "rotation. Watch it again from **Setup › Replay the title page**.",
        "Home has **This week**: the next seven days in the competitions you follow, your teams' games marked in "
        "yellow. Tap a day for its fixtures and **Show board** to put that competition up now. Fixtures only, so it "
        "never spoils a score.",
        "Your teams in **Setup › Teams** show their crests, and on a phone Setup reopens the group you were in if "
        "you come back within half an hour.",
    ]),
    ("2026.10.28.4", "Health, real crests and the gallery in LEDs", [
        "**Health** leads with what matters: its title is the board's status (*All good*, or what's wrong now), with "
        "a line saying why and what the board does meanwhile. The light beside search at the top of every page shows "
        "the same status; tap it to open Health.",
        "**Updates** now live in Health: choose the zip and tap Install, and each step shows as it happens. Go back "
        "to the previous version is there too, after a confirm, and so is What's new. You can download the log "
        "under Recent problems.",
        "Home's game cards show each club's **real crest**, and the **Gallery** draws every board in LED dots, the "
        "way Home and Setup show the panel.",
    ]),
    ("2026.10.28.3", "Setup in eight groups, and Search", [
        "Setup is one page of eight groups: **Teams**, **Boards and rotation**, **Modes**, **TV Sync**, **Panel look**, "
        "**Match day and alerts**, **Night and power** and **Advanced**. Each says what it's set to now, every "
        "setting has a line saying what it does, and the line under the group's name says *Saved* once the Pi has "
        "it (or that it didn't answer, and nothing changed). The **?** beside a group explains it.",
        "Profiles are now **Modes**, edited in Setup › Modes; every change saves by itself. TV Sync's settings moved "
        "from Home to Setup › TV Sync. Calibration is in Panel look, with a preview that changes as you drag; on a "
        "computer the preview sits beside every group.",
        "**Search** replaces the Guide's **?** at the top of every page (or press **/**): boards to show now, modes "
        "and things to do now, any setting (switches flip right there), and the Guide's answers to read.",
    ]),
    ("2026.10.28.2", "A new Home page", [
        "Home starts with one line saying what matters now (*Saints lead Bath*, *Saints host Bath on Saturday*) "
        "and the panel as it looks right now, dot for dot. Under it, the boards coming up: tap one to show it now.",
        "When your team is live, your game comes first, with **Just saw it on TV**, Pause and Back 30 s, then Next, "
        "Hold and Spoilers. Your next game has **I'm recording this** and **Watch party** on it.",
        "Every button now waits for the Pi to say it's done before its light comes on. If the Pi doesn't answer, "
        "it says so and nothing changes, instead of looking as if it worked.",
        "Home never gives away a score the board is holding back: Spoiler mode, a recording or a competition's "
        "hidden scores. The Guide has a new **Home** section.",
    ]),
    ("2026.10.28.1", "A new look for the control page: Home, Setup and Health", [
        "The control page has a new look: a black background like the panel, one clear typeface "
        "(Plus Jakarta Sans, kept on the Pi so it works without the internet) and bigger buttons that are easy to hit "
        "with a thumb.",
        "Five tabs became three places: **Home** (was Board), **Setup** (Settings, Profiles, the setup steps, and "
        "the old Look pages: Colours and tests, Crests, Gallery) and **Health** (with Update). On a phone they sit "
        "along the bottom, in reach of your thumb; on a computer, along the top. The Guide is the **?** at the top "
        "right. Every page kept its address, so bookmarks and Shortcuts still work.",
        "Nothing the board does has changed: this is the first step of the redesign. Home, Setup and Health get "
        "their new layouts next.",
    ]),
    ("2026.10.25.8", "F1 team colours are back", [
        "The F1 timing tower's bars are in team colours again (they had all gone grey). ESPN's F1 data names "
        "the drivers but not their teams, so the 2026 grid is now built in, with each driver's proper code "
        "(HUL, not HÜL).",
        "If a driver changes team, set it on the F1 board in Settings › Boards › **F1: drivers' teams**, "
        "e.g. `Herta = Cadillac`.",
    ]),
    ("2026.10.25.7", "The full-time card remembers the table", [
        "The full-time card shows how your team moved in the table (DOWN TO 16TH, UP TO 1ST, STAYS 2ND) on its "
        "own, in the result's colour; the score already says who won, so the result word only shows when there's "
        "no table to talk about (a cup game, or ESPN's table not caught up yet).",
        "Where your team stood before kick-off is now kept through a restart (installing an update restarts the "
        "board, which is why MAN 0-3 BOU just said LOST), and it's noted whatever the panel is showing at the "
        "time. If it's still not known, the card says where you are now, e.g. NOW 16TH.",
    ]),
    ("2026.10.25.6", "The board eases off if ESPN says \"too many requests\"", [
        "If ESPN ever asks the board to slow down (an HTTP 429 reply), it now backs off by itself: nothing is "
        "asked of ESPN for a minute (longer if ESPN says how long), then 2, 4, 8 and at most 10 minutes if it keeps "
        "refusing. Your live game's competition keeps being asked for, a little less often; other leagues, tables and "
        "the Almanac's backfill wait. It comes back to the normal pace a step at a time once ESPN answers well.",
        "Health says so: *ESPN: asked us to slow down - easing off until 21:40*, and the ESPN source shows how many "
        "times it happened in the last 24 hours. This is a safety net for leaving the board on 24/7; nothing "
        "changes while ESPN answers normally.",
    ]),
    ("2026.10.25.5", "Celebration tests with your teams again", [
        "The celebration tests on the Look page list your teams again (since the one Your teams list they "
        "offered only \"Any team\", so rugby tests played a blue stand-in). A rugby test with a football team "
        "picked now uses your rugby team, and the other way round.",
    ]),
    ("2026.10.25.4", "The full-time card's table move", [
        "The full-time card no longer cuts the table move short (LOST  DOWN TO): when the result and the move "
        "don't both fit, it shows the move on its own, e.g. DOWN TO 12TH, in the result's colour.",
    ]),
    ("2026.10.25.3", "Banners during your game, and a clearer clock", [
        "New setting: Settings › Goal and try alerts › **Other games while yours is on**. Keep the corner badge "
        "for big moments, or choose **Every banner, as usual** to see every goal and try from your alert leagues "
        "over your own game. Set **From these leagues** to `all` for every league.",
        "The clock's NEXT line keeps a clear gap between the teams and the kick-off (MAN V BOU no longer runs "
        "into TODAY 14:00); when both don't fit, it shows the time today, or the day for later games.",
    ]),
    ("2026.10.25.2", "NO TRY over your own game", [
        "A goal or try of your own game that's ruled out now shows its NO GOAL / NO TRY banner while the board "
        "is on your live game too (other games' goals still show as the small corner badge there).",
    ]),
    ("2026.10.25.1", "Goals and tries ruled out", [
        "When VAR or the TMO takes a goal or try off, the board says so: **NO GOAL** or **NO TRY** with the "
        "score as it now stands, in red, for your games and the leagues you get alerts from. A celebration "
        "still waiting is taken back, the match feed and the Pulse drop the score, and the next real goal is "
        "celebrated as normal.",
    ]),
    ("2026.10.24.8", "Pause and rewind with your stream", [
        "Paused the stream? Press **Pause** under TV Sync on the Board page and your games wait on the board "
        "too (the minute stops); **Resume** carries on from there. **Back 30 s** keeps the board in step after "
        "a rewind, and **Catch up** goes back to normal. Shortcuts can press them too.",
    ]),
    ("2026.10.24.7", "Your teams, in one list", [
        "Your clubs, your national team, your rivals and your golfers are now one list (Settings › Your teams). "
        "Your settings were moved into it: Saints and United as clubs, England as your national team, your "
        "rivals and golfers as before.",
        "England is now one of your teams, like Saints and United: tries are celebrated, the board locks onto "
        "the live game, Spoiler mode hides the score, and England have a countdown and match-day show (Six "
        "Nations, Nations Championship, tests and the World Cup).",
        "Each club or national team has five switches (Live game, Celebrations, TV Sync, Spoiler mode, Match "
        "day): tap one off in Settings to change that team alone.",
    ]),
    ("2026.10.24.6", "A quicker Crests page", [
        "The Crests page loads far quicker: each crest picture is drawn once and kept (on the board and in "
        "your browser), pictures load as you scroll or search, and picking a style no longer reloads every "
        "crest.",
        "The page lists the clubs the board has shown in the last 30 days. Older ones (Brive, from ESPN's "
        "out-of-date Top 14 table) are behind **Show clubs not on the board**, and go after 120 days unless "
        "you've touched them up or replaced them.",
    ]),
    ("2026.10.24.5", "Crests: once each, and named", [
        "The Crests page listed every club with a league table twice; the extra copies are gone. Each card "
        "now names the club, so the three Top 14 clubs ESPN calls STA (Stade Français, Stade Toulousain, "
        "La Rochelle) can be told apart, and table colours come from the right one.",
        "ESPN gives Perpignan (USA) the US flag as its crest. A country's flag is no longer used for a club: "
        "the card says ESPN has no crest for it, and **Replace** adds one, as you did for Vannes.",
    ]),
    ("2026.10.24.4", "Dundee and Dundee United told apart", [
        "ESPN gives Dundee and Dundee United the same code (DUN), and the live SPFL table gave Dundee United's "
        "win on Saturday to Dundee. Teams are now matched by ESPN's team number, so each result goes to the "
        "right club (the same fix helps anywhere two teams share a code).",
    ]),
    ("2026.10.24.3", "A fairer live-table check", [
        "Health › Live tables now compares each team's points with ESPN's, rather than row by row, so one "
        "team out of place no longer makes every row below it look wrong, and football no longer mentions "
        "bonus points. Tap **Which teams** under a check that differed to see each team on both tables.",
        "In Serie A and La Liga, teams level on points stay in ESPN's order (those leagues use head-to-head "
        "results next). Saturday's checks are worked out again with these rules.",
    ]),
    ("2026.10.24.2", "TV Sync when ESPN is behind your TV", [
        "At Leicester v Saints, ESPN sent each score a minute or more after the stream showed it, and TV Sync "
        "added a delay on top. Now **Just saw it** matches your tap to the nearest score either side of it, so "
        "it can tell when ESPN is behind, and then the delay is 0: scores show as soon as ESPN has them.",
        "Each competition has its own delay (ESPN is quicker with football than rugby). Your old taps were "
        "cleared, as some were matched to the wrong score: tap once during your next game to set it again. "
        "Tap for tries, penalties and goals, not conversions.",
    ]),
    ("2026.10.24.1", "What you need, on one card", [
        "The What you need card now has one smaller heading (SAINTS 2ND) with its lines underneath, two at a "
        "time, instead of the big heading again on every page. On a 64-wide panel the lines use the small "
        "letters rather than being cut short.",
    ]),
    ("2026.10.23.1", "Your game, without the scrolling", [
        "During your teams' games, the scrolling ticker is replaced by a still page of the last three events, "
        "newest first (TRY FREEMAN 51'), so you see what's happened at a glance. At full time, every event in "
        "order, three a page. Prefer the ticker? Settings › Ticker, line-ups and TV › **Show the events as**.",
        "No more words cut part-way: long names are shortened with a full stop (FLEETWO.), event names lose "
        "their sponsor first (BERMUDA CHAMP., US GRAND PRIX), and the out-of-date tag no longer covers the "
        "clock's date or a crest.",
        "Fewer empty and repeated lines: no stats rows where both sides have nothing, What it means no longer "
        "repeats the full-time card, and the Ladder's lower row means one thing per page.",
    ]),
    ("2026.10.22.2", "A darker sin-bin timer", [
        "The sin-bin countdown on your live card is now a darker amber (option 3 from test card NA), so it no "
        "longer looks like your team's yellow score at night. Yellow-card marks stay bright yellow.",
    ]),
    ("2026.10.22.1", "Pick the sin-bin timer colour", [
        "New test card **NA** (Colours page): four possible colours for the sin-bin countdown under your "
        "score, at night brightness and at the Ember clock's, so the one that stands apart from your team's "
        "yellow can be chosen on the panel.",
    ]),
    ("2026.10.21.9", "Panel checks", [
        "Health now times the sweeps between boards as well as scrolling, and has a **Transition test** "
        "button (20 sweeps in a row).",
        "New test card **N** (Colours page): the colour pairs that sit side by side on real boards, at night "
        "brightness and then at the Ember clock's, for a check in a dark room.",
    ]),
    ("2026.10.21.8", "A bad update undoes itself", [
        "If ESPN goes quiet during your game, the match minute now stops too, beside the score's age, instead "
        "of running on next to a frozen score.",
        "From the next update on, a new version that can't start three times in a row is replaced by the "
        "previous one automatically, with your settings as they were. The Health page says when that happens.",
    ]),
    ("2026.10.21.7", "A frozen score never looks live", [
        "If ESPN stops answering during your game, your live card now shows how old the score is (small grey "
        "letters top right, and a grey line along the bottom) after a minute. So do the live round and the "
        "Director's extra showings.",
        "The Health page starts with one line: **All good**, or what's wrong now, e.g. *ESPN: no answer for "
        "3 min*. *Live events* shows when ESPN last answered for each competition, not when the board last asked.",
    ]),
    ("2026.10.21.6", "TV Sync v2: never before your TV", [
        "TV Sync now holds back every game you're watching: your teams, your Six Nations and World Cup teams, "
        "the watch-party game, and any game you add under **Also delay** on the Board page.",
        "**Just saw it** keeps your last five taps and uses the longest plus 3 s, so scores land just after your "
        "TV. Each tap shows how the board did (+ after your TV, - before); the Board page lists the last five.",
        "A restart mid-match no longer shows the latest score early.",
    ]),
    ("2026.10.21.5", "Show now shows the whole board", [
        "**Show now** on a league board now shows its table and news every time, instead of only on the turns "
        "they get in the rotation.",
        "Last season's table is no longer counted as wrong before the new season starts (the Six Nations in "
        "the autumn), so it isn't re-read.",
    ]),
    ("2026.10.21.4", "ESPN's edition for your country", [
        "The board now asks ESPN for your country's edition (from your timezone: UK, US or Australia), which "
        "also avoids old copies ESPN sometimes serves. Health shows it under The Pi; `espnRegion` in config.yaml "
        "changes it.",
    ]),
    ("2026.10.21.3", "The Top 14 table, worked out", [
        "ESPN's Top 14 table is still the 2022-23 season, so the board now works this season's table out from the "
        "results, with Top 14 bonus points. It appears a few minutes after the update, once the season is read.",
    ]),
    ("2026.10.21.2", "Results and tables you can trust", [
        "When ESPN's fixture list is stuck on \"Scheduled\" after kick-off, the board reads the match page "
        "instead, so your game still goes live, with TV Sync, celebrations and alerts.",
        "Every table is checked against the results before it's shown. ESPN's broken rugby tables (everyone on "
        "0 games, or the Top 14 from 2022-23) are replaced by tables the board works out from the results, with "
        "bonus points. Health, **Results and tables** says which table each competition uses and why.",
    ]),
    ("2026.10.21.1", "What the board showed, and match recordings", [
        "Health, **What the board showed**: everything the panel shows is logged - where the time went, the "
        "boards with the most time, anything shown again within 10 minutes, banners and the Director's decisions. "
        "Download the log as a spreadsheet.",
        "Health, **Match recordings**: while your teams play, the board keeps ESPN's live data so real matches "
        "can be replayed to test it. Download one to send it over.",
    ]),
    ("2026.10.19.8", "The watch-party predictor", [
        "Board page, **Watch party predictor**: pick a game and Start. Guests scan the code on the panel and "
        "predict the score on their phones; the leaderboard shows at half time and the winner gets fireworks "
        "at full time.",
        "Test **Q** on Colours and tests checks that phones can read a code from your panel.",
    ]),
    ("2026.10.19.7", "Full height on 128x64", [
        "On a 2x2 square (or two 64x64 panels) the table, each match, your live game, the half-time Pulse, "
        "the clock and the countdown now use the whole panel: full club names, the last scorers, sin-bin "
        "timers, seven table rows a page. Settings: Bigger panels: full-height designs.",
    ]),
    ("2026.10.19.6", "Rivals in Setup", [
        "Setup step 2 now asks for your rivals too: switch to **Add to rivals** and pick them from the same "
        "lists. Playing one is a derby, Rival watch gives you a blue banner when one falls behind or loses, "
        "and the Director gives their games a little more time.",
    ]),
    ("2026.10.19.5", "One-panel boards", [
        "On a single 64x32 panel (or the top of a 64x64) the boards get compact Floodlight designs: one game a "
        "frame, the table four rows a frame, the countdown, clock, Coming up, full time, FPL, golf and racing.",
        "Celebrations and goal banners fit the smaller panel. Your 128x32 board is unchanged.",
    ]),
    ("2026.10.19.4", "Boards from Settings, and an optional PIN", [
        "Settings, Boards: **+ Add a board** - a league or cup, a countdown for another team, golf or racing, "
        "weather for somewhere else, a message, stocks, FPL and more. Open any board to **Duplicate** or "
        "**Remove** it; a removal can be undone for ten minutes.",
        "This note: after each update the Board page says what's new, once.",
        "An optional PIN for the control page (Settings, Control page PIN). Off unless you set one.",
    ]),
    ("2026.10.19.3", "Bigger panels", [
        "On a 2x2 square, 64x64 or three or four panels wide, the boards keep a 128x32 area and the rest "
        "shows live scores, the clock or your next games.",
        "Celebrations and the panel test fill the whole panel. Your 128x32 board is unchanged.",
    ]),
    ("2026.10.19.2", "Your panel", [
        "Setup starts with your panel: the layout, adapter, Pi and pitch, with a panel test that numbers each "
        "panel and shows which way is up.",
    ]),
    ("2026.10.19.1", "A tidier control page", [
        "Five tabs (Board, Settings, Look, Health, Guide); the Board page in order of use; Settings grouped, "
        "folded and searchable; the Almanac has its own page.",
    ]),
    ("2026.10.18.11", "Profiles you can edit", [
        "A Profiles page to edit Match day, Work, Watch party and Night, add your own and schedule them.",
        "A switch for the What it means card, and new boards dim at sunset.",
    ]),
    ("2026.10.18.10", "Rugby World Cup 2027", [
        "From 2 August 2027: countdown, pools, the best third places, your path, the bracket and the "
        "overnight results each morning.",
    ]),
    ("2026.10.18.8", "The Almanac", [
        "The board remembers every result it sees and picks out moments: runs, milestones, the last "
        "meeting, On this day. Add your own memories on the Almanac page.",
    ]),
]


def _key(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return ()


def _path(data_dir: str) -> str:
    return os.path.join(data_dir, "whatsnew.json")


def _seen(data_dir: str) -> str:
    try:
        with open(_path(data_dir), encoding="utf-8") as f:
            return str(json.load(f).get("seen") or "")
    except (OSError, ValueError, AttributeError, TypeError, RecursionError):
        return ""


def mark_seen(data_dir: str, v: str = "") -> None:
    try:
        os.makedirs(data_dir, exist_ok=True)
        tmp = _path(data_dir) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"seen": v or installed()}, f)
        os.replace(tmp, _path(data_dir))
    except OSError:
        pass


def _ran_before() -> bool:
    """Has this board run before? (The Health page's state file is written as it runs.)"""
    from .health import STATE_FILE
    return os.path.exists(STATE_FILE)


def state(data_dir: str, ran_before=None) -> dict:
    """{'version', 'unseen': [entries newer than the last one you saw], 'notes': recent entries}."""
    now = installed()
    seen = _seen(data_dir)
    if not seen:                          # a new install (or the first version with this note)
        if ran_before is None:
            ran_before = _ran_before()
        if not ran_before:
            mark_seen(data_dir, now)
            seen = now
        else:                             # updated from before What's new existed: show this one
            seen = NOTES[1][0] if len(NOTES) > 1 else ""
    out = [{"version": v, "title": t, "lines": ls, "new": _key(v) > _key(seen) and _key(v) <= _key(now)}
           for v, t, ls in NOTES if _key(v) <= _key(now)]
    return {"version": now, "unseen": [n for n in out if n["new"]], "notes": out[:6]}
