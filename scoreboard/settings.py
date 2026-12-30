# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The control page's Settings: which config.yaml values can be changed from the
browser, how they're shown, and saving them safely.

Only the settings listed here can be changed (anything else is refused), every
change is checked before it's written, and the previous file is kept as
config.yaml.bak. The running board picks the change up after the current board.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
from typing import Any, Dict, Optional, Sequence

import yaml

from . import config as cfgmod
from . import yamledit
from .cricket import COUNTIES
from .leagues import LEAGUES
from .wxwarn import REGIONS as WX_REGIONS

# (path, label, kind, extra)   kinds: bool, int, duration, text, list, select
SPEED = "lower = faster"
# Your teams (P1.3): with `yourTeams` in config.yaml, this one editor replaces the five fields below
YOUR_TEAMS = (('yourTeams',), 'Your teams', 'teams',
              {'help': 'Every team the board follows: clubs and national teams are yours; rivals and golfers are '
                       'picked out'})
SECTIONS = [
    ('Your teams', [
        (('sportsDefaults', 'favoriteTeams'), 'Favourite teams', 'list',
         {'help': 'Separate with commas'}),
        (('occasions', 'rivals'), 'Rivals', 'list',
         {'help': 'Clubs, separated with commas, e.g. Leicester Tigers, Manchester City'}),
        (('sixNationsTeam',), 'Your Six Nations team', 'text',
         {'help': 'Picked out in the Six Nations table'}),
        (('worldCupTeam',), 'Your World Cup team', 'text',
         {'help': 'Rugby World Cup 2027: picked out in the pools and the bracket (blank = your Six Nations team)'}),
        (('golfPlayers',), 'Favourite golfers', 'list',
         {'help': 'Full names, e.g. Rory McIlroy, Tommy Fleetwood - picked out on the golf boards'}),
    ]),
    ('Brightness and night', [
        (('display', 'brightness'), 'Brightness (1-100)', 'int',
         {'min': 1, 'max': 100}),
        (('display', 'nightBrightness'), 'Night brightness (1-100)', 'int',
         {'min': 1, 'max': 100, 'default': 35}),
        (('display', 'nightMode'), 'Night timing', 'select',
         {'options': [['fixed', 'The times above'], ['sunset', '30 minutes after sunset until sunrise']], 'default': 'fixed', 'help': "Sunset uses the weather board's location"}),
        (('display', 'nightFrom'), 'Night starts', 'text',
         {'help': 'e.g. 21:30'}),
        (('display', 'nightTo'), 'Night ends', 'text',
         {'help': 'e.g. 07:00'}),
        (('display', 'nightLift'), 'Night palette strength', 'float',
         {'min': 0.6, 'max': 1.0, 'default': 0.85, 'help': '1.0 = off. Lower lifts grey text more at night'}),
        (('ember', 'enabled'), 'Ember clock after midnight', 'bool',
         {'default': False, 'help': 'Just a dim clock until morning, unless your team is playing'}),
        (('ember', 'from'), 'Ember starts', 'text',
         {'default': '00:00', 'help': 'e.g. 00:00'}),
        (('ember', 'brightness'), 'Ember brightness (1-30)', 'int',
         {'min': 1, 'max': 30, 'default': 10}),
    ]),
    ("What's shown and how often", [
        (('smartRotation',), 'Smart rotation', 'bool',
         {'default': True}),
        (('rotation', 'weatherWhenItMatters'), 'Weather board only when it matters', 'bool',
         {'default': True, 'help': 'The clock shows the weather; the full board for rain, wind, frost or heat'}),
        (('rotation', 'newsEvery'), 'League news every ... times round', 'int',
         {'min': 1, 'max': 6, 'default': 2}),
        (('rotation', 'tablesEvery'), 'League tables every ... times round', 'int',
         {'min': 1, 'max': 6, 'default': 2}),
        (('rotation', 'reportTimes'), 'Full match report (scorers, stats) shown ... times', 'int',
         {'min': 0, 'max': 10, 'default': 2, 'help': 'Then just the result. 0 = every time'}),
        (('rotation', 'fplWeekends'), 'FPL only Friday to Monday (and live gameweeks)', 'bool',
         {'default': True}),
        (('rotation', 'fplLeaguesTakeTurns'), 'FPL mini-leagues take turns', 'bool',
         {'default': True}),
        (('rotation', 'stocksMarketHours'), 'Stocks only on weekdays, 8am-9pm', 'bool',
         {'default': True}),
        (('transitions',), 'Sweep / slide between boards', 'bool',
         {'default': True}),
        (('messageTime',), 'Messages stay up for', 'duration',
         {'default': '30s'}),
        (('holdTime',), 'Hold lasts', 'duration',
         {'default': '1h', 'help': '0 = until you release it'}),
        (('staleAfter',), 'Mark data as out of date after', 'duration',
         {'default': '5m', 'help': 'How long past its refresh time before a board shows its age (live scores: '
                               'a minute, or this if shorter)'}),
    ]),
    ('Scores and tables', [
        (('sportsDefaults', 'layout'), 'Scores layout', 'select',
         {'options': [['pinned', 'League tag pinned, games stop in the middle'], ['classic', 'Classic scroll']], 'default': 'classic'}),
        (('sportsDefaults', 'scrollPause'), 'Hold each game / table page for', 'duration',
         {'default': '2.5s'}),
        (('sportsDefaults', 'scrollDelay'), 'Scores scroll speed', 'duration',
         {'help': 'lower = faster', 'default': '50ms'}),
        (('sportsDefaults', 'boardDelay'), 'Time per game (when not scrolling)', 'duration',
         {'default': '10s'}),
        (('sportsDefaults', 'previousDays'), 'Results: days back', 'int',
         {'min': 0, 'max': 14, 'default': 1}),
        (('sportsDefaults', 'advanceDays'), 'Fixtures: days ahead', 'int',
         {'min': 0, 'max': 14, 'default': 3}),
        (('sportsDefaults', 'showRecord'), 'Show recent form (W D L)', 'bool',
         {'default': True}),
        (('sportsDefaults', 'headlines', 'enabled'), 'News headlines', 'bool',
         {'default': True}),
        (('sportsDefaults', 'headlines', 'scrollDelay'), 'News scroll speed', 'duration',
         {'help': 'lower = faster', 'default': '30ms'}),
    ]),
    ("Your teams' live games", [
        (('sportsDefaults', 'favoriteSticky'), 'Stay on their live game', 'bool',
         {'default': False}),
        (('sportsDefaults', 'stickyDelay'), 'Time on the game before a break', 'duration',
         {'default': '2m', 'help': '0 = never break'}),
        (('sportsDefaults', 'stickyBreak'), 'The break shows', 'select',
         {'options': [['live', 'Other live scores'], ['one', 'Those, then one of your boards'], ['all', 'Every board']], 'default': 'live'}),
        (('sportsDefaults', 'hideFavoriteScore'), 'Hide their scores (watching a recording)', 'bool',
         {'default': False}),
        (('spoilerTime',), 'Spoilers lasts', 'duration',
         {'default': '3h'}),
    ]),
    ('Celebrations and alerts', [
        (('celebrations', 'enabled'), 'Goal / try animations', 'bool',
         {'default': True}),
        (('celebrations', 'opposition'), 'Sad ball when the other side scores', 'bool',
         {'default': True}),
        (('celebrations', 'wins'), 'Fireworks when they win', 'bool',
         {'default': True}),
        (('celebrations', 'replayBanner'), 'Scorer banner after each score', 'bool',
         {'default': True}),
        (('celebrations', 'missedConversions'), 'Show missed conversions', 'bool',
         {'default': True}),
        (('celebrations', 'helmets'), 'NFL: the helmet style', 'bool',
         {'default': False, 'help': 'Touchdowns and field goals: two helmets in the team\'s colours, the crest over '
                                    'the team\'s name, then the scorer'}),
        (('celebrations', 'scale'), 'Big moments look big', 'bool',
         {'default': True, 'help': 'A late equaliser gets more; a consolation less. Never brighter at night'}),
        (('alerts', 'enabled'), 'Banner when someone scores', 'bool',
         {'default': True}),
        (('alerts', 'leagues'), 'From these leagues', 'list',
         {'help': 'e.g. epl, ucl, prem, championscup - or all'}),
        (('alerts', 'time'), 'Banner stays up for', 'duration',
         {'default': '6s'}),
        (('alerts', 'duringYourGame'), "Other games while yours is on", 'select',
         {'options': [['corner', 'A corner badge for big moments'], ['banners', 'Every banner, as usual']],
          'default': 'corner', 'help': 'While the board is on your live game'}),
        (('alerts', 'position'), 'Banner position', 'select',
         {'options': [['bottom', 'Bottom of the panel'], ['top', 'Top of the panel']], 'default': 'bottom'}),
        (('alerts', 'rugbyKicks'), 'Rugby: penalties and drop goals too', 'bool',
         {'default': True}),
        (('alerts', 'rugbyConversions'), 'Rugby: conversions on their own', 'bool',
         {'default': False}),
        (('alerts', 'fullTime'), 'Banner with each final score', 'bool',
         {'default': False}),
        (('alerts', 'kickOffMoved'), "Banner when your team's kick-off moves", 'bool',
         {'default': True, 'help': 'MOVED NOR V BAT  SUN 16:30'}),
        (('alerts', 'rivals'), 'Rival watch', 'bool',
         {'default': True, 'help': "Your rivals' bad news in its own style: LEI LOSING 10-24"}),
    ]),
    ('Match day', [
        (('matchDay', 'enabled'), 'Match-day show before and after their games', 'bool',
         {'default': True}),
        (('matchDay', 'startBefore'), 'Show starts before kick-off', 'duration',
         {'default': '2h'}),
        (('matchDay', 'sharePanel'), 'Until the last 30 minutes', 'select',
         {'options': [['share', 'Share the panel'], ['all', 'All match day']], 'default': 'share', 'seg': True}),
        (('matchDay', 'tellOnce'), 'Half time and full time', 'select',
         {'options': [['once', 'Told once'], ['loop', 'Keep going']], 'default': 'once', 'seg': True}),
        (('matchDay', 'keepAfter'), 'Full-time report stays up for', 'duration',
         {'default': '20m'}),
        (('matchDay', 'highlights'), 'Highlights at night', 'bool',
         {'default': False}),
        (('matchDay', 'highlightsAt'), 'Highlights start at', 'text',
         {'default': '22:30'}),
        (('matchDay', 'autoMode'), 'Match day mode starts itself', 'bool',
         {'default': True}),
        (('matchDay', 'walkOut'), 'Kick-off walk-out', 'bool',
         {'default': True, 'help': "Both clubs' colours as your stream kicks off"}),
        (('glance', 'enabled'), 'Glance colours at the edges', 'bool',
         {'default': True, 'help': 'Green winning, red losing, grey level, on every board while your game is on'}),
        (('matchDay', 'cornerScore'), 'Your score in the corner', 'bool',
         {'default': False, 'help': 'On whatever else is up while your game is on. It adds no extra boards'}),
        (('matchDay', 'cardTime'), 'Time on each match-day card', 'duration',
         {'default': '6s'}),
        (('matchDay', 'groundWeather'), 'Weather at the ground', 'bool',
         {'default': True}),
        (('matchDay', 'otherBoards'), 'Other boards to keep showing', 'list',
         {'help': 'Board types or names, e.g. clock, spotify'}),
        (('matchDay', 'liveCard'), 'Live card with the minute and cards', 'bool',
         {'default': True}),
        (('matchDay', 'liveCardTime'), 'Time on the live card', 'duration',
         {'default': '10s'}),
        (('matchDay', 'subsBoard'), 'Substitution board for your team', 'bool',
         {'default': True, 'help': 'The number off in red, the number on in green (football)'}),
        (('matchDay', 'addedTimeBoard'), 'Added-time board', 'bool',
         {'default': True, 'help': 'When the fourth official announces it: +4 (football)'}),
        (('matchDay', 'crowdCard'), 'Crowd and referee at half time', 'bool',
         {'default': True, 'help': "TODAY'S CROWD 73,814 and the referee (football)"}),
        (('matchDay', 'statsCard'), 'Stats card at half time and full time', 'bool',
         {'default': True}),
        (('matchDay', 'goalReplay'), 'Goal replay (football)', 'bool',
         {'default': False, 'help': 'Each goal drawn on a mini pitch, with the distance and the foot'}),
        (('matchDay', 'shotMap'), 'Shot map (football)', 'bool',
         {'default': False, 'help': "Every shot, each team's end side by side"}),
        (('matchDay', 'kickersTee'), "The kicker's tee (rugby)", 'bool',
         {'default': False, 'help': 'After a kick: the posts, the kicker and their kicks today'}),
        (('matchDay', 'taleOfTheTape'), 'Tale of the tape', 'bool',
         {'default': False, 'help': 'The two seasons so far, face to face'}),
        (('matchDay', 'clinched'), 'Clinched and safe', 'bool',
         {'default': False, 'help': 'When the table makes it certain: PLAY-OFF PLACE CLINCHED, SAFE'}),
        (('matchDay', 'varScreen'), 'VAR decisions (football)', 'bool',
         {'default': False, 'help': 'The decision on the big screen when ESPN reports it'}),
        (('matchDay', 'stadium'), 'The pixel stadium', 'bool',
         {'default': False, 'help': 'Your ground fills up as kick-off nears'}),
        (('matchDay', 'duel'), 'Head-to-head duel (football)', 'bool',
         {'default': False, 'help': 'A scorer against the keeper he faces, then their seasons in numbers'}),
        (('matchDay', 'playerCards'), 'Player cards', 'bool',
         {'default': False, 'help': 'Your starting side, one by one, in the last 20 minutes'}),
        (('matchDay', 'weatherEffects'), 'Animated weather', 'bool',
         {'default': False, 'help': 'Rain, snow and a flag in the wind; and behind the score on your live card'}),
        (('matchDay', 'bigMoments'), 'Big moment gallery (football)', 'bool',
         {'default': False, 'help': "The scorer's shirt and the shots so far, penalties and red cards"}),
        (('matchDay', 'titleRace'), 'The title race', 'bool',
         {'default': False, 'help': 'In the run-in: the points race, who plays whom and what it takes'}),
        (('matchDay', 'finalDay'), 'The final day pressure room', 'bool',
         {'default': False, 'help': 'IF IT STAYS LIKE THIS: the table moving as the goals go in'}),
        (('matchDay', 'recordWatch'), 'Record watch', 'bool',
         {'default': False, 'help': 'When a club record is in reach, and HISTORY MADE when it falls'}),
        (('matchDay', 'rivalry'), 'The rivalry index', 'bool',
         {'default': False, 'help': 'Before a derby: a score out of 100 and the last six meetings'}),
        (('matchDay', 'twoLegs'), 'Two-legged ties', 'bool',
         {'default': False, 'help': "On a second leg: the aggregate and who's going through, live and on the "
                                    "competition's board"}),
        (('matchDay', 'zoneLines'), 'Promotion and relegation lines', 'bool',
         {'default': False, 'help': 'Lines on the football tables, up close in the run-in'}),
        (('matchDay', 'roadToFinal'), 'The road to the Prem final', 'bool',
         {'default': False, 'help': 'The semi-finals as they stand, the road to Twickenham, extra time and the kicks'}),
        (('matchDay', 'championsReel'), "The champions' reel", 'bool',
         {'default': False, 'help': 'When your team wins a final or a title: the season again'}),
        (('matchDay', 'scorerFacts'), 'Scorer facts', 'bool',
         {'default': False, 'help': 'After your team scores: HIS 9TH LEAGUE GOAL, SCORED IN 3 GAMES RUNNING'}),
        (('matchDay', 'stickers'), 'The sticker album', 'bool',
         {'default': False, 'help': 'GOT IT! when a player first scores for your team. The album is on Home'}),
        (('matchDay', 'scrapbook'), 'Share this goal, and the scrapbook', 'bool',
         {'default': False, 'help': 'Keeps each celebration as a clip to share from your phone, in Home, Collection'}),
        (('matchDay', 'yearInSport'), 'Your year in sport', 'bool',
         {'default': False, 'help': "Played back on New Year's Eve, and each club's season after its last game"}),
        (('matchDay', 'whenYouWatch'), 'When you watch', 'bool',
         {'default': False, 'help': 'Two records: with you, and without'}),
        (('matchDay', 'iWasThere'), 'I was there', 'bool',
         {'default': False, 'help': 'A ticket for every game you go to'}),
        (('matchDay', 'seasonChart'), 'Season chart', 'bool',
         {'default': False, 'help': 'Your place, week by week'}),
        (('matchDay', 'tableShuffle'), 'The table shuffle', 'bool',
         {'default': False, 'help': 'At full time every row slides to its new place'}),
        (('matchDay', 'turningPoint'), 'The turning point', 'bool',
         {'default': False, 'help': 'The moment the game turned, in the full-time report (football and rugby)'}),
        (('matchDay', 'typedResults'), 'The results, typed out', 'bool',
         {'default': False, 'help': "Letter by letter, once, when the afternoon's games are over"}),
        (('matchDay', 'tifo'), 'The tifo, big games', 'bool',
         {'default': False, 'help': 'Finals, derbies and knockouts: your message at 30, 15 and 5 minutes to go'}),
        (('matchDay', 'tifoAlways'), 'The tifo, every game', 'bool',
         {'default': False, 'help': 'Not only the big ones'}),
        (('matchDay', 'tifoMessage'), "The tifo's message", 'text',
         {'help': 'Up to 40 letters, e.g. COME ON YOU BLUES (blank = COME ON and your team)'}),
        (('matchDay', 'breakingNews'), 'Breaking news about your clubs', 'bool',
         {'default': False, 'help': 'A manager goes, a signing is confirmed. Never rumours, never over your game'}),
        (('matchDay', 'whileYouSlept'), 'While you slept', 'bool',
         {'default': False, 'help': "Last night's results in the morning, for games that finished after 23:00"}),
        (('matchDay', 'deadlineDay'), 'Deadline day (football)', 'bool',
         {'default': False, 'help': "The transfer window closing, and your club's deals as they're done"}),
        (('matchDay', 'cupDraw'), 'The cup draw reveal', 'bool',
         {'default': False, 'help': 'The pot, the balls and your next tie; then once an hour for 24 hours'}),
        (('matchDay', 'diamond'), 'MLB: the diamond', 'bool',
         {'default': False, 'help': 'The bases, the count, each pitch and a home run in the ballpark'}),
        (('matchDay', 'playoffs'), 'NBA and NHL playoffs', 'bool',
         {'default': False, 'help': 'From mid-April: each series, the bracket and sudden death'}),
        (('matchDay', 'lightsOut'), 'F1: lights out', 'bool',
         {'default': False, 'help': 'Five red lights, LIGHTS OUT, then who gained places on lap 1'}),
        (('matchDay', 'lightsOutAfter'), 'F1: lights out after the start time', 'duration',
         {'default': '150s', 'help': "How long after the race's start time the lights go out (the formation "
                                     "lap). Your TV Sync delay is added"}),
        (('matchDay', 'pixelKits'), 'Shirts on the scorer banners', 'bool',
         {'default': False, 'help': "The scorer's shirt from the back, in the kit worn that day"}),
        (('matchDay', 'whatItMeans'), 'What it means, after full time', 'bool',
         {'default': True, 'help': 'The consequence, the gap and one fact: UP TO 2ND, 1 PT OFF TOP'}),
        (('matchDay', 'pulse'), 'The Pulse at half time and full time', 'bool',
         {'default': True, 'help': 'The match as a chart'}),
        (('matchDay', 'pulseCaptions'), 'Captions on the Pulse', 'bool',
         {'default': True, 'help': "What the chart says, in words: SAINTS AHEAD 20'-50', LEICESTER 25-0 RUN 44'-72'"}),
        (('matchDay', 'sinBin'), 'Sin-bin timers (rugby)', 'bool',
         {'default': True}),
        (('matchDay', 'sinBinClock'), 'The sin bin clock (rugby)', 'bool',
         {'default': False, 'help': 'The card, the clock, and what it cost when he comes back'}),
        (('matchDay', 'redCardTime'), 'Red-card timer', 'duration',
         {'default': '0', 'help': '20m for 20-minute red cards; 0 = just marked'}),
    ]),
    ('Smart features', [
        (('director', 'enabled'), 'The Director (airtime follows stakes)', 'bool',
         {'default': True, 'help': 'Tense, important games get more time'}),
        (('programme', 'enabled'), 'The Programme (Today, Tonight, This weekend)', 'bool',
         {'default': True, 'help': 'The fixtures that matter, ranked, at the moments you want them'}),
        (('programme', 'every'), 'Show the Programme at most every', 'duration',
         {'default': '30m', 'help': 'Inside its times: 08:00-13:00, from 16:00, Friday from 18:00'}),
        (('occasions', 'enabled'), 'Big days (finals, derbies, deciders)', 'bool',
         {'default': True, 'help': "A gold Rail, the day's card and a finale"}),
        (('almanac', 'enabled'), 'The Almanac (a board with a memory)', 'bool',
         {'default': True, 'help': 'Logs every result; milestones, streaks and On this day'}),
        (('almanac', 'every'), 'Show each moment at most every', 'duration',
         {'default': '2h', 'help': 'Between 08:30 and 23:00; 24h = once a day'}),
        (('almanac', 'catchUpDays'), 'Catch up on the last', 'int',
         {'default': 120, 'min': 0, 'max': 400, 'help': "Days of your teams' results to fetch from ESPN, slowly; 0 = only what the board sees"}),
    ]),
    ('Darts', [
        (('proDarts', 'enabled'), "Last night's darts", 'bool',
         {'default': False, 'help': "The PDC's results the morning after: flags, set by set, and the world rankings"}),
        (('proDarts', 'key'), 'Your Darts API key', 'text',
         {'help': 'Free, with no card. Sign in there with Google, copy your key and paste it here',
          'link': ['Get your free key', 'https://dartsapi.com/free-api-key']}),
        (('proDarts', 'player'), 'Your player', 'text',
         {'help': 'A surname, e.g. Hart. Their match comes first, and they\'re in yellow in the rankings'}),
    ]),
    ('Around the house', [
        (('weatherWarnings', 'enabled'), 'Weather warnings and floods', 'bool',
         {'default': False, 'help': 'UK: Met Office warnings and Environment Agency flood warnings near the board'}),
        (('weatherWarnings', 'region'), 'Warnings region', 'select',
         {'options': [['auto', 'From the weather board\'s place']] + [[k, v] for k, v in WX_REGIONS.items()],
          'default': 'auto', 'help': 'The Met Office region for the warnings'}),
        (('weatherWarnings', 'county'), 'Only warnings for', 'text',
         {'help': 'A county or area as the Met Office names it, e.g. Northamptonshire (blank = the whole region)'}),
        (('weatherWarnings', 'floods'), 'Flood warnings (England)', 'bool',
         {'default': True, 'help': 'Environment Agency flood warnings and alerts near the board'}),
        (('weatherWarnings', 'floodRadius'), 'Floods within (km)', 'int',
         {'default': 10, 'min': 2, 'max': 40, 'help': "From the weather board's place"}),
        (('rainRadar', 'enabled'), 'Rain radar', 'bool',
         {'default': False, 'help': "UK: the last hour's rain near you, and when it arrives or stops"}),
        (('rainRadar', 'headsUp'), "Say so when it's half an hour away", 'bool',
         {'default': True, 'help': "Once, straight after the board that's on. Never during your game"}),
        (('rainRadar', 'ground'), 'Rain at the ground', 'bool',
         {'default': True, 'help': 'In the two hours before your game, when it might be wet'}),
        (('onCall', 'words'), 'On a call: what it says', 'text',
         {'default': 'On a call', 'help': 'Up to 28 letters. Start it from Home, On a call'}),
        (('onCall', 'meetings'), 'On a call: come on for meetings', 'bool',
         {'default': False, 'help': "When the calendars on your Calendar board say you're busy"}),
        (('onCall', 'calendars'), 'On a call: only these calendars', 'list',
         {'help': 'Their names on your Calendar board. Empty = all of them'}),
        (('onCall', 'comeIn'), 'On a call: green light afterwards', 'bool',
         {'default': True, 'help': 'COME IN, for a minute'}),
        (('onCall', 'holdGoals'), "On a call: hold goals until you're done", 'bool',
         {'default': True, 'help': 'They show once, when you finish'}),
        (('quietScenes', 'show'), "Scenes when nothing's on", 'select',
         {'options': [['evening', 'Now and then, then more later on'], ['now', 'Just now and then'], ['off', 'Off']], 'default': 'evening',
          'help': 'Between your boards. A game always ends them. Put one up yourself from Home, Scenes'}),
        (('quietScenes', 'from'), 'Scenes from', 'text', {'default': '19:00', 'help': 'e.g. 19:00'}),
        (('quietScenes', 'late'), 'Most of the evening from', 'text',
         {'default': '21:30', 'help': "e.g. 21:30. Two minutes each, with the clock and Coming up in between"}),
        (('quietScenes', 'every'), 'A scene at most every', 'duration', {'default': '10m', 'help': 'Before then'}),
        (('quietScenes', 'scenes'), 'Which scenes', 'list',
         {'help': 'ground, fire, window, aquarium, aurora. Empty = all of them. Easier to tick on Home, Scenes'}),
        (('onThisDay', 'enabled'), 'On this day in sport', 'bool',
         {'default': False, 'help': 'A sporting moment and a birthday from Wikipedia, between boards'}),
        (('onThisDay', 'every'), 'On this day at most every', 'duration',
         {'default': '3h', 'help': 'Between 08:30 and 22:00'}),
        (('bigEvents', 'enabled'), 'Big events ahead', 'bool',
         {'default': False, 'help': 'Countdowns to the big days in the sports on your boards, between boards'}),
        (('bigEvents', 'every'), 'Big events at most every', 'duration',
         {'default': '3h', 'help': 'Between 08:30 and 22:00'}),
    ]),
    ('Prediction league', [
        (('predictions', 'enabled'), 'Prediction league', 'bool',
         {'default': False, 'help': "Everyone at home predicts your teams' games on their phones; a season table"}),
        (('predictions', 'teams'), 'Teams that count', 'list',
         {'help': 'Empty = your teams. Add England, say, to count their games too'}),
    ]),
    ('While You Were Out', [
        (('whileOut', 'enabled'), 'While You Were Out', 'bool',
         {'default': True, 'help': 'What you missed, when your phone says you are home'}),
        (('whileOut', 'minAway'), 'Only after being out for', 'duration',
         {'default': '30m', 'help': 'Shorter trips get no recap (10 minutes at least)'}),
        (('whileOut', 'nothingMissed'), 'When nothing happened', 'select',
         {'options': [['one', 'One NOTHING MISSED frame'], ['none', 'Show nothing']], 'default': 'one'}),
        (('whileOut', 'morningAfter'), 'The morning after a big win', 'bool',
         {'default': True, 'help': 'Score, what it means and one fact, after Night, before 11:00'}),
    ]),
    ('Ticker, line-ups and TV', [
        (('matchDetail', 'enabled'), 'Match events during their games', 'bool',
         {'default': True}),
        (('matchDetail', 'feed'), 'Show the events as', 'select',
         {'options': [['pages', 'Still pages (newest first)'], ['scroll', 'The scrolling ticker']], 'default': 'pages',
          'help': 'Still pages: the last three events, nothing moves. The ticker scrolls everything past'}),
        (('matchDetail', 'lineups'), 'Line-ups on match day', 'bool',
         {'default': True}),
        (('matchDetail', 'lineupSubs'), 'Include the subs / bench', 'bool',
         {'default': False}),
        (('matchDetail', 'tickerDelay'), 'Ticker scroll speed', 'duration',
         {'help': 'lower = faster (the scrolling ticker only)', 'default': '30ms'}),
        (('matchDetail', 'tv', 'prem'), 'TV channel - Premiership rugby', 'text',
         {}),
        (('matchDetail', 'tv', 'championscup'), 'TV channel - Champions Cup', 'text',
         {}),
        (('matchDetail', 'tv', 'epl'), 'TV channel - Premier League', 'text',
         {'help': 'Changes week to week'}),
        (('matchDetail', 'tv', 'ucl'), 'TV channel - Champions League', 'text',
         {}),
        (('matchDetail', 'tv', 'facup'), 'TV channel - FA Cup', 'text',
         {}),
        (('matchDetail', 'tv', 'eflcup'), 'TV channel - Carabao Cup', 'text',
         {}),
    ]),
    ('Your panel', [
        (('display', 'rows'), 'Panel height (LEDs per panel)', 'int',
         {'min': 16, 'max': 64, 'default': 32,
          'help': 'Run setup again sets the panel up for you. The board restarts to apply panel changes'}),
        (('display', 'cols'), 'Panel width (LEDs per panel)', 'int', {'min': 16, 'max': 256, 'default': 64}),
        (('display', 'chainLength'), 'Panels in the chain', 'int', {'min': 1, 'max': 12, 'default': 1}),
        (('display', 'parallel'), 'Parallel chains', 'int', {'min': 1, 'max': 3, 'default': 1,
                                                            'help': 'Only with an adapter that has more than one output'}),
        (('display', 'pixelMapperConfig'), 'Pixel mapper', 'text',
         {'help': 'e.g. U-mapper (a chain folded into two rows), Rotate:180; several with ;'}),
        (('display', 'hardwareMapping'), 'Adapter wiring', 'select',
         {'options': [['adafruit-hat', 'Adafruit HAT or Bonnet'], ['adafruit-hat-pwm', 'Adafruit HAT, PWM jumper'],
                      ['regular', 'Wired straight / generic'], ['regular-pi1', 'Pi 1 wired straight']],
          'default': 'adafruit-hat'}),
        (('display', 'companion'), 'Bigger panels: the extra space', 'select',
         {'options': [['auto', 'Automatic'], ['live', 'Live scores first'], ['clock', 'Clock first'],
                      ['fixtures', 'Next games first'], ['off', 'Nothing']], 'default': 'auto',
          'help': 'Panels bigger than 128x32 only: live scores, the clock or your next games beside the boards. '
                  'The board restarts'}),
        (('display', 'tallLayouts'), 'Bigger panels: full-height designs', 'bool',
         {'default': True, 'help': 'On 128x64: the table, matches, your live game, the clock and the countdown '
                                   'use the whole panel'}),
        (('display', 'companionSide'), 'Bigger panels: boards go', 'select',
         {'options': [['after', 'Top left'], ['before', 'Bottom right']], 'default': 'after'}),
        (('display', 'pitchMm'), 'Panel pitch (mm between LEDs)', 'float',
         {'min': 1.5, 'max': 10, 'default': 4, 'help': 'A 64x32 panel 256 mm wide = 4; 192 mm = 3'}),
    ]),
    ('Look', [
        (('display', 'boardStyle'), 'Board style', 'select',
         {'options': [['floodlight', 'Floodlight'], ['classic', 'Classic (the original 2026 look)']], 'default': 'floodlight', 'help': 'Floodlight is the current design; Classic is the original'}),
        (('display', 'retroLook'), 'Retro look', 'select',
         {'options': [['none', 'Off'], ['teletext', 'Teletext'], ['amber', 'Amber dot-matrix'], ['splitflap', 'Split-flap']],
          'default': 'none', 'help': 'The whole board in a retro look, on the Floodlight layouts. Celebrations, '
                                     'your GIFs and Spotify stay in full colour'}),
        (('display', 'mascot'), "The board's mascot", 'select',
         {'options': [['none', 'None'], ['fox', 'Fox'], ['owl', 'Owl'], ['dog', 'Dog'], ['robot', 'Robot']], 'default': 'none',
          'help': "Lives on the clock, the weather and Coming up, in your team's colours. Its mood follows your results"}),
        (('halfTimeBoard',), 'Half-time and full-time boards', 'bool',
         {'default': False, 'help': 'The other half-time scores in your leagues, slotted in by hand, and the '
                                    'full-time scores when a round of games has finished'}),
        (('fontSet',), 'Lettering', 'select',
         {'options': [['brochure', 'A - Brochure'], ['arcade', 'B - Arcade'], ['silkscreen', 'C - Screen'], ['classic', 'D - Classic LED']], 'default': 'brochure', 'help': 'Shows on the panel after the current board'}),
        (('crestStyle',), 'Club crests', 'select',
         {'options': [['smooth', 'Smooth (soft shrink)'], ['sharp', 'Sharp (less blur, hard edge)'], ['crisp', 'Pixel art (solid colours)']], 'default': 'smooth', 'help': 'Or choose per club on the Crests page'}),
        (('dateFormat',), 'Dates', 'select',
         {'options': [['auto', 'Automatic (from where you are)'], ['uk', 'UK: Sat 24 Oct, 24/10'], ['us', 'US: Sat Oct 24, 10/24']], 'default': 'auto', 'help': 'Automatic is US-style for a place in the US, UK-style anywhere else or with no place set'}),
        (('smallCrests',), 'Small crests (16 dots and under)', 'select',
         {'options': [['badge', 'Badges in club colours'], ['crest', 'The crest, shrunk']], 'default': 'badge', 'help': 'Split screen, corner badge and one-panel boards'}),
        (('matchDayColours',), "Your club's colours on match day", 'bool',
         {'default': True, 'help': 'The Rail and page marks in your team\'s colour on the day it plays'}),
        (('display', 'motion'), 'Crest spins and score glints', 'bool',
         {'default': False, 'help': "Your live card: the crests spin in at kick-off; on a goal the scorer's crest "
                                    "spins and a glint runs across the score"}),
        (('display', 'colourBlind'), 'Colour-blind mode', 'bool',
         {'default': False, 'help': 'Blue instead of green for wins and good news, shapes on the form pips, and '
                                    'red v green shirts told apart'}),
        (('display', 'idents'), 'Station idents (on the hour)', 'bool',
         {'default': False, 'help': 'A few seconds of FLOODLIGHT on the hour, by day; never during your game'}),
        (('seasonal', 'snow'), 'Snow in December', 'bool',
         {'default': True, 'help': 'On the clock, the weather and Coming up, 1 December to 6 January'}),
        (('seasonal', 'newYear'), "New Year's Eve countdown and fireworks", 'bool',
         {'default': True, 'help': 'From 30 seconds before midnight on 31 December'}),
    ]),
    ('Panel refresh', [
        (('display', 'panelMode'), 'Panel refresh', 'select',
         {'options': [['standard', 'Standard (most colour shades)'], ['steady', 'Steady (less flicker)'], ['photo', 'Phone photos (fastest refresh, no camera bands)'], ['custom', 'Custom (the settings below)']], 'default': 'standard', 'help': 'The board restarts to apply it'}),
        (('display', 'pwmBits'), 'Custom: PWM bits (1-11)', 'int',
         {'min': 1, 'max': 11, 'default': 11, 'help': 'Lower = faster refresh, fewer shades'}),
        (('display', 'pwmLsbNanoseconds'), 'Custom: PWM time (ns)', 'int',
         {'min': 50, 'max': 300, 'default': 130, 'help': 'Lower = faster, but can ghost'}),
        (('display', 'pwmDitherBits'), 'Custom: dither bits (0-2)', 'int',
         {'min': 0, 'max': 2, 'default': 0}),
        (('display', 'limitRefreshRateHz'), 'Refresh rate cap (Hz, 0 = none)', 'int',
         {'min': 0, 'max': 1000, 'default': 0, 'help': 'A cap a bit under the normal rate keeps it steady'}),
        (('display', 'gpioSlowdown'), 'GPIO slowdown (Pi 4: 4)', 'int',
         {'min': 0, 'max': 5, 'default': 4}),
    ]),
    ('Calibration', [
        (('display', 'gamma'), 'Colour gamma', 'float',
         {'min': 0.8, 'max': 2.8, 'default': 1.0, 'help': 'Move it until the grey steps look evenly spaced and the darkest is just visible'}),
        (('display', 'redLevel'), 'Red level %', 'int',
         {'min': 30, 'max': 100, 'default': 100}),
        (('display', 'greenLevel'), 'Green level %', 'int',
         {'min': 30, 'max': 100, 'default': 100}),
        (('display', 'blueLevel'), 'Blue level %', 'int',
         {'min': 30, 'max': 100, 'default': 100}),
    ]),
]

