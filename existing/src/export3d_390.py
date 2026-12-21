"""390 Forest Ave: the proposed (after the gut) layout as 3D walk-through data -> ../walk3d/data_390.json

Reads the plan model the builder set draws from (build390: LV[3..6] and geom()), cuts the door, bifold, entrance and window openings out of the walls,
places furniture (improvised, then checked: nothing on a wall, a door swing, a fixture, a stair or another piece), builds a walking grid and flood-fills it from
each level's entrance so every room is proved reachable.  The schema is export3d_441's.  Run from existing/src:  python3 -I export3d_390.py

FRAME.  build390 draws in a building frame: x runs north, y runs west (sheets: x to the right, y up).  export3d_441 and the viewer use x west, y south.  This file
converts every coordinate once, as a pure rotation (no mirroring):   u = y,   v = OFF - x     (u = west, v = south; OFF = 31 ft keeps the building near the viewer's
scenery).  Door axes swap ('h' <-> 'v'), a hinge on an 'h' door flips lo/hi, a swing on a 'v' door changes sign, and 'x+' <-> 'y-', 'x-' <-> 'y+', 'y+' <-> 'x+',
'y-' <-> 'x-' for every facing.  Furniture, fixtures and the entrance points are authored in the building frame (the sheets) and converted by R(), P(), FD().
"""
import json
import math
import os
import sys

import numpy as np
from shapely import contains_xy
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attic_scan  # noqa: E402
import build390 as b  # noqa: E402
import equipment  # noqa: E402
import tub_access  # noqa: E402
import export3d_441 as e  # noqa: E402
import tour_checks  # noqa: E402

rnd, rings, opening_box, shape_of = e.rnd, e.rings, e.opening_box, e.shape_of
DOOR_H, SILL, HEAD, CELL, RAD = e.DOOR_H, e.SILL, e.HEAD, e.CELL, e.RAD

OFF = 31.0
MAT = [0, 1, -1, 0, 0, OFF]                                   # (x, y) -> (y, OFF - x)
FD = {"x+": "y-", "x-": "y+", "y+": "x+", "y-": "x-"}         # a facing in the building frame -> the drawn frame
OPP = {"x+": "x-", "x-": "x+", "y+": "y-", "y-": "y+"}


def tg(g): return affine_transform(g, MAT)
def P(x, y): return (y, OFF - x)
def R(r): return (r[1], OFF - r[2], r[3], OFF - r[0])         # (x0, y0, x1, y1) rectangle
def Rl(r): return [rnd(v) for v in R(r)]
def polys(g): return [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if p.geom_type == "Polygon" and not p.is_empty]


# ------------------------------------------------------------------------------------------------ attic roof / ceiling (building frame)
# Measured: the scan's headroom cells fitted to planes by attic_scan.py (flat about 7'-10" in the middle, 12 in 12 down to the knee walls, the dormers and the
# stair-hall wing flat at their own heights). This replaced a rule-of-thumb ceiling (flat 7'-9", 11 in 12 from fixed lines) that sat up to 5 in. off the scan.
DORMERS = attic_scan.DORMERS
FLAT = attic_scan.top()                                       # walls on the attic run up to the highest flat


def ceil_at(x, y): return attic_scan.ceil_at(x, y)


def flat_at(x, y): return attic_scan.flat_at(x, y)


def ceil_new(u, v): return ceil_at(OFF - v, u)


def attic_pieces(g, z0, h, cell=.5):
    """Wall pieces that follow the slope: cut g (drawn frame) into 0.5 ft cells, each up to the highest ceiling it touches; nothing under 1.5 ft."""
    out = {}
    if g.is_empty: return []
    minx, miny, maxx, maxy = g.bounds
    for i in range(int(math.floor(minx / cell)), int(math.ceil(maxx / cell))):
        for j in range(int(math.floor(miny / cell)), int(math.ceil(maxy / cell))):
            c = g.intersection(box(i * cell, j * cell, (i + 1) * cell, (j + 1) * cell))
            if c.is_empty or c.area < 1e-4: continue
            top = 0
            for p in polys(c):
                pts = list(p.exterior.coords)[:-1] + [(p.centroid.x, p.centroid.y)]
                top = max(top, max(ceil_new(x, y) for x, y in pts))
            z1 = round(min(top + .03, h), 2)                        # up to the ceiling and a hair past it, so no crack shows where two ceiling planes meet
                                                                    # over a wall (render notes 58, 59); never above the cap h (a window's sill height)
            if z1 < 1.5 or z1 <= z0 + .05: continue
            out.setdefault(z1, []).append(c)
    pieces = []
    for z1, cs in sorted(out.items()):
        pieces += [dict(z0=z0, z1=z1, r=r) for r in rings(unary_union(cs))]
    return pieces


def attic_quads(floor_old):
    """Ceiling quads over the whole attic floor (drawn frame, z up): flat 7'-9" zones, 11-in-12 slopes, flat dormers."""
    bx, by = attic_scan.breaks()
    xs, ys = set(bx), set(by)
    for p in polys(floor_old):
        for x, y in p.exterior.coords: xs.add(round(x, 3)); ys.add(round(y, 3))
        for r in p.interiors:
            for x, y in r.coords: xs.add(round(x, 3)); ys.add(round(y, 3))
    xs = sorted(xs); ys = sorted(ys)
    quads = []
    for ya, yb in zip(ys[:-1], ys[1:]):
        run = None
        for xa, xb in zip(xs[:-1], xs[1:]):
            if xb - xa < 1e-3 or yb - ya < 1e-3 or not floor_old.contains(Point((xa + xb) / 2, (ya + yb) / 2)):
                if run: quads.append(run); run = None
                continue
            ym = (ya + yb) / 2; xm = (xa + xb) / 2
            zc = lambda x, y: _cz(xm, ym, x, y)
            z = (zc(xa, ya), zc(xb, ya), zc(xb, yb), zc(xa, yb))
            if run and abs(run[3] - xa) < 1e-6 and all(abs(p - q) < 1e-6 for p, q in zip(run[4], z)): run[3] = xb
            else:
                if run: quads.append(run)
                run = [xa, ya, yb, xb, z]
        if run: quads.append(run)
    out = []
    for xa, ya, yb, xb, z in quads:
        a, bb, c, d = P(xa, ya), P(xb, ya), P(xb, yb), P(xa, yb)
        out.append([[rnd(a[0]), rnd(a[1]), rnd(z[0], 2)], [rnd(bb[0]), rnd(bb[1]), rnd(z[1], 2)], [rnd(c[0]), rnd(c[1]), rnd(z[2], 2)], [rnd(d[0]), rnd(d[1]), rnd(z[3], 2)]])
    return out


def _cz(xm, ym, x, y):
    """Ceiling height at corner (x, y) of the cell whose centre is (xm, ym): the cell's own zone (flat dormer or slope), evaluated at the corner."""
    return attic_scan.ceil_at(x, y, xm, ym)


