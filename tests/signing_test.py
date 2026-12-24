#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Signed updates (scoreboard/signing.py, tools/sign_zip.py; 24 Dec 2026). With throwaway keys made here: a signed
zip is accepted; an unsigned one, one signed by somebody else, and one changed in any way since are not; a real
update and a real pack go in only when signed; with no key set up nothing changes. The keys the board really has
(signing.KEYS, once there are any) are checked for strength.

    python3 tests/signing_test.py        (needs openssl, for the throwaway keys)
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from scoreboard import signing, updater  # noqa: E402
import sign_zip  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def refused(data, keys):
    try:
        signing.check(data, keys)
        return ""
    except signing.NotSigned as e:
        return str(e)


check("signing is on: this version has a key", signing.on())
for i, k in enumerate(signing.KEYS):
    n, e = signing.public_key(k)
    check("the board's own key %d is RSA of 3072 bits or more" % (i + 1), n.bit_length() >= 3072)

if shutil.which("openssl") is None:
    print("SKIP: no openssl here to make throwaway keys with")
    sys.exit(0 if good else 1)

tmp = tempfile.mkdtemp(prefix="sbsign_")


def keypair(name, bits=3072):
    p = os.path.join(tmp, name)
    subprocess.run(["openssl", "genrsa", "-out", p, str(bits)], check=True, capture_output=True)
    pub = subprocess.run(["openssl", "rsa", "-in", p, "-pubout"], check=True, capture_output=True, text=True).stdout
    return open(p).read(), pub


OURS, PUB = keypair("ours")
THEIRS, THEIR_PUB = keypair("theirs")
WEAK, WEAK_PUB = keypair("weak", 1024)


