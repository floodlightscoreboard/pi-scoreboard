# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Cached HTTP fetching. If a fetch fails we keep showing the last good data.

Freshness (strategy step 1.5): each JSON answer is also kept on disk (in
data/http_cache, written only when it has changed and at most once a minute per
address), so after a restart with the internet down the boards still draw the
last data they had. Every answer handed to a board is timed: `collect()` gathers
how far past its refresh time the data a board used was, so the board can show
that it's out of date (a grey Rail and its age).
"""
from __future__ import annotations

import collections
import contextlib
import hashlib
import json
import logging
import os
import random
import re
import threading
import time
import zlib
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import urlparse

import requests

from .takendown import TakenDown, family

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (X11; Linux aarch64) pi-scoreboard/1.0"

# answers refreshed this often or more are live data (live scores, match pages): they are
# out of date much sooner than a table or a forecast (audit P0.4, freshness.py)
LIVE_TTL = 60.0

# Easing off when a site says "too many requests" (HTTP 429, or 503 with Retry-After):
# the site isn't asked at all for a while, then a little less often until it has answered
# well for some time. Each further refusal doubles the wait.
BACKOFF_BASE = 60.0        # first wait; then 2, 4, 8 minutes, then 10 at most (BACKOFF_MAX)
BACKOFF_MAX = 600.0
MAX_STEP = 6
RETRY_AFTER_MAX = 1800.0   # the site's own "try again in" is followed, up to half an hour
RECOVER_GOOD = 3           # this many good answers in a row...
RECOVER_EVERY = 120.0      # ...and this long since the last change: one step back towards normal
ESSENTIAL_EASE = 1.5       # your live game's data is asked for this much less often while easing
SLOW_KEEP = 24 * 3600.0    # slow-downs are counted for a day on the Health page
IDLE_FORGET = 3600.0       # a site not asked for anything for an hour after its wait ends: no longer eased off
                           # (a one-off - a picture address on the Crests page - never answers again to clear it)
SLOW_FILE = "_slowdown.json"


class Throttled(ConnectionError):
    """The site said "too many requests" (429, or 503 with Retry-After)."""

    def __init__(self, retry_after: Optional[float] = None, status: int = 429):
        super().__init__("asked us to slow down (%d)" % status)
        self.retry_after = retry_after
        self.status = status


def retry_after_seconds(value) -> Optional[float]:
    """A Retry-After header: seconds, or a date. None when it's missing or unreadable."""
    if value is None or str(value).strip() == "":
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        pass
    try:
        return max(0.0, parsedate_to_datetime(str(value)).timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return None


def retrying_session(session):
    """A dropped connection is tried again at once, with a fresh one (22 Nov 2026).

    The board keeps its connections to a site open between requests. Every so often the far end (ESPN's
    servers, or a home router tidying its list of open connections) has quietly closed one, and the next
    request down it fails straight away with "Connection reset by peer" - once every 30-60 minutes on the
    owner's board, each logged as "Couldn't connect - check the Pi's internet connection" although the
    very next request worked. Requests that only read (GET) are now tried up to twice more, with a short
    pause, and a slow answer once more. Sending things (POST) is never repeated."""
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    class KeepAliveAdapter(HTTPAdapter):
        """Open connections send a tiny keep-alive every 30 s (23 Nov 2026). A connection left idle for ten
        minutes between two readings of a league was being forgotten by the network on the way, so the next
        reading down it was reset - every ten minutes on the owner's board. Keep-alives keep it remembered,
        and a connection that has really gone is noticed before it's used, not after."""

        def init_poolmanager(self, *args, **kwargs):
            kwargs["socket_options"] = keepalive_options()
            return super().init_poolmanager(*args, **kwargs)

    retry = Retry(total=2, connect=2, read=1, status=0, other=0, backoff_factor=0.3,
                  allowed_methods=frozenset({"GET", "HEAD"}), raise_on_status=False)
    adapter = KeepAliveAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def keepalive_options() -> list:
    """urllib3's own socket options, plus TCP keep-alives (Linux: first after 30 s idle, then every 15 s)."""
    import socket
    from urllib3.connection import HTTPConnection
    opts = list(HTTPConnection.default_socket_options) + [(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)]
    for name, value in (("TCP_KEEPIDLE", 30), ("TCP_KEEPINTVL", 15), ("TCP_KEEPCNT", 4)):
        if hasattr(socket, name):
            opts.append((socket.IPPROTO_TCP, getattr(socket, name), value))
    return opts


class _RetryIsInfo(logging.Filter):
    """urllib3 logs each quiet retry as a warning ("Retrying (Retry(total=1, ...")). A retry that worked
    isn't a problem, so it goes in the log as information, not into Health's Recent problems. If the retry
    fails too, the board's own warning says so, in plain words."""

    def filter(self, record):
        if record.levelno == logging.WARNING and str(record.msg).startswith("Retrying"):
            record.levelno, record.levelname = logging.INFO, "INFO"
            # never the address itself: a calendar's is as good as its password, and a slow one put it in the
            # downloaded log (25 Dec 2026)
            err = record.args[1] if isinstance(record.args, tuple) and len(record.args) > 1 else ""
            host = next((h for h in (getattr(getattr(err, a, None), "host", None) for a in ("conn", "_conn", "pool")) if h), None)
            if not host:                                # (where the site's name is depends on urllib3's age)
                m = re.search(r"host='([^']+)'", str(err) + repr(err))
                host = m.group(1) if m else "a site"
            why = _reason(err) or ("too slow to answer" if "timed out" in str(err).lower() else "no answer")
            record.msg, record.args = "Trying %s again: %s", (host, why)
        return True


logging.getLogger("urllib3.connectionpool").addFilter(_RetryIsInfo())


def _reason(e) -> str:
    """What actually went wrong, in a few words, from the error requests gives (for the log)."""
    s = str(e)
    for needle, words in (("Connection reset", "connection reset"), ("RemoteDisconnected", "connection closed"),
                          ("Connection aborted", "connection dropped"), ("Name or service not known", "address lookup failed"),
                          ("Temporary failure in name resolution", "address lookup failed"),
                          ("NameResolution", "address lookup failed"), ("Network is unreachable", "no network"),
                          ("Connection refused", "connection refused"), ("SSL", "secure connection failed")):
        if needle in s:
            return words
    return ""


def friendly(e) -> str:
    """A short, plain description of why a fetch failed (for the Health page)."""
    if isinstance(e, Throttled):
        return "The site asked us to slow down (%d) - easing off" % e.status
    if isinstance(e, requests.exceptions.Timeout):
        return "Timed out - the site was too slow to answer"
    if isinstance(e, requests.exceptions.HTTPError) and getattr(e, "response", None) is not None:
        return "The site replied with an error (%d)" % e.response.status_code
    if isinstance(e, requests.exceptions.ConnectionError):
        if "Read timed out" in str(e):        # a slow site, retried and still slow: not the Pi's connection
            return "Timed out - the site was too slow to answer (tried again)"
        why = _reason(e)
        return "Couldn't connect (%s, tried again) - check the Pi's internet connection" % why if why \
            else "Couldn't connect - check the Pi's internet connection"
    if isinstance(e, ValueError):
        return "The site sent something unreadable"
    return str(e)[:120]


IDLE_KEEP = 45 * 60           # an answer not asked for this long is dropped from memory (_sweep). It was 6 hours:
                              # with every game's match page kept that long, a Sunday evening of US sport held
                              # ~80 MB of answers nobody was looking at any more (the 72-hour runs of 8-16 Nov).
                              # If one is wanted again later it's fetched afresh - or, if ESPN isn't answering,
                              # read back from the copy on disk, as after a restart
SWEEP_EVERY = 600.0
TOUCH_EVERY = 1800.0         # an answer that came back the same marks its copy on disk as checked, half-hourly at most
BG_WORKERS = 2               # background fetches at once for the display (the display never waits)
DISK_TIDY_EVERY = 86400.0     # the copies on disk are tidied once a day (they used to be only at start-up)
CONNECT_TIMEOUT = 4.0         # a site that can't even be reached is given up on sooner than a slow answer
NOT_THERE_MIN, NOT_THERE_MAX = 30.0, 300.0    # an address the site says it hasn't got (404...) isn't asked again for this long
BROKEN_MIN, BROKEN_MAX = 20.0, 3600.0         # an address that breaks the site (500): this long, doubling each time it still does
BROKEN_SITE = 3                               # this many different addresses broken with no good answer between: it's the site


def _not_there(e) -> bool:
    """The site answered, and said this one address is wrong or missing (HTTP 4xx, other than "slow
    down" and "timed out"): that's about the address, not the site."""
    if not isinstance(e, requests.exceptions.HTTPError) or getattr(e, "response", None) is None:
        return False
    code = e.response.status_code
    return code in (400, 404, 410)          # (401 / 403 are the site refusing us: that is about the site)


def _breaks(e) -> bool:
    """The site answered this address with an error of its own (HTTP 5xx)."""
    r = getattr(e, "response", None)
    return isinstance(e, requests.exceptions.HTTPError) and r is not None and 500 <= r.status_code < 600


class Http:
    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers["User-Agent"] = UA
        retrying_session(self.session)
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._used_at: Dict[str, float] = {}    # key -> when it was last asked for (monotonic): see _sweep
        self._swept = time.monotonic()
        self._lock = threading.Lock()
        self._inflight: Dict[str, threading.Lock] = {}
        # For offline testing: a function url -> JSON/bytes, or None to use network
        self.override: Optional[Callable[[str], Any]] = None
        self.status: Dict[str, dict] = {}       # per site: last success / failure (Health page)
        self._sent: Dict[str, collections.deque] = {}   # per site: when each request went out, the last hour
        self._down: Dict[str, float] = {}       # site -> retry after (monotonic)
        self._fresh: Dict[str, float] = {}      # key -> when the data was last fetched (wall clock)
        self._written: Dict[str, float] = {}    # key -> when it was last saved to disk (monotonic)
        self._touched: Dict[str, float] = {}    # key -> when its unchanged copy was last marked as checked
        self._bytes: Dict[str, int] = {}        # key -> the size of ESPN's answer (memory breakdown)
        self._disk: Optional[str] = None
        self._tl = threading.local()
        self.tap: Optional[Callable[[str, Any], None]] = None    # the match recorder (recorder.py)
        self.slim: Optional[Callable[[str, Any], Any]] = None    # slim.answer: drops what the board never reads
        self._crc: Dict[str, int] = {}          # key -> checksum of the answer as the site sent it (for the recorder)
        self._slow: Dict[str, dict] = {}        # site -> {"step", "until" (monotonic), "until_wall", "good", "changed", "hits"}
        self.rng = random.random                # (tests fix this)
        self._gone: Dict[str, float] = {}       # key -> not asked again until (monotonic): the site said 404 / 400
        self._refusals: Dict[str, int] = {}     # key -> how many times in a row it has said so
        self._broken: Dict[str, tuple] = {}     # key -> (not asked again until, how long that was): it breaks the site
        self._breaking: Dict[str, set] = {}     # site -> the addresses broken since its last good answer
        self._said: Dict[tuple, float] = {}     # (competition or address, page, status) -> when it was last a warning
        self.takendown = TakenDown()            # competitions ESPN has stopped carrying: left alone
        # The display never waits (code review, 16 Nov 2026): on the thread that drives the panel, an answer
        # that's due for a refresh is served as held and fetched again in the background
        self.display_thread: Optional[threading.Thread] = None
        self._bg_want: Dict[str, tuple] = {}    # key -> (url, ttl, params, headers, essential): waiting to be fetched
        self._bg_now: set = set()               # ...and the ones a worker has in hand
        self._bg_cond = threading.Condition(self._lock)
        self._bg_threads: list = []
        self.bg_served = 0                      # answers served as held while a fresh one was fetched (Health)
        self._keep_days = 7.0
        self._tidied = time.monotonic()

    # ------------------------------------------------------------ disk copy
    def set_disk(self, folder: str, keep_days: float = 7.0):
        """Keep a copy of each answer in `folder`; tidy copies older than keep_days."""
        self._keep_days = keep_days
        try:
            os.makedirs(folder, exist_ok=True)
            self._disk = folder
            self._tidy_disk()
            self._load_slow()
        except OSError as e:
            log.warning("http cache folder %s: %s", folder, e)
            self._disk = None

    def _tidy_disk(self):
        """Remove copies older than the keep time (and files left half-written by a power cut). Done
        at start-up and once a day: a board left running for months writes a new file for every day's
        fixtures in every competition, and they used to be cleared only when it restarted."""
        self._tidied = time.monotonic()
        if not self._disk:
            return
        gone = 0
        try:
            names = os.listdir(self._disk)
        except OSError as e:
            log.debug("http cache tidy: %s", e)
            return
        # counted from the last answer that came in, not from today: a board with no internet for a week keeps what it has
        newest = 0.0
        for name in names:
            if name.endswith(".json") and name != SLOW_FILE:
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(self._disk, name)))
                except OSError:
                    pass
        cutoff = min(time.time(), newest or time.time()) - self._keep_days * 86400
        for name in names:
            if name == SLOW_FILE:
                continue
            p = os.path.join(self._disk, name)
            try:
                age_cut = time.time() - 3600 if name.endswith(".tmp") else cutoff
                if os.path.getmtime(p) < age_cut:
                    os.remove(p)
                    gone += 1
            except OSError:
                pass
        if gone:
            log.debug("http cache: %d old copies removed", gone)

    def _path(self, key: str) -> str:
        return os.path.join(self._disk, hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")

    def _save(self, key: str, data, changed: bool):
        if not self._disk or self.override is not None or not changed:
            return
        mono = time.monotonic()
        if mono - self._written.get(key, -1e9) < 60:
            return                                   # spare the SD card: once a minute at most
        self._written[key] = mono
        try:
            tmp = self._path(key) + ".tmp"
            text = json.dumps({"t": time.time(), "key": key, "data": data}, separators=(",", ":"))
            if key in self._bytes:
                self._bytes[key] = len(text)         # (what's held, now that the unread parts are gone)
            with open(tmp, "w") as f:
                f.write(text)
            os.replace(tmp, self._path(key))
        except (OSError, TypeError, ValueError) as e:
            log.debug("http cache save %s: %s", key, e)

    def _touch(self, key: str):
        """The answer came back the same: the copy on disk is still right as of now. Only the file's time
        is changed (no rewrite, so the SD card is spared), at most every TOUCH_EVERY. Without it the copy
        kept the time it last *changed* - a quiet league's table four days back - and when the board
        read it again after a restart, or after 45 minutes unused (_sweep), that board was marked as
        days out of date until the next answer came (Top 14 and Super Rugby, 13 Dec 2026)."""
        if not self._disk or self.override is not None:
            return
        mono = time.monotonic()
        if mono - self._touched.get(key, -1e9) < TOUCH_EVERY:
            return
        self._touched[key] = mono
        try:
            os.utime(self._path(key), None)
        except OSError as e:
            log.debug("http cache touch %s: %s", key, e)

    def _load(self, key: str):
        if not self._disk or self.override is not None:
            return None
        try:
            path = self._path(key)
            with open(path) as f:
                d = json.load(f)
            if d.get("key") == key:
                checked = float(d["t"])
                try:
                    checked = max(checked, min(os.path.getmtime(path), time.time()))     # (last confirmed: _touch)
                except OSError:
                    pass
                return checked, d["data"]
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            pass
        return None

    # ------------------------------------------------------------ easing off (429)
    @contextlib.contextmanager
    def essential(self):
        """with http.essential(): ... - answers asked for here are your live game's: while a site is
        being eased off they're slowed only a little, and everything else a lot."""
        prev = getattr(self._tl, "essential", False)
        self._tl.essential = True
        try:
            yield
        finally:
            self._tl.essential = prev

    def _slow_path(self) -> Optional[str]:
        return os.path.join(self._disk, SLOW_FILE) if self._disk else None

    def _save_slow(self):
        path = self._slow_path()
        if not path or self.override is not None:
            return
        body = {h: {"step": s["step"], "until_wall": s["until_wall"], "hits": s["hits"], "asked": s.get("asked", 0.0)}
                for h, s in self._slow.items() if s["step"] or s["hits"]}
        try:
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(body, f)
            os.replace(tmp, path)
        except OSError as e:
            log.debug("slow-down state save: %s", e)

    def _load_slow(self):
        """After a restart the board carries on easing off (a restart is no reason to ask again at once)."""
        path = self._slow_path()
        if not path:
            return
        from . import statefile as sf
        body = sf.read(path)
        mono, wall = time.monotonic(), time.time()
        for host, d in body.items():
            try:
                step = max(0, min(MAX_STEP, int(d.get("step") or 0)))
                until_wall = float(d.get("until_wall") or 0)
                hits = [float(t) for t in d.get("hits") or [] if wall - float(t) < SLOW_KEEP]
                asked = float(d.get("asked") or until_wall)
            except (TypeError, ValueError, AttributeError, OverflowError):
                continue
            if not until_wall == until_wall or until_wall - wall > RETRY_AFTER_MAX * 1.2:
                until_wall = wall                  # (a damaged file must never mean "don't ask ESPN for a year")
            if not step and not hits:
                continue
            left = max(0.0, until_wall - wall)
            self._slow[host] = {"step": step if left > 0 or step else 0, "until": mono + left,
                                "until_wall": until_wall, "good": 0, "changed": mono, "hits": hits,
                                "last_wait": 0.0, "asked": asked}

    def _throttle(self, url: str, retry_after: Optional[float], status: int = 429):
        """The site refused (too many requests): stop asking for a while - longer each time - and
        follow its own Retry-After when it gives one."""
        host = urlparse(url).netloc or url
        mono, wall = time.monotonic(), time.time()
        with self._lock:
            s = self._slow.setdefault(host, {"step": 0, "until": 0.0, "until_wall": 0.0, "good": 0,
                                             "changed": mono, "hits": [], "last_wait": 0.0, "asked": wall})
            s["asked"] = wall
            in_window = mono < s["until"]
            if not in_window:                      # (requests already on their way when the first refusal came don't escalate it)
                s["step"] = min(MAX_STEP, s["step"] + 1)
            base = min(BACKOFF_MAX, BACKOFF_BASE * (2 ** (s["step"] - 1)))
            wait = base
            if retry_after:
                wait = min(RETRY_AFTER_MAX, max(base, retry_after))
            wait *= 1.0 + 0.1 * self.rng()          # a little extra, so a restart doesn't line up with the site's clock
            if not in_window or mono + wait > s["until"]:
                s["until"], s["until_wall"] = mono + wait, wall + wait
            s["good"], s["changed"], s["last_wait"] = 0, mono, wait
            if not in_window:
                s["hits"] = [t for t in s["hits"] if wall - t < SLOW_KEEP] + [wall]
            first = not in_window
            step = s["step"]
        if first:
            log.warning("%s asked us to slow down (%d): not asking for %d s, then easing back in",
                        host, status, round(wait), extra={"short": "asked us to slow down - easing off", "url": url})
        self._save_slow()

    def _recovering(self, host: str):
        """A good answer from a site being eased off: after a few, and a couple of minutes, one step back to normal."""
        s = self._slow.get(host)
        if not s or not s["step"]:
            return
        mono = time.monotonic()
        if mono < s["until"]:
            return
        s["good"] += 1
        if s["good"] >= RECOVER_GOOD and mono - s["changed"] >= RECOVER_EVERY:
            s["step"] -= 1
            s["good"], s["changed"] = 0, mono
            if s["step"] == 0:
                log.info("%s: answering well again - back to the normal pace", host)
            self._save_slow()

    def _ease(self, host: str, ttl: float, essential: bool) -> float:
        """The refresh time to use while this site is being eased off."""
        s = self._slow.get(host)
        if s:
            s["asked"] = time.time()                     # the board still wants this site's answers
        step = s["step"] if s else 0
        if not step:
            return ttl
        if essential:
            return ttl * ESSENTIAL_EASE
        return min(max(ttl, 60.0) * (2 ** step), max(ttl, 3600.0))

    def _forget_idle(self):
        """Stop easing off a site the board hasn't asked for anything for IDLE_FORGET after its wait
        ended: only good answers bring a site back to normal, and a one-off request never gets one."""
        wall, gone = time.time(), []
        with self._lock:
            for host, s in self._slow.items():
                if s["step"] and wall - s["until_wall"] > IDLE_FORGET and wall - s.get("asked", 0.0) > IDLE_FORGET:
                    s["step"], s["good"], s["changed"] = 0, 0, time.monotonic()
                    gone.append(host)
        for host in gone:
            log.info("%s: not asked for anything for an hour - no longer easing off", host)
        if gone:
            self._save_slow()

    def easing(self, host: Optional[str] = None) -> bool:
        """True while a site (or any site) is being eased off: background work should wait."""
        self._forget_idle()
        if host is not None:
            s = self._slow.get(host)
            return bool(s and s["step"])
        return any(s["step"] for s in self._slow.values())

    def slowdowns(self) -> Dict[str, dict]:
        """For the Health page: per site, whether it's being eased off, until when, and how many
        times in the last day it said "too many requests"."""
        self._forget_idle()
        mono, wall = time.monotonic(), time.time()
        out = {}
        with self._lock:
            for host, s in self._slow.items():
                hits = [t for t in s["hits"] if wall - t < SLOW_KEEP]
                if not hits and not s["step"]:
                    continue
                waiting = s["until"] > mono
                out[host] = {"easing": bool(s["step"]), "waiting": waiting,
                             "until": s["until_wall"] if waiting else None,
                             "step": s["step"], "hits24": len(hits), "last": hits[-1] if hits else None}
        return out

    # ------------------------------------------------------------ freshness
    @contextlib.contextmanager
    def collect(self):
        """with http.collect() as rec: ... -> rec["late"] (seconds past the refresh
        time of the stalest data used) and rec["age"] (that data's age); the same for
        live data alone (refreshed every LIVE_TTL or sooner) in rec["live_late"] and
        rec["live_age"]; rec["missed"] counts answers that never came at all. Nested
        blocks count towards the block around them too."""
        prev = getattr(self._tl, "rec", None)
        rec = {"late": 0.0, "age": 0.0, "live_late": 0.0, "live_age": 0.0, "missed": 0}
        self._tl.rec = rec
        try:
            yield rec
        finally:
            self._tl.rec = prev
            if prev is not None:
                for late, age in (("late", "age"), ("live_late", "live_age")):
                    if rec[late] > prev[late]:
                        prev[late], prev[age] = rec[late], rec[age]
                prev["missed"] += rec["missed"]

    def peek(self, url: str, params: Optional[dict] = None) -> Optional[Any]:
        """The answer already held for this request, however old - never a request (and not
        counted towards freshness): for code that must not wait on the network."""
        key = url + ("?" + "&".join("%s=%s" % kv for kv in sorted(params.items())) if params else "")
        hit = self._cache.get(key)
        if hit:
            self._used_at[key] = time.monotonic()
        return hit[1] if hit else None

    def recall(self, url: str, params: Optional[dict] = None) -> Optional[Any]:
        """As peek, and from the copy on the card when memory hasn't got it: it's put back with its real age, so
        get_json can tell it's still in date. Memory forgets an answer after 45 minutes unused (_sweep) and at a
        restart, so one that stays right for hours was asked for again every morning. For F1's calendar and
        results, whose site asks for answers to be kept (28 Dec 2026)."""
        key = url + ("?" + "&".join("%s=%s" % kv for kv in sorted(params.items())) if params else "")
        if key not in self._cache:
            disk = self._load(key)
            if disk is not None:
                with self._lock:
                    self._fresh.setdefault(key, disk[0])
                    self._cache.setdefault(key, (time.monotonic() - max(0.0, time.time() - disk[0]), disk[1]))
        return self.peek(url, params)

    @contextlib.contextmanager
    def aside(self):
        """with http.aside(): ... - data used here doesn't count towards the block being timed
        (the moments' look at the Director and the big days, inside an event while a board is
        being drawn: their data being old says nothing about the board's)."""
        prev = getattr(self._tl, "rec", None)
        self._tl.rec = None
        try:
            yield
        finally:
            self._tl.rec = prev

    def _used(self, key: str, ttl: float):
        rec = getattr(self._tl, "rec", None)
        at = self._fresh.get(key)
        if rec is None or at is None:
            return
        age = time.time() - at
        late = age - ttl
        if late > rec["late"]:
            rec["late"], rec["age"] = late, age
        if ttl <= LIVE_TTL and late > rec["live_late"]:
            rec["live_late"], rec["live_age"] = late, age

    def _missed(self):
        rec = getattr(self._tl, "rec", None)
        if rec is not None:
            rec["missed"] += 1

    def not_there(self, url: str, params: Optional[dict] = None) -> bool:
        """The site said it hasn't got this address (a 404 and the like) the last time it was asked."""
        key = url + ("?" + "&".join("%s=%s" % kv for kv in sorted(params.items())) if params else "")
        return self._gone.get(key, 0.0) > time.monotonic()

    def left_alone(self, url: str) -> bool:
        """ESPN has taken this address's competition down, so it isn't being asked for (takendown.py)."""
        return self.override is None and self.takendown.on(url)

    def _held(self, key: str, ttl: float) -> Optional[Any]:
        """What's held for a competition that's left alone, however old: it isn't late, because nothing newer is coming."""
        self._used_at[key] = time.monotonic()
        cached = self._cache.get(key)
        if cached is None:
            disk = self._load(key)
            if disk is None:
                return None
            with self._lock:
                self._fresh.setdefault(key, disk[0])
                cached = self._cache.setdefault(key, (time.monotonic() - ttl, disk[1]))
        return cached[1]

    def _worth_saying(self, url: str, key: str, code: int) -> bool:
        """An address the site says it hasn't got is a warning when it says so twice running, and then once a day:
        the same one every five minutes used to push everything else out of Recent problems (24 Dec 2026)."""
        n = self._refusals[key] = self._refusals.get(key, 0) + 1
        now, what = time.monotonic(), (family(url) or url, urlparse(url).path.rsplit("/", 1)[-1], code)
        if n < 2 or now - self._said.get(what, -1e9) < 86400.0:
            return False
        self._said[what] = now
        return True

    def age(self, key_prefix: str) -> Optional[float]:
        """Seconds since anything starting with key_prefix was last fetched."""
        ts = [t for k, t in list(self._fresh.items()) if k.startswith(key_prefix)]
        return time.time() - max(ts) if ts else None

    def sent(self, url: str) -> None:
        """A request went out to this site (Health: requests an hour, Dec 2026)."""
        host = urlparse(url).netloc or url
        now = time.monotonic()
        with self._lock:
            q = self._sent.setdefault(host, collections.deque())
            q.append(now)
            while q and now - q[0] > 3600:
                q.popleft()

    def per_hour(self) -> Dict[str, int]:
        """Requests to each site in the last hour."""
        now = time.monotonic()
        with self._lock:
            for q in self._sent.values():
                while q and now - q[0] > 3600:
                    q.popleft()
            return {h: len(q) for h, q in self._sent.items() if q}

    def heard(self, name: str, ask: Callable[[], Any]) -> Any:
        """Run a fetch the board does its own way (a calendar, a warnings feed) and tell Health how it went. `name` is
        the site's address, or a word for it when the address is private."""
        try:
            got = ask()
        except Exception as e:
            self.note(name, False, friendly(e) if isinstance(e, requests.RequestException) else type(e).__name__, down=False)
            raise
        self.note(name, True)
        return got

    def note(self, url: str, ok: bool, error: str = "", down: bool = True):
        """`down` False: this failure is about one address (404), so the site isn't skipped for it."""
        host = urlparse(url).netloc or url
        s = self.status.setdefault(host, {"ok": 0, "failed": 0})
        if ok:
            s["ok"] += 1
            s["ok_at"] = time.time()
            self._down.pop(host, None)
            self._breaking.pop(host, None)
            self._recovering(host)
        else:
            s["failed"] += 1
            s["fail_at"] = time.time()
            s["error"] = error[:200]
            # don't keep waiting on a site that isn't answering: skip it for 20s
            if down:
                self._down[host] = time.monotonic() + 20.0

    def _it_broke(self, url: str, key: str, code: int, ttl: float) -> tuple:
        """An address the site answers with a 500: (is it the whole site?, is it worth a warning?).

        ESPN's page for a rugby club's fixtures breaks every time (25 Dec 2026), and each 500 used to count as ESPN
        being down: nothing at all was asked of it for up to 20 seconds, your live game's score included. Now only that
        address waits: 20 seconds, then twice as long each time, up to its own refresh time (so a live score is still
        asked for every 20) or an hour. When three different ones break with
        no good answer in between, it's ESPN that's in trouble, and the board waits as it always has."""
        now, host = time.monotonic(), urlparse(url).netloc
        most = max(BROKEN_MIN, min(BROKEN_MAX, ttl))
        wait = min(most, self._broken[key][1] * 2) if key in self._broken else BROKEN_MIN
        bad = self._breaking.setdefault(host, set())
        bad.add(key)
        if len(bad) >= BROKEN_SITE:
            self._broken[key] = (now + BROKEN_MIN, BROKEN_MIN)       # (not this address's fault)
            say = now - self._said.get((host, "", code), -1e9) > 600.0
            if say:
                self._said[(host, "", code)] = now
            return True, say
        self._broken[key] = (now + wait, wait)
        return False, self._worth_saying(url, key, code)

    def _check_up(self, url: str):
        host = urlparse(url).netloc
        slow = self._slow.get(host)
        if slow:
            slow["asked"] = time.time()
        if slow and time.monotonic() < slow["until"]:            # asked to slow down: no request at all
            raise ConnectionError("asked us to slow down - retrying shortly")
        until = self._down.get(host)
        if until and time.monotonic() < until and self.override is None:
            raise ConnectionError("site not answering - retrying shortly")

    @staticmethod
    def _refused(r):
        """Raise Throttled for a "too many requests" answer (429, or 503 with Retry-After)."""
        code = r.status_code
        if code == 429 or (code == 503 and r.headers.get("Retry-After")):
            raise Throttled(retry_after_seconds(r.headers.get("Retry-After")), code)

    def _key_lock(self, key: str) -> threading.Lock:
        with self._lock:
            lk = self._inflight.get(key)
            if lk is None:
                lk = self._inflight[key] = threading.Lock()
            return lk

    # ------------------------------------------------------------ the display never waits
    def _on_display(self) -> bool:
        return (self.display_thread is not None and self.override is None
                and threading.current_thread() is self.display_thread)

    def later(self, key: str, job: Callable[[], Any]):
        """Do something else that waits on the network (a crest, what Spotify's playing) in the background, once."""
        self._later(key, (job,))

    def _later(self, key: str, args: tuple):
        """Fetch this answer in the background (once, however often it's asked for meanwhile)."""
        with self._lock:
            if key in self._bg_want or key in self._bg_now:
                return
            self._bg_want[key] = args
            self._bg_threads = [t for t in self._bg_threads if t.is_alive()]
            if len(self._bg_threads) < BG_WORKERS:
                t = threading.Thread(target=self._bg_loop, daemon=True, name="fetch")
                self._bg_threads.append(t)
                t.start()
            self._bg_cond.notify()

    def _bg_loop(self):
        while True:
            with self._lock:
                if not self._bg_want:
                    if not self._bg_cond.wait(60.0) and not self._bg_want:
                        self._bg_threads = [t for t in self._bg_threads if t is not threading.current_thread()]
                        return                   # idle for a minute: this worker goes (another starts when needed)
                    continue
                key, args = next(iter(self._bg_want.items()))
                del self._bg_want[key]                     # (taken: the other worker gets the next one, not this one too)
                self._bg_now.add(key)
            try:
                if len(args) == 1:
                    args[0]()
                else:
                    url, ttl, params, headers, essential = args
                    self.get_json(url, ttl=ttl, params=params, headers=headers, essential=essential)
            except Exception as e:                         # (get_json catches its own; never let a worker die)
                log.debug("background fetch %s: %s", key, e)
            with self._lock:
                self._bg_now.discard(key)

    def get_json(self, url: str, ttl: float = 60.0, params: Optional[dict] = None,
                 headers: Optional[dict] = None, essential: Optional[bool] = None) -> Optional[Any]:
        key = url + ("?" + "&".join("%s=%s" % kv for kv in sorted(params.items())) if params else "")
        host = urlparse(url).netloc
        ess = bool(getattr(self._tl, "essential", False)) if essential is None else bool(essential)
        eased = self._ease(host, ttl, ess)               # = ttl unless this site said "too many requests"
        self._sweep()
        if self.override is None and self.takendown.leave(url):       # ESPN has taken this competition down
            return self._held(key, ttl)
        if self._on_display():
            # The panel's own thread: never wait on the network for an answer the board already has. It is
            # used as it is (its real age counts towards the board's freshness, so a stale one still shows
            # its age) and the new one is fetched in the background for the next frame or turn. A slow
            # ESPN used to hold the panel for up to 10 seconds a request (code review, 16 Nov 2026).
            mono = time.monotonic()
            cached = self._cache.get(key)
            if cached is None:
                disk = self._load(key)                   # after a restart: the last copy on disk
                if disk is not None:
                    with self._lock:
                        self._fresh.setdefault(key, disk[0])
                        cached = self._cache.setdefault(key, (mono - max(ttl, eased), disk[1]))
            if cached is not None:
                self._used_at[key] = mono
                if mono - cached[0] >= eased:
                    self.bg_served += 1
                    self._later(key, (url, ttl, params, headers, essential))
                self._used(key, ttl if ess else eased)
                return cached[1]
            # nothing held at all (a new day's fixtures, say): this one has to be fetched now
        with self._key_lock(key):
            now = time.monotonic()
            self._used_at[key] = now
            cached = self._cache.get(key)
            if cached and now - cached[0] < eased:
                # (your live game's data is judged against its normal refresh time, so while a site is being
                # eased off it shows its age honestly; everything else is judged against the slower one)
                self._used(key, ttl if ess else eased)
                return cached[1]
            try:
                if self._gone.get(key, 0.0) > now:
                    raise ConnectionError("the site hasn't got this address - retrying shortly")
                if self.override is None and self._broken.get(key, (0.0, 0.0))[0] > now:
                    raise ConnectionError("this address breaks the site - retrying shortly")
                self._check_up(url)                       # a site that asked us to slow down isn't asked at all
                whole_changed = None
                self.sent(url)
                if self.override is not None:
                    data = self.override(key)
                else:
                    r = self.session.get(url, params=params, headers=headers,
                                         timeout=(min(CONNECT_TIMEOUT, self.timeout), self.timeout))
                    self._refused(r)
                    r.raise_for_status()
                    data = r.json()
                    self._bytes[key] = len(r.content)   # (for the 72-hour run's memory breakdown)
                    if self.tap is not None:
                        crc = zlib.crc32(r.content)
                        whole_changed = self._crc.get(key) != crc
                        self._crc[key] = crc
                if whole_changed and self.tap is not None:      # the recorder gets the answer whole...
                    try:
                        self.tap(key, data)
                    except Exception as e:
                        log.debug("recorder tap: %s", e)
                if self.slim is not None:                       # ...the board keeps what it reads (slim.py)
                    data = self.slim(key, data)
                changed = cached is None or cached[1] != data
                self._save(key, data, changed)
                if not changed:
                    self._touch(key)
                if changed and whole_changed is None and self.tap is not None:
                    try:
                        self.tap(key, data)
                    except Exception as e:
                        log.debug("recorder tap: %s", e)
                self._cache[key] = (now, data)
                self._fresh[key] = time.time()
                self._gone.pop(key, None)
                self._broken.pop(key, None)
                self._refusals.pop(key, None)
                if self.override is None and self.takendown.answered(url):
                    for k in [k for k in list(self._said) if k[0] == family(url)]:
                        self._said.pop(k, None)              # it's back: if ESPN refuses it again, that's news
                self.note(url, True)
                return data
            except Exception as e:  # network down, ESPN hiccup, bad JSON...
                if isinstance(e, Throttled):
                    self._throttle(url, e.retry_after, e.status)
                skipped = "retrying shortly" in str(e)
                # "not found" for one address says nothing about the site: only that address is left
                # alone for a while. (It used to count as the whole site being down for 20 s - so one
                # bad address, asked for every few seconds, held up every other answer from ESPN, your
                # live game's included: code review, 16 Nov 2026.)
                one = _not_there(e)
                left, say, site, about = False, not skipped, True, url
                if self.override is None and _breaks(e):
                    site, say = self._it_broke(url, key, e.response.status_code, ttl)
                    if site:
                        about = "https://%s/" % host               # (the whole site: no one competition named)
                if one:
                    self._gone[key] = now + min(NOT_THERE_MAX, max(NOT_THERE_MIN, ttl))
                    code = e.response.status_code
                    left = self.override is None and self.takendown.refused(url, key, code)
                    say = not left and self._worth_saying(url, key, code)
                if not skipped and not left:
                    self.note(url, False, friendly(e), down=site and not one)
                (log.warning if say else log.debug)("fetch failed %s: %s", key, e,
                                                    extra={"short": friendly(e), "url": about})
                if left:
                    return self._held(key, ttl)
                if cached is None:
                    disk = self._load(key)               # after a restart: the last copy on disk
                    if disk is not None:
                        self._fresh.setdefault(key, disk[0])
                        cached = (now, disk[1])
                if cached:
                    # back off: treat stale data as fresh for a short while
                    self._cache[key] = (now - max(0.0, ttl - 30.0), cached[1])
                    self._used(key, ttl if ess else eased)
                    return cached[1]
                self._missed()
                return None

    def _sweep(self, now: Optional[float] = None):
        """Forget answers nobody has asked for in IDLE_KEEP (the 72-hour run, 8-11 Nov 2026: every
        day's fixtures for every league, and every match page, stayed in memory for good - 33 more
        a day, about 2 MB a day). The copy on disk (the last good answer, for outages) isn't touched,
        and anything still in use is asked for far more often than this."""
        now = time.monotonic() if now is None else now
        if now - self._swept < SWEEP_EVERY:
            return
        self._swept = now
        if self._disk and self.override is None and time.monotonic() - self._tidied > DISK_TIDY_EVERY:
            self._tidy_disk()
        for k in [k for k, t in list(self._gone.items()) if t <= now]:
            self._gone.pop(k, None)
        for k in [k for k, t in list(self._said.items()) if now - t > 86400.0]:
            self._said.pop(k, None)
        for k in [k for k, (t, _) in list(self._broken.items()) if now - t > BROKEN_MAX]:
            self._broken.pop(k, None)                         # (not asked for in an hour since it could be)
        with self._lock:
            old = [k for k, t in list(self._used_at.items()) if now - t > IDLE_KEEP]
            for k in old:
                lk = self._inflight.get(k)
                if lk is not None and lk.locked():
                    continue                              # being fetched right now
                self._used_at.pop(k, None)
                self._cache.pop(k, None)
                self._fresh.pop(k, None)
                self._bytes.pop(k, None)
                self._crc.pop(k, None)
                self._written.pop(k, None)
                self._touched.pop(k, None)
                self._refusals.pop(k, None)
                self._inflight.pop(k, None)
            gone = [k for k in self._cache if k not in self._used_at]     # (stored some other way)
            for k in gone:
                self._used_at[k] = now
        if old:
            log.debug("http: %d answers not asked for in %d h forgotten", len(old), IDLE_KEEP // 3600)

    def held(self) -> int:
        return len(self._cache)

    def held_kb(self) -> int:
        """The answers held in memory, as the JSON ESPN sent (the Python objects take several times this)."""
        with self._lock:
            return round(sum(self._bytes.get(k, 0) for k in list(self._cache)) / 1024.0)

    def snapshot(self):
        """Every answer held now: [(key, data)] (the match recorder starts with these)."""
        with self._lock:
            return [(k, v[1]) for k, v in self._cache.items()]

    def get_bytes(self, url: str, quiet: bool = False) -> Optional[bytes]:
        try:
            if self.override is not None:
                return self.override(url)
            self._check_up(url)
            r = self.session.get(url, timeout=(min(CONNECT_TIMEOUT, self.timeout), self.timeout))
            self._refused(r)
            r.raise_for_status()
            self.note(url, True)
            return r.content
        except Exception as e:
            if isinstance(e, Throttled):
                self._throttle(url, e.retry_after, e.status)
            if not quiet and "retrying shortly" not in str(e):
                self.note(url, False, friendly(e), down=not _not_there(e))
            (log.debug if quiet else log.warning)("download failed %s: %s", url, e)
            return None

    def post_form(self, url: str, data: dict, auth=None) -> Optional[dict]:
        """A sign-in form (Spotify's token refresh). A connection dropped before an answer is tried once more:
        asking for a fresh sign-in twice is harmless, unlike sending something twice."""
        try:
            try:
                r = self.session.post(url, data=data, auth=auth, timeout=self.timeout)
            except requests.exceptions.ConnectionError as e:
                if isinstance(e, requests.exceptions.ConnectTimeout) or not _reason(e):
                    raise
                r = self.session.post(url, data=data, auth=auth, timeout=self.timeout)
            r.raise_for_status()
            self.note(url, True)
            return r.json()
        except Exception as e:
            self.note(url, False, friendly(e))
            log.warning("post failed %s: %s", url, e)
            return None
