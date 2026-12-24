# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Unlocking Premium with a Patreon membership: the board's side of the licence server
(claude/licence-server-design.md).

1. The board asks the server for a short code: FLD7-KQ2X. It shows the code on the panel and on
   Health › Premium, with a QR code.
2. The owner opens the address on their phone, signs in with Patreon and confirms the board.
3. The board, asking every few seconds, gets its own key and keeps it in data/premium_key (owner-only).
   From then on the premium pack and its updates come from the licence server, through the usual
   checked install (release.py, updater.py).

Nothing personal leaves the board: only a random board ID, the name the owner gave the board, and its
version. The key is sent only to the licence server, never to GitHub. With no licence server set
(`updates: licenceServer:`), Premium still installs from GitHub with a token, as before."""
from __future__ import annotations

import json
import logging
import os
import secrets
import threading
import time
from typing import Callable, Dict, Optional
from urllib.parse import urlparse

from .version import ROOT, version

log = logging.getLogger(__name__)

KEY_FILE = os.path.join(ROOT, "data", "premium_key")
ID_FILE = os.path.join(ROOT, "data", "board_id")
DEFAULT_SERVER = "https://floodlight-licence.floodlightscoreboard.workers.dev"   # the licence server
JOIN_URL = "https://www.patreon.com/FloodlightScoreboard"
TIMEOUT = 15


class LicenceError(Exception):
    pass


def server(cfg: Optional[dict]) -> str:
    s = os.environ.get("SCOREBOARD_LICENCE_SERVER") or str(((cfg or {}).get("updates") or {}).get("licenceServer")
                                                            or DEFAULT_SERVER)
    s = s.strip().rstrip("/")
    u = urlparse(s)
    if not s or u.scheme not in ("https", "http") or not u.netloc:
        return ""
    if u.scheme == "http" and u.hostname not in ("localhost", "127.0.0.1"):
        return ""                      # the key only ever travels over HTTPS (plain http for tests on this Pi)
    return s


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _write_private(path: str, value: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value + "\n")
    os.replace(path + ".tmp", path)


def board_id() -> str:
    """The board's own random ID, made once (it says nothing about the owner or the Pi)."""
    b = _read(ID_FILE)
    if len(b) >= 8:
        return b
    b = secrets.token_hex(12)
    _write_private(ID_FILE, b)
    return b


def key() -> str:
    return _read(KEY_FILE)


def has_key() -> bool:
    return len(key()) >= 20


def ready(cfg: Optional[dict]) -> bool:
    """Premium updates come from the licence server (a server is set and this board is linked)."""
    return bool(server(cfg)) and has_key()


def forget():
    try:
        os.remove(KEY_FILE)
    except OSError:
        pass


def _post(url: str, data: dict, auth: str = "") -> dict:
    import requests
    h = {"User-Agent": "pi-scoreboard/%s" % version(), "Content-Type": "application/json"}
    if auth:
        h["Authorization"] = "Bearer " + auth
    try:
        r = requests.post(url, data=json.dumps(data), headers=h, timeout=TIMEOUT)
    except requests.RequestException:
        raise LicenceError("Couldn't reach the licence server. Is the Pi online?")
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code == 429:
        raise LicenceError(body.get("message") or "Too many codes asked for. Try again later.")
    if r.status_code >= 400:
        raise LicenceError(body.get("message") or "The licence server said no (%d)." % r.status_code)
    return body


def latest(cfg: Optional[dict], board_version: Optional[str] = None, channel: str = "stable") -> dict:
    """The newest premium pack for this board: {version, requires, sha256, size, name, url, beta, notes}."""
    import requests
    base = server(cfg)
    if not base or not has_key():
        raise LicenceError("This board isn't linked to a Premium membership.")
    try:
        r = requests.get(base + "/v1/pack/latest", params={"board": board_version or version(), "channel": channel},
                         headers={"Authorization": "Bearer " + key(), "User-Agent": "pi-scoreboard/%s" % version()},
                         timeout=TIMEOUT)
    except requests.RequestException:
        try:
            from . import membership
            membership.note(0)               # no answer: the membership's state stands; ask again in an hour
        except Exception as e:
            log.debug("membership: %s", e)
        raise LicenceError("Couldn't reach the licence server. Is the Pi online?")
    try:
        body = r.json()
    except ValueError:
        body = {}
    try:
        from . import membership
        membership.note(r.status_code if r.status_code in (200, 401, 402) else 0, str(body.get("message") or ""),
                        str(body.get("owner_note") or "")[:400])
    except Exception as e:
        log.debug("membership: %s", e)
    if r.status_code == 401:
        raise LicenceError("This board isn't linked any more. Unlock Premium again on Health.")
    if r.status_code == 402:
        raise LicenceError(body.get("message") or "The Premium membership for this board isn't active.")
    if r.status_code == 404:
        raise LicenceError(body.get("message") or "No premium pack has been published yet.")
    if r.status_code >= 500:                 # (a fault at the server's end, never "your membership has ended")
        raise LicenceError(body.get("message") or "The licence server has a problem just now. Try again later.")
    if r.status_code != 200 or not body.get("version") or not body.get("url") or not body.get("sha256"):
        raise LicenceError("The licence server's answer couldn't be read.")
    return body


