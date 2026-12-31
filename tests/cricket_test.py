#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Cricket (W27): reading ESPN's answers, finding your teams, what may be shown, and what counts as news. Every match here is
made up (cricket_data.py), in the shape ESPN's were in on 27 Dec 2026.

    python3 tests/cricket_test.py
"""
import copy
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cricket_data as D  # noqa: E402
from scoreboard import cricket as K  # noqa: E402
from scoreboard import cricketcards as C  # noqa: E402
from scoreboard import boardlist, design, premium, settings, slim, testcards  # noqa: E402
from scoreboard.app import App  # noqa: E402

design.set_style("floodlight")
good = True


def check(label, ok, got=None):
    global good
    print(("ok   " if ok else "FAIL ") + label + ("" if ok or got is None else "   got: %r" % (got,)))
    good &= bool(ok)


def read(pair):
    lg, page = pair
    return K.from_page(page, K.from_list(lg, lg["events"][0]))


# ---------------------------------------------------------------- your teams, however ESPN writes them
for key, name, want in (("England", "England", True), ("England", "England Women", False), ("England Women", "England Women", True), ("England", "England Lions", False),
                        ("England", "England Under-19s", False), ("Northamptonshire", "Northants Steelbacks", True), ("Northamptonshire", "Northamptonshire Women", False),
                        ("Northamptonshire Women", "Northants Women", True), ("Kent", "Kentucky", False), ("Warwickshire", "Birmingham Bears", True),
                        ("Surrey", "Surrey 2nd XI", False), ("Trent Rockets", "Trent Rockets (Men)", True), ("Trent Rockets", "Trent Rockets (Women)", False), ("", "England", False)):
    check("%s %s %s" % (key or "nothing", "is" if want else "isn't", name), K.same_team(key, name) is want)
check("eighteen counties to choose from", len(K.COUNTIES) == 18)
check("the Hundred's codes lose their (Men) and (Women)", [K.Side("1", "Trent Rockets (Men)", "TR-M").code, K.Side("1", "Trent Rockets (Women)", "TR-W").code] == ["TR", "TR"])
over_ = D.t20(state="in", status="RESULT", winner=1, say="Harbour won by 6 wickets")
check("ESPN still calling it live once there's a result: it's over", K.from_list(over_[0], over_[0]["events"][0]).state == "post")

# ---------------------------------------------------------------- one match, from the list and from its page
m = K.from_list(*[D.county()[0], D.county()[0]["events"][0]])
check("the list alone: 245-6 after 62.3", (m.now.total, m.overs, m.form, m.state, m.word) == ("245-6", "62.3", "fc", "in", ""), (m.now.total, m.overs, m.form))
m = read(D.county())
check("both batters, in order, and who's facing", [(b.name, b.runs, b.pos, b.facing) for b in m.batters] == [("HART", 84, 5, True), ("COLE", 12, 7, False)], m.batters)
check("the bowler and his figures", (m.bowler, m.figures) == ("REID", "2-61"))
check("this over: a dot, a four and a single", [b.label for b in m.this_over] == [".", "4", "1"] and not m.between_overs, [b.label for b in m.this_over])
check("every over's runs add up", sum(r for r, _ in m.now.per_over) == 245 and sum(w for _, w in m.now.per_over) == 6)
t = read(D.t20())
check("a chase: 23 from 14, 9.86 an over", (t.chasing, t.need, t.left, C.rate(t)) == (True, 23, 14, ("9.86", "AN OVER")), (t.chasing, t.need, t.left))
check("a wicket says who, how and for how many", (t.balls[-1].label, t.balls[-1].out, t.balls[-1].how, t.balls[-1].kind, t.balls[-1].out_for) == ("W", "COLE", "B MARSH", "bowled", 21), t.balls[-1])
h = read(D.match(form="hundred", sides=(D.HARB, D.IRON), tour="Coast Hundred", bpo=5, limit=20, innings=[dict(side=0, runs=120, wkts=5, overs=16.3)]))
check("the Hundred counts balls", h.form == "hundred" and h.overs == "83" and h.left == 17, (h.form, h.overs, h.left))
for text, side, want in (("247", 0, [("247", 10)]), ("247 & 106/4 (29 ov)", 0, [("247", 10), ("106-4", 4)]), ("480/7d", 0, [("480-7D", 7)]), ("", 0, []),
                         ("67 (12.4/20 ov, target 195)", 1, [("67", 10)]), ("0/0 (0.0 ov)", 0, [("0-0", 0)])):
    check("%r reads right" % text, [(i.total, i.wkts) for i in K._score(text, side)] == want, [(i.total, i.wkts) for i in K._score(text, side)])
for how, want in (("c Dale b Reid 18 (38b)", ("B REID", "caught")), ("lbw b Reid 4 (9b)", ("LBW REID", "lbw")), ("run out (Dale) 30 (22b)", ("RUN OUT", "run out")),
                  ("st &dagger;Dale b Reid 2 (4b)", ("B REID", "stumped")), ("c &dagger;Dale b Reid 0 (1b)", ("B REID", "caught")), ("b Reid 7 (8b)", ("B REID", "bowled"))):
    b = K._ball(D.ball(9, 2, "W", "Cole", 18, 0, 38, "Reid", how=how))
    check("out %s" % how, (b.how, b.kind) == want, (b.how, b.kind))
b = K._ball(D.ball(9, 2, "W", "Cole", 18, 0, 38, "Reid", how="run out (Dale) 41 (60b)", other=("Hart", 41)))
b2 = D.ball(9, 2, "W", "Cole", 18, 0, 38, "Reid", how="run out (Dale) 41 (60b)", other=("Hart", 41))
b2["dismissal"]["batsman"] = {"athlete": D.person("Hart")}
b2 = K._ball(b2)
check("run out at the other end: the right man, for what he'd made", (b2.out, b2.out_for) == ("HART", 41), (b2.out, b2.out_for))
check("an over with a wide in it isn't over at six", [K._ball(D.ball(5, n, s, "Hart", 1, 0, 1, "Reid")).done for n, s in ((6, "WD"), (6, "1"))] == [False, True])

over7 = D.ball(46, 7, "4", "Cole", 8, 4, 8, "Reid", done=True)
over7["over"].update(overs=45.6, balls=6)
check("...it's over at the seventh, when ESPN says it's complete", K._ball(over7).done)
first = D.ball(47, 2, "1", "Hart", 32, 1, 41, "Reid", balls=2)
check("and ESPN's 'balls: 2' two balls into an over doesn't finish it", not K._ball(first).done)

# ESPN keeps the parts of a match's page separately, so some are further on than others (27 Dec 2026)
part = dict(id="900100", form="fc", sides=(D.HARB, D.IRON), batters=[("Hart", 31, 40, 5, True), ("Cole", 8, 8, 8, False)], bowler=("Reid", 1, 44))
lag = read(D.match(innings=[dict(side=0, runs=190, wkts=7, overs=45.5, per=D.overs(190, 7, 46))], balls=[D.ball(46, 6, "4", "Cole", 8, 4, 8, "Reid", after=(194, 7), done=True)], **part))
check("the last ball's further on than the total: the total after it", (lag.now.total, lag.overs) == ("194-7", "46"), (lag.now.total, lag.overs))
lag = read(D.match(innings=[dict(side=0, runs=189, wkts=7, overs=45.5, per=D.overs(190, 7, 46))], balls=[], **part))
check("the overs add up to more than the total: what they add up to", lag.now.total == "190-7", lag.now.total)
lag = read(D.match(innings=[dict(side=0, runs=195, wkts=7, overs=46.1, per=D.overs(195, 7, 47))], balls=[D.ball(46, 6, "4", "Cole", 8, 4, 8, "Reid", after=(194, 7), done=True)], **part))
check("the total's further on than the last ball: the total", (lag.now.total, lag.overs, len(lag.this_over)) == ("195-7", "46.1", 1), (lag.now.total, lag.overs))
stale = read(D.match(innings=[dict(side=0, runs=188, wkts=7, overs=45.3)], balls=[D.ball(29, 6, ".", "Ward", 37, 0, 66, "Reid", after=(106, 4))], **part))
check("balls from two hours ago don't go under today's score", stale.now.total == "188-7" and not stale.fresh and stale.this_over == [] and C.live(stale).size == (128, 32))

# ---------------------------------------------------------------- the breaks, the clock and the day
NOTES = [(1, "Drinks: England - 60/1 in 15.0 overs (S Hart 30)"), (1, "Lunch: England - 101/2 in 28.0 overs (S Hart 40, S Cole 2)"), (1, "Tea: England - 190/4 in 57.0 overs (S Hart 80)"),
         (1, "End Of Day: England - 290/8 in 88.0 overs (S Hart 120)"), (2, "Innings Break: England - 315/10 in 94.2 overs (S Ward 3)"), (2, "Lunch: Australia - 30/1 in 12.0 overs (S Reid 9)")]
eng = dict(side=0, runs=315, wkts=10, overs=94.2, per=D.overs(315, 10, 95))
aus = dict(side=1, runs=62, wkts=2, overs=20.0, per=D.overs(62, 2, 20, 5))
two = read(D.match(day=2, innings=[eng, aus], notes=NOTES, batters=[("Dale", 20, 40, 3, True), ("Marsh", 5, 9, 4, False)]))
d = two.today()
check("day two starts where day one stopped", d.n == 2 and len(d.bars) == 95 - 88 + 20 and {b[2] for b in d.bars} == {0, 1}, (d.n, len(d.bars)))
check("lunch is after the overs bowled before it, with the score then", d.breaks == [(19, "LUNCH", "30-1")], d.breaks)
check("today's runs and wickets", (d.runs, d.wkts) == (sum(b[0] for b in d.bars), sum(b[1] for b in d.bars)))
check("the side batting is behind by the rest", two.behind() == "TRAIL BY 253", two.behind())
one = copy.deepcopy(two)
one.notes = [x for x in one.notes if "End Of Day" not in x[1]]
check("no close of play noted: no day page, rather than a wrong one", one.today() is None)
lunch = read(D.match(status="LUNCH", day=2, innings=[eng, aus], notes=NOTES))
at = datetime(2027, 7, 1, 12, 10, tzinfo=timezone.utc)
check("back at 13:40 at the ground is 12:40 UTC, on the second day", lunch.word == "LUNCH" and lunch.back(at) == datetime(2027, 7, 1, 12, 40, tzinfo=timezone.utc), lunch.back(at))
check("once it's gone by, no time is given", lunch.back(at + timedelta(hours=1)) is None)
for desc, want in (("Lunch", "LUNCH"), ("Innings break", "INNINGS BREAK"), ("Rain Delay", "RAIN"), ("Live", ""), ("In Progress", ""), ("Match delayed by bad light", "BAD LIGHT"), ("Beach ball on the outfield", "BEACH BALL ON")):
    check("%s: %s" % (desc, want or "they're playing"), K.word_for(desc, "in") == want, K.word_for(desc, "in"))
fourth = read(D.match(day=5, innings=[eng, dict(side=1, runs=290, wkts=10, overs=80.0), dict(side=0, runs=200, wkts=10, overs=60.0), dict(side=1, runs=132, wkts=7, overs=44.0)]))
check("the last innings: 94 to win, worked out from the other three", (fourth.need, fourth.target, fourth.chasing) == (94, 226, False), (fourth.need, fourth.target))
follow = read(D.match(day=4, innings=[dict(side=0, runs=500, wkts=8, overs=120.0, declared=True), dict(side=1, runs=200, wkts=10, overs=60.0), dict(side=1, runs=120, wkts=3, overs=40.0)]))
check("following on: 180 behind", follow.behind() == "TRAIL BY 180", follow.behind())
for say, want in (("England won by 5 wickets", "WON BY 5 WICKETS"), ("Harbour won by an innings and 47 runs", "WON BY INNS & 47 RUNS"), ("Match drawn", "DRAWN"), ("England won by 1 run", "WON BY 1 RUN"),
                  ("Match tied", "TIED"), ("Super Giants won by 5 wkts (2b rem)", "WON BY 5 WICKETS"), ("Harbour won by inns & 3 runs", "WON BY INNS & 3 RUNS"), ("Match abandoned without a ball bowled", "ABANDONED"), ("No result", "NO RESULT")):
    check("%s: %s" % (say, want), K.Match("1", "1", say=say).result() == want, K.Match("1", "1", say=say).result())

# ---------------------------------------------------------------- nonsense in, nothing out (and never an error)
for bad in ({}, {"sports": None}, {"sports": [{"leagues": [{"events": [{"id": "1", "competitors": [None, 3]}]}]}]}, {"sports": [{"leagues": [{"events": [{"id": "1", "competitors": [{"displayName": "England"}]}]}]}]}, [], "x"):
    svc = K.Cricket.__new__(K.Cricket)
    check("a broken list is no matches", svc._of(bad, ["England"]) == [])
lg, page = D.county()
light = K.from_list(lg, lg["events"][0])
for cut in ("rosters", "notes", "gameInfo"):
    p = copy.deepcopy(page)
    p.pop(cut)
    check("a page with no %s still has the score" % cut, K.from_page(p, light).now.total == "245-6")
p = copy.deepcopy(page)
p["header"]["competitions"][0]["commentaries"] = {"1": {}, "2": None, "3": {"sequence": "x"}}
check("a page with no balls in it draws", C.live(K.from_page(p, light)).size == (128, 32))
check("a page that's for something else isn't used", K.from_page({"header": {"competitions": []}}, light) is None)

# ---------------------------------------------------------------- trimming ESPN's answers loses nothing the board reads
for lg, page in (D.county(), D.t20(), D.match(day=2, innings=[eng, aus], notes=NOTES)):
    a = K.from_page(copy.deepcopy(page), K.from_list(lg, lg["events"][0]))
    lst = slim.answer(K.LIST + "?sport=cricket", copy.deepcopy(D.listing(lg)))
    lg2 = lst["sports"][0]["leagues"][0]
    b = K.from_page(slim.answer(K.PAGE % "1" + "?event=1", copy.deepcopy(page)), K.from_list(lg2, lg2["events"][0]))
    check("%s reads the same trimmed" % a.title, a == b)


# ---------------------------------------------------------------- everybody's runs and wickets, for the pack
card2 = D.match(innings=[dict(eng, side=0)])[1]
person_ = lambda n, runs, wkts, on=False: {"active": on, "activeName": "striker" if on else "player", "athlete": {"battingName": n, "lastName": n.split()[-1], "links": [1]},       # noqa: E731
                                       "linescores": [{"period": 1, "linescores": [D._stats(runs=str(runs))]}, {"period": 2, "linescores": [D._stats(wickets=str(wkts))]}, {"period": 3, "linescores": [D._stats(runs="7")]}]}
card2["rosters"] = [{"team": {"id": "1"}, "roster": [person_("JE Cole", 46, 0, True), person_("AB Hart", 0, 3)]}, {"team": {"id": "2"}, "roster": [person_("X Ward", 5, 1)]}, {"team": {"id": "99"}, "roster": [person_("Z Nobody", 5, 1)]}]
tally2 = {"JE Cole": (0, 53, 0), "AB Hart": (0, 7, 3), "X Ward": (1, 12, 1)}
check("each player's runs and wickets in the match", K._tally(card2, ["1", "2"]) == tally2, K._tally(card2, ["1", "2"]))
check("...and the same trimmed", K._tally(slim.answer(K.PAGE % "1" + "?event=1", copy.deepcopy(card2)), ["1", "2"]) == tally2)

# ---------------------------------------------------------------- the board, with a pretend ESPN
class Feed:
    """What ESPN says now; `asked` is every address it was asked for."""

    def __init__(self):
        self.leagues, self.pages, self.days, self.asked, self.down, self.quick = [], {}, {}, [], False, None

    def put(self, pair, eid="900100"):
        self.leagues, self.pages[eid] = [pair[0]], pair[1]

    def get(self, url, ttl=60.0, params=None, headers=None, essential=None):
        self.asked.append((url, dict(params or {}), ttl))
        if "/header" in url:
            return D.listing(*self.leagues)
        if url.endswith("/summary"):
            return None if self.down else self.pages.get(params["event"])
        if self.quick is not None and not params:
            return self.quick
        return self.days.get((params or {}).get("dates", ""), {})


def board(cfg="england: true", tz="Europe/London"):
    tmp = tempfile.mkdtemp()
    with open(tmp + "/c.yaml", "w") as f:
        f.write("timezone: %s\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s/d\nalmanac: {catchUpDays: 0}\nboards:\n  - {type: cricket, %s}\n" % (tz, tmp, cfg))
    app, feed = App(tmp + "/c.yaml", preview=True), Feed()
    app.ctx.http.get_json = feed.get
    return app, app.boards[0], feed


def images(scenes, n=2):
    out = []
    for sc in scenes:
        for i, (im, _) in enumerate(sc.frames(128, 32)):
            out.append(im)
            if i >= n:
                break
    return out


app, bd, feed = board("england: false, englandWomen: false, county: '', teams: [Harbour]")
svc = app.ctx.cricket
check("nothing on: the board steps aside", bd.scenes() == [])
feed.put(D.county())
svc.tick()
sc = bd.scenes()
check("on: the live board, then the old scoreboard", len(sc) >= 2 and all(im.size == (128, 32) for im in images(sc)), len(sc))
check("a match under way when the board starts is no news", svc.take() == [])
check("day one, while they're playing (ESPN: Day 1  Session 2)", svc.view(["Harbour"])[0].day == 1, svc.view(["Harbour"])[0].day)
check("the page is asked for plainly, no language or region (or ESPN's copy can be hours old)", {tuple(a[1]) for a in feed.asked if a[0].endswith("/summary")} == {("event",)})

now_ = [dict(side=0, runs=251, wkts=6, overs=62.4, per=D.overs(251, 6, 63))]
base = [D.ball(62, 6, "1", "Hart", 79, 1, 117, "Dale", done=True), D.ball(63, 1, ".", "Hart", 79, 0, 118, "Reid"), D.ball(63, 2, "4", "Hart", 83, 4, 119, "Reid"),
        D.ball(63, 3, "1", "Cole", 12, 1, 30, "Reid")]
news = base + [D.ball(63, 4, "6", "Hart", 90, 6, 121, "Reid"), D.ball(63, 5, "W", "Hart", 90, 0, 122, "Reid", how="b Reid 90 (122b)")]
feed.put(D.county(innings=now_, balls=news))
svc.tick()
got = svc.take()
check("a wicket is news; a six in a long match isn't", [(n.kind, n.name, n.how, n.runs, n.yours) for n in got] == [("wicket", "HART", "B REID", 90, False)], got)
svc.tick()
check("and only once", svc.take() == [])
hund = news + [D.ball(64, 1, "4", "Ward", 102, 4, 150, "Reid"), D.ball(64, 2, "2", "Cole", 50, 2, 80, "Reid"), D.ball(64, 3, "1", "Cole", 51, 1, 81, "Reid")]
feed.put(D.county(innings=[dict(side=0, runs=258, wkts=7, overs=63.3)], balls=hund))
svc.tick()
got = svc.take()
check("a hundred and a fifty, once each, as they're passed", [(n.kind, n.name, n.runs, n.balls) for n in got] == [("hundred", "WARD", 100, 150), ("fifty", "COLE", 50, 80)], got)
old = hund + [D.ball(65, 1, "W", "Cole", 51, 0, 82, "Reid", how="b Reid", at=time.time() - 3600)]
feed.put(D.county(innings=[dict(side=0, runs=258, wkts=8, overs=64.1)], balls=old))
svc.tick()
check("a ball from an hour ago isn't news", svc.take() == [])

late = old + [D.ball(65, 2, "W", "Dale", 3, 0, 5, "Reid", how="b Reid", at=time.time() - 100)]
feed.put(D.county(innings=[dict(side=0, runs=258, wkts=9, overs=64.2)], balls=late))
svc.tick()
check("one from a minute and a half ago is: that's how long ESPN takes", [n.name for n in svc.take()] == ["DALE"])
hours = D.county(innings=[dict(side=0, runs=101, wkts=2, overs=28.0)], status="LUNCH")
feed.leagues, feed.pages["900100"] = [D.county(innings=[dict(side=0, runs=259, wkts=9, overs=64.3)])[0]], hours[1]
svc.tick()
check("a page from hours ago (the first read after a gap): what the board had, not that", svc.view(["Harbour"])[0].now.runs >= 258 and not svc.view(["Harbour"])[0].word, svc.view(["Harbour"])[0].now)

feed.down = True
feed.put(D.county(innings=[dict(side=0, runs=260, wkts=8, overs=64.4)], balls=old))
svc._keep(K.from_list(feed.leagues[0], feed.leagues[0]["events"][0]))
check("one failed read of the page: the batters stay up", bool(svc.view(["Harbour"])[0].batters))
feed.down = False

# the tour's page has the score first; the match's own page has who and how, half a minute later
app, bd, feed = board("england: false, englandWomen: false, teams: [Harbour]")
svc = app.ctx.cricket
feed.put(D.county(balls=base))
feed.quick = D.tour_now(D.county(balls=base))
svc.tick()
got = lambda: svc.view(["Harbour"])[0]                      # noqa: E731
check("nothing new: the page can wait", [a[2] for a in feed.asked if a[0].endswith("/summary")][-1] == K.PAGE_SOON and (svc.tick(), [a[2] for a in feed.asked if a[0].endswith("/summary")][-1])[1] == K.PAGE_LATER)
feed.quick = D.tour_now(D.county(innings=[dict(side=0, runs=249, wkts=6, overs=62.4)]))
svc.tick()
check("four more on the tour's page: the total has them, the batters stay", (got().now.total, got().overs, got().batters[0].name) == ("249-6", "62.4", "HART"), (got().now.total, got().overs))
check("and the match's page is asked for sooner", [a[2] for a in feed.asked if a[0].endswith("/summary")][-1] == K.PAGE_SOON)
feed.quick = D.tour_now(D.county(innings=[dict(side=0, runs=249, wkts=7, overs=62.5)]))
svc.tick()
if premium.installed():
    check("a wicket there first: the total doesn't give it away before the celebration", got().now.wkts == 6, got().now.total)
    svc.held = {k: v - 60 for k, v in svc.held.items()}
    svc.tick()
    check("but it doesn't wait for ever", got().now.total == "249-7", got().now.total)
else:
    check("a wicket there first: up at once (there's no celebration to wait for)", got().now.total == "249-7", got().now.total)
feed.quick = D.tour_now(D.county(status="TEA", innings=[dict(side=0, runs=249, wkts=7, overs=62.5)]))
svc.tick()
check("tea, as soon as the tour's page says so", got().word == "TEA", got().word)
feed.quick = D.tour_now(D.county(innings=[dict(side=0, runs=240, wkts=6, overs=61.0)]))
svc.tick()
check("when it's behind, it's not believed", got().now.runs >= 245, got().now.total)
feed.quick = D.tour_now(D.county(state="post", status="RESULT", winner=0, say="Harbour won by 5 wkts (2b rem)"))
svc.tick()
check("a result there first", got().state == "post" and got().winner == 0 and got().result() == "WON BY 5 WICKETS", (got().state, got().result()))
hun = D.match(form="hundred", sides=(D.HARB, D.IRON), tour="The Hundred Men's Competition", bpo=5, limit=20, innings=[dict(side=0, runs=158, wkts=8, overs=20.0), dict(side=1, runs=140, wkts=5, overs=17.3, target=159)])
x = K.quicker(K.from_list(hun[0], hun[0]["events"][0]), K.from_tour("1", D.tour_now(hun))[0])
check("the Hundred: 17.3 is 88 balls, 12 left", (x.overs, x.left, x.need, K.from_tour("1", D.tour_now(hun))[0].form) == ("88", 12, 19, "hundred"), (x.overs, x.left, x.need))

# their hundred counts, their fifty doesn't; and the short games
app, bd, feed = board("england: false, englandWomen: false, teams: [Harbour]")
svc = app.ctx.cricket
feed.put(D.t20(), "900200")
svc.tick()
more = [D.ball(18, 1, "1", "Hart", 58, 1, 35, "Marsh", 2), D.ball(18, 5, "4", "Hart", 66, 4, 39, "Marsh", 2), D.ball(18, 6, "6", "Hart", 72, 6, 40, "Marsh", 2)]
feed.put(D.t20(need=13, left=12, balls=more), "900200")
svc.tick()
check("in a T20, your fours and sixes are news", [n.kind for n in svc.take()] == ["four", "six"])
check("a chase shows what's needed first", len(bd.scenes()) >= 2 and svc.view(["Harbour"])[0].need == 13)
feed.put(D.t20(need=0, left=5, state="post", status="RESULT", winner=1, say="Harbour won by 6 wickets"), "900200")
svc.tick()
won = svc.take()
check("winning is news, once", [(n.kind, n.name) for n in won] == [("won", "HARBOUR")], won)
svc.tick()
check("(once)", svc.take() == [])
check("the result stays up", len(bd.scenes()) >= 1)
svc.ended["900200"] -= 21 * 3600
check("until the next evening", bd.scenes() == [])

ir = board("england: false, englandWomen: false, teams: [Ironside]")
ir[2].put(D.t20(), "900200")
ir[0].ctx.cricket.tick()
ir[2].put(D.t20(need=13, left=12, balls=more + [D.ball(19, 1, "4", "Hart", 102, 30, 41, "Marsh", 2)]), "900200")
ir[0].ctx.cricket.tick()
got = ir[0].ctx.cricket.take()
check("their boundaries aren't news, their hundred is", [(n.kind, n.yours) for n in got] == [("hundred", False)], got)

# ---------------------------------------------------------------- hidden, held back, recorded
app, bd, feed = board("england: false, englandWomen: false, teams: [Harbour]")
svc = app.ctx.cricket
feed.put(D.county())
svc.tick()
app.ctx.set_spoiler(3600)
check("spoiler mode hides it", bd.scenes() == [])
app.ctx.set_spoiler(0)
held = [55.0]
app.ctx.tvsync.delay = lambda comp="": held[0]
check("TV Sync: 55 seconds behind is 40 more than ESPN is already", svc.delay() == 40.0)
check("nothing until your TV's caught up", svc.view(["Harbour"]) == [])
h = svc.hist["900100"]
h[0] = (h[0][0] - 60, h[0][1])
check("then it's there", [x.now.total for x in svc.view(["Harbour"])] == ["245-6"])
feed.put(D.county(innings=now_, balls=news))
svc.tick()
check("a wicket your TV hasn't shown isn't on the board, or news", [x.now.total for x in svc.view(["Harbour"])] == ["245-6"] and svc.take() == [])
h[-1] = (h[-1][0] - 60, h[-1][1])
svc.tick()
check("40 seconds later it's both", [x.now.total for x in svc.view(["Harbour"])] == ["251-6"] and [n.kind for n in svc.take()] == ["wicket"])

app.ctx.tvsync.delay = lambda comp="": 0.0
app.ctx.recording.has = lambda game_id: game_id == "900100"
check("a match you're recording is kept to itself", bd.scenes() == [])

# ---------------------------------------------------------------- which match, and before it starts
app, bd, feed = board("england: true, englandWomen: false")
app.ctx.clock.freeze(datetime(2027, 6, 30, 7, 0, tzinfo=timezone.utc))
pre = D.match(state="pre", status="SCHEDULED", say="Match scheduled to begin at 11:00")
feed.put(pre, "900001")
app.ctx.cricket.tick()
check("the morning of the match: who, where and when", len(bd.scenes()) >= 1 and bd.clock(app.ctx.clock.local(app.ctx.cricket.view(["England"])[0].start)) == "11:00")
app.ctx.clock.freeze(datetime(2027, 6, 29, 7, 0, tzinfo=timezone.utc))
check("not the day before", bd.scenes() == [])
check("no page is asked for until it starts", not any("/summary" in a[0] for a in feed.asked))

# ---------------------------------------------------------------- the series
app, bd, feed = board("england: true, englandWomen: false")
svc = app.ctx.cricket
app.ctx.clock.freeze(datetime(2027, 7, 21, 12, 0, tzinfo=timezone.utc))
cal = ("2027-06-18", "2027-06-30", "2027-07-08", "2027-07-21", "2027-07-29")
feed.days = {"": D.tour_day(calendar=cal), "20270618": D.tour_day(("t1", "1st Test", "test", (D.ENG, D.AUS), 0, "post", "England won by 5 wickets", "2027-06-18T10:00Z")),
             "20270630": D.tour_day(("t2", "2nd Test", "test", (D.AUS, D.ENG), 0, "post", "Australia won by 12 runs", "2027-06-30T10:00Z")),
             "20270708": D.tour_day(("t3", "3rd Test", "test", (D.ENG, D.AUS), None, "post", "Match drawn", "2027-07-08T10:00Z")),
             "20270729": D.tour_day(("t5", "5th Test", "test", (D.ENG, D.AUS), None, "pre", "Match scheduled to begin", "2027-07-29T10:00Z"))}
live4 = D.match(id="t4", title="4th Test", start="2027-07-21T10:00:00Z", innings=[dict(side=0, runs=50, wkts=1, overs=12.0)])
feed.put(live4, "t4")
svc.tick()
s = svc.series(svc.view(["England"])[0])
check("until the earlier Tests are known, no score is claimed", not s.sure)
for _ in range(6):
    svc.tick()
s = svc.series(svc.view(["England"])[0])
check("then: one each and a draw, with two to come", s.sure and (s.wins(0), s.wins(1)) == (1, 1) and [g["done"] for g in s.games] == [True, True, True, False, False], s)
n = len([a for a in feed.asked if "dates" in a[1]])
for _ in range(3):
    svc.tick()
check("each of the tour's days is asked for once", len([a for a in feed.asked if "dates" in a[1]]) == n == 5, n)
check("a day that isn't over yet is asked about again tomorrow, a finished one isn't", [svc.tours["90001"]["days"][d] for d in cal] == [1, 1, 1, 2, 2], svc.tours["90001"]["days"])
svc.tours["90001"]["at"] = 0.0
svc.tick()
check("(tomorrow)", [svc.tours["90001"]["days"][d] for d in cal] == [1, 1, 1, 0, 0], svc.tours["90001"]["days"])
svc2 = K.Cricket(app.ctx, os.path.dirname(svc.file))
check("and remembered after a restart", len(svc2.tours["90001"]["games"]) == 4, svc2.tours)
w = K.Series([], [{"form": f, "won": x, "done": True} for f, x in (("test", 0), ("t20", 1), ("t20", -1), ("odi", 0))])
check("the women's points: 4 for a Test, 2 for the rest, shared when nobody wins", (w.points(0), w.points(1)) == (7, 3), (w.points(0), w.points(1)))

# ---------------------------------------------------------------- the pictures, the settings and the test card
for name, x in (("a long match", two), ("a chase", t), ("the Hundred", h if isinstance(h, K.Match) else m), ("following on", follow), ("only the list", light)):
    check("%s draws at any second" % name, all(C.live(x, q).size == (128, 32) for q in (0, 3, 5)))
a, b = ("239", "5", "94", "12", "61", "5", "7"), ("245", "6", "", "12", "100", "5", "7")
check("the tins turn, and end on the new score", C.old_board(a, b, 0).tobytes() != C.old_board(a, b, .3).tobytes() != C.old_board(a, b, 3).tobytes() == C.old_board(b, b).tobytes())
check("Add a board has Cricket, with England on", boardlist.new_board({"kind": "cricket"}) == {"type": "cricket", "england": True, "englandWomen": True, "county": ""})
check("every setting has its words", {p for p, *_ in settings.BOARD_FIELDS["cricket"]} >= {"england", "englandWomen", "county", "teams", "oldScoreboard", "moments", "boundaries", "matchPages"})
check("T15 is on the Colours page", "t15" in testcards.CARDS)
shots = 0
for im, _ in testcards.scene(app, "t15").frames(128, 32):
    shots += 1
    if shots > 3:
        break
check("and plays", shots > 3)
small = board("england: false, englandWomen: false, teams: [Harbour]")
small[2].put(D.county())
small[0].ctx.cricket.tick()
small[0].ctx.width = 64
check("a 64-wide panel scrolls the score", len(small[1].scenes()) == 1)

print("\nAll good" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
