# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Health of the Pi and the scoreboard, for the Health page, plus the watchdog."""
from __future__ import annotations

import collections
import json
import logging
import os
import shutil
import subprocess
import threading
import time
from typing import Optional

from .leagues import of_address
from .version import ROOT, version

log = logging.getLogger(__name__)
STARTED = time.time()
STATE_FILE = os.path.join(ROOT, "data", "health.json")

FRIENDLY = {
    "site.api.espn.com": "ESPN scores, tables and news",
    "site.web.api.espn.com": "ESPN cricket",
    "a.espncdn.com": "ESPN logos",
    "api.met.no": "Weather (MET Norway)",
    "nominatim.openstreetmap.org": "Place search (OpenStreetMap)",
    "query1.finance.yahoo.com": "Stocks",
    "fantasy.premierleague.com": "Fantasy Premier League",
    "api.spotify.com": "Spotify",
    "accounts.spotify.com": "Spotify sign-in",
    "api.jolpi.ca": "F1 session times, grid and standings (Jolpica)",
    "api.openf1.org": "F1 tyres (OpenF1)",
    "sports.core.api.espn.com": "ESPN top scorers",
    "weather.metoffice.gov.uk": "Weather warnings (Met Office)",
    "environment.data.gov.uk": "Flood warnings (Environment Agency)",
    "api.wikimedia.org": "On this day (Wikipedia)",
    "met-office-radar-obs-data.s3.eu-west-2.amazonaws.com": "Rain radar (Met Office)",
    "api.dartsapi.com": "Last night's darts (Darts API)",
    "Your calendars": "Your calendars",
}
# the same, in a few words for the headline at the top of the page (only these: logos are kept on the
# Pi and a missing one isn't a problem now, and a picture address pasted on the Logos page isn't a source)
SHORT = {
    "site.api.espn.com": "ESPN", "site.web.api.espn.com": "ESPN cricket", "api.met.no": "Weather",
    "nominatim.openstreetmap.org": "Place search", "query1.finance.yahoo.com": "Stocks",
    "fantasy.premierleague.com": "FPL", "api.spotify.com": "Spotify", "accounts.spotify.com": "Spotify sign-in",
    "api.jolpi.ca": "F1 data", "weather.metoffice.gov.uk": "Weather warnings", "environment.data.gov.uk": "Flood warnings",
    "met-office-radar-obs-data.s3.eu-west-2.amazonaws.com": "Rain radar", "api.dartsapi.com": "Darts",
    "Your calendars": "Your calendars",
}
LOW_DISK, FULL_DISK = 0.5, 0.1      # GB left on the card: said on Health, amber then red
QUIET_FOR = 60.0          # headline: a source with no answer for this long (one failed read is no news)
STILL_TRYING = 600.0      # ...and still being asked (a site last tried hours ago isn't a problem now)
IDLE_FOR = 3600.0         # the sources list: a site not asked for an hour, whose last answer failed, is shown grey
LONG_QUIET = 300.0        # no answer for 5 minutes or more: red, not amber


# what each of ESPN's pages is, for the log: the last word of its address
PAGES = {"scoreboard": "scores", "news": "news", "standings": "table", "teams": "clubs", "schedule": "a club's fixtures",
         "summary": "a match page"}


class LogBuffer(logging.Handler):
    """Keeps the last few hundred log lines for the Health page."""

    def __init__(self, size: int = 300):
        super().__init__(logging.INFO)
        self.lines = collections.deque(maxlen=size)

    def emit(self, record):
        try:
            msg = record.getMessage()
            short = getattr(record, "short", None)
            if short:                                  # a failed fetch - keep it readable
                url = getattr(record, "url", "") or ""
                site = url.split("/")[2] if url.count("/") >= 2 else url
                lg = of_address(url) if "espn.com" in site else None         # which competition, where it's one
                page = PAGES.get(url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]) if lg else None
                about = " (%s)" % ", ".join(x for x in (lg.name, page) if x) if lg else ""
                msg = "%s%s: %s" % (FRIENDLY.get(site, site or "A website"), about, short)
            elif " failed http" in msg and ": " in msg:      # "fetch failed <long url>: reason"
                head, _, why = msg.partition("http")
                url, _, reason = why.partition(": ")
                site = url.split("/")[2] if url.count("/") >= 2 else url
                msg = "%s%s: %s" % (head, FRIENDLY.get(site, site), reason[:140])
            self.lines.append((record.created, record.levelname, record.name, msg[:300]))
        except Exception:
            pass


