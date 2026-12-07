# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Ice hockey: a skater driving forward, both hands on the stick, the puck on the blade."""
import math, sys
from kit import *

reset(104, 104)
hip = V(330, 560)
lean = math.radians(30)
up = V(math.sin(lean), -math.cos(lean))
neck = hip + 2.4 * HU * up
far_hip, near_hip = hip + [18, 8], hip + [-12, 2]
sh_far, sh_near = neck + [30, 34], neck + [-30, 30]

GROUND = 950
# legs: far skate under the body, near leg pushing out behind
pk = far_hip + [140, 140]
pa = V(pk[0] - 40, GROUND - 86)
ptoe = pa + [118, 30]
kk = near_hip + [-84, 176]
ka = V(kk[0] - 130, GROUND - 92)
ktoe = ka + [116, 36]
# the stick: top hand at the hip, lower hand down the shaft, blade on the ice ahead
heel = V(690, GROUND - 10)
top = hip + [120, -40]
dirv = (heel - top) / np.linalg.norm(heel - top)
low = top + (heel - top) * 0.42
far_elb = sh_far + [30, 150]
near_elb = sh_near + [60, 160]

FAR = 0.62


def skate(ank, toe, dim):
    boot(ank, toe, 1, dim=dim, stripe=None, studs=False, high=0.35, role="N", sole="N")
    A, T = V(*ank), V(*toe)
    d = (T - A) / np.linalg.norm(T - A); p = V(-d[1], d[0])
    ln = np.linalg.norm(T - A)
    tube(A + d * ln * -0.20 + p * ln * 0.42, A + d * ln * 0.92 + p * ln * 0.36, 0.06, 0.06, "M", dim=dim * 1.1)
    for s_ in (-0.05, 0.70):
        tube(A + d * ln * s_ + p * ln * 0.30, A + d * ln * s_ + p * ln * 0.40, 0.08, 0.08, "M", dim=dim)


# far arm (behind): top hand
tube(sh_far, far_elb, 0.56, 0.44, "S", bulge=0.06, side=1, dim=FAR)
band(sh_far, far_elb, 0.50, 0.62, 0.58, "H", dim=FAR)
tube(far_elb, top, 0.44, 0.40, "S", dim=FAR)
# far (front) leg
tube(far_hip, pk, 0.84, 0.56, "W", bulge=0.10, side=-1, dim=FAR * 1.05, t1=0.55)
tube(far_hip, pk, 0.60, 0.50, "D", side=-1, dim=FAR * 1.05, t0=0.5)
tube(pk, pa, 0.52, 0.42, "D", bulge=0.10, side=1, dim=FAR * 1.05)
band(pk, pa, 0.30, 0.42, 0.56, "O", dim=FAR * 1.05)
skate(pa, ptoe, FAR * 1.2)

# the stick shaft and blade (in front of the far leg, behind the near arm)
tube(top - dirv * 0.6 * HU, heel, 0.13, 0.13, "T", dim=1.0)
blade = blob([heel + p for p in ([-14, -16], [40, -18], [150, -14], [168, 0], [150, 14], [20, 14], [-16, 10])], "T", flat=0.5, dim=0.9)
tube(heel + [40, -2], heel + [130, -2], 0.18, 0.18, "P", clip=blade, dim=1.0)
puck = heel + [176, 2]
ellipse(puck[0], puck[1] - 6, 0.36 * HU, 0.12 * HU, "L", dim=1.0)
ellipse(puck[0], puck[1] - 16, 0.36 * HU, 0.10 * HU, "L", dim=1.35)

# torso: a loose jersey, stripes at the hem
SH = (hip + [-10, 50], neck)
tube(*SH, 1.24, 1.16, "S", bulge=0.22, bt=(0.3, 1.0), side=1)
tube(hip + [-16, 40], neck, 1.18, 1.10, "S", bulge=0.12, bt=(0.0, 0.6), side=-1)
for a, b in ((0.04, 0.12), (0.17, 0.23)):
    tube(*SH, 1.24, 1.16, "H", bulge=0.22, bt=(0.3, 1.0), side=1, t0=a, t1=b, caps=(False, False))
# the near (back) leg pushing off
tube(near_hip + [0, 40], kk, 0.90, 0.58, "W", bulge=0.10, side=1, t1=0.6)
tube(near_hip, kk, 0.62, 0.52, "D", side=1, t0=0.55)
tube(kk, ka, 0.54, 0.44, "D", bulge=0.10, side=-1)
band(kk, ka, 0.30, 0.42, 0.58, "O")
skate(ka, ktoe, 1.0)

# head and helmet with a visor
hp = head(neck + [44, -86], 10, hair=False)
shell = [hp(-0.48, 0.06), hp(-0.44, -0.42), hp(-0.08, -0.66), hp(0.32, -0.54), hp(0.50, -0.24), hp(0.46, -0.12),
         hp(0.10, -0.12), hp(0.0, 0.14), hp(-0.20, 0.26), hp(-0.42, 0.24)]
blob(shell, "S", centre=hp(-0.04, -0.22), dim=1.05)
blob([hp(0.12, -0.18), hp(0.52, -0.22), hp(0.58, 0.02), hp(0.40, 0.08), hp(0.14, 0.02)], "V", flat=0.3, dim=1.0)
tube(hp(0.46, -0.20), hp(0.56, 0.0), 0.04, 0.04, "M", dim=1.0)
tube(hp(-0.10, 0.08), hp(0.30, 0.40), 0.05, 0.05, "N", dim=1.0)                  # chin strap

# near arm (in front): lower hand on the shaft
ellipse(sh_near[0] + 4, sh_near[1] + 4, 0.34 * HU, 0.32 * HU, "S")
tube(sh_near, near_elb, 0.58, 0.46, "S", bulge=0.06, side=-1)
band(sh_near, near_elb, 0.50, 0.62, 0.60, "H")
tube(near_elb, low, 0.46, 0.42, "S")
for c_ in (top, low):
    ellipse(c_[0], c_[1], 0.30 * HU, 0.24 * HU, "H", dim=0.9, ang=math.degrees(math.atan2(dirv[1], dirv[0])))

finish(sys.argv[1], base={"L": [104, 104, 112], "P": [240, 240, 236], "N": [58, 58, 66], "V": [70, 92, 120]},
       kit={"W": [66, 68, 80]}, cell=11.5,
       extra={"sport": "hockey", "label": "An ice hockey player skating with the puck"})
print("ok")
