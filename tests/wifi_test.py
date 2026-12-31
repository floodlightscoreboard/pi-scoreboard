#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Wi-Fi anywhere (W165): what the board does with no Wi-Fi it knows, on a made-up Pi with a made-up clock; what it
says to wpa_supplicant and to NetworkManager; the hotspot's two small servers; the pictures on the panel; and the
control page at home, away and on the hotspot.

    python3 tests/wifi_test.py
"""
import http.client
import json
import os
import re
import socket
import struct
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image                                                      # noqa: E402

from scoreboard import design, wifi, wifi_os, wifi_page, wifi_portal, wificard      # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


def raises(why, f, *a):
    """The words of the error it gives, or '' if it doesn't."""
    try:
        f(*a)
    except why as e:
        return str(e) or "?"
    return ""


def why_(f, *a):
    """What a WifiError puts it down to."""
    try:
        f(*a)
    except wifi_os.WifiError as e:
        return e.why
    return ""


# ================================================================== what it does, on a made-up Pi
class Pi:
    """A Pi's Wi-Fi: networks in the air (name -> password), and the ones it knows."""
    kind, iface = "wpa", "wlan9"

    def __init__(self, air=None, known=None):
        self.air, self.known = dict(air or {}), dict(known or {})
        self.on, self.hot, self.log, self.slow, self.curt = "", None, [], False, False

    def try_known(self):
        """What the system does by itself while the hotspot's off."""
        if self.hot is None and not self.on and not self.slow:
            self.on = next((n for n, p in self.known.items() if n in self.air and self.air[n] == p), "")

    def address(self):
        self.try_known()
        return "192.168.1.57" if self.on else "127.0.0.1"

    def status(self):
        return {"ssid": self.on, "signal": 80 if self.on else None}

    def scan(self):
        assert self.hot is None, "listened with the hotspot up"
        self.log.append("scan")
        return wifi_os.tidy([{"ssid": n, "signal": 70, "security": "wpa" if p else "open"} for n, p in self.air.items()], self.known)

    def saved(self):
        return list(self.known)

    def join(self, ssid, password, hidden, security):
        assert self.hot is None, "joined with the hotspot up"
        self.log.append(("join", ssid, hidden, security))
        if ssid not in self.air:
            raise wifi_os.WifiError("gone")
        if self.air[ssid] != (self.known.get(ssid) if password is None else password):
            raise wifi_os.WifiError("refused" if self.curt else "password")
        self.known[ssid] = self.air[ssid]
        self.on = ssid
        return "192.168.1.57"

    def add(self, ssid, password, security="wpa"):
        self.known[ssid] = password

    def forget(self, ssid):
        return self.known.pop(ssid, None) is not None

    def hotspot_up(self, name, password):
        self.on, self.hot = "", (name, password)
        self.log.append("up")

    def hotspot_down(self, again=True):
        self.hot = None
        self.log.append("down")

    def hotspot_keep(self):
        pass

    def clear_up(self):
        pass


class Portal:
    running = 0

    def start(self):
        Portal.running += 1

    def stop(self):
        Portal.running -= 1


class World:
    """The board's Wi-Fi with its own clock: run(secs) is what it would do in that time."""

    def __init__(self, pi, path=""):
        self.t, self.pi = 1000.0, pi
        self.w = wifi.Wifi(path, find=lambda: pi, address=pi.address, portal=Portal, clock=lambda: self.t)
        self.w.os = pi
        self.w._pause = self.pause
        self.seen = []

    def pause(self, secs):
        self.t += secs
        self.note()

    def note(self):
        s = self.w.state()["phase"]
        if not self.seen or self.seen[-1] != s:
            self.seen.append(s)

    def run(self, secs):
        end = self.t + secs
        while self.t < end:
            self.w.tick()
            self.note()
            self.t += 1.0 if self.w.phase != "idle" or self.w._gone_since is not None else 5.0
            self.note()
        return self.w.phase


HOME = {"Home Hub": "home pass"}
w = World(Pi(HOME, HOME))
check("at home it joins, and the panel never says a word about Wi-Fi", w.run(600) == "idle" and w.seen == [""] and w.w.ssid == "Home Hub")
check("the first Wi-Fi it's on is home, so it isn't away", w.w.d["home"] == ["Home Hub"] and not w.w.away())

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "wifi.json")
World(Pi(HOME, HOME), path).run(30)
pi = Pi({"Tom's Wi-Fi": "blue-otter-41", "Coffee": ""}, HOME)
w = World(pi, path)
w.run(6)
check("at a friend's: nothing for the first few seconds", w.seen == [""])
w.run(10)
check("...then LOOKING", w.seen[-1] == "looking")
w.run(25)
check("...then its hotspot within half a minute, with the page open on it", w.w.phase == "hotspot" and w.t < 1050 and Portal.running == 1
      and w.w.on_hotspot())
name, pw = w.w.name, w.w.password
check("the hotspot's name and password are only made of letters the panel can't muddle: %s, %s letters" % (name, len(pw)),
      re.fullmatch(r"Floodlight-[%s]{4}" % wifi.LETTERS, name) and re.fullmatch(r"[%s]{12}" % wifi.LETTERS, pw) and pi.hot == (name, pw))
info = w.w.portal_info()
check("the phone gets the list of what the board heard, and no password of any kind",
      [n["ssid"] for n in info["networks"]] == ["Coffee", "Tom's Wi-Fi"] and pw not in json.dumps(info) and "home pass" not in json.dumps(info))
check("a name with no password says so before the board leaves", "needs its password" in raises(ValueError, w.w.join, "Tom's Wi-Fi", ""))
check("...and one too short", "8 to 63" in raises(ValueError, w.w.join, "Tom's Wi-Fi", "short"))
w.w.heard_phone()
check("a phone on the hotspot changes the picture", w.w.state()["phone"])
w.w.join("Tom's Wi-Fi", "wrong password")
check("one at a time", "trying one already" in raises(ValueError, w.w.join, "Coffee", ""))
w.run(5)
check("a wrong password: JOINING, then the panel says why", w.seen[-2:] == ["joining", "problem"] and w.w.state()["why"] == "password")
check("...with the hotspot off while it tried", Portal.running == 0 and pi.hot is None)
w.run(12)
check("...then the hotspot again, the same name and password, so the phone comes back by itself",
      w.w.phase == "hotspot" and pi.hot == (name, pw) and w.w.portal_info()["why"] == "password")
