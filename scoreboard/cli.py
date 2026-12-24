# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The `scoreboard` command on the Pi (installed to /usr/local/bin by install.sh, and by the board itself
the first time a version that has it starts).

    sudo scoreboard update            install the newest release, after a yes
    sudo scoreboard update -y         ...without asking
    scoreboard update --check         just say whether there's a newer one
    sudo scoreboard update --beta     include pre-releases (or set updates: channel: beta)
    sudo scoreboard update --to 2026.11.18.1   a particular release, older ones included
    sudo scoreboard update --premium   install the premium pack as well (it's then kept up to date)
    sudo scoreboard install my.zip    install a zip that's on the Pi: ours, or your own after a yes
    sudo scoreboard rollback          put back the version before the last update
    sudo scoreboard restart           restart the board
    scoreboard status                 version, running or not, the control page's address
    scoreboard version
    scoreboard logs                   follow the board's log (Ctrl-C to stop)
    sudo scoreboard token <token>     a read-only GitHub token, while the repository is private
    sudo scoreboard token --clear
    sudo scoreboard premium link      unlock Premium with a Patreon membership (shows a code to enter)
    scoreboard premium status         linked or not, and the premium pack installed
    sudo scoreboard premium unlink    stop this board getting Premium updates (the pack stays)

An update goes through the same steps as a zip sent from Health › Update (updater.install): checked
against its SHA-256 and its signature (signing.py), test-compiled, backed up, test-started with your settings, and watched by the
boot guard. Your settings, GIFs and logos are never touched.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time

from . import release
from .version import ROOT, version

SERVICE = os.environ.get("SCOREBOARD_SERVICE", "scoreboard")      # (tests use another name)
CONFIG = os.path.join(ROOT, "config.yaml")
WRAPPER = "/usr/local/bin/scoreboard"


def wrapper_text(root: str = ROOT) -> str:
    return ("#!/bin/sh\n# The Pi Floodlight Scoreboard's command (written by the board; see scoreboard/cli.py)\n"
            "SCOREBOARD_FROM=\"$PWD\"; export SCOREBOARD_FROM\n"       # where you are: `install my.zip` means there
            "cd '%s' && exec /usr/bin/python3 -m scoreboard.cli \"$@\"\n" % root.replace("'", "'\\''"))


def install_wrapper(path: str = WRAPPER, root: str = ROOT) -> bool:
    """Write the `scoreboard` command if it's missing or points somewhere else. True if written."""
    want = wrapper_text(root)
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == want:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(want)
    os.chmod(tmp, 0o755)
    os.replace(tmp, path)
    return True


def _config() -> dict:
    try:
        import yaml
        with open(CONFIG, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}                        # a broken config.yaml mustn't stop an update that might fix things


def _root_or_exit(what: str):
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        sys.exit("Please run it with sudo:  sudo scoreboard %s" % what)


def _service(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["systemctl"] + list(args) + [SERVICE], capture_output=True, text=True)


def _has_service() -> bool:
    try:
        return _service("cat").returncode == 0
    except OSError:
        return False


def _restart() -> int:
    if not _has_service():
        print("The scoreboard service isn't installed here: start it with  sudo python3 main.py")
        return 0
    print("Restarting the board...")
    _service("restart")
    for _ in range(20):
        time.sleep(1)
        if _service("is-active").stdout.strip() == "active":
            print("Running. If it can't start, the previous version comes back by itself.")
            return 0
    print("It hasn't come back yet. Check with:  scoreboard logs")
    return 1


class _Printed(list):
    """The updater's steps, printed as they happen."""
    def append(self, s):
        super().append(s)
        print("  " + s, flush=True)


def _notes(text: str, lines: int = 14):
    body = [ln.rstrip() for ln in (text or "").splitlines() if ln.strip()]
    for ln in body[:lines]:
        print("    " + ln)
    if len(body) > lines:
        print("    ...")


def cmd_update(a) -> int:
    """The board, and the premium pack when it's installed (or asked for with --premium): one yes, one restart."""
    if not a.check:
        _root_or_exit("update")
    from . import updater
    cfg = _config()
    if a.beta:
        cfg = dict(cfg, updates=dict((cfg.get("updates") or {}), channel="beta"))
    try:
        info = release.check(cfg, want=a.to)
    except release.ReleaseError as e:
        print(e)
        return 2
    board_next = info["latest"] if (info["newer"] or a.to) else info["installed"]
    print(release.summary(info) if not a.to else "Release %s (you have %s)." % (info["latest"], info["installed"]))
    if info["notes"] and (info["newer"] or a.to):
        print("  What's new:")
        _notes(info["notes"])
    pinfo = None
    want_pack = not a.no_premium and (a.premium or updater.pack_version() is not None)
    if want_pack:
        try:
            pinfo = release.check(cfg, pack=True, board_version=board_next)
            print(release.summary(pinfo))
        except release.ReleaseError as e:
            print("Premium pack: %s" % e)
    if a.check:
        return 0
    do_board = (info["newer"] or a.to) and release.parse_version(info["latest"]) != release.parse_version(info["installed"])
    do_pack = pinfo is not None and pinfo["newer"]
    if not do_board and not do_pack:
        if a.to:
            print("That version is already installed.")
        return 0
    if not a.yes:
        if not sys.stdin.isatty():
            print("Add -y to install without being asked.")
            return 1
        what = []
        if do_board:
            older = release.parse_version(info["latest"]) < release.parse_version(info["installed"])
            what.append("%s%s" % (info["latest"], " (an older version)" if older else ""))
        if do_pack:
            what.append("premium pack %s" % pinfo["latest"])
        if input("Install %s? [y/N] " % " and ".join(what)).strip().lower() not in ("y", "yes"):
            print("Nothing changed.")
            return 0
    steps = _Printed()
    if do_board:
        try:
            data = release.download(info["release"], steps, updater.MAX_BYTES)
        except release.ReleaseError as e:
            print(e)
            return 2
        ok, _ = updater.install(data, CONFIG, steps=steps, unsigned=a.unsigned)
        if not ok:
            print("The update didn't go in; the board is as it was.")
            if a.to and not a.unsigned:
                print("(Releases before signing began can still be installed: add --unsigned.)")
            return 1
    if do_pack:
        try:
            steps.append("Premium pack %s from %s" % (pinfo["latest"], release.source(pinfo)))
            data = release.download(pinfo["release"], steps, updater.PACK_MAX)
            ok, _ = updater.install(data, CONFIG, steps=steps, unsigned=a.unsigned)
            if not ok:
                print("The premium pack didn't go in; the pack is as it was.")
        except release.ReleaseError as e:
            print("Premium pack: %s" % e)
    try:
        from . import health
        health.note_restart("updated with sudo scoreboard update")
    except Exception:
        pass
    _give_back(cfg)
    return _restart()


def _give_back(cfg: dict):
    """A board that runs as its own user gets the files sudo just wrote (privs.py)."""
    from . import privs
    problem = privs.fix_owner(cfg, ROOT)
    if problem:
        print(problem)


def cmd_install(a) -> int:
    """A zip that's already on the Pi. One that isn't ours is allowed here, and only here, after a yes: whoever can
    use sudo on the Pi can change the board's files anyway."""
    _root_or_exit("install %s" % a.file)
    import zipfile
    from . import signing, updater
    path = os.path.join(os.environ.get("SCOREBOARD_FROM") or os.getcwd(), a.file)      # (a full path stays as it is)
    try:
        with open(path, "rb") as f:
            data = f.read(updater.MAX_BYTES + 1)
    except OSError as e:
        print("Couldn't read %s: %s" % (path, e.strerror or e))
        return 2
    unsigned = a.unsigned
    if not unsigned:
        why = ""
        try:
            if not signing.check(data):
                why = "This board has no signing key yet, so it can't tell whose zip this is."
        except signing.NotSigned as e:
            why = str(e).replace(" " + signing.HOW, "").replace(", so it wasn't installed", "")
        except zipfile.BadZipFile:
            pass                                  # (updater.install says so)
        if why:
            print(why)
            if not sys.stdin.isatty():
                print("If it's your own, add --unsigned.")
                return 1
            print("It will run with full control of the Pi. Only go on if you made it or trust whoever did.")
            if input("Install it anyway? [y/N] ").strip().lower() not in ("y", "yes"):
                print("Nothing changed.")
                return 1
            unsigned = True
    ok, _ = updater.install(data, CONFIG, steps=_Printed(), unsigned=unsigned)
    if not ok:
        print("It didn't go in; the board is as it was.")
        return 1
    try:
        from . import health
        health.note_restart("updated with sudo scoreboard install")
    except Exception:
        pass
    _give_back(_config())
    return _restart()


def cmd_run_as(a) -> int:
    """sudo scoreboard run-as scoreboard | root: the board's own user, or root as before."""
    _root_or_exit("run-as %s" % a.user)
    from . import privs, yamledit
    user = a.user.strip()
    if not re.match(r"^[a-z_][a-z0-9_-]{0,31}$", user):
        print("That isn't a user name the Pi would take (lower-case letters, digits, _ and -).")
        return 2
    try:
        steps = privs.undo(ROOT) if user == "root" else privs.setup(user, ROOT, SERVICE)
    except Exception as e:
        print("Couldn't set it up: %s. Nothing about how the board runs has changed." % e)
        return 1
    for s in steps:
        print("  " + s)
    with open(CONFIG, encoding="utf-8") as f:
        text = f.read()
    value = None if user == "root" else {"runAs": user}
    out = yamledit.replace_top(text, "system", value, "Who the board runs as once the panel is set up "
                               "(sudo scoreboard run-as). Delete these lines to run as root.")
    if out != text:
        with open(CONFIG, "w", encoding="utf-8") as f:
            f.write(out)
    if user != "root":
        privs.fix_owner({"system": {"runAs": user}}, ROOT)
    print("The board runs as %s from the next start." % user)
    return _restart()


def cmd_rollback(a) -> int:
    _root_or_exit("rollback")
    from . import updater
    b = updater.backups()
    if not b:
        print("There's no earlier version saved yet.")
        return 1
    if not a.yes and sys.stdin.isatty():
        if input("Put back %s and restart? [y/N] " % b[0].replace("code-", "").replace(".zip", "")).strip().lower() \
                not in ("y", "yes"):
            print("Nothing changed.")
            return 0
    ok, steps = updater.restore_previous()
    for s in steps:
        print("  " + s)
    if ok:
        _give_back(_config())
    return _restart() if ok else 1


def cmd_status(a) -> int:
    print("Pi Floodlight Scoreboard %s" % version())
    if _has_service():
        print("Board: %s" % _service("is-active").stdout.strip())
    try:
        ip = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()[0]
        print("Control page: http://%s/" % ip)
    except (OSError, IndexError):
        pass
    repo, channel = release.settings(_config())
    print("Updates from: github.com/%s (%s)%s" % (repo, channel, ", with a token" if release.token() else ""))
    from .updater import pack_version
    pv = pack_version()
    print("Premium pack: %s" % (pv if pv else "not installed"))
    from . import licence
    if licence.server(_config()):
        print("Premium: %s" % ("linked to a Premium membership" if licence.has_key() else "not linked"))
    return 0


def cmd_token(a) -> int:
    _root_or_exit("token")
    if a.clear or not a.value:
        if not a.clear:
            print("A token is %s." % ("set" if release.token() else "not set"))
            return 0
        release.save_token(None)
        print("Token removed.")
        return 0
    release.save_token(a.value)
    print("Token saved. Checking it...")
    try:
        print(release.summary(release.check(_config())))
    except release.ReleaseError as e:
        print(e)
        return 2
    return 0


def cmd_premium(a) -> int:
    from . import licence
    from .updater import pack_version
    cfg = _config()
    if a.action == "status":
        if not licence.server(cfg):
            print("Premium sign-in isn't available on this board yet.")
        else:
            if licence.has_key():
                print("Premium: this board is linked to a Premium membership")
            elif os.path.exists(licence.KEY_FILE) and not os.access(licence.KEY_FILE, os.R_OK):
                print("Premium: only root can read the board's Premium key. Run it with sudo: "
                      "sudo scoreboard premium status")       # (26 Nov 2026: said "not linked")
            else:
                print("Premium: not linked (sudo scoreboard premium link)")
        print("Premium pack: %s" % (pack_version() or "not installed"))
        return 0
    _root_or_exit("premium " + a.action)
    if a.action == "unlink":
        if not licence.has_key():
            print("This board isn't linked.")
            return 0
        licence.unlink(cfg)
        _give_back(cfg)
        print("Unlinked. The premium pack stays installed but won't be updated.")
        return 0
    lk = licence.Linker(lambda: cfg)
    try:
        st = lk.start(name=a.name or "", wait=False)
    except licence.LicenceError as e:
        print(e)
        return 2
    print("On your phone or computer, go to:\n    %s\nand enter the code:\n    %s\n" % (st["url"], st["code"]))
    try:
        from . import qr
        print(qr.terminal(st.get("url_complete") or st["url"]))
    except Exception:
        pass
    print("Waiting for you to sign in with Patreon (the code lasts %d minutes; Ctrl-C to stop)..."
          % max(1, st.get("expires_in", 900) // 60))
    try:
        while lk.status()["state"] == "waiting":
            time.sleep(1)
    except KeyboardInterrupt:
        lk.cancel()
        print("\nStopped; nothing changed.")
        return 1
    st = lk.status()
    print(st.get("message", ""))
    if st["state"] != "linked":
        return 1
    _give_back(cfg)
    print("Install the premium pack now with: sudo scoreboard update --premium")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="scoreboard", description="The Pi Floodlight Scoreboard's command.")
    sub = p.add_subparsers(dest="cmd", metavar="command")
    u = sub.add_parser("update", help="install the newest release")
    u.add_argument("--check", action="store_true", help="only say whether there's a newer one")
    u.add_argument("--beta", action="store_true", help="include pre-releases")
    u.add_argument("--to", metavar="VERSION", help="a particular release")
    u.add_argument("-y", "--yes", action="store_true", help="don't ask first")
    u.add_argument("--premium", action="store_true", help="install the premium pack too (needs access to it)")
    u.add_argument("--no-premium", action="store_true", help="leave the premium pack as it is")
    u.add_argument("--unsigned", action="store_true", help="allow a release from before they were signed")
    it = sub.add_parser("install", help="install a zip that's on the Pi")
    it.add_argument("file", help="the zip")
    it.add_argument("--unsigned", action="store_true", help="it's your own: don't ask")
    r = sub.add_parser("rollback", help="put back the version before the last update")
    r.add_argument("-y", "--yes", action="store_true")
    sub.add_parser("restart", help="restart the board")
    sub.add_parser("status", help="version, running or not, the control page")
    sub.add_parser("version", help="the installed version")
    sub.add_parser("logs", help="follow the board's log")
    t = sub.add_parser("token", help="a GitHub token while the repository is private")
    t.add_argument("value", nargs="?")
    t.add_argument("--clear", action="store_true")
    ra = sub.add_parser("run-as", help="run the board as its own user (scoreboard), or as root again")
    ra.add_argument("user", help="scoreboard (its own user) or root")
    pm = sub.add_parser("premium", help="unlock Premium with a Patreon membership")
    pm.add_argument("action", choices=("link", "status", "unlink"))
    pm.add_argument("--name", help="what to call this board on the Premium site (e.g. Lounge)")
    sub.add_parser("install-command")            # (install.sh and the board use it; not listed)
    a = p.parse_args(argv)
    if a.cmd == "update":
        return cmd_update(a)
    if a.cmd == "install":
        return cmd_install(a)
    if a.cmd == "rollback":
        return cmd_rollback(a)
    if a.cmd == "restart":
        _root_or_exit("restart")
        return _restart()
    if a.cmd == "status":
        return cmd_status(a)
    if a.cmd == "version":
        print(version())
        return 0
    if a.cmd == "logs":
        os.execvp("journalctl", ["journalctl", "-u", SERVICE, "-f", "-n", "50"])
    if a.cmd == "token":
        return cmd_token(a)
    if a.cmd == "run-as":
        return cmd_run_as(a)
    if a.cmd == "premium":
        return cmd_premium(a)
    if a.cmd == "install-command":
        _root_or_exit("install-command")
        print(("Installed " if install_wrapper() else "Already installed: ") + WRAPPER)
        return 0
    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
