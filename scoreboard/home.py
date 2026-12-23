# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""What the Home page says (control-site redesign, step 2): the one-line headline, your game or your next
game, and the rotation as the Rail shows it.

Everything about your games is read the way the panel reads it: the ESPN client has already applied TV Sync
(a delayed score stays delayed) and Recording (a recorded game comes back hidden), and Spoiler mode is
checked here, so the page can never show a score or a result the panel is holding back (brief 8.3, 9.4).
Nothing here changes what the board does.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta
from typing import Dict, List, Optional, Tuple
from . import datefmt

log = logging.getLogger(__name__)

CACHE_SECS = 10.0            # the page asks every few seconds; ESPN's own cache does the rest
AIRTIME_HOURS = 24           # how far back the flight recorder is read for each board's usual time on screen
DEFAULT_SECS = 10.0          # a board the flight recorder hasn't seen yet
FINISHED_FOR = 3 * 3600.0    # a result stays the headline this long after the final whistle (from kick-off + 2.5 h)

_lock = threading.Lock()
_cache: Dict[str, Tuple[float, object]] = {}


def _cached(key: str, make, secs: float = CACHE_SECS):
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < secs:
            return hit[1]
    value = make()
    with _lock:
        _cache[key] = (now, value)
    return value


def clear_cache():
    with _lock:
        _cache.clear()


# ------------------------------------------------------------------ your games
def _name(t) -> str:
    return (t.short_name or t.name or t.abbr or "").strip()


def _mine(app) -> List[str]:
    favs = list(getattr(app, "_mine", None) or [])
    if not favs:
        try:
            favs = list(app.ctx.tvsync.favs)
        except Exception:
            favs = []
    return [str(f) for f in favs if f]


def _sides(g, favs: List[str]):
    """(your side, the other side, you are at home) - or None when neither side is yours."""
    if any(g.home.matches(k) for k in favs):
        return g.home, g.away, True
    if any(g.away.matches(k) for k in favs):
        return g.away, g.home, False
    return None


def _sticky_boards(app):
    return [b for b in app.boards if getattr(b, "fav_sticky", False)]


def live_games(app) -> List[tuple]:
    """Your games in progress as the panel has them: [(game, league key, League, board)]."""
    out, guests = [], getattr(app.ctx, "guests", None)
    for b in _sticky_boards(app):
        try:
            for g in b.fav_live():
                if guests is not None and guests.theirs(g) is not None:
                    continue                             # (a guest's: their game, not yours)
                out.append((g, getattr(b, "key", ""), b.lg, b))
        except Exception as e:
            log.debug("home live %s: %s", getattr(b, "name", "?"), e)
    return out


def finished_games(app) -> List[tuple]:
    """Your games that finished in the last few hours (the headline reports the result for a while)."""
    favs = _mine(app)
    out, now = [], time.time()
    for b in _sticky_boards(app):
        try:
            sb = b._scoreboard()
        except Exception as e:
            log.debug("home finished %s: %s", getattr(b, "name", "?"), e)
            continue
        for g in sb.games:
            if g.state == "post" and g.start and favs and g.involves(favs) and \
                    0 <= now - g.start.timestamp() - 2.5 * 3600 <= FINISHED_FOR:
                out.append((g, getattr(b, "key", ""), b.lg, b))
    return out


def next_games(app) -> List[tuple]:
    """Each countdown board's next match, soonest first: [(game, league key, League)]."""
    found, seen = [], set()
    for b in app.boards:
        if getattr(b, "kind", "") != "countdown" or not b.enabled:
            continue
        try:
            nxt = b._next()
        except Exception as e:
            log.debug("home next %s: %s", getattr(b, "name", "?"), e)
            nxt = None
        if nxt and nxt[0].id not in seen:
            seen.add(nxt[0].id)
            found.append(nxt)
    found.sort(key=lambda x: x[0].start.timestamp() if x[0].start else 0)
    return found


