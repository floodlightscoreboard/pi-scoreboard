# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The control page's Gallery: every board as it last looked on the panel.

The main loop notes the first frame of each scene as it plays, so the Gallery
costs nothing extra: no boards are drawn just for it."""
from __future__ import annotations

import io
import threading
import time
from typing import Dict, List

from PIL import Image

MAX_FRAMES = 8


class Gallery:
    def __init__(self):
        self.lock = threading.Lock()
        self.items: Dict[str, dict] = {}

    def note(self, key: str, title: str, kind: str, index: int, scene_no: int, img: Image.Image):
        with self.lock:
            it = self.items.get(key)
            if scene_no == 0 or it is None:
                it = {"title": title, "kind": kind, "index": index, "frames": [], "when": time.time()}
                self.items[key] = it
            if len(it["frames"]) < MAX_FRAMES:
                it["frames"].append(img.copy())
            it["when"] = time.time()

    def listing(self, order: List[str]) -> List[dict]:
        now = time.time()
        with self.lock:
            out = []
            for key in order + [k for k in self.items if k not in order]:
                it = self.items.get(key)
                if it:
                    out.append({"key": key, "title": it["title"], "kind": it["kind"], "index": it["index"],
                                "frames": len(it["frames"]), "ago": int(now - it["when"])})
            return out

    def png(self, key: str, k: int, scale: int = 4) -> bytes:
        with self.lock:
            it = self.items.get(key)
            if not it or not it["frames"]:
                raise KeyError(key)
            img = it["frames"][max(0, min(k, len(it["frames"]) - 1))]
        big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
        buf = io.BytesIO()
        big.save(buf, "PNG")
        return buf.getvalue()
