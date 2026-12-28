# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The two small servers a phone needs on the board's own hotspot (W165, wifi.py): one gives it an address, the
other answers every name with the board's address, so whatever the phone asks for it gets the page.

That second part is what makes the page open by itself. Every phone checks for the internet when it joins a Wi-Fi,
by asking for a small page of its maker's. Getting ours instead, it says "sign in to this network" and opens it.

Both listen on the hotspot only, and only while it's up. The phone never gets the internet through it. They're here,
rather than in a package such as dnsmasq, because an update can't install packages, and to be the same on every Pi.
"""
from __future__ import annotations

import logging
import socket
import struct
import threading
import time
from typing import Callable, Dict, Optional

from .wifi_os import HOT_ADDRESS

log = logging.getLogger(__name__)

FIRST, LAST = 10, 59                                   # the addresses given out: 10.42.0.10 to 10.42.0.59
LEASE = 300                                            # seconds: the hotspot isn't up for long
MAGIC = b"\x63\x82\x53\x63"
DISCOVER, OFFER, REQUEST, DECLINE, ACK, NAK, RELEASE, INFORM = range(1, 9)


def options(data: bytes) -> Dict[int, bytes]:
    """The options at the end of a DHCP message, by number. A damaged one gives what could be read."""
    out, i = {}, 0
    while i < len(data) and data[i] != 255:
        if data[i] == 0:
            i += 1
            continue
        if i + 1 >= len(data):
            break
        n = data[i + 1]
        out[data[i]] = data[i + 2:i + 2 + n]
        i += 2 + n
    return out


class Leases:
    """Who has which address. One phone keeps its own for as long as the hotspot's up."""

    def __init__(self, base: str = HOT_ADDRESS):
        self.base = base.rsplit(".", 1)[0]
        self.by_mac: Dict[bytes, int] = {}

    def give(self, mac: bytes) -> Optional[str]:
        if mac not in self.by_mac:
            free = next((n for n in range(FIRST, LAST + 1) if n not in self.by_mac.values()), None)
            if free is None:                           # fifty phones: the first one's address goes round again
                free = self.by_mac.pop(next(iter(self.by_mac)))
            self.by_mac[mac] = free
        return "%s.%d" % (self.base, self.by_mac[mac])


def answer(msg: bytes, leases: Leases, me: str = HOT_ADDRESS):
    """(the reply, the address if it's now theirs) to a DHCP message, or (None, '')."""
    if len(msg) < 240 or msg[0] != 1 or msg[236:240] != MAGIC or msg[2] != 6:
        return None, ""
    opt = options(msg[240:])
    kind = opt.get(53, b"\0")[:1]
    kind = kind[0] if kind else 0
    mac = msg[28:34]
    here = socket.inet_aton(me)
    if kind not in (DISCOVER, REQUEST, INFORM):
        return None, ""
    if kind == REQUEST and opt.get(54) not in (None, here):
        return None, ""                                 # it's taking somebody else's offer
    addr = leases.give(mac)
    asked = opt.get(50) or (msg[12:16] if msg[12:16] != b"\0\0\0\0" else None)
    say = OFFER if kind == DISCOVER else ACK
    if kind == REQUEST and asked and asked != socket.inet_aton(addr):
        say = NAK                                       # an address from another Wi-Fi: it asks again from the start
    yours = b"\0\0\0\0" if say == NAK or kind == INFORM else socket.inet_aton(addr)
    out = bytearray(b"\x02\x01\x06\x00" + msg[4:8] + b"\0\0" + msg[10:12] + msg[12:16] + yours + here + b"\0\0\0\0"
                    + msg[28:44] + b"\0" * 192 + MAGIC)
    out += bytes((53, 1, say)) + bytes((54, 4)) + here
    if say != NAK:
        if kind != INFORM:
            out += bytes((51, 4)) + struct.pack("!I", LEASE)
        out += bytes((1, 4, 255, 255, 255, 0)) + bytes((3, 4)) + here + bytes((6, 4)) + here
    out += b"\xff"
    return bytes(out) + b"\0" * max(0, 300 - len(out)), addr if say == ACK else ""


def dns_answer(q: bytes, me: str = HOT_ADDRESS) -> Optional[bytes]:
    """Every name is the board. (Only its IPv4 address: asked for anything else, there's nothing there.)"""
    if len(q) < 17 or q[2] & 0x80 or struct.unpack("!H", q[4:6])[0] != 1:
        return None
    i = 12
    while i < len(q) and q[i]:
        if q[i] & 0xC0:
            return None
        i += q[i] + 1
    end = i + 5
    if end > len(q):
        return None
    kind = struct.unpack("!H", q[i + 1:i + 3])[0]
    a = kind in (1, 255)
    head = q[:2] + bytes((0x84 | (q[2] & 0x01), 0x80)) + struct.pack("!HHHH", 1, 1 if a else 0, 0, 0)
    body = q[12:end]
    if a:
        body += b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 10, 4) + socket.inet_aton(me)
    return head + body


class Portal:
    """Both servers, from start() to stop(). joined(address) is called when a phone has taken an address."""

    def __init__(self, iface: str, joined: Callable[[str], None], me: str = HOT_ADDRESS, dhcp_port: int = 67,
                 dns_port: int = 53):
        self.iface, self.joined, self.me = iface, joined, me
        self.ports = (dhcp_port, dns_port)
        self.socks: list = []
        self.leases = Leases(me)
        self.on = False

    def start(self) -> None:
        self.on = True
        try:
            d = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socks.append(d)
            d.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            d.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            if self.iface:
                d.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_BINDTODEVICE", 25), self.iface.encode() + b"\0")
            d.bind(("", self.ports[0]))
            n = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socks.append(n)
            n.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            n.bind((self.me, self.ports[1]))
        except OSError:
            self.stop()
            raise
        for name, sock, work in (("wifi addresses", d, self._dhcp), ("wifi names", n, self._dns)):
            threading.Thread(target=self._serve, args=(sock, work), daemon=True, name=name).start()

    def stop(self) -> None:
        self.on = False
        socks, self.socks = self.socks, []
        for s in socks:
            try:
                s.close()
            except OSError:
                pass

    def _serve(self, sock, work):
        sock.settimeout(1.0)
        while self.on:
            try:
                data, who = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                if self.on:
                    time.sleep(0.5)
                    continue
                return
            try:
                work(sock, data, who)
            except OSError as e:
                log.debug("hotspot: %s", e)
            except Exception as e:                      # never what ends it: a phone sent something odd
                log.info("hotspot: a message that made no sense (%s)", type(e).__name__)

    def _dhcp(self, sock, data, who):
        out, addr = answer(data, self.leases, self.me)
        if out is None:
            return
        sock.sendto(out, ("255.255.255.255", 68 if self.ports[0] == 67 else who[1]))
        if addr:
            self.joined(addr)

    def _dns(self, sock, data, who):
        out = dns_answer(data, self.me)
        if out is not None:
            sock.sendto(out, who)
