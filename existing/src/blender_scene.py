"""Blender (Cycles) scene builder for the panorama tour: one level of one house at a time.

Reads the same walk3d/data_*.json the live viewer uses (walls with openings cut, doors, windows, rooms,
fixtures, furniture, stairs, lights) and builds a detailed, bevelled, procedurally textured model of it.
Run through render_panos.py; needs the 'bpy' wheel (Blender as a python module) and shapely.
"""
import json, math, os
import numpy as np
import bpy
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely.ops import unary_union
from pano_geom import Builder, F, Rz, Rx, Ry, T
import pano_mats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "walk3d")
EYE = 5.4
DOOR_H = 6.67


def load(bid):
    return json.load(open(os.path.join(DATA, "data_%s.json" % bid)))


def frame(ox, oy, ang, oz=0.0):
    """local x along 'ang' (radians, drawn frame), local y = z cross x, origin at (ox, oy, oz)."""
    return T(ox, oy, oz) @ Rz(ang)


def orient(b, face):
    """Furniture frame: local x = width, local y = depth measured from the FRONT, z up. Returns (matrix, w, d)."""
    x0, y0, x1, y1 = b
    if face == "y+": return frame(x1, y1, math.pi), x1 - x0, y1 - y0
    if face == "x+": return frame(x1, y0, math.pi / 2), y1 - y0, x1 - x0
    if face == "x-": return frame(x0, y1, -math.pi / 2), y1 - y0, x1 - x0
    return frame(x0, y0, 0.0), x1 - x0, y1 - y0


OPP = {"x+": "x-", "x-": "x+", "y+": "y-", "y-": "y+"}


class Ctx:
    def __init__(self, lv):
        self.lv = lv; self.h = lv["h"]
        P = lambda r: Polygon(r[0], r[1:]).buffer(0)
        self.walls = unary_union([P(p["r"]) for p in lv["pieces"] if p["z0"] == 0 and p["z1"] > 3.5])
        self.walls = unary_union([self.walls] + [sbox(*f["box"]) for f in lv["fx"] if f["t"] == "chase"])
        self.floorp = P(lv["floor"])
        self.shellp = Polygon(lv["shell"][0]).buffer(0)
        nv = lv["nav"]; self.nav = nv
        self.grid = np.array([[c == "1" for c in row] for row in nv["rows"]], bool)
        self.fxboxes = [f["box"] for f in lv["fx"]]
        self.attic = "ceil_quads" in lv

    def free(self, x, y):
        nv = self.nav
        i = int((x - nv["x0"]) / nv["cell"]); j = int((y - nv["y0"]) / nv["cell"])
        return 0 <= j < self.grid.shape[0] and 0 <= i < self.grid.shape[1] and bool(self.grid[j, i])

    def is_wall(self, x, y, tol=0.02):
        return self.walls.buffer(tol).contains(Point(x, y))

    def inside(self, x, y):
        return self.floorp.contains(Point(x, y))

    def span(self, axis, w, a, half=0.2):
        """faces of the wall on the line (axis, w), measured across it at position a."""
        ln = LineString([(a, w - 1.2), (a, w + 1.2)]) if axis == "h" else LineString([(w - 1.2, a), (w + 1.2, a)])
        g = ln.intersection(self.walls)
        segs = [g] if g.geom_type == "LineString" else [s for s in getattr(g, "geoms", []) if s.geom_type == "LineString"]
        k = 1 if axis == "h" else 0
        best = None
        for s in segs:
            c = [p[k] for p in s.coords]
            if not c: continue
            lo, hi = min(c), max(c)
            if lo - 0.05 <= w <= hi + 0.05: best = (lo, hi)
        return best

    def faces(self, o):
        m = (o["a0"] + o["a1"]) / 2
        for p in self.lv["pieces"]:      # the header piece over the opening gives the wall faces exactly
            if p["z0"] > 3.5:
                r = p["r"][0]; xs = [q[0] for q in r]; ys = [q[1] for q in r]
                al, ac = (xs, ys) if o["axis"] == "h" else (ys, xs)
                if min(al) - 0.05 <= m <= max(al) + 0.05 and min(ac) - 0.05 <= o["w"] <= max(ac) + 0.05 and 0.2 < max(ac) - min(ac) < 1.3:
                    return min(ac), max(ac)
        a = self.span(o["axis"], o["w"], o["a0"] - 0.06); b = self.span(o["axis"], o["w"], o["a1"] + 0.06)
        c = [s for s in (a, b) if s]
        if not c: return o["w"] - 0.19, o["w"] + 0.19
        lo = max(s[0] for s in c); hi = min(s[1] for s in c)
        if hi - lo < 0.2 or hi - lo > 1.3: return o["w"] - 0.19, o["w"] + 0.19
        return lo, hi

    def front(self, b, back=None):
        """Which side of a fixture faces the open room (the most free floor right in front of it)."""
        x0, y0, x1, y1 = b; sc = {}
        for k in ("x-", "x+", "y-", "y+"):
            n = 0; tot = 0
            for t in np.linspace(0.12, 0.88, 7):
                for dd in (0.35, 0.8):
                    if k == "x-": p = (x0 - dd, y0 + (y1 - y0) * t)
                    elif k == "x+": p = (x1 + dd, y0 + (y1 - y0) * t)
                    elif k == "y-": p = (x0 + (x1 - x0) * t, y0 - dd)
                    else: p = (x0 + (x1 - x0) * t, y1 + dd)
                    tot += 1; n += self.free(*p)
            ln = (y1 - y0) if k[0] == "x" else (x1 - x0)
            other = (x1 - x0) if k[0] == "x" else (y1 - y0)
            sc[k] = n / tot + (0.2 if ln >= other - 0.05 else 0) + (0.35 if self.wallside(b, OPP[k]) else 0) + (0.1 if back and OPP[back] == k else 0)
        return max(sc, key=sc.get)

    def wallside(self, b, side):
        x0, y0, x1, y1 = b; n = 0
        for t in (0.25, 0.5, 0.75):
            p = {"x-": (x0 - 0.15, y0 + (y1 - y0) * t), "x+": (x1 + 0.15, y0 + (y1 - y0) * t), "y-": (x0 + (x1 - x0) * t, y0 - 0.15), "y+": (x0 + (x1 - x0) * t, y1 + 0.15)}[side]
            n += self.is_wall(p[0], p[1], 0.06) or not self.inside(*p)
        return n >= 2

    def ceil_z(self, x, y):
        if not self.attic: return self.h
        best = None
        for q in self.lv["ceil_quads"]:
            xs = [p[0] for p in q]; ys = [p[1] for p in q]
            if min(xs) - 1e-6 <= x <= max(xs) + 1e-6 and min(ys) - 1e-6 <= y <= max(ys) + 1e-6:
                A = np.array([[p[0], p[1], 1] for p in q]); zz = np.array([p[2] for p in q])
                co = np.linalg.lstsq(A, zz, rcond=None)[0]
                z = co[0] * x + co[1] * y + co[2]
                best = z if best is None else min(best, z)
        return best if best is not None else self.h


