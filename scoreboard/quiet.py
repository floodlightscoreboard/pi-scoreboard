# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Quiet scenes (W50, 28 Dec 2026): what the panel does on an evening with nothing on.

A breather between the fixtures, not a replacement for them: a floodlit ground after everyone's gone home (it rains
there when it's raining outside) or a log fire; with Premium, the view from a window with your own sky and weather, an
aquarium, and the northern lights (the pack's quietscenes.py). The time's always in the corner.

- **When:** from 7pm, when nothing's live on your league boards and none of your teams plays in the next two hours: one
  scene of about 45 seconds every ten minutes, between boards. From 9.30pm, once an hour has gone by without a game,
  the scenes get two minutes each with the clock and Coming up in between, until Night mode, the Ember clock or the
  screen's own bedtime.
- **It gives way:** a kick-off or a goal ends the scene there and then.
- **On all evening:** pick one on the phone (Home › Scenes) and it stays, until you stop it or 5am. A game of yours
  still takes over ten minutes before kick-off, and the scene comes back afterwards. Bins and weather warnings still
  come round, every ten minutes.
- **Off:** `quietScenes: {show: "off"}`; `now` keeps to now and then, without the late evening.

The fire and the ground are drawn on a computer (tools/make_quiet_art.py) and only played here; rain and snow are drawn
as they fall. A scene costs the Pi about as much as the December snow.

Settings: `quietScenes: {show: evening|now|off, from: "19:00", late: "21:30", every: 10m, scenes: []}` (no scenes = all
the board has). What's picked is kept in data/quiet.json."""
from __future__ import annotations

import json
import logging
import math
import os
import random
import time
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image

from . import design, premium, render
from .design import ident, text
from .scenes import Scene

log = logging.getLogger(__name__)

W0, H0 = 128, 32
ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art")
# key, name, what it is, Premium
SCENES = (("ground", "The empty ground", "Floodlights, and nobody there. It rains when it’s raining outside", False),
          ("fire", "Log fire", "For winter evenings", False),
          ("window", "Out of the window", "Your sky, your weather, sunset and the moon", True),
          ("aquarium", "Aquarium", "The striped fish wear your team’s colours", True),
          ("aurora", "Northern lights", "Over the hills, all year round", True))
NAMES = {k: n for k, n, _, _ in SCENES}
SHORT, LONG = 45.0, 120.0               # seconds: now and then, and late on
GAP = timedelta(hours=2)                # one of your teams playing within this: not a quiet evening
SETTLED = 3600.0                        # seconds without a live game before the late evening starts
MORNING = 5 * 60                        # minutes after midnight: a scene that's been picked is let go
LOOK = 30.0                             # how often the poller looks at what's on
WINTER = (10, 11, 12, 1, 2, 3, 4)       # the fire takes its turn in these months (picked, it burns all year)


# ================================================================== drawing helpers, the pack's scenes use them too
class Film:
    """Pictures of 128 by 32, one under the other, that join up at the ends."""

    def __init__(self, path: str, long_: float):
        with Image.open(path) as im:
            self.im = im.convert("P") if im.mode != "P" else im.copy()
        self.n, self.long = self.im.height // H0, long_

    def picture(self, i: int) -> Image.Image:
        i %= self.n
        return self.im.crop((0, i * H0, W0, i * H0 + H0)).convert("RGB")

    def at(self, t: float, melt: bool = False) -> Image.Image:
        """The picture at t seconds; `melt` runs each into the next, for ones drawn a quarter of a second apart."""
        q = (t % self.long) / self.long * self.n
        i = int(q)
        return Image.blend(self.picture(i), self.picture(i + 1), q - i) if melt else self.picture(i)


@lru_cache(maxsize=8)
def _time_layer(s: str, col: tuple) -> Tuple[Image.Image, Image.Image]:
    f = design.font("data_bold")
    im = render.canvas(f.width(s) + 2, 10).convert("RGB")
    for a, b in ((0, 1), (2, 1), (1, 0), (1, 2), (2, 2), (0, 0), (2, 0), (0, 2)):
        text(im, a, b, s, "data_bold", ident("WHITE"))
    mask = im.convert("L").point([0] + [255] * 255)
    im = render.canvas(im.width, im.height).convert("RGB")
    text(im, 1, 1, s, "data_bold", col)
    return im, mask


def put_time(img: Image.Image, s: str, col: tuple, x: Optional[int] = None, y: int = 2) -> Image.Image:
    im, mask = _time_layer(s, tuple(col))
    img.paste(im, ((126 - im.width + 1) if x is None else x - 1, y - 1), mask)
    return img


def px(img: Image.Image, x: float, y: float, col, k: float = 1.0):
    """One dot, k of the way to a colour."""
    x, y = int(x), int(y)
    if 0 <= x < img.width and 0 <= y < img.height:
        if k < 1:
            was = img.getpixel((x, y))
            col = tuple(int(a + (b - a) * k) for a, b in zip(was, col))
        img.putpixel((x, y), tuple(int(v) for v in col))


class Sky:
    """The weather outside, as a scene needs it: how much cloud, rain and snow, 0 to 1."""

    def __init__(self, cloud: float = 0.3, wet: float = 0.0, snow: float = 0.0, thunder: bool = False,
                 place: Optional[Tuple[float, float]] = None):
        self.cloud, self.wet, self.snow, self.thunder, self.place = cloud, wet, snow, thunder, place


def sky_from(code: Optional[int], mm: Optional[float], place=None) -> Sky:
    """From a weather code (WMO's, as metno.py gives it) and the millimetres due this hour."""
    c = 3 if code is None else int(code)
    cloud = {0: 0.08, 1: 0.28, 2: 0.5}.get(c, 0.92)
    hard = {51: .3, 53: .45, 55: .6, 61: .4, 63: .65, 65: 1.0, 80: .4, 81: .65, 82: 1.0, 95: .9, 66: .5, 67: .8, 56: .3, 57: .5}.get(c, 0.0)
    if hard and mm:
        hard = max(0.3, min(1.0, 0.3 + mm / 5.0))
    snow = {71: .4, 73: .7, 75: 1.0, 77: .4, 85: .5, 86: 1.0}.get(c, 0.0)
    return Sky(cloud, hard, snow, c >= 95, place)


# ================================================================== the free scenes
def fire(app) -> Callable:
    film = Film(os.path.join(ART, "quiet_fire.png"), 12.0)
    warm = ident("SCENE_FIRE")

    def draw(t: float, clock: str, sky: Sky) -> Image.Image:
        return put_time(film.at(t), clock, warm)
    draw.delay = 0.08                                        # type: ignore
    return draw


def ground(app) -> Callable:
    film = Film(os.path.join(ART, "quiet_ground.png"), 1.0)
    dry, air = film.picture(0), film.picture(1).convert("L")
    shine = 64 / 9.0
    drops = [(q.random() * 36, 40 + q.random() * 22, q.random() * 140) for q in map(random.Random, range(150))]
    flakes = [(q.random() * 34, 4 + q.random() * 6, q.random() * 128) for q in map(random.Random, range(90))]
    cold, spray, white, ink = ident("SCENE_RAIN"), ident("SCENE_SPRAY"), ident("SCENE_SNOW"), ident("SCENE_TIME")
    lit = air.load()

    def draw(t: float, clock: str, sky: Sky) -> Image.Image:
        img = dry.copy()
        if sky.wet > 0:
            wet = film.picture(2 + int(t / shine * 40) % 40)
            img = wet if sky.wet >= .6 else Image.blend(dry, wet, .4 + sky.wet)
            for y0, v, x0 in drops[:int(150 * sky.wet)]:
                y = (y0 + t * v) % 36 - 2
                x = (x0 - y * .2) % 134 - 3
                if 0 <= x < W0 and 0 <= y < H0:
                    k = min(.85, .10 + 1.38 * lit[int(x), int(y)] / 255.0)
                    px(img, x, y, cold, k)
                    px(img, x - .2, y + 1, cold, k * .65)
            for i in range(int(16 * sky.wet)):
                q = random.Random(i + int(t * 7) * 31)
                px(img, q.randrange(W0), q.randrange(18, H0), spray, .55)
        if sky.snow > 0:
            for i, (y0, v, x0) in enumerate(flakes[:int(90 * sky.snow)]):
                y = (y0 + t * v) % 34 - 1
                x = (x0 + math.sin(t * 1.2 + i) * 2 + t * 1.5) % W0
                k = .25 + .75 * lit[int(x), max(0, min(31, int(y)))] / 255.0
                px(img, x, y, white, k)
        return put_time(img, clock, ink, x=64 - design.font("data_bold").width(clock) // 2, y=3)
    draw.delay = 0.08                                        # type: ignore
    return draw


FREE = {"fire": fire, "ground": ground}


def makers() -> Dict[str, Callable]:
    """Every scene this board has: key -> what makes its drawing."""
    out: Dict[str, Callable] = dict(FREE)
    more = premium.module("quietscenes")
    if more is not None:
        out.update(more.SCENES)
    return {k: out[k] for k, _, _, _ in SCENES if k in out}


class Playing(Scene):
    """One scene, for so many seconds or for as long as `still()` says (asked twice a second)."""

    def __init__(self, draw: Callable, clock: Callable[[], str], sky: Callable[[], Sky], seconds: Optional[float],
                 still: Callable[[], bool] = lambda: True, start: float = 0.0):
        self.draw, self.clock, self.sky, self.seconds, self.still, self.start = draw, clock, sky, seconds, still, start

    def frames(self, W, H):
        k = max(1, min(W // W0, H // H0))                    # twice the size on a panel with room for it
        t0 = asked = time.monotonic()
        delay = getattr(self.draw, "delay", 0.1)
        while True:
            now = time.monotonic()
            t = now - t0
            if self.seconds is not None and t >= self.seconds:
                return
            if now - asked >= 0.5:
                asked = now
                if not self.still():
                    return
            img = self.draw(self.start + t, self.clock(), self.sky())
            if (W, H) != (W0, H0):
                if k > 1:
                    img = img.resize((W0 * k, H0 * k), Image.NEAREST)
                out = render.canvas(W, H).convert("RGB")
                out.paste(img, ((W - img.width) // 2, (H - img.height) // 2))
                img = out
            yield img, delay


def still_picture(app, key: str) -> Optional[bytes]:
    """A scene as it looks now, for the phone: six dots to a dot."""
    import io
    make = makers().get(key)
    if make is None:
        return None
    q = app.quiet
    sky = q.sky if q.sky.place is not None or key != "window" else Sky(0.35, place=(52.0, -1.0))
    img = make(app)(7.0, q.clock(), sky).resize((W0 * 6, H0 * 6), Image.NEAREST)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


# ================================================================== when
class QuietScenes:
    def __init__(self, app, path: Optional[str] = None):
        self.app, self.ctx, self.path = app, app.ctx, path
        self.show, self.start, self.late, self.every, self.chosen = "evening", 19 * 60, 21 * 60 + 30, 600.0, []
        self.picked: Optional[dict] = None                   # {"scene", "until"}: on until then
        self.sky = Sky()
        self.calm = False                                    # nothing on, as of the poller's last look
        self.last_live = time.monotonic() - 1e6              # when a game was last seen in progress
        self._looked = self._weather = -1e9
        self._last = -1e9                                    # when a scene was last shown
        self._turn = 0
        self._drawn: Dict[str, Callable] = {}
        self._load()

    def configure(self, cfg: Optional[dict], app_cfg: Optional[dict] = None):
        cfg = cfg or {}
        from .config import duration
        show = cfg.get("show", "evening")
        self.show = "off" if show is False or str(show).lower() == "off" else "now" if str(show).lower() == "now" else "evening"
        self.start = self.app._hm(cfg.get("from"), "19:00")
        self.late = self.app._hm(cfg.get("late"), "21:30")
        self.every = max(120.0, duration(cfg.get("every"), 600.0))
        self.chosen = [k for k in NAMES if k in [str(x).strip().lower() for x in cfg.get("scenes") or []]]
        self._weather = -1e9
        if self.picked is not None and self.picked["scene"] not in makers():
            self.picked = None

    # ---- kept through a restart
    def _load(self):
        from . import statefile as sf
        d = sf.dict_of(sf.dict_of(sf.read(self.path)).get("picked")) if self.path else {}
        try:
            if d.get("scene") in NAMES:
                self.picked = {"scene": d["scene"], "until": datetime.fromisoformat(d["until"])}
        except (KeyError, TypeError, ValueError):
            self.picked = None

    def _save(self):
        if not self.path:
            return
        p = self.picked
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"picked": {"scene": p["scene"], "until": p["until"].isoformat()} if p else None}, f)
            os.replace(self.path + ".tmp", self.path)
        except OSError as e:
            log.warning("quiet scenes: couldn't save: %s", e)

    # ---- the time and the weather
    def now(self) -> datetime:
        return self.ctx.clock.local(self.ctx.clock.now())

    def clock(self) -> str:
        h24 = bool((self.app.cfg.get("sportsDefaults") or {}).get("enable24Hour", True))
        s = self.now().strftime("%H:%M" if h24 else "%I:%M")
        return s if h24 else s.lstrip("0")

    def _look_outside(self):
        """The hour's weather, from the forecast the weather board has already asked for; the rain radar knows better."""
        from . import metno, sun
        at = sun.coords(self.app.cfg)
        if at is None:
            self.sky = Sky()
            return
        f = metno.forecast(self.ctx, at[0], at[1]) or {}
        hourly, cur = f.get("hourly") or {}, f.get("current") or {}
        mm = (hourly.get("precipitation") or [None])[0]
        sky = sky_from(cur.get("weather_code"), mm, at)
        radar = getattr(self.ctx, "radar", None)
        o = radar.outlook() if radar is not None else None
        if o is not None and not sky.snow:
            sky.wet = max(sky.wet, .5) if o["now"] else 0.0
            sky.cloud = max(sky.cloud, .85) if o["now"] else sky.cloud
        self.sky = sky

    # ---- what's on (from the poller)
    def tick(self):
        mono = time.monotonic()
        if mono - self._looked < LOOK or (self.show == "off" and self.picked is None):
            return
        self._looked = mono
        if self.picked is not None and self.now() >= self.picked["until"]:
            self.stop()
        if self.picked is None and not self.hours():
            return
        if mono - self._weather > 300:
            self._weather = mono
            try:
                self._look_outside()
            except Exception as e:
                log.debug("quiet scenes: the weather: %s", e)
        live = self._live()
        if live:
            self.last_live = mono
        self.calm = not live and not self._yours_soon()

    def _live(self) -> bool:
        """A game in progress on one of your league boards."""
        for b in list(self.app.boards):
            if getattr(b, "kind", "") != "league" or not b.enabled:
                continue
            try:
                if any(g.live for g in b._filter(b._scoreboard().games)):
                    return True
            except Exception as e:
                log.debug("quiet scenes: %s: %s", getattr(b, "name", "?"), e)
        return False

    def _yours_soon(self) -> bool:
        now = self.ctx.clock.now()
        try:
            return any(fx.game.state == "in" or (fx.game.state == "pre" and fx.game.start is not None
                                                 and timedelta(0) <= fx.game.start - now <= GAP)
                       for fx in self.ctx.matchday._candidates())
        except Exception as e:
            log.debug("quiet scenes: your games: %s", e)
            return True

    def on_event(self, ev):
        """A kick-off or a score, the moment it's seen."""
        self.last_live, self.calm = time.monotonic(), False

    # ---- which, and when
    def available(self) -> List[str]:
        """The scenes that take turns: the ones chosen, or all of them."""
        have = [k for k in makers() if k != "window" or self.sky.place is not None]
        want = [k for k in have if k in self.chosen] if self.chosen else have
        if not self.chosen and self.now().month not in WINTER:
            want = [k for k in want if k != "fire"] or want
        return want

    def hours(self) -> bool:
        """It's evening: from `from` until 5 in the morning."""
        n = self.now()
        return self.show != "off" and self.app._within(n.hour * 60 + n.minute, self.start, MORNING)

    def evening(self) -> bool:
        """...and quiet."""
        return self.hours() and self.calm and bool(self.available())

    def due(self) -> bool:
        return self.evening() and not self.settled() and time.monotonic() - self._last >= self.every

    def settled(self) -> bool:
        """Late enough, and long enough after the last game, for the scenes to have the evening."""
        n = self.now()
        return self.show == "evening" and self.evening() and self.app._within(n.hour * 60 + n.minute, self.late, MORNING) \
            and time.monotonic() - self.last_live >= SETTLED

    def next(self) -> str:
        have = self.available()
        self._turn += 1
        return have[self._turn % len(have)]

    def drawing(self, key: str) -> Callable:
        """A scene's drawing, made the first time it's wanted; one is kept, so the others' pictures don't fill the memory."""
        if key not in self._drawn:
            self._drawn = {key: makers()[key](self.app)}
        return self._drawn[key]

    def scene(self, key: str, seconds: Optional[float], still: Callable[[], bool]) -> Playing:
        self._last = time.monotonic() + (seconds or 0)
        return Playing(self.drawing(key), self.clock, lambda: self.sky, seconds, still, random.random() * 60)

    # ---- picked on the phone
    def pick(self, key: str) -> dict:
        if key not in makers():
            raise ValueError("that scene isn't on this board")
        n = self.now()
        until = n.replace(hour=5, minute=0, second=0, microsecond=0)
        self.picked = {"scene": key, "until": until if until > n else until + timedelta(days=1)}
        self._looked = -1e9
        self._save()
        log.info("quiet scenes: %s, picked", key)
        return self.info()

    def stop(self) -> dict:
        self.picked = None
        self._save()
        return self.info()

    def info(self) -> dict:
        have = makers()
        return {"show": self.show, "from": "%02d:%02d" % divmod(self.start, 60), "late": "%02d:%02d" % divmod(self.late, 60),
                "picked": self.picked["scene"] if self.picked else "",
                "scenes": [{"key": k, "name": n, "about": a, "premium": p, "have": k in have, "on": k in self.chosen or not self.chosen}
                           for k, n, a, p in SCENES],
                "place": self.sky.place is not None or self._placed()}

    def _placed(self) -> bool:
        from . import sun
        return sun.coords(self.app.cfg) is not None
