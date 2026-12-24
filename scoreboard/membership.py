# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Premium updates paused (Dec 2026, agreed 5 Dec): a friendly reminder when a membership has ended.

When the licence server says this board's membership isn't active any more (it answers 402,
after its own 7 days' grace for a failed payment), the pack keeps working - there's no kill
switch - but new pack versions aren't offered. The board then shows, between boards:

    [QR]  PREMIUM UPDATES
          PAUSED                  (gold)
          RENEW ON PATREON
          YOUR PACK STILL WORKS

for 5 seconds, at most once an hour (once a day with **Remind me less** on Health › Premium),
08:00-22:00 only, never during your live game, a celebration, spoiler mode or with the screen
off. The QR opens the Patreon page. It stops at the next check after the membership is active
again (200), and when the board is unlinked (no key, or the server says 401).

The board learns the membership's state whenever it asks the licence server for the latest pack:
on Check for updates, and once a day by itself (from 5-60 minutes after it starts, then every 24
hours; one small request). Nothing about the membership is kept but this file:
data/premium_status.json {status, since, checked, less, shown}.
"""
from __future__ import annotations

import json
import logging
import os
import random
import threading
import time
from typing import Callable, Optional

from .version import ROOT

log = logging.getLogger(__name__)

PATH = os.path.join(ROOT, "data", "premium_status.json")
CHECK_EVERY = 24 * 3600.0
RETRY = 3600.0                     # the server didn't answer: try again in an hour
REMIND_EVERY = 3600.0
LESS_EVERY = 24 * 3600.0
HOURS = (8, 22)                    # 08:00 to 22:00
CARD_TIME = 5.0

_lock = threading.Lock()
_first = time.time() + random.uniform(300, 3600)     # the first check of this run (not every board at once)
_busy = threading.Event()


def _load() -> dict:
    try:
        with open(PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d: dict):
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        tmp = PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, PATH)
    except OSError as e:
        log.debug("membership: %s", e)


def _update(**kw) -> dict:
    with _lock:
        d = _load()
        d.update(kw)
        _save(d)
        return d


def note(code: int, message: str = "", owner_note: str = ""):
    """What the licence server said about this board (licence.latest calls this). `owner_note`: something the person who
    runs the server has to see to, sent to their own board only (its members can't tell them)."""
    now = time.time()
    with _lock:
        d = _load()
        was = d.get("status")
        if code == 200:
            d.update(status="active", checked=now, message="")
            if owner_note and owner_note != d.get("owner_note"):
                log.warning("%s", owner_note)
            d["owner_note"] = owner_note
        elif code == 402:
            d.update(status="paused", checked=now, message=message or "")
            if was != "paused":
                d["since"] = now
                d["shown"] = 0
        elif code == 401:
            d.update(status="unlinked", checked=now, message="")
        else:
            d.update(checked=now - CHECK_EVERY + RETRY)            # try again in an hour
            _save(d)
            return
        if was != d["status"]:
            log.info("premium membership: %s -> %s", was or "unknown", d["status"])
        _save(d)


def forget():
    """The board was unlinked: no more reminders."""
    with _lock:
        try:
            os.remove(PATH)
        except OSError:
            pass


def state() -> dict:
    with _lock:
        return _load()


def paused() -> bool:
    from . import licence
    return state().get("status") == "paused" and licence.has_key()


def set_less(on: bool) -> dict:
    return _update(less=bool(on))


def check_due(now: Optional[float] = None) -> bool:
    from . import licence
    if not licence.has_key():
        return False
    now = time.time() if now is None else now
    if now < _first:
        return False
    return now - float(state().get("checked") or 0) >= CHECK_EVERY


def check(cfg: Optional[dict]):
    """Ask the licence server (the answer is noted by licence.latest)."""
    from . import licence
    try:
        licence.latest(cfg)
    except licence.LicenceError as e:
        log.debug("membership check: %s", e)
    except Exception as e:
        log.debug("membership check: %s", e)
        note(0)


def tick(cfg_fn: Callable[[], dict]):
    """From the poller: the daily check, in the background, when it's due."""
    if _busy.is_set() or not check_due():
        return
    _busy.set()

    def run():
        try:
            check(cfg_fn())
        finally:
            _busy.clear()
    threading.Thread(target=run, daemon=True, name="membership").start()


def reminder_due(local_hour: int, now: Optional[float] = None) -> bool:
    if not paused() or not (HOURS[0] <= local_hour < HOURS[1]):
        return False
    d = state()
    now = time.time() if now is None else now
    every = LESS_EVERY if d.get("less") else REMIND_EVERY
    return now - float(d.get("shown") or 0) >= every


def shown(now: Optional[float] = None):
    _update(shown=time.time() if now is None else now)


def card(W: int = 128, H: int = 32):
    """The reminder, with the Patreon page's QR code."""
    from . import design, qr, render
    from .licence import JOIN_URL
    img = render.canvas(W, H)
    url = JOIN_URL.upper().replace("HTTPS://WWW.", "HTTPS://")
    code = qr.image(url, scale=2 if H >= 64 else 1, quiet=1, lit=design.ident("QR_LIT"), max_size=H)
    img.paste(code, (0, (H - code.height) // 2))
    x0 = code.width + 3
    room = W - x0 - 1
    if room < 40:
        design.text_centre(img, x0, W - 1, H // 2 - 4, "PAUSED", "data_bold", design.c("HONOUR"))
        return img
    y = (H - 32) // 2
    design.text(img, x0, y + 1, design.fit("PREMIUM UPDATES", "label", room), "label", design.c("QUIET"))
    design.text(img, x0, y + 8, "PAUSED", "data_bold", design.c("HONOUR"))
    renew = "RENEW ON PATREON" if design.font("data").width("RENEW ON PATREON") <= room else "RENEW ON"
    design.text(img, x0, y + 17, renew, "data", design.c("INK"))
    design.text(img, x0, y + 26, design.fit("YOUR PACK STILL WORKS", "label", room), "label", design.c("QUIET"))
    return img


def health() -> dict:
    """For Health › Premium."""
    d = state()
    return {"paused": paused(), "status": d.get("status") or "unknown", "since": d.get("since"),
            "checked": d.get("checked"), "less": bool(d.get("less")), "owner_note": str(d.get("owner_note") or "")}
