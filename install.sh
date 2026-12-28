#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
# Pi Scoreboard installer.  Run from the pi-scoreboard folder:   sudo bash install.sh
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR=/opt/rpi-rgb-led-matrix
# Pinned version of the LED library (Oct 2025). Later versions need Python 3.11+
# and Pillow developer headers that Raspberry Pi OS Bullseye doesn't have.
LIB_COMMIT=2f72a32b3deea16d2b8e9b281d0475ef3b1d0d72
# The Pi 5 (and Pi 500) needs a later one (Dec 2026): its pins are on a chip of their own. The Pis that
# need it can't run Bullseye, so they always have what it takes to build it.
LIB_COMMIT_PI5=fed7fad18e333d4914f9e68d7e1fe88cf55397da

if [[ $EUID -ne 0 ]]; then
  echo "Please run with sudo:  sudo bash install.sh"; exit 1
fi

echo "==> Installing system packages"
apt-get update -y
apt-get install -y git build-essential python3-dev python3-setuptools cython3 \
  python3-pil python3-yaml python3-requests

PI5=""
if tr '\0' '\n' 2>/dev/null < "${SCOREBOARD_COMPATIBLE:-/proc/device-tree/compatible}" | grep -q bcm2712; then PI5=yes; fi

# Is the library here, and on a Pi 5, is it one that knows the Pi 5? (A card from a Pi 4 has the other.)
have_library() {
  if [[ -n $PI5 ]]; then
    (cd / && python3 -c "from rgbmatrix import RGBMatrixOptions; RGBMatrixOptions().rp1_pio") >/dev/null 2>&1
  else
    python3 -c "import rgbmatrix" 2>/dev/null
  fi
}

if have_library; then
  echo "==> LED matrix library already installed"
elif [[ -n $PI5 ]]; then
  echo "==> Building the LED matrix library for the Pi 5 (takes a few minutes)"
  apt-get install -y cmake
  if [[ ! -d $LIB_DIR/.git ]]; then
    git clone https://github.com/hzeller/rpi-rgb-led-matrix.git "$LIB_DIR"
  fi
  cd "$LIB_DIR"
  git fetch --quiet origin
  git checkout --quiet --force "$LIB_COMMIT_PI5"
  # its own build is made for pip; this is the same one, with only the system's packages. It reads Pillow's
  # own header (Imaging.h, in python3-pil), so it always matches the Pillow the board runs on.
  rm -rf build-pi5
  cmake -S . -B build-pi5 -DCMAKE_BUILD_TYPE=Release -DSKBUILD=2 -DSKBUILD_PROJECT_NAME=rgbmatrix \
    -DPython_EXECUTABLE="$(command -v python3)"
  cmake --build build-pi5 -j 2 --target core graphics      # two at a time: four can fill a 1 GB Pi
  SITE="$(python3 -c "import site; print(site.getsitepackages()[0])")"
  # take out one built for an older Pi, and its line in Python's list
  rm -rf "$SITE/rgbmatrix" "$SITE"/rgbmatrix-*
  if [[ -f $SITE/easy-install.pth ]]; then sed -i '/rgbmatrix/d' "$SITE/easy-install.pth"; fi
  install -d "$SITE/rgbmatrix"
  install -m 644 build-pi5/core.so build-pi5/graphics.so bindings/python/rgbmatrix/__init__.py "$SITE/rgbmatrix/"
  cd "$DIR"
  if ! have_library; then
    echo "!! The LED matrix library was built but doesn't work. Please ask in #help: https://discord.gg/sXbhstNmtv"; exit 1
  fi
  echo "==> LED matrix library OK (Pi 5)"
else
  echo "==> Building the LED matrix library (takes a few minutes)"
  if [[ ! -d $LIB_DIR/.git ]]; then
    git clone https://github.com/hzeller/rpi-rgb-led-matrix.git "$LIB_DIR"
  fi
  cd "$LIB_DIR"
  git fetch --quiet origin
  git checkout --quiet "$LIB_COMMIT"
  make build-python PYTHON="$(command -v python3)"
  make install-python PYTHON="$(command -v python3)"
  cd "$DIR"
  python3 -c "import rgbmatrix" && echo "==> LED matrix library OK"
fi

if grep -q '^snd_bcm2835' /proc/modules; then
  echo
  echo "!! The Pi's onboard sound is enabled. It clashes with the LED panels."
  echo "!! Add 'dtparam=audio=off' to /boot/config.txt (or /boot/firmware/config.txt) and reboot."
  echo
fi

if systemctl cat sportsmatrix >/dev/null 2>&1; then
  echo "==> Stopping the old sportsmatrix service (left installed - see README to switch back)"
  systemctl disable --now sportsmatrix || true
fi

echo "==> Installing the scoreboard service"
mkdir -p "$DIR/data"
cat > /etc/systemd/system/scoreboard.service <<EOF
[Unit]
Description=Pi Scoreboard (LED matrix)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 $DIR/main.py -c $DIR/config.yaml
WorkingDirectory=$DIR
Restart=always
RestartSec=5
User=root

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now scoreboard

echo "==> Installing the scoreboard command (sudo scoreboard update)"
(cd "$DIR" && python3 -m scoreboard.cli install-command)

IP=$(hostname -I | awk '{print $1}')
echo
echo "All done. The board should start in a few seconds."
echo "  Control page:   http://$IP/"
echo "  Logs:           journalctl -u scoreboard -f"
echo "  Restart:        sudo scoreboard restart"
echo "  Updates:        sudo scoreboard update"
