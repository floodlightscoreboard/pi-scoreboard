# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Search (control-page redesign step 3): one box in every masthead that finds boards to show now, things to
do now, settings to change, and the Guide's articles to read. It replaces the Guide tab (brief 7.1).

The index is built here; the page does the matching (every word typed must start a word in the entry, title
hits first), so typing never waits for the Pi.
"""
from __future__ import annotations

import html
import re
from typing import Dict, List, Optional

_HELP: Optional[List[dict]] = None


def _plain(text: str) -> str:
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"[*`_|#>]", " ", t)
    return html.unescape(re.sub(r"\s+", " ", t)).strip()


def _paras(md_text: str, n: int = 3) -> List[str]:
    """The first few paragraphs (or list items) of a Guide article, as HTML, for reading in the search sheet."""
    from . import guide
    out = []
    for block in re.split(r"\n\s*\n", md_text.strip()):
        b = block.strip()
        if not b or b.startswith("|"):              # tables don't read well in a sheet
            continue
        if b.startswith("- "):
            out += [guide.inline(x.strip()[2:]) for x in re.split(r"\n(?=- )", b) if x.strip()]
        else:
            out.append(guide.inline(" ".join(x.strip() for x in b.splitlines())))
        if len(out) >= n:
            break
    return out[:n]


def help_articles() -> List[dict]:
    """Every Guide article: its title, where it is in the Guide, a few paragraphs, and its words for matching."""
    global _HELP
    if _HELP is not None:
        return _HELP
    from . import guide, settings as S
    arts = []

    def add(anchor, title, text, kw=""):
        arts.append({"k": "help", "t": title, "a": anchor, "p": _paras(text),
                     "kw": (kw + " " + _plain(guide.md(text))).lower()[:4000]})

    for a, t, x in guide.START:
        add("t-" + a, t, x)
    for a, t, x in guide.FEATURES:
        add("t-" + a, t, x)
    for title, _fields in S.SECTIONS:
        if title in guide.SECTION_HELP:
            g = next((g["name"] for g in S.GROUPS if title in g["sections"]), "Setup")
            add(guide.section_anchor(title), title, guide.SECTION_HELP[title], "setup settings " + g)
    for kind, (title, intro, _extras) in guide.BOARDS.items():
        add(guide.board_anchor(kind), title, intro, "board " + kind)
    add("t-leagues", "League short names", guide.LEAGUES_TEXT)
    add("t-advanced", "Settings only in config.yaml", guide.ADVANCED, "advanced yaml")
    add("t-newowner", "Setting it up for a new owner", guide.NEW_OWNER, "new owner gift")
    add("t-trouble", "Troubleshooting", guide.TROUBLE, "problem broken fix why")
    _HELP = arts
    return arts


def _value(f: dict) -> str:
    v = f.get("value")
    if f["kind"] == "bool":
        return "On" if v else "Off"
    if f["kind"] == "select":
        for k, t in f.get("options") or []:
            if k == v:
                return t.split(" (")[0]
    return "" if v is None else str(v)


def index(app, cfg: dict) -> Dict[str, list]:
    """What search can find right now. Boards and modes come from the running board, settings from the saved
    config (so a change shows at once), help from the Guide."""
    from . import settings as S
    items: List[dict] = []
    # boards to show now
    gal = {}
    try:
        for it in app.gallery.listing([]):
            gal.setdefault(it["index"], it["key"])
    except Exception:
        pass
    for b in app.board_list():
        if not b.get("on"):
            continue
        items.append({"k": "board", "t": b["title"], "s": "Show it on the panel now", "kw": str(b.get("kind", "")),
                      "i": b["i"], "g": gal.get(b["i"], "")})
    # modes and actions (things to do now)
    p = app.ctx.profiles.info()
    for m in p.get("profiles") or []:
        items.append({"k": "mode", "t": m["name"], "s": "Switch the mode until the schedule changes or your next game",
                      "kw": "mode profile " + m["key"], "key": m["key"]})
    if p.get("manual"):
        items.append({"k": "mode", "t": "Back to the schedule", "s": "Let the schedule pick the mode",
                      "kw": "mode profile schedule auto", "key": "auto"})
    acts = [
        ("next", "Next board", "Skip to the next board in the rotation", "skip"),
        ("hold", "Hold this board", "Keep the board that's on now", "pause stay"),
        ("spoiler", "Hide spoilers now", "Your teams' scores hidden for a few hours", "spoilers hide scores recording"),
        ("screen", "Screen off", "Until you turn it on again", "power off sleep dark night"),
        ("message", "Message the panel", "Type a message for the panel, on Home", "text say write"),
        ("setup", "Run setup again", "Your panel, teams, town and boards, in five steps", "walk through wizard start"),
        ("update", "Install an update", "From the zip file, on Health", "upgrade version zip"),
        ("health", "Is it working?", "The Health page: what's wrong now, and why", "health status problem broken"),
    ]
    for key, t, s, kw in acts:
        items.append({"k": "action", "t": t, "s": s, "kw": kw, "a": key})
    # settings: the Setup groups and every setting in them
    d = S.describe(cfg)
    gname = {g["id"]: g["name"] for g in S.GROUPS}
    for g in S.GROUPS:
        items.append({"k": "group", "t": g["name"], "s": "Setup", "kw": "setup " + " ".join(g["sections"]).lower(),
                      "gid": g["id"]})
    for sec in d["sections"]:
        for f in sec["fields"]:
            if f["kind"] == "teams":
                continue
            items.append({"k": "setting", "t": f["label"], "s": f.get("help", ""), "g": gname.get(sec["group"], ""),
                          "gid": sec["group"], "kw": (sec["title"] + " " + " ".join(str(x) for x in f["path"])).lower(),
                          "path": f["path"], "kind": f["kind"], "v": _value(f), "on": bool(f["value"]) if f["kind"] == "bool" else None,
                          "a": f["guide"]})
    items.append({"k": "setting", "t": "Control page PIN", "s": "4 to 8 digits, asked for once on each phone",
                  "g": "Advanced", "gid": "adv", "kw": "pin password lock security", "path": ["controlPin"],
                  "kind": "pin", "v": "", "a": "t-pin"})
    return {"items": items, "help": help_articles()}
