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
    for bx in (lv.get("svc") or {}).get("boxes", []):                                         # AL-RET's lined return box under the storage ceiling (b441_mr.R1B_BOX)
        a0, b0, z0, a1, b1, z1 = bx["box"]; B.rbox("galv", a0, b0, z0, a1, b1, z1, r=0.012)
    if lv.get("svc"):                                                                           # baked at export (services_441): the Mac's renderer
        services(B, lv, lv["svc"]); return                                                      # cannot import the trade models (no matplotlib there)
    # the basement's lines, from the pipe model (older data without 'svc')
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


CABLE_MAT = {"14": "white", "12": "yellow", "6": "black"}
CABLE_R = {"14": 0.42 / 24, "12": 0.48 / 24, "6": 0.80 / 24}


def services(B, lv, svc):
    """The basement's ducts, pipes and NM cables (services_441): galvanized round ducts with hanger straps every 4 ft and a take-off collar,
    PEX / black iron / PVC in and under the joists, cables along the joists' sides and through bored holes, 2x blocking for the lights."""
    h = lv["h"]
    for d in svc["ducts"]:
        r = d["d"] / 2; pts = [tuple(p) for p in d["pts"]]
        B.tube("galv", pts, r, 22)
        if not d["tag"].startswith("EF-"):                                                      # the take-off collar on the trunk / plenum
            a, b = np.array(pts[0]), np.array(pts[1]); u = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            B.tube("galv", [tuple(a), tuple(a + u * 0.07)], r + 0.015, 22)
        P = d["plan"]; zc = d["hung"][1] - r                                                    # straps every 4 ft along the hung legs
        for i in range(len(P) - 1):
            a, b = np.array(P[i], float), np.array(P[i + 1], float); L_ = np.linalg.norm(b - a)
            if L_ < 1.6: continue
            u = (b - a) / L_
            for t in np.arange(0.8, L_ - 0.6, 4.0):
                c = a + u * t
                B.tube("galv", [(c[0] - u[0] * 0.04, c[1] - u[1] * 0.04, zc), (c[0] + u[0] * 0.04, c[1] + u[1] * 0.04, zc)], r + 0.006, 22)
                nx, ny = -u[1], u[0]
                for sd in (-1, 1):
                    x, y = c[0] + nx * sd * (r + 0.004), c[1] + ny * sd * (r + 0.004)
                    B.rbox("galv", min(x, x + nx * sd * 0.01) - abs(u[0]) * 0.04, min(y, y + ny * sd * 0.01) - abs(u[1]) * 0.04, zc,
                           max(x, x + nx * sd * 0.01) + abs(u[0]) * 0.04, max(y, y + ny * sd * 0.01) + abs(u[1]) * 0.04, h - 0.004, r=0.002)
    for p in svc["pipes"]:
        B.tube(PIPE_MAT.get(p["sy"], "pvc"), [tuple(q) for q in p["pts"]], p["od"] / 2, 12)
    for c in svc["cables"]:
        B.tube(CABLE_MAT.get(c["wire"], "white"), [tuple(q) for q in c["pts"]], CABLE_R.get(c["wire"], 0.018), 6)
    for b in svc["blocks"]:
        B.rbox("ceil", *b, r=0.008)


def can_disc(B, c, z, k):
    """A surface-mounted 7.5 in. LED disc under the joists."""
    B.lathe("whitesat", [(0.0, z - 0.075), (0.30 * k, z - 0.075), (0.31 * k, z - 0.06), (0.31 * k, z)], c[0], c[1], 28)
    B.lathe("can", [(0.0, z - 0.078), (0.26 * k, z - 0.078)], c[0], c[1], 28)
