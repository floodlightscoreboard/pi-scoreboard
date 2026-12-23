# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""An open line from a phone to the board, for the games you play with your thumb (the games room).

A web page's ordinary request makes a new connection every time, which costs a trip across the Wi-Fi before the
tap has even left. This keeps one connection open (a WebSocket, RFC 6455: every phone's browser has them), so a tap
is one small packet. Text only, 256 characters at most, and only from the board's own pages."""
from __future__ import annotations

import base64
import hashlib
import logging
import socket
import struct
from typing import Callable, Optional
from urllib.parse import urlparse

log = logging.getLogger(__name__)

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
LIMIT = 256
QUIET = 40.0                 # the page says hello every 10 seconds: after this it has gone


def accept_key(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key.strip() + GUID).encode()).digest()).decode()


def own_page(headers) -> bool:
    """A browser always says which site's page opened the line; it has to be this board's own."""
    origin = (headers.get("Origin") or "").strip()
    return not origin or urlparse(origin).netloc.lower() == (headers.get("Host") or "").strip().lower()


class Line:
    def __init__(self, handler):
        self.r, self.sock = handler.rfile, handler.connection

    def _exact(self, n: int) -> bytes:
        out = b""
        while len(out) < n:
            got = self.r.read(n - len(out))
            if not got:
                raise ConnectionError("gone")
            out += got
        return out

    def _frame(self, op: int, data: bytes) -> None:
        n = len(data)
        head = bytes([0x80 | op]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack(">H", n))
        self.sock.sendall(head + data)

    def send(self, text: str) -> None:
        self._frame(1, text.encode()[:60000])

    def read(self) -> Optional[str]:
        """The next message, or None when the page has gone."""
        while True:
            a, b = self._exact(2)
            op, n = a & 15, b & 127
            if not b & 128:
                raise ConnectionError("a page's messages are always masked")
            if n == 126:
                n = struct.unpack(">H", self._exact(2))[0]
            if n > LIMIT or not a & 128:
                raise ConnectionError("too long")
            mask = self._exact(4)
            data = bytes(v ^ mask[i & 3] for i, v in enumerate(self._exact(n)))
            if op == 8:
                return None
            if op == 9:
                self._frame(10, data)
            elif op == 1:
                return data.decode("utf-8", "replace")


def serve(handler, on: Callable[[Line, str], None]) -> None:
    """Answer a page that asks for the open line, then hand every message to `on` until it goes."""
    h = handler.headers
    key = h.get("Sec-WebSocket-Key") or ""
    if "websocket" not in (h.get("Upgrade") or "").lower() or not key or not own_page(h):
        handler._json(400, {"ok": False, "error": "this address is for the games' open line"})
        return
    handler.connection.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                                "Sec-WebSocket-Accept: %s\r\n\r\n" % accept_key(key)).encode())
    handler.close_connection = True
    try:
        handler.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        handler.connection.settimeout(QUIET)
        line = Line(handler)
        while True:
            msg = line.read()
            if msg is None:
                return
            on(line, msg)
    except (OSError, ConnectionError, struct.error) as e:
        log.debug("open line: %s", e)
