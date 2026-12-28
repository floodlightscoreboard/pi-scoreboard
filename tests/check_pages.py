#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Syntax-check the JavaScript in every control-page screen (needs node).

    python3 tests/check_pages.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re  # noqa: E402

from scoreboard import guide, settings_page, setup_page, web, web_pages  # noqa: E402

PAGES = {"board": web.PAGE, "settings": settings_page.SETTINGS_PAGE, "setup": setup_page.SETUP_PAGE, "guide": guide.page(),
         "guide download": guide.page(standalone=True)}
PAGES.update({n.lower(): getattr(web_pages, n) for n in dir(web_pages) if n.endswith("_PAGE")})
from scoreboard import health_page, premium  # noqa: E402
if premium.installed():                                         # the Almanac's page is the pack's
    from scoreboard import almanac_page  # noqa: E402
    PAGES["almanac"] = almanac_page.ALMANAC_PAGE
    if premium.module("games_page") is not None:                # and how you saw each game, and What if?
        from scoreboard import games_page, whatif_page  # noqa: E402
        PAGES["games"], PAGES["whatif"] = games_page.GAMES_PAGE, whatif_page.WHATIF_PAGE
PAGES["health"] = health_page.HEALTH_PAGE
from scoreboard import welcome_page  # noqa: E402
PAGES["welcome"] = welcome_page.WELCOME_PAGE
from scoreboard import bins_page  # noqa: E402
PAGES["bins"] = bins_page.BINS_PAGE
from scoreboard import quiz_page  # noqa: E402
PAGES["quiz"] = quiz_page.QUIZ_PAGE
from scoreboard import play_page  # noqa: E402
PAGES["play"], PAGES["guest's play"] = play_page.PLAY_PAGE, play_page.GUEST_PAGE
from scoreboard import wifi_page  # noqa: E402
PAGES["wifi"], PAGES["the hotspot's"], PAGES["away from home"] = wifi_page.WIFI_PAGE, wifi_page.JOIN_PAGE, wifi_page.AWAY_PAGE


def check_guide():
    """Every setting has an explanation, and every link inside the guide goes somewhere."""
    bad = 0
    gaps = guide.missing()
    if gaps:
        print("guide: no explanation for", ", ".join(gaps))
        bad += 1
    h = guide.page()
    broken = set(re.findall(r'href="#([^"]+)"', h)) - set(re.findall(r'id="([^"]+)"', h))
    if broken:
        print("guide: broken links", sorted(broken))
        bad += 1
    print("guide contents", "ok" if not bad else "ERROR")
    return bad


def check_ids():
    """No id used twice on a page: getElementById finds the first, so a second element with the same id
    never gets its handler. Health's "Check for updates" button shared its id with the "Checked 3 s ago"
    line above it, and did nothing from 18 to 22 Nov 2026."""
    bad = 0
    for name, html in PAGES.items():
        markup = re.sub(r"<script>.*?</script>", "", html, flags=re.S)
        ids = re.findall(r'\bid="([^"]+)"', markup)
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            print("%s: ids used more than once: %s" % (name, ", ".join(dup)))
            bad += 1
    print("ids once each", "ok" if not bad else "ERROR")
    return bad


def main():
    if check_guide() or check_ids():
        return 1
    if not shutil.which("node"):
        print("node not installed - skipped")
        return 0
    bad = 0
    for name, html in PAGES.items():
        js = "\n;\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))     # every script on the page
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
        os.unlink(f.name)
        print(name, "ok" if r.returncode == 0 else "ERROR\n" + r.stderr)
        bad += r.returncode != 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