w.w.join("Tom's Wi-Fi", "blue-otter-41")
w.run(4)
check("the right one: CONNECTED", w.w.phase == "connected" and pi.on == "Tom's Wi-Fi" and pi.hot is None and Portal.running == 0)
w.run(6)
s = w.w.state()
check("...then its new address", s["phase"] == "address" and s["address"] == "192.168.1.57" and s["ssid"] == "Tom's Wi-Fi")
w.run(60)
check("...for three quarters of a minute, then the boards", w.w.phase == "idle")
check("the support info says how it is without a name or an address: " + w.w.support(), "away" in w.w.support() and "Tom" not in w.w.support() and "192" not in w.w.support())
check("the hotspot's password is forgotten", w.w.password == "" and w.w.name == "")
check("it's away from home there", w.w.away())
kept = open(path).read()
check("what's kept has the names and no password", "Tom's Wi-Fi" in kept and "otter" not in kept and pw not in kept)

w = World(Pi({"Tom's Wi-Fi": "blue-otter-41"}, dict(HOME, **{"Tom's Wi-Fi": "blue-otter-41"})), path)
w.run(200)
check("plugged in there again: it joins by itself, no card", w.seen == [""] and w.w.away())
w = World(Pi(HOME, HOME), path)
w.run(20)
check("home again: joined, no card, because it's where your phone will look for it", w.seen == [""] and not w.w.away())
w.pi.address = lambda: "192.168.1.99"
w.w.address_of = w.pi.address
w.run(20)
check("...but when the router gives it a different address, that goes up", w.w.phase == "address" and w.w.address == "192.168.1.99")
w.w.configure(code_away=False)
w.w.ssid = "Tom's Wi-Fi"
check("the code away from home can be switched off", not w.w.away())
w.w.configure(code_away=True)
check("somewhere else can be home too", w.w.set_home("Tom's Wi-Fi") and not w.w.away() and w.w.d["home"] == ["Home Hub", "Tom's Wi-Fi"] and not w.w.set_home("Never been"))

class Three(Pi):
    """A router that does WPA3, where a wrong password looks like nobody there."""
    def scan(self):
        return [dict(n, security="both") for n in super().scan()]

    def join(self, ssid, password, hidden, security):
        raise wifi_os.WifiError("gone")


w = World(Three({"Tom's Wi-Fi": "blue-otter-41"}, HOME))
w.run(40)
w.w.join("Tom's Wi-Fi", "wrong password")
w.run(5)
check("with WPA3 a wrong password isn't mistaken for a router that isn't there", w.w.state()["why"] == "password")
w = World(Pi({"New Hub": "blue-otter-41"}, HOME))
w.run(40)
w.w.near[0]["security"] = "wpa3"
check("Bullseye and WPA3 alone: the list says so, and it isn't tried", "WPA3" in w.w.portal_info()["networks"][0]["cannot"]
      and "WPA3" in raises(ValueError, w.w.join, "New Hub", "blue-otter-41"))
w.pi.kind = "nm"
check("...on Trixie it's like any other", not w.w.portal_info()["networks"][0]["cannot"])
w = World(Three({"Tom's Wi-Fi": "blue-otter-41"}, HOME))
w.run(40)
w.w.join("Typed By Hand", "some password")
w.run(5)
check("...one the board hadn't heard really is", w.w.state()["why"] == "gone")
Portal.running = 0

# a power cut: the router takes three minutes, the Pi half of one
pi = Pi({}, HOME)
w = World(pi)
w.run(60)
check("after a power cut the hotspot comes up while the router's still starting", w.w.phase == "hotspot")
first = w.w.password
w.run(130)
check("...it stops to listen every two minutes, and comes back the same", w.w.phase == "hotspot" and pi.log.count("scan") >= 2 and w.w.password == first)
pi.air = dict(HOME)
w.run(150)
check("...and it's back on the router by itself once that's up", w.w.phase == "idle" and pi.on == "Home Hub" and pi.hot is None and Portal.running == 0)

pi = Pi({}, HOME)
w = World(pi)
w.run(100)
w.w.heard_phone()
n = pi.log.count("down")
for _ in range(20):
    w.run(20)
    w.w.heard_phone()
check("with a phone on it, it never goes off to listen", pi.log.count("down") == n and w.w.phase == "hotspot")
w.run(16 * 60)
check("nobody comes: it's off after a quarter of an hour, and stays off", w.w.phase == "idle" and pi.hot is None)
w.run(3600)
check("...an hour later too", w.w.phase == "idle" and Portal.running == 0)
pi.air = dict(HOME)
w.run(30)
pi.air, pi.on = {}, ""
w.run(15 * 60)
check("lost while it was running: nothing for twenty minutes (a router restarting)", w.w.phase == "idle")
w.run(8 * 60)
check("...then the hotspot", w.w.phase == "hotspot")

pi = Pi(HOME, {"Home Hub": "the old password"})
w = World(pi)
w.run(60)
check("one it knows is there but won't have it: it's given a minute and a half", w.w.phase == "looking")
w.run(60)
check("...then the hotspot, so the new password can be typed", w.w.phase == "hotspot")
check("...where it says it's a network the board knows", w.w.portal_info()["networks"][0]["saved"])
pi.curt = True
for typed, what in ((None, "the password it has"), ("not this either", "one typed on the phone")):
    w.w.heard_phone()
    w.w.join("Home Hub", typed)
    w.run(16)
    got = w.w.portal_info()
    check("...turned away with %s, and not told why: the panel and the phone say to check it" % what, w.w.phase == "hotspot"
          and (got["why"], got["target"]) == ("refused", "Home Hub") and wificard.PROBLEMS[got["why"]] == ("COULDN'T JOIN", "CHECK THE PASSWORD"))
