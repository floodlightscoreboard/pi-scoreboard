# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""An optional PIN for the control page (review W12). Off unless you set one.

With a PIN set, each phone or computer asks for it once and is then remembered for
180 days (a cookie the page can't read). Shortcuts and Home Assistant send it in an
`X-PIN` header instead. Wrong guesses are slowed down: after five, that address waits
a minute, then longer each time, up to 15 minutes.

The PIN is kept in config.yaml only as a salted PBKDF2 hash. Forgotten it? Delete the
`controlPin:` lines from config.yaml on the Pi (see the Guide).

This keeps casual visitors on your Wi-Fi out. It is not protection for a page opened to
the internet: use Tailscale for that, never a router port-forward.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from typing import Dict, Optional, Tuple

COOKIE = "sb_session"
DAYS = 180
ITERATIONS = 60000                       # about a fifth of a second on a Pi 4
FREE_TRIES = 5
_PIN = re.compile(r"^\d{4,8}$")

# Pages and files that work without the PIN: the login page itself and the app icons.
OPEN = ("/login", "/api/login", "/manifest.webmanifest", "/icon-192.png", "/icon-512.png",
        "/apple-touch-icon.png", "/favicon.ico")


def valid_pin(pin: str) -> bool:
    return bool(_PIN.match(str(pin or "")))


def hash_pin(pin: str, salt: Optional[str] = None) -> Dict[str, str]:
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(salt), ITERATIONS)
    return {"hash": h.hex(), "salt": salt}


def stored(cfg: dict) -> Optional[Dict[str, str]]:
    p = cfg.get("controlPin") if isinstance(cfg, dict) else None
    if isinstance(p, dict) and p.get("hash") and p.get("salt"):
        return {"hash": str(p["hash"]), "salt": str(p["salt"])}
    return None


def enabled(cfg: dict) -> bool:
    return stored(cfg) is not None


def matches(cfg: dict, pin: str) -> bool:
    s = stored(cfg)
    if s is None or not valid_pin(pin):
        return False
    try:
        return hmac.compare_digest(hash_pin(pin, s["salt"])["hash"], s["hash"])
    except ValueError:
        return False


class Gate:
    """Sessions (kept, hashed, in data/sessions.json so a restart doesn't log you out)
    and the wrong-guess counter."""

    def __init__(self, data_dir: str):
        self.path = os.path.join(data_dir, "sessions.json")
        self.lock = threading.Lock()
        self._one = threading.Lock()                            # one PIN is checked at a time (check)
        self._sessions: Dict[str, float] = self._load()
        self._fails: Dict[str, Tuple[int, float]] = {}          # address -> (wrong guesses, wait until)

    # ------------------------------------------------------------ sessions
    def _load(self) -> Dict[str, float]:
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            now = time.time()
            return {k: float(v) for k, v in data.items() if float(v) > now}
        except (OSError, ValueError, AttributeError, TypeError, RecursionError):
            return {}

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._sessions, f)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except OSError:
            pass

    @staticmethod
    def _h(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def new_session(self) -> str:
        token = secrets.token_urlsafe(32)
        with self.lock:
            self._sessions[self._h(token)] = time.time() + DAYS * 86400
            self._save()
        return token

    def valid(self, token: str) -> bool:
        if not token:
            return False
        with self.lock:
            exp = self._sessions.get(self._h(token))
            return exp is not None and exp > time.time()

    def end(self, token: str):
        with self.lock:
            if self._sessions.pop(self._h(token or ""), None) is not None:
                self._save()

    def end_all(self, keep: str = ""):
        with self.lock:
            k = self._h(keep) if keep else None
            self._sessions = {h: e for h, e in self._sessions.items() if h == k}
            self._save()

    def count(self) -> int:
        now = time.time()
        with self.lock:
            return sum(1 for e in self._sessions.values() if e > now)

    # ------------------------------------------------------------ wrong guesses
    def wait(self, addr: str) -> int:
        """Seconds this address must wait before another try (0 = go ahead)."""
        with self.lock:
            n, until = self._fails.get(addr, (0, 0.0))
        return max(0, int(round(until - time.time())))

    def failed(self, addr: str) -> int:
        with self.lock:
            n, _ = self._fails.get(addr, (0, 0.0))
            n += 1
            wait = 0 if n < FREE_TRIES else min(900, 60 * 2 ** (n - FREE_TRIES))
            self._fails[addr] = (n, time.time() + wait)
            if len(self._fails) > 500:                        # don't grow for ever
                self._fails = dict(list(self._fails.items())[-200:])
            return wait

    def passed(self, addr: str):
        with self.lock:
            self._fails.pop(addr, None)

    def check(self, cfg: dict, addr: str, pin: str) -> Tuple[bool, int]:
        """(right?, seconds to wait). Counts wrong guesses for this address. One at a time: checking a PIN takes
        a moment, and hundreds sent together used to be let in before the first wrong one was counted."""
        with self._one:
            w = self.wait(addr)
            if w:
                return False, w
            if matches(cfg, pin):
                self.passed(addr)
                return True, 0
            return False, self.failed(addr)


class Guesses:
    """Wrong codes for a game or a watch party (the four letters in the panel's QR code), by address. A phone still
    asking with last night's code is one wrong code however often it asks; twenty different ones is guessing, and
    that address then waits a minute, longer each time, up to 15 minutes."""
    DIFFERENT = 20

    def __init__(self):
        self.lock = threading.Lock()
        self._by: Dict[str, list] = {}                          # address -> [wrong codes, times stopped, wait until]

    def ok(self, addr: str, code: str, right: bool) -> bool:
        code = str(code or "").strip().upper()[:12]
        if not code:
            return False
        with self.lock:
            seen, stops, until = self._by.get(addr, (set(), 0, 0.0))
            now = time.monotonic()
            if now < until:
                return False
            if right:
                return True
            seen = seen | {code}
            if len(seen) >= self.DIFFERENT:
                seen, stops, until = set(), stops + 1, now + min(900, 60 * 2 ** stops)
            self._by[addr] = [seen, stops, until]
            if len(self._by) > 500:                            # don't grow for ever
                self._by = dict(list(self._by.items())[-200:])
            return False


def cookie_value(header: str) -> str:
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE:
            return v
    return ""


def set_cookie(token: str) -> str:
    return "%s=%s; Max-Age=%d; Path=/; HttpOnly; SameSite=Strict" % (COOKIE, token, DAYS * 86400)


def clear_cookie() -> str:
    return "%s=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict" % COOKIE
