"""An exposed ceiling for 441's basement (owner, 6 Dec 2026: no ceiling drywall, so ducts, pipes and fixtures are easy to reach).

The first floor's framing shows from below: 2 x 10 joists north-south at 16 in. (the assumption of b441_cg / b441_draft), a rim joist along the
east and west walls, the plank subfloor above, all painted white; the F-1 supply plenum and trunk hung under the joists, the basement's water, gas
and condensate lines in the joist bays (b441_pr.PIPES zones bj / bu) and the dehumidifier hung in its bay. Lights are surface discs under the joists.
Joist spacing is set so that a bay is centred on DH-1 (x 17.75).
"""
import math
import numpy as np

JOIST_W = 1.5 / 12
JOIST_D = 9.25 / 12
SPACING = 16 / 12
SUBFLOOR = 0.12
BAY_X = 17.75                    # centre of the bay that carries DH-1
PIPE_OD = {"1-1/4": 1.66, "1": 1.32, "3/4": 1.05, "1/2": 0.84, "2": 2.375, "3": 3.5, "1-1/2": 1.9, "4": 4.5}
PIPE_MAT = {"CW": "expblue", "HW": "redh", "G": "black", "CD": "pvc", "SAN": "pvc", "V": "pvc"}
TRUNK_Y = 18.95; TRUNK_X = (12.85, 20.4); TRUNK_W = 16 / 12; TRUNK_H = 8 / 12
PLENUM = (20.4, 18.2, 22.45, 19.7)


def joist_xs(x0, x1):
    k0 = int(math.floor((x0 - BAY_X) / SPACING)) - 1
    xs = []
    for k in range(k0, k0 + int((x1 - x0) / SPACING) + 4):
        x = BAY_X + SPACING / 2 + k * SPACING
        if x0 + JOIST_W / 2 < x < x1 - JOIST_W / 2: xs.append(x)
    return xs


def build(B, lv, C):
    h = lv["h"]; B.tag = "exposed"
    fl = lv["floor"][0]; xs_ = [p[0] for p in fl]; ys_ = [p[1] for p in fl]
    x0, x1, y0, y1 = min(xs_), max(xs_), min(ys_), max(ys_)
    top = h + JOIST_D
    B.rbox("ceil", x0 - .3, y0 - .3, top, x1 + .3, y1 + .3, top + SUBFLOOR, r=0.004)          # subfloor above the joists, overlapping the walls
    for x in joist_xs(x0, x1):
        B.rbox("ceil", x - JOIST_W / 2, y0 + JOIST_W, h, x + JOIST_W / 2, y1 - JOIST_W, top, r=0.01, rnd=0.0)   # QC: butt the sill blocking (no coplanar overlap: black squares)
    for (a, b) in ((x0 - .05, x0 + JOIST_W), (x1 - JOIST_W, x1 + .05)):                         # rim joists along the walls
        B.rbox("ceil", a, y0 - .05, h, b, y1 + .05, top, r=0.01)
    for y in (y0, y1):                                                                          # and the sill blocking at the foundation walls, into the wall like the rims
        B.rbox("ceil", x0, y - (0.05 if y == y0 else JOIST_W), h, x1, y + (JOIST_W if y == y0 else 0.05), top, r=0.01)
    cap = 0.5                                                                                   # QC: a solid cap over every foundation wall top (inside the wall, hidden),
    for a, b_, c, d_ in ((x0 - cap, y0 - cap, x1 + cap, y0 - 0.01), (x0 - cap, y1 + 0.01, x1 + cap, y1 + cap),   # so no sky light leaks in at the wall / joist joint
                         (x0 - cap, y0 - cap, x0 - 0.01, y1 + cap), (x1 + 0.01, y0 - cap, x1 + cap, y1 + cap)):
        B.rbox("ceil", a, b_, h - 0.08, c, d_, top + SUBFLOOR, r=0.0)
    # F-1's supply plenum (down from the first floor) and the 16 x 8 in. trunk west of it, hung under the joists
    px0, py0, px1, py1 = PLENUM
    B.rbox("galv", px0, py0, h - TRUNK_H, px1, py1, top + SUBFLOOR + .6, r=0.012)
    B.rbox("galv", TRUNK_X[0], TRUNK_Y - TRUNK_W / 2, h - TRUNK_H, TRUNK_X[1] + .05, TRUNK_Y + TRUNK_W / 2, h - 0.02, r=0.012)
    for xx in np.arange(TRUNK_X[0] + 0.6, TRUNK_X[1], 1.25):                                    # standing seams / hanger straps
        B.rbox("metal", xx, TRUNK_Y - TRUNK_W / 2 - .01, h - TRUNK_H - .005, xx + .04, TRUNK_Y + TRUNK_W / 2 + .01, h - 0.0, r=0.002)
    # the basement's lines, from the pipe model
    try:
        import b441_pr as pr
    except Exception:
        return
    for p in pr.PIPES:
        if p["lvl"] != "B" or p["zone"] not in ("bj", "bu"): continue
        od = PIPE_OD.get(str(p["size"]), 0.84) / 12
        z = h + 0.45 if p["zone"] == "bj" else h - 0.25
        if p["sy"] == "G": z = h + 0.2 if p["zone"] == "bj" else z
        pts = [(a, b, z) for a, b in p["pts"]]
        if len(pts) < 2: continue
        # a branch ends at its fixture: bring the last leg down to the north wall's face when it runs into it
        B.tube(PIPE_MAT.get(p["sy"], "pvc"), pts, od / 2, 10)
    # DH-1's discharge and drain are drawn with the unit (pano_equipment.dehumidifier)


def can_disc(B, c, z, k):
    """A surface-mounted 7.5 in. LED disc under the joists."""
    B.lathe("whitesat", [(0.0, z - 0.075), (0.30 * k, z - 0.075), (0.31 * k, z - 0.06), (0.31 * k, z)], c[0], c[1], 28)
    B.lathe("can", [(0.0, z - 0.078), (0.26 * k, z - 0.078)], c[0], c[1], 28)
