"""BIM export package for BIMCraft / Revit / ArchiCAD / FreeCAD -> ../bim/

    python3 -I export_bim.py            # both houses: IFC4 models + DXF floor plans (one per level)
    python3 -I export_bim.py 390        # one house

What it writes (see ../bim/README.md):
    bim/441/441-Baird.ifc, bim/390/390-Forest.ifc         IFC4, length unit FOOT (IfcConversionBasedUnit, 0.3048 m)
    bim/<house>/dxf/<house>_<level>.dxf                   plan per level, feet, the PDF floor plans' frame

FRAME.  Everything is written in the PLAN frame of the PDF floor plans (feet):
    441  the D / DM / E sheets' frame: +x = WEST, +y = SOUTH, x = 0 the east wall's outer face, y = 0 the north wall's (true north is down the sheet).
         The 3D tour (walk3d/data_441.json) uses the same plan coordinates, so nothing is converted.
    390  build390's building frame (A sheets): +x = NORTH, +y = WEST.  The tour (walk3d/data_390.json) is turned 90 deg:
         u = y, v = 31 - x  (export3d_390.MAT); this file turns it back: x = 31 - v, y = u.
    z = 0 at each house's reference floor (441: the first floor; 390: the lower flat's floor); each storey's elevation is in ELEV_441 / ELEV_390.

SOURCES (read only; this file edits nothing):
    walk3d/data_<house>.json (export3d_441 / export3d_390): wall solids, doors, windows, fixtures with the schedules' sizes, furniture.
    The plan models for the status of each wall: 441 b441_cg.model() (the scan against the approved layout: REMOVE / NEW stretches) and b441_draft;
    390 build390.LV (new / fix walls, removed walls drawn dashed, the scanned walls), rooms with their numbers and "clg" heights.
    The electrical and mechanical sets for the devices with their circuits: 441 b441_ed / b441_mr / b441_eq.tag(); 390 b390_e (ckt_no) / b390_mr.
    Stairs: export3d_390.STAIRWAYS (390), re-levelled to ELEV_390.
Re-run export3d_441.py / export3d_390.py first when the layouts change (this script warns when a tour file is older than its sources).
"""
import json
import math
import os
import re
import sys
import uuid

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                                   # existing/
OUT = os.path.join(ROOT, "bim")
sys.path.insert(0, HERE)

# ------------------------------------------------------------------------------------------------ levels (feet)
# 441: export3d_441.ELEV: first floor 0; second floor 9'-0" (assumed: the scans give no floor-to-floor); basement floor -8'-6" (7'-7" to the joists,
# scan, plus about 11 in. of first-floor framing: assumed).
ELEV_441 = {"B": -8.5, "1": 0.0, "2": 9.0}
# 390: MEASURED floor-to-floor (scan, checked 22 Dec 2026): lower -> middle 9.35 ft, middle -> upper 9.80 ft, upper -> attic 9.36 ft.
# (export3d_390.FLOOR_TO_FLOOR = {3: 9.35, 4: 8.76, 5: 9.55} took the ceiling of the floor below for the upper two: wrong. When it is corrected,
# its values are used if they agree with these to 0.05 ft; otherwise these govern and the run says so.)
ELEV_390 = {3: 0.0, 4: 9.35, 5: 19.15, 6: 28.51}
FLOOR_T = 10 / 12                                              # framed floor + subfloor + finish, ASSUMED (2x10 joists)
SLAB_T = 4 / 12                                                # 441 basement concrete slab, ASSUMED
CEIL_T = 0.5 / 12                                              # 1/2 in. gypsum board
DOOR_H = 6.67                                                  # 6'-8" doors (as the tour)

NOTES = []                                                      # printed at the end and listed in the README


def note(s):
    NOTES.append(s); print("NOTE:", s)


# ------------------------------------------------------------------------------------------------ small helpers
def rnd(v, n=4):
    return round(float(v), n)


def polys(g):
    if g is None or g.is_empty: return []
    if g.geom_type == "Polygon": return [g]
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon" and not p.is_empty]


def clean(g, grid=0.001):
    g = shapely.set_precision(g.buffer(0), grid)
    return unary_union([p for p in polys(g) if p.area > 1e-4]) if not g.is_empty else g


def ftin(v):
    i = int(round(abs(v) * 12)); s = "-" if v < 0 else ""
    return f"{s}{i // 12}'-{i % 12}\""


def parse_ftin(s):
    m = re.match(r"\s*(\d+)'\s*-?\s*(\d+(?:\.\d+)?)?\"?", s or "")
    return (int(m.group(1)) + float(m.group(2) or 0) / 12) if m else None


def unit(v):
    n = math.hypot(v[0], v[1]); return (v[0] / n, v[1] / n) if n > 1e-12 else (0.0, 0.0)


def wall_dir(g):
    """The long direction of a (thin) shape: its minimum rotated rectangle's longer side."""
    r = g.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    if len(c) < 4: return (1.0, 0.0)
    a = (c[1][0] - c[0][0], c[1][1] - c[0][1]); b = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    d = a if math.hypot(*a) >= math.hypot(*b) else b
    d = unit(d)
    if d[0] < -1e-9 or (abs(d[0]) <= 1e-9 and d[1] < 0): d = (-d[0], -d[1])
    if abs(d[0]) > 0.9995: d = (1.0, 0.0)                     # square to the axes where it is (within 2 deg)
    elif abs(d[1]) > 0.9995: d = (0.0, 1.0)
    return d


def axis_of(g, d):
    """Centre line of shape g along direction d: (start, end, thickness)."""
    n = (-d[1], d[0]); pts = []
    for p in polys(g): pts += list(p.exterior.coords)
    t = [x * d[0] + y * d[1] for x, y in pts]; c = [x * n[0] + y * n[1] for x, y in pts]
    t0, t1, c0, c1 = min(t), max(t), min(c), max(c); cm = (c0 + c1) / 2
    P = lambda tt: (d[0] * tt + n[0] * cm, d[1] * tt + n[1] * cm)
    return P(t0), P(t1), c1 - c0


def rect_poly(p, d, length, depth, ofs=0.0):
    """A rectangle 'length' along unit d centred on p, 'depth' along n = d turned left, starting 'ofs' along n from p."""
    n = (-d[1], d[0]); hx = length / 2
    q = lambda a, b: (p[0] + d[0] * a + n[0] * b, p[1] + d[1] * a + n[1] * b)
    return Polygon([q(-hx, ofs), q(hx, ofs), q(hx, ofs + depth), q(-hx, ofs + depth)])


def bpoly(b):
    return box(min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3]))


# ------------------------------------------------------------------------------------------------ frames
class Frame:
    """Tour (drawn) frame -> plan frame."""
    def __init__(self, off=None):
        self.off = off

    def p(self, u, v):
        return (float(u), float(v)) if self.off is None else (self.off - float(v), float(u))

    def v(self, du, dv):
        return (float(du), float(dv)) if self.off is None else (-float(dv), float(du))

    def box(self, b):
        x0, y0, x1, y1 = [float(t) for t in b[:4]]
        if self.off is None: return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        return (self.off - max(y0, y1), min(x0, x1), self.off - min(y0, y1), max(x0, x1))

    def side(self, s):
        if s is None or self.off is None: return s
        return {"x+": "y+", "x-": "y-", "y+": "x-", "y-": "x+"}[s]

    def ring(self, pts):
        return [self.p(*q) for q in pts]

    def poly(self, r):
        """A tour ring set [outer, hole, ...] -> shapely polygon (plan)."""
        outer = self.ring(r[0]); holes = [self.ring(h) for h in r[1:]]
        return Polygon(outer, holes).buffer(0)


SIDE_V = {"x+": (1, 0), "x-": (-1, 0), "y+": (0, 1), "y-": (0, -1)}


# ------------------------------------------------------------------------------------------------ walls
def bands(lv, X, top):
    """The level's wall footprint with door and window gaps FILLED, split into non-overlapping parts by top height: [(polygon, z1)].
    A part as tall as the level's walls goes to 'top' (the highest room ceiling); a lower one (a half wall, the attic's sloped walls) keeps its own."""
    groups = {}
    for p in lv["pieces"]:
        groups.setdefault(round(float(p["z1"]), 2), []).append(X.poly(p["r"]))
    done, out = None, []
    for z1 in sorted(groups, reverse=True):
        g = clean(unary_union(groups[z1]))
        if done is not None: g = clean(g.difference(done))
        done = g if done is None else clean(unary_union([done, g]))
        if g.is_empty: continue
        out.append((g, top if (top and abs(z1 - float(lv["h"])) < .02) else z1))
    return out


def rectness(g, d):
    """How close a wall shape is to one straight rectangle along d: area / (length x thickness), and its thickness."""
    a, b, t = axis_of(g, d)
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    return (g.area / (L * t) if L * t > 1e-9 else 0.0), t


def can_join(w, p, tol=.9):
    """w's shape with p added, if that is still one straight wall no thicker than w (else None)."""
    u = clean(unary_union([w["poly"], p]))
    if u.geom_type != "Polygon": return None
    r, t = rectness(u, w["d"])
    return u if (r >= tol and t <= w["t"] + .05) else None


def opened(g, e=.01):
    """Morphological opening: drops slivers under 1/4 in. wide (they come back as leftovers)."""
    return clean(g.buffer(-e, join_style=2).buffer(e, join_style=2))


def rect_pieces(g):
    """A rectilinear shape cut into rectangles: strips one way, merged across the other; the cut (along x or along y) that gives fewer pieces.
    None when g has an edge off the axes."""
    co = list(g.exterior.coords) + [q for r in g.interiors for q in r.coords]
    ring = list(g.exterior.coords)
    if any(abs(a[0] - b[0]) > .01 and abs(a[1] - b[1]) > .01 for a, b in zip(ring[:-1], ring[1:])): return None
    best = None
    for ax in (0, 1):
        cuts = sorted(set(round(q[ax], 3) for q in co))
        strips = []
        for lo, hi in zip(cuts[:-1], cuts[1:]):
            if hi - lo < .005: continue
            band = box(-1e4, lo, 1e4, hi) if ax == 1 else box(lo, -1e4, hi, 1e4)
            for p in polys(clean(g.intersection(band))):
                strips.append(list(p.bounds))
        merged = True
        while merged:                                                # join strips that line up end to end
            merged = False
            for i in range(len(strips)):
                for j in range(len(strips)):
                    a, b = strips[i], strips[j]
                    if i == j: continue
                    o = 1 - ax
                    if abs(a[o] - b[o]) < .005 and abs(a[o + 2] - b[o + 2]) < .005 and abs(a[ax + 2] - b[ax]) < .005:
                        strips[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]; strips.pop(j); merged = True; break
                if merged: break
        if best is None or len(strips) < len(best): best = strips
    return [box(*b) for b in best if (b[2] - b[0]) * (b[3] - b[1]) > .005]


def split_walls(bnds, cands, default_status, shell_line, label, collapse=False):
    """Cut the footprint into wall elements by the plan model's walls (cands: dicts shape/status/name, first come first served; each wall's
    direction is its candidate's). What no candidate covers (door heads where the scan breaks a wall, 3D-only walls) joins a neighbour if the
    result is still one straight wall, else stands as its own wall with its neighbour's status (default_status when it has none).
    collapse (the attic): a candidate's pieces of different heights become one wall at the tallest (the ceiling mesh carries the slope)."""
    for c in cands:
        c.setdefault("d", wall_dir(c["shape"]))
    walls = []
    for g, z1 in bnds:
        rem = g; here = []
        for ci, c in enumerate(cands):
            if not c["shape"].intersects(rem): continue
            piece = opened(rem.intersection(c["shape"]))
            if piece.area < .02: continue
            rem = clean(rem.difference(piece))
            for p in polys(piece):
                if p.area < .01: continue
                w = dict(poly=p, z0=0.0, z1=z1, status=c["status"], name=c["name"], d=c["d"], src=c.get("src", ""), ci=ci)
                w["t"] = axis_of(p, w["d"])[2]
                here.append(w)
        for p in sorted(polys(opened(rem)), key=lambda p: -p.area):
            if p.area < .003: continue
            nb = sorted(((w["poly"].buffer(.004).intersection(p.boundary).length, k) for k, w in enumerate(here)), reverse=True)
            nb = [k for L, k in nb if L > .05]
            done = False
            for k in nb:
                u = can_join(here[k], p)
                if u is not None: here[k]["poly"] = u; done = True; break
            if done or p.area < .05: continue
            st = here[nb[0]]["status"] if nb else default_status
            nm = (here[nb[0]]["name"] + " (junction piece)") if nb else f"{label} wall (3D model only: verify)"
            w = dict(poly=p, z0=0.0, z1=z1, status=st, name=nm, d=wall_dir(p), src="3d", ci=None); w["t"] = axis_of(p, w["d"])[2]
            here.append(w)
        walls += here
    if collapse:
        out = []
        for w in sorted(walls, key=lambda w: -w["z1"]):
            for o in out:
                if o["ci"] is not None and o["ci"] == w["ci"] and o["poly"].buffer(.004).intersects(w["poly"]):
                    u = can_join(o, w["poly"])
                    if u is not None: o["poly"] = u; o["z1"] = max(o["z1"], w["z1"]); break
            else:
                out.append(w)
        walls = out
    out = []
    for w in walls:                                                   # a jogged piece (a box-out, a stepped corner): one wall per straight part
        r_, t_ = rectness(w["poly"], w["d"])
        parts = rect_pieces(w["poly"]) if r_ < .85 else None
        if not parts or len(parts) < 2: out.append(w); continue
        for q in parts: out.append(dict(w, poly=q, d=wall_dir(q)))
    walls = out
    for w in walls:
        a, b, t = axis_of(w["poly"], w["d"])
        w.update(a=a, b=b, t=t, ext=bool(shell_line is not None and w["poly"].buffer(.06).intersects(shell_line)))
    return walls