# ------------------------------------------------------------------------------------------------ per-level facts (building frame unless noted)
SPEC = {
    3: dict(id="3", label="Apt A", sub="Lower flat", h=7.0, ground=-3.0, entrance=(2.9, 20.0), seeds=[],
            fill=[(30.23, 21.57, 30.6, 23.75)],                                   # an old door on bedroom 2's outside wall (note 14: "closet or outside door? Verify"): drawn closed
            entry_doors={"100"}),
    4: dict(id="4", label="Apt B", sub="Middle flat", h=8.0, ground=-12.0, entrance=(32.6, 7.8), seeds=[(29.8, 25.7)],
            fill=[(31.06, 17.92, 31.39, 20.65)],                                  # the opening over the counter becomes a window (note 17)
            entry_doors={"200", "208"}),
    5: dict(id="5", label="Apt C", sub="Upper flat", h=8.0, ground=-21.0, entrance=(18.3, 18.4), seeds=[], fill=[], entry_doors=set()),
    6: dict(id="6", label="Apt C attic", sub="Attic", h=FLAT, ground=-30.0, entrance=(18.7, 17.2), seeds=[], fill=[], entry_doors=set()),
}
FLOOR_TO_FLOOR = {3: 9.35, 4: 8.76, 5: 9.55}                                      # scan floor heights (390_fixed.json floor_z, m * 3.281): lower->middle->upper->attic
# stairs: (building-frame box, ascent direction, up?, z0 of its first tread, rise in this box, label); landings: (box, height, label)
R4 = FLOOR_TO_FLOOR[4] / 16.0
S4_1 = 7 * R4
S4_2_FULL = 9 * R4
S4_2_BOX = S4_2_FULL * (24.7 - 21.63) / (24.7 - 19.7)                              # the box on the sheet shows 3.07 ft of the 5.0 ft run
L5_LAND = 3.58                                                                    # attic stair landing, 3'-7" up (sheet A-103 note 14)
L5_C_RISE = FLOOR_TO_FLOOR[5] - L5_LAND
L5_DN_DEPTH = S4_2_FULL * (22.5 - 19.7) / (24.7 - 19.7)
ELEV = {3: 0.0}                                                                   # floor elevations, ft above the lower flat's floor (scan floor-to-floor)
for _k in (4, 5, 6): ELEV[_k] = round(ELEV[_k - 1] + FLOOR_TO_FLOOR[_k - 1], 2)
GRADE = -3.0                                                                      # the ground, ft relative to the lower flat's floor (SPEC[3]["ground"])
# The stairwell from the middle flat up to the upper flat: flight A (7 risers), landing, flight B (9 risers) passing over bedroom 1's closet. Its
# footprint is open to the floor above (the attic stair is built over it). The opening over flight A starts at the upper flat's bedroom wall over its
# first tread (x 23.75 here; was 24.5, which left a 5 in. slot in bedroom 4's floor along that wall: headroom there is 7 ft under the wall's header).
SW1_FOOT = [(19.9, 24.7, 23.75, 27.39), (16.85, 24.7, 19.9, 27.39), (16.85, 19.7, 19.52, 24.7)]   # (render notes 39, 48: the opening's edges in the planes of the walls below)
# The stair walls are rebuilt flush (owner, render notes 39, 48, 50, 52: "since we are gutting we can make this wall as flush as we need"): each wall of the
# well is one plane from the floor it starts on up to the attic: south x 16.85 (both stairs), north of the entrance stair's upper flight x 19.52, the attic
# stair's upper flight x 20.4, the attic landing x 23.75, outside wall y 27.39.
# The attic stair's lower flight climbs under the attic floor; the drawings show a "stair bulkhead" with shelves on it over this flight in the attic
# (A-104 keynote 10) but give no height. The video shows a sloped ceiling rising over the flight from the hall ceiling. The tour draws it as a sloped,
# drywalled soffit between the flight's two walls, 6'-9" over the nosing line (no more than 6'-8" over the top nosing), ASSUMED: measure it (G-001).
L5_BULK = (21.0, 21.0, 23.75, 24.0)
# One definition per stairway (building frame, absolute heights): the walk viewer draws and walks these; each level's own "stairs" stay for the renderer.
# A flight's optional dict: rail = the side the handrail is on going up ("left": the inside of the turn, so one rail runs on through the landing, render
# note 37); guard=False: no guard on an open side (the code official, for the attic stair's upper flight: owner, 21 Dec 2026, render note 51).
STAIRWAYS = [
    dict(name="Stair to the upper flat", lo=4, hi=5,
         flights=[((19.9, 24.7, 24.5, 27.39), "x-", ELEV[4], ELEV[4] + S4_1, 7, dict(rail="left")),
                  ((16.85, 19.7, 19.52, 24.7), "y-", ELEV[4] + S4_1, ELEV[5], 9, dict(rail="left"))],
         landings=[((16.85, 24.7, 19.9, 27.39), ELEV[4] + S4_1)]),
    dict(name="Stair to the attic", lo=5, hi=6,
         flights=[((21.0, 21.0, 23.75, 24.0), "y+", ELEV[5], ELEV[5] + L5_LAND, 5, dict(rail="left")),
                  ((16.85, 18.8, 20.4, 24.0), "y-", ELEV[5] + L5_LAND, ELEV[6], 8, dict(rail="left", guard=False))],
         landings=[((16.85, 24.0, 23.75, 27.39), ELEV[5] + L5_LAND)]),
]
STAIRS = {
    3: dict(flights=[], landings=[], holes=[], ceil_holes=[]),
    4: dict(flights=[((19.9, 24.7, 24.5, 27.39), "x-", True, 0.0, S4_1, "Up to the upper flat"),
                     ((16.85, 21.63, 19.52, 24.7), "y-", True, S4_1, S4_2_BOX, "")],
            landings=[((16.85, 24.7, 19.9, 27.39), S4_1, "")], holes=[], ceil_holes=SW1_FOOT),
    5: dict(flights=[((16.85, 19.7, 19.52, 22.5), "y-", False, 0.0, L5_DN_DEPTH, "Down to the entrance"),
                     ((21.0, 21.0, 23.75, 24.0), "y+", True, 0.0, L5_LAND, "Up to the attic"),
                     ((16.85, 18.8, 20.4, 24.0), "y-", True, L5_LAND, L5_C_RISE, "")],
            landings=[((16.85, 24.0, 23.75, 27.39), L5_LAND, "")], holes=SW1_FOOT, ceil_holes=[(16.85, 18.8, 20.4, 24.0), (16.85, 24.0, 23.75, 27.39), L5_BULK]),
    6: dict(flights=[((16.85, 18.8, 20.4, 24.0), "y-", False, 0.0, L5_C_RISE, "Down to the upper flat")],
            landings=[], holes=[(16.85, 18.8, 20.4, 24.0), (16.85, 24.0, 23.75, 27.39)], ceil_holes=[]),
}


# ------------------------------------------------------------------------------------------------ walls, openings
def final_walls_old(fl):
    L = b.LV[fl]; g = b.geom(fl); parts = [g["walls"]]
    for k in ("new", "fix"): parts += [b.wshape(r) for r in L[k]]
    parts += [box(*r) for r in SPEC[fl]["fill"]]
    return unary_union(parts)


def envelope_old(walls, gap=1.6):
    cl = walls.buffer(gap, join_style=2)
    return unary_union([Polygon(p.exterior) for p in polys(cl)]).buffer(-gap, join_style=2)


def half_for(walls, axis, w, a0, a1):
    """Half the thickness of the wall a door sits in (so the cut leaves no sliver)."""
    m = (a0 + a1) / 2
    pr = Point(m, w) if axis == "h" else Point(w, m)
    band = box(m - .3, w - 1.5, m + .3, w + 1.5) if axis == "h" else box(w - 1.5, m - .3, w + 1.5, m + .3)
    for p in polys(walls):
        if not p.buffer(.01).contains(pr): continue
        for q in polys(p.intersection(band)):
            if q.buffer(.01).contains(pr):
                x0, y0, x1, y1 = q.bounds
                ext = max(abs((y1 if axis == "h" else x1) - w), abs((y0 if axis == "h" else x0) - w))
                return min(.9, max(.2, ext + .03))
    return .22


def tdoor(axis, w, a0, a1, hinge, swing):
    if axis == "h":                                            # building frame: y = w, spans x a0..a1  ->  drawn: u = w, spans v
        return dict(axis="v", w=rnd(w), a0=rnd(OFF - a1), a1=rnd(OFF - a0), hinge="hi" if hinge == "lo" else "lo", swing=swing)
    return dict(axis="h", w=rnd(OFF - w), a0=rnd(a0), a1=rnd(a1), hinge=hinge, swing=-swing)


def window_sources(fl):
    """Every window of a level as a shapely polygon in the building frame: the phone scan's (geom) and the 3D scan's (LV[fl]['win'])."""
    out = []
    for o in b.geom(fl)["windows"]: out.append(Polygon(o["pts"]).buffer(0))
    for w in b.LV[fl].get("win", []): out.append(b.wshape(w))
    return out


def classify_windows(fl):
    """-> (straight, angled): straight = dict(axis, w, a0, a1, z0, z1, cut) in the DRAWN frame; angled = dict(p, z0, z1, cut) (two end points, drawn frame)."""
    straight, angled = [], []
    for p in window_sources(fl):
        z0, z1 = SILL, HEAD
        cx, cy = p.centroid.x, p.centroid.y
        if fl == 3 and cx > 20: z0, z1 = 4.6, 6.2                  # bedroom 2's "small high basement window" (note 13): ASSUMED heights
        if fl == 4 and 16.85 < cx < 19.9 and cy > 27.3: z0, z1 = 6.0, 7.95    # the window at the entrance stair's landing (video): high on the wall, sill 2'-2" over the
                                                                    # landing, head at the ceiling line under the floor above (render note 35; it stood 1'-2" into the landing): verify size
        if fl == 5 and cx < 1 and 16 < cy < 19: z0 = 3.2             # kitchen window over the counter run: sill 3'-2" (ASSUMED)
        co = list(p.exterior.coords)[:-1]
        axisal = all(abs(co[i][0] - co[(i + 1) % len(co)][0]) < .05 or abs(co[i][1] - co[(i + 1) % len(co)][1]) < .05 for i in range(len(co)))
        if axisal:
            x0, y0, x1, y1 = p.bounds
            if (x1 - x0) >= (y1 - y0): d = tdoor("h", (y0 + y1) / 2, x0, x1, "lo", 1); cut = box(x0, y0 - .06, x1, y1 + .06)
            else: d = tdoor("v", (x0 + x1) / 2, y0, y1, "lo", 1); cut = box(x0 - .06, y0, x1 + .06, y1)
            straight.append(dict(axis=d["axis"], w=d["w"], a0=d["a0"], a1=d["a1"], z0=z0, z1=z1, cut=tg(cut)))
        else:
            ed = sorted(range(4), key=lambda i: math.hypot(co[(i + 1) % 4][0] - co[i][0], co[(i + 1) % 4][1] - co[i][1]))[:2]
            mids = [((co[i][0] + co[(i + 1) % 4][0]) / 2, (co[i][1] + co[(i + 1) % 4][1]) / 2) for i in ed]
            angled.append(dict(p=[[rnd(v) for v in P(*m)] for m in mids], z0=z0, z1=z1, cut=tg(p.buffer(.06, join_style=2))))
    if fl == 4:                                                    # the opening over the counter (photo; sheet A-102 note 17): sill 3'-2" (ASSUMED)
        d = tdoor("v", 31.225, 17.92, 20.65, "lo", 1)
        straight.append(dict(axis=d["axis"], w=d["w"], a0=d["a0"], a1=d["a1"], z0=3.2, z1=6.5, cut=tg(box(31.06, 17.92, 31.39, 20.65).buffer(.06, join_style=2))))
    return straight, angled


