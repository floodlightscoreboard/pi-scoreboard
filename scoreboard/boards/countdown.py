# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Countdown to a team's next match: days to go, then a ticking clock on match day.

    - type: countdown
      team: Northampton Saints
      leagues: [prem, championscup]    # competitions to look in
      lookAheadDays: 14                # hidden if there's no match within this many days

Hidden while the match is live (the league board takes over then).
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import List, Optional, Tuple

from .. import datefmt
from .. import fonts, render, style
from ..espn import Game, Team
from ..leagues import LEAGUES, League, resolve
from ..matchdetail import lineup_strip
from ..scenes import HScroll, Live, Scene, Static
from .base import Board

log = logging.getLogger(__name__)


class CountdownBoard(Board):
    kind = "countdown"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.team = str(cfg.get("team") or "").strip()
        self.name = str(cfg.get("name") or ("%s countdown" % (self.team or "match")))
        self.look = int(cfg.get("lookAheadDays", 14) or 14)
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.accent = render.hex_color(cfg.get("color")) if cfg.get("color") else None
        self.style = str(cfg.get("style", "classic")).lower()      # classic | crests
        self.leagues: List[Tuple[str, League]] = []
        for k in cfg.get("leagues") or []:
            try:
                self.leagues.append((str(k).lower(), resolve({"league": k}, LEAGUES)))
            except ValueError as e:
                log.warning("countdown: %s", e)
        if not self.team or not self.leagues:
            log.warning("countdown board needs a team and at least one league")

    # ---------------------------------------------------------------- data
    def _next(self) -> Optional[Tuple[Game, str, League]]:
        """The team's next (or current) match, searching day by day."""
        if not self.team:
            return None
        now = self.ctx.clock.now()
        today = now.date()
        for off in range(0, self.look + 1):
            day = today + timedelta(days=off)
            ttl = 300.0 if off <= 1 else (1800.0 if off <= 3 else 10800.0)
            found = []
            for key, lg in self.leagues:
                sb = self.ctx.espn.day(lg, day, ttl)
                for g in sb.games:
                    if not g.involves([self.team]):
                        continue
                    if g.state == "in":
                        return g, key, lg
                    if g.state == "pre" and g.start:
                        found.append((g.start, g, key, lg))
                        ko = getattr(self.ctx, "kickoffs", None)
                        if ko is not None:
                            ko.note(g, key)                  # a kick-off that's moved (W16)
            if found:
                found.sort(key=lambda x: x[0])
                return found[0][1:]
        return None

    def prefetch(self):
        nxt = self._next()
        if nxt:
            g, key, _ = nxt
            for t in (g.home, g.away):
                self.ctx.logos.get(t.logo or None, (self.height, self.height), key, t.abbr, t.id)

    # -------------------------------------------------------------- drawing
    def _box(self, t: Team, key: str, lift: bool = False):
        H = self.height
        box = render.canvas(H, H)
        lg = self.ctx.logos.get(t.logo or None, (H, H), key, t.abbr, t.id)
        if lift:
            lg = style.lift(lg)
        if lg is None:
            return render.draw_box_badge(H, H, t.abbr, render.hex_color(t.color))
        render.paste(box, lg, ((H - lg.width) // 2, (H - lg.height) // 2))
        return box

    def _frame(self, g: Game, key: str, lg: League, mine: Team, other: Team, home: bool,
               accent, tv: str = "", t: float = 0.0) -> render.Image.Image:
        W, H = self.width, self.height
        img = render.canvas(W, H)
        img.paste(self._box(mine, key), (0, 0))
        img.paste(self._box(other, key), (W - H, 0))
        x0, x1 = H, W - H
        now = self.ctx.clock.now()
        local = self.ctx.clock.local(g.start)
        when = (datefmt.wdm(local) + " ").upper() + (local.strftime("%H:%M") if self.h24
                                                      else local.strftime("%I:%M%p").lstrip("0").lower())
        f = fonts.fit(when, x1 - x0 - 2, ("5x7", "4x6"))
        render.text_centered(img, 0, when, f, render.WHITE, x0, x1)
        days = (local.date() - now.date()).days
        if days >= 1:
            big = "TOMORROW" if days == 1 else "%d DAYS" % days
            foot = "%s - %s" % (lg.short, "HOME" if home else "AWAY")
            if tv:
                full = "%s - %s" % (foot, tv)
                foot = full if fonts.font("4x6").width(full) <= x1 - x0 else "%s - %s" % (lg.short, tv)
        else:
            secs = max(0, int((g.start - now).total_seconds()))
            big = "%02d:%02d:%02d" % (secs // 3600, secs % 3600 // 60, secs % 60)
            foot = "KICK-OFF IN" if secs else "KICK-OFF!"
            if tv and int(t) // 3 % 2:      # alternate with the TV channel every 3 seconds
                foot = tv
        fb = fonts.fit(big, x1 - x0 - 2, ("9x18B", "7x13B", "6x10"))
        y = 8 if fb.height > 13 else 10
        render.text_centered(img, y, big, fb, accent, x0, x1)
        fs = fonts.font("4x6")
        render.text_centered(img, H - fs.height, render.truncate(foot, fs, x1 - x0), fs, render.GREY, x0, x1)
        return img

    def _frame_crests(self, g: Game, key: str, lg: League, mine: Team, other: Team, home: bool,
                      tv: str = "", t: float = 0.0) -> render.Image.Image:
        """Redesign: full-height crests both sides, days (or a ticking clock on
        match day) large in the middle, date and kick-off underneath."""
        W, H = self.width, self.height
        img = render.canvas(W, H)
        img.paste(self._box(mine, key, True), (0, 0))
        img.paste(self._box(other, key, True), (W - H, 0))
        x0, x1 = H + 1, W - H - 1
        mw = x1 - x0
        fl = style.data_font()          # 5x7: these labels need to read from the sofa
        accent = self.accent or style.AMBER
        now = self.ctx.clock.now()
        local = self.ctx.clock.local(g.start)
        days = (local.date() - now.date()).days
        ko = local.strftime("%H:%M") if self.h24 else local.strftime("%I:%M%p").lstrip("0").lower()
        if days >= 1:
            render.text_centered(img, 0, "NEXT MATCH", fl, render.GREY, x0, x1)
            if days == 1:
                fb = fonts.fit("TOMORROW", mw, ("7x13B", "6x10"))
                render.text_centered(img, 9 + (13 - fb.height) // 2, "TOMORROW", fb, accent, x0, x1)
            else:
                num, fn, fw = str(days), fonts.font("9x18B"), fl
                wn, ww = fn.width(num), fw.width("DAYS")
                x = x0 + (mw - wn - 4 - ww) // 2
                fn.draw(img, (x, 6), num, accent)
                fw.draw(img, (x + wn + 4, 6 + fn.ascent - fw.ascent), "DAYS", render.WHITE)
            foot = local.strftime("%a ").upper() + ko
            if fl.width((datefmt.wdm(local) + " ").upper() + ko) <= mw:
                foot = (datefmt.wdm(local) + " ").upper() + ko
            render.text_centered(img, H - fl.height, style.clip(foot, fl, mw), fl, accent, x0, x1)
            return img
        secs = max(0, int((g.start - now).total_seconds()))
        render.text_centered(img, 0, "KICK-OFF IN" if secs else "KICK-OFF!", fl, render.GREY, x0, x1)
        big = "%d:%02d:%02d" % (secs // 3600, secs % 3600 // 60, secs % 60)
        fb = fonts.fit(big, mw, ("9x18B", "7x13B", "6x10"))
        render.text_centered(img, 9 + (14 - fb.height) // 2, big, fb, render.WHITE, x0, x1)
        foot = tv or ("%s %s" % (lg.short, ko))
        if fl.width(foot.upper()) > mw:
            fl = style.label_font()
        render.text_centered(img, H - fl.height, style.clip(foot.upper(), fl, mw), fl, accent, x0, x1)
        return img

    def scenes(self) -> List[Scene]:
        nxt = self._next()
        if not nxt:
            return []
        g, key, lg = nxt
        if g.state != "pre" or not g.start:
            return []                 # live: the league board shows it
        home = g.home.matches(self.team)
        mine, other = (g.home, g.away) if home else (g.away, g.home)
        accent = self.accent
        if accent is None:
            cel = getattr(self.ctx, "celebrations", None)
            accent = cel.theme_for(mine)["secondary"] if cel else render.YELLOW
        md = getattr(self.ctx, "match_detail", None)
        tv = md.tv_for(key) if md else ""
        local = self.ctx.clock.local(g.start)
        from .. import design
        if design.floodlight() and self.width >= 128:
            from ..everyday import countdown_scenes
            from .. import premium
            tall = premium.module("tall")
            if (tall is not None and tall.on(self.ctx)):                        # 128x64: both crests, the days to go big
                def tframe(_t=0.0):
                    return tall.countdown_frame(self.ctx, g, key, lg, mine, other, home, self.h24, tv)
                out = [Live(tframe, self.board_delay, 1.0) if local.date() == self.ctx.clock.now().date()
                       else Static(tframe(), self.board_delay)]
            else:
                out = countdown_scenes(self, g, key, lg, mine, other, home, tv)
            occ_ = getattr(self.ctx, "occasions", None)
            o = next((x for x in (occ_.active_all() if occ_ is not None else [])
                      if any(y.id == g.id for y in x.games)), None)
            if o is not None and not self.ctx.spoiler():
                from ..occasion import occasion_card
                out.insert(0, Static(occasion_card(self.ctx, o, self.width, self.height), 4.0))
            from ..tables import team_need_scene
            from ..cards import club_colour
            soon = (g.start - self.ctx.clock.now()).total_seconds() <= 3 * 86400     # match week only
            need = team_need_scene(self.ctx, lg, self.team, g, [club_colour(mine, lg.sport)], self.width,
                                   self.height) if soon else None
            if need is not None:
                out.append(need)
            if local.date() == self.ctx.clock.now().date() and md is not None and md.enabled and md.lineups:
                from ..matchcards import lineup_pages
                summ = self.ctx.espn.summary(lg, g.id, ttl=600)
                out += lineup_pages([mine, other], summ.get("lineups") or {}, lg.sport, md.subs,
                                    max(3.0, self.board_delay * 0.4), self.width, self.height)
            return out
        from .. import compact
        if compact.on(self.width):                       # one 64x32 panel
            def frame(t=0.0):
                return compact.countdown_card(self.ctx, g, key, lg, mine, other, home, self.h24,
                                              self.width, self.height)
        elif self.style == "crests":
            def frame(t=0.0):
                return self._frame_crests(g, key, lg, mine, other, home, tv, t)
        else:
            def frame(t=0.0):
                return self._frame(g, key, lg, mine, other, home, accent, tv, t)
        if local.date() != self.ctx.clock.now().date():
            return [Static(frame(), self.board_delay)]
        out: List[Scene] = [Live(frame, self.board_delay, 1.0)]
        # match day: the line-ups once they're announced
        if md is not None and md.enabled and md.lineups:
            summ = self.ctx.espn.summary(lg, g.id, ttl=600)
            strip = lineup_strip([mine, other], summ.get("lineups") or {},
                                 lambda t: self.ctx.logos.get(t.logo or None, (self.height, self.height),
                                                              key, t.abbr, t.id),
                                 md.subs, self.height)
            if strip is not None:
                out.append(HScroll(strip, md.delay))
        return out
