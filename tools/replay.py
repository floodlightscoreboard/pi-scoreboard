#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Replay a match recording from the board (Health page > Match recordings).

    python3 tools/replay.py RECORDING.jsonl.gz [--tvsync stream:30] [--frames OUT_DIR] [--every 60]

Prints what the board made of the match - kick-off, every score, cards, half time,
full time and each celebration - with the time it happened on the day, and how
long after ESPN's answer it would have fired with the TV Sync delay you give.
--frames draws the live card once a minute (or --every seconds) into a contact sheet.
Runs on any computer; nothing is sent anywhere.
"""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from PIL import Image, ImageDraw  # noqa: E402

from scoreboard import recorder, replay  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("recording")
    ap.add_argument("--tvsync", default="", help="source:seconds, e.g. stream:30 (default: off)")
    ap.add_argument("--frames", default="", help="folder for a contact sheet of the live card")
    ap.add_argument("--every", type=float, default=60.0, help="seconds between frames (default 60)")
    ap.add_argument("--step", type=float, default=10.0, help="replay step in seconds (default 10, like the board)")
    a = ap.parse_args(argv)
    rec = recorder.read(a.recording)
    h = rec["header"]
    print("Recording: %s" % os.path.basename(a.recording))
    print("  %s, version %s, %d ESPN answers, %d board events" % (
        h.get("reason", "?"), h.get("version", "?"), len(rec["answers"]), len(rec["events"])))
    tv = None
    if a.tvsync:
        src, _, secs = a.tvsync.partition(":")
        tv = (src, float(secs or 0))
    folder = tempfile.mkdtemp(prefix="replay_")
    from scoreboard.app import App
    from scoreboard import design
    app = App(replay.config_for(rec, folder), preview=True)
    design.set_style("floodlight")
    frames = []
    last = [-1e9]

    def on_step(p):
        if a.frames and p.t - last[0] >= a.every:
            last[0] = p.t
            for _b, g, img in p.live_frames():
                frames.append((p.app.ctx.clock.now().strftime("%H:%M"), img))
    with replay.Player(app, rec, tv) as p:
        p.run(step=a.step, on_step=on_step)
    print()
    for e in p.timeline:
        print("  %s  %-11s %s%s" % (e["at"], e["kind"], e["what"], "  (yours)" if e.get("mine") else ""))
    on_day = [e for e in rec["events"] if e.get("e") in replay.KINDS]
    print("\n  On the day the board logged %d events; the replay found %d." % (
        len(on_day), len([e for e in p.timeline if e["kind"] in replay.KINDS])))
    if p.misses:
        print("  Answers the replay asked for that weren't recorded: %d kinds" % len(p.misses))
    if a.frames and frames:
        os.makedirs(a.frames, exist_ok=True)
        k, cols = 3, 3
        W, H = frames[0][1].width * k, frames[0][1].height * k
        rows = (len(frames) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (W + 8) + 8, rows * (H + 22) + 8), (30, 30, 34))
        d = ImageDraw.Draw(sheet)
        for i, (at, img) in enumerate(frames):
            x, y = 8 + (i % cols) * (W + 8), 8 + (i // cols) * (H + 22)
            d.text((x, y), at, fill=(220, 220, 220))
            sheet.paste(img.convert("RGB").resize((W, H), Image.NEAREST), (x, y + 14))
        out = os.path.join(a.frames, os.path.basename(a.recording).replace(".jsonl.gz", "") + "_live.png")
        sheet.save(out)
        print("  Live card every %ds: %s" % (int(a.every), out))


if __name__ == "__main__":
    main()
