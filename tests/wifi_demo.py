#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Getting on to a Wi-Fi (W165), for the reference pictures: every card at 128x32, 64x32 and 128x64.

    python3 tests/wifi_demo.py [out_dir]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

from scoreboard import design, wificard                      # noqa: E402

LINK, PAGE, TOM = "WIFI:T:WPA;S:Floodlight-7K4A;P:K7WA29FMY4PC;;", "HTTP://10.42.0.1", "Tom's Wi-Fi"


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "wifi_demo_out"
    os.makedirs(out, exist_ok=True)
    design.set_style("floodlight")
    n = 0
    for W, H in ((128, 32), (64, 32), (128, 64)):
        shots = [wificard.looking(W, H, 2), wificard.join(W, H, LINK), wificard.by_hand(W, H, "Floodlight-7K4A", "K7WA29FMY4PC"),
                 wificard.phone_here(W, H, PAGE), wificard.phone_here(W, H, PAGE, 1), wificard.joining(W, H, TOM, 3),
                 wificard.joining(W, H, "BT-HUB6-X7PQ_5GHz", 1), wificard.connected(W, H, TOM),
                 wificard.address(W, H, TOM, "192.168.1.57", 80, "K7WA29FM"), wificard.address(W, H, "VM1234567_5G", "192.168.100.143", 8080, "K7WA29FM")]
        for im in shots + [wificard.problem(W, H, why) for why in wificard.PROBLEMS]:
            im.save(os.path.join(out, "%dx%d_%02d.png" % (W, H, n % 100)))
            n += 1
        n = 0
    print("wrote %s" % out)


if __name__ == "__main__":
    main()
