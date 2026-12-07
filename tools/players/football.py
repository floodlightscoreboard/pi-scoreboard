# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""American football: a quarterback about to throw, ball cocked behind the helmet, the far arm pointing downfield."""
import math, sys
from kit import *

reset(96, 112)
hip = V(400, 580)
lean = math.radians(-6)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.35 * HU * up
far_hip, near_hip = hip + [20, 6], hip + [-14, 4]
sh_far, sh_near = neck + [48, 26], neck + [-44, 34]

# far arm: points downfield
far_elb = sh_far + [116, 18]
far_wr = far_elb + [98, -16]
# near arm: the throwing arm, ball cocked behind the head
near_elb = sh_near + [-112, -6]
near_wr = near_elb + [18, -118]
# legs: a wide stance, front foot stepping into the throw
pk = far_hip + [96, 196]
pa = pk + [44, 200]
ptoe = pa + [108, 18]
kk = near_hip + [-74, 200]
ka = kk + [-58, 196]
ktoe = ka + [104, 26]

FAR = 0.62
# far arm (behind)
tube(sh_far, far_elb, 0.54, 0.38, "S", bulge=0.06, side=1, dim=FAR, t1=0.36)
tube(sh_far, far_elb, 0.40, 0.32, "K", bulge=0.10, side=1, dim=FAR, t0=0.34)
band(sh_far, far_elb, 0.22, 0.30, 0.56, "H", dim=FAR)
tube(far_elb, far_wr, 0.33, 0.25, "K", bulge=0.08, side=-1, dim=FAR)
hand(far_elb, far_wr, -1, FAR * 1.1, size=1.05)
# front leg (far)
tube(far_hip, pk, 0.78, 0.46, "W", bulge=0.12, side=-1, dim=FAR * 1.05)
tube(pk, pa, 0.46, 0.26, "D", bulge=0.16, bt=(0.05, 0.5), side=1, dim=FAR * 1.05)
band(pk, pa, 0.10, 0.18, 0.48, "O", dim=FAR * 1.05)
boot(pa, ptoe, 1, dim=FAR * 1.1, stripe=None, high=0.1)

# torso: jersey over shoulder pads
tube(hip + [0, 30], neck, 1.10, 1.30, "S", bulge=0.24, bt=(0.3, 0.9), side=1)
tube(hip + [-6, 20], neck, 1.04, 1.26, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
ellipse(sh_far[0] + 4, sh_far[1] + 2, 0.40 * HU, 0.34 * HU, "S", FAR * 1.2)
# a belt and the pants
tube(hip + [-62, 10], hip + [64, 4], 0.18, 0.18, "Q", dim=0.8)
blob([hip + p for p in ([-66, 0], [56, -4], [84, 30], [78, 84], [14, 110], [-70, 84], [-84, 24])], "W", flat=0.15)
# back leg (near)
tube(near_hip, kk, 0.86, 0.50, "W", bulge=0.12, bt=(0.15, 0.7), side=1)
band(near_hip, kk, 0.30, 0.90, 0.12, "H")
tube(kk, ka, 0.48, 0.27, "D", bulge=0.16, bt=(0.05, 0.5), side=1)
band(kk, ka, 0.10, 0.18, 0.50, "O")
boot(ka, ktoe, 1, stripe=None, high=0.1)

# helmet: the head, then the shell over it, the face mask and the stripe
hc = neck + [36, -98]
hp = head(hc, -2, hair=False, k=1.12)
shell = [hp(-0.50, 0.10), hp(-0.46, -0.40), hp(-0.10, -0.68), hp(0.32, -0.58), hp(0.52, -0.26), hp(0.46, -0.12),
         hp(0.20, -0.14), hp(0.10, 0.10), hp(0.22, 0.36), hp(-0.10, 0.44), hp(-0.40, 0.36)]
blob(shell, "S", centre=hp(-0.04, -0.20), dim=1.05)
blob([hp(-0.44, -0.34), hp(-0.10, -0.66), hp(0.30, -0.56), hp(0.32, -0.50), hp(-0.10, -0.58), hp(-0.42, -0.26)], "H", flat=0.4)
e = hp(-0.06, 0.08); ellipse(e[0], e[1], 0.07 * HU, 0.07 * HU, "Q", 0.6)                       # ear hole
for a, b in (((0.40, -0.12), (0.60, 0.10)), ((0.60, 0.10), (0.50, 0.44)), ((0.26, 0.10), (0.62, 0.12)),
             ((0.20, 0.32), (0.54, 0.36)), ((0.50, 0.44), (0.18, 0.40))):
    tube(hp(*a), hp(*b), 0.06, 0.06, "M", dim=0.95)

# near (throwing) arm, in front: shoulder pad, sleeve, the arm up behind the head, the ball in the hand
ellipse(sh_near[0] + 2, sh_near[1] + 2, 0.42 * HU, 0.36 * HU, "S")
tube(sh_near, near_elb, 0.56, 0.40, "S", bulge=0.06, side=1, t1=0.36)
tube(sh_near, near_elb, 0.42, 0.34, "K", bulge=0.10, side=-1, t0=0.34)
band(sh_near, near_elb, 0.22, 0.30, 0.58, "H")
tube(near_elb, near_wr, 0.34, 0.26, "K", bulge=0.08, side=1)
bc = near_wr + [-10, -46]
ball = ellipse(bc[0], bc[1], 0.56 * HU, 0.34 * HU, "L", ang=-38)
c, s = math.cos(math.radians(-38)), math.sin(math.radians(-38))
n = V(-s, c)
tube(bc - V(c, s) * 0.26 * HU - n * 0.20 * HU, bc + V(c, s) * 0.18 * HU - n * 0.24 * HU, 0.05, 0.05, "P", clip=ball)
for k in (-0.16, -0.06, 0.04, 0.12):
    q = bc + V(c, s) * k * HU - n * 0.22 * HU
    tube(q - n * 0.06 * HU, q + n * 0.06 * HU, 0.03, 0.03, "P", clip=ball, caps=(False, False))
hand(near_elb, near_wr, 1, 1.0, size=1.05)

finish(sys.argv[1], base={"L": [150, 82, 42], "P": [246, 246, 240], "B": [52, 52, 58], "Q": [120, 120, 128]},
       extra={"sport": "football", "label": "An American football quarterback about to throw"})
print("ok")