# =============================================================================================== shell
def rect_rings(g):
    out = []
    geoms = [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]
    for p in geoms:
        if p.area < 1e-4: continue
        out.append([list(p.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in p.interiors])
    return out


def tidy_rings(rings, close=0.12, tol=0.02):
    """Wall outlines carry sub-inch jogs and slivers where wall segments meet (0.003 to 0.05 ft). Each one shows as a faint
    vertical crease on an otherwise flat wall, so close notches narrower than about an inch and drop collinear points."""
    try:
        p = Polygon(rings[0], rings[1:]).buffer(0)
        q = p.buffer(-0.05, join_style=2).buffer(0.05, join_style=2)                      # spikes under an inch
        q = q.buffer(close, join_style=2).buffer(-close, join_style=2).simplify(tol, preserve_topology=True)
        if q.is_empty or q.area < p.area * 0.9: return [rings]
        return rect_rings(q) or [rings]
    except Exception:
        return [rings]


def build_shell(B, lv, C):
    h = lv["h"]
    B.tag = "shell"
    # pieces with the same height range are fused first: two solids that meet on a mitre leave a hairline seam
    open_top = bool((lv.get("ceil") or [])[1:]) or bool(lv.get("_above"))    # a ceiling with a stair opening: a wall's top can show at the opening's edge (closed, never a black slit)
    groups = {}
    for p in lv["pieces"]:
        try: groups.setdefault((p["z0"], p["z1"]), []).append(Polygon(p["r"][0], p["r"][1:]).buffer(0))
        except Exception: groups.setdefault((p["z0"], p["z1"]), [])
    for (z0, z1), polys in groups.items():
        if not polys: continue
        u = unary_union([q.buffer(0.01, join_style=2) for q in polys]).buffer(-0.01, join_style=2)
        for rr in rect_rings(u):
            for r2 in tidy_rings(rr):
                B.poly("wall", r2, z0, z1, bottom=abs(z0) > 1e-6, top=z1 < h - 0.01 or C.attic or open_top)      # (a header hanging into a stair well below the floor: closed underneath)
    # structural floor (dark, shows only in the plank joints) and the ceiling slab; both overlap the walls so no light leaks
    holes_f = lv["floor"][1:]
    slab = C.shellp
    for hr in holes_f: slab = slab.difference(Polygon(hr))
    below, above = lv.get("_below"), lv.get("_above")            # stacked scene (stair viewpoints): the level under / over this one is built too
    zs0 = max(-1.0, -below["gap"] + 0.012) if below else -1.0     # the slab stays inside the floor structure, clear of the ceiling below
    if below:                                                      # its dark edge stays back from the opening: the painted edge (below) shows there
        for hr in lv.get("_wells", []): slab = slab.difference(Polygon(hr).buffer(0.25, join_style=2))
    for r in rect_rings(slab): B.poly("oakgap", r, zs0, -0.052)
    holes_f = lv.get("_wells", holes_f)                            # the stair openings (a bulkhead hole is not a well)
    if C.attic:
        for q in lv["ceil_quads"]:
            B.quad("ceil", *q)
            B.quad("ceil", *[(p[0], p[1], p[2] + 0.4) for p in q])
            for a, b_ in zip(q, q[1:] + q[:1]):                    # tour QC: closed edges, so a step between two panels (7.68 / 7.77 ft) is a face, not a slit
                zt_ = max(h + 0.5, a[2] + 0.4, b_[2] + 0.4)                 # up past the highest neighbour (steps reach 1.4 ft at the slopes)
                B.quad("ceil", a, b_, (b_[0], b_[1], zt_), (a[0], a[1], zt_))
        ring = C.shellp.buffer(0.3, join_style=2).difference(C.shellp.buffer(0.02, join_style=2))
        for o in lv["windows"]:
            cut = sbox(o["a0"], o["w"] - 1, o["a1"], o["w"] + 1) if o["axis"] == "h" else sbox(o["w"] - 1, o["a0"], o["w"] + 1, o["a1"])
            lo = ring.intersection(cut)
            ring = ring.difference(cut)
            for r in rect_rings(lo): B.poly("ownsiding", r, 0, o["z0"]); B.poly("ownsiding", r, o["z1"], h + 0.5)
        for r in rect_rings(ring): B.poly("ownsiding", r, -1.0, h + 0.5)
    elif lv.get("exposed"):
        import pano_exposed
        pano_exposed.build(B, lv, C)
    else:
        cp = Polygon(lv["ceil"][0], lv["ceil"][1:]) if lv.get("ceil") else C.shellp
        for r in rect_rings(cp): B.poly("ceil", r, h, h + (min(0.8, above["gap"] - 0.07) if above else 0.8))      # (under the floor planks above)
        for hr in (lv.get("ceil") or [])[1:]:            # stair shaft above the opening
            hp = Polygon(hr)
            if above or any(hp.buffer(0.05).contains(Polygon(q)) for q in lv.get("_bulk", [])): continue      # the level above is built / a bulkhead (drawn with the stairs)
            for r in rect_rings(hp.buffer(0.25, join_style=2).difference(hp)): B.poly("wall", r, h + 0.8, h + 8.0, bottom=False)   # above the slab (the slab's own hole faces close h..h+0.8; overlapping them renders black)
            for r in rect_rings(hp.buffer(0.25, join_style=2)): B.poly("ceil", r, h + 8.0, h + 8.4)
    for hr in holes_f:                                       # stair well below a floor opening
        hp = Polygon(hr)
        if below:                                            # the level below is built: only the floor structure's edge at the opening, down to its ceiling
            for r in rect_rings(hp.buffer(0.3, join_style=2).difference(hp.buffer(0.004, join_style=2))): B.poly("wall", r, -below["gap"] + 0.004, -0.003, top=True)   # (never coplanar with the ceiling's edge below: Cycles renders coincident faces black)
            # the floor's edge at the opening is drywall up to the finished floor (it covers the boards' cut ends: no LVP line on the well's walls, render
            # notes 38, 50); where a flight arrives the stair's own flush nose caps it (pano_stairs)
            continue
        deep = max([s["rise"] for s in lv.get("stairs", []) if s.get("up") is False] or [3.0])
        for r in rect_rings(hp.buffer(0.3, join_style=2).difference(hp)): B.poly("wall", r, -deep - 1.0, -1.0, top=False)
        for r in rect_rings(hp.buffer(0.02, join_style=2).difference(hp.buffer(-0.045, join_style=2))): B.poly("trim", r, -1.02, 0.0)
        for r in rect_rings(hp.buffer(0.3, join_style=2)): B.poly("woodl", r, -deep - 1.4, -deep - 0.04)
        for r in rect_rings(hp): B.poly("oak", r, -deep - 0.045, -deep, bottom=False)                      # the landing at the foot of the flight: finished floor, not bare slab
        for r in rect_rings(hp.difference(hp.buffer(-0.05, join_style=2))): B.poly("trim", r, -deep, -deep + 0.27, bottom=False)   # and its base
    # baseboards: TR-1 (finish sets): 3-1/4 in. primed MDF base, plain face with an eased top edge - stock, cut and nailed, no cap or shoe
    for r in lv["base"]:
        bp = Polygon(r[0], r[1:]).buffer(0)
        for rr in rect_rings(bp): B.poly("trim", rr, 0.0, BASE_H - 0.02, bottom=False)
        for rr in rect_rings(bp.buffer(-0.01, join_style=2)): B.poly("trim", rr, BASE_H - 0.02, BASE_H, bottom=False)   # the eased top edge
    build_floor(B, lv, C)


def build_floor(B, lv, C):
    """Individual oak planks (5 in. wide, random lengths, staggered), and real tiles with grout in the wet rooms."""
    B.tag = "floor"
    region = C.shellp.buffer(-0.08, join_style=2)
    for hr in lv["floor"][1:]: region = region.difference(Polygon(hr).buffer(0.02))
    x0, y0, x1, y1 = region.bounds
    rs = np.random.RandomState(11)
    PW, GAP, TH = 4.25 / 12, 0.004, 0.058
    from shapely.prepared import prep
    pr = prep(region)
    y = y0
    while y < y1:
        x = x0 - rs.rand() * 5
        while x < x1:
            ln = 2.0 + rs.rand() * 4.5
            r = sbox(x + GAP / 2, y + GAP / 2, x + ln - GAP / 2, y + PW - GAP / 2)
            x += ln
            if not pr.intersects(r): continue
            rn = rs.rand()
            if pr.contains(r): g = r
            else: g = r.intersection(region)
            for part in ([g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]):
                if part.area < 0.01: continue
                b = part.bounds
                if abs((b[2] - b[0]) * (b[3] - b[1]) - part.area) < 1e-3:
                    B.rbox("oak", b[0], b[1], -TH, b[2], b[3], 0.0, r=0.004, rnd=rn, grain=(0, 1, 2))
                else:
                    for rr in rect_rings(part):
                        V0 = len(B.b.get("oak", {}).get("V", []))
                        B.poly("oak", rr, -TH, 0.0, rnd=rn, bottom=False)
        y += PW
    # tile rooms
    for rm in lv["rooms"]:
        if rm["floor"] != "tile": continue
        a0, b0, a1, b1 = rm["rect"]
        B.rbox("grout", a0, b0, 0.0, a1, b1, 0.014, r=0.002)
        tw, tl, g = 1.0, 2.0, 0.012
        lng = (a1 - a0) >= (b1 - b0)
        sx, sy = (tl, tw) if lng else (tw, tl)
        j = 0; yy = b0
        while yy < b1 - 0.02:
            xx = a0 - (sx / 2 if (j % 2 and lng) else 0)
            if not lng: xx = a0
            i = 0
            while xx < a1 - 0.02:
                off = (sy / 2 if (i % 2 and not lng) else 0)
                ty0 = yy - off
                cx0, cx1 = max(xx + g / 2, a0 + 0.004), min(xx + sx - g / 2, a1 - 0.004)
                cy0, cy1 = max(ty0 + g / 2, b0 + 0.004), min(ty0 + sy - g / 2, b1 - 0.004)
                if cx1 - cx0 > 0.03 and cy1 - cy0 > 0.03: B.rbox("tile", cx0, cy0, 0.0, cx1, cy1, 0.022, r=0.004)
                if not lng and off and ty0 + sy < b1:        # fill the last half tile of an offset column
                    pass
                xx += sx; i += 1
            yy += sy; j += 1
        if not lng:                                          # offset columns leave a strip at the far end: add one more row
            i = 0; xx = a0
            while xx < a1 - 0.02:
                if i % 2:
                    ty0 = yy - sy / 2
                    cx0, cx1 = max(xx + g / 2, a0 + 0.004), min(xx + sx - g / 2, a1 - 0.004)
                    cy0, cy1 = max(ty0 + g / 2, b0 + 0.004), min(ty0 + sy - g / 2, b1 - 0.004)
                    if cx1 - cx0 > 0.03 and cy1 - cy0 > 0.03: B.rbox("tile", cx0, cy0, 0.0, cx1, cy1, 0.022, r=0.004)
                xx += sx; i += 1


# =============================================================================================== doors
def door_leaf(B, wd, H=6.57, t=0.115, hardware=True, pull=False):
    """Two-panel shaker door in its own frame: x from the hinge edge (0) to the latch edge (wd), y = thickness centred on 0."""
    st, tr, br, mr = min(0.38, wd * 0.24), 0.38, 0.72, 0.40
    zb = 0.04
    e = 0.012
    B.rbox("door", 0, -t / 2, zb, st, t / 2, H, r=e, seg=2); B.rbox("door", wd - st, -t / 2, zb, wd, t / 2, H, r=e, seg=2)
    B.rbox("door", st, -t / 2, zb, wd - st, t / 2, zb + br, r=e, seg=2, flat="x- x+")
    B.rbox("door", st, -t / 2, H - tr, wd - st, t / 2, H, r=e, seg=2, flat="x- x+")
    zm = 2.82
    B.rbox("door", st, -t / 2, zm, wd - st, t / 2, zm + mr, r=e, seg=2, flat="x- x+")
    B.rbox("door", st - 0.02, -0.012, zb + br - 0.02, wd - st + 0.02, 0.012, H - tr + 0.02, r=0.003)
    if not hardware: return
    x = wd - 0.23; z = 3.02
    for s in (-1, 1):
        if pull:
            B.tube("black", [(x, s * t / 2, z - 0.25), (x, s * (t / 2 + 0.07), z - 0.25), (x, s * (t / 2 + 0.07), z + 0.25), (x, s * t / 2, z + 0.25)], 0.018, 8)
            continue
        B.tube("black", [(x, s * (t / 2 - 0.005), z), (x, s * (t / 2 + 0.028), z)], 0.095, 20)
        B.tube("black", [(x, s * (t / 2 + 0.02), z), (x, s * (t / 2 + 0.16), z)], 0.03, 10)
        B.tube("black", [(x + 0.02, s * (t / 2 + 0.15), z), (x - 0.2, s * (t / 2 + 0.15), z), (x - 0.38, s * (t / 2 + 0.14), z)], 0.027, 10)


BASE_H = 3.25 / 12                                    # TR-1 base height
CAS_W, CAS_T = 2.25 / 12, 0.6875 / 12                 # TR-1 casing: 2-1/4 in. x 11/16 in.


def casing(B, W, H, z0=0.0, stool=False):
    """TR-1 casing on one wall face (finish sets): 2-1/4 in. primed MDF, eased edges, mitred at the head corners; at a window a 3/4 in. stool with
    an apron of the same casing below. Local x along the opening (0..W), local y INTO the wall (the room is at y<0)."""
    cw, ct = CAS_W, CAS_T
    zb = z0 + (0.06 if stool else 0.0)
    rv = 0.012                                                              # tour QC: set ON the jamb edge (a 3/16 in. reveal), so no open joint shows
    B.rbox("trim", -cw + rv, -ct, zb, rv, 0.01, H + cw - rv, r=0.008)       # legs: run past the head so the mitre reads as one frame
    B.rbox("trim", W - rv, -ct, zb, W + cw - rv, 0.01, H + cw - rv, r=0.008)
    B.rbox("trim", rv, -ct, H - rv, W - rv, 0.01, H + cw - rv, r=0.008)      # head
    if stool:
        B.rbox("trim", -cw - 0.08, -0.13, z0, W + cw + 0.08, 0.02, z0 + 0.06, r=0.01, seg=2)   # stool: 3/4 in., eased nose, 1 in. past the casing
        B.rbox("trim", -cw, -ct + 0.004, z0 - cw, W + cw, 0.01, z0, r=0.008)                   # apron: the same 2-1/4 in. casing


def bifold_room_side(lv, o):
    """+1 if the room a closet bifold opens into lies on the +w side of its wall, else -1 (the closet is the smaller room)."""
    m = (o["a0"] + o["a1"]) / 2; sc = {}
    for s in (-1, 1):
        p = (m, o["w"] + s * 1.0) if o["axis"] == "h" else (o["w"] + s * 1.0, m)
        best = None
        for r in lv["rooms"]:
            x0, y0, x1, y1 = r["rect"]
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
                a = (x1 - x0) * (y1 - y0) + (0 if not r["small"] else -1000)
                best = a if best is None else max(best, a)
        sc[s] = -1e9 if best is None else best
    return 1 if sc[1] >= sc[-1] else -1


def barn_door(B, o, H, J):
    """Owner's tour review (attic baths): a sliding barn door on the bedroom face, shown slid open. o['panel'] is the open panel's box in plan;
    header board, flat black track over the closed and open positions, two strap hangers, a bar pull, a hook-and-eye privacy latch inside the
    bath on the far jamb, and a floor guide at the near jamb."""
    hz = o["axis"] == "h"; sd = o["swing"]; p = o["panel"]; face = o["face"]
    lo, hi = (p[0], p[2]) if hz else (p[1], p[3])
    c0, c1 = (p[1], p[3]) if hz else (p[0], p[2])
    P, t = hi - lo, c1 - c0
    a0, a1 = o["a0"], o["a1"]; end = a1 + (hi - a0)                # the closed panel's far edge
    def wbox(mat, u0, v0, z0, u1, v1, z1, **kw):                   # a box given along (u) and across (v) the wall
        v0, v1 = min(v0, v1), max(v0, v1)
        if hz: B.rbox(mat, u0, v0, z0, u1, v1, z1, **kw)
        else: B.rbox(mat, v0, u0, z0, v1, u1, z1, **kw)
    Hp = H + 0.08                                                  # the panel laps the head jamb by 1 in.
    wbox("trim", lo - 0.12, face, Hp + 0.06, end + 0.12, face + sd * 0.06, Hp + 0.52, r=0.006)          # 1x6 header board
    wbox("black", lo - 0.08, face + sd * 0.06, Hp + 0.26, end + 0.08, face + sd * 0.085, Hp + 0.38, r=0.004)   # flat bar track
    for u in (lo - 0.08, end + 0.08):                              # track stops
        wbox("black", u - 0.02, face + sd * 0.085, Hp + 0.24, u + 0.02, face + sd * 0.12, Hp + 0.40, r=0.004)
    M = frame(lo, (c0 + c1) / 2, 0.0) if hz else frame((c0 + c1) / 2, lo, math.pi / 2)
    B.push(M); door_leaf(B, P, Hp, t, hardware=False)
    ls = sd if hz else -sd                                         # the room face of the panel in the panel's own frame
    for u in (0.35, P - 0.35):                                     # strap hangers up to the wheels on the track
        B.rbox("black", u - 0.07, ls * (t / 2) - (0.0 if ls > 0 else 0.02), Hp - 0.55, u + 0.07, ls * (t / 2) + (0.02 if ls > 0 else 0.0), Hp + 0.30, r=0.004)
        B.tube("black", [(u, ls * (t / 2 + 0.02), Hp + 0.32), (u, ls * (t / 2 + 0.07), Hp + 0.32)], 0.11, 18)
    xp = P - 0.3                                                   # bar pull near the leading edge, on the room face
    B.tube("black", [(xp, ls * t / 2, 2.6), (xp, ls * (t / 2 + 0.08), 2.6), (xp, ls * (t / 2 + 0.08), 3.6), (xp, ls * t / 2, 3.6)], 0.03, 8)
    B.pop()
    wbox("black", a1 - J - 0.035, face - sd * 0.02, 3.45, a1 - J, face - sd * 0.12, 3.6, r=0.003)   # privacy hook on the bath side of the far jamb
    for v0, v1 in ((face, face + sd * 0.05), (face + sd * (0.06 + t + 0.01), face + sd * (0.06 + t + 0.04))):   # floor guide fins either side of the panel
        wbox("black", a0 - J - 0.16, v0, 0.0, a0 - J - 0.04, v1, 0.12, r=0.003)
    wbox("black", a0 - J - 0.16, face, 0.0, a0 - J - 0.04, face + sd * (0.06 + t + 0.04), 0.02, r=0.002)


def build_doors(B, lv, C):
    out = []
    pair = {}
    ds = lv["doors"]
    for i, p in enumerate(ds):
        for j, q in enumerate(ds):
            if i != j and p["kind"] != "bifold" and q["kind"] != "bifold" and p["axis"] == q["axis"] and abs(p["w"] - q["w"]) < 0.05 and abs(p["a1"] - q["a0"]) < 0.05:
                pair[i] = ("first", j); pair[j] = ("second", i)
    for di, o in enumerate(lv["doors"]):
        B.tag = "door%d" % di
        a0, a1, w = o["a0"], o["a1"], o["w"]
        own0, own1 = a0, a1
        if di in pair:
            if pair[di][0] == "first": a1 = ds[pair[di][1]]["a1"]
            else: a0 = ds[pair[di][1]]["a0"]
        W = a1 - a0
        f0, f1 = C.faces(dict(o, a0=a0, a1=a1)); H = DOOR_H; J = 0.0625
        hz = o["axis"] == "h"
        frame_it = not (di in pair and pair[di][0] == "second")
        # casings on both faces (skip a face that looks outdoors)
        for fc, sg in ((f0, -1), (f1, 1)):
            mid = ((a0 + a1) / 2, fc + sg * 0.5) if hz else (fc + sg * 0.5, (a0 + a1) / 2)
            if not C.shellp.contains(Point(*mid)) or not frame_it: continue
            if o["kind"] == "barn" and sg == o["swing"]: continue          # a barn door's panel hangs on that face: no casing behind it
            if hz: M = frame(a0, fc, 0.0) if sg < 0 else frame(a1, fc, math.pi)
            else: M = frame(fc, a1, -math.pi / 2) if sg < 0 else frame(fc, a0, math.pi / 2)
            B.push(M); casing(B, W, H); B.pop()
        # jamb lining and stops (in a frame along the opening, y across the wall from f0 to f1)
        M = frame(a0, f0, 0.0) if hz else frame(f1, a0, math.pi / 2)
        D = f1 - f0
        if frame_it:
            B.push(M)
            B.rbox("trim", 0, -0.004, 0, J, D + 0.004, H - J, r=0.004, flat="z+"); B.rbox("trim", W - J, -0.004, 0, W, D + 0.004, H - J, r=0.004, flat="z+")
            B.rbox("trim", 0, -0.004, H - J, W, D + 0.004, H, r=0.004)
            B.pop()
        wd = W - 2 * J - 0.02
        if di in pair:
            wd = (own1 - own0) - J - 0.014
            a0, a1 = (own0, own1 + J) if pair[di][0] == "first" else (own0 - J, own1)
        kind = o["kind"]
        if kind == "open":                                                    # a cased opening: jamb lining and casing, no leaf
            out.append(dict(o=o, closed=False)); continue
        if kind == "barn":
            barn_door(B, o, H, J); out.append(dict(o=o, closed=False)); continue
        if kind == "bifold" and not o.get("closed"):
            # open (owner's review: every door open but the entrance): the panels fold in pairs and stand square to the wall at the jambs, on the room side
            n = 4 if W > 3.4 else 2; q = (W - 2 * J) / n; tp = 0.09
            hs = bifold_room_side(lv, o)
            fs = f1 if hs > 0 else f0
            ang = (math.pi / 2 if hs > 0 else -math.pi / 2) if hz else (0.0 if hs > 0 else math.pi)
            st = o.get("hinge") if o.get("hinge") in ("lo", "hi") else "lo"         # a single pair stacks at its hinge jamb
            ends = [(st, 0), (st, 1)] if n == 2 else [("lo", 0), ("lo", 1), ("hi", 0), ("hi", 1)]
            for end, k in ends:
                hx = (a0 + J + tp / 2 + 0.008 + k * (tp + 0.006)) if end == "lo" else (a1 - J - tp / 2 - 0.008 - k * (tp + 0.006))
                Mi = frame(hx, fs - hs * 0.02, ang) if hz else frame(fs - hs * 0.02, hx, ang)
                B.push(Mi); door_leaf(B, q - 0.016, H - J - 0.03, tp, hardware=False)
                if k == 1:
                    for s_ in (-1, 1): B.tube("black", [(q - 0.14, s_ * 0.045, 3.0), (q - 0.14, s_ * 0.085, 3.0)], 0.045, 14)
                B.pop()
            out.append(dict(o=o, closed=False)); continue
        if kind == "bifold":
            n = 4 if W > 3.4 else 2; q = (W - 2 * J) / n
            for i in range(n):
                u0 = a0 + J + i * q + 0.008
                Mi = frame(u0, w, 0.0) if hz else frame(w, u0, math.pi / 2)
                B.push(Mi); door_leaf(B, q - 0.016, H - J - 0.03, 0.09, hardware=False)
                if i in ((1, 2) if n == 4 else (1,)):
                    px = q - 0.016 - 0.12 if (i == 1 and n == 4) else 0.12
                    for s in (-1, 1): B.tube("black", [(px, s * 0.045, 3.0), (px, s * 0.085, 3.0)], 0.045, 14)
                B.pop()
            continue
        hs = 1 if o["swing"] > 0 else -1
        lo = o["hinge"] == "lo"
        # an entry door on the outside wall is shown closed; every inside door stands open at 90 degrees
        mids = [(((a0 + a1) / 2, w + s * 0.9) if hz else (w + s * 0.9, (a0 + a1) / 2)) for s in (-1, 1)]
        exterior = kind == "entry" and not all(C.shellp.buffer(-0.05).contains(Point(*m)) for m in mids)
        t = 0.146 if kind == "entry" else 0.115
        if exterior:
            ins = 1 if C.shellp.contains(Point(*mids[1])) else -1
            yc = (f1 - 0.11) if ins > 0 else (f0 + 0.11)
            if hz: M = frame(a0 + J + 0.01, yc, 0.0) if lo else frame(a1 - J - 0.01, yc, math.pi)
            else: M = frame(yc, a0 + J + 0.01, math.pi / 2) if lo else frame(yc, a1 - J - 0.01, -math.pi / 2)
            B.push(M); door_leaf(B, wd, H - J - 0.03, t)
            for s in (-1, 1): B.tube("black", [(wd - 0.23, s * (t / 2 - 0.005), 3.55), (wd - 0.23, s * (t / 2 + 0.03), 3.55)], 0.09, 18)
            B.pop()
            out.append(dict(o=o, closed=True)); continue
        fs = f1 if hs > 0 else f0
        hx = (a0 + J + t / 2 + 0.006) if lo else (a1 - J - t / 2 - 0.006)
        ang = (math.pi / 2 if hs > 0 else -math.pi / 2) if hz else (0.0 if hs > 0 else math.pi)
        M = frame(hx, fs - hs * 0.02, ang) if hz else frame(fs - hs * 0.02, hx, ang)
        B.push(M); door_leaf(B, wd, H - J - 0.03, t)
        for zh in (0.75, 3.3, 5.85):                     # hinges
            B.rbox("nickel", -0.03, -t / 2 - 0.012, zh - 0.15, 0.035, t / 2 + 0.012, zh + 0.15, r=0.004)
        B.pop()
        # light switch on the latch side of the approach face (never behind the open leaf)
        ap = f0 if hs > 0 else f1; sg = -1 if hs > 0 else 1
        la = (a1 + 0.62) if lo else (a0 - 0.62)
        p = (la, ap + sg * 0.3) if hz else (ap + sg * 0.3, la)
        pw = (la, ap - sg * 0.1) if hz else (ap - sg * 0.1, la)
        if not getattr(C, "devs", False) and C.free(*p) and C.is_wall(*pw) and not any(b[0] - 0.1 < p[0] < b[2] + 0.1 and b[1] - 0.1 < p[1] < b[3] + 0.1 for b in C.fxboxes):
            if hz: Ms = frame(la, ap, 0.0 if sg < 0 else math.pi)
            else: Ms = frame(ap, la, -math.pi / 2 if sg < 0 else math.pi / 2)
            B.push(Ms)
            B.rbox("plastic", -0.115, -0.018, 3.81, 0.115, 0.004, 4.19, r=0.012, seg=2)
            B.rbox("plastic", -0.045, -0.028, 3.9, 0.045, -0.01, 4.1, r=0.006)
            B.rbox("plastic", -0.115, -0.018, 1.0, 0.115, 0.004, 1.38, r=0.012, seg=2)      # duplex outlet below
            for zo in (1.11, 1.27):
                B.rbox("whitesat", -0.055, -0.024, zo - 0.055, 0.055, -0.012, zo + 0.055, r=0.02, seg=2)
                for xo in (-0.022, 0.022): B.rbox("black", xo - 0.006, -0.0255, zo - 0.025, xo + 0.006, -0.0235, zo + 0.02, r=0.001)
            B.pop()
        out.append(dict(o=o, closed=False))
    return out


# =============================================================================================== windows
def sash(B, x0, x1, za, zb, y0, y1, bot=0.19):
    s = 0.13
    B.rbox("trim", x0, y0, za, x0 + s, y1, zb, r=0.006); B.rbox("trim", x1 - s, y0, za, x1, y1, zb, r=0.006)
    B.rbox("trim", x0 + s, y0, za, x1 - s, y1, za + bot, r=0.006, flat="x- x+")
    B.rbox("trim", x0 + s, y0, zb - s, x1 - s, y1, zb, r=0.006, flat="x- x+")
    ym = (y0 + y1) / 2
    B.quad("glass", (x0 + s - 0.01, ym, za + bot - 0.01), (x1 - s + 0.01, ym, za + bot - 0.01), (x1 - s + 0.01, ym, zb - s + 0.01), (x0 + s - 0.01, ym, zb - s + 0.01))


def window_unit(B, W, D, z0, z1, curtains=None):
    """local x along the wall (0..W), local y from the inside face (0) to the outside face (D)."""
    casing(B, W, z1, z0, stool=True)
    n = 1 if W <= 4.0 else (2 if W <= 6.4 else 3)
    jl = 0.055
    B.rbox("trim", 0, -0.004, z0 + 0.075, jl, D + 0.01, z1 - jl, r=0.004, flat="z- z+"); B.rbox("trim", W - jl, -0.004, z0 + 0.075, W, D + 0.01, z1 - jl, r=0.004, flat="z- z+")
    B.rbox("trim", 0, -0.004, z1 - jl, W, D + 0.01, z1, r=0.004); B.rbox("trim", 0, 0.0, z0 - 0.01, W, D + 0.09, z0 + 0.075, r=0.006)
    uw = (W - 2 * jl - (n - 1) * 0.22) / n
    ya = min(0.11, D * 0.3); th = min(0.11, (D - ya) * 0.4)
    zb0 = z0 + 0.075; zt = z1 - jl; zm = (zb0 + zt) / 2
    for i in range(n):
        xa = jl + i * (uw + 0.22)
        if i: B.rbox("trim", xa - 0.22, 0.004, z0 + 0.075, xa, D, z1 - jl, r=0.006, flat="z- z+")
        sash(B, xa, xa + uw, zb0, zm + 0.065, ya, ya + th, 0.2)
        sash(B, xa, xa + uw, zm - 0.065, zt, ya + th, ya + 2 * th, 0.13)
        B.rbox("nickel", xa + uw / 2 - 0.07, ya - 0.012, zm + 0.065, xa + uw / 2 + 0.07, ya + th * 0.6, zm + 0.095, r=0.006)
    # plain outside casing
    B.rbox("trim", -0.22, D, z0 - 0.1, 0.0, D + 0.07, z1 + 0.25, r=0.006); B.rbox("trim", W, D, z0 - 0.1, W + 0.22, D + 0.07, z1 + 0.25, r=0.006)
    B.rbox("trim", -0.22, D, z1, W + 0.22, D + 0.07, z1 + 0.25, r=0.006)
    if not curtains and W > 1.6 and (z1 - z0) > 2.5:
        drop = (0.16 + 0.14 * ((int(W * 37 + z0 * 11) % 5) / 4.0)) * (z1 - z0)
        B.rbox("curtain", jl + 0.012, 0.022, z1 - jl - drop, W - jl - 0.012, 0.03, z1 - jl - 0.03, r=0.002)
        B.tube("whitesat", [(jl + 0.01, 0.045, z1 - jl - 0.07), (W - jl - 0.01, 0.045, z1 - jl - 0.07)], 0.06, 12)
        B.rbox("whitesat", jl + 0.012, 0.014, z1 - jl - drop - 0.07, W - jl - 0.012, 0.04, z1 - jl - drop, r=0.008)
    if curtains:
        zr = min(z1 + 0.62, curtains - 0.25)
        B.tube("black", [(-1.05, -0.3, zr), (W + 1.05, -0.3, zr)], 0.03, 10)
        for xx in (-1.05, W + 1.05): B.ball("black", xx, -0.3, zr, 0.055)
        for xx in (-0.75, W + 0.75): B.tube("black", [(xx, -0.3, zr), (xx, 0.0, zr)], 0.018, 8)
        rs = np.random.RandomState(int(W * 100))
        for side in (0, 1):
            xa, xb = (-0.95, 0.12) if side == 0 else (W - 0.12, W + 0.95)
            nu, nv = 60, 8
            G = np.zeros((nu, nv, 3))
            ph = rs.rand() * 6
            for i in range(nu):
                u = i / (nu - 1)
                for j in range(nv):
                    v = j / (nv - 1)
                    amp = 0.085 * (0.6 + 0.4 * v)
                    G[i, j] = (xa + (xb - xa) * u + 0.02 * math.sin(v * 3 + u * 9 + ph), -0.3 + amp * math.sin(u * 2 * math.pi * 5.5 + ph) + 0.02 * math.sin(u * 37 + v * 2), zr - 0.02 - (zr - 0.07) * v)
            B.sheet("curtain", G)


def build_windows(B, lv, C):
    res = []
    busy = [f["box"] for f in lv["fx"]] + [f["box"] for f in lv["furn"] if f["t"] not in ("rug", "art", "pendant")]

    def want_curtain(pts_world):
        pg = Polygon(pts_world)
        if pg.intersects(C.walls.buffer(-0.02)) or not C.floorp.contains(pg): return False
        if any(pg.intersects(sbox(*b)) for b in busy if b[2] > b[0] and b[3] > b[1]): return False
        c = pg.centroid
        for rm in lv["rooms"]:
            r = rm["rect"]
            if r[0] <= c.x <= r[2] and r[1] <= c.y <= r[3] and (rm.get("wet") or rm["floor"] == "tile" or rm["name"].startswith(("Kitchen", "Stair", "Hall", "Closet", "Passage"))): return False
        return True
    for wi, o in enumerate(lv["windows"]):
        B.tag = "win%d" % wi
        a0, a1, w = o["a0"], o["a1"], o["w"]; hz = o["axis"] == "h"
        f0, f1 = C.faces(o)
        mid = ((a0 + a1) / 2, f1 + 0.5) if hz else (f1 + 0.5, (a0 + a1) / 2)
        ins = 1 if C.shellp.contains(Point(*mid)) else -1
        fi = f1 if ins > 0 else f0; D = f1 - f0
        if hz: M = frame(a1, fi, math.pi) if ins > 0 else frame(a0, fi, 0.0)
        else: M = frame(fi, a0, math.pi / 2) if ins > 0 else frame(fi, a1, -math.pi / 2)
        W = a1 - a0
        fp = [(M @ np.array([x, y, 0, 1.0]))[:2] for x, y in ((-1.1, -0.06), (W + 1.1, -0.06), (W + 1.1, -0.5), (-1.1, -0.5))]
        cur = C.ceil_z(*(M @ np.array([W / 2, -0.3, 0, 1.0]))[:2]) if (o["z0"] < 3 and want_curtain(fp)) else None
        B.push(M); window_unit(B, W, D, o["z0"], o["z1"], cur); B.pop()
        res.append(dict(M=M, W=W, D=D, z0=o["z0"], z1=o["z1"]))
    for wi, o in enumerate(lv.get("windows_diag", [])):
        B.tag = "wind%d" % wi
        p0, p1 = np.array(o["p"][0]), np.array(o["p"][1])
        d = p1 - p0; W = float(np.linalg.norm(d)); d /= W
        n = np.array([-d[1], d[0]])                    # z cross d
        mid = (p0 + p1) / 2
        D = 0.34
        if C.shellp.contains(Point(*(mid + n * 0.8))):   # inside is on the +n side: flip so local y points outdoors
            p0, p1 = p1, p0; d = -d; n = -n
        org = p0 - n * D / 2
        M = frame(org[0], org[1], math.atan2(d[1], d[0]))
        B.push(M); window_unit(B, W, D, o["z0"], o["z1"], None); B.pop()
        res.append(dict(M=M, W=W, D=D, z0=o["z0"], z1=o["z1"]))
    return res


# =============================================================================================== stairs
def build_stairs(B, lv, C):
    h = lv["h"]
    for si, st in enumerate(lv.get("stairs", [])):
        B.tag = "stair%d" % si
        x0, y0, x1, y1 = st["box"]; d = st["dir"]; ax = d[0] == "x"
        ln = (x1 - x0) if ax else (y1 - y0); wid = (y1 - y0) if ax else (x1 - x0)
        rise = st.get("rise") or 9; zs = st.get("z0") or 0; up = st.get("up") is not False
        n = max(3, round(rise / 0.62))
        # frame: local x = ascent, local y across (0..wid), z up
        if d == "x+": M = frame(x0, y0, 0.0)
        elif d == "x-": M = frame(x1, y1, math.pi)
        elif d == "y+": M = frame(x1, y0, math.pi / 2)
        else: M = frame(x0, y1, -math.pi / 2)
        zbase = zs if up else -rise
        B.push(M)
        go = ln / n; rr = rise / n
        for i in range(n):
            zt = zbase + (i + 1) * rr
            B.rbox("oak", i * go - 0.09, 0.1, zt - 0.09, (i + 1) * go + 0.02, wid - 0.1, zt, r=0.02, seg=2, grain=(1, 0, 2))
            B.rbox("trim", i * go, 0.1, zt - rr - 0.02, i * go + 0.06, wid - 0.1, zt - 0.08, r=0.004)
        # closed strings / spandrel on both sides, skirt 0.5 ft above the nosing line
        zf = 0.0 if up else -rise - 1.0
        hang = up and zs > 0.5          # an upper flight: sloped soffit, open below
        for ya, yb in ((0.0, 0.11), (wid - 0.11, wid)):
            B.push(T(0, yb, 0) @ Rx(math.pi / 2))
            if hang: B.poly("trim", [[(0, zbase - 0.95), (ln, zbase + rise - 0.95), (ln, zbase + rise + 0.55), (0, zbase + 0.55 + rr)]], 0.0, yb - ya)
            else: B.poly("trim", [[(0, zf), (ln, zf), (ln, zbase + rise + 0.55), (0, zbase + 0.55 + rr)]], 0.0, yb - ya)
            B.pop()
        if up:   # closed underside
            B.push(T(0, wid - 0.11, 0) @ Rx(math.pi / 2))
            if hang: B.poly("wall", [[(0, zbase - 0.9), (ln, zbase + rise - 0.9), (ln, zbase + rise - 0.1), (0, zbase)]], 0.0, wid - 0.22)
            else: B.poly("wall", [[(0, 0), (ln, 0), (ln, zbase + rise - 0.1), (0, zbase)]], 0.0, wid - 0.22)
            B.pop()
        # handrails: on a wall where there is one, else a guard with balusters
        for side, yy in ((0, 0.0), (1, wid)):
            pm = M @ np.array([ln / 2, yy + (-0.3 if side == 0 else 0.3), 0, 1.0])
            wall = C.is_wall(pm[0], pm[1], 0.05) or not C.inside(pm[0], pm[1])
            yr = 0.28 if side == 0 else wid - 0.28
            za, zb = zbase + rr + 3.0, zbase + rise + 3.0
            if wall:
                B.tube("oak", [(-0.2, yr, za - 0.25), (go * 0.5, yr, za), (ln - go * 0.5, yr, zb), (ln + 0.3, yr, zb + 0.02)], 0.062, 12)
                for k in range(3):
                    u = 0.15 + 0.35 * k; xx = go * 0.5 + (ln - go) * u; zz = za + (zb - za) * u
                    B.tube("black", [(xx, yr, zz - 0.06), (xx, yr, zz - 0.2), (xx, yy + (0.01 if side == 0 else -0.01), zz - 0.22)], 0.02, 8)
            elif up:
                yg = 0.055 if side == 0 else wid - 0.055
                B.tube("oak", [(-0.05, yg, za - 0.03), (ln + 0.05, yg, zb + 0.05)], 0.075, 12)
                for px, pz in ((-0.05, zbase), (ln + 0.05, zbase + rise)):
                    B.rbox("trim", px - 0.16, yg - 0.16, 0 if px < 0 else pz, px + 0.16, yg + 0.16, pz + 3.45 + (rr if px < 0 else 0), r=0.012)
                for i in range(n):
                    for k in (0.3, 0.75):
                        xx = (i + k) * go; zz = zbase + (i + 1) * rr
                        B.rbox("trim", xx - 0.045, yg - 0.045, zz + 0.5, xx + 0.045, yg + 0.045, za + (zb - za) * (xx - go * 0.5) / max(ln - go, 1e-3) - 0.02, r=0.004)
        B.pop()
        if not up:    # guard around the floor opening (open sides only; the top of the flight stays clear)
            sides = {"x-": ((x0, y0), (x0, y1)), "x+": ((x1, y0), (x1, y1)), "y-": ((x0, y0), (x1, y0)), "y+": ((x0, y1), (x1, y1))}
            for k, (pa, pb) in sides.items():
                if k == d: continue
                nrm = {"x-": (-1, 0), "x+": (1, 0), "y-": (0, -1), "y+": (0, 1)}[k]
                pm = ((pa[0] + pb[0]) / 2 + nrm[0] * 0.5, (pa[1] + pb[1]) / 2 + nrm[1] * 0.5)
                if C.is_wall(pm[0], pm[1], 0.1) or not C.free(*pm): continue
                guard(B, pa, pb)
    for q in lv.get("landings", []):
        b = q["box"]
        B.rbox("oak", b[0], b[1], q["z"] - 0.1, b[2], b[3], q["z"], r=0.012)
        B.rbox("wall", b[0] + 0.02, b[1] + 0.02, 0, b[2] - 0.02, b[3] - 0.02, q["z"] - 0.09, r=0.004)


def guard(B, pa, pb, ht=3.0):
    pa = np.array(pa, float); pb = np.array(pb, float); L = float(np.linalg.norm(pb - pa))
    M = frame(pa[0], pa[1], math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
    B.push(M)
    B.rbox("oak", -0.1, -0.09, ht - 0.12, L + 0.1, 0.09, ht, r=0.03, seg=2)
    B.rbox("trim", -0.05, -0.05, 0.0, L + 0.05, 0.05, 0.12, r=0.006)
    for px in (0.0, L): B.rbox("trim", px - 0.15, -0.15, 0, px + 0.15, 0.15, ht + 0.25, r=0.012)
    k = max(2, int(L / 0.38))
    for i in range(1, k):
        xx = L * i / k
        B.rbox("trim", xx - 0.045, -0.045, 0.1, xx + 0.045, 0.045, ht - 0.1, r=0.004)
    B.pop()


# =============================================================================================== lights
def build_cans(B, lv, C, scene, watts=9.0, dz=0.0, lm=None, photometric=False):
    """Ceiling lights. Photo mode: a soft spot per light, watts x lumens / 900 (lumens from the building's FIXT: pano_light.fixtures).
    photometric (the lighting check): pano_light's calibrated disk / square area lights at the schedule lumens."""
    import pano_light
    lm = lm or pano_light.DEFAULT_LM
    h = lv["h"]; n = 0
    B.tag = "cans"
    seen = set()
    for c in lv["cans"]:
        key = (round(c[0], 1), round(c[1], 1))
        if key in seen: continue
        seen.add(key)
        z = C.ceil_z(c[0], c[1])
        if C.attic:                                                # attic: its flats differ (7.68 to 7.91 ft); skip a can only on a slope (render note 54: the
            if max(abs(C.ceil_z(c[0] + dx_, c[1] + dy_) - z) for dx_, dy_ in ((.1, 0), (-.1, 0), (0, .1), (0, -.1))) > .03: continue   # 7.77 flat dropped them)
        elif z < h - 0.05: continue
        if any(Polygon(hr).buffer(0.4).contains(Point(c[0], c[1])) for hr in (lv.get("ceil") or [])[1:]): continue
        if C.is_wall(c[0], c[1], 0.35): continue
        kind = c[2] if len(c) > 2 else "R6"
        k = 0.72 if kind == "R4" else 1.0                          # R4: 4 in. downlight (trim ~5.6 in.); R6: 6 in. (trim ~7.8 in.), per the electrical set
        if kind == "FL" and photometric:
            pano_light.fan_light(scene, c[0], c[1], z + dz, lm.get("FL", 900)); n += 1
            continue
        if kind == "FL":                                           # bath fan / light combo: the light only; its grille and lens are the FAN device (pano_devices)
            li = bpy.data.lights.new("can", "SPOT"); li.energy = watts; li.spot_size = math.radians(150); li.spot_blend = 1.0
            li.energy = watts * lm.get("FL", 900) / 900.0
            li.shadow_soft_size = 0.2; li.color = (1.0, 0.965, 0.92)
            ob = bpy.data.objects.new("can", li); ob.location = (c[0] * F, c[1] * F, (z - 0.07 + dz) * F)
            scene.collection.objects.link(ob); n += 1
            continue
        B.push(T(0, 0, dz))
        if lv.get("exposed"):                                      # no ceiling to recess into: a surface disc under the joists
            import pano_exposed
            pano_exposed.can_disc(B, c, z, k)
        else:
            B.lathe("whitesat", [(0.2 * k, z - 0.004), (0.215 * k, z - 0.03), (0.31 * k, z - 0.03), (0.325 * k, z - 0.012), (0.325 * k, z)], c[0], c[1], 28)
            B.lathe("can", [(0.0, z - 0.008), (0.212 * k, z - 0.008)], c[0], c[1], 28)
        B.pop()
        if photometric:
            pano_light.can_light(scene, c[0], c[1], z + dz, lm.get(kind, 900), k, exposed=bool(lv.get("exposed"))); n += 1
            continue
        li = bpy.data.lights.new("can", "SPOT"); li.energy = watts * lm.get(kind, 900) / 900.0; li.spot_size = math.radians(150); li.spot_blend = 1.0   # in proportion to the schedule lumens (R6 900 = watts)
        li.shadow_soft_size = 0.09; li.color = (1.0, 0.965, 0.92)
        ob = bpy.data.objects.new("can", li); ob.location = (c[0] * F, c[1] * F, (z - 0.06 + dz) * F)
        scene.collection.objects.link(ob); n += 1
    return n


def build_wall_lights(B, lv, C, scene, watts=9.0, dz=0.0, world=None, e=0.0, lm=None, photometric=False):
    """Wall-mounted lights of the electrical set (lv['wlights'], from the exporters' wall_lights()): a small flush LED wall fixture on the wall
    face at its height, its opal lens lit, with a soft point light just in front of it. Drawn from the device's own p / n / z (a stair-shaft
    wall is not in the level's pieces). Kinds R6 / R4 / FL are build_cans' and are not touched here."""
    from pano_geom import T, Rz
    n_ = 0
    B.tag = "wlights"
    for d in lv.get("wlights", []):
        (x, y), (nx, ny), z = d["p"], d["n"], float(d.get("z", 6.5))
        if abs(nx) + abs(ny) < 1e-6: continue
        if d.get("below") and lv.get("_below"): continue                  # the level below is built and draws it
        if world is not None and (d.get("well") or d.get("below")):       # in the stair well: onto the wall face behind it at its height (any level's walls)
            for t in np.arange(-0.8, 0.81, 0.02):
                if world.wall_at(x - nx * t, y - ny * t, e + z, skip_stairs=False, slabs=False):
                    x, y = x - nx * (t - 0.005), y - ny * (t - 0.005); break
        elif z > lv["h"] - 0.3:                                            # up in the stair well: onto the nearest face of the well's walls (build_shell)
            from shapely.ops import nearest_points
            bd = [Polygon(hr).exterior for hr in (lv.get("ceil") or [])[1:]]
            if bd:
                q = min((nearest_points(g, Point(x, y))[0] for g in bd), key=lambda q_: q_.distance(Point(x, y)))
                if q.distance(Point(x, y)) < 0.8: x, y = q.x, q.y
        B.push(T(x, y, dz) @ Rz(math.atan2(nx, -ny)))                    # local -y out into the room, as pano_devices.wall_frame
        B.rbox("whitesat", -0.21, -0.03, z - 0.21, 0.21, 0.004, z + 0.21, r=0.03, seg=2)        # 5 in. square trim plate
        B.rbox("whitesat", -0.17, -0.13, z - 0.17, 0.17, -0.02, z + 0.17, r=0.04, seg=2)        # the body
        B.rbox("can", -0.14, -0.137, z - 0.14, 0.14, -0.12, z + 0.14, r=0.03, seg=2)            # opal lens, lit
        B.pop()
        wlm = (lm or {}).get("WL", 1800)
        if photometric:
            import pano_light
            pano_light.wall_light(scene, x, y, z + dz, (nx, ny), wlm); n_ += 1
            continue
        li = bpy.data.lights.new("wlight", "POINT"); li.energy = watts * 0.4 * wlm / 1800.0; li.shadow_soft_size = 0.12 * F; li.color = (1.0, 0.965, 0.92)   # half-space light (tested in the 390 stair well)
        ob = bpy.data.objects.new("wlight", li); ob.location = ((x + nx * 0.3) * F, (y + ny * 0.3) * F, (z + dz) * F)
        ob.visible_glossy = False
        scene.collection.objects.link(ob); n_ += 1
    return n_


def add_portals(scene, wins):
    for wd in wins:
        M = wd["M"]; W = wd["W"]; z0, z1 = wd["z0"], wd["z1"]
        c = M @ np.array([W / 2, wd["D"] + 0.05, (z0 + z1) / 2, 1.0])
        li = bpy.data.lights.new("portal", "AREA"); li.shape = "RECTANGLE"; li.size = W * F; li.size_y = (z1 - z0) * F
        li.cycles.is_portal = True
        ob = bpy.data.objects.new("portal", li)
        ex = M[:3, 0]; ey = M[:3, 1]
        # area lights shine along their local -z: point it into the room (local -y of the window frame)
        from mathutils import Matrix, Vector
        zax = Vector(ey); xax = Vector(ex); yax = zax.cross(xax)
        R = Matrix((xax, yax, zax)).transposed()
        ob.matrix_world = Matrix.Translation(Vector(c[:3] * F)) @ R.to_4x4()
        scene.collection.objects.link(ob)


# =============================================================================================== outdoors
def tree(B, x, y, gz, s, rs):
    ht = 26 * s
    bend = (rs.rand(2) - 0.5) * 2
    pts = [(x + bend[0] * t * t, y + bend[1] * t * t, gz + ht * 0.55 * t) for t in np.linspace(0, 1, 6)]
    B.tube("trunk", pts, np.linspace(0.9 * s, 0.4 * s, 6), 10)
    top = np.array(pts[-1]); cl = []
    for k in range(7):
        a = rs.rand() * 6.28; el = 0.3 + rs.rand() * 0.9; ln = (7 + rs.rand() * 6) * s
        e = top + np.array([math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)]) * ln
        st = top - np.array([0, 0, rs.rand() * ht * 0.2])
        B.tube("trunk", [st, (st + e) / 2 + np.array([0, 0, 1.0 * s]), e], [0.3 * s, 0.2 * s, 0.07 * s], 6)
        cl.append(e)
    cl.append(top + np.array([0, 0, 6 * s]))
    cl = np.array(cl)
    n = 2600
    cc = cl[rs.randint(0, len(cl), n)]
    off = rs.randn(n, 3) * np.array([4.2, 4.2, 3.2]) * s
    P = cc + off
    nr = rs.randn(n, 3); nr[:, 2] = np.abs(nr[:, 2]) + 0.4; nr /= np.linalg.norm(nr, axis=1, keepdims=True)
    t1 = np.cross(nr, rs.randn(n, 3)); t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(nr, t1)
    sz = (0.55 + rs.rand(n, 1) * 0.5) * s ** 0.5
    V = np.stack([P - t1 * sz - t2 * sz * 0.6, P + t1 * sz - t2 * sz * 0.6, P + t1 * sz + t2 * sz * 0.6, P - t1 * sz + t2 * sz * 0.6], 1).reshape(-1, 3)
    N = np.repeat(nr, 4, 0); Q = np.arange(n * 4).reshape(n, 4)
    half = n // 2
    for nm, sl in (("leaf", slice(0, half)), ("leaf2", slice(half, n))):
        q = Q[sl] - Q[sl][0, 0]
        B.add(nm, V[sl.start * 4:sl.stop * 4], N[sl.start * 4:sl.stop * 4], quads=q, rnd=np.repeat(rs.rand(sl.stop - sl.start), 4))


def shrubs(B, pts, gz, rs, s=1.0):
    """Low leafy mounds: a dark core with a shell of small leaf cards."""
    for (x, y) in pts:
        r = (1.5 + rs.rand() * 0.7) * s; hh = (2.4 + rs.rand() * 1.4) * s
        B.lathe("hedge", [(0.001, gz), (r * 0.75, gz), (r * 0.85, gz + hh * 0.5), (r * 0.5, gz + hh * 0.85), (0.001, gz + hh * 0.9)], x, y, 10, smooth=True, rnd=0.0)
        n = 1100
        d = rs.randn(n, 3); d[:, 2] = np.abs(d[:, 2]); d /= np.linalg.norm(d, axis=1, keepdims=True)
        P = np.array([x, y, gz]) + d * np.array([r, r, hh]) * (0.92 + rs.rand(n, 1) * 0.16)
        t1 = np.cross(d, rs.randn(n, 3)); t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(d, t1)
        sz = 0.10 + rs.rand(n, 1) * 0.13
        nr = d + rs.randn(n, 3) * 0.35; nr /= np.linalg.norm(nr, axis=1, keepdims=True)
        V = np.stack([P - t1 * sz - t2 * sz, P + t1 * sz - t2 * sz, P + t1 * sz + t2 * sz, P - t1 * sz + t2 * sz], 1).reshape(-1, 3)
        B.add("hedge", V, np.repeat(nr, 4, 0), quads=np.arange(n * 4).reshape(n, 4), rnd=np.repeat(rs.rand(n), 4))


def house(B, x0, y0, x1, y1, gz, ht, mat, ridge_x=True, rs=None):
    B.rbox(mat, x0, y0, gz, x1, y1, gz + ht, r=0.03)
    B.rbox("conc", x0 - 0.1, y0 - 0.1, gz, x1 + 0.1, y1 + 0.1, gz + 1.6, r=0.03)
    rh = (y1 - y0 if ridge_x else x1 - x0) * 0.32; ov = 1.2; z = gz + ht
    if ridge_x:
        ym = (y0 + y1) / 2
        a = [(x0 - ov, y0 - ov, z - 0.3), (x1 + ov, y0 - ov, z - 0.3), (x1 + ov, ym, z + rh), (x0 - ov, ym, z + rh)]
        b = [(x0 - ov, ym, z + rh), (x1 + ov, ym, z + rh), (x1 + ov, y1 + ov, z - 0.3), (x0 - ov, y1 + ov, z - 0.3)]
        B.quad("roof", *a); B.quad("roof", *b)
        for xx in (x0, x1):
            V = np.array([(xx, y0, z), (xx, y1, z), (xx, ym, z + rh)]); B.add(mat, V, np.tile([np.sign(xx - (x0 + x1) / 2), 0, 0], (3, 1)), tris=[[0, 1, 2]])
    else:
        xm = (x0 + x1) / 2
        a = [(x0 - ov, y0 - ov, z - 0.3), (xm, y0 - ov, z + rh), (xm, y1 + ov, z + rh), (x0 - ov, y1 + ov, z - 0.3)]
        b = [(xm, y0 - ov, z + rh), (x1 + ov, y0 - ov, z - 0.3), (x1 + ov, y1 + ov, z - 0.3), (xm, y1 + ov, z + rh)]
        B.quad("roof", *a); B.quad("roof", *b)
        for yy in (y0, y1):
            V = np.array([(x0, yy, z), (x1, yy, z), (xm, yy, z + rh)]); B.add(mat, V, np.tile([0, np.sign(yy - (y0 + y1) / 2), 0], (3, 1)), tris=[[0, 1, 2]])
    # corner boards, frieze, chimney, a front door with a stoop on the two long sides
    for (xx, yy) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)): B.rbox("extrim", xx - 0.28, yy - 0.28, gz + 1.6, xx + 0.28, yy + 0.28, gz + ht, r=0.02)
    B.rbox("extrim", x0 - 0.12, y0 - 0.12, gz + ht - 0.8, x1 + 0.12, y1 + 0.12, gz + ht - 0.02, r=0.02)
    B.rbox("house5", x0 + (x1 - x0) * 0.3, y0 + (y1 - y0) * 0.45, gz + ht, x0 + (x1 - x0) * 0.3 + 2.2, y0 + (y1 - y0) * 0.45 + 2.2, gz + ht + rh + 3.0, r=0.03)
    for yy, sg in ((y0, -1), (y1, 1)):
        dx = x0 + (x1 - x0) * 0.62
        B.rbox("exdoor", dx, yy + sg * 0.05 - 0.07, gz + 2.0, dx + 3.0, yy + sg * 0.05 + 0.07, gz + 8.8, r=0.02)
        B.rbox("extrim", dx - 0.35, yy + sg * 0.03 - 0.07, gz + 2.0, dx + 3.35, yy + sg * 0.03 + 0.07, gz + 9.2, r=0.02)
        ya, yb = (yy - 5.0, yy) if sg < 0 else (yy, yy + 5.0)
        B.rbox("conc", dx - 2.5, ya, gz, dx + 5.5, yb, gz + 1.9, r=0.04)
        B.rbox("extrim", dx - 3.0, ya - 0.5, gz + 9.6, dx + 6.0, yb + 0.5, gz + 10.0, r=0.03)
        for px in (dx - 2.2, dx + 5.2): B.rbox("extrim", px - 0.2, (ya if sg < 0 else yb - 0.4), gz + 1.9, px + 0.2, (ya + 0.4 if sg < 0 else yb), gz + 9.6, r=0.03)
    # windows on all four sides, two storeys
    for zz in (gz + 4.5, gz + 13.5):
        if zz + 5 > gz + ht: continue
        for t in np.arange(x0 + 4, x1 - 5, 8.5):
            for yy, s in ((y0, -1), (y1, 1)):
                B.rbox("trim", t - 0.3, yy + s * 0.02 - 0.08, zz - 0.3, t + 3.3, yy + s * 0.02 + 0.08, zz + 5.3, r=0.02)
                B.rbox("winglass", t, yy + s * 0.06 - 0.06, zz, t + 3.0, yy + s * 0.06 + 0.06, zz + 5.0, r=0.01)
        for t in np.arange(y0 + 4, y1 - 5, 8.5):
            for xx, s in ((x0, -1), (x1, 1)):
                B.rbox("trim", xx + s * 0.02 - 0.08, t - 0.3, zz - 0.3, xx + s * 0.02 + 0.08, t + 3.3, zz + 5.3, r=0.02)
                B.rbox("winglass", xx + s * 0.06 - 0.06, t, zz, xx + s * 0.06 + 0.06, t + 3.0, zz + 5.0, r=0.01)