def zipped(files, base=None):
    b = io.BytesIO(base or b"")
    with zipfile.ZipFile(b, "a" if base else "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files:
            z.writestr(n, t)
    return b.getvalue()


PLAIN = zipped([("pi-scoreboard/main.py", "print('hello')\n"), ("pi-scoreboard/scoreboard/app.py", "x = 1\n"),
                ("pi-scoreboard/VERSION", "2096.1.1.1\n"), ("pi-scoreboard/data é.txt", "ünïcode\n")])
SIGNED = sign_zip.signed(PLAIN, OURS)

# ------------------------------------------------------------------ the signature
n, e = signing.public_key(PUB)
check("a key as openssl prints it is read: %d bits, exponent %d" % (n.bit_length(), e), n.bit_length() == 3072 and e == 65537)
check("a signed zip is ours", signing.check(SIGNED, [PUB]) is True)
check("...with a second key on the list too (changing keys)", signing.check(SIGNED, [THEIR_PUB, PUB]) is True)
check("no key set up: nothing is checked, as before", signing.check(PLAIN, []) is False and signing.on([]) is False)
check("an unsigned zip is refused, and says what to do: %s" % refused(PLAIN, [PUB])[:60], "isn't signed" in refused(PLAIN, [PUB])
      and "sudo scoreboard install" in refused(PLAIN, [PUB]))
check("signed by somebody else: refused", "signature isn't" in refused(sign_zip.signed(PLAIN, THEIRS), [PUB]))
sig = sign_zip.sign(b"hello", OURS)
check("one bit different in the signature, or the message: no", signing.signature_ok(b"hello", sig, PUB)
      and not signing.signature_ok(b"hello", bytes([sig[0] ^ 1]) + sig[1:], PUB) and not signing.signature_ok(b"hellp", sig, PUB))
check("...nor one that's the wrong length, nought, or bigger than the key", not any(signing.signature_ok(b"hello", s, PUB) for s in (
    b"", sig[:-1], sig + b"\0", b"\0" + sig, b"\0" * len(sig), b"\xff" * len(sig), (int.from_bytes(sig, "big") + n).to_bytes(len(sig) + 1, "big"))))
k = (n.bit_length() + 7) // 8
tail = signing._SHA256_INFO + hashlib.sha256(b"hello").digest()
# the key used on a block of our choosing (raw: "decrypt" is the same sum), as a forger with luck might manage
for what, block in (("the right block", b"\x00\x01" + b"\xff" * (k - len(tail) - 3) + b"\x00" + tail), ("too little padding and rubbish after the hash", b"\x00\x01" + b"\xff" * 8 + b"\x00" + tail),
                    ("the hash on its own at the end", b"\x00" * (k - 32) + tail[-32:]),
                    ("the right shape for another message", b"\x00\x01" + b"\xff" * (k - len(tail) - 3) + b"\x00"
                     + tail[:-32] + hashlib.sha256(b"goodbye").digest())):
    raw = os.path.join(tmp, "raw")
    with open(raw, "wb") as f:
        f.write(block.ljust(k, b"\x41"))
    r = subprocess.run(["openssl", "pkeyutl", "-decrypt", "-inkey", os.path.join(tmp, "ours"), "-pkeyopt", "rsa_padding_mode:none", "-in", raw],
                       capture_output=True)
    want = what == "the right block"
    check("made with the real key, %s: %s" % (what, "yes" if want else "no"), r.returncode == 0 and len(r.stdout) == k
          and signing.signature_ok(b"hello", r.stdout, PUB) is want)
for bad, why in ((WEAK_PUB, "a 1024-bit key"), ("-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----", "a damaged key"), ("", "nothing"),
                 (OURS, "the private key by mistake")):
    try:
        signing.public_key(bad)
        check("%s isn't taken as a key" % why, False)
    except ValueError:
        check("%s isn't taken as a key" % why, True)


# ------------------------------------------------------------------ the zip changed after it was signed
def rebuilt(change):
    out = []
    with zipfile.ZipFile(io.BytesIO(SIGNED)) as z:
        for i in z.infolist():
            out.append((i.filename, z.read(i)))
    return zipped(change(out))


swap = lambda name, text: rebuilt(lambda fs: [(a, text if a.endswith(name) else b) for a, b in fs])      # noqa: E731
check("the zip packed again with the same files is still ours", signing.check(rebuilt(lambda fs: fs), [PUB]) is True)
for label, data in (
        ("a file changed", swap("app.py", b"import os\n")),
        ("a file added", zipped([("pi-scoreboard/scoreboard/evil.py", "x")], SIGNED)),
        ("a file added outside the folder", zipped([("evil.py", "x")], SIGNED)),
        ("a file taken out", rebuilt(lambda fs: [f for f in fs if not f[0].endswith("VERSION")])),
        ("a file renamed", rebuilt(lambda fs: [(a.replace("app.py", "apq.py"), b) for a, b in fs])),
        ("the list changed to match", None)):
    if data is None:
        new = swap("app.py", b"import os\n")
        base = rebuilt(lambda fs: [(a, b"import os\n" if a.endswith("app.py") else b) for a, b in fs if not signing._is_ours(a)])
        with zipfile.ZipFile(io.BytesIO(SIGNED)) as z:
            old_sig = z.read("pi-scoreboard/SIGNED.sig")
        data = zipped([("pi-scoreboard/SIGNED", signing.make_list(base)), ("pi-scoreboard/SIGNED.sig", old_sig)], base)
    check("%s: refused" % label, refused(data, [PUB]) != "")
import warnings  # noqa: E402
with warnings.catch_warnings():
    warnings.simplefilter("ignore")                            # (zipfile's own warning about the same name twice)
    twice = zipped([("pi-scoreboard/scoreboard/app.py", "import os\n")], SIGNED)
    lists = zipped([("SIGNED", "x"), ("SIGNED.sig", "00")], SIGNED)
check("the same file in it twice, the second one bad: refused", "twice" in refused(twice, [PUB]))
check("a second list beside ours: refused", refused(lists, [PUB]) != "")
check("a list with no signature: refused", refused(rebuilt(lambda fs: [f for f in fs if not f[0].endswith(".sig")]), [PUB]) != "")
check("a signature that's rubbish: refused", "can't be read" in refused(swap("SIGNED.sig", "zz"), [PUB]))
try:
    signing.check(b"not a zip", [PUB])
    check("not a zip at all: said as that", False)
except zipfile.BadZipFile:
    check("not a zip at all: said as that", True)


# ------------------------------------------------------------------ the release workflow's tool
def tool(path, key, keys):
    code = ("import sys; sys.path[:0] = [%r, %r]\nfrom scoreboard import signing\nsigning.KEYS = %r\nimport sign_zip\n"
            "sign_zip.main([%r])" % (ROOT, os.path.join(ROOT, "tools"), tuple(keys), path))
    env = dict(os.environ)
    env.pop("SIGNING_KEY", None)
    if key:
        env["SIGNING_KEY"] = key
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def fresh():
    p = os.path.join(tmp, "dist", "pi-scoreboard-2096.1.1.1.zip")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(PLAIN)
    with open(os.path.join(tmp, "dist", "SHA256SUMS"), "w") as f:
        f.write("%s  other.zip\n%s  %s\n" % ("0" * 64, hashlib.sha256(PLAIN).hexdigest(), os.path.basename(p)))
    return p


p = fresh()
code, out = tool(p, OURS, [PUB])
data = open(p, "rb").read()
sums = open(os.path.join(tmp, "dist", "SHA256SUMS")).read()
check("the tool signs it: a board takes it", code == 0 and signing.check(data, [PUB]))
check("...and SHA256SUMS has the signed zip's checksum, once, with the other line kept", sums.count("pi-scoreboard-") == 1
      and hashlib.sha256(data).hexdigest() in sums and "other.zip" in sums)
code, out = tool(fresh(), "\r\n" + OURS.replace("\n", "\r\n") + "\r\n", [PUB])
check("...a key pasted with Windows line ends works too", code == 0 and signing.check(open(p, "rb").read(), [PUB]))
code, out = tool(fresh(), "", [PUB])
check("no secret: it stops, so no release goes out unsigned (%s)" % out.strip()[:50], code != 0 and "SIGNING_KEY" in out)
code, out = tool(fresh(), THEIRS, [PUB])
check("the wrong key: it stops too", code != 0 and open(p, "rb").read() == PLAIN)
code, out = tool(fresh(), "-----BEGIN PRIVATE KEY-----\nSECRETSTUFF\n-----END PRIVATE KEY-----", [PUB])
check("a damaged key: it stops, and never prints it", code != 0 and "SECRETSTUFF" not in out)
code, out = tool(fresh(), "", [])
check("signing not set up: nothing changes and it says so", code == 0 and open(p, "rb").read() == PLAIN and "isn't set up" in out)

# ------------------------------------------------------------------ a real update, in a copy of the board
board = os.path.join(tmp, "board")
subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_package.py"), os.path.join(tmp, "pkg")], check=True, capture_output=True)
with open(os.path.join(tmp, "pkg", "pi-scoreboard.zip"), "rb") as f:
    PACKAGE = f.read()
with zipfile.ZipFile(io.BytesIO(PACKAGE)) as z:
    z.extractall(tmp)
os.rename(os.path.join(tmp, "pi-scoreboard"), board)
with open(os.path.join(board, "scoreboard", "signing.py"), "a") as f:
    f.write("\n\nKEYS = (%r,)       # (the test's own)\n" % PUB)


def package(ver, evil=False):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(PACKAGE)) as z, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as o:
        for i in z.infolist():
            b = z.read(i)
            if i.filename.endswith("/VERSION"):
                b = (ver + "\n").encode()
            if i.filename.endswith("/scoreboard/signing.py"):
                b += ("\n\nKEYS = (%r,)\n" % PUB).encode()
            if evil and i.filename == "pi-scoreboard/main.py":
                b = b"open(%r, 'w').write('in')\n" % os.path.join(tmp, "pwned").encode() + b
            o.writestr(i.filename, b)
    return out.getvalue()


