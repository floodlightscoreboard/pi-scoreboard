#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A trial of phone alerts: does a board's alert reach a phone, how fast, and with the panel's picture?

    python3 alert_trial.py            # then open the address it prints, on an Android phone on the same Wi-Fi

It doesn't touch the scoreboard: no board files, no settings, nothing to restart, and it runs at the lowest priority.
The phone opens our page (docs/app), says yes to alerts and comes back here with the address they go to. Six alerts
follow over an hour, straight from this computer to Google's, Mozilla's or Microsoft's own push service, encrypted for
that phone alone (Web Push: RFC 8030, 8188, 8291 and 8292). The key is made fresh each time and never saved.

Standard library only: a Pi has no cryptography package of its own, so P-256 and AES-GCM are worked out here.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlsplit

APP = "https://floodlightscoreboard.github.io/pi-scoreboard/app/"
PORT = 8099
WAIT = 20 * 60                 # how long it waits for a phone
MOST = 3993                    # bytes in one alert, as every push service has to take (RFC 8291, section 4)
LOG = os.path.expanduser("~/alert_trial.log")
# Only the push services browsers use: whatever a phone hands over, nothing goes anywhere else.
SERVICES = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
SERVICE_ENDS = (".push.apple.com", ".notify.windows.com", ".push.services.mozilla.com")

b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()                       # noqa: E731
unb64 = lambda s: base64.urlsafe_b64decode(str(s) + "=" * (-len(str(s)) % 4))           # noqa: E731

# ================================================================== P-256
P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
Point = Tuple[int, int]


def _double(q):
    x, y, z = q
    if not y or not z:
        return 0, 1, 0
    d = z * z % P
    g = y * y % P
    b = x * g % P
    a = 3 * (x - d) * (x + d) % P
    x3 = (a * a - 8 * b) % P
    return x3, (a * (4 * b - x3) - 8 * g * g) % P, 2 * y * z % P


def _add(q, r):
    if not q[2]:
        return r
    if not r[2]:
        return q
    z1, z2 = q[2] * q[2] % P, r[2] * r[2] % P
    u1, u2 = q[0] * z2 % P, r[0] * z1 % P
    s1, s2 = q[1] * r[2] * z2 % P, r[1] * q[2] * z1 % P
    if u1 == u2:
        return _double(q) if s1 == s2 else (0, 1, 0)
    h, t = (u2 - u1) % P, (s2 - s1) % P
    h2 = h * h % P
    h3, v = h * h2 % P, u1 * h2 % P
    x = (t * t - h3 - 2 * v) % P
    return x, (t * (v - x) - s1 * h3) % P, h * q[2] * r[2] % P


def times(k: int, q: Point) -> Point:
    """k times a point of the curve."""
    out, base = (0, 1, 0), (q[0], q[1], 1)
    for bit in bin(k % N)[2:]:
        out = _double(out)
        if bit == "1":
            out = _add(out, base)
    if not out[2]:
        raise ValueError("no such point")
    i = pow(out[2], -1, P)
    return out[0] * i * i % P, out[1] * i * i * i % P


def plus(q: Point, r: Point) -> Point:
    s = _add((q[0], q[1], 1), (r[0], r[1], 1))
    i = pow(s[2], -1, P)
    return s[0] * i * i % P, s[1] * i * i * i % P


def pack(q: Point) -> bytes:
    return b"\x04" + q[0].to_bytes(32, "big") + q[1].to_bytes(32, "big")


def unpack(b: bytes) -> Point:
    if len(b) != 65 or b[0] != 4:
        raise ValueError("not a P-256 key")
    x, y = int.from_bytes(b[1:33], "big"), int.from_bytes(b[33:], "big")
    if not (x < P and y < P and (y * y - (x * x * x - 3 * x + B)) % P == 0):
        raise ValueError("not on the curve")
    return x, y


def new_key() -> Tuple[int, bytes]:
    d = secrets.randbelow(N - 1) + 1
    return d, pack(times(d, G))


