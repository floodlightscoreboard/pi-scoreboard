#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your own Darts API key (W29): Setup takes it and says how it's going, and nobody else gets to see it.

    python3 tests/darts_key_test.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import guide, health, premium, settings, support  # noqa: E402

bad = []
KEY = "da_live_made_up_for_the_tests"


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


path = os.path.join(tempfile.mkdtemp(), "config.yaml")
open(path, "w").write("boards:\n- type: clock\n")
for p, v in ((["proDarts", "key"], "  %s " % KEY), (["proDarts", "enabled"], True), (["proDarts", "player"], "Hart")):
    settings.save(path, p, v)
cfg = yaml.safe_load(open(path))
check("the three settings are saved, and nothing else is touched", cfg == {"boards": [{"type": "clock"}], "proDarts": {"key": KEY, "enabled": True, "player": "Hart"}})


def field(d, name):
    return next(f for s in d["sections"] for f in s["fields"] if f["path"] == ["proDarts", name])


d = settings.describe(cfg, {"said": {"proDarts.key": "Working: 3 matches on 29 December."}})
f = field(d, "key")
check("Setup shows it to you, how it's going, and where to get one", f["value"] == KEY and f["said"].startswith("Working") and f["link"][1] == "https://dartsapi.com/free-api-key")
check("...marked Premium, in Boards and rotation", f["premium"] == "prodarts" and next(s for s in d["sections"] if s["title"] == "Darts")["group"] == "boards")
check("it's in the Guide, all three", all(field(d, k)["guide"] for k in ("enabled", "key", "player")) and "t-prodarts" in guide.page())
h = settings.hide_private(settings.describe(cfg))
check("a phone the board doesn't know sees that there's one, not what it is", field(h, "key")["hidden"] == 1 and KEY not in str(h))
check("...and that there isn't one yet", field(settings.hide_private(settings.describe({"boards": []})), "key")["hidden"] == 0)
check("...and can't change it", "key" in settings.NEEDS_CODE)
check("the log says it was changed, not to what", settings.loggable(["proDarts", "key"], KEY) == "proDarts.key = [hidden]")
said = support.scrub("GET /x Authorization: Bearer %s, and %s on its own" % (KEY, KEY))
check("the support file leaves it out, wherever it turns up", KEY not in said)
check("...whatever keys look like by then", "zq81-xy" in support._personal(NS(cfg={"proDarts": {"key": "zq81-xy"}})) and support._personal(NS(cfg={"proDarts": None})) is not None)


def items(problem):
    return [i for i in health.headline({"darts": {"on": True, "problem": problem}, "sources": []}).get("items", []) if "Darts" in str(i)]


check("Health: a wrong key is said, a missing one is a note, a working one is nothing", [len(items(p)) for p in ("key", "none", "", "limit")] == [1, 1, 0, 0])
check("the board without Premium says nothing about it", items(None) == [] and health.headline({"darts": {}, "sources": []}) is not None)
check("it's on the list of what Premium adds", any(f["key"] == "prodarts" and f["settings"] == ["proDarts"] for f in premium.FEATURES))

print("%d FAILED: %s" % (len(bad), bad) if bad else "all good")
sys.exit(1 if bad else 0)