w.w.heard_phone()
w.w.join("Home Hub", HOME["Home Hub"])
w.run(4)
check("...the new one: CONNECTED", w.w.phase == "connected" and pi.known["Home Hub"] == HOME["Home Hub"])


class Curt(Pi):
    """Turns everybody away, password or not."""
    def join(self, ssid, password, hidden, security):
        raise wifi_os.WifiError("refused")


w = World(Curt({"Coffee": ""}, {}))
w.run(60)
w.w.heard_phone()
w.w.join("Coffee", "")
w.run(5)
check("...one with no password isn't told to check it", w.w.state()["why"] == "failed")
w = World(Pi({"Tom's Wi-Fi": "x" * 8}, HOME))
w.w.configure(hotspot=False)
w.run(1000)
check("switched off in Setup: no hotspot, ever", w.w.phase == "idle" and w.w.os.hot is None and w.seen == [""])

pi = Pi(HOME, HOME)
w = World(pi)
w.run(30)
w.w.try_now()
w.run(10)
check("Try the hotspot now: it leaves the Wi-Fi and shows the code", w.w.phase == "hotspot" and pi.on == "")
check("...a network it knows needs no password typed", raises(ValueError, w.w.join, "Home Hub", "") == "")
w.run(10)
check("...and joins with the one it has", pi.on == "Home Hub" and ("join", "Home Hub", False, "wpa") in pi.log)
w = World(Pi(HOME, HOME))
w.run(30)
w.w.try_now()
w.run(200)
check("...or it's back by itself within a few minutes", w.w.phase == "idle" and w.pi.on == "Home Hub")

w = World(Pi({}, HOME))
w.run(40)
check("in the night, with the screen off: the panel isn't lit by a hotspot after a power cut", w.w.phase == "hotspot" and not w.w.lights())
w.w.heard_phone()
check("...unless a phone's there", w.w.lights())
w.run(100)
w.run(200)
check("...or it's plain nothing's coming back", w.w.phase == "hotspot" and not w.w.phone_here and w.w.lights())
code = w.w.new_pass()
check("the pass beside the new address works, whatever case it comes in", w.w.pass_ok(code.lower()) and not w.w.pass_ok("AAAAAAAA") and not w.w.pass_ok(""))
w.t += wifi.PASS_FOR + 1
check("...for a quarter of an hour", not w.w.pass_ok(code))


class Broken(Pi):
    def hotspot_up(self, *a):
        self.log.append("up")
        raise wifi_os.WifiError("failed", "no radio")


import logging                                                              # noqa: E402
logging.disable(logging.CRITICAL)
Portal.running = 0
w = World(Broken({}, {}))
w.run(900)
check("a hotspot that won't start: three goes, then the boards", w.w.phase == "idle" and w.pi.log.count("up") == 3 and Portal.running == 0)


class Awkward(Pi):
    def scan(self):
        raise OSError("the radio's gone")


w = wifi.Wifi("", find=lambda: Awkward({}, {}), address=lambda: "127.0.0.1", portal=Portal)
n, t = [0], [0.0]
w.clock = lambda: t.__setitem__(0, t[0] + 5) or t[0]
w._pause = lambda s: n.__setitem__(0, n[0] + 1) or (n[0] > 60 and setattr(w, "_stop", True))
w._run()
check("anything else going wrong doesn't end it", n[0] > 60 and w.phase in ("idle", "looking"))
logging.disable(logging.NOTSET)
w = wifi.Wifi("", find=lambda: None)
w._pause = lambda s: None
w._run()
check("a Pi whose Wi-Fi can't be changed: it says so, and does nothing", not w.info()["can"] and w.info()["why"] and w.phase == "idle"
      and raises(ValueError, w.try_now) and raises(ValueError, w.add, "A", "12345678"))

# ================================================================== the words and numbers under it
check("WPA2's own example: password and name make the right key",
      wifi_os.psk("password", b"IEEE") == "f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e")
for ssid, pw_, says in (("", "12345678", "needs a name"), ("x" * 33, "12345678", "too long"), ("a\nb", "12345678", "can't have"),
                        ("a", "1234567", "8 to 63"), ("a", "x" * 64, "8 to 63"), ("a", "1234\n5678", "can't have")):
    check("turned down: %r with %d letters" % (ssid[:6], len(pw_)), says in raises(ValueError, wifi_os.check, ssid, pw_))
check("a name in another alphabet is counted in bytes, as the network does", wifi_os.check("Café ☕", "12345678")[0] == "Café ☕".encode())
sec = wifi_os._security
check("what a network wants: " + ", ".join(sec(f) for f in ("[WPA2-PSK-CCMP][ESS]", "[ESS]", "[WPA2-SAE-CCMP][ESS]", "[WPA2-PSK+SAE-CCMP][ESS]",
                                                             "[WPA2-EAP-CCMP][ESS]", "[WEP][ESS]", "WPA2", "WPA1 WPA2", "WPA3", "WPA2 WPA3", "WPA2 802.1X", "")),
      [sec(f) for f in ("[WPA2-PSK-CCMP][ESS]", "[ESS]", "[WPA2-SAE-CCMP][ESS]", "[WPA2-PSK+SAE-CCMP][ESS]", "[WPA2-EAP-CCMP][ESS]", "[WEP][ESS]",
                        "WPA2", "WPA1 WPA2", "WPA3", "WPA2 WPA3", "WPA2 802.1X", "")]
      == ["wpa", "open", "wpa3", "both", "other", "other", "wpa", "wpa", "wpa3", "both", "other", "open"])
got = wifi_os.tidy([{"ssid": "A", "signal": 20, "security": "wpa"}, {"ssid": "A", "signal": 60, "security": "wpa"}, {"ssid": "", "signal": 90, "security": "wpa"},
                    {"ssid": "\x00\x00", "signal": 90, "security": "wpa"}, {"ssid": "B", "signal": 70, "security": "open"}], ["A"])
