# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Motor racing: a driver in race suit and helmet, jumping with a fist in the air (the win)."""
import math, sys
from kit import *

reset(96, 128)
hip = V(420, 760)
lean = math.radians(-6)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.45 * HU * up
far_hip, near_hip = hip + [18, 6], hip + [-12, 4]
sh_far, sh_near = neck + [34, 30], neck + [-30, 38]

# near arm: the fist punched up; far arm: a clenched fist at the chest
near_elb = sh_near + [-36, -150]
near_wr = near_elb + [22, -128]
far_elb = sh_far + [96, 92]
far_wr = far_elb + [36, -96]
# legs: off the ground, front knee up, back foot kicked behind
pk = far_hip + [130, 140]
pa = pk + [-10, 196]
ptoe = pa + [84, 60]
kk = near_hip + [-24, 206]
ka = kk + [-140, 118]
ktoe = ka + [46, 96]

FAR = 0.62
# far arm (behind)
tube(sh_far, far_elb, 0.44, 0.36, "S", bulge=0.06, side=1, dim=FAR)
band(sh_far, far_elb, 0.0, 1.0, 0.15, "H", dim=FAR)
tube(far_elb, far_wr, 0.36, 0.30, "S", dim=FAR)
fist(far_wr + [8, -16], 0.21, role="H", dim=FAR * 1.2)
# front leg (far)
tube(far_hip, pk, 0.80, 0.50, "S", bulge=0.10, side=-1, dim=FAR * 1.05)
tube(pk, pa, 0.50, 0.36, "S", bulge=0.08, side=1, dim=FAR * 1.05)
boot(pa, ptoe, 1, dim=FAR * 1.2, stripe=None, studs=False, high=0.25, role="N", sole="Q")

# torso: one-piece race suit, side stripe, belt, collar
SH = (hip + [0, 30], neck)
tube(*SH, 1.02, 0.96, "S", bulge=0.26, bt=(0.35, 1.0), side=1)
tube(hip + [-6, 20], neck, 0.98, 0.92, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
tube(hip + [-56, 0], hip + [62, -6], 0.16, 0.16, "H", dim=0.95)                     # waist band
tube(neck + [-4, 4], neck + [36, 10], 0.16, 0.14, "H")                                 # collar
blob([hip + p for p in ([-62, -10], [50, -16], [80, 20], [74, 76], [12, 104], [-66, 80], [-80, 18])], "S", flat=0.15, dim=0.95)
# back leg (near)
tube(near_hip, kk, 0.84, 0.52, "S", bulge=0.10, bt=(0.15, 0.7), side=1)
band(near_hip, kk, 0.05, 1.0, 0.16, "H")
tube(kk, ka, 0.52, 0.38, "S", bulge=0.06, side=-1)
band(kk, ka, 0.0, 1.0, 0.16, "H")
boot(ka, ktoe, 1, stripe=None, studs=False, high=0.25, role="N", sole="Q")

# full-face helmet: shell, visor, stripe
hp = head(neck + [34, -100], -6, hair=False, face=False, k=1.18)
shell = [hp(-0.50, 0.10), hp(-0.46, -0.40), hp(-0.08, -0.66), hp(0.34, -0.56), hp(0.54, -0.24), hp(0.58, 0.10),
         hp(0.50, 0.40), hp(0.20, 0.52), hp(-0.20, 0.50), hp(-0.46, 0.36)]
blob(shell, "H", centre=hp(0.0, -0.16), dim=1.0)
blob([hp(0.06, -0.24), hp(0.50, -0.26), hp(0.62, -0.06), hp(0.56, 0.08), hp(0.10, 0.06)], "V", flat=0.3, dim=1.0)
tube(hp(0.14, -0.22), hp(0.48, -0.24), 0.03, 0.03, "M", dim=1.2)
blob([hp(-0.46, -0.30), hp(-0.10, -0.62), hp(0.34, -0.52), hp(0.36, -0.42), hp(-0.10, -0.50), hp(-0.44, -0.18)], "S", flat=0.4)
blob([hp(-0.50, 0.04), hp(-0.20, 0.00), hp(0.10, 0.14), hp(0.50, 0.30), hp(0.46, 0.40), hp(0.10, 0.36), hp(-0.30, 0.30), hp(-0.48, 0.20)], "S", flat=0.4)

# near arm (in front), punched up
ellipse(sh_near[0] + 4, sh_near[1] + 4, 0.32 * HU, 0.30 * HU, "S")
tube(sh_near, near_elb, 0.46, 0.38, "S", bulge=0.06, side=-1)
band(sh_near, near_elb, 0.0, 1.0, 0.15, "H")
tube(near_elb, near_wr, 0.38, 0.32, "S", bulge=0.04, side=1)
band(near_elb, near_wr, 0.74, 0.92, 0.42, "H")
fist(near_wr + [4, -22], 0.22, role="H")

finish(sys.argv[1], base={"N": [60, 60, 68], "Q": [120, 120, 128], "V": [64, 84, 112], "M": [200, 210, 220]},
       cell=11.4, extra={"sport": "racing", "label": "A racing driver jumping for the win"})
print("ok")