def sign(d: int, msg: bytes) -> bytes:
    """ES256: r and s, 32 bytes each."""
    e = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(N - 1) + 1
        r = times(k, G)[0] % N
        s = pow(k, -1, N) * (e + r * d) % N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def signed_by(q: Point, msg: bytes, sig: bytes) -> bool:
    r, s = int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")
    if not (0 < r < N and 0 < s < N and len(sig) == 64):
        return False
    w = pow(s, -1, N)
    e = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    return plus(times(e * w % N, G), times(r * w % N, q))[0] % N == r


# ================================================================== AES-128-GCM
def _tables() -> Tuple[List[int], List[int]]:
    box, p, q = [0] * 256, 1, 1
    while True:
        p ^= (p << 1) & 255 ^ (0x1B if p & 128 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 255
        if q & 128:
            q ^= 9
        r = lambda n: (q << n | q >> (8 - n)) & 255                   # noqa: E731
        box[p] = q ^ r(1) ^ r(2) ^ r(3) ^ r(4) ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box, [((v << 1) ^ (0x11B if v & 128 else 0)) & 255 for v in range(256)]


SBOX, TWICE = _tables()
SHIFT = [0, 5, 10, 15, 4, 9, 14, 3, 8, 13, 2, 7, 12, 1, 6, 11]


def _round_keys(key: bytes) -> List[bytes]:
    w, rc = [list(key[i:i + 4]) for i in range(0, 16, 4)], 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [SBOX[v] for v in t[1:] + t[:1]]
            t[0] ^= rc
            rc = TWICE[rc]
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [bytes(sum(w[i:i + 4], [])) for i in range(0, 44, 4)]


def _block(keys: List[bytes], b: bytes) -> bytes:
    s = [x ^ k for x, k in zip(b, keys[0])]
    for n in range(1, 11):
        s = [SBOX[s[i]] for i in SHIFT]
        if n < 10:
            o = []
            for i in range(0, 16, 4):
                a, b_, c, d = s[i:i + 4]
                t = a ^ b_ ^ c ^ d
                o += [a ^ t ^ TWICE[a ^ b_], b_ ^ t ^ TWICE[b_ ^ c], c ^ t ^ TWICE[c ^ d], d ^ t ^ TWICE[d ^ a]]
            s = o
        s = [x ^ k for x, k in zip(s, keys[n])]
    return bytes(s)


def _ghash(h: int, data: bytes) -> int:
    y = 0
    for i in range(0, len(data), 16):
        x, v, z = y ^ int.from_bytes(data[i:i + 16].ljust(16, b"\0"), "big"), h, 0
        for bit in range(127, -1, -1):
            if x >> bit & 1:
                z ^= v
            v = v >> 1 ^ (0xE1 << 120 if v & 1 else 0)
        y = z
    return y


def gcm(key: bytes, nonce: bytes, plain: bytes) -> bytes:
    """AES-128-GCM with no extra data: the sealed text and its 16-byte tag."""
    keys = _round_keys(key)
    out = b"".join(bytes(a ^ b for a, b in zip(plain[i:i + 16], _block(keys, nonce + (i // 16 + 2).to_bytes(4, "big"))))
                   for i in range(0, len(plain), 16))
    pad = out + bytes(-len(out) % 16) + (len(out) * 8).to_bytes(16, "big")
    tag = _ghash(int.from_bytes(_block(keys, bytes(16)), "big"), pad)
    return out + bytes(a ^ b for a, b in zip(tag.to_bytes(16, "big"), _block(keys, nonce + b"\0\0\0\1")))


# ================================================================== Web Push
def seal(plain: bytes, theirs: bytes, auth: bytes, key: Optional[Tuple[int, bytes]] = None, salt: bytes = b"") -> bytes:
    """One alert, readable by that phone only (aes128gcm)."""
    if len(plain) > MOST:
        raise ValueError("%d bytes: %d at most" % (len(plain), MOST))
    mac = lambda k, m: hmac.new(k, m, hashlib.sha256).digest()            # noqa: E731
    d, mine = key or new_key()
    salt = salt or secrets.token_bytes(16)
    shared = times(d, unpack(theirs))[0].to_bytes(32, "big")
    ikm = mac(mac(auth, shared), b"WebPush: info\0" + theirs + mine + b"\1")
    prk = mac(salt, ikm)
    cek, nonce = mac(prk, b"Content-Encoding: aes128gcm\0\1")[:16], mac(prk, b"Content-Encoding: nonce\0\1")[:12]
    return salt + (4096).to_bytes(4, "big") + bytes([65]) + mine + gcm(cek, nonce, plain + b"\2")


def allowed(endpoint: str) -> bool:
    u = urlsplit(endpoint)
    try:
        port = u.port
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return u.scheme == "https" and port in (None, 443) and u.username is None and (host in SERVICES or host.endswith(SERVICE_ENDS))


def ticket(key: Tuple[int, bytes], endpoint: str) -> str:
    """Who's sending (VAPID): the key the phone was shown when it said yes."""
    u = urlsplit(endpoint)
    part = lambda o: b64(json.dumps(o, separators=(",", ":")).encode())            # noqa: E731
    t = part({"typ": "JWT", "alg": "ES256"}) + "." + part({"aud": "https://" + u.netloc, "exp": int(time.time()) + 12 * 3600, "sub": APP})
    return "vapid t=%s.%s, k=%s" % (t, b64(sign(key[0], t.encode())), b64(key[1]))


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def send(key: Tuple[int, bytes], sub: dict, msg: dict) -> Tuple[int, str]:
    """(status, what it said). 201 is a yes."""
    if not allowed(sub["e"]):
        raise ValueError("not a push service")
    body = seal(json.dumps(msg, separators=(",", ":"), ensure_ascii=False).encode(), unb64(sub["p"]), unb64(sub["a"]))
    req = urllib.request.Request(sub["e"], data=body, method="POST", headers={
        "TTL": "3600", "Urgency": "high", "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "Authorization": ticket(key, sub["e"])})
    try:
        with urllib.request.build_opener(_Stay).open(req, timeout=20) as r:
            return r.status, ""
    except urllib.error.HTTPError as e:
        return e.code, e.read(300).decode("utf-8", "replace")


# ================================================================== the trial
# The panel's own dots, 128 x 32, made-up clubs (PNG).
PICS: Dict[str, str] = {
    "goal": (
        "iVBORw0KGgoAAAANSUhEUgAAAIAAAAAgAgMAAACnTJi2AAAADFBMVEX///8fb9AJIT4AAADip+ZRAAACPklEQVR42n3TsYsdVRQG8N/cucpDZtkxGLtA"
        "CsEQMHngloF3iwhpAmlWArYWQiohf8BLb2FjbC20yG6QdAkkxd2wrTBYiOWCFgFhM48MYSEzbyzmvdioFz7uuVzud77znXOLBw/tj/+D0CtssT74J+4V"
        "3v2hEIAHCWZxiWIf+7ewc4PQitr3jj5oRTvDR1qzeEs8uiHqmrhhuJDeR7HnOi4MSeHXiVrIas/v6rI61hrZXdSpU0vqieFSDXbA5cZs87pBII1fg7TH"
        "fLRKGteRRtIYEBoqigYsYVBtNSjExKkiJppeg4L1xo4w5d59MUnYGlObm8Ig2uPlI3EPXSshds6iNtEGika5+krR2G2lmXJrr4mmjsm1X84t6+R0ORjI"
        "XZ3kWtbLgYGn3epSVP5euXhRxbeNk7dVpFrZcu6majmXOlcMnyGNM0aBTpXp9lxRshQ4VmKAUEiuTqezojdrHCVDck9P7gUaT1TUsrhpYrkxsiVEyj+L"
        "hPIk3iRBZR21ZakV4d6PBSwvH2+kf3IcfvL6eX9IrDHdO1jVBlUHCosP76QsYCggD0XN3Kd6rDg++A4hjfNJ17Rl/bjJM6ziSNgMgGsZys7688mFaaAE"
        "fQWLpxVU33iGJxuSXhH4A7uPH71CeXqiNS/bvO2noD3LFqdfepHpb5dla1n9zGIc51UrRtaL8fXtd6wXo9/0/X27L79fjG/u54+vIsrupEO1nM+nQ7uH"
        "2V8Pcz6fslfPvlC/HZ5/WW8eIYzbD/Af+BusduV5ESq67gAAAABJRU5ErkJggg=="),
    "try": (
        "iVBORw0KGgoAAAANSUhEUgAAAIAAAAAgAgMAAACnTJi2AAAADFBMVEX///8eijwJKRIAAAAgeE4zAAAB10lEQVR42n2TMYsUMRiGn0nmYFhHdg49tVnY"
        "2sYRLBdMeYiWN4WVP0HhfsA0dv4IC4vzsLCycZWIWwrOWVx9sKWFWRyOVRJjkWRmCzEQhjwwD3m/fF/2+g1H/j9bWDLSvvEy21swUZbTvYeR5aQlTtg8"
        "uPnoF7PrTFZXD29FbMgx5AePT7KsWj1fHdLvm5m61wWOiP/fzTLA5eob9OrYqUGsqdBUXTjO6Fuc6IDAB0NcPW4OKLrBAMpDNMoOlKIAHblPhhrAW6CA"
        "GXIMF+Nq4P75RsFZSU9JKk8yTL3hXdsxJTOoIIyGEPe8gQugpoeOpYrcjCk6iQAdDmZwiBhXC2hRchPSwHbkcSkAV1FKKPXOHUJcoAzEW/B5KsNYyYI/"
        "FKEimtqNhtQNjhoHyOVvsPAp8sEwZwvA4m3IcpEMMS59SDh9j1HS/JSJ77xm+OcJBeitbZMhxiV0AP0rPlDysUl8NIQHdPtHczy3T4cUqQyKFgVs8mNq"
        "/yxPfOcOLWDAwXJsKEQaitKRhWpWGAuJDwYDwFpDLXe7VMS4uYRcyssFgDZ1mfgwWfYzWNtMTPXlGry4MxriYPhFW/mGK1/9+gd6vUx8nM0mfL43HCgu"
        "n6bREn54+X/vv4May7kOgMNoAAAAAElFTkSuQmCC"),
    "td": (
        "iVBORw0KGgoAAAANSUhEUgAAAIAAAAAgAgMAAACnTJi2AAAADFBMVEX////oWQxFGgMAAACT2xg1AAAB1UlEQVR42o2TMWgTURyHv/feRYO8ctehYyGC"
        "liJobuiY0NdaQZwc0lERXMRNcOhSjJtDQZeOQpYuXcyg4NDAS5rNUB6duhnIUlCOC3lDh1zOIc65/OFbP/j/+P3EsS09/7MAaYlYhKTgJJh8EUsYBNNF"
        "LGEISBchQbw9/bgPNHjQ5M5pC+QJb2Btt3UfJGsNIe4Fu61V13t3t9GpPzG2HJhL2RrzzBsryQTUs/JTdsrR3ip0I9Yz4T/tmc3+YYTEAJ7MGf8V53E8"
        "lu+hvu5cHbeNRKFyB0CfGOCyHBEoD4BFiumUF1ARASbsAKE/hBUQfIe/SPK2rqjUsJJRbdOCTkWlBoeZ5xAQzby2sKXVGbpPHntt0aAcJkWCj5tV7YRD"
        "v2JsEI6qdpiH/5OMsDeuswUmJoogzozrbPmMvjaZggCAINJj7O3jMXivCCLmT9BEmhyLIEaNMmGUBY2gRkisrGbeqBjO0QcWNJDEYIm5IZ6BZMrOgPDK"
        "JrMa9lE8CK+OCEfq7NzaQYqQENpJnnzYvuZ1Hv78PEmaozw5mH6rvaxNrkHtJ79+bHSPSrOLIbPul/RWb8is97u92R22Ny6GpSUaVTCMYkNeMIxiw7Rg"
        "GMWGtGAY/wC5SO7FZ3BdjwAAAABJRU5ErkJggg=="),
    "ft": (
        "iVBORw0KGgoAAAANSUhEUgAAAIAAAAAgBAMAAAAoDG0WAAAAHlBMVEX////18B6qqrCQkJUfb9AKJkjxEzfIEC5GBRAAAAAD2NuWAAABdklEQVR42rWV"
        "MW6DUAyGvyQgXsYeoEtv02Zh4RiV2OLR48vG2lyhC0vv0xtElSrlpahVBxL6CHlAUmGJwZax/9/vtzx7TAnbhuRAkvdkfEf0WZJDkfemRFSl58YpQ/bz"
        "7jnz+wjuvMBnO/mwWXcr+PkfDFMYsDn/tIkL5MfvlgJORBtnn09HIYLqbfW2KuNVSeYBsBanegKw9LEpxmFUsH8IyqwiTstRPY0axTpnVHsoGPWcZcGk"
        "M6AqY16hKrP2O1jlUATUKMZDEKeQAfE1ndVDcNrEqgOAZB36X6U7g5GvUA/ZdRG0KTirIY0qCmqc2rpAnJJCRko6rrkFMNgOgrM20ohhn5MXU+ogjPOk"
        "xJdrlOjUab3KIoIIgAiCOJHRFKwDLLbemOPeYFRvm4FRT3rjCjRSb4SHCw5xd0FL9mwuBhr4u1b/iDgbsTkWmvV7GLiNxqkV3wF3pFSLt22z8+sclBz7"
        "5YXgc/S0bUe+tsFLvrgQXPwCev51FKDCi/YAAAAASUVORK5CYII="),
}
# (seconds after joining, title, line, picture, how the page hands the picture to the phone)
ALERTS = [
    (20, "Kick-off: Harbour City v Ironbridge", "No picture with this one", "", ""),
    (50, "GOAL! Harbour City 1-0", "Okafor, 23 minutes", "goal", "data"),
    (80, "TRY! Fenwick 24-17", "Reid, 52 minutes", "try", "cache"),
    (10 * 60, "TOUCHDOWN! Comets 27-24", "1:02 left in the fourth", "td", "data"),
    (30 * 60, "GOAL! Harbour City 2-1", "Dubois, 90+3 minutes", "goal", "cache"),
    (60 * 60, "Full time: Harbour City 2, Ironbridge 1", "You're up to 2nd", "ft", "data"),
]
LOOK = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alerts trial</title><style>:root{color-scheme:dark}body{margin:0 auto;max-width:560px;padding:24px 16px;background:#000;color:#F4F4F2;font:16px/1.5 system-ui,sans-serif}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}p{color:#A9A9B1;margin:0 0 16px}a{display:block;padding:15px;border-radius:10px;background:#F4F4F2;color:#000;font-weight:700;text-align:center;text-decoration:none}
</style></head><body>%s</body></html>"""
START = "<h1>Phone alerts, a trial</h1><p>Six alerts from this Pi over an hour, to see how fast they arrive.</p><a href=\"%s\">Start</a>"
JOIN = """<h1 id="h">One moment</h1><p id="p">Telling the board where to send them.</p><script>
(async()=>{const say=(h,p)=>{document.getElementById('h').textContent=h;document.getElementById('p').textContent=p};
try{const s=location.hash.slice(1);history.replaceState(null,'','/join');let best=1e9,o=0;
for(let i=0;i<8;i++){const a=Date.now(),t=(await(await fetch('/time',{cache:'no-store'})).json()).t,z=Date.now();if(z-a<best){best=z-a;o=(a+z)/2-t}}
const r=await fetch('/join',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({s,o:Math.round(o)})}),j=await r.json();
if(!r.ok)throw new Error(j.error);say("You're on","Lock your phone now. The first alert comes in about 20 seconds, then two more. Then leave it locked: the others come 10, 30 and 60 minutes from now.")}
catch(e){say("That didn't work",e.message||String(e))}})()</script>"""


def my_address() -> str:
    """This computer's own address on the home network. Nothing is sent: it only asks which way out it would take."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]
    finally:
        s.close()


def read_join(body: dict) -> dict:
    """What the phone brought: where its alerts go, its keys, and how far its clock is from ours. ValueError if it's wrong."""
    s = json.loads(unb64(body.get("s") or ""))
    sub = {"e": str(s["e"]), "p": str(s["p"]), "a": str(s["a"]), "o": int(body.get("o") or 0)}
    if len(sub["e"]) > 1024 or not allowed(sub["e"]):
        raise ValueError("That isn't a push service this trial knows: %s" % (urlsplit(sub["e"]).hostname or "none"))
    unpack(unb64(sub["p"]))
    if len(unb64(sub["a"])) != 16:
        raise ValueError("The phone's keys don't look right")
    return sub


def server(ip: str, port: int, key: Tuple[int, bytes], joined: dict) -> HTTPServer:
    class H(BaseHTTPRequestHandler):
        timeout = 15

        def _say(self, code: int, body: bytes, kind: str = "text/html; charset=utf-8") -> None:
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.split("?")[0]
            if path == "/":
                link = "%s#b=http://%s:%d&amp;k=%s" % (APP, ip, port, b64(key[1]))
                self._say(200, LOOK.replace("%s", START % link).encode())
            elif path == "/join":
                self._say(200, LOOK.replace("%s", JOIN).encode())
            elif path == "/time":
                self._say(200, json.dumps({"t": time.time() * 1000}).encode(), "application/json")
            else:
                self._say(404, b"")

        def do_POST(self) -> None:
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if self.path != "/join" or not 0 < n <= 4096 or "json" not in (self.headers.get("Content-Type") or ""):
                    raise ValueError("That's not from the page")
                joined.update(read_join(json.loads(self.rfile.read(n))))
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                self._say(400, json.dumps({"error": str(e) or "It couldn't be read"}).encode(), "application/json")
                return
            self._say(200, b'{"ok": true}', "application/json")
            threading.Thread(target=self.server.shutdown, daemon=True).start()

        def log_message(self, *a) -> None:
            pass

    return HTTPServer((ip, port), H)


def note(line: str) -> None:
    print(time.strftime("%H:%M:%S  ") + line, flush=True)


def run(key: Tuple[int, bytes], sub: dict, alerts=ALERTS) -> None:
    t0 = time.monotonic()
    for n, (after, title, line, pic, how) in enumerate(alerts, 1):
        time.sleep(max(0.0, t0 + after - time.monotonic()))
        msg = {"n": n, "t": round(time.time() * 1000), "o": sub["o"], "h": title, "b": line}
        if pic:
            msg.update(p=PICS[pic], how=how)
        a = time.monotonic()
        for go in (1, 2, 3):
            try:
                code, said = send(key, sub, msg)
            except OSError as e:
                code, said = 0, str(e)
            if code and code != 429 and code < 500:
                break
            time.sleep(5 * go)
        note("No. %d  %s  %s in %.1f s%s" % (n, title, "sent" if code in (200, 201, 202) else "NOT SENT (%s)" % code, time.monotonic() - a, "  " + said if said else ""))
        if code in (404, 410):
            note("The phone has turned its alerts off. Stopping.")
            return
    note("Finished.")


def main() -> int:
    if hasattr(os, "nice"):
        os.nice(19)                                  # the scoreboard always comes first
    ip = my_address()
    if not ipaddress.ip_address(ip).is_private:
        print("This only works on a home network.")
        return 1
    a = time.monotonic()
    key, joined = new_key(), {}                      # type: ignore[var-annotated]
    print("\nPhone alerts, a trial. (The key took %.1f s to make.)" % (time.monotonic() - a))
    try:
        srv = server(ip, PORT, key, joined)
    except OSError as e:
        print("Port %d is in use: %s" % (PORT, e))
        return 1
    print("\nOn your Android phone, on the same Wi-Fi, open Chrome and go to:\n\n    %s:%d\n\nWaiting for it (20 minutes at most)..." % (ip, PORT), flush=True)
    stop = threading.Timer(WAIT, srv.shutdown)
    stop.daemon = True
    stop.start()
    srv.serve_forever(poll_interval=0.5)
    stop.cancel()
    srv.server_close()
    if not joined:
        print("No phone came. Run it again when you're ready.")
        return 1
    print("\nGot your phone. The alerts go out over the next hour, and you can close this window.\nWhat happened is written to %s\n" % LOG, flush=True)
    if hasattr(os, "fork"):                          # carry on when the window's closed
        if os.fork():
            return 0
        os.setsid()
        out = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        nothing = os.open(os.devnull, os.O_RDONLY)
        for fd, to in ((nothing, 0), (out, 1), (out, 2)):
            os.dup2(fd, to)
    note("A phone joined, through %s. Its clock is %d ms from ours." % (urlsplit(joined["e"]).hostname, joined["o"]))
    run(key, joined)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
