# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Showcase mode (W163, 16 Dec 2026): a one-minute reel of the board's best moments for filming,
a shop window or a stand, from Home › More › Showcase.

Everything in it is made up: the clubs (testcards.PHOTO_TEAMS and PHOTO_NFL, letter badges), the
players and the competitions. No real club, player, competition, crest or data-provider name, so
the video can go anywhere. Each moment is drawn by the code that draws it on a real match day:

    the opening ident · the kick-off countdown and the line-up* · the walk-out* · the live card · a goal*
    · the goal replay* · 1-1 at 90' · the fourth official's board · a late winner* · full time · the
    table · a rugby try* and the kicker's tee* · an NFL drive* and a touchdown* · snow on the clock ·
    the same score in the retro looks* · the end card (a QR code to the repository on GitHub)

* Premium: drawn by the pack, so on a board without it those moments are left out. Each run of
Premium moments opens with a gold PREMIUM sting, and a gold line runs along the top row while
they're up. (A goal is Premium when the pack's celebrations are installed; the free board's own
celebration plays otherwise, unmarked.)

    reel(app, countdown=True)    the reel as one Scene (a 3-2-1 first when you're about to film)
    looped(app)                  the reel again and again, until Next or another message

Played with app.show_scene(..., source="showcase"), which keeps the panel clean while it runs: no
banners, no retro look over it, no big-day Rail or glance edges, no Director cut-ins, and no real
celebration breaking in (they wait). Nothing here is remembered: no Almanac, season reel or match
memory is touched.
"""
from __future__ import annotations

import dataclasses
import logging
from datetime import timedelta
from typing import Callable, Iterable, Iterator, List, Optional, Tuple

from PIL import Image

from . import design, premium, render
from .design import c, text, text_centre
from .scenes import Scene

log = logging.getLogger(__name__)

REPO = "HTTPS://GITHUB.COM/FLOODLIGHTSCOREBOARD/PI-SCOREBOARD"   # (upper case: a smaller QR code)
LENGTH = 60.0                    # seconds, with the pack; about 30 without it
STING = 0.6                      # the PREMIUM sting before each run of Premium moments
Frames = Iterable[Tuple[Image.Image, float]]


# ------------------------------------------------------------------ the made-up world
def _world():
    from .espn import Team
    from .leagues import LEAGUES
    from .testcards import PHOTO_NFL, photo_teams
    teams = photo_teams()
    nfl = [Team(id=i, abbr=a, name=n, short_name=sn, color=col) for i, a, n, sn, col in PHOTO_NFL]
    return {"teams": teams, "nfl": nfl,
            "foot": LEAGUES["epl"]._replace(name="Floodlight League", short="LEAGUE"),
            "rugby": LEAGUES["prem"]._replace(name="Floodlight Rugby", short="RUGBY"),
            "football": LEAGUES["nfl"]._replace(name="Floodlight Football", short="FOOTBALL")}


def _with(t, score: str):
    return dataclasses.replace(t, score=score)


def _game(gid: str, home, away, hs: str, as_: str, now, state: str = "in", clock: str = "", period: int = 2,
          start=None, plays=(), situation=None, note: str = ""):
    from .cards import no_position
    from .espn import Game
    no_position("showcase-" + gid, note)
    return Game(id="showcase-" + gid, start=start or now, state=state, detail=clock, clock=clock, period=period,
                home=_with(home, hs), away=_with(away, as_), plays=list(plays), situation=situation)


def _play(kind: str, team, who: str, minute: int, period: int = 1) -> dict:
    return {"kind": kind, "team": team.id, "player": who, "clock": "%d'" % minute,
            "secs": (minute - 1) * 60.0 + 30, "period": period}


# ------------------------------------------------------------------ framing
def _top_line(img: Image.Image) -> Image.Image:
    """A Premium moment: a gold line along the top row, under anything already drawn there."""
    img = img.convert("RGB").copy()
    px, gold = img.load(), c("HONOUR")
    for x in range(img.width):
        if px[x, 0] == (0, 0, 0):
            px[x, 0] = gold
    return img


def _beam(base: Image.Image, beam: float, width: float, floor: float, glint: float) -> Image.Image:
    """The floodlight sweep: lit pixels brightest near x = beam."""
    out = base.copy()
    src, px = base.load(), out.load()
    for y in range(base.height):
        for x in range(base.width):
            r, g, b = src[x, y]
            if r or g or b:
                k = max(floor, 1.0 - abs(x - beam) / width)
                add = max(0.0, 1.0 - abs(x - beam) / 4.0) * glint
                px[x, y] = tuple(min(255, int(v * k + add)) for v in (r, g, b))
    return out


def sting(W: int, H: int) -> List[Tuple[Image.Image, float]]:
    f = design.font("data_bold")
    word = "PREMIUM"
    x0, y0 = (W - f.width(word)) // 2, (H - 7) // 2
    base = render.canvas(W, H)
    f.draw(base, (x0, y0), word, c("HONOUR"))
    out = []
    for i in range(6):
        img = _beam(base.convert("RGB"), x0 - 10 + i * 16, 14.0, 0.55, 120)
        design.box(img, x0 - 4, y0 - 2, x0 - 4, y0 + 8, c("HONOUR"))
        design.box(img, x0 + f.width(word) + 3, y0 - 2, x0 + f.width(word) + 3, y0 + 8, c("HONOUR"))
        out.append((img, STING / 6))
    return out


def countdown(W: int, H: int) -> List[Tuple[Image.Image, float]]:
    """3, 2, 1: time to press record."""
    out = []
    for n in range(3, 0, -1):
        img = render.canvas(W, H)
        text_centre(img, 0, W - 1, 1, "SHOWCASE", "label", c("QUIET"))
        text_centre(img, 0, W - 1, 9 if H >= 32 else 7, str(n), "display_xl" if H >= 32 else "data_bold", c("INK"))
        out.append((img, 1.0))
    out.append((render.canvas(W, H), 0.4))
    return out


def ident(W: int, H: int) -> List[Tuple[Image.Image, float]]:
    """FLOODLIGHT lit by a sweeping floodlight, then SCOREBOARD underneath (about 2.5 s)."""
    word = "FLOODLIGHT"
    role = next((r for r in ("display", "data_bold", "data") if design.font(r).width(word) <= W - 4), "label")
    f = design.font(role)
    x0 = (W - f.width(word)) // 2
    base = render.canvas(W, H)
    f.draw(base, (x0, 5 if H >= 32 else 3), word, c("INK"))
    base = base.convert("RGB")
    out = []
    for i in range(24):
        settle = min(1.0, max(0.0, (i - 14) / 8))
        img = _beam(base, -20 + i * 7 * W / 128, 22.0, settle * 0.85, 150)
        if i >= 16 and H >= 32:
            text_centre(img, 0, W - 1, 24, "SCOREBOARD", "label", c("QUIET"))
        out.append((img, 0.09))
    out.append((out[-1][0], 0.6))
    return out


def end_card(W: int, H: int) -> Image.Image:
    from . import qr
    img = render.canvas(W, H)
    code = qr.image(REPO, scale=1, quiet=1, lit=design.ident("QR_LIT_DEFAULT"), max_size=H)
    img.paste(code, (2, (H - code.height) // 2))
    x0 = code.width + 7
    room = W - x0 - 1
    if room >= 50:
        text(img, x0, 1, design.fit("FLOODLIGHT", "data_bold", room), "data_bold", c("YOU"))
        text(img, x0, 11, design.fit("FREE ON GITHUB", "data", room), "data", c("INK"))
        text(img, x0, 23, design.fit("SCAN TO BUILD YOURS", "label", room), "label", c("QUIET"))
    else:
        text_centre(img, x0, W - 1, (H - 7) // 2, "SCAN", "data_bold", c("YOU"))
    return img


# ------------------------------------------------------------------ the moments
class _Moment:
    def __init__(self, name: str, make: Callable[[], Frames], limit: Optional[float] = None, premium_: bool = False):
        self.name, self.make, self.limit, self.premium = name, make, limit, premium_


def _scene_frames(scene, W, H) -> Iterator[Tuple[Image.Image, float]]:
    for img, d in scene.frames(W, H):
        yield img, d


def moments(app) -> List[_Moment]:
    """The reel, in order. Premium moments whose module isn't installed are left out."""
    ctx = app.ctx
    W, H = app.display.width, app.display.height
    world = _world()
    HAR, IRO, FEN, CAL, ASH, MOR = world["teams"]
    CMT, GBP = world["nfl"]
    FOOT, RUGBY, NFL = world["foot"], world["rugby"], world["football"]
    now = ctx.clock.now()
    mday = ctx.matchday
    cel = ctx.celebrations
    full = premium.module("fullcelebrate") is not None       # the pack's celebrations
    out: List[_Moment] = []

    def m(name, make, limit=None, prem=False):
        out.append(_Moment(name, make, limit, prem))

    def celebration(g, league_key, sport, what, tag, scorer, minute, plays, home_first=True, scorer_home=True):
        def make():
            ev = cel._event(g, league_key, sport, home_first, scorer_home, "score", what, tag, scorer_home)
            ev.scorer, ev.minute, ev.replay, ev.plays = scorer, minute, True, list(plays)
            return _scene_frames(cel.scene_for(ev), W, H)
        return make

    m("ident", lambda: ident(W, H))

    # the build-up: the kick-off countdown and the line-up, then the walk-out (Premium)
    pre = _game("pre", HAR, IRO, "", "", now, "pre", period=0, start=now + timedelta(minutes=4, seconds=12))
    names = [("PRICE", "G", 1), ("ADEYEMI", "RB", 2), ("KOWALSKI", "CD-R", 5), ("BRENNAN", "CD-L", 6),
             ("OSEI", "LB", 3), ("HARTLEY", "DM", 4), ("MORENO", "DM", 8), ("QUINN", "RM", 7),
             ("OKAFOR", "AM", 10), ("LINDQVIST", "LM", 11), ("DUBOIS", "F", 9)]
    starters = [{"jersey": n, "name": nm, "captain": nm == "OKAFOR", "pos": p, "place": i + 1}
                for i, (nm, p, n) in enumerate(names)]
    summ = {"venue": {"name": "Harbour Park", "city": ""},
            "last5": {HAR.id: [{"result": r} for r in "WWDWW"], IRO.id: [{"result": r} for r in "LWWDL"]},
            "h2h": {HAR.id: []}, "lineups": {HAR.id: {"formation": "4-2-3-1", "starters": starters, "subs": []}}}
    show = premium.module("matchshow")
    if show is not None:
        from .matchday import Fixture
        fx = Fixture(pre, "epl", FOOT, HAR.abbr, None)
        grounds, walk = premium.module("grounds"), premium.module("teamwalk")
        if grounds is None or walk is None or W < 128:
            m("kick-off countdown", lambda: _scene_frames(show.kickoff_scene(mday, fx, summ), W, H), 2.5, True)
        else:
            def ground():
                from .theatre import _fit
                g = grounds.for_game(mday, fx, summ)
                for i in range(26):                          # the seats, then the people, then the clock
                    t = i * 0.1
                    yield _fit(g.frame(0.05 + 0.95 * min(1.0, t / 1.9) ** 1.2, t, "4:%02d" % (12 - int(t)), bold=True), W, H), 0.1

            def lineup():
                from .theatre import _fit
                got = walk.plan(ctx, HAR, summ["lineups"][HAR.id], "soccer", "epl")
                return ((_fit(im, W, H), d) for im, d in walk.play(got, 0.9)) if got else []
            m("the ground fills", ground, 2.6, True)
            m("line-up", lineup, 3.2, True)
    wo = premium.module("walkout")
    if wo is not None:
        m("walk-out", lambda: wo.frames(ctx, pre, "epl", FOOT, "Harbour Park", W, H), 3.5, True)

    # the match: the live card, a goal and its replay, 1-1 at 90', the fourth official, a late winner
    ko = _game("kick", HAR, IRO, "0", "0", now, clock="1'", period=1)
    m("kick-off", lambda: [(mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], i * 0.06), 0.06) for i in range(20)]
      + [(mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], 2.0), 0.5)])
    live0 = _game("live0", HAR, IRO, "0", "0", now, clock="22'", period=1)
    m("live card", lambda: [(mday.live_frame(live0, "epl", FOOT, [], [HAR.abbr], t), 0.5) for t in (3.0, 3.5)])
    p1 = [_play("goal", HAR, "Ryan Okafor", 23)]
    live1 = _game("live1", HAR, IRO, "1", "0", now, clock="23'", period=1, plays=p1)
    m("goal", celebration(live1, "epl", "soccer", "GOAL", "GOAL! 23'", "Ryan Okafor", "23'", p1), 5.0, full)
    gr = premium.module("goalreplay")
    if gr is not None:
        m("goal replay", lambda: gr.replay_frames({"x": 86, "y": 38, "gy": 47}, "OKAFOR", "23'",
                                                  gr.team_colour(live1.home), W, H), 3.5, True)
    p2 = p1 + [_play("goal", IRO, "Jonas Berg", 61, 2)]
    live2 = _game("live2", HAR, IRO, "1", "1", now, clock="90'", period=2, plays=p2)
    m("90 minutes", lambda: [(mday.live_frame(live2, "epl", FOOT, p2, [HAR.abbr], 3.0), 1.2)])
    from . import touchline
    m("fourth official", lambda: touchline.added_frames(4, W, H), 4.6)
    p3 = p2 + [_play("goal", HAR, "Theo Dubois", 93, 2)]
    live3 = _game("live3", HAR, IRO, "2", "1", now, clock="90+3'", period=2, plays=p3, note="UP TO 2ND")
    m("late winner", celebration(live3, "epl", "soccer", "GOAL", "GOAL! 90+3'", "Theo Dubois", "90+3'", p3), 5.0, full)
    ft = dataclasses.replace(live3, state="post", detail="FT", clock="FT", completed=True)

    def full_time():
        from . import cards
        return [(cards.fulltime_card(ctx, ft, "epl", FOOT, HAR.abbr, p3), 2.5)]
    m("full time", full_time)

    def table():
        from . import tables
        rows = []
        for rank, (t, pts) in enumerate(((ASH, 41), (HAR, 39), (MOR, 38), (FEN, 35), (IRO, 33), (CAL, 30)), 1):
            rows.append({"abbr": t.abbr, "name": t.short_name, "full_name": t.name, "id": t.id, "rank": rank,
                         "played": "17", "won": "", "drawn": "", "lost": "", "diff": "+%d" % (30 - 5 * rank),
                         "points": str(pts), "bp": "", "pf": "", "tries": ""})
        cols = {t.abbr: [render.hex_color(t.color)] for t in world["teams"]}
        kit = lambda r: cols.get(r.get("abbr"), [render.GREY])   # noqa: E731
        return [(tables.window_frame("LEAGUE", rows, kit, [HAR.abbr], W, H), 2.0)]
    m("table", table)

    # rugby: a try, then the kicker's tee (Premium)
    pr = [_play("try", FEN, "Callum Reid", 52, 2), _play("conversion", FEN, "Jack Ashworth", 53, 2)]
    rg = _game("rugby", FEN, CAL, "24", "17", now, clock="53'", period=2, plays=pr)
    m("try", celebration(rg, "prem", "rugby", "TRY", "TRY 52'", "Callum Reid", "52'", pr), 3.0, full)
    tee = premium.module("kicktee")
    if tee is not None:
        def kick():
            th = cel.theme_for(rg.home)
            rec = {"made": 1, "attempts": 1, "penalties": 0, "drops": 0, "kicker": "Jack Ashworth"}
            imgs = tee.card_frames("CONVERSION", "Jack Ashworth", rec, True, th, getattr(cel, "artist", None), W, H)
            return [(im, 0.06) for im in imgs]
        m("kicker's tee", kick, 2.2, True)

    # the NFL: a drive on the tracker, then the touchdown (Premium)
    dt = premium.module("drivetracker")
    if dt is not None:
        def drive():
            frames = []
            for down, dist, spot in ((1, 10, "RPC 25"), (2, 4, "RPC 31"), (1, 10, "RPC 44"), (3, 2, "GBP 38"),
                                     (1, 10, "GBP 21"), (2, 6, "GBP 6")):
                goal = spot == "GBP 6"
                dd = "%s & %s" % (("1st", "2nd", "3rd", "4th")[down - 1], "Goal" if goal else dist)
                sit = {"down": down, "distance": dist, "possessionText": spot, "possession": CMT.id,
                       "shortDownDistanceText": dd, "downDistanceText": dd + " at " + spot,
                       "isRedZone": spot.startswith("GBP") and int(spot.split()[1]) <= 20}
                g = _game("nfl", GBP, CMT, "24", "20", now, clock="2:18", period=4, situation=sit)
                g = dataclasses.replace(g, detail="2:18 - 4th")
                img = dt.card(mday, g, "nfl", NFL, [CMT.abbr], 0.0)
                if img is not None:
                    frames.append((img, 0.6))
            return frames
        m("NFL drive", drive, 3.6, True)
    td = _game("td", GBP, CMT, "24", "27", now, clock="1:02", period=4)
    m("touchdown", celebration(td, "nfl", "football", "TOUCHDOWN", "TOUCHDOWN 1:02", "Marcus Hale", "1:02", [],
                               home_first=False, scorer_home=False), 3.0, full)

    # December's snow on the clock
    def snow():
        from . import seasonal
        img = render.canvas(W, H)
        t = ctx.clock.now()
        text(img, 1, 3, t.strftime("%H:%M"), "display_xl" if H >= 32 else "display", c("INK"))
        if W >= 128:
            design.text_right(img, W - 2, 3, design.fit(t.strftime("%a %d %b").upper(), "data_bold", W - 72),
                              "data_bold", c("QUIET"))
        sn = seasonal.Snow(W, H)
        return [(sn.under(img.convert("RGB"), i), 0.08) for i in range(24)]
    m("snow", snow)

    # the same score in the retro looks (Premium)
    retro = premium.module("retro")
    if retro is not None:
        lk = _game("looks", HAR, IRO, "2", "1", now, clock="90+3'", period=2)
        m("teletext look", lambda: [(retro.teletext_colours(retro.tt_live(mday, lk, FOOT, [HAR.abbr], False, W, H)),
                                     1.1)], None, True)
        m("amber look", lambda: [(retro.amber_colours(retro.am_live(lk, FOOT, [], False, 0, W, H)), 1.1)], None, True)
        m("split-flap look", lambda: [(retro.sf_live(lk, FOOT, [], False, W, H), 1.1)], None, True)

    m("end card", lambda: [(end_card(W, H), 3.0)])
    return out


