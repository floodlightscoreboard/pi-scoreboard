# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Health › Get support info: one paste with what a helper needs (version, the Pi, the panel, how the
data sources are doing, recent problems and the recent log), with personal details taken out first.

Taken out: email and IP addresses, tokens and keys, map coordinates, the Pi's name, the user name in
paths, and from the settings the FPL team ID, the place name and the welcome message. A `.private-words`
file next to the board (one word or phrase per line, or "label: word") is honoured too. Team names stay: they're how the
problem is found. The text is shown on the page to read before it's copied or sent anywhere."""
from __future__ import annotations

import os
import platform
import re
import socket
import time
from typing import Iterable, List

from .version import version

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_IPV4 = re.compile(r"\b(?!127\.0\.0\.1\b)(\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b([0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}\b", re.I)
_TOKEN = re.compile(r"(github_pat_\w+|da_(?:live|test)_\w+|gh[pousr]_\w{20,}|Bearer\s+\S+|(?<![\w/])[A-Za-z0-9_\-]{32,}(?![\w/]))")
_SECRET_KV = re.compile(r"((?:token|key|secret|password|pin|code)[\"']?\s*[:=]\s*[\"']?)[^\s\"',&]+", re.I)
_COORD = re.compile(r"(?<![\w.])-?\d{1,3}\.\d{3,}(?![\w.])")
_HOME = re.compile(r"/home/[^/\s]+")
# a calendar's private address, whole or part of it, with or without the site in front (Google, iCloud, Outlook, any .ics)
_CAL = re.compile(r"(?:https?://[^\s'\"/]+)?/(?:calendar/ical|published|owa/calendar)/[^\s'\"]*|(?:https?://|/)[^\s'\"]*\.ics\b[^\s'\"]*", re.I)
_EMAIL_URL = re.compile(r"[\w.+-]+%40[\w.-]*", re.I)              # someone%40example.com, as an address has it


def _word(line: str) -> str:
    """One line of .private-words: "surname: Smith" (a label, then the word) or just "Smith"."""
    line = line.strip()
    if ":" in line:
        label, _, value = line.partition(":")
        if value.strip() and len(label) <= 20:
            line = value
    return line.strip()


def _personal(app) -> List[str]:
    """Words from the settings and .private-words that mustn't leave the house."""
    cfg = getattr(app, "cfg", None) or {}
    words = []
    for b in cfg.get("boards") or []:
        if not isinstance(b, dict):
            continue
        kind = str(b.get("type", "")).lower()
        if kind == "fpl":
            words.append(str(b.get("teamId") or ""))
        if kind == "weather":
            words += [str(b.get("label") or ""), str(b.get("location") or "")]
        if kind == "text":
            words += [p for p in str(b.get("text") or "").split("|")]
        if kind == "calendar":                          # the private iCal links (W59)
            from .boards.diary import feeds
            words += [u for _, u in feeds(b.get("calendars"))]
    darts = cfg.get("proDarts")
    if isinstance(darts, dict):                             # your own key (W29)
        words.append(str(darts.get("key") or ""))
    try:
        with open(os.path.join(ROOT, ".private-words"), encoding="utf-8") as f:
            words += [_word(ln) for ln in f if _word(ln) and not ln.startswith("#")]
    except OSError:
        pass
    try:
        host = socket.gethostname()
        if host.lower() not in ("raspberrypi", "scoreboard", "localhost", "pi"):     # a name only this Pi has
            words.append(host)
    except OSError:
        pass
    return sorted({w.strip() for w in words if len(w.strip()) >= 3}, key=len, reverse=True)


def scrub(text: str, words: Iterable[str] = ()) -> str:
    for w in words:
        text = re.sub(re.escape(w), "[private]", text, flags=re.I)
    text = _CAL.sub("[private calendar]", text)
    text = _EMAIL.sub("[email]", text)
    text = _EMAIL_URL.sub("[email]", text)
    text = _SECRET_KV.sub(lambda m: m.group(1) + "[hidden]", text)
    text = _TOKEN.sub("[hidden]", text)
    text = _IPV4.sub("[ip]", text)
    text = _IPV6.sub("[ip]", text)
    text = _COORD.sub("[place]", text)
    text = _HOME.sub("/home/[user]", text)
    return text


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _os_name() -> str:
    for line in _read("/etc/os-release").splitlines():
        if line.startswith("PRETTY_NAME="):
            return line.split("=", 1)[1].strip().strip('"')
    return platform.platform()


