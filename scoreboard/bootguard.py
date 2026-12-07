# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Automatic restore after a bad update (audit P0.5).

The Update page already tests a new version before switching to it (it must compile
and load your settings), and puts the old one back if that fails. What it can't catch
is a version that loads fine but then falls over when it starts for real - and since
the control page runs in the same program, there'd be no page left to press
"Restore" on. So:

- When an update is installed, the updater leaves a note (data/update_pending.json):
  the new version, the backup of the old one and the settings as they were.
- main.py calls `starting()` before it loads anything else. While a note is there,
  each start of that version is counted (data/boot.json).
- Once the board has been up for HEALTHY_AFTER seconds, `healthy()` clears the note:
  the update is good.
- At the 4th start without that - three failed starts in a row - the backup and the
  settings are put back, the note is cleared, what happened is recorded for the
  Health page, and the old version is started instead.

A normal stop (systemctl stop, the Restart button) doesn't count as a failure. Only
a version that came from the Update page is ever rolled back; crashes that have
nothing to do with an update (no note) are left to systemd and the watchdog.

Standard library only, and nothing from the rest of the scoreboard: this has to work
when the new version's own code is what's broken.
"""
import json
import os
import shutil
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = 3                 # failed starts of a new version before the old one is put back
HEALTHY_AFTER = 90.0      # seconds up before a start counts as good
KEEP_RECORD = 7 * 86400   # the Health page mentions a restore for a week


def _paths(root):
    data = os.path.join(root, "data")
    return (os.path.join(data, "update_pending.json"), os.path.join(data, "boot.json"),
            os.path.join(root, "VERSION"))


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, RecursionError):
        return default


def _write(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError:
        pass


def _version(root):
    try:
        with open(_paths(root)[2], encoding="utf-8") as f:
            return f.read().strip() or "unknown"
    except OSError:
        return "unknown"


def note_update(new_version, backup, config_path, config_copy, root=ROOT, installing=False):
    """The updater: a new version is in place; watch its first starts.

    `installing`: the note is being left BEFORE the new files are copied in (code review, 16 Nov
    2026). If the board next starts with the note still saying so, the update never finished - the
    power went, or the Pi was restarted, half-way - and what's on the card is part old, part new:
    the previous version is put back at once rather than run that mixture."""
    pending, boot, _ = _paths(root)
    _write(pending, {"version": new_version, "backup": os.path.abspath(backup),
                     "config": os.path.abspath(config_path), "config_copy": os.path.abspath(config_copy),
                     "at": time.time(), "installing": bool(installing)})
    rec = _read(boot, {}) or {}
    if not isinstance(rec, dict):
        rec = {}
    rec.update({"version": new_version, "starts": 0})
    _write(boot, rec)


def starting(root=ROOT):
    """main.py, first thing. Returns a message if the previous version was put back
    (the caller then starts again, so the old code runs)."""
    pending, boot, _ = _paths(root)
    note = _read(pending)
    if not note:
        return None
    if not isinstance(note, dict):           # (a damaged note: nothing to go on)
        _clear(root)
        return None
    rec = _read(boot, {}) or {}
    if not isinstance(rec, dict):
        rec = {}
    if note.get("installing"):               # the update was cut off while its files were being copied
        return restore(root, note, rec, interrupted=True)
    now = _version(root)
    if note.get("version") != now:          # restored by hand, or another update since
        _clear(root)
        return None
    if rec.get("version") != now:
        rec = {"version": now, "starts": 0, "last_restore": rec.get("last_restore")}
    try:
        starts = int(rec.get("starts") or 0)
    except (TypeError, ValueError):
        starts = 0
    rec["starts"] = starts
    if starts >= FAILS:
        return restore(root, note, rec)
    rec["starts"] = starts + 1
    rec["at"] = time.time()
    _write(boot, rec)
    return None


def healthy(root=ROOT):
    """The board has been up long enough: the update is good."""
    pending, boot, _ = _paths(root)
    if not os.path.exists(pending):
        return False
    rec = _read(boot, {}) or {}
    if not isinstance(rec, dict):
        rec = {}
    rec["starts"] = 0
    rec["good"] = time.time()
    _write(boot, rec)
    _clear(root)
    return True


def stopped(root=ROOT):
    """A normal stop (not a crash): don't count this start against the version."""
    pending, boot, _ = _paths(root)
    if not os.path.exists(pending):
        return
    rec = _read(boot, {}) or {}
    try:
        if isinstance(rec, dict) and int(rec.get("starts") or 0) > 0:
            rec["starts"] = int(rec["starts"]) - 1
            _write(boot, rec)
    except (TypeError, ValueError):
        pass


def _clear(root):
    try:
        os.remove(_paths(root)[0])
    except OSError:
        pass


def restore(root, note, rec, interrupted=False):
    """Put the backup and the settings back; record it for the Health page."""
    bad = note.get("version", "?")
    backup = note.get("backup") or ""
    _, boot, _ = _paths(root)
    try:
        with zipfile.ZipFile(backup) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                parts = info.filename.split("/")
                if any(p in ("", "..") for p in parts) or info.filename.startswith("/"):
                    continue
                dst = os.path.join(root, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with zf.open(info) as src, open(dst + ".restore-tmp", "wb") as out:
                    shutil.copyfileobj(src, out)
                os.replace(dst + ".restore-tmp", dst)
        cfg, copy = note.get("config"), note.get("config_copy")
        if cfg and copy and os.path.exists(copy):
            shutil.copy2(copy, cfg)
        ok, why = True, ""
    except Exception as e:                  # nothing more we can do: leave it to the owner
        ok, why = False, str(e)[:200]
    good = _version(root)
    if interrupted:
        msg = ("The update to version %s was cut off before it finished (a power cut or a restart half-way), so "
               "version %s was put back automatically, with your settings as they were. Install the update again "
               "when you're ready." % (bad, good) if ok else
               "The update to version %s was cut off before it finished, and putting the previous version back "
               "failed (%s)." % (bad, why))
    else:
        msg = ("Version %s didn't start %d times in a row, so version %s was put back automatically, with your "
               "settings as they were before the update." % (bad, rec.get("starts", FAILS), good) if ok else
               "Version %s didn't start %d times in a row, and putting the previous version back failed (%s)."
               % (bad, rec.get("starts", FAILS), why))
    _write(boot, {"version": good, "starts": 0, "last_restore": {"at": time.time(), "bad": bad, "good": good,
                                                                "ok": ok, "text": msg, "crash": _crash(root, note)}})
    _clear(root)
    try:
        sys.stderr.write("bootguard: %s\n" % msg)
    except Exception:
        pass
    return msg


def _crash(root, note):
    """The end of the failed version's last traceback (main.py keeps it), if it's from after the update."""
    path = os.path.join(root, "data", "last_crash.txt")
    try:
        if os.path.getmtime(path) < note.get("at", 0):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()[-1500:]
    except OSError:
        return ""


def info(root=ROOT):
    """For the Health page: an update being watched, and a recent automatic restore."""
    pending, boot, _ = _paths(root)
    rec = _read(boot, {}) or {}
    note = _read(pending)
    rec = rec if isinstance(rec, dict) else {}
    note = note if isinstance(note, dict) else None
    last = rec.get("last_restore")
    try:
        if not isinstance(last, dict) or time.time() - float(last.get("at") or 0) > KEEP_RECORD:
            last = None
    except (TypeError, ValueError):
        last = None
    return {"watching": bool(note), "version": (note or {}).get("version"),
            "starts": rec.get("starts", 0) if note else 0, "fails": FAILS, "restored": last}