# ------------------------------------------------------------------------------------------------ fixtures
def fixtures(fl, walls_t):
    L = b.LV[fl]; out = []
    for f in L["fx"]:
        k = f[0]
        if k == "xequip": continue                                 # dashed outline of equipment that is being removed
        if k == "wc":
            x, y, face = f[1], f[2], f[3]
            old = {"x-": (x - 2.3, y - .75, x, y + .75), "x+": (x, y - .75, x + 2.3, y + .75), "y+": (x - .75, y, x + .75, y + 2.3), "y-": (x - .75, y - 2.3, x + .75, y)}[face]
            out.append(dict(t="wc", box=Rl(old), face=FD[face]))   # face = the way the bowl points (away from the wall the tank touches)
        elif k == "van":
            bx = Rl(f[1:5]); lng = (bx[2] - bx[0]) > (bx[3] - bx[1])
            sk = [P(*c) for c in b.van_bowls(f)]                       # bowl centres (the 48 in. double in Apt C bath 1: owner)
            out.append(dict(t="van", box=bx, sinks=sorted(rnd(c[0] if lng else c[1]) for c in sk)))
            if len(sk) > 1: out[-1]["mirror_w"] = rnd((max(bx[2] - bx[0], bx[3] - bx[1])))   # one LED mirror as wide as a double vanity (E sheets: one per vanity)
        elif k == "panel":
            out.append(dict(t="panel", box=Rl(f[1:5]), label="Panel " + {3: "A", 4: "B", 5: "C"}[fl], clear=Rl(b.panel_box(f))))
        elif k == "wh":
            out.append(dict(t="wh", box=Rl((f[1] - .8, f[2] - .8, f[1] + .8, f[2] + .8))))
        elif k == "wdstack": out.append(dict(t="wd", box=Rl(f[1:5]), tag=""))
        elif k == "furnace": out.append(dict(t="furn", box=Rl(f[1:5]), tag=""))
        elif k == "fridge": out.append(dict(t="ref", box=Rl(f[1:5]), tag=""))
        elif k == "base": out.append(dict(t="counter", box=Rl(f[1:5]), tag=""))
        elif k == "sinkbase":
            out.append(dict(t="counter", box=Rl(f[1:5]), tag="")); out.append(dict(t="sink", box=Rl(f[1:5]), tag=""))
        elif k in ("washer", "dryer"): out.append(dict(t="uw", box=Rl(f[1:5]), tag="W" if k == "washer" else "D"))
        elif k in ("tub", "range", "dw"): out.append(dict(t=k, box=Rl(f[1:5]), tag=""))
        else: raise ValueError("unhandled fixture " + k)
    for p in L["furn"]:                                            # beds: a fixture (head = the side with the headboard, against the wall)
        if p[0] == "bed": out.append(dict(t="bed", box=Rl(b._furn_geom(p).bounds), head=FD[OPP[p[3]]]))
    for r in L["rooms"]:                                           # the pipe chases (the old chimney's place): a solid box
        if r["name"] == "CHASE": out.append(dict(t="chase", box=Rl(r["rects"][0]), tag=""))
    for f_ in out:                                                 # which side of a fixture is against a wall (its back)
        bx = f_["box"]; strips = {"x-": box(bx[0] - .2, bx[1] + .1, bx[0] - .02, bx[3] - .1), "x+": box(bx[2] + .02, bx[1] + .1, bx[2] + .2, bx[3] - .1),
                                  "y-": box(bx[0] + .1, bx[1] - .2, bx[2] - .1, bx[1] - .02), "y+": box(bx[0] + .1, bx[3] + .02, bx[2] - .1, bx[3] + .2)}
        sc = {kk: v.intersection(walls_t).area / v.area for kk, v in strips.items()}; kk = max(sc, key=sc.get)
        f_["back"] = kk if sc[kk] > .5 else None
    return out


# ------------------------------------------------------------------------------------------------ rooms
SMALL = ("closet", "stair")
def rooms_of(fl):
    """One chip per walkable room: its largest piece; the other pieces of an L-shaped room follow as small entries (floor and lights only)."""
    L = b.LV[fl]; out = []
    for r in L["rooms"]:
        nm = r["name"].replace("\n", " ").split(" (")[0].strip()
        if nm == "Laundry / mechanical": nm = "Laundry / mech"
        big = r["kind"] not in SMALL
        if fl == 4 and r["no"] in ("208", "209"): big = False
        if fl == 5 and r["no"] in ("307", "308", "313"): big = False
        rects = sorted(r["rects"], key=lambda q: -(q[2] - q[0]) * (q[3] - q[1]))
        wet = any(s in nm for s in ("Bath", "Mech", "Laundry"))         # one plank (LVP) floor everywhere (owner, 15 Dec 2026: no tile); wet rooms flagged for the furnishing
        for i, q in enumerate(rects):
            if (q[2] - q[0]) * (q[3] - q[1]) < 1.5: continue
            out.append(dict(name=nm if i == 0 else f"{nm} ({i + 1})", rect=Rl(q), floor="oak", wet=wet, small=(not big) or i > 0))
    if fl == 4: out += [dict(name="Stair hall", rect=Rl((19.86, 21.06, 31.06, 27.38)), floor="oak", small=False)]
    if fl in (5, 6): out = [o for o in out if o["name"] != "Stair"]
    if fl == 6: out += [dict(name="Stair hall", rect=Rl((17.05, 14.5, 20.4, 18.8)), floor="oak", small=False)]
    return out


def lights(fl, interior, attic):
    """The recessed downlights of the electrical set (b390_e / b390_eq lumen-method layout, E-101 to E-104), turned into the
    drawn frame: [x, y, kind]: R6, or FL for a bath fan / light combo (F on the E sheets: its light here, its grille the FAN
    device). Mirrors and entrance lights are fixtures of their own. A light off the interior, or on a slope of the attic, is reported, never moved."""
    import b390_e as E
    D = E.level_devices(fl); D = D if isinstance(D, list) else D[0]
    out = []
    for x in D:
        if x["k"] not in ("R6", "R4", "F", "R6W"): continue                      # R6W: wet-listed downlight over a tub (render note 25)
        u, v = P(x["x"], x["y"])
        if not interior.contains(Point(u, v)): FINDINGS.append(f"390 {fl} LIGHT: {x['k']} at {[rnd(u, 2), rnd(v, 2)]} is outside the interior"); continue
        if attic and ceil_new(u, v) < flat_at(OFF - v, u) - .05: FINDINGS.append(f"390 {fl} LIGHT: {x['k']} at {[rnd(u, 2), rnd(v, 2)]} is on a slope"); continue
        out.append([rnd(u, 2), rnd(v, 2), "FL" if x["k"] == "F" else x["k"]])
    return out


WALL_LIGHT_KINDS = ("WL", "WLL", "WSC", "SCONCE")    # a wall-mounted light on the E sheets (e.g. the attic stair light); "SC" is a smoke alarm, not a sconce


def wall_lights(fl, interior, h=99.0):
    """Wall-mounted lights of the electrical set, drawn frame: {k, p:[x, y] on the wall face, n:[nx, ny] into the room, z: height of the
    fixture's centre over this level's floor (the device's z / h, else 6'-6"), room}. Kept out of 'cans' (those are ceiling points)."""
    import b390_e as E
    D = E.level_devices(fl); D = D if isinstance(D, list) else D[0]
    out = []
    for x in D:
        if not (x["k"] in WALL_LIGHT_KINDS or (x.get("mount") == "wall" and x["k"] in ("R6", "R4", "L", "LT"))): continue
        u, v = P(x["x"], x["y"]); n = x.get("n", (0, 1)); nu, nv = float(n[1]), -float(n[0])
        z = float(x.get("z", x.get("h", 6.5)))
        well = z > h - .3                                                    # over this level's ceiling: a light in the stair well (the renderer puts it on the well's wall)
        if not well and not interior.contains(Point(u + nu * .3, v + nv * .3)): FINDINGS.append(f"390 {fl} LIGHT: wall light {x['k']} at {[rnd(u, 2), rnd(v, 2)]} faces out of the interior"); continue
        out.append(dict(k="WL", p=[rnd(u, 2), rnd(v, 2)], n=[rnd(nu, 3), rnd(nv, 3)], z=rnd(z, 2), room=str(x.get("room", "")), tag=str(x.get("tag", "")), well=well))
    return out


# ------------------------------------------------------------------------------------------------ furniture (improvised, authored in the building frame)
def F(t, r, face=None, **kw):
    """r = (x0, y0, x1, y1) in the building frame; face = the way the front points, in the building frame ('x+' = north, 'y+' = west)."""
    return dict(t=t, box=Rl(r), face=FD[face] if face else None, **kw)


def wall_side(W, r):
    """The side of rectangle r (building frame) that stands against a wall, or None."""
    x0, y0, x1, y1 = r
    strips = {"x-": box(x0 - .2, y0 + .1, x0 - .02, y1 - .1), "x+": box(x1 + .02, y0 + .1, x1 + .2, y1 - .1),
              "y-": box(x0 + .1, y0 - .2, x1 - .1, y0 - .02), "y+": box(x0 + .1, y1 + .02, x1 - .1, y1 + .2)}
    sc = {k: v.intersection(W).area / v.area for k, v in strips.items()}; k = max(sc, key=sc.get)
    return k if sc[k] > .4 else None


def AF(W, t, r, **kw):
    """A piece with its back to the wall it stands against: the front faces away from that wall."""
    k = wall_side(W, r)
    if k is None: raise ValueError(f"{t} {r} has no wall behind it")
    return F(t, r, OPP[k], **kw)