# A line under each section's title on the Settings page
SECTION_NOTES = {
    "Your teams": "Picked out everywhere: tables, scores, celebrations, the Director",
    "Brightness and night": "How bright, and when it dims",
    "What's shown and how often": "The rotation: what comes round, how often, and for how long",
    "Scores and tables": "The league boards",
    "Your teams' live games": "When your team is playing",
    "Celebrations and alerts": "Your teams' scores, other games' scores, your rivals' bad news",
    "Match day": "The show around your teams' games",
    "Smart features": "The Director, big days and the Almanac",
    "Darts": "The PDC's results, the morning after",
    "Ticker, line-ups and TV": "During and before your teams' games",
    "Look": "The style of every board, its lettering and the crests",
    "Calibration": "Colour correction for this panel",
    "Your panel": "Its size and how it's wired; the board restarts to apply these",
    "Panel refresh": "How the panel is driven - rarely needed",
}

# One line under each setting saying what it does (brief 8.1, step 3). A setting's own 'help' wins.
EFFECTS = {
    "display.brightness": "How bright by day. Home's slider changes it until the next day/night switch",
    "display.nightBrightness": "How bright between night starts and night ends",
    "ember.brightness": "5-15 is a glow in a dark room",
    "smartRotation": "Skip leagues with no games on, so there aren't any NO GAMES cards",
    "rotation.newsEvery": "1 = every time round",
    "rotation.tablesEvery": "1 = every time round. Your team's table still shows after its games",
    "rotation.fplWeekends": "And midweek while a gameweek is being played",
    "rotation.fplLeaguesTakeTurns": "One mini-league each time round, not all of them",
    "rotation.stocksMarketHours": "When the markets are moving",
    "transitions": "A band of light sweeps across between boards. Off = a straight cut",
    "messageTime": "For a message sent from Home or a Shortcut without a time of its own",
    "sportsDefaults.layout": "Pinned: each game slides in and holds still. Classic: games scroll across",
    "sportsDefaults.scrollPause": "Each game, table page or card in the pinned layout",
    "sportsDefaults.boardDelay": "When games are shown one at a time rather than scrolled",
    "sportsDefaults.previousDays": "1 = yesterday and today",
    "sportsDefaults.advanceDays": "How far ahead the fixtures go",
    "sportsDefaults.showRecord": "Each team's last results in coloured W D L before kick-off",
    "sportsDefaults.headlines.enabled": "ESPN headlines after each league's games. A league board can turn its own off",
    "sportsDefaults.favoriteSticky": "While one of your teams plays, the board stays on their game",
    "sportsDefaults.stickyBreak": "The second choice gives your boards a turn each, one a break, 20 seconds at most",
    "sportsDefaults.hideFavoriteScore": "Always ?-? for your teams. For one game, use Spoilers or Recording on Home",
    "spoilerTime": "How long the Spoilers key on Home hides your teams' scores",
    "celebrations.enabled": "A try dive or a goal in the net when your team scores",
    "celebrations.opposition": "With the new score, when the other side scores against you",
    "celebrations.wins": "At full time, when your team wins",
    "celebrations.replayBanner": "The scorer and the minute big, then the new score",
    "celebrations.missedConversions": "Rugby: the ball drifts wide a couple of minutes after an unconverted try",
    "alerts.enabled": "A slim banner over whatever is showing when someone scores in other games",
    "alerts.time": "Long banners scroll",
    "alerts.position": "Top or bottom of the panel",
    "alerts.rugbyKicks": "Not just tries",
    "alerts.rugbyConversions": "A banner of its own for each conversion",
    "alerts.fullTime": "Every final score in the chosen leagues",
    "matchDay.enabled": "Kick-off clock, match card, form, line-ups and the full-time report",
    "matchDay.startBefore": "How long before kick-off the show takes over",
    "matchDay.keepAfter": "The report, form and table after the final whistle",
    "matchDay.sharePanel": "Share: your boards carry on, with a visit every few minutes",
    "matchDay.tellOnce": "Once: a story, then your boards. Keep going: round and round",
    "matchDay.highlights": "Your day's goals, once, before bed",
    "matchDay.highlightsAt": "e.g. 22:30",
    "whileOut.nothingMissed": "A trip with nothing to tell: one frame saying so, or nothing at all",
    "matchDay.autoMode": "Match day mode from the show's start until 20 minutes after full time; never over Night or a mode you picked",
    "matchDay.cardTime": "Each card of the show",
    "matchDay.groundWeather": "A forecast for the ground at kick-off",
    "matchDay.liveCard": "Both crests, the score, the minute and any cards",
    "matchDay.liveCardTime": "Each time round",
    "matchDay.statsCard": "Possession, shots and cards; for rugby, tries, kicks and cards",
    "matchDay.sinBin": "A 10-minute countdown for each yellow card",
    "matchDetail.enabled": "Every score, kick and card with the player and the minute",
    "matchDetail.lineups": "Both line-ups in formation, once ESPN has them",
    "matchDetail.lineupSubs": "The bench and replacements too",
    "matchDetail.tv.*": "Shown on match cards, e.g. TNT SPORTS. Leave empty if it varies",
    "display.cols": "LEDs side to side on one panel, usually 64",
    "display.chainLength": "Panels connected one after another, e.g. 2 side by side",
    "display.hardwareMapping": "How the panel is wired to the Pi",
    "display.companionSide": "Where the boards sit on a bigger panel",
    "display.pwmDitherBits": "Custom only: recovers shades lost to fewer PWM bits",
    "display.gpioSlowdown": "Try 3 or 5 if the picture is glitchy, garbled or blank",
    "display.redLevel": "Lower a colour if white looks tinted",
    "display.greenLevel": "Lower a colour if white looks tinted",
    "display.blueLevel": "Lower a colour if white looks tinted",
}
BOARD_EFFECTS = {
    "league:standings.view": "Glance (the Ladder, or the top and your team), the full table, or both",
    "league:seasonAfter": "How long the final table stays after the last match",
    "countdown:style": "Crests with days to go and a ticking kick-off clock, or text only",
    "leaderboard:layout": "A paged table (golf), a timing tower (F1), or the classic scroll",
    "countdown:boardDelay": "Time on screen",
    "clock:boardDelay": "Time on screen",
}

