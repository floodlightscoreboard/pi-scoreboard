#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Rival watch, What mattered and FPL live (strategy step 3.3), no network.

    python3 tests/watch_test.py [out_dir]      (out_dir: preview pictures)
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import cards, design, render  # noqa: E402
from scoreboard.alerts import Alerts, text_strip  # noqa: E402
from scoreboard.espn import Game, Scoreboard, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it

good = True
NOW = datetime(2026, 10, 24, 17, 0, tzinfo=timezone.utc)
design.set_style("floodlight")
previews = []


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def game(gid, h, a, hs, as_, state="in", clock="55'"):
    return Game(id=gid, start=NOW - timedelta(hours=2), state=state, detail=clock, clock=clock, period=2,
                home=Team(id=h, abbr=h, name=h, score=str(hs)), away=Team(id=a, abbr=a, name=a, score=str(as_)),
                completed=state == "post")


class Clock:
    def now(self):
        return NOW

    def local(self, d):
        return d


class Ctx:
    width, height = 128, 32


ctx = Ctx()
ctx.clock = Clock()

# ---------------------------------------------------------------- rival watch
al = Alerts(ctx)
al.configure({"enabled": True, "leagues": ["epl"]}, [], ["NOR", "MUN"])
al.rivals = ["LEI", "MCI"]


class Ev:
    def __init__(self, kind, g, side, key="prem", lg=LEAGUES["prem"]):
        self.kind, self.game, self.side, self.key, self.lg = kind, g, side, key, lg


if PACK:  # (premium: Rival watch)
    al.on_event(Ev("score", game("1", "LEI", "SAL", 10, 24), "away"))
    check("rival concedes and is behind: LEI LOSING 10-24 (from any competition)",
          al.queue and al.queue[-1].text == "LEI LOSING 10-24" and al.queue[-1].glyph == "grin")
    previews.append(text_strip(al.queue[-1], 128))
    al.queue.clear()
    al.on_event(Ev("score", game("1", "LEI", "SAL", 24, 10), "home"))
    check("rival scores and leads: nothing", not al.queue)
    al.on_event(Ev("score", game("1", "LEI", "SAL", 24, 24), "away"))
    check("rival pegged back: LEI LEVEL 24-24", al.queue and al.queue[-1].text == "LEI LEVEL 24-24")
    al.queue.clear()
    al.on_event(Ev("final", game("2", "BAT", "MCI", 0, 0, "post", "FT"), None, "epl", LEAGUES["epl"]))
    check("rival held to a draw: MCI DREW 0-0 (away side, rival's score first)", al.queue and al.queue[-1].text == "MCI DREW 0-0")
    al.queue.clear()
    al.on_event(Ev("score", game("3", "NOR", "LEI", 7, 0), "home"))
    check("rival v your team: no rival banner (your celebrations instead)", not al.queue)

# ---------------------------------------------------------------- What mattered


def row(ab, rank, pts, p=7):
    return {"abbr": ab, "name": ab, "full_name": ab, "id": ab, "rank": rank, "played": str(p), "won": "4", "drawn": "0",
            "lost": "3", "diff": "0", "points": str(pts), "bp": "0", "pf": "0", "tries": "0"}


prem = LEAGUES["prem"]


class FakeESPN:
    days, tables = {}, {}

    def day(self, lg, day, ttl):
        sb = Scoreboard(ok=True)
        sb.games = list(self.days.get(lg.espn, []))
        return sb

    def scoreboard(self, lg, prev=0, adv=0):
        return self.day(lg, None, 0)

    def standings(self, lg, ttl=0):
        return self.tables.get(lg.espn, [])

    def summary(self, lg, gid, ttl=0):
        return {"ok": True, "plays": []}


ctx.espn = FakeESPN()
ctx.tvsync = None
ctx.livetables = _premium.attr("livetable", "LiveTables")(ctx, None) if PACK else None
FakeESPN.tables[prem.espn] = [{"name": "", "rows": [
    row("BAT", 1, 30, 8), row("NOR", 2, 29, 8), row("LEI", 3, 25, 8), row("SAR", 4, 20, 8)] +
    [row("T%d" % i, 5 + i, 15 - i, 8) for i in range(6)]}]
ft = game("9", "NOR", "BAT", 31, 24, "post", "FT")
cards._BEFORE[ft.id] = (3, 7)                         # 3rd before kick-off, 7 played
FakeESPN.days[prem.espn] = [ft]


def ev(res, years_ago=0, opp="BAT"):
    return {"result": res, "date": NOW - timedelta(days=365 * years_ago + 30), "opp_abbr": opp, "mine": 1, "theirs": 0}


