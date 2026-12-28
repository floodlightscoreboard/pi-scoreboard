# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Output to the LED matrix (or just to memory when previewing on a PC)."""
from __future__ import annotations

import logging
import threading
from typing import Optional

from PIL import Image

from . import pimodel

log = logging.getLogger(__name__)

# config key -> RGBMatrixOptions attribute
_OPTION_MAP = {
    "rows": "rows",
    "cols": "cols",
    "chainLength": "chain_length",
    "parallel": "parallel",
    "hardwareMapping": "hardware_mapping",
    "brightness": "brightness",
    "pwmBits": "pwm_bits",
    "pwmDitherBits": "pwm_dither_bits",
    "pwmlsbNanoseconds": "pwm_lsb_nanoseconds",
    "pwmLsbNanoseconds": "pwm_lsb_nanoseconds",
    "scanMode": "scan_mode",
    "multiplexing": "multiplexing",
    "rowAddrType": "row_address_type",
    "ledRgbSequence": "led_rgb_sequence",
    "pixelMapperConfig": "pixel_mapper_config",
    "panelType": "panel_type",
    "limitRefreshRateHz": "limit_refresh_rate_hz",
    "showRefreshRate": "show_refresh_rate",
    "inverseColors": "inverse_colors",
    "disableHardwarePulsing": "disable_hardware_pulsing",
    "gpioSlowdown": "gpio_slowdown",
}


# display: panelMode in config.yaml. Fewer PWM bits = the panel redraws itself
# faster (steadier to the eye, no rolling bands on phone photos) at the cost of
# fewer shades in very dark colours; dithering wins some of those back.
PANEL_MODES = {
    "standard": {},                                                   # library defaults (11 bits)
    "steady": {"pwmBits": 9, "pwmLsbNanoseconds": 130, "pwmDitherBits": 0},
    "photo": {"pwmBits": 7, "pwmLsbNanoseconds": 100, "pwmDitherBits": 1},
}
TIMING_KEYS = ("panelMode", "pwmBits", "pwmLsbNanoseconds", "pwmlsbNanoseconds", "pwmDitherBits",
               "limitRefreshRateHz", "gpioSlowdown", "disableHardwarePulsing", "pi5Driver")
# the panel's shape and wiring: also only read when the board starts
PANEL_KEYS = ("rows", "cols", "chainLength", "parallel", "pixelMapperConfig", "hardwareMapping", "scanMode",
              "multiplexing", "rowAddrType", "panelType", "ledRgbSequence")
RESTART_KEYS = TIMING_KEYS + PANEL_KEYS + ("companion", "companionSide")   # zones.py


def panel_options(hw: dict) -> dict:
    """The hardware options to use: the chosen panelMode's timings, unless the mode
    is custom (then whatever is set in display:)."""
    hw = dict(hw)
    mode = str(hw.get("panelMode") or "standard").lower()
    if mode in PANEL_MODES:
        for k in ("pwmBits", "pwmLsbNanoseconds", "pwmlsbNanoseconds", "pwmDitherBits"):
            hw.pop(k, None)
        hw.update(PANEL_MODES[mode])
    return hw


def logical_size(hw: dict) -> tuple:
    """The picture's width x height for these panel settings, as the LED library will
    report it: panels in a chain side by side, parallel chains stacked, then the pixel
    mappers in order (U-mapper folds a long chain into two rows, V-mapper stacks the
    chain, Rotate:90/270 swap the sides)."""
    rows = int(hw.get("rows", 32) or 32)
    cols = int(hw.get("cols", 64) or 64)
    chain = max(1, int(hw.get("chainLength", 1) or 1))
    par = max(1, int(hw.get("parallel", 1) or 1))
    w, h = cols * chain, rows * par
    for m in str(hw.get("pixelMapperConfig") or "").split(";"):
        name, _, arg = m.strip().partition(":")
        name = name.strip().lower()
        if name == "u-mapper" and chain % 2 == 0:
            w, h = w // 2, h * 2
        elif name == "v-mapper":
            w, h = cols * par, rows * chain
        elif name == "rotate" and arg.strip() in ("90", "270"):
            w, h = h, w
    return w, h