# ------------------------------------------------------------------------------------------------ openings (doors, windows)
def host_of(walls, poly):
    """The wall an opening sits in: the one it overlaps most."""
    hits = [(w["poly"].intersection(poly).area, i) for i, w in enumerate(walls) if w["status"] != "Demolish" and w["poly"].intersects(poly)]
    hits = [h for h in hits if h[0] > .01]
    if not hits: return None
    return max(hits)[1]


def claim_gap(walls, hi, op):
    """Another wall reaching into this opening (the scan broke the wall at the door) gives the gap to the host where the host stays one
    straight wall; otherwise the gap is cut out of it. Either way one opening clears the whole gap."""
    host = walls[hi]; grab = op.buffer(.02, join_style=2)
    for j, w in enumerate(list(walls)):
        if j == hi or w["status"] == "Demolish" or not w["poly"].intersects(grab): continue
        piece = clean(w["poly"].intersection(grab))
        if piece.area < .005: continue
        u = can_join(host, piece, tol=.85)
        if u is not None: host["poly"] = u; host["z1"] = max(host["z1"], w["z1"])
        rest = sorted(polys(opened(w["poly"].difference(grab))), key=lambda q: -q.area)
        if not rest: w["poly"] = Polygon(); w["dead"] = True; continue
        w["poly"] = rest[0]
        for q in rest[1:]:
            if q.area > .02: walls.append(dict(w, poly=q))
    for w in walls:
        if w.get("dead") or w["poly"].is_empty: w["dead"] = True; continue
        a, b, t = axis_of(w["poly"], w["d"]); w.update(a=a, b=b, t=t)


def resolve_hosts(L):
    """After every gap is claimed: each opening's host is the wall it overlaps most now."""
    for x in L["doors"] + L["windows"]:
        x["host"] = host_of([w if not w.get("dead") else dict(w, status="Demolish") for w in L["walls"]], x["opening"])


def opening_poly(A, B, host, margin=.06):
    """The cut through the host wall from A to B: the wall's thickness there (measured in a band round the opening) plus a margin each side."""
    d = unit((B[0] - A[0], B[1] - A[1])); n = (-d[1], d[0]); L = math.hypot(B[0] - A[0], B[1] - A[1])
    mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
    if host is not None:
        near = host["poly"].intersection(rect_poly(mid, d, max(L - .1, .1), 2.4, -1.2))
        pts = [q for p in polys(near) for q in p.exterior.coords]
        if pts:
            c = [(x - mid[0]) * n[0] + (y - mid[1]) * n[1] for x, y in pts]
            c0, c1 = min(c), max(c)
            return rect_poly(mid, d, L, (c1 - c0) + 2 * margin, c0 - margin)
    return rect_poly(mid, d, L, .6, -.3)


def door_records(lv, X, walls, tags):
    out = []
    for o in lv["doors"]:
        ax, w, a0, a1 = o["axis"], float(o["w"]), float(o["a0"]), float(o["a1"]); sw = float(o.get("swing") or 0)
        if ax == "h": A, B, s = (a0, w), (a1, w), (0.0, sw)
        else: A, B, s = (w, a0), (w, a1), (sw, 0.0)
        A, B = X.p(*A), X.p(*B); s = X.v(*s)
        H, Lt = (A, B) if o.get("hinge", "lo") == "lo" else (B, A)
        band = rect_poly(((A[0] + B[0]) / 2, (A[1] + B[1]) / 2), unit((B[0] - A[0], B[1] - A[1])), math.hypot(B[0] - A[0], B[1] - A[1]) - .1, 1.0, -.5)
        hi = host_of(walls, band)
        if hi is None: note(f"{lv['id']}: a {o['kind']} at {[rnd(v, 2) for v in A]} is in no wall: left out"); continue
        op = opening_poly(A, B, walls[hi]); claim_gap(walls, hi, op); op = opening_poly(A, B, walls[hi])
        rec = dict(kind=o["kind"], A=A, B=B, H=H, L=Lt, s=s, width=math.hypot(B[0] - A[0], B[1] - A[1]), height=DOOR_H, host=hi,
                   opening=op, status="Existing" if o["kind"] == "entry" else "New", tag="", desc="")
        if o.get("panel"): rec["panel"] = X.box(o["panel"]); rec["slide"] = o.get("slide")
        t = tags(rec)
        if t: rec["tag"], rec["desc"], rec["size"] = t
        out.append(rec)
    return out


def window_records(lv, X, walls):
    out = []
    items = []
    for o in lv["windows"]:
        ax, w, a0, a1 = o["axis"], float(o["w"]), float(o["a0"]), float(o["a1"])
        A, B = ((a0, w), (a1, w)) if ax == "h" else ((w, a0), (w, a1))
        items.append((X.p(*A), X.p(*B), float(o["z0"]), float(o["z1"])))
    for o in lv.get("windows_diag", []):
        items.append((X.p(*o["p"][0]), X.p(*o["p"][1]), float(o["z0"]), float(o["z1"])))
    for A, B, z0, z1 in items:
        d = unit((B[0] - A[0], B[1] - A[1])); L = math.hypot(B[0] - A[0], B[1] - A[1])
        mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        hi = host_of(walls, rect_poly(mid, d, max(L - .1, .1), 1.0, -.5))
        if hi is None: note(f"{lv['id']}: a window at {[rnd(v, 2) for v in A]} is in no wall: left out"); continue
        op = opening_poly(A, B, walls[hi]); claim_gap(walls, hi, op); op = opening_poly(A, B, walls[hi])
        out.append(dict(A=A, B=B, z0=z0, z1=z1, width=L, height=z1 - z0, host=hi, opening=op, status="Existing"))
    return out


# ------------------------------------------------------------------------------------------------ fixtures, equipment, furniture (tour data -> plan)
APPL = {"ref": ("IfcElectricAppliance", "REFRIGERATOR", "Refrigerator 30 in. top-freezer", 67 / 12),
        "range": ("IfcElectricAppliance", "ELECTRICCOOKER", "Range 30 in. electric (OTR microwave over)", 3.0),
        "dw": ("IfcElectricAppliance", "DISHWASHER", "Dishwasher 24 in.", 34 / 12)}


def fixture_records(lv, X, h, house):
    out = []
    def add(cls, pt, name, b, z0, z1, layer, sym, tag="", props=None, back=None, **kw):
        r = dict(cls=cls, ptype=pt, name=name, tag=tag, poly=bpoly(b), box=b, z0=z0, z1=z1, layer=layer, sym=sym, props=props or {}, back=back)
        r.update(kw); out.append(r); return r
    for f in lv["fx"]:
        t = f["t"]; b = X.box(f["box"]); back = X.side(f.get("back")); eq = f.get("eq") or {}
        ep = {k: v for k, v in eq.items() if k in ("tag", "sched", "W", "D", "H", "src", "fuel", "verify") and v not in (None, "")}
        tag = eq.get("tag") or (f.get("tag") if isinstance(f.get("tag"), str) else "") or ""
        if t == "tub": add("IfcSanitaryTerminal", "BATH", "Bathtub 60 in.", b, 0, 16 / 12, "FIXTURE", "tub", back=back)
        elif t == "wc": add("IfcSanitaryTerminal", "TOILETPAN", "Toilet", b, 0, 2.5, "FIXTURE", "wc", back=back, face=X.side(f.get("face")))
        elif t == "van":
            rb = [float(v) for v in f["box"]]; lng = (rb[2] - rb[0]) > (rb[3] - rb[1])
            sinks = [X.p(s, (rb[1] + rb[3]) / 2) if lng else X.p((rb[0] + rb[2]) / 2, s) for s in (f.get("sinks") or [])]
            w_ = max(b[2] - b[0], b[3] - b[1])
            add("IfcSanitaryTerminal", "WASHHANDBASIN", f"Vanity {round(w_ * 12)} in. with {'two sinks' if len(sinks) > 1 else 'sink'}", b, 0, 34 / 12, "FIXTURE", "van",
                back=back, sinks=sinks)
        elif t == "sink": add("IfcSanitaryTerminal", "SINK", "Kitchen sink (in the counter)", b, 30 / 12, 36 / 12, "FIXTURE", "sink", back=back)
        elif t == "counter":
            top = float(f.get("top", 3.0))
            add("IfcFurniture", "USERDEFINED", "Base cabinets + countertop", b, 0, top, "CABINET", "counter", back=back, otype="BASE CABINET")
            for u in f.get("uppers", []) or []:
                ub = upper_box(f["box"], f.get("back"), u[0], u[1])
                if ub is None: continue
                add("IfcFurniture", "USERDEFINED", f"Wall cabinet ({u[2]})", X.box(ub), 4.5, min(7.0, h - .05), "CABINET", "upper", otype="WALL CABINET")
        elif t == "tfill": add("IfcFurniture", "USERDEFINED", "Tall filler panel", b, 0, min(7.0, h), "CABINET", "counter", otype="FILLER")
        elif t in APPL:
            c, p, nm, z1 = APPL[t]; add(c, p, nm, b, 0, z1, "EQUIP", t, back=back)
        elif t == "uw":
            k = f.get("tag", "")
            nm = {"W": "Washer 24 in. (under the counter)", "D": "Dryer 24 in. ventless (under the counter)"}.get(k, "Washer / dryer combo 24 in. ventless (under the counter)")
            add("IfcElectricAppliance", "TUMBLEDRYER" if k == "D" else "WASHINGMACHINE", nm, b, 0, 33.5 / 12, "EQUIP", "uw", tag="", label=k or "W/D",
                props={"Model": f.get("model", "")} if f.get("model") else {})
        elif t == "wd": add("IfcElectricAppliance", "WASHINGMACHINE", "Washer / dryer, stacked 27 in.", b, 0, 6.25, "EQUIP", "wd", label="W/D")
        elif t == "furn":
            add("IfcUnitaryEquipment", "AIRHANDLER", f"{tag or 'AH'} air handler (heat pump)", b, float(eq.get("z0", 0) or 0), float(eq.get("z0", 0) or 0) + float(eq.get("H", 4.0)),
                "EQUIP", "ah", tag=tag, props=ep)
        elif t == "wh":
            add("IfcBoiler", "WATER", f"{tag or 'WH'} water heater, electric", b, 0, float(eq.get("H", 5.0)), "EQUIP", "wh", tag=tag, props=ep)
        elif t == "panel":
            Wd, Dp, Hh = float(eq.get("W", 1.19)), float(eq.get("D", .31)), float(eq.get("H", 3.28))
            x0, y0, x1, y1 = b
            if abs(x1 - x0) < .05:
                sg = 1 if back == "x-" else -1 if back == "x+" else 0
                pb = (x0, y0, x0 + sg * Dp, y1) if sg else (x0 - Dp / 2, y0, x0 + Dp / 2, y1)
            else:
                sg = 1 if back == "y-" else -1 if back == "y+" else 0
                pb = (x0, y0, x1, y0 + sg * Dp) if sg else (x0, y0 - Dp / 2, x1, y0 + Dp / 2)
            add("IfcElectricDistributionBoard", "DISTRIBUTIONBOARD", f"Panel {tag or f.get('label', '')}".strip(), pb, 6.0 - Hh, 6.0, "EQUIP", "panel",
                tag=tag or f.get("label", ""), props=ep, clear=X.box(f["clear"]) if f.get("clear") else None)
        elif t == "dh": add("IfcUnitaryEquipment", "DEHUMIDIFIER", f"{tag or 'DH'} dehumidifier, ducted (hung in the joists)", b, h - 1.0, h, "EQUIP", "dh", tag=tag, props=ep)
        elif t == "fd": add("IfcWasteTerminal", "FLOORTRAP", f"{tag or 'FD'} floor drain (funnel)", b, 0, .05, "FIXTURE", "fd", tag=tag, props=ep)
        elif t == "chase": pass                                     # framed chases come in as walls (chase_walls)
        elif t == "risers": pass                                    # pipes: not modelled (owner)
        elif t == "bed": pass                                       # a bed is furniture (furniture_records)
        else: note(f"{house} {lv['id']}: fixture kind '{t}' not exported")
    return out