# The eight Setup groups (brief 7.1 / 8.1 step 3), in the order the page lists them. `sections` are SECTIONS
# titles; the rest of a group (the board list, the Modes and TV Sync editors, the preview) is drawn by the page.
GROUPS = [
    {"id": "teams", "name": "Teams", "sections": ["Your teams"], "guide": "sec-your-teams",
     "help": ["Every team the board follows. Clubs and national teams are yours: picked out in tables and scores, "
              "with celebrations, the match-day show and the Director's extra time. Switch a feature off for one "
              "team only.", "Rivals get Rival watch and derby days; golfers are picked out on the golf boards."]},
    {"id": "boards", "name": "Boards and rotation", "sections": ["What's shown and how often", "Scores and tables",
                                                                  "Smart features", "Darts", "Around the house"], "guide": "sec-what-s-shown-and-how-often",
     "help": ["Smart rotation skips leagues with nothing on. The weather board comes in only when it matters: the "
              "clock shows the weather, the full board for rain, wind, frost or heat.",
              "Your boards are listed in the order they come round. Open one for its own options; add, copy, move "
              "or remove boards there too."]},
    {"id": "modes", "name": "Modes", "sections": [], "guide": "t-profiles",
     "help": ["A mode changes what the board does for a while without touching your settings: Match day, Work, "
              "Watch party, Night, or one of your own. Switch on Home: until the schedule changes or your next game, for 3 hours or until "
              "morning.", "A schedule switches them by itself. Your team's live game still takes over in any mode."]},
    {"id": "tv", "name": "TV Sync", "sections": [], "guide": "t-tvsync",
     "help": ["Streams, and to a lesser extent Sky, show the match later than ESPN reports it, so the board could tell "
              "you about a try before you see it. TV Sync holds your games back to match your TV.",
              "Pick what you watch on. During a game, tap Just saw it on Home the moment you see a score, and the "
              "board learns your delay, competition by competition."]},
    {"id": "look", "name": "Panel look", "sections": ["Look", "Calibration"], "guide": "sec-calibration",
     "help": ["Tap Show grey steps, then move Gamma until the grey steps look evenly spaced and the darkest is just "
              "visible. Lower Red, Green or Blue until white looks white.",
              "The preview uses the same numbers, so you see the change as you drag; the panel takes it when you "
              "let go."]},
    {"id": "match", "name": "Match day and alerts", "sections": ["Your teams' live games", "Match day",
                                                                  "Celebrations and alerts", "Prediction league",
                                                                  "Ticker, line-ups and TV"],
     "guide": "sec-match-day",
     "help": ["For each team with a countdown board, the match-day show takes over before kick-off: the kick-off "
              "clock, the match card with ground, competition and TV channel, then form and the table.",
              "Celebrations, the scorer banner, banners from other games and Rival watch are set here too."]},
    {"id": "night", "name": "Night and power", "sections": ["Brightness and night"], "guide": "sec-brightness-and-night",
     "help": ["Night is the times you set, or 30 minutes after sunset until sunrise, using the weather board's "
              "location.", "Ember clock after midnight: just a dim clock until morning, unless your team is playing. "
              "Brightness right now and Screen off are on Home."]},
    {"id": "phones", "name": "Phones", "sections": ["While You Were Out"], "guide": "t-whileout",
     "help": ["Your phone tells the board when you get home: an automation on the phone sends one request when it "
              "joins your Wi-Fi (and one when it leaves). The board then shows what you missed.",
              "Android: MacroDroid. iPhone: Shortcuts (iOS 17 or later). Give each phone its own name, and use "
              "Test arrival to see the recap now."]},
    {"id": "adv", "name": "Advanced", "sections": ["Your panel", "Panel refresh"], "guide": "t-pin",
     "help": ["A control-page PIN of 4 to 8 digits is asked for once on each phone or computer, then remembered. It "
              "keeps visitors on your Wi-Fi out.", "It doesn't make the page safe on the internet: for that, use "
              "Tailscale, never port-forwarding.",
              "Wi-Fi is here too: the networks the board knows, and what it does at a friend's house."]},
]


