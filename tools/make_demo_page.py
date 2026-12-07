#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Build the browser demo (docs/index.html): the real board software, run offline on a made-up league,
recorded frame by frame for the demo page to replay as LED dots.

    python3 tools/make_demo_page.py        # writes docs/index.html (the page) and docs/images/demo.gif (README)

Run it where the premium pack is installed (premium/) to include the Premium clips; without it the page
has the free clips only. The free clips are always recorded with the pack switched off.

docs/index.html is one self-contained file (pictures, data and font inside), from tools/demo_page.html.
GitHub Pages serves it from the docs folder.

Everything shown is invented: the Demo League (American football), its eight teams, their badges and the scores. No real club,
competition, logo or data source appears anywhere (the marketing guardrails, 20 Nov 2026).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
DOCS = os.path.join(ROOT, "docs")
TEMPLATE = os.path.join(HERE, "demo_page.html")
FONT = os.path.join(ROOT, "scoreboard", "static", "fonts", "plus-jakarta-sans-latin.woff2")

from PIL import Image, ImageDraw  # noqa: E402

W, H = 128, 32
MAX_SCENE = 14.0            # seconds of any one scene in a clip
MAX_STILL = 4500            # ms any one unchanging picture is held (the board holds them longer)
GRID = 16                   # frames per row in a clip's picture sheet

# ------------------------------------------------------------------ the Demo League (American football)
CLUBS = {   # id: (code, name, short name, colour)
    "9001": ("RPC", "Riverport Comets", "Comets", "e8590c"),
    "9002": ("GBP", "Granite Bay Pioneers", "Pioneers", "1f6fd0"),
    "9003": ("LKF", "Lakeshore Foxes", "Foxes", "c8551b"),
    "9004": ("RWL", "Redwood Lumberjacks", "Lumberjacks", "2e8b3e"),
    "9005": ("MSR", "Mesa Rattlers", "Rattlers", "b8860b"),
    "9006": ("HBG", "Harbor Gulls", "Gulls", "0f8f8f"),
    "9007": ("PRS", "Prairie Storm", "Storm", "5b2d8e"),
    "9008": ("IWM", "Ironwood Miners", "Miners", "6b6f76"),
}
YOU = "Riverport Comets"
RECORD = {"9001": "7-2", "9002": "6-3", "9003": "4-5", "9004": "5-4", "9005": "3-6", "9006": "6-3",
          "9007": "2-7", "9008": "5-4"}
KICKOFF = "2026-11-15T18:00Z"           # a Sunday, 13:00 on the US east coast, 18:00 in the UK


def _comp(tid, home, score, winner=False, linescores=()):
    code, name, short, colour = CLUBS[tid]
    return {"id": tid, "homeAway": "home" if home else "away", "score": score, "winner": winner,
            "team": {"id": tid, "abbreviation": code, "displayName": name, "shortDisplayName": short,
                     "name": short, "color": colour, "logo": "https://demo.invalid/badge/%s.png" % tid},
            "records": [{"name": "overall", "type": "total", "summary": RECORD[tid]}],
            "linescores": [{"value": v} for v in linescores]}


def _event(eid, date, h, a, hs, as_, state, period=0, clock="", situation=None, ls=((), ())):
    short = {"pre": "Sun 18:00", "post": "Final"}.get(state) or ("%s - %s" % (clock, ["", "1st", "2nd", "3rd", "4th"][period]))
    comp = {"date": date, "competitors": [
        _comp(h, True, hs, state == "post" and int(hs or 0) > int(as_ or 0), ls[0]),
        _comp(a, False, as_, state == "post" and int(as_ or 0) > int(hs or 0), ls[1])],
        "status": {"displayClock": clock, "period": period,
                   "type": {"state": state, "completed": state == "post", "shortDetail": short, "detail": short}}}
    if situation:
        comp["situation"] = situation
    return {"id": eid, "date": date, "shortName": "%s @ %s" % (CLUBS[a][0], CLUBS[h][0]), "competitions": [comp]}


def drive(down, spot, red=False, last=None):
    si = {"shortDownDistanceText": down, "downDistanceText": down, "possessionText": spot, "possession": "9001",
          "isRedZone": red, "homeTimeouts": 2, "awayTimeouts": 1}
    if last:
        si["lastPlay"] = last
    return si


TD = {"id": "td1", "type": {"text": "Passing Touchdown"}, "scoreValue": 6, "team": {"id": "9001"},
      "text": "Jay Fox 6 Yd pass from Sam Reid", "athletesInvolved": [{"displayName": "Jay Fox"}]}


