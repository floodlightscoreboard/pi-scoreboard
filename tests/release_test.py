#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Updates from GitHub Releases, against a pretend GitHub on this computer: `scoreboard update`, Health's
Check for updates, get.sh for a new board, and the licence headers.

    python3 tests/release_test.py

Nothing here talks to the real GitHub or restarts a real board (the CLI is pointed at a service that
doesn't exist).
"""
import hashlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ---------------------------------------------------------------- a pretend GitHub
FILES = {}          # name -> bytes
RELEASES = []       # what /repos/<owner>/<repo>/releases answers
PACK_RELEASES = []  # ...for the premium pack's repository
NEED_TOKEN = {"on": False}
SEEN = {"auth": []}


class FakeGitHub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        auth = self.headers.get("Authorization")
        SEEN["auth"].append(auth)
        if NEED_TOKEN["on"] and auth != "Bearer good-token":
            self.send_response(404 if auth is None else 401)
            self.end_headers()
            return
        if self.path.startswith("/repos/") and "/releases" in self.path:
            body = json.dumps(PACK_RELEASES if "premium" in self.path.lower() else RELEASES).encode()
        elif self.path.startswith("/assets/") and self.path[8:] in FILES:
            body = FILES[self.path[8:]]
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitHub)
threading.Thread(target=srv.serve_forever, daemon=True).start()
API = "http://127.0.0.1:%d" % srv.server_address[1]
os.environ["SCOREBOARD_RELEASES_API"] = API
os.environ["SCOREBOARD_SERVICE"] = "scoreboard-test-not-a-service"
os.environ.pop("SCOREBOARD_GITHUB_TOKEN", None)

work = tempfile.mkdtemp(prefix="sbrelease_")
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_package.py"), "--release", work],
                   capture_output=True, text=True)
base = next(f for f in os.listdir(work) if f.endswith(".zip"))
BASE = open(os.path.join(work, base), "rb").read()


def package(ver: str) -> bytes:
    """The real package with its VERSION changed, and no signing key: these zips aren't signed (signing_test.py is
    about the ones that are)."""
    src = zipfile.ZipFile(io.BytesIO(BASE))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():
            data = (ver + "\n").encode() if info.filename == "pi-scoreboard/VERSION" else src.read(info)
            z.writestr(info, data + (b"\n\nKEYS = ()\n" if info.filename == "pi-scoreboard/scoreboard/signing.py" else b""))
    return out.getvalue()


def publish(ver, beta=False, sums=True, bad_sum=False, inside=None, tag=None):
    name = "pi-scoreboard-%s.zip" % ver
    FILES[name] = package(inside or ver)
    digest = hashlib.sha256(FILES[name]).hexdigest()
    assets = [{"name": name, "url": API + "/assets/" + name, "size": len(FILES[name])}]
    if sums:
        sname = "SHA256SUMS-%s" % ver
        FILES[sname] = ("%s  %s\n" % ("0" * 64 if bad_sum else digest, name)).encode()
        assets.append({"name": "SHA256SUMS", "url": API + "/assets/" + sname})
    RELEASES.insert(0, {"tag_name": tag or "v" + ver, "prerelease": beta, "draft": False, "body": "Notes for " + ver,
                        "html_url": "https://github.com/x/y/releases/" + ver, "assets": assets})


from scoreboard import release  # noqa: E402

release.API = API
check("version order: 2096.11.18.10 is after 2096.11.18.9; tags and -beta read",
      release.parse_version("v2096.11.18.10-beta") > release.parse_version("2096.11.18.9")
      and release.parse_version("nonsense") == ())

# ---------------------------------------------------------------- choosing a release
RELEASES.clear()
publish("2096.11.1.1")
publish("2096.12.1.1")
publish("2096.12.5.1", beta=True)
publish("2096.12.9.1", tag="draft-ish")
RELEASES[0]["draft"] = True
cfg = {"updates": {"repo": "FloodlightScoreboard/pi-scoreboard"}}
info = release.check(cfg)
check("the newest stable release is offered, not a pre-release or a draft (%s)" % info["latest"],
      info["latest"] == "2096.12.1.1" and info["newer"])
info_b = release.check({"updates": {"channel": "beta"}})
check("...and on the beta channel, the pre-release", info_b["latest"] == "2096.12.5.1")
steps = []
data = release.download(info["release"], steps, 50 * 1024 * 1024)
check("a good download: checksum matches, VERSION inside agrees", data == FILES["pi-scoreboard-2096.12.1.1.zip"]
      and any("Checksum matches" in s for s in steps))

for what, kw, word in (("a damaged download (checksum doesn't match)", {"bad_sum": True}, "checksum"),
                       ("no SHA256SUMS", {"sums": False}, "SHA256SUMS"),
                       ("a zip that says it's another version", {"inside": "2026.1.1.1"}, "says it's version")):
    RELEASES.clear()
    publish("2027.1.1.1", **kw)
    try:
        release.download(release.check(cfg)["release"], [], 50 * 1024 * 1024)
        check("%s is refused" % what, False)
    except release.ReleaseError as e:
        check("%s is refused: %s" % (what, e), word in str(e))

RELEASES.clear()
publish("2027.1.1.1")
NEED_TOKEN["on"] = True
try:
    release.check(cfg)
    check("a private repository without a token says what to do", False)
except release.ReleaseError as e:
    check("a private repository without a token says what to do", "scoreboard token" in str(e))
os.environ["SCOREBOARD_GITHUB_TOKEN"] = "good-token"
SEEN["auth"].clear()
check("...and with the token it works, sent as a Bearer header",
      release.check(cfg)["latest"] == "2027.1.1.1" and "Bearer good-token" in SEEN["auth"])
os.environ.pop("SCOREBOARD_GITHUB_TOKEN")
NEED_TOKEN["on"] = False
release.API = "http://127.0.0.1:9"
try:
    release.check(cfg)
    check("no internet: a plain message", False)
except release.ReleaseError as e:
    check("no internet: a plain message (%s)" % e, "internet" in str(e))
release.API = API

# ---------------------------------------------------------------- sudo scoreboard update, end to end
board = os.path.join(work, "board")
zipfile.ZipFile(io.BytesIO(package("2096.11.1.1"))).extractall(board)
board = os.path.join(board, "pi-scoreboard")
cfg_before = open(os.path.join(board, "config.yaml"), encoding="utf-8").read()
RUN = ("import os, sys, runpy; os.geteuid = lambda: 0; sys.argv = ['scoreboard'] + sys.argv[1:]; "
       "runpy.run_module('scoreboard.cli', run_name='__main__')")      # as if under sudo


CLI_ENV = {k: v for k, v in os.environ.items() if k != "SCOREBOARD_NO_PREMIUM"}   # (the board copy: its own pack)


def cli(*args):
    r = subprocess.run([sys.executable, "-c", RUN] + list(args), cwd=board, capture_output=True, text=True,
                       timeout=600, stdin=subprocess.DEVNULL, env=CLI_ENV)
    return r.returncode, r.stdout + r.stderr


def installed():
    return open(os.path.join(board, "VERSION")).read().strip()


RELEASES.clear()
publish("2096.11.20.1", bad_sum=True)
code, out = cli("update", "-y")
check("update -y with a damaged download: refused, nothing changed (exit %d)" % code,
      code == 2 and installed() == "2096.11.1.1")
RELEASES.clear()
publish("2096.11.20.1")
code, out = cli("update", "--check")
check("update --check says what's available and installs nothing",
      code == 0 and "2096.11.20.1 is available" in out and installed() == "2096.11.1.1")
code, out = cli("update")
check("update without -y and no one to ask installs nothing", code == 1 and installed() == "2096.11.1.1")
code, out = cli("update", "-y")
check("update -y installs it: checksum, test start, backup (exit %d)" % code,
      code == 0 and installed() == "2096.11.20.1" and "Checksum matches" in out
      and any(f.startswith("code-2096.11.1.1") for f in os.listdir(os.path.join(board, "data", "backups"))))
if code != 0:
    print(out[-2000:])
check("...your settings are as they were", open(os.path.join(board, "config.yaml"), encoding="utf-8").read() == cfg_before)
code, out = cli("update", "-y")
check("again: already up to date", code == 0 and "latest version" in out)
code, out = cli("rollback", "-y")
check("rollback puts the previous version back", code == 0 and installed() == "2096.11.1.1")
code, out = cli("status")
check("status names the version and where updates come from", "2096.11.1.1" in out and "FloodlightScoreboard" in out)

from scoreboard import cli as clim  # noqa: E402
wrap = os.path.join(work, "bin-scoreboard")
check("the scoreboard command is written once, then left alone",
      clim.install_wrapper(wrap, board) and not clim.install_wrapper(wrap, board)
      and os.access(wrap, os.X_OK) and board in open(wrap).read())

# ---------------------------------------------------------------- the premium pack
PACK_SRC = os.path.join(ROOT, "premium")


def pack_zip(ver: str, requires: str, broken: bool = False) -> bytes:
    """The pack from premium/ (when this clone has it), or a small stand-in pack, at this version."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pi-scoreboard-premium/PACK.json", json.dumps({"name": "pi-scoreboard-premium", "version": ver,
                                                                  "requires": requires}))
        code = os.path.join(PACK_SRC, "scoreboard")
        if os.path.isdir(code):
            for n in sorted(os.listdir(code)):
                if n.endswith(".py"):
                    z.write(os.path.join(code, n), "pi-scoreboard-premium/scoreboard/" + n)
        else:
            z.writestr("pi-scoreboard-premium/scoreboard/walkout.py", "WalkOut = None\n")
        if broken:
            z.writestr("pi-scoreboard-premium/scoreboard/tvsync.py", "raise RuntimeError('a broken pack')\n")
    return out.getvalue()