def effect(path: Sequence, extra: dict) -> str:
    """The one line under a setting: its own help, or the line above."""
    if extra.get("help"):
        return extra["help"]
    key = ".".join(str(p) for p in path)
    return EFFECTS.get(key) or EFFECTS.get(".".join(str(p) for p in path[:-1]) + ".*", "")


def board_effect(kind: str, path: Sequence, extra: dict) -> str:
    if extra.get("help"):
        return extra["help"]
    key = kind + ":" + ".".join(str(p) for p in path)
    if key in BOARD_EFFECTS:
        return BOARD_EFFECTS[key]
    from . import guide
    import re
    h = guide.board_help(kind, path) or ""
    first = re.split(r"(?<=[.!?])\s", re.sub(r"[*`]", "", h).strip(), 1)[0].rstrip(".")
    return first if first and not first.startswith("-") and len(first) <= 110 else ""

# who's driving in 2027 (F1DB, 30 Dec 2026); the pack's art/f1history.json has the same names
F1_DRIVERS = ("Albon", "Alonso", "Antonelli", "Bearman", "Bortoleto", "Bottas", "Camara", "Colapinto", "Gasly", "Hadjar", "Hamilton", "Hulkenberg", "Lawson",
              "Leclerc", "Lindblad", "Norris", "Perez", "Piastri", "Russell", "Sainz", "Stroll", "Verstappen")