def build_outdoors(B, lv, C):
    gz = lv.get("ground")
    if gz is None: return
    B.tag = "outdoors"
    x0, y0, x1, y1 = C.shellp.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    R = 700
    B.quad("grass", (cx - R, cy - R, gz), (cx + R, cy - R, gz), (cx + R, cy + R, gz), (cx - R, cy + R, gz))
    if not C.attic:                                     # (stacked scene: the siding stops under the lowest level built; no cap under a level that has one below it)
        for r in rect_rings(C.shellp.buffer(0.02).difference(C.shellp.buffer(-0.3))): B.poly("ownsiding", r, gz, lv.get("_lowest", 0.0) - 0.9)
        cap = C.shellp
        for hr in lv["floor"][1:]: cap = cap.difference(Polygon(hr).buffer(0.31, join_style=2))      # not over a stair well: its flight and landing show
        if not lv.get("_below"):
            for r in rect_rings(cap): B.poly("ownsiding", r, -1.2, -0.95)
        if not lv.get("_above"):
            for r in rect_rings(C.shellp.buffer(0.03).difference(C.shellp.buffer(-0.3))): B.poly("ownsiding", r, lv["h"] + 0.75, lv["h"] + 4.0)
    rs = np.random.RandomState(5 + int(abs(gz)))
    # the block is laid out with the street to the north, then turned half a turn so the street is on the south
    # side (+y), where the entrances face it
    B.push(T(cx, cy, 0) @ Rz(math.pi) @ T(-cx, -cy, 0))
    # street, pavement, the houses across and next door
    sy = y0 - 34
    B.rbox("asphalt", cx - R, sy - 30, gz, cx + R, sy, gz + 0.05, r=0.01)
    B.rbox("conc", cx - R, sy, gz, cx + R, sy + 0.6, gz + 0.5, r=0.05); B.rbox("conc", cx - R, sy + 5, gz, cx + R, sy + 10, gz + 0.3, r=0.03)
    B.rbox("conc", cx - R, sy - 30.6, gz, cx + R, sy - 30, gz + 0.5, r=0.05); B.rbox("conc", cx - R, sy - 40, gz, cx + R, sy - 35, gz + 0.3, r=0.03)
    mats = ["house", "house2", "house3", "house4", "house5"]
    k = 0
    for hx in (-150, -100, -52, -4, 44, 92, 140):
        w = 26 + rs.rand() * 8
        house(B, cx + hx, sy - 86 - rs.rand() * 4, cx + hx + w, sy - 48, gz, 19 + rs.rand() * 5, mats[k % 5], ridge_x=bool(k % 2), rs=rs); k += 1
        B.rbox("conc", cx + hx + w * 0.62, sy - 48, gz, cx + hx + w * 0.62 + 3.0, sy - 40, gz + 0.12, r=0.02)
        shrubs(B, [(cx + hx + t, sy - 46.5) for t in np.arange(1.5, w * 0.55, 3.0)], gz, rs)
    for sgn in (-1, 1):
        for row, yy in enumerate((y0 - 6, y0 + 52, y0 - 150)):
            for col in range(3):
                gap = 46 + col * 50
                xa = (x1 + gap) if sgn > 0 else (x0 - gap - 30)
                if yy < sy - 20 and col == 0: continue
                if yy == y0 - 150: yb = sy - 86
                else: yb = yy
                if yy == y0 - 150: continue
                house(B, xa, yb, xa + 30, yb + 40, gz, 17 + rs.rand() * 4, mats[k % 5], ridge_x=bool(k % 2), rs=rs); k += 1
                B.rbox("conc", xa - 11, sy + 0.6, gz, xa - 2, yb + 40, gz + 0.12, r=0.02)          # driveway beside it
                shrubs(B, [(xa + t, yb - 1.6) for t in np.arange(2, 29, 3.2)], gz, rs)
    for hx in (-110, -60, -12, 40, 90):
        house(B, cx + hx, y1 + 78, cx + hx + 30, y1 + 116, gz, 20 + rs.rand() * 4, mats[k % 5], ridge_x=True, rs=rs); k += 1
    # trees: a row along the street, the back yard line and scattered farther out
    spots = [(cx + t + rs.rand() * 8, sy + 2.8) for t in range(-170, 180, 42)] + [(cx + t + rs.rand() * 8, sy - 33) for t in range(-150, 180, 48)]
    spots += [(cx + t + rs.rand() * 10, y1 + 46 + rs.rand() * 16) for t in range(-150, 170, 30)]
    spots += [(x0 - 17 - rs.rand() * 3, cy + t) for t in (-70, 46, 100)] + [(x1 + 17 + rs.rand() * 3, cy + t) for t in (-60, 50, 110)]
    for i in range(16):
        a = rs.rand() * 6.28; dd = 170 + rs.rand() * 140
        spots.append((cx + math.cos(a) * dd, cy + math.sin(a) * dd))
    for (tx, ty) in spots:
        tree(B, tx, ty, gz, 0.8 + rs.rand() * 0.7, rs)
    # own front walk, hedge along the side lot lines, shrubs by the fence
    B.rbox("conc", cx - 2.0, sy + 10, gz, cx + 2.0, y0 - 0.3, gz + 0.12, r=0.02)
    for sx in (x0 - 14, x1 + 14):
        shrubs(B, [(sx + (rs.rand() - 0.5) * 0.6, t) for t in np.arange(y0 - 22, y1 + 34, 2.4)], gz, rs, 1.25)
    shrubs(B, [(t, y1 + 33.5) for t in np.arange(x0 - 12, x1 + 12, 5.5)], gz, rs, 1.5)
    # back-yard fence
    fy = y1 + 36
    B.rbox("fence", x0 - 20, fy, gz + 0.4, x1 + 20, fy + 0.08, gz + 5.6, r=0.02)
    for t in np.arange(x0 - 20, x1 + 20.1, 8): B.rbox("fence", t - 0.17, fy - 0.1, gz, t + 0.17, fy + 0.24, gz + 6.0, r=0.03)
    B.pop()


