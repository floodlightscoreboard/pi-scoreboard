# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight: the scoreboard's design system (strategy review, Oct 2026).

One meaning per colour, five type roles and a handful of shared components, so
every board speaks the same language. Boards move onto it one at a time; until
then `style.py` keeps working as before.

Colour tokens
    INK      data                         QUIET  labels and context
    YOU      your team, nothing else      LIVE   in progress
    AGAINST  conceded / falling / changed HONOUR trophies, majors, Grand Slams
    RULE     dividers and the Rail track
    CARD     a referee's yellow card      HIDDEN spoiler mode
    RIVAL    rival watch banners          WET    rain chance
    DRAW     a draw in form pips          CHIP_* the alert banner's kind chip (goal, try, kick, FT)
Team colours appear only as identity marks: touchlines, 2px chips, colour bars.

Type roles (fonts that already exist)
    display_xl  pix5x7x2  14px  scores, clock, countdown number
    display     7x13B     ~9px  ladder points, big single values
    data_bold   pix5x7b   7px   team codes and names - anything read from the sofa
    data        pix5x7    7px   secondary values that still matter
    label       pix3x5    5px   labels and context only (desk distance)

Grid (128x32): touchlines x=0 / x=127, content x 1-126, label line y 0-6,
body y 8-29, the Rail on y 31 (event ticks on y 30).
"""
from __future__ import annotations

from typing import Iterable, Optional, Sequence, Tuple

from PIL import Image

from . import fonts

RGB = Tuple[int, int, int]

# YOU and HONOUR were pulled apart after test card T2 on the real panel (Oct 2026):
# the first values (255,230,60) and (255,190,40) both read as the same orange.
# YOU is now a lemon yellow and HONOUR a deeper amber.
# CARD_TIME (P0.6, 22 Oct, test card NA): the sin-bin countdown's digits at 65% of CARD, same hue. Full
# CARD sat too close to YOU at night (worst at 10%); a more orange amber merged with HONOUR. The solid
# yellow-card marks stay CARD, so a yellow card still looks like one.
TOKENS = {
    "day": {"INK": (255, 255, 255), "QUIET": (170, 170, 176), "YOU": (245, 240, 30), "LIVE": (40, 220, 90),
            "AGAINST": (255, 50, 40), "HONOUR": (255, 160, 20), "RULE": (34, 34, 40),
            "CARD": (255, 200, 0), "CARD_TIME": (166, 130, 0), "HIDDEN": (150, 120, 255),
            "RIVAL": (110, 190, 255), "WET": (110, 170, 255), "DRAW": (110, 110, 116),
            "CHIP_GOAL": (0, 125, 45), "CHIP_TRY": (150, 80, 25), "CHIP_KICK": (95, 60, 160), "CHIP_FT": (70, 70, 76)},
    # night: secondary text and rules lifted so they don't sink out of sight at low brightness
    "night": {"INK": (235, 235, 235), "QUIET": (205, 205, 212), "YOU": (245, 240, 40), "LIVE": (60, 230, 110),
              "AGAINST": (255, 70, 60), "HONOUR": (255, 165, 40), "RULE": (60, 60, 66),
              "CARD": (255, 205, 30), "CARD_TIME": (166, 133, 20), "HIDDEN": (165, 140, 255),
              "RIVAL": (135, 205, 255), "WET": (135, 185, 255), "DRAW": (145, 145, 150),
              "CHIP_GOAL": (20, 150, 65), "CHIP_TRY": (175, 100, 40), "CHIP_KICK": (120, 85, 190),
              "CHIP_FT": (95, 95, 100)},
}
# Colour-blind mode (W161, Settings › Look, one switch): green "for/good/live" becomes a blue that red-green
# colour blindness keeps apart from the red "against", and form pips get shapes (a draw a bar, a loss
# hollow). Checked with the Machado (2009) deuteranopia and protanopia simulations, 16 Dec 2026.
CVD = {"day": {"LIVE": (40, 140, 255), "CHIP_GOAL": (0, 70, 175)},
       "night": {"LIVE": (75, 160, 255), "CHIP_GOAL": (20, 90, 195)}}
_cvd = False

ROLES = {"display_xl": "pix5x7x2", "display": "7x13B", "data_bold": "pix5x7b", "data": "pix5x7", "label": "pix3x5"}
CAP_PX = {"display_xl": 14, "display": 9, "data_bold": 7, "data": 7, "label": 5}

_mode = "day"
_pitch_mm = 4.0
_style = "floodlight"
STYLES = ("floodlight", "classic")
_look_label = None          # looks.py's label hook while a retro look is on (W47/W48), else None


def set_style(name) -> None:
    """'floodlight' (the new look) or 'classic' (the 2026 boards). Boards move
    across one at a time; the ones not yet moved look the same either way.
    SCOREBOARD_STYLE in the environment wins (used by the tests)."""
    global _style
    import os
    name = str(os.environ.get("SCOREBOARD_STYLE") or name or "floodlight").lower()
    _style = name if name in STYLES else "floodlight"


def style() -> str:
    return _style


def floodlight() -> bool:
    return _style == "floodlight"


def set_mode(mode: str):
    """'day' or 'night' (Ember uses the night tokens)."""
    global _mode
    _mode = "night" if mode in ("night", "ember") else "day"


def mode() -> str:
    return _mode


def set_pitch(mm) -> None:
    global _pitch_mm
    try:
        _pitch_mm = max(1.5, min(10.0, float(mm)))
    except (TypeError, ValueError):
        _pitch_mm = 4.0


# Identity colours: not meanings, so not tokens, and the same day and night. A brand (F1, FPL,
# Spotify), a sport's own convention (card colours, golf's green, a trophy's gold), a kit, an
# icon's own colours, a QR code's lit background. They live here so this file stays the one
# place the board's colours come from (tests/colour_lint_test.py fails on a colour anywhere else).
IDENTITY = {
    "WHITE": (255, 255, 255),             # pure white: text on a dark team colour, icon highlights
    "CARD_YELLOW": (255, 210, 0), "CARD_RED": (235, 30, 30), "CARD_RED_ICON": (230, 20, 20),
    "TROPHY_GOLD": (255, 196, 40),        # golf majors, the Six Nations trophy
    "SIX_BLUE": (40, 90, 210),
    "RYDER_RED": (232, 32, 46), "RYDER_BLUE": (42, 71, 255), "RYDER_GOLD": (255, 210, 0),
    # the Ryder Cup board (W143): each side's rows, its lights, and the flags
    "CUP_EUR": (24, 60, 200), "CUP_USA": (196, 22, 36), "CUP_INT": (120, 88, 0),
    "CUP_EUR_LIT": (70, 120, 255), "CUP_USA_LIT": (255, 60, 70), "CUP_INT_LIT": (255, 200, 40),
    "FLAG_EU_BLUE": (0, 56, 168), "FLAG_EU_GOLD": (255, 204, 0),
    "FLAG_US_RED": (190, 22, 46), "FLAG_US_WHITE": (236, 236, 240), "FLAG_US_BLUE": (18, 34, 104),
    "F1_RED": (225, 6, 0), "GOLF_GREEN": (31, 174, 91), "GOLF_TILE": (20, 60, 30),
    "SPOTIFY_GREEN": (30, 215, 96),
    "TYPED_GREEN": (150, 235, 170),       # the results, typed out (W15): the cursor and the time
    "FPL_GREEN": (0, 255, 135), "FPL_PINK": (233, 0, 82), "FPL_PITCH": (6, 34, 16),
    "KIT_RED": (255, 32, 32), "KIT_WHITE": (235, 235, 235), "KIT_BLUE": (43, 86, 255), "KIT_SKY": (108, 192, 255),
    "KIT_CLARET": (196, 58, 110), "KIT_STRIPE_DARK": (60, 60, 66), "KIT_LIV": (232, 32, 46), "KIT_TOT_NAVY": (42, 63, 154),
    "KIT_WOL": (255, 176, 0), "KIT_PLAIN": (150, 150, 160),
    "KEEPER": (198, 255, 0), "KEEPER_SLEEVE": (122, 138, 0),
    "BALL_BROWN": (150, 85, 35),          # the NFL live card's ball, by the team that has it
    "TEAM_FALLBACK": (150, 150, 150),     # a black kit's bar when the second colour is dark too
    "QR_LIT": (190, 190, 190), "QR_LIT_DEFAULT": (200, 200, 200),
    "QR_PAGE": (255, 255, 255),         # a QR code on a web page (Health › Premium)
    "BRUSH_SHADOW": (60, 40, 0),          # the watch-party winner's name, its shadow
    "POOL_ROW": (200, 200, 200),          # the made-up World Cup pool on test card T9
    "PLAYER_RED": (218, 41, 28), "PLAYER_WHITE": (238, 238, 238), "PLAYER_TRIM": (60, 60, 68),   # the title page's player
    # weather icons (still and animated) and the temperature scale
    "WX_SUN": (255, 200, 0), "WX_CLOUD": (170, 170, 180), "WX_RAIN": (60, 140, 255), "WX_MOON": (220, 220, 170),
    "WX_CLOUD_DARK": (140, 140, 150),
    "WX_SUN_A": (255, 210, 58), "WX_RAY_A": (255, 176, 0), "WX_CLOUD_A": (201, 205, 214), "WX_DARK_A": (154, 162, 176),
    "WX_RAIN_A": (74, 141, 255), "WX_MOON_A": (239, 230, 176), "WX_CLOUD_BACK": (110, 116, 128),
    "TEMP_COLD": (79, 140, 255), "TEMP_COOL": (85, 208, 255), "TEMP_MILD": (244, 241, 230), "TEMP_WARM": (255, 176, 0),
    "TEMP_HOT": (255, 74, 42),
    "PITCH_GRASS": (0, 40, 10), "PITCH_LINE5": (0, 62, 18), "PITCH_LINE10": (0, 105, 34),   # the NFL drive tracker
    "PITCH_HASH": (150, 190, 150), "PITCH_SIDE": (150, 150, 150), "LINE_SCRIMMAGE": (60, 120, 255),
    "LINE_TO_GAIN": (255, 220, 0), "GOALPOST": (255, 220, 0),
    "TYRE_SOFT": (230, 30, 30), "TYRE_MEDIUM": (255, 200, 0), "TYRE_HARD": (230, 230, 230),   # F1 tyre strips
    "TYRE_INTER": (40, 200, 60), "TYRE_WET": (40, 110, 255),
    "FIREWORK_RED": (230, 60, 60), "FIREWORK_BLUE": (90, 140, 255), "FIREWORK_PINK": (220, 90, 220),  # New Year's Eve
    # the retro looks (W47/W48, premium retro.py): Teletext's eight colours, amber dots, flaps
    "TT_RED": (255, 0, 0), "TT_GREEN": (0, 255, 0), "TT_YELLOW": (255, 255, 0), "TT_BLUE": (0, 0, 255),
    "TT_MAGENTA": (255, 0, 255), "TT_CYAN": (0, 255, 255), "TT_WHITE": (255, 255, 255), "TT_SEA": (0, 0, 130),
    "AMBER_DOT": (255, 140, 0), "AMBER_UNLIT": (34, 16, 0),
    "FLAP_TILE": (38, 38, 40), "FLAP_EDGE": (120, 120, 125), "FLAP_INK": (240, 240, 235),
    "SLOT_PAINT": (0, 52, 24), "SLOT_NUMBER": (235, 235, 225), "SLOT_LETTER": (255, 205, 0),   # the half-time board
    "SHOT_LINE": (34, 60, 40), "SHOT_NET": (150, 150, 150), "SHOT_NET_BACK": (70, 70, 70),     # replay and shot map
    "KIT_DARK": (45, 45, 45), "KIT_LIGHT": (240, 240, 240),                                      # pixel kits
    "QUIZ_1": (255, 90, 90), "QUIZ_2": (80, 160, 255), "QUIZ_3": (90, 210, 110),                 # quiz teams (W44)
    "QUIZ_4": (230, 180, 40), "QUIZ_5": (190, 110, 220), "QUIZ_6": (60, 200, 200),
    "WARN_YELLOW": (255, 214, 0), "WARN_AMBER": (255, 140, 0), "WARN_RED": (235, 30, 30),       # warnings (W57)
    "CAL_1": (230, 80, 160), "CAL_2": (60, 140, 255), "CAL_3": (255, 170, 0),                    # calendars (W59)
    "CAL_4": (90, 200, 110), "CAL_5": (170, 110, 230),
    "BIN_BLUE": (40, 110, 255), "BIN_BROWN": (150, 90, 40), "BIN_DARK": (110, 110, 120),           # bins (W59)
    "BIN_GREY": (160, 160, 170), "BIN_GREEN": (40, 170, 70), "BIN_PURPLE": (150, 70, 200),
    "BIN_RED": (220, 40, 40), "BIN_YELLOW": (240, 200, 30), "BIN_WHEEL": (60, 60, 60),
    "KIT_SAINTS_BLACK": (20, 20, 20), "KIT_SAINTS_GREEN": (0, 125, 60), "KIT_SAINTS_GOLD": (232, 185, 35),  # Saints' kit
    "KICK_POST": (230, 230, 230), "KICK_LINE": (40, 70, 45), "KICK_TEE": (255, 120, 0),          # the kicker's tee
    "KICK_UNLIT": (70, 70, 70), "VAR_SCAN": (60, 120, 255), "VAR_BAND": (25, 25, 25),             # VAR decisions
    # match-day theatre (W132-W139, W100): the pixel stadium's sky and stands, and its people
    "SKY_DAY_TOP": (70, 130, 210), "SKY_DAY_LOW": (150, 195, 240), "SKY_DUSK_TOP": (40, 30, 80),
    "SKY_DUSK_LOW": (230, 120, 60), "SKY_NIGHT_TOP": (0, 0, 8), "SKY_NIGHT_LOW": (6, 10, 30),
    "STAND_DAY": (20, 26, 44), "STAND_NIGHT": (6, 10, 26), "KO_BAND": (0, 8, 40),
    # every sport's own ground (Dec 2026, release 2): the gridiron, the court, the ice, the ballpark
    "SEAT_DARK": (58, 58, 66), "KIT_FLOOR": (26, 26, 30), "GRID_A": (24, 104, 44), "GRID_B": (20, 90, 38),
    "COURT_A": (196, 128, 62), "COURT_B": (182, 116, 54), "HOOP": (255, 96, 30),
    "ICE": (206, 226, 240), "ICE_RED": (226, 40, 50), "ICE_BLUE": (40, 90, 220), "ICE_BOARDS": (250, 214, 60),
    "ICE_NET": (150, 160, 170), "ICE_LAMP": (120, 20, 24),
    "PARK_A": (30, 120, 50), "PARK_B": (25, 104, 43), "PARK_DIRT": (168, 104, 58),
    "FLAME_HOT": (255, 230, 120), "FLAME_MID": (255, 150, 30), "FLAME_LOW": (255, 80, 20), "SMOKE": (200, 200, 210),
    "SHEET_LINE": (26, 92, 44), "DRIVE_GRASS": (5, 26, 11), "DRIVE_LINE": (16, 56, 28), "DRIVE_HALFWAY": (30, 84, 44),
    "MAN_KIT": (225, 225, 230), "MAN_SKIN": (150, 100, 70), "FLOW_GRID": (34, 34, 40),
    "SPRINKLER": (205, 235, 255), "PENGUIN": (12, 12, 16), "SPRITE_HAIR": (40, 30, 24),
    "SPRITE_BOOT": (30, 30, 34), "MOWER_WHEEL": (60, 60, 66), "KEEPER_GLOVE": (40, 200, 90),
    # the cup draw reveal (W153): the pot and the numbers on its balls
    "DRAW_POT": (26, 26, 30), "BALL_NUMBER": (20, 20, 24),
    # the MLB diamond (W34): the infield, the strike zone, and the ballpark for a home run
    "BASE_EMPTY": (16, 16, 20), "BASE_PATH": (34, 28, 22), "MOUND": (60, 48, 36), "ZONE_GRID": (28, 28, 34),
    "OUTFIELD_WALL": (12, 70, 40), "GRASS_LIGHT": (10, 52, 22), "GRASS_DARK": (8, 42, 18),
    "LIGHT_TOWER": (60, 60, 66), "LIGHT_BANK": (255, 250, 220),
    # F1 lights out (W101): the gantry, and side-on cars in made-up liveries
    "GANTRY": (18, 18, 22), "GANTRY_TOP": (40, 40, 46), "GANTRY_PANEL": (10, 10, 12), "LIGHT_UNLIT": (34, 8, 8),
    "LIGHT_GLINT": (255, 200, 190), "CAR_TYRE": (14, 14, 16), "CAR_HUB": (110, 110, 118), "CAR_COCKPIT": (5, 5, 8),
    "CAR_BLUE": (47, 127, 224), "CAR_ORANGE": (232, 160, 32), "CAR_RED": (208, 48, 58), "CAR_GREEN": (32, 160, 112),
    "CAR_WHITE": (240, 240, 240), "CAR_BLACK": (20, 20, 20),
    # ...the race told afterwards, and race week (f1draw.py): the track from above, its kerbs, the grid, a circuit on its own
    "TRACK_TAR": (26, 27, 31), "TRACK_ROAD": (58, 60, 68), "TRACK_EDGE": (120, 122, 130), "TRACK_LINE": (120, 124, 136), "TRACK_DIM": (48, 50, 58),
    "TRACK_SAND": (34, 24, 14), "TRACK_GRASS": (8, 34, 14), "TRACK_STREET": (18, 19, 26), "KERB_RED": (210, 30, 30), "KERB_WHITE": (222, 222, 224), "GRID_BOX": (200, 200, 204), "TRACK_DASH": (80, 82, 90),
    "CAR_WHEEL": (34, 34, 40), "CAR_SEAT": (14, 14, 18), "CAR_HELMET": (250, 250, 240), "PLACE_1": (255, 160, 16), "PLACE_2": (200, 206, 216),
    "PLACE_3": (206, 124, 60), "PLACE_REST": (120, 150, 220), "FASTEST_LAP": (200, 90, 255), "STEP_TOP": (170, 174, 186), "STEP_SIDE": (44, 46, 54),
    # the road to the final (W82-W84): the bus, the road, its signs, and the cup; extra time's lit step
    "BUS_GLASS": (120, 175, 215), "ROAD_HILL": (8, 26, 16), "ROAD_VERGE": (20, 70, 34), "ROAD_TAR": (20, 20, 24),
    "ROAD_LINE": (150, 150, 140), "SIGN_GREEN": (0, 88, 50), "SIGN_BROWN": (92, 50, 12), "CUP_BASE": (62, 42, 26),
    "STEP_LIT": (34, 28, 8),
    # the board's mascot (W88): the fox, the owl, the dog and the robot, and what they wear
    "PET_FOX": (240, 110, 20), "PET_FOX_DARK": (150, 60, 10), "PET_CREAM": (245, 235, 215), "PET_NOSE": (30, 22, 20),
    "PET_OWL": (150, 100, 55), "PET_OWL_DARK": (95, 60, 32), "PET_BEAK": (255, 175, 30), "PET_DOG": (225, 185, 125),
    "PET_DOG_EAR": (120, 72, 36), "PET_ROBOT": (165, 178, 195), "PET_ROBOT_DARK": (95, 105, 122),
    "PET_VISOR": (12, 26, 40), "PET_GLOW": (70, 230, 255), "SANTA_RED": (215, 25, 35), "PET_CLOUD": (120, 126, 140),
    "PET_RAIN": (70, 135, 255),
    # the sticker album (W89): the card, its shine, and a gap; the tifo's crowd (W114); the breaking strap (W160)
    "CARD_EDGE": (235, 235, 225), "CARD_FACE": (26, 30, 44), "SHINE_1": (255, 120, 170), "SHINE_2": (255, 225, 110),
    "SHINE_3": (110, 235, 200), "SHINE_4": (130, 160, 255), "CARD_GAP": (40, 42, 50),
    "TIFO_SKIN": (120, 88, 66), "TIFO_COAT": (24, 28, 40), "BREAKING_RED": (205, 0, 20), "BREAKING_DARK": (110, 0, 12),
    # the games room (round 3): the dartboard, the pool and table-tennis tables, the arcade's pitch, the shoot-out
    "DART_DARK": (24, 22, 24), "DART_CREAM": (226, 204, 156), "DART_RED": (226, 26, 40), "DART_GREEN": (0, 150, 72),
    "DART_WIRE": (120, 120, 126), "DART_WALL": (8, 8, 12), "DART_RING": (20, 20, 26), "DART_NUMBER": (190, 190, 196),
    "DART_BARREL": (210, 212, 220), "DART_SHAFT": (150, 152, 164), "PIP_OFF": (44, 44, 50),
    "CLOTH_A": (0, 104, 62), "CLOTH_B": (0, 96, 57), "TABLE_WOOD": (94, 52, 24), "TABLE_WOOD_LIT": (122, 70, 34),
    "POOL_RED": (228, 34, 40), "POOL_YELLOW": (250, 200, 30), "POOL_BLACK": (26, 26, 30), "POOL_WHITE": (246, 246, 240),
    "CUE": (214, 170, 104), "CUE_DARK": (150, 104, 54), "POCKET": (2, 2, 4),
    "BAT_WOOD": (170, 120, 70), "BAT_WOOD_DARK": (120, 80, 44), "BAT_BLUE": (40, 110, 230), "TENNIS_TOP": (60, 120, 220),
    "TENNIS_EDGE": (30, 60, 130), "TENNIS_LEG": (70, 70, 80), "TENNIS_NET": (170, 170, 180),
    "TURF_A": (0, 62, 24), "TURF_B": (0, 54, 20), "TURF_LINE": (58, 120, 70), "NET_LIT": (92, 92, 98), "NET_DARK": (10, 14, 12),
    "GAME_SKIN": (224, 172, 132), "GAME_HAIR": (60, 38, 24), "GAME_GLOVE": (235, 235, 235), "GAME_BOOT": (230, 60, 60),
    "PITCH_SCORE": (150, 200, 160), "SNAKE_FIELD": (0, 20, 8), "SCARF_WHITE": (238, 238, 238), "RING_IDLE": (70, 70, 76),
    "CROWD_1": (120, 40, 44), "CROWD_2": (40, 70, 130), "CROWD_3": (110, 110, 120), "CROWD_4": (130, 104, 60),
    "SPOT_A": (0, 70, 28), "SPOT_B": (0, 58, 24), "SPOT_FAR": (0, 44, 18), "GOAL_DARK": (6, 8, 10), "GOAL_NET": (44, 46, 52),
    "KEEPER_SHORTS": (30, 30, 40),
    # draft night: the doors, and a colour for each position
    "DRAFT_DOOR": (30, 44, 96), "POS_1": (240, 180, 40), "POS_2": (70, 140, 255), "POS_3": (60, 200, 110),
    "POS_4": (235, 70, 80), "POS_5": (190, 110, 220), "POS_6": (60, 200, 200), "POS_EMPTY": (26, 26, 31),
    # the sweepstake's flags (flags.py), the drum they turn on, and guest mode's moon
    # the tournaments' maps (the pack's cupscreens.py): the land, its coast, a town, and a town with a game
    # On a call (W61): the studio light, its frame and its words lit and unlit
    "CALL_RED": (236, 14, 18), "CALL_AMBER": (255, 128, 0), "CALL_GREEN": (0, 170, 62), "CALL_FRAME": (66, 66, 74),
    "CALL_LIT": (255, 250, 242), "CALL_DARK": (92, 84, 84), "CALL_EDGE": (30, 6, 6),
    # the quiet scenes (W50): the time in the corner, rain, spray and snow
    "SCENE_FIRE": (255, 214, 160), "SCENE_TIME": (244, 236, 220), "SCENE_RAIN": (206, 220, 250), "SCENE_SPRAY": (170, 200, 220),
    "SCENE_SNOW": (250, 252, 255), "SCENE_TANK": (230, 250, 255), "SCENE_AURORA": (230, 244, 240),
    # ...the aquarium's fish
    "SCENE_EYE": (10, 10, 16), "SCENE_BAND": (40, 110, 240), "SCENE_BUBBLE": (200, 250, 255), "SCENE_ANGEL_1": (255, 206, 50),
    "SCENE_ANGEL_2": (60, 50, 30), "SCENE_ANGEL_3": (255, 230, 120), "SCENE_GOLDFISH_1": (255, 120, 40), "SCENE_GOLDFISH_2": (255, 170, 80),
    "SCENE_GOLDFISH_3": (255, 200, 140), "SCENE_TETRA_1": (40, 225, 255), "SCENE_TETRA_2": (255, 46, 70), "SCENE_TETRA_3": (210, 220, 230),
    "SCENE_TETRA_4": (16, 30, 50),
    # ...the window: the sky at the top (T) and low down (L) with the sun 18 degrees below the horizon up to 30 above
    "SKY_T1": (2, 3, 14), "SKY_L1": (6, 9, 28), "SKY_T2": (8, 12, 46), "SKY_L2": (40, 34, 72), "SKY_T3": (34, 34, 96), "SKY_L3": (222, 84, 54),
    "SKY_T4": (66, 62, 140), "SKY_L4": (255, 140, 60), "SKY_T5": (70, 104, 186), "SKY_L5": (255, 196, 120), "SKY_T6": (62, 128, 214),
    "SKY_L6": (176, 206, 226), "SKY_T7": (52, 130, 232), "SKY_L7": (150, 204, 246), "SKY_GREY": (112, 124, 142),
    "SCENE_SUN": (255, 226, 130), "SCENE_SUNSET": (255, 176, 84), "SCENE_SUN_GLOW": (255, 230, 170), "SCENE_SET_GLOW": (255, 150, 60),
    "SCENE_MOON": (236, 232, 206), "SCENE_MOON_SEA": (206, 202, 180), "SCENE_MOON_GLOW": (80, 86, 110), "SCENE_STAR": (210, 216, 255),
    "SCENE_CLOUD_DAY": (250, 248, 244), "SCENE_CLOUD_SET": (255, 140, 90), "SCENE_CLOUD_NIGHT": (30, 34, 54), "SCENE_SMOKE": (170, 176, 186),
    "SCENE_FLASH": (120, 130, 160), "SCENE_PANE": (206, 222, 246), "SCENE_SHOWER": (150, 176, 214), "SCENE_FRAME": (150, 136, 118),
    "SCENE_FRAME_LOW": (84, 76, 66),
    # the rain radar (W119), light to very heavy, and the rain at the ground
    "RAIN_1": (18, 60, 190), "RAIN_2": (24, 92, 235), "RAIN_3": (40, 170, 255), "RAIN_4": (60, 235, 190),
    "RAIN_5": (120, 240, 60), "RAIN_6": (255, 214, 30), "RAIN_7": (255, 110, 20), "RAIN_8": (255, 30, 70),
    "RAIN_DRY": (34, 40, 54), "RAIN_DROP": (90, 160, 255), "RAIN_DROP_LIT": (214, 234, 255), "RAIN_AT": (110, 180, 255),
    "RAIN_PITCH": (10, 38, 18), "RAIN_BREAK": (20, 22, 28), "RAIN_PLACE": (120, 170, 255),
    "MAP_GREEN": (0, 44, 22), "MAP_GREEN_COAST": (0, 104, 52), "MAP_BLUE": (18, 34, 60), "MAP_BLUE_COAST": (52, 92, 150),
    "MAP_TOWN": (150, 150, 120), "MAP_LIT": (255, 214, 90),
    "FLAG_WHITE": (240, 240, 240), "FLAG_RED": (206, 24, 44), "FLAG_BLUE": (0, 62, 160), "FLAG_NAVY": (0, 32, 104),
    "FLAG_GREEN": (0, 132, 72), "FLAG_SKY": (110, 190, 240), "FLAG_YELLOW": (255, 205, 0), "FLAG_ORANGE": (255, 130, 40),
    "FLAG_BLACK": (22, 22, 26), "FLAG_MAROON": (130, 20, 50), "FLAG_SALTIRE": (0, 94, 184), "REEL": (12, 12, 16),
    "MOON": (230, 220, 170),
    # cricket (W27): fours, the ball, the outfield, the stumps, and the old scoreboard's tins
    "CRICKET_FOUR": (92, 150, 255), "CRICKET_BALL": (214, 30, 38), "CRICKET_TURF_A": (0, 54, 22), "CRICKET_TURF_B": (0, 46, 18),
    "CRICKET_WOOD": (224, 184, 116), "TIN_BOARD": (0, 38, 24), "TIN_PLATE": (7, 7, 9), "TIN_EDGE": (54, 54, 60), "TIN_NUMBER": (240, 240, 230),
    "TIN_LABEL": (205, 216, 186), "TIN_GAP": (0, 14, 8), "BALL_TO_COME": (48, 48, 52),
    # ...and the pack's: the umpire, the batter, the bails lit up, lunch and tea, the covers, and the light going at stumps
    "WHITES": (240, 240, 236), "WHITES_SHADE": (176, 182, 198), "WHITES_DARK": (108, 116, 138), "CREAMS": (236, 226, 198),
    "CREAMS_SHADE": (188, 176, 148), "SKIN": (226, 170, 128), "SKIN_SHADE": (176, 118, 84),
    "CRICKET_NAVY": (30, 54, 140), "CRICKET_NAVY_DARK": (18, 32, 90), "CRICKET_NAVY_LIGHT": (70, 104, 206), "BAT": (226, 184, 112), "BAT_SHADE": (160, 118, 62),
    "BOOT_SOLE": (70, 74, 90), "HAIR_BROWN": (74, 46, 28), "EYE": (30, 24, 24), "STEEL": (206, 210, 222), "CHINA": (244, 244, 244), "CHINA_SHADE": (200, 204, 216),
    "TEA_LIGHT": (190, 116, 58), "CRUST": (168, 104, 46), "HAM": (244, 150, 150), "CHEESE": (255, 208, 60), "TOMATO": (226, 50, 40), "LETTUCE": (110, 200, 66), "BAIL": (255, 236, 190), "BAIL_LIT": (255, 120, 60),
    "ROPE_RED": (230, 60, 60), "STAND_ROOF": (26, 28, 40), "TEA_BROWN": (150, 84, 36), "TEA_BAND": (52, 104, 214),
    "BREAD": (250, 228, 178), "SUNSET_TOP": (26, 16, 44), "SUNSET_LOW": (150, 62, 30), "SUN_LOW": (255, 150, 50), "SILHOUETTE": (22, 16, 14),
    "RAIN_SKY_TOP": (8, 10, 18), "RAIN_SKY_LOW": (22, 28, 44), "COVERS": (60, 104, 190), "COVERS_SEAM": (120, 160, 230), "SERIES_PIP": (70, 70, 76),
    "WICKET_GONE": (150, 40, 44), "WICKET_LEFT": (70, 130, 255), "HUNDRED_RAY": (26, 18, 0),
    # ...and what happened last time (the pack's cricketpast.py): Cape Town under Table Mountain, a pavilion anywhere else, tin plates
    "DUSK_TOP": (26, 34, 92), "DUSK_LOW": (255, 142, 70), "ROCK": (52, 44, 84), "ROCK_LIT": (74, 58, 98), "ROCK_DARK": (40, 34, 70), "ROCK_SIDE": (66, 52, 92),
    "TABLECLOTH": (250, 214, 200), "BUSH": (18, 40, 30), "TERRACE": (70, 62, 80), "GRASS_1": (28, 104, 42), "GRASS_2": (34, 122, 48), "SPOT_CROWD_1": (220, 200, 180),
    "SPOT_CROWD_2": (210, 70, 60), "SPOT_CROWD_3": (80, 120, 210), "SPOT_CROWD_4": (236, 190, 70), "SPOT_CROWD_5": (120, 90, 80),
    "PAVILION": (226, 206, 190), "PAVILION_SHADE": (150, 124, 128), "PAVILION_ROOF": (140, 50, 48), "PAVILION_ROOF_DARK": (92, 34, 44), "PAVILION_DARK": (44, 34, 52),
    "PAVILION_GLASS": (255, 206, 120), "TREE": (24, 46, 38), "TREE_LIT": (44, 70, 46),
    "PLATE_BOARD": (14, 40, 26), "PLATE": (20, 20, 22), "PLATE_EDGE": (92, 94, 98), "PLATE_HOOK": (150, 150, 150), "PLATE_WON": (40, 200, 96), "PLATE_LOST": (235, 58, 54),
    "PLATE_DREW": (150, 180, 240), "KNOCK_FOUR": (60, 200, 110), "KNOCK_LOW": (84, 90, 110), "BAR_EMPTY": (44, 46, 54), "RECORD_RAY": (20, 14, 4),
    # ...and the grounds themselves (the pack's cricketgrounds.py): the evening sky and its three ends, a sunset, stands, roofs, posts, lamps
    "EVENING_TOP": (10, 14, 52), "EVENING_MID": (62, 50, 100), "EVENING_LOW": (206, 104, 70), "EVENING_ROSE": (186, 94, 94), "EVENING_GOLD": (230, 126, 90),
    "EVENING_HAZE": (112, 62, 100), "SUNSET_SKY_TOP": (36, 28, 94), "SUNSET_SKY_MID": (214, 85, 84), "SUNSET_SKY_LOW": (255, 163, 66), "FLOODLIT_SKY": (12, 20, 54),
    "STAND": (36, 40, 60), "CANOPY": (244, 242, 238), "CANOPY_SOFT": (190, 194, 208), "CANOPY_SHADE": (144, 146, 166), "POST": (150, 156, 172), "POST_LIT": (214, 219, 229),
    "POST_DARK": (88, 94, 114), "LAMP": (255, 255, 238), "LAMP_OFF": (62, 66, 84), "LAMP_GLOW": (114, 120, 130), "LAMP_WARM": (255, 240, 176), "LED_STRIP": (120, 150, 220),
    "GLASS_DARK": (38, 60, 104), "GLASS_SKY": (160, 190, 220), "LEAF": (16, 52, 28), "LEAF_LIT": (30, 80, 38), "BRICK": (154, 66, 48), "BRICK_DARK": (116, 46, 36),
    "ROOF_TILE": (186, 70, 44), "ROOF_TILE_DARK": (138, 48, 34), "ROOF_SLATE": (92, 96, 120), "LIMEWASH": (238, 234, 222), "DOORWAY": (40, 28, 32), "TIMBER": (150, 112, 70),
    "FANCY_PURPLE": (110, 60, 190), "FANCY_PINK": (255, 110, 180), "FACE_DARK": (138, 88, 58), "CUP_SHADE": (150, 164, 196), "DOWNS": (22, 50, 54),
    "DUSK_FLATS": (104, 66, 90), "GASHOLDER": (18, 8, 24), "GASHOLDER_FAR": (96, 42, 60), "RED_BOX": (224, 32, 40),
    "GREEN_PANEL_1": (34, 100, 56), "GREEN_PANEL_2": (48, 126, 62), "GREEN_PANEL_3": (66, 150, 74), "GREEN_PANEL_4": (96, 180, 74), "GREEN_PANEL_5": (136, 204, 92),
    "GREEN_PANEL_6": (222, 238, 214), "TEA_HILL": (24, 92, 42), "TEA_ROWS": (92, 188, 78), "HILLS_FAR": (58, 66, 96),
    # the lines in a football table (W87): up, the play-offs, down
    "LINE_UP": (40, 200, 90), "LINE_PLAYOFF": (255, 190, 40), "LINE_DOWN": (255, 60, 50), "LINE_EUROPE": (70, 130, 255),
    # the NBA and NHL playoffs (W74-W79): the rink, the goal light, the sweep's broom, the handshake line
    "RINK_ICE": (16, 24, 36), "RINK_RED": (200, 30, 40), "RINK_BLUE": (40, 90, 210), "GOAL_LIGHT": (255, 30, 20),
    "GOAL_LIGHT_OFF": (60, 6, 6), "BROOM_STICK": (170, 110, 50), "BROOM_HEAD": (240, 200, 90),
    "BROOM_TIE": (200, 40, 40), "HOCKEY_FACE": (230, 180, 145), "HOCKEY_PANTS": (36, 36, 44), "SKATE": (190, 200, 215),
    # last night's darts (W29, the pack's dartnight.py): Alexandra Palace lit up, and the boxes the sets go in
    "PALACE": (176, 112, 62), "PALACE_TRIM": (222, 154, 92), "PALACE_SHADE": (126, 76, 48), "PALACE_LEAD": (92, 54, 40), "PALACE_LIT": (255, 214, 130),
    "PALACE_MAST": (196, 120, 110), "PALACE_LIGHT": (255, 40, 40), "DART_SCORE": (54, 56, 72), "DART_SCORE_LOST": (34, 36, 46),
}


def ident(name: str) -> RGB:
    """An identity colour (see IDENTITY), e.g. ident('F1_RED')."""
    return IDENTITY[name]


def pitch() -> float:
    return _pitch_mm


def c(name: str) -> RGB:
    """A colour token in the current mode, e.g. c('QUIET')."""
    if _cvd:
        alt = CVD[_mode].get(name)
        if alt is not None:
            return alt
    return TOKENS[_mode][name]


def set_colour_blind(on: bool) -> None:
    global _cvd
    _cvd = bool(on)


def colour_blind() -> bool:
    return _cvd


def _lin(v: float) -> float:
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


_DEUT = ((0.367, 0.861, -0.228), (0.280, 0.673, 0.047), (-0.012, 0.043, 0.969))
_PROT = ((0.152, 1.053, -0.205), (0.115, 0.786, 0.099), (-0.004, -0.048, 1.052))


def confusable(a: RGB, b: RGB, limit: float = 0.12) -> bool:
    """Two colours that red-green colour blindness (deuteranopia or protanopia, simulated) would show
    as nearly the same: a red shirt against a green one."""
    la, lb = [_lin(v) for v in a], [_lin(v) for v in b]
    for m in (_DEUT, _PROT):
        sa = [max(0.0, min(1.0, sum(m[i][j] * la[j] for j in range(3)))) for i in range(3)]
        sb = [max(0.0, min(1.0, sum(m[i][j] * lb[j] for j in range(3)))) for i in range(3)]
        if sum((x - y) ** 2 for x, y in zip(sa, sb)) ** 0.5 < limit:
            return True
    return False


def font(role: str):
    return fonts.font(ROLES[role])


def cap_mm(role: str, pitch_mm: Optional[float] = None) -> float:
    """How tall a role's capitals are on this panel, in millimetres."""
    return CAP_PX[role] * (pitch_mm or _pitch_mm)