BOARD_FIELDS: Dict[str, list] = {
    "league": [
        ("scrollDelay", "Scroll speed", "duration", {"help": SPEED}),
        ("previousDays", "Results: days back", "int", {"min": 0, "max": 14}),
        ("advanceDays", "Fixtures: days ahead", "int", {"min": 0, "max": 14}),
        ("showNotScheduled", "Show a 'no games' card", "bool", {}),
        (("headlines", "enabled"), "News headlines", "bool", {}),
        (("standings", "enabled"), "League table", "bool", {}),
        (("standings", "view"), "Table view", "select",
         {"options": [["auto", "Glance, then the full table"], ["glance", "Glance only (Ladder or top + your team)"],
                      ["full", "Full table only"]], "default": "auto"}),
        (("standings", "asItStands"), "As It Stands (live table)", "bool",
         {"default": True, "help": "The table moves live during a round"}),
        (("standings", "whatYouNeed"), "What You Need card", "bool",
         {"default": True, "help": "Your team's place and gaps, e.g. 1 PT OFF TOP"}),
        ("topScorers", "Top scorers", "bool",
         {"default": True, "sports": ["soccer"],
          "help": "With the table: the Golden Boot race and the top six, your team's players in yellow"}),
        ("seasonOnly", "Only around the tournament", "bool",
         {"help": "Shown from shortly before the first match until a week after the last"}),
        ("seasonBefore", "...starting this long before", "duration", {"default": "14d", "help": "e.g. 14d"}),
        ("seasonAfter", "...until this long after", "duration", {"default": "7d"}),
    ],
    "countdown": [
        ("team", "Team", "text", {}),
        ("style", "Style", "select", {"options": [["crests", "Crests, days to go / kick-off clock"],
                                                  ["classic", "Classic"]], "default": "classic"}),
        ("lookAheadDays", "Look ahead (days)", "int", {"min": 1, "max": 60, "default": 14}),
        ("boardDelay", "Time on screen", "duration", {"default": "10s"}),
    ],
    "leaderboard": [
        ("layout", "Layout", "select", {"options": [["table", "Logo card, then a paged table"],
                                                    ["tower", "Logo card, then a timing tower (F1)"],
                                                    ["classic", "Classic scroll"]], "default": "classic"}),
        ("scrollDelay", "Scroll speed", "duration", {"help": SPEED, "default": "50ms"}),
        ("driverTeams", "F1: drivers' teams", "list",
         {"help": "Only for a driver who has changed team, e.g. Herta = Cadillac (the 2026 grid is built in)"}),
    ("weekendCard", "F1: weekend card", "bool",
     {"default": True, "help": "Race weekends: session times, the grid and the standings before the tower. Data provided by jolpica-f1 API"}),
    ("tyreStints", "F1: tyres after the race", "bool",
     {"default": True, "help": "On the weekend card: the winner's strategy and every driver's tyre stints. Tyre data from OpenF1"}),
    ("raceStory", "F1: how it was won", "bool",
     {"default": True, "help": "After the race, until the day after: the top eight lap by lap, who led, the winning pass, the fastest lap"}),
    ("raceWeek", "F1: race week", "bool",
     {"default": True, "help": "Premium: from the Monday, a lap of the circuit, past winners and where they started"}),
    ("driver", "F1: your driver", "select",
     {"options": [["", "None"]] + [[k.lower(), k] for k in F1_DRIVERS], "default": "", "help": "Premium: in race week, how they've done at the circuit"}),
    ],
    "tennis": [
        ("tours", "Tours", "list", {"help": "atp, wta (the Grand Slams are on both)"}),
        ("majorsOnly", "Grand Slams only", "bool",
         {"default": True, "help": "Off: every tournament on the tours (your players are always shown)"}),
        ("players", "Your players", "list", {"help": "Surnames, e.g. Draper, Raducanu: shown first, at any tournament"}),
        ("liveMatches", "Live matches", "int", {"min": 1, "max": 8, "default": 4}),
        ("results", "Results", "int", {"min": 0, "max": 8, "default": 4, "help": "The day's results after the live ones"}),
        ("pageDelay", "Time on each match", "duration", {"default": "5s"}),
    ],
    "cricket": [
        ("england", "England men", "bool", {"default": True}),
        ("englandWomen", "England women", "bool", {"default": True}),
        ("county", "Your county", "select", {"options": [["", "None"]] + [[k, k] for k in COUNTIES], "default": "",
                                             "help": "The men's side. Its women's side: add Surrey Women, say, under Other teams"}),
        ("teams", "Other teams", "list", {"help": "Any team ESPN covers, by its full name, e.g. Trent Rockets, Australia"}),
        ("oldScoreboard", "The old scoreboard", "bool", {"default": True, "help": "After the live scores: white numbers on black tins, turning over"}),
        ("moments", "Wickets, fifties, hundreds and wins", "bool", {"default": True, "help": "Premium: over whatever's on, when they happen"}),
        ("boundaries", "Fours and sixes", "bool", {"default": True, "help": "Premium: your team's, in T20s and the Hundred"}),
        ("matchPages", "Test match pages", "bool", {"default": True, "help": "Premium: the series, the day over by over, lunch, tea, stumps and rain"}),
        ("history", "What happened last time", "bool", {"default": True, "help": "Premium: before a Test, how your side's done at the ground, a big innings there, and records in reach"}),
        ("pageDelay", "Time on the live scores", "duration", {"default": "10s"}),
    ],
    "calendar": [
        ("calendars", "Your calendars", "list",
         {"help": "Name = private iCal link, e.g. Family = https://calendar.google.com/...basic.ics. Google: "
                  "Settings, your calendar, Integrate calendar, Secret address in iCal format. Keep the link private"}),
        ("days", "Days shown", "select", {"options": [["1", "Today"], ["2", "Today and tomorrow"]], "default": "2"}),
        ("busyOnly", "Just say BUSY", "bool", {"default": False, "help": "Hide every event's name on the panel"}),
        ("reminder", "Reminder (minutes before)", "int",
         {"min": 0, "max": 240, "default": 30, "help": "A banner before each timed event. 0 = no reminders"}),
        ("pageDelay", "Time on each page", "duration", {"default": "6s"}),
    ],
    "fights": [
        ("daysAhead", "Show from ... days before", "int", {"min": 1, "max": 14, "default": 5,
                                                          "help": "The card shows this many days before fight night"}),
        ("pageDelay", "Time on each card", "duration", {"default": "5s"}),
        ("liveTime", "Time on the live round", "duration", {"default": "15s"}),
    ],
    "clock": [
        ("style", "Style", "select", {"options": [["nextUp", "Clock + next fixtures"], ["classic", "Big clock"]],
                                      "default": "classic"}),
        ("boardDelay", "Time on screen", "duration", {"default": "10s"}),
        ("enable24Hour", "24-hour clock", "bool", {"default": True}),
    ],
    "text": [
        ("text", "Message", "text", {"help": "| starts the second line"}),
        ("style", "Style", "select", {"options": [["static", "Two still lines with sparkles"],
                                                  ["classic", "Scrolling"]], "default": "classic"}),
        ("scrollDelay", "Scroll speed", "duration", {"help": SPEED, "default": "50ms"}),
    ],
    "weather": [
        ("label", "Place name shown", "text", {}),
        ("currentStyle", "Now", "select", {"options": [["big", "Big icon and temperature"], ["classic", "Classic"]],
                                           "default": "classic"}),
        ("animatedIcons", "Moving weather icons", "bool", {"default": False}),
        ("boardDelay", "Time on screen", "duration", {"default": "10s"}),
        ("dailyNumber", "Days of forecast", "int", {"min": 1, "max": 7, "default": 3}),
        ("metricUnits", "Celsius / mph", "bool", {"default": True}),
    ],
    "stocks": [
        ("symbols", "Symbols", "list", {"help": "e.g. FTSE, S&P500, AAPL"}),
        ("layout", "Layout", "select", {"options": [["cards", "One index per screen"], ["classic", "Classic"]],
                                        "default": "classic"}),
        ("scrollPause", "Hold each index for", "duration", {"default": "2.5s"}),
        ("scrollDelay", "Scroll speed", "duration", {"help": SPEED, "default": "50ms"}),
    ],
    "fixtures": [
        ("days", "Days ahead to list", "int", {"min": 1, "max": 21, "default": 7}),
        ("pageDelay", "Time on each page of fixtures", "duration", {"default": "4s"}),
        ("matchReport", "Full-time card for today's results", "bool", {"default": True}),
        ("reportDelay", "Time on the full-time card", "duration", {"default": "6s"}),
    ],
    "spotify": [
        ("boardDelay", "Time on screen", "duration", {"default": "5s", "help": "Longer if the title needs to scroll"}),
        ("trackPause", "Pause before a long title scrolls", "duration", {"default": "2s"}),
        ("layout", "Layout", "select", {"options": [["art", "Cover art"], ["classic", "Classic"]],
                                        "default": "classic"}),
        ("showBetween", "Show between boards while playing", "bool", {"default": False}),
    ],
    "fpl": [
        ("layout", "Layout", "select", {"options": [["split", "Gameweek + league, then team on the pitch"],
                                                    ["classic", "Classic"]], "default": "classic"}),
        ("gameweek", "Gameweek", "select", {"options": [["latest", "Latest (live)"], ["previous", "Previous"]],
                                             "default": "latest"}),
        ("scrollDelay", "Team scroll speed", "duration", {"help": SPEED, "default": "50ms"}),
        ("tableScrollDelay", "Table scroll speed", "duration", {"help": SPEED, "default": "80ms"}),
        ("limitRows", "Table rows (0 = all)", "int", {"min": 0, "max": 100, "default": 0}),
        ("liveAlerts", "Points banners in a live gameweek", "bool",
         {"default": True, "help": "FPL +6 SALAH (C) as your players score, checked every minute"}),
    ],
    "gifs": [
        ("every", "Play after every ... boards", "int", {"min": 1, "max": 10, "default": 1}),
        ("fit", "Fit", "select", {"options": [["contain", "Whole picture"], ["fill", "Fill the panel"]],
                                  "default": "contain"}),
        ("minLength", "Shortest play", "duration", {"default": "4s"}),
        ("maxLength", "Longest play", "duration", {"default": "10s"}),
    ],
}

