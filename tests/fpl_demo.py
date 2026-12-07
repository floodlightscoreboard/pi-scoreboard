# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline FPL sample data shaped like the real feed (for tests/demo)."""
NAMES = [("Raya", 1, 1), ("Gabriel", 1, 2), ("Van Dijk", 12, 2), ("Gvardiol", 13, 2), ("Mykolenko", 9, 2),
         ("B.Fernandes", 14, 3), ("M.Salah", 12, 3), ("Palmer", 7, 3), ("Haaland", 13, 4), ("Isak", 12, 4),
         ("Watkins", 2, 4), ("Pickford", 9, 1), ("Semenyo", 4, 3), ("Mbeumo", 14, 3), ("Gusto", 7, 2)]
TEAMS = {1: "ARS", 2: "AVL", 4: "BOU", 7: "CHE", 9: "EVE", 12: "LIV", 13: "MCI", 14: "MUN"}
PTS = [6, 2, 1, 8, 0, 12, 9, 2, 13, 5, 1, 3, 4, 2, 7]

BOOT = {"events": [{"id": 6, "finished": True, "is_previous": True, "is_current": False},
                   {"id": 7, "finished": True, "is_previous": False, "is_current": True}],
        "teams": [{"id": k, "short_name": v} for k, v in TEAMS.items()],
        "elements": [{"id": i + 1, "web_name": n, "team": t, "element_type": e} for i, (n, t, e) in enumerate(NAMES)]}
ENTRY = {"name": "Red Devils XI", "summary_overall_points": 412, "summary_overall_rank": 1234567,
         "leagues": {"classic": [{"id": 314, "name": "Overall", "league_type": "s"},
                                 {"id": 1111, "name": "Office Lads", "league_type": "x"},
                                 {"id": 2222, "name": "Saints Supporters", "league_type": "x"}]}}
PICKS = {"active_chip": None, "automatic_subs": [{"element_in": 15, "element_out": 5}],
         "entry_history": {"points": 71, "total_points": 412, "event_transfers_cost": 4, "overall_rank": 1234567},
         "picks": [{"element": e, "position": p, "multiplier": (2 if e == 9 else (0 if p > 11 else 1)),
                    "is_captain": e == 9, "is_vice_captain": e == 7}
                   for p, e in enumerate([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], start=1)]}
LIVE = {"elements": [{"id": i + 1, "stats": {"total_points": p, "minutes": 90}} for i, p in enumerate(PTS)]}


def league(lid, name, me_rank):
    teams = ["Klopp Til You Drop", "Saka Potatoes", "Red Devils XI", "Bruno Mars", "Ctrl Alt De Ligt",
             "Expected Toulouse", "Haaland Globetrotters", "Kante Touch This"]
    teams.remove("Red Devils XI"); teams.insert(me_rank - 1, "Red Devils XI")
    res = []
    for i, t in enumerate(teams):
        res.append({"entry": 7777777 if t.startswith("Red Devils") else 100 + i, "entry_name": t, "rank": i + 1,
                    "last_rank": [2, 1, 3, 5, 4, 6, 8, 7][i], "event_total": [55, 61, 71, 48, 66, 39, 52, 44][i],
                    "total": 450 - i * 9})
    return {"league": {"id": lid, "name": name}, "standings": {"results": res}}


def override(key):
    if "bootstrap-static" in key:
        return BOOT
    if "/picks/" in key:
        return PICKS
    if "entry/7777777/" in key:
        return ENTRY
    if "/live/" in key:
        return LIVE
    if "leagues-classic/1111" in key:
        return league(1111, "Office Lads", 3)
    if "leagues-classic/2222" in key:
        return league(2222, "Saints Supporters", 2)
    raise IOError("no fpl fixture " + key)