# =============================================================================================== scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def use_gpu(want="auto"):
    """Turn on a GPU for Cycles if there is one: Metal (Apple silicon), OptiX / CUDA (NVIDIA), HIP (AMD), oneAPI (Intel). Returns the backend, or "CPU"."""
    if want == "cpu": return "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        return "CPU"
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except Exception:
            continue
        try: prefs.refresh_devices()
        except Exception:
            try: prefs.get_devices()
            except Exception: pass
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices: d.use = d.type == kind
            return kind
    if want == "gpu": raise SystemExit("--device gpu: no GPU found for Cycles")
    return "CPU"


def setup_render(scene, res=4096, samples=10, exposure=0.38, noise=0.06, threads=0, device="auto"):
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    kind = use_gpu(device)
    cy.device = "CPU" if kind == "CPU" else "GPU"; cy.samples = samples
    print("Cycles device:", kind, flush=True)
    cy.use_adaptive_sampling = True; cy.adaptive_threshold = noise; cy.adaptive_min_samples = max(16, samples // 4)
    cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
    try: cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception: pass
    try: cy.denoising_prefilter = "ACCURATE"
    except Exception: pass
    cy.max_bounces = 7; cy.diffuse_bounces = 5; cy.glossy_bounces = 4; cy.transmission_bounces = 6; cy.transparent_max_bounces = 10
    cy.sample_clamp_indirect = 8.0; cy.sample_clamp_direct = 0.0
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.blur_glossy = 0.6
    try: cy.use_light_tree = True
    except Exception: pass
    scene.render.use_persistent_data = True
    if threads: scene.render.threads_mode = "FIXED"; scene.render.threads = threads
    scene.render.resolution_x = res; scene.render.resolution_y = res // 2; scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"; scene.render.image_settings.color_depth = "8"
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try: vs.look = "AgX - Medium High Contrast"
    except Exception:
        try: vs.look = "Medium High Contrast"
        except Exception: pass
    vs.exposure = exposure; vs.gamma = 1.0
    try: vs.use_white_balance = True; vs.white_balance_temperature = 5900; vs.white_balance_tint = 10
    except Exception: pass
    cam = bpy.data.cameras.new("pano"); cam.type = "PANO"
    try: cam.panorama_type = "EQUIRECTANGULAR"
    except Exception: cam.cycles.panorama_type = "EQUIRECTANGULAR"
    cam.clip_start = 0.02; cam.clip_end = 2000
    ob = bpy.data.objects.new("pano", cam); scene.collection.objects.link(ob); scene.camera = ob
    # looking along +y (drawn south) with z up: the image centre is south, see tour.json 'yaw0'
    ob.rotation_euler = (math.pi / 2, 0, 0)
    return ob


def _rings(g):
    out = []
    for q in ([g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]):
        if q.is_empty or q.area < 1e-4: continue
        out.append([[list(c) for c in q.exterior.coords[:-1]]] + [[list(c) for c in h.coords[:-1]] for h in q.interiors])
    return out


def prep_level(data, lj, lay, stack):
    """A copy of level lj ready to build: in a stacked scene it knows the levels built under / over it; walls standing under a flight stop at
    the flight's underside; the ceiling opens where a flight passes up through it; the attic stair bulkhead's hole; headers of walls standing
    over a stair opening come down to the ceiling below (when that level is built)."""
    import copy
    from shapely.geometry import box as sbox_
    L = data["levels"]; lv = copy.deepcopy(L[lj]); e = lv.get("elev", 0.0)
    if lj - 1 in stack: lv["_below"] = dict(gap=e - L[lj - 1].get("elev", 0.0) - L[lj - 1]["h"])
    if lj + 1 in stack: lv["_above"] = dict(gap=L[lj + 1].get("elev", 0.0) - e - lv["h"])
    lv["_lowest"] = min(L[k].get("elev", 0.0) for k in stack) - e
    lv["_wells"] = [list(r) for r in lv["floor"][1:]]
    if lay is None: return lv
    Wd = lay["_world"]
    new = []
    for p in lv["pieces"]:
        g = Polygon(p["r"][0], p["r"][1:]).buffer(0); cut = False
        for F in Wd.flights:
            I = g.intersection(F.poly)
            if I.area < 1e-4: continue
            ss = [F.sc(x, y)[0] for x, y in np.array(I.envelope.exterior.coords)]
            s0, s1 = max(0.0, min(ss)), min(F.L, max(ss))
            if p["z0"] > F.tread(s1) - e - 0.05 or p["z1"] <= F.under(s0) - e: continue      # a header over the flight, or wholly under it
            g = g.difference(F.poly); cut = True
            for a in np.arange(s0, s1, 0.1):
                b_ = min(a + 0.1, s1); pa, pb = F.P(a, -1), F.P(b_, F.W + 1)
                st = I.intersection(sbox_(min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[0], pb[0]), max(pa[1], pb[1])))
                z1 = min(p["z1"], F.under(b_) - e + 0.02)
                if z1 > p["z0"] + 0.02:
                    for r in _rings(st): new.append(dict(z0=p["z0"], z1=z1, r=r))
        if cut:
            for r in _rings(g): new.append(dict(z0=p["z0"], z1=p["z1"], r=r))
        else: new.append(p)
    lv["pieces"] = new
    attic = "ceil_quads" in lv
    if not attic and not lv.get("exposed"):
        cp = Polygon(lv["ceil"][0], lv["ceil"][1:]).buffer(0) if lv.get("ceil") else Polygon(lv["shell"][0]).buffer(0)
        ch = False
        up_holes = None
        if lj + 1 < len(L) and L[lj + 1]["floor"][1:]: up_holes = unary_union([Polygon(r) for r in L[lj + 1]["floor"][1:]])
        for F in Wd.flights:
            if F.z0 < e + lv["h"] - 0.01 and F.z1 > e + lv["h"] - 1.0:   # a flight from this level up into the floor above: no ceiling over it in the well
                cut = F.poly.buffer(0.3, join_style=2)
                cut = cut.intersection(up_holes) if up_holes is not None else F.poly
                if not cut.is_empty: cp = cp.difference(cut); ch = True
        if ch:
            rr = _rings(cp)
            if rr: lv["ceil"] = max(rr, key=lambda r: Polygon(r[0]).area)
    for bk in data.get("bulkheads", []):
        bb = sbox_(*bk["box"])
        if e < bk["z"] < e + lv["h"] + 3: lv["_bulk"] = [_rings(bb)[0][0]]
        if e < bk["top"] < e + 3:                                       # the attic: the bulkhead rises through its floor; walls on it stand on its lid
            fp = Polygon(lv["floor"][0], lv["floor"][1:]).buffer(0).difference(bb)
            rr = _rings(fp)
            if rr: lv["floor"] = max(rr, key=lambda r: Polygon(r[0]).area)
            np_ = []
            for p in lv["pieces"]:
                g = Polygon(p["r"][0], p["r"][1:]).buffer(0); I = g.intersection(bb)
                if I.area < 1e-4 or p["z0"] > bk["top"] - e: np_.append(p); continue
                for r in _rings(g.difference(bb)): np_.append(dict(p, r=r))
                for r in _rings(I): np_.append(dict(p, r=r, z0=bk["top"] - e))
            lv["pieces"] = np_
    if lv.get("_below") and lv["_wells"]:                               # headers: walls standing over the opening come down to the ceiling below
        holes = unary_union([Polygon(r) for r in lv["_wells"]])
        for p in list(lv["pieces"]):
            if abs(p["z0"]) > 0.01: continue
            I = Polygon(p["r"][0], p["r"][1:]).buffer(0).intersection(holes)
            for r in _rings(I): lv["pieces"].append(dict(z0=-lv["_below"]["gap"], z1=0.0, r=r))
    return lv


