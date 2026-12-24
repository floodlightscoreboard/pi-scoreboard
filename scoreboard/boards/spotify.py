# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Spotify now-playing. Run tools/spotify_auth.py once to connect your account."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import List, Optional

from .. import design, fonts, render, statefile, style
from ..config import duration
from ..scenes import Live, Scene
from .base import Board

log = logging.getLogger(__name__)

TOKEN_URL = "https://accounts.spotify.com/api/token"
NOW_URL = "https://api.spotify.com/v1/me/player/currently-playing"
HELD = 90.0                               # what's playing is shown from memory for this long, not longer
MOMENT = 1.0                              # ...and the panel waits this long for an answer, at most


class SpotifyBoard(Board):
    kind = "spotify"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.token_file = cfg.get("tokenFile") or os.path.join(ctx.data_dir, "spotify_token.json")
        self.track_pause = duration(cfg.get("trackPause"), 2.0)
        self.poll = duration(cfg.get("pollInterval"), 10.0)
        self._access = None
        self._expires = 0.0
        self._now = None
        self._fetched = 0.0
        self._done = -1e9                 # ...and when the last answer came
        self._wait = 0.0                  # not asked again before this (Spotify said "too many")
        self._lock = threading.Lock()
        self._warned = False

    # ------------------------------------------------------------- auth
    def _creds(self) -> Optional[dict]:
        try:
            with open(self.token_file) as f:
                return json.load(f)
        except (OSError, ValueError, RecursionError):
            if not self._warned:
                log.warning("Spotify not set up - run: python3 tools/spotify_auth.py")
                self._warned = True
            return None

    def _token(self) -> Optional[str]:
        if self._access and time.time() < self._expires - 60:
            return self._access
        c = self._creds()
        if not c:
            return None
        res = self.ctx.http.post_form(
            TOKEN_URL, {"grant_type": "refresh_token", "refresh_token": c["refresh_token"]},
            auth=(c["client_id"], c["client_secret"]))
        if not res or "access_token" not in res:
            return None
        self._access = res["access_token"]
        self._expires = time.time() + float(res.get("expires_in", 3600))
        if res.get("refresh_token") and res["refresh_token"] != c["refresh_token"]:
            c["refresh_token"] = res["refresh_token"]
            statefile.save(self.token_file, c)
        return self._access

    # ------------------------------------------------------------- data
    def now_playing(self) -> Optional[dict]:
        """What's on now. The panel doesn't wait for Spotify: it shows what's held, if that's recent, and asks for the
        next in the background. (The board is asked for it just before its turn anyway: prefetch.) With nothing recent
        it gives the answer a moment to come, then leaves the board out until its next turn."""
        if not getattr(self.ctx.http, "_on_display", lambda: False)():
            return self._ask()
        age = time.monotonic() - self._done
        if age >= self.poll:
            was = self._done
            self.ctx.http.later("spotify", self._ask)
            end = time.monotonic() + (MOMENT if age >= HELD else 0.0)
            while self._done == was and time.monotonic() < end:
                time.sleep(0.02)
        return self._now if time.monotonic() - self._done < HELD else None

    def _ask(self) -> Optional[dict]:
        with self._lock:
            if time.monotonic() - self._fetched < self.poll or time.monotonic() < self._wait:
                return self._now
            self._fetched = time.monotonic()
            tok = self._token()
            if not tok:
                self._now = None
                return None
            try:
                r = self.ctx.http.session.get(NOW_URL, headers={"Authorization": "Bearer " + tok},
                                              timeout=self.ctx.http.timeout)
                self.ctx.http.note(NOW_URL, r.status_code < 400 or r.status_code == 401, "HTTP %d" % r.status_code, down=False)
                if r.status_code == 429:                     # asked to slow down: for as long as it says
                    try:
                        secs = float(r.headers.get("Retry-After") or 60)
                    except ValueError:
                        secs = 60.0
                    self._wait = time.monotonic() + max(self.poll, min(3600.0, secs))
                    self._now = None
                    log.warning("Spotify asked us to slow down: trying again in %d s", round(self._wait - time.monotonic()))
                elif r.status_code == 204 or not r.content:
                    self._now = None
                elif r.status_code == 401:
                    self._access = None
                    self._now = None
                else:
                    r.raise_for_status()
                    self._now = self._parse(r.json())
            except Exception as e:
                log.warning("spotify: %s", e)
            self._done = time.monotonic()
            return self._now

    @staticmethod
    def _parse(d: dict) -> Optional[dict]:
        item = d.get("item") or {}
        if not d.get("is_playing") or not item:
            return None
        imgs = sorted((item.get("album") or {}).get("images") or [], key=lambda i: i.get("width") or 0)
        art = next((i["url"] for i in imgs if (i.get("width") or 0) >= 64), imgs[-1]["url"] if imgs else "")
        artists = ", ".join(a.get("name", "") for a in item.get("artists") or [])
        if not artists:  # podcasts
            artists = (item.get("show") or {}).get("name", "")
        return {"title": item.get("name", ""), "artist": artists, "art": art,
                "progress": (d.get("progress_ms") or 0) / 1000.0,
                "length": (item.get("duration_ms") or 0) / 1000.0, "at": time.monotonic()}

    def prefetch(self):
        np = self.now_playing()
        if np and np["art"]:
            self.ctx.logos.get(np["art"], (self.height, self.height), "spotify", "", "")

    # ------------------------------------------------------------- draw
    def _art_scene(self, np) -> Scene:
        """Redesign: cover art left, NOW PLAYING label, title (scrolls only when
        too long, after a pause), artist in green, progress line and time."""
        W, H = self.width, self.height
        art = self.ctx.logos.get(np["art"], (H, H), "spotify", "", "") if np["art"] else None
        x0 = H + 3 if art is not None else 2
        avail = W - x0 - 1
        fn, fl = style.data_font(), style.label_font()
        spot = design.ident("SPOTIFY_GREEN")
        base = render.canvas(W, H)
        if art is not None:
            render.paste(base, art, ((H - art.width) // 2, (H - art.height) // 2))
        base.paste(spot, (x0, 3, x0 + 3, 6))
        fl.draw(base, (x0 + 5, 1), "NOW PLAYING", render.GREY)
        fl.draw(base, (x0, 19), style.clip(np["artist"].upper(), fl, avail), spot)
        title = np["title"].upper()
        pause = self.track_pause
        dur = style.marquee_time(fn.width(title), avail, self.scroll_delay, pause, self.board_delay)
        bar_w = avail - 21

        def draw(t: float):
            img = base.copy()
            style.draw_marquee(img, fn, title, x0, 10, avail, render.WHITE, t, self.scroll_delay, pause)
            if np["length"]:
                pos = np["progress"] + (time.monotonic() - np["at"])
                pos = max(0.0, min(np["length"], pos))
                img.paste(style.LINE, (x0, 28, x0 + bar_w, 29))
                img.paste(render.WHITE, (x0, 28, x0 + int(bar_w * pos / np["length"]), 29))
                el = "%d:%02d" % (pos // 60, pos % 60)
                render.text_right(img, 26, el, fl, render.GREY, W - 1)
            return img

        over = fn.width(title) > avail
        return Live(draw, dur, self.scroll_delay if over else 1.0)

    def scenes(self) -> List[Scene]:
        np = self.now_playing()
        if not np:
            return []
        from .. import design
        if design.floodlight() and self.width >= 128:
            from .. import others
            return [others.spotify_scene(self, np)]
        if self.layout == "art" and self.width >= 96:
            return [self._art_scene(np)]
        W, H = self.width, self.height
        art = self.ctx.logos.get(np["art"], (H, H), "spotify", "", "") if np["art"] else None
        x0 = H + 3 if art is not None else 2
        avail = W - x0 - 2
        ft, fa = fonts.font("6x10"), fonts.font("5x7")
        title = render.text_strip([(np["title"], render.WHITE)], ft, ft.height)
        artist = render.text_strip([(np["artist"], render.GREY)], fa, fa.height)
        over = max(title.width, artist.width) - avail
        dur = self.board_delay
        if over > 0:
            dur = max(dur, self.track_pause * 2 + over * self.scroll_delay)

        def draw(elapsed: float):
            img = render.canvas(W, H)
            if art is not None:
                render.paste(img, art, ((H - art.width) // 2, (H - art.height) // 2))
            shift = 0
            if over > 0 and elapsed > self.track_pause:
                shift = min(over, int((elapsed - self.track_pause) / self.scroll_delay))
            for strip, y in ((title, 4), (artist, 16)):
                s = min(shift, max(0, strip.width - avail))
                img.paste(strip.crop((s, 0, s + avail, strip.height)), (x0, y))
            if np["length"]:
                pos = np["progress"] + (time.monotonic() - np["at"])
                frac = max(0.0, min(1.0, pos / np["length"]))
                img.paste(render.DIM, (x0, H - 3, W - 2, H - 2))
                img.paste(render.GREEN, (x0, H - 3, x0 + int((W - 2 - x0) * frac), H - 2))
            return img

        delay = self.scroll_delay if over > 0 else 1.0
        return [Live(draw, dur, delay)]