def furniture(fl, W):
    f = []
    # build390's own pieces first (beds are fixtures: see fixtures())
    for p in b.LV[fl]["furn"]:
        k = p[0]
        if k == "bed": continue
        r = tuple(p[1:5])
        if k == "couch": f.append(F("sofa", r, OPP[p[5]]))
        elif k == "tv": f.append(AF(W, "tv", r))
        elif k == "ctable": f.append(F("table", r, None, h=1.4, c="wood"))
        elif k == "table": f.append(F("table", r, None, h=2.45, c="wood", dining=True))
        elif k in ("desk", "dresser", "night"): f.append(AF(W, k, r))
    return [x for x in FURN[fl](W, f) if x]


def furn3(W, f):
    """Lower flat (ceilings 6'-10" to 7'-6")."""
    f += [F("rug", (3.0, 20.8, 9.2, 26.5), None, c="rug1"),                                            # living room
          F("chair", (1.4, 16.0, 3.6, 18.2), "y+", arm=True), F("plant", (1.3, 13.5, 2.3, 14.5), None, h=4.2),
          F("chair", (2.9, 14.6, 3.9, 15.7), "x+"), F("chair", (9.1, 14.6, 10.1, 15.7), "x-"),         # dining table (4 to 9 x, 13.6 to 16.6 y)
          F("chair", (4.8, 16.75, 5.9, 17.85), "y-"), F("chair", (7.1, 16.75, 8.2, 17.85), "y-"), F("art", (4.7, 13.13, 7.9, 13.23), "y+", z0=3.8, z1=5.7, c=0),
          F("table", (14.0, 21.0, 16.4, 23.4), None, h=2.45, c="wood", round=True),   # kitchen
          F("chair", (12.9, 21.7, 13.8, 22.7), "x+"), F("chair", (16.6, 21.7, 17.5, 22.7), "x-"),
          F("chair", (14.7, 20.0, 15.7, 20.9), "y+"), F("chair", (14.7, 23.5, 15.7, 24.4), "y-"),
          F("rug", (2.2, 3.0, 8.8, 9.4), None, c="rug2"), F("art", (3.1, 0.96, 6.1, 1.06), "y+", z0=3.9, z1=5.5, c=1),   # bedroom 1
          F("chair", (8.6, 3.9, 9.8, 5.2), "x+"), F("plant", (1.7, 7.9, 2.7, 8.8), None, h=3.8),
          F("night", (21.4, 24.6, 22.9, 26.05), "y-"), F("night", (27.9, 24.6, 29.4, 26.05), "y-"),         # bedroom 2
          F("rug", (22.8, 17.0, 27.8, 21.8), None, c="rug2"), F("chair", (26.9, 17.2, 28.1, 18.8), "x+"),
          F("plant", (29.3, 13.6, 30.2, 14.5), None, h=3.8), F("art", (21.12, 16.8, 21.22, 19.2), "x+", z0=3.8, z1=5.6, c=2)]
    return f


def furn4(W, f):
    """Middle flat (ceilings 7'-4" to 8'-10")."""
    f += [F("rug", (22.6, 2.6, 28.0, 9.0), None, c="rug1"), F("chair", (27.5, 8.2, 29.7, 10.4), "x-", arm=True),   # living room
          F("plant", (19.5, 10.2, 20.5, 11.2), None, h=4.2), F("art", (19.08, 3.0, 19.18, 7.0), "x+", z0=4.0, z1=6.0, c=0),
          F("chair", (27.0, 1.5, 28.1, 3.0), "x+"), F("chair", (29.0, 3.7, 30.2, 4.8), "y-"),                                  # (its pendant went: render note 34; not in the E set)
          F("table", (24.8, 15.2, 27.0, 17.4), None, h=2.45, c="wood", round=True),   # kitchen eating
          F("chair", (23.6, 15.75, 24.6, 16.85), "x+"), F("chair", (27.2, 15.75, 28.2, 16.85), "x-"), F("chair", (25.35, 14.1, 26.45, 15.1), "y+"),
          F("rug", (2.8, 4.0, 8.4, 10.6), None, c="rug2"), F("art", (0.06, 6.45, 0.16, 7.95), "x+", z0=4.0, z1=5.6, c=1),   # bedroom 2 (art centred over the bed, clear of the window casing: render note 28)
          F("chair", (2.2, 10.3, 3.5, 11.7), "y+"), F("plant", (8.4, 0.65, 9.45, 1.7), None, h=3.8),
          F("rug", (2.8, 20.2, 8.6, 26.0), None, c="rug2"), F("art", (0.06, 23.4, 0.16, 26.4), "x+", z0=4.2, z1=6.2, c=2),   # bedroom 1
          F("chair", (12.4, 23.7, 13.7, 25.2), "y+"), F("plant", (3.6, 14.6, 4.6, 15.6), None, h=3.8),
          F("chair", (9.4, 21.5, 11.6, 23.7), "x-", arm=True)]
    return f


def furn5(W, f):
    """Upper flat (ceilings 7'-2" to 8'-3")."""
    f += [F("rug", (3.4, 2.0, 9.4, 8.2), None, c="rug1"), F("art", (0.06, 3.0, 0.16, 6.4), "x+", z0=4.1, z1=6.1, c=0),   # living room
          F("chair", (6.2, 8.5, 7.3, 9.5), "y+"), F("chair", (8.5, 8.5, 9.6, 9.5), "y+"), F("chair", (4.4, 10.5, 5.4, 11.7), "x+"),
          F("chair", (10.6, 10.5, 11.6, 11.7), "x-"), F("plant", (13.8, 11.8, 14.9, 12.9), None, h=4.2),   # (its pendant went: render note 44; not in the E set)
          F("table", (3.7, 19.4, 5.9, 21.6), None, h=2.45, c="wood", round=True),      # kitchen eating
          F("chair", (4.3, 18.3, 5.3, 19.3), "y+"), F("chair", (4.3, 21.7, 5.3, 22.7), "y-"),
          F("rug", (21.2, 2.6, 27.6, 5.8), None, c="rug2"),                                                                   # bedroom 3 (render note 47: bed on the west wall, 60 x 24 in. desk)
          F("chair", (22.5, 2.35, 23.7, 3.55), "y-"), F("plant", (29.4, 0.3, 30.3, 1.2), None, h=3.8),
          F("art", (25.8, 0.21, 28.2, 0.31), "y+", z0=4.2, z1=6.0, c=1),
          F("night", (24.7, 25.5, 26.2, 27.1), "y-"), F("dresser", (24.1, 19.0, 25.6, 22.0), "x+"),                          # bedroom 4
          F("chair", (27.7, 17.3, 28.9, 18.7), "x+"), F("rug", (25.2, 17.8, 28.6, 23.0), None, c="rug2"),
          F("art", (27.3, 27.0, 30.1, 27.09), "y-", z0=4.2, z1=6.0, c=2), F("plant", (24.2, 23.2, 25.2, 24.2), None, h=3.8)]
    return f


def furn6(W, f):
    """Attic: flat 7'-9" ceiling in the middle, 11 in 12 slopes on both long sides, flat dormers."""
    f = [x for x in f if not (x["t"] == "dresser" and x["box"][0] > 5 and x["box"][1] < 4)]               # (the sheet's bedroom 2 dresser sits in the closet door's swing: moved below)
    f += [F("builtin", (20.85, 22.3, 23.65, 23.3), "y-", z0=rnd(ELEV[5] + L5_LAND + 81 / 12 + .35 - ELEV[6], 2), z1=6.6),   # bedroom 2's nook: built-in shelves on the stair bulkhead (A-104 keynote 10; render note 55)
          F("dresser", (29.6, 10.1, 31.1, 13.1), "x-"),
          F("rug", (3.5, 9.5, 9.8, 18.5), None, c="rug1"), F("chair", (7.5, 4.6, 8.8, 5.8), "y-"),                         # bedroom 1
          F("chair", (8.0, 18.0, 10.2, 20.2), "x-", arm=True), F("plant", (9.5, 8.3, 10.5, 9.3), None, h=3.8),
          F("art", (0.26, 8.3, 0.36, 10.8), "x+", z0=4.0, z1=5.6, c=0),
          F("rug", (24.0, 9.0, 29.4, 14.0), None, c="rug2"), F("chair", (22.2, 4.1, 23.5, 5.3), "y-"),                     # bedroom 2
          F("plant", (23.4, 17.6, 24.4, 18.6), None, h=3.8), F("art", (26.3, 20.75, 29.5, 20.85), "y-", z0=3.6, z1=5.0, c=1)]
    return f


FURN = {3: furn3, 4: furn4, 5: furn5, 6: furn6}


