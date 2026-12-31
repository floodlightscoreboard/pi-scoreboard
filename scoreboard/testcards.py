# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Physical test cards for the Floodlight design (Colours page):

T1 Sofa legibility - every type role in white and in grey; read it from the sofa
T2 Night colours    - every colour token, at night brightness with the night palette
T3 Bloom            - a lit header band, an unlit label and a 1px rule side by side
T4 Old v new        - each restyled card in the current look, then in Floodlight
T5 Match day        - the Floodlight pre-match show with sample data (kick-off clock to line-ups)
T7 Big day          - an occasion: the gold Rail, the day's card, the title race and the finale
T9 World Cup        - the Rugby World Cup 2027 cards with a made-up tournament
T10 Playoffs        - the NBA and NHL playoffs cards with made-up teams: the series, a sweep, the bracket,
                      win it tonight, sudden death and the handshake line
T11 The run-in      - made-up clubs: a two-legged tie, then (Premium) the lines, one flipping, and a
                      play-off final's day card and finale
T13 The collection  - made-up clubs: the mascots, a scorer's fact, stickers, the table shuffle, the tifo,
                      breaking news, a year in sport.
T12 The Prem final  - made-up clubs: the semi-finals as they stand, the bus to Twickenham, what settles a
                      level final, two kicks of a kicking competition and the champions' reel
T8 Almanac          - the Almanac's moment cards with sample text (milestone, streak, last meeting, On this day)
T6 As It Stands     - live tables with a sample round: the Ladder sliding and a bonus pip, the window
                      and full table with arrows, the What You Need card, then a full-time Pulse
N  Night pairs      - the colours that sit side by side on real boards (audit P0.6), at night
                      brightness and then at the Ember clock's: A your score beside a sin-bin timer,
                      B your colour beside gold, C a live minute beside a score, D rival blue, E the
                      grey labels, F a grey (out-of-date) Rail