def _ago(secs) -> str:
    if secs is None:
        return "never"
    secs = int(secs)
    if secs < 120:
        return "%ds ago" % secs
    if secs < 7200:
        return "%dm ago" % (secs // 60)
    if secs < 172800:
        return "%dh ago" % (secs // 3600)
    return "%dd ago" % (secs // 86400)


def _dur(secs) -> str:
    if secs is None:
        return "?"
    secs = int(secs)
    d, h, m = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
    return ("%dd %dh" % (d, h)) if d else ("%dh %dm" % (h, m)) if h else "%dm" % m


def text(app, log_lines: int = 150) -> str:
    """The support paste, personal details removed."""
    from . import health
    r = health.report(app)
    cfg = getattr(app, "cfg", None) or {}
    disp = cfg.get("display") or {}
    pk = r.get("premium") or {}
    try:
        import PIL
        pil = PIL.__version__
    except Exception:
        pil = "?"
    out = ["Pi Floodlight Scoreboard: support info",
           "Made %s. Personal details are taken out; read it before you send it." % time.strftime("%d %b %Y %H:%M"),
           "",
           "== Version",
           "Board %s; Premium %s" % (version(), pk.get("version") or ("not installed" if not pk.get("installed")
                                                                   else "installed")),
           "Python %s, Pillow %s, %s" % (platform.python_version(), pil, _os_name()),
           "Pi: %s" % (_read("/proc/device-tree/model").strip("\x00\n ") or platform.machine()),
           "",
           "== Health",
           "%s%s" % ((r.get("headline") or {}).get("text", ""),
                     (": " + str(r["headline"].get("why") or "")) if (r.get("headline") or {}).get("why") else ""),
           "Running %s (Pi up %s); temperature %s C; power %s" % (
               _dur(r.get("app_uptime")), _dur(r.get("pi_uptime")), r.get("temp_c"),
               "unknown" if r.get("throttled") is None else
               "; ".join((r["throttled"] or {}).get("now") or []) or "ok"),
           "Load %s; memory free %s of %s MB; disk free %s GB" % (
               r.get("load"), r.get("mem_free_mb"), r.get("mem_total_mb"), r.get("disk_free_gb")),
           "Panel %s, %s; driving it: %s; brightness %s" % (
               r.get("panel_size"), "adapter %s, slowdown %s, pitch %s mm" % (disp.get("hardwareMapping", "?"),
                                                         disp.get("gpioSlowdown", "?"), disp.get("pitchMm", 4)),
               "yes" if r.get("panel") else "no (preview only)", r.get("brightness")),
           "Showing %s; %d boards on; screen %s" % (r.get("current"), r.get("boards") or 0,
                                                    "on" if r.get("screen") else "off"),
           "ESPN region %s; time zone %s; runs as %s" % (r.get("espn_region") or "?", cfg.get("timezone") or "the Pi's",
                                                        (r.get("runs_as") or {}).get("user") or "?"),
           ]
    if r.get("config_error"):
        out.append("Settings problem: %s" % r["config_error"])
    st = r.get("state") or {}
    if st:
        out.append("Restarts: %s" % ", ".join("%s %s" % (k, v) for k, v in sorted(st.items())
                                             if not isinstance(v, (dict, list)))[:300])
    w = getattr(app.ctx, "wifi", None)
    if w is not None:
        out.append(w.support())
    out += ["", "== Data sources"]
    for s in r.get("sources") or []:
        out.append("%-24s %-5s ok %s, failed %s, %s in the last hour (last good %s)%s" % (
            s.get("name", "")[:24], s.get("state", ""), s.get("ok", 0), s.get("failed", 0), s.get("per_hour", 0),
            _ago(s.get("ok_ago")),
            ("; " + s["error"]) if s.get("error") else ""))
    kinds = sorted({b.kind for b in getattr(app, "boards", []) if getattr(b, "enabled", False)})
    out += ["", "== Boards on", ", ".join(kinds) or "none", "", "== Recent problems"]
    probs = r.get("problems") or []
    out += ["%s %s %s: %s" % (p["at"], p["level"], p["where"], p["text"]) for p in probs[:25]] or ["none"]
    out += ["", "== Recent log (last %d lines)" % log_lines]
    out += ["%s %-7s %s: %s" % (time.strftime("%d %b %H:%M:%S", time.localtime(t)), lv, n, m)
            for t, lv, n, m in list(health.BUFFER.lines)[-log_lines:]]
    return scrub("\n".join(out) + "\n", _personal(app))