# ------------------------------------------------------------------------------------------------ walking grid and checks
def nav_and_checks(lv, walls, interior, extra_solid, seeds, low=None):
    problems = []
    solid = [shape_of(f["box"]) for f in lv["fx"] if f["t"] != "panel"]
    furn = [x for x in lv["furn"] if x["t"] not in ("rug", "pendant", "art")]
    furn_solid = [shape_of(x["box"]) for x in furn]
    leaves = e.door_leaf_polys(lv["doors"])
    swing = e.swing_zones(lv["doors"])
    clear = [shape_of(f["clear"]) for f in lv["fx"] if f["t"] == "panel"]
    for i, x in enumerate(furn):
        g = shape_of(x["box"]).buffer(-.02)
        if not interior.buffer(.02).contains(g): problems.append(f"{lv['id']}: {x['t']} {x['box']} is off the floor / inside a wall / over a stair opening")
        elif g.intersection(walls).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps a wall")
        for s_ in solid:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps a fixture")
        for s_ in extra_solid:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} is on a stair")
        for s_ in swing:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} is in a door's swing")
        for s_ in clear:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} is in a panel's working space")
        for y in furn[:i]:
            if shape_of(y["box"]).intersection(g).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps {y['t']} {y['box']}")
    for x in lv["furn"]:                                           # art must hang on a wall; rugs must be on the floor
        if x["t"] == "art":
            bx = x["box"]; k = {"x+": "x-", "x-": "x+", "y+": "y-", "y-": "y+"}[x["face"]]
            sb = {"x-": box(bx[0] - .06, bx[1], bx[0], bx[3]), "x+": box(bx[2], bx[1], bx[2] + .06, bx[3]), "y-": box(bx[0], bx[1] - .06, bx[2], bx[1]), "y+": box(bx[0], bx[3], bx[2], bx[3] + .06)}[k]
            if sb.intersection(walls).area < .5 * sb.area: problems.append(f"{lv['id']}: art {bx} does not hang on a wall")
        if x["t"] == "rug" and not interior.buffer(.02).contains(shape_of(x["box"]).buffer(-.02)): problems.append(f"{lv['id']}: rug {x['box']} is off the floor")
    minx, miny, maxx, maxy = interior.bounds
    nx, ny = int(math.ceil((maxx - minx) / CELL)), int(math.ceil((maxy - miny) / CELL))
    xs = minx + (np.arange(nx) + .5) * CELL; ys = miny + (np.arange(ny) + .5) * CELL
    XX, YY = np.meshgrid(xs, ys)
    blk = [walls] + solid + furn_solid + list(extra_solid) + ([low] if low is not None else [])
    block = unary_union(blk).buffer(RAD)
    block = unary_union([block] + [l.buffer(.3) for l in leaves])
    grid = contains_xy(interior.difference(block), XX, YY)
    seen = np.zeros_like(grid)
    for k, (ex, ey) in enumerate(seeds):
        ix, iy = int((ex - minx) / CELL), int((ey - miny) / CELL)
        if not (0 <= iy < ny and 0 <= ix < nx and grid[iy, ix]): problems.append(f"{lv['id']}: the entrance point {[ex, ey]} is not walkable"); continue
        stack = [(iy, ix)]; seen[iy, ix] = True
        while stack:
            a, b_ = stack.pop()
            for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                na, nb = a + da, b_ + db
                if 0 <= na < ny and 0 <= nb < nx and grid[na, nb] and not seen[na, nb]:
                    seen[na, nb] = True; stack.append((na, nb))
    grid &= seen
    for r in lv["rooms"]:
        if r["small"] and r["name"] != "Hall": continue
        x0, y0, x1, y1 = r["rect"]
        ii = (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
        n = int((grid & ii).sum()); r["cells"] = n
        if n < 4: problems.append(f"{lv['id']}: room '{r['name']}' is not reachable from the entrance (only {n} walkable cells)")
    rows = ["".join("1" if v else "0" for v in grid[j]) for j in range(ny)]
    return dict(x0=rnd(minx), y0=rnd(miny), cell=CELL, nx=nx, ny=ny, rows=rows), problems


# ------------------------------------------------------------------------------------------------ one level
def level(fl):
    sp = SPEC[fl]; L = b.LV[fl]; h = sp["h"]; attic = fl == 6
    wold = final_walls_old(fl)
    walls = tg(wold)
    for r in WALL_CUT.get(fl, []): walls = walls.difference(box(*r))
    env_old = envelope_old(wold)                                   # the outside face of the outer walls, filled
    floor_old = env_old
    shell = tg(env_old)
    st = STAIRS[fl]
    holes_t = [tg(box(*r)) for r in st["holes"]]
    interior = tg(floor_old).difference(unary_union(holes_t)) if holes_t else tg(floor_old)
    # doors and bifolds
    door_ops = []
    for d in L["doors"]:
        o = tdoor(d[1], d[2], d[3], d[4], d[5], d[6]); o["kind"] = "entry" if d[0] in sp["entry_doors"] else "door"; door_ops.append(o)
    for o in door_ops:                                             # owner's tour review: hinge each leaf so it opens into the corner, not across the way in (tour_checks HINGE)
        for (lf, ax, w, a0), hg in DOOR_HINGE.items():
            if lf == fl and o["axis"] == ax and abs(o["w"] - w) < .01 and abs(o["a0"] - a0) < .01: o.update(hg)
    door_ops += [dict(o) for o in EXTRA_DOORS.get(fl, [])]
    for bf in L["bifolds"]:
        o = tdoor(bf[1], bf[2], bf[3], bf[4], "lo", 1); o.update(hinge="lo", swing=0, kind="bifold"); door_ops.append(o)
        if fl == 4 and o["axis"] == "h" and abs(o["w"] - 15.3) < .01 and abs(o["a0"] - 18.6) < .01: o["hinge"] = "hi"   # tour QC: Apt B bedroom 1 closet pair stacks at its east jamb, clear of the room door
    for o in door_ops: o["half"] = half_for(walls, o["axis"], o["w"], o["a0"], o["a1"])
    for o in door_ops:                                             # owner's tour review: attic bath doors become barn doors (no leaf swinging into the small baths)
        for (lf, ax, w, a0), side in BARN.items():
            if lf == fl and o["axis"] == ax and abs(o["w"] - w) < .01 and abs(o["a0"] - a0) < .01: barn_door(o, side, walls)
    straight, angled = classify_windows(fl)
    win_ops = [dict(axis=w["axis"], w=w["w"], a0=w["a0"], a1=w["a1"], z0=w["z0"], z1=w["z1"]) for w in straight]
    door_cuts = [opening_box(o["axis"], o["w"], o["a0"], o["a1"], o["half"]) for o in door_ops]
    win_cuts = [w["cut"] for w in straight] + [w["cut"] for w in angled]
    full = walls.difference(unary_union(door_cuts + win_cuts))
    emit = (lambda g, z0: attic_pieces(g, z0, h)) if attic else (lambda g, z0: [dict(z0=z0, z1=h, r=r) for r in rings(g)])
    pieces = emit(full, 0)
    for (x0, y0, x1, y1, _l) in L.get("beams", []):               # a new beam overhead (A-103 keynote 19): dropped 10 in. below the ceiling, 6 in. wide,
        hz = abs(x1 - x0) >= abs(y1 - y0)                          # drywalled (render note 43); the engineer's size sets the real drop
        g = tg(box(min(x0, x1), y0 - .25, max(x0, x1), y0 + .25) if hz else box(x0 - .25, min(y0, y1), x0 + .25, max(y0, y1))).difference(walls)
        pieces += [dict(z0=rnd(h - 10 / 12, 2), z1=h, r=r) for r in rings(g) if Polygon(r[0]).area > .05]
    for o, c in zip(door_ops, door_cuts):                          # head over each door (whether or not the scan drew wall there)
        g = c.intersection(shell)
        pieces += emit_range(g, DOOR_H, h, attic)
    sill_parts = []
    for w, c in [(w, w["cut"]) for w in straight + angled]:
        g = walls.intersection(c)
        if g.is_empty: continue
        sill_parts.append(g)
        pieces += emit_range(g, 0, w["z0"], attic) + emit_range(g, w["z1"], h, attic)
    sill_g = unary_union(sill_parts) if sill_parts else Polygon()
    no_base = unary_union([tg(box(*r)) for r in STAIRS[fl]["holes"]] + [tg(box(*f_[0])) for sw in STAIRWAYS for f_ in sw["flights"] + sw["landings"]])
    base = rings(unary_union([full, sill_g]).buffer(.035, join_style=2).difference(no_base.buffer(.015, join_style=2)))   # no base along a stair or over an opening: the stair's
                                                                    # skirt boards replace it there (render notes 36, 40)
    rooms = rooms_of(fl)
    if fl == 5: rooms = [r for r in rooms if r["name"] != "Pantry"]          # the pantry closet is now kitchen (owner, 11 Dec 2026)
    fx = fixtures(fl, walls)
    furn = furniture(fl, wold)
    review_edits(fl, fx, furn, walls)
    kitchen_std(fl, fx)
    fx[:], eqn = equipment.attach("390", fl, fx, walls.difference(unary_union([opening_box(o["axis"], o["w"], o["a0"], o["a1"]) for o in door_ops])), interior); FINDINGS.extend(f"390 {fl} EQUIP: {n}" for n in eqn)   # real sizes from the M / P / E schedules
    FINDINGS.extend(f"TUB-AP {n}" for n in tub_access.attach("390", fl, fx, furn, walls, interior, rooms))     # access panel at every tub mixer
    for f in fx:                                                   # Apt C bath 1: the P set's valve, 8 in. toward the apron; with the pantry gone (owner, 11 Dec 2026) the valve
        if fl == 5 and f["t"] == "tub" and [round(v, 2) for v in f["box"]] == [24.6, 15.6, 27.1, 20.6]:   # drops to the usual 28 in. tub/shower height and the AP is in the back of the kitchen base
            f["valve"] = "y+"; f["ap"] = dict(side="y+", off=0.46, z=2.33, vz=2.33, room="Kitchen", size=1.0, frame=14 / 12, at=[25.2, 20.6], pc=[24.95, 20.6])
            FINDINGS[:] = [n for n in FINDINGS if not n.startswith("TUB-AP 390 5: tub [24.6, 15.6")]
        # Apt B bath 2 (owner, 20 Dec 2026): the tub's end wall is a 3-piece wall kit and is not cut. The mixer is served from the other side: a
        # removable 22 x 22 in. screwed panel (24 in. frame) on the boxed chase's east face, in the mechanical closet's recess (Mechanical (2),
        # x 8.73 to 9.52), on the valve's line; the chase is 2.4 ft deep, so the panel is sized to reach in. Drawings to confirm (A / P sets)
        if fl == 4 and f["t"] == "tub" and [round(v, 2) for v in f["box"]] == [0.54, 12.26, 5.54, 14.76]:
            f["valve"] = "x+"; f["ap"] = dict(side="x+", off=3.193, z=3.78, room="Mechanical (chase face)", size=22 / 12, frame=2.0, pc=[8.733, 13.4], removable=True)
            FINDINGS[:] = [n for n in FINDINGS if not n.startswith("TUB-AP 390 4: tub [0.54, 12.26")]
    cans = lights(fl, interior, attic)
    wlights = wall_lights(fl, interior, h)
    walls_nav = walls.difference(unary_union(door_cuts))
    # stairs
    stairs = [dict(box=Rl(bx), dir=FD[d], up=up, rise=rnd(rise, 2), label=lab, **({"z0": rnd(z0, 2)} if z0 else {})) for bx, d, up, z0, rise, lab in st["flights"]]
    landings = [dict(box=Rl(bx), z=rnd(z, 2), label=lab) for bx, z, lab in st["landings"]]
    extra_solid = [tg(solid_part(bx, d, z0, rise)) for bx, d, up, z0, rise, lab in st["flights"] if up] + [tg(box(*bx)) for bx, z, lab in st["landings"]]
    low = None
    if attic:
        lowE = box(-5, -5, 40, 4.78).difference(unary_union([box(*d) for d in DORMERS]))
        lowW = unary_union([box(-5, 22.2, 16.72, 40), box(23.98, 21.87, 40, 40)])
        low = tg(unary_union([lowE, lowW]))
    assert interior.geom_type == "Polygon", (fl, interior.geom_type)
    lv = dict(id=sp["id"], label=sp["label"], sub=sp["sub"], h=h, shell=rings(shell)[0][:1], floor=rings(interior)[0] if interior.geom_type == "Polygon" else rings(interior)[0],
              pieces=pieces, windows=win_ops, doors=[{k: v for k, v in o.items() if k != "half"} for o in door_ops], rooms=rooms, fx=fx, furn=furn,
              entrance=[rnd(v) for v in P(*sp["entrance"])], base=base, cans=cans, wlights=wlights, ground=sp["ground"])
    if angled: lv["windows_diag"] = [dict(p=w["p"], z0=w["z0"], z1=w["z1"]) for w in angled]
    if stairs: lv["stairs"] = stairs
    if landings: lv["landings"] = landings
    ceil_holes = [tg(box(*r)) for r in st["ceil_holes"]]
    if fl == 4 and ceil_holes:                                     # tour QC: the opening over flight 2 stops over the stair hall's north wall (y 11.15-11.48) and
        ceil_holes = [h_.difference(box(18.0, 9.0, 21.45, 15.2)).difference(box(18.0, 9.0, 24.4, 11.3)) for h_ in ceil_holes]   # the closet's east wall
        ceil_holes = [h_ for h_ in ceil_holes if not h_.is_empty]                                                                 # (x 21.3-21.63): no slits
    if ceil_holes and not attic:
        c_ = tg(floor_old).difference(unary_union(ceil_holes)); lv["ceil"] = rings(c_)[0]
    if attic: lv["ceil_quads"] = attic_quads(floor_old)
    # every polygon in rings(interior) must be a single polygon with holes: the floor
    seeds = [P(*sp["entrance"])] + [P(*s) for s in sp["seeds"]]
    if sp["seeds"]: lv["entrance_extra"] = [[rnd(v) for v in P(*s)] for s in sp["seeds"]]
    lv["nav"], pr = nav_and_checks(lv, walls_nav, interior, extra_solid, seeds, low)
    LAST.update(walls=walls_nav, interior=interior)
    return lv, pr


def solid_part(bx, d, z0, rise, head=6.5):
    """The part of a rising flight a walker cannot stand under: where its underside is lower than 6'-6\"."""
    x0, y0, x1, y1 = bx
    t = 1.0 if rise <= 0 else max(0.0, min(1.0, (head - z0) / rise))
    if d == "x+": return box(x0, y0, x0 + (x1 - x0) * t, y1)
    if d == "x-": return box(x1 - (x1 - x0) * t, y0, x1, y1)
    if d == "y+": return box(x0, y0, x1, y0 + (y1 - y0) * t)
    return box(x0, y1 - (y1 - y0) * t, x1, y1)


def emit_range(g, z0, h, attic):
    if g.is_empty: return []
    if attic: return attic_pieces(g, z0, h)
    return [dict(z0=z0, z1=h, r=r) for r in rings(g)]


# ------------------------------------------------------------------------------------------------ owner's tour review (drawn frame; tour only, not the trade sets)
WALL_CUT = {5: [(19.2, 18.6, 19.7, 20.58), (23.28, 21.06, 25.45, 23.32)]}   # + the pantry closet (313) goes: the kitchen counter runs through to the boxed chase (owner, 11 Dec 2026)                      # upper flat Bath 1: the stub partition in the middle of the room goes (owner: "move the wall")


def _same(b1, b2, tol=.02): return all(abs(u - v) < tol for u, v in zip(b1, b2))


def _find(items, bx):
    for it in items:
        if _same(it["box"], bx): return it
    raise ValueError(f"review edit: no piece at {bx}")


def flush(bx, side, walls, reach=3.0):
    """Slide box bx toward `side` until it touches a wall (within reach ft); returns the new box."""
    d = {"x-": (-1, 0), "x+": (1, 0), "y-": (0, -1), "y+": (0, 1)}[side]
    for k in range(int(reach / .01)):
        t = k * .01
        q = [bx[0] + d[0] * t, bx[1] + d[1] * t, bx[2] + d[0] * t, bx[3] + d[1] * t]
        lead = {"x-": (q[0] - .01, q[1] + .02, q[0], q[3] - .02), "x+": (q[2], q[1] + .02, q[2] + .01, q[3] - .02),   # only the leading face counts,
                "y-": (q[0] + .02, q[1] - .01, q[2] - .02, q[1]), "y+": (q[0] + .02, q[3], q[2] - .02, q[3] + .01)}[side]   # so a piece already touching a side wall still slides
        if box(*lead).intersection(walls).area > 1e-6: return [rnd(v) for v in q]
    return list(bx)


def snap_back(f, walls):
    """A piece with a back (desk, dresser, nightstand, TV, shelf) slides back until its back touches the wall behind it (up to 6 in.)."""
    if f["t"] not in ("desk", "dresser", "night", "tv", "shelf") or not f.get("face"): return
    nb = flush(f["box"], OPP[f["face"]], walls, .5)
    if nb != list(f["box"]): f["box"] = nb


def kitchen_std(fl, fx):
    """Owner's review (kitchens), drawn frame, tour only: standard widths, fillers 3 in. or less, 30 in. top-freezer refrigerators, an
    over-the-range microwave over every range (renderer), lazy Susans at the inside corners of the middle and upper flats, and the laundry
    machines under one continuous top (full-size 27 in. front-loaders, so that top is 41 in. high). 'cabs' = every base cabinet along the run
    (x on a north/south wall, y on an east/west wall). Moves against the trade sets (task #60, ask first): lower flat fridge 3 in. narrower;
    middle flat sink 1 ft south, range 1/2 in. west; upper flat sink 8 in. north, range 10 in. east."""
    if fl not in (3, 4, 5): return
    fx[:] = [f for f in fx if f["t"] not in e.KT]
    K = lambda t, b, back, **kw: dict(t=t, box=[rnd(v) for v in b], back=back, tag=kw.pop("tag", ""), **kw)
    if fl == 3:
        fx += [K("ref", (16.4, 10.23, 18.9, 12.73), "y-", tag="topfreezer"), K("tfill", (18.9, 10.23, 19.15, 12.31), "y-"),
               K("counter", (19.15, 10.23, 26.65, 12.31), "y-", cabs=[[23.65, 26.65, "sink"]]),
               K("range", (19.15, 10.23, 21.65, 12.31), "y-"), K("dw", (21.65, 10.23, 23.65, 12.31), "y-"), K("sink", (23.65, 10.23, 26.65, 12.31), "y-")]
    if fl == 4:
        fx += [K("counter", (15.15, -0.06, 18.64, 2.02), "y-", cabs=[[17.65, 17.72, "filler"], [17.72, 18.64, "lsdoor"]]),
               K("range", (15.15, -0.06, 17.65, 2.02), "y-"),
               K("counter", (18.64, -0.06, 20.72, 8.35), "x+", cabs=[[-0.06, 2.02, "hidden"], [2.02, 2.94, "lsdoor"], [2.94, 3.11, "filler"],
                                                                     [3.11, 6.11, "sink"], [8.11, 8.35, "filler"]]),
               K("sink", (18.64, 3.11, 20.72, 6.11), "x+"), K("dw", (18.64, 6.11, 20.72, 8.11), "x+"),
               K("ref", (18.22, 8.35, 20.72, 10.85), "x+", tag="topfreezer"), K("tfill", (18.22, 10.85, 20.72, 11.1), "x+"),
               # laundry pair under one top: 33 in. deep spaces as the drawings (A-102 keynote 14; ventless dryer 32-1/4 in., owner 20 Dec 2026)
               K("counter", (11.76, 9.3, 14.51, 13.8), "x-", top=3.4), K("uw", (11.76, 11.55, 14.51, 13.8), "x-", tag="W"), K("uw", (11.76, 9.3, 14.51, 11.55), "x-", tag="D")]
    if fl == 5:
        fx += [K("counter", (25.02, 23.3, 27.1, 30.95), "x+", cabs=[[23.3, 23.45, "filler"], [23.45, 25.95, "sink"], [27.95, 28.87, "lsdoor"], [28.87, 30.95, "hidden"]]),
               K("sink", (25.02, 23.45, 27.1, 25.95), "x+"), K("dw", (25.02, 25.95, 27.1, 27.95), "x+"),
               K("counter", (16.3, 28.87, 25.02, 30.95), "y+", cabs=[[16.3, 16.35, "filler"], [16.35, 19.35, "pair"], [19.35, 21.35, "drawers"],
                                                                    [23.85, 24.1, "filler"], [24.1, 25.02, "lsdoor"]]),
               K("range", (21.35, 28.87, 23.85, 30.95), "y+"), K("ref", (13.8, 28.12, 16.3, 30.95), "y+", tag="topfreezer"),
               # owner, 11 Dec 2026: the pantry closet goes; full-size washer and dryer stacked at the west end (W/D-C), one 36 in. top from there
               # to the boxed chase, joining the sink run (an L). The base by the chase has the tub's access panel in its back. The stack itself ('wd')
               # now comes from the drawings (build390 'wdstack', 33 in. deep space, 20 Dec 2026), so it is not added here.
               K("counter", (20.75, 21.1, 25.45, 23.85), "y-", cabs=[[20.75, 20.8, "filler"], [20.8, 22.3, "drawers"], [22.3, 23.52, "door"],
                                                                   [23.52, 25.02, "pair"], [25.02, 25.45, "hidden"]])]


def review_edits(fl, fx, furn, walls):
    drop = lambda bx: furn.remove(_find(furn, bx))
    def move(bx, nb, **kw): it = _find(furn, bx); it["box"] = [rnd(v) for v in nb]; it.update(kw)
    if fl == 3:                                                    # lower flat (Apt A)
        for bx in ([16.0, 27.4, 18.2, 29.6],                       # armchair (no armchairs anywhere)
                   [21.0, 14.6, 23.4, 17.0], [21.7, 17.2, 22.7, 18.1], [21.7, 13.5, 22.7, 14.4],
                   [20.0, 15.3, 20.9, 16.3], [23.5, 15.3, 24.4, 16.3],   # kitchen dinette (no tables in kitchens)
                   [7.9, 28.3, 8.8, 29.3], [13.6, 0.8, 14.5, 1.7]):     # plants at a bed foot / a doorway
            drop(bx)
        move([22.3, 24.0, 25.7, 26.0], [22.3, 22.9, 25.7, 24.9])  # coffee table 16 in. off the sofa
        bed = _find(fx, [0.95, 23.9, 7.62, 28.9]); bed["box"] = flush(bed["box"], "y+", walls)   # bedroom 1: long side on the south wall
        y0, y1 = bed["box"][1], bed["box"][3]
        move([0.95, 22.3, 2.45, 23.8], [0.95, y0 - 1.55, 2.45, y0 - .05])
        move([0.96, 24.9, 1.06, 27.9], [0.96, (y0 + y1) / 2 - 1.5, 1.06, (y0 + y1) / 2 + 1.5])
        move([2.95, 18.97, 6.45, 20.97], [3.0, 18.97, 6.3, 20.47])   # desk off the bath door's casing, 18 in. deep so its chair stays out of the bed's 30 in.
        move([3.9, 21.2, 5.2, 22.4], [3.6, 20.6, 4.9, 21.8])
        drop([11.28, 20.6, 12.78, 23.0])                           # bedroom 1 dresser: in front of the wall register and the bedroom door; the room has a closet
        # bedroom 2, owner's option A (bed kept, both sides open), adjusted: the 2 ft move west would block Bath 2's only door (x 12.95), so the desk is
        # 41 in. wide on the north wall, 3 ft clear of that door, with its chair at its west end 2.5 ft off the bed foot
        # R5 (owner): the dresser blocked the way to the bed. Bed turned 90 degrees, its head on the south wall and its long side against the east
        # (window) wall; the desk takes the north wall with the room in front of it, the dresser the south wall, one nightstand at the head
        def near(items, t, cx, cy):
            return min((i for i in items if i["t"] == t), key=lambda i: math.hypot((i["box"][0] + i["box"][2]) / 2 - cx, (i["box"][1] + i["box"][3]) / 2 - cy))
        bed = _find(fx, [19.4, 3.1, 26.07, 8.1]); bed.update(box=[21.07, 0.8, 26.07, 7.47], head="y-", back="y-"); bed["ok"] = ["BED"]
        furn.remove(near(furn, "night", 25.3, 8.8)); n2 = near(furn, "night", 25.3, 2.3); n2.update(box=[19.5, 0.8, 21.0, 2.3], face="y+")
        dk = near(furn, "desk", 18.0, 1.75); dk.update(box=[17.2, 7.9, 20.6, 9.9], face="y-")
        ch = near(furn, "chair", 18.0, 3.5); ch.update(box=[18.1, 6.5, 19.2, 7.7], face="y+")
        dr = near(furn, "dresser", 18.0, 9.1); dr.update(box=[15.95, 0.8, 18.95, 2.3], face="y+")
        rg = near(furn, "rug", 19.0, 5.5); rg.update(box=[18.7, 1.5, 25.8, 8.6])
        ar = near(furn, "art", 18.0, 9.8); ar.update(box=[17.9, 9.78, 20.3, 9.88])
    if fl == 4:                                                    # middle flat (Apt B)
        for bx in ([8.2, 1.3, 10.4, 3.5], [21.5, 19.4, 23.7, 21.6],
                   [15.2, 4.0, 17.4, 6.2], [15.75, 6.4, 16.85, 7.4], [15.75, 2.8, 16.85, 3.8], [14.1, 4.55, 15.1, 5.65],
                   [0.65, 21.55, 1.7, 22.6]):                      # bedroom 2 plant: in the bath doorway, and no room beside the window once the bed has 30 in.
            drop(bx)
        # living room (owner, 20 Dec 2026: registers stay where the M set puts them): the sofa stands 14 in. off the south wall so the high wall
        # supply at x 4.88 blows over its back; the coffee table (16 in. off its front) and the rug move with it
        move([2.0, 8.8, 9.0, 11.8], [2.0, 7.65, 9.0, 10.65])
        move([3.5, 4.5, 7.5, 6.5], [3.5, 4.35, 7.5, 6.35])
        move([2.6, 3.0, 9.0, 8.4], [3.1, 2.7, 8.9, 7.95])
        bed = _find(fx, [4.7, 24.28, 9.7, 30.95]); bed["box"] = [3.06, 24.28, 8.06, 30.95]   # 30 in. on both sides, desk chair clear
        move([9.8, 29.45, 11.3, 30.95], [8.16, 29.45, 9.66, 30.95])
        move([0.54, 29.45, 3.54, 30.95], [0.54, 29.45, 2.98, 30.95])   # a 29 in. chest beside the bed head
        move([10.3, 27.5, 11.7, 28.8], [10.6, 27.5, 11.75, 28.8])
        # bedroom 1: the bed has 30 in. past its foot except the 16 in. beside the closet's corner, a dead corner off the walkway
        _find(fx, [22.39, 24.28, 27.39, 30.95])["ok"] = ["BED"]
    if fl == 5:                                                    # upper flat (Apt C)
        for bx in ([19.4, 25.1, 21.6, 27.3], [18.3, 25.7, 19.3, 26.7], [21.7, 25.7, 22.7, 26.7],
                   [19.0, 5.4, 22.0, 6.9], [23.2, 5.8, 24.2, 6.8], [16.2, -0.2, 20.2, 1.8], [17.3, 2.1, 18.7, 3.3]):   # bedroom 4: dresser, plant, desk at the bed foot
            drop(bx)
        move([3.3, 23.0, 6.7, 25.0], [3.3, 24.45, 6.7, 26.45])
        bed = _find(fx, [20.43, -0.2, 27.1, 4.8]); bed["box"] = [20.85, -0.2, 27.1, 4.3]   # bedroom 4: a full-size bed (54 x 75 in.) leaves 30 in. on its free side
        move([25.5, 4.8, 27.1, 6.3], [25.6, 4.4, 27.1, 5.9])
        # R5 (owner): bedroom 4 had no desk (student flat). A 33 x 18 in. desk on the north wall at the data outlet, clear of the closet's bifold (2 ft) and the bed foot
        furn.append(dict(t="desk", box=[15.6, -0.2, 18.35, 1.3], face="y+")); furn.append(dict(t="chair", box=[16.2, 1.45, 17.3, 2.65], face="y-"))
        move([27.0, 0.9, 27.09, 3.7], [27.0, .65, 27.09, 3.45])
        # bedroom 3 (render note 47) and Bath 1 (toilet beside the vanity, render note 45): the drawings (build390 LV[5]) now carry both layouts
    if fl == 6:                                                    # attic (Apt C attic)
        for bx in ([18.0, 20.8, 20.2, 23.0], [8.3, 20.5, 9.3, 21.5], [17.6, 6.6, 18.6, 7.6]): drop(bx)
        bed = _find(fx, [14.18, 0.4, 20.85, 5.4]); bed["box"] = flush(bed["box"], "y-", walls)   # bedroom 2: long side on the knee wall, 30 in. on the other
        dy = bed["box"][1] - 0.4
        move([19.35, 5.5, 20.85, 7.0], [19.35, 5.5 + dy, 20.85, 7.0 + dy])
        move([20.75, 1.5, 20.85, 4.7], [20.75, 1.5 + dy, 20.85, 4.7 + dy])
        it = _find(furn, [10.1, -0.1, 13.1, 1.4]); it.update(face="y-", box=flush([18.3, 8.5, 20.7, 9.9], "y+", walls))   # dresser off the bed foot, onto the south wall clear of the switch and the bath wall's register
    for f in furn: snap_back(f, walls)


BARN = {(6, "h", 19.715, 8.8): 1, (6, "h", 8.785, 8.8): -1}    # (level, axis, w, a0) in the drawn frame -> the bedroom side (+1 = the w+ side); both slide west ("lo")


def barn_door(o, side, walls, ov=.04, t=.125, gap=.06):
    """Turn a swing door into a barn door: the panel hangs on the bedroom face of the wall and slides toward a0 (the open position is stored as
    o['panel'], a box in the drawn frame). Panel = the opening + 1/2 in. each side, 1-1/2 in. thick, 3/4 in. off the wall face."""
    a0, a1, w, W = o["a0"], o["a1"], o["w"], o["a1"] - o["a0"]
    hz = o["axis"] == "h"
    seg = walls.intersection(box(a0 - W, w - .6, a0 - .05, w + .6) if hz else box(w - .6, a0 - W, w + .6, a0 - .05))
    bx = seg.bounds
    face = (bx[3] if side > 0 else bx[1]) if hz else (bx[2] if side > 0 else bx[0])
    c0, c1 = sorted((face + side * gap, face + side * (gap + t)))
    lo, hi = a0 - W - ov, a0 + ov
    o.update(kind="barn", slide="lo", swing=side, panel=[rnd(v) for v in ((lo, c0, hi, c1) if hz else (c0, lo, c1, hi))], face=rnd(face))


DOOR_HINGE = {(4, "v", 9.685, 16.55): dict(hinge="hi"), (6, "v", 7.165, 0.8): dict(hinge="lo"),     # (level, axis, w, a0) in the drawn frame -> override
              (5, "v", 13.525, 12.865): dict(hinge="hi", swing=1)}          # equipment-closet double doors: each leaf hinged on its outer jamb, both opening the same way (a pair, not a post in the middle)
EXTRA_DOORS = {}                                                   # (fl -> extra openings; the pantry opening went with the pantry, 11 Dec 2026)
FINDINGS = []
ACCEPTED = []                                                       # existing conditions the owner settled with the code official (reported, not findings)
try: DEVICES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "walk3d", "devices_390.json")))["levels"]
except OSError: DEVICES = []


