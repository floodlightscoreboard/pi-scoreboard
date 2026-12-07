#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Running without root (privs.py, 18 Nov 2026; off until it has had a 72-hour run on the panel): the
option, the control page's port opened before root is given up, the sudo rule (restart and reboot,
nothing else), what `sudo scoreboard run-as` does, and that a user that isn't there leaves the board
running as it was.

    python3 tests/privs_test.py
"""
import os
import socket
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import cli, privs  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


check("off unless asked for", privs.wanted({}) == "" and privs.wanted({"system": {"runAs": "root"}}) == "")
check("system: runAs: scoreboard asks for it", privs.wanted({"system": {"runAs": "scoreboard"}}) == "scoreboard")

s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
early = privs.prebind(port)
check("the page's port is opened early", early is not None and early.getsockname()[1] == port)
check("...handed to the web server once", privs.take(port) is early and privs.take(port) is None)
early.close()

rule = privs.sudo_rule("scoreboard", "scoreboard")
check("the sudo rule: restart the board and reboot the Pi, nothing else",
      "NOPASSWD: /usr/bin/systemctl restart scoreboard, /usr/bin/systemctl reboot" in rule
      and rule.count("NOPASSWD") == 1 and "ALL=(root)" in rule and " ALL\n" not in rule)
check("reboot goes through that rule when the board isn't root",
      privs.reboot_command() == (["systemctl", "reboot"] if privs.is_root()
                                 else ["sudo", "-n", "/usr/bin/systemctl", "reboot"]))

# sudo scoreboard run-as scoreboard, with every command caught instead of run
tmp = tempfile.mkdtemp()
privs.SUDOERS = os.path.join(tmp, "pi-scoreboard")
ran = []
steps = privs.setup("sb-test-user-x", tmp, "scoreboard", run=lambda cmd: ran.append(cmd))
cmds = [c[0] for c in ran]
check("run-as makes the user (a system user with no login)", ran[0][:2] == ["useradd", "--system"] and
      "/usr/sbin/nologin" in ran[0])
check("...puts it in the gpio and video groups", ["usermod", "-aG", "gpio", "sb-test-user-x"] in ran
      and ["usermod", "-aG", "video", "sb-test-user-x"] in ran)
check("...gives it the board's folder", ["chown", "-R", "sb-test-user-x:sb-test-user-x", tmp] in ran)
check("...checks the sudo rule with visudo before putting it in place", cmds.index("visudo") > cmds.index("chown")
      and os.path.exists(privs.SUDOERS) and oct(os.stat(privs.SUDOERS).st_mode & 0o777) == "0o440")
check("...and says what it did (%d steps)" % len(steps), len(steps) >= 4)
ran.clear()
privs.undo(tmp, run=lambda cmd: ran.append(cmd))
check("run-as root gives the folder back and takes the rule away", ["chown", "-R", "root:root", tmp] in ran
      and not os.path.exists(privs.SUDOERS))

check("a user that isn't there: the board carries on as it was",
      not privs.drop({"system": {"runAs": "no-such-user-here"}}) and not privs.STATE["dropped"])
if privs.is_root():
    check("...and Health says why", "no-such-user-here" in privs.info()["problem"])
check("Health can say who the board runs as", privs.info()["user"] not in ("", None))

rc = cli.main(["run-as", "Bad Name!"]) if privs.is_root() else 2      # (not root: it only asks for sudo)
check("run-as turns down a name the Pi wouldn't take", rc == 2)

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
