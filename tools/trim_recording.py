#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Trim a match recording to what replaying your games needs (for tests/recordings/).

Keeps the header, the scoreboards of the competitions your games were in, your games' match
pages, those competitions' tables, and the events of your games. A US sports recording
(Health › Record US sports) keeps every game that was live in its leagues. Everything else the board
happened to fetch (other leagues, news, the NFL) is dropped, which takes a Saturday from tens of
megabytes to a few.

    python3 tools/trim_recording.py IN.jsonl.gz OUT.jsonl.gz [--from HH:MM --to HH:MM]

Recordings are ESPN's data, for personal testing only: tests/recordings/ never goes in the
package (tools/make_package.py).
"""
import argparse
import gzip
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _fav(name: str, favs) -> bool:
    n = (name or "").strip().lower()                # exactly: "England" isn't the New England Patriots
    return bool(n) and any(f.strip().lower() == n for f in favs if f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    args = ap.parse_args()
    lines = []
    with gzip.open(args.src, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                lines.append(json.loads(line))
            except ValueError:
                break
    header = next((x for x in lines if "v" in x), {})
    favs = header.get("favs") or []
    leagues, games = set(), set()
    for x in lines:                       # your games: in a scoreboard, one side is a favourite
        k = x.get("k") or ""
        if "/scoreboard" not in k:
            continue
        for e in (x.get("d") or {}).get("events") or []:
            comp = (e.get("competitions") or [{}])[0]
            names = [(c.get("team") or {}).get("displayName", "") for c in comp.get("competitors") or []]
            state = ((comp.get("status") or e.get("status") or {}).get("type") or {}).get("state")
            if state == "in" and any(_fav(n, favs) for n in names):   # live while recording
                games.add(str(e.get("id")))
                leagues.add(re.sub(r"\?.*", "", k).rsplit("/scoreboard", 1)[0])
    for x in lines:                       # a US sports recording (Health › Record US sports): every live game
        k = x.get("k") or ""
        if "/scoreboard" not in k or not header.get("wide"):
            continue
        base = re.sub(r"\?.*", "", k).rsplit("/scoreboard", 1)[0]
        if base.rsplit("/", 1)[-1] not in header["wide"]:
            continue
        for e in (x.get("d") or {}).get("events") or []:
            comp = (e.get("competitions") or [{}])[0]
            if ((comp.get("status") or e.get("status") or {}).get("type") or {}).get("state") == "in":
                games.add(str(e.get("id")))
                leagues.add(base)
    kept = [header]
    for x in lines:
        k = x.get("k")
        if k:
            base = re.sub(r"\?.*", "", k)
            if any(base.startswith(lg + "/scoreboard") or base.startswith(lg + "/standings") or
                   (base.startswith(lg + "/summary") and re.search(r"event=(\d+)", k) and
                    re.search(r"event=(\d+)", k).group(1) in games)
                   for lg in leagues) or ("standings" in base and any(lg.split("/sports/")[-1] in base for lg in leagues)):
                kept.append(x)
        elif "e" in x and ("game" not in x or str(x.get("game")) in games):
            kept.append(x)                # your games' events, and the board's own (TV Sync's "Just saw it" taps)
    header["trimmed"] = {"games": sorted(games), "leagues": sorted(lg.split("/sports/")[-1] for lg in leagues)}
    os.makedirs(os.path.dirname(os.path.abspath(args.dst)), exist_ok=True)
    with gzip.open(args.dst, "wt", encoding="utf-8", compresslevel=9) as f:
        for x in kept:
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    print("%s: %d of %d lines kept, games %s, %d KB" % (args.dst, len(kept), len(lines), sorted(games),
                                                       os.path.getsize(args.dst) // 1024))


if __name__ == "__main__":
    main()
