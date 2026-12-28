# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Show me: any match-day feature, played on the panel now with made-up teams (23 Dec 2026).

Each switch in Setup › Match day and alerts has a **Show me** button, so an owner sees what a
feature does before deciding, in any week of the year. Everything in a sample is made up: the clubs,
the players and the competitions (testcards.PHOTO_TEAMS), and nothing about it is remembered.

    keys(app)            the settings that have one ("matchDay.tifo"...): the free board's here, the
                         pack's in samples.py
    play(app, key)       on the panel now (a few seconds, once). ValueError says why not
    stop(app)
    still(app, key)      one frame of it, for the pictures on the phone (/show)

Never over your own live game, like the tour. Banners, celebrations and the retro look stay off it.
"""
from __future__ import annotations

import io
import logging
import threading
from typing import Callable, Dict, Iterator, List, Optional

from PIL import Image, ImageChops, ImageDraw

from . import design, premium, render
from .scenes import Scene

log = logging.getLogger(__name__)

SOURCE = "showme"
W0, H0 = 128, 32
_lock = threading.Lock()
_turn = [0]


# ------------------------------------------------------------------ the free board's samples
def _live(app, g, lg, plays, favs, secs: float, key: str = "epl", step: float = 0.25) -> Iterator[tuple]:
    md = app.ctx.matchday
    for i in range(int(secs / step)):
        yield md.live_frame(g, key, lg, plays, favs, 3.0 + i * step), step


def _world():
    from . import showcase
    w = showcase._world()
    har, iro, fen, cal = w["teams"][:4]
    return w, har, iro, fen, cal


def _kick_off(app):
    """The free board's part of the show: the kick-off clock (the pack's sample takes this one's place)."""
    from datetime import timedelta
    from .matchcards import kickoff_drawer
    from .showcase import _game
    w, har, iro, _, _ = _world()
    g = _game("sm0", har, iro, "", "", app.ctx.clock.now(), "pre", period=0,
              start=app.ctx.clock.now() + timedelta(minutes=14, seconds=37))
    draw = kickoff_drawer(app.ctx, g, "epl", "soccer", har, iro, "KO 15:00", 7200.0)
    for _ in range(12):
        yield draw(), 0.5


def _live_card(app):
    from .showcase import _game, _play
    w, har, iro, _, _ = _world()
    now = app.ctx.clock.now()
    p1 = [_play("goal", har, "Leo Dubois", 23)]
    p2 = p1 + [_play("goal", iro, "Jan Novak", 41)]
    yield from _live(app, _game("sm1", har, iro, "1", "0", now, clock="38'", period=1, plays=p1), w["foot"], p1, [har.abbr], 3)
    yield from _live(app, _game("sm2", har, iro, "1", "1", now, clock="71'", plays=p2), w["foot"], p2, [har.abbr], 3)


def _edges(app):
    from . import glance, tables
    w, har, iro, fen, cal = _world()
    ash, mor = w["teams"][4:6]
    rows = [{"abbr": t.abbr, "name": t.short_name, "full_name": t.name, "id": t.id, "rank": i + 1, "played": "17",
             "won": "", "drawn": "", "lost": "", "diff": "+%d" % (30 - 5 * i), "points": str(41 - 2 * i), "bp": "", "pf": "",
             "tries": ""} for i, t in enumerate((ash, har, mor, fen, iro, cal))]
    cols = {t.abbr: [render.hex_color(t.color)] for t in w["teams"]}
    keep = design.margin() > 1
    design.set_edges(True)
    try:
        for state, word in (("win", "WINNING 1-0"), ("level", "LEVEL 1-1"), ("lose", "LOSING 1-2")):
            img = tables.window_frame(word, rows, lambda r: cols.get(r.get("abbr"), [render.GREY]), [har.abbr], W0, H0)
            yield glance.draw(img, (state, False), (state, False)), 2.5
    finally:
        design.set_edges(keep)


def _subs(app):
    from . import touchline
    yield from touchline.sub_frames({"clock": "67'", "off_no": "9", "off": "DUBOIS", "on_no": "19", "on": "PIKE"}, "HAR")


def _added(app):
    from . import touchline
    yield from touchline.added_frames(4)


def _crowd(app):
    from . import touchline
    yield from touchline.crowd_frames(31482, "Alex Marsh")