def _tv(app, key: str) -> str:
    md = getattr(app.ctx, "match_detail", None)
    try:
        return md.tv_for(key) if md else ""
    except Exception:
        return ""


def _spoiled(board, g) -> bool:
    try:
        return bool(board is not None and board.spoils(g))
    except Exception:
        return False


# Clubs whose crest Home may show: /api/teamcrest.png only serves these (and clubs the board has drawn), so a
# phone can't make the Pi fetch an address of its choosing.
CRESTS: Dict[str, tuple] = {}


def _team(t, mine: bool, league: str = "") -> dict:
    out = {"abbr": t.abbr, "name": _name(t), "color": ("#" + t.color) if t.color and not t.color.startswith("#")
           else (t.color or ""), "mine": mine}
    if t.logo or t.id:
        from urllib.parse import quote
        k = "%s|%s|%s" % (league, t.abbr, t.id)
        if len(CRESTS) > 400:
            CRESTS.clear()
        CRESTS[k] = (t.logo or "", league, t.abbr, t.id)
        out["crest"] = "/api/teamcrest.png?k=" + quote(k)
    return out


def crest_for_name(app, name: str, sport: str = "") -> Optional[str]:
    """The crest key for one of your teams, by the name you gave it (Setup › Teams, the title page): from the
    clubs the board has read from ESPN, or failing that the crests it has drawn. None if it hasn't met them.
    With a sport, that sport's team of the name (England football's crest, not rugby's)."""
    from . import espn
    n = (name or "").strip().lower()
    if not n:
        return None
    v = espn.CLUBS.get("%s|%s" % (n, sport)) if sport else None
    if v is None and sport:
        from . import teamfinder
        hit = next((h for h in teamfinder.find_all(app.ctx, name) if h["sport"] == sport), None)
        if hit is not None and hit["team"].logo:
            t = hit["team"]
            v = (t.logo, hit["league"], t.abbr, t.id)
    v = v or espn.CLUBS.get(n)
    if v is None:                                   # "Saints" for "Northampton Saints", "Man Utd" for "Manchester United"
        for k2, v2 in list(espn.CLUBS.items()):
            if k2.startswith(n + " ") or n.startswith(k2 + " ") or k2 == n.replace(" fc", ""):
                v = v2
                break
    if v is None:
        for k, info in list(app.ctx.logos.seen.items()):
            if (info.get("name") or "").strip().lower() == n or (info.get("abbr") or "").lower() == n:
                v = (info.get("url") or "", info.get("league", ""), info.get("abbr", ""), info.get("id", ""))
                break
    if v is None:
        return None
    k = "%s|%s|%s" % (v[1], v[2], v[3])
    CRESTS[k] = v
    return k


_CREST_PNG: Dict[str, bytes] = {}


