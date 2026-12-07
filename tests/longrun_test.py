#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The 72-hour run (scoreboard/longrun.py): readings, pruning, and the verdict on made-up runs."""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import longrun  # noqa: E402

FAILS = []


def check(cond, text):
    print(("ok   " if cond else "FAIL ") + text)
    if not cond:
        FAILS.append(text)


class FakeApp:
    stopping = False


def run(tmp, hours=72, rss=lambda h: 120.0, pct=lambda h: 99.5, temp=lambda h: 55.0, events=None, t0=1_800_000_000):
    """A run of readings every 10 minutes; events maps an hour to 'crash' / 'update' / 'watchdog'."""
    path = os.path.join(tmp, "longrun.jsonl")
    if os.path.exists(path):
        os.remove(path)
    lr = longrun.LongRun(FakeApp(), tmp)
    up, restarts, dog, ver = 0, 0, 0, "2026.11.08.3"
    events = dict(events or {})
    for i in range(int(hours * 6) + 1):
        h = i / 6.0
        ev = events.pop(int(h), None) if h == int(h) else None
        if ev:
            up = 0
            if ev == "update":
                restarts += 1
                ver = "2026.11.09.1"
            elif ev == "watchdog":
                restarts += 1
                dog += 1
        lr.note({"t": t0 + i * 600, "up": up, "rss_mb": rss(h), "threads": 14, "fds": 30, "temp_c": temp(h),
                 "throttled": False, "load": 0.6, "scroll_pct": pct(h), "sweep_pct": pct(h), "worst_ms": 22,
                 "restarts": restarts, "watchdog": dog, "version": ver})
        up += 600
    return lr, t0 + int(hours * 6) * 600


def by(rep, what):
    return next((c for c in rep["checks"] if c["what"] == what), None)


