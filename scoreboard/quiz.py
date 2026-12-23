# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Quiz night (Dec 2026, wishlist W44): a quiz or games-night scoreboard, run from a phone
(Home › Games › Quiz night). Free.

Start it with the teams' names; the panel then shows the scores until you end it: up to six
teams, the leader in gold, a team's name flashing gold when it scores. The round (ROUND 3 OF 6
· MUSIC) is in the header. The round timer takes the panel while it runs (big digits and the
Rail emptying), then TIME'S UP. Show the winners for QUIZ CHAMPIONS. Your live game still comes
first: the quiz picks up again after it. Kept in data/quiz.json, so a restart doesn't lose the
scores.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from typing import List, Optional

from .scenes import Scene

log = logging.getLogger(__name__)

COLOURS = ("QUIZ_1", "QUIZ_2", "QUIZ_3", "QUIZ_4", "QUIZ_5", "QUIZ_6")
FLASH = 2.0                # seconds a team's name flashes after it scores
TIMES_UP = 5.0             # seconds TIME'S UP stays


class Quiz:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self.s = {"on": False, "teams": [], "round": 1, "rounds": 0, "name": "", "winners": False}
        self._timer_end: Optional[float] = None       # monotonic
        self._paused_left: Optional[float] = None
        self._timer_len = 0.0
        self._flash = {}                               # team index -> monotonic of its last score
        self._ended_at: Optional[float] = None
        try:
            with open(path) as f:
                saved = json.load(f)
            if isinstance(saved, dict) and isinstance(saved.get("teams"), list):
                self.s.update({k: saved[k] for k in self.s if k in saved})
        except (OSError, ValueError):
            pass

    @property
    def on(self) -> bool:
        return bool(self.s["on"])

    def _save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(self.s, f)
            os.replace(tmp, self.path)
        except OSError as e:
            log.debug("quiz: %s", e)

    def act(self, body: dict) -> dict:
        """One change from the phone. Returns the state for the page."""
        what = str(body.get("do") or "")
        with self._lock:
            s = self.s
            if what == "start":
                names = [re.sub(r"[^A-Za-z0-9 &'!?.-]", "", str(n)).strip()[:14] for n in (body.get("teams") or [])]
                names = [n for n in names if n][:6]
                if len(names) < 2:
                    raise ValueError("two teams or more")
                try:
                    rounds = max(0, min(20, int(body.get("rounds") or 0)))
                except (TypeError, ValueError):
                    rounds = 0
                s.update({"on": True, "teams": [{"name": n, "score": 0} for n in names], "round": 1,
                          "rounds": rounds, "name": "", "winners": False})
                self._timer_end = self._paused_left = None
            elif not s["on"]:
                raise ValueError("start a quiz first")
            elif what == "score":
                i = int(body.get("team", -1))
                if not 0 <= i < len(s["teams"]):
                    raise ValueError("no such team")
                pts = max(-10, min(10, int(body.get("points", 1))))
                s["teams"][i]["score"] = max(-99, min(999, s["teams"][i]["score"] + pts))
                if pts > 0:
                    self._flash[i] = time.monotonic()
            elif what == "round":
                s["round"] = max(1, min(99, s["round"] + (1 if int(body.get("step", 1)) > 0 else -1)))
                s["name"] = ""
            elif what == "name":
                s["name"] = re.sub(r"[^A-Za-z0-9 &'!?.-]", "", str(body.get("name") or "")).strip()[:16]
            elif what == "timer":
                secs = max(5, min(3600, int(body.get("seconds", 60))))
                self._timer_len = float(secs)
                self._timer_end, self._paused_left = time.monotonic() + secs, None
            elif what == "stop":
                self._timer_end = self._paused_left = None
            elif what == "winners":
                s["winners"] = not s["winners"]
            elif what == "end":
                s["on"], s["winners"] = False, False
                self._timer_end = None
            else:
                raise ValueError("unknown")
            self._save()
            return self.state()

    def state(self) -> dict:
        left = self.timer_left()
        return dict(self.s, timer=None if left is None else round(left))

    def timer_left(self, mono: Optional[float] = None) -> Optional[float]:
        if self._timer_end is None:
            return None
        return self._timer_end - (mono if mono is not None else time.monotonic())

    def standings(self) -> List[tuple]:
        teams = list(enumerate(self.s["teams"]))
        return sorted(teams, key=lambda t: (-t[1]["score"], t[0]))


