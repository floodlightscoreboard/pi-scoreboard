# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Made-up cricket in the shape ESPN sends it (checked against its answers for a Test match on 27 Dec 2026): the list of
matches, a match's own page, and a tour's days. Every player and every score here is invented."""
import time

ENG, AUS = ("1", "England", "ENG", "0673c1", True), ("2", "Australia", "AUS", "f3f702", True)
ENGW, AUSW = ("1026", "England Women", "ENG-W", "0673c1", True), ("289", "Australia Women", "AUS-W", "f3f702", True)
HARB, IRON = ("9001", "Harbour", "HARB", "1d6fd8", False), ("9002", "Ironside", "IRON", "c8322e", False)
CLASSES = {"test": ("Test", "Test", "1"), "fc": ("Test", "First-class", "0"), "odi": ("ODI", "ODI", "2"), "t20": ("T20", "Twenty20", "0"),
           "hundred": ("T20", "The Hundred", "0")}
IDS = {"LIVE": "2", "LUNCH": "106", "TEA": "107", "STUMPS": "108", "RESULT": "3", "SCHEDULED": "1"}
SAID = {".": "no run", "4": "FOUR runs", "6": "SIX runs", "W": "OUT", "WD": "1 wide", "NB": "(no ball) 1 run", "1": "1 run"}


def person(name):
    return {"id": str(abs(hash(name)) % 99999), "name": "Sam " + name, "lastName": name, "displayName": "Sam " + name}


def ball(over, n, label, batter, total, hit, faced, bowler, innings=1, balls=6, other=None, how="", at=None, done=None, after=None):
    """One ball: the fourth of the 63rd over is (63, 4). `after`: the score it made, (runs, wickets)."""
    seq = innings * 100000 + over * 100 + n
    legal = label not in ("WD", "NB")
    d = {"id": str(seq), "sequence": seq, "period": innings, "shortText": "%s to %s, %s" % (bowler, batter, SAID.get(label, label + " runs")),
         "scoreValue": 0 if label in (".", "W") else 1 if label in ("WD", "NB") else int(label), "boundary": label in ("4", "6"),
         "batsman": {"athlete": person(batter), "totalRuns": total, "faced": faced, "runs": hit},
         "bowler": {"athlete": person(bowler), "wickets": 0, "conceded": 0},
         "over": {"number": over, "ball": n, "balls": balls, "complete": bool(done), "overs": over - 1 + min(n, balls) / 10.0 if legal else over - 1 + (n - 1) / 10.0},
         "dismissal": {"dismissal": label == "W", "batsman": {"athlete": person(batter)}, "text": "S %s %s" % (batter, how) if label == "W" else ""},
         "bbbTimestamp": int((time.time() if at is None else at) * 1000)}
    if after:
        d["innings"] = {"runs": after[0], "wickets": after[1], "day": 1}
    if other:
        d["otherBatsman"] = {"athlete": person(other[0]), "totalRuns": other[1]}
    return d


def _stats(**kw):
    return {"statistics": {"categories": [{"name": "general", "stats": [{"name": k, "value": v} for k, v in kw.items()]}]}}


def _score(rows, limit):
    out = []
    for i in rows:
        s = str(i["runs"]) if i["wkts"] >= 10 else "%d/%d%s" % (i["runs"], i["wkts"], "d" if i.get("declared") else "")
        out.append(s)
    s = " & ".join(out)
    if rows and rows[-1].get("now"):
        extra = "%s%s ov" % (rows[-1]["overs"], "/%d" % limit if limit else "")
        s += " (%s%s)" % (extra, ", target %d" % rows[-1]["target"] if rows[-1].get("target") else "")
    return s


def match(id="900001", series="90001", tour="Australia tour of England 2027", title="2nd Test", form="test", sides=(ENG, AUS), innings=(), balls=(), batters=(),
          bowler=None, status="LIVE", state="in", day=1, hours="11.00 start, Lunch 13.00-13.40, Tea 15.40-16.00, Close 18.00", notes=(), start="2027-06-30T10:00:00Z",
          venue="Lord's, London", winner=None, say="", limit=0, bpo=6):
    """(its league in the list, its own page). `innings`: {"side", "runs", "wkts", "overs", "per": [(runs, wickets)...], "target", "declared"}."""
    ev_type, card, cls = CLASSES[form]
    innings = [dict(i) for i in innings]
    if innings:
        innings[-1]["now"] = True
    said = {"type": {"id": IDS.get(status, "9"), "description": status.capitalize(), "state": state}, "session": "Day %d%s" % (day, "" if status != "LIVE" else "  Session 2"), "dayNumber": day, "summary": say, "longSummary": say}
    note_rows = [{"type": "hoursofplay", "text": hours}] + [{"type": "matchnote", "dayNumber": str(d), "text": s} for d, s in notes]
    comps, page_comps, rosters = [], [], []
    for i, (tid, name, abbr, col, nat) in enumerate(sides):
        mine = [x for x in innings if x["side"] == i]
        won = winner == i
        comps.append({"id": tid, "displayName": name, "abbreviation": abbr, "color": "#" + col, "isNational": nat, "order": i + 1, "score": _score(mine, limit), "winner": won})
        ls = []
        for k, x in enumerate(innings):
            row = {"period": k + 1, "runs": x["runs"] if x["side"] == i else 0, "wickets": x["wkts"] if x["side"] == i else 0, "overs": x["overs"], "isBatting": x["side"] == i,
                   "isCurrent": int(k == len(innings) - 1), "target": x.get("target", 0), "description": "all out" if x["wkts"] >= 10 else "declared" if x.get("declared") else ""}
            whole = int(x["overs"])
            row.update(_stats(bpo=str(bpo), balls=str(whole * bpo + int(round((x["overs"] - whole) * 10))), ballLimit="0", overLimit="%d.0" % limit, target=str(x.get("target", 0))))
            if x["side"] == i:
                row["statistics"]["overs"] = [[{"number": str(n + 1), "runs": str(r), "wicket": [{"runs": 1}] * w} for n, (r, w) in enumerate(x.get("per", ()))]]
            ls.append(row)
        page_comps.append({"id": tid, "order": i + 1, "score": _score(mine, limit), "winner": won, "team": {"id": tid, "displayName": name, "abbreviation": abbr}, "linescores": ls})
        roster = []
        bat = innings[-1]["side"] if innings else 0
        if i == bat:
            for n, r, f, pos, facing in batters:
                roster.append({"active": True, "activeName": "striker" if facing else "non-striker", "athlete": person(n),
                               "linescores": [{"period": len(innings), "linescores": [_stats(runs=str(r), ballsFaced=str(f), battingPosition=str(pos))]}]})
        elif bowler:
            roster.append({"active": True, "activeName": "current bowler", "athlete": person(bowler[0]),
                           "linescores": [{"period": len(innings), "linescores": [_stats(wickets=str(bowler[1]), conceded=str(bowler[2]))]}]})
        rosters.append({"team": {"id": tid}, "roster": roster + [{"active": False, "activeName": "player", "athlete": person("Nobody"), "linescores": []}]})
    ev = {"id": id, "date": start, "name": "%s v %s" % (sides[0][1], sides[1][1]), "status": state, "summary": status.capitalize(), "title": title, "eventType": ev_type,
          "location": venue.split(",")[0], "class": {"generalClassCard": card, "internationalClassId": cls}, "fullStatus": said, "competitors": comps, "notes": note_rows}
    page = {"header": {"id": id, "competitions": [{"id": id, "description": title, "date": start, "status": said, "competitors": page_comps,
                                                   "commentaries": {str(b["id"]): b for b in balls}}]},
            "notes": note_rows, "rosters": rosters, "gameInfo": {"venue": {"fullName": venue, "address": {"city": venue.split(", ")[-1]}}}}
    return {"id": series, "name": tour, "isTournament": False, "events": [ev]}, page


def listing(*leagues):
    return {"sports": [{"name": "Cricket", "leagues": list(leagues)}]}


def tour_day(*rows, calendar=()):
    """A tour's page for one day. `rows`: (id, title, form, sides, winner or None, state, say, date)."""
    evs = []
    for gid, title, form, sides, winner, state, say, at in rows:
        ev_type, card, cls = CLASSES[form]
        evs.append({"id": gid, "date": at, "name": "x", "competitions": [{
            "id": gid, "description": title, "class": {"generalClassCard": card, "eventType": ev_type, "internationalClassId": cls},
            "status": {"summary": say, "type": {"state": state, "description": "Result" if state == "post" else "Scheduled"}},
            "competitors": [{"id": s[0], "order": i + 1, "winner": "true" if winner == i else "false", "team": {"id": s[0], "displayName": s[1], "abbreviation": s[2]}}
                            for i, s in enumerate(sides)]}]})
    return {"leagues": [{"calendar": ["%sT00:00:00Z" % d for d in calendar]}], "events": evs}


