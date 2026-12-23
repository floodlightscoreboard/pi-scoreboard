# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Darts (W43): 501 or 301, best of any number of legs, up to four players, scored from a phone.

Every dart tapped (`T20`), or just the total for three. The phone always says the way out; the panel shows what's
left, the last visit, the average and the legs, big enough for the back of the room. With the pack the darts fly
into the board as they're tapped, with the route beside it, and a maximum is a proper 180 (W145, dartshow.py)."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from . import design, premium, render
from .design import box, c, text, text_centre, text_right
from .room import Game

# The way out with three darts in hand, as it's usually taught. Anything not here can't be done in three.
_CHART = """170 T20 T20 BULL|167 T20 T19 BULL|164 T20 T18 BULL|161 T20 T17 BULL|160 T20 T20 D20|158 T20 T20 D19|157 T20 T19 D20
156 T20 T20 D18|155 T20 T19 D19|154 T20 T18 D20|153 T20 T19 D18|152 T20 T20 D16|151 T20 T17 D20|150 T20 T18 D18|149 T20 T19 D16
148 T20 T16 D20|147 T20 T17 D18|146 T20 T18 D16|145 T20 T15 D20|144 T20 T20 D12|143 T20 T17 D16|142 T20 T14 D20|141 T20 T19 D12
140 T20 T16 D16|139 T19 T14 D20|138 T20 T18 D12|137 T19 T16 D16|136 T20 T20 D8|135 T20 T17 D12|134 T20 T14 D16|133 T20 T19 D8
132 T20 T16 D12|131 T20 T13 D16|130 T20 T18 D8|129 T19 T16 D12|128 T18 T14 D16|127 T20 T17 D8|126 T19 T19 D6|125 T18 T13 D16
124 T20 T16 D8|123 T19 T16 D9|122 T18 T20 D4|121 T17 T18 D8|120 T20 20 D20|119 T19 T10 D16|118 T20 18 D20|117 T20 17 D20
116 T20 16 D20|115 T20 15 D20|114 T20 14 D20|113 T20 13 D20|112 T20 12 D20|111 T20 19 D16|110 T20 18 D16|109 T20 17 D16
108 T20 16 D16|107 T19 18 D16|106 T20 14 D16|105 T20 13 D16|104 T18 18 D16|103 T19 14 D16|102 T20 10 D16|101 T17 18 D16
100 T20 D20|99 T19 10 D16|98 T20 D19|97 T19 D20|96 T20 D18|95 T19 D19|94 T18 D20|93 T19 D18|92 T20 D16|91 T17 D20|90 T18 D18
89 T19 D16|88 T20 D14|87 T17 D18|86 T18 D16|85 T15 D20|84 T20 D12|83 T17 D16|82 T14 D20|81 T19 D12|80 T20 D10|79 T19 D11
78 T18 D12|77 T19 D10|76 T20 D8|75 T17 D12|74 T14 D16|73 T19 D8|72 T16 D12|71 T13 D16|70 T18 D8|69 T19 D6|68 T20 D4|67 T17 D8
66 T10 D18|65 T19 D4|64 T16 D8|63 T13 D12|62 T10 D16|61 T15 D8|60 20 D20|59 19 D20|58 18 D20|57 17 D20|56 16 D20|55 15 D20
54 14 D20|53 13 D20|52 12 D20|51 11 D20|50 10 D20|49 9 D20|48 16 D16|47 15 D16|46 6 D20|45 13 D16|44 12 D16|43 11 D16
42 10 D16|41 9 D16|39 7 D16|37 5 D16|35 3 D16|33 1 D16|31 15 D8|29 13 D8|27 11 D8|25 9 D8|23 7 D8|21 5 D8|19 3 D8|17 1 D8
15 7 D4|13 5 D4|11 3 D4|9 1 D4|7 3 D2|5 1 D2|3 1 D1"""
CHART: Dict[int, List[str]] = {}
for _e in _CHART.replace("\n", "|").split("|"):
    _p = _e.split()
    CHART[int(_p[0])] = _p[1:]