check("one line a name, the strongest first, hidden ones left out", [(n["ssid"], n["signal"], n["saved"]) for n in got] == [("B", 70, False), ("A", 60, True)])
check("wpa_supplicant's way of writing odd names", wifi_os._name(r"Caf\xc3\xa9 \"x\" \\ y") == 'Café "x" \\ y')
check("nmcli's way of writing colons", wifi_os._fields(r"a\:b:c\\d::e") == ["a:b", "c\\d", "", "e"])


# ---- Bullseye: a made-up wpa_supplicant at the other end of its socket
class Supplicant(threading.Thread):
    def __init__(self, path, air):
        super().__init__(daemon=True)
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.s.bind(path)
        self.air, self.nets, self.file, self.n, self.heard, self.ears, self.now, self.curt = air, {}, {}, 0, [], set(), None, set()

    def run(self):
        while True:
            d, who = self.s.recvfrom(65536)
            cmd = d.decode()
            self.heard.append(cmd)
            for m in self.answer(cmd, who):
                self.s.sendto(m.encode(), who)

    def tell(self, text):
        for e in list(self.ears):
            try:
                self.s.sendto(("<3>" + text).encode(), e)
            except OSError:
                self.ears.discard(e)

    def answer(self, cmd, who):
        a = cmd.split(" ")
        if a[0] == "PING":
            return ["PONG\n"]
        if a[0] == "ATTACH":
            self.ears.add(who)
            return ["OK\n"]
        if a[0] == "ADD_NETWORK":
            self.n += 1
            self.nets[str(self.n)] = {}
            return ["%d\n" % self.n]
        if a[0] == "SET_NETWORK":
            self.nets[a[1]][a[2]] = " ".join(a[3:])
        elif a[0] == "GET_NETWORK":
            return [self.nets[a[1]].get(a[2], "FAIL\n")]
        elif a[0] == "REMOVE_NETWORK":
            self.nets.pop(a[1], None)
        elif a[0] == "LIST_NETWORKS":
            return ["network id / ssid / bssid / flags\n" + "".join("%s\t%s\tany\t%s\n" % (
                i, "".join(c if " " <= c <= "~" and c != "\\" else "".join("\\x%02x" % b for b in c.encode()) for c in bytes.fromhex(n["ssid"]).decode()),
                "[DISABLED]" if n.get("off") else "") for i, n in self.nets.items())]
        elif a[0] == "SCAN":
            threading.Timer(0.05, self.tell, args=("CTRL-EVENT-SCAN-RESULTS ",)).start()
        elif a[0] == "SCAN_RESULTS":
            return ["bssid / frequency / signal level / flags / ssid\n" + "".join("02:00:00:00:00:0%d\t2437\t-6%d\t%s\t%s\n" % (i, i, "[WPA2-PSK-CCMP][ESS]" if p else "[ESS]", n)
                                                                                for i, (n, p) in enumerate(self.air.items()))]
        elif a[0] == "SELECT_NETWORK":
            for i, n in self.nets.items():
                n["off"] = i != a[1]
            n = self.nets[a[1]]
            name = bytes.fromhex(n["ssid"]).decode()
            if n.get("mode") == "2":
                say = "AP-ENABLED "
                self.now = a[1]
            elif name not in self.air:
                say = "CTRL-EVENT-NETWORK-NOT-FOUND "
            elif name in self.curt:
                say = "CTRL-EVENT-ASSOC-REJECT bssid=02:00:00:00:00:01 status_code=16"
            elif self.air[name] and n.get("psk") != wifi_os.psk(self.air[name], name.encode()):
                say = 'CTRL-EVENT-SSID-TEMP-DISABLED id=%s ssid="x" auth_failures=1 duration=10 reason=WRONG_KEY' % a[1]
            else:
                say, self.now = "CTRL-EVENT-CONNECTED - Connection to x completed", a[1]
            for k in range(3 if "NOT-FOUND" in say else 1):
                threading.Timer(0.05 * (k + 1), self.tell, args=(say,)).start()
        elif a[0] == "ENABLE_NETWORK":
            self.nets[a[1]]["off"] = False
        elif a[0] == "SAVE_CONFIG":
            self.file = {i: dict(n) for i, n in self.nets.items()}
        elif a[0] == "RECONFIGURE":
            self.nets = {i: dict(n) for i, n in self.file.items()}
        elif a[0] == "STATUS":
            return ["wpa_state=COMPLETED\nid=%s\nssid=x\n" % self.now if self.now else "wpa_state=SCANNING\n"]
        elif a[0] == "SIGNAL_POLL":
            return ["RSSI=-60\nLINKSPEED=65\n"]
        elif a[0] != "REASSOCIATE":
            return ["UNKNOWN COMMAND\n"]
        return ["OK\n"]


sup = Supplicant(os.path.join(tmp, "wlan0"), {"Tom’s Wi-Fi": "blue-otter-41", "Coffee": ""})
sup.start()
ips = []
wifi_os.run = lambda cmd, timeout=20: ips.append(cmd) or (0, "")
wifi_os.wait_address = lambda iface, secs: "192.168.1.57"
be = wifi_os.Wpa("wlan0", os.path.join(tmp, "wlan0"))
check("wpa_supplicant: there", be.ok())
be.add("Home Hub", "home pass")
check("...a network added before you go is saved, looked for by name, and its password isn't in anything said",
      sup.file and list(sup.file.values())[0]["psk"] == wifi_os.psk("home pass", b"Home Hub") and list(sup.file.values())[0]["scan_ssid"] == "1"
      and not any("home pass" in h for h in sup.heard))
got = be.scan()
check("...it hears what's there: %s" % got, [n["ssid"] for n in got] == ["Tom’s Wi-Fi", "Coffee"] and got[0]["security"] == "wpa" and got[1]["security"] == "open")
check("...a wrong password is known for what it is", raises(wifi_os.WifiError, be.join, "Tom’s Wi-Fi", "not the password") == "password")
check("...and nothing is left of it", be.saved() == ["Home Hub"])
check("...one that isn't there", raises(wifi_os.WifiError, be.join, "Elsewhere", "12345678") == "gone")
wait, sup.curt = be._wait_joined, {"Tom’s Wi-Fi"}
be._wait_joined = lambda c, n: wait(c, n, 0.5)
try:
    be.join("Tom’s Wi-Fi", "blue-otter-41")
    told = None
