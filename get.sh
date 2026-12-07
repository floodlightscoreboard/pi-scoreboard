#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
#
# Install the Pi Floodlight Scoreboard on a new Raspberry Pi, from the latest GitHub release:
#
#   curl -fsSL https://raw.githubusercontent.com/FloodlightScoreboard/pi-scoreboard/main/get.sh | sudo bash
#
# While the repository is private, give it a read-only token (and fetch this script with it too):
#
#   curl -fsSL -H "Authorization: Bearer $TOKEN" \
#     https://raw.githubusercontent.com/FloodlightScoreboard/pi-scoreboard/main/get.sh | sudo GITHUB_TOKEN=$TOKEN bash
#
# It downloads the release's zip, checks it against the release's SHA256SUMS, unpacks it to
# ~/pi-scoreboard for the user who ran sudo, and runs install.sh. A board that's already installed is
# left alone: update it with  sudo scoreboard update
set -euo pipefail

REPO="${SCOREBOARD_REPO:-FloodlightScoreboard/pi-scoreboard}"
API="${SCOREBOARD_RELEASES_API:-https://api.github.com}"
OWNER="${SUDO_USER:-pi}"
HOME_DIR="$(getent passwd "$OWNER" | cut -d: -f6 || true)"
DEST="${SCOREBOARD_DIR:-${HOME_DIR:-/home/pi}/pi-scoreboard}"

if [[ $EUID -ne 0 ]]; then
  echo "Please run it with sudo (see the top of this script)."; exit 1
fi
if [[ -f "$DEST/config.yaml" ]]; then
  echo "There's already a scoreboard in $DEST. To update it:  sudo scoreboard update"; exit 0
fi
command -v python3 >/dev/null || { apt-get update -y && apt-get install -y python3; }
command -v curl >/dev/null || { apt-get update -y && apt-get install -y curl; }

AUTH=()
if [[ -n "${GITHUB_TOKEN:-}" ]]; then AUTH=(-H "Authorization: Bearer $GITHUB_TOKEN"); fi
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "==> Finding the latest release of $REPO"
curl -fsSL "${AUTH[@]}" -H "Accept: application/vnd.github+json" "$API/repos/$REPO/releases?per_page=30" -o "$WORK/releases.json" \
  || { echo "Couldn't read the releases. Is the repository private? Then set GITHUB_TOKEN (see the top of this script)."; exit 1; }
read -r VERSION ZIP_NAME ZIP_URL SUMS_URL < <(python3 - "$WORK/releases.json" <<'EOF'
import json, re, sys
rels = json.load(open(sys.argv[1]))
def key(r):
    v = str(r.get("tag_name", "")).lstrip("vV").split("-")[0]
    try:
        return tuple(int(p) for p in v.split("."))
    except ValueError:
        return ()
best = None
for r in rels:
    if r.get("draft") or r.get("prerelease") or not key(r):
        continue
    z = next((a for a in r.get("assets", []) if re.match(r"^pi-scoreboard(-[0-9][0-9A-Za-z.\-]*)?\.zip$", a.get("name", ""))), None)
    s = next((a for a in r.get("assets", []) if a.get("name") == "SHA256SUMS"), None)
    if z and s and (best is None or key(r) > key(best[0])):
        best = (r, z, s)
if not best:
    sys.exit("No release with a package and SHA256SUMS yet.")
r, z, s = best
print(".".join(map(str, key(r))), z["name"], z["url"], s["url"])
EOF
)
echo "==> Downloading version $VERSION"
curl -fsSL "${AUTH[@]}" -H "Accept: application/octet-stream" "$SUMS_URL" -o "$WORK/SHA256SUMS"
curl -fSL --progress-bar "${AUTH[@]}" -H "Accept: application/octet-stream" "$ZIP_URL" -o "$WORK/$ZIP_NAME"
(cd "$WORK" && grep " ${ZIP_NAME}\$" SHA256SUMS | sha256sum -c -) \
  || { echo "The download doesn't match its checksum. Nothing was installed; try again."; exit 1; }

echo "==> Unpacking to $DEST"
python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$WORK/$ZIP_NAME" "$WORK/x"
mkdir -p "$(dirname "$DEST")"
mv "$WORK/x/pi-scoreboard" "$DEST"
chown -R "$OWNER":"$OWNER" "$DEST" 2>/dev/null || true
if [[ -n "${GITHUB_TOKEN:-}" ]]; then
  mkdir -p "$DEST/data"
  (umask 077 && printf '%s\n' "$GITHUB_TOKEN" > "$DEST/data/github_token")
fi

if [[ -n "${SCOREBOARD_NO_INSTALL:-}" ]]; then echo "(test run: install.sh not run)"; exit 0; fi
bash "$DEST/install.sh"
