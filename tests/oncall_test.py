#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""On a call (W61): the timing, the calendar, goals that wait, the screen at night, and what goes on the panel.

    python3 tests/oncall_test.py [--show out.png]
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scoreboard import design, oncall                        # noqa: E402
from scoreboard.app import App                               # noqa: E402
from scoreboard.celebrate import Event as CelebrationEvent    # noqa: E402
from scoreboard.espn import Game, Team                       # noqa: E402
from scoreboard.leagues import LEAGUES                       # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


UK = ZoneInfo("Europe/London")
NOW = [datetime(2027, 1, 12, 10, 30, tzinfo=UK)]
ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:a
SUMMARY:Planning
DTSTART;TZID=Europe/London:20270112T110000
DTEND;TZID=Europe/London:20270112T113000
END:VEVENT
BEGIN:VEVENT
UID:b
SUMMARY:Straight on
DTSTART;TZID=Europe/London:20270112T113000
DTEND;TZID=Europe/London:20270112T120000
END:VEVENT
BEGIN:VEVENT
UID:c
SUMMARY:Lunch
TRANSP:TRANSPARENT
DTSTART;TZID=Europe/London:20270112T120000
DTEND;TZID=Europe/London:20270112T130000
END:VEVENT
BEGIN:VEVENT
UID:d
SUMMARY:Holiday
DTSTART;VALUE=DATE:20270112
DTEND;VALUE=DATE:20270113
END:VEVENT
BEGIN:VEVENT
UID:e
SUMMARY:One to one
RRULE:FREQ=WEEKLY;BYDAY=TU
DTSTART;TZID=Europe/London:20270105T150000
DTEND;TZID=Europe/London:20270105T153000
END:VEVENT
END:VCALENDAR
"""

tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nonCall: {meetings: true}\n"
            "boards:\n  - {type: clock}\n  - type: calendar\n    calendars: ['Work = https://example.org/work.ics', 'Home = https://example.org/home.ics']\n"
            % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: ICS if "work.ics" in str(key) else "BEGIN:VCALENDAR\nEND:VCALENDAR" if "home.ics" in str(key) else None
app.ctx.clock.now = lambda: NOW[0]
design.set_style("floodlight")
call = app.ctx.oncall
cal = next(b for b in app.boards if b.kind == "calendar")
cal.fetch()


def at(h, m=0, s=0):
    NOW[0] = datetime(2027, 1, 12, h, m, s, tzinfo=UK)


# ---------------------------------------------------------------- from the phone
at(10, 0)
check("nothing on: no sign", call.state() is None and not call.active())
call.start(minutes=30)
s = call.state()
check("half an hour: the sign, free at 10:30", s["phase"] == "on" and call.info()["until"] == "10:30" and call.info()["minutes"] == 30)
at(10, 28)
check("the last two minutes: NEARLY", call.state()["phase"] == "nearly")
at(10, 30)
check("then COME IN", call.state()["phase"] == "in" and not call.busy())
at(10, 31, 1)
check("...for a minute", call.state() is None)
call.start(minutes=15)
at(10, 35)
call.start(minutes=60)
check("tapped again: longer, from now", call.info()["until"] == "11:35" and call.info()["since"] == "10:31")
call.stop()
check("stopped: COME IN straight away", call.state()["phase"] == "in")
call.next()
check("Next: past it", call.state() is None)
call.configure({"comeIn": False})
call.start(minutes=15)
call.stop()
check("green light off: gone at once", call.state() is None)
call.configure({"meetings": True})
call.start(words="  baby | asleep ")
check("your own words, and until you stop it", call.state()["words"] == "BABY ASLEEP" and call.state()["until"] is None)
at(18, 36)
check("one that's forgotten stops after eight hours", call.state() is None or call.state()["phase"] == "in")
for wrong in ({"minutes": 0}, {"minutes": 999}, {"until": NOW[0] - timedelta(minutes=5)}):
    try:
        call.start(**wrong)
        check("not a time: %s" % wrong, False)
    except ValueError:
        check("not a time: %s" % list(wrong), True)
check("11:30 is today's, or tomorrow's", oncall.parse_until("11:30", datetime(2027, 1, 12, 10, 0, tzinfo=UK)).day == 12
      and oncall.parse_until("9.15", datetime(2027, 1, 12, 10, 0, tzinfo=UK)).day == 13)

# ---------------------------------------------------------------- a restart
at(9, 0)
call.start(minutes=45, words="revising")
again = oncall.OnCall(app.ctx, call.path)
check("a restart: still on, same words, same time", again.state()["words"] == "REVISING" and again.info()["until"] == "09:45")
call.stop()
call.next()

# ---------------------------------------------------------------- your meetings
at(10, 59, 50)
call.tick()
check("before the meeting: nothing", call.state() is None)
at(11, 0, 5)
call.tick()
check("the meeting: on, and two that run straight on are one", call.info()["until"] == "12:00" and call.info()["by"] == "meeting")
check("its name is never on the panel", call.state()["words"] == "ON A CALL")
at(12, 0, 30)
call.tick()
check("lunch is marked as free, and an all-day event isn't a call", call.on is None)
at(12, 5)
call.tick()
check("...and nothing afterwards", call.state() is None)
at(15, 5)
call.tick()
check("a weekly one", call.info()["until"] == "15:30")
call.stop()
call.next()
call.tick()
check("stopped: it doesn't come back for the same meeting", call.state() is None)
at(11, 10)
call.done = {}
call.configure({"meetings": True, "calendars": ["Home"]})
call.tick()
check("only the calendars that are ticked", call.state() is None)
call.configure({"meetings": True})
call.tick()
call.start(minutes=10)
check("your own tap wins over the calendar", call.info()["by"] == "phone" and call.info()["until"] == "11:20")
at(11, 21, 30)
call.tick()
check("...and that meeting's sign doesn't come back after it", call.state() is None)
call.done = {}
call.tick()
app.ctx.http.override = lambda key: "BEGIN:VCALENDAR\nEND:VCALENDAR"
cal._next_fetch = {}
cal.fetch()
call.tick()
check("the meeting's cancelled: it finishes", call.on is None and call.state()["phase"] == "in")
call.next()

# ---------------------------------------------------------------- the screen
at(23, 30)
app.set_screen(False)
check("the screen's off", not app.screen_on())
call.start(minutes=20)
check("one you start lights it", app.screen_on())
app.set_screen(False)
check("Screen off during it: off", not app.screen_on() and call.on is not None)
call.stop()
call.next()
call.on = {"since": NOW[0], "until": NOW[0] + timedelta(minutes=20), "words": "", "by": "meeting", "key": "x"}
call.dark = False
check("a meeting doesn't light it", not app.screen_on())
call.on = None
app.set_screen(True)

# ---------------------------------------------------------------- goals wait
at(15, 0)
soccer = next(lg for lg in LEAGUES.values() if lg.sport == "soccer")


def team(a, name, col, score):
    return Team(id=a, abbr=a, name=name, short_name=name, color=col, score=score)


def game(hs, as_, clock="74'", state="in", plays=(), **kw):
    g = Game(id="g1", start=NOW[0], state=state, detail=clock, clock=clock, period=2, home=team("HAR", "Harbour City", "1E7A5A", hs),
             away=team("IRO", "Ironbridge", "C8102E", as_), **kw)
    g.plays = list(plays)
    return g


HART = {"kind": "goal", "team": "HAR", "player": "Tom Hart", "clock": "58'"}
COLE = {"kind": "goal", "team": "IRO", "player": "Ben Cole", "clock": "71'"}
ev = lambda g, kind="score", mine=True: NS(kind=kind, game=g, key="epl", lg=soccer, mine=mine)      # noqa: E731
call.on_event(ev(game("1", "0", plays=[HART])))
check("not on a call: nothing's kept", call.waiting() == 0)
call.start(minutes=20)
call.on_event(ev(game("1", "0", plays=[HART]), mine=False))
check("somebody else's goal isn't kept", call.waiting() == 0)
call.on_event(ev(game("1", "0", plays=[HART])))
call.on_event(ev(game("2", "1", plays=[HART, COLE])))
call.on_event(ev(game("2", "1", "76'", plays=[HART, COLE]), "reading"))
check("two goals in one game: one to catch up on, as it stands", call.waiting() == 1 and call.missed["g1"].game.clock == "76'")
cards = call.take(["Harbour City"], 128, 32)
check("one card, once", len(cards) == 1 and cards[0][0].size == (128, 32) and call.take(["Harbour City"], 128, 32) == [])
call.on_event(ev(game("1", "0", hidden=True)))
check("a game you're recording stays hidden", call.waiting() == 0)
call.on_event(ev(game("1", "0", plays=[HART])))
app.spoiler_on(3600)
check("Spoiler mode: nothing's said", call.take(["Harbour City"], 128, 32) == [])
app.spoiler_off()
call.stop()
call.next()

# ---------------------------------------------------------------- on the panel, over everything
shown = []
real_show = app.display.show
app.display.show = lambda img: (shown.append(img.convert("RGB").copy()), real_show(img))[1]
celebrated = []
app._message = None                                          # (Spoiler mode's own note)
HAR, IRO = team("HAR", "Harbour City", "1E7A5A", "2"), team("IRO", "Ironbridge", "C8102E", "1")
app.ctx.celebrations.queue.append(CelebrationEvent("score", "GOAL", "soccer", HAR, IRO, "2", "1", True, True, "GOAL! 58'", {}, key=("g1", "2", "1")))
call.start(minutes=20)
t = threading.Thread(target=app._pass, daemon=True)
t.start()
time.sleep(1.0)
check("the sign's up, and says so on Home", app.current == "on a call" and len(shown) > 0)
red = shown[-1].getpixel((12, 6))
check("it's red", red[0] > 120 and red[1] < 60)
check("a goal's celebration is ticked off, not played", not app.ctx.celebrations.pending() and app._celebrations >= 1)
app.show_scene(oncall.Sign(lambda: None, app.ctx.clock.local), "cricket", "cricket")
time.sleep(0.7)
check("the board's own news is dropped", app._message is None and app.current == "on a call")
call.on_event(ev(game("2", "1", plays=[HART, COLE])))
call.stop()
call.next()
time.sleep(2.0)
check("afterwards: what you missed", app.current == "while on your call")
app.stopping = True
app.wake.set()
t.join(3)
app.stopping = False
app.wake.clear()
check("nothing else is on: it steps aside", app._call_round() is False)
app.display.show = real_show

# ---------------------------------------------------------------- from a phone or a Shortcut
port = 18000 + os.getpid() % 2000
app.cfg.setdefault("webUI", {})["port"] = port
from scoreboard.web import serve                             # noqa: E402
threading.Thread(target=serve, args=(app, port), daemon=True).start()
time.sleep(0.8)


def post(path, body=None):
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=json.dumps(body or {}).encode(),
                               headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=5) as f:
            return json.loads(f.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


at(16, 0)
check("a Shortcut: until 16:45", post("/api/oncall?until=16:45")["until"] == "16:45")
check("...and off", post("/api/oncall?off=1")["on"] is False)
check("the page: an hour, your words", post("/api/oncall", {"minutes": "60", "words": "Recording"})["words"] == "RECORDING")
check("a silly time says why", "minutes" in post("/api/oncall?minutes=soon")["error"])
post("/api/oncall", {"off": 1})
got = post("/api/oncall/settings", {"words": "Do not disturb", "comeIn": False, "calendars": ["Work", "Nobody"], "meetings": False})
check("settings are saved", got["settings"]["words"] == "DO NOT DISTURB" and "DO NOT DISTURB" in open(cfg).read()
      and got["settings"]["calendars"] == ["Work"])
with urllib.request.urlopen("http://127.0.0.1:%d/oncall" % port, timeout=5) as f:
    check("the page is there", b"Until I stop" in f.read())

# ---------------------------------------------------------------- words of every length fit
for w in ("ON A CALL", "RECORDING", "BABY ASLEEP", "DO NOT DISTURB PLEASE", "IN A MEETING WITH EVERYBODY", "SUPERCALIFRAGILISTICEXPIALI"):
    for W in (128, 64):
        im = oncall.sign(oncall.clean_words(w), "CALL_RED", 1.0, "FREE AT 11:30", "24 MIN", W=W)
        rows = oncall._lettering(w, W - 18, (255, 255, 255))
        check("%s on %d dots" % (w, W), im.size == (W, 32) and max(r.width for r in rows) <= W - 14)

if "--show" in sys.argv:
    from PIL import Image
    pics = [oncall.sign("ON A CALL", "CALL_RED", 1, "FREE AT 11:30", "24 MIN"), oncall.sign("NEARLY", "CALL_AMBER", 1, "FREE IN", "2 MIN"),
            oncall.sign("COME IN", "CALL_GREEN"), oncall.sign("BABY ASLEEP", "CALL_RED", 1, "QUIET PLEASE", "1:02:41"),
            oncall.sign("DO NOT DISTURB PLEASE", "CALL_RED", 1, "FREE AT 11:30", "24 MIN"), oncall.sign("ON A CALL", "CALL_RED", .1, "FREE AT 11:30", "24 MIN"),
            oncall.missed_card("", soccer, game("2", "1", plays=[HART, COLE]), True), oncall.missed_card("", soccer, game("2", "1", "FT", "post", plays=[HART]), False)]
    out = Image.new("RGB", (2 * 128 * 6 + 8, 4 * 200), (50, 50, 55))
    for i, p in enumerate(pics):
        out.paste(p.resize((768, 192), Image.NEAREST), (i % 2 * 776, i // 2 * 200))
    out.save(sys.argv[sys.argv.index("--show") + 1])

print("all good" if not bad else "PROBLEMS: %d" % len(bad))
sys.exit(1 if bad else 0)