def upper_box(b, back, a0, a1, depth=1.0):
    """A wall cabinet's box (tour frame) along a counter run, on its back (wall) side."""
    x0, y0, x1, y1 = b
    if back == "y-": return (a0, y0, a1, y0 + depth)
    if back == "y+": return (a0, y1 - depth, a1, y1)
    if back == "x-": return (x0, a0, x0 + depth, a1)
    if back == "x+": return (x1 - depth, a0, x1, a1)
    return None


def chase_walls(lv, X):
    return [dict(shape=bpoly(X.box(f["box"])), status="New", name="Pipe chase (framed, 6 in.)") for f in lv["fx"] if f["t"] == "chase"]


FURN = {"bed": ("BED", "Bed (queen, for scale)", 2.0), "sofa": ("SOFA", "Sofa 84 x 36 in.", 2.8), "chair": ("CHAIR", "Chair", 2.8), "table": ("TABLE", "Table", 2.45),
        "desk": ("DESK", "Desk", 2.5), "dresser": ("USERDEFINED", "Dresser", 2.8), "night": ("USERDEFINED", "Nightstand", 2.0), "tv": ("USERDEFINED", "TV on a low stand", 4.0),
        "bookcase": ("SHELF", "Bookcase", 6.0), "shelf": ("SHELF", "Storage shelving", 6.0), "plant": ("USERDEFINED", "Plant", 3.5), "builtin": ("SHELF", "Built-in shelves", 6.6)}


def furniture_records(lv, X):
    out = []
    items = [dict(f, t="bed") for f in lv["fx"] if f["t"] == "bed"] + [f for f in lv["furn"] if f["t"] not in ("rug", "art", "pendant")]
    for f in items:
        t = f["t"]
        if t not in FURN: note(f"{lv['id']}: furniture '{t}' not exported"); continue
        pt, nm, z1 = FURN[t]
        z0 = float(f.get("z0", 0) or 0); z1 = float(f.get("z1", f.get("h", z1)) or z1)
        if t == "builtin": z0, z1 = float(f.get("z0", 4.0)), float(f.get("z1", 6.6))
        if t == "table" and f.get("dining"): nm = "Dining table 48 in. round"
        if t == "chair" and f.get("arm"): nm = "Armchair"
        out.append(dict(cls="IfcFurniture", ptype=pt, name=nm, poly=bpoly(X.box(f["box"])), z0=z0, z1=z1, layer="FURNITURE", sym=t,
                        round=bool(f.get("round")), forscale=t != "builtin"))
    return out


# ------------------------------------------------------------------------------------------------ devices
LIGHT_K = {"R6", "R6H", "R6W", "R4", "FL", "F", "WL", "M", "EX"}


def device_class(k):
    """kind -> (IFC class, predefined type, layer, readable name)."""
    if k in LIGHT_K:
        nm = {"R6": "Recessed downlight 6 in.", "R6H": "Recessed downlight 6 in., high output", "R6W": "Wafer downlight 6 in., wet (over the tub)",
              "R4": "Recessed downlight 4 in.", "FL": "Bath fan / light combo", "F": "Bath fan / light combo", "WL": "Wall light (stair)",
              "M": "LED mirror light", "EX": "Entrance wall light (exterior)"}[k]
        return "IfcLightFixture", "POINTSOURCE", "DEVICE-ELEC", nm
    m = {"R": ("IfcOutlet", "POWEROUTLET", "Duplex receptacle"), "G": ("IfcOutlet", "POWEROUTLET", "GFCI receptacle"), "WP": ("IfcOutlet", "POWEROUTLET", "Weatherproof receptacle"),
         "D": ("IfcOutlet", "POWEROUTLET", "Dedicated receptacle"), "Q": ("IfcOutlet", "POWEROUTLET", "240 V receptacle"),
         "DATA": ("IfcOutlet", "DATAOUTLET", "Data / TV outlet"), "NET": ("IfcOutlet", "DATAOUTLET", "Network panel / plate"),
         "S": ("IfcSwitchingDevice", "TOGGLESWITCH", "Switch"), "BTN": ("IfcSwitchingDevice", "MOMENTARYSWITCH", "Doorbell button"),
         "SD": ("IfcSensor", "SMOKESENSOR", "Smoke / CO alarm"), "SC": ("IfcSensor", "SMOKESENSOR", "Smoke / CO alarm"),
         "DB": ("IfcAlarm", "BELL", "Door chime"), "J": ("IfcJunctionBox", "POWER", "Junction box"),
         "T": ("IfcUnitaryControlElement", "THERMOSTAT", "Thermostat")}.get(k)
    if m: return m[0], m[1], "DEVICE-ELEC", m[2]
    return None


def ceil_at_fn(rooms, default):
    def f(x, y):
        p = Point(x, y)
        for r in rooms:
            if r["poly"].buffer(.05).contains(p): return r["ceil"]
        return default
    return f


def dev(kind, p, n, z, cls, pt, layer, name, tag="", props=None, w=None, hgt=None, ax=None):
    return dict(k=kind, p=(float(p[0]), float(p[1])), n=(float(n[0]), float(n[1])), z=float(z), cls=cls, ptype=pt, layer=layer, name=name, tag=tag or "",
                props={k_: v for k_, v in (props or {}).items() if v not in (None, "")}, w=w, hgt=hgt, ax=ax)


def devices_441(fl, ceil):
    import b441_ed as ed
    import b441_eq as eqm
    import b441_mr as mr
    import export_devices as ex
    if not any(ed.DEV.values()): ed.build()
    out = []
    def ckt(c):
        if not c: return "", ""
        try: return eqm.tag(tuple(c)), c[0]
        except Exception: return f"{c[0]} {c[1]}", c[0]
    for x in ed.DEV[fl]:
        k = x["k"]
        if x.get("tag") == "DH": continue
        p = (float(x["p"][0]), float(x["p"][1])); n = tuple(float(v) for v in x.get("n", (0, 0)))
        if k == "S": p = tuple(ex.SW_441.get((fl, (round(p[0], 3), round(p[1], 3))), p))
        cno, pnl = ckt(x.get("ckt"))
        props = dict(Kind=k, Room=x.get("room", ""), Circuit=cno, Panel=pnl, CircuitKey=x["ckt"][1] if x.get("ckt") else "", Tag=x.get("tag", ""))
        if k == "FAN":
            out.append(dev(k, p, n, ceil(*p), "IfcAirTerminal", "GRILLE", "DEVICE-HVAC", "Exhaust fan grille", x.get("tag", ""), dict(props, Flow="exhaust"))); continue
        dc = device_class(k)
        if dc is None: note(f"441 {fl}: device kind '{k}' not exported"); continue
        cls, pt, layer, nm = dc
        if cls == "IfcLightFixture":
            fx_ = ed.FIXT.get("FL" if k == "F" else k)
            if fx_: props.update(Lumens=fx_[1], Watts=fx_[2], Description=fx_[0])
            if k == "M": props.update(Lumens=ed.MIRROR[0])
            on_wall = k in ("M", "EX", "WL") or x.get("mount") == "wall"
            z = float(x.get("z", 6.5 if k == "EX" else 5.6)) if on_wall else ceil(*p)
        else:
            z = float(x["z"]) if x.get("z") else {"S": 4.0, "BTN": 4.0, "T": 5.0, "DB": 7.0, "SD": ceil(*p), "J": 6.5, "NET": 1.33}.get(k, 1.33)
            if k == "S": props.update(Gang=int(x.get("gang", 1)), Controls=", ".join(map(str, x.get("ctl", []) or [])))
        out.append(dev(k, p, n, z, cls, pt, layer, nm, x.get("tag", "") if k not in ("R", "G") else "", props))
    L = mr.layout()
    for r in L["regs"]:
        if r["fl"] != fl: continue
        a, b_ = [int(v) / 12 for v in r["g"].split("x")]
        props = dict(Tag=r["tag"], CFM=float(r["cfm"]), Grille=r["g"] + " in.", Mount=r["kind"] + (" low" if r.get("low") else ""), Room=r["room"], Flow="supply",
                     Feed=str(r.get("feed", "")))
        if r.get("low"): p, n, z = r["wface"], r["wn"], .5 + min(a, b_) / 2
        elif r["kind"] == "floor": p, n, z = r["p"], (0, 0), 0.0
        elif r["kind"] in ("ceil",): p, n, z = r["p"], (0, 0), ceil(*r["p"])
        else: p, n, z = r["p"], r["n"], ceil(*r["p"]) - .5 - b_ / 2
        out.append(dev("REG", p, n, z, "IfcAirTerminal", "REGISTER", "DEVICE-HVAC", f"Supply register {r['g']}", r["tag"], props, w=max(a, b_), hgt=min(a, b_), ax=r.get("ax")))
    for r in L["rets"]:
        if r["fl"] != fl: continue
        a, b_ = [int(v) / 12 for v in str(r.get("size", "24x12")).split("x")]
        z = (ceil(*r["p"]) - .5 - b_ / 2) if (r.get("high") or r["kind"] == "over") else .5 + b_ / 2
        out.append(dev("RET", r["p"], r["n"], z, "IfcAirTerminal", "GRILLE", "DEVICE-HVAC", f"Return grille {r['size']}", r["name"],
                       dict(Tag=r["name"], CFM=float(r["cfm"]), Grille=str(r["size"]) + " in.", Mount=r["kind"], Room=r["room"], Flow="return"), w=a, hgt=b_))
    return out


def devices_390(fl, ceil):
    import b390_e as E
    import b390_eq as q
    import b390_mr as mr
    D = E.level_devices(fl); D = D if isinstance(D, list) else D[0]
    out = []
    for x in D:
        k = x["k"]
        if k == "P": continue                                        # the panel itself: equipment (fixture_records)
        if k == "T": k = "DATA"                                     # 390's T is a data / TV outlet (its thermostats are the M set's)
        p = (float(x["x"]), float(x["y"])); n = tuple(float(v) for v in x.get("n", (0, 0)))
        cno = ""
        if x.get("ckt"):
            try: cno = E.ckt_no(x["flat"], x["ckt"])
            except Exception: cno = f"{x['flat']} {x['ckt']}"
        props = dict(Kind=x["k"], Room=str(x.get("room", "")), Circuit=cno, Panel=f"P-{x.get('flat', '')}", CircuitKey=x.get("ckt", ""), Label=str(x.get("lab", "")))
        dc = device_class(k)
        if dc is None: note(f"390 {fl}: device kind '{k}' not exported"); continue
        cls, pt, layer, nm = dc
        if cls == "IfcLightFixture":
            fx_ = q.FIXT.get("FL" if k == "F" else k)
            if fx_: props.update(Lumens=fx_[1], Watts=fx_[2], Description=fx_[0])
            if x.get("lm"): props.update(Lumens=float(x["lm"]), Watts=float(x.get("watts", 0)))
            if k == "WL": z = float(x.get("z", 6.5))
            elif k in ("M", "EX"): z = 5.6 if k == "M" else 6.5
            else: z = ceil(*p)
        else:
            z = {"S": 4.0, "DB": 7.0, "SC": ceil(*p), "J": 6.5, "Q": 1.33 if x.get("lab") != "50A" else 0.5}.get(k, 4.5 if x.get("high") else 1.33)
            if k == "S": props.update(Gang=len(x["gang"]) if isinstance(x.get("gang"), (list, tuple)) else int(x.get("gang", 1)))
        out.append(dev(k, p, n, z, cls, pt, layer, nm, x.get("tag", "") if k in ("WL",) else "", props))
    for tab in (mr.TSTAT, mr.TSTAT2):
        if fl in tab:
            tx, ty, tn = tab[fl]; out.append(dev("T", (tx, ty), tn, 5.0, "IfcUnitaryControlElement", "THERMOSTAT", "DEVICE-ELEC", "Thermostat", "", dict(Kind="T")))
    L = mr.layout(5 if fl == 6 else fl)
    for r in L["regs"]:
        if int(r["fl"]) != fl: continue
        a, b_ = [int(v) / 12 for v in r["g"].split("x")]
        p = (float(r["p"][0]), float(r["p"][1]))
        u = r.get("u", (0, 1)); ax = "x" if abs(float(u[0])) > abs(float(u[1])) else "y"
        props = dict(Tag=r.get("tag", ""), CFM=float(r["cfm"]), Grille=r["g"] + " in.", Mount=r["kind"], Room=str(r["room"]), Flow="supply", Feed=str(r.get("feed", "")))
        if r.get("floor") or r["kind"] == "floor": n, z = (0, 0), 0.0
        elif r["kind"] == "ceil": n, z = (0, 0), ceil(*p)
        else: n, z = r["n"], ceil(*p) - .5 - b_ / 2
        out.append(dev("REG", p, n, z, "IfcAirTerminal", "REGISTER", "DEVICE-HVAC", f"Supply register {r['g']}", r.get("tag", ""), props, w=max(a, b_), hgt=min(a, b_), ax=ax))
    for r in L["rets"]:
        if int(r["fl"]) != fl: continue
        a, b_ = [int(v) / 12 for v in str(r.get("size", "14x20")).split("x")]
        p = (float(r["p"][0]), float(r["p"][1]))
        z = (ceil(*p) - .5 - b_ / 2) if r.get("high") else .5 + b_ / 2
        out.append(dev("RET", p, r["n"], z, "IfcAirTerminal", "GRILLE", "DEVICE-HVAC", f"Return grille {r.get('size', '')}", r.get("name", ""),
                       dict(Tag=r.get("name", ""), CFM=float(r["cfm"]), Grille=str(r.get("size", "")) + " in.", Mount=r["kind"], Room=str(r["room"]), Flow="return"), w=a, hgt=b_))
    return out


