# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Golf: the finish of a drive, chest to the target, club wrapped behind the head, back heel up on the toe."""
import math, sys
from kit import *

reset(100, 120)
hip = V(560, 640)
lean = math.radians(-8)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.5 * HU * up
far_hip, near_hip = hip + [18, 6], hip + [-12, 4]
sh_far, sh_near = neck + [24, 34], neck + [-30, 36]

hands = neck + [-92, -96]
shaft = V(-0.62, 0.78)
far_elb = neck + [14, -46]
near_elb = neck + [52, -20]
# front leg braced straight, back leg folded onto the toe
pk = far_hip + [34, 212]
pa = pk + [8, 210]
ptoe = pa + [108, 8]
kk = near_hip + [66, 206]
ka = kk + [-120, 162]
ktoe = ka + [40, 104]

FAR = 0.62
# the club (behind everything): shaft from the hands down behind the back, the head at the end
cend = hands + shaft * 3.1 * HU
tube(hands, cend, 0.07, 0.06, "M", dim=1.1)
ch = cend + shaft * 0.10 * HU
ellipse(ch[0] - 10, ch[1] + 10, 0.36 * HU, 0.26 * HU, "V", ang=-30, dim=1.25)
ellipse(ch[0] - 22, ch[1] + 4, 0.20 * HU, 0.10 * HU, "M", ang=-30, dim=1.0)
# far arm (behind the head)
tube(sh_far, far_elb, 0.38, 0.30, "K", bulge=0.08, side=1, dim=FAR, t0=0.30)
tube(sh_far, far_elb, 0.44, 0.36, "S", dim=FAR, t1=0.34)
tube(far_elb, hands, 0.30, 0.24, "K", bulge=0.06, side=-1, dim=FAR)
# front leg (far)
tube(far_hip, pk, 0.80, 0.52, "W", bulge=0.08, side=-1, dim=FAR * 1.1)
tube(pk, pa, 0.52, 0.36, "W", dim=FAR * 1.1)
boot(pa, ptoe, 1, dim=FAR * 1.2, stripe="Q", studs=False, high=0.05)

# polo shirt and trousers
tube(hip + [0, 20], neck, 1.02, 0.94, "S", bulge=0.24, bt=(0.35, 1.0), side=1)
tube(hip + [-6, 14], neck, 0.98, 0.92, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
blob([neck + p for p in ([-30, -6], [28, -12], [52, 12], [20, 30], [-20, 26])], "H", flat=0.3)          # collar
tube(hip + [-62, 6], hip + [66, 0], 0.16, 0.16, "N", dim=1.0)                                         # belt
blob([hip + p for p in ([-64, 8], [58, 2], [84, 34], [78, 90], [14, 108], [-68, 86], [-82, 26])], "W", flat=0.15)
# back leg (near), heel up
tube(near_hip, kk, 0.86, 0.54, "W", bulge=0.10, bt=(0.15, 0.7), side=-1)
tube(kk, ka, 0.54, 0.38, "W", bulge=0.06, side=1)
boot(ka, ktoe, -1, stripe="Q", studs=False, high=0.05)

# head, with a cap
hp = head(neck + [30, -98], -14)
blob([hp(-0.42, -0.10), hp(-0.36, -0.46), hp(-0.04, -0.64), hp(0.30, -0.52), hp(0.40, -0.30), hp(0.10, -0.30),
      hp(-0.20, -0.18), hp(-0.30, -0.02)], "H", centre=hp(-0.06, -0.34), dim=1.0)
blob([hp(0.28, -0.40), hp(0.74, -0.36), hp(0.74, -0.28), hp(0.30, -0.28)], "H", flat=0.5, dim=0.8)

# near arm, folded up across the face to the hands; a glove on the top hand
ellipse(sh_near[0] + 4, sh_near[1] + 4, 0.30 * HU, 0.28 * HU, "S")
tube(sh_near, near_elb, 0.46, 0.38, "S", t1=0.40)
tube(sh_near, near_elb, 0.38, 0.30, "K", bulge=0.08, side=1, t0=0.38)
tube(near_elb, hands, 0.30, 0.24, "K", bulge=0.06, side=-1)
ellipse(hands[0] + 6, hands[1] + 4, 0.20 * HU, 0.18 * HU, "P", dim=1.0)
ellipse(hands[0] - 14, hands[1] + 18, 0.18 * HU, 0.16 * HU, "K", dim=1.0)

finish(sys.argv[1], base={"P": [244, 244, 240], "B": [240, 240, 244], "Q": [150, 150, 158], "N": [44, 44, 50], "V": [70, 72, 80]},
       kit={"W": [96, 100, 114]}, cell=10.6,
       extra={"sport": "golf", "label": "A golfer holding the finish of a drive"})
print("ok")