def pano_stairs_S():
    import pano_stairs
    return pano_stairs.SPEC


def build_level(bid, li, opts=None):
    """Build one level (opts['stack']: other levels of the same house to build with it, at their own heights: the stair viewpoints see
    up and down the well). Returns (scene, level dict, context, builder) of level li.
    Other options: lighting (the lighting check: the designed fixtures only, photometric (pano_light), black sky, no sun, portals, lamps or
    shaft light; every material hooked for the night / fc pictures), no_furniture (fixtures and cabinets stay), no_mirrors (no LED mirror
    lights), cans_override ({level index: [[x, y, kind], ...]} in place of the data's ceiling lights)."""
    import pano_furnish
    import pano_devices
    import pano_stairs
    import pano_light
    opts = opts or {}
    lit = bool(opts.get("lighting"))
    LM = pano_light.fixtures(bid)
    data = load(bid)
    stack = sorted(set([li] + [int(k) for k in (opts.get("stack") or [])]))
    lay = pano_stairs.layout(data) if data.get("stairways") else None
    e0 = data["levels"][li].get("elev", 0.0)
    lv0 = prep_level(data, li, lay, stack)
    ovr = {int(k): v for k, v in (opts.get("cans_override") or {}).items()}
    if li in ovr: lv0["cans"] = [list(c) for c in ovr[li]]
    scene = reset()
    dark = lv0.get("ground") is None or not lv0["windows"]
    mats = pano_mats.make_materials(can_strength=opts.get("can_emit", 60.0 if dark else 40.0), lamp_strength=opts.get("lamp_emit", 12.0))
    mats["mirrorled"] = mats["undercab"].copy(); mats["mirrorled"].name = "mirrorled"      # the LED mirrors' lit border (a designed light; under-cabinet strips are not)
    B = Builder(seed=int(bid) * 10 + li)
    wins = []; C0 = None
    for lj in stack:
        lv = lv0 if lj == li else prep_level(data, lj, lay, stack)
        if lj != li and lj in ovr: lv["cans"] = [list(c) for c in ovr[lj]]
        C = Ctx(lv); dz = lv.get("elev", 0.0) - e0
        C.devs = pano_devices.load(bid, lj) is not None      # devices from the E / M sets replace the door-side switch and the generic alarms
        if lj == li: C0 = C
        B.log_start = len(B.log)                             # pano_devices tests against this level's own parts
        B.push(T(0, 0, dz))
        build_shell(B, lv, C)
        build_doors(B, lv, C)
        wins += [dict(w, M=T(0, 0, dz) @ w["M"]) for w in build_windows(B, lv, C)]
        if lay is None: build_stairs(B, lv, C)
        if not opts.get("bare"):
            pano_furnish.build_fixtures(B, lv, C)
            if not opts.get("no_furniture"): pano_furnish.build_furniture(B, lv, C)
        if C.devs and not opts.get("bare"): pano_devices.build_devices(B, lv, C, bid, lj)
        B.pop()
        build_cans(B, lv, C, scene, watts=opts.get("can_watts", 60.0 if dark else 29.0), dz=dz, lm=LM, photometric=lit)
        build_wall_lights(B, lv, C, scene, watts=opts.get("can_watts", 60.0 if dark else 29.0), dz=dz, world=lay and lay["_world"], e=lv.get("elev", 0.0), lm=LM, photometric=lit)
    lv, C = lv0, C0
    if lay is not None:                                    # the stairs: one definition per stair, absolute heights (pano_stairs)
        lo_z = min(data["levels"][k].get("elev", 0.0) for k in stack) - (1.5 if len(stack) == 1 else 0.5)
        hi_z = max(data["levels"][k].get("elev", 0.0) + data["levels"][k]["h"] for k in stack) + 0.8
        parts = [p for p in lay["parts"] if pano_stairs.zmin(p) < hi_z and pano_stairs.zmax(p) > lo_z]
        pano_stairs.draw(B, parts, dz=e0)
        for bk in data.get("bulkheads", []):                # the attic stair bulkhead over its lower flight (lid height assumed: see export3d_390.L5_BULK)
            x0, y0, x1, y1 = bk["box"]; zc = None
            for k in stack:                                  # from the ceiling it rises out of (the highest one under its lid)
                L_ = data["levels"][k]; c_ = L_.get("elev", 0.0) + L_["h"]
                if "ceil_quads" not in L_ and c_ < bk["z"] < c_ + 3 and (zc is None or c_ > zc): zc = c_
            if zc is None and not any(data["levels"][k].get("elev", 0.0) < bk["top"] < data["levels"][k].get("elev", 0.0) + 3 for k in stack): continue
            zc = zc if zc is not None else bk["z"] - 2.25
            ring_ = sbox(x0, y0, x1, y1).buffer(0.25, join_style=2).difference(sbox(x0 + 0.004, y0 + 0.004, x1 - 0.004, y1 - 0.004))   # (faces just in front of the ceiling's and floor's cut edges: never coincident)
            Fo = next((f for f in lay["_world"].flights if [f.sw, f.k] == list(bk.get("over", []))), None)
            if Fo is not None:                               # open at its head: the sloped soffit (pano_stairs.bulkhead_soffit) meets the well over the landing there, no beam
                hp_ = [Fo.P(Fo.L - 0.002, -0.4), Fo.P(Fo.L + 0.4, Fo.W + 0.4)]
                ring_ = ring_.difference(sbox(min(hp_[0][0], hp_[1][0]), min(hp_[0][1], hp_[1][1]), max(hp_[0][0], hp_[1][0]), max(hp_[0][1], hp_[1][1])))
            B.tag = "bulkhead"
            for r in rect_rings(ring_): B.poly("wall", r, zc - e0 + 0.02, bk["top"] - e0)      # (its foot 1/4 in. up inside the ceiling it rises from: closed, never in the ceiling's plane)
            if Fo is None: B.rbox("wall", x0 - 0.246, y0 - 0.246, bk["z"] - e0, x1 + 0.246, y1 + 0.246, bk["top"] - e0 - 0.004, r=0.01)   # (a flat lid: inside the ring's faces)
    build_outdoors(B, lv, C)
    B.build(mats)
    if lit:                                                # the lighting check: designed fixtures only
        pano_light.hook_materials()
        pano_light.black_world(scene)
        if not opts.get("no_mirrors"):
            for m_ in B.mirrors: pano_light.mirror_light(scene, m_["c"], m_["n"], m_["w"], m_["h"], pano_light.mirror_lm(bid, m_["vanity_w"]))
        scene["lighting"] = 1
        return scene, lv, C, B
    for (lx, ly, lz, wt, rad) in B.lamps:
        la = bpy.data.lights.new("lamp", "POINT"); la.energy = wt * opts.get("lamp_gain", 3.0); la.shadow_soft_size = rad * F; la.color = (1.0, 0.82, 0.62)
        ob = bpy.data.objects.new("lamp", la); ob.location = (lx * F, ly * F, lz * F); scene.collection.objects.link(ob)
        ob.visible_glossy = False                   # a point light shows as a bright ball in mirrors; the lit shade / mirror border is what should be seen
    pano_mats.make_world(scene, sun_elev=opts.get("sun_elev", 38.0), sun_az=opts.get("sun_az", 125.0 if str(bid) == "441" else 235.0),
                         sky_strength=opts.get("sky", 1.3), sun_strength=opts.get("sun", 60.0))
    if wins and not opts.get("no_portals"): add_portals(scene, wins)
    for hr in (lv.get("ceil") or [])[1:] if not lv.get("_above") else []:       # a soft light at the top of the stair shaft
        c = Polygon(hr).centroid
        la = bpy.data.lights.new("shaft", "AREA"); la.size = 0.9; la.energy = 60; la.color = (1.0, 0.9, 0.78)
        ob = bpy.data.objects.new("shaft", la); ob.location = (c.x * F, c.y * F, (lv["h"] + 7.8) * F); scene.collection.objects.link(ob)
    return scene, lv, C, B