"""
from __future__ import annotations

from typing import Callable

from . import design, premium, render
from .design import box, c, text, text_centre, text_right
from .scenes import Live, Scene, Static

# cards that show a premium feature (the module they need)
PREMIUM_CARDS = {"t5": "matchshow", "t6": "livetable", "t7": "occasion", "t8": "almanac", "t9": "rwc", "t10": "playoffs", "t12": "roadto", "t13": "stickers", "t14": "tournament", "t17": "cricketgrounds", "t18": "prodarts"}
CARDS = {"t1": "Sofa legibility", "t2": "Night colours", "t3": "Bloom", "t4": "Old v new", "t5": "Match day", "t6": "As It Stands", "t7": "Big day", "t8": "Almanac", "t9": "World Cup", "t10": "Playoffs", "t11": "The run-in", "t12": "The Prem final", "t13": "The collection", "t14": "World Cup and Euros", "t15": "Cricket", "t16": "F1", "t17": "Cricket grounds", "t18": "Darts", "panel": "Panel test",
         "qr": "QR code", "n": "Night pairs",
         "na": "Sin-bin timer options", "g": "Glance colours", "v": "Visitor glance test",
         "p": "Photo card (made-up clubs)"}


def t1_page(W: int, H: int, page: int):
    img = render.canvas(W, H)
    if page == 0:
        rows = (("label", "3X5 LABEL  NOR 24", 0), ("data", "5X7 DATA  NOR 24", 8), ("data_bold", "5X7 BOLD NOR 24", 17))
        for role, s, y in rows:
            text(img, 1, y, design.fit(s, role, 104), role, c("INK"))
            mm = "%dMM" % round(design.cap_mm(role))
            text_right(img, 126, y + (0 if role == "label" else 1), mm, "label", c("QUIET"))
        box(img, 1, 31, 126, 31, c("RULE"))
    elif page == 1:
        for role, s, y in (("label", "GREY 3X5 LABEL", 0), ("data", "GREY 5X7 DATA", 8), ("data_bold", "GREY 5X7 BOLD", 17)):
            text(img, 1, y, s, role, c("QUIET"))
        text_right(img, 126, 26, "IS GREY READABLE?", "label", c("INK"))
    else:
        text(img, 1, 0, "BIG 7X13", "label", c("QUIET"))
        text(img, 1, 9, "15 12 10", "display", c("INK"))
        text_right(img, 126, 0, "10X14 SCORE", "label", c("QUIET"))
        text_right(img, 126, 8, "24-17", "display_xl", c("INK"))
        text(img, 1, 26, "%gMM PITCH" % design.pitch(), "label", c("QUIET"))
    return img


def t1_scene(W: int, H: int, seconds: float = 60.0) -> Scene:
    return Live(lambda t: t1_page(W, H, int(t // 6) % 3), seconds, 0.5)


def t2_card(W: int, H: int):
    img = render.canvas(W, H)
    names = ["INK", "QUIET", "YOU", "LIVE", "AGAINST", "HONOUR", "RULE"]
    short = {"QUIET": "GREY", "AGAINST": "RED", "HONOUR": "GOLD"}
    cw = W // len(names)
    for i, n in enumerate(names):
        x0 = i * cw
        box(img, x0 + 1, 0, x0 + cw - 2, 7, c(n))
        text_centre(img, x0, x0 + cw - 1, 10, short.get(n, n), "label", c(n) if n != "RULE" else c("QUIET"))
        text_centre(img, x0, x0 + cw - 1, 18, "10", "data_bold", c(n) if n != "RULE" else c("QUIET"))
    # the three old yellows from the 2026 design, for comparison
    olds = [((255, 176, 0), "AMB"), ((255, 196, 40), "GLD"), ((255, 225, 74), "FAV")]
    for i, (col, name) in enumerate(olds):
        x = 1 + i * 26
        box(img, x, 27, x + 3, 30, col)
        text(img, x + 5, 26, name, "label", col)
    text_right(img, 126, 26, design.mode().upper(), "label", c("QUIET"))
    return img


def t3_card(W: int, H: int):
    img = render.canvas(W, H)
    third = W // 3
    # A: lit band (as the 2026 boards)
    box(img, 0, 0, third - 2, 6, (24, 54, 126))
    text(img, 2, 1, "A BAND", "label", (255, 255, 255))
    text(img, 2, 9, "PREM", "data_bold", c("INK"))
    box(img, 0, 18, third - 2, 31, (24, 54, 126))
    text(img, 2, 21, "FILL", "data", c("INK"))
    # B: unlit label
    x = third
    text(img, x + 2, 0, "B LABEL", "label", c("QUIET"))
    text(img, x + 2, 9, "PREM", "data_bold", c("INK"))
    text(img, x + 2, 21, "BLACK", "data", c("INK"))
    # C: label with a 1px rule
    x = 2 * third
    text(img, x + 2, 0, "C RULE", "label", c("QUIET"))
    box(img, x, 7, W - 1, 7, c("RULE"))
    text(img, x + 2, 9, "PREM", "data_bold", c("INK"))
    box(img, x, 19, W - 1, 19, c("RULE"))
    text(img, x + 2, 21, "BLACK", "data", c("INK"))
    for xx in (third - 1, 2 * third - 1):
        box(img, xx, 0, xx, 31, (20, 20, 24))
    return img


def night_pairs_card(W: int, H: int, phase: str):
    """N: each pair as it sits on a real board. Letters for reporting back; `phase` is
    the brightness being tested (35% / 10%)."""
    img = render.canvas(W, H)
    cols = [(0, "A CARD"), (30, "B GOLD"), (60, "C LIVE"), (90, "D RIVAL")]
    for x0, name in cols:
        text(img, x0 + 1, 0, name, "label", c("QUIET"))                      # E: the grey 3x5 labels
    text(img, 1, 9, "24", "data_bold", c("YOU"))                             # A: your score...
    text(img, 1, 20, "7:42", "data", c("CARD_TIME"))                         # ...4 dots above a sin-bin timer
    text(img, 31, 9, "24", "data_bold", c("YOU"))                            # B: you beside gold
    text(img, 31, 20, "24", "data_bold", c("HONOUR"))
    text(img, 61, 9, "64'", "data_bold", c("LIVE"))                          # C: the minute beside a score
    text(img, 61, 20, "17", "data_bold", c("INK"))
    text(img, 91, 9, "LEI", "data_bold", c("RIVAL"))                         # D: rival blue on black
    text_right(img, W - 2, 20, phase, "data", c("INK"))
    box(img, 1, H - 1, W - 2, H - 1, c("RULE"))                              # F: the grey Rail of stale data
    return img


def timer_options(night: bool = True) -> list:
    """Candidate colours for the sin-bin timer digits (P0.6: the amber CARD looked too like YOU at night):
    (number, name, colour). 1 is the full CARD amber; 2 and 3 darker, same hue (3 = CARD_TIME, chosen
    22 Oct); 4 darker and a touch more orange."""
    base = design.c("CARD")

    def scale(k):
        return tuple(int(round(v * k)) for v in base)
    return [(1, "FULL", base), (2, "80%", scale(0.8)), (3, "65%", scale(0.65)),
            (4, "DEEP", (215, 140, 10) if night else (210, 135, 0))]


def timer_options_card(W: int, H: int, phase: str):
    """NA: your score above each candidate timer colour, 4 dots apart as on the live card;
    the last column is gold above a red-card timer, to check option 4 against gold."""
    img = render.canvas(W, H)
    cw = W // 5
    for i, (n, name, col) in enumerate(timer_options(design.mode() == "night")):
        x0 = i * cw
        text(img, x0 + 1, 0, "%d %s" % (n, name), "label", c("QUIET"))
        text(img, x0 + 1, 9, "24", "data_bold", c("YOU"))
        text(img, x0 + 1, 20, "7:42", "data", col)
    x0 = 4 * cw
    text(img, x0 + 1, 0, "GOLD", "label", c("QUIET"))
    text(img, x0 + 1, 9, "24", "data_bold", c("HONOUR"))
    text_right(img, W - 2, 20, phase, "data", c("INK"))
    box(img, 1, H - 1, W - 2, H - 1, c("RULE"))
    return img


def night_pairs_scene(app, each: float = 30.0, draw=None) -> Scene:
    """N: the pairs at night brightness (nightBrightness, 35%), then at the Ember clock's (10%),
    with the night palette; the board's own brightness comes back afterwards."""
    W, H = app.display.width, app.display.height
    hw = app.cfg.get("display") or {}
    night = int(hw.get("nightBrightness") or 35)
    ember = int((app.cfg.get("ember") or {}).get("brightness", 10))
    try:
        lift = float(hw.get("nightLift", 0.85))
    except (TypeError, ValueError):
        lift = 0.85

    class _Pairs(Scene):
        def frames(self, w, h):
            design.set_mode("night")
            app.display.set_night(True, lift)
            try:
                for level in (night, ember):
                    app.display.set_brightness(level)
                    yield from Live(lambda t, lv=level: (draw or night_pairs_card)(W, H, "%d%%" % lv), each,
                                    1.0).frames(w, h)
            finally:
                app._auto_bright = None
                app._auto_period = None
                app._apply_brightness()
    return _Pairs()


def transition_test_scene(app, sweeps: int = 20, hold: float = 0.8) -> Scene:
    """The transition test (audit P0.6): the board-to-board sweep, `sweeps` times between two
    busy cards, through the same code as the rotation; every frame is timed. The result
    goes to the Health page (app.sweep_test)."""
    import time as _time
    from .health import Pacing
    W, H = app.display.width, app.display.height
    pages = [t1_page(W, H, 2), night_pairs_card(W, H, "TEST")]

    class _Sweeps(Scene):
        def frames(self, w, h):
            meter = Pacing()
            app.sweep_meters.append(meter)
            try:
                yield pages[1], 0.5
                for i in range(sweeps):
                    app._slide(pages[i % 2])
                    if app.wake.is_set() or app.stopping:
                        return
                    yield pages[i % 2], hold
            finally:
                if meter in app.sweep_meters:
                    app.sweep_meters.remove(meter)
                rep = meter.report()
                if rep.get("on_time_pct") is not None:
                    rep["at"] = _time.strftime("%d %b %H:%M")
                    app.sweep_test = rep
    return _Sweeps()


class Framed(Scene):
    """Run a scene with a set-up and a tidy-up (e.g. night brightness for T2)."""

    def __init__(self, inner: Scene, start: Callable[[], None], finish: Callable[[], None]):
        self.inner, self.start, self.finish = inner, start, finish

    def frames(self, w, h):
        self.start()
        try:
            yield from self.inner.frames(w, h)
        finally:
            self.finish()


