#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Easing off when a site says "too many requests" (HTTP 429).

The board must: stop asking a site that said so (for as long as the site says, or 1, 2, 4, 8,
10 minutes), ask a little less often for your live game and much less often for everything else
while easing, come back one step at a time after good answers, remember it across a restart,
pause the Almanac backfill and the table work, and say so on the Health page.

    python3 tests/throttle_test.py
"""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
from email.utils import formatdate

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from scoreboard import health, net  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.net import Http, Throttled  # noqa: E402
from scoreboard.replay import VirtualTime  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


HOST = "site.api.espn.com"
URL = "https://%s/apis/site/v2/sports/rugby/267979/scoreboard" % HOST
OTHER = "https://%s/apis/site/v2/sports/soccer/eng.1/scoreboard" % HOST
DATA = {"events": []}

# ---------------------------------------------------------------- 1. a refusal stops the asking
vt = VirtualTime(1_800_000_000.0).__enter__()
try:
    calls = []
    mode = {"refuse": True, "retry_after": None}

    def ov(key):
        calls.append(key)
        if mode["refuse"]:
            raise Throttled(mode["retry_after"])
        return DATA

    h = Http()
    h.override = ov
    h.rng = lambda: 0.0                                   # no random extra, so the waits can be checked exactly
    check("a fresh Http isn't easing", not h.easing() and not h.easing(HOST) and h.slowdowns() == {})
    # a first answer, so there's something to fall back on
    mode["refuse"] = False
    h.get_json(URL, ttl=20)
    check("first answer fetched", len(calls) == 1)
    vt.now += 30
    mode["refuse"] = True
    r = h.get_json(URL, ttl=20)
    check("a refusal serves the last good answer", r == DATA and len(calls) == 2)
    check("...and starts easing", h.easing(HOST) and h.slowdowns()[HOST]["step"] == 1)
    check("...for a minute (first wait)", 59 <= h.slowdowns()[HOST]["until"] - vt.now <= 61)
    check("...counted once", h.slowdowns()[HOST]["hits24"] == 1)
    n = len(calls)
    for _ in range(40):                                  # 40 more tries inside the wait: none reaches the site
        vt.now += 1
        h.get_json(URL, ttl=1)
        h.get_json(OTHER, ttl=1)
    check("nothing is asked of the site during the wait", len(calls) == n)
    check("Health has the host's status as a failure the board is easing off, not many failures",
          h.status[HOST]["failed"] <= 3)

    # the wait ends: one try. A second refusal doubles the wait
    vt.now += 30
    h.get_json(URL + "?probe0", ttl=1)                    # (an address not held from before)
    check("after the wait, the site is tried again", len(calls) == n + 1)
    check("a second refusal: step 2, two minutes", h.slowdowns()[HOST]["step"] == 2
          and 119 <= h.slowdowns()[HOST]["until"] - vt.now <= 121)
    check("...counted twice", h.slowdowns()[HOST]["hits24"] == 2)

    # the waits keep doubling up to ten minutes
    waits = []
    for i in range(6):
        vt.now = h.slowdowns()[HOST]["until"] + 1
        h.get_json(URL + "?probe%d" % (i + 1), ttl=1)
        waits.append(round(h.slowdowns()[HOST]["until"] - vt.now))
    check("waits double to a ten-minute ceiling (%s)" % waits, waits[:2] == [240, 480] and max(waits) <= 601
          and waits[-1] == 600)
    check("...and the step stops at its ceiling", h.slowdowns()[HOST]["step"] == net.MAX_STEP)

    # Retry-After is followed when it asks for more, and capped
    h2 = Http()
    h2.override = ov
    h2.rng = lambda: 0.0
    mode["retry_after"] = 300.0
    t0 = vt.now
    h2.get_json(URL, ttl=1)
    check("the site's own Retry-After (300 s) is followed", 299 <= h2.slowdowns()[HOST]["until"] - t0 <= 301)
    h3 = Http()
    h3.override = ov
    h3.rng = lambda: 0.0
    mode["retry_after"] = 99999.0
    h3.get_json(URL, ttl=1)
    check("...up to half an hour at most", h3.slowdowns()[HOST]["until"] - vt.now <= net.RETRY_AFTER_MAX + 1)
    h4 = Http()
    h4.override = ov
    h4.rng = lambda: 0.0
    mode["retry_after"] = 5.0
    h4.get_json(URL, ttl=1)
    check("a short Retry-After doesn't shorten our own first wait", h4.slowdowns()[HOST]["until"] - vt.now >= 59)

    # requests already on their way when the first refusal came don't escalate it
    h5 = Http()
    h5.override = ov
    h5.rng = lambda: 0.0
    mode["retry_after"] = None
    h5.get_json(URL, ttl=1)
    h5._throttle(URL, None)                              # a second, simultaneous refusal
    h5._throttle(URL, None)
    check("simultaneous refusals count as one", h5.slowdowns()[HOST]["step"] == 1 and h5.slowdowns()[HOST]["hits24"] == 1)

    # ------------------------------------------------------------ 2. easing: how often it asks
    calls.clear()
    h6 = Http()
    h6.override = ov
    h6.rng = lambda: 0.0
    mode["refuse"] = False
    h6.get_json(URL, ttl=20)                              # live-rate, yours
    h6.get_json(OTHER, ttl=120)                           # an idle league
    mode["refuse"] = True
    vt.now += 5
    h6._throttle(OTHER, None)                            # ESPN says slow down (a minute)
    vt.now += 90                                         # the wait is over
    mode["refuse"] = False
    calls.clear()
    h6.get_json(URL, ttl=20, essential=True)              # 90 s old: past 20 x 1.5
    check("your live game's data is still fetched after the wait", len(calls) == 1)
    h6.get_json(OTHER, ttl=120)                           # 95 s old against 120 x 2 = 240
    check("an idle league's data is held longer while easing", len(calls) == 1)
    vt.now += 100                                         # 195 s old: under 240 s
    h6.get_json(OTHER, ttl=120)
    check("...still held at 195 s", len(calls) == 1)
    vt.now += 60                                          # 255 s old
    h6.get_json(OTHER, ttl=120)
    check("...and fetched once it's older than twice its time", len(calls) == 2)
    h6._throttle(OTHER, None)                             # (good answers had already eased it back to normal: refused again)
    vt.now = h6.slowdowns()[HOST]["until"] + 1
    calls.clear()
    h6.get_json(URL, ttl=20, essential=True)              # fetched now
    check("(setup) fetched after the second wait", len(calls) == 1)
    calls.clear()
    vt.now += 25                                          # 25 s: past 20 s, under 30 s
    h6.get_json(URL, ttl=20, essential=True)
    check("your live game: a little less often (25 s old is held: 20 s x 1.5 = 30 s)", len(calls) == 0)
    vt.now += 10
    h6.get_json(URL, ttl=20, essential=True)
    check("...but not held back for long (35 s old is fetched)", len(calls) == 1)
    with h6.essential():
        calls.clear()
        vt.now += 31
        h6.get_json(URL, ttl=20)
    check("`with http.essential()` marks a poll as your live game's", len(calls) == 1)

    # ------------------------------------------------------------ 3. coming back
    h7 = Http()
    h7.override = ov
    h7.rng = lambda: 0.0
    mode["refuse"] = True
    h7.get_json(URL, ttl=1)
    mode["refuse"] = False
    vt.now = h7.slowdowns()[HOST]["until"] + 1
    for i in range(5):
        vt.now += 1
        h7.get_json(URL + "?%d" % i, ttl=1)
    check("good answers alone don't end the easing at once (it takes a couple of minutes)", h7.easing(HOST))
    vt.now += 130
    for i in range(3):
        vt.now += 1
        h7.get_json(URL + "?b%d" % i, ttl=1)
    check("after good answers and two minutes it's back to normal", not h7.easing(HOST))
    check("...the 24-hour count stays for the Health page", h7.slowdowns()[HOST]["hits24"] == 1
          and not h7.slowdowns()[HOST]["easing"])
    vt.now += 25 * 3600
    check("...and drops out after a day", HOST not in h7.slowdowns())

    # from a high step it comes back one step at a time
    h8 = Http()
    h8.override = ov
    h8.rng = lambda: 0.0
    mode["refuse"] = True
    for _ in range(4):
        vt.now = max(vt.now, h8.slowdowns().get(HOST, {}).get("until") or 0) + 1
        h8.get_json(URL, ttl=1)
    check("four refusals: step 4", h8.slowdowns()[HOST]["step"] == 4)
    mode["refuse"] = False
    vt.now = h8.slowdowns()[HOST]["until"] + 1
    steps = []
    for i in range(30):
        vt.now += 45
        h8.get_json(URL + "?r%d" % i, ttl=1)
        steps.append(h8.slowdowns().get(HOST, {}).get("step", 0))
    check("...and recovers down the steps, not in one go (%s)" % sorted(set(steps), reverse=True),
          sorted(set(steps), reverse=True) == [4, 3, 2, 1, 0][:len(set(steps))] and steps[-1] == 0 and 3 in steps)

finally:
    vt.__exit__(None, None, None)


# ---------------------------------------------------------------- 2b. which requests count as your live game's
from types import SimpleNamespace  # noqa: E402
import demo as _demo  # noqa: E402
from scoreboard import espn as _espn  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

_vt = VirtualTime(1_800_000_000.0).__enter__()
try:
    e = _espn.ESPN(Http(), None)
    e.tvsync = SimpleNamespace(watching=lambda g: g.involves(["BAT"]), fast=lambda: True)
    games = _espn.parse_scoreboard(_demo.PREM).games            # Bath v Leicester is live in the sample data
    prem, epl = LEAGUES["prem"], LEAGUES["epl"]
    check("before any of your games is seen live, nothing is 'yours'", not e._ess(prem, 10))
    e._note_mine(epl, [g for g in games if not g.involves(["BAT"])])
    check("other live games don't make a competition 'yours'", not e._ess(epl, 10) and not e._ess(prem, 10))
    e._note_mine(prem, games)
    check("a live game of yours makes its competition 'yours'", e._ess(prem, 10) and e._ess(prem, 20))
    check("...only for live-rate requests", not e._ess(prem, 120) and not e._ess(prem, 900))
    check("...and not for the league next door", not e._ess(epl, 10))
    _vt.now += 400
    check("...for five minutes after it was last seen", not e._ess(prem, 10))
finally:
    _vt.__exit__(None, None, None)

# ---------------------------------------------------------------- 4. across a restart (real clock)
folder = tempfile.mkdtemp()
h9 = Http()
h9.set_disk(folder)
h9.rng = lambda: 0.0
h9._throttle(URL, None)                              # (saves its state next to the cached answers)
h9._throttle(URL, None)
check("the state is saved to the disk folder", os.path.exists(os.path.join(folder, net.SLOW_FILE)))
h10 = Http()
h10.set_disk(folder)
check("a restart carries on easing off", h10.easing(HOST))
check("...and on waiting", h10.slowdowns().get(HOST, {}).get("waiting") is True)
check("...and keeps the count", h10.slowdowns().get(HOST, {}).get("hits24") == 1)
h10.override = lambda key: DATA
check("...without asking the site during the wait", h10.get_json(URL, ttl=1) is None)
with open(os.path.join(folder, net.SLOW_FILE), "w") as f:       # a restart long after the wait ended
    json.dump({HOST: {"step": 2, "until_wall": time.time() - 600, "hits": [time.time() - 700]}}, f)
h12 = Http()
h12.set_disk(folder)
h12.override = lambda key: DATA
check("a restart after the wait asks again, still easing", h12.get_json(URL, ttl=1) == DATA and h12.easing(HOST))
with open(os.path.join(folder, net.SLOW_FILE), "w") as f:
    f.write("{not json")
h11 = Http()
h11.set_disk(folder)
check("an unreadable state file is ignored", not h11.easing())

# ---------------------------------------------------------------- 5. the real HTTP path
class Handler(http.server.BaseHTTPRequestHandler):
    reply = (429, {"Retry-After": "120"})
    hits = 0

    def do_GET(self):
        Handler.hits += 1
        code, headers = Handler.reply
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        body = b'{"events": []}'
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/x" % srv.server_port
host = "127.0.0.1:%d" % srv.server_port
try:
    h = Http(timeout=5)
    h.rng = lambda: 0.0
    Handler.reply = (429, {"Retry-After": "120"})
    check("a real 429 gives no data", h.get_json(base, ttl=1) is None)
    check("...is eased off, not counted as an ordinary failure", h.easing(host))
    check("...for the Retry-After it gave (120 s)", 118 <= h.slowdowns()[host]["until"] - time.time() <= 122)
    before = Handler.hits
    h.get_json(base + "?a=1", ttl=1)
    h.get_json(base, ttl=1)
    check("...and nothing more is sent to the site", Handler.hits == before)
    check("the ESPN-style status line says what happened",
          "slow down" in net.friendly(Throttled(None)) and "429" in net.friendly(Throttled(None)))

    h = Http(timeout=5)
    Handler.reply = (503, {})
    h.get_json(base, ttl=1)
    check("a plain 503 is an ordinary failure, not a slow-down", not h.easing(host))
    h = Http(timeout=5)
    Handler.reply = (503, {"Retry-After": "30"})
    h.get_json(base, ttl=1)
    check("a 503 with Retry-After is a slow-down", h.easing(host))
    h = Http(timeout=5)
    Handler.reply = (500, {})
    h.get_json(base, ttl=1)
    check("a 500 is an ordinary failure", not h.easing(host))
    h = Http(timeout=5)
    Handler.reply = (200, {})
    check("a 200 is data", h.get_json(base, ttl=1) == {"events": []} and not h.easing(host))
    h = Http(timeout=5)
    Handler.reply = (429, {})
    check("get_bytes is covered too", h.get_bytes(base, quiet=True) is None and h.easing(host))
finally:
    srv.shutdown()

check("Retry-After in seconds", net.retry_after_seconds("90") == 90.0)
d = net.retry_after_seconds(formatdate(time.time() + 120, usegmt=True))
check("Retry-After as a date", d is not None and 115 <= d <= 121)
check("Retry-After missing or junk", net.retry_after_seconds(None) is None and net.retry_after_seconds("soon") is None
      and net.retry_after_seconds("") is None)

# ---------------------------------------------------------------- 6. Health says so
now = time.time()
src = [{"name": "ESPN scores, tables and news", "short": "ESPN", "host": HOST, "state": "warn", "ok_ago": 40,
        "fail_ago": 5, "error": "The site asked us to slow down (429) - easing off", "ok": 90, "failed": 1,
        "slow": {"easing": True, "waiting": True, "until": now + 300, "step": 2, "hits24": 2, "last": now - 5,
                 "in_secs": 300, "ago": 5}}]
hl = health.headline({"sources": src, "events": {"competitions": [{"league": "PREM", "state": "fail", "ago": 400}]},
                      "boot": {}})
check("the headline says ESPN asked us to slow down (%s)" % hl["text"], "ESPN: asked us to slow down" in hl["text"])
check("...with the time it's easing until", "until " in hl["text"])
check("...as a warning, not a failure", hl["level"] == "warn")
check("...without 'no answer for' noise or a pile of competition warnings",
      "no answer" not in hl["text"] and "PREM" not in hl["text"])
src[0]["slow"] = {"easing": False, "waiting": False, "until": None, "step": 0, "hits24": 1, "last": now - 3000,
                  "in_secs": None, "ago": 3000}
src[0]["state"] = "ok"
src[0]["fail_ago"] = 3000
hl = health.headline({"sources": src, "events": {}, "boot": {}})
check("once it's back to normal the headline is All good", hl["text"] == "All good")

# the Health page's source line reads the same fields
page = open(os.path.join(ROOT, "scoreboard", "health_page.py"), encoding="utf-8").read()
check("the Health page shows the slow-down line", "asked to slow down '+sl.hits24" in page and "Easing off after being asked" in page)

# ---------------------------------------------------------------- 7. background work waits
from scoreboard.app import App  # noqa: E402
import demo  # noqa: E402

out = tempfile.mkdtemp()
cfg = os.path.join(out, "c.yaml")
with open(cfg, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "webUI: {enabled: false}\nsportsDefaults: {favoriteTeams: [Northampton Saints]}\n"
            "almanac: {catchUpDays: 30}\nboards:\n  - {type: clock}\n"
            "  - {type: countdown, team: Northampton Saints, leagues: [prem]}\n"
            "  - {type: league, league: prem}\n" % os.path.join(out, "data"))
app = App(cfg, preview=True)
asked = []


def ov2(key):
    asked.append(key)
    return demo.override(key)


app.ctx.http.override = ov2
if PACK:  # (premium)
    al = app.ctx.almanac
    al._catch_t = -1e9
    first = al.catch_up()
    check("the Almanac backfill runs normally (%s)" % first, first is not None)
    app.ctx.http._throttle("https://%s/x" % HOST, None)
    al._catch_t = -1e9
    n = len(asked)
    check("...and waits while ESPN has asked us to slow down", al.catch_up() is None and len(asked) == n)
app.ctx.http._throttle("https://%s/x" % HOST, None)
res = app.ctx.results
res.need = {"prem": object()}
res._step_t = -1e9
check("the table work waits too", res.step() is None)
check("the same Http is easing for ESPN only", app.ctx.http.easing(HOST) and not app.ctx.http.easing("api.met.no"))

# ---------------------------------------------------------------- a one-off address isn't eased off for ever
_vt2 = VirtualTime(1_800_100_000.0).__enter__()
try:
    pic = "https://upload.wikimedia.org/wikipedia/commons/x/crest.png"

    def refuse(key):
        raise Throttled(None)
    h = Http()
    h.override = refuse
    h.rng = lambda: 0.0
    check("a picture address on the Crests page refused once: easing off that site",
          h.get_bytes(pic) is None and h.easing("upload.wikimedia.org"))
    _vt2.now += 60 + net.IDLE_FORGET - 5
    check("...still, just under an hour after its minute's wait", h.easing("upload.wikimedia.org"))
    _vt2.now += 10
    check("...not after an hour with nothing asked of it (the refusal still counted for the day)",
          not h.easing("upload.wikimedia.org") and h.slowdowns()["upload.wikimedia.org"]["easing"] is False
          and h.slowdowns()["upload.wikimedia.org"]["hits24"] == 1)
    h2 = Http()
    h2.override = refuse
    h2.rng = lambda: 0.0
    h2.get_json(URL, ttl=600)
    for _ in range(12):                                    # ESPN, still wanted every 10 minutes for two hours
        _vt2.now += 600
        h2.get_json(URL, ttl=600)
    check("a site the board keeps wanting stays eased off (step %d)" % h2.slowdowns()[HOST]["step"],
          h2.easing(HOST))
    app.ctx.http.status["upload.wikimedia.org"] = {"ok": 0, "failed": 1, "fail_at": _vt2.now - 2 * 3600,
                                                    "error": "asked us to slow down (429)"}
    res.need = {}                                         # (the stand-in league above)
    src = {x["host"]: x for x in health.report(app)["sources"]}
    check("Health shows it grey, not red, once it hasn't been asked for an hour: %s" % src["upload.wikimedia.org"]["state"],
          src["upload.wikimedia.org"]["state"] == "idle")
    page = open(os.path.join(ROOT, "scoreboard", "health_page.py"), encoding="utf-8").read()
    check("...as 'Last asked ..., no answer · not needed since'", "not needed since" in page and "'idle'?'none'" in page)
finally:
    _vt2.__exit__()

print("\nALL GOOD" if good else "\nFAILURES ABOVE")
sys.exit(0 if good else 1)