BUFFER = LogBuffer()


def _read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default


def _throttled():
    """Raspberry Pi power / heat warnings from `vcgencmd get_throttled`."""
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3).stdout
        v = int(out.strip().split("=")[1], 16)
    except Exception:
        return None
    now, before = [], []
    for bit, text in ((0, "Under-voltage: the power supply is too weak"), (1, "CPU speed capped"),
                      (2, "Slowed down"), (3, "Too hot - slowed down")):
        if v & (1 << bit):
            now.append(text)
        if v & (1 << (bit + 16)):
            before.append(text)
    return {"now": now, "since_boot": before}


def _load_state():
    try:
        d = json.loads(_read(STATE_FILE, "{}"))
    except (ValueError, RecursionError):
        return {}
    if not isinstance(d, dict):                  # (a damaged file: start it afresh)
        return {}
    for k in ("restarts", "watchdog"):           # counters
        try:
            d[k] = int(d.get(k) or 0)
        except (TypeError, ValueError, OverflowError):
            d[k] = 0
    if not isinstance(d.get("last_restart"), dict):
        d.pop("last_restart", None)
    return d


def note_restart(reason: str):
    st = _load_state()
    st["last_restart"] = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "reason": reason}
    st["restarts"] = int(st.get("restarts", 0)) + 1
    if reason.startswith("watchdog"):
        st["watchdog"] = int(st.get("watchdog", 0)) + 1      # the 72-hour run counts these apart (longrun.py)
    try:
        from . import statefile
        statefile.save(STATE_FILE, st)
    except OSError:
        pass


def _premium() -> dict:
    from . import premium
    i = premium.info()
    return {"installed": i["installed"], "version": i["version"], "problem": i["problem"], "off": i["off"]}


def _runs_as() -> dict:
    try:
        from . import privs
        return privs.info()
    except Exception:
        return {}


