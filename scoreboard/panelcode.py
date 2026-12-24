# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The code on the board (24 Dec 2026): are you in the room with it?

With no PIN set, anyone on the home Wi-Fi could send the board an update of their own, or download its backup
with the settings in it, private calendar links and all. A PIN stops that, but most owners won't set one. So for
the few things that matter, a phone the board doesn't know has to type a six-digit code off the panel:

- installing a file, going back a version, restoring a backup;
- downloading a backup, and seeing the calendars' private links in Setup;
- setting the first PIN (or a visitor could set one, and be let in by it).

The phone is then remembered for 180 days, the same way as with the PIN (pin.Gate). Everything else on the
control page works as before, and so does Check for updates, which only ever installs our own release. With a
PIN set the code isn't used: the PIN has already been asked for.

The code goes to the panel and nowhere else. It's laid over the picture on its way out (Display.put_over), so
the live view on the control page, which anyone on the Wi-Fi can open, never shows it. It isn't logged either.
Two minutes, five wrong guesses, then a wait that grows from one minute to fifteen.
"""
from __future__ import annotations

import hmac
import logging
import secrets
import threading
import time
from typing import Dict, Optional, Tuple

from PIL import Image

log = logging.getLogger(__name__)

LIFE = 120.0
TRIES = 5
QUIET = 24 * 3600.0             # a day without a wrong guess and the wait starts from a minute again


def picture(code: str, w: int, h: int) -> Image.Image:
    """The code as big as the panel takes it: 128x32 and up in the score's own figures, 64x32 in 7x13."""
    from .design import c, text_centre
    img = Image.new("RGB", (w, h))
    top = max(0, (h - 32) // 2)
    wide = w >= 128
    text_centre(img, 0, w - 1, top + (3 if wide else 2), "TYPE THIS ON YOUR PHONE" if wide else "FOR YOUR PHONE",
                "label", c("QUIET"))
    text_centre(img, 0, w - 1, top + (13 if wide else 14), "%s %s" % (code[:3], code[3:]),
                "display_xl" if wide else "display", c("INK"))
    return img


class PanelCode:
    def __init__(self, display):
        self.display = display
        self.lock = threading.RLock()
        self._code = ""
        self._until = 0.0
        self._left = 0
        self._spent = 0                  # codes used up by wrong guesses, one after another
        self._spent_at = 0.0
        self._wait = 0.0
        self._timer: Optional[threading.Timer] = None

    def waiting(self) -> int:
        """Seconds until another code can be asked for (0 = now)."""
        return max(0, int(round(self._wait - time.monotonic())))

    def show(self) -> Dict[str, object]:
        """Put a code on the panel. One that's up already stays: asking again doesn't change it or give it longer."""
        with self.lock:
            now = time.monotonic()
            if self.waiting():
                return {"ok": False, "wait": self.waiting(),
                        "error": "Too many wrong codes. Wait %s, then try again." % _span(self.waiting())}
            if not self._code or now >= self._until - 15:
                self._end()
                self._code = "%06d" % secrets.randbelow(10 ** 6)
                self._until, self._left = now + LIFE, TRIES
                self._light(self._code)
                self._timer = threading.Timer(LIFE, self._ran_out, args=(self._code,))
                self._timer.daemon = True
                self._timer.start()
                log.info("control page: a code is on the board for a phone it doesn't know yet")
            return {"ok": True, "seconds": int(self._until - now), "panel": self._has_panel()}

    def check(self, typed: str) -> Tuple[bool, str]:
        """(right?, what to say if not). A right code is used up; so is one guessed wrong five times."""
        digits = "".join(ch for ch in str(typed or "")[:20] if ch in "0123456789")
        with self.lock:
            if not self._code or time.monotonic() >= self._until:
                self._end()
                return False, "That code has run out. Ask for a new one."
            if hmac.compare_digest(digits, self._code):
                self._end()
                self._spent = 0
                return True, ""
            self._left -= 1
            if self._left > 0:
                return False, "That's not the code on the board."
            self._end()
            now = time.monotonic()
            self._spent = self._spent + 1 if now - self._spent_at < QUIET else 1
            self._spent_at = now
            self._wait = now + min(900, 60 * 2 ** (self._spent - 1))
            log.warning("control page: five wrong codes; the next one has to wait %s", _span(self.waiting()))
            return False, "Too many wrong codes. Wait %s, then try again." % _span(self.waiting())

    # ------------------------------------------------------------- the panel
    def _has_panel(self) -> bool:
        return getattr(self.display, "matrix", None) is not None

    def _light(self, code: str):
        w = getattr(self.display, "full_width", None) or self.display.width
        h = getattr(self.display, "full_height", None) or self.display.height
        try:
            self.display.put_over(picture(code, w, h))
        except Exception as e:
            log.warning("the code couldn't be drawn: %s", e)
        if not self._has_panel():
            # a preview on a computer, or the LED library missing: whoever can read this is on the machine.
            # print, never the log, because the log can be downloaded from the control page
            print("Code for the control page: %s %s" % (code[:3], code[3:]), flush=True)

    def _ran_out(self, code: str):
        with self.lock:
            if self._code == code:
                self._end()

    def _end(self):
        self._code, self._until = "", 0.0
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self.display.put_over(None)


def _span(s: int) -> str:
    return "%d seconds" % s if s < 60 else "a minute" if s < 90 else "%d minutes" % round(s / 60.0)