def publish_pack(ver, requires, broken=False, bad_sum=False):
    name = "pi-scoreboard-premium-%s.zip" % ver
    FILES[name] = pack_zip(ver, requires, broken)
    digest = "0" * 64 if bad_sum else hashlib.sha256(FILES[name]).hexdigest()
    FILES["PSUMS-" + ver] = ("%s  %s\n" % (digest, name)).encode()
    PACK_RELEASES.insert(0, {"tag_name": "v" + ver, "prerelease": False, "draft": False, "body": "Pack " + ver,
                             "html_url": "x", "assets": [{"name": name, "url": API + "/assets/" + name, "size": 1},
                                                         {"name": "SHA256SUMS", "url": API + "/assets/PSUMS-" + ver}]})


def has_pack():
    return os.path.exists(os.path.join(board, "premium", "PACK.json"))


board_v = installed()
PACK_RELEASES.clear()
publish_pack("2099.1.1.1", "2099.1.1.1")          # made for a later board than this one: not offered
code, out = cli("update", "--premium", "-y")
check("a pack made for a later board isn't offered (%s)" % out.strip().splitlines()[-1][:80], not has_pack())
publish_pack("2096.11.1.1", "2096.11.1.1", broken=True)
code, out = cli("update", "--premium", "-y")
check("a pack the board can't start with is taken out again, the board as it was", not has_pack() and code in (0, 1)
      and "taking it out again" in out)
