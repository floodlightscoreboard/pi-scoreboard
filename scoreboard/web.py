# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Tiny web control page: live preview, next board, screen on/off, brightness."""
from __future__ import annotations

import io
import ipaddress
import json
import logging
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

import yaml

from . import premium
from .version import version
from .wifi_os import HOT_ADDRESS

# pages and buttons that belong to the premium pack (premium.FEATURES' keys)
PREMIUM_ROUTES = (("/almanac", "almanac"), ("/api/almanac", "almanac"), ("/api/reels", "almanac"),
                  ("/reel.gif", "almanac"), ("/api/party", "party"), ("/p", "party"), ("/api/profile", "profiles"),
                  ("/api/profiles", "profiles"), ("/api/recording", "profiles"),
                  ("/api/watched", "profiles"), ("/api/tvsync", "tvsync"), ("/api/whileout", "programme"),
                  ("/api/kicks", "premfinal"), ("/collection", "collection"), ("/api/collection", "collection"),
                  ("/games", "yourgames"), ("/api/games", "yourgames"), ("/whatif", "whatif"), ("/api/whatif", "whatif"),
                  ("/clip", "collection"), ("/year", "collection"), ("/show", "showme"), ("/api/tour", "showme"))


# Names a browser on the home network uses for the board. Anything else in a request's Host header
# is a website's own name pointed at the board's address ("DNS rebinding"), so it's refused.
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
LOCAL_ENDINGS = (".local", ".localhost", ".lan", ".home", ".home.arpa", ".internal", ".ts.net")


# What a device the board doesn't know has to type the code from the board for, when there's no PIN (panelcode.py)
NEEDS_CODE = {"/api/update": "Installing a file", "/api/update/restore": "Going back a version",
              "/api/backup/restore": "Restoring a backup", "/api/pin/set": "Setting a PIN",
              "/api/restart": "Restarting the board", "/api/reboot": "Restarting the Pi",
              "/api/premium/unlink": "Unlinking Premium", "/api/recorder/delete": "Deleting a recording",
              "/api/almanac/forget": "Deleting from the Almanac", "/api/almanac/import": "Importing into the Almanac"}


def local_host(host: str, allowed=()) -> bool:
    """True when the Host header names the board the way a person on the home network would:
    an IP address, a name with no dots (raspberrypi), a home-network name (raspberrypi.local,
    a Tailscale name), the Pi's own name, or one listed in webUI: allowOrigins."""
    host = (host or "").strip().lower().rstrip(".")
    if not host:
        return True                                   # a very old client that sends no Host
    if host.startswith("["):                          # [::1]:80
        name = host[1:].split("]", 1)[0]
    elif host.count(":") == 1:
        name = host.split(":", 1)[0]
    else:
        name = host
    name = name.rstrip(".")
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    if "." not in name or name == "localhost" or name.endswith(LOCAL_ENDINGS):
        return True
    for a in allowed:
        a = str(a).strip().lower()
        a = (urlparse(a).netloc if "://" in a else a).rstrip(".")
        if a and (a == host or a == name or a.split(":")[0] == name):
            return True
    try:
        mine = {socket.gethostname().lower(), socket.getfqdn().lower()}
    except OSError:
        mine = set()
    return name in mine


def premium_route(path: str):
    p = (path or "").lower()
    for prefix, feat in PREMIUM_ROUTES:
        if p == prefix or p.startswith(prefix + "/") or p.startswith(prefix + "."):
            return feat
    return None
from .health_page import HEALTH_PAGE
from .web_pages import APP_HEAD, COLOURS_PAGE, CRESTS_PAGE, FONT_FILES, MANIFEST, NAV_CSS, _BASE_CSS, nav

log = logging.getLogger(__name__)

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
UPDATING = {"busy": False, "steps": []}       # an update being installed: Health shows its steps as they happen


def health_lamp(app) -> dict:
    from . import health
    return health.lamp(app)

# Home (control-site redesign step 2): the page every visit starts on. See home_page.py.
from .home_page import HOME_PAGE as PAGE  # noqa: E402



KIND_LABELS = {"clock": "Clock", "fixtures": "Coming up", "countdown": "Countdowns", "league": "League boards",
               "weather": "Weather", "stocks": "Stocks", "fpl": "Fantasy Premier League", "spotify": "Spotify",
               "leaderboard": "Golf and racing", "gifs": "Your GIFs", "text": "Message"}


