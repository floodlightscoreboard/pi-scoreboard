# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Reading the board's own saved files (data/*.json) without ever trusting them.

A power cut while the Pi is writing, or a worn SD card, can leave a file empty, cut short, full
of zeros or - rarely - readable but not what was saved. Every one of these files is something the
board can do without (it starts that feature afresh), so none of them may stop the board starting:
the control page lives in the same program, and a board that can't start can't be fixed from a
phone (code review, 16 Nov 2026: 31 of 148 damaged files stopped it).

    d = statefile.read(path)            # a dict, or {} - never an exception
    rows = statefile.dicts(d.get("x"))  # only the entries that are dicts
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

log = logging.getLogger(__name__)


def read(path: str, want: type = dict) -> Any:
    """The file's JSON if it's there and is a `want` (dict or list); otherwise an empty one.
    A file that's there but unusable is said once in the log."""
    if not path:
        return want()
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except OSError:
        return want()
    except (ValueError, RecursionError, MemoryError) as e:      # (UnicodeDecodeError is a ValueError)
        log.warning("%s couldn't be read (%s) - starting it afresh", path, str(e)[:80])
        return want()
    if not isinstance(d, want):
        if d is not None:
            log.warning("%s isn't what the board saved (%s) - starting it afresh", path, type(d).__name__)
        return want()
    return d


def dicts(x) -> Dict[str, dict]:
    """x's entries whose values are dicts ({} when x isn't a dict)."""
    return {str(k): v for k, v in x.items() if isinstance(v, dict)} if isinstance(x, dict) else {}


def dict_of(x) -> dict:
    return x if isinstance(x, dict) else {}


def list_of(x) -> list:
    return x if isinstance(x, list) else []


def dict_list(x) -> List[dict]:
    """x's items that are dicts ([] when x isn't a list)."""
    return [v for v in x if isinstance(v, dict)] if isinstance(x, list) else []


def number(x, default: float = 0.0) -> float:
    """x as a float; default for anything that isn't a finite number."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    return v if v == v and v not in (float("inf"), float("-inf")) else default