# ------------------------------------------------------------------------------------------------ the two houses
def stale(json_path, sources):
    try:
        t = os.path.getmtime(json_path)
        newer = [s for s in sources if os.path.getmtime(os.path.join(HERE, s)) > t + 1]
        if newer: note(f"{os.path.basename(json_path)} is older than {', '.join(newer)}: re-run export3d first if the layout changed")
    except OSError:
        pass


def model_441():
    import b441_cg as cg
    import b441_draft as d
    path = os.path.join(ROOT, "walk3d", "data_441.json")
    stale(path, ["b441_draft.py", "b441_cg.py", "export3d_441.py"])
    data = json.load(open(path)); X = Frame(None)
    M = dict(house="441", name="441 Baird St", short="441-Baird", north=tuple(d.NORTH_VEC), levels=[], stairs=[],
             frame="441 plan frame (D / DM / E sheets): +x = WEST, +y = SOUTH, feet; x = 0 the east wall's outer face, y = 0 the north wall's outer face; "
                   "true north is down the sheet (about 8 deg toward +x). The 3D tour uses the same coordinates.")
    names = {"B": ("Basement (Apt A)", "B"), "1": ("First floor (Apt A)", "1"), "2": ("Second floor (Apt B)", "2")}
    for lv in data["levels"]:
        fl = lv["id"]; h = float(lv["h"]); L = d.basement() if fl == "B" else d.flat(fl)
        rooms = []
        for i, (nm, rect, kind, lab) in enumerate(L["rooms"]):
            nm2 = " ".join(nm.replace("\n", " ").split()).split(" (")[0].strip().rstrip(",") or "Closet"
            if nm2.startswith("Mech."): nm2 = "Mech. closet"
            g = unary_union([bpoly(r) for r in d.room_rects((nm, rect, kind, lab))])
            if nm2.startswith("Living / dining") and fl != "B":           # the open room as D-102 / D-103 measure it (d.LIVING), less the kitchen
                kit = next(bpoly(q[1]) for q in L["rooms"] if q[0] == "Kitchen")
                g = clean(unary_union([bpoly(q) for q in d.LIVING]).difference(kit))
            no = f"{'B' if fl == 'B' else fl}{i + 1:02d}"
            rooms.append(dict(no=no, name=nm2, poly=g, ceil=h, ceil_src="assumed (8'-0\" flats)" if fl != "B" else "scan, to the joists (7'-7\")", kind=kind or "room"))
        top = h
        shell = Polygon(d.SHELL[fl])
        mdl = cg.model(fl)
        newu = unary_union([cg.seg_shape(s) for s in mdl["new"]]) if mdl["new"] else Polygon()
        cands = []
        for i, bx in enumerate(cg.layout_walls(fl)):
            nm = "Exterior wall" if i < len(d.SHELL[fl]) else "Partition"
            nw = clean(bx.intersection(newu)); ex = clean(bx.difference(newu))
            dd = wall_dir(bx)
            if not nw.is_empty: cands.append(dict(shape=nw, status="New", name=nm, d=dd))
            if not ex.is_empty: cands.append(dict(shape=ex, status="Existing", name=nm, d=dd))
        cands += chase_walls(lv, X)
        walls = split_walls(bands(lv, X, top), cands, "New", shell.exterior, "441")
        demo = [dict(poly=cg.seg_shape(s), z0=0.0, z1=top, status="Demolish", name=f"Existing wall to remove ({s['id']})") for s in mdl["rem"]]
        for w in demo: w["d"] = wall_dir(w["poly"]); w["a"], w["b"], w["t"] = axis_of(w["poly"], w["d"]); w["ext"] = False
        chim = [dict(poly=bpoly(cg.CHIM[fl]), name="Old chimney (remove, basement to roof)", z0=0.0, z1=top)]
        doors = door_records(lv, X, walls, lambda r: None)
        wins = window_records(lv, X, walls)
        ceil = ceil_at_fn(rooms, h)
        fx = fixture_records(lv, X, h, "441")
        furn = furniture_records(lv, X)
        devs = devices_441(fl, ceil)
        ceilings = [dict(poly=r["poly"], z=r["ceil"], name=f"Ceiling {r['no']} {r['name']}", room=r["no"]) for r in rooms]
        if fl == "2": ceilings.append(dict(poly=Polygon(d.SOFFIT2), z=7 + 2 / 12, name="Soffit 7'-2\" (hall)", room="", soffit=True))
        beams, cols = [], []
        for bm in d.beams_in_ceiling(fl):
            pb = d.beam_shape(bm)
            beams.append(dict(poly=pb, z0=h, z1=h + 9.25 / 12, tag=bm["tag"], name=f"Beam {bm['tag']} {bm['size']}" + ("" if bm["need"] else " (only if the wall is bearing)"),
                              props=dict(Tag=bm["tag"], Size=bm["size"], Required=bool(bm["need"]), Note=bm["say"], Sizing="preliminary: the engineer sizes it"), d=wall_dir(pb)))
            for px, py in bm["posts"]:
                cols.append(dict(poly=box(px - .2, py - .2, px + .2, py + .2), z0=0.0, z1=h, tag=bm["tag"] + " post", name=f"Post under {bm['tag']} (in the wall)"))
        slab = dict(poly=shell, holes=[], t=SLAB_T if fl == "B" else FLOOR_T, name="Basement slab (concrete)" if fl == "B" else "Floor (framed)")
        dstairs = []
        M["levels"].append(dict(key=fl, id=fl, name=names[fl][0], file=names[fl][1], elev=ELEV_441[fl], h=h, top=top, walls=walls, demo=demo, chim=chim, doors=doors,
                                windows=wins, fixtures=fx, furniture=furn, rooms=rooms, devices=devs, ceilings=ceilings, beams=beams, columns=cols, slab=slab,
                                dstairs=dstairs, shell=shell, ceil_quads=[]))
    return M


def model_390():
    import attic_scan
    import build390 as b
    import draw_existing as de
    import export3d_390 as e3
    import sheetx as sx
    path = os.path.join(ROOT, "walk3d", "data_390.json")
    stale(path, ["build390.py", "export3d_390.py"])
    data = json.load(open(path)); X = Frame(e3.OFF)
    elev = dict(ELEV_390)
    if all(abs(e3.ELEV[k] - ELEV_390[k]) < .05 for k in ELEV_390): elev = {k: float(e3.ELEV[k]) for k in ELEV_390}
    else: note("390: export3d_390.ELEV = %s differs from the measured floor-to-floor; ELEV_390 = %s used" % ({k: round(v, 2) for k, v in e3.ELEV.items()}, ELEV_390))
    M = dict(house="390", name="390 Forest Ave", short="390-Forest", north=(1.0, 0.0), levels=[], stairs=[],
             frame="390 plan frame (A / E / M sheets, build390's building frame): +x = NORTH, +y = WEST, feet. The 3D tour (walk3d/data_390.json) is "
                   "turned 90 deg from it: tour u = y, v = 31 - x (so x = 31 - v, y = u).")
    names = {3: ("Lower flat (Apt A)", "lower"), 4: ("Middle flat (Apt B)", "middle"), 5: ("Upper flat (Apt C)", "upper"), 6: ("Attic (Apt C)", "attic")}
    for lv in data["levels"]:
        fl = int(lv["id"]); h = float(lv["h"]); L = b.LV[fl]; attic = fl == 6
        rooms = []
        for r in L["rooms"]:
            c = parse_ftin(r["ceil"])
            g = unary_union([bpoly(q) for q in r["rects"]])
            nm = " ".join(r["name"].split())
            rooms.append(dict(no=r["no"], name="Pipe chase" if nm == "CHASE" else nm, poly=g, ceil=c if c else h, ceil_src="plan label" if c else "not labelled: level height",
                              kind=r["kind"]))
        top = None if attic else max([h] + [r["ceil"] for r in rooms])
        shell = X.poly(lv["shell"])
        G, _ = sx.regularize(de.P390[str(fl)], de.T390(fl))
        clr = unary_union([box(*q) for q in L["rescan"]["clear"]]) if L.get("rescan") else None
        cands = [dict(shape=b.wshape(r), status="New", name="New wall") for r in L["new"]]
        cands += [dict(shape=b.wshape(r), status="Existing", name="Existing wall (not in the phone scan: verify)") for r in L["fix"]]
        if L.get("rescan"): cands += [dict(shape=b.wshape(r), status="Existing", name="Existing wall (3D scan)") for r in L["rescan"]["walls"]]
        for w in G["walls"]:
            if len(w["pts"]) < 4: continue
            g = Polygon(w["pts"]).buffer(0)
            if clr is not None: g = g.difference(clr)
            if not g.is_empty: cands.append(dict(shape=g, status="Existing", name="Existing wall"))
        cands += [dict(shape=box(*r), status="New", name="Infill (old opening closed)") for r in e3.SPEC[fl]["fill"]]
        cands += chase_walls(lv, X)
        bnd = bands(lv, X, top)
        walls = split_walls(bnd, cands, "New", shell.exterior, "390", collapse=attic)
        rem = b.removed_shape(fl)
        demo = []
        for p in polys(rem):
            dd = wall_dir(p); a_, b_, t_ = axis_of(p, dd)
            demo.append(dict(poly=p, z0=0.0, z1=top or h, status="Demolish", name="Existing wall to remove", d=dd, a=a_, b=b_, t=t_, ext=False))
        c = L.get("chimney") or (b.CHIMNEY if fl != 3 else (16.4, 6.4, 18.3, 9.4))
        chim = [dict(poly=bpoly(c), name="Old chimney (remove; the pipe chase takes its place)", z0=0.0, z1=top or h)]
        ptags = []
        for dd in L["doors"]: ptags.append(("door", dd[0], dd[1], float(dd[2]), float(dd[3]), float(dd[4]), dd[7] if len(dd) > 7 else "", dd[8] if len(dd) > 8 else ""))
        for bf in L["bifolds"]: ptags.append(("bifold", bf[0], bf[1], float(bf[2]), float(bf[3]), float(bf[4]), bf[6] if len(bf) > 6 else "", bf[7] if len(bf) > 7 else ""))
        used = set()
        def tags(rec):
            A, B = rec["A"], rec["B"]; hz = abs(B[1] - A[1]) < abs(B[0] - A[0])
            w_ = (A[1] + B[1]) / 2 if hz else (A[0] + B[0]) / 2; lo_, hi_ = (min(A[0], B[0]), max(A[0], B[0])) if hz else (min(A[1], B[1]), max(A[1], B[1]))
            best = None
            for i, (k_, no, ax_, w2, a0, a1, size, desc) in enumerate(ptags):
                if i in used or (ax_ == "h") != hz or abs(w2 - w_) > .5: continue
                ov = min(hi_, a1) - max(lo_, a0)
                if ov > .3 and (best is None or ov > best[0]): best = (ov, i)
            if best is None: return None
            used.add(best[1]); t = ptags[best[1]]; return t[1], t[7], t[6]
        doors = door_records(lv, X, walls, tags)
        wins = window_records(lv, X, walls)
        if attic: ceil = lambda x, y: float(attic_scan.ceil_at(x, y))
        else: ceil = ceil_at_fn(rooms, h)
        fx = fixture_records(lv, X, h, "390")
        furn = furniture_records(lv, X)
        devs = devices_390(fl, ceil)
        ceilings = [] if attic else [dict(poly=r["poly"], z=r["ceil"], name=f"Ceiling {r['no']} {r['name']}", room=r["no"]) for r in rooms if r["name"] != "Pipe chase"]
        quads = [[(*X.p(q[0], q[1]), float(q[2])) for q in qd] for qd in lv.get("ceil_quads", [])]
        beams, cols = [], []
        for (x0, y0, x1, y1, lab) in L.get("beams", []):
            pb = LineString([(x0, y0), (x1, y1)]).buffer(.14, cap_style=2)
            zc = min([r["ceil"] for r in rooms if r["poly"].intersects(pb)] or [h])
            beams.append(dict(poly=pb, z0=zc, z1=zc + 9.25 / 12, tag="BM-" + str(fl), name="New beam over (A-103: " + " ".join(lab.split()).lower() + ")",
                              props=dict(Tag="BM-" + str(fl), Note=" ".join(lab.split()), Sizing="preliminary: the engineer sizes it"), d=wall_dir(pb)))
        for (px, py) in L.get("posts", []):
            cols.append(dict(poly=box(px - .2, py - .2, px + .2, py + .2), z0=0.0, z1=top or h, tag="post", name="New post (A-103)"))
        holes = [box(*r) for r in e3.STAIRS[fl]["holes"]]
        slab = dict(poly=shell, holes=holes, t=FLOOR_T, name="Floor (framed)")
        dstairs = []
        for s in lv.get("stairs", []):
            bb = X.box(s["box"]); dvec = X.v(*SIDE_V[s["dir"]])
            dstairs.append(dict(box=bb, d=dvec, up=bool(s.get("up")), label=s.get("label", ""), landing=False))
        for s in lv.get("landings", []):
            dstairs.append(dict(box=X.box(s["box"]), d=(0, 0), up=False, label="", landing=True))
        M["levels"].append(dict(key=fl, id=str(fl), name=names[fl][0], file=names[fl][1], elev=elev[fl], h=h, top=top or h, walls=walls, demo=demo, chim=chim,
                                doors=doors, windows=wins, fixtures=fx, furniture=furn, rooms=rooms, devices=devs, ceilings=ceilings, beams=beams, columns=cols,
                                slab=slab, dstairs=dstairs, shell=shell, ceil_quads=quads, attic=attic))
    # stairs (building frame = plan frame), re-levelled from export3d_390.ELEV to the elevations used here
    E0 = e3.ELEV
    def zmap(z):
        ks = sorted(E0)
        for lo, hi in zip(ks[:-1], ks[1:]):
            if E0[lo] - .01 <= z <= E0[hi] + .01:
                return elev[lo] + (z - E0[lo]) * (elev[hi] - elev[lo]) / (E0[hi] - E0[lo])
        return z - E0[ks[0]] + elev[ks[0]]
    for sw in e3.STAIRWAYS:
        fl_ = [dict(box=f_[0], dir=f_[1], z0=zmap(f_[2]), z1=zmap(f_[3]), risers=int(f_[4]), opts=f_[5] if len(f_) > 5 else {}) for f_ in sw["flights"]]
        la = [dict(box=l_[0], z=zmap(l_[1])) for l_ in sw["landings"]]
        M["stairs"].append(dict(name=sw["name"], lo=sw["lo"], hi=sw["hi"], flights=fl_, landings=la))
    M["elev_note"] = "390 floor-to-floor MEASURED: lower -> middle 9.35 ft, middle -> upper 9.80 ft, upper -> attic 9.36 ft"
    return M


