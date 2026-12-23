#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline demo of the games room (23 Dec 2026), with made-up people and clubs: the darts scorer and the code to join
and, with the pack, darts that fly, pool, table tennis, the arcade, penalties, draft night, the sweepstake and guests.

    python3 tests/room_demo.py out_dir
"""
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from scoreboard import darts, design, joincard, premium  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.design import c, ident  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
webUI: {enabled: false}
almanac: {catchUpDays: 0}
party: {address: scoreboard.local}
yourTeams: [{name: Harbour City, role: club, sport: soccer}]
dataDir: %s
boards:
  - {type: clock}
"""


def player(n, left, legs, pts, d, last, out=0, m=0):
    return {"n": n, "left": left, "legs": legs, "pts": pts, "d": d, "last": last, "out": out, "max": m, "ld": 0}


def free(rm):
    two = {"p": [player("Sam", 241, 2, 760, 39, 100), player("Alex", 56, 2, 945, 54, 45)], "who": 0, "to": 3, "won": None}
    four = {"p": [player("Sam", 181, 0, 320, 15, 60), player("Alex", 301, 1, 200, 12, 26), player("Priya", 96, 0, 405, 15, 140),
                  player("Tom", 420, 0, 81, 9, 45)], "who": 2, "to": 2, "won": None}
    over = {"p": [player("Sam", 0, 3, 2100, 108, 141, 141, 1), player("Alex", 56, 2, 1900, 111, 45, 60)], "who": 0, "to": 3,
            "won": "Sam", "mins": 21}
    yield "darts_score", darts.score(two)
    yield "darts_four", darts.score(four)
    yield "darts_64", darts.score(two, 64, 32)
    yield "darts_tall", darts.score(four, 128, 64)
    yield "darts_night", darts.night(over)
    yield "darts_shot", darts.shot({"n": "Sam", "match": True})
    yield "join", joincard.card(rm, "Penalties", foot="SAM, ALEX, PRIYA")


