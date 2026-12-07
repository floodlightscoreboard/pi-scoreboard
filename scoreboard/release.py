# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Updates from GitHub Releases: what `sudo scoreboard update` and Health › Update › Check for updates use.

Each version is a GitHub release (tag v2026.11.18.1) with two files attached: the package,
pi-scoreboard-<version>.zip, and SHA256SUMS. A tag ending in -beta is a pre-release, offered only on
the beta channel. Before anything is installed:

  - the zip's SHA-256 must match the line for it in SHA256SUMS (so a cut-off or damaged download is
    never installed), and the VERSION inside the zip must be the release's version;
  - then it goes through the same install as a zip sent from the Update page (updater.install): test
    compile, backup, test start with your settings, and the boot guard watching its first starts.

Settings (config.yaml, all optional):

    updates:
      repo: FloodlightScoreboard/pi-scoreboard   # where the releases are
      channel: stable                            # or beta

While the repository is private, the board needs a read-only GitHub token to see it:
`sudo scoreboard token <token>` keeps it in data/github_token (never in a backup, never shown).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Dict, List, Optional, Tuple

from .version import ROOT, version

DEFAULT_REPO = "FloodlightScoreboard/pi-scoreboard"
DEFAULT_PACK_REPO = "floodlightscoreboard/Pi-Scoreboard-Premium"    # the premium pack's releases
API = os.environ.get("SCOREBOARD_RELEASES_API", "https://api.github.com")
TOKEN_FILE = os.path.join(ROOT, "data", "github_token")
TIMEOUT = 20
ASSET = re.compile(r"^pi-scoreboard(-[0-9][0-9A-Za-z.\-]*)?\.zip$")
PACK_ASSET = re.compile(r"^pi-scoreboard-premium(-[0-9][0-9A-Za-z.\-]*)?\.zip$")
SUMS = "SHA256SUMS"


class ReleaseError(Exception):
    """Something a person can act on, in words for them."""


def parse_version(v: str) -> Tuple[int, ...]:
    """'v2026.11.18.1-beta' -> (2026, 11, 18, 1). Unreadable -> ()."""
    v = (v or "").strip().lstrip("vV").split("-")[0].split("+")[0]
    try:
        return tuple(int(p) for p in v.split(".") if p != "")
    except ValueError:
        return ()


def settings(cfg: Optional[dict], pack: bool = False) -> Tuple[str, str]:
    u = (cfg or {}).get("updates") or {}
    if not isinstance(u, dict):
        u = {}
    repo = str((u.get("premiumRepo") or DEFAULT_PACK_REPO) if pack else (u.get("repo") or DEFAULT_REPO)).strip().strip("/")
    channel = "beta" if str(u.get("channel", "stable")).lower() == "beta" else "stable"
    return repo, channel