for _d in range(1, 21):
    CHART[_d * 2] = ["D%d" % _d]
TWO = {110: ["T20", "BULL"], 107: ["T19", "BULL"], 104: ["T18", "BULL"], 101: ["T17", "BULL"]}   # with two in hand
CANT = {163, 166, 169, 172, 173, 175, 176, 178, 179}      # no three darts add up to these
STARTS = (501, 301, 701, 170)


def value(bed: str) -> int:
    if bed == "BULL":
        return 50
    if bed in ("0", ""):
        return 0
    k = {"T": 3, "D": 2}.get(bed[0], 1)
    return k * int(bed[1:] if k > 1 else bed)


def bed(raw) -> str:
    """A tapped bed as it's kept: 20, D20, T20, 25, BULL, or 0 for a miss."""
    s = str(raw or "").upper().strip()
    if s in ("BULL", "25", "0"):
        return s
    n = s[1:] if s[:1] in ("T", "D") else s
    if n.isdigit() and 1 <= int(n) <= 20:
        return (s[0] if s[0] in ("T", "D") else "") + str(int(n))
    raise ValueError("that isn't on the board")


def route(left: int, darts: int = 3) -> Optional[List[str]]:
    """The way out from here with the darts in hand, or None."""
    if darts <= 0 or left < 2:
        return None
    if left == 50 and darts == 1:
        return ["BULL"]
    r = TWO.get(left) if darts == 2 else None
    r = r or CHART.get(left)
    return list(r) if r and len(r) <= darts else None


def average(p: dict) -> float:
    return p["pts"] * 3.0 / p["d"] if p.get("d") else 0.0