def render_at(scene, cam, pos, path, z=EYE):
    cam.location = (pos[0] * F, pos[1] * F, z * F)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# =============================================================================================== depth / normal maps (tour/DEPTH_MAPS.md)
def _map_material(kind):
    """Emission-only override: 'depth' = the camera ray's length (m), 'normal' = the true normal turned towards the eye, as N * 0.5 + 0.5."""
    m = bpy.data.materials.new("map_" + kind); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.0
    if kind == "depth":
        lp = nt.nodes.new("ShaderNodeLightPath"); cc = nt.nodes.new("ShaderNodeCombineXYZ")
        for i in range(3): nt.links.new(lp.outputs["Ray Length"], cc.inputs[i])
        nt.links.new(cc.outputs[0], em.inputs["Color"])
    else:
        g = nt.nodes.new("ShaderNodeNewGeometry")
        dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
        nt.links.new(g.outputs["True Normal"], dot.inputs[0]); nt.links.new(g.outputs["Incoming"], dot.inputs[1])
        gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.0; nt.links.new(dot.outputs["Value"], gt.inputs[0])
        sg = nt.nodes.new("ShaderNodeMath"); sg.operation = "MULTIPLY_ADD"; sg.inputs[1].default_value = 2.0; sg.inputs[2].default_value = -1.0; nt.links.new(gt.outputs[0], sg.inputs[0])
        sc = nt.nodes.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; nt.links.new(g.outputs["True Normal"], sc.inputs[0]); nt.links.new(sg.outputs[0], sc.inputs["Scale"])
        ma = nt.nodes.new("ShaderNodeVectorMath"); ma.operation = "MULTIPLY_ADD"
        nt.links.new(sc.outputs[0], ma.inputs[0]); ma.inputs[1].default_value = (0.5, 0.5, 0.5); ma.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(ma.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def render_maps(scene, cam, pos, z, depth_png, normal_png, res=2048):
    """Depth and normal maps of one viewpoint (photo mode), the same equirectangular layout as its picture: two one-sample renders with an
    emission override (sky, lights and materials neutralised). depth_png: 16-bit grey, radial ray length from the eye in 1/1000 ft (0 = no hit,
    65535 = 65.535 ft or more). normal_png: 8-bit RGB, world (= plan) frame normal turned towards the eye, N * 0.5 + 0.5 (0,0,0 = no hit).
    Every render setting it touches is put back afterwards."""
    from PIL import Image
    import pano_light
    r, cy, vs, ims = scene.render, scene.cycles, scene.view_settings, scene.render.image_settings
    keep = dict(rx=r.resolution_x, ry=r.resolution_y, rp=r.resolution_percentage, fp=r.filepath, ft=r.film_transparent,
                smp=cy.samples, ada=cy.use_adaptive_sampling, den=cy.use_denoising, fw=cy.filter_width, mb=cy.max_bounces,
                vt=vs.view_transform, lk=vs.look, ex=vs.exposure, gm=vs.gamma, wb=getattr(vs, "use_white_balance", None),
                ff=ims.file_format, cm=ims.color_mode, cd=ims.color_depth, world=scene.world, ovr=bpy.context.view_layer.material_override,
                loc=tuple(cam.location))
    hidden = [(ob, ob.hide_render) for ob in scene.objects if ob.type == "LIGHT"]
    mats = {k: (bpy.data.materials.get("map_" + k) or _map_material(k)) for k in ("depth", "normal")}
    try:
        for ob, _h in hidden: ob.hide_render = True
        scene.world = None
        r.resolution_x, r.resolution_y, r.resolution_percentage = res, res // 2, 100; r.film_transparent = False
        cy.samples = 1; cy.use_adaptive_sampling = False; cy.use_denoising = False; cy.filter_width = 0.01; cy.max_bounces = 0
        vs.view_transform = "Standard"; vs.look = "None"; vs.exposure = 0.0; vs.gamma = 1.0
        if keep["wb"] is not None: vs.use_white_balance = False
        cam.location = (pos[0] * F, pos[1] * F, z * F)
        out = {}
        for k in ("depth", "normal"):
            bpy.context.view_layer.material_override = mats[k]
            out[k] = pano_light.render_exr(scene, (depth_png if k == "depth" else normal_png) + ".exr")[..., :3]
            os.remove((depth_png if k == "depth" else normal_png) + ".exr")
    finally:
        for ob, h in hidden: ob.hide_render = h
        scene.world = keep["world"]; bpy.context.view_layer.material_override = keep["ovr"]
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.film_transparent = keep["rx"], keep["ry"], keep["rp"], keep["fp"], keep["ft"]
        cy.samples, cy.use_adaptive_sampling, cy.use_denoising, cy.filter_width, cy.max_bounces = keep["smp"], keep["ada"], keep["den"], keep["fw"], keep["mb"]
        vs.view_transform = keep["vt"]; vs.look = keep["lk"]; vs.exposure = keep["ex"]; vs.gamma = keep["gm"]
        if keep["wb"] is not None: vs.use_white_balance = keep["wb"]
        ims.file_format, ims.color_mode, ims.color_depth = keep["ff"], keep["cm"], keep["cd"]
        cam.location = keep["loc"]
    hit = out["depth"][..., 0] > 0
    d = (out["depth"][..., 0] + cam.data.clip_start) / F * 1000.0          # Cycles' Ray Length starts at the clip distance (0.02 m)
    d = np.where(hit, np.clip(np.round(d), 1, 65535), 0).astype(np.uint16)
    Image.fromarray(d).save(depth_png, optimize=True)
    hit = d > 0
    n = np.where(hit[..., None], np.clip(np.round(out["normal"] * 255.0), 0, 255), 0).astype(np.uint8)
    Image.fromarray(n, "RGB").save(normal_png, optimize=True)
    return d, n
