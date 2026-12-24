# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fantasy Premier League: your gameweek score, starting XI, bench and mini-leagues.

Uses FPL's public data feed - no login needed, just your team ID (the number in
the address bar on the FPL site's Points page: .../entry/1234567/event/7).
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional

from PIL import ImageDraw

from .. import design, fonts, render, style
from ..config import duration
from ..scenes import HScroll, Scene, Static, StopGo, VScroll, pages
from .base import Board

log = logging.getLogger(__name__)

API = "https://fantasy.premierleague.com/api/"
EPL_LOGO = "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png"
CHIPS = {"bboost": "BENCH BOOST", "3xc": "TRIPLE CAPTAIN", "freehit": "FREE HIT",
         "wildcard": "WILDCARD", "manager": "ASS MAN"}
GREEN_FPL = design.ident("FPL_GREEN")
FPL_PINK = design.ident("FPL_PINK")
PITCH = design.ident("FPL_PITCH")        # faint pitch markings (LEDs show low values brighter than screens)
SHIRT = ["###.###", "#######", ".#####.", ".#####.", ".#####.", ".#####."]
# (body, sleeves, stripes) by FPL club short name; dark kits lifted so they show on LEDs
_R, _W, _B, _SKY, _CL = (design.ident(k) for k in ("KIT_RED", "KIT_WHITE", "KIT_BLUE", "KIT_SKY", "KIT_CLARET"))
_DK, _LIV, _NAVY, _WOL = (design.ident(k) for k in ("KIT_STRIPE_DARK", "KIT_LIV", "KIT_TOT_NAVY", "KIT_WOL"))
KITS = {
    "ARS": (_R, _W, None), "AVL": (_CL, _SKY, None), "BOU": (_R, _R, _DK), "BRE": (_R, _R, _W),
    "BHA": (_B, _B, _W), "BUR": (_CL, _SKY, None), "CHE": (_B, _B, None), "CRY": (_B, _B, _R),
    "EVE": (_B, _B, None), "FUL": (_W, _W, None), "IPS": (_B, _W, None), "LEE": (_W, _W, None),
    "LEI": (_B, _B, None), "LIV": (_LIV, _LIV, None), "MCI": (_SKY, _SKY, None),
    "MUN": (_R, _R, None), "NEW": (_W, _W, _DK), "NFO": (_R, _R, None), "SOU": (_R, _W, _W),
    "SUN": (_R, _R, _W), "TOT": (_W, _NAVY, None), "WHU": (_CL, _SKY, None),
    "WOL": (_WOL, _WOL, None), "COV": (_SKY, _SKY, None), "SHU": (_R, _R, _W),
}