# ------------------------------------------------------------------ drawing helpers
def box(img: Image.Image, x0: int, y0: int, x1: int, y1: int, col: RGB):
    """Filled rectangle, inclusive corners."""
    if x1 >= x0 and y1 >= y0:
        img.paste(col, (x0, y0, x1 + 1, y1 + 1))


def text(img, x: int, y: int, s: str, role: str, col: RGB, spacing: int = 0) -> int:
    return font(role).draw(img, (x, y), s, col, spacing=spacing)


def text_right(img, xr: int, y: int, s: str, role: str, col: RGB) -> int:
    f = font(role)
    return f.draw(img, (xr - f.width(s) + 1, y), s, col)


def text_centre(img, x0: int, x1: int, y: int, s: str, role: str, col: RGB) -> int:
    f = font(role)
    return f.draw(img, (x0 + (x1 - x0 + 1 - f.width(s)) // 2, y), s, col)


def fit(s: str, role: str, width: int) -> str:
    """Text that fits a width, never cut part-way through a word without saying so (audit P1.2):
    whole words if the last one doesn't fit ("HAALAND GLOBETROTTERS" -> "HAALAND"), or the last
    word shortened with a full stop when enough of it is left to read ("SAKA POTATOES" ->
    "SAKA POT.", "FLEETWOOD" -> "FLEETWO.")."""
    f = font(role)
    s = s.strip()
    if f.width(s) <= width:
        return s
    out = _fit_cut(s, f, width)
    words = s.split()
    if out and len(words) > 1 and all(w in PARTICLES for w in out.rstrip(".").split()):
        # "VAN DER MERWE" mustn't become "VAN DER": the particles as initials, else the surname alone
        for cand in (" ".join(w[0] for w in words[:-1]) + " " + words[-1], words[-1]):
            if f.width(cand) <= width:
                return cand
        return fit(words[-1], role, width)
    return out


def _fit_cut(s: str, f, width: int) -> str:
    cut = s
    while cut and f.width(cut) > width:
        cut = cut[:-1]
    if not cut:
        return ""
    if not (cut[-1].isalnum() and s[len(cut)].isalnum()):
        return cut.rstrip(" .-·,")                      # it ended between words anyway
    sp = cut.rfind(" ")
    head, part = (cut[:sp].rstrip(" .-·,"), cut[sp + 1:]) if sp >= 0 else ("", cut)
    word = s[sp + 1:].split(" ")[0] if sp >= 0 else s.split(" ")[0]
    if word.isalpha() and len(part) >= 4:              # enough of the word to read: abbreviate it
        ab = part
        while len(ab) >= 3 and f.width((head + " " if head else "") + ab + ".") > width:
            ab = ab[:-1]
        if len(ab) >= 3:
            return (head + " " if head else "") + ab + "."
    if head:
        return head
    return cut.rstrip(" .-")


PARTICLES = {"VAN", "DER", "DEN", "DE", "DI", "DA", "DU", "LA", "LE", "VON", "DOS", "DAS", "DEL", "EL", "AL", "BEN",
             "MAC", "ST", "TEN", "TER", "VAN'T"}


# Sponsors that come off an event's name when it doesn't fit (never off people's names: there are
# footballers called Gallagher) - only when what's left still says which event it is
SPONSORS = ("PRESENTED BY", "PIRELLI", "ARAMCO", "HEINEKEN", "ROLEX", "BUTTERFIELD", "QATAR AIRWAYS", "MSC CRUISES",
            "LENOVO", "CRYPTO.COM", "ETIHAD AIRWAYS", "GULF AIR", "STC", "AWS", "LOUIS VUITTON", "DP WORLD",
            "BMW", "GENESIS", "TRAVELERS", "RBC", "ZURICH", "WYNDHAM", "SANDERSON FARMS",
            "WORLD WIDE TECHNOLOGY", "BANK OF UTAH", "AT&T", "MASTERCARD", "FEDEX", "PROCORE", "THE CJ CUP")
GENERIC = {"THE", "CHAMPIONSHIP", "CHAMPIONSHIPS", "OPEN", "CLASSIC", "INVITATIONAL", "TOURNAMENT", "GRAND", "PRIX",
           "CUP", "MASTERS", "CHAMPIONS", "TOUR", "FINAL", "SERIES", "PRO-AM", "GP", "&", "OF", "AT"}
SHORT_FORMS = (("UNITED STATES", "US"), ("GRAND PRIX", "GP"), ("CHAMPIONSHIPS", "CHAMPS"),
               ("CHAMPIONSHIP", "CHAMP."), ("INTERNATIONAL", "INTL"), ("INVITATIONAL", "INVIT."),
               ("TOURNAMENT", "TOURN."), ("SAUDI ARABIAN", "SAUDI"), ("EMILIA-ROMAGNA", "IMOLA"))


def fit_title(s: str, role: str, width: int) -> str:
    """An event's name made to fit (audit P1.2): sponsors off first ("PIRELLI UNITED STATES GRAND
    PRIX"), then the usual short forms ("US GRAND PRIX"), then `fit`."""
    import re
    f = font(role)
    s = " ".join((s or "").upper().split())
    if f.width(s) <= width:
        return s
    for sp in SPONSORS:
        pat = r"\bPRESENTED BY .*$" if sp == "PRESENTED BY" else r"(^|\s)" + re.escape(sp) + r"(?=\s|$)"
        trimmed = " ".join(re.sub(pat, " ", s).split())
        if trimmed != s and any(w not in GENERIC for w in trimmed.split()):
            s = trimmed
            if f.width(s) <= width:
                return s
    for long, short in SHORT_FORMS:
        if long in s:
            s = s.replace(long, short)
            if f.width(s) <= width:
                return s
    return fit(s, role, width)


# ------------------------------------------------------------------ components
def label(img, left: str, right: str = "", right_col: Optional[RGB] = None, right_role: str = "label"):
    """The unlit label line (y 0-6): 3x5 QUIET text, no band. A reading on the right (a minute, a
    score) can be in 5x7 with right_role="data", so it reads from the sofa. In the Teletext look
    (looks.py, W47) it's the page header instead."""
    if _look_label is not None and _look_label(img, left, right, right_col, right_role):
        return
    m = margin()
    if left:
        text(img, m, 0, left, "label", c("QUIET"))
    if right:
        text_right(img, img.width - 1 - m, 0, right, right_role, right_col or c("QUIET"))


_edges = False


def set_edges(on: bool) -> None:
    """The panel's edges are lit for your game (glance.py): headings keep a dot clear of them."""
    global _edges
    _edges = bool(on)


def row(k: int) -> int:
    """The top of text row k under a heading, 8 dots a row: the last of them stays a clear dot above the Rail."""
    return 7 + k * 8


def margin() -> int:
    """How far in from the panel's side a heading starts: 1, or 3 while the edges are lit."""
    return 3 if _edges else 1


_occasion = False
_team: Optional[RGB] = None              # your team's colour on its match day (W51)


def set_occasion(on: bool) -> None:
    """An occasion day (occasion.py): the Rail's track and page marks turn gold."""
    global _occasion
    _occasion = bool(on)


def occasion() -> bool:
    return _occasion


def set_team_theme(col: Optional[RGB]) -> None:
    """Your team plays today (W51): the Rail's track and page marks in its colour (an occasion's
    gold wins). None: off."""
    global _team
    _team = tuple(col) if col else None


def team_theme() -> Optional[RGB]:
    return _team


def _track() -> RGB:
    if _occasion:
        return tuple(int(v * 0.4) for v in c("HONOUR"))
    if _team:
        return tuple(int(v * 0.4) for v in _team)
    return c("RULE")


def _mark() -> RGB:
    """The page mark for the page showing."""
    return c("HONOUR") if _occasion else (_team or c("QUIET"))


def rail(img, frac: float = 0.0, col: Optional[RGB] = None, ticks: Iterable[Tuple[float, RGB]] = ()):
    """The Rail on row 31: a track, a fill to `frac` (0-1), and event ticks at
    fractions along it (drawn on rows 30-31). Gold track on an occasion day."""
    W = img.width                         # 128 on the usual board; any width works
    box(img, 1, 31, W - 2, 31, _track())
    if frac > 0:
        col = col or c("LIVE")
        if _team and not _occasion and col == c("QUIET"):
            col = _team                   # a quiet fill (days to go, the day's progress) in your club's colour
        box(img, 1, 31, 1 + int(round((W - 3) * min(1.0, frac))), 31, tuple(int(v * 0.85) for v in col))
    for f, tc in ticks:
        x = 1 + int(round((W - 3) * max(0.0, min(1.0, f))))
        box(img, x, 30, x, 31, tc)


def rail_pages(img, n: int, i: int):
    """The Rail as a page counter: n segments, the current one lit."""
    n = max(1, n)
    w = max(1, (img.width - 2 - 2 * (n - 1)) // n)
    for k in range(n):
        x0 = 1 + k * (w + 2)
        box(img, x0, 31, x0 + w - 1, 31, _mark() if k == i else _track())


def occasion_rail(img):
    """On an occasion day, boards with nothing on row 31 get a faint gold track; on your team's
    match day, a faint track in its colour."""
    if not (_occasion or _team) or img.height < 32:
        return img
    if img.convert("RGB").crop((0, 31, img.width, 32)).getbbox() is not None:
        return img
    img = img.copy()
    box(img, 1, 31, img.width - 2, 31, _track())
    return img


def touchlines(img, left: RGB, right: RGB):
    """Club colours on the outer columns of a match board."""
    box(img, 0, 0, 0, 30, left)
    box(img, img.width - 1, 0, img.width - 1, 30, right)


def sweep_frames(old: Image.Image, new: Image.Image, n: int = 8, band: int = 12, glow: Optional[RGB] = None) -> list:
    """The floodlight sweep between boards (strategy step 2.5): a band of light
    crosses left to right; behind it the next board, ahead of it the old one.
    The band lifts the new board's lit dots towards white (dark stays dark, so
    it never floods the room)."""
    from PIL import ImageChops
    W, H = new.width, new.height
    new = new.convert("RGB")
    old = old.convert("RGB").resize((W, H)) if old.size != new.size else old.convert("RGB")
    lit = ImageChops.add(new, new.point(lambda v: min(255, v // 2 + (60 if v else 0))))
    out = []
    for k in range(1, n + 1):
        p = int(round(k / n * (W + band))) - band // 2          # band centre
        img = old.copy()
        if p - band // 2 > 0:
            img.paste(new.crop((0, 0, min(W, p - band // 2), H)), (0, 0))
        a, b = max(0, p - band // 2), min(W, p + band // 2)
        if b > a:
            part = lit.crop((a, 0, b, H))
            if glow is not None:                                  # a coloured band of light (the finale)
                part = ImageChops.lighter(part, Image.new("RGB", part.size, glow))
            img.paste(part, (a, 0))
        out.append(img)
    out.append(new)
    return out


def chip(img, x: int, y: int, col: RGB, h: int = 7, w: int = 2):
    """A small club-colour bar beside a team code."""
    box(img, x, y, x + w - 1, y + h - 1, col)


def colour_bar(img, x: int, y: int, cols: Sequence[RGB], h: int = 7, w: int = 2):
    """Up to three club colours stacked top to bottom."""
    cols = list(cols)[:3] or [c("QUIET")]
    yy = y
    for k, col in enumerate(cols):
        hh = h // len(cols) + (1 if k < h % len(cols) else 0)
        box(img, x, yy, x + w - 1, yy + hh - 1, col)
        yy += hh


def pips(img, x: int, y: int, results: str, size: int = 4, gap: int = 1):
    """Form pips: W green, L red, anything else grey. In colour-blind mode (W161) the shape says it too:
    a win solid (and blue), a draw a bar across the middle, a loss hollow."""
    for k, r in enumerate(results):
        col = {"W": c("LIVE"), "L": c("AGAINST")}.get(r.upper(), c("DRAW"))
        x0, x1, y1 = x + k * (size + gap), x + k * (size + gap) + size - 1, y + size - 1
        if _cvd and r.upper() == "L" and size >= 3:
            box(img, x0, y, x1, y1, col)
            box(img, x0 + 1, y + 1, x1 - 1, y1 - 1, (0, 0, 0))
        elif _cvd and r.upper() != "W" and size >= 3:
            mid = y + (size - 1) // 2
            box(img, x0, mid, x1, mid + (1 if size >= 4 else 0), col)
        else:
            box(img, x0, y, x1, y1, col)


def progress_pips(img, x: int, y: int, done: int, total: int):
    """'2 of 3' as pips: lit LIVE for done, RULE for still to come."""
    for k in range(total):
        box(img, x + k * 5, y, x + k * 5 + 2, y + 2, c("LIVE") if k < done else (45, 45, 50))


def score(img, x0: int, x1: int, y: int, left: str, right: str, you: str = ""):
    """Score in the 10x14 face, centred between x0 and x1; `you` = 'left'/'right'
    colours that side's digits YOU."""
    f = font("display_xl")
    sw = f.width(left) + 10 + f.width(right)
    x = x0 + (x1 - x0 + 1 - sw) // 2
    x = f.draw(img, (x, y), left, c("YOU") if you == "left" else c("INK"))
    box(img, x + 2, y + 6, x + 5, y + 7, c("QUIET"))
    f.draw(img, (x + 9, y), right, c("YOU") if you == "right" else c("INK"))
