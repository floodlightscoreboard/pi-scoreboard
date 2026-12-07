# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Rugby: a ball carrier at full tilt, ball tucked in the near arm, the far arm out in a hand-off."""
import math, sys
from kit import *

reset(92, 112)
hip = V(360, 560)
lean = math.radians(17)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.5 * HU * up
far_hip, near_hip = hip + [18, 6], hip + [-10, 4]
sh_far, sh_near = neck + [34, 26], neck + [-16, 42]

# far arm: the hand-off, straight out ahead, palm open
far_elb = sh_far + [118, 6]
far_wr = far_elb + [104, -26]
# back (far) leg: driving off the toe
pk = far_hip + [-70, 206]
pa = pk + [-160, 120]
ptoe = pa + [58, 96]
# front (near) leg: knee driving up
kk = near_hip + [196, 52]
ka = kk + [-40, 200]
ktoe = ka + [100, 40]
# near arm: carrying the ball against the ribs
near_elb = sh_near + [-34, 190]
near_wr = near_elb + [130, -30]

FAR = 0.62
SH = (hip + [0, 30], neck)
# far arm (behind)
tube(sh_far, far_elb, 0.48, 0.36, "S", bulge=0.06, side=1, dim=FAR, t1=0.42)
tube(sh_far, far_elb, 0.38, 0.30, "K", bulge=0.10, side=1, dim=FAR, t0=0.38)
band(sh_far, far_elb, 0.36, 0.44, 0.50, "H", dim=FAR)
tube(far_elb, far_wr, 0.32, 0.24, "K", bulge=0.08, side=-1, dim=FAR)
hand(far_elb, far_wr, -1, FAR * 1.1, size=1.15)
ellipse(sh_far[0] + 4, sh_far[1] + 6, 0.29 * HU, 0.27 * HU, "S", FAR)

# back leg (far)
tube(far_hip, pk, 0.74, 0.44, "K", bulge=0.14, side=1, dim=FAR * 1.05)
tube(pk, pa, 0.44, 0.24, "K", bulge=0.18, bt=(0.05, 0.5), side=-1, dim=FAR * 1.05)
tube(pk + (pa - pk) * 0.18, pa, 0.48, 0.28, "D", bulge=0.16, bt=(0.0, 0.4), side=-1, dim=FAR * 1.05)
band(pk, pa, 0.16, 0.24, 0.50, "O", dim=FAR * 1.05)
band(pk, pa, 0.30, 0.36, 0.46, "O", dim=FAR * 1.05)
boot(pa, ptoe, -1, dim=FAR * 1.1, stripe=None)

tube(neck + [0, 10], neck + [18, -40], 0.50, 0.46, "K", dim=0.8)
# torso, a hooped shirt
tube(*SH, 1.12, 1.02, "S", bulge=0.30, bt=(0.35, 1.0), side=1)
tube(hip + [-6, 20], neck, 1.06, 1.00, "S", bulge=0.14, bt=(0.0, 0.6), side=-1)
for a, b in ((0.42, 0.52), (0.66, 0.76)):
    tube(*SH, 1.12, 1.02, "H", bulge=0.30, bt=(0.35, 1.0), side=1, t0=a, t1=b, caps=(False, False))
    tube(hip + [-6, 20], neck, 1.06, 1.00, "H", bulge=0.14, bt=(0.0, 0.6), side=-1, t0=a + 0.01, t1=b + 0.01, caps=(False, False))
tube(neck + [-4, 8], neck + [30, 14], 0.12, 0.10, "H")
# shorts
blob([hip + p for p in ([-62, -30], [44, -38], [80, 6], [74, 62], [12, 96], [-66, 72], [-80, 12])], "W", flat=0.15)
tube(far_hip, far_hip + (pk - far_hip) * 0.40, 0.92, 0.76, "W", dim=0.8, caps=(True, False))
# front leg (near)
tube(near_hip, kk, 0.78, 0.46, "K", bulge=0.16, bt=(0.15, 0.7), side=-1)
tube(near_hip, near_hip + (kk - near_hip) * 0.42, 0.96, 0.82, "W", caps=(True, False))
tube(kk, ka, 0.46, 0.26, "K", bulge=0.18, bt=(0.05, 0.5), side=-1)
tube(kk + (ka - kk) * 0.18, ka, 0.50, 0.30, "D", bulge=0.16, bt=(0.0, 0.4), side=-1)
band(kk, ka, 0.16, 0.24, 0.52, "O")
band(kk, ka, 0.30, 0.36, 0.48, "O")
boot(ka, ktoe, 1, stripe=None)

# head: looking ahead
hp = head(neck + [44, -96], -4)

# near shoulder, then the ball tucked against the ribs, then the forearm over it
ellipse(sh_near[0] + 6, sh_near[1] + 6, 0.32 * HU, 0.29 * HU, "S")
tube(sh_near, near_elb, 0.50, 0.40, "S", bulge=0.06, side=1, t1=0.44)
tube(sh_near, near_elb, 0.40, 0.32, "K", bulge=0.10, side=1, t0=0.40)
band(sh_near, near_elb, 0.38, 0.46, 0.52, "H")
bc = near_elb + [76, -96]
ball = ellipse(bc[0], bc[1], 0.74 * HU, 0.45 * HU, "L", ang=-30)
# a seam and the panel stripes of a rugby ball
c, s = math.cos(math.radians(-32)), math.sin(math.radians(-32))
for off in (-0.40, 0.40):
    p0 = bc + V(c, s) * off * HU * 0.74
    ellipse(p0[0], p0[1], 0.06 * HU, 0.40 * HU, "P", ang=-32, clip=ball, dim=0.95)
tube(near_elb, near_wr, 0.34, 0.26, "K", bulge=0.08, side=-1)
hand(near_elb, near_wr, -1, 1.0, size=1.1)

finish(sys.argv[1], base={"L": [244, 240, 228], "P": [30, 110, 200]},
       extra={"sport": "rugby", "label": "A rugby player running with the ball, handing off"})
print("ok")