def board_choices(app) -> list:
    """What a profile can pick: kinds of board first, then each board by name."""
    from collections import Counter
    from .settings import board_title

    def title(b):
        try:
            return board_title(b.cfg) or str(getattr(b, "name", ""))
        except Exception:
            return str(getattr(b, "name", ""))
    kinds = Counter(str(getattr(b, "kind", "")).lower() for b in app.boards)
    out, seen = [], set()
    for b in app.boards:
        k = str(getattr(b, "kind", "")).lower()
        if k and k not in seen:
            seen.add(k)
            if kinds[k] > 1:
                out.append({"value": k, "label": "All " + KIND_LABELS.get(k, k.title()).lower()})
            else:                        # only one of its kind: just the board
                out.append({"value": k, "label": title(b) or KIND_LABELS.get(k, k)})
    for b in app.boards:
        k = str(getattr(b, "kind", "")).lower()
        name = str(getattr(b, "name", "") or "")
        if kinds[k] > 1 and name and name.lower() not in seen:
            seen.add(name.lower())
            out.append({"value": name.lower(), "label": title(b) or name})
    return out


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A phone that's gone to sleep or walked out of the Wi-Fi in the middle of an answer isn't a fault (a page
        waiting for news in the games room does it every time it's locked). Anything else is said, as before."""
        import sys
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def serve(app, port: int):
    def scratch_ctx():
        """A copy of the board's context to test-build boards in when settings are saved (code review,
        16 Nov 2026): building them in the live one left the running board with the saved settings'
        teams, countdowns and board list - or a rejected save's - until it next reloaded."""
        import copy
        return copy.copy(app.ctx)

    def _board_choices():
        return board_choices(app)

    cache = {"mtime": None, "cfg": {}}
    linking = {"linker": None}

    def linker():
        """Health › Premium › Unlock: one link at a time (licence.py). The code goes on the panel too."""
        from . import licence
        if linking["linker"] is None:
            linking["linker"] = licence.Linker(lambda: app.cfg,
                                               on_linked=lambda: app.send_message("Premium unlocked", 15))
        return linking["linker"]

    def premium_status() -> dict:
        from . import licence
        from .updater import pack_version
        from . import membership
        out = {"available": bool(licence.server(app.cfg)), "linked": licence.has_key(),
               "pack": pack_version(), "join": licence.JOIN_URL, "membership": membership.health()}
        if linking["linker"] is not None:
            st = linking["linker"].status()
            out.update({k: st[k] for k in ("state", "code", "url", "expires_in", "message") if k in st})
        return out
    from . import pin as pinmod
    gate = pinmod.Gate(app.ctx.data_dir)            # the optional control-page PIN (pin.py)
    guesses = pinmod.Guesses()                      # wrong codes for a game or a watch party
    from .panelcode import PanelCode
    panel_code = PanelCode(app.display)             # ...and, without one, the code on the board (panelcode.py)
    try:
        if app.ctx.party is not None:
            app.ctx.party.port = int(port)          # the address in the predictor's QR code
    except (AttributeError, TypeError, ValueError):
        pass

    def yourteams_effective(cfg: dict) -> dict:
        from .yourteams import effective
        return effective(cfg or {})

    def saved_config() -> dict:
        from .yamledit import _load
        try:
            m = os.path.getmtime(app.config_path)
            if m != cache["mtime"]:
                with open(app.config_path, encoding="utf-8") as f:
                    cache["cfg"], cache["mtime"] = _load(f) or {}, m
        except (OSError, ValueError, yaml.YAMLError):
            pass
        return cache["cfg"] if isinstance(cache["cfg"], dict) else {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype: str, cache: str = "no-store", cookie: str = ""):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", cache)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _addr(self) -> str:
            return str(self.client_address[0]) if self.client_address else "?"

        def _gate(self, path: str) -> bool:
            """With a PIN set: a remembered device, or the PIN in an X-PIN header (Shortcuts)."""
            cfg = saved_config()
            if path in pinmod.OPEN or path.startswith("/fonts/"):   # the PIN page needs the font too
                return True
            if not pinmod.enabled(cfg):
                return self._home_gate(path)
            if self._guest(path):                          # guests: the code from the panel is their pass
                return True
            if gate.valid(pinmod.cookie_value(self.headers.get("Cookie", ""))):
                return True
            sent = self.headers.get("X-PIN")
            if sent:
                ok, wait = gate.check(cfg, self._addr(), sent.strip())
                if ok:
                    return True
                self._json(429 if wait else 401, {"ok": False, "error": "wrong PIN" + (
                    " - wait %d s" % wait if wait else ""), "locked": True})
                return False
            if path.startswith("/api/") or path.endswith(".png") or path.endswith(".csv"):
                self._json(401, {"ok": False, "error": "this board has a PIN", "locked": True})
            else:
                self.send_response(302)
                self.send_header("Location", "/login?next=" + quote(path))
                self.send_header("Content-Length", "0")
                self.end_headers()
            return False

        def _guest(self, path: str) -> bool:
            """A guest's page, with the code from the panel that goes with it."""
            low, q = path.lower(), parse_qs(urlparse(self.path).query).get("code", [""])[0]
            if low.startswith("/p/") or low == "/p" or path in ("/api/party/view", "/api/party/predict"):
                return any(self._guest_code(x) for x in (path[3:].strip("/"), q, self._cookie("sb_party")))
            if low.startswith("/g/") or low == "/g" or path in ("/api/play/view", "/api/play/act", "/api/play/line",
                                                                "/api/play/teams"):
                return any(self._room_code(x) for x in (path[3:].strip("/"), q, self._cookie("sb_room")))
            return False

        def _home_gate(self, path: str) -> bool:
            """With no PIN: open at home. On somebody else's Wi-Fi (wifi.py, away) a phone needs the code off the
            panel first, whatever it's after. Not over Tailscale: only the owner's own devices are on that."""
            w = getattr(app.ctx, "wifi", None)
            if w is None or not w.away() or path in ("/api/code", "/api/code/show") or path.lower().startswith("/w/") \
                    or self._known() or self._guest(path):
                return True
            try:
                if ipaddress.ip_address(self._addr()) in TAILSCALE or ipaddress.ip_address(self._addr()).is_loopback:
                    return True
            except ValueError:
                pass
            from . import wifi_page
            wifi_page.locked(self, path)
            return False

        def _hot(self) -> bool:
            """This came in over the board's own hotspot, where there's one page and nothing else (wifi_page.py)."""
            w = getattr(app.ctx, "wifi", None)
            try:
                return w is not None and self.connection.getsockname()[0] == HOT_ADDRESS
            except OSError:
                return False

        def _known(self) -> bool:
            """This phone or computer has shown it belongs here: the PIN, or once the code off the board."""
            return pinmod.enabled(saved_config()) or gate.valid(pinmod.cookie_value(self.headers.get("Cookie", "")))

        def _here(self, what: str, body_read: bool = False) -> bool:
            """For the few things that could take the board over or give its secrets away (panelcode.py): yes from a
            known device (_gate has asked for the PIN already, when there is one), otherwise ask for the code."""
            if self._known():
                return True
            try:                              # take in what was sent, or the browser never reads the answer
                left = 0 if body_read else min(int(self.headers.get("Content-Length") or 0), 16 << 20)
                while left > 0:
                    chunk = self.rfile.read(min(1 << 16, left))
                    if not chunk:
                        break
                    left -= len(chunk)
            except (OSError, ValueError):
                pass
            text = "%s needs the code from the board, or a PIN. Open the control page and try it there." % what
            log.warning("control page: %s was asked for by a device the board doesn't know", what[:1].lower() + what[1:])
            self._json(403, {"ok": False, "code": True, "error": text, "steps": [text]})
            return False

        def _code_api(self, path: str):
            """The code on the board: put one up, or check what was typed."""
            if path == "/api/code/show":
                return self._json(200, {"ok": True, "needed": False} if self._known()
                                  else dict(panel_code.show(), needed=True))
            if self._known():
                return self._json(200, {"ok": True})
            ok, why = panel_code.check(str(self._body().get("code") or ""))
            if not ok:
                return self._json(400, {"ok": False, "error": why})
            log.info("control page: a new device typed the code from the board")
            return self._send_cookie(pinmod.set_cookie(gate.new_session()))

        def _body(self, limit: int = 4096) -> dict:
            try:
                n = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(min(n, limit)) or b"{}")
            except (ValueError, TypeError):
                return {}

        def _pin_api(self, what: str):
            """Log in, set / change / remove the PIN, or forget this device."""
            from . import settings, yamledit
            body = self._body()
            cfg = saved_config()
            addr = self._addr()
            if what == "login":
                if not pinmod.enabled(cfg):
                    return self._json(200, {"ok": True})
                ok, wait = gate.check(cfg, addr, str(body.get("pin") or ""))
                if not ok:
                    return self._json(429 if wait else 401, {"ok": False, "wait": wait,
                                                             "error": "Wait %d seconds, then try again" % wait
                                                             if wait else "That's not the PIN"})
                log.info("control page: a device logged in with the PIN")
                return self._send_cookie(pinmod.set_cookie(gate.new_session()))
            if what == "lock":
                gate.end(pinmod.cookie_value(self.headers.get("Cookie", "")))
                return self._send_cookie(pinmod.clear_cookie())
            if pinmod.enabled(cfg):            # changing or removing needs the current PIN too
                ok, wait = gate.check(cfg, addr, str(body.get("current") or ""))
                if not ok:
                    return self._json(400, {"ok": False, "error": "Wait %d seconds" % wait if wait
                                            else "The current PIN isn't right"})
            new = str(body.get("pin") or "")
            if what == "set" and not pinmod.valid_pin(new):
                return self._json(400, {"ok": False, "error": "Use 4 to 8 digits"})
            value = pinmod.hash_pin(new) if what == "set" else None
            with settings._lock:
                text = open(app.config_path, encoding="utf-8").read()
                out = yamledit.replace_top(text, "controlPin", value,
                                           "The control page's PIN, hashed (set in Setup › Advanced). "
                                           "Delete these lines to remove it.")
                if out != text:
                    settings._write(app.config_path, out)
            cache["mtime"] = None
            log.info("control page: PIN %s", "set" if value else "removed")
            if value:                          # this device stays in; every other device asks again
                token = gate.new_session()
                gate.end_all(keep=token)
                return self._send_cookie(pinmod.set_cookie(token))
            gate.end_all()
            return self._send_cookie(pinmod.clear_cookie())

        def _cookie(self, name: str) -> str:
            for part in (self.headers.get("Cookie", "") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == name:
                    return v
            return ""

        def _guest_code(self, code: str) -> bool:
            """A code from the panel: the watch party's, or a prediction-league round's."""
            pr = getattr(app.ctx, "predictions", None)
            return guesses.ok(self._addr(), code, bool(code) and (app.ctx.party.check_code(code)
                                                                  or (pr is not None and pr.check_code(code))))

        def _room_code(self, code: str) -> bool:
            """A game's code from the panel."""
            return guesses.ok(self._addr(), code, bool(code) and app.ctx.room.check_code(code))

        def _set_up(self) -> bool:
            """Setup has been finished. Until then it's open: whoever is doing it is standing at a new board, and the
            panel may not be readable yet. After that it changes the wiring, and shows where you live."""
            return saved_config().get("setupDone", True) is not False

        def _party_api(self, what: str):
            """The watch-party predictor: a guest's prediction, or the host's start / stop / show."""
            p = app.ctx.party
            body = self._body()
            try:
                if what == "predict":
                    code = str(body.get("code") or self._cookie("sb_party"))
                    if not self._guest_code(code):
                        raise ValueError("this code is for another game - scan the one on the board")
                    pr = getattr(app.ctx, "predictions", None)
                    if pr is not None and not p.check_code(code) and pr.check_code(code):   # the prediction league
                        return self._json(200, dict(pr.predict(code, body.get("name"), body.get("l"), body.get("r"),
                                                               str(body.get("device") or "")[:20]), ok=True))
                    if not p.check_code(code):
                        raise ValueError("this code is for another watch party - scan the one on the board")
                    return self._json(200, dict(p.predict(body.get("name"), body.get("l"), body.get("r"),
                                                          str(body.get("device") or "")[:20]), ok=True))
                if what == "start":
                    out = p.start(str(body.get("id") or ""), str(body.get("key") or ""))
                    app._watch_tv_games()                   # TV Sync v2: the party game is delayed and read often
                    if body.get("profile"):
                        app.set_profile("party", 6 * 3600)
                    app.show_party()
                    return self._json(200, dict(out, ok=True))
                if what == "stop":
                    p.stop()
                    return self._json(200, {"ok": True})
                if what == "show":
                    return self._json(200, {"ok": app.show_party()})
            except ValueError as e:
                return self._json(400, {"ok": False, "error": str(e)})
            return self._json(404, {"ok": False, "error": "unknown"})

        def _send_cookie(self, cookie: str):
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _premium_missing(self, path: str) -> bool:
            """A premium page or button without the pack: say so (and stop) instead of failing."""
            feat = premium_route(path)
            if feat is None or premium.installed():
                return False
            label = next((f["label"] for f in premium.FEATURES if f["key"] == feat), "That")
            text = "%s is part of Premium." % label
            from .licence import JOIN_URL
            if path.startswith("/api/"):
                self._json(404, {"ok": False, "premium": True, "error": text, "join": JOIN_URL})
            else:
                self._send(404, ("<!doctype html><meta name=viewport content='width=device-width'>"
                                 "<p style='font:16px system-ui;margin:24px'>%s "
                                 "<a href='%s' target='_blank' rel='noopener'>Join Premium on Patreon</a> "
                                 "&middot; <a href='/settings'>Back</a></p>"
                                 % (text, JOIN_URL)).encode(), "text/html; charset=utf-8")
            return True

        def _our_name(self) -> bool:
            """Refuse a request addressed to some website's name rather than the board's (see local_host)."""
            try:
                allowed = (saved_config().get("webUI") or {}).get("allowOrigins") or []
            except Exception:
                allowed = []
            host = self.headers.get("Host") or ""
            if local_host(host, allowed if isinstance(allowed, list) else []):
                return True
            log.warning("control page: a request for %s was refused (not this board's name)", host[:80])
            self._send(403, ("This board only answers to its own address, such as raspberrypi.local or its IP "
                             "address. If you reach it by another name, add that name to webUI: allowOrigins "
                             "in config.yaml.").encode(), "text/plain; charset=utf-8")
            return False

        def do_GET(self):
            path = urlparse(self.path).path
            if self._hot():
                from . import wifi_page
                if not path.startswith("/fonts/"):
                    return wifi_page.hot_get(self, app, path)
            if not self._our_name():
                return
            if not self._gate(path):
                return
            if self._premium_missing(path):
                return
            if path.lower() == "/p" or path.lower().startswith("/p/"):
                from .party_page import GUEST_PAGE
                code = path[3:].strip("/").upper()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                if code and self._guest_code(code):              # the guest pass when there's a PIN
                    self.send_header("Set-Cookie", "sb_party=%s; Max-Age=86400; Path=/; HttpOnly; SameSite=Lax" % code)
                body = GUEST_PAGE.encode()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.lower() == "/g" or path.lower().startswith("/g/"):
                from .play_page import GUEST_PAGE as ROOM_GUEST        # scanned off the board: the games room
                code = path[3:].strip("/").upper()
                body = ROOM_GUEST.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                if self._room_code(code):
                    self.send_header("Set-Cookie", "sb_room=%s; Max-Age=43200; Path=/; HttpOnly; SameSite=Lax" % code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path in ("/api/play", "/api/play/view", "/api/play/line", "/api/play/teams"):
                return play_get(self, path)
            if path == "/api/party/view":
                code = parse_qs(urlparse(self.path).query).get("code", [""])[0] or self._cookie("sb_party")
                pr = getattr(app.ctx, "predictions", None)
                if pr is not None and not app.ctx.party.check_code(code) and pr.check_code(code):
                    return self._json(200, pr.view(code))          # a prediction-league round
                return self._json(200, app.ctx.party.info())
            if path == "/api/party":
                return self._json(200, app.ctx.party.info(host=True))
            if path == "/api/party/games":
                return self._json(200, app.ctx.party.choices())
            if path == "/login" and not pinmod.enabled(saved_config()):       # away from home, with no PIN (wifi.py)
                from .wifi_page import AWAY_PAGE
                self._send(200, AWAY_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/login":
                from .web_pages import LOGIN_PAGE
                self._send(200, LOGIN_PAGE.encode(), "text/html; charset=utf-8")
            elif path.lower().startswith("/w/"):            # scanned off the panel, beside the board's new address
                w, code = getattr(app.ctx, "wifi", None), path[3:].strip("/")
                self.send_response(302)
                if not pinmod.enabled(saved_config()) and w is not None and guesses.ok(self._addr(), code, w.pass_ok(code)):
                    log.info("control page: a phone scanned the board's new address")
                    self.send_header("Set-Cookie", pinmod.set_cookie(gate.new_session()))
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path in ("/wifi", "/api/wifi"):            # Setup › Wi-Fi (W165)
                from . import wifi_page
                wifi_page.get(self, app, path)
            elif path == "/api/code":
                self._json(200, {"needed": not self._known()})
            elif path == "/api/pin":
                self._json(200, {"set": pinmod.enabled(saved_config()), "devices": gate.count()})
            elif path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
                if hasattr(app, "opened"):
                    app.opened()                       # while you slept (W80): you're up
            elif path == "/frame.png" and parse_qs(urlparse(self.path).query).get("native"):
                # Home's panel view: the frame at its own size (128x32 is about 600 bytes), drawn as dots on the
                # phone. ?since=N answers 204 when nothing new has been shown since frame N.
                q = parse_qs(urlparse(self.path).query)
                no = getattr(app.display, "frame_no", 0)
                if q.get("since", [""])[0] == str(no):
                    self.send_response(204)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Frame", str(no))
                    self.end_headers()
                    return
                img = getattr(app.display, "full_frame", None)
                img = app.display.last_frame if img is None else img
                buf = io.BytesIO()
                img.convert("RGB").save(buf, "PNG")
                body = buf.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame", str(no))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            elif path == "/api/teams/find":                 # Setup › Teams: every team of the name, by sport
                from . import teamfinder
                from .espn import SPORT_WORD
                q = parse_qs(urlparse(self.path).query).get("q", [""])[0][:80]
                hits = teamfinder.find_all(app.ctx, q)
                self._json(200, {"teams": [{"name": h["team"].name, "sport": h["sport"],
                                            "label": "%s (%s)" % (h["team"].name, SPORT_WORD.get(h["sport"], h["sport"])),
                                            "role": "national" if h["national"] else "club", "league": h["league"]}
                                           for h in hits]})
                return
            elif path == "/api/teamcrest.png":
                from . import home
                qq = parse_qs(urlparse(self.path).query)
                k = qq.get("k", [""])[0]
                try:
                    if not k and qq.get("name"):            # one of your teams, by the name you gave it
                        k = home.crest_for_name(app, qq["name"][0][:80], qq.get("sport", [""])[0][:20]) or ""
                    if qq.get("league"):                     # a competition's logo, for Setup's board list
                        body = home.league_crest_png(app, qq["league"][0][:40])
                    else:
                        body = home.crest_png(app, k) if k else None
                except Exception as e:
                    log.warning("team crest %s: %s", k, e)
                    body = None
                if body is None:
                    return self._send(404, b"no crest", "text/plain")
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            elif path == "/welcome":
                from .welcome_page import WELCOME_PAGE
                self._send(200, WELCOME_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/welcome":
                from . import welcome
                self._json(200, welcome.summary(app, saved_config()))
            elif path == "/api/week":
                from . import home
                self._json(200, home.week(app))
            elif path == "/api/home":
                from . import home
                self._json(200, home.info(app))
            elif path == "/frame.png":
                img = getattr(app.display, "full_frame", None)          # the whole panel, companions too
                img = app.display.last_frame if img is None else img
                scale = max(1, 960 // max(1, img.width))
                big = img.resize((img.width * scale, img.height * scale), 0)  # 0 = nearest
                buf = io.BytesIO()
                big.save(buf, "PNG")
                self._send(200, buf.getvalue(), "image/png")
            elif path == "/manifest.webmanifest":
                self._send(200, MANIFEST.encode(), "application/manifest+json")
            elif path in ("/icon-192.png", "/icon-512.png", "/apple-touch-icon.png", "/favicon.ico"):
                name = "icon-192.png" if path == "/favicon.ico" else path.lstrip("/")
                try:
                    with open(os.path.join(STATIC, name), "rb") as f:
                        self._send(200, f.read(), "image/png")
                except OSError:
                    self._send(404, b"not found", "text/plain")
            elif path.startswith("/fonts/"):                  # Plus Jakarta Sans, self-hosted, and its licence
                name = path[len("/fonts/"):]
                kind = "font/woff2" if name in FONT_FILES else "text/plain; charset=utf-8" if name == "OFL-PlusJakartaSans.txt" else None
                try:
                    if kind is None:
                        raise OSError
                    with open(os.path.join(STATIC, "fonts", name), "rb") as f:
                        self._send(200, f.read(), kind, "public, max-age=31536000, immutable" if kind == "font/woff2" else "no-store")
                except OSError:
                    self._send(404, b"not found", "text/plain")
            elif path == "/update":
                # Update moved inside Health (step 4); old links and bookmarks land on its Updates card
                self.send_response(302)
                self.send_header("Location", "/health#update")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            elif path == "/api/update/progress":
                self._json(200, {"busy": UPDATING["busy"], "steps": list(UPDATING["steps"])})
            elif path == "/api/update/check":
                from . import release                 # only when asked: GitHub allows 60 checks an hour
                try:
                    info = release.check(app.cfg)
                    out = dict({k: v for k, v in info.items() if k != "release"}, ok=True, text=release.summary(info))
                    from .updater import pack_version
                    if pack_version() is not None:                 # the premium pack, when it's installed
                        try:
                            pi = release.check(app.cfg, pack=True,
                                               board_version=info["latest"] if info["newer"] else None)
                            out["pack"] = {"latest": pi["latest"], "installed": pi["installed"], "newer": pi["newer"],
                                           "text": release.summary(pi), "notes": pi["notes"]}
                            out["newer"] = out["newer"] or pi["newer"]
                            out["text"] += " " + release.summary(pi)
                        except release.ReleaseError as e:
                            out["pack"] = {"newer": False, "text": "Premium pack: %s" % e}
                    self._json(200, out)
                except release.ReleaseError as e:
                    self._json(200, {"ok": False, "error": str(e)})
                except Exception as e:
                    log.warning("update check: %s", e)
                    self._json(200, {"ok": False, "error": "Couldn't check for updates."})
            elif path == "/api/premium":
                self._json(200, premium_status())
            elif path == "/api/premium/qr.png":
                st = linker().status()
                if st.get("state") != "waiting":
                    return self._send(404, b"no code", "text/plain")
                from . import qr
                from .design import ident
                buf = io.BytesIO()
                qr.image(str(st.get("url_complete") or st.get("url")), scale=6, quiet=3,
                         lit=ident("QR_PAGE")).save(buf, "PNG")
                self._send(200, buf.getvalue(), "image/png")
            elif path == "/api/support":
                from . import support                  # Health › Get support info (personal details out)
                self._json(200, {"ok": True, "text": support.text(app)})
                return
            elif path == "/log.txt":
                from . import health
                from . import support               # personal details out, as in the support report (13 Dec 2026)
                lines = ["%s %-7s %s: %s" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), lv, n, m)
                         for t, lv, n, m in list(health.BUFFER.lines)]
                body = ("Scoreboard %s - the most recent log lines\n\n" % version()
                        + support.scrub("\n".join(lines) + "\n", support._personal(app))).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="scoreboard-log.txt"')
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            elif path == "/health":
                self._send(200, HEALTH_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/health":
                from . import health, updater
                rep = health.report(app)
                rep["backups"] = updater.backups()
                self._json(200, rep)
            elif path == "/SETUP":                      # the set-up card's QR code (capitals keep it small)
                self.send_response(302)
                self.send_header("Location", "/setup")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path == "/setup":
                from .setup_page import SETUP_PAGE
                self._send(200, SETUP_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/setup" and self._set_up() and not self._known():
                self._json(403, {"ok": False, "code": True, "error": "Running Setup again needs the code from the board"})
            elif path in ("/api/setup", "/api/setup/teams", "/api/setup/places"):
                from . import setup
                q = parse_qs(urlparse(self.path).query)
                try:
                    if path == "/api/setup":
                        self._json(200, setup.state(app))
                    elif path == "/api/setup/teams":
                        self._json(200, setup.team_list(app, q.get("league", [""])[0]))
                    else:
                        self._json(200, setup.places(app, q.get("q", [""])[0]))
                except Exception as e:
                    log.warning("setup: %s", e)
                    self._json(200, [] if path != "/api/setup" else {"error": str(e)})
            elif path == "/gallery":
                from .web_pages import GALLERY_PAGE
                self._send(200, GALLERY_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/gallery":
                from .settings import board_title
                order = ["%s|%s" % (b.kind, board_title(b.cfg)) for b in app.boards]
                self._json(200, app.gallery.listing(order))
            elif path == "/api/gallery.png":
                q = parse_qs(urlparse(self.path).query)
                try:
                    scale = max(1, min(8, int(q.get("s", ["4"])[0] or 4)))     # s=1: the frame at the panel's own size
                    body = app.gallery.png(q.get("key", [""])[0], int(q.get("k", ["0"])[0] or 0), scale)
                    self._send(200, body, "image/png")
                except (KeyError, ValueError):
                    self._send(404, b"not shown yet", "text/plain")
            elif path in ("/guide", "/guide/download"):
                from . import guide
                if path == "/guide":
                    self._send(200, guide.page().encode(), "text/html; charset=utf-8")
                else:
                    body = guide.page(standalone=True).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="scoreboard-guide.html"')
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
            elif path == "/almanac":
                from .almanac_page import ALMANAC_PAGE
                self._send(200, ALMANAC_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/profiles":
                # Profiles became Modes, a group of Setup (step 3); old bookmarks and links land there
                self.send_response(302)
                self.send_header("Location", "/settings#modes")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            elif path == "/api/profiles":
                from . import profiles as pmod
                with open(app.config_path, encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                d = pmod.editable(cfg.get("profiles"))
                d["choices"] = _board_choices()
                self._json(200, d)
            elif path == "/collection":                     # stickers, the scrapbook, your year (W89-W91)
                from .collection_page import COLLECTION_PAGE
                self._send(200, COLLECTION_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/collection":
                from . import collection_page
                q = parse_qs(urlparse(self.path).query)
                self._json(200, collection_page.info(app, q.get("team", [""])[0], q.get("season", [""])[0]))
            elif path == "/games":                          # how you saw each game, and your tickets (W25, W26)
                from .games_page import GAMES_PAGE
                self._send(200, GAMES_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/games":
                from . import games_page
                self._json(200, games_page.info(app, parse_qs(urlparse(self.path).query).get("team", [""])[0]))
            elif path == "/whatif":                         # tap the results you'd like (W126)
                from .whatif_page import WHATIF_PAGE
                self._send(200, WHATIF_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/whatif":
                from . import whatif
                q = parse_qs(urlparse(self.path).query)
                self._json(200, whatif.state(app.ctx, q.get("key", [""])[0], q.get("team", [""])[0]))
            elif path in ("/clip.gif", "/clip.png", "/year.png"):
                self._collection_file(path, parse_qs(urlparse(self.path).query))
            elif path == "/api/reels":                      # the season reels (reel.py)
                self._json(200, {"reels": app.ctx.reels.info()})
            elif path == "/reel.gif":
                u = app.ctx.reels.find(parse_qs(urlparse(self.path).query).get("key", [""])[0])
                if u is None:
                    return self._send(404, b"no such reel", "text/plain")
                from . import reel
                body = reel.gif(app.ctx, u)
                name = "".join(ch if ch.isalnum() else "-" for ch in "%s-%s" % (u["team"], u["title"])).strip("-")
                self.send_response(200)
                self.send_header("Content-Type", "image/gif")
                self.send_header("Content-Disposition", 'attachment; filename="reel-%s.gif"' % name.lower())
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/almanac":
                info = app.ctx.almanac.info()
                info["memories_total"] = len(app.ctx.almanac.memories())
                if "brief" in parse_qs(urlparse(self.path).query):
                    info.pop("memories", None)           # Home's one-line summary
                self._json(200, info)
            elif path == "/api/whileout":                   # Setup › Phones (audit P2.3)
                from .qr import lan_address
                info = app.ctx.whileout.info()
                port = int((app.cfg.get("webUI") or {}).get("port", 8080))
                info["address"] = "http://%s%s" % (getattr(app.ctx.party, "address", "") or lan_address(),
                                                   "" if port == 80 else ":%d" % port)
                info["pin"] = pinmod.enabled(app.cfg)
                self._json(200, info)
            elif path == "/api/flight":
                fl = app.ctx.flight
                tz = app.ctx.clock.tz
                q = parse_qs(urlparse(self.path).query)
                days = fl.days(tz)
                day = q.get("day", [""])[0] or app.ctx.clock.now().date().isoformat()
                try:
                    summ = fl.summary(day, tz)
                except ValueError:
                    summ = fl.summary(app.ctx.clock.now().date().isoformat(), tz)
                self._json(200, {"enabled": fl.enabled, "days": days, "summary": summ, "keep": fl.keep_days})
            elif path == "/api/recorder":
                self._json(200, app.ctx.recorder.info())
            elif path.startswith("/recordings/"):
                p = app.ctx.recorder.path_of(path[len("/recordings/"):])
                if p is None:
                    self._send(404, b"no such recording", "text/plain")
                else:
                    with open(p, "rb") as f:
                        body = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/gzip")
                    self.send_header("Content-Disposition", 'attachment; filename="%s"' % os.path.basename(p))
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
            elif path == "/flight.csv":
                q = parse_qs(urlparse(self.path).query)
                try:
                    n = max(1, min(60, int(q.get("days", ["7"])[0])))
                except ValueError:
                    n = 7
                body = app.ctx.flight.csv(n, app.ctx.clock.tz).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="scoreboard-flight-log.csv"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/longrun.csv":
                from .longrun import LongRun
                lr = getattr(app, "longrun", None) or LongRun(app, app.ctx.data_dir)
                body = lr.csv().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="scoreboard-72-hour-run.csv"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/backup.zip" and not self._known():   # (a link followed by hand: the page asks for the code)
                self.send_response(302)
                self.send_header("Location", "/health#backup")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path == "/backup.zip":                     # Backup and restore (backup.py)
                from . import backup
                from .version import ROOT as _root, version as _ver
                body = backup.make(_root, app.config_path, app.ctx.data_dir, _ver())
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="scoreboard-backup-%s.zip"'
                                 % time.strftime("%Y-%m-%d"))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/almanac.csv":
                body = app.ctx.almanac.export_csv().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="almanac.csv"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/settings":
                from .settings_page import SETTINGS_PAGE
                self._send(200, SETTINGS_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/settings":
                from . import settings, showme
                with open(app.config_path, encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                live = {"panel": (app.display.width, app.display.height), "profiles": app.ctx.profiles.info(),
                        "tvsync": app.ctx.tvsync.info(), "pin": pinmod.enabled(cfg),
                        "phones": app.ctx.whileout.info().get("phones") if app.ctx.whileout else [],
                        "premium": premium.info(), "samples": showme.keys(app)}
                darts = getattr(app.ctx, "prodarts", None)
                if darts is not None:
                    live["said"] = {"proDarts.key": darts.info().get("say", "")}
                out = settings.describe(cfg, live)
                self._json(200, out if self._known() else settings.hide_private(out))
            elif path == "/api/search":
                from . import search
                self._json(200, search.index(app, saved_config()))
            elif path == "/api/whatsnew":
                from . import whatsnew
                self._json(200, whatsnew.state(app.ctx.data_dir))
            elif path == "/api/boards/catalogue":
                from . import boardlist
                with open(app.config_path, encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                self._json(200, boardlist.catalogue(cfg))
            elif path == "/api/status":
                from .settings import board_title
                what, board = app._now
                saved = saved_config()            # as saved, before the board picks it up
                body = json.dumps({"current": app.current, "screen": app.screen_on(),
                                   "brightness": app.display.brightness,
                                   "boards": app.board_list(), "hold": app.hold_info(),
                                   "spoiler": app.spoiler_info(),
                                   "scene": app.quiet.info()["picked"] if getattr(app, "quiet", None) is not None else "",
                                   "oncall": app.ctx.oncall.info() if getattr(app.ctx, "oncall", None) is not None else None,
                                   "tvsync": app.ctx.tvsync.info(),
                                   "profiles": app.ctx.profiles.info(),
                                   "recording": app.ctx.recording.info(),
                                   "recordable": app.recordable(),
                                   "premium": premium.installed(),
                                   # your teams, from the Your teams list (P1.3) or the old setting
                                   "favs": [str(t) for t in ((yourteams_effective(saved).get("sportsDefaults") or {})
                                                             .get("favoriteTeams") or [])],
                                   "setup": saved.get("setupDone", True) is not False,
                                   # Home's request model: what's on changed (Next, Show now), a message waiting
                                   "now_seq": getattr(app, "now_seq", 0), "now_since": getattr(app, "now_since", None),
                                   "message_waiting": bool(getattr(app, "_message", None)),
                                   "showing_me": app.showing_me,        # a Show me (or the tour) on the panel now
                                   "frame": getattr(app.display, "frame_no", 0), "version": version(), "time": time.time(),
                                   "health": health_lamp(app),
                                   "now_title": board_title(board.cfg) if what == "board" and board else
                                   str(app.current).capitalize() if what == "room" else ""})
                self._send(200, body.encode(), "application/json")
            elif path == "/crests":
                self._send(200, CRESTS_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/colours":
                self._send(200, COLOURS_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/show":                           # How much of a show (once Premium unlocks; Home's card)
                from .show_page import SHOW_PAGE
                self._send(200, SHOW_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/showlevel":
                from . import showlevel
                self._json(200, dict(showlevel.state(saved_config(), app.ctx.data_dir), showing=app.showing_me))
            elif path == "/api/showlevel/picture.png":
                from . import showme
                lv = parse_qs(urlparse(self.path).query).get("level", ["recommended"])[0]
                if lv not in showme.LEVEL_PICTURE or not premium.installed():
                    self._send(404, b"no picture", "text/plain")
                else:
                    self._send(200, showme.level_picture(app, lv), "image/png", "private, max-age=3600")
            elif path == "/oncall":                         # Home › On a call (W61)
                from .oncall_page import ONCALL_PAGE
                self._send(200, ONCALL_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/oncall":
                self._json(200, dict(app.ctx.oncall.info(), ok=True))
            elif path == "/scenes":                         # Home › Scenes (W50)
                from .scenes_page import SCENES_PAGE
                self._send(200, SCENES_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/scenes":
                self._json(200, dict(app.quiet.info(), ok=True))
            elif path.startswith("/api/scenes/") and path.endswith(".png"):
                from .quiet import still_picture
                pic = still_picture(app, path[len("/api/scenes/"):-4])
                self._send(200, pic, "image/png", "private, max-age=3600") if pic else self._send(404, b"no picture", "text/plain")
            elif path == "/bins":                           # Home › Bins (W59)
                from .bins_page import BINS_PAGE
                self._send(200, BINS_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/bins":
                self._json(200, bins_reply())
            elif path == "/play":                           # Home › Games (the games room)
                from .play_page import PLAY_PAGE
                self._send(200, PLAY_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/quiz":                           # Home › Games › Quiz night (W44)
                from .quiz_page import QUIZ_PAGE
                self._send(200, QUIZ_PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/quiz":
                self._json(200, {"ok": True, "quiz": app.ctx.quiz.state()})
            elif path == "/api/kits":
                from .colours import settings_from
                cal = settings_from(app.cfg.get("display") or {})
                from . import premium as _pk
                self._json(200, {"calibration": cal, "kits": app.ctx.kits.listing(),
                                 "shirts": _pk.module("kits") is not None})
            elif path == "/api/logos":
                from . import logo_manager
                self._json(200, {"leagues": logo_manager.league_list(app)})
            elif path == "/api/logo.png":
                from . import crest_tools, logo_manager
                q = parse_qs(urlparse(self.path).query)
                try:
                    img = logo_manager.league_image(app, q.get("k", [""])[0])
                    self._send(200, crest_tools.led_png(img, 60, 30, 5), "image/png")
                except Exception as e:
                    self._json(400, {"ok": False, "error": str(e)})
            elif path == "/api/crests":
                from . import crest_tools
                self._json(200, crest_tools.crest_list(app))
            elif path in ("/api/crest", "/api/crest.png"):
                from . import crest_tools
                q = parse_qs(urlparse(self.path).query)
                k, s = q.get("k", [""])[0], q.get("s", ["30x30"])[0]
                try:
                    if path == "/api/crest":
                        self._json(200, crest_tools.pixels(app, k, s, q.get("from", ["yours"])[0]))
                    else:
                        try:
                            body = crest_tools.picture(app, k, s, q.get("m", ["crisp"])[0])
                        except Exception as e:      # an empty grid rather than a broken picture
                            log.warning("crest picture %s: %s", k, e)
                            w, h = crest_tools.SIZES.get(s, (30, 30))
                            return self._send(200, crest_tools.led_png(None, w, h), "image/png")
                        # the address carries the crest's version (v=), so the browser can keep it
                        cache = "public, max-age=31536000, immutable" if q.get("v") else "no-store"
                        self._send(200, body, "image/png", cache)
                except Exception as e:
                    self._json(400, {"ok": False, "error": str(e)})
            else:
                self._send(404, b"not found", "text/plain")

        def _save_profiles(self):
            from . import profiles as pmod, settings as smod, yamledit
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(min(n, 65536)) or b"{}")
                value = pmod.to_config(body)
                with smod._lock:
                    text = open(app.config_path, encoding="utf-8").read()
                    new = yamledit.replace_top(text, "profiles", value or None,
                                               "Modes - edited in Setup › Modes on the control page")
                    yaml.safe_load(new)
                    if new != text:
                        smod._write(app.config_path, new)
            except (ValueError, TypeError, yaml.YAMLError) as e:
                return self._json(400, {"ok": False, "error": str(e)})
            return self._json(200, {"ok": True})

        def _collection_file(self, path, q):
            """A celebration as a GIF or a still, or your year as a picture (scrapbook.py, wrapped.py)."""
            if app.ctx.spoiler():
                return self._send(404, b"spoiler mode is on", "text/plain")
            if path == "/year.png":
                from . import wrapped
                w = wrapped.find(app.ctx, q.get("key", [""])[0])
                body, kind, name = (wrapped.card(w) if w else None), "image/png", "my-year-in-sport.png"
            else:
                mid = q.get("id", [""])[0]
                gif = path == "/clip.gif"
                body = app.ctx.scrapbook.gif(mid) if gif else app.ctx.scrapbook.thumb(mid)
                kind, name = ("image/gif" if gif else "image/png"), "scoreboard-%s%s" % (
                    "".join(ch for ch in mid if ch.isalnum() or ch == "-")[:40], path[-4:])
            if body is None:
                return self._send(404, b"not in the collection", "text/plain")
            self.send_response(200)
            self.send_header("Content-Type", kind)
            if "save" in q:
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % name)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _collection(self, path, q):
            book = app.ctx.scrapbook
            if path == "/api/collection/remove":
                ok = book.remove(q.get("id", [""])[0])
                return self._send(200 if ok else 404, b"removed" if ok else b"not in the scrapbook", "text/plain")
            if path == "/api/collection/play" and "key" in q:
                from . import wrapped
                from .boards.sports import _Chain
                w = wrapped.find(app.ctx, q["key"][0])
                sc = wrapped.scenes(w, app.display.width, app.display.height) if w else []
                if sc:
                    app.show_scene(_Chain(sc), "your year in sport", "yearly")
                return self._send(200 if sc else 404, b"playing" if sc else b"nothing to play", "text/plain")
            if path == "/api/collection/play":
                from .bins import Frames
                fr = book.frames(q.get("id", [""])[0])
                if fr and fr[0][0].size == (app.display.width, app.display.height):
                    app.show_scene(Frames(fr), "from the scrapbook", "scrapbook")
                    return self._send(200, b"playing", "text/plain")
                return self._send(404, b"not in the scrapbook", "text/plain")
            return self._send(404, b"not found", "text/plain")

        def _almanac(self, path, q):
            al = app.ctx.almanac
            n = int(self.headers.get("Content-Length") or 0)
            if path == "/api/almanac/import":
                if n > 4 << 20:
                    return self._json(413, {"memories": 0, "results": 0, "errors": ["that file is over 4 MB"]})
                text = self.rfile.read(n).decode("utf-8-sig", errors="replace")
                return self._json(200, al.import_csv(text))
            if path == "/api/almanac/memory":
                try:
                    b = json.loads(self.rfile.read(min(n, 4096)) or b"{}")
                except ValueError:
                    return self._send(400, b"bad memory", "text/plain")
                ok = al.add_memory(str(b.get("date", "")), str(b.get("team", "")).strip(),
                                   str(b.get("note", "")).strip().upper(), str(b.get("opponent", "")).strip(),
                                   b.get("for"), b.get("against"))
                return self._send(200 if ok else 400, b"added" if ok else b"needs a date, team and note", "text/plain")
            if path == "/api/almanac/forget":
                ok = al.delete_memory(q.get("id", [""])[0])
                return self._send(200 if ok else 404, b"removed" if ok else b"no such memory", "text/plain")
            if path == "/api/almanac/reel":                  # Play the reel
                u = app.ctx.reels.find(q.get("key", [""])[0])
                if u is None:
                    return self._send(404, b"no such reel", "text/plain")
                from . import reel
                from .boards.sports import _Chain
                app.show_scene(_Chain(reel.scenes(app.ctx, u, app.display.width, app.display.height)),
                               "season reel")
                return self._send(200, b"playing", "text/plain")
            if path == "/api/almanac/show":
                key = q.get("key", [""])[0]
                m = next((m for m in al.today() if m.key == key), None)
                if m is None:
                    return self._send(404, b"not today", "text/plain")
                from .almanac import almanac_scenes
                from .boards.sports import _Chain
                app.show_scene(_Chain(almanac_scenes(m, app.display.width, app.display.height, 8.0)), "almanac")
                return self._send(200, b"showing", "text/plain")
            return self._send(404, b"no such thing", "text/plain")

        def _json(self, code, obj, cookie: str = ""):
            self._send(code, json.dumps(obj).encode(), "application/json", cookie=cookie)

        def _same_site(self) -> bool:
            """Only the control page itself (or a Shortcut, which sends no Origin) may change anything.

            A browser adds an Origin header to every request a page makes to a different site. Without
            this check, any web page open on a phone or laptop in the house could quietly press the
            board's buttons - including sending it an "update" to install (code review, 16 Nov 2026).
            Behind a proxy that changes the address, list the address you use in config.yaml:
            webUI: {allowOrigins: [scoreboard.example.com]}"""
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            host = (self.headers.get("Host") or "").strip().lower()
            try:
                there = (urlparse(origin.strip()).netloc or "").lower()
            except ValueError:
                there = ""
            if there and there == host:
                return True
            try:
                allowed = [str(x).strip().lower() for x in ((saved_config().get("webUI") or {}).get("allowOrigins") or [])]
            except Exception:
                allowed = []
            if there and (there in allowed or there.split(":")[0] in allowed):
                return True
            log.warning("control page: a request from another site was refused (%s -> %s %s)",
                        origin[:80], host[:80], urlparse(self.path).path[:60])
            self._json(403, {"ok": False, "error": "that came from another site, so the board ignored it"})
            return False

        def do_POST(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if not self._our_name() or not self._same_site():
                return
            if self._hot():
                from . import wifi_page
                return wifi_page.hot_post(self, app, u.path)
            if not self._gate(u.path):
                return
            if self._premium_missing(u.path):
                return
            if u.path in ("/api/code", "/api/code/show"):
                return self._code_api(u.path)
            if u.path in NEEDS_CODE and not self._here(NEEDS_CODE[u.path]):
                return
            if u.path in ("/api/login", "/api/pin/set", "/api/pin/remove", "/api/pin/lock"):
                return self._pin_api(u.path.rsplit("/", 1)[1])
            if u.path.startswith("/api/party/"):
                return self._party_api(u.path.rsplit("/", 1)[1])
            if u.path == "/api/settings":
                return self._save_setting()
            if u.path == "/api/whatsnew/seen":
                from . import whatsnew
                whatsnew.mark_seen(app.ctx.data_dir)
                return self._json(200, {"ok": True})
            if u.path == "/api/settings/move":
                return self._move_board()
            if u.path in ("/api/boards/add", "/api/boards/duplicate", "/api/boards/remove", "/api/boards/undo"):
                return self._board_list(u.path.rsplit("/", 1)[1])
            if u.path == "/api/setup":
                if self._set_up() and not self._here("Running Setup again"):
                    return
                return save_setup(self)
            if u.path == "/api/update":
                return self._update()
            if u.path == "/api/update/github":
                return self._github_update()
            if u.path == "/api/backup/restore":
                return self._restore_backup()
            if u.path == "/api/update/restore":
                from . import health, updater
                ok, steps = updater.restore_previous()
                self._json(200, {"ok": ok, "steps": steps})
                if ok:
                    health.note_restart("previous version restored from Health")
                    updater.restart(app)
                return
            if u.path in ("/api/restart", "/api/reboot"):
                from . import health, updater
                reboot = u.path == "/api/reboot"
                health.note_restart("%s from the Health page" % ("Pi restarted" if reboot else "restarted"))
                self._send(200, b"ok", "text/plain")
                updater.restart(app, reboot=reboot)
                return
            if u.path in ("/api/hello", "/api/bye", "/api/whileout/test"):    # While You Were Out (P2.3)
                who = q.get("who", ["phone"])[0]
                try:
                    if u.path == "/api/bye":
                        r = app.bye(who)
                    else:
                        r = app.hello(who, test=u.path.endswith("/test"))
                except ValueError as e:
                    return self._json(400, {"ok": False, "error": str(e)})
                return self._json(200, r)
            if u.path == "/api/premium/remind":
                from . import membership
                membership.set_less(q.get("less", ["0"])[0] in ("1", "true", "on"))
                return self._json(200, dict(premium_status(), ok=True))
            if u.path in ("/api/premium/link", "/api/premium/cancel", "/api/premium/unlink"):
                from . import licence
                if u.path.endswith("/link") and licence.has_key() and not self._here("Linking Premium again"):
                    return
                try:
                    if u.path.endswith("/link"):
                        st = linker().start()
                        app.send_message("Premium code %s" % st["code"], 900)
                    elif u.path.endswith("/cancel"):
                        linker().cancel()
                        m = getattr(app, "_message", None)
                        if m and str(m[0]).startswith("Premium code"):
                            app._message = None              # (if it's still waiting to go on)
                    else:
                        licence.unlink(app.cfg)
                        log.info("premium: this board was unlinked from Health")
                except licence.LicenceError as e:
                    return self._json(200, dict(premium_status(), ok=False, error=str(e)))
                return self._json(200, dict(premium_status(), ok=True))
            if u.path == "/api/message":
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(min(n, 4096)) or b"{}")
                    app.send_message(str(body.get("text", "")), float(body.get("seconds") or 0))
                except (ValueError, TypeError):
                    return self._send(400, b"bad message", "text/plain")
                return self._send(200, b"ok", "text/plain")
            if u.path.startswith("/api/crest"):
                return self._crest(u.path)
            if u.path.startswith("/api/logo/"):
                return self._logo(u.path, q)
            if u.path == "/api/smoothness/test":
                from .colours import smoothness_scene
                app.show_scene(smoothness_scene(app.display.width, app.display.height, 30.0))
                return self._send(200, b"ok", "text/plain")
            if u.path == "/api/transitions/test":            # audit P0.6: 20 sweeps, every frame timed
                from .testcards import transition_test_scene
                app.show_scene(transition_test_scene(app), "transition test")
                return self._send(200, b"ok", "text/plain")
            if u.path.startswith("/api/wifi/"):
                from . import wifi_page
                return wifi_page.post(self, app, u.path)
            if u.path in ("/api/oncall", "/api/oncall/settings"):
                return oncall_post(self, u.path, q)
            if u.path in ("/api/scenes", "/api/scenes/settings"):
                return scenes_post(self, u.path, q)
            if u.path in ("/api/bins", "/api/bins/out"):
                return bins_post(self, u.path)
            if u.path == "/api/quiz":
                return quiz_post(self)
            if u.path in ("/api/play", "/api/play/act"):
                return play_post(self, u.path)
            if u.path == "/api/kicks":                       # the kicking competition, tapped on Home (W83)
                return self._json(200, app.kick(q.get("side", [""])[0], q.get("made", ["0"])[0] == "1", "undo" in q))
            if u.path == "/api/matchday":                    # a chapter of match day, or the highlights, now (Home)
                if not app.show_match_day(q.get("show", [""])[0]):
                    return self._send(400, b"Nothing to show for that yet", "text/plain")
                return self._send(200, b"ok", "text/plain")
            if u.path in ("/api/showlevel", "/api/tour", "/api/showme"):
                return show_post(self, u.path.rsplit("/", 1)[1])
            if u.path == "/api/showcase":                    # W163: the one-minute reel (Home › More)
                return showcase_post(self)
            if u.path in ("/api/calibration", "/api/colours/test", "/api/kits", "/api/kits/preview", "/api/testcard"):
                return self._colours(u.path)
            if u.path == "/api/show":
                i = app.find_board(q.get("name", [""])[0]) if "name" in q else None
                if i is None and "index" in q:
                    try:
                        i = int(q["index"][0])
                    except ValueError:
                        i = None
                if i is None or not app.show_now(i):
                    return self._send(404, b"no board by that name", "text/plain")
                return self._send(200, ("showing " + app.boards[i].name).encode(), "text/plain")
            if u.path == "/api/profile":
                name = q.get("name", ["normal"])[0]
                try:
                    hours = float(q.get("hours", [""])[0] or 0)
                except ValueError:
                    hours = 0.0
                if not app.set_profile(name, hours * 3600):
                    return self._send(404, b"no profile by that name", "text/plain")
                return self._send(200, ("profile: " + app.ctx.profiles.info()["name"]).encode(), "text/plain")
            if u.path == "/api/recording":
                gid = q.get("game", [""])[0]
                if not gid:
                    return self._send(400, b"which game?", "text/plain")
                app.ctx.recording.record(gid, q.get("name", [""])[0], q.get("key", [""])[0])
                from . import home as _home
                _home.clear_cache()
                app.ctx.celebrations.clear()
                return self._send(200, b"recording", "text/plain")
            if u.path == "/api/watched":
                gid = q.get("game", [""])[0]
                if not gid and app.ctx.recording.games:      # Shortcut without a game: the oldest one
                    gid = app.ctx.recording.info()[0]["id"]
                ok = app.ctx.recording.watched(gid)
                if ok and app.ctx.seen is not None:
                    app.ctx.seen.watched(gid)                 # how you saw it (W25)
                from . import home as _home
                _home.clear_cache()
                return self._send(200 if ok else 404, b"watched" if ok else b"not recorded", "text/plain")
            if u.path == "/api/profiles":
                return self._save_profiles()
            if u.path.startswith("/api/games/"):                 # how you saw it, old games, "I'm going"
                from . import games_page
                from . import home as _home
                try:
                    code, ans = games_page.act(app, u.path.rsplit("/", 1)[1], self._body())
                except (TypeError, ValueError):
                    code, ans = 400, {"ok": False, "error": "That didn't make sense"}
                _home.clear_cache()
                return self._json(code, ans)
            if u.path in ("/api/whatif", "/api/whatif/play"):
                from . import whatif
                b = self._body(65536)
                key, team = str(b.get("key") or ""), str(b.get("team") or "")
                if u.path == "/api/whatif":
                    return self._json(200, whatif.state(app.ctx, key, team, b.get("picks") or {}))
                wrong = whatif.play(app, key, team, b.get("picks") or {})
                return self._json(409 if wrong else 200, {"ok": not wrong, "error": wrong})
            if u.path.startswith("/api/collection/"):
                return self._collection(u.path, q)
            if u.path.startswith("/api/almanac/"):
                return self._almanac(u.path, q)
            if u.path == "/api/recorder":
                try:
                    hours = float(q.get("hours", ["3"])[0])
                except ValueError:
                    return self._send(400, b"hours should be a number", "text/plain")
                wide = None
                if q.get("us", ["0"])[0] == "1":       # US sports: every live game, read closely
                    US_SPORTS = ("football", "basketball", "hockey", "baseball")
                    wide = [b.lg for b in app.boards if getattr(b, "kind", "") == "league" and getattr(b, "enabled", True)
                            and getattr(getattr(b, "lg", None), "sport", "") in US_SPORTS]
                    if not wide:
                        return self._send(400, b"no US sports boards are on", "text/plain")
                app.ctx.recorder.manual(hours, "US sports, started from the Health page" if wide else
                                        "started from the Health page", wide=wide)
                return self._json(200, app.ctx.recorder.info())
            if u.path == "/api/recorder/delete":
                ok = app.ctx.recorder.delete(q.get("name", [""])[0])
                return self._send(200 if ok else 404, b"deleted" if ok else b"not deleted", "text/plain")
            if u.path in ("/api/tvsync/pause", "/api/tvsync/resume", "/api/tvsync/back", "/api/tvsync/live"):
                tv = app.ctx.tvsync                       # Pause and Rewind (P1.4), also for Shortcuts
                if u.path.endswith("/pause"):
                    res = tv.pause()
                elif u.path.endswith("/resume"):
                    res = tv.resume()
                elif u.path.endswith("/live"):
                    res = tv.catch_up()
                else:
                    try:
                        res = tv.back(float(q.get("seconds", ["30"])[0]))
                    except ValueError:
                        return self._send(400, b"seconds should be a number", "text/plain")
                app.ctx.recorder.note("tv_" + u.path.rsplit("/", 1)[1], shift=res["shift"])
                return self._send(200, res["message"].encode(), "text/plain")
            if u.path == "/api/tvsync/saw":
                res = app.ctx.tvsync.saw_it()
                if app.ctx.seen is not None:
                    app.ctx.seen.tapped()                     # you're watching (W25)
                app.ctx.recorder.note("saw", ok=res["ok"], message=res["message"])      # in the match recording
                return self._send(200 if res["ok"] else 409, res["message"].encode(), "text/plain")
            if u.path == "/api/tvsync/watch":
                gid = q.get("game", [""])[0]
                if not gid:
                    return self._send(400, b"which game?", "text/plain")
                if q.get("off", ["0"])[0] in ("1", "true"):
                    app.ctx.tvsync.unmark(gid)
                else:
                    app.ctx.tvsync.mark(gid, q.get("name", [""])[0], key=q.get("key", [""])[0])
                    app._watch_tv_games()                   # read its competition at the watched pace
                return self._json(200, app.ctx.tvsync.info())
            if u.path == "/api/tvsync":
                src = q.get("source", [None])[0]
                secs = q.get("seconds", [None])[0]
                every = q.get("everything", [None])[0]
                try:
                    app.ctx.tvsync.set(src, float(secs) if secs not in (None, "") else None,
                                       None if every is None else every in ("1", "true", "on"))
                except ValueError:
                    return self._send(400, b"seconds should be a number", "text/plain")
                i = app.ctx.tvsync.info()
                return self._send(200, ("TV Sync: %s, %d s" % (i["label"], i["delay"])).encode(), "text/plain")
            if u.path == "/api/alert/test":
                app.ctx.alerts.test()
                return self._send(200, b"ok", "text/plain")
            if u.path in ("/api/spoiler", "/api/screen", "/api/hold", "/api/release", "/api/profile"):
                from . import home as _home
                _home.clear_cache()                   # Home must not show a score Spoiler mode now hides
            if u.path == "/api/spoiler":
                if q.get("off", ["0"])[0] == "1":
                    app.spoiler_off()
                    return self._send(200, b"spoiler mode off", "text/plain")
                hours = q.get("hours", [""])[0]
                try:
                    app.spoiler_on(None if hours == "" else float(hours) * 3600)
                except ValueError:
                    return self._send(400, b"hours should be a number", "text/plain")
                return self._send(200, b"spoiler mode on", "text/plain")
            if u.path in ("/api/hold", "/api/release"):
                if u.path == "/api/release" or q.get("off", ["0"])[0] == "1":
                    app.release_hold()
                    return self._send(200, b"released", "text/plain")
                mins = q.get("minutes", [""])[0]
                try:
                    h = app.hold_board(None if mins == "" else float(mins) * 60)
                except ValueError as e:
                    return self._send(409, str(e).encode(), "text/plain")
                return self._send(200, ("holding " + h["label"]).encode(), "text/plain")
            if u.path == "/api/next":
                app.next_board()
            elif u.path == "/api/screen":
                app.set_screen(q.get("on", ["1"])[0] == "1")
            elif u.path == "/api/celebrate":
                if not app.ctx.celebrations.test(q.get("name", [""])[0], q.get("team", [""])[0]):
                    return self._send(400, b"unknown animation", "text/plain")
            elif u.path == "/api/brightness":
                app.display.set_brightness(int(q.get("value", ["70"])[0]))
            else:
                return self._send(404, b"not found", "text/plain")
            self._send(200, b"ok", "text/plain")

    def save_setting(handler):
        from . import settings
        from .app import build_boards
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
            path, value = body.get("path"), body.get("value")
            if not isinstance(path, list) or not path:
                raise ValueError("no setting given")
            if path[-1] in settings.NEEDS_CODE and not handler._known():
                return handler._here("Changing your key" if path[-1] == "key" else "Changing your calendars", body_read=True)
            from .display import RESTART_KEYS
            wiring = len(path) == 2 and path[0] == "display" and path[1] in RESTART_KEYS
            if wiring and not handler._known():            # wrong ones blank the panel
                return handler._here("Changing how the panel is driven", body_read=True)
            written = settings.save(app.config_path, path, value,
                                    validate=lambda cfg: build_boards(cfg, scratch_ctx()))
            if path == ["display", "brightness"]:
                app.display.set_brightness(written)
            log.info("settings: %s", settings.loggable(path, written))      # (never a private link or id)
            handler._json(200, {"ok": True, "value": written, "restart": wiring})
            if wiring:                   # the panel only takes new timings when it starts up
                from . import health, updater
                health.note_restart("panel settings changed in Settings")
                updater.restart(app, delay=2.0)
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "couldn't save that"})

    def save_setup(handler):
        from . import setup
        from .app import build_boards
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
            res = setup.apply(app, body, validate=lambda cfg: build_boards(cfg, scratch_ctx()))
            log.info("setup saved: %d teams", len(body.get("teams") or []))
            app.welcome_after_setup()            # the welcome message once, then the rotation (step 5)
            # the phone that set the board up is one it knows: it was there, and if the wiring it picked leaves the
            # panel unreadable, it's the one that has to be able to put it right
            handler._json(200, {"ok": True, "restart": res["restart"], "panel": res.get("panel", False)},
                          cookie="" if handler._known() else pinmod.set_cookie(gate.new_session()))
            if res["restart"]:           # the clock's time zone is set when the board starts
                from . import health, updater
                health.note_restart("time zone or panel changed on the Setup page")
                updater.restart(app, delay=2.0)
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "couldn't save that"})

    def move_board(handler):
        from . import settings
        from .app import build_boards
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
            index, step = body.get("index"), body.get("dir")
            pos = settings.move_board(app.config_path, index, step,
                                      validate=lambda cfg: build_boards(cfg, scratch_ctx()))
            log.info("settings: board %s moved to %s", index, pos)
            handler._json(200, {"ok": True, "index": pos})
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "couldn't move that"})

    def board_list(handler, what):
        """Settings: add, duplicate or remove a board, or undo the last removal (boardlist.py)."""
        from . import boardlist
        from .app import build_boards
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
            check = lambda cfg: build_boards(cfg, scratch_ctx())            # noqa: E731
            if what == "add":
                out = boardlist.add(app.config_path, body, validate=check)
            elif what == "duplicate":
                out = boardlist.duplicate(app.config_path, body.get("index"), validate=check)
            elif what == "remove":
                out = boardlist.remove(app.config_path, body.get("index"), validate=check)
            else:
                out = boardlist.undo(app.config_path, validate=check)
            log.info("settings: board %s: %s", what, out.get("title"))
            handler._json(200, dict(out, ok=True))
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "couldn't change that"})

    def do_update(handler):
        from . import health, updater
        try:
            n = int(handler.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > updater.MAX_BYTES:
            return handler._json(400, {"ok": False, "steps": ["No file received, or it's too big."]})
        data = b""
        while len(data) < n:
            chunk = handler.rfile.read(min(1 << 20, n - len(data)))
            if not chunk:
                break
            data += chunk
        previous = app.current
        app.current = "installing update"
        UPDATING["steps"] = []                       # the updater's own steps, read by Health as they happen
        UPDATING["busy"] = True
        try:
            ok, steps = updater.install(data, app.config_path, steps=UPDATING["steps"])
        except Exception as e:
            log.exception("update failed")
            ok, steps = False, ["Update failed: %s" % e]
        finally:
            UPDATING["busy"] = False
        UPDATING["steps"] = list(steps)
        app.current = previous
        handler._json(200, {"ok": ok, "steps": steps})
        if ok:
            health.note_restart("updated from Health")
            updater.restart(app)

    def do_github_update(handler):
        """Check for updates › Install: the release's zip, checked against its SHA-256, then the same install."""
        from . import health, release, updater
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 4096)) or b"{}")
        except (ValueError, TypeError):
            body = {}
        # The newest release is always fine. A particular one isn't: an old one may lack today's checks
        if body.get("version") and not handler._here("Installing a particular version", body_read=True):
            return
        if UPDATING["busy"]:
            return handler._json(200, {"ok": False, "steps": ["An update is already being installed."]})
        previous = app.current
        app.current = "installing update"
        UPDATING["steps"] = []
        UPDATING["busy"] = True
        steps = UPDATING["steps"]
        try:
            info = release.check(app.cfg, want=str(body.get("version") or "") or None)
            board = info["newer"] or bool(body.get("version"))
            pinfo = None
            if updater.pack_version() is not None or body.get("premium"):
                try:
                    pinfo = release.check(app.cfg, pack=True, board_version=info["latest"] if board else None)
                except release.ReleaseError as e:
                    steps.append("Premium pack: %s" % e)
            ok = False
            if not board and not (pinfo and pinfo["newer"]):
                steps.append(release.summary(info))
            if board:
                steps.append("Version %s from github.com/%s" % (info["latest"], info["repo"]))
                data = release.download(info["release"], steps, updater.MAX_BYTES)
                ok, steps = updater.install(data, app.config_path, steps=steps)
            if pinfo and pinfo["newer"] and (ok or not board):
                steps.append("Premium pack %s from %s" % (pinfo["latest"], release.source(pinfo)))
                data = release.download(pinfo["release"], steps, updater.PACK_MAX)
                pok, steps = updater.install(data, app.config_path, steps=steps)
                ok = ok or pok
        except release.ReleaseError as e:
            ok, steps = False, steps + [str(e), "Nothing was changed."]
        except Exception as e:
            log.exception("update from GitHub failed")
            ok, steps = False, steps + ["Update failed: %s" % e, "Nothing was changed."]
        finally:
            UPDATING["busy"] = False
            app.current = previous
        UPDATING["steps"] = list(steps)
        handler._json(200, {"ok": ok, "steps": steps})
        if ok:
            health.note_restart("updated from Health (Check for updates)")
            updater.restart(app)

    def crest(handler, path):
        from . import crest_tools
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 262144)) or b"{}")
            k, s = str(body.get("k", "")), str(body.get("s", "30x30"))
            if path == "/api/crest":
                crest_tools.save(app, k, s, body.get("pixels"))
                log.info("crest touched up: %s %s", k, s)
            elif path == "/api/crest/style":
                crest_tools.set_style(app, k, str(body.get("style", "")))
            elif path == "/api/crest/reset":
                crest_tools.reset(app, k, s)
            elif path == "/api/crest/preview":
                app.show_scene(crest_tools.preview_scene(app, k, s, body.get("pixels")))
            else:
                return handler._json(404, {"ok": False, "error": "not found"})
            handler._json(200, {"ok": True})
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def bins_reply(saved=None) -> dict:
        """Home › Bins: the settings (dates as text) and what's coming (W59)."""
        b = getattr(app.ctx, "bins", None)
        raw = saved if saved is not None else (app.cfg.get("bins") or {})
        status = b.status(app.ctx.clock.local(app.ctx.clock.now())) if b is not None else {"next": [], "due": None}
        return {"ok": True, "bins": json.loads(json.dumps(raw, default=str)), "status": status}

    def showcase_post(handler):
        """{"loop": false} plays the reel once, after a 3-2-1; {"loop": true} runs it until Next;
        {"stop": true} goes back to the rotation."""
        try:
            body = handler._body(1024) or {}
            if body.get("stop"):
                if app.current == "showcase":
                    app.next_board()
                return handler._json(200, {"ok": True})
            from . import showcase
            loop = bool(body.get("loop"))
            app.show_scene(showcase.looped(app) if loop else showcase.reel(app), "showcase", "showcase")
            log.info("showcase: %s", "looping" if loop else "once")
            return handler._json(200, {"ok": True, "loop": loop})
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def show_post(handler, what):
        """/api/showlevel {"level": "recommended"}, {"undo": true} or {"later": true} (Home's Not now);
        /api/showme {"key": "matchDay.tifo"} and /api/tour {} put it on the panel, {"stop": true} takes it off."""
        from . import showlevel, showme
        from .app import build_boards
        body = handler._body(1024)
        try:
            if what == "showlevel":
                if not premium.installed():
                    raise ValueError("The extras are part of Premium.")
                check = lambda cfg: build_boards(cfg, scratch_ctx())  # noqa: E731
                if body.get("undo"):
                    showlevel.undo(app.config_path, app.ctx.data_dir, check)
                elif body.get("later"):
                    showlevel.note(app.ctx.data_dir, later=True)
                else:
                    showlevel.pick(app.config_path, app.ctx.data_dir, str(body.get("level") or ""), check)
                return handler._json(200, dict(showlevel.state(saved_config(), app.ctx.data_dir), ok=True))
            if body.get("stop"):
                showme.stop(app)
            elif what == "tour":
                showme.tour(app)
            else:
                showme.play(app, str(body.get("key") or ""))
            return handler._json(200, {"ok": True})
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def play_get(handler, path):
        """The games room: what a phone shows (answered as soon as there's news), or its open line."""
        room = app.ctx.room
        q = parse_qs(urlparse(handler.path).query)
        device, code = q.get("device", [""])[0][:20], q.get("code", [""])[0]
        owner = not pinmod.enabled(saved_config()) or gate.valid(pinmod.cookie_value(handler.headers.get("Cookie", "")))
        own = owner and (path == "/api/play/teams" or (path == "/api/play/line" and q.get("host", [""])[0] == "1"))
        host = path == "/api/play"
        if not host and not own and not handler._room_code(code or handler._cookie("sb_room")):
            return handler._json(200 if path.endswith("view") else 403, {"ok": False, "gone": True,
                                                                         "error": "That code has finished. Scan the one on the board."})
        if path == "/api/play/teams":                    # the clubs in a league, or what goes in the hat
            find = premium.attr("gamepages", "teams")
            return handler._json(200, find(app, q) if find is not None else {"ok": False, "teams": []})
        if path == "/api/play/line":
            from . import openline

            def on(line, msg):
                if msg.startswith("p:"):                 # how long there and back takes (and hello, every 10 seconds)
                    line.send(msg)
                elif msg.startswith("test:"):
                    test = premium.attr("arcade", "tap_test")
                    if test is not None:
                        line.send(test(app, msg[5:]))
                else:
                    room.live(device, msg, own)
            return openline.serve(handler, on)
        try:
            since = int(q.get("since", ["0"])[0])
        except ValueError:
            since = 0
        if since:
            room.wait(since, 20.0)
        return handler._json(200, room.view(device, host))

    def play_post(handler, path):
        """Something done to the games room: from Home › Games (the host), or a phone that scanned the code."""
        room, body = app.ctx.room, handler._body(16384)
        body = body if isinstance(body, dict) else {}
        device, host, do = str(body.get("device") or "")[:20], path == "/api/play", str(body.get("do") or "")
        try:
            if not host and not handler._room_code(str(body.get("code") or handler._cookie("sb_room"))):
                raise ValueError("that code has finished: scan the one on the board")
            if do == "me":
                room.sit(device, body.get("name"))
            elif do == "live":                               # (the open line couldn't be opened)
                room.live(device, str(body.get("m") or "")[:60], host)
                return handler._json(200, {"ok": True, "ver": 0})
            elif do == "act":
                room.act(device, body.get("a") or {}, host)
            elif not host:
                more = premium.attr("gamepages", "guest_act")
                if more is None or not more(app, do, body, device):
                    raise ValueError("that's for the phone running the games")
            elif do == "add":
                room.add(body.get("name"))
            elif do == "drop":
                room.drop(str(body.get("name") or ""))
            elif do == "start":
                q = getattr(app.ctx, "quiz", None)
                if q is not None and q.on:
                    q.act({"do": "end"})
                room.start(str(body.get("game") or ""), [str(n) for n in body.get("names") or []][:16], body.get("opts") or {})
            elif do == "end":
                room.end()
            elif do == "front":
                with room.lock:
                    room.touch()
                    room.d["anyway"] = bool(body.get("anyway"))
                    room.changed()
                room.front()
            elif do == "code":
                from .joincard import JoinCard
                app.show_scene(JoinCard(room, str(body.get("title") or ""), 25.0), "the code", "room")
                app.wake.set()
            else:
                more = premium.attr("gamepages", "host_act")
                if more is None or not more(app, do, body, device):
                    raise ValueError("unknown")
            return handler._json(200, room.view(device, host))
        except (ValueError, KeyError, IndexError, TypeError) as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def quiz_post(handler):
        try:
            q = app.ctx.quiz
            was = q.on
            body = handler._body(8192)
            state = q.act(body)
            if q.on and not was:
                app.ctx.room.end()                       # one thing at a time (it wakes the panel too)
                log.info("quiz night: %d teams", len(q.s["teams"]))
            if was and not q.on:
                app.wake.set()                           # back to the rotation
            return handler._json(200, {"ok": True, "quiz": state})
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def scenes_post(handler, path, q):
        """Quiet scenes (W50): {"scene": "fire"} leaves one on for the evening, {"off": 1} stops it; or the settings."""
        from . import settings
        try:
            body = handler._body(4096) or {}
            if path == "/api/scenes/settings":
                new = {}
                if "show" in body:
                    new["show"] = str(body["show"])
                for k in ("from", "late"):
                    if k in body:
                        h, _, m = str(body[k]).partition(":")
                        if not (h.isdigit() and m.isdigit() and int(h) < 24 and int(m) < 60):
                            raise ValueError("a time looks like 19:00")
                        new[k] = "%02d:%02d" % (int(h), int(m))
                if "scenes" in body:
                    have = [s["key"] for s in app.quiet.info()["scenes"] if s["have"]]
                    want = [k for k in have if k in body["scenes"]]
                    if not want:
                        raise ValueError("pick at least one scene, or turn them off")
                    new["scenes"] = [] if want == have else want
                for k, v in new.items():
                    settings.save(app.config_path, ["quietScenes", k], v)
                app.quiet.configure(dict(app.cfg.get("quietScenes") or {}, **new), app.cfg)       # at once: the reload does it again
                return handler._json(200, dict(app.quiet.info(), ok=True))
            get = lambda k: q.get(k, [None])[0] if q.get(k) else body.get(k)      # noqa: E731
            if str(get("off") or "0") in ("1", "true", "True"):
                app.quiet.stop()
            else:
                app.quiet.pick(str(get("scene") or ""))
                app.release_hold()
            app.wake.set()
            return handler._json(200, dict(app.quiet.info(), ok=True))
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def oncall_post(handler, path, q):
        """On a call (W61): ?minutes=30, ?until=11:30 or neither, with ?words=; ?off=1. JSON does as well."""
        from . import settings
        from .oncall import clean_words, parse_until
        call = app.ctx.oncall
        try:
            body = handler._body(4096) or {}
            if path == "/api/oncall/settings":
                new = {}
                for k in ("meetings", "comeIn", "holdGoals"):
                    if k in body:
                        new[k] = body[k] is True
                if "words" in body:
                    new["words"] = clean_words(body["words"]) or None
                if "calendars" in body:
                    names = call.info()["calendars"]
                    new["calendars"] = [n for n in body["calendars"] if n in names]
                for k, v in new.items():
                    settings.save(app.config_path, ["onCall", k], v)
                call.configure(dict(app.cfg.get("onCall") or {}, **new))          # at once: the reload does it again
                app._call_tick()
                return handler._json(200, dict(call.info(), ok=True))
            get = lambda k: q.get(k, [None])[0] if q.get(k) else body.get(k)      # noqa: E731
            if str(get("off") or "0") in ("1", "true", "True"):
                call.stop()
            else:
                try:
                    until = parse_until(get("until"), app.ctx.clock.local(app.ctx.clock.now())) if get("until") else None
                    minutes = float(get("minutes")) if get("minutes") else None
                except (TypeError, ValueError):
                    raise ValueError("minutes should be a number, and until a time such as 11:30")
                app.call_start(minutes=None if until else minutes, until=until, words=get("words") or "", by="phone")
            return handler._json(200, dict(call.info(), ok=True))
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def bins_post(handler, path):
        from . import settings
        from .app import build_boards
        try:
            body = handler._body(65536)
            if path == "/api/bins/out":
                app.ctx.bins.out()
                return handler._json(200, bins_reply())
            v = settings.save_bins(app.config_path, body, validate=lambda cfg: build_boards(cfg, scratch_ctx()))
            app.ctx.bins.configure(v)                   # at once, for the reply; the reload does it again
            log.info("bins saved: %s", ", ".join(b["name"] for b in v["list"]) or "none")
            return handler._json(200, bins_reply(v))
        except Exception as e:
            return handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def colours(handler, path):
        from . import colours as col, render, settings
        from .app import build_boards
        try:
            n = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
            if path == "/api/calibration":
                g = min(2.8, max(0.8, float(body.get("gamma", 1.0))))
                lv = [min(100, max(30, int(body.get(k, 100)))) for k in ("red", "green", "blue")]
                app.display.set_calibration(g, *lv)
                if body.get("save"):
                    for key, v in (("gamma", g), ("redLevel", lv[0]), ("greenLevel", lv[1]), ("blueLevel", lv[2])):
                        settings.save(app.config_path, ["display", key], v)
            elif path == "/api/colours/test":
                app.show_scene(col.test_scene(app.display.width, app.display.height, 60.0))
            elif path == "/api/testcard":
                from . import testcards
                card = str(body.get("card", ""))
                app.show_scene(testcards.scene(app, card, bool(body.get("night"))), "test card " + card)
            elif path == "/api/kits":
                if "shirt" in body:                      # the shirt pattern (W18, Premium)
                    settings.save_team_shirt(app.config_path, body.get("full"), body.get("shirt"),
                                             validate=lambda cfg: build_boards(cfg, scratch_ctx()))
                    from . import style
                    style.set_team_shirts((app.cfg.get("teamShirts") or {}) | {str(body.get("full")): body.get("shirt") or ""})
                else:
                    settings.save_team_colours(app.config_path, body.get("full"), body.get("colours"),
                                               validate=lambda cfg: build_boards(cfg, scratch_ctx()))
            elif path == "/api/kits/preview":
                cs = [render.brighten(render.hex_color(str(c)), 70) for c in (body.get("colours") or [])[:3]]
                img = col.kit_card(app.display.width, app.display.height, str(body.get("full", ""))[:40],
                                   cs or [render.GREY], str(body.get("league", ""))[:20])
                from .scenes import Static
                app.show_scene(Static(img, 12.0))
            handler._json(200, {"ok": True})
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    def logo(handler, path, q):
        from . import logo_manager
        try:
            if path == "/api/logo/upload":
                n = int(handler.headers.get("Content-Length") or 0)
                if n <= 0 or n > logo_manager.MAX_BYTES:
                    raise ValueError("No picture received, or it's over 8 MB.")
                data = b""
                while len(data) < n:
                    chunk = handler.rfile.read(min(1 << 20, n - len(data)))
                    if not chunk:
                        break
                    data += chunk
                kind, k = q.get("kind", ["team"])[0], q.get("k", [""])[0]
                logo_manager.save(app, kind, k, data, q.get("bg", ["1"])[0] == "1")
                note = ""
            else:
                n = int(handler.headers.get("Content-Length") or 0)
                body = json.loads(handler.rfile.read(min(n, 65536)) or b"{}")
                kind, k = str(body.get("kind", "team")), str(body.get("k", ""))
                note = ""
                if path == "/api/logo/url":
                    logo_manager.from_address(app, kind, k, str(body.get("url", "")), bool(body.get("bg", 1)))
                elif path == "/api/logo/remove":
                    logo_manager.remove(app, kind, k)
                else:
                    return handler._json(404, {"ok": False, "error": "not found"})
            if path != "/api/logo/remove" and kind != "league":
                info = app.ctx.logos.seen.get(k) or {}
                if info and any(os.path.exists(app.ctx.logos.pixel_path(info.get("league", ""), info.get("abbr", ""),
                                                                        info.get("id", ""), w, h))
                                for w, h in ((30, 30), (24, 30))):
                    note = "Saved. This club also has a touch-up, which still shows - Touch up > Back to automatic to use the new picture."
            log.info("logo replaced/removed: %s", path)
            handler._json(200, {"ok": True, "note": note})
        except Exception as e:
            handler._json(400, {"ok": False, "error": str(e) or "didn't work"})

    Handler._logo = logo
    Handler._colours = colours
    Handler._crest = crest
    Handler._update = do_update
    Handler._github_update = do_github_update

    def restore_backup(handler):
        from . import backup, health, updater
        from . import config as _cfgmod
        from .app import build_boards
        from .version import ROOT as _root
        try:
            n = int(handler.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > backup.MAX_BYTES:
            return handler._json(400, {"ok": False, "steps": ["No file received, or it's too big."]})
        data = b""
        while len(data) < n:
            chunk = handler.rfile.read(min(1 << 20, n - len(data)))
            if not chunk:
                break
            data += chunk
        try:
            import contextlib
            al = app.ctx.almanac                         # (None without the premium pack)
            with (al.lock if al is not None else contextlib.nullcontext()):   # the Almanac's file may be
                try:                                     # replaced: closed first, opened again if not restored
                    if al is not None:
                        al.db.close()
                except Exception:
                    pass
                try:
                    ok, steps = backup.restore(data, _root, app.config_path, app.ctx.data_dir,
                                               check=lambda p: build_boards(_cfgmod.load(p), scratch_ctx()))
                finally:
                    if not locals().get("ok") and al is not None:
                        al._open()
        except Exception as e:
            log.exception("restore failed")
            ok, steps = False, ["Restore failed: %s" % e]
        handler._json(200, {"ok": ok, "steps": steps})
        if ok:
            health.note_restart("backup restored from Health")
            updater.restart(app)
    Handler._restore_backup = restore_backup
    Handler._save_setting = save_setting
    Handler._move_board = move_board
    Handler._board_list = board_list

    try:
        from . import privs
        early = privs.take(port)                  # opened as root before the board dropped root
        if early is not None:
            httpd = Server(("0.0.0.0", port), Handler, bind_and_activate=False)
            httpd.socket.close()
            httpd.socket, httpd.server_address = early, early.getsockname()
        else:
            httpd = Server(("0.0.0.0", port), Handler)
    except OSError as e:
        log.error("web page could not start on port %d: %s", port, e)
        return
    log.info("web control page on http://<pi-address>:%d/", port)

    def on_hotspot(address: str):
        """The board's own hotspot is up: a phone looks for its page on port 80, whichever port the rest is on."""
        if port == 80:
            return None
        hot = Server((address, 80), Handler)
        threading.Thread(target=hot.serve_forever, daemon=True, name="wifi page").start()

        def close():
            hot.shutdown()
            hot.server_close()
        return close
    if getattr(app.ctx, "wifi", None) is not None:
        app.ctx.wifi.serve_page = on_hotspot
    httpd.serve_forever()