def scoreboard(comets, pioneers, state="in", period=4, clock="2:10", situation=None):
    """The Comets at home to the Pioneers, and the rest of the Demo League's Sunday."""
    ls = ((7, 3, 7, comets - 17), (10, 7, 3, pioneers - 20)) if state != "pre" else ((), ())
    return {"leagues": [{"name": "Demo League", "logos": []}], "events": [
        _event("1", KICKOFF, "9001", "9002", "" if state == "pre" else str(comets),
               "" if state == "pre" else str(pioneers), state, period, clock, situation, ls),
        _event("2", KICKOFF, "9003", "9004", "14", "21", "in", 3, "8:42"),
        _event("3", KICKOFF, "9005", "9006", "10", "24", "in", 4, "11:05"),
        _event("4", "2026-11-15T21:25Z", "9007", "9008", "", "", "pre"),
    ]}


def summary(final=False):
    """The match page: the scoring plays, the division table, who's out, and the leaders."""
    rows = [("9001", 7, 2), ("9002", 6, 3), ("9008", 5, 4), ("9007", 2, 7)]
    if final:
        rows = [("9001", 8, 2), ("9002", 6, 4), ("9008", 5, 4), ("9007", 2, 7)]
    plays = [{"type": {"text": "Passing Touchdown"}, "text": "Jay Fox 6 Yd pass from Sam Reid (Max Hart Kick)",
              "team": {"id": "9001"}, "period": {"number": 4}, "clock": {"displayValue": "2:04"},
              "homeScore": 24, "awayScore": 20}]
    return {"header": {"id": "1"},
            "scoringPlays": plays,
            "standings": {"groups": [{"header": "2026 Demo North Standings", "standings": {"entries": [
                {"id": t, "team": CLUBS[t][1], "stats": [{"name": "wins", "displayValue": str(w)},
                                                         {"name": "losses", "displayValue": str(l)},
                                                         {"name": "ties", "displayValue": "0"}]}
                for t, w, l in rows]}}]},
            "injuries": [{"team": {"id": "9001"}, "injuries": [{"status": "Out", "athlete": {"shortName": "D. Vance"}}]},
                         {"team": {"id": "9002"}, "injuries": [{"status": "Out", "athlete": {"shortName": "K. Moss"}},
                                                               {"status": "Doubtful", "athlete": {"shortName": "T. Lowe"}}]}],
            "leaders": [{"team": {"id": "9001"}, "leaders": [
                {"name": "passingYards", "leaders": [{"athlete": {"displayName": "Sam Reid"}, "displayValue": "287"}]},
                {"name": "rushingYards", "leaders": [{"athlete": {"displayName": "Leo Park"}, "displayValue": "64"}]}]}]}


# ------------------------------------------------------------------ the Demo League (football / soccer)
FC = {   # id: (code, name, colour)
    "9101": ("NGT", "Northgate", "d71920"),
    "9102": ("HBS", "Harbourside", "1f6fd0"),
    "9103": ("ASH", "Ashworth", "2e8b3e"),
    "9104": ("KMR", "Kingsmere", "5b2d8e"),
    "9105": ("WXL", "Wexley", "f2b705"),
    "9106": ("BRF", "Bramford", "0f8f8f"),
    "9107": ("CRT", "Corrington", "c8551b"),
    "9108": ("OKV", "Oakvale", "6b6f76"),
}
YOU_FC = "Northgate"
FC_KICKOFF = "2026-11-15T14:00Z"


def _fcomp(tid, home, score, form, winner=False):
    code, name, colour = FC[tid]
    return {"id": tid, "homeAway": "home" if home else "away", "score": score, "winner": winner,
            "team": {"id": tid, "abbreviation": code, "displayName": name, "shortDisplayName": name,
                     "color": colour, "logo": "https://demo.invalid/badge/%s.png" % tid},
            "records": [{"name": "overall", "type": "total", "summary": form}]}


def _fevent(eid, date, h, a, hs, as_, state, minute="", plays=()):
    short = {"pre": "Sun 14:00", "post": "FT"}.get(state) or minute
    return {"id": eid, "date": date, "shortName": "%s v %s" % (FC[h][0], FC[a][0]),
            "competitions": [{"date": date, "details": list(plays), "competitors": [
                _fcomp(h, True, hs, "WWDWL", state == "post" and int(hs or 0) > int(as_ or 0)),
                _fcomp(a, False, as_, "WLWWD", state == "post" and int(as_ or 0) > int(hs or 0))],
                "status": {"displayClock": minute, "period": 2,
                           "type": {"state": state, "completed": state == "post", "shortDetail": short}}}]}


