#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The GitHub release notes for a version, from What's new (scoreboard/whatsnew.py): the same words
owners see on Home after updating. Every version since the one before is included, so a release that
follows several unreleased builds lists all of them.

    python3 tools/release_notes.py 2026.11.18.1 [previous-release-version]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scoreboard.release import parse_version  # noqa: E402
from scoreboard.whatsnew import NOTES  # noqa: E402


def notes(version: str, since: str = "") -> str:
    top, low = parse_version(version), parse_version(since) if since else None
    out = []
    for v, title, lines in NOTES:
        k = parse_version(v)
        if k > top or (low is not None and k <= low) or (low is None and k != top):
            continue
        out.append("### %s: %s\n" % (v, title))
        out += ["- " + ln for ln in lines]
        out.append("")
    if not out:
        out = ["Fixes and improvements."]
    out += ["", "**Install or update:** `sudo scoreboard update` on the Pi, or Health › Updates › "
            "**Check for updates** on the control page. New board: see the README."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.write(notes(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
