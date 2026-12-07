# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The match recorder (audit P0.2): real ESPN feeds, kept so they can be replayed.

While one of your teams is playing (from about 15 minutes before kick-off, while
the live event engine polls every 10 s, until 30 minutes after), every answer
the board gets from ESPN's site API is saved with the time it arrived - only when
it changed, compressed. A recording can also be started by hand from the Health
page ("Record the next 3 hours"), for another round.

The files (data/recordings/*.jsonl.gz) replay through the whole board on any
computer (scoreboard/replay.py, tools/replay.py), so the parsers, the Director,
TV Sync and the live tables can be tested on real matches instead of made-up
data. Download them from the Health page.

Only ESPN's site API is recorded (never FPL, Spotify or the weather, so nothing
about you except which teams you follow). Kept 30 days and 500 MB at most
(`recorder: keepDays / maxMB`), oldest first. data/ is never in the update package.

File format: one JSON object per line, gzip-compressed and flushed every 30 s
(a power cut loses at most the last half minute):
  {"v": 1, "started": ..., "version": ..., "favs": [...], "rivals": [...], "leagues": {...}, "reason": ...}
  {"t": <unix time>, "k": "<url?params>", "d": <the JSON answer>}
  {"t": <unix time>, "e": "score", "what": "NOR 7-0 BAT", "game": "604625", "league": "prem"}
"""
from __future__ import annotations

import gzip
import json
import logging
import os
import re
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urlparse

log = logging.getLogger(__name__)

HOSTS = ("site.api.espn.com", "site.web.api.espn.com")
SKIP = ("/news",)                     # headlines aren't needed to replay a match
GRACE = 30 * 60                       # keep recording this long after your game
FLUSH = 30.0
WIDE_EVERY = 15.0                     # a wide recording reads its scoreboards this often...
WIDE_PAGES = 3                        # ...and this many live games' match pages each time
WIDE_MAX = 10                         # hours: a wide recording carries on past its time while games are live
NAME_OK = re.compile(r"^[0-9]{8}-[0-9]{4}[A-Za-z0-9_-]*\.jsonl\.gz$")


class Recorder:
    def __init__(self, data_dir: str):
        self.folder = os.path.join(data_dir, "recordings")
        self.enabled = True
        self.keep_days = 30
        self.max_mb = 500
        self.lock = threading.RLock()
        self.ctx = None
        self._f = None
        self._name = ""
        self._label = ""
        self._last_active = 0.0
        self._flushed = 0.0
        self._manual_until = 0.0
        self._manual_reason = ""
        self._lines = 0
        self._wide: list = []                 # leagues read for themselves (manual(wide=...))
        self._wide_thread = None
        self._wide_live = 0

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.enabled = cfg.get("enabled", True) is not False
        try:
            self.keep_days = max(1, min(365, int(cfg.get("keepDays", 30))))
            self.max_mb = max(20, min(20000, int(cfg.get("maxMB", 500))))
        except (TypeError, ValueError):
            self.keep_days, self.max_mb = 30, 500
        if not self.enabled:
            self.stop_session()

    # ------------------------------------------------------------- when to record
    def manual(self, hours: float, reason: str = "started from the Health page", wide: Optional[list] = None):
        """Record everything for the next few hours (0 stops a manual recording). `wide`: leagues
        (League objects) to read for themselves meanwhile - every live game's scoreboard and match
        page, not only what the board happens to fetch - for building a sport's match day from
        real games (the US sports: there's no favourite in them to make the board look closely)."""
        with self.lock:
            self._manual_until = time.time() + max(0.0, min(12.0, hours)) * 3600 if hours > 0 else 0.0
            self._manual_reason = reason
            self._wide = list(wide or []) if hours > 0 else []
            if hours <= 0 and self._f is not None and not self._yours_live():
                self.stop_session()
        if self._wide and (self._wide_thread is None or not self._wide_thread.is_alive()):
            self._wide_thread = threading.Thread(target=self._wide_loop, daemon=True, name="recorder-wide")
            self._wide_thread.start()
        self.poll()

    def _wide_loop(self):
        """Every WIDE_EVERY s: each wide league's scoreboard, then the match pages of its live
        games, a few at a time in turn (each game about once a minute on a full NFL Sunday)."""
        turn = 0
        began = time.time()
        espn = getattr(self.ctx, "espn", None)
        for lg in list(self._wide):                          # the standings, once (division and conference)
            try:
                with self.ctx.http.aside():
                    espn.standings(lg, ttl=600)
            except Exception as e:
                log.debug("recorder wide standings %s: %s", lg.short, e)
        while self._wide and time.time() < self._manual_until and self.enabled:
            live = []
            for lg in list(self._wide):
                try:
                    with self.ctx.http.aside():                  # not the board's own freshness
                        sb = espn.scoreboard(lg, live_ttl=WIDE_EVERY, idle_ttl=600.0)
                    live += [(lg, g.id) for g in sb.games if g.live]
                except Exception as e:
                    log.debug("recorder wide %s: %s", lg.short, e)
            for i in range(min(WIDE_PAGES, len(live))):
                lg, gid = live[(turn + i) % len(live)]
                try:
                    with self.ctx.http.aside():
                        espn.summary(lg, gid, ttl=WIDE_EVERY)
                except Exception as e:
                    log.debug("recorder wide summary %s: %s", gid, e)
            turn += WIDE_PAGES
            self._wide_live = len(live)
            # a US evening runs late: while games are still on, keep going to the last final
            # whistle (WIDE_MAX hours from the start at most)
            if live and self._manual_until - time.time() < 120 and time.time() - began < WIDE_MAX * 3600:
                with self.lock:
                    self._manual_until = min(began + WIDE_MAX * 3600, time.time() + 900)
            time.sleep(WIDE_EVERY)
        self._wide = []
        self._wide_live = 0

    def _yours_live(self) -> List[str]:
        ev = getattr(self.ctx, "events", None)
        if ev is None:
            return []
        try:
            return ev.mine_now()
        except Exception:
            return []

    def poll(self):
        """Called by the live poller: start or finish a recording."""
        if not self.enabled:
            return
        now = time.time()
        mine = self._yours_live()
        manual = now < self._manual_until
        with self.lock:
            if mine or manual:
                self._last_active = now
                if self._f is None:
                    labels = mine or (["US"] if self._wide else [])
                    self.start_session(labels, "your game: " + ", ".join(mine) if mine else self._manual_reason)
            elif self._f is not None and now - self._last_active > GRACE:
                self.stop_session()
            if self._f is not None and now - self._flushed > FLUSH:
                self._flush()

    def recording(self) -> bool:
        return self._f is not None

    # ------------------------------------------------------------- files
    def start_session(self, labels: List[str], reason: str):
        os.makedirs(self.folder, exist_ok=True)
        now = self.ctx.clock.now() if self.ctx is not None else datetime.now()
        stamp = now.strftime("%Y%m%d-%H%M")
        label = "_".join(re.sub(r"[^A-Za-z0-9-]", "", x)[:9] for x in labels[:3]) or "manual"
        name = "%s_%s.jsonl.gz" % (stamp, label)
        path = os.path.join(self.folder, name)
        try:
            self._f = gzip.open(path, "at", encoding="utf-8", compresslevel=6)
        except OSError as e:
            log.warning("recorder: can't write %s: %s", path, e)
            self._f = None
            return
        self._name, self._label, self._lines = name, label, 0
        ctx = self.ctx
        head = {"v": 1, "started": round(time.time(), 2), "reason": reason}
        try:
            from .version import version
            head["version"] = version()
            head["favs"] = list(getattr(ctx, "mine", None) or ctx.tvsync.favs)
            head["rivals"] = list(getattr(ctx.occasions, "rivals", []) or [])
            head["timezone"] = str(ctx.clock.tz) if ctx.clock.tz else ""
            with ctx.events.lock:
                head["leagues"] = {k: c["lg"].espn for k, c in ctx.events._comps.items()}
            head["tvsync"] = ctx.tvsync.info()
            if self._wide:
                head["wide"] = [lg.espn for lg in self._wide]       # (trim_recording keeps these)
        except Exception as e:
            log.debug("recorder header: %s", e)
        self._write(head)
        # what the board already knows: answers that won't change for a while (before kick-off,
        # say) would otherwise be missing from the start of the recording
        t0 = round(time.time(), 3)
        try:
            for key, data in self.ctx.http.snapshot():
                u = urlparse(key)
                if u.netloc in HOSTS and not any(s in u.path for s in SKIP) and data is not None:
                    self._write({"t": t0, "k": key, "d": data, "s": 1})
        except Exception as e:
            log.debug("recorder snapshot: %s", e)
        self._flush()
        log.info("recorder: started %s (%s)", name, reason)

    def stop_session(self):
        with self.lock:
            if self._f is None:
                return
            try:
                self._f.close()
            except OSError:
                pass
            log.info("recorder: finished %s (%d answers)", self._name, self._lines)
            self._f = None
            self._name = ""
        self.tidy()

    def _write(self, obj: dict):
        try:
            self._f.write(json.dumps(obj, separators=(",", ":")) + "\n")
            self._lines += 1
        except (OSError, TypeError, ValueError) as e:
            log.debug("recorder write: %s", e)

    def _flush(self):
        try:
            self._f.flush()
        except OSError:
            pass
        self._flushed = time.time()

    # ------------------------------------------------------------- taps
    def tap(self, key: str, data):
        """Every new answer the board gets (net.Http calls this)."""
        if self._f is None or not self.enabled:
            return
        u = urlparse(key)
        if u.netloc not in HOSTS or any(s in u.path for s in SKIP):
            return
        with self.lock:
            if self._f is not None:
                self._write({"t": round(time.time(), 3), "k": key, "d": data})

    def note_event(self, ev):
        """What the board made of it (score, card, final...), for comparing with a replay."""
        if self._f is None or ev.kind in ("reading", "result"):
            return
        g = ev.game
        with self.lock:
            if self._f is not None:
                self._write({"t": round(time.time(), 3), "e": ev.kind, "league": ev.key, "game": str(g.id),
                             "what": "%s %s-%s %s" % (g.home.abbr, g.home.score or 0, g.away.score or 0, g.away.abbr),
                             "side": ev.side or "", "mine": bool(ev.mine)})

    def note(self, kind: str, **fields):
        """Anything else worth having in the recording (a TV Sync tap, say)."""
        if self._f is None:
            return
        with self.lock:
            if self._f is not None:
                rec = {"t": round(time.time(), 3), "e": kind}
                rec.update(fields)
                self._write(rec)

    # ------------------------------------------------------------- housekeeping
    def files(self) -> List[dict]:
        out = []
        try:
            names = sorted((n for n in os.listdir(self.folder) if n.endswith(".jsonl.gz")), reverse=True)
        except OSError:
            return out
        for n in names:
            p = os.path.join(self.folder, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append({"name": n, "kb": round(st.st_size / 1024), "modified": st.st_mtime,
                        "recording": n == self._name})
        return out

    def path_of(self, name: str) -> Optional[str]:
        if not NAME_OK.match(name or ""):
            return None
        p = os.path.join(self.folder, name)
        return p if os.path.isfile(p) else None

    def delete(self, name: str) -> bool:
        p = self.path_of(name)
        if p is None or name == self._name:
            return False
        try:
            os.remove(p)
            return True
        except OSError:
            return False

    def tidy(self):
        """Keep keepDays and maxMB at most, oldest first."""
        files = self.files()
        cut = time.time() - self.keep_days * 86400
        total = 0
        for f in files:                                   # newest first
            total += f["kb"]
            if f["recording"]:
                continue
            if f["modified"] < cut or total > self.max_mb * 1024:
                try:
                    os.remove(os.path.join(self.folder, f["name"]))
                    log.info("recorder: removed %s", f["name"])
                except OSError:
                    pass

    def info(self) -> dict:
        files = self.files()
        return {"enabled": self.enabled, "recording": self._name or None, "label": self._label if self._f else "",
                "manual_until": self._manual_until if time.time() < self._manual_until else 0,
                "wide": [lg.short for lg in self._wide], "wide_live": self._wide_live,
                "files": files[:40], "total_mb": round(sum(f["kb"] for f in files) / 1024, 1),
                "keep_days": self.keep_days, "max_mb": self.max_mb}


def read_filtered(path: str, keep, trim=None) -> Dict[str, object]:
    """read(), keeping only the answers whose address passes keep(key), each passed through
    trim(key, data) if given (tests on big recordings: an NBA evening is gigabytes read whole)."""
    return read(path, keep, trim)


def read(path: str, keep=None, trim=None) -> Dict[str, object]:
    """Load a recording: {'header', 'answers': [(t, key, data)], 'events': [...]}. A file cut
    short (a power cut) is read up to its last complete line."""
    header: dict = {}
    answers, events = [], []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            while True:
                try:
                    line = f.readline()
                except (EOFError, OSError, gzip.BadGzipFile):
                    break
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except ValueError:
                    break                                  # half a line at the end
                if "v" in obj and not header:
                    header = obj
                elif "k" in obj:
                    if keep is None or keep(obj["k"]):
                        d = obj.get("d")
                        answers.append((float(obj["t"]), obj["k"], trim(obj["k"], d) if trim else d))
                elif "e" in obj:
                    events.append(obj)
    except OSError as e:
        raise ValueError("can't read %s: %s" % (path, e))
    answers.sort(key=lambda a: a[0])
    return {"header": header, "answers": answers, "events": events}