# Panel layouts offered on the Setup page: what they set in display:
PRESETS = {
    "1x64x32": {"label": "One 64x32 panel", "rows": 32, "cols": 64, "chainLength": 1, "parallel": 1, "map": ""},
    "2x64x32": {"label": "Two 64x32 side by side (128x32)", "rows": 32, "cols": 64, "chainLength": 2, "parallel": 1,
                "map": ""},
    "3x64x32": {"label": "Three 64x32 side by side (192x32)", "rows": 32, "cols": 64, "chainLength": 3,
                "parallel": 1, "map": ""},
    "4x64x32": {"label": "Four 64x32 side by side (256x32)", "rows": 32, "cols": 64, "chainLength": 4,
                "parallel": 1, "map": ""},
    "1x64x64": {"label": "One 64x64 panel", "rows": 64, "cols": 64, "chainLength": 1, "parallel": 1, "map": ""},
    "2x64x32s": {"label": "Two 64x32 stacked (64x64)", "rows": 32, "cols": 64, "chainLength": 2, "parallel": 1,
                 "map": "U-mapper"},
    "4x64x32sq": {"label": "Four 64x32 in a 2x2 square (128x64)", "rows": 32, "cols": 64, "chainLength": 4,
                  "parallel": 1, "map": "U-mapper"},
    "2x64x64": {"label": "Two 64x64 side by side (128x64)", "rows": 64, "cols": 64, "chainLength": 2,
                "parallel": 1, "map": ""},
}
HATS = [["adafruit-hat", "Adafruit RGB Matrix HAT or Bonnet"],
        ["adafruit-hat-pwm", "Adafruit HAT with the PWM jumper soldered (less flicker)"],
        ["regular", "Wired straight to the Pi, or a generic adapter board"],
        ["regular-pi1", "Very old Pi (Model 1) wired straight"]]
PI_SLOWDOWN = {"pi3": 2, "pi4": 4, "zero2": 2, "pi5": 2}


def preset_of(hw: dict) -> str:
    """Which preset the current settings match ('' if none: a custom layout)."""
    maps = [m.strip() for m in str(hw.get("pixelMapperConfig") or "").split(";") if m.strip()]
    base_map = ";".join(m for m in maps if not m.lower().startswith("rotate"))
    for key, p in PRESETS.items():
        if (int(hw.get("rows", 32) or 32), int(hw.get("cols", 64) or 64) * int(hw.get("chainLength", 1) or 1),
                int(hw.get("parallel", 1) or 1), base_map.lower()) == \
                (p["rows"], p["cols"] * p["chainLength"], p["parallel"], p["map"].lower()):
            return key
    return ""


def apply_preset(hw: dict, key: str, upside_down: bool = False) -> dict:
    """The display: changes for a preset (and turning the picture round for panels mounted upside down)."""
    p = PRESETS[key]
    maps = [p["map"]] if p["map"] else []
    others = [m.strip() for m in str(hw.get("pixelMapperConfig") or "").split(";")
              if m.strip() and m.strip().split(":")[0].lower() not in ("u-mapper", "v-mapper", "rotate")]
    maps += others
    if upside_down:
        maps.append("Rotate:180")
    return {"rows": p["rows"], "cols": p["cols"], "chainLength": p["chainLength"], "parallel": p["parallel"],
            "pixelMapperConfig": ";".join(maps)}


OVER_BRIGHTNESS = 40                     # put_over is read there and then, even at the night-time setting


