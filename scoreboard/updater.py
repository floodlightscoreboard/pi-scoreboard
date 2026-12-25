# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Install an update from the zip file I send you, straight from the control page.

What happens (each step is shown under Health › Updates as it happens):
  1. the zip is checked: it must be signed by us (signing.py) and be a pi-scoreboard package, with no odd paths
  2. the current version is backed up to data/backups (the last 3 are kept)
  3. the new files are unpacked to a staging folder and test-compiled
  4. they're copied over the old ones - config.yaml, data/, your GIFs and your
     own logos are never touched
  5. tools/update_config.py adds any new settings to config.yaml (keeps a .bak)
  6. the new version loads your config as a test; if that fails the backup is
     put back automatically
  7. the scoreboard restarts
  8. its first starts are watched (bootguard.py): if it fails to start three times
     in a row, or freezes, the previous version and your settings are put back by themselves
"""
from __future__ import annotations

import io
import logging
import os
import shutil
import stat
import subprocess
import sys
import time
import zipfile
from typing import List, Optional, Tuple

from . import signing
from .version import ROOT, version

log = logging.getLogger(__name__)

DATA = os.path.join(ROOT, "data")
BACKUPS = os.path.join(DATA, "backups")
STAGING = os.path.join(DATA, "update_staging")
MAX_BYTES = 120 * 1024 * 1024

# never overwritten by an update
KEEP_FILES = {"config.yaml", "config.yaml.bak"}
KEEP_DIRS = ("data/", "gifs/", "logos/override/", ".git/", "premium/",     # (premium/: the pack, its own installs,
             "premium.old/", "premium.new/")                                #  and the one before it while it's watched)


def _kept(rel: str) -> bool:
    if rel in KEEP_FILES:
        return True
    for d in KEEP_DIRS:
        if rel.startswith(d):
            # the README files in those folders may be refreshed, nothing else
            return not rel.endswith("README.txt")
    return False


def _members(zf: zipfile.ZipFile) -> Tuple[str, List[zipfile.ZipInfo]]:
    """The package's top folder ('' or 'pi-scoreboard/') and its safe file entries."""
    names = zf.namelist()
    prefix = ""
    if "main.py" not in names:
        tops = {n.split("/", 1)[0] + "/" for n in names if "/" in n}
        prefix = next((t for t in tops if t + "main.py" in names), None)
        if prefix is None:
            raise ValueError("this zip isn't a scoreboard package (no main.py)")
    if prefix + "scoreboard/app.py" not in names:
        raise ValueError("this zip isn't a scoreboard package (no scoreboard/app.py)")
    out, total = [], 0
    for info in zf.infolist():
        if info.is_dir() or not info.filename.startswith(prefix):
            continue
        rel = info.filename[len(prefix):]
        if not rel or rel.startswith("/") or "\\" in rel or any(p in ("..", "") for p in rel.split("/")):
            raise ValueError("unsafe path in zip: %s" % info.filename)
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError("links aren't allowed in the zip: %s" % info.filename)
        total += info.file_size
        if total > MAX_BYTES:
            raise ValueError("zip is too large")
        if rel not in (signing.LIST, signing.SIG):       # (they're about the zip, not part of the board)
            out.append(info)
    return prefix, out


def _backup(steps: List[str]) -> str:
    os.makedirs(BACKUPS, exist_ok=True)
    name = "code-%s-%s.zip" % (version(), time.strftime("%Y%m%d-%H%M%S"))
    path = os.path.join(BACKUPS, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(ROOT):
            rel_base = os.path.relpath(base, ROOT).replace(os.sep, "/")
            rel_base = "" if rel_base == "." else rel_base + "/"
            dirs[:] = [d for d in dirs if d != "__pycache__" and not _kept(rel_base + d + "/")]
            for fn in files:
                rel = rel_base + fn
                if not _kept(rel) and not fn.endswith(".pyc"):
                    zf.write(os.path.join(base, fn), rel)
    old = sorted(f for f in os.listdir(BACKUPS) if f.startswith("code-") and f.endswith(".zip"))
    for f in old[:-3]:
        try:
            os.remove(os.path.join(BACKUPS, f))
        except OSError:
            pass
    steps.append("Backed up version %s" % version())
    return path


def _copy_tree(src: str, steps: List[str]) -> int:
    n = 0
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        rel_base = os.path.relpath(base, src).replace(os.sep, "/")
        rel_base = "" if rel_base == "." else rel_base + "/"
        for fn in files:
            rel = rel_base + fn
            dst = os.path.join(ROOT, *rel.split("/"))
            if _kept(rel) and os.path.exists(dst):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(base, fn), dst)
            n += 1
    return n


