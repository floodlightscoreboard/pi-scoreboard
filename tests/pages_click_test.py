#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The control page in a real (headless) browser: every main page loads without a script error, and
the main buttons do something. Health's Check for updates was dead for four days (18-22 Nov 2026)
because two parts of the page shared one name, and no test pressed it.

    python3 tests/pages_click_test.py

Needs Playwright and Chrome or Chromium; without them it says so and passes (the Pi has neither).
"""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("skipped: Playwright isn't installed (pip install playwright)")
    sys.exit(0)
CHROME = next((p for p in (os.environ.get("CHROME"), shutil.which("google-chrome"), shutil.which("chromium"),
                           shutil.which("chromium-browser")) if p), None)
if not CHROME:
    print("skipped: no Chrome or Chromium on this computer")
    sys.exit(0)

import logging  # noqa: E402
logging.disable(logging.CRITICAL)
from scoreboard import release, web  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp(prefix="sbclick_")
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("""timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
webUI: {enabled: false}
watchdog: false
almanac: {catchUpDays: 0}
boards:
  - {type: clock}
  - {type: text, text: "Hello|there", style: static}
""" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None                # offline
app.ctx.recorder.enabled = False
CHECKED = []


def fake_check(cfg=None, want=None, pack=False, board_version=None, **k):
    CHECKED.append(pack)
    v = "2026.1.1.1"
    return {"repo": "example/board", "channel": "stable", "installed": v, "latest": v, "newer": False,
            "beta": False, "notes": "", "page": None, "release": None, "pack": pack}


release.check = fake_check
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.1)
BASE = "http://127.0.0.1:%d" % port


def SHOT(pg, name):
    """SHOTS=/some/folder saves a picture of the page, to look at."""
    if os.environ.get("SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"), full_page=True)


def status():
    with urllib.request.urlopen(BASE + "/api/status", timeout=5) as r:
        return json.load(r)


PAGES = ["/", "/health", "/setup", "/settings", "/guide", "/welcome", "/crests", "/colours", "/bins", "/quiz", "/play", "/oncall", "/scenes", "/wifi"]
from scoreboard import premium as _premium  # noqa: E402
if _premium.module("collection_page") is not None:
    PAGES.append("/collection")
if _premium.module("games_page") is not None:
    PAGES += ["/games", "/whatif"]
if _premium.installed():
    PAGES.append("/show")
from scoreboard import panelcode  # noqa: E402
panelcode.secrets.randbelow = lambda n: 402917      # (Setup, opened below, already puts a code up)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for path in PAGES:
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
        pg.goto(BASE + path)
        pg.wait_for_timeout(1500)
        wide = pg.evaluate("document.documentElement.scrollWidth")
        check("%-9s loads with no script error%s, no sideways scroll on a phone (%d px)"
              % (path, "" if not errs else " - " + "; ".join(errs)[:200], wide), not errs and wide <= 390)
        pg.close()

    # The code on the board (panelcode.py), on a phone the board doesn't know: a backup asks for it, once
    ctx_ = browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
    pg = ctx_.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "/health#backup")
    pg.wait_for_selector("#bkdl", state="visible")
    pg.click("#bkdl")
    pg.wait_for_selector("#codes[open]")
    pg.wait_for_function("document.activeElement.id === 'coden'")
    box = pg.locator("#codes").bounding_box()
    check("the sheet for the code opens on a phone, inside the screen (%d px wide)" % box["width"], box["x"] >= 8 and box["x"] + box["width"] <= 382
          and box["y"] >= 0 and box["y"] + box["height"] <= 844 and app.display._over is not None)
    SHOT(pg, "code")
    pg.type("#coden", "111 111")
    pg.wait_for_function("document.getElementById('codem').className === 'no'", timeout=5000)
    check("...a wrong code says so: %r" % pg.inner_text("#codem"), "not the code" in pg.inner_text("#codem") and pg.input_value("#coden") == "")
    SHOT(pg, "code_wrong")
    with pg.expect_download(timeout=10000) as dl:
        pg.type("#coden", "402917")
    check("...the right one, with no button to press, and the backup downloads (%s)" % dl.value.suggested_filename,
          dl.value.suggested_filename.startswith("scoreboard-backup-") and not pg.locator("#codes[open]").count() and app.display._over is None)
    with pg.expect_download(timeout=10000) as dl:
        pg.click("#bkdl")
    check("...and straight away the next time", dl.value.suggested_filename.startswith("scoreboard-backup-") and not errs)
    ctx_.close()
    ctx_ = browser.new_context(viewport={"width": 390, "height": 844})
    pg = ctx_.new_page()
    pg.goto(BASE + "/health#updates")
    pg.wait_for_timeout(500)
    pg.set_input_files("#file", {"name": "mine.zip", "mimeType": "application/zip", "buffer": b"not a zip"})
    pg.click("#go")
    pg.wait_for_selector("#codes[open]")
    pg.click("#codex")
    pg.wait_for_timeout(400)
    check("Cancel: nothing sent, and the button still works", pg.inner_text("#busy") == "" and pg.is_enabled("#go") and not pg.locator("#codes[open]").count())
    ctx_.close()

    # Health: Check for updates answers
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    pg.goto(BASE + "/health#updates")
    pg.wait_for_timeout(1000)
    pg.click("button#chk")
    pg.wait_for_function("document.getElementById('chks').textContent.length > 0", timeout=5000)
    pg.wait_for_function("!document.getElementById('chks').textContent.startsWith('Checking')", timeout=10000)
    text = pg.inner_text("#chks")
    check("Health: Check for updates asks the board and shows the answer (%r)" % text[:60],
          CHECKED and "latest" in text.lower())
    pg.close()

    # Home: Next, Spoiler mode and Screen off reach the board
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    pg.goto(BASE + "/")
    pg.wait_for_timeout(2500)
    app.skip = False
    pg.click("#knext")
    pg.wait_for_timeout(800)
    check("Home: Next moves the board on", app.skip)
    pg.click("#kspoil")
    pg.wait_for_timeout(1200)
    check("Home: Spoiler mode switches on", app.ctx.spoiler())
    pg.click("#kpower")
    pg.wait_for_timeout(1200)
    check("Home: Screen off turns the panel off", not status().get("screen", True))
    pg.close()

    # Setup › Match day: the groups open, a switch moves the count, and (Premium) one tap sets the lot
    app.screen_override = True
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "/settings#match")
    pg.wait_for_selector("a[href='#match/during']")
    pg.click("a[href='#match/during']")
    pg.wait_for_selector("[data-show='matchDay.liveCard']")
    count = lambda: pg.inner_text("#gbody .note >> nth=0")  # noqa: E731
    before = count()
    pg.click("[data-show='matchDay.liveCard'] .sw")
    pg.wait_for_timeout(1500)
    check("Setup: a switch in its group saves, and the count follows (%s -> %s)" % (before[:10], count()[:10]),
          "liveCard: false" in open(cfg).read() and count() != before and not errs)
    pg.click("[data-show='matchDay.crowdCard'] .showme") if pg.locator("[data-show='matchDay.crowdCard']").count() else \
        pg.click("[data-show='matchDay.subsBoard'] .showme")
    pg.wait_for_timeout(1200)
    check("Setup: Show me asks the board for it", "made-up teams" in str((app._message or [""])[0]) and
          pg.locator(".nowp canvas").count() == 1)
    app._message = None
    pg.click("#back")
    pg.wait_for_selector("a[href='#match/before']")
    check("Setup: back to the groups", pg.inner_text("#gname") == "Match day and alerts" and not errs)
    if _premium.installed():
        pg.click(".seg2.three button >> nth=1")
        pg.wait_for_selector("#toast.show")
        check("Setup: Recommended in one tap, with Undo (%s)" % pg.inner_text(".count")[:20],
              "33 of 41" in pg.inner_text(".count") and "Undo" in pg.inner_text("#toast"))
        pg.click("#toast button")
        pg.wait_for_function("document.querySelector('.count').textContent.startsWith('0 of 41')", timeout=5000)
        check("Setup: ...and undone", "tifo: true" not in open(cfg).read() and not errs)
        # Timing: share the panel or all match day, on two buttons (release 2)
        pg.click("a[href='#match/timing']")
        pg.wait_for_selector("text=All match day")
        SHOT(pg, "timing")
        pg.click("text=All match day")
        pg.wait_for_timeout(1500)
        check("Setup: All match day is one tap", "sharePanel: all" in open(cfg).read() and not errs)
    else:
        check("Setup: no levels without the pack", pg.locator(".seg2.three").count() == 0)
    pg.close()

    # Home: match day, in order (release 2): the chapters and their times, and Show now
    if _premium.installed():
        from datetime import timedelta
        from scoreboard import showcase
        from scoreboard.matchday import Fixture
        w, md = showcase._world(), app.ctx.matchday
        ko = app.ctx.clock.now() + timedelta(minutes=48)
        g = showcase._game("mdo", w["teams"][0], w["teams"][1], "0", "0", ko, state="pre", start=ko)
        md._candidates, md._cache = (lambda: [Fixture(g, "epl", w["foot"], g.home.name, None)]), (-1e9, None)
        app.ctx.espn.summary = lambda *a, **k: {}
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/")
        pg.wait_for_selector("#mdol .fr", timeout=15000)
        SHOT(pg, "home")
        names = pg.locator("#mdol .fr b").all_inner_texts()
        check("Home: match day in order (%s)" % ", ".join(names), names[:2] == ["The build-up", "Team news"]
              and "Kick-off" in names and "ON NOW" in pg.inner_text("#mdol") and not errs)
        check("Home: ...no sideways scroll", pg.evaluate("document.documentElement.scrollWidth") <= 390)
        asked = []
        app.show_match_day = lambda what: asked.append(what) or True
        pg.click("#mdol .sh[data-id=five]")
        pg.wait_for_timeout(900)
        check("Home: Show now asks for that chapter", asked == ["five"] and not errs)
        pg.close()
        md._candidates, md._cache = (lambda: []), (-1e9, None)

    # Home › Bins: add a bin, save, and the next collections follow from its date (W59)
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    pg.goto(BASE + "/bins")
    pg.wait_for_timeout(1200)
    pg.click("text=+ Add a bin")
    pg.fill("[data-k=name]", "Recycling")
    pg.select_option("[data-k=every]", "2")
    import datetime as _dt
    d1 = _dt.date.today() + _dt.timedelta(days=3)
    d2 = d1 + _dt.timedelta(days=14)
    pg.fill("[data-k=next]", d1.isoformat())
    pg.click("button.go")
    pg.wait_for_function("document.getElementById('msg').textContent.length > 0", timeout=5000)
    saved = open(cfg).read()
    check("Bins: Save writes the bin to config.yaml (%s)" % pg.inner_text("#msg"),
          "Recycling" in saved and d1.isoformat() in saved)
    check("Bins: the next collections are listed, a fortnight apart",
          "%d %s" % (d1.day, d1.strftime("%b")) in pg.inner_text("#next") and
          "%d %s" % (d2.day, d2.strftime("%b")) in pg.inner_text("#next"))
    pg.fill("[data-k=name]", "<b>")
    pg.click("button.go")
    pg.wait_for_timeout(800)
    check("Bins: a bad name is refused, nothing written", "<b>" not in open(cfg).read()
          and "letters" in pg.inner_text("#msg"))
    pg.close()

    # Home: the kicking competition's buttons (W83): each tap counts once, and a refresh doesn't put the old count back
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace as NS
    from scoreboard import home, premium
    from scoreboard.espn import Game, Team
    from scoreboard.leagues import LEAGUES
    side = lambda i, n: Team(id=i, abbr=n[:3].upper(), name=n, short_name=n, color="1f6fd0", score="27")   # noqa: E731
    g = Game(id="k1", start=datetime.now(timezone.utc) - timedelta(minutes=115), state="in", detail="100'", clock="100'",
             period=4, home=side("1", "Harbour"), away=side("2", "Ironbridge"), note="Final")
    lg = LEAGUES["prem"]
    home.live_games = lambda a: [(g, "prem", lg, None)]
    app.ctx.matchday.current = lambda *a, **k: ("live", NS(game=g, lg=lg, key="prem", team="Harbour"))
    app.ctx.matchday.road = True
    app.ctx.spoiler = lambda: False                         # (switched on above)
    home.clear_cache()
    pg = browser.new_page(viewport={"width": 390, "height": 844})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "/")
    pg.wait_for_timeout(2000)
    if premium.module("extratime") is None:
        check("Home: no kick buttons without the pack", not pg.is_visible("#kicks"))
    else:
        rows = pg.locator("#kicks .krow")
        for i, word in ((0, "Good"), (1, "Missed"), (0, "Good")):
            rows.nth(i).get_by_text(word).click()
            pg.wait_for_timeout(500)
        seen = set()
        for _ in range(6):
            pg.evaluate("loadHome()")
            pg.wait_for_timeout(300)
            seen.add((rows.nth(0).locator("b").inner_text(), rows.nth(1).locator("b").inner_text()))
        check("Home: the kicks are tapped in, and stay through a refresh (%s)" % sorted(seen), seen == {("HAR 2", "IRO 0")} and not errs)
        pg.get_by_text("Undo the last kick").click()
        pg.wait_for_timeout(600)
        check("Home: ...and the last taken back", rows.nth(0).locator("b").inner_text() == "HAR 1")
    pg.close()

    # Home › Collection (W89-W91): a test celebration's clip opens, and can be removed
    if premium.module("scrapbook") is not None:
        from PIL import Image
        app.ctx.matchday.current = lambda *a, **k: None
        home.live_games = lambda a: []
        book = app.ctx.scrapbook
        book.on = True
        ev = NS(kind="score", what="TRY", left=side("1", "Harbour"), right=side("2", "Ironbridge"), lscore="24", rscore="17", key=(),
                fav_left=True, scorer_left=True, league="prem", scorer="Joe Marlow", minute="52'")
        mid = book.keep(ev, [(Image.new("RGB", (128, 32), (i * 9, 0, 0)), 0.1) for i in range(20)], wait=True)
        home.clear_cache()
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        pg.goto(BASE + "/")
        pg.wait_for_selector("#shareb:not([hidden])", timeout=8000)
        check("Home: Share this try, after a celebration", pg.inner_text("#shareb b") == "Share this try")
        pg.click("#shareb")
        pg.wait_for_selector("img.gif", timeout=8000)
        pg.wait_for_function("document.querySelector('img.gif').naturalWidth > 0", timeout=15000)
        check("Collection: it opens on the clip, a real picture", pg.evaluate("document.querySelector('img.gif').naturalWidth") == 792 and not errs)
        pg.locator(".mo .rm").first.click()
        pg.wait_for_timeout(1200)
        check("Collection: Remove takes it out", book.get(mid) is None and pg.locator(".mo img").count() == 0 and not errs)
        pg.close()
    browser.close()

app.stopping = True
print("\nAll good." if good else "\nSOMETHING FAILED.")
sys.exit(0 if good else 1)