# ------------------------------------------------------------------------------------------------ IFC4 writer
class IFC:
    """A thin IFC4 writer on ifcopenshell: feet, every product placed in its storey's frame with its geometry in plan coordinates."""

    def __init__(self, M, part=""):
        import ifcopenshell
        import ifcopenshell.guid
        self.M = M; self.ns = uuid.uuid5(uuid.NAMESPACE_URL, "bim-export/" + M["house"] + part); self.G = ifcopenshell.guid
        f = self.f = ifcopenshell.file(schema="IFC4")
        c = f.create_entity
        self.c = c
        self.o3 = c("IfcCartesianPoint", (0.0, 0.0, 0.0))
        self.zx = (c("IfcDirection", (0.0, 0.0, 1.0)), c("IfcDirection", (1.0, 0.0, 0.0)))
        self.wcs = c("IfcAxis2Placement3D", self.o3, None, None)
        nx, ny = M["north"]
        self.ctx = c("IfcGeometricRepresentationContext", None, "Model", 3, 1.0e-5, self.wcs, c("IfcDirection", (float(nx), float(ny))))
        self.body = c("IfcGeometricRepresentationSubContext", "Body", "Model", None, None, None, None, self.ctx, None, "MODEL_VIEW", None)
        self.axis = c("IfcGeometricRepresentationSubContext", "Axis", "Model", None, None, None, None, self.ctx, None, "GRAPH_VIEW", None)
        metre = c("IfcSIUnit", None, "LENGTHUNIT", None, "METRE")
        foot = c("IfcConversionBasedUnit", c("IfcDimensionalExponents", 1, 0, 0, 0, 0, 0, 0), "LENGTHUNIT", "FOOT",
                 c("IfcMeasureWithUnit", f.create_entity("IfcLengthMeasure", 0.3048), metre))
        m2 = c("IfcSIUnit", None, "AREAUNIT", None, "SQUARE_METRE")
        sqft = c("IfcConversionBasedUnit", c("IfcDimensionalExponents", 2, 0, 0, 0, 0, 0, 0), "AREAUNIT", "SQUARE FOOT",
                 c("IfcMeasureWithUnit", f.create_entity("IfcAreaMeasure", 0.09290304), m2))
        m3 = c("IfcSIUnit", None, "VOLUMEUNIT", None, "CUBIC_METRE")
        cuft = c("IfcConversionBasedUnit", c("IfcDimensionalExponents", 3, 0, 0, 0, 0, 0, 0), "VOLUMEUNIT", "CUBIC FOOT",
                 c("IfcMeasureWithUnit", f.create_entity("IfcVolumeMeasure", 0.028316846592), m3))
        rad = c("IfcSIUnit", None, "PLANEANGLEUNIT", None, "RADIAN")
        units = c("IfcUnitAssignment", [foot, sqft, cuft, rad])
        self.project = c("IfcProject", self.guid("project"), None, M["name"] + (" - " + part if part else ""), "Proposed layout after the gut: walls with their renovation status, doors, windows, "
                         "rooms, fixtures, equipment and devices. Feet.", None, None, "Design", [self.ctx], units)
        self.site_pl = c("IfcLocalPlacement", None, self.wcs)
        self.site = c("IfcSite", self.guid("site"), None, "Site", None, None, self.site_pl, None, None, "ELEMENT", None, None, None, None, None)
        self.bldg_pl = c("IfcLocalPlacement", self.site_pl, self.wcs)
        self.bldg = c("IfcBuilding", self.guid("building"), None, M["name"], None, None, self.bldg_pl, None, None, "ELEMENT", None, None, None)
        self.rel_agg(self.project, [self.site], "project"); self.rel_agg(self.site, [self.bldg], "site")
        self.storeys = {}; self.contained = {}; self.psets = {}; self.layers = {}; self.n = 0
        self.groups = {}

    def guid(self, key):
        return self.G.compress(uuid.uuid5(self.ns, key).hex)

    def gid(self, prefix="e"):
        self.n += 1; return self.guid(f"{prefix}/{self.n}")

    def rel_agg(self, whole, parts, key):
        self.c("IfcRelAggregates", self.guid("agg/" + key), None, None, None, whole, parts)

    def storey(self, L):
        pl = self.c("IfcLocalPlacement", self.bldg_pl, self.c("IfcAxis2Placement3D", self.c("IfcCartesianPoint", (0.0, 0.0, float(L["elev"]))), None, None))
        s = self.c("IfcBuildingStorey", self.guid("storey/" + L["id"]), None, L["name"], f"Floor at {ftin(L['elev'])} ({L['elev']:+.2f} ft)", None, pl, None, None,
                   "ELEMENT", float(L["elev"]))
        self.storeys[L["id"]] = (s, pl); self.contained[L["id"]] = []
        return s

    # geometry
    def p2(self, p): return self.c("IfcCartesianPoint", (rnd(p[0]), rnd(p[1])))
    def p3(self, p): return self.c("IfcCartesianPoint", (rnd(p[0]), rnd(p[1]), rnd(p[2])))
    def d3(self, v): return self.c("IfcDirection", tuple(float(t) for t in v))

    def curve(self, ring):
        pts = [self.p2(p) for p in list(ring)[:-1]] if tuple(ring[0]) == tuple(ring[-1]) else [self.p2(p) for p in ring]
        return self.c("IfcPolyline", pts + [pts[0]])

    def profile(self, g, name=None):
        g = shapely.geometry.polygon.orient(g, 1.0)
        outer = self.curve(list(g.exterior.coords))
        if g.interiors: return self.c("IfcArbitraryProfileDefWithVoids", "AREA", name, outer, [self.curve(list(r.coords)) for r in g.interiors])
        return self.c("IfcArbitraryClosedProfileDef", "AREA", name, outer)

    def extrude(self, g, z0, z1):
        """Plan polygon g (storey coordinates) from z0 to z1 above the storey's floor -> extruded solids (one per part)."""
        out = []
        for p in polys(g):
            if p.area < 1e-4 or z1 - z0 < 1e-3: continue
            pos = self.c("IfcAxis2Placement3D", self.p3((0, 0, z0)), None, None)
            out.append(self.c("IfcExtrudedAreaSolid", self.profile(p), pos, self.zx[0], rnd(z1 - z0)))
        return out

    def shape(self, items, rtype="SweptSolid", axis_pts=None, layer=None):
        reps = []
        if axis_pts:
            pl = self.c("IfcPolyline", [self.p2(p) if len(p) == 2 else self.p3(p) for p in axis_pts])
            reps.append(self.c("IfcShapeRepresentation", self.axis, "Axis", "Curve2D" if len(axis_pts[0]) == 2 else "Curve3D", [pl]))
        if items:
            r = self.c("IfcShapeRepresentation", self.body, "Body", rtype, items); reps.append(r)
            if layer: self.layers.setdefault(layer, []).append(r)
        return self.c("IfcProductDefinitionShape", None, None, reps) if reps else None

    def place(self, sid, rel=None):
        return self.c("IfcLocalPlacement", rel or self.storeys[sid][1], self.c("IfcAxis2Placement3D", self.o3, None, None))

    def product(self, cls, sid, name, items, contain=True, axis_pts=None, layer=None, rtype="SweptSolid", desc=None, placement=None, **attrs):
        e = self.c(cls, GlobalId=self.gid(cls), Name=name, Description=desc, ObjectPlacement=placement or self.place(sid),
                   Representation=self.shape(items, rtype, axis_pts, layer), **attrs)
        if contain: self.contained[sid].append(e)
        return e

    def pset(self, objs, name, props):
        """One property set shared by every object that has exactly these values."""
        key = (name, tuple(sorted((k, repr(v)) for k, v in props.items())))
        self.psets.setdefault(key, (name, props, []))[2].extend(objs if isinstance(objs, list) else [objs])

    def value(self, v):
        f = self.f
        if isinstance(v, tuple): return f.create_entity(v[0], v[1])
        if isinstance(v, bool): return f.create_entity("IfcBoolean", v)
        if isinstance(v, int): return f.create_entity("IfcInteger", v)
        if isinstance(v, float): return f.create_entity("IfcReal", rnd(v, 4))
        s = str(v)
        return f.create_entity("IfcLabel", s) if len(s) <= 255 else f.create_entity("IfcText", s)

    def finish(self):
        c = self.c
        for (name, _k), (nm, props, objs) in [(k, v) for k, v in self.psets.items()]:
            if not objs: continue
            pr = []
            for k, v in props.items():
                if v is None or v == "": continue
                if isinstance(v, list): pr.append(c("IfcPropertyListValue", k, None, [self.value(x) for x in v], None))
                elif k == "Status" and nm.startswith("Pset_"): pr.append(c("IfcPropertyEnumeratedValue", k, None, [self.value(v)], None))
                else: pr.append(c("IfcPropertySingleValue", k, None, self.value(v), None))
            if not pr: continue
            ps = c("IfcPropertySet", self.gid("pset"), None, nm, None, pr)
            c("IfcRelDefinesByProperties", self.gid("rdp"), None, None, None, objs, ps)
        for sid, (s, _pl) in self.storeys.items():
            if self.contained[sid]: c("IfcRelContainedInSpatialStructure", self.guid("contain/" + sid), None, None, None, self.contained[sid], s)
        for nm, reps in self.layers.items():
            c("IfcPresentationLayerAssignment", nm, LAYER_DESC.get(nm), reps, None)
        for nm, (desc, objs) in self.groups.items():
            g = c("IfcGroup", self.guid("group/" + nm), None, nm, desc, None)
            c("IfcRelAssignsToGroup", self.guid("groupr/" + nm), None, None, None, objs, None, g)