def tour_now(pair, calendar=()):
    """The tour's page while a match is on: the score, and nothing about who made it."""
    lg, page = pair
    comp = page["header"]["competitions"][0]
    cs = [dict(c, linescores=[{k: v for k, v in ls.items() if k != "statistics"} for ls in c["linescores"]]) for c in comp["competitors"]]
    card = lg["events"][0]["class"]
    return {"leagues": [{"name": lg["name"], "calendar": ["%sT00:00:00Z" % d for d in calendar]}],
            "events": [{"id": comp["id"], "date": comp["date"], "name": "x", "competitions": [{"id": comp["id"], "description": comp["description"], "status": comp["status"], "competitors": cs,
                                                                                              "class": dict(card, eventType=lg["events"][0]["eventType"])}]}]}


# ---------------------------------------------------------------- matches the tests and the pictures share
def overs(total, wkts, n, seed=3):
    """`n` overs that add up to `total` for `wkts`."""
    import random
    r = random.Random(seed)
    out = [[0, 0] for _ in range(n)]
    left = total
    while left > 0:
        i, k = r.randrange(n), min(left, r.choice((1, 1, 2, 4)))
        if out[i][0] + k <= 14:
            out[i][0] += k
            left -= k
    for i in r.sample(range(n), wkts):
        out[i][1] = 1
    return [tuple(x) for x in out]


