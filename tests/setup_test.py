#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Setup and Search (control-page redesign step 3): the eight groups hold every setting exactly once, every
setting and board option has a line saying what it does, each group has a summary and a "?" that goes
somewhere in the Guide; Search's index finds boards, modes, things to do, every setting and the Guide's
articles; and, on a real preview board on a spare port, /api/search, /api/settings's groups, the old
/profiles address landing on Setup › Modes, and search in every page's masthead.

    python3 tests/setup_test.py
"""
import http.client
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import yaml  # noqa: E402

from scoreboard import premium as _premium  # noqa: E402
from scoreboard import guide, search, settings as S, web_pages  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ the eight groups
names = [g["name"] for g in S.GROUPS]
check("nine groups, in the brief's order, Phones added for While You Were Out (%s)" % ", ".join(names), names == [
    "Teams", "Boards and rotation", "Modes", "TV Sync", "Panel look", "Match day and alerts", "Night and power",
    "Phones", "Advanced"])
placed = [t for g in S.GROUPS for t in g["sections"]]
titles = [t for t, _ in S.SECTIONS]
check("every settings section is in exactly one group", sorted(placed) == sorted(titles) and len(set(placed)) == len(placed))
paths = [tuple(p) for _, f in S.SECTIONS for p, *_ in f]
check("no setting appears twice (%d settings)" % len(paths), len(paths) == len(set(paths)))
cfg = yaml.safe_load(open(os.path.join(ROOT, "config.starter.yaml"), encoding="utf-8"))
d = S.describe(cfg)
noeff = [".".join(map(str, f["path"])) for s in d["sections"] for f in s["fields"] if not f.get("help")]
check("every setting has a one-line effect%s" % (": missing " + ", ".join(noeff) if noeff else ""), not noeff)
nob = ["%s:%s" % (b["kind"], f["label"]) for b in d["boards"] for f in b["fields"][1:] if not f.get("help")]
check("every board option has one too%s" % (": missing " + ", ".join(nob) if nob else ""), not nob)
long_ = [f["label"] for s in d["sections"] for f in s["fields"] if len(f.get("help", "")) > 140]
check("...and each is one line, not an essay%s" % (": " + ", ".join(long_) if long_ else ""), not long_)
check("each section says which group it's in", all(s["group"] in {g["id"] for g in S.GROUPS} for s in d["sections"]))
page = guide.page()
ids = set(re.findall(r'id="([^"]+)"', page))
check("each group's ? opens a Guide article that exists", all(g["guide"] in ids for g in S.GROUPS) and
      all(g["help"] for g in S.GROUPS))
check("the Guide has a Setup article and says where each setting lives in Setup",
      "t-setup" in ids and "Setup › Night and power › Brightness and night" in page and "Settings ›" not in page)
check("the Guide calls them Modes now", "Modes: Match day, Work, Watch party, Night" in page and "Profiles page" not in page)

# summaries: what each group is set to now, in a few words
c2 = dict(cfg)
c2["yourTeams"] = [{"name": "Northampton Saints", "role": "club"}, {"name": "England", "role": "national"},
                   {"name": "Leicester Tigers", "role": "rival"}]
c2["display"] = dict(cfg.get("display") or {}, nightMode="fixed", nightFrom="23:30", nightTo="08:00", nightBrightness=35)
c2["ember"] = {"enabled": True}
live = {"panel": (128, 32), "profiles": {"name": "Work"}, "tvsync": {"source": "stream", "label": "Streaming", "delay": 72},
        "pin": True}
sums = {g["id"]: g["sum"] for g in S.describe(c2, live)["groups"]}
check("Teams: %s" % sums["teams"], sums["teams"] == "Northampton Saints, England · rival Leicester Tigers")
check("Night and power: %s" % sums["night"], sums["night"] == "23:30 to 08:00 at 35% · Ember clock on")
check("TV Sync: %s" % sums["tv"], sums["tv"] == "Streaming · 72 s behind live")
check("Modes: %s" % sums["modes"], sums["modes"].startswith("Work now"))
check("Panel look: %s" % sums["look"], sums["look"].startswith("Floodlight · 128 × 32"))
check("Advanced: %s" % sums["adv"], sums["adv"].startswith("PIN on"))
check("every group has a summary", all(sums.values()))

# ------------------------------------------------------------------ search's index
arts = search.help_articles()
check("Search reads %d Guide articles, each to a real place in the Guide" % len(arts),
      len(arts) > 40 and all(a["a"] in ids and a["p"] for a in arts))
check("...including the ones people ask about", {"t-tvsync", "t-profiles", "t-pin", "t-trouble", "t-setup"} <=
      {a["a"] for a in arts})

tmp = tempfile.mkdtemp()
cfgp = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfgp)
with open(cfgp, "a") as f:
    f.write("dataDir: %s\n" % os.path.join(tmp, "data"))
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
app = App(cfgp, preview=True)
app.cfg.setdefault("webUI", {})["port"] = PORT
idx = search.index(app, yaml.safe_load(open(cfgp, encoding="utf-8")))
kinds = {}
for it in idx["items"]:
    kinds.setdefault(it["k"], []).append(it)
on = [b for b in app.board_list() if b["on"]]
check("every board that's on can be shown from search (%d)" % len(on), len(kinds.get("board", [])) == len(on) and
      all("i" in b for b in kinds["board"]))
check("every mode can be switched from search", not _premium.installed() or {m["key"] for m in kinds.get("mode", [])} >=
      {"normal", "matchday", "work", "party", "night"})
check("things to do now: Next, Hold, Spoilers, Screen off and more", {a["a"] for a in kinds.get("action", [])} >=
      {"next", "hold", "spoiler", "screen", "message", "setup", "update", "health"})
want = {tuple(f["path"]) for s_ in S.describe(yaml.safe_load(open(cfgp)))["sections"] for f in s_["fields"]
        if f["kind"] != "teams"}
got = {tuple(x["path"]) for x in kinds.get("setting", []) if x["kind"] != "pin"}
check("every setting can be found (%d), with its group and a place to open it" % len(want),
      want == got and all(x["gid"] and x["g"] for x in kinds["setting"]))
check("switches say whether they're on, so they can be flipped right there",
      all(isinstance(x["on"], bool) for x in kinds["setting"] if x["kind"] == "bool"))
check("each group can be found too", len(kinds.get("group", [])) == 9)
check("the index is JSON", bool(json.dumps(idx)))

# ------------------------------------------------------------------ on a running board
app.start_web()


def req(method, path, body=None):
    for _ in range(60):
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
            c.request(method, path, json.dumps(body) if body is not None else None,
                      {"Content-Type": "application/json"} if body is not None else {})
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit("the board never answered")


st, hd, body = req("GET", "/profiles")
check("/profiles (old bookmarks) opens Setup › Modes", st == 302 and hd.get("Location") == "/settings#modes")
st, _h, body = req("GET", "/api/search")
j = json.loads(body)
check("/api/search answers with boards, settings and help", st == 200 and j["items"] and j["help"])
st, _h, body = req("GET", "/api/settings")
j = json.loads(body)
check("/api/settings has the groups with live summaries", st == 200 and len(j["groups"]) == 9 and
      all(g["sum"] for g in j["groups"]) and "128 × 32" in next(g["sum"] for g in j["groups"] if g["id"] == "look"))
st, _h, body = req("POST", "/api/settings", {"path": ["ember", "enabled"], "value": True})
j2 = json.loads(req("GET", "/api/settings")[2])
check("a switch flipped from Setup or Search saves, and the summary follows",
      st == 200 and "Ember clock on" in next(g["sum"] for g in j2["groups"] if g["id"] == "night"))
st, _h, body = req("GET", "/settings")
check("/settings is Setup: groups, saved line, help", st == 200 and b'id="groups"' in body and b'id="saved"' in body and
      b'id="help"' in body)
pages = ["/", "/settings", "/setup"] + (["/almanac"] if _premium.installed() else []) + ["/colours", "/crests", "/gallery", "/health", "/guide"]
miss = [p for p in pages if b'onclick="sbOpen()"' not in req("GET", p)[2]]
check("search is in every page's masthead%s" % (": not on " + ", ".join(miss) if miss else ""), not miss)
stale = [p for p in pages if b'href="/profiles"' in req("GET", p)[2]]
check("nothing links to the old Profiles page%s" % (": " + ", ".join(stale) if stale else ""), not stale)
check("Setup's pages one level down have a way back", b'href="/settings">\xe2\x80\xb9 Setup</a>' in req("GET", "/crests")[2])
check("the nav has no Profiles or Settings tab any more", "Profiles" not in web_pages.nav("/settings") and
      ">Settings<" not in web_pages.nav("/settings"))

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