class Darts(Game):
    key, title = "darts", "Darts"
    players = (1, 4)

    def begin(self, names, opts):
        start = int(opts.get("start") or 501)
        start = start if start in STARTS else 501
        best = max(1, min(21, int(opts.get("best") or 5)))
        to = best // 2 + 1 if len(names) > 1 else best
        self.s = {"start": start, "best": best, "to": to, "who": 0, "first": 0, "darts": [], "won": None, "msg": "",
                  "at": self.room.app.ctx.clock.now().timestamp(), "leg": 1, "end": None,
                  "p": [{"n": n, "left": start, "legs": 0, "pts": 0, "d": 0, "last": None, "out": 0, "max": 0, "ld": 0}
                        for n in names]}

    # ------------------------------------------------------------ scoring
    def left(self) -> int:
        """What the player at the oche has left, counting the darts already in the board."""
        return self.s["p"][self.s["who"]]["left"] - sum(value(b) for b in self.s["darts"])

    def need(self) -> List[str]:
        return (route(self.left(), 3 - len(self.s["darts"])) or []) if not self.s["won"] else []

    def act(self, a, who, host):
        do = a.get("do")
        if do == "undo":
            self.undo()
            self.s["msg"] = "Taken back"
            return
        if do == "used":                                # a total that finished it: how many darts it took
            return self._used(int(a.get("n") or 0))
        if self.s["won"]:
            raise ValueError("that match is over")
        if do == "dart":
            self._dart(bed(a.get("b")))
        elif do == "total":
            self._total(a.get("n"))
        else:
            raise ValueError("unknown")

    def _dart(self, b: str) -> None:
        s = self.s
        self.snap()
        before, n = self.left(), len(s["darts"])
        left = before - value(b)
        out = left == 0 and (b[0] == "D" or b == "BULL")
        bust = left < 0 or left == 1 or (left == 0 and not out)
        s["darts"].append(b)
        s["msg"], s["used"] = "", None
        self._fly(b, before, before if bust else left, n)
        if out:
            self._leg(len(s["darts"]))
        elif bust:
            self._visit(0, bust=True)
        elif len(s["darts"]) == 3:
            self._visit(sum(value(x) for x in s["darts"]))

    def _total(self, n) -> None:
        s = self.s
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise ValueError("type the total for the three darts")
        if not 0 <= n <= 180 or n in CANT:
            raise ValueError("%d can't be scored with three darts" % n)
        if s["darts"]:
            raise ValueError("finish this visit dart by dart, or undo it")
        me = s["p"][s["who"]]
        if n == me["left"]:
            way = route(n)
            if way is None:
                raise ValueError("there's no way out from %d" % n)
            self.snap()
            for b in way:                                # shown the way the chart has it
                before = self.left()
                s["darts"].append(b)
                self._fly(b, before, before - value(b), len(s["darts"]) - 1)
            s["used"] = len(way)
            self._leg(len(way))
            return
        self.snap()
        s["used"] = None
        self._visit(0 if n > me["left"] or me["left"] - n == 1 else n, bust=n > me["left"] or me["left"] - n == 1)

    def _visit(self, got: int, bust: bool = False) -> None:
        s = self.s
        me = s["p"][s["who"]]
        was = me["left"]
        me["left"] -= got
        me["pts"] += got
        me["d"] += 3
        me["ld"] += 3
        me["last"] = got
        s["darts"] = []
        s["msg"] = "Bust! %s stays on %d" % (me["n"], me["left"]) if bust else "%s threw %d" % (me["n"], got)
        if got == 180:
            me["max"] += 1
        self._show("visit", me, got, was, bust)
        s["who"] = (s["who"] + 1) % len(s["p"])

    def _leg(self, used: int) -> None:
        """The leg, and perhaps the match."""
        s = self.s
        i = s["who"]
        me = s["p"][i]
        got = me["left"]
        me["pts"] += got
        me["d"] += used
        me["ld"] += used
        me["last"], me["left"] = got, 0
        me["legs"] += 1
        best = got > max(me["out"], int(self.room.record("darts", me["n"]).get("out") or 0))
        me["out"] = max(me["out"], got)
        nine = me["ld"] == 9 and s["start"] == 501
        s["darts"] = []
        done = me["legs"] >= s["to"]
        s["end"] = {"n": me["n"], "out": got, "best": best and got >= 40, "nine": nine, "match": done}
        s["msg"] = "%s wins %s with a %d checkout" % (me["n"], "the match" if done and len(s["p"]) > 1 else "the leg", got)
        if done:
            s["won"] = me["n"]
            s["mins"] = max(1, int((self.room.app.ctx.clock.now().timestamp() - s["at"]) // 60))
            if len(s["p"]) > 1:
                self.room.won(s, "darts", [me["n"]], [p["n"] for p in s["p"] if p is not me])
        self._show("gameshot", me, got, got, False)
        if done:
            self._keep()
            return
        s["leg"] += 1
        s["first"] = (s["first"] + 1) % len(s["p"])
        s["who"] = s["first"]
        for p in s["p"]:
            p.update(left=s["start"], last=None, ld=0)

    def _used(self, n: int) -> None:
        """'Out with two darts': the average put right after a total that won it."""
        s = self.s
        if not s.get("used") or not 1 <= n <= 3:
            raise ValueError("nothing to put right")
        me = next(p for p in s["p"] if p["n"] == s["end"]["n"])
        me["d"] += n - s["used"]
        if s["won"]:
            self.room.record("darts", me["n"])["d"] = self.room.record("darts", me["n"]).get("d", 0) + n - s["used"]
        s["used"] = n

    def _keep(self) -> None:
        """The averages, best checkouts and maximums, for everyone in the house."""
        s = self.s
        s["kept"] = [[p["n"], p["pts"], p["d"], p["max"],
                      int(self.room.record("darts", p["n"]).get("out") or 0)] for p in s["p"]]
        for p in s["p"]:
            r = self.room.record("darts", p["n"])
            r["pts"] = r.get("pts", 0) + p["pts"]
            r["d"] = r.get("d", 0) + p["d"]
            r["max"] = r.get("max", 0) + p["max"]
            r["out"] = max(int(r.get("out") or 0), p["out"])

    def undo(self):
        kept = self.s.get("kept")
        super().undo()
        if kept and not self.s.get("kept"):
            for n, pts, d, m, out in kept:
                r = self.room.record("darts", n)
                r.update(pts=r.get("pts", 0) - pts, d=max(0, r.get("d", 0) - d), max=r.get("max", 0) - m, out=out)

    # ------------------------------------------------------------ what the phone shows
    def view(self, who, host):
        s = self.s
        left = self.left() if not s["won"] else 0
        return {"players": [{"n": p["n"], "left": left if i == s["who"] and not s["won"] else p["left"], "legs": p["legs"],
                             "av": "%.1f" % average(p), "last": p["last"], "max": p["max"], "out": p["out"]}
                            for i, p in enumerate(s["p"])],
                "who": s["who"], "darts": s["darts"], "need": self.need(), "msg": s["msg"], "won": s["won"],
                "start": s["start"], "best": s["best"], "to": s["to"], "used": s.get("used") if s.get("end") else None,
                "undo": bool(s.get("undo")), "in": left}

    # ------------------------------------------------------------ the panel
    def _pack(self):
        return premium.module("dartshow")

    def _fly(self, b: str, before: int, after: int, i: int) -> None:
        pack = self._pack()
        if pack is not None:
            pack.fly(self, b, before, after, i)

    def _show(self, what: str, me: dict, got: int, was: int, bust: bool) -> None:
        pack = self._pack()
        if pack is not None:
            pack.after(self, what, me, got, was, bust)
        elif what == "gameshot":
            end = dict(self.s["end"])
            self.show(lambda t: shot(end, W0, H0), 4.0, 0.25)

    def page(self, t):
        w, h = self.room.app.display.width, self.room.app.display.height
        if self.s["won"] and len(self.s["p"]) <= 2:
            return night(self.s, w, h)
        pack = self._pack()
        if pack is not None and w >= W0 and h >= H0 and not self.s["won"] and (self.need() or self.s["darts"]):
            return pack.oche(self)                       # (room.fit puts it on a bigger panel)
        return score(self.s, w, h, self.left() if not self.s["won"] else None)


W0, H0 = 128, 32


def _dim(col, k: float) -> Tuple[int, int, int]:
    return tuple(int(v * k) for v in col)


def _fit(s: str, w: int, *roles: str) -> str:
    return next((r for r in roles if design.font(r).width(s) <= w), roles[-1])


def _pips(img, x: int, y: int, n: int, of: int, col, w: int = 4, room: int = 44) -> None:
    pitch = min(w + 2, max(2, room // max(1, of)))
    for q in range(of):
        box(img, x + q * pitch, y, x + q * pitch + min(w, pitch - 1) - 1, y + 1, col if q < n else design.ident("PIP_OFF"))


def score(s: dict, W: int = W0, H: int = H0, left: Optional[int] = None):
    """The score, big enough for the back of the room."""
    img = render.canvas(W, H)
    p = s["p"]
    n = len(p)
    rows = [dict(q, left=left if left is not None and i == s["who"] else q["left"]) for i, q in enumerate(p)]
    if n * 17 - 2 <= H and W >= 120:                       # two players, or more on a taller panel: a big row each
        ink, quiet, you, live = c("INK"), c("QUIET"), c("YOU"), c("LIVE")
        gap = min(24, (H + 2) // n) if n * 17 - 2 < H else 17
        top = (H - (gap * n - (gap - 15))) // 2
        for i, q in enumerate(rows):
            y, me = top + i * gap, i == s["who"] and not s["won"]
            if me:
                box(img, 0, y, 1, y + 14, live)
            name = q["n"].upper()
            role = _fit(name, 43, "display", "data_bold", "data")
            text(img, 5, y + (1 if role == "display" else 3), design.fit(name, role, 43), role, ink if me else quiet)
            if q["last"] is not None:
                text(img, 50, y + 1, "LAST %d" % q["last"], "label", quiet)
            if q["d"]:
                text(img, 50, y + 8, "AV %.1f" % average(q), "label", quiet)
            text_right(img, W - 2, y, str(q["left"]), "display_xl", you if me else _dim(ink, 0.75))
            _pips(img, 5, y + 13, q["legs"], s["to"], live)
            if i:
                box(img, 0, y - (gap - 15 + 1) // 2, W - 1, y - (gap - 15 + 1) // 2, c("RULE"))
        return img
    # three or four: everybody down the left, whoever's throwing big on the right
    cur = rows[s["who"]]
    wide = W >= 120
    lw = 78 if wide else W
    dy = max(8, H // max(n, 4 if n > 2 else n))
    for i, q in enumerate(rows):
        y, me = i * dy + (dy - 7) // 2, i == s["who"] and not s["won"]
        if me:
            box(img, 0, y, 1, y + 6, c("LIVE"))
        num = str(q["left"])
        nw = design.font("data_bold").width(num)
        legs = str(q["legs"])
        text_right(img, lw - 3, y, num, "data_bold", c("YOU") if me else c("INK"))
        x = lw - 3 - max(nw, design.font("data_bold").width("501")) - 4
        text_right(img, x, y, legs, "data", c("LIVE"))
        text(img, 4, y, design.fit(q["n"].upper(), "data", x - design.font("data").width(legs) - 7), "data",
             c("INK") if me else c("QUIET"))
    if wide:
        box(img, lw, 0, lw, H - 1, c("RULE"))
        mid = (H - 32) // 2
        text_centre(img, lw + 1, W - 1, mid + 1, design.fit(cur["n"].upper(), "label", W - lw - 3), "label", c("QUIET"))
        text_centre(img, lw + 1, W - 1, mid + 9, str(cur["left"]), "display_xl", c("YOU"))
        if cur["d"]:
            text_centre(img, lw + 1, W - 1, mid + 26, "AV %.1f" % average(cur), "label", c("QUIET"))
    return img


def shot(end: dict, W: int = W0, H: int = H0):
    """GAME SHOT, plainly (the free board's)."""
    img = render.canvas(W, H)
    y = (H - 32) // 2
    text_centre(img, 0, W - 1, y + 5, "GAME SHOT", _fit("GAME SHOT", W - 4, "display", "data_bold"), c("HONOUR"))
    line = "%s WINS %s" % (end["n"].upper(), "THE MATCH" if end["match"] else "THE LEG")
    text_centre(img, 0, W - 1, y + 19, line, _fit(line, W - 2, "data", "label"), c("INK"))
    return img


def night(s: dict, W: int = W0, H: int = H0):
    """The match, once it's over."""
    img = render.canvas(W, H)
    a, b = s["p"][0], s["p"][-1]
    mins = "%d MINUTES" % s.get("mins", 1) if W >= 120 and s.get("mins", 1) > 1 else ""
    if len(s["p"]) == 1:
        design.label(img, a["n"].upper(), mins)
    else:
        design.label(img, "%s %d-%d %s" % (a["n"].upper(), a["legs"], b["legs"], b["n"].upper()), mins)
    dy = max(8, (H - 8) // 3)
    for j, (name, f) in enumerate((("AVERAGE", lambda p: "%.1f" % average(p)), ("MAXIMUMS", lambda p: str(p["max"])),
                                   ("CHECKOUT", lambda p: str(p["out"]) if p["out"] else "-"))):
        y = 8 + j * dy + (dy - 8) // 2
        text_centre(img, 0, W - 1, y + 1, name, "label", c("QUIET"))
        text(img, 2, y, f(a), "data_bold", c("YOU"))
        if len(s["p"]) > 1:
            text_right(img, W - 2, y, f(b), "data_bold", c("INK"))
    return img
