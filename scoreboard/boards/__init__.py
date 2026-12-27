# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
from .base import Board
from .countdown import CountdownBoard
from .diary import DiaryBoard
from .fights import FightsBoard
from .tennis import TennisBoard
from .cricket import CricketBoard
from .fixtures import FixturesBoard
from .fpl import FPLBoard
from .gifs import GifBoard
from .leaderboard import LeaderboardBoard
from .simple import ClockBoard, TextBoard
from .sports import LeagueBoard
from .spotify import SpotifyBoard
from .stocks import StocksBoard
from .weather import WeatherBoard

BOARD_TYPES = {
    "league": LeagueBoard,
    "leaderboard": LeaderboardBoard,
    "clock": ClockBoard,
    "text": TextBoard,
    "weather": WeatherBoard,
    "stocks": StocksBoard,
    "spotify": SpotifyBoard,
    "fpl": FPLBoard,
    "countdown": CountdownBoard,
    "fixtures": FixturesBoard,
    "gifs": GifBoard,
    "fights": FightsBoard,
    "tennis": TennisBoard,
    "cricket": CricketBoard,
    "calendar": DiaryBoard,
}

__all__ = ["Board", "BOARD_TYPES"]