def goal(tid, minute, who):
    return {"type": {"text": "Goal"}, "clock": {"displayValue": minute}, "team": {"id": tid}, "scoringPlay": True,
            "athletesInvolved": [{"displayName": who}]}


FIRST = goal("9101", "34'", "Leo Kane")
LEVEL = goal("9102", "71'", "Rio Banks")
WINNER = goal("9101", "88'", "Leo Kane")


def soccer(home, away, state="in", minute="87'", plays=(FIRST, LEVEL)):
    """Northgate at home to Harbourside, and the rest of the Demo League's afternoon."""
    pre = state == "pre"
    return {"leagues": [{"name": "Demo League", "logos": []}], "events": [
        _fevent("11", FC_KICKOFF, "9101", "9102", "" if pre else str(home), "" if pre else str(away), state,
                minute, () if pre else plays),
        _fevent("12", FC_KICKOFF, "9103", "9104", "2", "2", "in", "86'"),
        _fevent("13", "2026-11-15T12:30Z", "9105", "9106", "0", "3", "post"),
        _fevent("14", "2026-11-16T20:00Z", "9107", "9108", "", "", "pre"),
    ]}


FC_TABLE = {"children": [{"name": "Demo League", "standings": {"entries": [
    {"team": {"id": t, "abbreviation": FC[t][0], "shortDisplayName": FC[t][1], "displayName": FC[t][1]},
     "stats": [{"name": "rank", "value": i + 1, "displayValue": str(i + 1)},
               {"name": "gamesPlayed", "displayValue": "12"}, {"name": "wins", "displayValue": str(w)},
               {"name": "ties", "displayValue": str(d)}, {"name": "losses", "displayValue": str(12 - w - d)},
               {"name": "pointDifferential", "displayValue": str(gd)}, {"name": "points", "displayValue": str(3 * w + d)}]}
    for i, (t, w, d, gd) in enumerate([("9102", 8, 2, 12), ("9101", 7, 4, 9), ("9104", 7, 2, 6), ("9103", 5, 4, 2),
                                       ("9106", 5, 2, -1), ("9108", 3, 4, -6), ("9107", 2, 4, -9), ("9105", 1, 4, -13)])]}}]}


STATE = {"board": scoreboard(17, 20, situation=drive("1st & Goal", "GBP 6", red=True)), "final": False,
         "soccer": soccer(1, 1)}


