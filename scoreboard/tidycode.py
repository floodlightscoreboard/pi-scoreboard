# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Old code left behind by updates, taken out at start-up.

An update copies the new version's files over the old ones (updater.py), so a module the new version no
longer has - one moved into the premium pack, say - stayed on the Pi. Python then found that old copy
before the pack's own and ran it: on a board updated across the free/premium split (2026.11.18.2) the
half-time stats card asked for something cards.py no longer has, and the Programme's "Coming up" failed
to draw (22 Nov 2026).

Each package lists its code in CODEFILES (tools/make_package.py). At start-up, before anything else is
loaded, any .py file under scoreboard/ that the list doesn't name is removed, with its compiled copy.
A board without CODEFILES (a git checkout) is left alone. Your settings, data, GIFs, logos and the premium
pack are never touched: only scoreboard/ is looked at."""
from __future__ import annotations

import os
from typing import List, Optional

LIST = "CODEFILES"


def listed(root: str) -> Optional[set]:
    try:
        with open(os.path.join(root, LIST), encoding="utf-8") as f:
            names = {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
    except OSError:
        return None
    return names if any(n.startswith("scoreboard/") for n in names) else None


def stale(root: str) -> List[str]:
    """scoreboard/ code files this version doesn't have (relative paths, '/' separated)."""
    want = listed(root)
    if want is None:
        return []
    out = []
    base = os.path.join(root, "scoreboard")
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for fn in files:
            if fn.endswith(".py"):
                rel = os.path.relpath(os.path.join(d, fn), root).replace(os.sep, "/")
                if rel not in want:
                    out.append(rel)
    return sorted(out)


def tidy(root: str) -> List[str]:
    """Remove the stale files (and their compiled copies). Returns what was removed."""
    gone = []
    for rel in stale(root):
        path = os.path.join(root, *rel.split("/"))
        try:
            os.remove(path)
            gone.append(rel)
        except OSError:
            continue
        d, name = os.path.split(path)
        cache = os.path.join(d, "__pycache__")
        try:
            for f in os.listdir(cache):
                if f.startswith(name[:-3] + ".") and f.endswith(".pyc"):
                    os.remove(os.path.join(cache, f))
        except OSError:
            pass
    return gone