LAYER_DESC = {"WALL-EXIST": "existing walls that stay", "WALL-NEW": "new walls", "WALL-DEMO": "existing walls to remove", "DOOR": "doors", "WINDOW": "windows",
              "FIXTURE": "plumbing fixtures", "CABINET": "kitchen cabinets and counters", "EQUIP": "appliances and equipment", "FURNITURE": "furniture: for scale only",
              "ROOM": "rooms (spaces)", "DEVICE-ELEC": "lights, receptacles, switches, data, alarms, thermostats", "DEVICE-HVAC": "registers, grilles, exhaust",
              "STAIR": "stairs, landings, rails", "BEAM": "beams and posts", "SLAB": "floors", "CEILING": "ceilings", "OPENING": "openings"}
PHASE = {"Existing": ("Existing", None), "New": ("New Construction", None), "Demolish": ("Existing", "New Construction")}
WLAYER = {"Existing": "WALL-EXIST", "New": "WALL-NEW", "Demolish": "WALL-DEMO"}


def status_psets(w, objs, status, cls_common=None, extra=None, common=None):
    """Renovation status three ways: the project's own pset, IFC4's Pset_<X>Common.Status, and BIMCraft's phases (Phase Created / Phase Demolished)."""
    w.pset(objs, "Renovation", dict(Status=status, **(extra or {})))
    if cls_common: w.pset(objs, cls_common, dict(Status={"Existing": "EXISTING", "New": "NEW", "Demolish": "DEMOLISH"}[status], **(common or {})))
    pc, pd = PHASE[status]
    w.pset(objs, "BIMCraft_Phasing", {"Phase Created": ("IfcText", pc), "Phase Demolished": ("IfcText", pd) if pd else None})


def box_items(w, poly, z0, z1):
    return w.extrude(poly, z0, z1)


def write_ifc(M, path, demo=False):
    """demo=False: the model without what comes out; demo=True: only what comes out (walls to remove, old chimneys), same storeys."""
    w = IFC(M, "demolition" if demo else ""); counts = {}
    c = w.c
    w.pset([w.project], "BIMCraft_Phasing", {"Phases": [("IfcText", "Existing"), ("IfcText", "New Construction")]})
    w.pset([w.bldg], "Project_Notes", dict(Units="feet (IfcConversionBasedUnit FOOT = 0.3048 m)", Frame=M["frame"],
                                           Source="export_bim.py from the layout models, the 3D tour data and the E / M sets",
                                           Accuracy="walls from phone / 3D scans, about 2 to 6 in.; verify on site"))
    furn_all = []
    for L in M["levels"]: resolve_hosts(L)
    storeys = [w.storey(L) for L in M["levels"]]
    w.rel_agg(w.bldg, storeys, "building")
    for L in M["levels"]:
        sid = L["id"]; cnt = counts.setdefault(L["name"], {})
        bump = lambda k, n=1: cnt.__setitem__(k, cnt.get(k, 0) + n)
        # walls
        if demo:
            for x in L["demo"]:
                items = w.extrude(x["poly"], x["z0"], x["z1"])
                if not items: continue
                e = w.product("IfcWall", sid, x["name"], items, axis_pts=[x["a"], x["b"]], layer="WALL-DEMO", desc="Demolish (dashed on the plans)")
                status_psets(w, [e], "Demolish", "Pset_WallCommon"); bump("IfcWall (Demolish)")
            for x in L["chim"]:
                e = w.product("IfcBuildingElementProxy", sid, x["name"], w.extrude(x["poly"], x["z0"], x["z1"]), layer="WALL-DEMO", PredefinedType="USERDEFINED",
                              ObjectType="CHIMNEY")
                status_psets(w, [e], "Demolish"); bump("chimney (Demolish)")
            continue
        wall_e = {}
        for i, x in enumerate(L["walls"]):
            if x.get("dead"): continue
            items = w.extrude(x["poly"], x["z0"], x["z1"])
            if not items: continue
            nm = f"{x['name']} {ftin(x['t'])}"
            e = w.product("IfcWall", sid, nm, items, axis_pts=[x["a"], x["b"]], layer=WLAYER[x["status"]], PredefinedType="SOLIDWALL" if x["status"] != "New" or "chase" not in x["name"].lower() else "PARTITIONING",
                          desc=f"{x['status']}; {ftin(x['t'])} thick, {ftin(x['z1'] - x['z0'])} high")
            wall_e[i] = e
            status_psets(w, [e], x["status"], "Pset_WallCommon", common=dict(IsExternal=bool(x["ext"])))
            bump(f"IfcWall ({x['status']})")
        # doors
        for j, x in enumerate(L["doors"]):
            host = wall_e.get(x["host"])
            if host is None: continue
            op = w.product("IfcOpeningElement", sid, f"Opening for door {x['tag']}".strip(), w.extrude(x["opening"], 0.0, x["height"]), contain=False, layer="OPENING",
                           PredefinedType="OPENING")
            c("IfcRelVoidsElement", w.gid("void"), None, None, None, host, op)
            d = unit((x["L"][0] - x["H"][0], x["L"][1] - x["H"][1])); s = x["s"]
            # the door's own frame: origin mid-opening, local +y the side the leaf swings to (IFC's hand is read against it), +x = y turned clockwise
            O = ((x["A"][0] + x["B"][0]) / 2, (x["A"][1] + x["B"][1]) / 2)
            sv = unit(s) if math.hypot(*s) > .1 else (-d[1], d[0])
            xl = (sv[1], -sv[0])
            dpl = c("IfcLocalPlacement", w.storeys[sid][1], c("IfcAxis2Placement3D", w.p3((O[0], O[1], 0.0)), w.zx[0], w.d3((xl[0], xl[1], 0.0))))
            loc = lambda g: shapely.affinity.affine_transform(g, [xl[0], xl[1], sv[0], sv[1], -(O[0] * xl[0] + O[1] * xl[1]), -(O[0] * sv[0] + O[1] * sv[1])])
            leaf = rect_poly(O, d, x["width"] - .05, .146, -.073)
            items = w.extrude(loc(leaf), 0.0, x["height"])
            if x["kind"] == "barn" and x.get("panel"):
                items = w.extrude(loc(bpoly(x["panel"])), 0.0, x["height"] + .1)
            hloc = loc(Point(x["H"])); assert abs(hloc.y) < .5, "hinge off the door line"
            if x["kind"] == "bifold":
                optype = "DOUBLE_DOOR_FOLDING" if x["width"] > 3.2 else "FOLDING_TO_LEFT"
            elif x["kind"] == "barn":
                optype = "SLIDING_TO_LEFT" if x.get("slide") == "lo" else "SLIDING_TO_RIGHT"
            else:
                # IFC: the hinges on the left as seen looking the way the door swings
                optype = "SINGLE_SWING_LEFT" if hloc.x < 0 else "SINGLE_SWING_RIGHT"          # hinge at local -x: on the left looking along +y
            kindname = {"entry": "Entrance door", "door": "Door", "bifold": "Bifold closet door", "barn": "Barn door (sliding)"}[x["kind"]]
            nm = f"{kindname} {ftin(x['width'])} x {ftin(x['height'])}"
            e = w.product("IfcDoor", sid, nm, items, layer="DOOR", placement=dpl, Tag=x["tag"] or None, OverallHeight=rnd(x["height"]), OverallWidth=rnd(x["width"]),
                          PredefinedType="DOOR", OperationType=optype, desc=x.get("desc") or None)
            c("IfcRelFillsElement", w.gid("fill"), None, None, None, op, e)
            status_psets(w, [e], x["status"], "Pset_DoorCommon")
            w.pset([e], "Project_Door", dict(Tag=x["tag"], Size=x.get("size", ""), Note=x.get("desc", ""), Hinge=f"({rnd(x['H'][0], 3)}, {rnd(x['H'][1], 3)})",
                                            SwingsToward=f"({rnd(s[0], 3)}, {rnd(s[1], 3)})"))
            bump("IfcDoor")
        for x in L["windows"]:
            host = wall_e.get(x["host"])
            if host is None: continue
            op = w.product("IfcOpeningElement", sid, "Opening for window", w.extrude(x["opening"], x["z0"], x["z1"]), contain=False, layer="OPENING", PredefinedType="OPENING")
            c("IfcRelVoidsElement", w.gid("void"), None, None, None, host, op)
            d = unit((x["B"][0] - x["A"][0], x["B"][1] - x["A"][1]))
            g = rect_poly(((x["A"][0] + x["B"][0]) / 2, (x["A"][1] + x["B"][1]) / 2), d, x["width"], .15, -.075)
            e = w.product("IfcWindow", sid, f"Window {ftin(x['width'])} x {ftin(x['height'])}", w.extrude(g, x["z0"], x["z1"]), layer="WINDOW",
                          OverallHeight=rnd(x["height"]), OverallWidth=rnd(x["width"]), PredefinedType="WINDOW", PartitioningType="SINGLE_PANEL",
                          desc=f"existing; sill {ftin(x['z0'])}, head {ftin(x['z1'])} (heights ASSUMED unless noted)")
            c("IfcRelFillsElement", w.gid("fill"), None, None, None, op, e)
            status_psets(w, [e], x["status"], "Pset_WindowCommon")
            w.pset([e], "Project_Window", dict(SillHeight=("IfcLengthMeasure", rnd(x["z0"])), HeadHeight=("IfcLengthMeasure", rnd(x["z1"])),
                                              HeightsSource="assumed (the scans give widths only)"))
            bump("IfcWindow")
        # floor slab and ceilings
        sl = L["slab"]; g = sl["poly"]
        for hh in sl["holes"]: g = g.difference(hh)
        e = w.product("IfcSlab", sid, sl["name"], w.extrude(g, -sl["t"], 0.0), layer="SLAB", PredefinedType="FLOOR",
                      desc=f"top at the storey's floor; {ftin(sl['t'])} thick (ASSUMED)")
        status_psets(w, [e], "Existing", "Pset_SlabCommon"); bump("IfcSlab")
        for x in L["ceilings"]:
            e = w.product("IfcCovering", sid, x["name"] + f" at {ftin(x['z'])}", w.extrude(x["poly"], x["z"], x["z"] + CEIL_T), layer="CEILING", PredefinedType="CEILING")
            status_psets(w, [e], "New"); w.pset([e], "Project_Ceiling", dict(Room=x["room"], CeilingHeight=("IfcLengthMeasure", rnd(x["z"]))))
            bump("IfcCovering (ceiling)")
        if L["ceil_quads"]:
            coords, faces = [], []
            for q in L["ceil_quads"]:
                b0 = len(coords); coords += [list(p) for p in q] + [[p[0], p[1], p[2] + CEIL_T] for p in q]
                for t in ((0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)):
                    faces.append([b0 + 1 + i for i in t])
            pl = c("IfcCartesianPointList3D", [[rnd(v) for v in p] for p in coords])
            fs = c("IfcTriangulatedFaceSet", pl, None, None, faces, None)
            e = w.product("IfcCovering", sid, "Attic ceiling: flat and 12-in-12 slopes, dormers (from the 3D scan)", [fs], rtype="Tessellation", layer="CEILING",
                          PredefinedType="CEILING", desc="fitted to the scan's headroom by attic_scan.py: verify")
            status_psets(w, [e], "New"); bump("IfcCovering (attic ceiling)")
        # rooms
        sps = []
        for r in L["rooms"]:
            e = w.product("IfcSpace", sid, r["no"], w.extrude(r["poly"], 0.0, r["ceil"]), contain=False, layer="ROOM", LongName=r["name"],
                          CompositionType="ELEMENT", PredefinedType="INTERNAL", desc=f"{round(r['poly'].area)} sf; ceiling {ftin(r['ceil'])} ({r['ceil_src']})")
            sps.append(e)
            w.pset([e], "Pset_SpaceCommon", dict(Reference=r["no"]))
            w.pset([e], "Project_Room", dict(Number=r["no"], Name=r["name"], CeilingHeight=("IfcLengthMeasure", rnd(r["ceil"])), CeilingSource=r["ceil_src"],
                                            Area=("IfcAreaMeasure", rnd(r["poly"].area, 2)), Kind=r.get("kind", "")))
        if sps: w.rel_agg(w.storeys[sid][0], sps, "spaces/" + sid); bump("IfcSpace", len(sps))
        # fixtures, equipment
        for x in L["fixtures"]:
            attrs = dict(PredefinedType=x["ptype"])
            if x["ptype"] == "USERDEFINED": attrs["ObjectType"] = x.get("otype", "CABINET")
            e = w.product(x["cls"], sid, x["name"], w.extrude(x["poly"], x["z0"], x["z1"]), layer=x["layer"], Tag=x["tag"] or None, **attrs)
            status_psets(w, [e], "New")
            pr = {k: v for k, v in x["props"].items() if v not in (None, "")}
            pr.update(Width=("IfcLengthMeasure", rnd(x["poly"].bounds[2] - x["poly"].bounds[0])), Depth=("IfcLengthMeasure", rnd(x["poly"].bounds[3] - x["poly"].bounds[1])),
                      Height=("IfcLengthMeasure", rnd(x["z1"] - x["z0"])))
            if x["tag"]: pr["Tag"] = x["tag"]
            w.pset([e], "Project_Equipment", {k: (v if isinstance(v, tuple) else (rnd(v) if isinstance(v, float) else v)) for k, v in pr.items()})
            bump(x["cls"])
        for x in L["furniture"]:
            attrs = dict(PredefinedType=x["ptype"])
            if x["ptype"] == "USERDEFINED": attrs["ObjectType"] = x["name"].upper()
            g = Point(x["poly"].centroid).buffer((x["poly"].bounds[2] - x["poly"].bounds[0]) / 2, 16) if x.get("round") else x["poly"]
            e = w.product("IfcFurniture", sid, x["name"] + (" (for scale only)" if x["forscale"] else ""), w.extrude(g, x["z0"], x["z1"]), layer="FURNITURE", **attrs)
            if x["forscale"]: furn_all.append(e); w.pset([e], "Project_Furniture", dict(ForScaleOnly=True))
            else: status_psets(w, [e], "New")
            bump("IfcFurniture (for scale)" if x["forscale"] else "IfcFurniture (built-in)")
        # devices
        for x in L["devices"]:
            p, n = x["p"], x["n"]
            if x["layer"] == "DEVICE-HVAC" and x.get("w"):
                if abs(n[0]) + abs(n[1]) > .1:                        # on a wall: the grille's face
                    d = unit((-n[1], n[0])); g = rect_poly(p, d, x["w"], .08, 0.0)
                    z0, z1 = x["z"] - x["hgt"] / 2, x["z"] + x["hgt"] / 2
                else:                                                 # floor / ceiling
                    d = (1.0, 0.0) if x.get("ax") in ("x", None) else (0.0, 1.0)
                    g = rect_poly(p, d, x["w"], x["hgt"], -x["hgt"] / 2); z0, z1 = (x["z"] - .04, x["z"]) if x["z"] > 1 else (0.0, .04)
            elif abs(n[0]) + abs(n[1]) > .1 and x["cls"] not in ("IfcLightFixture",) or x["k"] in ("M", "EX", "WL"):
                nn = unit(n) if abs(n[0]) + abs(n[1]) > .1 else (0.0, 1.0)
                d = (-nn[1], nn[0]); sz = {"M": 2.0, "WL": 1.0, "EX": .6}.get(x["k"], .25)
                g = rect_poly(p, d, sz, .1, 0.0); hgt = {"M": 2.5, "WL": .8, "EX": .8, "T": .4}.get(x["k"], .38)
                z0, z1 = x["z"] - hgt / 2, x["z"] + hgt / 2
            else:                                                     # ceiling device
                sz = {"R4": .4, "FL": .9, "F": .9, "SD": .45, "SC": .45}.get(x["k"], .55)
                g = box(p[0] - sz / 2, p[1] - sz / 2, p[0] + sz / 2, p[1] + sz / 2); z0, z1 = x["z"] - .08, x["z"]
            nm = x["name"] + (f" {x['tag']}" if x["tag"] else "")
            e = w.product(x["cls"], sid, nm, w.extrude(g, z0, z1), layer=x["layer"], Tag=x["tag"] or None, PredefinedType=x["ptype"])
            pr = dict(x["props"]); pr["MountingHeight"] = ("IfcLengthMeasure", rnd(x["z"], 3))
            w.pset([e], "Project_Device", {k: (rnd(v, 3) if isinstance(v, float) else v) for k, v in pr.items()})
            status_psets(w, [e], "New")
            bump(x["cls"] + (" " + x["ptype"].lower() if x["cls"] in ("IfcOutlet", "IfcAirTerminal") else ""))
        # beams, posts
        for x in L["beams"]:
            a, b_, t = axis_of(x["poly"], x["d"])
            e = w.product("IfcBeam", sid, x["name"], w.extrude(x["poly"], x["z0"], x["z1"]), axis_pts=[(a[0], a[1], x["z0"]), (b_[0], b_[1], x["z0"])], layer="BEAM",
                          Tag=x["tag"], PredefinedType="BEAM")
            status_psets(w, [e], "New"); w.pset([e], "Project_Structure", x["props"]); bump("IfcBeam")
        for x in L["columns"]:
            e = w.product("IfcColumn", sid, x["name"], w.extrude(x["poly"], x["z0"], x["z1"]), layer="BEAM", Tag=x["tag"], PredefinedType="COLUMN")
            status_psets(w, [e], "New"); bump("IfcColumn")
    # stairs (390)
    sid_of = {L["key"]: L["id"] for L in M["levels"]}; el = {L["key"]: L["elev"] for L in M["levels"]}
    for k, sw in enumerate([] if demo else M["stairs"]):
        sid = sid_of[sw["lo"]]; base = el[sw["lo"]]; parts = []
        stair = w.product("IfcStair", sid, sw["name"], [], PredefinedType="HALF_TURN_STAIR" if len(sw["flights"]) == 2 else "STRAIGHT_RUN_STAIR")
        stair.Representation = None
        for i, f_ in enumerate(sw["flights"]):
            x0, y0, x1, y1 = f_["box"]; dv = SIDE_V[f_["dir"]]; n = f_["risers"]; r = (f_["z1"] - f_["z0"]) / n
            if dv[0]: L_, W_ = x1 - x0, y1 - y0; start = (x0 if dv[0] > 0 else x1, (y0 + y1) / 2)
            else: L_, W_ = y1 - y0, x1 - x0; start = ((x0 + x1) / 2, y0 if dv[1] > 0 else y1)
            g_ = L_ / max(n - 1, 1)
            pts = [(0.0, 0.0)]
            for j in range(1, n):
                pts += [((j - 1) * g_, j * r), (j * g_, j * r)]
            D_ = r + .5                                               # the soffit: parallel to the nosing line, 6 in. under the treads' back corners
            xs = (D_ - r) * g_ / r
            pts += [(L_, n * r - D_), (min(xs, L_ * .5), 0.0)]
            prof = c("IfcArbitraryClosedProfileDef", "AREA", None, c("IfcPolyline", [w.p2(p) for p in pts] + [w.p2(pts[0])]))
            nvec = (dv[1], -dv[0], 0.0)                               # d x up: the extrusion across the flight
            org = (start[0] - nvec[0] * W_ / 2, start[1] - nvec[1] * W_ / 2, f_["z0"] - base)
            pos = c("IfcAxis2Placement3D", w.p3(org), w.d3(nvec), w.d3((dv[0], dv[1], 0.0)))
            solid = c("IfcExtrudedAreaSolid", prof, pos, w.zx[0], rnd(W_))
            fe = w.product("IfcStairFlight", sid, f"{sw['name']}: flight {i + 1}", [solid], contain=False, layer="STAIR", NumberOfRisers=n, NumberOfTreads=n - 1,
                           RiserHeight=rnd(r), TreadLength=rnd(g_), PredefinedType="STRAIGHT")
            parts.append(fe); status_psets(w, [fe], "Existing")
            if f_["opts"].get("rail"):
                side = (-dv[1], dv[0]) if f_["opts"]["rail"] == "left" else (dv[1], -dv[0])
                s0 = (start[0] + side[0] * (W_ / 2 - .25), start[1] + side[1] * (W_ / 2 - .25))
                P0 = (s0[0], s0[1], f_["z0"] - base + r + 34 / 12); P1 = (s0[0] + dv[0] * L_, s0[1] + dv[1] * L_, f_["z0"] - base + n * r - r + 34 / 12 + r)
                ln = math.dist(P0, P1); ax = [(P1[i] - P0[i]) / ln for i in range(3)]
                pos = c("IfcAxis2Placement3D", w.p3(P0), w.d3(ax), w.d3((side[0], side[1], 0.0)))
                bar = c("IfcExtrudedAreaSolid", c("IfcRectangleProfileDef", "AREA", None, None, .125, .125), pos, w.zx[0], rnd(ln))
                re_ = w.product("IfcRailing", sid, f"{sw['name']}: handrail, flight {i + 1}", [bar], contain=False, axis_pts=[P0, P1], layer="STAIR", PredefinedType="HANDRAIL")
                parts.append(re_); status_psets(w, [re_], "New")
        for i, l_ in enumerate(sw["landings"]):
            le = w.product("IfcSlab", sid, f"{sw['name']}: landing {i + 1}", w.extrude(box(*l_["box"]), l_["z"] - base - .5, l_["z"] - base), contain=False, layer="STAIR",
                           PredefinedType="LANDING")
            parts.append(le); status_psets(w, [le], "Existing")
        w.rel_agg(stair, parts, f"stair/{k}")
        status_psets(w, [stair], "Existing")
        counts.setdefault(M["levels"][[L["key"] for L in M["levels"]].index(sw["lo"])]["name"], {}).setdefault("IfcStair", 0)
        counts[M["levels"][[L["key"] for L in M["levels"]].index(sw["lo"])]["name"]]["IfcStair"] += 1
    if furn_all: w.groups["Furniture (for scale only)"] = ("improvised furniture from the 3D tour, to judge space: hide or delete it", furn_all)
    w.finish()
    try:
        hd = w.f.header
        hd.file_name.name = os.path.basename(path); hd.file_name.author = ("",); hd.file_name.organization = ("",)
        hd.file_name.originating_system = "export_bim.py (ifcopenshell)"; hd.file_name.time_stamp = "2026-12-22T00:00:00"
        hd.file_description.description = ("ViewDefinition [DesignTransferView]",)
    except Exception as ex:
        note(f"IFC header not set: {ex}")
    w.f.write(path)
    return counts