def badge(tid):
    """A plain invented badge: a shield in the club's colour with its initial."""
    from scoreboard import fonts, render
    code, colour = (CLUBS[tid][0], CLUBS[tid][3]) if tid in CLUBS else (FC[tid][0], FC[tid][2])
    c = render.hex_color(colour)
    img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(20, 15), (180, 15), (180, 110), (100, 190), (20, 110)], fill=c + (255,),
              outline=(255, 255, 255, 255))
    t = fonts.font("9x18B").render(code[0], (255, 255, 255))
    t = t.resize((t.width * 6, t.height * 6), 0)
    img.alpha_composite(t, ((200 - t.width) // 2, 40))
    return img


def override(key: str):
    if "/badge/" in key:
        b = io.BytesIO()
        badge(key.rsplit("/", 1)[1].split(".")[0]).save(b, "PNG")
        return b.getvalue()
    if "/football/nfl/scoreboard" in key:
        return STATE["board"]
    if "/football/nfl/summary" in key:
        return summary(STATE["final"])
    if "/soccer/eng.1/scoreboard" in key:
        return STATE["soccer"]
    if "eng.1/standings" in key:
        return FC_TABLE
    if "/summary" in key:
        return {}
    if "/scoreboard" in key or "/standings" in key:
        return {"events": []}
    raise IOError("not in the demo: " + key)


CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
webUI: {enabled: false}
watchdog: false
almanac: {catchUpDays: 0}
sportsDefaults:
  favoriteTeams: [Riverport Comets, Northgate]
  favoriteSticky: true
  previousDays: 0
  advanceDays: 1
celebrations: {enabled: true}
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, reportTimes: 0}
boards:
  - {type: clock}
  - {type: league, league: nfl}
  - type: league
    league: epl
    standings: {enabled: true}
  - {type: countdown, team: Riverport Comets, leagues: [nfl]}
  - {type: countdown, team: Northgate, leagues: [epl]}
"""


# ------------------------------------------------------------------ recording
class Clock:
    """Stands in for time.monotonic while frames are recorded, so a 10-second scene takes no time."""
    def __init__(self):
        self.real = time.monotonic
        self.t = self.real()

    def __call__(self):
        return self.t


def record(scenes, clock, limit=MAX_SCENE):
    """[(image, seconds)] for the scenes, each cut at `limit` seconds."""
    out = []
    for sc in scenes:
        spent = 0.0
        for img, d in sc.frames(W, H):
            d = max(0.02, float(d or 0.05))
            out.append((img.convert("RGB").copy(), d))
            clock.t += d
            spent += d
            if spent >= limit:
                break
    return out


def pack(name, frames, title, caption, dim=0.7, premium=False):
    """One clip: its distinct frames on a picture sheet, and the timeline [[frame, ms], ...]."""
    seen, sheet_frames, timeline = {}, [], []
    for img, d in frames:
        h = hashlib.sha1(img.tobytes()).hexdigest()
        if h not in seen:
            seen[h] = len(sheet_frames)
            sheet_frames.append(img)
        i, ms = seen[h], int(round(d * 1000))
        if timeline and timeline[-1][0] == i:
            timeline[-1][1] += ms
        else:
            timeline.append([i, ms])
    for t in timeline:
        t[1] = min(t[1], MAX_STILL)
    cols = min(GRID, len(sheet_frames))
    rows = (len(sheet_frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * W, rows * H))
    for n, img in enumerate(sheet_frames):
        sheet.paste(img, ((n % cols) * W, (n // cols) * H))
    b = io.BytesIO()
    sheet.save(b, "PNG", optimize=True)
    clip = {"id": name, "title": title, "caption": caption, "cols": cols, "dim": dim, "premium": premium,
            "frames": len(sheet_frames), "timeline": timeline,
            "seconds": round(sum(ms for _, ms in timeline) / 1000.0, 1)}
    return clip, b.getvalue(), sheet_frames


P = 4
_dot = Image.new("L", (P, P), 0)
ImageDraw.Draw(_dot).ellipse([0, 0, P - 1, P - 1], fill=255)


def led(img, dim):
    """A frame as the panel looks: round dots, at the clip's brightness."""
    k = dim ** 0.6
    img = img.point(lambda v: int(v * k))
    mask = Image.new("L", (W * P, H * P), 0)
    for y in range(0, H * P, P):
        for x in range(0, W * P, P):
            mask.paste(_dot, (x, y))
    out = Image.new("RGB", (W * P, H * P), (8, 8, 9))
    out.paste(img.resize((W * P, H * P), Image.NEAREST), (0, 0), mask)
    return out


def readme_gif(parts, path):
    """The README's moving picture: a few seconds of each clip, as dots."""
    frames, durations = [], []
    for clip, sheet_frames, limit in parts:
        spent = 0
        for i, ms in clip["timeline"]:
            ms = min(ms, 2500)
            frames.append(led(sheet_frames[i], clip["dim"]))
            durations.append(max(20, ms))
            spent += ms
            if spent >= limit:
                break
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=128) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True, disposal=2)


def build_app(tmp):
    from scoreboard import leagues
    for key in ("nfl", "epl"):
        leagues.LEAGUES[key] = leagues.LEAGUES[key]._replace(name="Demo League", short="DEMO")
    from scoreboard.app import App
    cfg = os.path.join(tmp, "config.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % os.path.join(tmp, "data"))
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    app.ctx.recorder.enabled = False
    return app


def at(app, *when):
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(*when, tzinfo=ZoneInfo("Europe/London")))


def refresh(app, board, data):
    STATE["soccer" if board.lg.sport == "soccer" else "board"] = data
    app.ctx.http._cache.clear()
    board.check_favourites()