def main():
    tmp = tempfile.mkdtemp()
    try:
        lr, end = run(tmp)
        rep = lr.report(end)
        check(rep["done"] and rep["ok"] and rep["hours"] == 72.0, "a steady 72 hours passes (%s)" % rep["hours"])
        check(len(rep["checks"]) == 5, "five checks: %s" % [c["what"] for c in rep["checks"]])

        lr, end = run(tmp, rss=lambda h: 100.0 + h * 1.0)      # +24 MB a day: a leak
        m = by(lr.report(end), "Memory")
        check(m and not m["ok"] and "+16" in m["text"], "a leak fails memory: %s" % (m or {}).get("text"))
        lr, end = run(tmp, rss=lambda h: 100.0 + h * 0.5)      # +12 MB a day: +9.7% at this size, over the 5% limit
        m = by(lr.report(end), "Memory")
        check(m and not m["ok"] and "+9.7%" in m["text"], "a slower leak, +12 MB a day, fails too: %s" % (m or {}).get("text"))
        lr, end = run(tmp, rss=lambda h: 100.0 + 4.0 * int(h // 24))         # +4 MB a day: settling, inside 5%
        m = by(lr.report(end), "Memory")
        check(m and m["ok"], "a board still settling (+4 MB a day) passes: %s" % (m or {}).get("text"))

        lr, end = run(tmp, rss=lambda h: 60.0 if h < 1 else 120.0)   # the first hour fills caches
        m = by(lr.report(end), "Memory")
        check(m and m["ok"], "the first hour's growth isn't counted: %s" % (m or {}).get("text"))

        # like with like (16 Nov 2026): quiet mornings, busy evenings, the same every day - it levels off
        lr, end = run(tmp, rss=lambda h: 90.0 if h < 9 else (125.0 if h % 24 >= 18 or h >= 9 + 9 else 90.0 + (h - 9) * 4))
        m = by(lr.report(end), "Memory")
        check(m and m["ok"] and "+0.0%" in m["text"], "a board that fills up on its first evening and levels off passes: %s"
              % (m or {}).get("text"))
        lr, end = run(tmp, rss=lambda h: 100.0 + 20.0 * int(h // 24))        # each day's peak 20 MB up on the last
        m = by(lr.report(end), "Memory")
        check(m and not m["ok"], "each day's peak higher than the last fails: %s" % (m or {}).get("text"))
        lr, end = run(tmp, hours=30, rss=lambda h: 100.0 + h)
        m = by(lr.report(end), "Memory")
        check(m and m["ok"] and m.get("waiting"), "no verdict before there are two days to compare: %s" % (m or {}).get("text"))
        lr, end = run(tmp, hours=30, rss=lambda h: 100.0 + 5 * h)
        m = by(lr.report(end), "Memory")
        check(m and not m["ok"] and "doubled" in m["text"], "...unless memory has doubled: %s" % (m or {}).get("text"))

        lr, end = run(tmp, pct=lambda h: 92.0 if 30 < h < 31 else 99.0)
        p = by(lr.report(end), "Frame pacing")
        check(p and not p["ok"] and "92.0" in p["text"], "a jerky hour fails pacing: %s" % (p or {}).get("text"))

        lr, end = run(tmp, events={40: "watchdog"})
        r = by(lr.report(end), "Restarts")
        check(r and not r["ok"] and "1 by the watchdog" in r["text"], "a watchdog restart fails: %s" % (r or {}).get("text"))

        lr, end = run(tmp, events={40: "crash"})
        r = by(lr.report(end), "Restarts")
        check(r and not r["ok"] and "1 unexplained" in r["text"], "a crash fails: %s" % (r or {}).get("text"))

        lr, end = run(tmp, events={20: "update"}, rss=lambda h: 120.0)
        rep = lr.report(end)
        r = by(rep, "Restarts")
        check(r and r["ok"], "an update you installed is fine: %s" % (r or {}).get("text"))
        check(rep["hours"] == 52.0 and not rep["done"],
              "...and starts a new run: the new version's 52 hours, not finished (%s h)" % rep["hours"])
        m = by(rep, "Memory")
        check(m and "120 MB an hour in" in m["text"], "memory is judged from an hour into the new version (%s)" % (m or {}).get("text"))
        lr, end = run(tmp, events={20: "update"}, pct=lambda h: 90.0 if h < 20 else 99.5)
        p = by(lr.report(end), "Frame pacing")
        check(p and p["ok"], "the old version's slow frames don't count against the new one (%s)" % (p or {}).get("text"))

        lr, end = run(tmp, temp=lambda h: 83.0 if h == 50 else 60.0)
        t = by(lr.report(end), "Temperature")
        check(t and not t["ok"], "83°C fails: %s" % (t or {}).get("text"))

        lr, end = run(tmp, hours=10)
        rep = lr.report(end)
        check(not rep["done"] and rep["hours"] == 10.0, "10 hours in, still running")

        lr, end = run(tmp, hours=200)                     # eight days kept, the verdict on the last three
        rows = lr.rows()
        check((rows[-1]["t"] - rows[0]["t"]) <= longrun.KEEP, "kept to eight days (%d readings)" % len(rows))
        check(lr.report(end)["hours"] == 72.0, "the verdict covers the last 72 hours")

        csv = lr.csv().splitlines()
        check(csv[0].startswith("time,up,rss_mb") and len(csv) == len(rows) + 1, "the CSV has a row a reading")

        # a real reading on this machine has the fields the card needs
        class App:
            stopping = False
        real = longrun.LongRun(App(), tmp).reading()
        check(real["rss_mb"] and real["threads"] >= 1 and "watchdog" in real, "a real reading: %s MB, %d threads" % (
            real["rss_mb"], real["threads"]))

        # where the memory is (the 11-14 Nov run: +24% in evening steps): the C library asked to give
        # back what's free, then the answers and crests held and Python's own count, in each reading
        from types import SimpleNamespace as NS
        app2 = App()
        app2.ctx = NS(http=NS(held=lambda: 12, held_kb=lambda: 3400), logos=NS(held=lambda: 80))
        r2 = longrun.LongRun(app2, tmp).reading()
        check(r2["answers"] == 12 and r2["answers_kb"] == 3400 and r2["crests"] == 80 and r2["py_blocks_k"] > 0
              and (r2["trim_mb"] is None or r2["trim_mb"] >= -5), "the memory breakdown: %s" % {
                  k: r2[k] for k in ("trim_mb", "answers", "answers_kb", "crests", "py_blocks_k")})
        lr.note(r2)
        head = lr.csv().splitlines()[0]
        check(head.endswith("trim_mb,answers,answers_kb,crests,py_blocks_k,cpu_top"), "...and in the CSV")
        page = open(os.path.join(os.path.dirname(HERE), "scoreboard", "health_page.py"), encoding="utf-8").read()
        check("Didn't pass: " in page and "Not passed yet" not in page,
              "a finished run that failed says so, and which checks (not 'Not passed yet')")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("all good" if not FAILS else "PROBLEMS")
    # which threads used the processor (26 Nov 2026): a busy named thread is named, with its seconds
    import threading as _th
    lr2 = longrun.LongRun.__new__(longrun.LongRun)
    lr2.cpu_top()
    stop = _th.Event()

    def spin():
        while not stop.is_set():
            sum(range(2000))
    busy = _th.Thread(target=spin, name="busy-board", daemon=True)
    busy.start()
    time.sleep(0.6)
    top = lr2.cpu_top() or ""
    stop.set()
    busy.join()
    check(top.split(";")[0].startswith("busy-board="), "the busiest thread is named in the reading: %r" % top)
    # a thread Python didn't start (the LED library's refresh thread) is "panel": listed last, never
    # ranked, so it can't hide the others (30 Nov). Stand-in: a busy thread hidden from threading
    hidden = _th.Thread(target=spin, name="hidden", daemon=True)
    stop.clear()
    hidden.start()
    real = _th.enumerate
    _th.enumerate = lambda: [t for t in real() if t is not hidden]
    try:
        lr2.cpu_top()
        time.sleep(0.6)
        top = lr2.cpu_top() or ""
    finally:
        _th.enumerate = real
        stop.set()
        hidden.join()
    parts = [x.split("=")[0] for x in top.split("; ")]
    check(parts[-1] == "panel" and "other" not in parts and len(parts) <= 6,
          "threads Python didn't start are \"panel\", last: %r" % top)
    check("cpu_top" in lr.csv().splitlines()[0], "...and it's a column of the 72-hour CSV")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