def build():
    out = dict(id="390", name="390 Forest Ave", short="390 Forest", start=0, levels=[]); problems = []
    for i, fl in enumerate((3, 4, 5, 6)):
        lv, pr = level(fl)
        lv["elev"] = ELEV[fl]; lv["ground"] = rnd(GRADE - ELEV[fl], 2)
        holes = [tg(box(*r)) for r in STAIRS[fl]["holes"]]
        if holes and fl - 1 in ELEV:                                # walls standing at a floor opening carry on down through the floor structure to the ceiling
            well = LAST["walls"].intersection(unary_union(holes).buffer(0.6, join_style=2))     # below (the well's walls between the two floors); not over a flight or landing
            well = well.difference(unary_union([tg(box(*bx)) for sw in STAIRWAYS for bx, *_r in sw["flights"] + sw["landings"]]))
            zc = rnd(ELEV[fl - 1] + SPEC[fl - 1]["h"] - ELEV[fl], 2)
            lv["well_walls"] = [dict(z0=zc, z1=0.0, r=r) for r in rings(well) if Polygon(r[0]).area > 0.05]
        if holes and out["levels"] and fl - 1 in ELEV:              # the level below's stair-well wall lights that stand on this floor opening's walls show here too
            dz = ELEV[fl] - ELEV[fl - 1]; edge = unary_union(holes).boundary
            for w_ in out["levels"][-1].get("wlights", []):
                if w_.get("well") and edge.distance(Point(*w_["p"])) < .1 and w_["z"] - dz > -1.0:
                    lv.setdefault("wlights", []).append(dict(w_, z=rnd(w_["z"] - dz, 2), well=False, below=True))
        lv["bid"] = "390"                                           # the renderer scopes a few 390-only details by it (pano_furnish, pano_equipment)
        out["levels"].append(lv); problems += pr
        FINDINGS.extend(tour_checks.check_level("390", lv, LAST["walls"], LAST["interior"], DEVICES[i] if i < len(DEVICES) else None))
    out["flats"] = [dict(name="Apt A", level=0, at=out["levels"][0]["entrance"]), dict(name="Apt B", level=1, at=out["levels"][1]["entrance"]),
                    dict(name="Apt C", level=1, at=out["levels"][1]["entrance_extra"][0])]     # Apt C's front door (208) is on the middle floor, at the foot of its stair
    out["stairways"] = []
    for sw in STAIRWAYS:                                            # drawn frame; z absolute (ft above the lower flat's floor)
        fl = [dict(box=Rl(f_[0]), dir=FD[f_[1]], z0=rnd(f_[2], 2), z1=rnd(f_[3], 2), risers=f_[4], **(f_[5] if len(f_) > 5 else {})) for f_ in sw["flights"]]
        ld = [dict(box=Rl(bx), z=rnd(z, 2)) for bx, z in sw["landings"]]
        out["stairways"].append(dict(name=sw["name"], lo=[3, 4, 5, 6].index(sw["lo"]), hi=[3, 4, 5, 6].index(sw["hi"]), flights=fl, landings=ld))
    lid = ELEV[5] + L5_LAND + 81 / 12                               # the attic stair bulkhead: ASSUMED, its soffit sloped 6'-9" over the nosing line (zc: the hall ceiling it rises
    out["bulkheads"] = [dict(box=Rl(L5_BULK), z=rnd(lid, 2), top=rnd(lid + 0.35, 2), zc=rnd(ELEV[5] + SPEC[5]["h"], 2), over=[1, 0], clear=rnd(81 / 12, 4),   # from), no higher than
                             assumed=True, note="attic stair bulkhead (shelves on it in the attic): sloped soffit, height assumed, measure")]          # lid (6'-8" over the top nosing)
    import pano_stairs                                              # the stairs' parts (treads, nosings, skirts, rails, brackets, guards) for the viewer and the checks
    lay = pano_stairs.layout(out)
    out["stair_parts"] = [pano_stairs.rounded(p) for p in lay["parts"]]
    for lv in out["levels"]:                                        # a stair-well wall light sits on the wall face the stair sees at its height (the floors' wall
        for w_ in lv.get("wlights", []):                            # faces differ by up to 4 in. in the scan): its copy on the floor above lands on the same face
            if not (w_.get("well") or w_.get("below")): continue
            (x, y), (nx, ny), za = w_["p"], w_["n"], lv["elev"] + w_["z"]
            for t in np.arange(-0.8, 0.81, 0.02):
                if lay["_world"].wall_at(x - nx * t, y - ny * t, za, skip_stairs=False, slabs=False):
                    w_["p"] = [rnd(x - nx * (t - 0.01), 3), rnd(y - ny * (t - 0.01), 3)]; break
    for sw_ in out["stairways"]:
        for f in sw_["flights"]:
            F_ = next(F for F in lay["_world"].flights if F.f is f)
            f["head"] = pano_stairs.head_lanes(lay["_world"], F_)      # [s, lowest solid over 3 lanes] for the viewer's eye height
    fnd, acc = tour_checks.check_stairs("390", out, lay)
    FINDINGS.extend(fnd); ACCEPTED.extend(acc)
    return out, problems


LAST = {}


if __name__ == "__main__":
    data, problems = build()
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "walk3d"); os.makedirs(dst, exist_ok=True)
    path = os.path.join(dst, "data_390.json")
    with open(path, "w") as fh: json.dump(data, fh, separators=(",", ":"))
    for lv in data["levels"]:
        print(lv["label"], "pieces", len(lv["pieces"]), "windows", len(lv["windows"]), "+diag", len(lv.get("windows_diag", [])), "doors", len(lv["doors"]), "fx", len(lv["fx"]), "furn", len(lv["furn"]),
              "stairs", len(lv.get("stairs", [])), "nav", lv["nav"]["nx"], "x", lv["nav"]["ny"], "rooms", [(r["name"], r.get("cells")) for r in lv["rooms"] if not r["small"] or r["name"] == "Hall"])
    print("bytes", os.path.getsize(path))
    print("PROBLEMS:", len(problems))
    for p in problems: print("  ", p)
    print("FINDINGS (owner's review rules, tour_checks.py):", len(FINDINGS))
    for p in FINDINGS: print("  ", p)
    print("STAIR NOTES (existing conditions: accepted by the code official, or to measure; not findings):", len(ACCEPTED))
    for p in ACCEPTED: print("  ", p)
