#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The trial of phone alerts (tools/alert_trial.py): the encryption against the standards' own examples, what a phone
hands over, and one alert from joining to sending with a pretend push service. Nothing leaves this computer.

    python3 tests/webpush_test.py
"""
import importlib.util
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("alert_trial", os.path.join(ROOT, "tools", "alert_trial.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
FAILED = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILED.append(what)


def refuses(fn, *a):
    try:
        fn(*a)
    except (ValueError, KeyError, TypeError):
        return True
    return False


# ------------------------------------------------------------ the parts
check("AES-128 (FIPS 197, appendix C.1)", T._block(T._round_keys(bytes(range(16))), bytes(17 * i for i in range(16))).hex() == "69c4e0d86a7b0430d8cdb78070b4c55a")
check("AES-GCM (NIST test case 2)", T.gcm(bytes(16), bytes(12), bytes(16)).hex() == "0388dace60b6a392f328c2b971b2fe78" + "ab6e47d42cec13bdf53a67b21257bddf")
check("P-256: twice the base point", T.times(2, T.G)[0] == 0x7CF27B188D034F7E8A52380304B51AC3C08969E277F21B35A60B48FC47669978)
check("...N - 1 times it is its mirror", T.times(T.N - 1, T.G) == (T.G[0], T.P - T.G[1]))
d, pub = T.new_key()
sig = T.sign(d, b"hello")
check("a signature checks out", T.signed_by(T.unpack(pub), b"hello", sig))
check("...and not for other words, or by another key", not T.signed_by(T.unpack(pub), b"hullo", sig) and not T.signed_by(T.unpack(T.new_key()[1]), b"hello", sig))
check("a key that isn't on the curve is refused", refuses(T.unpack, pub[:-1] + bytes([pub[-1] ^ 1])) and refuses(T.unpack, b"\4" * 64))

# ------------------------------------------------------------ RFC 8291, appendix A: the same bytes
AS = (int.from_bytes(T.unb64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"),
      T.unb64("BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8"))
UA, AUTH = T.unb64("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"), T.unb64("BTBZMqHH6r4Tts7J_aSIgg")
got = T.seal(b"When I grow up, I want to be a watermelon", UA, AUTH, AS, T.unb64("DGv6ra1nlYgDCS1FRnbzlw"))
check("RFC 8291's own example: the header", got[:86] == T.unb64("DGv6ra1nlYgDCS1FRnbzlw") + b"\0\0\x10\0" + bytes([65]) + AS[1])
check("...and the sealed text", T.b64(got[86:]) == "8pfeW0KbunFT06SuDKoJH9Ql87S1QUrdirN6GcG7sFz1y1sqLgVi1VhjVkHsUoEsbI_0LpXMuGvnzQ")
check("a full-size alert goes in, one byte more doesn't", len(T.seal(b"x" * T.MOST, UA, AUTH)) == 4096 and refuses(T.seal, b"x" * (T.MOST + 1), UA, AUTH))

# ------------------------------------------------------------ where it will send
good = ["https://fcm.googleapis.com/fcm/send/abc", "https://updates.push.services.mozilla.com/wpush/v2/abc", "https://web.push.apple.com/abc", "https://wns2-ln2p.notify.windows.com/w/?token=1"]
bad = ["http://fcm.googleapis.com/fcm/send/abc", "https://example.com/", "https://fcm.googleapis.com.example.com/", "https://127.0.0.1/", "https://fcm.googleapis.com:8443/",
       "https://me@fcm.googleapis.com/", "file:///etc/passwd", "", "https://evilnotify.windows.com.example.org/", "https://fcm.googleapis.com:x/"]
check("only to the push services browsers use", all(map(T.allowed, good)) and not any(map(T.allowed, bad)))
sub = {"e": good[0], "p": T.b64(UA), "a": T.b64(AUTH)}
brought = lambda **k: {"s": T.b64(json.dumps(dict(sub, **k)).encode()), "o": 40}  # noqa: E731
check("what a phone brings is read", T.read_join(brought()) == dict(sub, o=40))
check("...and refused when it's wrong", all(refuses(T.read_join, x) for x in (brought(e=bad[1]), brought(p="AAAA"), brought(a="AAAA"), {}, {"s": "!!"}, {"s": T.b64(b"[]")})))
t = T.ticket((d, pub), good[0])
m = re.fullmatch(r"vapid t=([\w-]+)\.([\w-]+)\.([\w-]+), k=([\w-]+)", t)
claims = json.loads(T.unb64(m[2]))
check("the ticket names the service, runs out within a day, and is signed", claims["aud"] == "https://fcm.googleapis.com" and 0 < claims["exp"] - time.time() <= 86400
      and T.signed_by(T.unpack(T.unb64(m[4])), ("%s.%s" % (m[1], m[2])).encode(), T.unb64(m[3])))
sizes = [len(json.dumps({"n": 1, "t": 1798740000000, "o": -12345, "h": h, "b": b, **({"p": T.PICS[p], "how": how} if p else {})}).encode()) for _, h, b, p, how in T.ALERTS]
check("every alert fits, picture and all: %s bytes" % sizes, max(sizes) < T.MOST)

# ------------------------------------------------------------ joining, over a real connection
joined = {}
srv = T.server("127.0.0.1", 0, (d, pub), joined)
port = srv.server_address[1]
th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
th.start()


def ask(path, body=None, kind="application/json"):
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=body, headers={"Content-Type": kind} if body is not None else {})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=5) as a:
            return a.status, a.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


page = ask("/")[1]
check("the first page links to ours, with the key and the way back", T.APP + "#b=http://127.0.0.1" in page and T.b64(pub) in page)
check("the page it comes back to", "One moment" in ask("/join")[1] and abs(json.loads(ask("/time")[1])["t"] / 1000 - time.time()) < 2)
check("a stranger's address is turned away, and it goes on waiting", ask("/join", json.dumps(brought(e=bad[1])).encode())[0] == 400 and not joined)
check("...so is a form from another site, and anything too long", ask("/join", b"{}", "text/plain")[0] == 400 and ask("/join", b"x" * 5000)[0] == 400)
check("a phone joins, and the door shuts", ask("/join", json.dumps(brought()).encode())[0] == 200 and joined == dict(sub, o=40) and (th.join(3), not th.is_alive())[1])
srv.server_close()

# ------------------------------------------------------------ sending, with a pretend service
sent, answers = [], [(201, ""), (503, "busy"), (201, ""), (410, "gone"), (201, "")]
real, nap, T.note = T.send, T.time.sleep, lambda line: sent.append(line)
T.send = lambda key, sub_, msg: (sent.append(msg), answers.pop(0))[1]
T.time.sleep = lambda s: None
try:
    T.run((d, pub), joined, [(0, "One", "a", "", ""), (0, "Two", "b", "goal", "data"), (0, "Three", "c", "", ""), (0, "Four", "d", "", "")])
finally:
    T.send, T.time.sleep = real, nap
msgs = [x for x in sent if isinstance(x, dict)]
check("a busy service is asked again; a phone that's turned them off ends it", [x["h"] for x in msgs] == ["One", "Two", "Two", "Three"] and "turned its alerts off" in sent[-1])
check("...with the time it left and the picture", all(abs(x["t"] / 1000 - time.time()) < 60 and x["o"] == 40 for x in msgs) and msgs[1]["p"] == T.PICS["goal"])
check("send itself refuses anywhere else", refuses(T.send, (d, pub), dict(joined, e=bad[1]), {}))

# ------------------------------------------------------------ the page
app = os.path.join(ROOT, "docs", "app")
html, sw = open(os.path.join(app, "index.html"), encoding="utf-8").read(), open(os.path.join(app, "sw.js"), encoding="utf-8").read()
man = json.load(open(os.path.join(app, "app.webmanifest"), encoding="utf-8"))
check("everything the page names is there", all(os.path.exists(os.path.join(app, n)) for n in
      [i["src"] for i in man["icons"]] + ["sw.js", "font.woff2", "app.webmanifest"] + re.findall(r"'((?:icon|badge)-\d+\.png)'", sw)))
check("it loads nothing from anywhere else", not re.search(r"(?:src|href)=[\"']https?:|fetch\(", html))
home = re.search(r"const HOME = /(.+)/;", html)[1].replace("\\/", "/")
ok_ = ["http://192.168.1.50:8099", "http://10.0.0.7:80", "http://172.20.1.2:8099"]
no_ = ["https://example.com", "http://example.com:80", "http://8.8.8.8:80", "http://172.40.0.1:80", "http://192.168.1.50:8099@example.com", "http://192.168.1.50:8099/x", "javascript:alert(1)"]
check("the phone is only ever sent back to a home address", all(re.search(home, x) for x in ok_) and not any(re.search(home, x) for x in no_))

print("\n%s" % ("all good" if not FAILED else "%d FAILED" % len(FAILED)))
sys.exit(1 if FAILED else 0)
