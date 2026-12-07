#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Behaviour goldens (audit section 15's first guardrail): real matches replayed before every release.

Each recording in tests/recordings/ (trimmed to your games with tools/trim_recording.py) is
replayed through the whole board on a virtual clock, with TV Sync set as it was on the day, and
what the board decided is written down:

    events       every kick-off, score, ruled-out, half and full time of your games, and when
    celebrations what played, at what score, and how big (small / normal / big)
    walk-outs    when each played
    glance       the edge colours as they changed
    director     its top three games every five minutes
    captions     the Pulse captions at full time
    tv sync      how long after ESPN sent each score the board let it out (never before the delay)

The record is compared with the approved one in tests/behaviour/, like the golden pictures:

    python3 tests/behaviour_test.py            check (fails on any change, and on a score let out early)
    python3 tests/behaviour_test.py approve    write the record as the new approved one
    python3 tests/behaviour_test.py show NAME  print a record

Recordings are ESPN's data for personal testing, so they're kept out of git and the package;
without them this test says so and passes.
"""
import json
import os
import shutil
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

RECORDINGS = os.path.join(HERE, "recordings")
APPROVED = os.path.join(HERE, "behaviour")
STEP = 10.0


def replay(path: str) -> dict:
    from scoreboard import design, pulse, recorder, replay as rp, walkout
    from scoreboard.app import App
    from scoreboard.leagues import LEAGUES
    rec = recorder.read(path)
    head = rec["header"]
    tmp = tempfile.mkdtemp()
    try:
        design.set_style("floodlight")
        app = App(rp.config_for(rec, tmp), preview=True)
        ctx = app.ctx
        tv = head.get("tvsync") or {}
        src, base = tv.get("source") or "off", tv.get("delay")
        walkout._spawn = lambda fn, *a: fn(*a)                  # the walk-out's own thread, inline
        out = {"events": [], "celebrations": [], "walkouts": [], "glance": [], "director": [], "captions": {},
               "tvsync": {"source": src, "lags": []}}
        games = set((head.get("trimmed") or {}).get("games") or [])
        seen = {}

        def note_event(ev):
            g = ev.game
            if str(g.id) not in games:
                return
            seen[str(g.id)] = (ev.key, ev.lg, g)
            out["events"].append([round(p.t - p.first), ev.kind, "%s %s-%s %s" % (
                g.home.abbr, g.home.score or 0, g.away.score or 0, g.away.abbr), ev.side or ""])
        ctx.events.subscribe(note_event, rp.KINDS)
        shown = []
        real_show = app.show_scene

        def show_scene(scene, label, source="message"):
            shown.append((round(p.t - p.first), label, source))
            return real_show(scene, label, source)
        app.show_scene = show_scene
        with rp.Player(app, rec, tvsync=(src, base) if src != "off" and base is not None else None) as p:
            for c in tv.get("comps") or []:                    # the measured delays per competition
                if "delay" in c and c.get("comp"):
                    ctx.tvsync.delays[ctx.tvsync._key(src, c["comp"])] = float(c["delay"])
            last_glance = None
            cel = ctx.celebrations

            def on_step(pl):
                nonlocal last_glance
                gl = getattr(app, "glance", None)
                if gl is not None:
                    gl._at = -1e9
                    st = gl.state()
                    if st != last_glance:
                        out["glance"].append([round(pl.t - pl.first), [list(x) if x else None for x in st]])
                        last_glance = st
                if int(pl.t - pl.first) % 300 < STEP:
                    try:
                        top = ctx.director.rank()[:3]
                    except Exception:
                        top = []
                    out["director"].append([round(pl.t - pl.first), [[r.label, r.score] for r in top]])
            orig_push = cel._push

            def push(ev, key):
                before = len(cel.queue)
                orig_push(ev, key)
                if len(cel.queue) > before:
                    out["celebrations"].append([round(p.t - p.first), ev.kind, ev.what, "%s %s-%s %s" % (
                        ev.left.abbr, ev.lscore, ev.rscore, ev.right.abbr), getattr(ev, "level", "normal")])
            cel._push = push
            p.run(step=STEP, on_step=on_step)
            # captions at full time, from the last match page of each of your games
            favs = list(getattr(ctx.director, "favs", []) or [])
            for gid, (key, lg, g) in sorted(seen.items()):
                try:
                    summ = ctx.espn.summary(lg, gid, ttl=0) or {}
                except Exception:
                    summ = {}
                plays = summ.get("plays") or []
                left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
                mine = next((t for t in (left, right) if any(t.matches(f) for f in favs)), None)
                fav = next((f for f in favs if mine is not None and mine.matches(f)), "")
                try:
                    caps = pulse.captions(g, lg, plays, left, right, mine.id if mine else "", final=g.state == "post",
                                          room=pulse.caption_room(left, right), nick=pulse.nickname(fav))
                except Exception as e:
                    caps = [([("error: %s" % e, "plain")], None)]
                out["captions"]["%s %s-%s %s" % (g.home.abbr, g.home.score, g.away.score, g.away.abbr)] = \
                    [pulse.caption_text(c) for c, _ in caps]
            # TV Sync: each score of yours let out how long after ESPN first sent it
            first = {}
            for t, k, d in rec["answers"]:
                if "/scoreboard" not in k:
                    continue
                for e in (d or {}).get("events") or []:
                    if str(e.get("id")) not in games:
                        continue
                    comp = (e.get("competitions") or [{}])[0]
                    sc = tuple(str(c.get("score") or 0) for c in sorted(comp.get("competitors") or [],
                                                                         key=lambda c: c.get("homeAway") != "home"))
                    first.setdefault((str(e.get("id")), sc), t)
            for t_rel, kind, what, side in out["events"]:
                if kind != "score":
                    continue
                gid = next((g for g, (_, _, gm) in seen.items() if what.startswith(gm.home.abbr + " ")), None)
                if gid is None:
                    continue
                score = tuple(what.split(" ")[1].split("-"))
                t0 = first.get((gid, score))
                if t0 is None:
                    continue
                lg = seen[gid][1]
                from scoreboard.tvsync import comp_of
                delay = ctx.tvsync.base_delay(comp_of(lg))
                out["tvsync"]["lags"].append([what, round(p.first + t_rel - t0), delay])
        out["walkouts"] = [s for s in shown if s[2] == "walkout"]
        out["misses"] = len(p.misses)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def early(rec: dict) -> list:
    """Scores let out sooner after ESPN sent them than the delay allows (a poll's slack)."""
    return [x for x in rec["tvsync"]["lags"] if x[1] < x[2] - STEP]


def summary(name: str, rec: dict) -> str:
    lv = {}
    for c in rec["celebrations"]:
        lv[c[4]] = lv.get(c[4], 0) + 1
    lags = [x[1] for x in rec["tvsync"]["lags"]]
    return ("%s: %d events, %d celebrations %s, %d walk-outs, %d glance changes, captions %s, scores let out "
            "%s s after ESPN (median %s)" % (name, len(rec["events"]), len(rec["celebrations"]), lv,
                                            len(rec["walkouts"]), len(rec["glance"]), list(rec["captions"].values()),
                                            "%d-%d" % (min(lags), max(lags)) if lags else "-",
                                            statistics.median(lags) if lags else "-"))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    files = sorted(f for f in os.listdir(RECORDINGS) if f.endswith(".jsonl.gz")) if os.path.isdir(RECORDINGS) else []
    if not files:
        print("no recordings in tests/recordings (they stay on the build machine): nothing to replay")
        print("all good")
        return 0
    if mode == "show":
        name = sys.argv[2]
        print(json.dumps(json.load(open(os.path.join(APPROVED, name + ".json"))), indent=1))
        return 0
    good = True
    os.makedirs(APPROVED, exist_ok=True)
    for f in files:
        name = f[:-len(".jsonl.gz")]
        got = replay(os.path.join(RECORDINGS, f))
        got = json.loads(json.dumps(got))
        print(summary(name, got))
        bad = early(got)
        if bad:
            good = False
            print("FAIL %s: let out before the delay: %s" % (name, bad))
        path = os.path.join(APPROVED, name + ".json")
        if mode == "approve":
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(got, fh, indent=1)
            print("ok   %s approved" % name)
            continue
        if not os.path.exists(path):
            good = False
            print("FAIL %s: no approved record yet (python3 tests/behaviour_test.py approve)" % name)
            continue
        want = json.load(open(path, encoding="utf-8"))
        diffs = [k for k in want if want.get(k) != got.get(k)]
        if diffs:
            good = False
            for k in diffs:
                w, g = want.get(k), got.get(k)
                if isinstance(w, list) and isinstance(g, list):
                    gone = [x for x in w if x not in g][:5]
                    new = [x for x in g if x not in w][:5]
                    print("FAIL %s: %s changed (%d -> %d)%s%s" % (name, k, len(w), len(g),
                                                                  "\n      was: %s" % gone if gone else "",
                                                                  "\n      now: %s" % new if new else ""))
                else:
                    print("FAIL %s: %s changed\n      was: %s\n      now: %s" % (name, k, w, g))
        else:
            print("ok   %s: the board behaves as approved" % name)
    print("all good" if good else "PROBLEMS")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
