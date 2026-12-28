# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Which Raspberry Pi this is, for the one thing that depends on it: how the panel is driven.

On the Pi 5 (and the Pi 500 and Compute Module 5) the pins hang off a chip of their own, the RP1, so the LED
library needs a newer version there (install.sh) and has two ways to drive the panel:

    pio   the RP1 sends the picture out itself. Steady, and the Pi's processor is left alone. The default.
    rio   the Pi's processor works the pins, as it does on a Pi 4. It can redraw the panel faster.

On every other Pi nothing here applies.
"""
from __future__ import annotations

import os

COMPATIBLE = "/proc/device-tree/compatible"      # the chip: "raspberrypi,5-model-b\0brcm,bcm2712\0"
PIO_DEVICE = "/dev/pio0"                         # there when the system can use the RP1's own engine
DRIVERS = ("pio", "rio")


def is_pi5() -> bool:
    try:
        with open(COMPATIBLE, "rb") as f:
            return b"bcm2712" in f.read(400)
    except OSError:
        return False


def driver(hw: dict) -> str:
    """How to drive the panel on a Pi 5: display.pi5Driver, or "rio" on a system without the RP1's engine."""
    want = str((hw or {}).get("pi5Driver") or "pio").strip().lower()
    if want not in DRIVERS:
        want = "pio"
    return want if want == "rio" or os.path.exists(PIO_DEVICE) else "rio"
