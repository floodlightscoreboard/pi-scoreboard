#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline demo: renders every board from made-up sample data (no internet).

    python3 tests/demo.py out_dir

Useful for checking layouts on a laptop. The sample data mimics ESPN's real
response shapes; the logos are generated placeholders.
"""
import io
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image, ImageDraw  # noqa: E402

from scoreboard import fonts, render  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import HScroll, VScroll  # noqa: E402

TEAMS = {
    "25898": ("BAT", "Bath Rugby", "1a3cff"),
    "25903": ("LEI", "Leicester Tigers", "1d7a3a"),
    "25909": ("SAR", "Saracens", "000000"),
    "25901": ("HAR", "Harlequins", "cccccc"),
    "25907": ("NOR", "Northampton Saints", "006633"),
    "116227": ("EXE", "Exeter Chiefs", "000000"),
    "25899": ("BRI", "Bristol Bears", "002b5c"),
    "25908": ("SAL", "Sale Sharks", "00205b"),
    "359": ("ARS", "Arsenal", "ef0107"),
    "382": ("MCI", "Manchester City", "6cabdd"),
    "364": ("LIV", "Liverpool", "c8102e"),
    "363": ("CHE", "Chelsea", "034694"),
}
NO_LOGO = {"25908"}  # pretend Sale has no logo, to show the fallback badge


def logo_url(tid, sport="rugby"):
    if sport == "rugby":
        return "https://a.espncdn.com/i/teamlogos/rugby/teams/500/%s.png" % tid
    return "https://a.espncdn.com/i/teamlogos/soccer/500/%s.png" % tid


def comp(tid, home, score, form, sport="rugby", winner=False):
    abbr, name, color = TEAMS[tid]
    return {"id": tid, "homeAway": "home" if home else "away", "score": score, "winner": winner,
            "team": {"id": tid, "abbreviation": abbr, "displayName": name, "shortDisplayName": name,
                     "color": color, "logo": logo_url(tid, sport)},
            "records": [{"name": "overall", "type": "total", "summary": form}]}


def event(eid, date, h, a, hs, as_, state, short, clock="", sport="rugby", fh="WWLWD", fa="LWWLL"):
    return {"id": eid, "date": date, "shortName": "X v Y",
            "competitions": [{"date": date, "competitors": [
                comp(h, True, hs, fh, sport, state == "post" and int(hs or 0) > int(as_ or 0)),
                comp(a, False, as_, fa, sport, state == "post" and int(as_ or 0) > int(hs or 0))],
                "status": {"displayClock": clock, "period": 2,
                           "type": {"state": state, "completed": state == "post", "shortDetail": short}}}]}


PREM = {"leagues": [{"name": "Gallagher Prem", "logos": [
    {"href": "https://a.espncdn.com/guid/b207/logos/default-dark.png", "rel": ["full", "dark"]}]}],
    "events": [
        event("1", "2026-10-23T19:45Z", "25907", "25909", "31", "24", "post", "FT"),
        event("2", "2026-10-24T14:00Z", "25898", "25903", "27", "24", "in", "64'", "64'"),
        event("3", "2026-10-24T15:05Z", "25901", "116227", "7", "10", "in", "HT", "40'"),
        event("4", "2026-10-25T15:00Z", "25899", "25908", "", "", "pre", "10/25 - 11:00 AM EDT"),
    ]}

EPL = {"leagues": [{"name": "Premier League", "logos": [
    {"href": "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png", "rel": ["full", "default"]}]}],
    "events": [
        event("11", "2026-10-24T11:30Z", "359", "382", "2", "1", "post", "FT", sport="soccer"),
        event("12", "2026-10-24T14:00Z", "364", "363", "1", "1", "in", "71'", "71'", sport="soccer"),
    ]}

STANDINGS = {"children": [{"name": "Gallagher Premiership", "standings": {"entries": [
    {"team": {"abbreviation": a, "shortDisplayName": n},
     "stats": [{"name": "rank", "value": i + 1, "displayValue": str(i + 1)},
               {"name": "gamesPlayed", "displayValue": "6"},
               {"name": "pointsDifference", "displayValue": str(d)},
               {"name": "points", "displayValue": str(p)}]}
    for i, (a, n, d, p) in enumerate([("BAT", "Bath", 88, 26), ("NOR", "Northampton", 61, 23),
                                      ("LEI", "Leicester", 20, 19), ("SAR", "Saracens", 12, 18),
                                      ("BRI", "Bristol", -5, 15), ("EXE", "Exeter", -30, 11),
                                      ("HAR", "Harlequins", -41, 9), ("SAL", "Sale", -60, 6)])]}}]}

NEWS = {"articles": [{"headline": "Bath stay top after bonus-point win at the Rec"},
                     {"headline": "England name squad for Nations Championship opener"}]}

F1 = {"events": [{"shortName": "United States GP", "competitions": [
    {"type": {"abbreviation": "Qual"}, "date": "2026-10-24T21:00Z",
     "status": {"type": {"state": "post"}},
     "competitors": [{"order": i + 1, "athlete": {"shortName": n}} for i, n in enumerate(
         ["M. Verstappen", "L. Norris", "C. Leclerc", "O. Piastri", "G. Russell", "L. Hamilton"])]},
    {"type": {"abbreviation": "Race"}, "date": "2026-10-25T19:00Z", "status": {"type": {"state": "pre"}}}]}]}

PGA = {"events": [{"shortName": "Butterfield Bermuda Championship", "competitions": [{
    "date": "2026-10-22T11:00Z", "status": {"type": {"state": "in", "shortDetail": "Round 3"}},
    "competitors": [{"order": i + 1, "score": s, "status": {"position": {"displayName": p}},
                     "athlete": {"shortName": n}} for i, (p, n, s) in enumerate(
        [("1", "R. Fowler", "-14"), ("T2", "M. Wallace", "-12"), ("T2", "J. Parry", "-12"), ("4", "A. Scott", "-9")])]}]}]}


def stock(price, prev, n=60):
    import math
    closes = [prev + (price - prev) * i / n + math.sin(i / 4.0) * prev * 0.002 for i in range(n)]
    return {"chart": {"result": [{"meta": {"regularMarketPrice": price, "chartPreviousClose": prev},
                                  "indicators": {"quote": [{"close": closes}]}}]}}


def fake_logo(tid):
    abbr, _, color = TEAMS[tid]
    c = render.hex_color(color)
    img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([10, 10, 190, 190], fill=c + (255,), outline=(255, 255, 255, 255), width=10)
    f = fonts.font("9x18B")
    t = f.render(abbr[0], (255, 255, 255))
    t = t.resize((t.width * 6, t.height * 6), 0)
    img.alpha_composite(t, ((200 - t.width) // 2, (200 - t.height) // 2 + 4))
    return img


def fake_league_logo():
    img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(100, 10), (190, 60), (170, 170), (100, 195), (30, 170), (10, 60)], fill=(120, 20, 160, 255))
    d.ellipse([60, 60, 140, 140], fill=(255, 255, 255, 255))
    return img


def png(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def override(key: str):
    if "500-dark" in key:
        raise IOError("no dark variant")
    if "/teamlogos/" in key:
        tid = key.rsplit("/", 1)[1].split(".")[0]
        if tid in NO_LOGO:
            raise IOError("no logo")
        return png(fake_logo(tid))
    if "default-dark.png" in key or "leaguelogos" in key:
        return png(fake_league_logo())
    if "/rugby/267979/scoreboard" in key:
        return PREM
    if "/soccer/eng.1/scoreboard" in key:
        return EPL
    if "267979/standings" in key:
        return STANDINGS
    if "267979/news" in key or "eng.1/news" in key:
        return NEWS
    if "racing/f1" in key:
        return F1
    if "golf/pga" in key:
        return PGA
    if "api.met.no" in key or "nominatim.openstreetmap.org" in key:
        import metno_fixture
        return metno_fixture.answer(key)
    if "finance" in key:
        if "GSPC" in key:
            return stock(6712.34, 6690.10)
        if "IXIC" in key:
            return stock(21480.55, 21602.80)
        return stock(46988.12, 46850.00)
    raise IOError("no fixture for " + key)


DEMO_CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
sportsDefaults:
  scrollMode: true
  showRecord: true
  favoriteTeams: [BAT]
  previousDays: 1
  advanceDays: 3
  headlines: {enabled: true, max: 2}
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: clock}
  - type: league
    league: prem
    standings: {enabled: true}
  - {type: league, league: epl, scrollMode: false, showRecord: false, headlines: {enabled: false}}
  - {type: leaderboard, league: f1}
  - {type: leaderboard, league: pga}
  - {type: leaderboard, league: pga, horizontal: false, name: "PGA table"}
  - {type: weather, location: "", latitude: 51.4, longitude: -2.3, label: "OFFICE"}
  - {type: weather, latitude: 51.4, longitude: -2.3, name: "weather scroll", scrollMode: true}
  - {type: stocks, symbols: [S&P500, ^GSPC, NASDAQ, DOW], scrollMode: true}
  - type: text
    text: "Welcome to the Clubhouse!"
    textColor: {red: 0, green: 172, blue: 240}
"""


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    data_dir = os.path.join(out, "_data")
    import shutil
    shutil.rmtree(data_dir, ignore_errors=True)
    cfg_path = os.path.join(out, "_demo_config.yaml")
    with open(cfg_path, "w") as f:
        f.write(DEMO_CONFIG % data_dir)
    app = App(cfg_path, preview=True)
    app.ctx.http.override = override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
    W, H = app.display.width, app.display.height
    sheet_rows = []
    for bi, b in enumerate(app.boards):
        b.prefetch()
        for si, sc in enumerate(b.safe_scenes()):
            if isinstance(sc, HScroll):
                imgs = [sc.strip]
            elif isinstance(sc, VScroll):
                imgs = [sc.tall]
            else:
                imgs = [next(iter(sc.frames(W, H)))[0]]
            for img in imgs:
                name = "%02d_%s_%d.png" % (bi + 1, b.kind, si + 1)
                img.convert("RGB").resize((img.width * 4, img.height * 4), 0).save(os.path.join(out, name))
                sheet_rows.append((b.kind + ": " + b.name, img.convert("RGB")))
    print("rendered %d scenes into %s" % (len(sheet_rows), out))
    return sheet_rows


if __name__ == "__main__":
    main()