# ------------------------------------------------------------------ T4 old v new
def _sample_teams(app):
    """Your first team and an opponent from its competition (real crests when
    ESPN's team list is to hand), else two made-up sides."""
    from .espn import Team
    from .leagues import LEAGUES
    for cd in getattr(app.ctx, "countdowns", []) or []:
        if not cd.team:
            continue
        for key, lg in cd.leagues:
            try:
                teams = app.ctx.espn.teams(lg)
            except Exception:
                teams = []
            mine = next((t for t in teams if t.matches(cd.team) or cd.team.lower() in t.name.lower()), None)
            other = next((t for t in teams if t is not mine), None)
            if mine and other:
                return key, lg, mine, other
    lg = LEAGUES["prem"]
    return "prem", lg, Team(id="t4a", abbr="HOM", name="Home", color="1e8a3c"), \
        Team(id="t4b", abbr="AWY", name="Away", color="1d4fd8")


# made-up clubs for pictures of the board (test card P, the README): no real crest, name or colours
PHOTO_TEAMS = (("ph-har", "HAR", "Harbour City", "Harbour", "1f6fd0"), ("ph-iro", "IRO", "Ironbridge", "Ironbridge", "c8102e"),
               ("ph-fen", "FEN", "Fenwick Rovers", "Fenwick", "1e8a3c"), ("ph-cal", "CAL", "Calder Vale", "Calder", "7b3fb5"),
               ("ph-ash", "ASH", "Ashford Town", "Ashford", "e07a10"), ("ph-mor", "MOR", "Morland", "Morland", "15807a"))


# and for the NFL screens: the browser demo's made-up sides (tools/make_demo_page.py)
PHOTO_NFL = (("ph-rpc", "RPC", "Riverport Comets", "Comets", "e8590c"),
             ("ph-gbp", "GBP", "Granite Bay Pioneers", "Pioneers", "1f6fd0"))


def _nfl_photo_frames(app):
    """Test card P's NFL screens: the score cards, the live card (down and distance) and a touchdown
    banner, Riverport Comets v Granite Bay Pioneers (made up). The away side on the left, as US boards do."""
    import dataclasses
    from datetime import timedelta
    from . import alerts
    from .boards.sports import LeagueBoard
    from .espn import Game, Team
    from .leagues import LEAGUES
    W, H = app.display.width, app.display.height
    lg = LEAGUES["nfl"]
    home, away = [Team(id=i, abbr=a, name=n, short_name=sn, color=col) for i, a, n, sn, col in PHOTO_NFL]
    home, away = dataclasses.replace(home, score="24"), dataclasses.replace(away, score="17")
    now = app.ctx.clock.now()
    sit = {"down": 2, "distance": 7, "yardLine": 66, "downDistanceText": "2nd & 7 at GBP 34",
           "shortDownDistanceText": "2nd & 7", "possessionText": "GBP 34", "possession": home.id,
           "isRedZone": False, "homeTimeouts": 2, "awayTimeouts": 3}
    live = Game(id="p-nfl", start=now - timedelta(minutes=95), state="in", detail="6:11 - 3rd", clock="6:11",
                period=3, home=home, away=away, situation=sit)
    later = dataclasses.replace(live, id="p-nfl2", state="pre", detail="", clock="", period=0,
                                start=(now + timedelta(days=3)).replace(hour=18, minute=0, second=0),
                                home=dataclasses.replace(home, score=""), away=dataclasses.replace(away, score=""))
    board = LeagueBoard({"type": "league", "league": "nfl", "layout": "pinned", "favoriteTeams": [home.abbr]},
                        app.ctx)

    def first(sc):
        return next(iter(sc.frames(W, H)))[0] if sc is not None else render.canvas(W, H)
    scores = first(board._pinned_scene([live, later], ""))
    card = app.ctx.matchday.live_frame(live, "nfl", lg, [], [home.abbr], 0.5)
    from .cards import alert_strips
    al = alerts.Alert(lg.short, "TD", away, home, "17", "24", "right", "", "Q3 6:11", sport="football")
    banner = card.convert("RGB")
    banner.paste(alert_strips(al, W)[0].crop((0, 0, W, alerts.BAND)), (0, H - alerts.BAND))
    return [scores, card, banner]


def photo_teams():
    from .espn import Team
    return [Team(id=i, abbr=a, name=n, short_name=sn, color=col) for i, a, n, sn, col in PHOTO_TEAMS]


