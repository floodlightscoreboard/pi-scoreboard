# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your own animated GIFs, played between boards.

    - type: gifs
      folder: gifs            # ~/pi-scoreboard/gifs - drop .gif files in here
      showBetween: true       # play one between boards
      every: 1                # 1 = after every board, 2 = every other board...
      minLength: "4s"         # short GIFs loop until at least this long
      maxLength: "10s"        # long ones are cut off here
      fit: contain            # contain = whole picture (black bars), fill = fill the panel (crops)

Best size is 128x32 (the whole panel). Anything else is scaled to fit, centred on
black. Files are shuffled and each plays once before any repeats. New files are
picked up as soon as they're added; no restart needed.
"""
from __future__ import annotations

import logging
import os
import random
from typing import Dict, List, Optional, Tuple

import PIL
from PIL import Image, ImageSequence

from .. import render
from ..config import duration
from ..scenes import Scene
from .base import Board

log = logging.getLogger(__name__)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXTS = (".gif", ".png", ".webp")


_OLD_PILLOW = int(PIL.__version__.split(".")[0]) < 9


def decode_frames(im: Image.Image, limit: int = 600) -> List[Tuple[Image.Image, int]]:
    """Every frame of an animated image as a full RGBA picture, with its duration in ms.

    Pillow before 9.0 (as on Raspberry Pi OS Bullseye) mixes up the colours of GIFs
    whose frames carry their own palettes - most GIFs from the web - so there we
    build each frame ourselves: decode just the changed area with that frame's own
    palette and lay it over the previous picture, honouring GIF disposal rules.
    """
    out: List[Tuple[Image.Image, int]] = []
    if not (_OLD_PILLOW and im.format == "GIF"):
        for fr in ImageSequence.Iterator(im):
            ms = fr.info.get("duration", im.info.get("duration", 100)) or 100
            out.append((fr.convert("RGBA"), ms))
            if len(out) >= limit:
                break
        return out
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    prev_disposal, prev_box, saved = 0, None, None
    n = 0
    while len(out) < limit:
        try:
            im.seek(n)
        except EOFError:
            break
        box = getattr(im, "dispose_extent", None) or (im.tile[0][1] if im.tile else (0, 0) + im.size)
        if prev_disposal == 2 and prev_box:        # previous frame asked to be cleared
            canvas.paste((0, 0, 0, 0), prev_box)
        elif prev_disposal == 3 and saved is not None:
            canvas = saved                          # ...or put back as it was before it
        disposal = getattr(im, "disposal_method", 0)
        saved = canvas.copy() if disposal == 3 and n else None   # first frame: nothing to go back to
        im._prev_im = None      # stop Pillow 8 merging frames itself (with the wrong palette)
        im.load()
        region = im.crop(box)   # exactly this frame's pixels
        if region.mode == "P":
            data = bytes(getattr(im.palette, "palette", b"") or b"")
            if len(data) >= 3:                      # colour them with this frame's own palette
                region.putpalette(data[:768], "RGB")
            rgb = region.convert("RGB")
            t = im.info.get("transparency")
            mask = None
            if isinstance(t, int):
                idx = Image.frombytes("L", region.size, region.tobytes())
                mask = idx.point(lambda v, t=t: 0 if v == t else 255)
            canvas.paste(rgb, box[:2], mask)
        else:
            rgba = region.convert("RGBA")
            canvas.paste(rgba, box[:2], rgba)
        ms = im.info.get("duration", 100) or 100
        out.append((canvas.copy(), ms))
        prev_disposal, prev_box = disposal, box
        n += 1
    return out


class GifScene(Scene):
    def __init__(self, frames: List[Tuple[Image.Image, float]], min_len: float, max_len: float):
        self.frames_, self.min_len, self.max_len = frames, min_len, max_len

    def frames(self, w, h):
        total = 0.0
        while total < self.min_len:       # loop short GIFs, cut long ones
            for img, d in self.frames_:
                if total >= self.max_len:
                    return
                yield img, d
                total += d


class GifBoard(Board):
    kind = "gifs"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.name = str(cfg.get("name") or "GIFs")
        folder = os.path.expanduser(str(cfg.get("folder") or "gifs"))
        self.folder = folder if os.path.isabs(folder) else os.path.join(ROOT, folder)
        self.every = max(1, int(cfg.get("every", 1) or 1))
        self.fit = str(cfg.get("fit", "contain")).lower()     # contain = whole picture, fill = fill the panel
        self.min_len = duration(cfg.get("minLength"), 4.0)
        self.max_len = max(self.min_len, duration(cfg.get("maxLength"), 10.0))
        self._count = 0
        self._bad: Dict[str, float] = {}     # files that wouldn't open (name -> mtime)
        self._bag: List[str] = []
        self._cache: Dict[str, Tuple[float, List[Tuple[Image.Image, float]]]] = {}
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as e:
            log.warning("GIF folder %s: %s", self.folder, e)

    def _files(self) -> List[str]:
        try:
            files = sorted(f for f in os.listdir(self.folder)
                           if f.lower().endswith(EXTS) and not f.startswith("."))
        except OSError:
            return []
        out = []
        for f in files:
            bad = self._bad.get(f)
            if bad is not None:
                try:
                    if os.path.getmtime(os.path.join(self.folder, f)) == bad:
                        continue          # still the same broken file
                except OSError:
                    continue
                del self._bad[f]
            out.append(f)
        return out

    def _next_file(self) -> Optional[str]:
        files = self._files()
        if not files:
            return None
        self._bag = [f for f in self._bag if f in files]
        if not self._bag:                 # shuffle a new round, every file once
            self._bag = files[:]
            random.shuffle(self._bag)
        return self._bag.pop()

    def _fit(self, frame: Image.Image) -> Image.Image:
        W, H = self.width, self.height
        src = frame.convert("RGBA")
        if src.size != (W, H):
            fill = self.fit in ("fill", "cover")
            k = (max if fill else min)(W / src.width, H / src.height)
            size = (max(1, int(round(src.width * k))), max(1, int(round(src.height * k))))
            whole = (src.width % size[0] == 0 and src.height % size[1] == 0) or k >= 1
            src = src.resize(size, Image.NEAREST if whole else Image.LANCZOS)   # keep pixel art crisp
            if fill:                                  # crop the middle band that fits the panel
                l, t = (src.width - W) // 2, (src.height - H) // 2
                src = src.crop((l, t, l + W, t + H))
        out = render.canvas(W, H)
        out.paste(src, ((W - src.width) // 2, (H - src.height) // 2), src)
        return out

    def _load(self, name: str) -> List[Tuple[Image.Image, float]]:
        path = os.path.join(self.folder, name)
        mtime = os.path.getmtime(path)
        hit = self._cache.get(name)
        if hit and hit[0] == mtime:
            return hit[1]
        with Image.open(path) as im:
            frames = [(self._fit(fr), max(0.02, ms / 1000.0)) for fr, ms in decode_frames(im)]
        if len(frames) == 1:
            frames = [(frames[0][0], self.min_len)]
        if len(self._cache) > 30:
            self._cache.clear()
        self._cache[name] = (mtime, frames)
        return frames

    def scenes(self) -> List[Scene]:
        self._count += 1
        if self._count % self.every:
            return []
        for _ in range(3):                # skip over any file that won't open
            name = self._next_file()
            if not name:
                return []
            try:
                frames = self._load(name)
            except Exception as e:
                log.warning("can't play %s (skipping it until it's replaced): %s", name, e)
                try:
                    self._bad[name] = os.path.getmtime(os.path.join(self.folder, name))
                except OSError:
                    pass
                continue
            if frames:
                self.name = "GIF: " + name
                return [GifScene(frames, self.min_len, self.max_len)]
        return []