# ------------------------------------------------------------------------------------------------ DXF plans
DXF_LAYERS = [("WALL-EXIST", 8, "CONTINUOUS"), ("WALL-NEW", 1, "CONTINUOUS"), ("WALL-DEMO", 30, "DASHED"), ("DOOR", 7, "CONTINUOUS"), ("WINDOW", 4, "CONTINUOUS"),
              ("FIXTURE", 5, "CONTINUOUS"), ("CABINET", 3, "CONTINUOUS"), ("EQUIP", 6, "CONTINUOUS"), ("FURNITURE", 9, "CONTINUOUS"), ("ROOM-TEXT", 7, "CONTINUOUS"),
              ("DEVICE-ELEC", 211, "CONTINUOUS"), ("DEVICE-HVAC", 94, "CONTINUOUS"), ("STAIR", 7, "CONTINUOUS"), ("BEAM", 34, "DASHED"), ("NOTE", 7, "CONTINUOUS")]


def write_dxf(M, L, path):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 2                                       # feet
    doc.header["$MEASUREMENT"] = 0
    doc.header["$LUNITS"] = 2
    doc.header["$LTSCALE"] = 1.0
    for nm, col, lt in DXF_LAYERS:
        doc.layers.add(nm, color=col, linetype=lt)
    msp = doc.modelspace()
    def pl(pts, layer, closed=True, lt=None):
        a = {"layer": layer}
        if lt: a["linetype"] = lt
        return msp.add_lwpolyline([(rnd(x, 4), rnd(y, 4)) for x, y in pts], close=closed, dxfattribs=a)
    def poly(g, layer, lt=None):
        for p in polys(g):
            pl(list(p.exterior.coords)[:-1], layer, lt=lt)
            for r in p.interiors: pl(list(r.coords)[:-1], layer, lt=lt)
    def text(s, p, hgt, layer, rot=0.0, align="MIDDLE_CENTER"):
        from ezdxf.enums import TextEntityAlignment
        t = msp.add_text(s, height=hgt, rotation=rot, dxfattribs={"layer": layer, "style": "OpenSans"})
        t.set_placement((rnd(p[0], 3), rnd(p[1], 3)), align=getattr(TextEntityAlignment, align))
    def rect(b, layer, lt=None):
        x0, y0, x1, y1 = b; pl([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, lt=lt)
    # walls, cut at their doors and windows
    cuts = {}
    for x in L["doors"] + L["windows"]: cuts.setdefault(x["host"], []).append(x["opening"])
    for i, x in enumerate(L["walls"]):
        if x.get("dead"): continue
        g = x["poly"]
        if i in cuts: g = g.difference(unary_union(cuts[i]).buffer(-.03).buffer(.03))
        poly(g, WLAYER[x["status"]])
    for x in L["demo"]: poly(x["poly"], "WALL-DEMO")
    for x in L["chim"]: poly(x["poly"], "WALL-DEMO"); c_ = x["poly"].centroid; text("OLD CHIMNEY: REMOVE", (c_.x, c_.y), .25, "WALL-DEMO")
    # doors
    for x in L["doors"]:
        H, Lt, s, wd = x["H"], x["L"], x["s"], x["width"]
        if x["kind"] == "bifold":
            d = unit((Lt[0] - H[0], Lt[1] - H[1])); n4 = 4
            pts = [(H[0] + d[0] * wd * i / n4 + (s[0] if any(s) else -d[1]) * (.35 if i % 2 else 0), H[1] + d[1] * wd * i / n4 + (s[1] if any(s) else d[0]) * (.35 if i % 2 else 0))
                   for i in range(n4 + 1)]
            pl(pts, "DOOR", closed=False)
        elif x["kind"] == "barn" and x.get("panel"):
            rect(x["panel"], "DOOR"); msp.add_line(x["A"], x["B"], dxfattribs={"layer": "DOOR", "linetype": "DASHED"})
        else:
            tip = (H[0] + s[0] * wd, H[1] + s[1] * wd)
            msp.add_line((rnd(H[0], 4), rnd(H[1], 4)), (rnd(tip[0], 4), rnd(tip[1], 4)), dxfattribs={"layer": "DOOR"})
            a0 = math.degrees(math.atan2(s[1], s[0])); a1 = math.degrees(math.atan2(Lt[1] - H[1], Lt[0] - H[0]))
            lo, hi = (a0, a1) if (a1 - a0) % 360 <= 180 else (a1, a0)
            msp.add_arc((rnd(H[0], 4), rnd(H[1], 4)), wd, lo, hi, dxfattribs={"layer": "DOOR"})
        if x["tag"]:
            m = ((x["A"][0] + x["B"][0]) / 2, (x["A"][1] + x["B"][1]) / 2)
            text(x["tag"], (m[0] - (s[0] if any(s) else 0) * .6, m[1] - (s[1] if any(s) else 0) * .6), .22, "DOOR")
    for x in L["windows"]:
        poly(x["opening"].buffer(-.06, join_style=2), "WINDOW")
        msp.add_line(x["A"], x["B"], dxfattribs={"layer": "WINDOW"})
    # fixtures, cabinets, equipment
    for x in L["fixtures"]:
        b = x["poly"].bounds; lay = x["layer"]; c_ = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); sym = x["sym"]
        if sym == "upper": rect(b, lay, lt="HIDDEN"); continue
        if sym == "panel":
            rect(b, lay)
            if x.get("clear"): rect(x["clear"], lay, lt="DASHED")
            text(x["tag"], (c_[0], c_[1]), .2, lay); continue
        rect(b, lay)
        if sym == "tub": rect((b[0] + .2, b[1] + .2, b[2] - .2, b[3] - .2), lay)
        elif sym == "wc":
            back = x.get("back") or ({"x+": "x-", "x-": "x+", "y+": "y-", "y-": "y+"}.get(x.get("face")) if x.get("face") else None) or "y-"
            v = SIDE_V[back]; long_ = (b[2] - b[0]) if v[0] else (b[3] - b[1]); wide = (b[3] - b[1]) if v[0] else (b[2] - b[0])
            ctr = (c_[0] - v[0] * (long_ / 2 - .9), c_[1] - v[1] * (long_ / 2 - .9))
            ratio = .62 / .8
            msp.add_ellipse(ctr, major_axis=(v[0] * .8, v[1] * .8), ratio=min(1.0, (wide * .4) / .8 if wide < 1.6 else ratio), dxfattribs={"layer": lay})
        elif sym == "van":
            for sp in x.get("sinks", []): msp.add_ellipse(sp, major_axis=(.6, 0) if (b[2] - b[0]) >= (b[3] - b[1]) else (0, .6), ratio=.7, dxfattribs={"layer": lay})
        elif sym == "sink": rect((b[0] + .25, b[1] + .25, b[2] - .25, b[3] - .25), lay)
        elif sym == "range":
            for dx in (-.5, .5):
                for dy in (-.45, .45): msp.add_circle((c_[0] + dx, c_[1] + dy), .3, dxfattribs={"layer": lay})
        elif sym == "wh": msp.add_circle(c_, min(b[2] - b[0], b[3] - b[1]) / 2 - .05, dxfattribs={"layer": lay})
        elif sym == "fd": msp.add_circle(c_, .2, dxfattribs={"layer": lay})
        lab = {"ref": "REF", "dw": "DW", "uw": x.get("label", ""), "wd": "W/D", "ah": x["tag"] or "AH", "wh": x["tag"] or "WH", "dh": (x["tag"] or "DH") + " (hung)",
               "fd": x["tag"] or "FD"}.get(sym)
        if lab: text(lab, c_, .2, lay)
    for x in L["furniture"]:
        if x.get("round"):
            b = x["poly"].bounds; msp.add_circle(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), (b[2] - b[0]) / 2, dxfattribs={"layer": "FURNITURE"})
        else: poly(x["poly"], "FURNITURE")
    # rooms
    for r in L["rooms"]:
        g = r["poly"]; p = g.representative_point() if not g.centroid.within(g) else g.centroid
        b = g.bounds; small = r.get("kind") in ("closet",) or g.area < 25
        size = f"{ftin(b[2] - b[0])} x {ftin(b[3] - b[1])}" if abs(g.area - (b[2] - b[0]) * (b[3] - b[1])) < .5 else f"{round(g.area)} sf"
        hh = .2 if small else .35
        text(r["name"].upper(), (p.x, p.y + hh * 1.4), hh, "ROOM-TEXT")
        text(f"{r['no']}  {size}", (p.x, p.y), hh * .7, "ROOM-TEXT")
        text(f"clg {ftin(r['ceil'])}", (p.x, p.y - hh * 1.1), hh * .65, "ROOM-TEXT")
    # devices
    for x in L["devices"]:
        p, n, k = x["p"], x["n"], x["k"]; lay = x["layer"]
        if lay == "DEVICE-HVAC":
            if x.get("w") and abs(n[0]) + abs(n[1]) > .1:
                d = unit((-n[1], n[0])); poly(rect_poly(p, d, x["w"], .25, 0.0), lay)
            elif x.get("w"):
                d = (1.0, 0.0) if x.get("ax") in ("x", None) else (0.0, 1.0); poly(rect_poly(p, d, x["w"], x["hgt"], -x["hgt"] / 2), lay)
            else: msp.add_circle(p, .3, dxfattribs={"layer": lay})
            cfm = x["props"].get("CFM"); lab = (x["tag"] or "") + (f" {int(round(cfm))} cfm" if cfm else "")
            text(lab.strip(), (p[0] + n[0] * .55, p[1] + n[1] * .55 - (0 if any(n) else .5)), .16, lay)
            continue
        if x["cls"] == "IfcLightFixture" and k not in ("M", "EX", "WL"):
            if k in ("FL", "F"): rect((p[0] - .45, p[1] - .45, p[0] + .45, p[1] + .45), lay); msp.add_circle(p, .3, dxfattribs={"layer": lay})
            else: msp.add_circle(p, .2 if k == "R4" else .27, dxfattribs={"layer": lay})
            if k != "R6": text(k, (p[0], p[1] - .45), .13, lay)
            continue
        nn = unit(n) if abs(n[0]) + abs(n[1]) > .1 else (0.0, 0.0)
        q = (p[0] + nn[0] * .3, p[1] + nn[1] * .3)
        if x["cls"] == "IfcOutlet":
            msp.add_circle(q, .17, dxfattribs={"layer": lay})
            lab = {"G": "GFCI", "WP": "WP", "D": x["props"].get("Label", "D"), "Q": x["props"].get("Label", "240V"), "DATA": "\u25b3", "NET": "NET"}.get(k, "")
            if k in ("DATA", "NET"): lab = "D" if k == "DATA" else "NET"
            if lab: text(lab, (q[0] + nn[0] * .38, q[1] + nn[1] * .38), .12, lay)
        elif k == "S":
            g_ = x["props"].get("Gang", 1); text("S" + (str(g_) if g_ and g_ > 1 else ""), q, .2, lay)
        elif k in ("SD", "SC"): msp.add_circle(p, .25, dxfattribs={"layer": lay}); text("SD", p, .13, lay)
        else:
            lab = {"T": "T", "DB": "CH", "BTN": "BTN", "J": "J", "M": "MIR", "EX": "EX", "WL": "WL"}.get(k, k)
            rect((q[0] - .15, q[1] - .15, q[0] + .15, q[1] + .15), lay); text(lab, (q[0] + nn[0] * .4, q[1] + nn[1] * .4), .12, lay)
    # stairs (as the plans draw them on this level)
    for s in L["dstairs"]:
        b = s["box"]; rect(b, "STAIR")
        if s["landing"]: continue
        d = s["d"]; L_ = (b[2] - b[0]) if d[0] else (b[3] - b[1]); nst = max(1, int(round(L_ / .8)))
        for i in range(1, nst):
            if d[0]: x_ = b[0] + (b[2] - b[0]) * i / nst; msp.add_line((x_, b[1]), (x_, b[3]), dxfattribs={"layer": "STAIR"})
            else: y_ = b[1] + (b[3] - b[1]) * i / nst; msp.add_line((b[0], y_), (b[2], y_), dxfattribs={"layer": "STAIR"})
        c_ = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); a = (c_[0] - d[0] * L_ * .4, c_[1] - d[1] * L_ * .4); e = (c_[0] + d[0] * L_ * .4, c_[1] + d[1] * L_ * .4)
        msp.add_line(a, e, dxfattribs={"layer": "STAIR"})
        nrm = (-d[1], d[0]); msp.add_lwpolyline([(e[0] - d[0] * .35 + nrm[0] * .2, e[1] - d[1] * .35 + nrm[1] * .2), e, (e[0] - d[0] * .35 - nrm[0] * .2, e[1] - d[1] * .35 - nrm[1] * .2)],
                                                dxfattribs={"layer": "STAIR"})
        text(("UP" if s["up"] else "DN"), (a[0] + nrm[0] * .3, a[1] + nrm[1] * .3), .2, "STAIR")
    # beams and posts
    for x in L["beams"]:
        a, b_, t = axis_of(x["poly"], x["d"]); nrm = (-x["d"][1], x["d"][0])
        for sgn in (-1, 1):
            msp.add_line((a[0] + nrm[0] * t / 2 * sgn, a[1] + nrm[1] * t / 2 * sgn), (b_[0] + nrm[0] * t / 2 * sgn, b_[1] + nrm[1] * t / 2 * sgn), dxfattribs={"layer": "BEAM"})
        m = ((a[0] + b_[0]) / 2, (a[1] + b_[1]) / 2); text(x["tag"] + " BEAM OVER", (m[0] + nrm[0] * .45, m[1] + nrm[1] * .45), .2, "BEAM",
                                                          rot=math.degrees(math.atan2(x["d"][1], x["d"][0])))
    for x in L["columns"]: poly(x["poly"], "BEAM")
    # title note (outside the plan)
    b = L["shell"].bounds
    text(f"{M['name']} - {L['name']} - plan frame, feet ({'+x west, +y south' if M['house'] == '441' else '+x north, +y west'}) - floor at {L['elev']:+.2f} ft",
         (b[0], b[1] - 2.0), .35, "NOTE", align="MIDDLE_LEFT")
    doc.saveas(path)