def _sin_bin(app):
    from .showcase import _game, _play
    w, _, _, fen, cal = _world()
    plays = [_play("try", fen, "Callum Reid", 12), _play("yellow", cal, "Owen Pratt", 48, 2)]
    now = app.ctx.clock.now()
    for clock in ("52'", "57'"):
        g = _game("sm3" + clock, fen, cal, "17", "14", now, clock=clock, plays=plays)
        yield from _live(app, g, w["rugby"], plays, [fen.abbr], 3, "prem")


def _two_legs(app):
    import dataclasses
    from . import legs
    from .showcase import _game
    w, har, iro, _, _ = _world()
    g = dataclasses.replace(_game("sm4", har, iro, "1", "0", app.ctx.clock.now(), clock="71'"),
                            note="2nd Leg", agg={"home": 3, "away": 2}, round="semifinals")
    legs._FIRST[g.id] = (2, 2)
    yield from legs.tie_frames(app.ctx, g, "epl", w["foot"], [har.name], W0, H0)


def _spins(app):
    from . import motion
    from .showcase import _game
    w, har, iro, _, _ = _world()
    g = _game("sm5", har, iro, "0", "0", app.ctx.clock.now(), clock="1'", period=1)
    with motion.forced():
        for i in range(50):
            yield app.ctx.matchday.live_frame(g, "epl", w["foot"], [], [har.abbr], i * 0.06), 0.06


def _corner(app):
    """Another board during your game: the corner, a goal growing out of it, then a full board and its strip."""
    from . import corner, tables
    from .cards import club_colour
    w, har, iro, fen, cal = _world()
    b = {"left": har.abbr, "right": iro.abbr, "lc": club_colour(har, "soccer"), "rc": club_colour(iro, "soccer"),
         "rs": "0", "last": "DUBOIS 23'"}
    page = render.canvas(W0, H0)
    design.label(page, "NOW PLAYING", "0:40")
    design.text(page, 1, 10, "UNDER THE LIGHTS", "data_bold", design.c("INK"))
    design.box(page, 1, 31, 126, 31, design.c("RULE"))
    design.box(page, 1, 31, 40, 31, design.c("LIVE"))

    def put(goals: str, clock: str, lit: str = ""):
        pic = corner.strip(dict(b, ls=goals, clock=clock), lit)
        x, y, _, _ = corner.spot(page, pic.width, pic.height)
        out = page.convert("RGB")
        out.paste(pic, (x, y))
        return out, (x, y, pic.width, pic.height)
    yield put("0", "22'")[0], 2.0
    for i in range(7):
        yield put("1", "23'", "left" if i % 2 == 0 else "")[0], 0.16
    img, r = put("1", "23'")
    for i in list(range(1, 8)) + [7, 7, 7] + list(range(7, 0, -1)):
        yield corner.grown(img, r, i / 7.0, b["lc"]), 0.05
    yield img, 2.0
    rows = [{"abbr": t.abbr, "name": t.short_name, "full_name": t.name, "id": t.id, "rank": i + 1, "played": "17", "won": "",
             "drawn": "", "lost": "", "diff": "+%d" % (30 - 5 * i), "points": str(41 - 2 * i), "bp": "", "pf": "", "tries": ""}
            for i, t in enumerate((fen, har, cal, iro))]
    full = tables.window_frame("TABLE", rows, lambda q: [render.GREY], [har.abbr], W0, H0).convert("RGB")
    b.update(ls="1", clock="24'")
    yield full, 1.0
    for k in [i / 6.0 for i in range(1, 7)]:
        yield corner.lower(full, b, k), 0.05
    yield corner.lower(full, b, 1.0), 2.4
    for k in [i / 6.0 for i in range(5, -1, -1)]:
        yield corner.lower(full, b, k), 0.05
    yield full, 0.6


def _typed(app):
    from . import typedresults as tr
    w, har, iro, fen, cal = _world()
    ash, mor = w["teams"][4:6]
    rows = [((tr._name(a, W0, tr._score(x, True)), x, tr._name(b, W0, tr._score(y, True)), y, 0 if a is har else -1),
             tr._names(a, W0), tr._names(b, W0)) for a, x, b, y in ((har, 3, iro, 1), (fen, 0, cal, 0), (ash, 7, mor, 0))]
    yield from tr.frames(rows, "SATURDAY", "16:52", w["foot"].short.upper())