def token() -> Optional[str]:
    t = os.environ.get("SCOREBOARD_GITHUB_TOKEN")
    if t:
        return t.strip()
    try:
        with open(TOKEN_FILE, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def save_token(value: Optional[str]):
    if not value:
        try:
            os.remove(TOKEN_FILE)
        except OSError:
            pass
        return
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    fd = os.open(TOKEN_FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value.strip() + "\n")
    os.replace(TOKEN_FILE + ".tmp", TOKEN_FILE)


GITHUB_HOSTS = ("api.github.com", "github.com")


def _is_github(url: str) -> bool:
    from urllib.parse import urlparse
    u, api = urlparse(url), urlparse(API)
    if u.scheme == "https" and (u.hostname or "").lower() in GITHUB_HOSTS:
        return True
    return bool(u.netloc) and u.scheme == api.scheme and u.netloc == api.netloc     # (a pretend GitHub in tests)


def _headers(accept="application/vnd.github+json", url: str = API) -> Dict[str, str]:
    """The GitHub token goes to GitHub and nowhere else (not the licence server, not a download host)."""
    h = {"Accept": accept, "User-Agent": "pi-scoreboard/%s" % version()}
    if _is_github(url):
        h["X-GitHub-Api-Version"] = "2022-11-28"
        t = token()
        if t:
            h["Authorization"] = "Bearer " + t
    return h


def _get(url: str, accept="application/vnd.github+json", limit: Optional[int] = None):
    import requests
    if not _is_github(url):
        return _get_plain(url, limit)
    try:
        r = requests.get(url, headers=_headers(accept, url), timeout=TIMEOUT, stream=limit is not None)
    except requests.exceptions.RequestException as e:
        raise ReleaseError("Couldn't reach GitHub (%s). Check the board's internet connection."
                           % type(e).__name__)
    if r.status_code in (401, 403) and "rate limit" in r.text.lower():
        raise ReleaseError("GitHub says too many checks from this address; try again in an hour.")
    if r.status_code == 401:
        raise ReleaseError("GitHub didn't accept the board's token. Set a new one: sudo scoreboard token <token>")
    if r.status_code == 404:
        if token() is None and os.path.exists(TOKEN_FILE) and not os.access(TOKEN_FILE, os.R_OK):
            # (22 Nov 2026: `scoreboard update --check` without sudo can't read the token, which only root can)
            raise ReleaseError("The board's GitHub token can only be read as root. Run it with sudo: "
                               "sudo scoreboard update --check")
        raise ReleaseError("GitHub has no releases the board can see at that address. If the repository is "
                           "private, the board needs a token: sudo scoreboard token <token>")
    if r.status_code != 200:
        raise ReleaseError("GitHub answered %d." % r.status_code)
    if limit is None:
        return r
    data = bytearray()
    for chunk in r.iter_content(64 * 1024):
        data += chunk
        if len(data) > limit:
            raise ReleaseError("The download is far bigger than a scoreboard package; not installed.")
    return bytes(data)


def _get_plain(url: str, limit: Optional[int]) -> bytes:
    """A download from somewhere that isn't GitHub (the licence server's signed link): no token sent."""
    import requests
    try:
        r = requests.get(url, headers=_headers("application/octet-stream", url), timeout=TIMEOUT, stream=True)
    except requests.exceptions.RequestException as e:
        raise ReleaseError("Couldn't reach the download (%s). Check the board's internet connection."
                           % type(e).__name__)
    if r.status_code == 403:
        raise ReleaseError("The download link ran out. Check for updates again.")
    if r.status_code != 200:
        raise ReleaseError("The download answered %d." % r.status_code)
    data = bytearray()
    for chunk in r.iter_content(64 * 1024):
        data += chunk
        if limit is not None and len(data) > limit:
            raise ReleaseError("The download is far bigger than a scoreboard package; not installed.")
    return bytes(data)


def _pick(rel: dict, pack: bool = False) -> Tuple[Optional[dict], Optional[dict]]:
    pat = PACK_ASSET if pack else ASSET
    zips = [a for a in rel.get("assets") or [] if isinstance(a, dict) and pat.match(str(a.get("name", "")))]
    sums = next((a for a in rel.get("assets") or [] if isinstance(a, dict) and a.get("name") == SUMS), None)
    return (zips[0] if zips else None), sums


def releases(repo: str, pack: bool = False) -> List[dict]:
    """The repository's releases that carry a package (or a premium pack), newest version first."""
    r = _get("%s/repos/%s/releases?per_page=30" % (API, repo))
    try:
        items = r.json()
    except ValueError:
        raise ReleaseError("GitHub's answer couldn't be read.")
    out = []
    for rel in items if isinstance(items, list) else []:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        z, s = _pick(rel, pack)
        v = parse_version(str(rel.get("tag_name", "")))
        if z and v:
            out.append({"version": ".".join(map(str, v)), "key": v, "tag": rel.get("tag_name"),
                        "beta": bool(rel.get("prerelease")), "notes": str(rel.get("body") or "")[:4000],
                        "published": rel.get("published_at"), "zip": z, "sums": s,
                        "page": rel.get("html_url"), "pack": pack})
    out.sort(key=lambda x: x["key"], reverse=True)
    return out


def check(cfg: Optional[dict] = None, want: Optional[str] = None, pack: bool = False,
          board_version: Optional[str] = None) -> dict:
    """What's installed, and the release to go to: the newest on this channel, or `want`. For the premium
    pack (`pack`), the newest pack made for this board's version or an earlier one."""
    repo, channel = settings(cfg, pack)
    from . import licence
    if pack and licence.ready(cfg):
        return _check_licence(cfg, channel, board_version)
    if pack:
        from .updater import pack_version
        have = pack_version() or ""
        top = parse_version(board_version or version())
    else:
        have, top = version(), None
    rels = releases(repo, pack)
    if want:
        target = next((r for r in rels if r["key"] == parse_version(want)), None)
        if target is None:
            raise ReleaseError("There's no release %s at %s." % (want, repo))
    else:
        target = next((r for r in rels if (channel == "beta" or not r["beta"]) and (top is None or r["key"] <= top)),
                      None)
        if target is None:
            raise ReleaseError("No %sreleases yet at %s." % ("premium pack " if pack else "", repo))
    newer = target["key"] > parse_version(have) if have else True
    return {"repo": repo, "channel": channel, "installed": have or None, "latest": target["version"],
            "newer": newer, "beta": target["beta"], "notes": target["notes"], "page": target["page"],
            "release": target, "pack": pack}


def _check_licence(cfg: Optional[dict], channel: str, board_version: Optional[str]) -> dict:
    """The premium pack from the licence server (this board is linked to a Premium membership)."""
    from . import licence
    from .updater import pack_version
    try:
        p = licence.latest(cfg, board_version or version(), channel)
    except licence.LicenceError as e:
        raise ReleaseError(str(e))
    key = parse_version(str(p.get("version", "")))
    if not key or not re.fullmatch(r"[0-9a-fA-F]{64}", str(p.get("sha256", ""))):
        raise ReleaseError("The licence server's answer couldn't be read.")
    have = pack_version() or ""
    name = str(p.get("name") or "pi-scoreboard-premium-%s.zip" % p["version"])
    rel = {"version": ".".join(map(str, key)), "key": key, "tag": p["version"], "beta": bool(p.get("beta")),
           "notes": str(p.get("notes") or "")[:4000], "published": None, "page": None, "pack": True,
           "zip": {"name": name, "url": str(p["url"]), "size": int(p.get("size") or 0)}, "sums": None,
           "sha256": str(p["sha256"]).lower(), "source": "licence"}
    return {"repo": "Premium", "channel": channel, "installed": have or None, "latest": rel["version"],
            "newer": key > parse_version(have) if have else True, "beta": rel["beta"], "notes": rel["notes"],
            "page": None, "release": rel, "pack": True, "source": "licence"}


def source(info: dict) -> str:
    """Where a release comes from, for the install steps: github.com/owner/repo, or the Premium server."""
    return "the Premium server" if info.get("source") == "licence" else "github.com/%s" % info["repo"]


def sha256_for(sums_text: str, name: str) -> Optional[str]:
    for line in sums_text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
    return None


def download(rel: dict, steps: List[str], limit: int) -> bytes:
    """The release's zip, checked against its SHA256SUMS (or the licence server's SHA-256) and its own VERSION."""
    import io
    import zipfile
    z, s = rel["zip"], rel["sums"]
    if rel.get("sha256"):
        want = rel["sha256"]
    elif not s:
        raise ReleaseError("Release %s has no SHA256SUMS file, so it can't be checked; not installed."
                           % rel["version"])
    else:
        want = sha256_for(_get(s["url"], "application/octet-stream", 64 * 1024).decode("utf-8", "replace"),
                          z["name"])
    if not want:
        raise ReleaseError("SHA256SUMS in release %s has no line for %s; not installed." % (rel["version"], z["name"]))
    steps.append("Downloading %s (%.1f MB)" % (z["name"], (z.get("size") or 0) / 1e6))
    data = _get(z["url"], "application/octet-stream", limit)
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise ReleaseError("The download doesn't match its checksum (damaged or cut short); not installed. "
                           "Try again.")
    steps.append("Checksum matches (SHA-256 %s...)" % got[:12])
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        if rel.get("pack"):
            import json
            inside = next((n for n in zf.namelist() if n.endswith("PACK.json") and n.count("/") <= 1), None)
            v = str(json.loads(zf.read(inside)).get("version") or "") if inside else ""
        else:
            inside = next((n for n in zf.namelist() if n.endswith("VERSION") and n.count("/") <= 1), None)
            v = zf.read(inside).decode("utf-8", "replace").strip() if inside else ""
    except (zipfile.BadZipFile, ValueError):
        raise ReleaseError("The download isn't a zip; not installed.")
    if parse_version(v) != rel["key"]:
        raise ReleaseError("The zip says it's version %s, not %s; not installed." % (v or "unknown", rel["version"]))
    return data


def summary(info: dict) -> str:
    what = "Premium pack" if info.get("pack") else "Version"
    if info["newer"] and info.get("installed"):
        return "%s %s is available (you have %s)." % (what, info["latest"], info["installed"])
    if info["newer"]:
        return "%s %s is available." % (what, info["latest"])
    return "You have the latest %s (%s)." % ("premium pack" if info.get("pack") else "version", info["installed"])


def as_json(info: dict) -> str:
    out = {k: v for k, v in info.items() if k != "release"}
    return json.dumps(out)
