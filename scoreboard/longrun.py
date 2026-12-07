# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The 72-hour run (audit section 14, "Runtime stability"): the board keeping an eye on itself.

Every 10 minutes a reading goes into data/longrun.jsonl (kept 8 days): the process's memory, its
threads and open files, the Pi's temperature and any throttling, the load, frame pacing while
scrolling and between boards, the slowest frame (ever, and in the last 10 minutes), late frames
by cause (Python tidying memory, drawing, or other work), and the restart count. Health's "72-hour run"
card checks the last three days against the audit's targets:

    memory     each day's busiest moment within 5% of the day before's (from two days in; doubled = fail)
    pacing     at least 97% of frames on time, scrolling and between boards
    restarts   no watchdog restart (an update you install isn't counted)
    heat       under 80°C and never throttled

and /longrun.csv downloads the readings. Nothing leaves the Pi.
"""
from __future__ import annotations

import json
import re
import logging
import os
import sys
import threading
import time
from typing import Dict, List, Optional

log = logging.getLogger(__name__)

EVERY = 600.0
KEEP = 8 * 86400
WINDOW = 72 * 3600
WARM_UP = 3600           # the first hour's memory isn't the baseline (caches fill)
TARGETS = {"memory_growth_pct": 5.0, "pacing_pct": 97.0, "temp_c": 80.0}
DAY = 24 * 3600
RUNAWAY_PCT = 100.0      # memory doubled since an hour in: that fails at once, whatever day it is


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _rss_mb() -> Optional[float]:
    for line in _read("/proc/self/status").splitlines():
        if line.startswith("VmRSS:"):
            try:
                return round(int(line.split()[1]) / 1024.0, 1)
            except (IndexError, ValueError):
                return None
    return None


_LIBC = None


def _trim() -> Optional[float]:
    """Ask the C library to hand memory Python has freed back to the system (glibc's malloc_trim;
    the 72-hour run, 11-14 Nov 2026: +24% in steps on busy evenings, flat at night, while what the
    board itself holds stays bounded - freed but kept, or really growing? Before and after says).
    The MB given back, or None where there's no glibc."""
    global _LIBC
    try:
        if _LIBC is None:
            import ctypes
            import ctypes.util
            _LIBC = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6")
            _LIBC.malloc_trim.argtypes = [ctypes.c_size_t]
        before = _rss_mb()
        _LIBC.malloc_trim(0)                 # (ctypes lets the other threads run meanwhile)
        after = _rss_mb()
        return round(before - after, 1) if before is not None and after is not None else None
    except (OSError, AttributeError):
        _LIBC = False
        return None


def _fds() -> Optional[int]:
    try:
        return len(os.listdir("/proc/self/fd"))
    except OSError:
        return None


class LongRun:
    def __init__(self, app, data_dir: str):
        self.app = app
        self.path = os.path.join(data_dir, "longrun.jsonl")
        self.lock = threading.Lock()
        self._last = 0.0

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="longrun").start()

    def _run(self):
        time.sleep(60)
        while not getattr(self.app, "stopping", False):
            try:
                self.note()
            except Exception as e:
                log.debug("long run: %s", e)
            time.sleep(EVERY)

    # ------------------------------------------------------------- readings
    def cpu_top(self, n: int = 5) -> Optional[str]:
        """Which threads used the processor since the last reading, in seconds, busiest first:
        "MainThread=41.2; glance=12.0; short-lived=8.5; panel=270.8" (26 Nov 2026: to name what
        makes the late "other" frames, not guess). Threads that came and went in between count as
        "short-lived". Threads Python didn't start - the LED library's own refresh thread, which
        keeps one core about half busy all the time - are "panel", listed last and never ranked:
        on 27-30 Nov, as "other", it took one of the three places and hid the rest (30 Nov)."""
        tick = float(os.sysconf("SC_CLK_TCK")) if hasattr(os, "sysconf") else 100.0
        names = {t.native_id: t.name for t in threading.enumerate() if getattr(t, "native_id", None)}
        now: Dict[int, float] = {}
        try:
            for tid in os.listdir("/proc/self/task"):
                raw = _read("/proc/self/task/%s/stat" % tid)
                if not raw:
                    continue
                f = raw.rsplit(")", 1)[-1].split()          # after "(comm)": state is field 3
                now[int(tid)] = (int(f[11]) + int(f[12])) / tick
        except (OSError, ValueError, IndexError):
            return None
        t = os.times()
        total = t.user + t.system
        prev, prev_total = getattr(self, "_cpu", ({}, None))
        self._cpu = (now, total)
        if prev_total is None:
            return None                                    # the first reading: nothing to compare with
        used: Dict[str, float] = {}
        for tid, c in now.items():
            d = c - prev.get(tid, 0.0)
            if d > 0:
                name = re.sub(r"Thread-\d+", "Thread", names.get(tid, "other"))
                used[name] = used.get(name, 0.0) + d
        gone = (total - prev_total) - sum(used.values())
        if gone > 0.05:
            used["short-lived"] = gone
        panel = used.pop("other", 0.0)
        top = sorted(used.items(), key=lambda kv: -kv[1])[:n]
        if panel > 0.05:
            top.append(("panel", panel))
        return "; ".join("%s=%.1f" % (k.replace(",", " ").replace(";", " "), v) for k, v in top) or None

    def reading(self) -> dict:
        from . import health
        app = self.app
        temp = _read("/sys/class/thermal/thermal_zone0/temp").strip()
        pace = app.pacing.report() if hasattr(app, "pacing") else {}
        sweep = app.sweep_pacing.report() if hasattr(app, "sweep_pacing") else {}
        st = health._load_state()
        thr = health._throttled()
        worst = [x for x in (pace.get("worst_ms"), sweep.get("worst_ms")) if x is not None]
        recent = app.pacing.take_recent() if hasattr(app, "pacing") else {}
        trim = _trim() if _LIBC is not False else None
        ctx = getattr(app, "ctx", None)
        http = getattr(ctx, "http", None)
        logos = getattr(ctx, "logos", None)
        return {"t": round(time.time()), "up": round(time.time() - health.STARTED), "rss_mb": _rss_mb(),
                "threads": threading.active_count(), "fds": _fds(),
                "temp_c": round(int(temp) / 1000.0, 1) if temp.isdigit() else None,
                "throttled": bool(thr and thr.get("now")),
                "load": round(os.getloadavg()[0], 2) if hasattr(os, "getloadavg") else None,
                "scroll_pct": pace.get("on_time_pct"), "sweep_pct": sweep.get("on_time_pct"),
                "worst_ms": max(worst) if worst else None,
                "restarts": int(st.get("restarts", 0)), "watchdog": int(st.get("watchdog", 0)),
                "version": health.version(),
                # since the last reading: the slowest scrolling frame; and late frames by cause, so far
                "worst_10m_ms": recent.get("worst_ms"), "late_gc": recent.get("late_gc"),
                "late_drawing": recent.get("late_drawing"), "late_other": recent.get("late_other"),
                # where the memory is (after the C library was asked to give back what's free)
                "trim_mb": trim, "answers": http.held() if hasattr(http, "held") else None,
                "answers_kb": http.held_kb() if hasattr(http, "held_kb") else None,
                "crests": logos.held() if hasattr(logos, "held") else None,
                "py_blocks_k": round(sys.getallocatedblocks() / 1000.0), "cpu_top": self.cpu_top()}

    def note(self, r: Optional[dict] = None):
        r = r or self.reading()
        with self.lock:
            rows = self.rows()
            rows = [x for x in rows if r["t"] - x.get("t", 0) <= KEEP] + [r]
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    for x in rows:
                        f.write(json.dumps(x, separators=(",", ":")) + "\n")
                os.replace(tmp, self.path)
            except OSError as e:
                log.debug("long run: %s", e)
            self._last = time.time()

    def rows(self) -> List[dict]:
        out = []
        for line in _read(self.path).splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    # ------------------------------------------------------------- the verdict
    @staticmethod
    def _memory(run: list, base: dict, last: dict) -> dict:
        """Memory, like with like (decided 16 Nov 2026): the busiest moment of the last 24 hours against
        the busiest of the 24 before - in a 72-hour run, the third day's peak against the second's -
        within 5% (decided the same day: 10% let a board gaining 12 MB a day pass).

        It used to compare now with an hour after the start. But a board started on a quiet morning
        always needs more on a busy evening, and what it has once used the Pi doesn't take back (the
        run of 15-16 Nov: the answers held fell from 22 MB to 8 MB overnight and memory stayed at
        125 MB). So a board that levels off was failing, and the number said nothing about a leak.
        A leak shows as each day's peak higher than the last. Until there are two days to compare
        there's no verdict - unless memory has doubled, which fails at once."""
        t1 = last["t"]
        since = 100.0 * (last["rss_mb"] - base["rss_mb"]) / base["rss_mb"]
        so_far = "%.0f MB an hour in, %.0f MB now" % (base["rss_mb"], last["rss_mb"])
        if since >= RUNAWAY_PCT:
            return {"what": "Memory", "ok": False, "text": "%s (%+.0f%%): more than doubled" % (so_far, since)}
        if t1 - base["t"] < 2 * DAY - 900:
            return {"what": "Memory", "ok": True, "waiting": True,
                    "text": "%s. Judged from two days in: each day's busiest moment against the day before's" % so_far}
        day3 = [r["rss_mb"] for r in run if r.get("rss_mb") and t1 - DAY < r["t"] <= t1 and r["t"] >= base["t"]]
        day2 = [r["rss_mb"] for r in run if r.get("rss_mb") and t1 - 2 * DAY < r["t"] <= t1 - DAY and r["t"] >= base["t"]]
        if not day2 or not day3:
            return {"what": "Memory", "ok": True, "waiting": True, "text": so_far}
        growth = 100.0 * (max(day3) - max(day2)) / max(day2)
        return {"what": "Memory", "ok": growth < TARGETS["memory_growth_pct"],
                "text": "busiest %.0f MB in the last day, %.0f MB the day before (%+.1f%%); %s" % (
                    max(day3), max(day2), growth, so_far)}

    def report(self, now: Optional[float] = None) -> dict:
        now = now or time.time()
        rows = [r for r in self.rows() if now - r.get("t", 0) <= WINDOW]
        # a new version starts a new run: its own readings only (11-14 Nov 2026: the last version's
        # readings would otherwise count against the new one for three days)
        ver = rows[-1].get("version") if rows else None
        if ver:
            i = len(rows)
            while i > 0 and rows[i - 1].get("version") == ver:
                i -= 1
            rows = rows[i:]
        if len(rows) < 2:
            return {"hours": 0, "readings": len(rows), "checks": [], "done": False}
        hours = (rows[-1]["t"] - rows[0]["t"]) / 3600.0
        checks = []
        # memory: from an hour into the run (or the first reading after a restart) to now
        runs, cur = [], [rows[0]]
        for a, b in zip(rows, rows[1:]):
            if b.get("up", 0) < a.get("up", 0):          # the board restarted (an update, or the watchdog)
                runs.append(cur)
                cur = []
            cur.append(b)
        runs.append(cur)
        longest = max(runs, key=len)
        base = next((r for r in longest if r.get("up", 0) >= WARM_UP and r.get("rss_mb")), None)
        last = longest[-1]
        if base and last.get("rss_mb") and last is not base:
            checks.append(self._memory(longest, base, last))
        # (not the first readings after a start: a few dozen frames, the board still loading)
        pcts = [r[k] for r in rows for k in ("scroll_pct", "sweep_pct") if r.get(k) is not None and r.get("up", 0) >= 900]
        if pcts:
            low = min(pcts)
            checks.append({"what": "Frame pacing", "ok": low >= TARGETS["pacing_pct"],
                           "text": "lowest %.1f%% on time (target %d%%), slowest frame %s ms" % (
                               low, TARGETS["pacing_pct"], max((r.get("worst_ms") or 0) for r in rows))})
        # restarts: the watchdog's count, plus any restart nobody asked for (a crash systemd picked up)
        dog = max(0, rows[-1].get("watchdog", 0) - rows[0].get("watchdog", 0))
        asked = max(0, (rows[-1].get("restarts", 0) - rows[0].get("restarts", 0)) - dog)
        updates = sum(1 for a, b in zip(rows, rows[1:]) if a.get("version") != b.get("version"))
        drops = len(runs) - 1
        crashes = max(0, drops - dog - max(asked, updates))
        bits = ["%d by the watchdog" % dog, "%d unexplained" % crashes]
        if asked or updates:
            bits.append("%d you asked for" % max(asked, updates))
        checks.append({"what": "Restarts", "ok": dog == 0 and crashes == 0, "text": ", ".join(bits)})
        temps = [r["temp_c"] for r in rows if r.get("temp_c") is not None]
        if temps:
            hot = max(temps)
            thr = any(r.get("throttled") for r in rows)
            checks.append({"what": "Temperature", "ok": hot < TARGETS["temp_c"] and not thr,
                           "text": "highest %.0f°C%s" % (hot, ", throttled" if thr else ", never throttled")})
        th = [r["threads"] for r in rows if r.get("threads")]
        if th:
            checks.append({"what": "Threads", "ok": max(th) - min(th) <= 10,
                           "text": "%d to %d (short-lived fetches come and go)" % (min(th), max(th))})
        return {"hours": round(hours, 1), "readings": len(rows), "checks": checks, "done": hours >= 71.5,
                "ok": all(c["ok"] for c in checks)}

    def csv(self) -> str:
        cols = ["t", "up", "rss_mb", "threads", "fds", "temp_c", "throttled", "load", "scroll_pct", "sweep_pct",
                "worst_ms", "restarts", "watchdog", "version", "worst_10m_ms", "late_gc", "late_drawing",
                "late_other", "trim_mb", "answers", "answers_kb", "crests", "py_blocks_k", "cpu_top"]
        out = [",".join(["time"] + cols[1:])]
        for r in self.rows():
            out.append(",".join([time.strftime("%Y-%m-%d %H:%M", time.localtime(r.get("t", 0)))] +
                                ["" if r.get(c) is None else str(r.get(c)) for c in cols[1:]]))
        return "\n".join(out) + "\n"