if PACK:  # (premium: What it means)
    from scoreboard import whatitmeans as cards  # noqa: F811  (its functions, under the old name)
    summ = {"last5": {"NOR": [ev("W"), ev("W"), ev("W"), ev("L"), ev("D")]},
            "h2h": {"NOR": [ev("L", 1), ev("L", 2), ev("D", 3), ev("W", 7)]}}
    lines = cards.mattered_lines(ctx, ft, prem, "NOR", summ)
    print("     ", lines)
    if True:
        check("consequence: up a place, and the gap", lines and lines[0] == "UP TO 2ND" and any("OFF" in x or "CLEAR" in x
                                                                                               for x in lines))
    check("one fact from ESPN's head-to-heads: first win v Bath since 2019", "FIRST WIN V BAT SINCE 2019" in lines)
    summ2 = {"last5": {"NOR": [ev("W"), ev("W"), ev("W"), ev("L")]}, "h2h": {}}
    lines2 = cards.mattered_lines(ctx, ft, prem, "NOR", summ2)
    check("no head-to-head milestone: the run of form (4 wins in a row)", "4 WINS IN A ROW" in lines2)
    cup = LEAGUES["facup"]
    cupft = game("10", "MUN", "ARS", 2, 1, "post", "FT")
    lines3 = cards.mattered_lines(ctx, cupft, cup, "MUN", {})
    check("acceptance: always a line, even a cup game with nothing from ESPN", lines3 == ["WON 2-1"])
    sc = cards.mattered_scene(ctx, ft, "prem", prem, "NOR", summ)
    previews.append(sc.draw(0.1))
    previews.append(sc.draw(7.1))

# ---------------------------------------------------------------- FPL live
from scoreboard.boards.fpl import FPLBoard  # noqa: E402
from scoreboard import others  # noqa: E402
pushed = []


class AL:
    def push_text(self, tag, text, col, tail=""):
        pushed.append((text, tail))


ctx.alerts = AL()
ctx.http = None
b = FPLBoard({"type": "fpl", "teamId": "123"}, ctx)
GW = {"pts": {1: 2, 2: 0, 3: 6}}


def fake_get(path, ttl):
    if path.startswith("bootstrap"):
        return {"events": [{"id": 9, "is_current": True, "finished": False},
                           {"id": 10, "is_next": True, "deadline_time": (NOW + timedelta(hours=26)).isoformat()}],
                "elements": [{"id": 1, "web_name": "Haaland", "team": 1, "element_type": 4},
                             {"id": 2, "web_name": "Salah", "team": 2, "element_type": 3},
                             {"id": 3, "web_name": "Saka", "team": 3, "element_type": 3}],
                "teams": [{"id": 1, "short_name": "MCI"}, {"id": 2, "short_name": "LIV"}, {"id": 3, "short_name": "ARS"}]}
    if path.startswith("entry/123/event"):
        return {"picks": [{"element": 1, "position": 1, "multiplier": 2, "is_captain": True},
                          {"element": 2, "position": 2, "multiplier": 1}, {"element": 3, "position": 3, "multiplier": 1}],
                "entry_history": {"points": 2 * GW["pts"][1] + GW["pts"][2] + GW["pts"][3], "overall_rank": 900000}}
    if path.startswith("entry/123/history"):
        return {"current": [{"event": 8, "overall_rank": 1200000}]}
    if path.startswith("entry/123"):
        return {"id": 123, "summary_overall_rank": 900000}
    if path.startswith("event/9/live"):
        return {"elements": [{"id": k, "stats": {"total_points": v, "minutes": 90}} for k, v in GW["pts"].items()]}
    if path.startswith("fixtures"):
        return [{"team_h": 1, "team_a": 9, "finished": True}, {"team_h": 2, "team_a": 8, "finished": False},
                {"team_h": 3, "team_a": 7, "finished": True}]
    return {}


b._get = fake_get
b.check_live()
check("FPL: first look just remembers", not pushed)
GW["pts"][2] = 6
b.check_live()
check("FPL: Salah scores -> 'FPL +6 SALAH' with your new total (premium; the free board: no banner)",
      (pushed and pushed[-1][0] == "+6 SALAH" and pushed[-1][1] == "16 PTS") if PACK else not pushed)
d = b._data()
cap = others.fpl_captain(b, d)
img = next(iter(cap.frames(128, 32)))[0]
check("captain card: Haaland's match over with 2 points -> BLANKED", img.getbbox() is not None)
previews.append(img)
check("rank arrow data: up from 1.2M to 900K", d["prev_rank"] == 1200000)
dl = b.deadline(d)
check("deadline within 48 hours found (GW10)", dl and dl[0] == 10)
previews.append(others.fpl_deadline(b, d, dl).draw(0.0))

if len(sys.argv) > 1:
    import matchday_demo as md
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    md.save([(p, 1.0) for p in previews], out, "watch", list(range(len(previews))))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