def unlink(cfg: Optional[dict]):
    """Tell the server, then forget the key. The installed pack stays, without updates."""
    base = server(cfg)
    if base and has_key():
        try:
            _post(base + "/v1/board/unlink", {}, auth=key())
        except LicenceError as e:
            log.warning("unlink: %s (the key is forgotten here anyway)", e)
    forget()
    from . import membership
    membership.forget()                  # no more "updates paused" reminders


class Linker:
    """One link at a time: ask for a code, then ask every few seconds until the owner has confirmed."""

    def __init__(self, cfg_fn: Callable[[], dict], on_linked: Optional[Callable[[], None]] = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.cfg_fn, self.on_linked, self.sleep = cfg_fn, on_linked, sleep
        self.lock = threading.Lock()
        self.state: Dict[str, object] = {"state": "idle"}
        self._stop = threading.Event()

    def status(self) -> dict:
        with self.lock:
            s = dict(self.state)
        if s.get("state") == "waiting":
            s["expires_in"] = max(0, int(s.get("expires_at", 0) - time.time()))
        return s

    def start(self, name: str = "", wait: bool = False) -> dict:
        base = server(self.cfg_fn())
        if not base:
            raise LicenceError("Premium sign-in isn't available on this board yet.")
        with self.lock:
            if self.state.get("state") == "waiting" and self.state.get("expires_at", 0) > time.time() + 30:
                return dict(self.state)
        self._stop.set()
        self._stop = threading.Event()
        r = _post(base + "/v1/link/start", {"board_id": board_id(),
                                            "name": (name or "Scoreboard " + board_id()[:4].upper())[:40],
                                            "version": version()})
        if not r.get("device_code") or not r.get("user_code"):
            raise LicenceError("The licence server's answer couldn't be read.")
        st = {"state": "waiting", "code": r["user_code"], "url": r.get("url", base + "/v1/link"),
              "url_complete": r.get("url_complete", ""), "expires_at": time.time() + float(r.get("expires_in", 900)),
              "interval": max(2, int(r.get("interval", 5)))}
        with self.lock:
            self.state = st
        started = self.status()
        args = (base, r["device_code"], self._stop)
        if wait:
            self._poll(*args)
        else:
            threading.Thread(target=self._poll, args=args, daemon=True, name="premium-link").start()
        return started

    def cancel(self):
        self._stop.set()
        with self.lock:
            if self.state.get("state") == "waiting":
                self.state = {"state": "idle"}

    def _set(self, **kw):
        with self.lock:
            self.state = kw

    def _poll(self, base: str, device: str, stop: threading.Event):
        interval = int(self.state.get("interval", 5))
        while not stop.is_set():
            if time.time() > float(self.state.get("expires_at", 0)):
                return self._set(state="expired", message="The code ran out. Ask for a new one.")
            self.sleep(interval)
            if stop.is_set():
                return
            try:
                r = _post(base + "/v1/link/poll", {"device_code": device})
            except LicenceError as e:
                log.info("premium link: %s (trying again)", e)
                continue
            s = r.get("status")
            if s == "slow_down":
                interval += 2
            elif s == "denied":
                return self._set(state="denied", message="Not linked: \"Not this board\" was chosen.")
            elif s == "expired":
                return self._set(state="expired", message="The code ran out. Ask for a new one.")
            elif s == "ok" and r.get("key"):
                _write_private(KEY_FILE, str(r["key"]))
                log.info("premium: this board is linked to a Premium membership")
                self._set(state="linked", message="Premium unlocked.")
                if self.on_linked:
                    try:
                        self.on_linked()
                    except Exception as e:                 # the install says what went wrong itself
                        log.warning("premium install after linking: %s", e)
                return
