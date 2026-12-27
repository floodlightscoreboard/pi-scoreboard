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

A normal stop (systemctl stop, the Restart button) doesn't count as a failure; the
watchdog ending a version that has frozen does (24 Dec 2026). Only a version that came
from the Update page is ever rolled back; crashes that have nothing to do with an update
(no note) are left to systemd and the watchdog.

The premium pack is watched the same way (24 Dec 2026). It has its own note
(data/pack_pending.json), and the pack it replaced waits in premium.old/ until the new
one has shown it can run. When the board and the pack were updated together, both go
back together: the old board may not know what to do with the new pack.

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


def _pack_paths(root):
    return (os.path.join(root, "data", "pack_pending.json"), os.path.join(root, "premium"),
            os.path.join(root, "premium.old"))


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, RecursionError):
        return default


class NotSaved(OSError):
    """The note that brings the old version back couldn't be saved, so nothing should be replaced yet."""


def _write(path, obj) -> bool:
    """Whether it's on the card. A full or failing card said nothing, and the update went on without its way back
    (audit, 25 Dec 2026)."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def _version(root):
    try:
        with open(_paths(root)[2], encoding="utf-8") as f:
            return f.read().strip() or "unknown"
    except OSError:
        return "unknown"


def note_update(new_version, backup, config_path, config_copy, root=ROOT, installing=False) -> bool:
    """The updater: a new version is in place; watch its first starts. Whether that's on the card.

    `installing`: the note is being left BEFORE the new files are copied in (code review, 16 Nov
    2026). If the board next starts with the note still saying so, the update never finished - the
    power went, or the Pi was restarted, half-way - and what's on the card is part old, part new:
    the previous version is put back at once rather than run that mixture. NotSaved when that note can't be saved:
    nothing has been replaced yet, so the update stops there."""
    pending, boot, _ = _paths(root)
    saved = _write(pending, {"version": new_version, "backup": os.path.abspath(backup),
                             "config": os.path.abspath(config_path), "config_copy": os.path.abspath(config_copy),
                             "at": time.time(), "installing": bool(installing)})
    if installing and not saved:
        raise NotSaved("the card wouldn't save the way back to this version")
    rec = _read(boot, {}) or {}
    if not isinstance(rec, dict):
        rec = {}
    rec.update({"version": new_version, "starts": 0})
    _write(boot, rec)
    return saved


def note_pack(new_version, had, root=ROOT, installing=False) -> bool:
    """The updater: a new premium pack is in place (or, `installing`, about to be). `had`: there was one
    before it, kept in premium.old/ until healthy(). As note_update: NotSaved, or whether it's on the card."""
    saved = _write(_pack_paths(root)[0], {"version": new_version, "had": bool(had), "starts": 0, "at": time.time(),
                                          "installing": bool(installing)})
    if installing and not saved:
        raise NotSaved("the card wouldn't save the way back to the pack you have")
    return saved


def _pack_version(folder):
    man = _read(os.path.join(folder, "PACK.json"))
    return str(man.get("version") or "") if isinstance(man, dict) else ""


def _pack_back(root, note):
    """The pack as it was before the update: the old one from premium.old/, or none if there wasn't one.
    Returns (did it work, the version there now)."""
    _, pack, old = _pack_paths(root)
    try:
        if os.path.isdir(old):
            shutil.rmtree(pack, ignore_errors=True)
            os.replace(old, pack)
        elif not note.get("had"):
            shutil.rmtree(pack, ignore_errors=True)
        elif not os.path.isdir(pack) or not note.get("installing"):
            return False, _pack_version(pack)         # (cut off before anything was moved: it's still in place)
        return True, _pack_version(pack)
    except OSError:
        return False, _pack_version(pack)


