# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""League table rules: points for a win, bonus points, how ties are split, and the maths to score a
result. The free board uses them to work tables out from results when ESPN's is wrong (results.py);
As It Stands (premium: livetable.py) builds on them. Moved out of livetable.py on 18 Nov 2026."""
from __future__ import annotations

import copy
from typing import Dict, List, Optional, Sequence, Tuple


SOCCER = {"win": 3, "draw": 1, "loss": 0, "order": ["points", "diff", "pf"]}
RUGBY = {"win": 4, "draw": 2, "loss": 0, "try_bonus": 4, "try_mode": "tries", "losing_bonus": 7,
         "order": ["points", "won", "diff", "pf"]}
SPECIAL = {
    "180659": {"order": ["points", "diff", "tries"], "grand_slam": 3, "games": 5},      # Six Nations
    "270559": {"try_mode": "margin3", "losing_bonus": 5, "order": ["points"]},          # Top 14 (head-to-head next)
    "270557": {"games": 18},                                                             # URC
    "271937": {"games": 4, "order": ["points"]},                                         # Champions Cup pools
    "272073": {"games": 4, "order": ["points"]},                                         # Challenge Cup pools
    "164205": {"games": 3, "order": ["points"]},           # Rugby World Cup pools (head-to-head next: ESPN's order)
    "sco.1": {"games": 38},
    # head-to-head comes before goal difference: teams level on points stay in ESPN's order
    "ita.1": {"order": ["points"]},                                                      # Serie A
    "esp.1": {"order": ["points"]},                                                      # La Liga
}
DOUBLE_ROUND = {"eng.1", "eng.2", "eng.3", "eng.4", "esp.1", "ger.1", "ger.2", "ita.1", "fra.1",
                "267979", "270559", "244293"}
SPORTS = ("soccer", "rugby")
FIELD_WORD = {"diff": ("GD", "PD"), "won": ("WINS", "WINS"), "pf": ("GOALS", "PTS FOR"), "tries": ("TRIES", "TRIES")}
KEEP_DAYS = 4


def rules_for(lg, override: Optional[dict] = None) -> dict:
    base = dict(SOCCER if lg.sport == "soccer" else RUGBY)
    base.update(SPECIAL.get(lg.espn, {}))
    if override:
        for k_cfg, k in (("tryBonus", "try_bonus"), ("losingBonus", "losing_bonus"), ("seasonGames", "games")):
            if override.get(k_cfg) is not None:
                base[k] = override[k_cfg]
    return base


def compare_tables(mine: list, official: list, ties_left: bool = False) -> dict:
    """The round check's comparison of two tables ([[abbr, points, bonus points], ...] per group):
    points and bonus points team by team (not by position, so one team out of place doesn't make
    every row below it "differ"), bonus points only when ESPN gives them (rugby), and the order -
    with `ties_left` (head-to-head competitions, where teams level on points are left in ESPN's
    order) only as far as points decide it. `rows`: the teams that differ, for the Health page."""
    rugby = any(str(x[2]).strip() for grp in official for x in grp)
    order_ok = pts_ok = bp_ok = True
    rows = []
    for gm, go in zip(mine, official):
        pm = {a: (p, b) for a, p, b in gm}
        po = {a: (p, b) for a, p, b in go}
        if set(pm) != set(po):
            order_ok = pts_ok = False

        def place(grp, a):
            i = [x[0] for x in grp].index(a)
            if ties_left:                        # the first place among the teams level on points
                p = grp[i][1]
                i = next(k for k, x in enumerate(grp) if x[1] == p)
            return i + 1
        for a, p, b in go:
            if a not in pm:
                continue
            mp, mb = pm[a]
            bad = []
            if place(gm, a) != place(go, a):
                order_ok = False
                bad.append("place")
            if str(mp) != str(p):
                pts_ok = False
                bad.append("points")
            if rugby and str(mb) != str(b):
                bp_ok = False
                bad.append("bonus")
            if bad:
                rows.append({"team": a, "ours": [place(gm, a), mp, mb if rugby else ""],
                             "espn": [place(go, a), p, b if rugby else ""]})
    out = {"order": order_ok, "points": pts_ok, "bonus": bp_ok if rugby else None, "rows": rows}
    out["ok"] = order_ok and pts_ok and bp_ok
    return out


def season_games(lg, rules: dict, n_teams: int) -> Optional[int]:
    if rules.get("games"):
        return int(rules["games"])
    if lg.espn in DOUBLE_ROUND and n_teams > 1:
        return 2 * (n_teams - 1)
    return None


def num(v, default: int = 0) -> int:
    try:
        return int(float(str(v).replace("+", "")))
    except (TypeError, ValueError):
        return default


def ordinal(n: int) -> str:
    return "%d%s" % (n, "TH" if 10 <= n % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(n % 10, "TH"))


def row_matches(r: dict, t) -> bool:
    """A standings row and a scoreboard team are the same club: by ESPN's team id when both have
    one (ESPN gives Dundee and Dundee United the same code, DUN: matching by code credited Dundee
    United's win to Dundee on 24 Oct), else by code or name."""
    rid, tid = str(r.get("id") or ""), str(getattr(t, "id", "") or "")
    if rid and tid:
        return rid == tid
    return any(t.matches(str(r.get(k) or "")) for k in ("abbr", "name", "full_name"))


def tries_in(plays: Sequence[dict]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for p in plays or []:
        if p.get("kind") == "try":
            out[p.get("team", "")] = out.get(p.get("team", ""), 0) + 1
    return out


def match_points(rules: dict, sport: str, f: int, a: int, tf: Optional[int], ta: Optional[int]) -> Tuple[int, int, int]:
    """(match points, try bonus, losing bonus) for one side."""
    res = rules["win"] if f > a else rules["draw"] if f == a else rules["loss"]
    tb = lb = 0
    if sport == "rugby":
        if tf is not None:
            if rules.get("try_mode") == "margin3":
                tb = 1 if f > a and ta is not None and tf - ta >= 3 else 0
            elif tf >= int(rules.get("try_bonus") or 4):
                tb = 1
        if f < a and a - f <= int(rules.get("losing_bonus") or 0):
            lb = 1
    return res + tb + lb, tb, lb
