# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Baseball: a batter loaded in the stance, bat cocked over the back shoulder, front foot about to stride."""
import math, sys
from kit import *

reset(90, 116)
hip = V(420, 640)
lean = math.radians(10)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.4 * HU * up
far_hip, near_hip = hip + [18, 6], hip + [-12, 4]
sh_far, sh_near = neck + [32, 32], neck + [-26, 40]

hands = neck + [-74, 24]
bat_dir = V(-math.sin(math.radians(38)), -math.cos(math.radians(38)))
far_elb = sh_far + [-28, 112]
near_elb = sh_near + [-118, 34]
# legs: a wide, loaded stance
pk = far_hip + [118, 168]
pa = pk + [36, 196]
ptoe = pa + [108, 16]
kk = near_hip + [-88, 182]
ka = kk + [-6, 196]
ktoe = ka + [106, 12]

FAR = 0.62
# far leg
tube(far_hip, pk, 0.80, 0.48, "W", bulge=0.12, side=-1, dim=FAR * 1.05)
tube(pk, pa, 0.48, 0.28, "D", bulge=0.16, bt=(0.05, 0.5), side=1, dim=FAR * 1.05)
boot(pa, ptoe, 1, dim=FAR * 1.1, stripe=None)
# the bat (behind the head, over the back shoulder)
knob = hands - bat_dir * 0.30 * HU
tip = hands + bat_dir * 2.7 * HU
tube(knob, tip, 0.14, 0.30, "T", dim=1.05)
ellipse(knob[0], knob[1], 0.10 * HU, 0.10 * HU, "T", 0.8)

# torso
tube(hip + [0, 30], neck, 1.04, 0.96, "S", bulge=0.26, bt=(0.35, 1.0), side=1)
tube(hip + [-6, 20], neck, 0.98, 0.92, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
tube(neck + [24, 24], hip + [58, 12], 0.07, 0.07, "H", dim=0.9)              # the placket
# belt and trousers
tube(hip + [-64, 4], hip + [70, -2], 0.20, 0.20, "N", dim=1.0)
blob([hip + p for p in ([-66, 6], [60, 0], [86, 34], [78, 90], [14, 112], [-70, 88], [-84, 26])], "W", flat=0.15)
tube(near_hip, kk, 0.88, 0.50, "W", bulge=0.12, bt=(0.15, 0.7), side=1)
tube(kk, ka, 0.50, 0.28, "D", bulge=0.16, bt=(0.05, 0.5), side=-1)
band(kk, ka, 0.0, 0.12, 0.56, "W")
boot(ka, ktoe, 1, stripe=None)

# far arm across the chest to the hands
tube(sh_far, far_elb, 0.42, 0.34, "S", bulge=0.06, side=1, dim=0.85, t1=0.40)
tube(sh_far, far_elb, 0.38, 0.30, "K", bulge=0.08, side=1, dim=0.85, t0=0.38)
tube(far_elb, hands, 0.32, 0.26, "K", bulge=0.08, side=-1, dim=0.9)

# head and helmet (ear flap, short brim)
hp = head(neck + [42, -96], 2, hair=False)
shell = [hp(-0.48, 0.02), hp(-0.44, -0.42), hp(-0.08, -0.64), hp(0.30, -0.56), hp(0.42, -0.28), hp(0.30, -0.20),
         hp(0.10, -0.18), hp(0.02, 0.10), hp(0.08, 0.30), hp(-0.20, 0.34), hp(-0.44, 0.22)]
blob(shell, "S", centre=hp(-0.06, -0.20), dim=1.05)
blob([hp(0.26, -0.30), hp(0.66, -0.24), hp(0.66, -0.18), hp(0.28, -0.18)], "S", flat=0.5, dim=0.8)
e = hp(-0.14, 0.06); ellipse(e[0], e[1], 0.06 * HU, 0.06 * HU, "N", 0.8)
tube(hp(-0.36, -0.40), hp(0.16, -0.58), 0.06, 0.06, "H", dim=1.0)

# near arm: elbow up and back, both hands on the bat (batting gloves)
ellipse(sh_near[0] + 4, sh_near[1] + 4, 0.30 * HU, 0.28 * HU, "S")
tube(sh_near, near_elb, 0.46, 0.36, "S", bulge=0.06, side=-1, t1=0.42)
tube(sh_near, near_elb, 0.38, 0.30, "K", bulge=0.08, side=-1, t0=0.40)
band(sh_near, near_elb, 0.38, 0.46, 0.48, "H")
tube(near_elb, hands + [0, -6], 0.32, 0.26, "K", bulge=0.08, side=1)
for k in (0.0, 0.26):
    c_ = hands + bat_dir * k * HU
    ellipse(c_[0], c_[1], 0.19 * HU, 0.17 * HU, "H", dim=0.95)

finish(sys.argv[1], base={"T": [196, 150, 96], "B": [52, 52, 58], "Q": [120, 120, 128], "N": [44, 44, 50]},
       cell=10.2, extra={"sport": "baseball", "label": "A baseball batter loaded in the stance"})
print("ok")