except wifi_os.WifiError as e:
    told = (e.why, str(e))
check("...one that turns it away without saying why, with the number for the log: %s" % (told,), told == ("refused", "it was turned away, status 16")
      and be.saved() == ["Home Hub"])
be._wait_joined, sup.curt = wait, set()
check("...the right one", be.join("Tom’s Wi-Fi", "blue-otter-41") == "192.168.1.57" and sorted(be.saved()) == ["Home Hub", "Tom’s Wi-Fi"])
check("...saved, with none of the others switched off", len(sup.file) == 2 and not any(n.get("off") for n in sup.file.values()))
be.join("Tom’s Wi-Fi", "blue-otter-41")
check("...joined again, it's there once", len(sup.file) == 2)
be.join("Coffee", "", security="open")
check("...one with no password", list(sup.file.values())[-1].get("key_mgmt") == "NONE")
check("...forgotten", be.forget("Coffee") and len(sup.file) == 2 and not be.forget("Coffee"))
before = json.dumps(sup.file)
be.hotspot_up("Floodlight-7K4A", "ACFJKLMNPTWY")
hot = sup.nets[be._hot]
check("...the hotspot: WPA2 only, on a channel every phone has, and never saved",
      (hot["mode"], hot["frequency"], hot["proto"], hot["pairwise"], hot["key_mgmt"]) == ("2", "2437", "RSN", "CCMP", "WPA-PSK") and json.dumps(sup.file) == before)
check("...it isn't in the list of networks it knows", "Floodlight-7K4A" not in be.saved())
check("...it has its address", ["ip", "addr", "add", "10.42.0.1/24", "broadcast", "+", "dev", "wlan0"] in ips)
be2 = wifi_os.Wpa("wlan0", os.path.join(tmp, "wlan0"))
be2.clear_up()
check("...left up by a board that stopped: gone when the next one starts, and the rest back on",
      len(sup.nets) == 2 and not any(n.get("off") for n in sup.nets.values()))
check("WPA3 on its own is more than Bullseye can do, and it says so", "WPA3" in raises(wifi_os.WifiError, be.join, "New Hub", "12345678", False, "wpa3"))

# ---- Bookworm and Trixie: a made-up nmcli
etc, vol = os.path.join(tmp, "etc"), os.path.join(tmp, "run")


class Nmcli:
    def __init__(self):
        self.said, self.have = [], {"u-home": ("infrastructure", "Home Hub")}
        self.up = (0, "Connection successfully activated")

    def __call__(self, cmd, timeout=20):
        self.said.append(cmd)
        a = [c for c in cmd[1:] if c not in ("-t", "-e", "yes")]
        if cmd[0] != "nmcli":
            return 0, ""
        if a[:3] == ["-f", "DEVICE,TYPE,STATE", "device"]:
            return 0, "wlan0:wifi:connected\nlo:loopback:unmanaged\n"
        if "UUID,TYPE" in a:
            return 0, "".join("%s:802-11-wireless\n" % u for u in self.have) + "u-eth:802-3-ethernet\n"
        if a[0] == "-g":
            m, n = self.have[a[-1]]
            return 0, "%s\n%s\n" % (m, n.replace("\\", "\\\\").replace(":", "\\:"))
        if "SSID,SIGNAL,SECURITY" in a:
            return 0, "Tom's\\: 5G:80:WPA2\nTom's\\: 5G:60:WPA2\nCoffee:40:\nOffice:30:WPA2 802.1X\n:90:WPA2\n"
        if "IN-USE,SSID,SIGNAL" in a:
            return 0, " :Coffee:40\n*:Home Hub:77\n"
        if a[:2] == ["connection", "load"]:
            t = open(a[2]).read()
            self.have[re.search("uuid=(.*)", t).group(1)] = (re.search("mode=(.*)", t).group(1),
                                                            bytes(int(b) for b in re.search("ssid=(.*)", t).group(1).split(";")[:-1]).decode())
            return 0, ""
        if a[:2] == ["connection", "delete"]:
            self.have.pop(a[-1], None)
            return 0, ""
        if "up" in a:
            return self.up
        return 0, ""


nm = wifi_os.run = Nmcli()
be = wifi_os.Nm("wlan0", etc, vol)
check("NetworkManager: there", be.ok())
got = be.scan()
check("...it hears what's there, colons and all: %s" % [n["ssid"] for n in got],
      [(n["ssid"], n["security"]) for n in got] == [("Tom's: 5G", "wpa"), ("Coffee", "open"), ("Office", "other")])
check("...what it's on", be.status() == {"ssid": "Home Hub", "signal": 77})
check("...joined", be.join("Tom's: 5G", "blue otter 41", security="wpa") == "192.168.1.57" and be.saved() == ["Home Hub", "Tom's: 5G"])
files = [os.path.join(etc, f) for f in os.listdir(etc)]
text = open(files[0]).read()
check("...kept in a file only root can read, as a key and not the password, which was never on a command line",
      len(files) == 1 and os.stat(files[0]).st_mode & 0o777 == 0o600 and wifi_os.psk("blue otter 41", b"Tom's: 5G") in text and "otter" not in text
      and not any("otter" in " ".join(c) for c in nm.said))
for said, why in (("Error: Connection activation failed: (7) Secrets were required, but not provided.", "password"),
                  ("Error: Connection activation failed: (53) The Wi-Fi network could not be found", "gone"),
                  ("Error: Connection activation failed: (5) IP configuration could not be reserved (no available address, timeout, etc.)", "address"),
                  ("Error: Connection activation failed: (11) The supplicant took too long to authenticate", "refused"),
                  ("Error: Connection activation failed: Something else", "failed")):
    nm.up = (4, said)
    check("...%s: %s, and the one that was saved is still there" % (why, said[37:70]), why_(be.join, "Tom's: 5G", "12345678") == why
          and be.saved() == ["Home Hub", "Tom's: 5G"] and len(os.listdir(etc)) == 1)
