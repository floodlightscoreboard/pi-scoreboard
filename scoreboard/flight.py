# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The flight recorder (audit P0.1): what the panel showed, for how long, and why.

Every time the board puts something on the panel it is logged: when it started,
how long it stayed, where it came from (the rotation, your live game, a Director
spot, an Almanac moment, a celebration, a message...), the board or game, the
reason, how old its data was, the profile in force and the TV Sync delay.
Banners over a board, the Director's corner bug (when it's actually drawn) and
the Director's decisions are logged too. A board the Director skipped is logged
with no time on screen. The Director's ledger adds one row per game shown: the
path (a league board's turn, a spot, the break from your game, the split), the
seconds, its score and reasons - so airtime can be read game by game.

It lives in data/flight.db (SQLite), is written in small batches (about once a
minute) to spare the SD card, and keeps 30 days (`flight: keepDays`). The Health
page shows a day's summary - airtime by source, the boards that had the most
time, repeats, banners, skips - and /flight.csv downloads the raw log, so the
Director's choices can be judged on evidence (Gate 3) rather than memory.

Nothing here leaves the Pi, and data/ is never in the update package.
"""
from __future__ import annotations

import csv
import io
import logging
import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

log = logging.getLogger(__name__)

# where a scene came from (the Health page's names for them)
SOURCES = {
    "rotation": "Boards in the rotation",
    "live": "Your live game",
    "other_live": "Other live scores (break from your game)",
    "live_round": "Live round (every few boards)",
    "director": "Director's extra showings",
    "matchday": "Match-day show",
    "celebration": "Celebrations",
    "almanac": "Almanac moments",
    "programme": "The Programme (Today, Tonight, This weekend)",
    "whileout": "While You Were Out",
    "walkout": "Kick-off walk-outs",
    "highlights": "Your highlights show",
    "morning": "The morning after",
    "slept": "While you slept",
    "typed": "The results, typed out",
    "deadline": "Deadline day",
    "yours": "Your season: the chart, your tickets and when you watch",
    "whatif": "What if?",
    "party": "Watch-party predictor",
    "room": "The games room",
    "quiz": "Quiz night",
    "sweep": "Your sweepstake", "through": "Your team going through", "cricket": "A wicket, a hundred, a six or a win",
    "guests": "Guests: who's in the house",
    "predictions": "The prediction league",
    "between": "Between boards (Spotify)",
    "message": "Messages and test cards",
    "show_now": "Show now",
    "hold": "Held boards",
    "ember": "Ember clock",
    "wifi": "Getting on to a Wi-Fi",
    "idle": "Nothing to show",
    "screen_off": "Screen off",
}
OVERLAYS = ("banner", "corner")
REPEAT_WINDOW = 600.0           # the same thing again within 10 minutes counts as a repeat
NOT_REPEATS = ("live", "hold", "screen_off", "idle", "ember", "message", "show_now", "celebration", "whileout", "walkout", "yours", "whatif", "room", "quiz", "wifi")
FLUSH_EVERY = 60.0
FLUSH_ROWS = 60


class FlightRecorder:
    def __init__(self, data_dir: str):
        self.path = os.path.join(data_dir, "flight.db")
        self.enabled = True
        self.keep_days = 30
        self.lock = threading.RLock()
        self._db: Optional[sqlite3.Connection] = None
        self._rows: List[tuple] = []
        self._notes: List[tuple] = []
        self._games: List[tuple] = []
        self._stack: List[dict] = []             # scenes playing now (a celebration can interrupt a board)
        self._flushed = time.monotonic()
        self._pruned = 0.0
        self.ctx = None

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.enabled = cfg.get("enabled", True) is not False
        try:
            self.keep_days = max(1, min(365, int(cfg.get("keepDays", 30))))
        except (TypeError, ValueError):
            self.keep_days = 30

    # ------------------------------------------------------------- storage
    def _conn(self) -> Optional[sqlite3.Connection]:
        if self._db is None:
            db = None
            try:
                db = sqlite3.connect(self.path, timeout=5, check_same_thread=False)
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("PRAGMA synchronous=NORMAL")
                db.execute("CREATE TABLE IF NOT EXISTS scenes (start REAL, secs REAL, source TEXT, name TEXT, "
                           "subject TEXT, reason TEXT, age REAL, profile TEXT, tv REAL, cont INTEGER)")
                db.execute("CREATE INDEX IF NOT EXISTS scenes_start ON scenes(start)")
                db.execute("CREATE TABLE IF NOT EXISTS notes (t REAL, kind TEXT, what TEXT)")
                db.execute("CREATE INDEX IF NOT EXISTS notes_t ON notes(t)")
                db.execute("CREATE TABLE IF NOT EXISTS games (t REAL, path TEXT, league TEXT, game TEXT, "
                           "secs REAL, score INTEGER, reasons TEXT)")
                db.execute("CREATE INDEX IF NOT EXISTS games_t ON games(t)")
                db.commit()
                self._db = db
            except sqlite3.Error as e:
                log.warning("flight recorder: %s", e)
                # a damaged file (a power cut, a worn card): keep it aside once and start a new log, rather
                # than recording nothing from then on (code review, 15 Nov 2026)
                text = str(e).lower()
                if not getattr(self, "_replaced", False) and any(
                        w in text for w in ("malformed", "not a database", "corrupt", "encrypted")):
                    self._replaced = True
                    try:
                        if db is not None:
                            db.close()
                        os.replace(self.path, "%s.damaged-%s" % (self.path, time.strftime("%Y%m%d-%H%M%S")))
                        for ext in ("-wal", "-shm"):
                            if os.path.exists(self.path + ext):
                                os.remove(self.path + ext)
                        log.error("flight recorder: its file was damaged - kept aside, a new log started")
                        return self._conn()
                    except OSError as e2:
                        log.warning("flight recorder: %s", e2)
                return None
        return self._db

    def flush(self, force: bool = False):
        with self.lock:
            due = force or len(self._rows) + len(self._notes) + len(self._games) >= FLUSH_ROWS or \
                time.monotonic() - self._flushed >= FLUSH_EVERY
            if not due or not (self._rows or self._notes or self._games):
                return
            rows, notes, games = self._rows, self._notes, self._games
            self._rows, self._notes, self._games = [], [], []
            self._flushed = time.monotonic()
            db = self._conn()
            if db is None:
                return
            try:
                db.executemany("INSERT INTO scenes VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
                db.executemany("INSERT INTO notes VALUES (?,?,?)", notes)
                db.executemany("INSERT INTO games VALUES (?,?,?,?,?,?,?)", games)
                if time.time() - self._pruned > 3600:
                    cut = time.time() - self.keep_days * 86400
                    db.execute("DELETE FROM scenes WHERE start < ?", (cut,))
                    db.execute("DELETE FROM notes WHERE t < ?", (cut,))
                    db.execute("DELETE FROM games WHERE t < ?", (cut,))
                    self._pruned = time.time()
                db.commit()
            except sqlite3.Error as e:
                log.warning("flight recorder: %s", e)

    # ------------------------------------------------------------- logging
    def _context(self) -> tuple:
        ctx = self.ctx
        profile, tv = "", 0.0
        try:
            profile = ctx.profiles.current() or ""
        except Exception:
            pass
        try:
            tv = float(ctx.tvsync.delay())
        except Exception:
            pass
        return profile, tv

    def begin(self, source: str, name: str = "", subject: str = "", reason: str = "", age=None) -> Optional[dict]:
        """Something went on the panel. Returns a token for end()."""
        if not self.enabled:
            return None
        now, mono = time.time(), time.monotonic()
        profile, tv = self._context()
        rec = {"source": source, "name": name or "", "subject": subject or name or "", "reason": reason or "",
               "age": age, "profile": profile, "tv": tv, "start": now, "mono": mono, "cont": 0}
        with self.lock:
            if self._stack:                       # the scene underneath pauses (a celebration, a message)
                self._close(self._stack[-1], now, mono)
            self._stack.append(rec)
        return rec

    def end(self, rec: Optional[dict]):
        if rec is None:
            return
        now, mono = time.time(), time.monotonic()
        with self.lock:
            if rec in self._stack:
                while self._stack:
                    top = self._stack.pop()
                    self._close(top, now, mono)
                    if top is rec:
                        break
            if self._stack:                       # the scene underneath carries on
                under = self._stack[-1]
                under.update(start=now, mono=mono, cont=1)
        self.flush()

    def _close(self, rec: dict, now: float, mono: float):
        secs = max(0.0, mono - rec["mono"])
        if secs < 0.05 and rec.get("cont"):
            return
        row = (round(rec["start"], 2), round(secs, 2), rec["source"], rec["name"][:80], rec["subject"][:80],
               rec["reason"][:200], None if rec["age"] is None else round(float(rec["age"]), 1),
               rec["profile"], rec["tv"], rec["cont"])
        last = self._rows[-1] if self._rows else None
        # the same long state again straight after (screen off, nothing to show): one row
        if last and last[2] == row[2] and last[3] == row[3] and row[2] in ("screen_off", "idle", "ember") and \
                abs(last[0] + last[1] - row[0]) < 5:
            self._rows[-1] = last[:1] + (round(row[0] + row[1] - last[0], 2),) + last[2:]
            return
        self._rows.append(row)

    def mark(self, source: str, name: str = "", reason: str = "", secs: float = 0.0):
        """A moment rather than a scene: a skipped board, a banner, the corner bug."""
        if not self.enabled:
            return
        profile, tv = self._context()
        with self.lock:
            self._rows.append((round(time.time(), 2), round(secs, 2), source, name[:80], name[:80], reason[:200],
                               None, profile, tv, 0))
        self.flush()

    def note(self, kind: str, what: str):
        """A decision (the Director's, say), with no time on screen."""
        if not self.enabled:
            return
        with self.lock:
            self._notes.append((round(time.time(), 2), kind, what[:300]))

    def game(self, path: str, league: str, game: str, secs: float, score=None, reasons: str = ""):
        """The Director's ledger: one game on the panel (path: board / spot / break / split)."""
        if not self.enabled:
            return
        with self.lock:
            self._games.append((round(time.time(), 2), path, (league or "")[:20], (game or "")[:40],
                                round(float(secs or 0), 2), score, (reasons or "")[:160]))

    # ------------------------------------------------------------- reading
    def _day_bounds(self, day: str, tz=None):
        d = datetime.strptime(day, "%Y-%m-%d")
        if tz is not None:
            d = d.replace(tzinfo=tz)
        start = d.timestamp()
        return start, (d + timedelta(days=1)).timestamp()

    def rows(self, t0: float, t1: float) -> List[tuple]:
        self.flush(force=True)
        db = self._conn()
        if db is None:
            return []
        with self.lock:
            return db.execute("SELECT * FROM scenes WHERE start >= ? AND start < ? ORDER BY start",
                              (t0, t1)).fetchall()

    def notes(self, t0: float, t1: float) -> List[tuple]:
        self.flush(force=True)
        db = self._conn()
        if db is None:
            return []
        with self.lock:
            return db.execute("SELECT * FROM notes WHERE t >= ? AND t < ? ORDER BY t", (t0, t1)).fetchall()

    def games(self, t0: float, t1: float) -> List[tuple]:
        self.flush(force=True)
        db = self._conn()
        if db is None:
            return []
        with self.lock:
            return db.execute("SELECT * FROM games WHERE t >= ? AND t < ? ORDER BY t", (t0, t1)).fetchall()

    def summary(self, day: str, tz=None) -> dict:
        """One day: airtime by source, the boards with the most time, repeats, banners, skips."""
        t0, t1 = self._day_bounds(day, tz)
        rows = self.rows(t0, t1)
        by_source: Dict[str, float] = {}
        by_name: Dict[str, float] = {}
        shows: Dict[str, int] = {}
        last_seen: Dict[str, float] = {}
        repeats, examples = 0, {}
        banners = corners = skips = 0
        stale = 0.0
        for start, secs, source, name, subject, reason, age, profile, tv, cont in rows:
            if source == "banner":
                banners += 1
                continue
            if source == "corner":
                corners += 1
                continue
            if source == "skip":
                skips += 1
                continue
            by_source[source] = by_source.get(source, 0.0) + secs
            if source not in ("screen_off", "idle"):
                label = name or SOURCES.get(source, source)
                by_name[label] = by_name.get(label, 0.0) + secs
                if not cont:
                    shows[label] = shows.get(label, 0) + 1
            if age and age > 0:
                stale += secs
            key = source + "|" + (subject or name)
            if not cont and source not in NOT_REPEATS:
                if key in last_seen and start - last_seen[key] < REPEAT_WINDOW:
                    repeats += 1
                    examples[name or subject] = examples.get(name or subject, 0) + 1
                last_seen[key] = start + secs
        shown = sum(v for k, v in by_source.items() if k not in ("screen_off", "idle"))
        per_game: Dict[str, dict] = {}
        for t, path, league, game, secs, score, reasons in self.games(t0, t1):
            k = "%s (%s)" % (game, league) if league else game
            e = per_game.setdefault(k, {"name": k, "secs": 0.0, "shows": 0, "paths": {}, "best": 0})
            e["secs"] += secs or 0
            e["shows"] += 1
            e["paths"][path] = e["paths"].get(path, 0) + 1
            e["best"] = max(e["best"], score or 0)
        top = sorted(by_name.items(), key=lambda kv: -kv[1])[:12]
        return {
            "day": day,
            "scenes": len(rows),
            "on_screen": round(shown),
            "sources": [{"source": k, "label": SOURCES.get(k, k), "secs": round(v),
                         "pct": round(100 * v / shown, 1) if shown and k not in ("screen_off", "idle") else None}
                        for k, v in sorted(by_source.items(), key=lambda kv: -kv[1])],
            "top": [{"name": k, "secs": round(v), "shows": shows.get(k, 0)} for k, v in top],
            "repeats": repeats,
            "repeat_examples": sorted(examples.items(), key=lambda kv: -kv[1])[:5],
            "banners": banners, "corner_bugs": corners, "skips": skips,
            "stale_secs": round(stale),
            "decisions": len(self.notes(t0, t1)),
            "games": [dict(e, secs=round(e["secs"])) for e in
                      sorted(per_game.values(), key=lambda e: -e["secs"])[:10]],
        }

    def days(self, tz=None) -> List[str]:
        """Days with something logged, newest first (for the Health page's picker)."""
        self.flush(force=True)
        db = self._conn()
        if db is None:
            return []
        with self.lock:
            lo = db.execute("SELECT MIN(start) FROM scenes").fetchone()[0]
        if lo is None:
            return []
        out, d = [], datetime.fromtimestamp(time.time(), tz).date()
        first = datetime.fromtimestamp(lo, tz).date()
        while d >= first and len(out) < self.keep_days + 1:
            out.append(d.isoformat())
            d -= timedelta(days=1)
        return out

    def csv(self, days: int = 7, tz=None) -> str:
        t1 = time.time()
        t0 = t1 - days * 86400
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["time", "seconds", "source", "name", "subject", "reason", "data_age_s", "profile",
                    "tv_sync_s", "continued"])
        for r in self.rows(t0, t1 + 1):
            w.writerow([datetime.fromtimestamp(r[0], tz).strftime("%Y-%m-%d %H:%M:%S")] + list(r[1:]))
        w.writerow([])
        w.writerow(["time", "decision", "what"])
        for t, kind, what in self.notes(t0, t1 + 1):
            w.writerow([datetime.fromtimestamp(t, tz).strftime("%Y-%m-%d %H:%M:%S"), kind, what])
        w.writerow([])
        w.writerow(["time", "game_shown_by", "league", "game", "seconds", "score", "reasons"])
        for t, path, league, game, secs, score, reasons in self.games(t0, t1 + 1):
            w.writerow([datetime.fromtimestamp(t, tz).strftime("%Y-%m-%d %H:%M:%S"), path, league, game, secs,
                        "" if score is None else score, reasons])
        return buf.getvalue()

    def close(self):
        self.flush(force=True)
        with self.lock:
            if self._db is not None:
                try:
                    self._db.close()
                except sqlite3.Error:
                    pass
                self._db = None