def _lights(app):
    from . import lightsout
    from .design import c
    yield from lightsout.start_frames("HARBOUR GRAND PRIX", ["HAL", "MOR", "SAN"], 1.4, formation_secs=2.0, seed=2)
    rows, best = lightsout.gains([("HAL", 1), ("SAN", 2), ("MOR", 3), ("ORT", 7)], {"HAL": 1, "MOR": 2, "SAN": 3, "ORT": 11})
    for r, col in zip(rows, (c("INK"), c("YOU"), c("LIVE"))):
        r["colour"] = col
    t = 0.0
    for img, secs in lightsout.lap1_frames(rows, best):
        if t < 5:
            yield img, min(secs, 5 - t)
        t += secs


def _call(app):
    """A call to half past eleven, a goal during it, and the news afterwards."""
    from . import oncall
    words = oncall.clean_words((app.cfg.get("onCall") or {}).get("words")) or oncall.WORDS
    for lit, d in oncall.FLICKER[:-1]:
        yield oncall.sign(words, "CALL_RED", lit, "FREE AT 11:30", "30 MIN"), d
    for m in (30, 24, 12, 3):
        yield oncall.sign(words, "CALL_RED", 1.0, "FREE AT 11:30", "%d MIN" % m), 0.9
    yield oncall.sign("NEARLY", "CALL_AMBER", 1.0, "FREE IN", "2 MIN"), 1.6
    for lit, d in oncall.FLICKER[2:-1]:
        yield oncall.sign("COME IN", "CALL_GREEN", lit), d
    yield oncall.sign("COME IN", "CALL_GREEN"), 2.0
    from .showcase import _game, _play
    w, har, iro, _, _ = _world()
    plays = [_play("goal", har, "Tom Hart", 58), _play("goal", iro, "Ben Cole", 71)]
    g = _game("sc1", har, iro, "2", "1", app.ctx.clock.now(), clock="74'", plays=plays)
    yield oncall.missed_card("", w["foot"], g, True), 5.0


def _scenes(app):
    """A few seconds of each scene this board has."""
    from . import quiet
    q = getattr(app, "quiet", None)
    clock = q.clock() if q is not None else "21:47"
    for key, make in quiet.makers().items():
        sky = quiet.Sky(0.9, 0.8) if key == "ground" else quiet.Sky(0.35, place=(52.0, -1.0))
        draw = make(app)
        for i in range(40):
            yield draw(20 + i * 0.1, clock, sky), 0.1


FREE: Dict[str, Callable] = {
    "onCall.words": _call, "quietScenes.show": _scenes,
    "matchDay.lightsOut": _lights,
    "matchDay.cornerScore": _corner, "matchDay.typedResults": _typed,
    "matchDay.enabled": _kick_off, "matchDay.liveCard": _live_card, "glance.enabled": _edges, "matchDay.subsBoard": _subs,
    "matchDay.addedTimeBoard": _added, "matchDay.crowdCard": _crowd, "matchDay.sinBin": _sin_bin,
    "matchDay.twoLegs": _two_legs, "display.motion": _spins,
}


def _samples() -> Dict[str, Callable]:
    pack = premium.module("samples")
    return dict(FREE, **(pack.SAMPLES if pack is not None else {}))


def keys(app) -> List[str]:
    if app.display.width < W0 or app.display.height < H0:
        return []
    return sorted(_samples())


