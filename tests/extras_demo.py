#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of goal/try alert banners, the match stats card and spoiler mode.

    python3 tests/extras_demo.py out_dir
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import matchday_demo as md  # noqa: E402
from redesign_demo import FakeTime  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Team, parse_scoreboard  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

CONFIG = md.CONFIG.replace("matchDay: {enabled: true}", """matchDay: {enabled: true}
alerts: {enabled: true, leagues: [epl, prem], fullTime: true}""")


def soccer_game(state="post", short="FT"):
    e = demo.event("21", "2026-10-24T14:00Z", "359", "363", "2", "1", state, short, "90'", sport="soccer")
    for c, st in zip(e["competitions"][0]["competitors"],
                     ([("possessionPct", "58.3"), ("totalShots", "16"), ("shotsOnTarget", "7"), ("wonCorners", "8"),
                       ("foulsCommitted", "9")],
                      [("possessionPct", "41.7"), ("totalShots", "9"), ("shotsOnTarget", "3"), ("wonCorners", "2"),
                       ("foulsCommitted", "14")])):
        c["statistics"] = [{"name": n, "displayValue": v} for n, v in st]
    e["competitions"][0]["details"] = [
        {"type": {"text": "Goal"}, "clock": {"displayValue": "23'"}, "team": {"id": "359"},
         "athletesInvolved": [{"displayName": "Bukayo Saka"}], "scoringPlay": True},
        {"type": {"text": "Yellow Card"}, "clock": {"displayValue": "31'"}, "team": {"id": "363"}, "yellowCard": True},
        {"type": {"text": "Goal"}, "clock": {"displayValue": "55'"}, "team": {"id": "363"},
         "athletesInvolved": [{"displayName": "Cole Palmer"}], "scoringPlay": True},
        {"type": {"text": "Yellow Card"}, "clock": {"displayValue": "61'"}, "team": {"id": "363"}, "yellowCard": True},
        {"type": {"text": "Goal"}, "clock": {"displayValue": "67'"}, "team": {"id": "359"},
         "athletesInvolved": [{"displayName": "Bukayo Saka"}], "scoringPlay": True},
        {"type": {"text": "Red Card"}, "clock": {"displayValue": "80'"}, "team": {"id": "363"}, "redCard": True}]
    return parse_scoreboard({"events": [e]}).games[0]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_extras")
    os.makedirs(out, exist_ok=True)
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % os.path.join(out, "_data"))
    import scoreboard.alerts as al
    import scoreboard.matchday as mdmod
    import scoreboard.scenes as scn
    scn.time = mdmod.time = al.time = FakeTime
    app = App(cfg, preview=True)
    app.ctx.http.override = md.override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 27, 15, 58, tzinfo=ZoneInfo("Europe/London")))
    W, H = app.display.width, app.display.height

    # 1. stats cards (premium)
    from scoreboard import premium
    from scoreboard.espn import _plays
    plays = _plays({"details": md.PLAYS})
    if premium.installed():
        from scoreboard.stats import stats_scene
        g = soccer_game()
        sc = stats_scene(g, LEAGUES["epl"], g.plays, W, H, "FULL TIME · STATS")
        frames, firsts = md.play([sc], W, H)
        md.save(frames, out, "1_stats_football", [0, len(frames) - 1])
        rg = parse_scoreboard(md.game("in", "17", "10", "HT", "40'", 2400, 1)).games[0]
        plays = _plays({"details": md.PLAYS})
        sc = stats_scene(rg, LEAGUES["prem"], plays, W, H, "HALF TIME · STATS")
        frames, firsts = md.play([sc], W, H)
        md.save(frames, out, "2_stats_rugby", [0, len(frames) - 1])

    # 2. alert banners sliding over the clock board
    a = app.ctx.alerts
    t_ars, t_che = Team(id="359", abbr="ARS", name="Arsenal"), Team(id="363", abbr="CHE", name="Chelsea")
    t_bat, t_lei = Team(id="25898", abbr="BAT", name="Bath"), Team(id="25903", abbr="LEI", name="Leicester")
    a._push(al.Alert("EPL", "GOAL", t_ars, t_che, "2", "1", "left", "SAKA", "67'"))
    a._push(al.Alert("PREM", "TRY", t_bat, t_lei, "24", "17", "left", "REDPATH", "54'", sport="rugby"))
    a._push(al.Alert("EPL", "FT", t_ars, t_che, "2", "1", None))
    clock = app.boards[0]
    base = clock.safe_scenes()[0]
    frames = []
    img0 = next(iter(base.frames(W, H)))[0]
    for i in range(int(3 * (a.time + 1.2) / 0.04)):
        frames.append((a.compose(img0), 0.04))
        FakeTime.t += 0.04
    md.save(frames, out, "3_alerts", [12, 60, 230, 420] + ([9] if __import__("scoreboard.design").design.floodlight() else []))

    # 3. spoiler mode: the live card and the score card with the score hidden
    app.ctx.set_spoiler(3600)
    league = next(b for b in app.boards if b.kind == "league")
    md.STATE["prem"] = md.game("in", "24", "17", "49'", "49'", 2925, 2)
    app.ctx.http._cache.clear()
    sb = league._scoreboard()
    card = league._pinned_scene([g for g in sb.games], sb.league_logo)
    frames, _ = md.play([card], W, H)
    md.save(frames, out, "4_spoiler_scores", [0])
    print("spoiler on:", app.ctx.spoiler(), "live mode offered:", bool(app._sticky()))
    app.ctx.set_spoiler(0)

    # 5. test card T4: each restyled card the old way, then in Floodlight
    from scoreboard import design, testcards
    frames = []
    for name, draw, _delay in testcards._samples(app):
        for st in ("classic", "floodlight"):
            keep = design.style()
            design._style = st                  # bypass SCOREBOARD_STYLE: T4 always shows both
            try:
                frames.append((draw(0.0), 1.0))
            finally:
                design._style = keep
    md.save(frames, out, "5_compare", list(range(len(frames))))

    # 6. Floodlight tables for a 20-team league: the window (with and without your
    #    team near the top), then the full table; and a 6-team football Ladder
    if design.floodlight():
        from scoreboard import tables
        from scoreboard.boards.sports import LeagueBoard
        clubs = [("ARS", "Arsenal"), ("MCI", "Manchester City"), ("LIV", "Liverpool"), ("CHE", "Chelsea"),
                 ("AVL", "Aston Villa"), ("NEW", "Newcastle"), ("TOT", "Tottenham"), ("MUN", "Manchester United"),
                 ("BHA", "Brighton"), ("FUL", "Fulham"), ("BRE", "Brentford"), ("CRY", "Crystal Palace"),
                 ("EVE", "Everton"), ("BOU", "Bournemouth"), ("WHU", "West Ham"), ("WOL", "Wolves"),
                 ("NFO", "Nottingham Forest"), ("LEE", "Leeds"), ("BUR", "Burnley"), ("SUN", "Sunderland")]
        rows = []
        for i, (ab, name) in enumerate(clubs):
            w, d = 8 - (i * 2) // 5, i % 3
            l_ = 9 - w - d if 9 - w - d >= 0 else 0
            rows.append({"rank": i + 1, "abbr": ab, "name": name, "full_name": name, "played": str(w + d + l_),
                         "won": str(w), "drawn": str(d), "lost": str(l_), "diff": str(14 - i * 2 - (i // 5)),
                         "points": str(3 * w + d), "bp": "", "id": ab, "logo": ""})
        rows.sort(key=lambda r: (-int(r["points"]), -int(r["diff"])))
        for i, r in enumerate(rows):
            r["rank"] = i + 1
        frames = []
        for fav in ("Manchester United", "Arsenal", "Rangers"):
            board = LeagueBoard({"type": "league", "league": "epl", "favoriteTeams": [fav],
                                 "standings": {"enabled": True, "view": "glance"}}, app.ctx)
            frames.append((tables.window_frame("EPL", rows, board._team_kit, board.favs), 1.0))
        board = LeagueBoard({"type": "league", "league": "epl", "favoriteTeams": ["Manchester United"],
                             "standings": {"enabled": True}}, app.ctx)
        sc = tables.full_table_scene("EPL", rows, board._team_kit, board.favs, "soccer", 0.05, 2.5)
        fr, firsts = md.play([sc], W, H)
        frames += [fr[0], fr[-1]]
        six = [dict(r, rank=i + 1) for i, r in enumerate(rows[:4])]        # a World Cup-style group of four
        for alt in (False, True):
            frames.append((tables.ladder_frame(six, board._team_kit, ["Chelsea"], "soccer", alt), 1.0))
        md.save(frames, out, "6_tables", list(range(len(frames))))

        # 7. test card T5: the pre-match show with sample data (premium)
        if premium.installed():
            frames = [(next(iter(sc.frames(W, H)))[0], 1.0) for _, sc in testcards.t5_samples(app)]
            md.save(frames, out, "7_matchday", list(range(len(frames))))

    # 8. a board drawn from data that couldn't be refreshed for 12 minutes
    from scoreboard.scenes import Stale, Static
    league.ctx.spoiler = lambda: False
    sb = league._scoreboard()
    card = league._pinned_scene([g for g in sb.games], sb.league_logo)
    frames = [(next(iter(Stale(card, 12 * 60).frames(W, H)))[0], 1.0),
              (next(iter(Stale(Static(clock.safe_scenes()[0].frames(W, H).__next__()[0], 1.0), 3 * 3600).frames(W, H)))[0], 1.0)]
    md.save(frames, out, "8_stale", [0, 1])

    # 9. TV Sync holding your game back: the hourglass top left of the live card (premium)
    if design.floodlight() and premium.installed():
        tv = app.ctx.tvsync
        tv.set_favourites(["NOR"])
        tv.source = "stream"                    # not saved: the demo's own data folder
        lg9 = parse_scoreboard(md.game("in", "24", "17", "52'", "52'", 3100, 2)).games[0]
        img = app.ctx.matchday.live_frame(lg9, "prem", LEAGUES["prem"], plays, ["NOR"], 0.0)
        tv.source = "off"
        md.save([(img, 1.0)], out, "9_tvsync", [0])

    # 10. As It Stands: live tables during a round, and What You Need (premium)
    if design.floodlight() and premium.installed():
        as_it_stands(app, out, W, H)


def as_it_stands(app, out, W, H):
    from scoreboard import tables
    from scoreboard.boards.sports import LeagueBoard
    from scoreboard.espn import Game
    from scoreboard.livetable import LiveTables, need_lines

    def g(gid, h, a, hs, as_, state="in"):
        return Game(id=gid, start=None, state=state, detail="", clock="60'", period=2,
                    home=Team(id=h, abbr=h, name=h, score=str(hs)), away=Team(id=a, abbr=a, name=a, score=str(as_)))

    def r(ab, name, p, w, d, l_, diff, pts, bp=0):
        return {"abbr": ab, "name": name.split(" ")[0] if " " in name and ab != "MUN" else name, "full_name": name,
                "id": ab, "played": str(p), "won": str(w), "drawn": str(d), "lost": str(l_), "diff": str(diff),
                "points": str(pts), "bp": str(bp), "pf": "0", "tries": "0", "logo": ""}

    def tries(team, n):
        return [{"kind": "try", "team": team} for _ in range(n)]

    frames = []
    # Premiership, 10 teams: Saints win with a bonus at Saracens, Bath lose at Leicester
    prem = [{"name": "", "rows": [
        r("BAT", "Bath Rugby", 6, 5, 0, 1, 80, 26, 6), r("NOR", "Northampton Saints", 6, 5, 0, 1, 70, 25, 5),
        r("LEI", "Leicester Tigers", 6, 4, 0, 2, 40, 21, 5), r("BRI", "Bristol Bears", 6, 4, 0, 2, 35, 20, 4),
        r("SAR", "Saracens", 6, 3, 0, 3, 10, 17, 5), r("SAL", "Sale Sharks", 6, 3, 0, 3, 0, 15, 3),
        r("EXE", "Exeter Chiefs", 6, 2, 0, 4, -30, 12, 4), r("GLO", "Gloucester Rugby", 6, 2, 0, 4, -40, 11, 3),
        r("HAR", "Harlequins", 6, 2, 0, 4, -60, 10, 2), r("NEW", "Newcastle Red Bulls", 6, 0, 0, 6, -105, 3, 3)]}]
    games = [g("1", "SAR", "NOR", 17, 31), g("2", "LEI", "BAT", 24, 20), g("3", "SAL", "BRI", 13, 13)]
    pens = lambda team, n: [{"kind": "penalty", "team": team}] * n       # noqa: E731 (31 = four converted tries and one of these)
    plays = {"1": tries("NOR", 4) + pens("NOR", 1) + tries("SAR", 2) + pens("SAR", 1),
             "2": tries("LEI", 3) + pens("LEI", 1) + tries("BAT", 2) + pens("BAT", 2),
             "3": tries("SAL", 1) + pens("SAL", 2) + tries("BRI", 1) + pens("BRI", 2)}
    lt = LiveTables(app.ctx, None)
    res = lt.build(LEAGUES["prem"], prem, games, plays)
    board = LeagueBoard({"type": "league", "league": "prem", "favoriteTeams": ["Northampton Saints"],
                         "standings": {"enabled": True}}, app.ctx)
    frames.append((tables.window_frame("PREM", res.groups[0]["rows"], board._team_kit, board.favs, live=res), 1.0))
    sc = tables.full_table_scene("PREM", res.groups[0]["rows"], board._team_kit, board.favs, "rugby", 0.05, 2.5,
                                 live=res)
    fr, _ = md.play([sc], W, H)
    frames += [fr[0], fr[-1]]
    need = need_lines(res, "Northampton Saints", LEAGUES["prem"], games[0], lt, short="SAINTS")
    card = tables.need_card(need, "PREM", board._team_kit(res.groups[0]["rows"][0]), True, W, H)
    for k in range(len(need["lines"])):
        frames.append((card.draw(k * 3.0 + 0.1), 1.0))
    # before kick-off (countdown / match day): the table as it is, and a win's worth
    pre = g("4", "NOR", "SAR", "", "", "pre")
    res0 = lt.build(LEAGUES["prem"], prem, [], {})
    need = need_lines(res0, "Northampton Saints", LEAGUES["prem"], pre, lt, short="SAINTS")
    card = tables.need_card(need, "PREM", board._team_kit(res0.groups[0]["rows"][1]), False, W, H)
    for k in range(len(need["lines"])):
        frames.append((card.draw(k * 3.0 + 0.1), 1.0))
    md.save(frames, out, "10_as_it_stands", list(range(len(frames))))

    # the Six Nations Ladder: England score a fourth try and go top
    six = [{"name": "", "rows": [
        r("IRE", "Ireland", 3, 3, 0, 0, 60, 14, 2), r("FRA", "France", 3, 2, 0, 1, 40, 11, 3),
        r("ENG", "England", 3, 2, 0, 1, 25, 10, 2), r("SCO", "Scotland", 3, 1, 0, 2, -10, 6, 2),
        r("WAL", "Wales", 3, 1, 0, 2, -40, 5, 1), r("ITA", "Italy", 3, 0, 0, 3, -75, 1, 1)]}]
    sboard = LeagueBoard({"type": "league", "league": "sixnations", "favoriteTeams": ["England"],
                          "standings": {"enabled": True}}, app.ctx)
    lt6 = LiveTables(app.ctx, None)
    g1 = [g("s1", "ENG", "IRE", 21, 17), g("s2", "FRA", "SCO", 10, 10)]
    first = lt6.build(LEAGUES["sixnations"], six, g1, {"s1": tries("ENG", 3) + tries("IRE", 2), "s2": []})
    lt6.changed_order("sixnations", "", first.groups[0]["rows"])              # what was on the board before
    g2 = [g("s1", "ENG", "IRE", 28, 17), g("s2", "FRA", "SCO", 10, 10)]
    res6 = lt6.build(LEAGUES["sixnations"], six, g2, {"s1": tries("ENG", 4) + tries("IRE", 2), "s2": []})
    scs = tables.ladder_scenes(res6.groups[0]["rows"], sboard._team_kit, ["England"], "rugby", 2.5, W, H, res6,
                               "sixnations", "")
    fr = []
    for s in scs:
        for img, d in s.frames(W, H):
            fr.append((img, d))
    pick = [0, 3, 6] + [i for i in range(8, len(fr) - 2, 2)] + [len(fr) - 2, len(fr) - 1]
    md.save(fr, out, "11_ladder_live", sorted(set(i for i in pick if 0 <= i < len(fr))))


if __name__ == "__main__":
    main()