# ------------------------------------------------------------------------------------------------ main
def run(house):
    import ezdxf  # noqa: F401  (fail early)
    M = model_441() if house == "441" else model_390()
    d = os.path.join(OUT, house); os.makedirs(os.path.join(d, "dxf"), exist_ok=True)
    ifc_path = os.path.join(d, ("441-Baird" if house == "441" else "390-Forest") + ".ifc")
    counts = write_ifc(M, ifc_path)
    demo_path = ifc_path[:-4] + "_demolition.ifc"
    dcounts = write_ifc(M, demo_path, demo=True)
    for k, v in dcounts.items(): counts.setdefault(k, {}).update({f"demolition file: {a}": b for a, b in v.items()})
    dx = []
    for L in M["levels"]:
        p = os.path.join(d, "dxf", f"{house}_{L['file']}.dxf"); write_dxf(M, L, p); dx.append(p)
    print(f"wrote {os.path.relpath(ifc_path, ROOT)} ({os.path.getsize(ifc_path) / 1e6:.2f} MB)")
    print(f"wrote {os.path.relpath(demo_path, ROOT)} ({os.path.getsize(demo_path) / 1e3:.0f} kB)")
    for p in dx: print(f"wrote {os.path.relpath(p, ROOT)} ({os.path.getsize(p) / 1e3:.0f} kB)")
    for k, v in counts.items(): print(f"  {k}: " + ", ".join(f"{a} {b}" for a, b in sorted(v.items())))
    json.dump(dict(house=house, levels={L["name"]: dict(elevation_ft=L["elev"], wall_top_ft=round(L["top"], 2)) for L in M["levels"]}, counts=counts, notes=NOTES),
              open(os.path.join(d, "summary.json"), "w"), indent=1)
    return M, counts


if __name__ == "__main__":
    which = sys.argv[1:] or ["441", "390"]
    for h in which:
        NOTES.clear(); run(h)
