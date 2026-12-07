#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline checks for a new owner's board: the starter config, the Setup page's
save, update_config leaving a starter config alone, and the celebration tests.

    python3 tests/package_check.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import yaml  # noqa: E402

import demo  # noqa: E402
from scoreboard import setup  # noqa: E402
from scoreboard.app import App, build_boards  # noqa: E402

# the original owner's teams, plus anything in .private-words (kept out of the package)
PRIVATE = ["northampton saints", "manchester united"]
if os.path.exists(os.path.join(ROOT, ".private-words")):
    PRIVATE += [w.strip().lower() for w in open(os.path.join(ROOT, ".private-words"), encoding="utf-8")
                if w.strip() and not w.startswith("#")]


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    return 0 if cond else 1


def main():
    bad = 0
    starter = open(os.path.join(ROOT, "config.starter.yaml"), encoding="utf-8").read()
    data = yaml.safe_load(starter)
    bad += check(data.get("setupDone") is False and data.get("configVersion") == 4 and data.get("yourTeams") == [],
                 "starter: setupDone false, v3, an empty Your teams list")
    bad += check(not any(w in starter.lower() for w in PRIVATE), "starter: no personal teams or places")
    bad += check(not any(b.get("type") == "countdown" for b in data["boards"]), "starter: no countdowns yet")

    tmp = tempfile.mkdtemp()
    try:
        # update_config must not add anything personal to a starter config
        os.makedirs(os.path.join(tmp, "tools"))
        for f in ("update_config.py", "add_countdowns.py"):
            shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(tmp, "tools", f))
        shutil.copytree(os.path.join(ROOT, "scoreboard"), os.path.join(tmp, "scoreboard"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        cfg = os.path.join(tmp, "config.yaml")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write(starter)
        out = subprocess.run([sys.executable, os.path.join(tmp, "tools", "update_config.py")],
                             capture_output=True, text=True).stdout
        bad += check(open(cfg, encoding="utf-8").read() == starter, "update_config leaves a starter config alone"
                     + ("" if "up to date" in out else " (%s)" % out.strip()))

        # the Setup page's save
        with open(cfg, "w", encoding="utf-8") as f:
            f.write(starter + "dataDir: %s\n" % os.path.join(tmp, "data"))
        app = App(cfg, preview=True)
        app.ctx.http.override = demo.override
        st = setup.state(app)
        bad += check(st["done"] is False and st["teams"] == [], "setup: starts empty")
        body = {"teams": [{"name": "Leicester Tigers", "league": "prem"}, {"name": "Arsenal", "league": "epl"}],
                "rivals": ["Bath Rugby", "Tottenham Hotspur", "Bath Rugby"],
                "boards": {"3": False}, "six": "Wales", "fpl": "1234567", "welcome": "Hello|there",
                "place": {"lat": 52.24, "lon": -0.9, "label": "Home", "timezone": "Europe/London", "country": "GB"},
                "dateFormat": "auto"}
        for run in (1, 2):
            setup.apply(app, body, validate=lambda c: build_boards(c, app.ctx))
            d = yaml.safe_load(open(cfg, encoding="utf-8"))
            cds = [(b["team"], b["leagues"][0]) for b in d["boards"] if b.get("type") == "countdown"]
            bad += check(cds == [("Leicester Tigers", "prem"), ("Arsenal", "epl"), ("Wales", "sixnations")],
                         "setup run %d: countdowns, your national team's too (%s)" % (run, cds))
        bad += check(d["yourTeams"] == [{"name": "Leicester Tigers", "role": "club", "sport": "rugby"},
                                        {"name": "Arsenal", "role": "club", "sport": "soccer"},
                                        {"name": "Wales", "role": "national", "sport": "rugby"},
                                        {"name": "Bath Rugby", "role": "rival"},
                                        {"name": "Tottenham Hotspur", "role": "rival"}],
                     "setup: your teams in one list (%s)" % d.get("yourTeams"))
        from scoreboard import config as cfgmod
        sd = cfgmod.load(cfg)["sportsDefaults"]
        bad += check(sd["favoriteTeams"] == ["Leicester Tigers", "Arsenal", "Wales"] and "favoriteTeams" not in
                     d.get("sportsDefaults", {}), "setup: favourite teams come from the list")
        w = next(b for b in d["boards"] if b.get("type") == "weather")
        bad += check(w.get("enabled") is True and w["latitude"] == 52.24 and w["label"] == "Home", "setup: weather")
        bad += check(d.get("country") == "GB" and d.get("dateFormat") == "auto" and setup.state(app)["dateAuto"] == "uk",
                     "setup: the place's country and Dates (automatic: UK-style)")
        try:
            setup.apply(app, dict(body, dateFormat="sideways"), validate=lambda c: build_boards(c, app.ctx))
            bad += check(False, "setup: an unknown date style is turned down")
        except ValueError:
            pass
        fpl = next(b for b in d["boards"] if b.get("type") == "fpl")
        bad += check(fpl.get("enabled") is True and fpl["teamId"] == 1234567, "setup: FPL")
        bad += check(cfgmod.load(cfg)["sixNationsTeam"] == "Wales" and setup.state(app)["six"] == "Wales"
                     and d["setupDone"] is True, "setup: six nations, done")
        urc = next(b for b in d["boards"] if b.get("league") == "urc")
        bad += check(urc.get("enabled") is False, "setup: board switched off by its index")
        bad += check(len(build_boards(d, app.ctx)) > 10, "setup: the result loads")
        bad += check(cfgmod.load(cfg)["occasions"]["rivals"] == ["Bath Rugby", "Tottenham Hotspur"] and
                     setup.state(app)["rivals"] == ["Bath Rugby", "Tottenham Hotspur"]
                     and [t["name"] for t in setup.state(app)["teams"]] == ["Leicester Tigers", "Arsenal"],
                     "setup: rivals saved once each, and shown again")
        before = open(cfg, encoding="utf-8").read()
        for wrong in ({"rivals": ["Arsenal"]}, {"rivals": ["<script>"]}, {"rivals": ["X%d Club" % i for i in range(9)]}):
            try:
                setup.apply(app, dict(body, **wrong), validate=lambda c: build_boards(c, app.ctx))
                bad += check(False, "setup: refused rivals %s" % wrong)
            except ValueError as e:
                bad += check(open(cfg, encoding="utf-8").read() == before, "setup: refused (%s)" % e)
        setup.apply(app, dict(body, rivals=[]), validate=lambda c: build_boards(c, app.ctx))
        d = yaml.safe_load(open(cfg, encoding="utf-8"))
        bad += check(cfgmod.load(cfg)["occasions"]["rivals"] == [] and
                     not [e for e in d["yourTeams"] if e["role"] == "rival"], "setup: rivals cleared")

        # celebration tests for any team
        cel = app.ctx.celebrations
        ok = all(cel.test(n, "Leicester Tigers") for n in cel.test_names())
        ok = ok and cel.test("saints_try") and cel.test("united_goal") and not cel.test("nonsense_try")
        bad += check(ok, "celebration tests: any team, plus the old names")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("all good" if not bad else "%d problem(s)" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