nm.up = (0, "")
be.join("New Hub", " odd\\one", security="wpa3")
text = next(t for t in (open(os.path.join(etc, f)).read() for f in os.listdir(etc)) if "key-mgmt=sae" in t)
check("...WPA3 on its own needs the password itself, written so it reads back the same", "psk=\\sodd\\\\one\n" in text)
be.join("Both Hub", "87654321", security="both")
text = next(t for t in (open(os.path.join(etc, f)).read() for f in os.listdir(etc)) if "id=Both Hub" in t)
check("...a router with WPA2 and WPA3 gets the password too (given the key alone, NetworkManager tries WPA3 and gives up)",
      "key-mgmt=wpa-psk\npsk=87654321\n" in text and be.forget("Both Hub"))
be.add("Mum and Dad", "12345678")
check("...one added before you go is looked for by name", any("hidden=true" in open(os.path.join(etc, f)).read() for f in os.listdir(etc)))
check("...forgotten", be.forget("Mum and Dad") and "Mum and Dad" not in be.saved() and len(os.listdir(etc)) == 2)
be.hotspot_up("Floodlight-7K4A", "ACFJKLMNPTWY")
text = open(os.path.join(vol, os.listdir(vol)[0])).read()
check("...the hotspot is kept where a restart loses it, never joins by itself, and is WPA2 only",
      "mode=ap\nband=bg\nchannel=6" in text and "autoconnect=false" in text and "proto=rsn;" in text and "address1=10.42.0.1/24" in text and len(os.listdir(etc)) == 2)
check("...and isn't in the list of networks it knows", "Floodlight-7K4A" not in be.saved())
wifi_os.Nm("wlan0", etc, vol).clear_up()
check("...left up by a board that stopped: gone when the next one starts", not os.listdir(vol))

# ================================================================== the hotspot's two servers
MAC = bytes.fromhex("0242ac110002")


def dhcp(kind, mac=MAC, extra=b"", ciaddr=b"\0\0\0\0"):
    return (b"\x01\x01\x06\x00\x12\x34\x56\x78\0\0\x80\0" + ciaddr + b"\0" * 12 + mac + b"\0" * 10 + b"\0" * 192 + wifi_portal.MAGIC
            + bytes((53, 1, kind)) + extra + b"\xff")


leases = wifi_portal.Leases()
out, took = wifi_portal.answer(dhcp(1), leases)
opt = wifi_portal.options(out[240:])
check("a phone asks for an address and is offered one", out[0] == 2 and out[4:8] == b"\x12\x34\x56\x78" and socket.inet_ntoa(out[16:20]) == "10.42.0.10"
      and opt[53] == b"\x02" and not took and out[28:34] == MAC and len(out) >= 300)
check("...the board is its way out and its names", opt[3] == opt[6] == opt[54] == socket.inet_aton("10.42.0.1") and opt[1] == b"\xff\xff\xff\0")
out, took = wifi_portal.answer(dhcp(3, extra=bytes((50, 4)) + socket.inet_aton("10.42.0.10") + bytes((54, 4)) + socket.inet_aton("10.42.0.1")), leases)
check("...takes it", took == "10.42.0.10" and wifi_portal.options(out[240:])[53] == b"\x05")
out, took = wifi_portal.answer(dhcp(3, extra=bytes((50, 4)) + socket.inet_aton("192.168.1.44")), leases)
check("...asks for the one it had at home: no, start again", wifi_portal.options(out[240:])[53] == b"\x06" and not took)
check("...takes somebody else's offer: nothing to do with us", wifi_portal.answer(dhcp(3, extra=bytes((54, 4)) + b"\x01\x02\x03\x04"), leases) == (None, ""))
check("another phone gets another address", wifi_portal.answer(dhcp(3, mac=b"\x02" * 6), leases)[1] == "10.42.0.11")
for n in range(60):
    wifi_portal.answer(dhcp(3, mac=struct.pack("!HI", 1, n)), leases)
check("sixty phones: still an address for each that asks", len(set(leases.by_mac.values())) == 50)
check("nonsense gets no answer", all(wifi_portal.answer(x, leases) == (None, "") for x in (b"", b"\x01" * 100, b"\0" * 400, dhcp(1)[:239], dhcp(9))))
q = b"\xab\xcd\x01\0\0\x01\0\0\0\0\0\0" + b"\x11connectivitycheck\x07gstatic\x03com\0" + b"\0\x01\0\x01"
a = wifi_portal.dns_answer(q)
check("any name at all is the board", a[:2] == b"\xab\xcd" and a[2] & 0x80 and a[-4:] == socket.inet_aton("10.42.0.1") and a[6:8] == b"\0\x01")
a6 = wifi_portal.dns_answer(q[:-4] + b"\0\x1c\0\x01")
check("...asked for its IPv6 address, there isn't one", a6[6:8] == b"\0\0" and a6[3] & 0x0F == 0)
check("...nonsense gets no answer", all(wifi_portal.dns_answer(x) is None for x in (b"", b"\0" * 12, q[:20], b"\xff" * 40, a)))
seen = []
p = wifi_portal.Portal("", seen.append, "127.0.0.1", 0, 0)
p.start()
ports = [s.getsockname()[1] for s in p.socks]
c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
c.settimeout(3)
c.sendto(b"\xff" * 30, ("127.0.0.1", ports[1]))
c.sendto(q, ("127.0.0.1", ports[1]))
check("both really listen", c.recv(500)[-4:] == socket.inet_aton("127.0.0.1"))
p.stop()
check("...and stop", raises(OSError, lambda: (c.sendto(q, ("127.0.0.1", ports[1])), c.settimeout(1.5), c.recv(500))) != "")

# ================================================================== the panel
design.set_style("floodlight")
sys.path.insert(0, HERE)


