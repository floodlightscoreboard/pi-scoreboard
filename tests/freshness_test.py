#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Live-mode freshness and an honest Health page (audit P0.4).

A recorded Saints match is replayed with ESPN going quiet for 3 minutes mid-match
(release scenario 5): the live card must show how old its score is, Health must say
"ESPN: no answer for 3 min" at the top, and Live events must give ESPN's last real
answer rather than the board's last try. Once ESPN answers again, everything is back
to normal within one poll. The live round, the break from your game and the
Director's spots get the same check, and the rules themselves are checked
(live data after a minute, everything else after staleAfter).

    python3 tests/freshness_test.py
"""
import os
import sys
import tempfile
from datetime import datetime
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import demo  # noqa: E402
import matchday_demo as md  # noqa: E402
from scoreboard import design, freshness, health, recorder as rmod, replay  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.app import App  # noqa: E402
from scoreboard.net import Http  # noqa: E402
from scoreboard.scenes import Stale  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()

# ---------------------------------------------------------------- 1. the rules
ESPN_LIVE = "https://site.api.espn.com/apis/site/v2/sports/rugby/267979/scoreboard?dates=20261027"
TABLE = "https://site.api.espn.com/apis/v2/sports/rugby/267979/standings"
up = {"on": True}


def ov(key):
    if not up["on"]:
        raise ConnectionError("down")
    return {"k": key}


ctx = SimpleNamespace(stale_after=300.0)
with replay.VirtualTime(1_800_000_000.0) as vt:
    http = Http()
    http.override = ov
    ctx.http = http
    with freshness.watch(ctx) as rec:
        http.get_json(ESPN_LIVE, ttl=20)
        http.get_json(TABLE, ttl=1800)
    check("fresh data: not marked", freshness.stale_age(ctx, rec) == 0 and freshness.data_age(rec) == 0)
    up["on"] = False
    ages = {}
    for secs in (60, 90, 180):
        vt.now = 1_800_000_000.0 + secs
        with freshness.watch(ctx) as rec:
            got = http.get_json(ESPN_LIVE, ttl=20)
            http.get_json(TABLE, ttl=1800)
        ages[secs] = freshness.stale_age(ctx, rec)
    check("ESPN quiet: the last live score is still handed out", got == {"k": ESPN_LIVE})
    check("live data is out of date a minute after it was due: 60 s quiet no, 90 s yes (%s)" % ages,
          ages[60] == 0 and 85 <= ages[90] <= 95 and 175 <= ages[180] <= 185)
    with freshness.watch(ctx) as rec:
        http.get_json(TABLE, ttl=1800)
    check("...but a table (refreshed every 30 min) isn't, 3 minutes on", freshness.stale_age(ctx, rec) == 0)
    ctx.stale_after = 30.0
    with freshness.watch(ctx) as rec:
        http.get_json(ESPN_LIVE, ttl=20)
    check("a shorter staleAfter (30 s) applies to live data too", freshness.stale_age(ctx, rec) > 0
          and freshness.limits(ctx) == (30.0, 30.0))
    ctx.stale_after = 0
    with freshness.watch(ctx) as rec:
        http.get_json(ESPN_LIVE, ttl=20)
    check("staleAfter 0 still means never mark", freshness.stale_age(ctx, rec) == 0)
    ctx.stale_after = 300.0
    with freshness.watch(ctx) as rec:
        http.get_json(ESPN_LIVE + "&never=1", ttl=20)
        http.get_json(ESPN_LIVE, ttl=20)
    check("an answer that never came is counted (%d)" % rec["missed"], rec["missed"] == 1)
    check("the flight recorder gets the stalest age (%d s)" % freshness.data_age(rec), 175 <= freshness.data_age(rec) <= 185)
    marked = freshness.mark(ctx, ["a", "b"], {"late": 400.0, "age": 420.0, "live_late": 0, "live_age": 0, "missed": 0})
    check("marking wraps each scene once", all(isinstance(m, Stale) and m.age == 420.0 for m in marked) and
          all(m is n for m, n in zip(freshness.mark(ctx, marked, {"late": 999.0, "age": 999.0}), marked)))

# ---------------------------------------------------------------- 2. record a match, as on the day
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data"))
from zoneinfo import ZoneInfo  # noqa: E402
tz = ZoneInfo("Europe/London")
KO = datetime(2026, 10, 27, 15, 0, tzinfo=tz).timestamp()
SCRIPT = [(-1800, ("pre",)),
          (0, ("in", "0", "0", "1'", "1'", 30, 1)),
          (420, ("in", "7", "0", "8'", "8'", 450, 1)),
          (1500, ("in", "7", "7", "26'", "26'", 1530, 1)),
          (1700, ("in", "14", "7", "29'", "29'", 1730, 1)),        # scored during the stall
          (2400, ("in", "14", "7", "HT", "HT", 2400, 1))]


def state_at(t):
    cur = SCRIPT[0][1]
    for at, st in SCRIPT:
        if t >= KO + at:
            cur = st
    return md.game(*cur)


def ov_match(key):
    if "/rugby/267979/scoreboard" in key and "dates=" in key and "dates=20261027" not in key:
        return {"leagues": demo.PREM["leagues"], "events": []}
    return md.override(key)


app = App(cfg, preview=True)
app.ctx.http.override = ov_match
rec = app.ctx.recorder
with replay.VirtualTime(KO - 1800) as vt:
    t = KO - 1800
    while t <= KO + 2500:
        vt.now = t
        app.ctx.clock.freeze(datetime.fromtimestamp(t, tz))
        md.STATE["prem"] = state_at(t)
        app.ctx.events.poll()
        rec.poll()
        t += 10
    rec.stop_session()
files = rec.files()
check("a recording to replay (%s)" % (files[0]["name"] if files else "-"), len(files) == 1)
data = rmod.read(rec.path_of(files[0]["name"]))

# ---------------------------------------------------------------- 3. replay it with ESPN quiet for 3 minutes
STALL = KO + 1600                       # 26' to 29': the 14-7 try lands while ESPN is quiet
a2 = App(replay.config_for(data, tempfile.mkdtemp(dir=tmp)), preview=True)
seen = {}


def look(p):
    t = p.t - STALL
    if t in (-10, 50, 100, 180, 190, 200):
        fr = p.live_frames()
        b = next((b for b in p.app.boards if getattr(b, "fav_sticky", False) and b.fav_live()), None)
        sc = b.fresh(b.sticky_scenes) if b is not None else []
        hl = health.report(p.app)["headline"]
        ev = {c["league"]: c for c in health.report(p.app)["events"]["competitions"]}
        seen[t] = {"frame": fr[0][2] if fr else None, "score": (fr[0][1].home.score, fr[0][1].away.score) if fr else None,
                   "minute": fr[0][1].clock if fr else None,
                   "scenes": sc, "headline": hl, "events": ev.get("Prem") or next(iter(ev.values()), {}),
                   "sticky": p.app._sticky()}


with replay.Player(a2, data) as p:
    p.stall(STALL, 185)                 # the looks at +0 ... +180 s get no answer
    p.run(step=10, start=KO + 1200, until=STALL + 240, on_step=look)

before, s50, s100, s180, after = seen.get(-10), seen.get(50), seen.get(100), seen.get(180), seen.get(190)
check("before the stall: the live card is drawn as normal (%s)" % (before and "-".join(before["score"])),
      before and before["frame"] is not None and not any(isinstance(s, Stale) for s in before["scenes"]))
check("50 s into the stall: no age yet (one poll late is no news)",
      s50 and not any(isinstance(s, Stale) for s in s50["scenes"]))
check("100 s in: the live card shows its age", s100 and s100["scenes"] and all(isinstance(s, Stale) for s in s100["scenes"]))
st = [s for s in (s180 or {}).get("scenes", []) if isinstance(s, Stale)]
check("3 minutes in: every live-game scene shows the age (%s)" % (
      ", ".join("%dM" % (s.age // 60) for s in st) or "-"), st and all(175 <= s.age <= 200 for s in st))
check("...in the run loop's own path too (App._sticky)", s180 and s180["sticky"] and
      all(isinstance(s, Stale) for s in s180["sticky"]))
img = s180 and s180["frame"]
if img is not None:
    W, H = img.size
    from scoreboard.scenes import age_text
    tag_w = design.font("label").width(age_text(180)) + 3
    lit_tag = any(img.getpixel((x, y)) != (0, 0, 0) for x in range(W - tag_w + 2, W) for y in range(0, 6))
    rail = {img.getpixel((x, H - 1)) for x in range(1, W - 1)}
    check("...the frame: '3M' top right and, in Floodlight, a grey Rail (%s)" % (rail,),
          lit_tag and (not design.floodlight() or rail == {design.c("RULE")}))
    img.save(os.path.join(os.environ.get("FRESHNESS_OUT") or tmp, "stale_live_card.png"))
check("...and the score stays the last one ESPN gave (%s), the try during the stall not invented" % (
      s180 and "-".join(s180["score"])), s180 and s180["score"] == ("7", "7"))
check("...and the minute stays where it was (%s before, %s at 100 s, %s at 3 minutes): it doesn't run on beside "
      "a frozen score" % (before and before["minute"], s100 and s100["minute"], s180 and s180["minute"]),
      before and s100 and s180 and before["minute"] == s100["minute"] == s180["minute"] == "26'")
hl = s180 and s180["headline"]
check("Health's top line: %r" % (hl and hl["text"]), hl and hl["level"] in ("warn", "fail") and
      hl["text"].startswith("ESPN: no answer for 3 min"))
ev = s180 and s180["events"]
check("Live events: ESPN's last real answer (%s s ago), not the last try (%s s ago), in red" % (
      ev and ev.get("ago"), ev and ev.get("asked")),
      ev and ev.get("state") == "fail" and ev.get("ago") is not None and 175 <= ev["ago"] <= 200
      and ev.get("asked") is not None and ev["asked"] <= 10)
check("one poll after ESPN answers again: the age is gone and the new score is there (%s)" % (
      after and "-".join(after["score"])), after and not any(isinstance(s, Stale) for s in after["scenes"])
      and after["score"] == ("14", "7"))
check("...with ESPN's minute again (%s)" % (after and after["minute"]), after and after["minute"] == "29'")
s200 = seen.get(200)
check("...and Health says %r" % (s200 and s200["headline"]["text"]),
      s200 and s200["headline"]["level"] == "ok" and s200["headline"]["text"] == "All good"
      and s200["events"].get("state") == "ok")

# ---------------------------------------------------------------- 4. the other live paths
NOW = datetime(2026, 10, 24, 16, 0, tzinfo=tz)
cfg2 = os.path.join(tmp, "cfg2.yaml")
with open(cfg2, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data2"))
a3 = App(cfg2, preview=True)
up3 = {"on": True}


def ov3(key):
    if not up3["on"] and "site.api.espn.com" in key:
        raise ConnectionError("down")
    return demo.override(key)


a3.ctx.http.override = ov3
league = next(b for b in a3.boards if getattr(b, "kind", "") == "league")
shown = []
a3.play = lambda scenes, transition=False, why=None: shown.append((list(scenes), why))
with replay.VirtualTime(NOW.timestamp()) as vt:
    a3.ctx.clock.freeze(NOW)
    league.safe_scenes()
    live = [g for g in league._scoreboard().games if g.live and not g.involves(league.favs)]
    check("demo: other live games in the league (%d)" % len(live), len(live) >= 1)
    g = live[0]
    if PACK:  # (premium)
        a3.ctx.director.on = lambda: True
        a3.ctx.director.spot = lambda just="", matchday=False: SimpleNamespace(key=league.key, mine=False, label="close, late", game=g, lg=league.lg, reasons=[],
                                                               score=60)
        a3.ctx.director._shown.clear()      # (the ledger would skip games the board's turn just showed)
        a3._live_round()
        a3._director_spot()
        fresh_ok = shown and not any(isinstance(s, Stale) for sc, _ in shown for s in sc)
        check("ESPN answering: the live round and a Director spot are drawn as normal (%d showings)" % len(shown), fresh_ok)
        shown.clear()
        up3["on"] = False
        vt.now = NOW.timestamp() + 200
        a3.ctx.clock.freeze(datetime.fromtimestamp(vt.now, tz))
        a3.ctx.director._shown.clear()
        a3._live_round()
        a3._director_spot()
        kinds = [w[0] for _, w in shown]
        marked = [all(isinstance(s, Stale) for s in sc) and sc for sc, _ in shown]
        check("ESPN quiet 3 minutes: the live round and the Director's spot show their age (%s)" % ", ".join(kinds),
              "live_round" in kinds and "director" in kinds and all(marked))
        check("...and the flight recorder is told how old (%s s)" % [w[4] for _, w in shown],
              all(len(w) > 4 and w[4] >= 170 for _, w in shown))
        shown.clear()
        st = league.safe_scenes()
        check("a league board's own turn: marked after a minute for live scores now, not 5 (%d scenes)" % len(st),
              st and all(isinstance(s, Stale) for s in st))

# ---------------------------------------------------------------- 5. the headline's rules
base = {"sources": [], "events": {"competitions": []}, "smooth": {}, "throttled": None, "temp_c": 50}
check("nothing wrong: All good", health.headline(base)["text"] == "All good")
r = dict(base, sources=[{"short": "ESPN", "host": "site.api.espn.com", "state": "warn", "ok_ago": 30, "fail_ago": 5},
                        {"short": "Weather", "host": "api.met.no", "state": "fail", "ok_ago": 7200, "fail_ago": 4000}])
check("one failed read (answered 30 s ago), or a site last tried an hour ago: not news (%r)" % health.headline(r)["text"],
      health.headline(r)["text"] == "All good")
r = dict(base, sources=[{"short": "a.espncdn.com", "host": "a.espncdn.com", "state": "fail", "ok_ago": None, "fail_ago": 5},
                        {"short": "x.com", "host": "x.com", "state": "fail", "ok_ago": None, "fail_ago": 5}])
check("a missing logo, or a picture address pasted on the Logos page: not news (%r)" % health.headline(r)["text"],
      health.headline(r)["text"] == "All good")
r = dict(base, sources=[{"short": "ESPN", "host": "site.api.espn.com", "state": "warn", "ok_ago": 420, "fail_ago": 5},
                        {"short": "FPL", "host": "fantasy.premierleague.com", "state": "warn", "ok_ago": 100, "fail_ago": 20}], temp_c=72)
h = health.headline(r)
check("worst first: %r (%s)" % (h["text"], h["level"]),
      h["level"] == "fail" and h["text"] == "ESPN: no answer for 7 min · FPL: no answer for 1 min · Pi warm (72°C)")
r = dict(base, events={"competitions": [{"league": "Prem", "state": "fail", "ago": 300}, {"league": "EPL", "state": "ok"}]})
check("one competition's scores stopped while ESPN answers the rest: %r" % health.headline(r)["text"],
      health.headline(r)["text"] == "ESPN: no Prem scores for 5 min")
r = dict(base, config_error="bad", sources=[{"short": "Spotify", "state": "warn", "ok_ago": None, "fail_ago": 0,
                                             "setup": "needs a one-off sign-in"}])
check("a config problem leads, a set-up note follows: %r" % health.headline(r)["text"],
      health.headline(r)["text"] == "config.yaml has a problem · Spotify: needs a one-off sign-in")
r = dict(base, sources=[{"short": "Spotify", "state": "warn", "ok_ago": None, "fail_ago": 0,
                         "setup": "needs a one-off sign-in"}])
h = health.headline(r)
check("a new board with Spotify ticked but not signed in: still All good, the note listed under it (%r, %s, %s)" % (
      h["text"], h["level"], [i["level"] for i in h["items"]]),
      h["text"] == "All good" and h["level"] == "ok" and [i["level"] for i in h["items"]] == ["ok", "note"]
      and "Guide" in h["items"][1]["why"])

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