# ------------------------------------------------------------------ the scene
def frames(app, countdown_first: bool = True) -> Iterator[Tuple[Image.Image, float]]:
    """The reel, frame by frame. A moment that can't be drawn is left out (logged), never the reel."""
    W, H = app.display.width, app.display.height
    keep = design.style()
    design.set_style("floodlight")
    from . import motion
    spins = motion.forced()                          # crest spins and the score glint, always (W148)
    spins.__enter__()
    try:
        if countdown_first:
            yield from countdown(W, H)
        was_premium = False
        for mo in moments(app):
            try:
                got = list(_limited(mo.make(), mo.limit))
            except Exception as e:
                log.warning("showcase: %s left out: %s: %s", mo.name, type(e).__name__, e)
                continue
            if not got or any(im.size != (W, H) for im, _ in got):     # (drawn for another panel size)
                continue
            if mo.premium and not was_premium:
                yield from sting(W, H)
            was_premium = mo.premium
            for img, d in got:
                yield (_top_line(img) if mo.premium else img.convert("RGB")), d
    finally:
        spins.__exit__(None, None, None)
        design.set_style(keep)


def _limited(fr: Frames, limit: Optional[float]):
    total = 0.0
    for img, d in fr:
        d = max(0.04, float(d or 0.04))
        if limit and total + d > limit:
            if limit - total > 0.04:
                yield img, limit - total
            return
        total += d
        yield img, d


class Reel(Scene):
    def __init__(self, app, countdown_first: bool = True, loop: bool = False):
        self.app, self.countdown_first, self.loop = app, countdown_first, loop

    def frames(self, w, h):
        first = True
        while True:
            yield from frames(self.app, self.countdown_first and first)
            first = False
            if not self.loop:
                return


def reel(app, countdown: bool = True) -> Scene:
    return Reel(app, countdown, False)


def looped(app) -> Scene:
    return Reel(app, False, True)
