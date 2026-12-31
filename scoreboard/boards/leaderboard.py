# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Golf and motor-racing leaderboards (PGA, LIV, DP World Tour, F1, IndyCar...)."""
from __future__ import annotations

from typing import List, Optional

from .. import datefmt
from .. import design, fonts, render, style
from ..config import duration
from .. import premium

golf = premium.module("golf")          # golf extras: majors, your players, the Ryder Cup (premium)
from ..espn import _league_logo, parse_time
from ..leagues import LEADERBOARDS, resolve
from ..scenes import BoxScroll, HScroll, Live, Scene, SlideUp, StopGo, VScroll, pages
from .base import Board


def _surname(athlete: dict) -> str:
    short = athlete.get("shortName") or athlete.get("displayName") or "?"
    if ". " in short:
        short = short.split(". ", 1)[1]
    return short.upper()


class LeaderboardBoard(Board):
    kind = "leaderboard"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        self.lg = resolve(cfg, LEADERBOARDS)
        self.name = cfg.get("name", self.lg.name)
        self.limit = int(cfg.get("limitPlayers", 0) or 0)
        self.horizontal = bool(cfg.get("horizontal", True))
        self.header = bool(cfg.get("headerText", True))
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.scroll_delay = duration(cfg.get("scrollDelay"), 0.05)
        self.key = str(cfg.get("league", self.lg.espn)).lower()
        self.show_logo = bool(cfg.get("showLogo", True))   # league logo before the title
        self.logo_url = str(cfg.get("logo") or "")
        self.driver_teams = driver_teams(cfg.get("driverTeams"))   # F1: a driver who changed team
        self.weekend_card = cfg.get("weekendCard", True) is not False   # F1: the weekend card (f1weekend.py)
        self.tyre_stints = cfg.get("tyreStints", True) is not False     # F1: the tyres after the race
        self.race_story = cfg.get("raceStory", True) is not False       # F1: how it was won (f1story.py)
        self.race_week = cfg.get("raceWeek", True) is not False         # F1, Premium: the circuit all week (the pack's raceweek.py)
        self.driver = str(cfg.get("driver") or "")                      # ...and your driver
        self._f1: dict = {}                                             # what the F1 pages remember between turns
        # your golfers: this board's favoritePlayers, else golfPlayers for every golf board
        self.players = [str(p) for p in (cfg.get("favoritePlayers") or getattr(ctx, "golf_players", None) or [])]

    def prefetch(self):
        self.ctx.espn.leaderboard(self.lg)

    def live_now(self) -> bool:
        """A round or session going on now (the Weekday mode shows the board only then, after 10:00)."""
        for ev in (self.ctx.espn.leaderboard(self.lg).get("events") or [])[:1]:
            for comp in ev.get("competitions") or [ev]:
                if (((comp.get("status") or {}).get("type") or {}).get("state")) == "in":
                    return True
        return False

    # ---------------------------------------------------------------- data
    def _when(self, iso: Optional[str]) -> str:
        t = parse_time(iso)
        if not t:
            return ""
        local = self.ctx.clock.local(t)
        return (datefmt.wdm(local) + local.strftime(" " + ("%H:%M" if self.h24 else "%I:%M%p"))).upper()

    def _entries(self):
        """-> (title, subtitle, [(pos, name, value, color)])"""
        data = self.ctx.espn.leaderboard(self.lg)
        events = data.get("events") or []
        if not events:
            return None
        ev = events[0]
        title = (ev.get("shortName") or ev.get("name") or self.lg.name).upper()
        comps = ev.get("competitions") or []
        if not comps:
            return title, "", []

        if self.lg.sport == "racing":
            # pick the latest session that has started; else announce the next one
            started = [c for c in comps if ((c.get("status") or {}).get("type") or {}).get("state") in ("in", "post")
                       and c.get("competitors")]
            if not started:
                nxt = comps[0]
                sess = ((nxt.get("type") or {}).get("abbreviation") or "").upper()
                return title, "NEXT %s %s" % (sess, self._when(nxt.get("date"))), []
            comp = started[-1]
            sess = ((comp.get("type") or {}).get("abbreviation") or "").upper()
            state = comp["status"]["type"].get("state")
            sub = sess + (" LIVE" if state == "in" else "")
            rows = []
            for c in sorted(comp.get("competitors") or [], key=lambda c: c.get("order") or 999):
                rows.append((str(c.get("order", "")), _surname(c.get("athlete") or {}), "", render.WHITE))
            return title, sub, rows

        comp = comps[0]
        st = (comp.get("status") or ev.get("status") or {}).get("type") or {}
        if st.get("state") == "pre":
            return title, "STARTS " + self._when(comp.get("date") or ev.get("date")), []
        sub = (st.get("shortDetail") or st.get("detail") or "").upper()
        rows = []
        for c in sorted(comp.get("competitors") or [], key=lambda c: c.get("order") or c.get("sortOrder") or 999):
            pos = ((c.get("status") or {}).get("position") or {}).get("displayName") or str(c.get("order", ""))
            score = c.get("score")
            if isinstance(score, dict):
                score = score.get("displayValue") or ""
            score = str(score or "")
            col = render.RED if score.startswith("-") else (render.WHITE if score in ("E", "") else render.GREEN)
            rows.append((pos, _surname(c.get("athlete") or {}), score, col))
        return title, sub, rows

    # -------------------------------------------------------------- scenes
    def _weekend(self) -> List[Scene]:
        """F1 race weekends: the sessions, the grid and the standings before the tower."""
        if not self.weekend_card or self.key != "f1":
            return []
        try:
            from ..f1weekend import F1Weekend
            return F1Weekend(self.ctx, tyres=self.tyre_stints, story=self.race_story, memo=self._f1).scenes(self.width, self.height)
        except Exception as e:
            import logging
            logging.getLogger(__name__).debug("f1 weekend: %s", e)
            return []

    def _week(self) -> List[Scene]:
        """F1 with Premium, from the Monday of a race week until the race: the circuit, who wins there, your driver there."""
        show = premium.module("raceweek") if self.race_week and self.key == "f1" else None
        if show is None:
            return []
        try:
            ev = (self.ctx.espn.leaderboard(self.lg).get("events") or [None])[0]
            return show.pages(self, ev) if ev else []
        except Exception as e:                           # the week's pages are extras: the board goes up without them
            import logging
            logging.getLogger(__name__).warning("race week: %s: %s", type(e).__name__, e)
            return []

    def _logo_tile(self):
        """League logo scaled to the full panel height (e.g. the F1 logo)."""
        if not self.show_logo:
            return None
        url = self.logo_url
        if not url:
            leagues = self.ctx.espn.leaderboard(self.lg).get("leagues") or []
            url = _league_logo(leagues[0]) if leagues else ""
        H = self.height
        logo = self.ctx.logos.get(url or None, (H * 6, H), "league", self.key, "")  # height decides the size
        if logo is None:
            return None
        tile = render.canvas(logo.width, H)
        render.paste(tile, logo, (0, (H - logo.height) // 2))
        return tile

    def scenes(self) -> List[Scene]:
        from .. import compact, design
        if compact.on(self.width):                       # one 64x32 panel
            sc = compact.leaderboard_scenes(self)
            if sc is not None:
                return sc
        if (self.layout in ("table", "tower") and self.width >= 96) or (design.floodlight() and self.width >= 128):
            own = self._redesign()
            extra = self._week() + self._weekend()
            if own and extra:                            # the title page first, then the rest, then the tower
                return own[:1] + extra + [s for s in own[1:] if not isinstance(s, SlideUp)]
            return extra + own
        res = self._entries()
        if not res:
            return []
        title, sub, rows = res
        if self.limit:
            rows = rows[: self.limit]
        H, W = self.height, self.width
        if self.horizontal or not rows:
            f = fonts.font("7x13B")
            parts = []
            if self.header:
                parts.append((title, render.YELLOW))
                if sub:
                    parts.append((sub, render.CYAN))
            # header: [logo] [race title] [session], logo sitting close to the title
            header = []
            logo = self._logo_tile() if self.header else None
            if logo is not None:
                header.append(logo)
            if parts:
                header.append(render.text_strip(parts, f, H, gap=10))
            pieces = [render.hstack(header, 6, H)] if header else []
            for pos, name, val, col in rows:
                pieces.append(render.text_strip(
                    [(pos, render.GREY), (name, render.WHITE), (val, col)], f, H, gap=5))
            strip = render.hstack(pieces, 14, H)
            return [HScroll(strip, self.scroll_delay)]
        f = fonts.font("5x8")
        lines = []
        if self.header:
            for txt, c in ((title, render.YELLOW), (sub, render.CYAN)):
                if txt:
                    ln = render.canvas(W, f.height)
                    render.text_centered(ln, 0, render.truncate(txt, f, W - 2), f, c)
                    lines.append(ln)
        for pos, name, val, col in rows:
            ln = render.canvas(W, f.height)
            render.text_right(ln, 0, pos, f, render.GREY, int(W * 0.14))
            f.draw(ln, (int(W * 0.17), 0), render.truncate(name, f, int(W * 0.6)), render.WHITE)
            render.text_right(ln, 0, val, f, col, W - 2)
            lines.append(ln)
        return [VScroll(render.vstack(lines, W), self.scroll_delay, duration=self.board_delay)]


# ------------------------------------------------------------- redesign
# Team colours for the F1 timing tower (matched on the team / maker name).
F1_TEAMS = [("mclaren", "ff8000"), ("red bull", "3a5bff"), ("ferrari", "ff1e1e"), ("mercedes", "00d2be"),
            ("aston", "00a070"), ("alpine", "ff5fb4"), ("williams", "37bedd"), ("haas", "b6babd"),
            ("racing bulls", "6c98ff"), ("rb ", "6c98ff"), ("sauber", "52e252"), ("audi", "c0c0c0"),
            ("cadillac", "e8c547")]
# ESPN's F1 feed names each driver but not their team (checked 25 Oct 2026, US GP): no team, car or
# code. So the 2026 grid is kept here, by ESPN athlete id and surname: (code, team). A driver who
# changes team is set on the board's Settings ("F1: drivers' teams"), e.g. "Herta = Cadillac".
F1_GRID = [
    # id     surname       code   team
    ("5579", "NORRIS", "NOR", "McLaren"), ("5752", "PIASTRI", "PIA", "McLaren"),
    ("5498", "LECLERC", "LEC", "Ferrari"), ("868", "HAMILTON", "HAM", "Ferrari"),
    ("4665", "VERSTAPPEN", "VER", "Red Bull"), ("5790", "HADJAR", "HAD", "Red Bull"),
    ("5503", "RUSSELL", "RUS", "Mercedes"), ("5829", "ANTONELLI", "ANT", "Mercedes"),
    ("348", "ALONSO", "ALO", "Aston Martin"), ("4775", "STROLL", "STR", "Aston Martin"),
    ("5501", "GASLY", "GAS", "Alpine"), ("5823", "COLAPINTO", "COL", "Alpine"),
    ("5592", "ALBON", "ALB", "Williams"), ("4686", "SAINZ", "SAI", "Williams"),
    ("4678", "OCON", "OCO", "Haas"), ("5789", "BEARMAN", "BEA", "Haas"),
    ("5741", "LAWSON", "LAW", "Racing Bulls"), ("5855", "LINDBLAD", "LIN", "Racing Bulls"),
    ("4396", "HULKENBERG", "HUL", "Audi"), ("5835", "BORTOLETO", "BOR", "Audi"),
    ("4472", "PEREZ", "PER", "Cadillac"), ("4520", "BOTTAS", "BOT", "Cadillac"),
    ("5892", "HERTA", "HER", "Cadillac"), ("", "CAMARA", "CAM", "Haas"),
]


def _plain(s: str) -> str:
    """HÜLKENBERG -> HULKENBERG, PÉREZ -> PEREZ (the panel's letters are plain A-Z)."""
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(ch)).upper()


def driver_teams(lines) -> dict:
    """The board's "F1: drivers' teams" setting, ["Herta = Cadillac", ...] -> {"HERTA": "Cadillac"}."""
    out = {}
    for ln in lines or []:
        if "=" in str(ln):
            who, team = str(ln).split("=", 1)
            if who.strip() and team.strip():
                out[_plain(who.strip()).split()[-1]] = team.strip()
    return out


def f1_driver(c: dict, extra: Optional[dict] = None):
    """(code, team) for an F1 competitor: the board's own setting first, then the grid above."""
    ath = c.get("athlete") or {}
    sur = _plain(_surname(ath)).split()[-1] if _surname(ath) else ""
    code, team = "", ""
    for aid, s_, cd, tm in F1_GRID:
        if str(c.get("id") or ath.get("id") or "") == aid or s_ == sur:
            code, team = cd, tm
            break
    team = (extra or {}).get(sur) or team
    code = _plain(ath.get("abbreviation") or "") or code or sur[:3]
    return code, team


GOLF_GREEN = design.ident("GOLF_GREEN")
F1_RED = design.ident("F1_RED")


def _match_team(blob: str):
    blob = " ".join(str(blob or "").lower().split()) + " "
    for key, hexc in F1_TEAMS:
        if key in blob:
            return render.hex_color(hexc)
    return None


def _team_col(c: dict, team: str = ""):
    """The colour for a competitor: the team ESPN names, else `team` (the built-in grid), else
    ESPN's own team colour, else grey."""
    names = []
    for k in ("vehicle", "team", "manufacturer"):
        v = c.get(k)
        if isinstance(v, dict):
            names += [str(v.get(x) or "") for x in ("manufacturer", "displayName", "name", "teamName")]
        elif v:
            names.append(str(v))
    col = _match_team(" ".join(names)) or (_match_team(team) if team else None)
    if col:
        return col
    col = (c.get("team") or {}).get("color") if isinstance(c.get("team"), dict) else None
    return render.brighten(render.hex_color(col)) if col else render.GREY


def f1_colour(c: dict, extra: Optional[dict] = None):
    """(code, colour) for the tower: a team set in Settings first, then ESPN's, then the grid."""
    code, team = f1_driver(c, extra)
    sur = _plain(_surname(c.get("athlete") or {})).split()[-1] if (c.get("athlete") or {}) else ""
    if extra and sur in extra:
        return code, _match_team(extra[sur]) or _team_col(c, team)
    return code, _team_col(c, team)


def _stat(c: dict, *names) -> str:
    for n in names:
        v = c.get(n)
        if v not in (None, "", {}):
            return str(v.get("displayValue") if isinstance(v, dict) else v)
    for st in c.get("statistics") or []:
        if st.get("name") in names or st.get("abbreviation") in names:
            return str(st.get("displayValue") or st.get("value") or "")
    return ""


def _redesign(self) -> List[Scene]:
    data = self.ctx.espn.leaderboard(self.lg)
    events = data.get("events") or []
    if not events:
        return []
    ev = events[0]
    W, H = self.width, self.height
    title = (ev.get("name") or ev.get("shortName") or self.lg.name).upper()
    comps = ev.get("competitions") or []
    racing = self.lg.sport == "racing"
    from .. import design
    fl = design.floodlight() and W >= 128
    if not racing and golf is not None and golf.is_team_match_play(ev):     # Ryder / Presidents / Solheim Cup
        if fl:
            return golf.floodlight_match_play_scenes(ev, W, H, self.scroll_delay, self.scroll_pause)
        return golf.match_play_scenes(ev, W, H, self.scroll_delay, self.scroll_pause)
    is_major = "" if racing or golf is None else golf.major(ev.get("name") or ev.get("shortName") or "")
    comp = None
    if racing:
        started = [c for c in comps if ((c.get("status") or {}).get("type") or {}).get("state") in ("in", "post")
                   and c.get("competitors")]
        comp = started[-1] if started else (comps[0] if comps else None)
    elif comps:
        comp = comps[0]
    st = ((comp or {}).get("status") or ev.get("status") or {})
    stype = st.get("type") or {}
    state = stype.get("state", "pre")
    venue = ((comp or {}).get("venue") or ev.get("venue") or ev.get("circuit") or {})
    venue = (venue.get("fullName") or venue.get("name") or "").upper() if isinstance(venue, dict) else ""
    detail = (stype.get("shortDetail") or stype.get("detail") or "").upper()
    sess = (((comp or {}).get("type") or {}).get("abbreviation") or "").upper()

    rows = []
    for c in sorted((comp or {}).get("competitors") or [],
                    key=lambda c: c.get("order") or c.get("sortOrder") or 999):
        ath = c.get("athlete") or {}
        sur = _surname(ath)
        if racing:
            code, col = f1_colour(c, self.driver_teams)
            rows.append({"pos": str(c.get("order", "")), "name": sur, "code": code,
                         "gap": _stat(c, "behind", "behindLeader", "gap", "GAP"), "col": col})
        else:
            pos = ((c.get("status") or {}).get("position") or {}).get("displayName") or str(c.get("order", ""))
            score = c.get("score")
            if isinstance(score, dict):
                score = score.get("displayValue") or ""
            score = str(score or "")
            cst = c.get("status") or {}
            thru = str(cst.get("thru") or cst.get("displayValue") or "")
            if thru in ("18", "18.0"):
                thru = "F"
            if not thru and cst.get("teeTime"):
                tt = parse_time(cst.get("teeTime"))
                if tt:
                    thru = self.ctx.clock.local(tt).strftime("%H:%M")
            try:
                move = int(c.get("movement") or 0)
            except (TypeError, ValueError):
                move = 0
            rows.append({"pos": pos, "name": sur, "score": score, "thru": thru[:5].upper(),
                         "full": ath.get("displayName") or ath.get("fullName") or ath.get("shortName") or "",
                         "move": move})
    if not racing and golf is not None:
        golf.match_players(rows, self.players)
    all_rows = rows
    if self.limit:
        rows = rows[: self.limit] + [r for r in rows[self.limit:] if r.get("fav")]   # your players always listed

    # ---- the intro card: logo, event title, detail line, highlight line
    if racing:
        line2 = venue or detail
        if not rows:
            line3 = "NEXT %s %s" % (sess, self._when((comp or {}).get("date"))) if comp else ""
        else:
            line3 = (sess + " · " + (detail or ("LIVE" if state == "in" else "FINAL"))).strip(" ·")
    else:
        line2 = detail or venue
        if state == "pre" or not rows:
            line3 = "STARTS " + self._when((comp or {}).get("date") or ev.get("date"))
        else:
            line3 = "LEADER %s %s" % (rows[0]["name"], rows[0]["score"])
    if fl:
        from .. import others
        url = self.logo_url
        if not url:
            leagues = self.ctx.espn.leaderboard(self.lg).get("leagues") or []
            url = _league_logo(leagues[0]) if leagues else ""
        logo = self.ctx.logos.get(url or None, (26, 24), "league", self.key, "") if self.show_logo else None
        if racing:
            import re as _re
            m = _re.search(r"(\d+)\s*/\s*(\d+)", detail)
            frac = int(m.group(1)) / int(m.group(2)) if m and int(m.group(2)) else 0.0
        else:
            frac = others.golf_frac(detail, state)
        card_scene, card_img = others.golf_intro(self, logo, title, line2, line3, is_major, frac)
        out: List[Scene] = [card_scene]
        if not rows:
            return out
        if not racing and state != "pre":
            mine = others.golf_players(self, all_rows)
            if mine is not None:
                out.append(mine)
        if racing:
            body = others.f1_tower(self, rows, sess, detail, state)
        else:
            body = others.golf_table(self, rows, (self.lg.short + ("  " + line2 if line2 else "")).upper())
        first = body.first_frame(W, H) if hasattr(body, "first_frame") else None
        if first is not None:
            out.append(SlideUp(card_img, first))
        out.append(body)
        return out
    accent = F1_RED if racing else (golf.GOLD if is_major else GOLF_GREEN)
    if is_major and state == "pre":
        line3 = "MAJOR · " + line3
    card_scene, card_img = self._intro(title, line2, line3, accent, "MAJOR" if is_major else "")
    out: List[Scene] = [card_scene]
    if not rows:
        return out
    if not racing and state != "pre" and golf is not None:
        mine = golf.players_scene(all_rows, W, H, accent, self.scroll_delay, self.scroll_pause)
        if mine is not None:
            out.append(mine)
    body = self._tower(rows, sess, detail, state) if racing else self._golf_table(rows, line2, accent)
    first = body.first_frame(W, H) if hasattr(body, "first_frame") else None
    if first is not None:
        out.append(SlideUp(card_img, first))
    out.append(body)
    return out


def _intro(self, title, line2, line3, accent, tag: str = ""):
    W, H = self.width, self.height
    fl = style.label_font()
    ft = style.data_font()
    url = self.logo_url
    if not url:
        leagues = self.ctx.espn.leaderboard(self.lg).get("leagues") or []
        url = _league_logo(leagues[0]) if leagues else ""
    base = render.canvas(W, H)
    logo = self.ctx.logos.get(url or None, (26, 24), "league", self.key, "") if self.show_logo else None
    if logo is not None:
        render.paste(base, logo, ((28 - logo.width) // 2, (H - logo.height) // 2))
    else:
        badge = render.draw_box_badge(26, 24, self.lg.short.split()[0][:4], accent)
        base.paste(badge, (1, 4))
    x0 = 31
    avail = W - x0 - 1
    if tag:                                       # e.g. MAJOR, in a gold tag top right
        bw = fl.width(tag) + 6
        base.paste(accent, (W - bw, 0, W, 7))
        fl.draw(base, (W - bw + 3, 1), tag, render.BLACK)
    fl.draw(base, (x0, 16), style.clip(line2, fl, avail), render.GREY)
    fl.draw(base, (x0, 25), style.clip(line3, fl, avail), style.AMBER)
    pause = self.scroll_pause
    ty = 8 if tag else 5
    dur = style.marquee_time(ft.width(title), avail, self.scroll_delay, pause,
                             max(3.0, pause + 1))

    def draw(t):
        img = base.copy()
        style.draw_marquee(img, ft, title, x0, ty, avail, render.WHITE, t, self.scroll_delay, pause)
        return img

    return Live(draw, dur, self.scroll_delay if ft.width(title) > avail else 1.0), draw(dur)


def _golf_table(self, rows, round_txt, accent=GOLF_GREEN):
    W = self.width
    f = style.label_font()
    rh = f.height
    head = render.canvas(W, self.height)
    style.band(head, 0, 7, accent, 0.5)
    left = self.lg.short + (" · " + round_txt if round_txt else "")
    f.draw(head, (2, 1), style.clip(left, f, 80), render.WHITE)
    render.text_right(head, 1, "TOT", f, render.WHITE, 104)
    render.text_right(head, 1, "THRU", f, render.WHITE, W - 1)
    body = render.canvas(W, max(rh, len(rows) * rh))
    for i, r in enumerate(rows):
        y = i * rh
        fav = r.get("fav")
        if fav:                                   # your players: yellow, with a marker
            body.paste(style.FAV, (0, y, 2, y + rh - 1))
        render.text_right(body, y, r["pos"], f, style.FAV if fav else render.GREY, 11)
        f.draw(body, (15, y), style.clip(r["name"], f, 104 - 15 - 22), style.FAV if fav else render.WHITE)
        sc = r["score"]
        col = render.RED if sc.startswith("-") else render.WHITE   # under par in red (golf convention)
        render.text_right(body, y, sc, f, col, 104)
        render.text_right(body, y, r["thru"], f, render.GREY, W - 1)
    return StopGo(body, pages(body.height, 4 * rh), self.scroll_delay, self.scroll_pause, "y",
                  box=(0, 8, W, 4 * rh), base=head)


def _tower(self, rows, sess, detail, state):
    W, H = self.width, self.height
    fn, fl = fonts.font("6x10"), style.label_font()
    pieces = []
    for r in rows:
        tile_w = max(fn.width(r["pos"]) + 4 + fn.width(r["code"]), fl.width(r["gap"])) + 6
        t = render.canvas(tile_w, H)
        t.paste(r["col"], (0, 5, 2, 27))
        x = fn.draw(t, (5, 6), r["pos"], style.AMBER)
        fn.draw(t, (x + 4, 6), r["code"], render.WHITE)
        gap = r["gap"] or ("LEADER" if r["pos"] == "1" else "")
        fl.draw(t, (5, 19), gap, render.GREEN if r["pos"] == "1" else render.GREY)
        pieces.append(t)
    strip = render.hstack(pieces, 8, H)
    P = 24
    base = render.canvas(W, H)
    base.paste(F1_RED, (0, 0, P - 2, 9))
    render.text_centered(base, 2, sess or "F1", fl, render.WHITE, 0, P - 2)
    lap = detail
    if "LAP" in lap:
        lap = lap.replace("LAP", "").strip()
        render.text_centered(base, 13, "LAP", fl, render.GREY, 0, P - 2)
        render.text_centered(base, 21, style.clip(lap, fl, P - 2), fl, render.WHITE, 0, P - 2)
    else:
        word = "LIVE" if state == "in" else ("FINAL" if state == "post" else "")
        render.text_centered(base, 17, word, fl, render.GREEN if state == "in" else render.GREY, 0, P - 2)
    style.vline(base, P - 2, 0, H)
    return BoxScroll(strip, self.scroll_delay, (P, 0, W - P, H), base, lead_in=False)


LeaderboardBoard._redesign = _redesign
LeaderboardBoard._intro = _intro
LeaderboardBoard._golf_table = _golf_table
LeaderboardBoard._tower = _tower