def _samples(app, teams=None):
    """[(name, draw(t))] - each draws one card in whichever style is current. `teams`: (key, league,
    yours, theirs), else your own (test card T4) or two made-up sides."""
    import dataclasses
    from datetime import timedelta
    from . import alerts, premium
    stats = premium.module("stats")                  # (the stats card: premium)
    from .boards.fixtures import FixturesBoard
    from .boards.sports import LeagueBoard
    from .espn import Game
    key, lg, mine, other = teams or _sample_teams(app)
    rugby = lg.sport == "rugby"
    now = app.ctx.clock.now()
    a = dataclasses.replace(mine, score="24" if rugby else "2", stats={"possessionPct": "58", "totalShots": "16",
                                                                       "shotsOnTarget": "7", "wonCorners": "8"})
    b = dataclasses.replace(other, score="17" if rugby else "1", stats={"possessionPct": "42", "totalShots": "9",
                                                                        "shotsOnTarget": "3", "wonCorners": "2"})

    def play(kind, team, who, minute, period=1):
        return {"kind": kind, "team": team.id, "player": who, "clock": "%d'" % minute,
                "secs": (minute - 1) * 60.0 + 30, "period": period}
    if rugby:
        plays = [play("try", a, "A Smith", 14), play("conversion", a, "B Jones", 15),
                 play("try", b, "C Brown", 31), play("penalty", a, "B Jones", 38),
                 play("try", a, "D Evans", 49, 2), play("yellow", b, "E Hill", 47, 2)]
    else:
        plays = [play("goal", a, "A Smith", 23), play("yellow", b, "C Brown", 31),
                 play("goal", b, "D Evans", 40), play("goal", a, "E Hill", 52, 2)]
    live = Game(id="t4-live-" + key, start=now - timedelta(minutes=60), state="in", detail="52'", clock="52'",
                period=2, home=a, away=b, plays=[p for p in plays if p["kind"] not in ("yellow", "red")],
                clock_secs=52 * 60.0)
    # (ids per league: the live card remembers a game by its id, so test card P's rugby card
    # would otherwise show the football score)
    ft = dataclasses.replace(live, id="t4-ft-" + key, state="post", detail="FT", clock="FT", completed=True,
                             home=dataclasses.replace(a, score="31" if rugby else "3"))
    pre = dataclasses.replace(live, id="t4-pre-" + key, state="pre", detail="", clock="",
                              start=(now + timedelta(days=1)).replace(hour=15, minute=0, second=0),
                              home=dataclasses.replace(a, score=""), away=dataclasses.replace(b, score=""))
    league = LeagueBoard({"type": "league", "league": key, "layout": "pinned", "favoriteTeams": [mine.abbr]},
                         app.ctx)
    report = FixturesBoard({"type": "fixtures"}, app.ctx)
    mday = app.ctx.matchday
    W, H = app.display.width, app.display.height

    def first(sc):
        return next(iter(sc.frames(W, H)))[0] if sc is not None else render.canvas(W, H)

    def score_cards(t):
        return first(league._pinned_scene([pre if int(t // 2) % 2 else live], ""))

    def live_card(t):
        return mday.live_frame(live, key, lg, plays, [mine.abbr], t)

    def full_time(t):
        if design.floodlight():
            from . import cards
            return cards.fulltime_card(app.ctx, ft, key, lg, mine.abbr, ft.plays)
        return report._report_card(ft, key, lg, mine.abbr)

    def stats_card(t):
        return first(stats.stats_scene(ft, lg, plays, W, H, "FULL TIME · STATS"))

    # same order as the score card (home on the left), lit on the side that scored, and the scorer and
    # minute match the plays above (Evans's try at 49', Hill's goal at 52')
    al = alerts.Alert(lg.short, "TRY" if rugby else "GOAL", a, b, a.score, b.score, "left",
                      "EVANS" if rugby else "HILL", "49'" if rugby else "52'", sport=lg.sport)

    def alert(t):
        img = live_card(0).convert("RGB")
        if design.floodlight():
            from .cards import alert_strips
            settled, flash = alert_strips(al, W)
            band = flash if t < 0.9 and int(t / 0.15) % 2 == 0 else settled
        else:
            band = alerts.banner(al, W)
        img.paste(band.crop((0, 0, W, alerts.BAND)), (0, H - alerts.BAND))
        return img
    out = [("SCORE CARDS", score_cards, 0.5), ("LIVE CARD", live_card, 0.5), ("FULL TIME", full_time, 1.0),
           ("MATCH STATS", stats_card, 1.0), ("ALERT", alert, 0.05)]
    return [x for x in out if x[0] != "MATCH STATS" or stats is not None]


def photo_scene(app, hold: float = 8.0) -> Scene:
    """Test card P: the board's main screens, each held long enough to photograph, with made-up clubs
    and plain letter badges - no real crest, club name or colours (pictures for the repository, the
    README and adverts): five football (soccer) screens, three NFL, then a rugby live card and try."""
    from . import design, tables
    from .leagues import LEAGUES
    W, H = app.display.width, app.display.height
    t1, t2, t3, t4, t5, t6 = photo_teams()
    keep = design.style()
    design.set_style("floodlight")
    try:
        samples = dict((n, d) for n, d, _ in _samples(app, ("epl", LEAGUES["epl"], t1, t2)))
        rows = []
        for rank, (t, pts, played) in enumerate(((t3, 48, 14), (t1, 45, 14), (t5, 41, 14), (t2, 39, 13), (t4, 33, 14),
                                                 (t6, 30, 14)), 1):
            rows.append({"abbr": t.abbr, "name": t.short_name, "full_name": t.name, "id": t.id, "rank": rank,
                         "played": str(played), "won": "", "drawn": "", "lost": "", "diff": "+%d" % (60 - 9 * rank),
                         "points": str(pts), "bp": "", "pf": "", "tries": ""})
        cols = {t.abbr: [render.hex_color(t.color)] for t in (t1, t2, t3, t4, t5, t6)}

        def kit(r):
            return cols.get(r.get("abbr"), [render.GREY])
        table = tables.window_frame("TABLE", rows, kit, [t1.abbr], W, H)
        frames = [samples["SCORE CARDS"](0.0), samples["LIVE CARD"](0.5), samples["ALERT"](2.0),
                  samples["FULL TIME"](1.0), table]
        try:
            frames += _nfl_photo_frames(app)            # and the NFL, for the US (27 Nov)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("test card P, NFL screens: %s", e)
        rugby = dict((n, d) for n, d, _ in _samples(app, ("prem", LEAGUES["prem"], t3, t4)))
        frames += [rugby["LIVE CARD"](0.5), rugby["ALERT"](2.0)]      # and a rugby live card and try
    finally:
        design.set_style(keep)
    return _Seq([Static(f, hold) for f in frames])


class _Styled(Scene):
    """A Live scene drawn in a given board style, whatever the setting is."""

    def __init__(self, draw, style_name: str, seconds: float, delay: float = 0.5):
        self.draw, self.style_name, self.seconds, self.delay = draw, style_name, seconds, delay

    def frames(self, w, h):
        def draw(t):
            keep = design.style()
            design.set_style(self.style_name)
            try:
                return self.draw(t)
            finally:
                design.set_style(keep)
        yield from Live(draw, self.seconds, self.delay).frames(w, h)


def t12_scene(app) -> Scene:
    """The Prem final (W81-W84) with made-up clubs: the pack's."""
    from . import extratime, reel, roadto
    from .bins import Frames
    ctx = app.ctx
    W, H = app.display.width, app.display.height
    keep = design.style()
    design.set_style("floodlight")
    try:
        out = [Static(_title(W, H, "THE PREM FINAL", "SAMPLE"), 1.2)]
        if W >= 128:
            out += roadto.sample_scenes(ctx, W, H) + extratime.sample_scenes(ctx, W, H)
            out.append(Frames(roadto._centre(reel.sample_frames(ctx), W, H)))
    finally:
        design.set_style(keep)
    return _Seq(out)


def t13_scene(app) -> Scene:
    """The collection and the match's extras (W88-W91, W95, W104, W114, W160) with made-up clubs: the pack's."""
    from . import breaking, mascot, scorerfacts, stickers, tableshuffle, tifo, wrapped
    from .bins import Frames
    from .celebrate import Event
    from .espn import Team
    ctx = app.ctx
    W, H = app.display.width, app.display.height
    keep = design.style()
    design.set_style("floodlight")
    try:
        out = [Static(_title(W, H, "THE COLLECTION", "SAMPLE"), 1.2)]
        if W >= 128:
            from .playoffs import _centre
            har = Team(id="h", abbr="HAR", name="Harbour Hornets", short_name="Harbour", color="1f6fd0", score="24")
            iro = Team(id="i", abbr="IRO", name="Ironbridge", short_name="Ironbridge", color="c8102e", score="17")
            blue = design.ident("CAR_BLUE")
            pet = mascot.Pet("fox", blue)
            ev = Event("score", "TRY", "rugby", har, iro, "24", "17", True, True, "TRY! 52'", {}, scorer="Joe Marlow", minute="52'")
            out.append(Frames(_centre(mascot.preview(128, 32), W, H)))
            out.append(Frames(scorerfacts.frames(ctx, ev, ["HAT-TRICK", "SCORED IN 4 GAMES RUNNING"], pet, W, H)))
            out += [Frames(stickers.got_it_frames(ctx, g, W, H)) for g in stickers.sample(ctx)]
            out.append(Frames(tableshuffle.sample(W, H)))
            out.append(Frames(tifo.frames("COME ON HORNETS", blue, None, W, H)))
            out.append(Frames(breaking.frames(ctx, {"team": "Harbour Hornets", "color": "1f6fd0", "sport": "rugby",
                                                    "head": "Hornets appoint new head coach on a three-year deal"}, W, H)))
            out += wrapped.scenes(wrapped.sample(), W, H)
    finally:
        design.set_style(keep)
    return _Seq(out)


def t11_scene(app) -> Scene:
    """The end of a football season (W85-W87) with made-up clubs."""
    from datetime import timedelta
    from . import legs
    from .bins import Frames
    from .espn import Game, Team
    from .leagues import LEAGUES
    ctx = app.ctx
    W, H = app.display.width, app.display.height
    keep = design.style()
    design.set_style("floodlight")
    try:
        out = [Static(_title(W, H, "THE RUN-IN", "SAMPLE"), 1.2)]
        lg = LEAGUES["efl"]
        har = Team(id="t11h", abbr="HAR", name="Harbour City", short_name="Harbour", color="1f6fd0", score="1")
        iro = Team(id="t11i", abbr="IRO", name="Ironbridge", short_name="Ironbridge", color="c8102e", score="0")
        now = ctx.clock.now()
        g = Game(id="t11", start=now, state="in", detail="71'", clock="71'", period=2, home=har, away=iro,
                 note="2nd Leg", agg={"home": 3, "away": 2}, round="promotion-semifinals")
        legs._FIRST["t11"] = (2, 2)
        out.append(Frames(legs.tie_frames(ctx, g, "efl", lg, ["Harbour City"], W, H)))
        zl = premium.module("zonelines")
        if zl is not None and W >= 128:
            out += zl.sample_scenes(ctx, W, H)
            from . import occasion as oc
            f = Game(id="t11f", start=now + timedelta(hours=3), state="pre", detail="", clock="", period=0, home=har,
                     away=iro, round="promotion-final")
            o = oc.Occasion("final", "efl", lg, [f], f, title="PLAY-OFF FINAL", word="PROMOTED!")
            out += [Static(oc.occasion_card(ctx, o, W, H), 4.0),
                    oc.confetti_finale(o, har, "CHAMPIONSHIP PLAY-OFF FINAL", "PROMOTED!", W, H)]
    finally:
        design.set_style(keep)
    return _Seq(out)


class _Seq(Scene):
    def __init__(self, scenes):
        self.scenes = scenes

    def frames(self, w, h):
        for sc in self.scenes:
            yield from sc.frames(w, h)


def _title(W: int, H: int, what: str, which: str):
    img = render.canvas(W, H)
    text_centre(img, 0, W - 1, 4, what, "label", c("QUIET"))
    text_centre(img, 0, W - 1, 13, which, "data_bold", c("INK"))
    return img


def t4_scene(app, each: float = 4.0) -> Scene:
    from .scenes import Static
    W, H = app.display.width, app.display.height
    out = []
    for name, draw, delay in _samples(app):
        out += [Static(_title(W, H, name, "NOW"), 1.2), _Styled(draw, "classic", each, delay),
                Static(_title(W, H, name, "FLOODLIGHT"), 1.2), _Styled(draw, "floodlight", each, delay)]
    return _Seq(out)


def t5_samples(app):
    """[(name, scene)] - the Floodlight pre-match cards for your team with sample data."""
    import dataclasses
    from datetime import timedelta
    from . import premium
    mc = premium.module("matchshow")                # (the match-day show: premium; the card is gated in scene())
    from .espn import Game
    from .matchday import Fixture
    key, lg, mine, other = _sample_teams(app)
    rugby = lg.sport == "rugby"
    now = app.ctx.clock.now()
    g = Game(id="t5", start=now + timedelta(minutes=74, seconds=36), state="pre", detail="", clock="", period=0,
             home=dataclasses.replace(mine, score=""), away=dataclasses.replace(other, score=""))
    fx = Fixture(g, key, lg, mine.abbr, None)
    mday = app.ctx.matchday
    if rugby:
        xv = ["WALLER", "LANGDON", "DAVISON", "COLES", "MUNGA", "PEARSON", "POLLOCK", "GRAHAM", "MITCHELL", "SMITH",
              "SLEIGHTHOLME", "DINGWALL", "HUTCHINSON", "FREEMAN", "FURBANK"]
        starters = [{"jersey": i + 1, "name": n, "captain": i == 3, "pos": "", "place": 0} for i, n in enumerate(xv)]
        subs = [{"jersey": 16 + i, "name": n, "captain": False, "pos": "", "place": 0}
                for i, n in enumerate(["MATAVESI", "IYOGUN", "MILLAR MILLS", "VAN DER MERWE", "CHICK", "JAMES",
                                       "BELLEAU", "RAMM"])]
        lu = {"formation": "", "starters": starters, "subs": subs}
    else:
        xi = [("ONANA", "G"), ("DALOT", "RB"), ("MAGUIRE", "CD-R"), ("MARTINEZ", "CD-L"), ("SHAW", "LB"),
              ("MAINOO", "DM"), ("UGARTE", "DM"), ("AMAD", "RM"), ("FERNANDES", "AM"), ("MOUNT", "LM"),
              ("HOJLUND", "F")]
        starters = [{"jersey": i + 1, "name": n, "captain": n == "FERNANDES", "pos": p, "place": i + 1}
                    for i, (n, p) in enumerate(xi)]
        lu = {"formation": "4-5-1", "starters": starters, "subs": []}
    summ = {"venue": {"name": "Home Ground", "city": ""},
            "last5": {mine.id: [{"result": r} for r in "WWLDW"], other.id: [{"result": r} for r in "LWWLW"]},
            "h2h": {mine.id: [{"result": r, "mine": a, "theirs": b, "date": now - timedelta(days=200 * (i + 1))}
                              for i, (r, a, b) in enumerate((("W", 31, 24), ("L", 17, 20), ("W", 28, 3),
                                                             ("W", 22, 19), ("L", 12, 30)))]},
            "lineups": {mine.id: lu}}
    out = [("KICK-OFF", mc.kickoff_scene(mday, fx, summ)), ("MATCH CARD", mc.match_card(mday, fx, summ)),
           ("FORM", mc.form_card(mday, fx, summ)), ("MEETINGS", mc.h2h_card(mday, fx, summ)),
           ("WEATHER", mc.weather_card(mday, fx, {"temp": 14, "code": 61, "rain": 35, "wind": 14, "night": False,
                                                  "city": ""}))]
    walk = premium.module("teamwalk") if mday.W >= 128 else None
    from .matchcards import lineup_pages
    for i, sc in enumerate(walk.scenes(mday, fx, summ) if walk is not None else
                           lineup_pages([mine], summ["lineups"], lg.sport, True, 3.0)):
        out.append(("LINE-UP %d" % (i + 1), sc))
    return [(n, s) for n, s in out if s is not None]


def t5_scene(app) -> Scene:
    keep = design.style()
    design.set_style("floodlight")
    try:
        scenes = [s for _, s in t5_samples(app)]
    finally:
        design.set_style(keep)
    return _Seq(scenes)


def t6_samples(app):
    """[(name, [scenes])] - As It Stands with a made-up round (no live data needed)."""
    from . import tables
    from .boards.sports import LeagueBoard
    from .espn import Game, Team
    from .leagues import LEAGUES
    from .livetable import LiveTables, need_lines
    W, H = app.display.width, app.display.height

    def g(gid, h, a, hs, as_, state="in"):
        return Game(id=gid, start=None, state=state, detail="", clock="60'", period=2,
                    home=Team(id=h, abbr=h, name=h, score=str(hs)), away=Team(id=a, abbr=a, name=a, score=str(as_)))

    def r(ab, name, p, w, l_, diff, pts, bp=0):
        return {"abbr": ab, "name": name.split(" ")[0], "full_name": name, "id": ab, "played": str(p), "won": str(w),
                "drawn": "0", "lost": str(l_), "diff": str(diff), "points": str(pts), "bp": str(bp), "pf": "0",
                "tries": "0", "logo": ""}

    def tries(team, n):
        return [{"kind": "try", "team": team} for _ in range(n)]

    out = []
    # the Six Nations: England's fourth try takes them top, with the bonus
    six = [{"name": "", "rows": [r("IRE", "Ireland", 3, 3, 0, 60, 14, 2), r("FRA", "France", 3, 2, 1, 40, 11, 3),
                                 r("ENG", "England", 3, 2, 1, 25, 10, 2), r("SCO", "Scotland", 3, 1, 2, -10, 6, 2),
                                 r("WAL", "Wales", 3, 1, 2, -40, 5, 1), r("ITA", "Italy", 3, 0, 3, -75, 1, 1)]}]
    lt = LiveTables(app.ctx, None)
    sixlg = LEAGUES["sixnations"]
    before = lt.build(sixlg, six, [g("a", "ENG", "IRE", 21, 17), g("b", "FRA", "SCO", 13, 10)],
                      {"a": tries("ENG", 3) + tries("IRE", 2), "b": tries("FRA", 1)})
    lt.changed_order("t6", "", before.groups[0]["rows"])
    res = lt.build(sixlg, six, [g("a", "ENG", "IRE", 28, 17), g("b", "FRA", "SCO", 13, 10)],
                   {"a": tries("ENG", 4) + tries("IRE", 2), "b": tries("FRA", 1)})
    sb = LeagueBoard({"type": "league", "league": "sixnations", "favoriteTeams": ["England"],
                      "standings": {"enabled": True}}, app.ctx)
    first = tables.ladder_scenes(before.groups[0]["rows"], sb._team_kit, ["England"], "rugby", 2.0, W, H)[:1]
    out.append(("LADDER", first + tables.ladder_scenes(res.groups[0]["rows"], sb._team_kit, ["England"], "rugby",
                                                       2.5, W, H, res, "t6", "")))
    # a ten-team league: the window, the full table and What You Need
    prem = [{"name": "", "rows": [
        r("BAT", "Bath Rugby", 6, 5, 1, 80, 26, 6), r("NOR", "Northampton Saints", 6, 5, 1, 70, 25, 5),
        r("LEI", "Leicester Tigers", 6, 4, 2, 40, 21, 5), r("BRI", "Bristol Bears", 6, 4, 2, 35, 20, 4),
        r("SAR", "Saracens", 6, 3, 3, 10, 17, 5), r("SAL", "Sale Sharks", 6, 3, 3, 0, 15, 3),
        r("EXE", "Exeter Chiefs", 6, 2, 4, -30, 12, 4), r("GLO", "Gloucester Rugby", 6, 2, 4, -40, 11, 3),
        r("HAR", "Harlequins", 6, 2, 4, -60, 10, 2), r("NEW", "Newcastle Red Bulls", 6, 0, 6, -105, 3, 3)]}]
    games = [g("1", "SAR", "NOR", 17, 26), g("2", "LEI", "BAT", 24, 20), g("3", "SAL", "BRI", 13, 13)]
    plays = {"1": tries("NOR", 3) + tries("SAR", 2), "2": tries("LEI", 3) + tries("BAT", 2), "3": tries("SAL", 1)}
    lt2 = LiveTables(app.ctx, None)
    plg = LEAGUES["prem"]
    res = lt2.build(plg, prem, games, plays)
    pb = LeagueBoard({"type": "league", "league": "prem", "favoriteTeams": ["Northampton Saints"],
                      "standings": {"enabled": True}}, app.ctx)
    rows = res.groups[0]["rows"]
    out.append(("WINDOW", [Static(tables.window_frame("PREM", rows, pb._team_kit, pb.favs, W, H, live=res), 6.0)]))
    out.append(("FULL TABLE", [tables.full_table_scene("PREM", rows, pb._team_kit, pb.favs, "rugby", 0.05, 2.5, W, H,
                                                       live=res)]))
    need = need_lines(res, "Northampton Saints", plg, games[0], lt2, short="SAINTS")
    nor = next(x for x in rows if x["abbr"] == "NOR")
    out.append(("WHAT YOU NEED", [tables.need_card(need, "PREM", pb._team_kit(nor), True, W, H)]))
    # the Pulse (strategy step 2.4): a full-time match story
    from . import pulse
    from .cards import club_colour

    def pl(kind, team, minute, player="", typ=""):
        return {"kind": kind, "team": team, "clock": "%d'" % minute, "player": player, "type": typ}
    ft = Game(id="t6p", start=None, state="post", detail="FT", clock="80'", period=2,
              home=Team(id="NOR", abbr="NOR", name="Northampton Saints", score="19"),
              away=Team(id="BAT", abbr="BAT", name="Bath Rugby", score="8"))
    plays6 = [pl("try", "NOR", 6, "George Furbank"), pl("conversion", "NOR", 7), pl("penalty", "BAT", 15, "Finn Russell"),
              pl("yellow", "BAT", 22), pl("try", "BAT", 33, "Ben Spencer"), pl("try", "NOR", 52, "Tommy Freeman"),
              pl("try", "NOR", 71, "", "Penalty Try")]
    cols = (club_colour(ft.home, "rugby"), club_colour(ft.away, "rugby"))
    out.append(("PULSE", [pulse.pulse_scene(ft, plg, plays6, [], cols, "FULL TIME", W=W, H=H)]))
    return out


def t6_scene(app) -> Scene:
    keep = design.style()
    design.set_style("floodlight")
    W, H = app.display.width, app.display.height
    try:
        out = []
        for name, scs in t6_samples(app):
            out.append(Static(_title(W, H, name, "SAMPLE"), 1.2))
            out += scs
    finally:
        design.set_style(keep)
    return _Seq(out)


def t7_scene(app) -> Scene:
    """Grand Slam day with sample teams: the day's card, the title race, a board with
    the gold Rail, then the finale."""
    from datetime import timedelta
    from .espn import Game, Team
    from .leagues import LEAGUES
    from . import occasion as occ
    W, H = app.display.width, app.display.height
    keep, keep_occ = design.style(), design.occasion()
    design.set_style("floodlight")
    try:
        g = Game(id="t7", start=app.ctx.clock.now() + timedelta(hours=3), state="pre", detail="", clock="", period=0,
                 home=Team(id="FRA", abbr="FRA", name="France"), away=Team(id="IRE", abbr="IRE", name="Ireland"))
        o = occ.Occasion("slam", "sixnations", LEAGUES["sixnations"], [g], g, team="IRE", title="GRAND SLAM DAY",
                         race=["IRE: WIN = SLAM", "FRA: BP WIN = TITLE", "ENG: NEEDS HELP"])
        out = [Static(_title(W, H, "BIG DAY", "SAMPLE"), 1.2),
               Static(occ.occasion_card(app.ctx, o, W, H), 5.0)] + occ.race_card(o)
        design.set_occasion(True)
        pages_img = render.canvas(W, H)
        text_centre(pages_img, 0, W - 1, 10, "EVERY BOARD", "data_bold", c("INK"))
        design.rail_pages(pages_img, 3, 1)
        out.append(Static(pages_img, 3.0))
        design.set_occasion(keep_occ)
        out.append(occ.finale_scene(app.ctx, o, "GRAND SLAM", "IRE", g.away, None, W, H))
    finally:
        design.set_style(keep)
        design.set_occasion(keep_occ)
    return _Seq(out)


def t8_scene(app) -> Scene:
    """The Almanac's cards with sample moments (your first team's colour where there is one)."""
    from .almanac import Moment, almanac_card
    W, H = app.display.width, app.display.height
    keep = design.style()
    design.set_style("floodlight")
    col = (0, 150, 90)
    try:
        moments = [Moment("count", "t8a", "SAMPLE", "100TH GAME", "ON THIS BOARD", colour=col),
                   Moment("streak", "t8b", "SAMPLE", "5 WINS IN A ROW", "GOING FOR 6 TODAY", colour=col),
                   Moment("last", "t8c", "LAST MEETING", "WON 31-24", "V BATH · MAR 2026", colour=col),
                   Moment("h2h", "t8d", "V BAT", "W5 L2", "ON THIS BOARD", colour=col),
                   Moment("onthisday", "t8e", "ON THIS DAY · 2014", "PREMIERSHIP FINAL", "24-20 V SARACENS"),
                   Moment("birthday", "t8f", "THIS BOARD", "1 YEAR OLD", "4,180 RESULTS REMEMBERED")]
        out = [Static(_title(W, H, "ALMANAC", "SAMPLE"), 1.2)] + [Static(almanac_card(m, W, H), 4.0) for m in moments]
    finally:
        design.set_style(keep)
    return _Seq(out)


def panel_card(W: int, H: int, panel_w: int = 64, panel_h: int = 32) -> "Image.Image":
    """Which panel is which: each panel outlined in its own colour and numbered in reading
    order (1 top left), with an arrow pointing up, the whole picture's size and a corner
    mark at the top left. If the numbers aren't in order, or the arrows point down, the
    layout or 'upside down' on the Setup page needs changing."""
    img = render.canvas(W, H)
    cols_ = ((255, 60, 60), (60, 220, 90), (70, 130, 255), (255, 200, 0), (220, 80, 255), (0, 220, 220),
             (255, 140, 0), (230, 230, 230))
    pw = panel_w if W % panel_w == 0 else W
    ph = panel_h if H % panel_h == 0 else H
    n = 0
    for ty in range(0, H, ph):
        for tx in range(0, W, pw):
            col = cols_[n % len(cols_)]
            n += 1
            box(img, tx, ty, tx + pw - 1, ty, col)
            box(img, tx, ty + ph - 1, tx + pw - 1, ty + ph - 1, col)
            box(img, tx, ty, tx, ty + ph - 1, col)
            box(img, tx + pw - 1, ty, tx + pw - 1, ty + ph - 1, col)
            num = str(n)
            role = "display" if ph >= 24 else "data_bold"
            text_centre(img, tx + pw // 2 - 4, tx + pw - 3, ty + max(2, (ph - 13) // 2), num, role, col)
            ax, ay = tx + 12, ty + ph // 2 - 6                  # an arrow pointing up
            for k in range(6):
                box(img, ax - k, ay + k, ax + k, ay + k, col)
            box(img, ax - 1, ay + 6, ax + 1, ay + 12, col)
    box(img, 0, 0, 3, 0, c("INK"))
    box(img, 0, 0, 0, 3, c("INK"))
    size = "%dx%d" % (W, H)
    text_right(img, W - 3, H - 8, size, "label", c("QUIET"))
    return img


def scene(app, card: str, night: bool = False, seconds: float = 60.0) -> Scene:
    W, H = app.display.width, app.display.height
    if card == "panel":
        pw = 64 if app.display.cols % 64 == 0 else app.display.cols
        FW, FH = getattr(app.display, "full_width", W), getattr(app.display, "full_height", H)   # the whole panel
        return Static(panel_card(FW, FH, pw, app.display.rows), seconds)
    if card == "qr":
        return Static(qr_card(app), seconds)
    if card == "n":
        return night_pairs_scene(app)
    if card == "na":
        return night_pairs_scene(app, draw=timer_options_card)
    if card == "g":
        from .glance import card_g
        return card_g(app)
    if card == "v":
        from .glancetest import scene as glance_test
        return glance_test(app)
    if card == "p":
        return photo_scene(app)
    need = PREMIUM_CARDS.get(card)
    if need and premium.module(need) is None:          # a premium card without the pack: say so
        label = next((f["label"] for f in premium.FEATURES if need in f["modules"]), "Premium")
        return Static(_title(W, H, label.upper()[:20], "PREMIUM"), min(seconds, 6.0))
    if card == "t8":
        return t8_scene(app)
    if card == "t9":
        from . import rwc
        keep = design.style()
        design.set_style("floodlight")
        try:
            out = [Static(_title(W, H, "WORLD CUP", "SAMPLE"), 1.2)] + rwc.sample_scenes(
                W, H, getattr(app.ctx, "rwc_team", "") or "England")
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t14":
        from . import tournament
        keep = design.style()
        design.set_style("floodlight")
        try:
            out = [Static(_title(W, H, "WORLD CUP, EUROS", "SAMPLE"), 1.2)] + tournament.sample_scenes(app.ctx)
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t15":
        from . import cricketcards, premium as _p
        keep = design.style()
        design.set_style("floodlight")
        try:
            show = _p.module("cricketshow")
            out = [Static(_title(W, H, "CRICKET", "SAMPLE"), 1.2)] + cricketcards.samples(app.ctx) + (show.samples(app.ctx) if show else [])
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t16":
        from . import f1story, premium as _p
        from .room import fit
        keep = design.style()
        design.set_style("floodlight")
        try:
            week, race = _p.module("raceweek"), f1story.sample()
            shown = (week.sample() if week else []) + (f1story.pages(race) if race else [])
            out = [Static(_title(W, H, "F1", "SAMPLE"), 1.2)] + [Live(lambda t, d=draw: fit(d(t), W, H), secs, step) for draw, secs, step in shown]
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t17":
        from . import cricketpast
        from .room import fit
        keep = design.style()
        design.set_style("floodlight")
        try:
            out = [Static(_title(W, H, "CRICKET GROUNDS", "SAMPLE"), 1.2)] + [Live(lambda t, d=draw: fit(d(t), W, H), secs, step) for draw, secs, step in cricketpast.tour_of_the_grounds()]
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t18":
        from . import prodarts
        from .room import fit
        keep = design.style()
        design.set_style("floodlight")
        try:
            out = [Static(_title(W, H, "DARTS", "SAMPLE"), 1.2)] + [Live(lambda t, d=draw: fit(d(t), W, H), secs, step) for draw, secs, step in prodarts.sample()]
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t12":
        return t12_scene(app)
    if card == "t13":
        return t13_scene(app)
    if card == "t11":
        return t11_scene(app)
    if card == "t10":
        from . import playoffs
        keep = design.style()
        design.set_style("floodlight")
        try:
            out = [Static(_title(W, H, "PLAYOFFS", "SAMPLE"), 1.2)] + playoffs.sample_scenes(app.ctx, W, H)
        finally:
            design.set_style(keep)
        return _Seq(out)
    if card == "t7":
        return t7_scene(app)
    if card == "t6":
        return t6_scene(app)
    if card == "t5":
        return t5_scene(app)
    if card == "t4":
        return t4_scene(app)
    if card == "t1":
        inner = t1_scene(W, H, seconds)
    elif card == "t2":
        inner = Live(lambda t: t2_card(W, H), seconds, 1.0)
    elif card == "t3":
        inner = Live(lambda t: t3_card(W, H), seconds, 1.0)
    else:
        raise ValueError("unknown test card")
    if not night:
        return inner
    hw = app.cfg.get("display") or {}

    def start():
        design.set_mode("night")
        try:
            lift = float(hw.get("nightLift", 0.85))
        except (TypeError, ValueError):
            lift = 0.85
        app.display.set_night(True, lift)
        app.display.set_brightness(int(hw.get("nightBrightness") or 35))

    def finish():
        app._auto_bright = None          # put day / night back as it should be, straight away
        app._auto_period = None
        app._apply_brightness()
    return Framed(inner, start, finish)


def qr_card(app):
    """Q: will phones read a code from this panel? The watch-party predictor's address,
    at the size the predictor uses (twice as big on a 128x64 panel)."""
    from . import qr
    from .qr import lan_address
    W, H = app.display.width, app.display.height
    FW, FH = getattr(app.display, "full_width", W), getattr(app.display, "full_height", H)
    tall = (FW, FH) == (128, 64)
    W, H = (FW, FH) if tall else (W, H)
    p = getattr(app.ctx, "party", None)
    host = (p.address if p is not None and p.address else lan_address())
    port = getattr(p, "port", 80) if p is not None else 80
    url = ("HTTP://%s%s/P/TEST" % (host, "" if port in (80, 0) else ":%d" % port)).upper()
    img = render.canvas(W, H)
    code = qr.image(url, scale=2 if tall else 1, quiet=2, lit=(190, 190, 190), max_size=H)
    img.paste(code, (1, (H - code.height) // 2))
    x0 = code.width + 4
    if W - x0 >= 56:
        design.text(img, x0, 1, "SCAN ME", "data_bold", design.c("YOU"))
        design.text(img, x0, 12, "FROM 1-2 M", "data", design.c("INK"))
        design.text(img, x0, 23, design.fit("OPENS THE GUEST PAGE", "label", W - x0 - 2), "label", design.c("QUIET"))
    else:
        design.text_centre(img, x0, W - 1, 12, "SCAN", "data_bold", design.c("YOU"))
    return img
