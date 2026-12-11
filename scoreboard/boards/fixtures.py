# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your teams' week: today's results with a match report, then every upcoming
fixture across all competitions with kick-off time and TV channel.

    - type: fixtures
      name: Coming up
      days: 7              # how far ahead to list
      # teams:             # optional - by default it uses your countdown boards'
      #   - {team: Northampton Saints, leagues: [prem, championscup]}
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import List, Tuple

from .. import datefmt
from .. import fonts, premium, render, style


def _mattered(*a, **k):
    """What it means after full time (premium: whatitmeans.py), or None."""
    f = premium.attr("whatitmeans", "mattered_scene")
    return f(*a, **k) if f is not None else None
from ..espn import Game, Team
from ..leagues import LEAGUES, League, resolve
from ..matchdetail import ticker_strip
from ..scenes import HScroll, Scene, Static, StopGo, pages
from .base import Board

log = logging.getLogger(__name__)

ROW = 12          # one fixture row
HEAD = 8          # header band


class FixturesBoard(Board):
    kind = "fixtures"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.name = str(cfg.get("name") or "Coming up")
        self.days = int(cfg.get("days", 7) or 7)
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.report = bool(cfg.get("matchReport", True))
        from ..config import duration
        self.report_delay = duration(cfg.get("reportDelay"), 6.0)       # full-time card
        self.page_delay = duration(cfg.get("pageDelay"), 4.0)           # each page of fixtures
        self._teams = []
        for t in cfg.get("teams") or []:
            if isinstance(t, dict) and t.get("team"):
                lgs = []
                for k in t.get("leagues") or []:
                    try:
                        lgs.append((str(k).lower(), resolve({"league": k}, LEAGUES)))
                    except ValueError as e:
                        log.warning("fixtures: %s", e)
                self._teams.append((str(t["team"]), lgs))

    def _team_list(self) -> List[Tuple[str, list]]:
        if self._teams:
            return self._teams
        return [(cd.team, cd.leagues) for cd in getattr(self.ctx, "countdowns", []) or [] if cd.team]

    # ---------------------------------------------------------------- data
    def _games(self):
        """[(game, league key, League, my team name)] for today's results and the
        next `days` days of fixtures, soonest first, no duplicates."""
        today = self.ctx.clock.now().date()
        seen, out = set(), []
        for team, leagues in self._team_list():
            for key, lg in leagues:
                for off in range(-1, self.days + 1):
                    day = today + timedelta(days=off)
                    ttl = 120.0 if off <= 0 else (900.0 if off <= 2 else 10800.0)
                    try:
                        sb = self.ctx.espn.day(lg, day, ttl)
                    except Exception as e:
                        log.debug("fixtures %s %s: %s", key, day, e)
                        continue
                    for g in sb.games:
                        if g.id in seen or not g.involves([team]) or not g.start:
                            continue
                        seen.add(g.id)
                        out.append((g, key, lg, team))
                        ko = getattr(self.ctx, "kickoffs", None)
                        if ko is not None:
                            ko.note(g, key)                  # a kick-off that's moved (W16)
        out.sort(key=lambda x: x[0].start)
        return out

    def prefetch(self):
        for g, key, _lg, _t in self._games():
            for t in (g.home, g.away):
                self.ctx.logos.get(t.logo or None, (30, 30), key, t.abbr, t.id, name=t.name)

    # ------------------------------------------------------------ helpers
    def _names(self, g: Game, lg: League, f, width: int) -> Tuple[str, str]:
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)

        def cands(t: Team):
            short = (t.short_name or t.name or t.abbr).upper()
            first = short.split()[0] if short.split() else short
            return [short, first if len(first) >= 4 else short]
        for a, b in zip(cands(left), cands(right)):
            if f.width(a + " V " + b) <= width:
                return a, b
        return None

    def _when(self, g: Game) -> Tuple[str, str]:
        local = self.ctx.clock.local(g.start)
        d = (local.date() - self.ctx.clock.now().date()).days
        day = "TODAY" if d == 0 else ("TMRW" if d == 1 else local.strftime("%a").upper())
        if d > 6:
            day = datefmt.numeric(local)
        ko = local.strftime("%H:%M") if self.h24 else local.strftime("%I:%M%p").lstrip("0").lower()
        return day, ko

    # -------------------------------------------------------------- drawing
    def _crest(self, t: Team, key: str, s: int = 30):
        return style.logo_box(self.ctx.logos, t.logo, s, s, key, t.abbr, t.id,
                              fallback_text=t.abbr, fallback_color=render.hex_color(t.color))

    def _report(self, g: Game, key: str, lg: League, team: str) -> List[Scene]:
        """Full-time card for one of your teams, then a ticker of the scorers."""
        from .. import design
        if getattr(g, "hidden", False):
            return []                         # recorded: no result until you've watched it
        if design.floodlight() and self.width >= 128:
            return self._report_floodlight(g, key, lg, team)
        from .. import compact
        if compact.on(self.width):                       # one 64x32 panel: the result, then the scorers
            return self._report_compact(g, key, lg, team)
        out: List[Scene] = [Static(self._report_card(g, key, lg, team), self.report_delay)]
        try:
            summ = self.ctx.espn.summary(lg, g.id, ttl=600)
            plays = summ.get("plays") or g.plays
            md = getattr(self.ctx, "match_detail", None)
            tv = md.tv_for(key, summ) if md else ""
            if plays:
                out.append(HScroll(ticker_strip(g, lg.short, tv, plays, lg.home_first, self.height, "FT"),
                                   (md.delay if md else 0.03)))
            mday = getattr(self.ctx, "matchday", None)
            if mday is not None and mday.stats_card:
                from ..stats import stats_scene
                sc = stats_scene(g, lg, plays or [], self.width, self.height, "FULL TIME · STATS",
                                 self.page_delay * 0.75)
                if sc is not None:
                    out.append(sc)
        except Exception as e:
            log.debug("match report ticker: %s", e)
        return out

    def _report_compact(self, g: Game, key: str, lg: League, team: str) -> List[Scene]:
        from .. import compact
        from ..design import c
        mine = g.home if g.home.matches(team) else g.away
        other = g.away if mine is g.home else g.home
        try:
            ms, os_ = float(mine.score or 0), float(other.score or 0)
        except ValueError:
            ms = os_ = 0
        word = "WON" if ms > os_ else ("LOST" if ms < os_ else "DREW")
        left = g.home if lg.home_first else g.away
        lc, rc = (c("YOU"), c("INK")) if left is mine else (c("INK"), c("YOU"))
        card = compact.game_card(self.ctx, g, key, lg, [team], self.width, self.height,
                                 top="FT  " + word, top_col=c("QUIET"), colours=(lc, rc))
        out: List[Scene] = [Static(card, self.report_delay)]
        try:
            summ = self.ctx.espn.summary(lg, g.id, ttl=600)
            plays = summ.get("plays") or g.plays
            from .. import cards
            if getattr(getattr(self.ctx, "matchday", None), "what_it_means", True):
                wm = _mattered(self.ctx, g, key, lg, team, summ, self.width, self.height)
                if wm is not None:
                    out.append(wm)                       # what the result means
            md = getattr(self.ctx, "match_detail", None)
            if plays:
                out.append(HScroll(ticker_strip(g, lg.short, md.tv_for(key, summ) if md else "", plays,
                                                lg.home_first, self.height, "FT"), (md.delay if md else 0.03)))
        except Exception as e:
            log.debug("match report ticker: %s", e)
        return out

    def _report_card(self, g: Game, key: str, lg: League, team: str):
        """The 2026 full-time card (classic style)."""
        W, H = self.width, self.height
        img = render.canvas(W, H)
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        img.paste(self._crest(left, key), (1, 1))
        img.paste(self._crest(right, key), (W - 31, 1))
        x0, x1 = 33, W - 33
        mine = left if left.matches(team) else right
        other = right if mine is left else left
        try:
            ms, os_ = float(mine.score or 0), float(other.score or 0)
        except ValueError:
            ms = os_ = 0
        word, col = ("WON", render.GREEN) if ms > os_ else (("LOST", render.RED) if ms < os_ else ("DREW", render.GREY))
        fl = style.label_font()
        render.text_centered(img, 0, "FULL TIME · " + word, fl, col, x0, x1)
        ls, rs = left.score or "0", right.score or "0"
        f = fonts.fit(ls + " - " + rs, x1 - x0, ("9x18B", "7x13B"))
        try:
            lw, rw = float(ls) > float(rs), float(rs) > float(ls)
        except ValueError:
            lw = rw = False
        wl, wd = f.width(ls), f.width("-")
        x = x0 + (x1 - x0 - (wl + wd + f.width(rs) + 6)) // 2
        f.draw(img, (x, 8), ls, render.WHITE if not rw else render.GREY)
        f.draw(img, (x + wl + 3, 8), "-", render.GREY)
        f.draw(img, (x + wl + wd + 6, 8), rs, render.WHITE if not lw else render.GREY)
        # rugby: tries for each side underneath
        tries = {g.home.id: 0, g.away.id: 0}
        for p in g.plays:
            if p.get("kind") == "try" and p.get("team") in tries:
                tries[p["team"]] += 1
        if lg.sport == "rugby" and any(tries.values()):
            render.text_centered(img, H - fl.height, "TRIES %d-%d" % (tries[left.id], tries[right.id]),
                                 fl, render.GREY, x0, x1)
        else:
            render.text_centered(img, H - fl.height, lg.short, fl, style.AMBER, x0, x1)
        return img

    def _report_floodlight(self, g: Game, key: str, lg: League, team: str) -> List[Scene]:
        """Floodlight full-time card (score, WON / LOST and the table move), the
        scorers' ticker, then the stats."""
        from .. import cards
        try:
            summ = self.ctx.espn.summary(lg, g.id, ttl=600)
        except Exception as e:
            log.debug("match report summary: %s", e)
            summ = {}
        plays = summ.get("plays") or g.plays
        out: List[Scene] = [Static(cards.fulltime_card(self.ctx, g, key, lg, team, plays), self.report_delay)]
        try:
            md_cfg = getattr(self.ctx, "matchday", None)
            wm = _mattered(self.ctx, g, key, lg, team, summ, self.width, self.height,
                                      note_shown=True) if getattr(md_cfg, "what_it_means", True) else None
        except Exception as e:
            log.debug("what mattered: %s", e)
            wm = None
        if wm is not None:
            out.append(wm)                   # what the result means (strategy step 3.3)
        md = getattr(self.ctx, "match_detail", None)
        if plays:
            tv = md.tv_for(key, summ) if md else ""
            from .. import feed
            if feed.wanted(self.ctx):                   # every event, three a page (audit P1.1)
                out += feed.report_scenes(self.ctx, g, lg, plays, [team], tv, self.page_delay)
            else:
                out.append(HScroll(ticker_strip(g, lg.short, tv, plays, lg.home_first, self.height, "FT"),
                                   (md.delay if md else 0.03)))
        mday = getattr(self.ctx, "matchday", None)
        if mday is not None and mday.stats_card:
            from .. import premium
            sc = premium.attr("stats", "fl_stats_scene")(g, lg, plays or [], self.width, self.height,
                                                         self.page_delay * 0.75)
            if sc is not None:
                out.append(sc)
        from .. import premium
        for_game = premium.attr("pulse", "for_game")
        pu = for_game(self.ctx, g, lg, plays or [], "FULL TIME", None, self.width, self.height) \
            if for_game is not None and (mday is None or mday.pulse) else None
        tall = premium.module("tall")
        if pu is not None and (tall is not None and tall.on(self.ctx)):             # 128x64: the chart, every scorer underneath
            pu = tall.Mapped(pu, lambda im: tall.pulse_tall(im, g, lg, plays or []))
        if pu is not None:
            out.append(pu)                  # the match story
        tl = getattr(self.ctx, "touchline", None)
        rp = premium.module("goalreplay") if tl is not None and tl.shotmap_on and lg.sport == "soccer" else None
        if rp is not None and summ.get("shots"):
            try:
                sm = rp.shotmap_scene(g, summ["shots"], "FULL TIME")   # every shot (W11)
            except Exception as e:
                log.debug("shot map: %s", e)
                sm = None
            if sm is not None:
                out.append(sm)
        return out

    def _list(self, items) -> Scene:
        W = self.width
        fl, fd = style.label_font(), style.data_font()
        md = getattr(self.ctx, "match_detail", None)
        body = render.canvas(W, max(ROW, len(items) * ROW))
        for i, (g, key, lg, team) in enumerate(items):
            y = i * ROW
            if g.live:
                left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
                fl.draw(body, (1, y), "LIVE", render.GREEN)
                score = "?-?" if self.ctx.spoiler() or getattr(g, "hidden", False) else \
                    "%s-%s" % (left.score or 0, right.score or 0)
                fl.draw(body, (1, y + 6), score, render.WHITE)
            else:
                day, ko = self._when(g)
                fl.draw(body, (1, y), day, style.AMBER)
                fl.draw(body, (1, y + 6), ko, render.WHITE)
            right_w = 26
            name_w = W - 26 - right_w - 2
            # club names in the big font, else in the small one, else the short codes
            f, names = fd, self._names(g, lg, fd, name_w)
            if names is None:
                f, names = fl, self._names(g, lg, fl, name_w)
            if names is None:
                left_, right_ = (g.home, g.away) if lg.home_first else (g.away, g.home)
                f, names = fd, (left_.abbr, right_.abbr)
            a, b = names
            ty = y + (ROW - f.height) // 2 + (1 if f.height < 8 else 0)
            x = 26
            for txt, t in ((a, (g.home, g.away)[0 if lg.home_first else 1]), (" V ", None),
                           (b, (g.home, g.away)[1 if lg.home_first else 0])):
                col = render.GREY if t is None else (style.FAV if t.matches(team) else render.WHITE)
                x = f.draw(body, (x, ty), txt, col)
            comp = style.clip(lg.short.split()[0] if fl.width(lg.short) > right_w else lg.short, fl, right_w)
            render.text_right(body, y, comp, fl, style.AMBER, W - 1)
            tv = md.tv_for(key) if md else ""
            if tv:
                render.text_right(body, y + 6, style.clip(tv.split()[0], fl, right_w), fl, render.CYAN, W - 1)
        head = render.canvas(W, self.height)
        style.band(head, 0, 7, style.AMBER, 0.35)
        fl.draw(head, (2, 1), self.name.upper(), render.WHITE)
        n = len(items)
        render.text_right(head, 1, "%d %s" % (n, "GAME" if n == 1 else "GAMES"), fl, render.WHITE, W - 2)
        return StopGo(body, pages(body.height, 2 * ROW), self.scroll_delay, self.page_delay, "y",
                      box=(0, HEAD, W, 2 * ROW), base=head)

    def scenes(self) -> List[Scene]:
        games = self._games()
        if not games:
            return []
        today = self.ctx.clock.now().date()
        out: List[Scene] = []
        if self.report and not self.ctx.spoiler():
            for g, key, lg, team in games:
                if g.state == "post" and self.ctx.clock.local(g.start).date() == today:
                    rep = self._report(g, key, lg, team)
                    # the calmer rotation: the scorers and stats the first few times round, then the result only
                    from .base import rotation_opt
                    seen = self.__dict__.setdefault("_reported", {})
                    seen[g.id] = seen.get(g.id, 0) + 1
                    times = int(rotation_opt(self.ctx, "reportTimes") or 0)
                    if times and seen[g.id] > times:
                        rep = rep[:1]
                    out += rep
        horizon = self.ctx.clock.now() + timedelta(days=self.days)
        upcoming = [x for x in games if x[0].state == "in" or (x[0].state == "pre" and x[0].start <= horizon)]
        if upcoming:
            from .. import design
            from .. import compact
            if design.floodlight() and self.width >= 128:
                from ..everyday import coming_up_scenes
                out += coming_up_scenes(self, upcoming, self.page_delay)
            elif compact.on(self.width):                 # one 64x32 panel: a game a frame
                frames = compact.pages_rail([compact.next_game_card(self.ctx, it, self.width, self.height,
                                                                    getattr(self, "h24", True)) for it in upcoming])
                out += [Static(f, self.page_delay) for f in frames]
            else:
                out.append(self._list(upcoming))
        return out