def touchdown(app, league, clock):
    """Q4, 2:10 left, 1st and goal, three points down: the touchdown, then the extra point."""
    at(app, 2026, 11, 15, 21, 4)
    refresh(app, league, scoreboard(17, 20, situation=drive("1st & Goal", "GBP 6", red=True)))
    app.ctx.matchday.current()                  # (the show notes the game is live, for full time later)
    app.ctx.celebrations.queue.clear()
    before = record(league.sticky_scenes(), clock, 4.0)
    at(app, 2026, 11, 15, 21, 5)
    refresh(app, league, scoreboard(23, 20, clock="2:04", situation=drive("PAT", "GBP 15", last=TD)))
    frames = before + record(app.ctx.celebrations.pop_scenes(), clock, 20.0)
    frames += record(league.sticky_scenes(), clock, 3.0)
    refresh(app, league, scoreboard(24, 20, clock="2:04", situation=drive("1st & 10", "RPC 35")))
    frames += record(app.ctx.celebrations.pop_scenes(), clock, 6.0)          # the extra point: quiet
    return frames + record(league.sticky_scenes(), clock, 6.0)


def late_winner(app, fc, clock):
    """87 minutes, 1-1: Northgate's winner."""
    at(app, 2026, 11, 15, 15, 42)
    refresh(app, fc, soccer(1, 1, minute="87'"))
    app.ctx.matchday._cache = (-1e9, None)
    app.ctx.matchday.current()
    app.ctx.celebrations.queue.clear()
    before = record(fc.sticky_scenes(), clock, 4.0)
    at(app, 2026, 11, 15, 15, 43)
    refresh(app, fc, soccer(2, 1, minute="88'", plays=(FIRST, LEVEL, WINNER)))
    frames = before + record(app.ctx.celebrations.pop_scenes(), clock, 20.0)
    return frames + record(fc.sticky_scenes(), clock, 6.0)


def show(app, phase_clock, board, data, limit=8.0, clock=None):
    """The match-day show at a moment: before kick-off, or after the final whistle. The other sport's
    game is put back to "not today's business" so the show picks this one."""
    if board.lg.sport == "soccer":
        STATE["board"] = scoreboard(0, 0, state="pre")
    else:
        STATE["soccer"] = soccer("", "", state="pre")
    at(app, *phase_clock)
    refresh(app, board, data)
    md = app.ctx.matchday
    md._cache = (-1e9, None)                 # it keeps its answer for 30 s; the data just changed
    hit = md.takeover()
    return record(md.scenes(*hit), clock, limit) if hit else []


def free_clips(app, clock):
    """The free board (run without the premium pack)."""
    clock_board, nfl, fc = app.boards[0], app.boards[1], app.boards[2]
    clips = []
    at(app, 2026, 11, 15, 20, 31)
    refresh(app, nfl, scoreboard(17, 20, period=3, clock="6:11", situation=drive("3rd & 4", "GBP 35")))
    app.ctx.celebrations.queue.clear()
    frames = record(nfl.sticky_scenes(), clock) + record(nfl.safe_scenes(), clock)
    at(app, 2026, 11, 15, 15, 30)
    refresh(app, fc, soccer(1, 1, minute="76'"))
    app.ctx.celebrations.queue.clear()
    frames += record(fc.sticky_scenes(), clock) + record(fc.safe_scenes(), clock)
    frames += record(clock_board.safe_scenes(), clock, 4.0)
    clips.append(pack("matchday", frames, "Game day",
                      "Your game first (the down, distance and ball, or the minute and who scored), "
                      "then the rest of the league, the table and the time."))

    frames = touchdown(app, nfl, clock) + late_winner(app, fc, clock)
    clips.append(pack("score", frames, "Your team scores",
                      "The moment it happens: a touchdown, then a late winner, with who scored and the new score."))

    app.ctx.set_spoiler(3600)
    frames = record(nfl.sticky_scenes(), clock, 6.0) + record(fc.sticky_scenes(), clock, 6.0)
    frames += record(fc.safe_scenes(), clock, 8.0)
    app.ctx.set_spoiler(0)
    clips.append(pack("spoiler", frames, "Spoiler mode",
                      "Recording the game? Your teams' scores stay hidden until you're ready."))

    captured = []
    app.play = lambda scenes, **k: captured.extend(scenes)
    at(app, 2026, 11, 16, 0, 41)
    app._ember()
    clips.append(pack("night", record(captured, clock, 4.0), "Night",
                      "After midnight it dims to a quiet clock, until morning or a kickoff.", dim=0.35))
    return clips


