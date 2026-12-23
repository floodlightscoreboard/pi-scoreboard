# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The games room: a game you're playing at home, run from phones and shown on the panel (23 Dec 2026).

One game at a time. **Home › Games** starts it; other phones join by scanning a code on the board (`/g/<code>`),
with no app and nothing leaving the house. Your team's live game still comes first: the game in the room waits
and carries on afterwards. It's all kept in data/room.json, so a restart loses nothing.

    Room    who's in the house, the code, the game that's on, the house table and the best scores
    Game    what each game is built on: its state (saved), what a phone may do, what the panel shows
    RoomScene   the game on the panel, until it ends, your team kicks off or nobody has touched it for a while

The darts scorer is here on the free board (darts.py), beside Quiz night (quiz.py); the rest of the games are the
pack's (gamesroom in premium.py).
"""
from __future__ import annotations

import importlib
import json
import logging
import os
import re
import secrets
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple

from PIL import Image

from . import premium
from .scenes import Scene

log = logging.getLogger(__name__)

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
NAME = re.compile(r"^[A-Za-z0-9 .'\-]{1,10}$")
MAX_NAMES = 16
CODE_FOR = 12 * 3600.0             # a code is good for the evening
IDLE = 25 * 60.0                   # nobody has touched it: the board goes back to its boards (the game's kept)
CHECK = 2.0                        # how often a game on the panel looks whether your team has kicked off
UNDO = 60
W0, H0 = 128, 32                   # what the games are drawn for

# key, title, module, class, what's said under it on Home › Games, Premium
CATALOG = (
    ("darts", "Darts", "darts", "Darts", "501 or 301, up to four players", False),
    ("pool", "Pool", "cuetable", "Pool", "Frames, breaks and the black", True),
    ("tennis", "Table tennis", "tabletennis", "TableTennis", "Serve, deuce and game point worked out", True),
    ("other", "Something else", "tabletennis", "CountUp", "Anything you play to a number", True),
    ("arcade", "Arcade", "arcade", "Arcade", "Keepers, Snake, Keepy-uppy", True),
    ("pens", "Penalties", "penalties", "Penalties", "Two of you, or up to eight against the board", True),
    ("draft", "Draft night", "draftnight", "Draft", "Clock, picks and squads", True),
    ("sweep", "Sweepstake", "sweepstake", "SweepDraw", "Six Nations, a World Cup, the National", True),
)


def clean(name, limit: int = 10) -> str:
    """A name as it's typed, made fit for the panel's letters."""
    s = re.sub(r"[^A-Za-z0-9 .'\-]", "", " ".join(str(name or "").split())).strip()[:limit].strip()
    return s


def fit(img: Image.Image, w: int, h: int) -> Image.Image:
    """A game's picture on this panel: as it is, centred, or two or three times the size on a bigger one."""
    if img.size == (w, h):
        return img
    k = max(1, min(w // img.width, h // img.height))
    if k > 1:
        img = img.resize((img.width * k, img.height * k), 0)
    out = Image.new("RGB", (w, h))
    out.paste(img, ((w - img.width) // 2, (h - img.height) // 2))
    return out


class Game:
    """One game. Its state is `self.s`, plain values that go in the file; pictures are made as they're shown."""
    key, title = "", ""
    players: Tuple[int, int] = (1, 8)
    step = 0.2                     # how often the page is drawn while nothing's moving
    remember = True                # its settings, and who played, are there next time
    quiet = False                  # True: no banners over it, and no corner score (a game of reactions)

    def __init__(self, room: "Room", s: Optional[dict] = None):
        self.room = room
        self.s: dict = s or {}
        self._q: Deque[tuple] = deque()
        self._cur: Optional[tuple] = None
        self.born = time.monotonic()

    def called(self) -> str:
        """What the phone puts at the top."""
        return self.title

    # ------------------------------------------------------------ from the phones (with the room's lock held)
    def begin(self, names: List[str], opts: dict) -> None:
        raise NotImplementedError

    def act(self, a: dict, who: str, host: bool) -> None:
        raise NotImplementedError

    def live(self, msg: str, who: str, host: bool) -> None:
        """A quick one (a slide, a turn, a tap), down the open line."""

    def view(self, who: str, host: bool) -> dict:
        return {}

    def joined(self, name: str) -> None:
        """Somebody has scanned the code and said who they are."""

    @property
    def over(self) -> bool:
        return bool(self.s.get("won"))

    def snap(self) -> None:
        """Remember how things stand, for Undo."""
        keep = {k: v for k, v in self.s.items() if k != "undo"}
        self.s["undo"] = (self.s.get("undo") or [])[-(UNDO - 1):] + [json.dumps(keep)]

    def undo(self) -> None:
        old = self.s.get("undo") or []
        if not old:
            raise ValueError("nothing to take back")
        back = json.loads(old[-1])
        self.room.take_back(self.s, back)
        self.s.clear()
        self.s.update(back, undo=old[:-1])
        self.hush()

    def back(self) -> None:
        """It's on the panel again: a clock starts, a game of reactions counts you in."""

    def away(self) -> None:
        """Something else has the panel (your team's kicked off, say)."""

    # ------------------------------------------------------------ on the panel
    def page(self, t: float) -> Image.Image:
        raise NotImplementedError

    def show(self, fn: Callable[[float], Image.Image], secs: float, step: float = 0.05) -> None:
        """Something that happens: played once, in turn, over the page. Keeps to the clock however long a
        frame takes to draw; when somebody's tapped again since, it hurries to catch up."""
        self._q.append((fn, float(secs), step, self.room.ver))

    def hush(self) -> None:
        self._q.clear()
        self._cur = None

    def busy(self) -> bool:
        return bool(self._q) or self._cur is not None

    def seen(self, now: float) -> bool:
        """Has everything that was to be shown been shown?"""
        return not self._q and (self._cur is None or now - self._cur[3] >= self._cur[1])

    def frame(self, now: float) -> Tuple[Image.Image, float]:
        while True:
            if self._cur is None:
                if not self._q:
                    return self.page(now - self.born), self.step
                fn, secs, step, tap = self._q.popleft()
                self._cur = (fn, secs, step, now, tap)
            fn, secs, step, t0, tap = self._cur
            t = (now - t0) * (1.0 + 0.8 * len({q[3] for q in self._q} - {tap}))
            if t < secs:
                return fn(t), step
            self._cur = None


class Room:
    def __init__(self, app, data_dir: str):
        self.app = app
        self.path = os.path.join(data_dir, "room.json")
        self.lock = threading.RLock()
        self.news = threading.Condition(self.lock)
        self.ver = int(time.time() * 10)
        self.seats: Dict[str, str] = {}                 # a phone -> who's holding it
        self.d: dict = {}
        self.game: Optional[Game] = None
        self._load()

    # ------------------------------------------------------------ keeping it
    def _load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError, RecursionError):
            d = {}
        d = d if isinstance(d, dict) else {}
        d["names"] = [n for n in d.get("names") or [] if isinstance(n, str) and NAME.match(n)][:MAX_NAMES]
        for k in ("table", "bests", "rec", "prefs", "opts"):
            if not isinstance(d.get(k), dict):
                d[k] = {}
        self.d = d
        g = d.get("game")
        if isinstance(g, dict) and isinstance(g.get("s"), dict):
            try:
                self.game = self._make(str(g.get("key")), g["s"])
            except Exception as e:                       # a game from a version that kept it differently
                log.warning("games room: the game that was on couldn't be picked up: %s", e)

    def save(self) -> None:
        self.d["game"] = {"key": self.game.key, "s": self.game.s} if self.game is not None else None
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f)
            os.replace(tmp, self.path)
        except (OSError, TypeError, ValueError) as e:
            log.warning("games room: %s", e)

    def changed(self, save: bool = True) -> None:
        """Something's different: tell the phones that are waiting to hear, and keep it."""
        with self.news:
            self.ver += 1
            if save:
                self.save()
            self.news.notify_all()

    def wait(self, since: int, secs: float) -> None:
        """Until something changes (a phone's page asks and is answered as soon as there's news)."""
        end = time.monotonic() + secs
        with self.news:
            while self.ver == since:
                left = end - time.monotonic()
                if left <= 0:
                    return
                self.news.wait(left)

    # ------------------------------------------------------------ who's here
    def names(self) -> List[str]:
        return list(self.d["names"])

    def add(self, name) -> str:
        name = clean(name)
        if not name or not NAME.match(name):
            raise ValueError("type a name first")
        with self.lock:
            same = next((n for n in self.d["names"] if n.lower() == name.lower()), None)
            if same:
                return same
            if len(self.d["names"]) >= MAX_NAMES:
                raise ValueError("that's %d names already: take one off first" % MAX_NAMES)
            self.d["names"].append(name)
            self.changed()
        return name

    def drop(self, name: str) -> None:
        """Off the list. Their results stay in the house table."""
        with self.lock:
            self.d["names"] = [n for n in self.d["names"] if n != name]
            self.seats = {k: v for k, v in self.seats.items() if v != name}
            self.changed()

    def sit(self, device: str, name) -> str:
        """This phone is that person's, for tonight."""
        device = re.sub(r"[^A-Za-z0-9]", "", str(device or ""))[:20]
        if not device:
            raise ValueError("this phone didn't say which it is: load the page again")
        name = self.add(name)
        with self.lock:
            for k in [k for k, v in self.seats.items() if v == name and k != device]:
                del self.seats[k]                         # (they've picked up another phone)
            if len(self.seats) > 40:
                self.seats.pop(next(iter(self.seats)))
            self.seats[device] = name
            if self.game is not None:
                self.game.joined(name)
            self.changed()
        return name

    def who(self, device: str) -> str:
        return self.seats.get(str(device or ""), "")

    def seated(self) -> List[str]:
        """Who has a phone in their hand, in the order they sat down."""
        return list(dict.fromkeys(self.seats.values()))

    # ------------------------------------------------------------ the code
    def code(self) -> str:
        with self.lock:
            c = self.d.get("code") or {}
            if not (isinstance(c, dict) and c.get("code") and 0 <= time.time() - float(c.get("at") or 0) < CODE_FOR):
                c = {"code": "".join(secrets.choice(CODE_CHARS) for _ in range(4)), "at": time.time()}
                self.d["code"] = c
                self.save()
            return c["code"]

    def check_code(self, code) -> bool:
        c = self.d.get("code") or {}
        try:
            good = bool(c.get("code")) and 0 <= time.time() - float(c.get("at") or 0) < CODE_FOR
        except (TypeError, ValueError, AttributeError):
            return False
        return good and secrets.compare_digest(str(code or "").upper().encode(), str(c["code"]).encode())

    def url(self, path: str = "/G/") -> str:
        """The address in a code on the panel: capitals keep the square small."""
        from .qr import lan_address
        party = (self.app.cfg.get("party") or {}) if isinstance(self.app.cfg, dict) else {}
        port = int((self.app.cfg.get("webUI") or {}).get("port", 80) or 80)
        host = str(party.get("address") or "").strip() or lan_address()
        return ("HTTP://%s%s%s%s" % (host, "" if port == 80 else ":%d" % port, path, self.code())).upper()

    # ------------------------------------------------------------ the game that's on
    def _make(self, key: str, s: Optional[dict] = None) -> Game:
        row = next((r for r in CATALOG if r[0] == key), None)
        if row is None:
            raise ValueError("no such game")
        if row[5]:
            cls = premium.attr(row[2], row[3])
            if cls is None:
                raise ValueError("%s is part of Premium" % row[1])
        else:
            cls = getattr(importlib.import_module("." + row[2], __package__), row[3])
        return cls(self, s)

    def start(self, key: str, names: List[str], opts: Optional[dict] = None) -> Game:
        with self.lock:
            g = self._make(key)
            names = [self.add(n) for n in names]
            names = list(dict.fromkeys(names))
            lo, hi = g.players
            if len(names) < lo:
                raise ValueError("pick who's playing first" if lo == 1 else "pick %d players first" % lo)
            if len(names) > hi:
                raise ValueError("%d players at most" % hi)
            opts = dict(opts or {})
            g.begin(names, opts)
            self.game = g
            if g.remember:                               # what Start means next time, and who
                self.d["opts"][key] = {k: v for k, v in opts.items() if isinstance(v, (str, int, float, bool, list, dict))}
                self.d["last"] = names
            self.d["anyway"] = False
            self.touch()
            self.changed()
        log.info("games room: %s, %d playing", g.title, len(names))
        self.front()
        return g

    def end(self) -> None:
        with self.lock:
            self.game = None
            self.d["anyway"] = False
            self.changed()
        self._nudge()

    def front(self) -> None:
        """On the panel now: whatever's up makes way (your team's live game doesn't)."""
        app = self.app
        app.hold = None
        self._nudge()

    def _nudge(self) -> None:
        wake = getattr(self.app, "wake", None)
        if wake is not None:
            wake.set()

    def touch(self) -> None:
        self.d["at"] = time.time()

    def resting(self) -> bool:
        """Nobody has touched it for a while: kept, but off the panel until somebody does."""
        try:
            return not 0 <= time.time() - float(self.d.get("at") or 0) < IDLE
        except (TypeError, ValueError):
            return True

    def on(self) -> bool:
        return self.game is not None and not self.resting()

    def anyway(self) -> bool:
        """Asked for over your team's live game."""
        return bool(self.d.get("anyway"))

    def label(self) -> str:
        return self.game.title.lower() if self.game is not None else "games"

    def act(self, device: str, a: dict, host: bool) -> None:
        """Something done on a phone to the game that's on."""
        with self.lock:
            g = self.game
            if g is None:
                raise ValueError("no game's on")
            rested = self.resting()
            self.touch()
            g.act(a if isinstance(a, dict) else {}, self.who(device), host)
            self.changed()
        if rested:
            self.front()

    def live(self, device: str, msg: str, host: bool) -> None:
        g = self.game
        if g is not None:
            if time.time() - float(self.d.get("at") or 0) > 5:
                self.touch()
            g.live(msg, self.who(device), host)

    def frame(self, w: int, h: int, now: Optional[float] = None) -> Optional[Tuple[Image.Image, float]]:
        with self.lock:
            g = self.game
            if g is None:
                return None
            img, secs = g.frame(time.monotonic() if now is None else now)
        return fit(img, w, h), secs

    # ------------------------------------------------------------ the house table and the best scores
    def _year(self) -> str:
        return str(self.app.ctx.clock.now().year)

    def won(self, s: dict, game: str, winners: List[str], losers: List[str]) -> None:
        """A game finished: into this year's table. `s` keeps what was written, for Undo."""
        t = self.d["table"].setdefault(self._year(), {}).setdefault(game, {})
        for names, k in ((winners, 0), (losers, 1)):
            for n in names:
                t.setdefault(n, [0, 0])[k] += 1
        s["booked"] = {"year": self._year(), "game": game, "won": list(winners), "lost": list(losers)}

    def take_back(self, now: dict, back: dict) -> None:
        """Undo went back past the end of a game: out of the table again."""
        b = now.get("booked")
        if not b or back.get("booked"):
            return
        t = self.d["table"].get(b["year"], {}).get(b["game"], {})
        for names, k in ((b["won"], 0), (b["lost"], 1)):
            for n in names:
                if n in t:
                    t[n][k] = max(0, t[n][k] - 1)
                    if t[n] == [0, 0]:
                        del t[n]

    def house(self, game: str = "", year: str = "") -> List[tuple]:
        """[(name, won, lost)] for one game this year, best first."""
        t = self.d["table"].get(year or self._year(), {}).get(game, {})
        return sorted(((n, v[0], v[1]) for n, v in t.items()), key=lambda r: (-r[1], r[2], r[0]))

    def table(self) -> dict:
        """Everybody's won and lost at each game this year, for Home › Games."""
        year = self.d["table"].get(self._year(), {})
        games = [(k, title) for k, title, *_ in CATALOG if year.get(k)]
        extra = [(k, k[6:]) for k in year if k.startswith("other:") and year[k]]
        extra += [("keepers", "Keepers")] if year.get("keepers") else []
        cols = games + extra
        people = sorted({n for k, _ in cols for n in year[k]},
                        key=lambda n: (-sum(year[k].get(n, [0, 0])[0] for k, _ in cols), n))
        return {"games": [t for _, t in cols],
                "rows": [{"name": n, "cells": ["%d-%d" % tuple(year[k][n]) if n in year[k] else "" for k, _ in cols]}
                         for n in people]}

    def best(self, game: str, name: str, n: int) -> int:
        """A score on a game with a top three. Where it came: 1, 2, 3, or 0."""
        if n <= 0:
            return 0
        rows = [r for r in self.d["bests"].get(game) or [] if isinstance(r, list) and len(r) == 3]
        old = next((r for r in rows if r[0] == name), None)
        if old is not None and old[1] >= n:
            return 0
        rows = [r for r in rows if r[0] != name] + [[name, int(n), self.app.ctx.clock.now().strftime("%Y-%m-%d")]]
        rows.sort(key=lambda r: (-r[1], r[2]))
        self.d["bests"][game] = rows[:3]
        return next((i + 1 for i, r in enumerate(rows[:3]) if r[0] == name), 0)

    def bests(self, game: str) -> List[tuple]:
        return [(r[0], r[1]) for r in self.d["bests"].get(game) or [] if isinstance(r, list) and len(r) == 3]

    def record(self, game: str, name: str) -> dict:
        """What's kept for somebody at a game (their average, best checkout...)."""
        return self.d["rec"].setdefault(game, {}).setdefault(name, {})

    # ------------------------------------------------------------ what a phone shows
    def view(self, device: str = "", host: bool = False) -> dict:
        with self.lock:
            me, g = self.who(device), self.game
            out = {"ok": True, "ver": self.ver, "me": me, "names": self.names(), "host": host,
                   "seated": self.seated(), "game": None}
            if g is not None:
                v = g.view(me, host)
                v.update(key=g.key, title=g.called(), over=g.over)
                out["game"] = v
                out["waiting"] = self._waiting()
                out["resting"] = self.resting()
            if host:
                have = premium.installed()
                out.update(last=[n for n in self.d.get("last") or [] if n in self.d["names"]], opts=self.d["opts"],
                           prefs=self.d["prefs"], table=self.table(),
                           catalog=[{"key": k, "title": t, "about": a, "premium": p and not have}
                                    for k, t, _, _, a, p in CATALOG], pack=have)
                more = premium.attr("gamepages", "extra")
                if more is not None:
                    try:
                        out.update(more(self.app))
                    except Exception as e:
                        log.warning("games page: %s", e)
            else:
                visit = premium.attr("gamepages", "visit")
                if visit is not None:
                    out["visit"] = visit(self.app, me)
        return out

    def _waiting(self) -> bool:
        try:
            return bool(self.app.room_waits())
        except Exception:
            return False


class RoomScene(Scene):
    """The game on the panel. `direct`: each picture is drawn as it's needed, never one ahead, so a tap shows
    on the very next one."""
    direct = True

    def __init__(self, app, room: Room):
        self.app, self.room = app, room

    def frames(self, w, h):
        room, app = self.room, self.app
        looked, game = time.monotonic(), None
        try:
            while room.on():
                now = time.monotonic()
                if now - looked >= CHECK:
                    looked = now
                    if app.room_waits() or app.room_break():
                        return
                if room.game is not game:
                    game = room.game
                    if game is not None:
                        with room.lock:
                            game.back()
                item = room.frame(w, h, now)
                if item is None:
                    return
                yield item
        finally:
            if game is not None and game is room.game:
                with room.lock:
                    game.away()