def _run(args, steps: List[str], what: str, timeout: int = 120) -> bool:
    try:
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except Exception as e:
        steps.append("%s: couldn't run (%s)" % (what, e))
        return False
    out = (r.stdout + r.stderr).strip()
    if r.returncode != 0:
        steps.append("%s failed: %s" % (what, out[-600:] or "exit %d" % r.returncode))
        return False
    if out:
        steps.append(out.splitlines()[-1][:300])
    return True


def _restore_zip(path: str, steps: List[str]):
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            dst = os.path.join(ROOT, *info.filename.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with zf.open(info) as src, open(dst + ".putback", "wb") as out:
                shutil.copyfileobj(src, out)
            if os.path.exists(dst):
                shutil.copymode(dst, dst + ".putback")
            os.replace(dst + ".putback", dst)               # (cut off half-way: each file is the old one or the new one)
    steps.append("Put back %s" % os.path.basename(path))


LOCK = os.path.join(DATA, "update.lock")


def install(data: bytes, config_path: str, steps: Optional[List[str]] = None,
            unsigned: bool = False) -> Tuple[bool, List[str]]:
    """Install an update zip. Returns (ok, steps). On failure nothing is left changed. Pass `steps` to watch
    them as they happen (Health shows them while the update runs). One at a time: the Update page and
    `sudo scoreboard update` share a lock. A zip that isn't signed by us is refused (signing.py); `unsigned`
    lets one in, and only the command on the Pi can ask for that."""
    steps = [] if steps is None else steps
    if not unsigned:
        try:
            if signing.check(data):
                steps.append("Signed by Floodlight Scoreboard")
        except signing.NotSigned as e:
            log.warning("update refused: %s", e)
            return False, steps + [str(e), "Nothing was changed."]
        except zipfile.BadZipFile:
            pass                                       # (not a zip at all: _install says so)
        except Exception as e:                         # anything odd about the zip is a no, never a yes
            log.warning("update refused: the signature couldn't be checked: %s", e)
            return False, steps + ["This zip's signature couldn't be checked, so it wasn't installed.",
                                   "Nothing was changed."]
    try:
        import fcntl
        os.makedirs(DATA, exist_ok=True)
        lock = open(LOCK, "a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        lock = None                                    # (not Linux: previews only)
    except OSError:
        return False, steps + ["Another update is being installed right now. Nothing was changed."]
    try:
        if is_pack(data):
            return install_pack(data, config_path, steps)
        return _install(data, config_path, steps)
    finally:
        if lock is not None:
            lock.close()


def _install(data: bytes, config_path: str, steps: List[str]) -> Tuple[bool, List[str]]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return False, ["That file isn't a zip. Choose the pi-scoreboard.zip I sent you."]
    try:
        prefix, members = _members(zf)
    except ValueError as e:
        return False, [str(e)]
    new_version = "unknown"
    if prefix + "VERSION" in zf.namelist():
        new_version = zf.read(prefix + "VERSION").decode("utf-8", "replace").strip()
    steps.append("Checked the zip: version %s, %d files" % (new_version, len(members)))

    shutil.rmtree(STAGING, ignore_errors=True)
    os.makedirs(STAGING)
    for info in members:
        rel = info.filename[len(prefix):]
        dst = os.path.join(STAGING, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with zf.open(info) as src, open(dst, "wb") as out:
            shutil.copyfileobj(src, out)
    if not _run([sys.executable, "-m", "compileall", "-q", os.path.join(STAGING, "scoreboard")],
                steps, "Test compile"):
        shutil.rmtree(STAGING, ignore_errors=True)
        return False, steps + ["Nothing was changed."]
    steps.append("New code compiles")

    backup = _backup(steps)
    guard = None
    try:
        shutil.copy2(config_path, config_path + ".pre-update")
        try:
            # before a single file is replaced: if the power goes while they're being copied, the next
            # start finds this note and puts the previous version back (bootguard.starting)
            from . import bootguard as guard
            guard.note_update(new_version, backup, config_path, config_path + ".pre-update", ROOT, installing=True)
        except OSError as e:                         # (bootguard.NotSaved: a full or failing card, and nothing replaced yet)
            log.warning("update stopped: %s", e)
            return False, steps + ["The SD card may be full or failing: %s, so the update stopped." % e, "Nothing was changed."]
        except Exception as e:
            log.warning("boot guard: %s", e)
            guard = None
        n = _copy_tree(STAGING, steps)
        steps.append("Installed %d files (your settings, GIFs and logos untouched)" % n)
        _run([sys.executable, os.path.join("tools", "update_config.py")], steps, "Settings update")
        if not _run([sys.executable, "main.py", "-c", config_path, "--check"], steps, "Test start"):
            raise RuntimeError("the new version couldn't load your settings")
    except Exception as e:
        steps.append("Problem: %s - putting the previous version back" % e)
        try:
            _restore_zip(backup, steps)
            if os.path.exists(config_path + ".pre-update"):
                shutil.copy2(config_path + ".pre-update", config_path)
                steps.append("Put your settings back as they were")
            if guard is not None:
                guard._clear(ROOT)               # put back by hand, here: nothing left to watch
        except Exception as e2:
            steps.append("Couldn't restore automatically: %s" % e2)
        return False, steps
    finally:
        shutil.rmtree(STAGING, ignore_errors=True)
    try:
        from . import bootguard
        if bootguard.note_update(new_version, backup, config_path, config_path + ".pre-update", ROOT):
            steps.append("Its first starts are watched: if it can't start, version %s comes back by itself"
                         % _old_version(backup))
        else:                                        # (the note still says half-way, so the next start puts it back)
            steps.append("The SD card may be full or failing: it wouldn't save that the update finished, so version %s "
                         "comes back when the board restarts" % _old_version(backup))
    except Exception as e:
        log.warning("boot guard: %s", e)
    steps.append("Version %s installed. Restarting..." % new_version)
    log.info("update installed: %s", new_version)
    return True, steps


def _old_version(backup: str) -> str:
    try:
        return os.path.basename(backup).split("-")[1]
    except IndexError:
        return "the previous one"


def backups() -> List[str]:
    try:
        return sorted((f for f in os.listdir(BACKUPS) if f.startswith("code-") and f.endswith(".zip")),
                      reverse=True)
    except OSError:
        return []


def restore_previous() -> Tuple[bool, List[str]]:
    steps: List[str] = []
    b = backups()
    if not b:
        return False, ["There's no earlier version saved yet."]
    try:
        _restore_zip(os.path.join(BACKUPS, b[0]), steps)
        os.remove(os.path.join(BACKUPS, b[0]))
    except Exception as e:
        return False, steps + ["Couldn't restore: %s" % e]
    steps.append("Restarting...")
    return True, steps


def frozen(app, secs: float = 60.0) -> bool:
    """Nothing drawn for a minute."""
    beat = getattr(app, "heartbeat", None)
    return isinstance(beat, (int, float)) and time.monotonic() - beat > secs


def restart(app=None, delay: float = 1.5, reboot: bool = False, planned: bool = True):
    """Restart the scoreboard (or the whole Pi) after the web reply has gone. `planned` False: the watchdog, ending
    a board that has frozen. That counts as a failed start of a new version, so three of them bring the old one back
    (and so does pressing Restart on a board whose picture has stopped)."""
    import threading
    planned = planned and not frozen(app)

    def go():
        time.sleep(delay)
        try:
            if planned:
                from . import bootguard
                bootguard.stopped()              # a restart on purpose isn't a failed start
        except Exception:
            pass
        if app is not None:
            app.stopping = True
            app.wake.set()
            try:
                app.display.blank(stopping=True)
            except Exception:
                pass
        logging.shutdown()
        if reboot:
            from . import privs
            subprocess.run(privs.reboot_command())
            return
        if os.environ.get("INVOCATION_ID"):      # running as the systemd service:
            os._exit(0)                          # systemd starts it again in a few seconds
        os.execv(sys.executable, [sys.executable] + sys.argv)

    threading.Thread(target=go, daemon=True).start()


# ============================================================================ the premium pack
PACK_DIR = os.path.join(ROOT, "premium")
PACK_MAX = 60 * 1024 * 1024


def _pack_prefix(names: List[str]) -> Optional[str]:
    """'pi-scoreboard-premium/' (or '') when the zip is a premium pack: PACK.json and scoreboard/ in it."""
    for prefix in ("",) + tuple(sorted({n.split("/", 1)[0] + "/" for n in names if "/" in n})):
        if prefix + "PACK.json" in names and any(n.startswith(prefix + "scoreboard/") for n in names):
            return prefix
    return None


def is_pack(data: bytes) -> bool:
    try:
        return _pack_prefix(zipfile.ZipFile(io.BytesIO(data)).namelist()) is not None
    except zipfile.BadZipFile:
        return False


def pack_version() -> Optional[str]:
    from .premium import read_manifest
    m = read_manifest(PACK_DIR)
    return str(m.get("version")) if m else None


def install_pack(data: bytes, config_path: str, steps: List[str]) -> Tuple[bool, List[str]]:
    """Install or update the premium pack (premium/): checked, test-compiled, swapped in whole, then
    the board is test-started with your settings; if that fails the previous pack (or none) comes back.
    After that its first starts are watched (bootguard.py), and the pack before it is kept until they've worked.
    The free board's own files and your settings are never touched."""
    import json
    zf = zipfile.ZipFile(io.BytesIO(data))
    prefix = _pack_prefix(zf.namelist())
    try:
        man = json.loads(zf.read(prefix + "PACK.json").decode("utf-8"))
        new_version = str(man.get("version") or "?")
    except (KeyError, ValueError):
        return False, steps + ["The pack's PACK.json can't be read. Nothing was changed."]
    need = str(man.get("requires") or "")
    from .premium import _vkey
    if need and _vkey(version()) and _vkey(version()) < _vkey(need):
        return False, steps + ["Premium pack %s needs board version %s or later (this is %s): update the board "
                               "first. Nothing was changed." % (new_version, need, version())]
    total, members = 0, []
    for info in zf.infolist():
        if info.is_dir() or not info.filename.startswith(prefix):
            continue
        rel = info.filename[len(prefix):]
        if not rel or rel.startswith("/") or "\\" in rel or any(p in ("..", "") for p in rel.split("/")) \
                or stat.S_ISLNK(info.external_attr >> 16):
            return False, steps + ["Unsafe path in the pack: %s. Nothing was changed." % info.filename]
        total += info.file_size
        if total > PACK_MAX:
            return False, steps + ["The pack is too large. Nothing was changed."]
        if rel not in (signing.LIST, signing.SIG):
            members.append((rel, info))
    steps.append("Checked the premium pack: version %s, %d files" % (new_version, len(members)))
    stage = PACK_DIR + ".new"
    old = PACK_DIR + ".old"
    shutil.rmtree(stage, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    for rel, info in members:
        dst = os.path.join(stage, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with zf.open(info) as src, open(dst, "wb") as out:
            shutil.copyfileobj(src, out)
    if not _run([sys.executable, "-m", "compileall", "-q", os.path.join(stage, "scoreboard")], steps, "Test compile"):
        shutil.rmtree(stage, ignore_errors=True)
        return False, steps + ["Nothing was changed."]
    had = os.path.isdir(PACK_DIR)
    was = pack_version() if had else None
    from . import bootguard
    try:
        bootguard.note_pack(new_version, had, ROOT, installing=True)      # (the power going from here on: put back)
    except OSError as e:                             # (bootguard.NotSaved: the pack you have hasn't been touched)
        log.warning("pack update stopped: %s", e)
        shutil.rmtree(stage, ignore_errors=True)
        return False, steps + ["The SD card may be full or failing: %s, so the update stopped." % e, "Nothing was changed."]
    try:
        if had:
            os.replace(PACK_DIR, old)
        os.replace(stage, PACK_DIR)
        if not _run([sys.executable, "main.py", "-c", config_path, "--check"], steps, "Test start with the pack"):
            raise RuntimeError("the board couldn't start with this pack")
    except Exception as e:
        steps.append("Problem: %s - %s" % (e, "putting pack %s back" % was if had else "taking it out again"))
        if not had or os.path.isdir(old):            # (moving the old one aside is what failed: it's still in place)
            shutil.rmtree(PACK_DIR, ignore_errors=True)
        if had and os.path.isdir(old):
            os.replace(old, PACK_DIR)
        bootguard._clear_pack(ROOT)
        return False, steps
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    bootguard.note_pack(new_version, had, ROOT)
    steps.append("Its first starts are watched: if it can't start, %s by itself"
                 % ("pack %s comes back" % was if had else "it's taken out again"))
    steps.append("Premium pack %s installed%s. Restarting..." % (new_version, " (was %s)" % was if was else ""))
    log.info("premium pack installed: %s", new_version)
    return True, steps

