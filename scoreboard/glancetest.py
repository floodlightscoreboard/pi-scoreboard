# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Test card V: the visitor glance test (audit section 14, "time to read a live score").

The audit's target: shown your live card for two seconds from the sofa, 90% of answers right on
who's winning and the minute, over 5 people and 10 frames. This card runs the test on the panel:

    GLANCE TEST · 10 FRAMES      (5 s: get ready)
    then for each frame:  LOOK NOW · 3   (2 s)  ->  the live card (exactly 2 s)  ->  WRITE IT DOWN · 3  (8 s)

The live cards are your real live card with your teams' crests (from your countdowns), in made-up
games. Each frame's answer is fixed - which side is winning (LEFT, RIGHT or LEVEL) and the clock -
so one answer sheet works on every board (`answers()`). About 2.5 minutes in all.
"""
from __future__ import annotations

import dataclasses
from typing import List, Tuple

LOOK, SHOW, WRITE = 2.0, 2.0, 8.0

# (team pair: 0 = your first countdown's sport, 1 = the second's; your team on the left?; left score;
#  right score; the clock as ESPN writes it; period; a yellow card for the left team?)
FRAMES = [
    (0, True, 24, 17, "52'", 2, False),
    (1, False, 0, 1, "12'", 1, False),
    (1, True, 1, 1, "88'", 2, False),
    (0, True, 10, 13, "34'", 1, True),
    (1, True, 2, 0, "HT", 1, False),
    (0, False, 38, 40, "78'", 2, False),
    (1, True, 3, 2, "90'+3'", 2, False),
    (0, True, 0, 0, "4'", 1, False),
    (1, False, 0, 2, "71'", 2, False),
    (0, True, 21, 21, "61'", 2, False),
]


def answers() -> List[Tuple[int, str, str]]:
    """[(frame, LEFT / RIGHT / LEVEL, the clock as the card shows it)]."""
    out = []
    for i, (_, _, ls, rs, clock, _, _) in enumerate(FRAMES):
        who = "LEFT" if ls > rs else "RIGHT" if rs > ls else "LEVEL"
        out.append((i + 1, who, clock.replace("'+", "+").replace("'", "") if clock != "HT" else "HT"))
    return out


def _pairs(app):
    """Up to two (key, league, your team, an opponent) from your countdowns, in different sports where
    possible; the made-up pair from the other test cards when there's nothing to go on."""
    from .testcards import _sample_teams
    out, sports = [], set()
    for cd in getattr(app.ctx, "countdowns", []) or []:
        if not cd.team:
            continue
        for key, lg in cd.leagues:
            if lg.sport in sports or lg.sport in ("football", "basketball", "hockey", "baseball"):
                continue                      # (the US sports' live card is a different design: not this test)
            try:
                teams = app.ctx.espn.teams(lg)
            except Exception:
                teams = []
            mine = next((t for t in teams if t.matches(cd.team) or cd.team.lower() in t.name.lower()), None)
            other = next((t for t in teams if t is not mine), None)
            if mine and other:
                out.append((key, lg, mine, other))
                sports.add(lg.sport)
                break
        if len(out) == 2:
            break
    if not out:
        out.append(_sample_teams(app))
    if len(out) == 1:
        out.append(out[0])
    return out


def _game(i: int, spec, pair, now):
    from .espn import Game
    _, mine_left, ls, rs, clock, period, yellow = spec
    key, lg, mine, other = pair
    left, right = (mine, other) if mine_left else (other, mine)
    left, right = dataclasses.replace(left, score=str(ls)), dataclasses.replace(right, score=str(rs))
    home, away = (left, right) if lg.home_first else (right, left)
    mins = 40 if clock == "HT" else int(clock.split("'")[0])
    g = Game(id="glance-%d" % i, start=now, state="in", detail=clock, clock=clock, period=period, home=home, away=away,
             clock_secs=mins * 60.0)
    plays = []
    if yellow:
        plays.append({"kind": "yellow", "team": left.id, "player": "J SMITH", "clock": "%d'" % (mins - 3),
                      "secs": (mins - 3) * 60.0, "period": period})
    return g, key, lg, plays, mine


def scene(app):
    from . import design, render
    from .design import c, text_centre
    from .scenes import Live, Scene, Static
    W, H = app.display.width, app.display.height
    now = app.ctx.clock.now()
    pairs = _pairs(app)
    mday = app.ctx.matchday

    def words(big: str, small: str):
        img = render.canvas(W, H)
        text_centre(img, 0, W - 1, 4, small, "label", c("QUIET"))
        text_centre(img, 0, W - 1, 13, big, "data_bold", c("INK"))
        return img

    frames = []
    for i, spec in enumerate(FRAMES):
        g, key, lg, plays, mine = _game(i, spec, pairs[spec[0]], now)
        frames.append((g, key, lg, plays, mine))

    class _Test(Scene):
        def frames(self, w, h):
            keep = design.style()
            design.set_style("floodlight")
            try:
                yield words("10 FRAMES", "GLANCE TEST"), 5.0
                for n, (g, key, lg, plays, mine) in enumerate(frames, 1):
                    yield words("LOOK NOW · %d" % n, "FRAME %d OF %d" % (n, len(frames))), LOOK
                    yield mday.live_frame(g, key, lg, plays, [mine.name], 0.0), SHOW
                    yield words("WRITE IT DOWN · %d" % n, "WINNING: LEFT, RIGHT OR LEVEL? THE CLOCK?"), WRITE
                yield words("THAT'S ALL", "GLANCE TEST"), 4.0
            finally:
                design.set_style(keep)
    return _Test()
