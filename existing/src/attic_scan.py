"""390 Forest attic: the ceiling as measured in the 3D scan, fitted to simple planes (building frame: x north, y west, feet).

The scan's headroom cells (data/390_fixed.json, floors["6"], written by analyze_390.py: the top of the returns on a 0.25 m grid, metres above the
floor datum) are moved into the building frame exactly as draw_existing.py does for sheet EX-105, then fitted zone by zone:
  * the three dormers / the stair-hall wing (DORMERS): flat, each at its own measured height;
  * the main roof, bedroom 1 side (x < SPLIT) and bedroom 2 side (x >= SPLIT): flat in the middle, then a straight slope down toward each eave,
    h = F - K * max(0, y - y0) on the west side and h = F - K * max(0, y0 - y) on the east side.
Each fit is a least-absolute-error grid search, so the odd cell that saw through the attic hatch or onto a shelf does not pull the plane.
Run on its own (python3 -I attic_scan.py) to print the fit and the residuals.
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xform import FT, load_reg, plan_to_scan  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ATTIC_FLOOR_FIX = 1.21          # ft: the attic floor sits this much above the datum the cells were measured from (same value as draw_existing.ATTIC_FLOOR_FIX)
DORMERS = [(5.05, 2.02, 11.45, 7.85), (19.57, 1.57, 26.03, 7.33), (16.72, 14.0, 23.98, 27.78)]   # bedroom 1 bay, bedroom 2 bay, the stair hall wing
SPLIT = 17.0                    # the wall between the bedrooms (x 16.45 to 17.05)
# The new ceilings (full gut) where the scan's planes would leave a needless step (render review, 21 Dec 2026), zone point -> rule:
#   "flat2": bedroom 2's strip under the stair-hall wing (and its shelf nook) is framed level with the rest of bedroom 2's flat ceiling
#            (the scan has it 1 in. lower; note 53);
#   "main":  bath B's alcove under bedroom 2's dormer takes the roof slope, as bath A does (the dormer pocket is closed off; note 56).
# A dormer whose flat is within 1 in. of its side's main flat is framed level with it (bedroom 1's bay: 1/4 in.; notes 57 to 59).
ZONE_FIX = [((20.62, 14.0, 23.98, 23.47), "flat2"), ((19.57, 6.4, 22.215, 7.33), "main")]
SNAP = 0.1


def _R(a, p): return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def cells():
    """[(x, y, h)] in the building frame, feet; h is the clear height above the attic floor."""
    FX = json.load(open(os.path.join(HERE, "data", "390_fixed.json")))
    plan = json.load(open(os.path.join(HERE, "data", "390_polycam_plan.json")))
    reg = load_reg()
    th5 = math.radians(FX["th5_deg"]); org = np.array(FX["origin_scan_m"]); a = math.radians(FX["twist_deg"]["6"])
    Ts = plan_to_scan(reg[6])
    c = np.array([_R(-th5, Ts(q)) for w in plan["6"]["walls"] for q in w["pts"]]).mean(0)
    out = []
    for r in FX["floors"]["6"]["rooms"]:
        for cx, cy, h in r.get("cells", []):
            q = np.array(_R(-th5, (cx, cy))) - c
            q = np.array(_R(a, q)) + c - org
            out.append((float(q[0] / FT), float(q[1] / FT), float(h / FT - ATTIC_FLOOR_FIX)))
    return out


def _in(d, x, y): return (x >= d[0]) & (x <= d[2]) & (y >= d[1]) & (y <= d[3])


def _hinge(y, h, F, west):
    """Best (y0, K) for h = F - K * max(0, +-(y - y0)), least absolute error."""
    best = (1e9, None, None)
    for y0 in np.arange(y.min() if west else y.min() - 1, (y.max() + 1) if not west else y.max(), 0.02):
        run = np.maximum(0, (y - y0) if west else (y0 - y))
        if (run > 0.2).sum() < 3: continue
        for K in np.arange(0.5, 1.6, 0.01):
            e_ = np.abs(h - (F - K * run)).sum()
            if e_ < best[0]: best = (e_, y0, K)
    return round(float(best[1]), 2), round(float(best[2]), 2)


def fit():
    C = np.array(cells()); x, y, h = C[:, 0], C[:, 1], C[:, 2]
    ok = (h > 4.0) & (h < 9.5)                                    # the hatch (about 15 ft) and stray low hits are not the ceiling
    inD = np.zeros(len(x), bool)
    flats = []
    for d in DORMERS:
        k = ok & _in(d, x, y)
        inD |= _in(d, x, y)
        flats.append(round(float(np.median(h[k])), 2))
    sides = {}
    for name, sel in (("b1", x < SPLIT), ("b2", x >= SPLIT)):
        m = ok & ~inD & sel
        mid = m & (y > 9.5) & (y < 17.5)
        F = round(float(np.median(h[mid])), 2)
        w = m & (y > 16.0) & (h < F + 0.3)
        e_ = m & (y < 10.0) & (h < F + 0.3)
        y0w, Kw = _hinge(y[w], h[w], F, True)
        y0e, Ke = _hinge(y[e_], h[e_], F, False)
        sides[name] = dict(F=F, y0w=y0w, Kw=Kw, y0e=y0e, Ke=Ke)
    return dict(dormers=[list(d) + [f] for d, f in zip(DORMERS, flats)], **sides)


_FIT = None


def params():
    global _FIT
    if _FIT is None:
        _FIT = fit()
        for d in _FIT["dormers"][:2]:                              # the bays (not the stair-hall wing): level with the main flat when within SNAP
            F = _FIT["b1" if (d[0] + d[2]) / 2 < SPLIT else "b2"]["F"]
            if abs(d[4] - F) < SNAP: d[4] = F
    return _FIT


def ceil_at(x, y, zx=None, zy=None):
    """Ceiling height at (x, y). (zx, zy), if given, picks the zone (a cell's centre) while the height is taken at (x, y)."""
    p = params()
    zx = x if zx is None else zx; zy = y if zy is None else zy
    fix = next((k for r, k in ZONE_FIX if r[0] <= zx <= r[2] and r[1] <= zy <= r[3]), None)
    if fix == "flat2": return p["b2"]["F"]
    for *d, f in ([] if fix == "main" else p["dormers"]):
        if d[0] <= zx <= d[2] and d[1] <= zy <= d[3]: return f
    s = p["b1"] if zx < SPLIT else p["b2"]
    if zy < s["y0e"]: return s["F"] - (s["y0e"] - y) * s["Ke"]
    if zy > s["y0w"]: return s["F"] - (y - s["y0w"]) * s["Kw"]
    return s["F"]


def flat_at(x, y):
    """The flat height of the zone (x, y) is in: a point whose ceiling is below this is under a slope."""
    p = params()
    fix = next((k for r, k in ZONE_FIX if r[0] <= x <= r[2] and r[1] <= y <= r[3]), None)
    for *d, f in ([] if fix else p["dormers"]):
        if d[0] <= x <= d[2] and d[1] <= y <= d[3]: return f
    return (p["b1"] if x < SPLIT else p["b2"])["F"]


def top():
    """The highest flat: walls on the attic run up to this."""
    p = params()
    return max([p["b1"]["F"], p["b2"]["F"]] + [d[4] for d in p["dormers"]])


def breaks():
    """Lines where the ceiling changes plane: (xs, ys)."""
    p = params()
    xs = {SPLIT} | {d[0] for d in p["dormers"]} | {d[2] for d in p["dormers"]} | {r[0] for r, _k in ZONE_FIX} | {r[2] for r, _k in ZONE_FIX}
    ys = {p[s][k] for s in ("b1", "b2") for k in ("y0w", "y0e")} | {d[1] for d in p["dormers"]} | {d[3] for d in p["dormers"]} | {r[1] for r, _k in ZONE_FIX} | {r[3] for r, _k in ZONE_FIX}
    return xs, ys


if __name__ == "__main__":
    p = params()
    print(json.dumps(p, indent=1))
    C = np.array(cells()); ok = (C[:, 2] > 4) & (C[:, 2] < 9.5)
    r = np.array([h - ceil_at(x, y) for x, y, h in C[ok]])
    print("cells %d  residual median %.2f ft  p10 %.2f  p90 %.2f  |r| < 3 in.: %.0f%%" % (len(r), np.median(r), np.percentile(r, 10), np.percentile(r, 90),
                                                                                         100 * (np.abs(r) < 0.25).mean()))
