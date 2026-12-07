# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Basketball: rising for a dunk, the ball held high in the far hand, the near knee driving up."""
import math, sys
from kit import *

reset(84, 124)
hip = V(360, 700)
lean = math.radians(6)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.5 * HU * up
far_hip, near_hip = hip + [16, 6], hip + [-10, 4]
sh_far, sh_near = neck + [34, 30], neck + [-26, 40]

# far arm: straight up with the ball
far_elb = sh_far + [56, -150]
far_wr = far_elb + [44, -130]
# near arm: down and back for balance
near_elb = sh_near + [-96, 134]
near_wr = near_elb + [-18, 128]
# legs: near knee drives up, far leg trails, toes pointing down
kk = near_hip + [160, 96]
ka = kk + [-6, 206]
ktoe = ka + [70, 84]
pk = far_hip + [-30, 216]
pa = pk + [-96, 176]
ptoe = pa + [36, 104]

FAR = 0.62
# the ball first sits behind nothing; far arm (behind the body)
tube(sh_far, far_elb, 0.38, 0.32, "K", bulge=0.10, side=1, dim=FAR * 1.15)
tube(far_elb, far_wr, 0.32, 0.24, "K", bulge=0.08, side=-1, dim=FAR * 1.2)
bc = far_wr + [24, -74]
ball = ellipse(bc[0], bc[1], 0.66 * HU, 0.66 * HU, "L")
for (a, b, w) in (((-0.66, 0.0), (0.66, 0.0), 0.05), ((0.0, -0.66), (0.0, 0.66), 0.05)):
    tube(bc + V(*a) * HU, bc + V(*b) * HU, w, w, "P", clip=ball, caps=(False, False), dim=0.9)
for sgn in (-1, 1):
    pts = [bc + V(sgn * (0.30 + 0.24 * t * t), t * 0.62) * HU for t in np.linspace(-1, 1, 9)]
    for p0, p1 in zip(pts[:-1], pts[1:]):
        tube(p0, p1, 0.045, 0.045, "P", clip=ball, dim=0.9)
hand(far_elb, far_wr, -1, FAR * 1.3, size=1.1)
ellipse(sh_far[0] + 2, sh_far[1] + 4, 0.24 * HU, 0.24 * HU, "K", FAR * 1.1)

# trailing leg (far)
tube(far_hip, pk, 0.70, 0.42, "K", bulge=0.12, side=1, dim=FAR * 1.05)
tube(pk, pa, 0.42, 0.24, "K", bulge=0.16, bt=(0.05, 0.5), side=-1, dim=FAR * 1.05)
tube(pk + (pa - pk) * 0.62, pa, 0.30, 0.26, "D", dim=FAR * 1.05)
boot(pa, ptoe, -1, dim=FAR * 1.1, stripe="H", studs=False, high=0.25)

tube(neck + [0, 10], neck + [12, -40], 0.44, 0.40, "K", dim=0.8)
# vest
tube(hip + [0, 30], neck + [0, 10], 1.00, 0.86, "S", bulge=0.26, bt=(0.35, 1.0), side=1)
tube(hip + [-6, 20], neck + [0, 10], 0.96, 0.82, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
tube(neck + [-14, 14], neck + [36, 22], 0.10, 0.08, "H")
# long shorts, with a stripe down the side
blob([hip + p for p in ([-62, -30], [44, -38], [80, 6], [74, 62], [12, 100], [-66, 76], [-80, 12])], "W", flat=0.15)
tube(far_hip, far_hip + (pk - far_hip) * 0.78, 0.96, 0.84, "W", dim=0.8, caps=(True, False))
# front leg (near)
tube(near_hip, kk, 0.76, 0.44, "K", bulge=0.14, bt=(0.15, 0.7), side=-1)
tube(near_hip, near_hip + (kk - near_hip) * 0.86, 1.00, 0.88, "W", caps=(True, False))
band(near_hip, kk, 0.80, 0.86, 1.00, "H")
tube(kk, ka, 0.44, 0.26, "K", bulge=0.18, bt=(0.05, 0.5), side=-1)
tube(kk + (ka - kk) * 0.62, ka, 0.32, 0.28, "D")
boot(ka, ktoe, 1, stripe="H", studs=False, high=0.25)

# head: eyes on the rim
hp = head(neck + [34, -98], -16)

# near arm (in front)
ellipse(sh_near[0] + 4, sh_near[1] + 4, 0.26 * HU, 0.26 * HU, "K")
tube(sh_near, near_elb, 0.38, 0.32, "K", bulge=0.10, side=-1)
tube(near_elb, near_wr, 0.32, 0.24, "K", bulge=0.08, side=1)
hand(near_elb, near_wr, 1, 1.0)

finish(sys.argv[1], base={"L": [228, 108, 30], "P": [40, 24, 16], "B": [240, 240, 244], "Q": [180, 180, 188]},
       kit={"W": "S", "D": [236, 236, 236], "O": "H"},
       cell=11.6, extra={"sport": "basketball", "label": "A basketball player rising for a dunk"})
print("ok")
