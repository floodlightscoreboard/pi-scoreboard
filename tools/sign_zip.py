#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Sign a release's zip (scoreboard/signing.py says how and why). The release workflows run it, for the board and
for the Premium pack, with the private key in the SIGNING_KEY environment variable:

    python3 tools/sign_zip.py dist/pi-scoreboard-2026.12.24.1.zip

It adds SIGNED and SIGNED.sig to the zip, puts the zip's new SHA-256 in SHA256SUMS beside it, and checks the
result the way a board will. With keys in scoreboard/signing.py and no SIGNING_KEY, or the wrong one, it stops:
an unsigned release is one that no board would install. With no keys there yet it changes nothing.

Needs openssl, which GitHub's machines have.
"""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scoreboard import signing  # noqa: E402


def sign(message: bytes, key_pem: str) -> bytes:
    with tempfile.TemporaryDirectory() as d:              # (the folder is this user's alone)
        key, msg = os.path.join(d, "key"), os.path.join(d, "msg")
        with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
            f.write(key_pem.replace("\r", "").strip() + "\n")        # (pasted on Windows: its line ends)
        with open(msg, "wb") as f:
            f.write(message)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-sign", key, msg], capture_output=True)
    if r.returncode != 0:
        sys.exit("openssl couldn't sign with SIGNING_KEY. It should be the whole private key, from "
                 "-----BEGIN to END-----.")                 # (never openssl's own words: they can quote the key)
    return r.stdout


def signed(data: bytes, key_pem: str) -> bytes:
    """The zip with SIGNED and SIGNED.sig in its top folder."""
    listed = signing.make_list(data)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if any(signing._is_ours(n) for n in zf.namelist()):
            sys.exit("That zip is signed already.")
        tops = {n.split("/", 1)[0] for n in zf.namelist()}
    prefix = tops.pop() + "/" if len(tops) == 1 else ""
    buf = io.BytesIO(data)
    with zipfile.ZipFile(buf, "a", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(prefix + signing.LIST, listed)
        zf.writestr(prefix + signing.SIG, sign(listed, key_pem).hex() + "\n")
    return buf.getvalue()


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    path = argv[0]
    if not signing.on():
        print("Signing isn't set up yet (no key in scoreboard/signing.py): %s stays unsigned." % os.path.basename(path))
        return
    key = os.environ.get("SIGNING_KEY", "")
    if not key.strip():
        sys.exit("No SIGNING_KEY secret in this repository, so the release can't be signed, and boards refuse an "
                 "unsigned one. Add it (RELEASING.md, Signing) and run this again.")
    with open(path, "rb") as f:
        data = signed(f.read(), key)
    try:
        signing.check(data)
    except signing.NotSigned:
        sys.exit("SIGNING_KEY isn't the private half of a key in scoreboard/signing.py: no board would install this.")
    with open(path, "wb") as f:
        f.write(data)
    name, sums = os.path.basename(path), os.path.join(os.path.dirname(os.path.abspath(path)), "SHA256SUMS")
    lines = []
    if os.path.exists(sums):
        with open(sums, encoding="utf-8") as f:
            lines = [ln.rstrip("\n") for ln in f if ln.strip() and ln.split()[-1].lstrip("*") != name]
    with open(sums, "w", encoding="utf-8") as f:
        f.write("\n".join(lines + ["%s  %s" % (hashlib.sha256(data).hexdigest(), name)]) + "\n")
    print("Signed %s" % name)


if __name__ == "__main__":
    main(sys.argv[1:])