def draw(q: Quiz, W: int, H: int, mono: Optional[float] = None):
    from . import design, render
    c = design.c
    mono = time.monotonic() if mono is None else mono
    img = render.canvas(W, H)
    s = q.s
    gold = c("HONOUR")
    left = q.timer_left(mono)
    if s["winners"]:
        top = q.standings()
        best = top[0][1]["score"] if top else 0
        names = [t["name"].upper() for _, t in top if t["score"] == best]
        blink = int(mono * 2.5) % 2 == 0
        if blink:
            img.paste(gold, (0, 0, W, 2))
            img.paste(gold, (0, H - 2, W, H))
        design.text_centre(img, 0, W - 1, 5, "QUIZ CHAMPIONS" if len(names) == 1 else "A TIE AT THE TOP", "data",
                           c("QUIET"))
        line = "%s · %d" % (" & ".join(names), best)
        role = "display" if design.font("display").width(line) <= W - 4 else "data_bold"
        design.text_centre(img, 0, W - 1, 14 if role == "display" else 17, design.fit(line, role, W - 4), role, gold)
        return img
    head = "ROUND %d" % s["round"] + (" OF %d" % s["rounds"] if s["rounds"] else "")
    if s["name"]:
        head += " · " + s["name"].upper()
    if left is not None and left > -TIMES_UP:
        design.label(img, head, "")
        if left > 0:
            t = int(left + 0.999)
            design.text_centre(img, 0, W - 1, 9, "%d:%02d" % (t // 60, t % 60), "display_xl",
                               c("AGAINST") if t <= 10 else c("INK"))
            design.rail(img, max(0.0, left / max(1.0, q._timer_len)), c("LIVE"))
        elif int(mono * 3) % 2 == 0:
            design.text_centre(img, 0, W - 1, 12, "TIME'S UP", "display", c("AGAINST"))
        return img
    design.label(img, "QUIZ NIGHT · " + head, "")
    teams = q.standings()
    rows = 2 if len(teams) <= 4 else 3
    dy = 12 if rows == 2 else 8
    for k, (i, t) in enumerate(teams):
        col_x = 1 if k % 2 == 0 else W // 2 + 1
        y = (8 if rows == 2 else 7) + (k // 2) * dy
        cw = W // 2 - 4
        design.chip(img, col_x, y + (1 if rows == 2 else 0), design.ident(COLOURS[i % len(COLOURS)]), h=7)
        flashing = mono - q._flash.get(i, -99) < FLASH and int(mono * 4) % 2 == 0
        score = str(t["score"])
        sw = design.font("data_bold").width(score)
        design.text(img, col_x + 4, y + (1 if rows == 2 else 0), design.fit(t["name"].upper(), "data", cw - sw - 7),
                    "data", gold if flashing else c("INK"))
        design.text_right(img, col_x + cw, y + (1 if rows == 2 else 0), score, "data_bold",
                          gold if (k == 0 and t["score"] > 0) or flashing else c("INK"))
    return img


class QuizScene(Scene):
    """The quiz on the panel until it ends (or something more important comes along)."""

    def __init__(self, q: Quiz, app=None):
        self.q, self.app = q, app

    def frames(self, w, h):
        looked = time.monotonic()
        while self.q.on:
            if self.app is not None and time.monotonic() - looked >= 2.0:
                looked = time.monotonic()
                if self.app.room_waits() or self.app.room_break():
                    return                               # your team's kicked off: it carries on afterwards
            yield draw(self.q, w, h), 0.25
