#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Pi Scoreboard - run the LED matrix, or preview it on any computer.

  sudo python3 main.py                      # run on the Pi
  python3 main.py --preview                 # no LEDs; watch it at http://localhost:8080
  python3 main.py --snapshot out/           # draw every board once to PNG files and exit
"""
import argparse
import logging
import os
import signal
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Nothing else from the scoreboard is loaded until the boot guard has had its say: if a
# new version is broken, it may be broken anywhere (scoreboard/bootguard.py, audit P0.5).


def _guard():
    """Count this start of a freshly updated version; after three failed starts the
    previous version is put back and started instead."""
    try:
        from scoreboard import bootguard
    except Exception as e:                      # the guard itself is unreadable: carry on
        sys.stderr.write("boot guard unavailable: %s\n" % e)
        return None
    try:
        msg = bootguard.starting()
    except Exception as e:                      # an unreadable note must never be what stops the board
        sys.stderr.write("boot guard: %s\n" % e)
        return None
    if msg:
        sys.stderr.write(msg + "\n")
        sys.stderr.flush()
        os.execv(sys.executable, [sys.executable] + sys.argv)     # the previous version, from the top
    return bootguard


def _tidy_code():
    """Old code files an update left behind are taken out before anything else is loaded (tidycode.py)."""
    try:
        from scoreboard import tidycode
        gone = tidycode.tidy(HERE)
    except Exception as e:                      # never what stops the board
        sys.stderr.write("tidying old code: %s\n" % e)
        return []
    return gone


def _watch_health(app, guard):
    """Once the board has been up for a while and is still drawing, the update (if any) is good. "Still drawing"
    is a frame after that moment, not one lately: a version that froze in its first minute used to be called
    good at 90 seconds, because its last frame was under two minutes old (the audit of 24 Dec 2026)."""
    import time
    secs = float(os.environ.get("SCOREBOARD_HEALTHY_AFTER") or guard.HEALTHY_AFTER)

    def check(since=None):
        if app.stopping:
            return
        if since is not None and getattr(app, "heartbeat", 0.0) > since:
            if guard.healthy():
                logging.getLogger("bootguard").info("the new version started fine")
            return
        again = threading.Timer(min(5.0, secs), check, args=(time.monotonic() if since is None else since,))
        again.daemon = True
        again.start()

    t = threading.Timer(secs, check)
    t.daemon = True
    t.start()


def snapshot(app, out_dir: str, scale: int = 4):
    from scoreboard.scenes import HScroll, VScroll
    os.makedirs(out_dir, exist_ok=True)
    W, H = app.display.width, app.display.height
    n = 0
    for bi, board in enumerate(app.boards):
        if not board.enabled:
            continue
        try:
            board.prefetch()
        except Exception as e:
            logging.warning("prefetch %s: %s", board.name, e)
        for si, scene in enumerate(board.safe_scenes()):
            if isinstance(scene, HScroll):
                img = scene.strip           # whole scrolling strip
            elif isinstance(scene, VScroll):
                img = scene.tall
            else:
                img = next(iter(scene.frames(W, H)))[0]
            name = "%02d_%s_%d.png" % (bi + 1, "".join(c if c.isalnum() else "_" for c in board.name.lower()), si + 1)
            img.convert("RGB").resize((img.width * scale, img.height * scale), 0).save(os.path.join(out_dir, name))
            n += 1
    print("wrote %d images to %s" % (n, out_dir))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-c", "--config", default=os.path.join(HERE, "config.yaml"))
    p.add_argument("--preview", action="store_true", help="don't drive the LEDs; use the web page to watch")
    p.add_argument("--snapshot", metavar="DIR", help="render each board to PNGs in DIR and exit")
    p.add_argument("--port", type=int, help="web page port (overrides config)")
    p.add_argument("--check", action="store_true", help="load config.yaml and build every board, then exit")
    p.add_argument("-l", "--log-level", default="info")
    a = p.parse_args()
    guard = None if (a.check or a.snapshot) else _guard()
    gone = _tidy_code()
    logging.basicConfig(level=a.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if gone:
        logging.getLogger("scoreboard").info("took out %d old code file%s an update had left behind: %s",
                                             len(gone), "" if len(gone) == 1 else "s", ", ".join(gone))
    if a.check:
        from scoreboard import config as cfgmod
        from scoreboard.app import Context, build_boards
        cfg = cfgmod.load(a.config)
        hw = cfg.get("display") or {}
        w = int(hw.get("cols", 64)) * int(hw.get("chainLength", 1))
        boards = build_boards(cfg, Context(cfg, w, int(hw.get("rows", 32))))
        print("Settings load fine: %d boards" % len(boards))
        return
    from scoreboard.app import App
    from scoreboard.health import BUFFER
    logging.getLogger().addHandler(BUFFER)

    if not (a.preview or a.snapshot) and hasattr(os, "geteuid") and os.geteuid() == 0 and os.path.isdir("/usr/local/bin"):
        try:                                    # boards updated from a zip get `sudo scoreboard update` too
            from scoreboard import cli
            if cli.install_wrapper():
                logging.getLogger("scoreboard").info("installed the scoreboard command: %s", cli.WRAPPER)
        except Exception as e:
            logging.getLogger("scoreboard").warning("couldn't install the scoreboard command: %s", e)
    if not (a.preview or a.snapshot):
        try:                                    # running without root (privs.py): the page's port first
            from scoreboard import config as cfgmod, privs
            early = cfgmod.load(a.config)
            if privs.wanted(early) and privs.is_root():
                web = early.get("webUI") or {}
                if web.get("enabled", True):
                    privs.prebind(int(a.port or web.get("port", 8080)))
        except Exception as e:
            logging.getLogger("scoreboard").warning("couldn't get ready to run without root: %s", e)
    app = App(a.config, preview=bool(a.preview or a.snapshot))
    if a.snapshot:
        snapshot(app, a.snapshot)
        return
    if a.port:
        app.cfg.setdefault("webUI", {})["port"] = a.port

    from scoreboard.updater import frozen

    def stop(*_):
        if guard is not None and not app.stopping and not frozen(app):
            guard.stopped()                     # a normal stop isn't a failed start
        app.stopping = True
        app.wake.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    app.start_web()
    if not a.preview and getattr(app.ctx, "wifi", None) is not None:
        app.ctx.wifi.start()                    # no Wi-Fi it knows: its own hotspot (only ever on a real board)
    if guard is not None:
        _watch_health(app, guard)
    try:
        app.run_forever()
    finally:
        app.display.blank(stopping=True)
        if getattr(app.ctx, "wifi", None) is not None:
            app.ctx.wifi.stop()


def _run():
    try:
        main()
    except Exception:
        # kept for the Health page: after an automatic restore the crashed version's log is gone
        import traceback
        try:
            os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
            with open(os.path.join(HERE, "data", "last_crash.txt"), "w", encoding="utf-8") as f:
                f.write(traceback.format_exc()[-6000:])
        except OSError:
            pass
        raise


if __name__ == "__main__":
    _run()