def county(**kw):
    """The four-day match on the mock-up: Harbour 245-6, Hart 84 and facing."""
    d = dict(id="900100", series="90100", tour="Coast Championship", title="7th Match", form="fc", sides=(HARB, IRON), venue="The Quay",
             innings=[dict(side=0, runs=245, wkts=6, overs=62.3, per=overs(245, 6, 63))], batters=[("Hart", 84, 120, 5, True), ("Cole", 12, 30, 7, False)], bowler=("Reid", 2, 61),
             balls=[ball(62, 6, "1", "Hart", 79, 1, 117, "Dale", done=True), ball(63, 1, ".", "Hart", 79, 0, 118, "Reid"), ball(63, 2, "4", "Hart", 83, 4, 119, "Reid"),
                    ball(63, 3, "1", "Cole", 12, 1, 30, "Reid")])
    d.update(kw)
    return match(**d)


def t20(need=23, left=14, **kw):
    """A chase: Harbour 155-4, 23 to win from 14 balls."""
    used = 120 - left
    ov = used // 6 + (used % 6) / 10.0
    n = used // 6 + (1 if used % 6 else 0)
    d = dict(id="900200", series="90200", tour="Coast T20", title="Quarter-Final", form="t20", sides=(IRON, HARB), venue="The Quay", limit=20, hours="18.30 start",
             innings=[dict(side=0, runs=177, wkts=6, overs=20.0, per=overs(177, 6, 20)), dict(side=1, runs=178 - need, wkts=4, overs=ov, target=178, per=overs(178 - need, 4, n))],
             batters=[("Hart", 62, 38, 3, True), ("Ward", 0, 0, 6, False)], bowler=("Marsh", 1, 34),
             balls=[ball(n, 1, "1", "Hart", 58, 1, 35, "Marsh", 2), ball(n, 2, ".", "Cole", 21, 0, 15, "Marsh", 2), ball(n, 3, "4", "Hart", 62, 4, 37, "Marsh", 2),
                    ball(n, 4, "W", "Cole", 21, 0, 16, "Marsh", 2, how="b Marsh 21 (16b)")])
    d.update(kw)
    return match(**d)
