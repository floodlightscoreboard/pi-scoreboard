# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Pi Floodlight Scoreboard.

The premium pack, when it's installed, is a folder `premium/` next to this one with its own
`scoreboard/` inside. Its modules join this package (`scoreboard.tvsync`, `scoreboard.director`...)
after the free ones, so the pack can add modules but never replace a free one. See premium.py.
"""

from . import premium as _premium

_pack = _premium.attach()
if _pack:
    __path__.append(_pack)          # noqa: F821 (a package's own __path__)
