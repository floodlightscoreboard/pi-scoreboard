#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Raspberry Pi 5, without one: which Pi it is, how the panel is driven, a card that came from an older Pi,
Setup's choice and what Health says. The LED library is a stand-in, so this says nothing about a real panel.

    python3 tests/pi5_test.py
"""
import os
import re
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import health, pimodel, setup  # noqa: E402
from scoreboard.display import Display, panel_options  # noqa: E402

good = True
tmp = tempfile.mkdtemp()


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def this_is(model, pio=True):
    """Pretend to be this Pi, with or without the RP1's own engine."""
    pimodel.COMPATIBLE = os.path.join(tmp, "compatible")
    pimodel.PIO_DEVICE = os.path.join(tmp, "pio0")
    chip = {"pi5": b"raspberrypi,5-model-b\0brcm,bcm2712\0", "pi500": b"raspberrypi,500\0brcm,bcm2712\0",
            "pi4": b"raspberrypi,4-model-b\0brcm,bcm2711\0", None: None}[model]
    for p in (pimodel.COMPATIBLE, pimodel.PIO_DEVICE):
        if os.path.exists(p):
            os.remove(p)
    if chip is not None:
        open(pimodel.COMPATIBLE, "wb").write(chip)
    if pio:
        open(pimodel.PIO_DEVICE, "w").close()


class Canvas:
    brightness = 0

    def SetImage(self, img, unsafe=None):
        Canvas.last = (img.getpixel((0, 0)), unsafe)


class Matrix:
    made = []

    def __init__(self, options):
        self.width, self.height = options.cols * options.chain_length, options.rows
        Matrix.made.append(options)

    def CreateFrameCanvas(self):
        return Canvas()

    def SwapOnVSync(self, canvas):
        return canvas


def library(new):
    """A stand-in for the LED library: the one for older Pis, or the newer one."""
    names = ["rows", "cols", "chain_length", "parallel", "hardware_mapping", "gpio_slowdown", "pwm_bits",
             "pwm_lsb_nanoseconds", "pwm_dither_bits", "brightness", "drop_privileges"] + (["rp1_pio"] if new else [])

    class Options:
        __slots__ = tuple(names)             # like the real one: no option it doesn't know

        def __init__(self):
            for n in names:
                setattr(self, n, 0)
            self.chain_length = 1
    m = types.ModuleType("rgbmatrix")
    m.RGBMatrix, m.RGBMatrixOptions = Matrix, Options
    sys.modules["rgbmatrix"] = m
    Matrix.made.clear()


HW = {"rows": 32, "cols": 128, "chainLength": 1, "hardwareMapping": "adafruit-hat", "gpioSlowdown": 2, "brightness": 70}


def board(**more):
    return Display(dict(HW, **more))


# ---------------------------------------------------------------- which Pi
for model, want in (("pi5", True), ("pi500", True), ("pi4", False), (None, False)):
    this_is(model)
    check("%s: %s" % (model or "not a Pi", "a Pi 5's pins" if want else "not a Pi 5"), pimodel.is_pi5() is want)

# ---------------------------------------------------------------- how it's driven
library(new=True)
this_is("pi5")
d = board()
check("a Pi 5: PIO unless asked", Matrix.made[0].rp1_pio == 1 and d.driver == "pio" and d.matrix is not None and not d.problem)
check("...with the same panel settings as ever", Matrix.made[0].hardware_mapping == "adafruit-hat"
      and Matrix.made[0].gpio_slowdown == 2 and (d.width, d.height) == (128, 32))
d.show(Image.new("RGB", (128, 32), (9, 8, 7)))
check("...and pictures go over the quick way", Canvas.last == ((9, 8, 7), True))
Matrix.made.clear()
check("RIO when asked", board(pi5Driver="rio").driver == "rio" and Matrix.made[0].rp1_pio == 0)
Matrix.made.clear()
check("a word it doesn't know: PIO", board(pi5Driver="turbo").driver == "pio" and Matrix.made[0].rp1_pio == 1)
this_is("pi5", pio=False)
Matrix.made.clear()
check("a system without the RP1's engine: RIO, so there's still a picture",
      board().driver == "rio" and Matrix.made[0].rp1_pio == 0)
check("the panel modes still apply", panel_options(dict(HW, panelMode="steady", pi5Driver="rio"))["pwmBits"] == 9)

this_is("pi4")
library(new=False)
d = board(gpioSlowdown=4, pi5Driver="pio")
check("a Pi 4 is as it was", d.matrix is not None and d.driver == "" and not d.problem
      and Matrix.made[0].gpio_slowdown == 4)
library(new=True)
d = board(gpioSlowdown=4)
check("...with the newer library too, whose Pi 5 option is left alone", d.matrix is not None and Matrix.made[0].rp1_pio == 0)

# ---------------------------------------------------------------- a card from an older Pi
this_is("pi5")
library(new=False)
d = board()
check("a card from a Pi 4: the board runs, without the panel, and says why",
      d.matrix is None and not Matrix.made and "install.sh" in d.problem)
d.show(Image.new("RGB", (128, 32), (1, 2, 3)))
check("...and the control page's live view still works", d.last_frame.getpixel((0, 0)) == (1, 2, 3))
h = health.headline({"panel_problem": d.problem})
check("...Health leads with it: %s" % h.get("text"), h.get("level") == "fail" and "panel" in h.get("text", "").lower())
check("no problem, no news", health.headline({"panel_problem": ""}).get("level") == "ok")

# ---------------------------------------------------------------- Setup
starter = {"display": dict(HW, gpioSlowdown=4)}          # config.starter.yaml's
st = setup.panel_state(starter)
check("Setup on a Pi 5 picks the Pi 5 by itself", st["pi"] == "pi5")
ch = dict(setup.panel_changes(starter, {"preset": "2x64x32", "hat": "adafruit-hat", "pi": "pi5", "pitch": 4}))
check("...and saving sets its timing", ch == {("display", "gpioSlowdown"): 2})
this_is("pi4")
check("Setup on a Pi 4 is as it was", setup.panel_state(starter)["pi"] == "pi4"
      and setup.panel_state({"display": dict(HW, gpioSlowdown=2)})["pi"] == "pi3")

# ---------------------------------------------------------------- the installer
sh = open(os.path.join(ROOT, "install.sh"), encoding="utf-8").read()
pins = re.findall(r"^LIB_COMMIT(?:_PI5)?=(\S+)$", sh, re.M)
check("the installer has two libraries, each pinned", len(pins) == 2 and len(set(pins)) == 2
      and all(re.fullmatch(r"[0-9a-f]{40}", p) for p in pins))

print("\nall good" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