def premium_clips(app, clock):
    """Premium: the same board with the premium pack."""
    nfl, fc = app.boards[1], app.boards[2]
    clips = []

    frames = show(app, (2026, 11, 15, 17, 32), nfl, scoreboard(0, 0, state="pre"), clock=clock)
    frames += show(app, (2026, 11, 15, 13, 32), fc, soccer("", "", state="pre"), clock=clock)
    if frames:
        clips.append(pack("buildup", frames, "The build-up",
                          "Before kickoff: the countdown, the matchup, records or form, and who's out.", premium=True))

    frames = touchdown(app, nfl, clock) + late_winner(app, fc, clock)
    clips.append(pack("fullscore", frames, "The full celebration",
                      "A late go-ahead touchdown or a last-minute winner gets the full celebration, scaled to the moment.",
                      premium=True))

    safe = fc.safe_scenes()                  # (the winner is in: the table as it stands)
    if safe:
        clips.append(pack("asitstands", record(safe[-1:], clock, 16.0), "As It Stands",
                          "Soccer and rugby: the table as it would finish if the scores stayed as they are, live.",
                          premium=True))

    STATE["final"] = True
    frames = show(app, (2026, 11, 15, 21, 20), nfl, scoreboard(24, 20, state="post", period=4, clock="0:00"), clock=clock)
    app.ctx.matchday._ended.clear()
    frames += show(app, (2026, 11, 15, 15, 58), fc, soccer(2, 1, state="post", minute="FT", plays=(FIRST, LEVEL, WINNER)),
                   clock=clock)
    if frames:
        clips.append(pack("final", frames, "Full time",
                          "After the final whistle: the result, the new record or table place, and what it means.",
                          premium=True))
    return clips


def run(part, out):
    """One part (free or premium), recorded in this process, written to `out` as JSON."""
    import base64
    tmp = tempfile.mkdtemp(prefix="sbdemo_")
    clock = Clock()
    time.monotonic = clock
    try:
        app = build_app(tmp)
        app.boards[1].prefetch()
        clips = free_clips(app, clock) if part == "free" else premium_clips(app, clock)
    finally:
        time.monotonic = clock.real
    with open(out, "w") as f:
        json.dump([{"clip": c, "png": base64.b64encode(png).decode(), "frames": [
            base64.b64encode(fr.tobytes()).decode() for fr in frames]} for c, png, frames in clips], f)


def main():
    import base64
    import subprocess
    if len(sys.argv) == 4 and sys.argv[1] == "--part":
        return run(sys.argv[2], sys.argv[3])
    parts = []
    tmp = tempfile.mkdtemp(prefix="sbdemo_")
    have_pack = os.path.isdir(os.path.join(ROOT, "premium", "scoreboard"))
    for part in ("free", "premium") if have_pack else ("free",):
        env = dict(os.environ)
        # nothing in the demo comes from the internet: any request that slips past the made-up data goes nowhere
        env.update({"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "NO_PROXY": ""})
        env.pop("https_proxy", None), env.pop("http_proxy", None), env.pop("no_proxy", None)
        if part == "free":
            env["SCOREBOARD_NO_PREMIUM"] = "1"
        out = os.path.join(tmp, part + ".json")
        subprocess.run([sys.executable, os.path.abspath(__file__), "--part", part, out], check=True, env=env)
        with open(out) as f:
            parts += json.load(f)
    if not have_pack:
        print("(no premium pack here: the page has the free clips only)")
    clips = [(p["clip"], base64.b64decode(p["png"]),
              [Image.frombytes("RGB", (W, H), base64.b64decode(b)) for b in p["frames"]]) for p in parts]
    data = {"size": [W, H], "clips": [c for c, _, _ in clips]}
    sheets = {c["id"]: base64.b64encode(png).decode() for c, png, _ in clips}
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    with open(FONT, "rb") as f:
        page = page.replace("__FONT__", base64.b64encode(f.read()).decode())
    page = page.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    page = page.replace("__SHEETS__", json.dumps(sheets, separators=(",", ":")))
    with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    by = {c["id"]: (c, fr) for c, _, fr in clips}
    readme_gif([(by["matchday"][0], by["matchday"][1], 9000), (by["score"][0], by["score"][1], 24000)],
               os.path.join(DOCS, "images", "demo.gif"))
    for c, png, _ in clips:
        print("%-10s %3d distinct frames, %5.1f s, %3.0f KB%s" % (c["id"], c["frames"], c["seconds"], len(png) / 1024,
                                                             "  (premium)" if c.get("premium") else ""))
    print("docs/index.html %.0f KB, docs/images/demo.gif %.0f KB" % (
        os.path.getsize(os.path.join(DOCS, "index.html")) / 1024,
        os.path.getsize(os.path.join(DOCS, "images", "demo.gif")) / 1024))


if __name__ == "__main__":
    main()