PACK_RELEASES.clear()
publish_pack("2096.11.1.1", "2096.11.1.1", bad_sum=True)
code, out = cli("update", "--premium", "-y")
check("a damaged pack download isn't installed", not has_pack() and "checksum" in out)
PACK_RELEASES.clear()
publish_pack("2096.11.1.1", "2096.11.1.1")
code, out = cli("update", "--premium", "-y")
check("sudo scoreboard update --premium installs the pack: checked, test-started (%d)" % code,
      code == 0 and has_pack() and "Premium pack 2096.11.1.1 installed" in out)
if not has_pack():
    print(out[-1500:])
code, out = cli("status")
check("status names the pack", "Premium pack: 2096.11.1.1" in out)
publish_pack("2096.11.1.2", "2096.11.1.1")
code, out = cli("update", "-y")
check("with the pack installed, a plain update keeps it up to date (2096.11.1.2)", code == 0
      and json.load(open(os.path.join(board, "premium", "PACK.json")))["version"] == "2096.11.1.2")
code, out = cli("update", "-y")
check("...and then nothing to do", code == 0 and "latest premium pack" in out)
RELEASES.clear()
publish("2096.11.25.1")
code, out = cli("update", "-y")
check("a board update leaves the pack where it is", installed() == "2096.11.25.1" and has_pack())

