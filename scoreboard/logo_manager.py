# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Replace any club crest or competition logo from the control page: upload a
picture from your phone, or paste an image's web address. Saved in
logos/override/ (kept through updates); "Back to ESPN's" removes it.
"""
from __future__ import annotations

import io
import ipaddress
import os
import socket
from typing import Optional, Tuple
from urllib.parse import urljoin, urlparse

from PIL import Image, ImageDraw

from .leagues import LEAGUES

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 25_000_000          # a big phone photo is 12 million. A tiny file can unpack to hundreds of millions
WORK = 600                       # the longest side it's worked on at: a panel shows 32 to 64 dots of it
HOPS = 5


def _check(data: bytes) -> Image.Image:
    if not data:
        raise ValueError("No picture received.")
    if len(data) > MAX_BYTES:
        raise ValueError("That picture is too big (over 8 MB).")
    head = data.lstrip()[:300].lower()
    if head.startswith(b"<?xml") or b"<svg" in head:
        raise ValueError("That's an SVG picture, which can't be used. Look for a PNG or JPG version.")
    if head.startswith((b"<!doctype", b"<html")):
        raise ValueError("That address is a web page, not a picture. Press and hold (or right-click) the "
                         "logo itself and choose 'Copy image address'.")
    try:
        img = Image.open(io.BytesIO(data))              # (this reads its size, not the picture itself)
        w, h = img.size
    except Exception:
        raise ValueError("Couldn't read that as a picture. Try a PNG or JPG.")
    if w * h > MAX_PIXELS:
        raise ValueError("That picture is too big (%d by %d dots). Try a smaller one." % (w, h))
    try:
        img.load()
    except Exception:
        raise ValueError("Couldn't read that as a picture. Try a PNG or JPG.")
    return img.convert("RGBA")


def _shrink(img: Image.Image) -> Image.Image:
    """Down to a size worth working on, the see-through edges off first. Clearing the background goes over the
    picture dot by dot: at full size a blank 3000 by 3000 one held the board up for half a minute."""
    if max(img.size) <= WORK:
        return img
    box = img.getchannel("A").getbbox()
    if box:
        img = img.crop(box)
    if max(img.size) > WORK:
        img.thumbnail((WORK, WORK), Image.LANCZOS)
    return img


def remove_background(img: Image.Image) -> Image.Image:
    """A logo on a plain white or black square: make that background see-through."""
    w, h = img.size
    px = img.load()
    for c in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        r, g, b, a = px[c]
        if a < 200:
            continue
        if min(r, g, b) > 225 or max(r, g, b) < 30:
            ImageDraw.floodfill(img, c, (0, 0, 0, 0), thresh=40)
    return img


def prepare(data: bytes, clear_background: bool = True) -> Image.Image:
    img = _shrink(_check(data))
    if clear_background:
        img = remove_background(img)
    box = img.getchannel("A").getbbox()
    if not box:
        raise ValueError("The picture came out empty - try a different one, or untick 'clear background'.")
    img = img.crop(box)
    if img.height > 256 or img.width > 512:      # plenty of detail for a 32-dot-high panel
        k = min(256 / img.height, 512 / img.width)
        img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)
    return img


def target(app, kind: str, key: str) -> Tuple[str, str, str, str]:
    """(url, league, abbr, team id) for a crest key or league key."""
    logos = app.ctx.logos
    if kind == "league":
        if key not in logos.leagues_seen:
            raise ValueError("unknown competition")
        return logos.leagues_seen[key], "league", key, ""
    info = logos.seen.get(key)
    if not info:
        raise ValueError("unknown club")
    return info.get("url") or "", info.get("league") or "", info.get("abbr") or "", info.get("id") or ""


def save(app, kind: str, key: str, data: bytes, clear_background: bool = True) -> str:
    url, league, abbr, tid = target(app, kind, key)
    img = prepare(data, clear_background)
    logos = app.ctx.logos
    path = os.path.join(logos.override_dir, logos.override_name(league, abbr, tid) + ".png")
    old = logos.has_override(league, abbr, tid)
    if old and old != path:
        os.remove(old)                       # an older replacement under another name
    tmp = path + ".tmp.png"
    img.save(tmp)
    os.replace(tmp, path)
    logos.forget_club(league, abbr, tid)       # that club's pictures only
    return path


def from_address(app, kind: str, key: str, address: str, clear_background: bool = True) -> str:
    address = (address or "").strip()
    if not address.lower().startswith(("http://", "https://")):
        raise ValueError("Paste the picture's address, starting http:// or https://")
    return save(app, kind, key, _fetch(app.ctx.http, address), clear_background)


def _on_the_web(host: str) -> Optional[bool]:
    """Every address this name leads to is out on the internet: not the Pi itself, the router or anything else at
    home. Otherwise anybody on the Wi-Fi could have the board call them, by pasting an address as a picture's. None: there's no such name."""
    try:
        found = {info[4][0].split("%")[0] for info in socket.getaddrinfo(host, None)}
        ips = [ipaddress.ip_address(a) for a in found]
    except (OSError, ValueError, UnicodeError):
        return None
    ips = [getattr(ip, "ipv4_mapped", None) or ip for ip in ips]
    return bool(ips) and all(ip.is_global and not ip.is_multicast for ip in ips)


def _fetch(http, address: str) -> bytes:
    if http.override is not None:                       # (tests)
        return http.override(address) or b""
    wrong = ValueError("Couldn't download that picture - check the address.")
    for _ in range(HOPS):                               # a redirect is followed by hand: each place is checked
        u = urlparse(address)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise wrong
        web = _on_the_web(u.hostname)
        if web is None:
            raise wrong
        if not web:
            raise ValueError("The board can only fetch pictures from the web. For one on your phone or at home, use "
                             "Upload instead.")
        try:
            with http.session.get(address, timeout=(5, 15), stream=True, allow_redirects=False) as r:
                if r.is_redirect:
                    address = urljoin(address, r.headers.get("Location") or "")
                    continue
                r.raise_for_status()
                data = b""
                for chunk in r.iter_content(1 << 16):
                    data += chunk
                    if len(data) > MAX_BYTES:
                        break                           # (_check says it's too big)
        except Exception:
            raise wrong
        if not data:
            raise wrong
        return data
    raise wrong


def remove(app, kind: str, key: str) -> bool:
    url, league, abbr, tid = target(app, kind, key)
    logos = app.ctx.logos
    p = logos.has_override(league, abbr, tid)
    if p:
        os.remove(p)
    logos.forget_club(league, abbr, tid)
    return bool(p)


def league_list(app) -> list:
    logos = app.ctx.logos
    out = []
    for key, url in logos.leagues_seen.items():
        lg = LEAGUES.get(key)
        out.append({"key": key, "name": lg.name if lg else key.upper(),
                    "yours": bool(logos.has_override("league", key, ""))})
    out.sort(key=lambda e: e["name"])
    return out


def league_image(app, key: str) -> Optional[Image.Image]:
    url, league, abbr, tid = target(app, "league", key)
    return app.ctx.logos.get(url or None, (60, 30), "league", key, "")
