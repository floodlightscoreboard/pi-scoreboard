# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Running the board without root (selling checklist, 18 Nov 2026). It's off until it has had its own
72-hour run on a real panel.

The LED library needs root once, to set up the panel's timing, so the service still starts as root.
Then:

1. the control page's port (80) is opened while still root;
2. the panel is set up;
3. the board drops to its own user (`system: runAs: scoreboard`) and stays that way. The panel keeps
   running because the library's memory map and timing thread carry on, the same as the library's own
   drop_privileges.

`sudo scoreboard run-as scoreboard` sets it all up:
- it makes the user (in the gpio and video groups, for the Pi's power readings);
- it gives that user the board's folder;
- it adds a sudo rule so it may restart the service and reboot the Pi, and nothing else;
- it sets the option and restarts.

`sudo scoreboard run-as root` puts it back."""
from __future__ import annotations

import logging
import os
import socket
from typing import Dict, Optional

log = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUDOERS = "/etc/sudoers.d/pi-scoreboard"
GROUPS = ("gpio", "video")
_SOCKETS: Dict[int, socket.socket] = {}
STATE = {"user": "", "dropped": False, "problem": ""}


def wanted(cfg: dict) -> str:
    """The user the board should run as, or '' to stay as it is."""
    user = str(((cfg or {}).get("system") or {}).get("runAs") or "").strip()
    return "" if user in ("", "root") else user


def is_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def prebind(port: int) -> Optional[socket.socket]:
    """Open the control page's port while still root (ports under 1024 need it)."""
    if port in _SOCKETS:
        return _SOCKETS[port]
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", int(port)))
        s.listen(16)
    except OSError as e:
        log.warning("couldn't open port %s early: %s", port, e)
        return None
    _SOCKETS[port] = s
    return s


def take(port: int) -> Optional[socket.socket]:
    """The port opened by prebind(), for the web server (once)."""
    return _SOCKETS.pop(int(port), None)


def _own(top: str, uid: int, gid: int) -> int:
    """Give the user every file in the board's folder they don't own yet (quick: most already are)."""
    n = 0
    for dp, dns, fns in os.walk(top):
        dns[:] = [d for d in dns if d != ".git"]
        for name in [dp] + [os.path.join(dp, f) for f in fns]:
            try:
                st = os.lstat(name)
                if st.st_uid != uid:
                    os.lchown(name, uid, gid)
                    n += 1
            except OSError:
                pass
    return n


def drop(cfg: dict) -> bool:
    """After the panel is set up: become the configured user. True if the board now runs as them."""
    user = wanted(cfg)
    STATE["user"] = user
    if not user or not is_root():
        return False
    try:
        import grp
        import pwd
        pw = pwd.getpwnam(user)
        groups = sorted({pw.pw_gid} | {g.gr_gid for g in grp.getgrall() if user in g.gr_mem})
        _own(ROOT, pw.pw_uid, pw.pw_gid)          # anything written as root this start (logs, caches) is theirs
        os.setgroups(groups)
        os.setgid(pw.pw_gid)
        os.setuid(pw.pw_uid)
        os.environ["HOME"] = pw.pw_dir
        os.environ["USER"] = os.environ["LOGNAME"] = user
    except (KeyError, OSError) as e:
        STATE["problem"] = "couldn't run as %s (%s): still running as root" % (user, e)
        log.warning("%s", STATE["problem"])
        return False
    STATE["dropped"] = True
    log.info("running as %s from here on (the panel was set up as root)", user)
    return True


def info() -> dict:
    """For Health: who the board runs as."""
    try:
        import pwd
        who = pwd.getpwuid(os.geteuid()).pw_name
    except Exception:
        who = "?"
    return {"user": who, "wanted": STATE["user"], "dropped": STATE["dropped"], "problem": STATE["problem"]}


def reboot_command() -> list:
    """`systemctl reboot`, through the sudo rule when the board isn't root."""
    return ["systemctl", "reboot"] if is_root() else ["sudo", "-n", "/usr/bin/systemctl", "reboot"]


# ---------------------------------------------------------------- setting it up (sudo scoreboard run-as)
def sudo_rule(user: str, service: str) -> str:
    return ("# Pi Floodlight Scoreboard: the board's own user may restart its service and reboot the Pi.\n"
            "%s ALL=(root) NOPASSWD: /usr/bin/systemctl restart %s, /usr/bin/systemctl reboot\n" % (user, service))


def setup(user: str, root_dir: str, service: str, run=None) -> list:
    """Make the user, give it the board's folder, add the sudo rule. Returns the steps it took."""
    import subprocess
    run = run or (lambda cmd: subprocess.run(cmd, check=True, capture_output=True, text=True))
    steps = []
    try:
        import pwd
        pwd.getpwnam(user)
        steps.append("user %s is there already" % user)
    except KeyError:
        run(["useradd", "--system", "--create-home", "--shell", "/usr/sbin/nologin", user])
        steps.append("made the user %s" % user)
    for g in GROUPS:
        try:
            run(["usermod", "-aG", g, user])
            steps.append("added %s to the %s group" % (user, g))
        except Exception:
            steps.append("no %s group here (fine off a Pi)" % g)
    run(["chown", "-R", "%s:%s" % (user, user), root_dir])
    steps.append("gave %s the board's folder" % user)
    tmp = SUDOERS + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(sudo_rule(user, service))
    os.chmod(tmp, 0o440)
    run(["visudo", "-cf", tmp])                   # never install a sudo rule that doesn't check out
    os.replace(tmp, SUDOERS)
    steps.append("let %s restart the board and reboot the Pi (%s)" % (user, SUDOERS))
    return steps


def undo(root_dir: str, run=None) -> list:
    import subprocess
    run = run or (lambda cmd: subprocess.run(cmd, check=True, capture_output=True, text=True))
    run(["chown", "-R", "root:root", root_dir])
    steps = ["gave the board's folder back to root"]
    if os.path.exists(SUDOERS):
        os.remove(SUDOERS)
        steps.append("removed the sudo rule")
    return steps


def fix_owner(cfg: dict, root_dir: str) -> Optional[str]:
    """After `sudo scoreboard update`: files the update wrote belong to the board's user again."""
    user = wanted(cfg)
    if not user or not is_root():
        return None
    import subprocess
    try:
        subprocess.run(["chown", "-R", "%s:%s" % (user, user), root_dir], check=True, capture_output=True)
    except Exception as e:
        return "couldn't give the files back to %s: %s" % (user, e)
    return None