def report(app) -> dict:
    temp = _read("/sys/class/thermal/thermal_zone0/temp").strip()
    temp_c = round(int(temp) / 1000.0, 1) if temp.isdigit() else None
    mem = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            mem[k] = int(v.split()[0]) // 1024
    try:
        disk = shutil.disk_usage(ROOT)
        disk_free = round(disk.free / 1e9, 1)
    except OSError:
        disk_free = None
    up = _read("/proc/uptime").split()
    sources = []
    http = app.ctx.http
    now = time.time()
    for host, s in sorted(getattr(http, "status", {}).items()):
        ok_at, fail_at = s.get("ok_at"), s.get("fail_at")
        state = "ok" if ok_at and (not fail_at or ok_at >= fail_at) else "fail"
        if state == "fail" and ok_at and now - ok_at < 1800:
            state = "warn"          # failing now, but had data recently
        if state == "fail" and now - max(ok_at or 0, fail_at or 0) > IDLE_FOR:
            state = "idle"          # not asked for an hour: a one-off (a picture address), not a problem now
        sources.append({"name": FRIENDLY.get(host, host), "short": SHORT.get(host, host), "host": host, "state": state,
                        "ok_ago": round(now - ok_at) if ok_at else None,
                        "fail_ago": round(now - fail_at) if fail_at else None,
                        "error": s.get("error", "") if state != "ok" else "",
                        "ok": s.get("ok", 0), "failed": s.get("failed", 0)})
    slow = http.slowdowns() if hasattr(http, "slowdowns") else {}
    hourly = http.per_hour() if hasattr(http, "per_hour") else {}
    for src in sources:
        src["per_hour"] = hourly.get(src["host"], 0)
        sl = slow.get(src["host"])
        if sl:
            src["slow"] = dict(sl, in_secs=round(sl["until"] - now) if sl.get("until") else None,
                               ago=round(now - sl["last"]) if sl.get("last") else None)
            if sl["easing"] and src["state"] == "ok":
                src["state"] = "warn"
    spotify = [b for b in app.boards if b.kind == "spotify" and b.enabled]
    if spotify and not os.path.exists(spotify[0].token_file):
        sources.append({"name": "Spotify", "short": "Spotify", "host": "", "state": "warn", "ok_ago": None,
                        "fail_ago": 0, "setup": "needs a one-off sign-in",
                        "error": "Needs a one-off sign-in: the Guide's Spotify section shows how", "ok": 0, "failed": 0})
    problems = [{"at": time.strftime("%d %b %H:%M:%S", time.localtime(t)), "level": lv, "where": n, "text": m}
                for t, lv, n, m in list(BUFFER.lines) if lv in ("WARNING", "ERROR", "CRITICAL")][-25:]
    out = {
        "version": version(),
        "current": app.current,
        "screen": app.screen_on(),
        "brightness": app.display.brightness,
        "boards": len([b for b in app.boards if b.enabled]),
        "rotations": getattr(app.ctx, "rotation", 0),
        "config_error": getattr(app, "config_error", ""),
        "app_uptime": round(now - STARTED),
        "pi_uptime": round(float(up[0])) if up else None,
        "temp_c": temp_c,
        "throttled": _throttled(),
        "load": [round(x, 2) for x in os.getloadavg()] if hasattr(os, "getloadavg") else None,
        "mem_free_mb": mem.get("MemAvailable"), "mem_total_mb": mem.get("MemTotal"),
        "disk_free_gb": disk_free,
        "sources": sources,
        "problems": list(reversed(problems)),
        "state": _load_state(),
        "panel": not getattr(app.display, "preview_only", False) and app.display.matrix is not None,
        "panel_size": _panel_size(app),
        "smooth": panel_check(app),
        "livetables": _livetables(app),
        "espn_region": getattr(app.ctx.espn, "region", ""),
        "results": app.ctx.results.info() if getattr(app.ctx, "results", None) else {},
        "events": app.ctx.events.info() if getattr(app.ctx, "events", None) else {},
        "director": app.ctx.director.info() if getattr(app.ctx, "director", None) else {},
        "darts": app.ctx.prodarts.info() if getattr(app.ctx, "prodarts", None) else {},
        "boot": _boot(),
        "premium": _premium(),
        "runs_as": _runs_as(),
        "longrun": app.longrun.report() if getattr(app, "longrun", None) else {},
    }
    # code review, 15 Nov 2026: what the board left out because it couldn't be drawn, and an Almanac
    # file that had to be replaced - both carry on by themselves, so they're said here
    times = [t for t in list(getattr(app, "problem_times", None) or []) if now - t < 3600]
    out["left_out"] = {"hour": len(times), "total": int(getattr(app, "problem_count", 0) or 0),
                       "last": str(getattr(app, "problem_last", "") or "")}
    out["almanac_problem"] = str(getattr(getattr(app.ctx, "almanac", None), "problem", "") or "")
    out["poller_quiet"] = round(poller_quiet(app))
    try:
        from . import espn as _espn
        out["espn_shape"] = [{"field": f, "missing": c, "games": n, "where": w} for f, c, n, w in _espn.shape_report()]
    except Exception:
        out["espn_shape"] = []
    try:
        from . import espn as _espn
        out["odd_games"] = {"count": int(_espn.ODD["games"]), "last": str(_espn.ODD["last"]),
                            "recent": bool(_espn.ODD["at"] and now - _espn.ODD["at"] < 3600)}
    except Exception:
        out["odd_games"] = {"count": 0, "last": "", "recent": False}
    out["headline"] = headline(out)
    return out


