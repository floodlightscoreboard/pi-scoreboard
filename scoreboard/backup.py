# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Backup and restore in one tap (code review, 16 Nov 2026).

Everything that makes the board yours, in one zip from Health › Backup, and back onto the same
Pi or a new SD card in one upload:

- config.yaml: your settings, teams, boards, colours, schedules;
- logos/override/: crests and logos you replaced or touched up;
- data/almanac.db: the Almanac, its memories and every result the board has seen (copied with
  SQLite's own backup, so it's whole even while the board writes to it);
- small files: TV Sync's calibration and taps, crest styles, phones for While You Were Out,
  modes, recording mode, the prediction league, the Pulse and the table history.

Left out on purpose: the cached ESPN answers and crests (fetched again), the flight log and match
recordings (large; download them from Health), and anything secret - the control-page PIN's
remembered devices and the Spotify token (sign in again after a restore).

Restoring checks the zip is a board backup whose settings load, keeps a copy of what's there now
(data/backups/before-restore-<date>.zip), puts the files in place and restarts the board.
"""
from __future__ import annotations

import io
import json
import logging
import os
import sqlite3
import tempfile
import time
import zipfile
from typing import List, Tuple

log = logging.getLogger(__name__)

MARK = "scoreboard-backup.json"
MAX_BYTES = 200 * 1024 * 1024
DATA_FILES = ("tvsync.json", "crest_styles.json", "crests_seen.json", "leagues_seen.json", "kits_seen.json",
              "whileout.json", "profile.json", "recording.json", "party.json", "pulse.json", "table_before.json",
              "livetable.json", "results.json", "whatsnew.json", "spoiler.json", "seen.json", "bins.json", "quiz.json", "room.json",
              "sweeps.json", "cups.json", "cricket.json")
NEVER = ("sessions.json", "spotify_token.json", "github_token")       # secrets: never in a backup, never restored


def _safe(rel: str) -> bool:
    parts = rel.split("/")
    return bool(rel) and not rel.startswith("/") and "\\" not in rel and all(p not in ("", "..") for p in parts)


def make(root: str, config_path: str, data_dir: str, version: str = "") -> bytes:
    """The backup zip, as bytes."""
    buf = io.BytesIO()
    files: List[str] = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(config_path, "config.yaml")
        files.append("config.yaml")
        over = os.path.join(root, "logos", "override")
        for base, dirs, names in os.walk(over):
            for n in names:
                if n.lower().endswith(".png"):
                    p = os.path.join(base, n)
                    rel = "logos/override/" + os.path.relpath(p, over).replace(os.sep, "/")
                    zf.write(p, rel)
                    files.append(rel)
        db = os.path.join(data_dir, "almanac.db")
        if os.path.exists(db):
            fd, tmp = tempfile.mkstemp(suffix=".db")
            os.close(fd)
            try:
                src = sqlite3.connect(db, timeout=10)
                dst = sqlite3.connect(tmp)
                with dst:
                    src.backup(dst)                    # a consistent copy, even mid-write
                src.close()
                dst.close()
                zf.write(tmp, "data/almanac.db")
                files.append("data/almanac.db")
            except sqlite3.Error as e:
                log.warning("backup: the Almanac couldn't be copied: %s", e)
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        for n in DATA_FILES:
            p = os.path.join(data_dir, n)
            if os.path.isfile(p):
                zf.write(p, "data/" + n)
                files.append("data/" + n)
        zf.writestr(MARK, json.dumps({"made": time.strftime("%Y-%m-%d %H:%M"), "version": version, "files": files}))
    return buf.getvalue()


def restore(data: bytes, root: str, config_path: str, data_dir: str, check=None) -> Tuple[bool, List[str]]:
    """Put a backup back. `check(cfg_path)` raises if the settings in it can't be loaded."""
    steps: List[str] = []
    if len(data) > MAX_BYTES:
        return False, ["That file is too big to be a board backup."]
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return False, ["That file isn't a zip. Choose the scoreboard-backup zip you downloaded."]
    names = zf.namelist()
    if MARK not in names or "config.yaml" not in names:
        return False, ["That zip isn't a board backup (it has no settings in it). Updates go in Updates, above."]
    try:
        info = json.loads(zf.read(MARK).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        info = {}
    steps.append("Checked the backup: made %s on version %s" % (info.get("made", "?"), info.get("version", "?")))
    # the settings in it must load before anything is touched
    fd, tmp = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    try:
        with open(tmp, "wb") as f:
            f.write(zf.read("config.yaml"))
        if check is not None:
            check(tmp)
    except Exception as e:
        return False, steps + ["The settings in that backup don't load (%s). Nothing was changed." % str(e)[:160]]
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    steps.append("The settings in it load")
    # what's here now, kept
    keep = os.path.join(data_dir, "backups")
    os.makedirs(keep, exist_ok=True)
    now_zip = os.path.join(keep, "before-restore-%s.zip" % time.strftime("%Y%m%d-%H%M%S"))
    try:
        with open(now_zip, "wb") as f:
            f.write(make(root, config_path, data_dir))
        steps.append("Kept a copy of what was here: %s" % os.path.basename(now_zip))
    except Exception as e:
        return False, steps + ["Couldn't keep a copy of what's here first (%s). Nothing was changed." % str(e)[:160]]
    n = 0
    for name in names:
        if name == MARK or name.endswith("/"):
            continue
        if not _safe(name) or os.path.basename(name) in NEVER:
            continue
        if name == "config.yaml":
            dst = config_path
        elif name.startswith("logos/override/") and name.lower().endswith(".png"):
            dst = os.path.join(root, *name.split("/"))
        elif name.startswith("data/") and name.count("/") == 1 and (name[5:] in DATA_FILES or name == "data/almanac.db"):
            dst = os.path.join(data_dir, name[5:])
        else:
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        part = dst + ".restore-tmp"
        with open(part, "wb") as f:
            f.write(zf.read(name))
        if name == "data/almanac.db":
            for ext in ("-wal", "-shm"):                  # the old database's journal mustn't be applied to the new one
                try:
                    os.remove(dst + ext)
                except OSError:
                    pass
        os.replace(part, dst)
        n += 1
    steps.append("Put back %d files. Restarting..." % n)
    return True, steps