# ------------------------------------------------------------------ on the panel
def _fitted(img: Image.Image, W: int, H: int) -> Image.Image:
    if img.size == (W, H):
        return img.convert("RGB")
    out = Image.new("RGB", (W, H))
    out.paste(img, ((W - img.width) // 2, (H - img.height) // 2))
    return out


def frames(app, key: str) -> Iterator[tuple]:
    """The sample in the Floodlight look, in the middle of the panel."""
    make = _samples().get(key)
    if make is None:
        raise ValueError("there's nothing to show for that one")
    keep = design.style()
    design.set_style("floodlight")
    try:
        for img, secs in make(app):
            yield _fitted(img, app.display.width, app.display.height), max(0.03, float(secs or 0.03))
    finally:
        design.set_style(keep)


class Sample(Scene):
    """One sample. A newer one (or Stop) ends it, and while it's up `app.showing_me` says which it is."""

    def __init__(self, app, key: str, make: Callable[[], Iterator[tuple]], turn: int):
        self.app, self.key, self.make, self.turn = app, key, make, turn

    def frames(self, w, h):
        if self.turn != _turn[0]:
            return
        self.app.showing_me = self.key
        try:
            for f in self.make():
                if self.turn != _turn[0]:
                    return
                yield f
        finally:
            if self.app.showing_me == self.key and self.turn == _turn[0]:
                self.app.showing_me = ""


def why_not(app) -> str:
    """Why nothing can go on the panel just now, or ""."""
    if not app.screen_on():
        return "The screen is off. Turn it on from Home first."
    if app._fav_playing():
        return "Your team is playing. This is back after full time."
    return ""


def put_on(app, key: str, make: Callable[[], Iterator[tuple]], source: str = SOURCE) -> None:
    no = why_not(app)
    if no:
        raise ValueError(no)
    with _lock:
        _turn[0] += 1
        app.show_scene(Sample(app, key, make, _turn[0]), "made-up teams" if source == SOURCE else source, source)


def play(app, key: str) -> None:
    if key not in keys(app):
        raise ValueError("Show me needs a panel at least 128 dots wide." if app.display.width < W0
                         else "There's nothing to show for that one.")
    put_on(app, key, lambda: frames(app, key))
    log.info("show me: %s", key)


def tour(app) -> None:
    """The 60-second tour (the pack's tour.py)."""
    t = premium.module("tour")
    if t is None or app.display.width < W0 or app.display.height < H0:
        raise ValueError("The tour needs Premium, and a panel at least 128 dots wide.")
    fit = lambda: ((_fitted(img, app.display.width, app.display.height), d) for img, d in t.frames(app))  # noqa: E731
    put_on(app, "tour", fit, "tour")
    log.info("the 60-second tour")


def stop(app) -> None:
    with _lock:
        up = bool(app.showing_me)
        _turn[0] += 1
        app.showing_me = ""
    if up:
        app.wake.set()


# ------------------------------------------------------------------ pictures for the phone
LEVEL_PICTURE = {"essential": ("matchDay.liveCard", 1.0), "recommended": ("matchDay.goalReplay", 3.0),
                 "full": ("matchDay.tifo", 5.5)}
_pictures: Dict[str, bytes] = {}


def still(app, key: str, at: Optional[float] = None) -> Optional[Image.Image]:
    """The frame `at` seconds in (or the last one), at 128x32."""
    img, t = None, 0.0
    for img, secs in _samples()[key](app):
        t += secs
        if at is not None and t > at:
            break
    return img


def leds(img: Image.Image, k: int = 6) -> Image.Image:
    """The panel as you'd see it: each dot a round light, with a little of its glow between them."""
    s = 8
    one = Image.new("L", (k * s, k * s), 88)
    ImageDraw.Draw(one).ellipse([s // 4, s // 4, k * s - s // 4 - 1, k * s - s // 4 - 1], fill=255)
    one = one.resize((k, k), Image.LANCZOS)
    row = Image.new("L", (img.width * k, k))
    for x in range(img.width):
        row.paste(one, (x * k, 0))
    mask = Image.new("L", (img.width * k, img.height * k))
    for y in range(img.height):
        mask.paste(row, (0, y * k))
    lift = [min(255, int(255 * (i / 255) ** 0.82 * 1.04)) if i > 10 else i for i in range(256)] * 3
    big = img.convert("RGB").point(lift).resize(mask.size, Image.NEAREST)
    return ImageChops.multiply(big, Image.merge("RGB", (mask, mask, mask)))


def level_picture(app, level: str) -> bytes:
    """The PNG on /show and Home's card for a level, drawn once."""
    if level not in _pictures:
        key, at = LEVEL_PICTURE[level]
        keep = design.style()
        design.set_style("floodlight")
        try:
            img = still(app, key, at)
        finally:
            design.set_style(keep)
        buf = io.BytesIO()
        leds(img).quantize(200).save(buf, "PNG")
        _pictures[level] = buf.getvalue()
    return _pictures[level]