def _pack_starting(root):
    """The same count for a pack that was updated by itself. A message if the one before was put back."""
    path, pack, _ = _pack_paths(root)
    note = _read(path)
    if not note:
        return None
    if not isinstance(note, dict):
        _clear_pack(root)
        return None
    cut = bool(note.get("installing"))
    if not cut and _pack_version(pack) != str(note.get("version")):       # taken out or changed by hand since
        _clear_pack(root)
        return None
    try:
        starts = int(note.get("starts") or 0)
    except (TypeError, ValueError):
        starts = 0
    if not cut and starts < FAILS:
        _write(path, dict(note, starts=starts + 1))
        return None
    ok, now = _pack_back(root, note)
    bad = note.get("version", "?")
    there = "Premium %s was put back automatically" % now if now else "the board carries on without it"
    if cut:
        msg = ("The update to Premium %s was cut off before it finished (a power cut or a restart half-way), so %s. "
               "Install the update again when you're ready." % (bad, there))
    else:
        msg = "Premium %s didn't start %d times in a row, so %s." % (bad, FAILS, there)
    if not ok:
        msg = "Premium %s didn't start properly, and putting the one before it back failed." % bad
    boot = _paths(root)[1]
    rec = _read(boot, {})
    rec = rec if isinstance(rec, dict) else {}
    rec["last_restore"] = {"at": time.time(), "bad": "Premium %s" % bad, "good": now, "ok": ok, "text": msg,
                           "crash": _crash(root, note)}
    _write(boot, rec)
    _clear_pack(root, keep_old=not ok)       # (putting it back failed: the copy is still the only way back)
    _say(msg)
    return msg


def starting(root=ROOT):
    """main.py, first thing. Returns a message if the previous version was put back
    (the caller then starts again, so the old code runs)."""
    pending, boot, _ = _paths(root)
    note = _read(pending)
    if not note:
        return _pack_starting(root)
    if not isinstance(note, dict):           # (a damaged note: nothing to go on)
        _clear(root)
        return _pack_starting(root)
    rec = _read(boot, {}) or {}
    if not isinstance(rec, dict):
        rec = {}
    if note.get("installing"):               # the update was cut off while its files were being copied
        return restore(root, note, rec, interrupted=True)
    now = _version(root)
    if note.get("version") != now:          # restored by hand, or another update since
        _clear(root)
        return _pack_starting(root)
    pack = _read(_pack_paths(root)[0])
    if isinstance(pack, dict) and pack.get("installing"):      # the board's update finished, the pack's didn't
        return _pack_starting(root)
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
    pack = _pack_paths(root)[0]
    if not os.path.exists(pending) and not os.path.exists(pack):
        return False
    _clear_pack(root)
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
    pack = _pack_paths(root)[0]
    note = _read(pack)
    try:
        if isinstance(note, dict) and int(note.get("starts") or 0) > 0:
            _write(pack, dict(note, starts=int(note["starts"]) - 1))
    except (TypeError, ValueError):
        pass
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


def _clear_pack(root, keep_old=False):
    """The pack's note, and the pack kept in case (it's either been put back or isn't needed any more)."""
    path, _, old = _pack_paths(root)
    try:
        os.remove(path)
    except OSError:
        pass
    if not keep_old:
        shutil.rmtree(old, ignore_errors=True)


def _say(msg):
    try:
        sys.stderr.write("bootguard: %s\n" % msg)
    except Exception:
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
    pack, also = _read(_pack_paths(root)[0]), ""
    if isinstance(pack, dict):              # updated in the same go: back together
        done, was = _pack_back(root, pack)
        also = (" Premium went back to %s with it." % was if done and was else "" if done else
                " Premium couldn't be put back.")
    _clear_pack(root)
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
    msg += also
    _write(boot, {"version": good, "starts": 0, "last_restore": {"at": time.time(), "bad": bad, "good": good,
                                                                "ok": ok, "text": msg, "crash": _crash(root, note)}})
    _clear(root)
    _say(msg)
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
    pack = _read(_pack_paths(root)[0])
    rec = rec if isinstance(rec, dict) else {}
    note = note if isinstance(note, dict) else None
    if note is None and isinstance(pack, dict):          # a premium pack by itself
        rec = dict(rec, starts=pack.get("starts", 0))
        note = {"version": "Premium %s" % pack.get("version")}
    last = rec.get("last_restore")
    try:
        if not isinstance(last, dict) or time.time() - float(last.get("at") or 0) > KEEP_RECORD:
            last = None
    except (TypeError, ValueError):
        last = None
    return {"watching": bool(note), "version": (note or {}).get("version"),
            "starts": rec.get("starts", 0) if note else 0, "fails": FAILS, "restored": last}