class Display:
    """Holds the latest frame (for the web preview) and drives the panel."""

    def __init__(self, hw: dict, preview_only: bool = False):
        self.rows = int(hw.get("rows", 32))
        self.cols = int(hw.get("cols", 64))
        self.chain = int(hw.get("chainLength", 1))
        self.parallel = int(hw.get("parallel", 1))
        self.width, self.height = logical_size(hw)     # pixel mappers and rotation included
        self.brightness = int(hw.get("brightness", 70))
        self.frame_no = 0                # +1 for every frame shown (the control page's panel view asks "since N")
        self.last_frame: Image.Image = Image.new("RGB", (self.width, self.height))
        self.lock = threading.Lock()
        self.matrix = None
        self.canvas = None
        self.problem = ""                # why there's no panel, in words for the owner (Health)
        self.driver = ""                 # on a Pi 5, how the panel is driven (pimodel.py)
        self._native = False             # the newer LED library, which takes any picture the quick way
        self._lut = None                 # colour calibration (gamma / white balance)
        self._over: Optional[Image.Image] = None    # on the panel in place of the frame (put_over)
        self.mode = str(hw.get("panelMode") or "standard").lower()
        if not preview_only:
            self._init_matrix(panel_options(hw))

    def _init_matrix(self, hw: dict):
        try:
            from rgbmatrix import RGBMatrix, RGBMatrixOptions
        except ImportError:
            log.error("rgbmatrix library not installed - running in preview-only mode. "
                      "Run install.sh on the Pi to install it.")
            return
        opts = RGBMatrixOptions()
        self._native = hasattr(opts, "rp1_pio")
        if pimodel.is_pi5():
            if not self._native:         # a card from an older Pi: this library can't reach a Pi 5's pins
                self.problem = "The LED library on this card is for an older Pi. Run install.sh again on the Pi 5."
                log.error("%s Running in preview-only mode until then.", self.problem)
                return
            self.driver = pimodel.driver(hw)
            opts.rp1_pio = 1 if self.driver == "pio" else 0
        for key, attr in _OPTION_MAP.items():
            if key in hw and hw[key] is not None and hw[key] != "":
                try:
                    setattr(opts, attr, hw[key])
                except Exception as e:
                    log.warning("matrix option %s=%r not supported: %s", key, hw[key], e)
        try:
            # keep root so we can write logo cache files etc.
            opts.drop_privileges = False
        except Exception:
            pass
        self.matrix = RGBMatrix(options=opts)
        self.canvas = self.matrix.CreateFrameCanvas()
        try:                                           # the library's own idea of the size wins
            w, h = int(self.matrix.width), int(self.matrix.height)
            if (w, h) != (self.width, self.height):
                log.warning("panel size from the library %dx%d (worked out %dx%d)", w, h, self.width, self.height)
                self.width, self.height = w, h
                self.last_frame = Image.new("RGB", (w, h))
        except Exception:
            pass
        log.info("LED matrix ready: %dx%d", self.width, self.height)

    def show(self, img: Image.Image):
        if img.size != (self.width, self.height):
            img = img.crop((0, 0, self.width, self.height))
        if img.mode != "RGB":
            img = img.convert("RGB")
        with self.lock:
            self.last_frame = img        # the live view on the control page shows it as designed
            self.frame_no += 1
            self._light()

    def _light(self):
        """The frame, or what's over it, onto the panel (with the lock held)."""
        if self.matrix is None:
            return
        img = self.last_frame if self._over is None else self._over
        try:
            self.canvas.brightness = self.brightness if self._over is None else max(self.brightness, OVER_BRIGHTNESS)
        except Exception:
            pass
        out = img.point(self._lut) if self._lut else img
        self.canvas.SetImage(out, unsafe=self._native or hasattr(out.im, "getim"))
        self.canvas = self.matrix.SwapOnVSync(self.canvas)

    def put_over(self, img: Optional[Image.Image]):
        """A picture on the panel itself in place of whatever the board is showing, until put_over(None), even with
        the screen off. It never becomes last_frame, so the control page's live view doesn't have it: it's for the
        code that proves you can see the board (panelcode.py)."""
        with self.lock:
            if img is None and self._over is None:
                return
            self._over = None if img is None else img.convert("RGB")
            self._light()

    def set_calibration(self, gamma: float = 1.0, red: int = 100, green: int = 100, blue: int = 100):
        self._cal = (gamma, red, green, blue)
        self._relut()

    def set_night(self, on: bool, lift: float = 0.85):
        """Night palette for the whole panel: lift dim values while it's night."""
        self._night = (bool(on), float(lift))
        self._relut()

    def _relut(self):
        from .colours import lut
        g, r, gr, b = getattr(self, "_cal", (1.0, 100, 100, 100))
        on, lift = getattr(self, "_night", (False, 1.0))
        new = lut(g, r, gr, b, lift if on else 1.0)
        if new != self._lut:
            self._lut = new
            self.show(self.last_frame)

    def blank(self, stopping: bool = False):
        if stopping:                     # nothing may be left lit once the board has gone
            self._over = None
        self.show(Image.new("RGB", (self.width, self.height)))

    def set_brightness(self, value: int):
        self.brightness = max(1, min(100, int(value)))
        self.show(self.last_frame)
