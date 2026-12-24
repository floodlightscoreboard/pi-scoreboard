# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Is this zip one of ours? (24 Dec 2026)

An update installs with full control of the Pi. Its SHA-256 only shows that a download arrived whole: the
checksum sits beside the zip, so whoever could change one could change the other, and a zip sent from the
control page had no check at all. So each release now carries a signature that only the release key can make:

    pi-scoreboard/SIGNED         a list: every file in the zip and its SHA-256
    pi-scoreboard/SIGNED.sig     that list, signed (RSA, PKCS #1 v1.5, SHA-256; in hex)

The board has the public half of the key, below. Before anything is installed, from the control page, from
GitHub or from the Premium server, the signature must be right, every file must be the one on the list, and
there must be no file that isn't. The signature is inside the zip, so it travels with it whichever way it comes.

Someone who changes the code can still install their own zip over SSH: `sudo scoreboard install my.zip`.

The private half is the SIGNING_KEY secret of the two repositories (RELEASING.md, "Signing"). On since 2026.12.24.2,
the first signed release. With no key in KEYS (a copy of the code with its own releases, say), nothing is checked.

Standard library only, and no openssl needed on the Pi: checking an RSA signature is one pow().
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import re
import zipfile
from typing import Dict, List, Optional, Sequence, Tuple

# The public keys a release may be signed with, as `openssl rsa -pubout` prints them. More than one while
# changing keys: a release signed with the old key brings the new one (RELEASING.md).
KEYS: Tuple[str, ...] = ("""\
-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEArMGwxgnP+jg5kNj9YGgK
f97AzKWAjEqLCpD02sOA/RcWZwUXRNV1k7QtqmdBvkiwCaEnV5ekpKoJYZ+oI5sH
r5QEVrHHN7GPo8dju7xFFIrj6LrknK0USgvbUMD+84K6EgIQPE6JONRFPCxqFMNO
rjUs4ijm85hJQN13WL7YVBPIbaXzNNi27jYjDforCEVuOUQPyAt0AsNYwj0LyMV1
d0wPnulRAw+5UieHI5eXWCzM/92Jg107FByBW4E0i9PCPxXqZBsm8P3vbvTbM2Mq
h+m+Wk92KvJye7dJY1Upp+y2LvGVZTy5LLV2SQj4CRHPptsLgdR2vNhA2QfpZtHb
DhIpS7nXYrTPujO7AqPwGWzOZZIsSusLLm7CucOTF74Gb2cKnqfAscYJ5Y7cxlEs
v+FptC3p9gtpaHGkTYCU9HLOI8OHOySFVQIXBcSI/AyFKR6C53bZ2C8rt7RU89QL
5kYDxMeEwDXJ5L0Nm5PIpOgjhr0evo3H+uQ3mJ/VtUOZAgMBAAE=
-----END PUBLIC KEY-----
""",)          # made 24 Dec 2026

LIST = "SIGNED"
SIG = "SIGNED.sig"
HEAD = "Floodlight Scoreboard package 1"
MAX_BYTES = 200 * 1024 * 1024
MIN_BITS = 2048
_SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")      # DigestInfo: "a SHA-256 follows"

HOW = "If you made this zip yourself, install it on the Pi over SSH: sudo scoreboard install <file>"


class NotSigned(Exception):
    """In words for the person installing it."""


def on(keys: Optional[Sequence[str]] = None) -> bool:
    return bool(KEYS if keys is None else keys)


# ------------------------------------------------------------------ the key and the signature
def _der(data: bytes, at: int, tag: int) -> Tuple[bytes, int]:
    """One DER value of the kind expected at `at`: (its contents, where the next one starts)."""
    if at + 2 > len(data) or data[at] != tag:
        raise ValueError("not a public key")
    n, at = data[at + 1], at + 2
    if n & 0x80:
        k = n & 0x7F
        if not 1 <= k <= 4 or at + k > len(data):
            raise ValueError("not a public key")
        n, at = int.from_bytes(data[at:at + k], "big"), at + k
    if at + n > len(data):
        raise ValueError("not a public key")
    return data[at:at + n], at + n


def public_key(pem: str) -> Tuple[int, int]:
    """(modulus, exponent) from a PEM public key (SubjectPublicKeyInfo, RSA)."""
    m = re.search(r"-----BEGIN PUBLIC KEY-----(.+?)-----END PUBLIC KEY-----", pem, re.S)
    if not m:
        raise ValueError("not a public key")
    der = base64.b64decode("".join(m.group(1).split()), validate=True)
    outer, _ = _der(der, 0, 0x30)
    _, at = _der(outer, 0, 0x30)                         # the algorithm
    bits, _ = _der(outer, at, 0x03)
    inner, _ = _der(bits[1:], 0, 0x30)                   # (the first byte: no unused bits)
    n, at = _der(inner, 0, 0x02)
    e, _ = _der(inner, at, 0x02)
    n, e = int.from_bytes(n, "big"), int.from_bytes(e, "big")
    if n.bit_length() < MIN_BITS or e < 65537 or not e & 1:
        raise ValueError("that key is too weak")
    return n, e


def signature_ok(message: bytes, sig: bytes, pem: str) -> bool:
    """The whole padded block is worked out and compared, never read out of the signature (the shortcut that
    has let forged ones through elsewhere)."""
    n, e = public_key(pem)
    k = (n.bit_length() + 7) // 8
    s = int.from_bytes(sig, "big")
    if len(sig) != k or s >= n:
        return False
    tail = _SHA256_INFO + hashlib.sha256(message).digest()
    want = b"\x00\x01" + b"\xff" * (k - len(tail) - 3) + b"\x00" + tail
    return hmac.compare_digest(pow(s, e, n).to_bytes(k, "big"), want)


# ------------------------------------------------------------------ the list of files
def _is_ours(name: str) -> bool:
    """SIGNED or SIGNED.sig, in the zip's top folder."""
    return name.count("/") <= 1 and name.rsplit("/", 1)[-1] in (LIST, SIG)


def _hashes(zf: zipfile.ZipFile) -> Dict[str, str]:
    """Every file in the zip but the two of ours -> its SHA-256. The same name twice is refused: the one that
    was checked mightn't be the one that's installed."""
    out: Dict[str, str] = {}
    seen, total = set(), 0
    for info in zf.infolist():
        name = info.filename
        if name in seen or "\n" in name or "\r" in name:
            raise NotSigned("This zip has a file in it twice, or one with an odd name, so it wasn't installed.")
        seen.add(name)
        total += info.file_size
        if total > MAX_BYTES:
            raise NotSigned("This zip is far bigger than a scoreboard package, so it wasn't installed.")
        if info.is_dir() or _is_ours(name):
            continue
        h = hashlib.sha256()
        with zf.open(info) as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
        out[name] = h.hexdigest()
    return out


def make_list(data: bytes) -> bytes:
    """What the release workflow signs (tools/sign_zip.py)."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        files = _hashes(zf)
    return "\n".join([HEAD] + ["%s  %s" % (files[n], n) for n in sorted(files)] + [""]).encode("utf-8")


def check(data: bytes, keys: Optional[Sequence[str]] = None) -> bool:
    """True when the zip is signed with one of our keys and holds exactly the files that were signed; False when
    signing isn't set up (no keys). Anything else raises NotSigned. A file that isn't a zip raises BadZipFile."""
    keys = KEYS if keys is None else keys
    if not keys:
        return False
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        lists = [n for n in names if _is_ours(n) and n.endswith(LIST)]
        sigs = [n for n in names if _is_ours(n) and n.endswith(SIG)]
        if len(lists) != 1 or len(sigs) != 1:
            raise NotSigned("This zip isn't signed by Floodlight Scoreboard, so it wasn't installed. " + HOW)
        if zf.getinfo(lists[0]).file_size > 4 << 20 or zf.getinfo(sigs[0]).file_size > 8192:
            raise NotSigned("This zip's signature can't be read, so it wasn't installed.")
        listed = zf.read(lists[0])
        try:
            sig = bytes.fromhex(zf.read(sigs[0]).decode("ascii").strip())
        except ValueError:
            raise NotSigned("This zip's signature can't be read, so it wasn't installed.")
        if not any(signature_ok(listed, sig, k) for k in keys):
            raise NotSigned("This zip's signature isn't Floodlight Scoreboard's, so it wasn't installed. " + HOW)
        lines: List[str] = listed.decode("utf-8").split("\n")
        want = {}
        for ln in lines[1:]:
            if ln:
                digest, _, name = ln.partition("  ")
                want[name] = digest
        if lines[0] != HEAD or _hashes(zf) != want:
            raise NotSigned("This zip has been changed since it was signed, so it wasn't installed.")
    return True