def _boot() -> dict:
    """An update being watched, and an automatic restore in the last week (bootguard.py, audit P0.5)."""
    try:
        from . import bootguard
        b = bootguard.info()
    except Exception:
        return {}
    r = b.get("restored")
    if r:
        r = dict(r, ago=round(time.time() - r.get("at", 0)))
    return dict(b, restored=r)


def _for(secs: float) -> str:
    m = int(secs // 60)
    if m < 90:
        return "%d min" % max(1, m)
    h = m // 60
    return "%d h" % h if h < 48 else "%d days" % (h // 24)


def headline(r: dict) -> dict:
    """One line for the top of the Health page (audit P0.4): "All good", or what is wrong
    right now, worst first - e.g. "ESPN: no answer for 3 min". Only things that are wrong
    now: a site that failed once and has answered since, or that the board stopped asking
    hours ago, isn't news."""
    items = []                                       # (level, text, why)
    if r.get("config_error"):
        items.append(("fail", "config.yaml has a problem",
                      "A change to config.yaml doesn't read properly, so the board is still using the last settings "
                      "that worked. What's wrong is shown below."))
    th = r.get("throttled") or {}
    if th.get("now"):
        items.append(("fail", "Power: " + ", ".join(th["now"]),
                      "The Pi isn't getting enough power right now, so it slows itself down and the panel may "
                      "flicker. LED panels draw a lot: a stronger power supply for the panels or the Pi fixes it."))
    gb = r.get("disk_free_gb")
    if gb is not None and gb < LOW_DISK:
        items.append(("fail" if gb < FULL_DISK else "warn", "SD card nearly full: %s left" % (
            "%.1f GB" % gb if gb >= 0.1 else "almost nothing"),
            "The board can't save settings, logos or updates once the card is full. It's usually old system logs: connect to the "
            "Pi with SSH, run sudo journalctl --vacuum-size=50M, and look here again."))
    rb = (r.get("boot") or {}).get("restored")
    if rb and rb.get("ago", 1e9) < 86400:
        items.append(("warn" if rb.get("ok") else "fail", "Update to %s didn't start: %s" % (
            rb.get("bad", "?"), ("%s put back" % rb.get("good", "the previous version")) if rb.get("ok")
            else "putting the old version back failed"),
            "The new version couldn't start, so the board went back to the one before by itself and carried on. "
            "Send me what went wrong (under Updates)." if rb.get("ok") else
            "The new version couldn't start and the previous one couldn't be put back. Try Restart the Pi below; "
            "if that doesn't help, send me what went wrong."))
    darts = r.get("darts") or {}                     # last night's darts: a key that's missing or wrong
    if darts.get("problem") in ("none", "key"):
        bad = darts["problem"] == "key"
        items.append(("warn" if bad else "note", "Darts: that key isn't right" if bad else "Darts: it needs your key",
                      ("Darts API doesn't know the key in Setup. Copy it again from your dashboard at dartsapi.com." if bad else
                       "Last night's darts is switched on but has no key yet. It's free: the Guide's Last night's darts section shows how.")
                      + " It goes in Setup, Boards and rotation, Darts."))
    quiet = {}                                       # short name -> (seconds without an answer or None, level)
    easing = False
    for s in r.get("sources") or []:
        sl = s.get("slow") or {}
        if sl.get("easing") and s.get("host") in SHORT:       # asked to slow down (429): said so, once, instead of "no answer"
            easing = easing or s.get("host") == "site.api.espn.com"
            when = "" if not sl.get("until") else " until " + time.strftime("%H:%M", time.localtime(sl["until"]))
            items.append(("warn", "%s: asked us to slow down - easing off%s" % (s.get("short") or s.get("name"), when),
                          "%s said the board was asking too often, so it asks less for a while. Everything still "
                          "comes through, a little later. Nothing to do." % (s.get("short") or s.get("name"))))
            continue
        if s.get("setup"):                                # a note, never the headline (Trixie test, 30 Nov):
            items.append(("note", "%s: %s" % (s["short"], s["setup"]),   # nothing's wrong, it just isn't set up
                          "%s is switched on but not set up yet, so the board leaves it out for now. The Guide's "
                          "%s section shows how to set it up, or switch it off in Settings." % (s["short"], s["short"])))
            continue
        if s.get("state") == "ok" or s.get("fail_ago") is None or s["fail_ago"] > STILL_TRYING \
                or s.get("host") not in SHORT:
            continue
        gap = s.get("ok_ago")
        if gap is not None and gap < QUIET_FOR:
            continue
        name = s.get("short") or s.get("name")
        prev = quiet.get(name)
        if prev is None or (gap is None or (prev[0] is not None and gap > prev[0])):
            quiet[name] = (gap, "fail" if gap is None or gap >= LONG_QUIET else "warn")
    for name, (gap, level) in sorted(quiet.items(), key=lambda x: -(x[1][0] or 1e12)):
        what = {"ESPN": "Scores, tables and news come from ESPN", "Weather": "The weather comes from MET Norway",
                "FPL": "Fantasy Premier League comes from the FPL site", "Stocks": "The stocks come from Yahoo",
                "Spotify": "What's playing comes from Spotify",
                "Weather warnings": "Weather warnings come from the Met Office",
                "Rain radar": "The rain radar comes from the Met Office", "Darts": "Last night's darts comes from Darts API",
                "Flood warnings": "Flood warnings come from the Environment Agency",
                "Your calendars": "The diary comes from your calendars' own addresses",
                "F1 data": "The F1 weekend card's times, grid and standings come from Jolpica"}.get(name, "%s's data comes from the internet" % name)
        items.append((level, "%s: %s" % (name, "no answer yet" if gap is None else "no answer for " + _for(gap)),
                      "%s, and it %s. The board keeps showing what it last had, marked with its age, and keeps "
                      "asking. Nothing to do unless it lasts more than an hour; if everything is quiet, check the "
                      "Wi-Fi." % (what, "hasn't answered since the board started" if gap is None
                                  else "hasn't answered for " + _for(gap))))
    if "ESPN" not in quiet and not easing:           # one competition's scores stopped while the rest come in
        for c in (r.get("events") or {}).get("competitions") or []:
            if c.get("state") == "fail":
                items.append(("warn", "ESPN: no %s scores %s" % (
                    c["league"], "yet" if c.get("ago") is None else "for " + _for(c["ago"])),
                    "ESPN is answering, but not with %s's live scores. The board keeps the last ones it had and "
                    "keeps asking; it usually sorts itself out." % c["league"]))
    if r.get("almanac_problem"):
        items.append(("fail", "Almanac: its file couldn't be used", r["almanac_problem"]))
    if (r.get("poller_quiet") or 0) > 300:
        items.append(("fail", "Live scores have stopped being checked (%s)" % _for(r["poller_quiet"]),
                      "The part of the board that watches for goals, tries and full time hasn't gone round for a "
                      "while, usually because a site is answering very slowly. Boards still read their own scores "
                      "as they come round. If this doesn't clear in a few minutes, press Restart below."))
    words = {"id": "game ids", "date": "kick-off times", "state": "whether games are on", "teams": "the teams",
             "abbreviation": "team codes", "name": "team names", "score": "scores", "clock": "the match clock"}
    for sh in (r.get("espn_shape") or [])[:2]:
        items.append(("warn", "ESPN changed something: %s missing" % words.get(sh["field"], sh["field"]),
                      "In the last day, %d of the %d games ESPN sent had no %s (last seen in %s). ESPN's data isn't official "
                      "and changes without notice; the board copes where it can. If boards look wrong, send me the log "
                      "and a match recording." % (sh["missing"], sh["games"], words.get(sh["field"], sh["field"]),
                                                     sh.get("where") or "a competition")))
    og = r.get("odd_games") or {}
    if og.get("recent"):
        items.append(("warn", "ESPN sent a game the board couldn't read",
                      "It was left out and the other games carried on (%d so far since the board started). Last: %s. "
                      "If one of your games is missing, send me the log." % (og.get("count", 0), og.get("last") or "?")))
    lo = r.get("left_out") or {}
    if lo.get("hour"):
        items.append(("warn", "Part of the board couldn't be drawn (%d time%s in the last hour)" % (
            lo["hour"], "" if lo["hour"] == 1 else "s"),
            "Something the board tried to show failed while it was being drawn, so it was left out and the rest "
            "carried on. Last: %s. Recent problems, below, has the detail: send me the log if it keeps happening."
            % (lo.get("last") or "see the log")))
    t = r.get("temp_c")
    if t is not None and t >= 70:
        items.append(("fail" if t >= 80 else "warn", "Pi %s (%s°C)" % ("very hot" if t >= 80 else "warm", t),
                      "The Pi is slowing itself down to cool off, so scrolling may stutter. Give it air: away from "
                      "the TV vent or a sunny window, or add a fan." if t >= 80 else
                      "Warm but safe: the Pi slows itself down at 80°C. Give it some air, away from the TV vent or "
                      "a sunny window."))
    pa = ((r.get("smooth") or {}).get("pacing") or {}).get("on_time_pct")
    if pa is not None and pa < 90:
        items.append(("warn", "Scrolling is jerky (%s%% of frames on time)" % pa,
                      "The Pi is too busy to move text smoothly. Smooth and flicker-free, below, shows what helps."))
    sw = ((r.get("smooth") or {}).get("sweeps") or {}).get("on_time_pct")
    if sw is not None and sw < 90:
        items.append(("warn", "Transitions are jerky (%s%% of frames on time)" % sw,
                      "The sweeps between boards aren't smooth. Smooth and flicker-free, below, shows what helps."))
    notes = [i for i in items if i[0] == "note"]       # set-up reminders: listed, never the headline
    items = [i for i in items if i[0] != "note"]
    items.sort(key=lambda x: x[0] != "fail")
    level = "fail" if any(i[0] == "fail" for i in items) else "warn" if items else "ok"
    if not items:
        items = [("ok", "All good", "Every data source has answered recently, and nothing is wrong. The details "
                                    "are below.")]
    return {"level": level, "text": " · ".join(i[1] for i in items + notes) if level != "ok" else "All good",
            "why": items[0][2], "items": [{"level": l, "text": t, "why": w} for l, t, w in items + notes]}


_LAMP: dict = {}


def lamp(app, every: float = 15.0) -> dict:
    """The status lamp in every masthead: the headline's level and words, worked out at most every 15 s."""
    now = time.time()
    if _LAMP.get("at", 0) + every < now:
        try:
            h = report(app)["headline"]
            _LAMP.update(at=now, level=h["level"], text=h["text"])
        except Exception as e:                       # the lamp never breaks /api/status
            log.debug("health lamp: %s", e)
            _LAMP.update(at=now)
    return {"level": _LAMP.get("level", "ok"), "text": _LAMP.get("text", "")}


def _livetables(app) -> dict:
    """As It Stands: the round checks (live table v ESPN's once it caught up), with the teams that
    differed. Checks from before 2026.10.24.2 compared points by position (one team out of place
    made every row below it "differ") and listed bonus points for football: they're worked out
    again from the two tables they kept."""
    lt = getattr(app.ctx, "livetables", None)
    if lt is None:
        return {"checks": []}
    from .leagues import LEAGUES
    from .tablerules import compare_tables, rules_for
    out = []
    for c in reversed(lt.info()["checks"]):
        c = dict(c)
        rows = []
        if c.get("ours") and c.get("espn"):
            lg = next((v for v in LEAGUES.values() if v.espn == c.get("key")), None) or \
                next((v for v in LEAGUES.values() if v.short == c.get("league")), None)
            ties = lg is not None and rules_for(lg).get("order") == ["points"]
            try:
                cmp = compare_tables(c["ours"], c["espn"], ties)
                c.update({k: cmp[k] for k in ("order", "points", "bonus", "ok")})
                rows = cmp["rows"]
            except (ValueError, TypeError, IndexError, StopIteration):
                pass
        what = "matched ESPN's table" if c.get("ok") else "differed: " + ", ".join(
            w for w, k in (("order", "order"), ("points", "points"), ("bonus points", "bonus")) if c.get(k) is False)
        out.append({"at": time.strftime("%d %b %H:%M", time.localtime(c.get("t", 0))), "league": c.get("league", ""),
                    "games": c.get("games", 0), "ok": bool(c.get("ok")), "text": what,
                    "rows": ["%s %s %s%s (ESPN %s %s%s)" % (r["team"], _ord(r["ours"][0]), r["ours"][1],
                                                            " BP " + str(r["ours"][2]) if r["ours"][2] != "" else "",
                                                            _ord(r["espn"][0]), r["espn"][1],
                                                            " BP " + str(r["espn"][2]) if r["espn"][2] != "" else "")
                             for r in rows[:10]]})
    return {"checks": out}


def _ord(n: int) -> str:
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


class GCWatch:
    """Python's memory tidy-ups (garbage collection), timed: a long one stops every thread,
    the panel's frames included. Pacing asks whether one ran during a late frame."""

    def __init__(self):
        self.started = None
        self.last_end = 0.0
        self.longest = 0.0
        self.runs = 0
        self.slow = 0            # over 10 ms

    def install(self):
        import gc
        if self._cb not in gc.callbacks:
            gc.callbacks.append(self._cb)

    def _cb(self, phase, info):
        now = time.monotonic()
        if phase == "start":
            self.started = now
        elif self.started is not None:
            took = now - self.started
            self.started = None
            self.last_end = now
            self.runs += 1
            self.longest = max(self.longest, took)
            if took > 0.010:
                self.slow += 1

    def report(self) -> dict:
        return {"runs": self.runs, "slow": self.slow, "longest_ms": round(1000.0 * self.longest)}


GC = GCWatch()


class Pacing:
    """How evenly frames reach the panel during scrolling (frames meant to last
    0.1 s or less). Late frames are what makes a scroll look jerky. Each late frame is put
    down to a cause: Python tidying memory (gc), drawing that took over half the frame's time
    (drawing), or neither - other work in the board, or the panel's own refresh (other)."""

    def __init__(self):
        self.last = None
        self.n = 0
        self.late = 0
        self.lag = 0.0
        self.worst = 0.0         # the longest gap between two frames (s)
        self.recent = 0.0        # ...since the 72-hour run's last reading (take_recent)
        self.counted = {"gc": 0, "drawing": 0, "other": 0}     # late frames by cause, never halved
        self.runs = 0            # transitions measured (the sweep meter)
        self.causes = {"gc": 0, "drawing": 0, "other": 0}

    def frame(self, now: float, delay, busy: Optional[float] = None):
        prev, self.last = self.last, now
        if prev is None or delay is None or not 0.004 < delay <= 0.1:
            return
        gap = now - prev
        if gap > 1.0:
            return                      # a pause between scenes, not a frame
        if self.n >= 3000:              # keep it about the last few minutes
            self.n, self.late, self.lag = self.n // 2, self.late // 2, self.lag / 2
            self.causes = {k: v // 2 for k, v in self.causes.items()}
        self.n += 1
        self.worst = max(self.worst, gap)
        self.recent = max(self.recent, gap)
        over = max(0.0, gap - delay)
        self.lag += over
        if over > max(0.012, delay * 0.5):
            self.late += 1
            if GC.last_end > prev or GC.started is not None:
                self.causes["gc"] += 1
                self.counted["gc"] += 1
            elif busy is not None and busy > delay * 0.5:
                self.causes["drawing"] += 1
                self.counted["drawing"] += 1
            else:
                self.causes["other"] += 1
                self.counted["other"] += 1

    def take_recent(self) -> dict:
        """For the 72-hour run's reading: the slowest frame since the last one, and late frames by
        cause so far (the 8-11 Nov run showed 95-97% on time without saying why)."""
        out = {"worst_ms": round(1000.0 * self.recent) if self.recent else None}
        out.update({"late_" + k: v for k, v in self.counted.items()})
        self.recent = 0.0
        return out

    def report(self) -> dict:
        if self.n < 50:
            return {"frames": self.n, "runs": self.runs}
        return {"frames": self.n, "on_time_pct": round(100.0 * (1 - self.late / self.n), 1),
                "avg_late_ms": round(1000.0 * self.lag / self.n, 1), "worst_ms": round(1000.0 * self.worst),
                "runs": self.runs, "late": self.late, "causes": dict(self.causes)}


def _panel_size(app) -> str:
    """128x32, or on a bigger panel what goes where (zones.py)."""
    d = app.display
    W, H = getattr(d, "full_width", d.width), getattr(d, "full_height", d.height)
    if (W, H) == (d.width, d.height):
        return "%dx%d" % (W, H)
    from .panels import describe
    return describe(W, H, getattr(d, "mode", "auto"))


def panel_check(app) -> dict:
    """Things that make LED panels flicker on a Pi."""
    cmd = _read("/proc/cmdline")
    mods = _read("/proc/modules")
    on_pi = bool(cmd)
    boot = "/boot/firmware" if os.path.exists("/boot/firmware/cmdline.txt") else "/boot"
    return {"mode": getattr(app.display, "mode", "standard"),
            "core": ("isolcpus=3" in cmd) if on_pi else None,
            "sound_off": ("snd_bcm2835" not in mods) if on_pi else None,
            "boot": boot,
            "pacing": app.pacing.report() if hasattr(app, "pacing") else {},
            # audit P0.6: the board-to-board sweep, all day and in the last transition test
            "sweeps": app.sweep_pacing.report() if hasattr(app, "sweep_pacing") else {},
            "sweep_test": getattr(app, "sweep_test", None),
            "gc": GC.report()}


def poller_quiet(app) -> float:
    """Seconds since the live events thread last went round (0 when it isn't running here)."""
    w = getattr(app, "_watcher", None)
    beat = getattr(app, "poller_beat", None)
    if not isinstance(w, threading.Thread) or beat is None:
        return 0.0
    return max(0.0, time.monotonic() - beat)


class Watchdog:
    """Restarts the scoreboard if the display loop stops moving for `limit` seconds
    (systemd brings it straight back). It also looks after the live events thread (code review,
    16 Nov 2026): the display used to carry on happily without it - no live scores, celebrations
    or alerts, and nothing said - so if it has stopped it is started again."""

    def _poller(self):
        app = self.app
        w = getattr(app, "_watcher", None)
        if isinstance(w, threading.Thread) and not w.is_alive() and not app.stopping:
            log.error("the live events thread had stopped - starting it again")
            app.poller_restarts = getattr(app, "poller_restarts", 0) + 1
            app._watcher = threading.Thread(target=app._watch_favourites, daemon=True, name="live events")
            app._watcher.start()

    def __init__(self, app, limit: float = 300.0):
        self.app, self.limit = app, limit

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="watchdog").start()

    def _run(self):
        from .updater import restart
        while not self.app.stopping:
            time.sleep(20)
            try:
                self._poller()
            except Exception as e:
                log.debug("watchdog, live events: %s", e)
            stuck = time.monotonic() - getattr(self.app, "heartbeat", time.monotonic())
            if stuck > self.limit and not self.app.stopping:
                log.critical("display loop stuck for %ds - restarting", stuck)
                note_restart("watchdog: board stopped updating for %d seconds" % stuck)
                restart(self.app, delay=0.5, planned=False)
                return