def pack(ver):
    return zipped([("pi-scoreboard-premium/PACK.json", json.dumps({"name": "pi-scoreboard-premium", "version": ver, "requires": "2026.1.1.1"})),
                   ("pi-scoreboard-premium/scoreboard/zz_test_extra.py", "X = 1\n")])


def put_in(data, *args, answer=None):
    """`scoreboard install`, as root would run it (the root check stepped round: tests aren't)."""
    z = os.path.join(tmp, "in.zip")
    with open(z, "wb") as f:
        f.write(data)
    code = ("import os, sys; os.geteuid = lambda: 0\nfrom scoreboard import cli\nsys.exit(cli.main(['install', %r] + %r))" % (z, list(args)))
    r = subprocess.run([sys.executable, "-c", code], cwd=board, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, SCOREBOARD_SERVICE="scoreboard-test-not-a-service"))
    return r.returncode, r.stdout + r.stderr


r = subprocess.run(["sh", "-c", "cd %s && SCOREBOARD_FROM=\"$PWD\"; export SCOREBOARD_FROM; cd %s && exec %s -c \"import os, sys; os.geteuid = "
                    "lambda: 0; from scoreboard import cli; sys.exit(cli.main(['install', 'nothere.zip']))\"" % (tmp, board, sys.executable)],
                   capture_output=True, text=True)
from scoreboard import cli  # noqa: E402
check("a zip named without its folder is looked for where you are (%s)" % r.stdout.strip()[-40:], os.path.join(tmp, "nothere.zip") in r.stdout
      and 'SCOREBOARD_FROM="$PWD"' in cli.wrapper_text())
installed = lambda: open(os.path.join(board, "VERSION")).read().strip()        # noqa: E731
was = installed()
code, out = put_in(package("2096.2.1.1", evil=True))
check("somebody's own zip, no yes: not installed, and none of it was run (%s)" % out.strip().splitlines()[0][:52], code == 1
      and installed() == was and not os.path.exists(os.path.join(tmp, "pwned")))
r = subprocess.run([sys.executable, "-c", "from scoreboard import updater\nok, st = updater.install(open(%r, 'rb').read(), 'config.yaml')\n"
                    "print(ok, st)" % os.path.join(tmp, "in.zip")], cwd=board, capture_output=True, text=True)
check("...and the updater itself, which the control page uses, refuses it", r.stdout.startswith("False") and "isn't signed" in r.stdout
      and installed() == was and not os.path.exists(os.path.join(tmp, "pwned")))
code, out = put_in(sign_zip.signed(package("2096.2.1.1"), OURS))
check("ours, signed: installed, and it says so", code == 0 and installed() == "2096.2.1.1" and "Signed by Floodlight Scoreboard" in out)
check("...SIGNED isn't left in the board's folder", not os.path.exists(os.path.join(board, "SIGNED")) and not os.path.exists(os.path.join(board, "SIGNED.sig")))
code, out = put_in(package("2096.2.1.2"), "--unsigned")
check("your own changed version goes in with --unsigned", code == 0 and installed() == "2096.2.1.2")
code, out = put_in(pack("2096.2.1.1"))
check("an unsigned pack: refused", code == 1 and not os.path.isdir(os.path.join(board, "premium")))
code, out = put_in(sign_zip.signed(pack("2096.2.1.1"), OURS))
check("a signed one: installed", code == 0 and os.path.exists(os.path.join(board, "premium", "PACK.json"))
      and not os.path.exists(os.path.join(board, "premium", "SIGNED")))

shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