_lock = threading.Lock()


def _path(p) -> tuple:
    return p if isinstance(p, tuple) else (p,)


def board_title(b: dict) -> str:
    if b.get("name"):
        return str(b["name"])
    kind = str(b.get("type", "")).lower()
    if kind == "league":
        lg = LEAGUES.get(str(b.get("league", "")).lower())
        return lg.name if lg else str(b.get("league") or b.get("espnLeague") or "League")
    if kind == "leaderboard":
        key = str(b.get("league", "")).lower()
        from .leagues import LEADERBOARDS
        named = {"pga": "PGA Tour golf", "liv": "LIV golf", "f1": "Formula 1"}
        return named.get(key) or (LEADERBOARDS[key].name if key in LEADERBOARDS else str(b.get("league")))
    if kind == "countdown":
        return "%s countdown" % (b.get("team") or "Match")
    if kind == "fights":
        return "Fight night (UFC)"
    if kind == "tennis":
        return "Tennis"
    if kind == "cricket":
        return "Cricket"
    if kind == "calendar":
        return "Your calendar"
    return {"fpl": "Fantasy Premier League", "gifs": "Your GIFs", "text": "Message", "spotify": "Spotify",
            "weather": "Weather", "stocks": "Stocks", "clock": "Clock",
            "fixtures": "Coming up"}.get(kind, kind.title())


# settings that belong to the premium pack (path prefix -> premium.FEATURES key): Setup marks them, and
# without the pack they're shown greyed with "Premium"
PREMIUM_PATHS = {
    "occasions": "occasion", "alerts.rivals": "occasion", "sixNationsTeam": "sixnations", "worldCupTeam": "sixnations",
    "golfPlayers": "golf", "director": "director", "programme": "programme", "whileOut": "programme",
    "matchDay.walkOut": "programme", "almanac": "almanac", "predictions": "party", "party": "party",
    "matchDay.statsCard": "pulse", "matchDay.pulse": "pulse", "matchDay.pulseCaptions": "pulse",
    "matchDay.whatItMeans": "matchday", "display.companion": "panels", "display.companionSide": "panels",
    "display.tallLayouts": "panels", "profiles": "profiles", "tvSync": "tvsync",
    "celebrations.replayBanner": "celebrations", "celebrations.scale": "celebrations",
    "celebrations.helmets": "celebrations",
    "matchDay.startBefore": "matchday", "matchDay.keepAfter": "matchday", "matchDay.autoMode": "matchday",
    "matchDay.sharePanel": "arc", "matchDay.tellOnce": "arc", "matchDay.highlights": "arc", "matchDay.highlightsAt": "arc",
    "matchDay.cardTime": "matchday", "matchDay.groundWeather": "matchday", "matchDay.otherBoards": "matchday",
    "display.retroLook": "retro", "halfTimeBoard": "retro", "display.idents": "idents",
    "matchDay.goalReplay": "goalreplay", "matchDay.shotMap": "goalreplay", "matchDay.pixelKits": "goalreplay",
    "matchDay.kickersTee": "matchextras", "matchDay.taleOfTheTape": "matchextras", "matchDay.clinched": "matchextras",
    "matchDay.varScreen": "matchextras", "matchDay.stadium": "theatre", "matchDay.duel": "theatre",
    "matchDay.playerCards": "theatre", "matchDay.weatherEffects": "theatre", "matchDay.bigMoments": "theatre",
    "matchDay.titleRace": "seasonstory", "matchDay.finalDay": "seasonstory", "matchDay.recordWatch": "seasonstory",
    "matchDay.rivalry": "seasonstory", "matchDay.cupDraw": "cupdraw", "matchDay.diamond": "diamond",
    "matchDay.playoffs": "playoffs", "matchDay.zoneLines": "zonelines",
    "display.mascot": "mascot", "matchDay.stickers": "collection", "matchDay.scrapbook": "collection",
    "matchDay.yearInSport": "collection", "matchDay.scorerFacts": "matchmoments", "matchDay.tableShuffle": "matchmoments",
    "matchDay.tifo": "matchmoments", "matchDay.tifoAlways": "matchmoments", "matchDay.tifoMessage": "matchmoments",
    "matchDay.breakingNews": "matchmoments", "matchDay.sinBinClock": "turning", "matchDay.turningPoint": "turning",
    "matchDay.whileYouSlept": "slept", "matchDay.deadlineDay": "deadline",
    "matchDay.whenYouWatch": "yourgames", "matchDay.iWasThere": "yourgames", "matchDay.seasonChart": "seasonchart",
    "matchDay.roadToFinal": "premfinal", "matchDay.championsReel": "almanac", "rainRadar": "radar",
    "proDarts": "prodarts",
}
PREMIUM_GROUPS = {"modes": "profiles", "tv": "tvsync", "phones": "programme"}


def premium_of(path: Sequence) -> str:
    key = ".".join(str(p) for p in path)
    for prefix, feat in PREMIUM_PATHS.items():
        if key == prefix or key.startswith(prefix + "."):
            return feat
    return ""