def decode(img):
    """What a phone's camera would read from the panel (None without OpenCV)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    from PIL import ImageDraw, ImageFilter
    k = 8
    big = img.convert("RGB").resize((img.width * k, img.height * k), Image.NEAREST)
    m = Image.new("L", big.size, 0)
    d = ImageDraw.Draw(m)
    for y in range(img.height):
        for x in range(img.width):
            d.ellipse([x * k, y * k, x * k + k - 2, y * k + k - 2], fill=255)
    lit = Image.new("RGB", big.size, (12, 12, 14))
    lit.paste(big, (0, 0), m)
    for blur in (2, 3):
        for shrink in (1, 2):
            pic = lit.filter(ImageFilter.GaussianBlur(blur))
            pic = pic.resize((pic.width // shrink, pic.height // shrink))
            data, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(np.array(pic), cv2.COLOR_RGB2BGR))
            if data:
                return data
    return ""


w = World(Pi({"Tom's Wi-Fi": "blue-otter-41"}, HOME))
w.run(40)
for W, H in ((128, 32), (64, 32), (128, 64)):
    got = decode(wificard.join(W, H, w.w.join_link()))
    check("%dx%d: a phone reads the hotspot's name and password from the LED dots" % (W, H), got is None or got == "WIFI:T:WPA;S:%s;P:%s;;" % (w.w.name, w.w.password))
got = decode(wificard.address(128, 32, "Tom's Wi-Fi", "192.168.100.143", 8080, "ACFJKLMN"))
check("the longest address there is, with its pass, still fits and reads: %s" % got, got in (None, "HTTP://192.168.100.143:8080/W/ACFJKLMN"))
scene = wificard.WifiScene(w.w)
frames = scene.frames(128, 32)
names = set()
for _ in range(60):
    names.add(next(frames)[0].tobytes())
    w.t += 0.5
check("the hotspot's card: the code, then the name and password, in turn", len(names) == 2)
w.w.heard_phone()
one = next(frames)[0].tobytes()
check("...and something else once a phone's there", one not in names)
w.w._go("idle")
check("...and it ends when there's no more to say", next(frames, None) is None)
for why in wificard.PROBLEMS:
    check("every size has a picture for %s" % why, all(wificard.problem(W, H, why).size == (W, H) for W, H in ((128, 32), (64, 32), (128, 64))))
check("a name the panel hasn't the letters for", wificard.clean("Café ☕") == "CAF? ?" and wificard.clean("") == "THAT WI-FI")

# ================================================================== the control page
from scoreboard.app import App                                             # noqa: E402

cfg = os.path.join(tmp, "config.yaml")
s_ = socket.socket()
s_.bind(("127.0.0.1", 0))
port = s_.getsockname()[1]
s_.close()
with open(cfg, "w") as f:
    f.write("display: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nwebUI: {enabled: true, port: %d}\nboards:\n  - {type: clock}\n" % (os.path.join(tmp, "data"), port))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
wf = app.ctx.wifi
check("the board has it, not started by a preview", wf is not None and wf._thread is None and not wf.showing())
app.start_web()
for _ in range(100):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.05)
pi = Pi(dict(HOME, **{"Tom's Wi-Fi": "blue-otter-41"}), HOME)


def ask(method, url, body=None, cookie="", host="", to="127.0.0.1", **head):
    c = http.client.HTTPConnection(to, port, timeout=10, source_address=("127.0.0.1", 0) if to == "127.0.0.1" else None)
    h = dict({"Host": host or "%s:%d" % (to, port)}, **head)
    if cookie:
        h["Cookie"] = cookie
    c.request(method, url, json.dumps(body) if body is not None else None, h)
    r = c.getresponse()
    data = r.read()
    try:
        j = json.loads(data)
    except ValueError:
        j = {}
    return r, data, j


r, d, j = ask("GET", "/wifi")
check("Setup, Wi-Fi opens", r.status == 200 and b"Add one before you go" in d)
r, d, j = ask("GET", "/api/wifi")
check("...the names of the networks aren't told to a phone it doesn't know", j == {"code": True})
r, d, j = ask("POST", "/api/wifi/add", {"ssid": "Evil", "password": "12345678"})
check("...nor can it add one", r.status == 403 and j.get("code"))
app.display.matrix = None
import contextlib                                                          # noqa: E402
import io                                                                  # noqa: E402


def let_in():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ask("POST", "/api/code/show")
    r, d, j = ask("POST", "/api/code", {"code": re.sub(r"\D", "", out.getvalue())})
    return r.getheader("Set-Cookie", "").split(";")[0]


me = let_in()
r, d, j = ask("GET", "/api/wifi", cookie=me)
check("a board that can't change its Wi-Fi says why", not j["can"] and j["why"])
wf.os = pi
wf.address_of = pi.address
wf.make_portal = Portal
wf.arrived("Home Hub", 80, "192.168.1.50")
r, d, j = ask("GET", "/api/wifi", cookie=me)
check("one that can: what it's on, home, and the switches", j["ssid"] == "Home Hub" and j["networks"] == [{"ssid": "Home Hub", "on": True, "home": True, "last": time.strftime("%Y-%m-%d")}]
      and j["hotspot"] and j["codeAway"] and not j["away"])
r, d, j = ask("POST", "/api/wifi/add", {"ssid": "Mum and Dad", "password": "12345678"}, me)
check("one is added before you go", j["ok"] and "Mum and Dad" in pi.known and b"12345678" not in d)
r, d, j = ask("POST", "/api/wifi/add", {"ssid": "Mum and Dad", "password": "123"}, me)
check("...a bad one is turned down in plain words", r.status == 400 and "8 to 63" in j["error"])
r, d, j = ask("POST", "/api/wifi/forget", {"ssid": "Home Hub"}, me)
check("the one it's on can't be forgotten", r.status == 400 and "on that one now" in j["error"])
r, d, j = ask("POST", "/api/wifi/forget", {"ssid": "Mum and Dad"}, me)
check("another can", j["ok"] and "Mum and Dad" not in pi.known)
r, d, j = ask("POST", "/api/wifi/settings", {"hotspot": False, "codeAway": "yes"}, me)
check("the switches", j["ok"] and not j["hotspot"] and j["codeAway"])
wf.configure(hotspot=True)

# away from home (the requests here come from this computer, which is always let in: it's made to look like a phone)
from scoreboard import web                                                 # noqa: E402
check("at home, with no PIN, the page is open", ask("GET", "/api/status")[0].status == 200)
wf.arrived("Tom's Wi-Fi", 60, "192.168.4.20")
check("a new network puts the address on the panel", wf.phase == "address")
check("on this computer the page still opens (and over Tailscale)", ask("GET", "/api/status")[0].status == 200)
import ipaddress                                                           # noqa: E402
real_ip = web.ipaddress.ip_address


class Phone:                                                               # 127.0.0.1 as if it were a phone on the friend's Wi-Fi
    def __getattr__(self, k):
        return getattr(ipaddress, k)

    @staticmethod
    def ip_address(a):
        return real_ip("192.168.4.77" if a == "127.0.0.1" else a)


web.ipaddress = Phone()
r, d, j = ask("GET", "/")
check("away, a phone it doesn't know is asked for the code", r.status == 302 and r.getheader("Location") == "/login?next=/")
r, d, j = ask("GET", "/login")
check("...on a page that says so", b"away from home" in d)
r, d, j = ask("POST", "/api/next")
check("...and can't press anything", r.status == 401 and j.get("locked"))
check("...nor read anything", all(ask("GET", u)[0].status in (401, 302) for u in ("/api/home", "/frame.png", "/log.txt", "/api/settings", "/settings", "/api/wifi")))
check("the owner's phone, once it has typed the code, can", ask("GET", "/api/status", cookie=let_in())[0].status == 200)
code = wf.new_pass()
r, d, j = ask("GET", "/W/" + code)
ck = r.getheader("Set-Cookie", "").split(";")[0]
check("...and so can one that scanned the new address off the panel, without typing it", r.status == 302 and r.getheader("Location") == "/" and ask("GET", "/api/status", cookie=ck)[0].status == 200)
r, d, j = ask("GET", "/w/AAAAAAAA")
check("...a made-up pass gets nothing", r.status == 302 and not r.getheader("Set-Cookie"))
for i in range(25):
    ask("GET", "/w/" + wifi.pick(8))
r, d, j = ask("GET", "/w/" + code)
check("...and guessing at them stops even the right one for a while", not r.getheader("Set-Cookie"))
wf.set_home("Tom's Wi-Fi")
check("made home, it's open again", ask("GET", "/api/status")[0].status == 200)
wf.d["home"] = ["Home Hub"]

# on the hotspot: the same server, asked at the hotspot's address (this computer has all of 127.x.x.x)
web.HOT_ADDRESS = wifi_page.HOT_ADDRESS = "127.0.0.42"
wf.near = pi.scan()
wf.name, wf.password = "Floodlight-7K4A", "ACFJKLMNPTWY"
wf._go("hotspot")
r, d, j = ask("GET", "/generate_204", to="127.0.0.42", host="connectivitycheck.gstatic.com")
check("a phone checking for the internet is sent to the page", r.status == 302 and r.getheader("Location") == "http://127.0.0.42/")
check("...and the board knows it's there", wf.phone_here)
r, d, j = ask("GET", "/hotspot-detect.html", to="127.0.0.42", host="captive.apple.com")
check("...an iPhone too", r.status == 302)
r, d, j = ask("GET", "/", to="127.0.0.42", host="127.0.0.42")
check("the page", r.status == 200 and b"Which Wi-Fi?" in d)
check("...asks for nothing from the internet", not re.findall(rb"(?:src|href)=.?https?://", d) and b"//cdn" not in d)
check("...and its lettering is there", ask("GET", "/fonts/plus-jakarta-sans-latin.woff2", to="127.0.0.42", host="127.0.0.42")[0].status == 200)
r, d, j = ask("GET", "/api/hot", to="127.0.0.42", host="127.0.0.42")
check("...with what the board heard", [n["ssid"] for n in j["networks"]] == ["Home Hub", "Tom's Wi-Fi"] and b"ACFJ" not in d)
check("nothing else of the board's is on the hotspot", all(ask("GET", u, to="127.0.0.42", host="127.0.0.42")[0].status == 302
                                                         for u in ("/settings", "/api/settings", "/api/status", "/backup.zip", "/frame.png", "/log.txt", "/login", "/wifi", "/api/wifi")))
check("...and nothing can be changed from it", all(ask("POST", u, {}, to="127.0.0.42", host="127.0.0.42")[0].status == 404
                                                   for u in ("/api/next", "/api/update", "/api/wifi/add", "/api/code/show", "/api/reboot")))
r, d, j = ask("POST", "/api/hot/join", {"ssid": "Tom's Wi-Fi", "password": "blue-otter-41"}, to="127.0.0.42", host="127.0.0.42", Origin="http://evil.example")
check("another website can't send it a network", r.status == 403 and wf._job is None)
r, d, j = ask("POST", "/api/hot/join", {"ssid": "Tom's Wi-Fi", "password": "short"}, to="127.0.0.42", host="127.0.0.42")
check("a password that can't be right is turned down there and then", r.status == 400 and "8 to 63" in j["error"])
r, d, j = ask("POST", "/api/hot/join", {"ssid": "Tom's Wi-Fi", "password": "blue-otter-41"}, to="127.0.0.42", host="127.0.0.42")
check("the network picked goes to the board", j["ok"] and wf._job["ssid"] == "Tom's Wi-Fi")
check("...which isn't asked for the same from the home network's side", ask("POST", "/api/hot/join", {"ssid": "x", "password": "12345678"})[0].status in (401, 404))

# the display loop
wf._job = None
played = []
app.play = lambda scenes, transition=False, why=None: played.append(why[0])
app._pass()
check("the panel shows it before anything else: %s" % played, played == ["wifi"])
check("...and a board that's playing makes way for it", app._interrupt())
app.screen_override = False
wf.phone_here = False
wf.since = wf._hot_since = wf.clock()
app._override_base = app.screen_schedule.active(app.ctx.clock.now())
check("switched off for the night, the panel stays off", not app.screen_on())
wf.phone_here = True
check("...unless somebody's there with a phone", app.screen_on())
app.stopping = True
sys.exit("\n%d FAILED: %s" % (len(bad), "; ".join(bad)) if bad else "\nall good" and 0)