def pack(app):
    from scoreboard import arcade, cuetable, dartshow, draftnight, flags, gamekit, guests, penalties, sweepstake, tabletennis
    ctx, rm = app.ctx, app.ctx.room
    blue, red = ident("QUIZ_2"), ident("QUIZ_1")
    for k, cam in (("wide", dartshow.WIDE), ("close", dartshow._cam("D12"))):
        img = dartshow._shot(cam, [] if k == "wide" else ["T20", "T19", "D12"], blue)
        dartshow.side(img, "Sam", 141 if k == "wide" else 0, [] if k == "wide" else ["T20", "T19", "D12"], ["T20", "T19", "D12"] if k == "wide" else [])
        yield "fly_" + k, img
    yield "gameshot", dartshow.gameshot(1.1, {"n": "Sam", "out": 141, "best": True, "nine": False, "match": True}, "3-2", blue)
    yield "bust", dartshow.busted("Sam", 32)
    for t in (0.7, 2.0):
        yield "180_%d" % (t * 10), dartshow.maximum(t, blue)
    b = cuetable.Break("Alex", 4)
    for t in (0.5, 2.3, 4.5):
        yield "break_%d" % (t * 10), b(t)
    yield "pool", cuetable.frames({"p": [{"n": "Sam", "w": 4, "on": "red"}, {"n": "Alex", "w": 4, "on": "yellow"}], "to": 5, "brk": 1})
    yield "frame_won", cuetable.frame_won(1.0, "Alex", "4-4", ident("POOL_YELLOW"))
    yield "black_ball", cuetable.decider(2.0, "4-4")
    for t in (1.0, 2.55):
        yield "black_%d" % (t * 10), cuetable.dropped(t)
    yield "pool_won", cuetable.won(0.6, "Sam", "5-4", "ON THE BLACK")
    rm.d["table"] = {str(ctx.clock.now().year): {"pool": {"Sam": [23, 11], "Alex": [15, 17], "Priya": [9, 19]}}}
    yield "house", cuetable.ladder(rm, "pool", "POOL")
    s = {"p": [{"n": "Sam", "pt": 9, "g": 1}, {"n": "Alex", "pt": 10, "g": 1}], "games": 3, "serve": 1}
    yield "tennis", tabletennis.rally(s, 0.3, "GAME POINT")
    yield "deuce", tabletennis.deuce(1.0)
    random.seed(2)
    k = arcade.Keepers((blue, red), True)
    for _ in range(40):
        k.step(0.03)
    yield "keepers", k.draw()
    k.goals, k.goal, k.scorer = [2, 1], 0.9, 0
    yield "keepers_goal", k.draw()
    sn = arcade.Snake(blue)
    sn.b, sn.food, sn.n = [(30 - i, 6) for i in range(20)] + [(10, 7 + i) for i in range(6)], (36, 9), 6
    yield "snake", sn.draw("Sam", 48)
    kp = arcade.Keepy(blue)
    kp.n, kp.going = 24, True
    for v in (0.3, 0.92):
        kp.k = v
        yield "keepy_%d" % (v * 100), kp.draw("Sam", 41)
    yield "scores", arcade.high_scores(9, "Snake", [("Priya", 48), ("Sam", 45), ("Alex", 37)])
    yield "champion", arcade.champion(0.5, "Priya", 48, "Snake", blue)
    a, z = ("Sam", [1, 1, 0, 1]), ("Alex", [1, 1, 1, 0])
    yield "pens_wait", penalties.waiting(0.2, "Sam", "Alex", a, z, 0, (True, False))
    yield "pens_ready", penalties.ready(0.9, "Sam", "Alex")
    yield "pens_goal", penalties.kick(2.1, "TR", "BL", True, a, z, 0, blue)
    yield "pens_saved", penalties.kick(1.5, "BL", "BL", False, ("Sam", [1, 1, 0, 1, 1]), z, 1, red)
    yield "wins", gamekit.wins(0.7, "SAM WINS", "4-3 ON PENALTIES")
    d = {"m": ["Sam", "Alex", "Priya", "Tom"], "size": [["G", "", 2], ["D", "", 5], ["M", "", 5], ["F", "", 3]],
         "picks": [{"m": i, "pos": p} for i, ps in enumerate(("GDDMMF", "DDMMMF", "GDMMFF", "DDDMFF")) for p in ps]}
    yield "draft_clock", draftnight.clock(d, "Alex", red, 42.0, 60, 6, 23, 1.0)
    yield "draft_hot", draftnight.clock(d, "Sam", blue, 7.0, 60, 6, 24, 0.1)
    yield "draft_doors", draftnight.doors(1.5)
    from scoreboard import kits
    kit = {"body": ident("KIT_LIV"), "trim": c("INK"), "pattern": "plain"}
    yield "draft_card", draftnight.card(3.0, kits.shirt(kit, ""), ident("KIT_LIV"), "Sam", blue, "Kowalski", "Midfielder, Fenwick", ident("POS_3"))
    yield "draft_squads", draftnight.squads(d, 9.0)
    yield "draft_order", draftnight.drawn(99, d["m"], [2, 0, 3, 1], 1)
    names = [("Priya", "France", 18), ("Sam", "Ireland", 15), ("Alex", "England", 10), ("Tom", "Scotland", 9), ("Jo", "Wales", 4), ("Ben", "Italy", 1)]
    T = lambda n: {"id": n.lower(), "name": n, "abbr": n[:3].upper()}                # noqa: E731
    sw = {"key": "sixnations", "people": [n for n, _, _ in names], "draw": [{"who": n, "team": T(t)} for n, t, _ in names], "out": []}
    spin = sweepstake.Spin([flags.flag(n) for n in sweepstake.SIX], 1, "Priya", "France", 3.6, False)
    yield "sweep_spin", spin(1.4)
    yield "sweep_lands", spin(4.0)
    yield "sweep_owners", sweepstake.owners(ctx, sw)
    yield "sweep_table", sweepstake.standing(ctx, sw, [{"rank": i + 1, "who": n, "team": T(t), "points": p} for i, (n, t, p) in enumerate(names)], "AFTER ROUND 4")
    yield "sweep_match", sweepstake.meeting(ctx, sw, {"left": sw["draw"][0], "right": sw["draw"][1], "mid": "24-17", "sub": "FULL TIME", "live": False})
    sw["out"] = ["ireland", "scotland", "wales"]
    yield "sweep_still_in", sweepstake.still_in(sw)
    sw["won"] = {"who": "Priya", "team": T("France")}
    yield "sweep_champion", sweepstake.champion(ctx, sw, 1.0)
    row = {"name": "Tom", "team": "Calder Town", "short": "Calder", "abbr": "CAL", "id": "1", "league": "epl", "sport": "soccer",
           "color": "0b7a4b", "alt": "ffffff", "logo": "", "until": time.time() + 3600}
    col = guests.colour(row)
    ctx.guests.rows = [row, dict(row, name="Jo", short="Morland", color="6a3fd0")]
    yield "guest_visiting", guests.visiting(rm)
    yield "guest_welcome", guests.welcome(3.0, row, col, None)
    yield "guest_house", guests.house(ctx.guests)
    yield "guest_goal", [img for img, _ in guests.thats_for("Tom", col)][-1]
    yield "guest_night", next(guests.night(ctx.guests, row))[0]


def main(out):
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cfg = os.path.join(tmp, "config.yaml")
        with open(cfg, "w") as f:
            f.write(CONFIG % os.path.join(tmp, "data"))
        app = App(cfg, preview=True)
        app.ctx.http.override = lambda k: None
        design.set_style("floodlight")
        app.ctx.room.d["code"] = {"code": "K7QX", "at": time.time()}
        shots = list(free(app.ctx.room)) + (list(pack(app)) if premium.installed() else [])
        for name, img in shots:
            img.convert("RGB").save(os.path.join(out, name + ".png"))
        print("%d pictures" % len(shots))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "room_demo")