def short_rank(n) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "-"
    if n >= 1_000_000:
        return "%.2fM" % (n / 1_000_000)
    if n >= 10_000:
        return "%dK" % (n // 1000)
    return "{:,}".format(n)


IN_PLAY_BEFORE, IN_PLAY_AFTER = 300, 4 * 3600   # from 5 minutes before kick-off to 4 hours after


def in_play(fixtures, now: datetime) -> bool:
    """Is an FPL match on, or recently over (bonus points come about an hour after full time)?
    From 5 minutes before a kick-off to 4 hours after it, or while FPL says one is under way.
    With no fixture list to go on, yes (as before)."""
    from ..espn import parse_time
    if not isinstance(fixtures, list) or not fixtures:
        return True
    for fx in fixtures:
        if not isinstance(fx, dict):
            continue
        if fx.get("started") and not (fx.get("finished") or fx.get("finished_provisional")):
            return True
        ko = parse_time(fx.get("kickoff_time") or "")
        if ko is not None and -IN_PLAY_BEFORE <= (now - ko).total_seconds() <= IN_PLAY_AFTER:
            return True
    return False


class FPLBoard(Board):
    kind = "fpl"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.name = cfg.get("name", "Fantasy Premier League")
        self.team_id = str(cfg.get("teamId") or "").strip()
        self.leagues_cfg = [str(x).strip() for x in (cfg.get("leagues") or []) if str(x).strip()]
        self.gameweek = str(cfg.get("gameweek", "latest")).lower()   # latest | previous
        self.limit = int(cfg.get("limitRows", 0) or 0)
        self.show_header = bool(cfg.get("showHeader", True))
        self.show_xi = bool(cfg.get("showStartingXI", True))
        self.show_bench = bool(cfg.get("showBench", True))
        self.show_leagues = bool(cfg.get("showLeagues", True))
        self.table_delay = duration(cfg.get("tableScrollDelay"), 0.08)
        self.logo_url = str(cfg.get("logo") or EPL_LOGO)
        self.key = "fpl"
        self.live_alerts = bool(cfg.get("liveAlerts", True))     # "FPL +6 SALAH" banners as points come in
        self._last_pts: Optional[dict] = None
        if not self.team_id and cfg.get("enabled", True) is not False:
            log.warning("FPL board: add your team ID (Setup page) to switch it on")

    # ------------------------------------------------------------------ data
    def _get(self, path: str, ttl: float):
        return self.ctx.http.get_json(API + path, ttl=ttl)

    def _bootstrap(self):
        return self._get("bootstrap-static/", 3600) or {}

    def _event(self, boot) -> Optional[dict]:
        events = boot.get("events") or []
        cur = next((e for e in events if e.get("is_current")), None)
        if self.gameweek == "previous":
            prev = next((e for e in events if e.get("is_previous")), None)
            if cur and not cur.get("finished"):
                return prev or cur
            return cur or prev
        return cur or next((e for e in events if e.get("is_previous")), None)

    def _data(self) -> Optional[dict]:
        if not self.team_id:
            return None
        boot = self._bootstrap()
        ev = self._event(boot)
        if not ev:
            return None
        gw = ev["id"]
        live_gw = not ev.get("finished")
        # whose match is over (for "captain blanked"): every fixture of theirs this week finished
        fixtures = self._get("fixtures/?event=%d" % gw, 300 if live_gw else 3600) or []
        # points change only while a match is on (and bonus points soon after): the live points
        # every minute then, every 30 minutes otherwise. Reading FPL's whole live answer every minute
        # for the whole gameweek, Sunday and Monday mornings included, made frames late (30 Nov)
        ttl = 60 if live_gw and in_play(fixtures, self.ctx.clock.now()) else 1800
        entry = self._get("entry/%s/" % self.team_id, 600) or {}
        picks = self._get("entry/%s/event/%d/picks/" % (self.team_id, gw), ttl) or {}
        live = self._get("event/%d/live/" % gw, ttl) or {}
        if not entry or not picks:
            return None
        players = {p["id"]: p for p in boot.get("elements") or []}
        teams = {t["id"]: t for t in boot.get("teams") or []}
        done: dict = {}
        for fx in fixtures if isinstance(fixtures, list) else []:
            fin = bool(fx.get("finished") or fx.get("finished_provisional"))
            for tid in (fx.get("team_h"), fx.get("team_a")):
                done[tid] = done.get(tid, True) and fin
        pts = {e["id"]: (e.get("stats") or {}).get("total_points", 0) for e in live.get("elements") or []}
        played = {e["id"]: (e.get("stats") or {}).get("minutes", 0) for e in live.get("elements") or []}
        subs_in = {s.get("element_in") for s in picks.get("automatic_subs") or []}
        subs_out = {s.get("element_out") for s in picks.get("automatic_subs") or []}
        rows = []
        for p in sorted(picks.get("picks") or [], key=lambda p: p.get("position", 99)):
            el = players.get(p.get("element"), {})
            base = int(pts.get(p.get("element"), 0) or 0)
            mult = int(p.get("multiplier", 1) or 0)
            rows.append({
                "name": (el.get("web_name") or "?").upper(),
                "team": (teams.get(el.get("team"), {}).get("short_name") or ""),
                "pos": p.get("position", 0),
                "base": base,
                "points": base * (mult if mult else 1),
                "captain": bool(p.get("is_captain")),
                "vice": bool(p.get("is_vice_captain")),
                "mult": mult,
                "sub_in": p.get("element") in subs_in,
                "sub_out": p.get("element") in subs_out,
                "minutes": played.get(p.get("element"), 0),
                "etype": int(el.get("element_type") or 0),
                "done": bool(done.get(el.get("team"), False)),
            })
        hist = self._get("entry/%s/history/" % self.team_id, 1800) or {}
        prev_rank = next((h.get("overall_rank") for h in reversed(hist.get("current") or [])
                          if h.get("event") == gw - 1), None)
        nxt = next((e for e in boot.get("events") or [] if e.get("is_next")), None)
        return {"gw": gw, "live": live_gw, "avg": ev.get("average_entry_score"), "entry": entry, "history": picks.get("entry_history") or {},
                "chip": picks.get("active_chip"), "rows": rows, "prev_rank": prev_rank,
                "next": {"gw": nxt.get("id"), "deadline": nxt.get("deadline_time")} if nxt else None}

    def deadline(self, d: Optional[dict] = None):
        """The next deadline as a datetime, if it's within 48 hours."""
        from ..espn import parse_time
        d = d or {}
        nxt = d.get("next")
        if not nxt:
            boot = self._bootstrap()
            e = next((e for e in boot.get("events") or [] if e.get("is_next")), None)
            nxt = {"gw": e.get("id"), "deadline": e.get("deadline_time")} if e else None
        raw = (nxt or {}).get("deadline")
        when = parse_time(raw)
        if when is None and raw:
            try:
                when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                when = None
        if when is None:
            return None
        left = (when - self.ctx.clock.now()).total_seconds()
        return (nxt["gw"], when) if 0 < left <= 48 * 3600 else None

    def check_live(self):
        """Once a minute in a live gameweek: a banner when your points go up ("FPL +6 SALAH (C) · 54"). In Premium
        from 18 Nov to 24 Dec 2026; free since."""
        if not (self.live_alerts and self.team_id and self.enabled):
            return
        d = self._data()
        if not d or not d["live"]:
            self._last_pts = None
            return
        now = {r["name"]: r["points"] for r in d["rows"] if r["pos"] <= 11 or d.get("chip") == "bboost"}
        before, self._last_pts = self._last_pts, now
        if before is None:
            return                                         # first look: just remember
        gains = sorted(((now[n] - before.get(n, now[n]), n) for n in now), reverse=True)
        gains = [(g, n) for g, n in gains if g > 0]
        if not gains:
            return
        hist = d["history"]
        total = int(hist.get("points", 0) or 0) - int(hist.get("event_transfers_cost", 0) or 0)
        cap = next((r["name"] for r in d["rows"] if r["captain"]), "")
        g, n = gains[0]
        who = n + (" (C)" if n == cap else "") + (" +%d MORE" % (len(gains) - 1) if len(gains) > 1 else "")
        self.ctx.alerts.push_text("FPL", "%+d %s" % (sum(x for x, _ in gains), who), GREEN_FPL, "%d PTS" % total)

    def _league_ids(self, entry: dict) -> List[str]:
        classic = (entry.get("leagues") or {}).get("classic") or []
        if not self.leagues_cfg:
            # default: your invite-only mini-leagues (not the big public ones)
            return [str(l["id"]) for l in classic if l.get("league_type") == "x"]
        out = []
        for want in self.leagues_cfg:
            if want.isdigit():
                out.append(want)
                continue
            m = next((l for l in classic if want.lower() in (l.get("name") or "").lower()), None)
            if m:
                out.append(str(m["id"]))
            else:
                log.warning("FPL: no league matching %r in your leagues", want)
        return out

    def _league(self, lid: str, live: bool) -> Optional[dict]:
        return self._get("leagues-classic/%s/standings/" % lid, 120 if live else 900)

    def active(self) -> bool:
        if not super().active():
            return False
        from .base import rotation_opt
        if not rotation_opt(self.ctx, "fplWeekends"):
            return True
        if self.ctx.clock.now().weekday() in (4, 5, 6, 0):           # Friday to Monday
            return True
        try:
            if self.deadline():                                        # a deadline in the next two days
                return True
        except Exception:
            pass
        try:                                                          # midweek: only while a gameweek is on
            ev = self._event(self._bootstrap())
            return bool(ev and not ev.get("finished") and ev.get("is_current"))
        except Exception:
            return False

    def prefetch(self):
        d = self._data()
        if d and self.show_leagues:
            for lid in self._league_ids(d["entry"]):
                self._league(lid, d["live"])
        self.ctx.logos.get(self.logo_url, (self.height, self.height), "league", self.key, "")

    # --------------------------------------------------------------- drawing
    def _logo(self, size):
        return self.ctx.logos.get(self.logo_url, (size, size), "league", self.key, "")

    def _header(self, d) -> "render.Image.Image":
        W, H = self.width, self.height
        img = render.canvas(W, H)
        x = 0
        logo = self._logo(H)
        if logo is not None:
            render.paste(img, logo, ((H - logo.width) // 2, (H - logo.height) // 2))
            x = H + 3
        e, hist = d["entry"], d["history"]
        f1, f2, f3 = fonts.font("6x10"), fonts.font("7x13B"), fonts.font("4x6")
        avail = W - x - 1
        f1.draw(img, (x, 0), render.truncate((e.get("name") or "").upper(), f1, avail), render.YELLOW)
        gw = "GW%d" % d["gw"]
        points = int(hist.get("points", 0) or 0)
        cost = int(hist.get("event_transfers_cost", 0) or 0)
        cx = f2.draw(img, (x, 10), gw + " ", render.WHITE)
        cx = f2.draw(img, (cx, 10), str(points - cost), GREEN_FPL)
        tag = " LIVE" if d["live"] else " PTS"
        cx = f3.draw(img, (cx + 1, 16), tag.strip(), render.GREEN if d["live"] else render.GREY)
        if cost:
            f3.draw(img, (cx + 3, 16), "-%d" % cost, render.RED)
        total = e.get("summary_overall_points") or hist.get("total_points") or 0
        rank = e.get("summary_overall_rank") or hist.get("overall_rank")
        bottom = "TOT %s  RANK %s" % (total, short_rank(rank))
        if d["chip"]:
            bottom = CHIPS.get(d["chip"], str(d["chip"]).upper())
        f3.draw(img, (x, H - f3.height), render.truncate(bottom, f3, avail),
                render.CYAN if d["chip"] else render.GREY)
        return img

    def _player_strip(self, label: str, label_col, rows, dim=False):
        H = self.height
        f = fonts.font("7x13B")
        fs = fonts.font("4x6")
        pieces = [render.text_strip([(label, label_col)], f, H)]
        for r in rows:
            name_col = render.CYAN if r["sub_in"] else (render.GREY if dim else render.WHITE)
            p = r["points"]
            pc = render.GREY if dim else (GREEN_FPL if p >= 6 else (render.WHITE if p >= 2 else render.RED))
            parts = [(r["name"], name_col)]
            if r["captain"]:
                parts.append(("(TC)" if r["mult"] == 3 else "(C)", render.YELLOW))
            elif r["vice"]:
                parts.append(("(V)", render.GREY))
            parts.append((str(p), pc))
            tile = render.text_strip(parts, f, H - 7, gap=4)
            # small club name underneath each player
            box = render.canvas(tile.width, H)
            box.paste(tile, (0, 2))
            fs.draw(box, (0, H - fs.height - 1), r["team"], render.DIM)
            pieces.append(box)
        return render.hstack(pieces, 12, H)

    def _arrow(self, img, x, y, up: bool, col):
        d = ImageDraw.Draw(img)
        if up:
            d.polygon([(x, y + 4), (x + 4, y + 4), (x + 2, y + 1)], fill=col)
        else:
            d.polygon([(x, y + 1), (x + 4, y + 1), (x + 2, y + 4)], fill=col)

    def _table(self, data: dict, mine: str) -> Optional[VScroll]:
        res = ((data or {}).get("standings") or {}).get("results") or []
        if not res:
            return None
        W = self.width
        f = fonts.font("5x8")
        rh = f.height
        name = ((data.get("league") or {}).get("name") or "LEAGUE").upper()
        lines = []
        hdr = render.canvas(W, rh)
        render.text_centered(hdr, 0, render.truncate(name, f, W - 2), f, render.YELLOW)
        lines.append(hdr)
        col = render.canvas(W, rh)
        f.draw(col, (22, 0), "TEAM", render.DIM)
        render.text_right(col, 0, "GW", f, render.DIM, int(W * 0.78))
        render.text_right(col, 0, "TOT", f, render.DIM, W - 1)
        lines.append(col)
        rows = res[: self.limit] if self.limit else res
        if self.limit and not any(str(r.get("entry")) == mine for r in rows):
            me = next((r for r in res if str(r.get("entry")) == mine), None)
            if me:
                rows = rows[:-1] + [me]   # always include your own team
        gw_right, name_w = int(W * 0.78), int(W * 0.78) - 22 - f.width("000") - 3
        for r in rows:
            row = render.canvas(W, rh)
            me = str(r.get("entry")) == mine
            c = render.YELLOW if me else render.WHITE
            render.text_right(row, 0, str(r.get("rank", "")), f, render.GREY, 14)
            rank, last = r.get("rank") or 0, r.get("last_rank") or 0
            if last and rank < last:
                self._arrow(row, 16, 1, True, render.GREEN)
            elif last and rank > last:
                self._arrow(row, 16, 1, False, render.RED)
            team = render.truncate((r.get("entry_name") or "").upper(), f, name_w)
            f.draw(row, (22, 0), team, c)
            render.text_right(row, 0, str(r.get("event_total", "")), f, render.GREY, gw_right)
            render.text_right(row, 0, str(r.get("total", "")), f, c, W - 1)
            lines.append(row)
        return VScroll(render.vstack(lines, W), self.table_delay, hold=2.0, duration=self.board_delay)

    # ------------------------------------------------- redesign (Oct 2026)
    def _split_base(self, d: dict, league_name: str) -> "render.Image.Image":
        """Left: gameweek points pinned large. Right: the mini-league header."""
        W, H = self.width, self.height
        img = render.canvas(W, H)
        fl, fb = style.label_font(), fonts.font("9x18B")
        hist = d["history"]
        pts = int(hist.get("points", 0) or 0) - int(hist.get("event_transfers_cost", 0) or 0)
        fl.draw(img, (2, 1), "GW%d" % d["gw"], GREEN_FPL)
        x = fb.draw(img, (2, 7), str(pts), render.WHITE)
        if d["live"]:
            fl.draw(img, (x + 2, 9), "LIVE", render.GREEN)
        else:
            fl.draw(img, (x + 2, 17), "PTS", render.GREY)
        if d.get("avg"):
            fl.draw(img, (2, 26), "AVG %s" % d["avg"], render.GREY)
        img.paste(style.dim(FPL_PINK, 0.7), (self.SPLIT, 0, self.SPLIT + 1, H))
        x0 = self.SPLIT + 3
        fl.draw(img, (x0, 1), style.clip(league_name.upper(), fl, W - x0 - 1), GREEN_FPL)
        return img

    SPLIT = 42

    def _split_table(self, d: dict, data: dict) -> Optional[Scene]:
        res = ((data or {}).get("standings") or {}).get("results") or []
        if not res:
            return None
        mine = self.team_id
        rows = res[: self.limit] if self.limit else res
        if self.limit and not any(str(r.get("entry")) == mine for r in rows):
            me = next((r for r in res if str(r.get("entry")) == mine), None)
            if me:
                rows = rows[:-1] + [me]
        W, H = self.width, self.height
        f = style.label_font()
        rh = f.height
        x0 = self.SPLIT + 3
        bw = W - x0
        body = render.canvas(bw, max(rh, len(rows) * rh))
        for i, r in enumerate(rows):
            y = i * rh
            me = str(r.get("entry")) == mine
            c = style.FAV if me else render.WHITE
            render.text_right(body, y, str(r.get("rank", "")), f, style.FAV if me else render.GREY, 10)
            name = (r.get("player_name") if self.cfg.get("showManagers") else r.get("entry_name")) or ""
            body_name_w = bw - 14 - 26
            f.draw(body, (14, y), style.clip(name.upper(), f, body_name_w), c)
            render.text_right(body, y, str(r.get("total", "")), f, c, bw - 8)
            rank, last = r.get("rank") or 0, r.get("last_rank") or 0
            if last and rank < last:
                style.arrow(body, bw - 6, y + 1, True, render.GREEN, 5)
            elif last and rank > last:
                style.arrow(body, bw - 6, y + 1, False, render.RED, 5)
            else:
                body.paste(render.GREY, (bw - 5, y + 2, bw - 2, y + 3))
        name = ((data.get("league") or {}).get("name") or "LEAGUE")
        base = self._split_base(d, name)
        return StopGo(body, pages(body.height, 4 * rh), self.table_delay, self.scroll_pause, "y",
                      box=(x0, 8, bw, 4 * rh), base=base)

    def _shirt(self, img, x: int, y: int, club: str, gk: bool, k: float = 1.0):
        body, sleeve, stripe = KITS.get(club, (design.ident("KIT_PLAIN"), design.ident("KIT_PLAIN"), None))
        if gk:
            body, sleeve, stripe = design.ident("KEEPER"), design.ident("KEEPER_SLEEVE"), None
        for j, row in enumerate(SHIRT):
            for i, ch in enumerate(row):
                if ch != "#":
                    continue
                col = sleeve if j < 2 and i in (0, 6) else body
                if stripe and j >= 2 and i % 2 == 0:
                    col = stripe
                img.putpixel((x + i, y + j), tuple(int(v * k) for v in col))

    def _player(self, img, cx: int, y: int, r: dict, name_w: int, gk: bool, bench: bool, name_dy: int = 8):
        fl = style.label_font()
        k = 0.45 if bench else 1.0
        pts = str(r["points"])
        pw = fl.width(pts)
        badge = r["captain"]
        gw = 7 + 2 + pw + (7 if badge else 0)
        x = int(cx - gw / 2)
        self._shirt(img, x, y, r["team"], gk, k)
        from .. import design
        if design.floodlight():                   # Floodlight: points in white, your captain in yellow
            c = design.c
            pc = c("QUIET") if bench else (c("YOU") if badge else c("INK"))
            badge_col, name_col = c("YOU"), (c("QUIET") if bench else c("INK"))
        else:
            pc = render.GREY if bench else (style.AMBER if badge else GREEN_FPL)
            badge_col, name_col = style.AMBER, (render.GREY if bench else render.WHITE)
        fl.draw(img, (x + 9, y), pts, pc)
        if badge:
            bx = x + 9 + pw + 2
            img.paste(badge_col, (bx, y, bx + 5, y + 6))
            fl.draw(img, (bx + 1, y), "C" if r["mult"] != 3 else "T", render.BLACK)
        name = style.clip(r["name"], fl, name_w - 2)
        nw = fl.width(name)
        nx = max(1, min(self.width - 1 - nw, int(cx - nw / 2)))     # keep names on the panel
        fl.draw(img, (nx, y + name_dy), name, name_col)

    def _line(self, img, y: int, line: list, bench: bool, boost: bool = False) -> int:
        """Draw one row of players; returns its height. With five or more in a
        row the names alternate between two heights so each gets room to show."""
        W = self.width
        cw = W / len(line)
        fl = style.label_font()
        crowded = any(fl.width(r["name"]) > cw - 2 for r in line) and len(line) >= 4
        for j, r in enumerate(line):
            cx = int(cw * j + cw / 2)
            if crowded:
                self._player(img, cx, y + 1, r, int(cw * 2) - 2, r["etype"] == 1, bench and not boost,
                             8 if j % 2 == 0 else 14)
            else:
                self._player(img, cx, y + 1, r, int(cw), r["etype"] == 1, bench and not boost)
        return 21 if crowded else 16

    def _formation(self, d: dict) -> Optional[Scene]:
        """Your team down the pitch, keeper to forwards, then the bench."""
        W = self.width
        # after automatic substitutions, as the FPL app shows it
        xi = [r for r in d["rows"] if (r["pos"] <= 11 and not r.get("sub_out")) or r.get("sub_in")]
        bench = [r for r in d["rows"] if r not in xi]
        if not xi:
            return None
        lines = [[r for r in xi if r["etype"] == t] for t in (1, 2, 3, 4)]
        lines = [l for l in lines if l]
        if not any(r["etype"] for r in xi):            # no positions known: rows of four
            lines = [xi[i:i + 4] for i in range(0, len(xi), 4)]
        show_bench = bool(bench and self.show_bench)
        img = render.canvas(W, 200)
        tops, y = [], 0
        for line in lines:
            tops.append(y)
            y += self._line(img, y, line, False)
        pitch_h = y
        from .. import design
        flood = design.floodlight()
        if show_bench:
            fl = style.label_font()
            dy = pitch_h + 1
            mark = design.c("RULE") if flood else style.dim(FPL_PINK, 0.6)
            img.paste(mark, (4, dy + 2, 44, dy + 3))
            img.paste(mark, (W - 44, dy + 2, W - 4, dy + 3))
            render.text_centered(img, dy, "BENCH", fl, design.c("QUIET") if flood else FPL_PINK)
            tops.append(pitch_h + 8)
            y = pitch_h + 8 + self._line(img, pitch_h + 8, bench, True, d["chip"] == "bboost")
        total = y
        if self.cfg.get("pitchLines", True):
            # faint markings: the keeper's box and the halfway line (drawn underneath)
            under = render.canvas(W, total)
            bx0, bx1 = W // 2 - 24, W // 2 + 24
            pitch = design.c("RULE") if flood else PITCH
            under.paste(pitch, (bx0, 0, bx0 + 1, 15))
            under.paste(pitch, (bx1, 0, bx1 + 1, 15))
            under.paste(pitch, (bx0, 15, bx1 + 1, 16))
            if len(lines) >= 3:
                hy = tops[2] - 1
                under.paste(pitch, (2, hy, W - 2, hy + 1))
            mask = img.crop((0, 0, W, total)).convert("L").point(lambda v: 255 if v else 0)
            under.paste(img.crop((0, 0, W, total)), (0, 0), mask)
            img = under
        else:
            img = img.crop((0, 0, W, total))
        last = max(0, total - self.height)
        stops = sorted(set([t for t in tops if t < last] + [last]))
        return StopGo(img, stops, self.table_delay, self.scroll_pause, "y")

    def scenes(self) -> List[Scene]:
        d = self._data()
        if not d:
            return []
        from .. import compact, design
        if compact.on(self.width):                       # one 64x32 panel
            return compact.fpl_scenes(self, d)
        fl = design.floodlight() and self.width >= 128
        if (self.layout == "split" and self.width >= 96) or fl:
            out: List[Scene] = []
            if self.show_leagues:
                ids = self._league_ids(d["entry"])
                from .base import rotation_opt
                if fl and len(ids) > 1 and rotation_opt(self.ctx, "fplLeaguesTakeTurns"):
                    rot = getattr(self.ctx, "rotation", 0)
                    ids = [ids[rot % len(ids)]]                  # one mini-league each time round
                for lid in ids:
                    if fl:
                        from .. import others
                        t = others.fpl_split(self, d, self._league(lid, d["live"]))
                    else:
                        t = self._split_table(d, self._league(lid, d["live"]))
                    if t:
                        out.append(t)
            if not out and self.show_header:
                out.append(Static(self._header(d), max(4.0, self.board_delay / 2)))
            if fl:
                from .. import others
                dl = self.deadline(d)
                if dl:
                    out.insert(0, others.fpl_deadline(self, d, dl))
                if d["live"]:
                    cap = others.fpl_captain(self, d)
                    if cap is not None:
                        out.append(cap)
            if self.show_xi:
                f = self._formation(d)
                if f:
                    out.append(f)
            return out
        out: List[Scene] = []
        if self.show_header:
            out.append(Static(self._header(d), max(4.0, self.board_delay / 2)))
        xi = [r for r in d["rows"] if r["pos"] <= 11]
        bench = [r for r in d["rows"] if r["pos"] > 11]
        if self.show_xi and xi:
            out.append(HScroll(self._player_strip("XI", GREEN_FPL, xi), self.scroll_delay))
        if self.show_bench and bench:
            boost = d["chip"] == "bboost"
            out.append(HScroll(self._player_strip("BENCH", render.GREY, bench, dim=not boost),
                               self.scroll_delay))
        if self.show_leagues:
            for lid in self._league_ids(d["entry"]):
                t = self._table(self._league(lid, d["live"]), self.team_id)
                if t:
                    out.append(t)
        return out
