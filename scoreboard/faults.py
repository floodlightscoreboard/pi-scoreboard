# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Something the board does went wrong and it carried on: say so where the owner can see it, once.

Most of the board's jobs are wrapped, so one that breaks is left out and the rest carry on. They used to write the
reason at a level nobody sees, so a feature could stop without a trace (Gemini's audit, 24 Dec 2026, finding 12).

    except Exception as e:
        fault(log, "zone lines", e)

The first time a job fails in a particular way it's a warning, which Health lists under Recent problems; the same one
again within a day stays quiet. A site not answering isn't a fault: the board's own fetching already reports that."""
from __future__ import annotations

import logging
import threading
import time
from typing import Dict

AGAIN = 86400.0
MOST = 200

_lock = threading.Lock()
_said: Dict[tuple, float] = {}


def _network(e: BaseException) -> bool:
    if isinstance(e, (ConnectionError, TimeoutError)):
        return True
    return type(e).__module__.split(".")[0] in ("requests", "urllib3", "socket", "ssl")


def fault(log: logging.Logger, what: str, e: BaseException) -> None:
    if _network(e):
        log.debug("%s: %s", what, e)
        return
    key, now = (what, type(e).__name__, str(e)[:80]), time.monotonic()
    with _lock:
        old = _said.get(key)
        fresh = old is None or now - old >= AGAIN
        if fresh:
            if len(_said) >= MOST:
                _said.pop(min(_said, key=_said.get))
            _said[key] = now
    if fresh:
        log.warning("\"%s\" went wrong and was left out (%s: %s). The rest of the board carries on", what, type(e).__name__, e)
    else:
        log.debug("%s: %s", what, e)
