#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The set-up card (30 Nov 2026): until Setup is finished, a new board shows a QR code and its address
to open on a phone, instead of the starter boards; after Finish, the boards. The QR code is decoded
from a picture of the LED dots when OpenCV is here, and the control page answers its /SETUP."""
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from scoreboard import design, setupcard  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


def led(img, k=8, gap=2):
    big = img.convert("RGB").resize((img.width * k, img.height * k), Image.NEAREST)
    m = Image.new("L", big.size, 0)
    d = ImageDraw.Draw(m)
    for y in range(img.height):
        for x in range(img.width):
            d.ellipse([x * k, y * k, x * k + k - gap, y * k + k - gap], fill=255)
    out = Image.new("RGB", big.size, (12, 12, 14))
    out.paste(big, (0, 0), m)
    return out


def decode(img):
    """What a phone's camera would read from the panel (None without OpenCV)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    det = cv2.QRCodeDetector()
    for blur in (2, 3):
        for shrink in (1, 2):
            pic = led(img).filter(ImageFilter.GaussianBlur(blur))
            pic = pic.resize((pic.width // shrink, pic.height // shrink))
            data, _, _ = det.detectAndDecode(cv2.cvtColor(np.array(pic), cv2.COLOR_RGB2BGR))
            if data:
                return data
    return ""


design.set_style("floodlight")
check("needed only while Setup isn't finished (setupDone: false)",
      setupcard.needed({"setupDone": False}) and not setupcard.needed({"setupDone": True}) and not setupcard.needed({}))

for W in (128, 64):
    for port in (80, 8080):
        fr = [img for img, _ in setupcard.SetupCard("192.168.1.20", port).frames(W, 32)]
        check("%dx32, port %d: two pages, the QR code and the address big" % (W, port),
              len(fr) == 2 and all(im.size == (W, 32) and im.getbbox() for im in fr))
        got = decode(fr[0])
        want = "HTTP://192.168.1.20%s/SETUP" % ("" if port == 80 else ":8080")
        if got is None:
            print("     (OpenCV isn't here: the QR code wasn't decoded)")
        else:
            check("...a phone reads the QR code from the LED dots: %r" % got, got.upper() == want)
fr = [img for img, _ in setupcard.SetupCard(None).frames(128, 32)]
check("no address yet: one page, CONNECTING TO WI-FI", len(fr) == 1 and fr[0].getbbox())

# the board: the card instead of the starter boards until Setup is finished
from scoreboard.app import App  # noqa: E402
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("setupDone: false\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "boards:\n  - {type: clock}\n  - {type: text, text: Hello}\n" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
played = []
app.play = lambda scenes, transition=False, why=None: played.append((why or ("?",))[0])
app._pass()
check("a new board shows the set-up card, not the starter boards: %s" % played, played == ["setup"])
app.cfg["setupDone"] = True
played.clear()
app._setup_card()
check("once Setup is finished, no card", not played and not app._setup_card())

# the control page answers the QR code's /SETUP
from scoreboard import web  # noqa: E402
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=2)
        break
    except Exception:
        time.sleep(0.1)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


try:
    urllib.request.build_opener(NoRedirect).open("http://127.0.0.1:%d/SETUP" % port, timeout=5)
    where = None
except urllib.error.HTTPError as e:
    where = (e.code, e.headers.get("Location"))
check("/SETUP (the QR code's capitals) goes to the Setup page: %s" % (where,), where == (302, "/setup"))
page = urllib.request.urlopen("http://127.0.0.1:%d/SETUP" % port, timeout=5).read().decode()
check("...and a phone following it lands on Setup", "Setup" in page)

print("\n" + ("All good" if not bad else "%d FAILED" % len(bad)))
sys.exit(1 if bad else 0)