def _field(path: Sequence, label: str, kind: str, extra: dict, value: Any, guide: str = "", eff: str = "") -> dict:
    if value is None:
        value = extra.get("default")
    if kind == "list" and isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    if kind == "teams":
        from .yourteams import YourTeams
        value = YourTeams(value or []).to_config()
    out = {"path": list(path), "label": label, "kind": kind, "value": value, "guide": guide}
    if premium_of(path):
        out["premium"] = premium_of(path)
    if eff and not extra.get("help"):
        out["help"] = eff
    for k in ("options", "help", "min", "max", "seg", "link"):
        if k in extra:
            out[k] = extra[k]
    return out


def _sections(cfg: dict):
    """SECTIONS, with the one Your teams editor in place of the old team fields once the config
    has `yourTeams`."""
    if not isinstance(cfg.get("yourTeams"), list):
        return SECTIONS
    return [(t, [YOUR_TEAMS] if t == "Your teams" else f) for t, f in SECTIONS]


def group_of(title: str) -> str:
    return next((g["id"] for g in GROUPS if title in g["sections"]), "adv")


def describe(cfg: dict, live: Optional[dict] = None) -> dict:
    """Everything the Setup page shows, with current values; `live` (the running board's state) fills in the
    groups' one-line summaries."""
    from . import boardlist, guide
    sections = []
    for title, fields in _sections(cfg):
        sections.append({"title": title, "group": group_of(title), "guide": guide.section_anchor(title),
                         "note": SECTION_NOTES.get(title, ""), "fields": [
            _field(p, label, kind, extra, yamledit.get_value(cfg, p), guide.setting_anchor(p), effect(p, extra))
            for p, label, kind, extra in fields]})
        for f in sections[-1]["fields"]:                     # how it's going, for a setting that can be right or wrong
            said = ((live or {}).get("said") or {}).get(".".join(str(p) for p in f["path"]))
            if said is not None:
                f["said"] = said
    defaults = cfg.get("sportsDefaults") or {}
    boards = []
    for i, b in enumerate(cfg.get("boards") or []):
        if not isinstance(b, dict):
            continue
        kind = str(b.get("type", "")).lower()
        eff = cfgmod.deep_merge(defaults, b) if kind == "league" else b
        fields = [_field(("boards", i, "enabled"), "On", "bool", {}, b.get("enabled", True))]
        sport = getattr(LEAGUES.get(str(b.get("league") or "")), "sport", "") if kind == "league" else ""
        for p, label, k, extra in BOARD_FIELDS.get(kind, []):
            if extra.get("sports") and sport not in extra["sports"]:
                continue                                 # e.g. Top scorers: ESPN only has them for football
            fields.append(_field(("boards", i) + _path(p), label, k, extra, yamledit.get_value(eff, _path(p)),
                                 guide.board_anchor(kind, _path(p)) if kind in guide.BOARDS else "",
                                 board_effect(kind, _path(p), extra)))
        boards.append({"index": i, "title": board_title(b), "kind": kind, "fields": fields,
                       "league": str(b.get("league") or "") if kind == "league" else "",
                       "team": str(b.get("team") or "") if kind == "countdown" else "",
                       "guide": guide.board_anchor(kind) if kind in guide.BOARDS else "",
                       "warn": boardlist.warning(cfg, i)})
    groups = [dict(g, sum=summary(g["id"], cfg, boards, live or {}), premium=PREMIUM_GROUPS.get(g["id"], ""))
              for g in GROUPS]
    from . import premium, showlevel
    show = {"groups": showlevel.groups(), "levels": showlevel.LEVELS, "extras": showlevel.EXTRAS,
            "fullOnly": list(showlevel.FULL_ONLY), "samples": list((live or {}).get("samples") or [])}
    return {"sections": sections, "boards": boards, "groups": groups, "undo": boardlist.undo_title(), "show": show,
            "premium": {"installed": premium.installed(),
                        "labels": {f["key"]: f["label"] for f in premium.FEATURES}}}


# Settings whose values are secrets: a device the board doesn't know sees that they're there, not what they are,
# and can't change them (panelcode.py).
NEEDS_CODE = ("calendars", "key")


def hide_private(d: dict) -> dict:
    """describe()'s answer for a device that hasn't typed the code or the PIN: no private calendar links, and nobody's key."""
    for b in d["boards"] + d["sections"]:
        for f in b["fields"]:
            if f["path"][-1] in NEEDS_CODE:
                f["hidden"] = len(f["value"]) if isinstance(f["value"], list) else int(bool(f["value"]))
                f["value"] = [] if f["kind"] == "list" else ""
    return d


def _onoff(v) -> str:
    return "on" if v else "off"


def summary(gid: str, cfg: dict, boards: list, live: dict) -> str:
    """A group's line on the Setup index: what it's set to now, in a few words."""
    disp = cfg.get("display") or {}
    try:
        if gid == "teams":
            from .yourteams import from_config
            ents = from_config(cfg).to_config()
            if ents:
                mine = [str(e.get("name")) for e in ents if e.get("role") in ("club", "national")]
                riv = [str(e.get("name")) for e in ents if e.get("role") == "rival"]
            else:
                mine = [str(t) for t in ((cfg.get("sportsDefaults") or {}).get("favoriteTeams") or [])]
                riv = [str(t) for t in ((cfg.get("occasions") or {}).get("rivals") or [])]
            out = ", ".join(mine[:3]) + (" and %d more" % (len(mine) - 3) if len(mine) > 3 else "")
            if riv:
                out += (" · " if out else "") + "rival " + ", ".join(riv[:2])
            return out or "No teams yet"
        if gid == "boards":
            on = sum(1 for b in boards if b["fields"][0]["value"])
            return "%d boards on · smart rotation %s" % (on, _onoff(cfg.get("smartRotation", True)))
        if gid == "modes":
            p = live.get("profiles") or {}
            sched = len(((cfg.get("profiles") or {}).get("schedule")) or [])
            now = p.get("name") or "Normal"
            return "%s now%s" % (now, " · %d on a schedule" % sched if sched else " · no schedule")
        if gid == "tv":
            t = live.get("tvsync") or {}
            if not t or t.get("source") == "off":
                return "Off · scores as soon as ESPN has them"
            return "%s · %d s behind live" % (t.get("label", ""), t.get("delay", 0))
        if gid == "look":
            style = {"floodlight": "Floodlight", "classic": "Classic"}.get(str(disp.get("boardStyle", "floodlight")), "Floodlight")
            retro = {"teletext": "Teletext", "amber": "Amber", "splitflap": "Split-flap"}.get(str(disp.get("retroLook", "none")))
            if retro:
                style = retro
            w, h = live.get("panel") or (0, 0)
            return style + (" · %d × %d" % (w, h) if w else "") + " · calibration, test cards, crests"
        if gid == "match":
            md = cfg.get("matchDay") or {}
            cel = (cfg.get("celebrations") or {}).get("enabled", True)
            if md.get("enabled", True) is False:
                return "Match-day show off · celebrations " + _onoff(cel)
            return "Show starts %s before · celebrations %s" % (str(md.get("startBefore", "2h")).replace(" ", ""), _onoff(cel))
        if gid == "night":
            em = (cfg.get("ember") or {}).get("enabled", False)
            nb = disp.get("nightBrightness", 35)
            if str(disp.get("nightMode", "fixed")) == "sunset":
                when = "Sunset to sunrise"
            elif disp.get("nightFrom") and disp.get("nightTo"):
                when = "%s to %s" % (disp.get("nightFrom"), disp.get("nightTo"))
            else:
                return "No night dimming · Ember clock " + _onoff(em)
            return "%s at %s%% · Ember clock %s" % (when, nb, _onoff(em))
        if gid == "phones":
            wo = cfg.get("whileOut") or {}
            n = len(live.get("phones") or [])
            if wo.get("enabled", True) is False:
                return "While You Were Out off"
            return "While You Were Out on · %s" % ("%d phone%s" % (n, "" if n == 1 else "s") if n else "no phones yet")
        if gid == "adv":
            mode = {"standard": "Standard", "steady": "Steady", "photo": "Phone photos", "custom": "Custom"}.get(
                str(disp.get("panelMode", "standard")), "Standard")
            return "PIN %s · panel size and wiring · %s refresh" % (_onoff(live.get("pin")), mode)
    except Exception:
        return ""
    return ""


def _spec(cfg: dict, path: list) -> Optional[tuple]:
    """The settings definition for a path, if it's one the page is allowed to change."""
    t = tuple(path)
    for _, fields in _sections(cfg):
        for p, label, kind, extra in fields:
            if tuple(p) == t:
                return kind, extra
    if len(t) >= 3 and t[0] == "boards" and isinstance(t[1], int):
        boards = cfg.get("boards") or []
        if not 0 <= t[1] < len(boards) or not isinstance(boards[t[1]], dict):
            return None
        if t[2:] == ("enabled",):
            return "bool", {}
        kind = str(boards[t[1]].get("type", "")).lower()
        for p, label, k, extra in BOARD_FIELDS.get(kind, []):
            if _path(p) == t[2:]:
                return k, extra
    return None


def clean(kind: str, extra: dict, value: Any) -> Any:
    """Check a value from the page and convert it to what goes in the file."""
    if kind == "bool":
        if not isinstance(value, bool):
            raise ValueError("should be on or off")
        return value
    if kind == "float":
        try:
            v = round(float(value), 2)
        except (TypeError, ValueError):
            raise ValueError("should be a number")
        if "min" in extra and v < extra["min"] or "max" in extra and v > extra["max"]:
            raise ValueError("should be between %s and %s" % (extra.get("min"), extra.get("max")))
        return v
    if kind == "int":
        try:
            v = int(str(value).strip())
        except ValueError:
            raise ValueError("should be a whole number")
        lo, hi = extra.get("min"), extra.get("max")
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            raise ValueError("should be between %s and %s" % (lo, hi))
        return v
    if kind == "duration":
        s = str(value).strip().replace(" ", "")
        cfgmod.duration(s)                              # raises with a helpful message
        return s
    if kind == "text":
        s = str(value).strip()
        if len(s) > 200:
            raise ValueError("too long")
        return s
    if kind == "list":
        items = value if isinstance(value, list) else str(value).split(",")
        return [str(x).strip() for x in items if str(x).strip()]
    if kind == "select":
        if value not in [o[0] for o in extra.get("options", [])]:
            raise ValueError("not one of the choices")
        return value
    if kind == "teams":
        return clean_teams(value)
    raise ValueError("unknown setting type")