# ---------------------------------------------------------------- Health › Check for updates
from scoreboard import web  # noqa: E402
from scoreboard.app import App  # noqa: E402

home = os.path.join(work, "app")
os.makedirs(home)
with open(os.path.join(home, "config.yaml"), "w", encoding="utf-8") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "webUI: {enabled: false}\nwatchdog: false\nalmanac: {catchUpDays: 0}\n"
            "updates: {repo: FloodlightScoreboard/pi-scoreboard}\nboards:\n  - {type: clock}\n"
            % os.path.join(home, "data"))
app = App(os.path.join(home, "config.yaml"), preview=True)
app.ctx.http.override = lambda key: None
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.1)


def close():
    app.stopping = True
    for fn in (app.ctx.flight.close, getattr(getattr(app.ctx.almanac, "db", None), "close", lambda: None)):
        try:
            fn()
        except Exception:
            pass


try:
    with urllib.request.urlopen("http://127.0.0.1:%d/api/update/check" % port, timeout=20) as r:
        got = json.loads(r.read())
    check("Health's Check for updates: %s" % got.get("text"), got.get("ok") and got.get("latest") == "2096.11.25.1"
          and got.get("newer") and "release" not in got)
    req = urllib.request.Request("http://127.0.0.1:%d/api/update/github" % port, data=b"{}", method="POST",
                                 headers={"Origin": "https://evil.example"})
    try:
        urllib.request.urlopen(req, timeout=5)
        status = 200
    except urllib.error.HTTPError as e:
        status = e.code
    check("...and another website can't make the board install one", status == 403)
finally:
    close()

# ---------------------------------------------------------------- get.sh for a new board
if os.geteuid() == 0 and shutil.which("curl") and shutil.which("sha256sum"):
    dest = os.path.join(work, "newboard")
    env = dict(os.environ, SCOREBOARD_DIR=dest, SCOREBOARD_NO_INSTALL="1", SCOREBOARD_REPO="x/y")
    r = subprocess.run(["bash", os.path.join(ROOT, "get.sh")], env=env, capture_output=True, text=True, timeout=120)
    check("get.sh: the latest release, checked and unpacked (%s)" % (r.stdout + r.stderr).strip().splitlines()[-1],
          r.returncode == 0 and open(os.path.join(dest, "VERSION")).read().strip() == "2096.11.25.1")
    r = subprocess.run(["bash", os.path.join(ROOT, "get.sh")], env=env, capture_output=True, text=True, timeout=120)
    check("...and on a board that's already there it changes nothing", r.returncode == 0 and "scoreboard update" in r.stdout)
    shutil.rmtree(dest)
    RELEASES.clear()
    publish("2096.11.21.1", bad_sum=True)
    r = subprocess.run(["bash", os.path.join(ROOT, "get.sh")], env=env, capture_output=True, text=True, timeout=120)
    check("...a damaged download is not installed", r.returncode != 0 and not os.path.exists(dest))
else:
    print("skip get.sh (needs root, curl and sha256sum)")

# ---------------------------------------------------------------- the licence
names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True,
                       text=True).stdout.split()
missing = []
for n in names:
    if n.endswith((".py", ".sh")) and not n.startswith("scoreboard/vendor/") and os.path.isfile(os.path.join(ROOT, n)):
        with open(os.path.join(ROOT, n), encoding="utf-8") as f:
            head = f.read(400)
        if "SPDX-License-Identifier: GPL-2.0-or-later" not in head:
            missing.append(n)
check("every code file says GPL-2.0-or-later%s" % ("" if not missing else ": not " + ", ".join(missing[:5])),
      not missing and len(names) > 100)
lic = open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read()
check("LICENSE is the GPL version 2 text", "GNU GENERAL PUBLIC LICENSE" in lic and "Version 2, June 1991" in lic)
check("...and it's in the package", "pi-scoreboard/LICENSE" in zipfile.ZipFile(io.BytesIO(BASE)).namelist())
check("the GitHub workflows aren't", not any("/.github/" in n for n in zipfile.ZipFile(io.BytesIO(BASE)).namelist()))

shutil.rmtree(work, ignore_errors=True)
srv.shutdown()
print("\n" + ("All good" if good else "Something failed"))
os._exit(0 if good else 1)
