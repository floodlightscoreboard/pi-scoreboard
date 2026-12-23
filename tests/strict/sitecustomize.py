# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Hidden mistakes (23 Dec 2026): run_all.py puts this on every test's path, and it notes each
AttributeError, NameError or UnboundLocalError raised anywhere in the scoreboard's own code, even
one an `except Exception` swallows a line later.

The board catches almost everything, so one bad answer from ESPN never stops the display. It hid a
mistake of ours just as well: the tifo asked an occasion for `.game` (it's `.focal`), the error was
swallowed, and no derby ever got its tifo - with every test green. Those three errors are only ever
a mistake in the code, so a test that raises one now fails, and says where.

Python 3.12 and later (sys.monitoring; it costs nothing until something is raised); quiet on the Pi's.
"""
import os
import sys

LOG = os.environ.get("STRICT_LOG")
if LOG and hasattr(sys, "monitoring"):
    try:
        mon, TOOL = sys.monitoring, 4
        mon.use_tool_id(TOOL, "strict")
        seen = set()

        def raised(code, offset, exc):
            name = code.co_filename
            if not isinstance(exc, (AttributeError, NameError)) or "scoreboard" + os.sep not in name \
                    or os.sep + "tests" + os.sep in name or code.co_name == "__getattr__":
                return
            tb, line = exc.__traceback__, 0
            while tb is not None:
                if tb.tb_frame.f_code is code:
                    line = tb.tb_lineno
                tb = tb.tb_next
            key = (type(exc).__name__, os.path.basename(name), line, str(exc).replace("\n", " ")[:120])
            if key not in seen:
                seen.add(key)
                with open(LOG, "a", encoding="utf-8") as f:
                    f.write("%s %s:%d %s\n" % key)

        mon.register_callback(TOOL, mon.events.RAISE, raised)
        mon.set_events(TOOL, mon.events.RAISE)
    except Exception as e:
        sys.stderr.write("strict: %s\n" % e)