def clean_teams(value: Any) -> list:
    """The Your teams list from the page: names, roles and the switches turned off."""
    import re
    from .yourteams import MINE, ROLES, SPORTS, SWITCHES
    if not isinstance(value, list) or len(value) > 40:
        raise ValueError("up to 40 teams")
    out, seen = [], set()
    for e in value:
        if not isinstance(e, dict):
            raise ValueError("each team needs a name and a role")
        name = " ".join(str(e.get("name") or "").split())
        role = str(e.get("role") or "")
        if not name:
            continue
        if len(name) > 60 or not re.match(r"^[\w .&'()-]+$", name, re.UNICODE):
            raise ValueError("unusual name: %s" % name[:30])
        if role not in ROLES:
            raise ValueError("%s: pick club, national, rival or golfer" % name)
        sport = str(e.get("sport") or "").strip().lower()
        if sport and sport not in SPORTS:
            raise ValueError("%s: unknown sport %s" % (name, sport[:20]))
        if (name.lower(), role, sport) in seen:
            continue
        mine_too = {n for n, r, _ in seen if r in MINE}
        if role == "rival" and name.lower() in mine_too or role in MINE and any(
                (name.lower(), "rival", sp) in seen for sp in ("", sport)):
            raise ValueError("%s can't be one of your teams and a rival" % name)
        seen.add((name.lower(), role, sport))
        without = [w for w in (e.get("without") or []) if w in SWITCHES] if role in MINE else []
        d = {"name": name, "role": role}
        if sport:
            d["sport"] = sport
        if without:
            d["without"] = without
        out.append(d)
    return out


def _write(config_path: str, new: str):
    """Write config.yaml safely: backup, temp file, same owner and permissions."""
    st = os.stat(config_path)
    shutil.copy2(config_path, config_path + ".bak")
    fd, tmp = tempfile.mkstemp(prefix=".config.", dir=os.path.dirname(os.path.abspath(config_path)))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(new)
        os.chmod(tmp, st.st_mode & 0o7777)
        try:                                        # keep it owned by you, not root
            os.chown(tmp, st.st_uid, st.st_gid)
            os.chown(config_path + ".bak", st.st_uid, st.st_gid)
        except (PermissionError, AttributeError):
            pass
        os.replace(tmp, config_path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# Settings whose values must never be written to the log: private links, ids and places, and anything
# that looks like a key or password. The board's log is downloaded and shared for help (Health ›
# Download the log), and a calendar's secret link was written to it in full (13 Dec 2026).
PRIVATE_FIELDS = {"calendars", "teamid", "location", "label", "text", "url", "urls", "token", "password",
                  "secret", "key", "apikey", "pin", "topic", "webhook", "lat", "lon", "latitude", "longitude",
                  "postcode", "address", "home", "email"}
_PRIVATE_HINTS = ("token", "secret", "password", "apikey", "webhook", "email")


def loggable(path: list, value: Any) -> str:
    """A setting as it may be written to the log: "boards.4.calendars = [hidden: 2 items]"."""
    name = ".".join(str(p) for p in path)
    last = str(path[-1] if path else "").lower()
    if last in PRIVATE_FIELDS or any(h in last for h in _PRIVATE_HINTS):
        if isinstance(value, (list, tuple)):
            shown = "[hidden: %d item%s]" % (len(value), "" if len(value) == 1 else "s")
        elif value in (None, ""):
            shown = "(empty)"
        else:
            shown = "[hidden]"
        return "%s = %s" % (name, shown)
    shown = repr(value)
    if isinstance(value, (dict, list)) or "://" in shown or "@" in shown:
        from .support import scrub
        shown = scrub(shown)
        if "://" in shown or "@" in shown:          # a link or an address somewhere inside: leave it out
            shown = "[hidden]"
    if len(shown) > 200:
        shown = shown[:197] + "..."
    return "%s = %s" % (name, shown)


def save(config_path: str, path: list, value: Any, validate=None) -> Any:
    """Change one setting in config.yaml. Returns the value written."""
    with _lock:
        text = open(config_path, encoding="utf-8").read()
        cfg = yaml.safe_load(text) or {}
        spec = _spec(cfg, path)
        if spec is None:
            raise ValueError("that setting can't be changed from here")
        kind, extra = spec
        v = clean(kind, extra, value)
        if kind == "teams":
            new = save_teams_text(text, v)
        else:
            new = yamledit.apply(text, [(tuple(path), v)])
        if validate is not None:
            validate(yaml.safe_load(new))               # e.g. build the boards: raises if broken
        if new != text:
            _write(config_path, new)
        return v


def save_teams_text(text: str, entries: list) -> str:
    """config.yaml with the Your teams list written, and a countdown board (for the match day)
    added for each national team with Match day on that hasn't one yet."""
    from . import yourteams
    new = yourteams.write(text, entries)
    data = yaml.safe_load(new) or {}
    for team in yourteams.missing_countdowns(data):
        lgs = yourteams.national_leagues(getattr(team, "sport", ""))      # (England football: its own competitions)
        boards = data.get("boards") or []
        at = next((i for i, b in enumerate(boards) if isinstance(b, dict) and
                   str(b.get("league", "")).lower() in lgs), len(boards))
        indent = yamledit.item_indent(new, ["boards"])
        from .setup import _countdown_block
        new = yamledit.insert_item(new, ["boards"], at, _countdown_block(indent, str(team), lgs))
        data = yaml.safe_load(new) or {}
    return new


def save_team_colours(config_path: str, club: str, colours, validate=None):
    """teamColours: <club>: ["#hex", ...] in config.yaml; colours None = back to automatic."""
    import re
    club = str(club or "").strip()
    if not club or len(club) > 60 or not re.match(r"^[A-Za-z0-9 .&'()-]+$", club):
        raise ValueError("unusual club name")
    if colours is not None:
        if not isinstance(colours, list) or not 1 <= len(colours) <= 3:
            raise ValueError("pick one to three colours")
        colours = [str(c).lower() for c in colours]
        if not all(re.match(r"^#[0-9a-f]{6}$", c) for c in colours):
            raise ValueError("colours should look like #1a2b3c")
    with _lock:
        text = open(config_path, encoding="utf-8").read()
        cfg = yaml.safe_load(text) or {}
        current = cfg.get("teamColours") or {}
        if colours is None and club not in current:
            return None
        new = yamledit.apply(text, [(("teamColours", club), colours)])
        if validate is not None:
            validate(yaml.safe_load(new))
        if new != text:
            _write(config_path, new)
    return colours


def save_team_shirt(config_path: str, club: str, shirt, validate=None):
    """teamShirts: <club>: stripes in config.yaml; shirt None or "" = the built-in pattern (W18)."""
    import re
    from .style import SHIRTS
    club = str(club or "").strip()
    if not club or len(club) > 60 or not re.match(r"^[A-Za-z0-9 .&'()-]+$", club):
        raise ValueError("unusual club name")
    shirt = str(shirt or "").lower() or None
    if shirt is not None and shirt not in SHIRTS:
        raise ValueError("a shirt is plain, stripes, hoops or halves")
    with _lock:
        text = open(config_path, encoding="utf-8").read()
        cfg = yaml.safe_load(text) or {}
        if shirt is None and club not in (cfg.get("teamShirts") or {}):
            return None
        new = yamledit.apply(text, [(("teamShirts", club), shirt)])
        if validate is not None:
            validate(yaml.safe_load(new))
        if new != text:
            _write(config_path, new)
    return shirt


def move_board(config_path: str, index: int, step: int, validate=None) -> int:
    """Move a board up (-1) or down (+1) the running order. Returns its new position."""
    if step not in (-1, 1) or not isinstance(index, int):
        raise ValueError("bad move")
    with _lock:
        text = open(config_path, encoding="utf-8").read()
        new = yamledit.move_item(text, ["boards"], index, step)
        if validate is not None:
            validate(yaml.safe_load(new))
        _write(config_path, new)
        return index + step


def clean_bins(value: Any) -> dict:
    """Setup › Bins (W59): the bins block as the page sends it, checked field by field."""
    import re
    from .bins import COLOURS
    if not isinstance(value, dict):
        raise ValueError("bins should be a set of settings")
    day = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    hhmm = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")

    def when(v, what, blank=False):
        v = str(v or "").strip()
        if not v and blank:
            return None
        if not day.match(v):
            raise ValueError("%s should be a date" % what)
        from datetime import date
        date.fromisoformat(v)
        return v

    def every(v):
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise ValueError("every 1 to 4 weeks")
        if not 1 <= n <= 4:
            raise ValueError("every 1 to 4 weeks")
        return n
    out = {"enabled": bool(value.get("enabled", True))}
    for k, default in (("evening", "18:00"), ("outBy", "06:30")):
        v = str(value.get(k) or default).strip()
        if not hhmm.match(v):
            raise ValueError("times look like 18:00")
        out[k] = v
    items = value.get("list") or []
    if not isinstance(items, list) or len(items) > 6:
        raise ValueError("up to six bins")
    out["list"] = []
    for b in items:
        if not isinstance(b, dict):
            raise ValueError("a bin needs a name, a colour and a date")
        name = str(b.get("name") or "").strip()
        if not name or len(name) > 24 or not re.match(r"^[A-Za-z0-9 &'+-]+$", name):
            raise ValueError("a bin's name: letters and numbers, up to 24")
        col = str(b.get("colour") or "").lower()
        if col not in COLOURS:
            raise ValueError("pick a colour for %s" % name)
        row = {"name": name, "colour": col, "every": every(b.get("every")), "next": when(b.get("next"), name)}
        ch = []
        for c in b.get("changes") or []:
            if isinstance(c, dict) and str(c.get("from") or "").strip():
                one = {"from": when(c.get("from"), "the change"), "every": every(c.get("every"))}
                n = when(c.get("next"), "the change's first collection", blank=True)
                if n:
                    one["next"] = n
                ch.append(one)
        if ch:
            row["changes"] = ch[:3]
        mv = []
        for m in b.get("moved") or []:
            if isinstance(m, dict) and str(m.get("from") or "").strip():
                mv.append({"from": when(m.get("from"), "a moved collection"),
                           "to": when(m.get("to"), "a moved collection", blank=True)})
        if mv:
            row["moved"] = mv[:20]
        out["list"].append(row)
    return out


def save_bins(config_path: str, value: Any, validate=None) -> dict:
    v = clean_bins(value)
    with _lock:
        text = open(config_path, encoding="utf-8").read()
        new = yamledit.apply(text, [(("bins",), v)])
        if validate is not None:
            validate(yaml.safe_load(new))
        if new != text:
            _write(config_path, new)
    return v