def league_crest_png(app, key: str) -> Optional[bytes]:
    """A competition's logo (yours if you've replaced it on the Crests page, else ESPN's), 96 px with a
    see-through background, for Setup's board list (17 Dec 2026). None until the board has seen it."""
    ck = "league:" + key
    if ck in _CREST_PNG:
        return _CREST_PNG[ck]
    logos = app.ctx.logos
    url = (getattr(logos, "leagues_seen", {}) or {}).get(key)
    if not url:
        return None
    src = logos.source(url, "league", key, "")
    if src is None:
        return None
    import io
    from PIL import Image
    im = src.convert("RGBA")
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    im.thumbnail((96, 96), Image.LANCZOS)
    pad = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    pad.paste(im, ((96 - im.width) // 2, (96 - im.height) // 2), im)
    buf = io.BytesIO()
    pad.save(buf, "PNG", optimize=True)
    if len(_CREST_PNG) > 64:
        _CREST_PNG.clear()
    _CREST_PNG[ck] = buf.getvalue()
    return _CREST_PNG[ck]


def crest_png(app, k: str) -> Optional[bytes]:
    """The club's own crest (yours if you've replaced it on the Crests page, else ESPN's, the dark-background
    version where there is one), 96 px, for Home's game cards. None if there isn't one."""
    if k in _CREST_PNG:
        return _CREST_PNG[k]
    logos = app.ctx.logos
    if k in CRESTS:
        url, league, abbr, tid = CRESTS[k]
    elif k in logos.seen:
        i = logos.seen[k]
        url, league, abbr, tid = i.get("url") or "", i.get("league", ""), i.get("abbr", ""), i.get("id", "")
    else:
        return None
    from .logos import flag_for_club
    if flag_for_club(url, league):
        url = ""
    src = logos.source(url or None, league, abbr, tid)
    if src is None:
        return None
    import io
    from PIL import Image
    im = src.convert("RGBA")
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    im.thumbnail((96, 96), Image.LANCZOS)
    pad = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    pad.paste(im, ((96 - im.width) // 2, (96 - im.height) // 2), im)
    buf = io.BytesIO()
    pad.save(buf, "PNG", optimize=True)
    if len(_CREST_PNG) > 64:
        _CREST_PNG.clear()
    _CREST_PNG[k] = buf.getvalue()
    return _CREST_PNG[k]


def _score(t) -> str:
    return str(t.score) if t.score not in (None, "") else ""


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _half_time(g) -> bool:
    d = (g.detail or "").upper()
    return d in ("HT", "HALFTIME", "HALF TIME") or "HALF" in d and "2ND" not in d and "1ST" not in d


# ------------------------------------------------------------------ the headline (brief 8.3)
def headline(app) -> dict:
    """{pre, you, rest, sub, level}: your team's name goes in `you` (YOU colour); nothing else is coloured."""
    clock = app.ctx.clock
    now = clock.now()
    today = datefmt.long(now) if hasattr(now, "strftime") else ""
    if not app.screen_on():
        return {"pre": "", "you": "", "rest": "The panel is off", "sub": "Until you turn it on", "level": "off"}
    if app.ctx.spoiler():
        sp = app.spoiler_info() or {}
        return {"pre": "", "you": "", "rest": "Your teams' scores are hidden",
                "sub": "Spoiler mode · until %s" % sp.get("until", ""), "level": "spoiler"}
    favs = _mine(app)
    live = live_games(app)
    if live:
        g, key, lg, b = live[0]
        sides = _sides(g, favs)
        others = []
        for g2, k2, lg2, b2 in live[1:]:
            if getattr(g2, "hidden", False) or _spoiled(b2, g2):
                others.append("%s v %s" % (g2.home.abbr, g2.away.abbr))
            else:
                others.append("%s %s-%s %s" % (g2.home.abbr, _score(g2.home), _score(g2.away), g2.away.abbr))
        tail = (" · also live: " + ", ".join(others)) if others else ""
        if getattr(g, "hidden", False):
            a, o = (sides[0], sides[1]) if sides else (g.home, g.away)
            return {"pre": "", "you": _name(a), "rest": " v %s is hidden until you've watched it" % _name(o),
                    "sub": "Recording · tap Watched when you've seen it" + tail, "level": "recording"}
        if _spoiled(b, g):
            # the panel is holding this score back: "lead" or "trail" would give it away (brief 9.4)
            a, o = (sides[0], sides[1]) if sides else (g.home, g.away)
            return {"pre": "", "you": _name(a), "rest": " v %s is live" % _name(o),
                    "sub": "The score is hidden on the panel · " + lg.name + tail, "level": "spoiler"}
        if sides is None:
            return {"pre": "", "you": "", "rest": "%s v %s" % (_name(g.home), _name(g.away)),
                    "sub": "LIVE · " + lg.name + tail, "level": "live"}
        me, other, _home = sides
        ms, os_ = _int(me.score), _int(other.score)
        if ms is None or os_ is None or ms == os_:
            rest = " and %s level" % _name(other)
        elif ms > os_:
            rest = " lead %s" % _name(other)
        else:
            rest = " trail %s" % _name(other)
        tv = _tv(app, key)
        sub = " · ".join(x for x in ("LIVE %s" % (g.detail or "").strip(), lg.name, tv) if x.strip())
        return {"pre": "Half time: " if _half_time(g) else "", "you": _name(me), "rest": rest, "sub": sub + tail,
                "level": "live"}
    done = finished_games(app)
    if done:
        g, key, lg, b = done[0]
        sides = _sides(g, favs)
        if sides and getattr(g, "hidden", False):
            return {"pre": "", "you": _name(sides[0]), "rest": " v %s is hidden until you've watched it" % _name(sides[1]),
                    "sub": "Recording · tap Watched when you've seen it", "level": "recording"}
        if sides and _spoiled(b, g):
            return {"pre": "", "you": _name(sides[0]), "rest": " v %s has finished" % _name(sides[1]),
                    "sub": "The score is hidden on the panel · " + lg.name, "level": "spoiler"}
        if sides:
            me, other, _home = sides
            ms, os_ = _int(me.score), _int(other.score)
            if ms is not None and os_ is not None:
                verb = " beat %s" if ms > os_ else (" lose to %s" if ms < os_ else " draw with %s")
                return {"pre": "", "you": _name(me), "rest": verb % _name(other), "sub": "Full time · " + lg.name,
                        "level": "post"}
    nxt = next_games(app)
    showing = _showing(app)
    if nxt:
        g, key, lg = nxt[0]
        sides = _sides(g, favs)
        local = clock.local(g.start) if g.start else None
        if sides and local is not None:
            me, other, home = sides
            days = (local.date() - now.date()).days
            if days <= 0:
                return {"pre": "", "you": _name(me), "rest": " v %s kicks off at %s" % (_name(other), local.strftime("%H:%M")),
                        "sub": " · ".join(x for x in (today, showing) if x), "level": "pre"}
            if days <= 6:
                when = "tomorrow" if days == 1 else "on " + local.strftime("%A")
                return {"pre": "", "you": _name(me), "rest": " %s %s %s" % ("host" if home else "visit", _name(other), when),
                        "sub": today + " · nothing of yours today", "level": "quiet"}
            return {"pre": "", "you": "", "rest": "Nothing of yours this week",
                    "sub": "Next: %s v %s, %s" % (_name(me), _name(other), datefmt.wdm(local, zero=False)), "level": "quiet"}
    return {"pre": "", "you": "", "rest": "Nothing of yours this week", "sub": today, "level": "quiet"}


def _showing(app) -> str:
    what, board = app._now
    if what == "live":
        return "your game is on the panel"
    if what == "matchday":
        return "the match-day show is on the panel"
    if what == "room":
        return "%s is on the panel" % (app.current or "a game")
    if board is not None:
        try:
            from .settings import board_title
            return board_title(board.cfg) + " on the panel"
        except Exception:
            return ""
    return ""


# ------------------------------------------------------------------ the game card
def game_card(app) -> Optional[dict]:
    """Your game (live), or your next one: teams, scores as the panel has them, kick-off, TV channel."""
    favs = _mine(app)
    clock = app.ctx.clock
    spoiler = app.ctx.spoiler()
    live = live_games(app)
    rec_ids = {r.get("id") for r in (app.ctx.recording.info() or [])}
    if live:
        g, key, lg, b = live[0]
        hide = spoiler or getattr(g, "hidden", False) or _spoiled(b, g)
        state = "live"
    else:
        nxt = next_games(app)
        if not nxt:
            return None
        g, key, lg = nxt[0]
        b, hide, state = None, spoiler or getattr(g, "hidden", False), "pre"
    sides = _sides(g, favs)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    local = clock.local(g.start) if g.start else None
    now = clock.now()
    days = (local.date() - now.date()).days if local is not None else None
    if state == "pre" and local is not None:
        lab = ("Today" if days == 0 else "Tomorrow" if days == 1 else datefmt.wdm(local, zero=False)) + local.strftime(" · %H:%M")
    else:
        lab = "LIVE %s" % (g.detail or "")
    mine_ids = {sides[0].id} if sides else set()
    return {
        "id": g.id, "key": key, "state": state, "league": lg.name, "short": lg.short, "tv": _tv(app, key),
        "label": lab, "start": g.start.timestamp() if g.start else None, "days": days,
        "left": dict(_team(left, left.id in mine_ids, key), score="" if hide else _score(left)),
        "right": dict(_team(right, right.id in mine_ids, key), score="" if hide else _score(right)),
        "hidden": bool(hide), "recording": g.id in rec_ids,
        "recorded": bool(getattr(g, "hidden", False) or g.id in rec_ids),   # you're not watching it live
        "name": "%s v %s (%s)" % (left.abbr, right.abbr, lg.short),
        "kicks": _kicks(app, g, lg) if state == "live" and not hide else None,
    }


def _kicks(app, g, lg) -> Optional[dict]:
    """The kick buttons, once a knockout's level in extra time (premium, W83)."""
    if lg.sport != "rugby" or not getattr(getattr(app.ctx, "matchday", None), "road", False):
        return None
    from . import premium
    et = premium.module("extratime")
    try:
        from types import SimpleNamespace
        return et.phone(app.ctx, g, lg, app._game_plays(SimpleNamespace(game=g, lg=lg))) if et is not None else None
    except Exception:
        return None


def _share(app) -> Optional[dict]:
    """The celebration that's just played, to share (W90, premium): offered for 45 minutes."""
    from . import premium
    cp = premium.module("collection_page")
    return cp.offer(app) if cp is not None and not app.ctx.spoiler() else None


def _yours(app) -> Optional[dict]:
    """How did you see it?, "I'm going", the season chart and What if? (premium: games_page.py)."""
    from . import premium
    gp = premium.module("games_page")
    return gp.home(app) if gp is not None else None


# ------------------------------------------------------------------ the week strip (brief 7.3, a proposal in step 5)
_WEEK: dict = {"at": 0.0, "data": None, "busy": False}
_WEEK_LOCK = threading.Lock()
WEEK_EVERY = 15 * 60.0


def _week_comps(app) -> List[tuple]:
    """(key, League, board index) for every competition the board follows: its league boards, then your teams'
    competitions from the countdowns."""
    out, seen = [], set()
    for i, b in enumerate(app.boards):
        if getattr(b, "kind", "") == "league" and getattr(b, "enabled", True) and getattr(b, "lg", None):
            k = getattr(b, "key", "")
            if k and k not in seen:
                seen.add(k)
                out.append((k, b.lg, i))
    for i, b in enumerate(app.boards):
        if getattr(b, "kind", "") == "countdown" and getattr(b, "enabled", True):
            for k, lg in getattr(b, "leagues", []) or []:
                if k not in seen:
                    seen.add(k)
                    out.append((k, lg, i))
    return out


def _build_week(app) -> dict:
    clock = app.ctx.clock
    today = clock.now().date()
    favs = _mine(app)
    days = {(today + timedelta(days=d)): {"you": [], "other": {}} for d in range(7)}
    comps, failed, gaps = _week_comps(app), [], 0
    for key, lg, bi in comps:
        try:
            games, missed = app.ctx.espn.week(lg, today)
        except Exception as e:
            log.warning("week strip: %s: %s", lg.name, e)
            games, missed = [], 7
        if missed:
            gaps += 1
            if missed >= 7:
                failed.append(lg.name)
        for g in games:
            if not g.start:
                continue
            local = clock.local(g.start)
            day = days.get(local.date())
            if day is None:
                continue
            title = _board_title(app, bi)
            sides = _sides(g, favs)
            if sides:
                left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
                mine = {sides[0].id}
                day["you"].append({"t": local.strftime("%H:%M"), "sort": g.start.timestamp(), "a": left.abbr,
                                   "b": right.abbr, "an": _name(left), "bn": _name(right),
                                   "am": left.id in mine, "bm": right.id in mine,
                                   "state": g.state, "comp": " · ".join(x for x in (lg.name, _tv(app, key)) if x),
                                   "board": bi, "title": title})
            else:
                o = day["other"].setdefault(key, {"t": local.strftime("%H:%M"), "sort": g.start.timestamp(),
                                                  "comp": lg.name, "n": 0, "board": bi, "title": title})
                o["n"] += 1
                if g.start.timestamp() < o["sort"]:
                    o["sort"], o["t"] = g.start.timestamp(), local.strftime("%H:%M")
    out = []
    for d in sorted(days):
        v = days[d]
        items = [dict(x, kind="you") for x in v["you"]] + [dict(x, kind="other") for x in v["other"].values()]
        items.sort(key=lambda x: x["sort"])
        for x in items:
            x.pop("sort", None)
        out.append({"date": d.isoformat(), "dow": d.strftime("%a"), "num": d.day, "today": d == today,
                    "you": len(v["you"]), "other": len(v["other"]), "items": items})
    if failed:
        log.warning("week strip: no answer from ESPN for %d of %d competitions (%s)", len(failed), len(comps),
                    ", ".join(failed[:5]))
    return {"days": out, "at": time.time(), "comps": len(comps), "failed": failed, "partial": bool(gaps)}


def _board_title(app, i: int) -> str:
    try:
        from .settings import board_title
        return board_title(app.boards[i].cfg)
    except Exception:
        return ""


def week(app) -> dict:
    """This week's fixtures in the competitions you follow, for Home's strip. Built in the background at most
    every 15 minutes (one ESPN request per competition, cached for hours), so Home never waits for it."""
    now = time.time()
    with _WEEK_LOCK:
        stale = _WEEK["data"] is None or now - _WEEK["at"] > WEEK_EVERY
        if stale and not _WEEK["busy"]:
            _WEEK["busy"] = True

            def run():
                try:
                    data = _build_week(app)
                    with _WEEK_LOCK:                 # some of it missing: try again in two minutes, not fifteen
                        _WEEK.update(data=data, at=time.time() - (WEEK_EVERY - 120 if data.get("partial") else 0))
                except Exception as e:
                    log.warning("week strip: %s", e)
                    with _WEEK_LOCK:
                        _WEEK["at"] = time.time() - WEEK_EVERY + 120     # try again in two minutes
                finally:
                    with _WEEK_LOCK:
                        _WEEK["busy"] = False

            threading.Thread(target=run, daemon=True, name="week-strip").start()
        data = _WEEK["data"]
    return dict(data or {"days": []}, loading=data is None)


# ------------------------------------------------------------------ the rotation (the Rail)
def _airtime(app) -> Dict[str, float]:
    """Each board's usual time on screen per turn, from the flight recorder (median of the last day's turns)."""
    fl = getattr(app.ctx, "flight", None)
    if fl is None or not getattr(fl, "enabled", False):
        return {}
    try:
        rows = fl.rows(time.time() - AIRTIME_HOURS * 3600, time.time() + 60)
    except Exception as e:
        log.debug("home airtime: %s", e)
        return {}
    turns: Dict[str, List[float]] = {}
    last_name, run = None, 0.0
    for start, secs, source, name, subject, reason, age, profile, tv, cont in rows:
        if source not in ("rotation", "show_now"):
            if last_name is not None:
                turns.setdefault(last_name, []).append(run)
            last_name, run = None, 0.0
            continue
        if name == last_name:
            run += secs or 0.0
        else:
            if last_name is not None:
                turns.setdefault(last_name, []).append(run)
            last_name, run = name, secs or 0.0
    if last_name is not None:
        turns.setdefault(last_name, []).append(run)
    out = {}
    for name, ts in turns.items():
        ts = sorted(t for t in ts if t > 0.5)
        if ts:
            out[name] = ts[len(ts) // 2]
    return out


def rotation(app) -> dict:
    """The boards the rotation will come round to, in order, each with its usual seconds; what's on now and
    for how long. The Director can still skip a board with nothing new, so times are "about"."""
    from .settings import board_title

    def make():
        air = _airtime(app)
        items = []
        for i, b in enumerate(app.boards):
            if getattr(b, "show_between", False) or not b.enabled:
                continue
            try:
                if not b.active() or not app.ctx.profiles.allows(b):
                    continue
            except Exception:
                continue
            items.append({"i": i, "title": board_title(b.cfg), "name": b.name,
                          "secs": round(air.get(b.name, DEFAULT_SECS), 1), "seen": b.name in air})
        return items

    items = _cached("rotation", make, 30.0)
    what, board = app._now
    cur = None
    if what == "board" and board is not None:
        try:
            cur = app.boards.index(board)
        except ValueError:
            cur = None
    return {"items": items, "what": what, "current": cur, "since": getattr(app, "now_since", None),
            "seq": getattr(app, "now_seq", 0)}


def predictions(app) -> dict:
    """The prediction league: its open rounds (with their Predict links) and the season table."""
    pr = getattr(app.ctx, "predictions", None)
    return pr.home_info() if pr is not None else {"on": False}


def info(app) -> dict:
    """Everything Home needs that /api/status doesn't have. Cached for a few seconds."""
    def make():
        out = {}
        for k, fn in (("headline", headline), ("game", game_card), ("predictions", predictions),
                      ("share", _share), ("yours", _yours)):
            try:
                out[k] = fn(app)
            except Exception as e:
                log.warning("home %s: %s", k, e)
                out[k] = None
        return out
    out = dict(_cached("info", make))
    out["rotation"] = rotation(app)
    try:
        out["matchday"] = match_day_order(app)
    except Exception as e:
        log.warning("home match day: %s", e)
        out["matchday"] = None
    return out


def match_day_order(app) -> Optional[dict]:
    """Match day, in order (Premium, arc.py): the chapters before kick-off with their times, then kick-off
    and tonight's highlights. None when there's no match day on, or nothing to show for it."""
    md = getattr(app.ctx, "matchday", None)
    arc = getattr(md, "arc", None)
    if arc is None or not arc.on():
        return None
    from . import premium
    hl = premium.module("highlights")
    tonight = {"id": "highlights", "name": "Highlights", "at": md.highlights_at, "state": "next", "show": False,
               "sub": "Your day's goals, once"} if hl is not None and md.highlights else None
    hit = md.current()
    if not hit:
        return None
    phase, fx = hit
    g = fx.game
    if phase == "pre" and g.start:
        subs = {"buildup": "A visit every few minutes", "h2h": "Three pages, then your boards", "news": "Both line-ups",
                "fills": "Match day takes the panel", "five": "The clock and the crowd"}
        from . import ussports
        if ussports.is_us(fx.lg.sport):
            subs["news"] = "Who's out"
        if not md.share:
            subs["buildup"] = subs["h2h"] = "All match day"
        rows = [dict(r, sub=subs.get(r["id"], "")) for r in arc.order(fx)]
        for r in rows:
            if r["id"] == "news" and r["state"] == "wait":
                r["sub"] += ", as soon as they land" if subs["news"] == "Both line-ups" else ", an hour or so before"
        rows.append({"id": "kickoff", "name": ussports.walkout_word(fx.lg.sport).capitalize(), "show": False, "state": "next",
                     "at": app.ctx.clock.local(g.start).strftime("%H:%M"), "sub": "Then your live game"})
        return {"title": "Match day, in order", "rows": rows + ([tonight] if tonight else [])}
    if phase == "post" and tonight is not None and not app.ctx.spoiler() and not getattr(g, "hidden", False):
        return {"title": "Still to come", "rows": [dict(tonight, show=True)]}
    return None
