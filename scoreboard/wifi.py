# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Wi-Fi anywhere (W165, 28 Dec 2026): take the board to a friend's house, plug it in, and get it on their Wi-Fi
from a phone.

    no Wi-Fi it knows  ->  its own hotspot, with a code to scan  ->  pick the Wi-Fi on the phone, type its password
    ->  the hotspot goes off and the board joins  ->  CONNECTED and its new address, or what went wrong and the
    hotspot again

The hotspot has a new name and password every time, shown on the panel and nowhere else. Nothing opens on it but the
page that picks a Wi-Fi (web.py), and it goes off by itself after a quarter of an hour with nobody on it. A router
that's only slow to start after a power cut is allowed for: every couple of minutes, with no phone about, the board
goes off the air for a moment to listen for the networks it knows.

The Pi's one radio can't look for a network and run a hotspot at once. So the list on the phone is what the board
heard just before its hotspot came up, and the hotspot goes off while the board tries what was picked.

Away from home: with no PIN set, a phone the board doesn't know has to type the code off the panel before it can use
the control page (web.py), because on somebody else's Wi-Fi the page is open to whoever is there. Home is the first
Wi-Fi the board was on; Setup, Wi-Fi can say otherwise.

Kept in data/wifi.json: the names of the networks it has been on, which is home, and the two switches. Never a
password. Those go to the Pi's own system and nowhere else (wifi_os.py). Neither is in a backup or the support info.
"""
from __future__ import annotations

import logging
import os
import secrets
import threading
import time
from typing import Callable, List, Optional

from . import qr, statefile, wifi_os
from .wifi_os import HOT_ADDRESS, WifiError

log = logging.getLogger(__name__)

SHOW_AFTER = 8.0               # seconds without an address before the panel says it's looking: at home it never does
LOOK_FOR = 25.0                # ...before the board listens for the networks it knows
WAIT_KNOWN = 90.0              # ...and if it can hear one, how long that's given to let the board in
HOT_FOR = 15 * 60.0            # the hotspot's life with nobody on it
HOT_MOST = 45 * 60.0           # ...and with somebody
RECHECK = 120.0                # how often it stops to listen for a network it knows, with nobody on the hotspot
KNOWN_SECS = 25.0              # how long one it can hear then has to let the board in
LOST_FOR = 20 * 60.0           # a board that's been on Wi-Fi: this long without before the hotspot
DARK_FOR = 240.0               # with the screen off for the night, the panel only lights for this after so long
PHONE_FRESH = 90.0             # a phone counts as here for this long after it last asked for anything
FIND_TRIES = 36                # every five seconds: three minutes to find what looks after the Pi's Wi-Fi
PASS_FOR = 15 * 60.0           # the code beside the new address lets a phone in for this long

LETTERS = "ACFJKLMNPTWY2479"   # none of them can be taken for another in the panel's smallest lettering


def pick(n: int) -> str:
    return "".join(secrets.choice(LETTERS) for _ in range(n))


class Wifi:
    """One for the board. The display loop asks showing() and state(); the control page asks info() and join()."""

    def __init__(self, path: str, on_change: Callable[[], None] = lambda: None, find=wifi_os.find,
                 address: Callable[[], str] = qr.lan_address, portal=None, clock=time.monotonic):
        self.path, self.on_change, self.find, self.address_of, self.clock = path, on_change, find, address, clock
        self.make_portal = portal or self._portal_for
        self.lock = threading.RLock()
        self.os = None                                  # what looks after the Pi's Wi-Fi (wifi_os.py)
        self.phase = "idle"                             # idle, looking, hotspot, joining, connected, address, problem
        self.since = clock()
        self.why = ""                                   # what went wrong, for the panel and the phone
        self.target = ""                                # the network being joined
        self.ssid, self.signal, self.address = "", None, ""
        self.name = self.password = ""                  # the hotspot's
        self.near: List[dict] = []                      # what the board heard before the hotspot came up
        self.phone_at: Optional[float] = None           # when a phone last asked for anything on the hotspot
        self.phone_here = False
        self.passes: dict = {}                          # code -> when it runs out (the one beside the new address)
        self.serve_page = None                          # web.py: opens port 80 on the hotspot if the page isn't on it
        self._portal = None
        self._page = None
        self._job: Optional[dict] = None
        self._wake = threading.Event()
        self._stop = False
        self._thread: Optional[threading.Thread] = None
        self._had = False                               # it has been on a network since the board started
        self._gone_since: Optional[float] = None
        self._spent = False                             # the hotspot has had its turn; not again until it's been on one
        self._hot_since = self._listened = 0.0          # when the hotspot first came up, and last stopped to listen
        self._fails = 0                                 # hotspots in a row that wouldn't start
        self._asked: Optional[float] = None             # when the Pi was last asked what it's on
        self._until: Optional[float] = None             # when a card that times out does
        self.d = statefile.read(path)
        self.d["been"] = statefile.dicts(self.d.get("been"))           # name -> {last: the day, address: there}
        self.d["home"] = [str(n) for n in statefile.list_of(self.d.get("home"))]

    # ------------------------------------------------------------- what's kept
    def _save(self):
        if self.path:
            try:
                statefile.save(self.path, self.d)
            except OSError as e:
                log.warning("Wi-Fi: couldn't save (%s)", e)

    @property
    def hotspot_wanted(self) -> bool:
        return self.d.get("hotspot") is not False

    @property
    def code_away(self) -> bool:
        return self.d.get("codeAway") is not False

    def configure(self, hotspot=None, code_away=None):
        with self.lock:
            if hotspot is not None:
                self.d["hotspot"] = bool(hotspot)
            if code_away is not None:
                self.d["codeAway"] = bool(code_away)
            self._save()

    def set_home(self, ssid: str) -> bool:
        """One more that's home: a house can have two (one for 5 GHz, say), or a new router."""
        with self.lock:
            if not ssid or ssid not in self.d["been"]:
                return False
            if ssid not in self.d["home"]:
                self.d["home"].append(ssid)
            self._save()
            return True

    def away(self) -> bool:
        """On a Wi-Fi that isn't home. (Not known, or on a cable: no.)"""
        return bool(self.code_away and self.d["home"] and self.ssid and self.ssid not in self.d["home"])

    # ------------------------------------------------------------- what the panel shows
    def showing(self) -> bool:
        """Has the panel something of this to show?"""
        if self.phase == "idle":
            return False
        if self.phase == "looking" and self.clock() - self.since < SHOW_AFTER:
            return False
        return True

    def lights(self) -> bool:
        """Light the panel for this even with the screen off for the night? For a phone that's here, yes. For the
        hotspot only once it's plain nobody's router is on its way back, or a power cut at 3am would light the room."""
        return self.phase in ("joining", "connected", "address", "problem") or \
            (self.phase == "hotspot" and (self.phone_here or self.clock() - self._hot_since > DARK_FOR))

    def _go(self, phase: str, secs: Optional[float] = None):
        with self.lock:
            if phase != self.phase:
                self.since = self.clock()
            self.phase = phase
            self._until = None if secs is None else self.clock() + secs
        self.on_change()

    def join_link(self) -> str:
        """What the panel's first code says: phones join a Wi-Fi from it."""
        return "WIFI:T:WPA;S:%s;P:%s;;" % (self.name, self.password)

    def page_link(self) -> str:
        return "HTTP://%s" % HOT_ADDRESS

    def new_pass(self) -> str:
        """A code that goes with the new address on the panel: whoever scans it can see the panel, so the control
        page lets that phone in without asking for the six digits as well."""
        now = self.clock()
        with self.lock:
            self.passes = {k: t for k, t in self.passes.items() if t > now}
            code = pick(8)
            self.passes[code] = now + PASS_FOR
            return code

    def pass_ok(self, code: str) -> bool:
        with self.lock:
            return self.passes.get(str(code or "").upper()[:16], 0) > self.clock()

    # ------------------------------------------------------------- what the phone sees
    def on_hotspot(self) -> bool:
        return self.phase == "hotspot" and self._portal is not None

    def heard_phone(self, _addr: str = ""):
        """A phone took an address, or asked for something."""
        first = not self.phone_here
        self.phone_at, self.phone_here = self.clock(), True
        if first:
            log.info("Wi-Fi: a phone is on the board's hotspot")
            self.on_change()

    def _barred(self, security: str) -> str:
        """Why the board can't join a network that wants this, or ''."""
        if security == "other":
            return "it wants a username, or it's too old"
        if security == "wpa3" and getattr(self.os, "kind", "") == "wpa":
            return "it only speaks WPA3"
        return ""

    def portal_info(self) -> dict:
        return {"networks": [dict({k: n[k] for k in ("ssid", "signal", "security", "saved")}, cannot=self._barred(n["security"])) for n in self.near],
                "why": self.why, "target": self.target if self.why else "", "phase": self.phase}

    def join(self, ssid: str, password: Optional[str], hidden: bool = False) -> None:
        """From the phone: try this one. ValueError says what's wrong with what was typed."""
        wifi_os.check(ssid, password or "")
        n = next((n for n in self.near if n["ssid"] == ssid), None)
        kind = n["security"] if n else ("" if password else "open")
        if self._barred(kind):
            raise ValueError("The board can't join that one: %s." % self._barred(kind))
        known = bool(n and n.get("saved") and not password)
        if kind in ("wpa", "both", "wpa3") and not password and not known:
            raise ValueError("That one needs its password.")
        with self.lock:
            if self.os is None:
                raise ValueError("This board can't change its Wi-Fi.")
            if self._job is not None or self.phase == "joining":
                raise ValueError("It's trying one already. Look at the board.")
            self._job = {"ssid": ssid, "password": None if known else password or "", "hidden": hidden or n is None, "security": kind}
        self._wake.set()

    def info(self) -> dict:
        """For Setup, Wi-Fi."""
        been = self.d["been"]
        names, trouble = [], ""
        if self.os is not None and self.phase not in ("hotspot", "joining"):
            try:
                names = self.os.saved()
            except (OSError, WifiError) as e:
                trouble = "The Pi didn't say which networks it knows (%s)." % e
        home = self.d["home"]
        return {"can": self.os is not None, "why": self._cannot(), "trouble": trouble,
                "ssid": self.ssid, "signal": self.signal, "address": self.address,
                "hotspot": self.hotspot_wanted, "codeAway": self.code_away, "away": self.away(),
                "networks": [{"ssid": n, "on": n == self.ssid, "home": n in home,
                              "last": str(been.get(n, {}).get("last") or "")}
                             for n in sorted(names, key=lambda n: (n != self.ssid, n not in home, n.lower()))]}

    def support(self) -> str:
        """One line for the support info: no names, no address."""
        return "Wi-Fi: %s, %s, signal %s, hotspot %s, last trouble: %s" % (
            {"nm": "NetworkManager", "wpa": "wpa_supplicant"}.get(getattr(self.os, "kind", ""), "the board can't change it"),
            self.phase if self.phase != "idle" else "at home" if self.ssid in self.d["home"] else "away" if self.ssid else "cable or none",
            self.signal if self.signal is not None else "?", "on" if self.hotspot_wanted else "off", self.why or "none")

    def _cannot(self) -> str:
        if self.os is not None:
            return ""
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            return "This board runs without root, so it can't change the Pi's Wi-Fi."
        return "There's no Wi-Fi here that the board can change."

    def add(self, ssid: str, password: str) -> None:
        if self.os is None:
            raise ValueError(self._cannot())
        if self.phase in ("hotspot", "joining"):
            raise ValueError("Not while the hotspot's up.")
        wifi_os.check(ssid, password)
        try:
            self.os.add(ssid, password)
        except WifiError as e:
            raise ValueError("The Pi wouldn't take it: %s." % e)
        log.info("Wi-Fi: a network was added on the control page")

    def forget(self, ssid: str) -> None:
        if self.os is None:
            raise ValueError(self._cannot())
        if ssid == self.ssid:
            raise ValueError("The board's on that one now. Join another first.")
        try:
            gone = self.os.forget(ssid)
        except WifiError as e:
            raise ValueError("The Pi wouldn't forget it: %s." % e)
        with self.lock:
            self.d["been"].pop(ssid, None)
            self.d["home"] = [n for n in self.d["home"] if n != ssid]
            self._save()
        if not gone:
            raise ValueError("The Pi doesn't know that one.")
        log.info("Wi-Fi: a network was forgotten on the control page")

    def try_now(self) -> None:
        """Setup, Wi-Fi: the hotspot now, to see how it goes before you rely on it."""
        if self.os is None:
            raise ValueError(self._cannot())
        with self.lock:
            if self._job is not None or self.phase in ("hotspot", "joining"):
                raise ValueError("The hotspot's up already.")
            self._job = {"try": True}
        self._wake.set()

    # ------------------------------------------------------------- the work, on its own thread
    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="wifi")
            self._thread.start()

    def stop(self):
        """The board is stopping: the hotspot mustn't outlive it."""
        self._stop = True
        self._wake.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(12.0)

    def _run(self):
        for _ in range(FIND_TRIES):                     # (the Pi may still be starting it)
            try:
                self.os = self.find()
            except Exception as e:
                log.warning("Wi-Fi: couldn't tell what looks after it (%s)", e)
            if self.os is not None or self._stop:
                break
            self._pause(5.0)
        if self.os is None or self._stop:
            return
        log.info("Wi-Fi: the board can change it (%s)", "NetworkManager" if self.os.kind == "nm" else "wpa_supplicant")
        try:
            self.os.clear_up()                          # a hotspot from before a crash, or a restart in the middle
        except (OSError, WifiError) as e:
            log.info("Wi-Fi: %s", e)
        try:
            while not self._stop:
                try:
                    self.tick()
                except Exception as e:                  # never what ends it
                    log.warning("Wi-Fi: %s", e, exc_info=not isinstance(e, (OSError, WifiError)))
                    self._hot_off()
                    self._go("idle")
                    self._pause(30)
                self._pause(1.0 if self.phase != "idle" or self._gone_since is not None else 5.0)
        finally:
            self._hot_off()

    def _pause(self, secs: float):
        if not self._stop:
            self._wake.wait(secs)
        self._wake.clear()

    def _here(self) -> str:
        a = self.address_of() or ""
        return "" if a.startswith(("127.", "169.254.", "0.")) or a == HOT_ADDRESS else a

    def tick(self):
        now = self.clock()
        if self._job is not None:
            if self._job.get("try"):
                self._job = None
                self._pause(1.5)                        # (the page gets its answer first)
                self.near = self.os.scan()
                return self._hot_on()
            return self._join_now()
        if self.phase in ("connected", "address", "problem"):
            if self._until is not None and now < self._until:
                return None
            if self.phase == "problem":
                return self._hot_on(again=True)
            if self.phase == "connected":
                return self._go("address", 45.0)
            return self._go("idle")
        if self.phase == "hotspot":
            return self._tend_hotspot(now)
        addr = self._here()
        if addr:
            return self._on_one(addr)
        # no network
        if self._gone_since is None:
            self._gone_since = now
            if self._had:
                log.info("Wi-Fi: the board has lost its network")
        if self._spent or not self.hotspot_wanted:
            return self._go("idle") if self.phase != "idle" else None
        gone = now - self._gone_since
        if self._had and gone < LOST_FOR:
            return None
        if self.phase != "looking":
            self._go("looking")
        if gone < (LOST_FOR if self._had else LOOK_FOR):
            return None
        self.near = self.os.scan()
        if any(n["saved"] for n in self.near) and gone < (LOST_FOR if self._had else 0) + WAIT_KNOWN:
            self._pause(5.0)
            return None
        return self._hot_on()

    # ---- on a network
    def _on_one(self, addr: str):
        if self.phase == "looking":
            self._go("idle")
        first, self._had, self._gone_since, self._spent = not self._had, True, None, False
        if addr != self.address or first or self._asked is None or self.clock() - self._asked > 300:
            self._asked = self.clock()
            st = self.os.status()
            if not st["ssid"] and any(i.startswith("wl") for i, a in wifi_os.addresses() if a == addr):
                return                                  # (it has the address, but the name isn't known for a moment)
            self.arrived(st["ssid"], st["signal"], addr)

    def arrived(self, ssid: str, signal, addr: str, told: bool = False):
        """The board is on a network. Its address goes up on the panel when it isn't where a phone would look for it:
        on a network that's new to it, or when the router has given it a different one. `told`: it's going up anyway."""
        with self.lock:
            self.ssid, self.signal, self.address = ssid, signal, addr
            if not ssid:
                return                                  # on a cable
            been, today = self.d["been"], time.strftime("%Y-%m-%d")
            was, first_ever = been.get(ssid), not been
            now = {"last": today, "address": addr}
            if was != now:
                been[ssid] = now
                if first_ever:
                    self.d["home"] = [ssid]
                self._save()
        if not told and not first_ever and (was is None or was.get("address") != addr):
            log.info("Wi-Fi: the board has a new address, so it's on the panel")
            self._go("address", 45.0)

    # ---- the hotspot
    def _portal_for(self):
        from .wifi_portal import Portal
        return Portal(self.os.iface, self.heard_phone)

    def _hot_on(self, again: bool = False):
        """again: the same name and password, so a phone that was on it comes back by itself."""
        if not again or not self.name:
            self.name, self.password = wifi_os.HOT_NAME + pick(4), pick(12)
            self.why, self.target = "", ""
            self._hot_since = self.clock()
        if again and self.phase in ("problem", "looking"):
            try:
                self.near = self.os.scan() or self.near
            except (OSError, WifiError):
                pass
        try:
            self.os.hotspot_up(self.name, self.password)
            self._fails = 0
        except (OSError, WifiError) as e:
            self._fails += 1
            log.warning("Wi-Fi: the hotspot didn't start (%s)", e)
            if self._fails >= 3:                        # it isn't going to: leave the Pi to it, and the panel to the boards
                self._spent = True
                return self._go("idle")
            return self._pause(10.0)
        self.phone_at, self.phone_here = None, False
        self._listened = self.clock()
        try:
            self._portal = self.make_portal()
            self._portal.start()
            if self.serve_page is not None:
                self._page = self.serve_page(HOT_ADDRESS)
        except OSError as e:
            log.warning("Wi-Fi: the hotspot's page can't be opened (%s)", e)
            self._hot_off()
            self._spent = True
            return self._go("idle")
        if not again:
            log.info("Wi-Fi: nothing here that the board knows, so its hotspot is up")
        return self._go("hotspot")

    def _hot_off(self, again: bool = True):
        if self._page is not None:
            try:
                self._page()
            except Exception as e:
                log.debug("Wi-Fi: %s", e)
            self._page = None
        if self._portal is not None:
            self._portal.stop()
            self._portal = None
            self.os.hotspot_down(again)

    def _tend_hotspot(self, now: float):
        self.os.hotspot_keep()
        if self.phone_here and self.phone_at is not None and now - self.phone_at > PHONE_FRESH:
            self.phone_here = False                     # it's wandered off
            self.on_change()
        up = now - self._hot_since
        if up > HOT_MOST or (up > HOT_FOR and not self.phone_here):
            log.info("Wi-Fi: nobody came, so the hotspot is off. Unplug the board and plug it in to have it back")
            self._hot_off()
            self._spent = True
            return self._go("idle")
        if self.phone_here or now - self._listened < RECHECK or not self.os.saved():
            return None
        self._hot_off()
        self._go("looking")
        self.since = now - SHOW_AFTER                   # (say so on the panel at once: the code there won't work)
        self.near = self.os.scan() or self.near
        if any(n["saved"] for n in self.near):
            end = self.clock() + KNOWN_SECS
            while self.clock() < end and not self._stop:
                addr = self._here()
                if addr:
                    log.info("Wi-Fi: back on a network it knows")
                    self._go("idle")
                    return self._on_one(addr)
                self._pause(1.0)
        if self._stop:
            return None
        return self._hot_on(again=True)

    def _join_now(self):
        job, self._job = self._job, None
        self._go("joining")
        self.target, self.why = job["ssid"], ""
        self.on_change()
        self._pause(2.0)                                # (the phone's page gets its answer first)
        self._hot_off(again=False)
        try:
            addr = self.os.join(job["ssid"], job["password"], job["hidden"], job["security"])
        except (WifiError, OSError) as e:
            self.why = getattr(e, "why", "failed")
            log.info("Wi-Fi: that didn't work: %s (%s)", self.why, e if isinstance(e, WifiError) else type(e).__name__)
            if self.why == "gone" and job["security"] in ("both", "wpa3") and any(n["ssid"] == job["ssid"] for n in self.near):
                self.why = "password"                   # (a wrong one looks like nobody there, with WPA3)
            if self.why == "refused" and job["security"] == "open":
                self.why = "failed"                     # (no password to check)
            return self._go("problem", 7.0)
        job = None
        self._had, self._gone_since, self._spent, self.why = True, None, False, ""
        self.name = self.password = ""
        st = self.os.status()
        self.arrived(self.target, st["signal"], addr, told=True)
        log.info("Wi-Fi: joined the network picked on the phone")
        return self._go("connected", 4.0)

    def state(self) -> dict:
        """For the picture on the panel (wificard.WifiScene)."""
        return {"phase": self.phase if self.showing() else "", "since": self.clock() - self.since, "why": self.why,
                "target": self.target, "ssid": self.ssid or self.target, "address": self.address, "name": self.name,
                "password": self.password, "phone": self.phone_here}
