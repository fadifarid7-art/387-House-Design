"""390 Forest Ave builder set: electrical, drawn in the look of a Revit set. Sheets E-001 (notes, legend), E-002 / E-003 (calculations, from
b390_eq), E-004 (service), E-005 to E-007 (panel schedules in Revit's branch-panel layout, with wire and AFCI / GFCI columns), E-008 (feeders,
equipment connections, internet), E-101 to E-104 lighting and E-111 to E-114 power plans (Revit-standard symbols; circuits wired with home runs),
E-201 (heat pump circuits).

The house is gutted: every panel, circuit, box, device and fixture is new. Devices are placed from the plan model in build390.py:
general receptacles by the 6 ft rule along each unbroken wall (NEC 210.52(A)), counter receptacles by the 2 ft rule (210.52(C)),
lights from the lumen-method layout in b390_eq.py, switches at the latch side of each room's door.
"""
import math
import os
import sys
from functools import lru_cache

import numpy as np
import shapely
from matplotlib.patches import Circle, FancyArrowPatch, Polygon as MPoly, Rectangle, Wedge
from matplotlib.patheffects import withStroke
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build390 as b  # noqa: E402
import b390_eq as q  # noqa: E402
from common import INK, GREY  # noqa: E402
table = q.rtable                                     # Revit-style schedule tables

PW, LT, LS, HV, FD = "#111111", "#111111", "#111111", "#111111", "#111111"          # Revit-style: black line work on a grey background
HALO = [withStroke(linewidth=1.4, foreground="white")]
FLAT_OF = {3: "A", 4: "B", 5: "C", 6: "C"}


def _check_mech():
    """q.AC (the electrical inputs) must match the mechanical design (b390_mq: heat pump, air handler, strips)."""
    import b390_mq as mq
    for k in "ABC":
        S = mq.system(k); a = q.AC[k]
        want = dict(ton=S["tons"], mca=S["hp"]["mca"], mocp=S["hp"]["mop"], kw=S["kw"], ah=S["ah"]["model"], ah_mca=S["ah"]["mca"], ah_mop=S["ah"]["mop"], hp=S["hp"]["model"])
        bad = {x: (a[x], v) for x, v in want.items() if a[x] != v}
        if bad: print(f"PROBLEM: b390_eq.AC[{k}] does not match the mechanical design: {bad}")


def _mains(sep=", ", last=" and "):
    """The three meter-main / panel-main sizes in words, from the load calculation (b390_eq.MAIN): "150 A each", or "125, 125 and 150 A"."""
    v = [q.MAIN[k] for k in "ABC"]
    return f"{v[0]} A each" if len(set(v)) == 1 else f"{v[0]}{sep}{v[1]}{last}{v[2]} A"


def _feeders(fmt):
    """Flats grouped by main size, e.g. [("A, B and C", 150)]; fmt(flats, amps) -> text per group, joined with '; '."""
    g = {}
    for k in "ABC": g.setdefault(q.MAIN[k], []).append(k)
    say = lambda ks: ks[0] if len(ks) == 1 else ", ".join(ks[:-1]) + " and " + ks[-1]
    return "; ".join(fmt(say(ks), a) for a, ks in sorted(g.items()))
VIEW = {3: ((-3.5, 36.1), (-5.2, 30.0)), 4: ((-3.5, 36.1), (-3.0, 30.0)), 5: ((-3.5, 36.1), (-3.0, 30.0)), 6: ((-3.5, 36.1), (-0.5, 32.5))}


def flat_of(fl, r):
    return "C" if (fl == 4 and r["no"] == "213") else FLAT_OF[fl]


# ---------------------------------------------------------------------------------------------- geometry helpers
@lru_cache(None)
def solid(fl):
    L = b.LV[fl]
    return unary_union([b.geom(fl)["walls"]] + [b.wshape(r) for r in L["new"] + L["fix"]])


def door_swings(fl):
    """Each swinging door's quarter-circle swing, as a polygon."""
    out = []
    for d in b.LV[fl]["doors"]:
        _t, axis, w, a0, a1, hinge, swing = d[:7]; r = a1 - a0; ah = a0 if hinge == "lo" else a1; dirn = 1 if hinge == "lo" else -1
        pts = [(ah, w)] + [(ah + dirn * r * math.cos(t), w + swing * r * math.sin(t)) for t in np.linspace(0, math.pi / 2, 10)]
        out.append(Polygon([(p_[0], p_[1]) if axis == "h" else (p_[1], p_[0]) for p_ in pts]).buffer(0))
    return out


def wall_ok(fl, x, y, n, half=.3):
    """True if the wall face runs on at least `half` ft each side of (x, y): a box there sits on solid wall, not on its end or a corner."""
    tx, ty = -n[1], n[0]; W_ = solid(fl)
    return all(W_.distance(Point(x + tx * s_ * half - n[0] * .1, y + ty * s_ * half - n[1] * .1)) < .03 for s_ in (-1, 1)) and \
        not gaps(fl).contains(Point(x, y))


def settle(fl, p, n, half=.3, avoid=(), gap=.8, reach=1.0):
    """Slide a wall box along its wall, at most `reach` ft, until it sits on solid wall, `gap` ft or more from the boxes in avoid."""
    clear = lambda q_: all(math.dist(q_, a_) >= gap for a_ in avoid)
    if wall_ok(fl, *p, n, half) and clear(p): return p
    tx, ty = -n[1], n[0]
    for d_ in sorted({.1, -.1, .2, -.2, .3, -.3, .4, -.4, .55, -.55, .7, -.7, .8, -.8, 1.0, -1.0, 1.25, -1.25, 1.5, -1.5, 1.8, -1.8}, key=abs):
        if abs(d_) > reach: continue
        q_ = (p[0] + tx * d_, p[1] + ty * d_)
        if wall_ok(fl, *q_, n, half) and not bad_spot(fl, *q_) and clear(q_): return q_
    return p


def _door_boxes(fl, m=0.3):
    L = b.LV[fl]; out = []
    for d in L["doors"] + L["bifolds"]:
        w, a0, a1 = d[2:5]; out.append((a0 - m, w - .6, a1 + m, w + .6) if d[1] == "h" else (w - .6, a0 - m, w + .6, a1 + m))
    for o in b.geom(fl)["doors"]:
        if len(o["pts"]) >= 4:
            (x0, y0), (x1, y1) = np.min(o["pts"], 0), np.max(o["pts"], 0)
            if max(x1 - x0, y1 - y0) > 1.2:
                out.append((x0 - m, y0 - .5, x1 + m, y1 + .5) if x1 - x0 > y1 - y0 else (x0 - .5, y0 - m, x1 + .5, y1 + m))
    for f in L["fx"]:
        if f[0] == "panel":
            x0, y0, x1, y1 = f[1:5]; out.append((min(x0, x1) - 1.0, min(y0, y1) - 1.0, max(x0, x1) + 1.0, max(y0, y1) + 1.0))
    for c in L.get("cut", []):
        out.append((c[0] - .2, c[1] - .2, c[2] + .2, c[3] + .2))
    out += [tuple(c) for c in L.get("nodev", [])]               # wall faces that take no box at all (a post or a chase: build390 "nodev")
    return out


@lru_cache(None)
def gaps(fl):
    """Door, closet and wall openings (new and existing) plus the panels: no receptacle or switch lands in them."""
    return unary_union([box(*q_) for q_ in _door_boxes(fl)])


@lru_cache(None)
def fxboxes(fl):
    return unary_union([box(*f[1:5]).buffer(.12) for f in b.LV[fl]["fx"] if len(f) >= 5 and not isinstance(f[3], str) and f[0] not in ("xequip", "panel")])


def snap(fl, x, y):
    """Nearest wall face to a point inside a room: (point on the face, unit normal back into the room)."""
    p = nearest_points(solid(fl).boundary, Point(x, y))[0]; dx, dy = x - p.x, y - p.y
    return (p.x, p.y), ((1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1))


def wall_runs(fl, r):
    """Unbroken wall space of a room (NEC 210.52(A)(2): measured around corners, broken by doors, openings and fixed cabinets).
    Runs of samples (x, y, nx, ny) every 0.1 ft, n pointing into the room."""
    U = unary_union([box(*q_) for q_ in r["rects"]]).buffer(.12, join_style=2).buffer(-.12, join_style=2)
    Sh = q.shape_of(fl, r["no"]); ext = Sh.exterior if Sh.geom_type == "Polygon" else max(Sh.geoms, key=lambda g: g.area).exterior
    cs = list(ext.coords)
    if any(math.hypot(x1 - x0, y1 - y0) > 1.0 and min(abs(x1 - x0), abs(y1 - y0)) > .35 * math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(cs[:-1], cs[1:])):
        U = Polygon(cs).buffer(0)                                   # angled walls (a bay): walk the real outline
    S, G, F = solid(fl), gaps(fl), fxboxes(fl); allruns = []
    for P in (U.geoms if hasattr(U, "geoms") else [U]):
        P = orient(P, 1.0); c = list(P.exterior.coords); runs, cur, first = [], [], None
        for (x0, y0), (x1, y1) in zip(c[:-1], c[1:]):
            d = math.hypot(x1 - x0, y1 - y0)
            if d < 1e-6: continue
            ux, uy = (x1 - x0) / d, (y1 - y0) / d; nx, ny = -uy, ux
            for t in np.arange(.05, d, .1):
                x, y = x0 + ux * t, y0 + uy * t
                ok = S.distance(Point(x - nx * .2, y - ny * .2)) < .3 and not G.contains(Point(x, y)) and not F.contains(Point(x + nx * .25, y + ny * .25))
                first = ok if first is None else first
                if ok: cur.append((x, y, nx, ny))
                elif cur: runs.append(cur); cur = []
        if cur:
            if first and runs: runs[0] = cur + runs[0]
            else: runs.append(cur)
        allruns += runs
    return allruns


def place(run, spacing):
    """Receptacles along one run so no point is more than spacing/2 from one; kept 0.6 ft or more off corners."""
    n = len(run); k = max(1, math.ceil(n * .1 / spacing)); out = []
    for i in range(k):
        j = int((i + .5) * n / k)
        for s in (0, 7, -7, 14, -14, 21, -21):
            qq = j + s
            if 0 <= qq < n and all(run[min(max(qq + e, 0), n - 1)][2:] == run[qq][2:] for e in (-6, 6)):
                j = qq; break
        out.append(run[j])
    return out


def back(box_, rect):
    """Which side of a room rectangle a cabinet or appliance backs onto: (wall coordinate, normal into the room, axis along the wall)."""
    x0, y0, x1, y1 = box_; X0, Y0, X1, Y1 = rect
    c = [(abs(x0 - X0), (x0, (1, 0), 1)), (abs(X1 - x1), (x1, (-1, 0), 1)), (abs(y0 - Y0), (y0, (0, 1), 0)), (abs(Y1 - y1), (y1, (0, -1), 0))]
    return min(c, key=lambda t: t[0])[1]


def room_of(fl, x, y):
    return min(b.LV[fl]["rooms"], key=lambda r: min(box(*q_).distance(Point(x, y)) for q_ in r["rects"]))


def ext_face(fl, x=None, y=None, side="y-"):
    """Outside face of the exterior wall crossing the vertical line x (side y-, east) or horizontal line y (side x+, north / x-, south)."""
    S = solid(fl)
    if side == "y-":
        g = S.intersection(LineString([(x, -6), (x, 10)])); return min(p[1] for p in (g.geoms if hasattr(g, "geoms") else [g]) for p in p.coords)
    g = S.intersection(LineString([(-6, y), (40, y)])); pts = [p[0] for p in (g.geoms if hasattr(g, "geoms") else [g]) for p in p.coords]
    return max(pts) if side == "x+" else min(pts)


FEEDER_UP = (17.7, 8.25)          # lower flat: where feeders B and C leave the ceiling and go up, inside the old chimney chase's footprint
AC_LS = (0, (7, 1.6, 1.2, 1.6, 1.2, 1.6))   # heat pump circuit route: dash-dot-dot (the beams and ceiling-slope lines of the floor plans are dash-dot)


# ---------------------------------------------------------------------------------------------- design data per level
# Switches: room -> ("door", tag) for the latch side of that door, inside the room it opens into; or a point inside the room near the wall
# wanted (snapped to the nearest wall face). Extra gangs: "EX" exterior light, "KT" kitchen lights, "LD" laundry lights.
SW = {3: {"101": [("door", "100", ("EX",))], "102": [((16.75, 16.5), ())], "107": [((15.9, 15.95), ()), ((23.95, 12.4), ())],
          "103": [("door", "107", ())], "104": [("door", "102", ())], "106": [("door", "101", ())], "108": [("door", "106", ())], "105": [("door", "103", ())]},
      4: {"201": [("door", "200", ("EX",))], "202": [((20.1, 17.9), ())], "207": [((10.6, 13.2), ())], "210": [((19.1, 17.3), ())], "209": [((17.5, 14.6), ())],
          "208": [((16.59, 9.35), ())], "203": [((15.6, 22.2), ())], "204": [("door", "201", ())], "205": [("door", "205", ())], "206": [("door", "202", ())],
          "213": [("door", "208", ("EX",))]},
      5: {"301": [((11.3, 16.8), ("KT",))], "306": [((16.95, 19.0), ("ST",)), ((23.4, 14.2), ())], "312": [((23.5, 20.6), ())],
          "303": [("door", "305", ())], "304": [("door", "301", ())], "305": [("door", "306", ())], "307": [((20.6, 14.05), ())]},
      6: {"401": [("door", "404", ())], "402": [("door", "403", ())], "403": [("door", "401", ())], "404": [("door", "402", ())], "405": [((17.3, 17.9), ())]}}
THREE_WAY = {(3, "107"), (4, "207"), (4, "210"), (5, "306"), (4, "213"), (5, "312"), (6, "405")}
GROUP = {(4, "210"): (4, "207"), (5, "302"): (5, "301")}          # (the upper flat's laundry 308 is now in kitchen 302: owner, 11 Dec 2026)          # lights switched from another room's switch
EXT = {3: [("100", "EX"), ("100", "WP")], 4: [("200", "EX"), ("200", "WP"), ("208", "EX"), ("208", "WP")]}
# Door 200 has only about 3 in. of wall past its latch before the bay's angled wall (photo, 3D scan): its outside light goes on the hinge side,
# this far (ft) past the jamb, and its doorbell button just round the corner on the angled wall's outside face (point, outward normal).
EXT_HINGE = {(4, "200", "EX"): .45}
PB_AT = {(4, "200"): ((34.56, 9.88), (.572, .82))}
SMOKE = {3: [("SC", "103"), ("SC", "104"), ("SC", "107")], 4: [("SC", "203"), ("SC", "204"), ("SC", "207"), ("SC", "210"), ("SC", "213")],
         5: [("SC", "303"), ("SC", "304"), ("SC", "306")], 6: [("SC", "401"), ("SC", "402"), ("SC", "405")]}          # smoke + CO everywhere
# Each bedroom's alarm just inside its entrance door (owner, 11 Dec 2026): 1-1/2 to 2-1/2 ft in, 1-1/2 ft or more from a light, 3 ft or more from the
# room's supply register and from a bath door (IRC R314.3.3); the hall alarms already sit between the bedroom doors.
SMOKE_AT = {(3, "103"): (11.0, 11.0), (3, "104"): (22.6, 14.9), (4, "203"): (14.25, 20.0), (4, "204"): (8.0, 10.1),
            (5, "303"): (21.3, 12.0), (5, "304"): (26.1, 16.3), (6, "401"): (14.5, 16.2), (6, "402"): (23.0, 16.6)}
DATA = {3: ["101", "103", "104"], 4: ["201", "203", "204"], 5: ["301", "303", "304"], 6: ["401", "402"]}
SPACING = {"bed": 10.0, "living": 10.0}


def dev(k, x, y, n=(0, 1), flat="A", ckt="", **kw):
    d = dict(k=k, x=x, y=y, n=n, flat=flat, ckt=ckt); d.update(kw); return d


def bad_spot(fl, x, y):
    """True if a switch at (x, y) would sit inside a door's swing or behind an open door (within 10 in. past the hinge, swing side)."""
    for dr in b.LV[fl]["doors"]:
        tag, axis, w, a0, a1, hinge, swing = dr[:7]; r = a1 - a0
        ah, dirn = (a0, 1) if hinge == "lo" else (a1, -1)
        along, across = (x, y) if axis == "h" else (y, x)
        s = (along - ah) * dirn; t = (across - w) * swing
        if t < -.05 or t > r + .1: continue
        hp = (ah + dirn * .1, w + swing * .3) if axis == "h" else (w + swing * .3, ah + dirn * .1)      # just off the hinge, on the swing side
        if LineString([hp, (x, y)]).intersects(solid(fl).buffer(-.05)): continue          # the other side of a wall from the door
        if (s >= -.05 and s <= r + .2 and math.hypot(s, t) <= r + .2) or -(r + .5) <= s < -.05: return True
    return beside_tall(fl, x, y)


def beside_tall(fl, x, y):
    """True if (x, y) is beside a stacked washer / dryer, a fridge, a range, an air handler or a water heater in the same room (not behind a wall)."""
    W_ = solid(fl).buffer(-.05)
    for f in b.LV[fl]["fx"]:
        if f[0] not in q.TALL: continue
        if len(f) >= 5 and all(isinstance(v, (int, float)) for v in f[1:5]): g = box(*f[1:5]); near = g.buffer(.45).contains(Point(x, y))
        elif len(f) == 3: g = Point(f[1], f[2]).buffer(.9); near = math.dist((x, y), f[1:3]) < 1.35
        else: continue
        if near and not LineString(nearest_points(g, Point(x, y))).intersects(W_): return True
    return False


def clear_spot(fl, no, x, y):
    """The wall spot of room no nearest to (x, y) that is clear of every door swing and the space behind every open door."""
    r = next(r_ for r_ in b.LV[fl]["rooms"] if r_["no"] == no)
    S = q.shape_of(fl, no)
    cand = [(px, py, (nx, ny)) for run in wall_runs(fl, r) for px, py, nx, ny in run[3:-3]
            if not bad_spot(fl, px, py) and S.contains(Point(px + nx * .3, py + ny * .3))]          # on the room's own face
    if not cand: return snap(fl, x, y)
    px, py, n = min(cand, key=lambda c_: math.dist((c_[0], c_[1]), (x, y)))
    return (px, py), n


def snap_in(fl, no, x, y):
    """Nearest point on room no's own wall face, with the normal pointing into that room (never the far face of the wall)."""
    S = q.shape_of(fl, no); p = nearest_points(S.boundary, Point(x, y))[0]; W_ = solid(fl)
    best = None
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        inn = S.contains(Point(p.x + d[0] * .25, p.y + d[1] * .25)); wall = W_.distance(Point(p.x - d[0] * .12, p.y - d[1] * .12)) < .15
        sc = (2 if inn else 0) + (1 if wall else 0)
        if best is None or sc > best[0]: best = (sc, d)
    return (p.x, p.y), best[1]


def face_normal(fl, x, y, n):
    """The wall face's own normal at (x, y) when that face is angled (a bay), on the same side as n; else n unchanged."""
    B = solid(fl).boundary; segs = getattr(B, "geoms", [B]); best = None
    for ln in segs:
        c = list(ln.coords)
        for (x0, y0), (x1, y1) in zip(c[:-1], c[1:]):
            d_ = LineString([(x0, y0), (x1, y1)]).distance(Point(x, y))
            if best is None or d_ < best[0]: best = (d_, x0, y0, x1, y1)
    if best is None or best[0] > .05: return n
    _d, x0, y0, x1, y1 = best; L_ = math.hypot(x1 - x0, y1 - y0)
    if L_ < .3: return n
    ux, uy = (x1 - x0) / L_, (y1 - y0) / L_
    if min(abs(ux), abs(uy)) < .1: return n
    nx, ny = -uy, ux
    if nx * n[0] + ny * n[1] < 0: nx, ny = -nx, -ny
    return (round(nx, 4), round(ny, 4))


def door_switch(fl, tag, no=None):
    """Switch for a door: on the latch side, on the room's own wall; if that spot is in a swing, behind a door or beside tall equipment
    (or there is no wall), the nearest clear spot on the room's walls."""
    d = next(d for d in b.LV[fl]["doors"] if d[0] == tag); _t, axis, w, a0, a1, hinge, swing = d[:7]
    lat, away = (a1, 1) if hinge == "lo" else (a0, -1)
    sn = (lambda x_, y_: snap_in(fl, no, x_, y_)) if no else (lambda x_, y_: snap(fl, x_, y_))
    openings = unary_union([box(*((d_[3] - .05, d_[2] - .6, d_[4] + .05, d_[2] + .6) if d_[1] == "h" else (d_[2] - .6, d_[3] - .05, d_[2] + .6, d_[4] + .05)))
                            for d_ in b.LV[fl]["doors"] + b.LV[fl]["bifolds"]])          # the plan's doors and closet openings
    for off in (.5, .8):
        along = lat + away * off; x, y = ((along, w + swing * .55) if axis == "h" else (w + swing * .55, along))
        (px, py), n = sn(x, y)
        if not openings.contains(Point(px + n[0] * .1, py + n[1] * .1)) and math.dist((px, py), (x, y)) < 1.0 and not bad_spot(fl, px, py):
            return (px, py), n
    if no is not None: return clear_spot(fl, no, *((lat, w) if axis == "h" else (w, lat)))
    return snap(fl, x, y)


def counter_runs(fl, r):
    """Kitchen counter runs: [(wall coordinate, normal, axis, s0, s1, sink centre or None)] from the base cabinets, dishwasher and sink base."""
    rect = r["rects"][0]; boxes = [f for f in b.LV[fl]["fx"] if f[0] in ("base", "dw", "sinkbase") and box(*f[1:5]).intersects(box(*rect))]
    groups = {}
    for f in boxes:
        w, n, ax_ = back(f[1:5], rect); key = (round(w, 1), n)
        groups.setdefault(key, []).append(f)
    runs = []
    for (w, n), fs in groups.items():
        ax_ = 1 if n[0] else 0
        iv = sorted((f[1 + ax_], f[3 + ax_], f) for f in fs); cur = None
        for s0, s1, f in iv:
            if cur and s0 <= cur[1] + .05: cur = [cur[0], max(cur[1], s1), cur[2] + [f]]
            else:
                if cur: runs.append((w, n, ax_, cur[0], cur[1], cur[2]))
                cur = [s0, s1, [f]]
        if cur: runs.append((w, n, ax_, cur[0], cur[1], cur[2]))
    out = []
    for w, n, ax_, s0, s1, fs in runs:
        sink = next(((f[1 + ax_] + f[3 + ax_]) / 2 for f in fs if f[0] == "sinkbase"), None)
        out.append((w, n, ax_, s0, s1, sink, fs))
    return out


def level_devices(fl):
    """Everything electrical drawn on one level: devices, switch groups (switch -> lights), smoke alarms, data outlets."""
    L = b.LV[fl]; D = []; legs = []
    rooms = {r["no"]: r for r in L["rooms"]}
    # -------------------------------------------------- ceiling lights (lumen-method layout) and bath fan / mirror
    lights = {}
    for r in q.lit_rooms(fl):
        fa = flat_of(fl, r); items, credit = q.layout(fl, r); lights[r["no"]] = []
        for t, x, y in items:
            d = dev("F" if t == "FL" else t, x, y, flat=fa, ckt=lt_key(fl, r), room=r["no"]); D.append(d); lights[r["no"]].append(d)
            if t == "WL":                                              # wall light (a stair well: 213, 312): its wall face, normal, tag and height
                w_ = q.wall_light(fl, r["no"], x, y); d.update(n=w_["n"], z=w_["z"], tag=w_["tag"], lm=q.FIXT["WL"][1], watts=q.FIXT["WL"][2])
        if r["kind"] == "bath":
            van = next(f for f in L["fx"] if f[0] == "van" and any(box(*f[1:5]).intersects(box(*q_)) for q_ in r["rects"]))
            rect = next(q_ for q_ in r["rects"] if box(*van[1:5]).intersects(box(*q_)))
            w, n, ax_ = back(van[1:5], rect); c = ((van[1] + van[3]) / 2, (van[2] + van[4]) / 2)
            mp = (w, c[1]) if ax_ == 1 else (c[0], w); half = ((van[4] - van[2]) if ax_ == 1 else (van[3] - van[1])) / 2
            md = dev("M", *mp, n=n, flat=fa, ckt=lt_key(fl, r), room=r["no"], half=half); D.append(md); lights[r["no"]].append(md)
            # GFCI receptacle beside the vanity, within 3 ft of the basin (210.52(D))
            best = None; wc = next((f[1:3] for f in L["fx"] if f[0] == "wc" and any(box(*q_).buffer(.5).contains(Point(f[1], f[2])) for q_ in r["rects"])), None)
            tubs = [box(*f[1:5]) for f in L["fx"] if f[0] == "tub" and any(box(*f[1:5]).intersects(box(*q_).buffer(.1)) for q_ in r["rects"])]
            far_tub = lambda p_: all(t_.distance(Point(p_)) >= 3.0 for t_ in tubs)            # 406.9(C): not within 3 ft of a tub
            if len(b.van_bowls(van)) > 1:          # a double vanity (bath 305, owner): its one mirror spans the back wall, so the GFCI goes on the side wall
                lo, hi = (rect[1], rect[3]) if ax_ == 1 else (rect[0], rect[2])     # at the vanity's end, over the counter, mid-depth
                dep = (van[1] + van[3]) / 2 if ax_ == 1 else (van[2] + van[4]) / 2
                for sgn in (-1, 1):
                    e_ = (c[1] if ax_ == 1 else c[0]) + sgn * half
                    if abs(e_ - (lo if sgn < 0 else hi)) > .05: continue
                    p = (dep, e_) if ax_ == 1 else (e_, dep)
                    if far_tub(p) and not gaps(fl).contains(Point(*p)): best, n = p, ((0, -sgn) if ax_ == 1 else (-sgn, 0)); break
            for sgn in ([] if best else sorted((1, -1), key=lambda g_: 0 if wc is None else -math.dist((c[0] + (0 if ax_ == 1 else g_ * half), c[1] + (g_ * half if ax_ == 1 else 0)), wc))):
                t = (c[1] if ax_ == 1 else c[0]) + sgn * (half - .45)               # over the vanity, 5 in. in from its end
                p = (w, t) if ax_ == 1 else (t, w)
                if math.dist(p, q.stack_of(fl)) > .8 and not gaps(fl).contains(Point(*p)) and far_tub(p) and \
                        q.shape_of(fl, r["no"]).contains(Point(p[0] + n[0] * .3, p[1] + n[1] * .3)): best = p; break
            if best is None:                                               # the nearest spot on the bath's own walls: 3 ft from the tub, within 3 ft of the basin
                end_ = (c[0], c[1] - half) if ax_ == 1 else (c[0] - half, c[1])
                cand = [(x_, y_, (nx_, ny_)) for run in wall_runs(fl, r) for x_, y_, nx_, ny_ in run[2:-2]
                        if far_tub((x_, y_)) and math.dist((x_, y_), c) <= 3.4 and (wc is None or math.dist((x_, y_), wc) > 1.2)
                        and not bad_spot(fl, x_, y_) and wall_ok(fl, x_, y_, (nx_, ny_)) and math.dist((x_, y_), q.stack_of(fl)) > (.8 if fl == 3 else .4)]
                if cand:
                    x_, y_, n = min(cand, key=lambda c_: math.dist(c_[:2], end_)); best = (x_, y_)
            for sgn in (() if best else (1, -1)):
                t = (c[1] if ax_ == 1 else c[0]) + sgn * (half + .45)
                p = (w, t) if ax_ == 1 else (t, w)
                inside = any(box(*q_).buffer(.05).contains(Point(p[0] + n[0] * .3, p[1] + n[1] * .3)) for q_ in r["rects"])
                clear = not fxboxes(fl).contains(Point(p[0] + n[0] * .3, p[1] + n[1] * .3)) and not gaps(fl).contains(Point(*p))
                if inside and clear: best = p; break
            if best is None:
                for sgn in (-1, 1):
                    t = (c[1] if ax_ == 1 else c[0]) + sgn * (half - .2); p = (w, t) if ax_ == 1 else (t, w)
                    if not gaps(fl).contains(Point(*p)): best = p; break
                if best is None: best = (w, c[1] - half + .2) if ax_ == 1 else (c[0] - half + .2, w)
            D.append(dev("G", *best, n=n, flat=fa, ckt="BA-" + r["no"], room=r["no"]))
    # -------------------------------------------------- switches and legs
    for no, specs in SW.get(fl, {}).items():
        r = rooms[no]; fa = flat_of(fl, r)
        grp = [no] + [k_[1] for k_, v in GROUP.items() if v == (fl, no)]
        three = (fl, no) in THREE_WAY or (fl, no) in [v for k_, v in GROUP.items() if k_ in THREE_WAY]
        for spec in specs:
            if spec[0] == "door": (px, py), n = door_switch(fl, spec[1], no); extra = spec[2]
            else:
                (px, py), n = snap(fl, *spec[0]); extra = spec[1]
                if bad_spot(fl, px, py): (px, py), n = clear_spot(fl, no, px, py)
            px, py = settle(fl, (px, py), n, avoid=[(d_["x"], d_["y"]) for d_ in D if d_["k"] in ("S", "G", "R", "D")])
            n = face_normal(fl, px, py, n)
            gang = ["S3" if three else "S"]                                   # no dimmers (owner)
            if r["kind"] == "bath": gang = ["S", "S", "FT"] + (["GF"] if lt_key(fl, r) == "LTC" else [])     # shared bath on the common circuit: + GFCI dead-front
            gang += [{"EX": "S", "LD": "S", "KT": "S", "ST": "S3"}[e] for e in extra]
            sd = dev("S", px, py, n=n, flat=fa, ckt=lt_key(fl, r), room=no, gang=gang); D.append(sd)
            tgt = [d for g_ in grp for d in lights.get(g_, [])] + ([d for d in lights.get("302", [])] if fl == 5 and no == "301" else [])
            if any(e_ in ("KT", "LD") for e_ in extra): tgt = lights.get(no, []) or tgt      # the bank's own gang: its own room's lights (the others get their own legs)
            if fl == 5 and no == "312":
                tgt = lights.get("312", [])
            if tgt:
                near = min(tgt, key=lambda d: math.dist((d["x"], d["y"]), (px, py))); legs.append(((px, py), (near["x"], near["y"]), no))
            for e_ in extra:                                          # a leg for each extra gang of the bank, to the lights it switches
                ex_ = {"KT": lights.get("302", []) if fl == 5 else [], "LD": lights.get("308", []) if fl == 5 else []}.get(e_, [])
                if ex_:
                    near = min(ex_, key=lambda d: math.dist((d["x"], d["y"]), (px, py))); legs.append(((px, py), (near["x"], near["y"]), no))
    # chain the lights of each room (and its grouped rooms) together
    for no, ls in lights.items():
        if len(ls) < 2: continue
        rest = ls[:]; cur = rest.pop(0)
        while rest:
            nx_ = min(rest, key=lambda d: math.dist((d["x"], d["y"]), (cur["x"], cur["y"]))); rest.remove(nx_)
            legs.append(((cur["x"], cur["y"]), (nx_["x"], nx_["y"]), no)); cur = nx_
    # -------------------------------------------------- general receptacles (210.52(A)), hall receptacle (210.52(H))
    for r in L["rooms"]:
        fa = flat_of(fl, r); k = r["kind"]
        if k in SPACING:
            for run in wall_runs(fl, r):
                if len(run) < 20: continue                              # wall space under 2 ft needs no receptacle
                for x, y, nx, ny in place(run, SPACING[k]):
                    D.append(dev("R", x, y, n=(nx, ny), flat=fa, ckt=("BR-" + r["no"]) if k == "bed" else "LIV", room=r["no"]))
    halls = [r for r in L["rooms"] if r["kind"] in ("hall", "stair") and r["no"] not in ("312", "405")]
    groups = []
    for r in halls:                                                # halls that open into each other are one hallway
        P = q.shape_of(fl, r["no"]); g = next((g_ for g_ in groups if any(q.shape_of(fl, x["no"]).distance(P) < 1.0 for x in g_)), None)
        if g is None: groups.append([r])
        else: g.append(r)
    for g in groups:
        U = unary_union([q.shape_of(fl, x["no"]) for x in g]); x0, y0, x1, y1 = U.bounds
        if max(x1 - x0, y1 - y0) < 10 and U.area < 30: continue       # 210.52(H): a hallway 10 ft or more long gets a receptacle
        best = None
        for r in g:
            runs = sorted(wall_runs(fl, r), key=len, reverse=True)
            if runs and len(runs[0]) >= 20 and (best is None or len(runs[0]) > len(best[1])): best = (r, runs[0])
        if best:
            r, run = best; fa = flat_of(fl, r); x, y, nx, ny = run[len(run) // 2]
            D.append(dev("R", x, y, n=(nx, ny), flat=fa, ckt="LIV", room=r["no"]))
    # -------------------------------------------------- kitchen: counters, fridge, range, microwave-hood, dishwasher
    for r in L["rooms"]:
        if r["kind"] != "kitchen": continue
        fa = flat_of(fl, r); rect = r["rects"][0]; n_sa = q.FLATS[fa]["sa"]; ct = 0; pts = []
        for w, n, ax_, s0, s1, sink, fs in counter_runs(fl, r):
            ln = s1 - s0
            if ln < 1.0: continue
            k = max(1, math.ceil(ln / 4.0)); ts = [s0 + (i + .5) * ln / k for i in range(k)]
            if sink is not None:
                ts = [(sink - 1.0 if t < sink else sink + 1.0) if abs(t - sink) < 1.0 else t for t in ts]
                ts = [min(max(t, s0 + .35), s1 - .35) for t in ts]
            for t in ts: pts.append(((w, t) if ax_ == 1 else (t, w), n))
        pts.sort(key=lambda p: (p[0][0], p[0][1]))
        for p, n in pts:
            D.append(dev("G", *p, n=n, flat=fa, ckt=f"CT{ct % n_sa + 1}", room=r["no"])); ct += 1
        if fl == 3:     # a fourth small-appliance outlet for an appliance cart: the free wall beside the fridge
            (px, py), n = snap(fl, 17.65, 16.5); px, py = settle(fl, (px, py), n, avoid=[(d_["x"], d_["y"]) for d_ in D if d_["k"] in ("S", "G", "R", "D")], gap=.9)
            D.append(dev("G", px, py, n=n, flat=fa, ckt=f"CT{ct % n_sa + 1}", room=r["no"]))
        for f in L["fx"]:
            if f[0] not in ("fridge", "range", "sinkbase") or not box(*f[1:5]).intersects(box(*rect)): continue
            w, n, ax_ = back(f[1:5], rect); c = ((f[1] + f[3]) / 2, (f[2] + f[4]) / 2); p = (w, c[1]) if ax_ == 1 else (c[0], w)
            if f[0] == "fridge": D.append(dev("D", *p, n=n, flat=fa, ckt="FR", room=r["no"], lab="REF"))
            if f[0] == "range":
                o = .55; p1 = (w, c[1] - o) if ax_ == 1 else (c[0] - o, w)
                D.append(dev("Q", *p1, n=n, flat=fa, ckt="RNG", room=r["no"], lab="50A"))
                p2 = (w, c[1] + o) if ax_ == 1 else (c[0] + o, w)
                D.append(dev("D", *p2, n=n, flat=fa, ckt="MW", room=r["no"], lab="MW", high=True))
        for f in L["fx"]:
            if f[0] != "dw" or not box(*f[1:5]).intersects(box(*rect)): continue
            w, n, ax_ = back(f[1:5], rect); sk = next((g_ for g_ in L["fx"] if g_[0] == "sinkbase" and box(*g_[1:5]).intersects(box(*rect))), None)
            lo, hi = (f[2], f[4]) if ax_ == 1 else (f[1], f[3]); sc = (((sk[2] + sk[4]) / 2) if ax_ == 1 else ((sk[1] + sk[3]) / 2)) if sk else hi + 1
            t = hi + .5 if sc > (lo + hi) / 2 else lo - .5; p3 = (w, t) if ax_ == 1 else (t, w)
            D.append(dev("D", *p3, n=n, flat=fa, ckt="DW", room=r["no"], lab="DW"))
    # -------------------------------------------------- laundry, mechanical
    for f in L["fx"]:
        k = f[0]
        if k not in ("washer", "dryer", "wdstack", "furnace", "wh", "twh"): continue
        if k == "twh":                                              # wall-hung tankless: its receptacle on the same wall, just past it
            r = room_of(fl, (f[1] + f[3]) / 2, (f[2] + f[4]) / 2); (px, py), n = snap(fl, f[3] - .2, f[4] + .45); fa = flat_of(fl, r)
            D.append(dev("D", px, py, n=n, flat=fa, ckt="MECH", room=r["no"], lab="WH")); continue
        if k == "wh":                                               # electric tank heater: hard-wired (J on its own 30 A 2-pole circuit) + the MECH receptacle for its
            sx_, sy_ = {4: (16.3, 8.4), 3: (20.6, 9.2)}.get(fl, (f[1], f[2]))   # air handler service and condensate pump (210.63; B, C pumped). Middle: chase wall past the tank;
            r = room_of(fl, f[1], f[2]); (px, py), n = snap(fl, sx_, sy_); fa = flat_of(fl, r)   # lower: north wall beside the tank, on the aisle
            D.append(dev("D", px, py, n=n, flat=fa, ckt="MECH", room=r["no"], lab="MECH"))
            jo = WH_J.get(fl, (0, .5))                                 # J on the tank's top, on the side its home run leaves from
            D.append(dev("J", f[1] + jo[0], f[2] + jo[1], flat=fa, ckt="WH", room=r["no"], lab="WH")); continue
        cx, cy = (f[1] + f[3]) / 2, (f[2] + f[4]) / 2; r = room_of(fl, cx, cy); fa = flat_of(fl, r)
        rect = next((q_ for q_ in r["rects"] if box(*f[1:5]).intersects(box(*q_))), r["rects"][0])
        w, n, ax_ = back(f[1:5], rect); p = (w, cy) if ax_ == 1 else (cx, w)
        if k == "washer": D.append(dev("D", *p, n=n, flat=fa, ckt="WSH", room=r["no"], lab="W"))
        if k == "dryer": D.append(dev("Q", *p, n=n, flat=fa, ckt="DRY", room=r["no"], lab="30A"))
        if k == "wdstack":
            o, sh = .6, -.35                                        # behind the stack's lower middle, clear of the ceiling feeder over its far end
            D.append(dev("D", *((w, cy + sh - o) if ax_ == 1 else (cx + sh - o, w)), n=n, flat=fa, ckt="WSH", room=r["no"], lab="W"))
            D.append(dev("Q", *((w, cy + sh + o) if ax_ == 1 else (cx + sh + o, w)), n=n, flat=fa, ckt="DRY", room=r["no"], lab="30A"))
        if k == "furnace":
            lx = (f[3] - f[1]) > (f[4] - f[2]); D.append(dev("J", cx + (.75 if lx else 0), cy + (0 if lx else .75), flat=fa, ckt="AH", room=r["no"], lab="AH"))      # air handler: 240 V to its disconnect
    # -------------------------------------------------- panels
    for f in L["fx"]:
        if f[0] == "panel":
            x0, y0, x1, y1 = f[1:5]; n = (f[5], 0) if x0 == x1 else (0, f[5]); r = room_of(fl, (x0 + x1) / 2 + n[0], (y0 + y1) / 2 + n[1])
            D.append(dev("P", (x0 + x1) / 2, (y0 + y1) / 2, n=n, flat=FLAT_OF[fl], ckt="", room=r["no"], half=max(abs(x1 - x0), abs(y1 - y0)) / 2))
    # -------------------------------------------------- exterior lights and receptacles at the entrances
    for tag, k in EXT.get(fl, []):
        d = next(d_ for d_ in L["doors"] if d_[0] == tag); _t, axis, w, a0, a1, hinge, swing = d[:7]
        fa = "C" if (fl == 4 and tag == "208") else FLAT_OF[fl]
        along = (a1 + .7 if hinge == "lo" else a0 - .7) if k == "EX" else (a0 - 1.3 if hinge == "lo" else a1 + 1.3)
        if (fl, tag, k) in EXT_HINGE: along = a0 - EXT_HINGE[(fl, tag, k)] if hinge == "lo" else a1 + EXT_HINGE[(fl, tag, k)]
        x, y = (w - swing * 1.2, along) if axis == "v" else (along, w - swing * 1.2)
        (px, py), n = snap(fl, x, y)
        if k != "EX": continue                                           # no outdoor receptacles (owner, with Code Enforcement)
        D.append(dev(k, px, py, n=n, flat=fa, ckt="LTC", room="ext"))
    # -------------------------------------------------- smoke / CO alarms and data outlets
    for k, no in SMOKE.get(fl, []):
        r = rooms[no]; fa = flat_of(fl, r); x0, y0, x1, y1 = r["rects"][0]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        occupied = [(d["x"], d["y"]) for d in D if d.get("room") == no and d["k"] in ("R6", "C", "R6W")]
        cand = [(cx, cy)] + [(cx + dx, cy + dy) for dx, dy in ((1.3, 0), (-1.3, 0), (0, 1.3), (0, -1.3), (1.0, 1.0), (-1.0, -1.0))]
        p = SMOKE_AT.get((fl, no)) or max(cand, key=lambda c_: min([math.dist(c_, o) for o in occupied] or [9]))
        D.append(dev(k, *p, flat=fa, ckt="LTC", room=no))
    for no in DATA.get(fl, []):
        r = rooms[no]; fa = flat_of(fl, r)
        fz = [f for f in L["furn"] if f[0] in ("desk", "tv") and any(box(*f[1:5]).intersects(box(*q_)) for q_ in r["rects"])]
        if fz: f = fz[0]; tx, ty = (f[1] + f[3]) / 2, (f[2] + f[4]) / 2
        else: tx, ty = r["lab"]
        (px, py), n = snap(fl, tx, ty)
        px += (n[1] * .9); py += (n[0] * .9)
        av = [(d_["x"], d_["y"]) for d_ in D if d_["k"] in ("R", "G", "D", "Q", "S", "T", "WP")]
        p0 = settle(fl, (px, py), n, .35, avoid=av, gap=1.2, reach=1.8)
        if not wall_ok(fl, *p0, n, .35) or any(math.dist(p0, a_) < 1.2 for a_ in av):        # a short wall (the 201 switch wall): 0.6 ft off the next box will do
            p0 = settle(fl, (px, py), n, .35, avoid=av, gap=.6, reach=1.8)
        px, py = p0
        D.append(dev("T", px, py, n=n, flat=fa, ckt="", room=no))
    return D, legs


def switch_check(fl):
    """Every switch against every swinging door on its level: none inside a door's swing (with 2.5 in. to spare), none on the wall behind
    an open door (the leaf's width past the hinge), none beside tall equipment. Returns [(switch room, door tag, why)]."""
    D, _l = all_devices()[fl]; bad = []
    for d in D:
        if d["k"] != "S": continue
        for dr in b.LV[fl]["doors"]:
            tag, axis, w, a0, a1, hinge, swing = dr[:7]; r = a1 - a0
            ah, dirn = (a0, 1) if hinge == "lo" else (a1, -1)
            along, across = (d["x"], d["y"]) if axis == "h" else (d["y"], d["x"])
            s = (along - ah) * dirn; t = (across - w) * swing                   # s: from the hinge toward the latch; t: into the swing side
            if t < -.05 or t > r + .1: continue
            hp = (ah + dirn * .1, w + swing * .3) if axis == "h" else (w + swing * .3, ah + dirn * .1)
            if LineString([hp, (d["x"], d["y"])]).intersects(solid(fl).buffer(-.05)): continue      # a wall between the door and the switch
            if s >= -.05 and math.hypot(s, t) <= r + .2 and s <= r + .2: bad.append((d["room"], tag, "in the swing"))
            elif -(r + .5) <= s < -.05: bad.append((d["room"], tag, "behind the open door"))
        if beside_tall(fl, d["x"], d["y"]): bad.append((d["room"], "-", "beside tall equipment"))
    return bad


def suite_of(fl, r):
    """The bedroom a room's lights go with: the bedroom itself, or the bedroom a private bath belongs to ("Bath 1 (bedroom 1)")."""
    import re
    if r["kind"] == "bed":
        own = any(re.search(rf"\(bedroom {re.escape(r['name'].lower().replace('bedroom ', ''))}\)", x["name"].lower())
                  for x in b.LV[fl]["rooms"] if x["kind"] == "bath")
        return r["no"] if own else None
    m = re.search(r"\(bedroom (\d+)\)", r["name"].lower()) if r["kind"] == "bath" else None
    if m: return next((x["no"] for x in b.LV[fl]["rooms"] if x["kind"] == "bed" and x["name"].lower() == f"bedroom {m.group(1)}"), None)
    return None


def lt_key(fl, r):
    """Lighting circuits: each bedroom with its own bath on a suite circuit (LS-<bedroom>); bedrooms without one on a shared bedroom circuit (LB);
    everything else on the flat's common lights (LTC)."""
    s = suite_of(fl, r)
    if s: return f"LS-{s}"
    return "LB" if r["kind"] == "bed" else "LTC"                  # bedrooms without a bath of their own: one bedroom lighting circuit


# ---------------------------------------------------------------------------------------------- circuits and panel schedules
PROT = {"basement": "A"}         # the lower flat is partly below grade: basement GFCI rule 210.8(A)(5) for its receptacles


def room_name(no):
    for fl in (3, 4, 5, 6):
        for r in b.LV[fl]["rooms"]:
            if r["no"] == no: return r["name"].split(" (")[0]
    return no


def circuit_def(fa, key, devs):
    """(description, load VA, breaker A, poles, wire, protection) for one circuit key."""
    ac = q.AC[fa]; f = q.FLATS[fa]; base = fa == "A"
    nrec = sum(1 for d in devs if d["k"] in ("R", "G", "D", "WP"))
    W = sum(q.FIXT[d["k"]][2] for d in devs if d["k"] in q.FIXT) + sum(60 for d in devs if d["k"] == "M") + sum(50 + q.FIXT["FL"][2] for d in devs if d["k"] == "F") + \
        sum(15 for d in devs if d["k"] in ("EX",)) + sum(5 for d in devs if d["k"] in ("SD", "SC"))
    if key == "RNG": return ("Range, 240 V receptacle (NEMA 14-50)", q.APPL["range"][1], 50, 2, "6/3 NM-B Cu", "GFCI")
    if key == "DRY": return ("Ventless HP dryer, 15 A, on 14-30R", q.APPL["dryer"][1], 30, 2, "10/3 NM-B Cu", "GFCI")      # owner, 20 Dec 2026: LG DLHC5502W, 15 A nameplate; the 30 A circuit kept
    if key == "AC": return (f"Heat pump HP-{fa} {ac['ton']:g} ton, MCA {ac['mca']:g} A (pocket)", ac["mca"] * q.V, ac["mocp"], 2, {15: "12", 20: "12", 30: "10"}[ac["mocp"]] + " Cu, conduit outdoors", "GFCI")
    if key == "AH": return (f"Air handler AH-{fa}, {ac['kw']} kW strips, MCA {ac['ah_mca']:g} A", q.strips_va(fa) + q.blower_va(fa), ac["ah_mop"], 2, AH_WIRE(ac["ah_mca"]), "-")
    if key == "EWH": return (f"Wall heater EWH-1, stair hall 213, {q.EWH[fa][1]:,} W", q.EWH[fa][1], 15, 2, "14/2 NM-B Cu", "-")
    if key.startswith("CT"): return (f"Kitchen counter receptacles {key[2]} of {f['sa']}", 1500, 20, 1, "12/2 NM-B", "DF")
    if key == "FR": return ("Refrigerator", q.APPL["fridge"][1], 20, 1, "12/2 NM-B", "DF")
    if key == "DW": return ("Dishwasher", q.APPL["dw"][1], 20, 1, "12/2 NM-B", "DF")
    if key == "MW": return ("Microwave / hood over the range", q.APPL["mw"][1], 20, 1, "12/2 NM-B", "DF")
    if key == "WSH": return ("Washer", 1500, 20, 1, "12/2 NM-B", "DF")
    if key.startswith("BA-"): return (f"Bath {key[3:]} receptacle", 1500, 20, 1, "12/2 NM-B", "GFCI")
    if key.startswith("BR-"): return (f"{room_name(key[3:])} ({key[3:]}) receptacles", 180 * nrec, 20, 1, "12/2 NM-B", "DF" if base else "AFCI")
    if key == "LIV": return ("Living room + hall receptacles, network box", 180 * (nrec + 1), 20, 1, "12/2 NM-B", "DF" if base else "AFCI")
    if key == "LTC":                                               # AFCI only: the smoke / CO alarms are on it (NFPA 72: never on a GFCI)
        bath = next((d["room"] for d in devs if d["k"] == "F"), None)
        if any(d["k"] == "WL" for d in devs): return (f"Common + stair well lights, S/CO, bell, bath {bath}*", W + 30, 15, 1, "14/2 NM-B", "AFCI")
        return (("Common lights, entry, S/CO, doorbell, bath " + f"{bath}*") if bath else "Common lights, entry, S/CO alarms, doorbell", W + 30, 15, 1, "14/2 NM-B", "AFCI")
    if key == "LB":
        rooms_ = sorted({d["room"] for d in devs if d.get("room")})
        return ("Lights: bedrooms " + ", ".join(rooms_), W, 15, 1, "14/2 NM-B", "AFCI")
    if key.startswith("LS-"):
        return (f"Lights: bedroom {key[3:]} + its bath", W, 15, 1, "14/2 NM-B", "DF")
    if key == "WH": return (f"Water heater WH-{fa}, {q.APPL['wh'][1]:,} W, 240 V", q.APPL["wh"][1], 30, 2, "10/2 NM-B Cu", "-")      # 422.13: 18.75 A x 125 % = 23.4 A
    if key == "MECH": return ({"A": "Mech. receptacle: air handler service (210.63)"}.get(fa, "Mech. receptacle: condensate pump, service"),
                              180, 20, 1, "12/2 NM-B", "DF" if base else "AFCI")
    if key == "EXT": return ("Outdoor + heat pump service receptacles" if fa == "A" else "Outdoor receptacles", 180 * max(1, nrec), 20, 1, "12/2 NM-B / UF", "GFCI")
    return (key, 0, 20, 1, "12/2", "")


# NM-B is held to its 60 C ampacity (334.80): 10 AWG 30 A, 8 AWG 40 A, 6 AWG 55 A, 4 AWG 70 A. The air handler's conductors carry its MCA.
NMB60 = (("10", 30), ("8", 40), ("6", 55), ("4", 70))
AH_WIRE = lambda mca: next(f"{w}/2 NM-B Cu" for w, a in NMB60 if a >= mca)


ORDER = ["RNG", "DRY", "AH", "AC", "WH", "EWH", "CT1", "CT2", "CT3", "CT4", "FR", "DW", "MW", "WSH"]


@lru_cache(None)
def all_devices():
    return {fl: level_devices(fl) for fl in (3, 4, 5, 6)}


def extra_devices():
    """Devices outside the plans' rooms: the heat pumps, their disconnects (drawn on E-101 and E-004)."""
    return [dev("AC", 0, 0, flat=k, ckt="AC") for k in q.FLATS]


@lru_cache(None)
def schedules():
    """Panel schedules: {flat: [(position(s), key, desc, VA, breaker, poles, wire, prot, phase VA (A, B))]}."""
    by = {k: {} for k in q.FLATS}
    for fl, (D, _l) in all_devices().items():
        for d in D:
            if d["ckt"]: by[d["flat"]].setdefault(d["ckt"], []).append(d)
    for d in extra_devices(): by[d["flat"]].setdefault(d["ckt"], []).append(d)
    for k in q.FLATS:
        for key in ("RNG", "DRY", "AC", "AH", "WH", "FR", "DW", "MW", "WSH", "MECH") + (("EWH",) if k in q.EWH else ()): by[k].setdefault(key, [])
    out = {}
    for k, cs in by.items():
        keys = sorted(cs, key=lambda c: (ORDER.index(c) if c in ORDER else 50, c))
        two = [c for c in keys if circuit_def(k, c, cs[c])[3] == 2]; one = [c for c in keys if c not in two]
        rows, pos, ph = [], 1, [0.0, 0.0]
        for c in two:
            dsc, va, br, po, wi, pr = circuit_def(k, c, cs[c]); rows.append((f"{pos},{pos + 2}", c, dsc, va, br, po, wi, pr)); ph[0] += va / 2; ph[1] += va / 2; pos += 4
        free = sorted(set(range(2, 61, 2)) | set(range(pos, 61, 2)))
        for c in sorted(one, key=lambda c: -circuit_def(k, c, cs[c])[1]):
            dsc, va, br, po, wi, pr = circuit_def(k, c, cs[c])
            want = 0 if ph[0] <= ph[1] else 1
            p_ = next((p for p in free if ((p - 1) // 2) % 2 == want), free[0]); free.remove(p_)
            ph[((p_ - 1) // 2) % 2] += va; rows.append((str(p_), c, dsc, va, br, po, wi, pr))
        rows.sort(key=lambda r_: int(r_[0].split(",")[0]))
        ct = [i for i, r_ in enumerate(rows) if r_[1].startswith("CT")]
        for j, i in enumerate(ct):                                 # counter circuits numbered in panel order: 1 of 3, 2 of 3, ...
            r_ = rows[i]; rows[i] = (r_[0], r_[1], f"Kitchen counter receptacles {j + 1} of {len(ct)}") + tuple(r_[3:])
        out[k] = (rows, ph)
    return out


def prot_of(flat, key):
    """The breaker's protection (AFCI / GFCI / DF) of a circuit, from the panel schedule."""
    return next((r[7] for r in schedules()[flat][0] if r[1] == key), "-")


def ckt_no(flat, key):
    """Panel-circuit, Revit style: A-14, or A-1,3 for a 2-pole breaker."""
    rows, _ph = schedules()[flat]
    for r in rows:
        if r[1] == key: return f"{flat}-{r[0]}"
    return flat + "-?"


# ---------------------------------------------------------------------------------------------- symbols (s = 1 on a plan in feet; 0.25 on the sheet in inches)
SWTXT = {"S": "S", "S3": "S$_3$", "DIM": "S$_D$", "FT": "S$_T$", "GF": "GF"}


def _lab(a, x, y, t, fs, z, bold=True):
    a.text(x, y, t, fontsize=fs, color=FD, ha="center", va="center", fontweight="bold" if bold else "normal", zorder=z, path_effects=HALO)


def sym(a, d, s=1.0, z=12):
    """Device symbols in the US style of Revit's default electrical families, black line work. s = 1 on a plan in feet; 0.25 on the sheet
    in inches (legends). n points from the wall into the room."""
    k, x, y = d["k"], d["x"], d["y"]; nx, ny = d["n"]; tx, ty = -ny, nx; K = FD; lw = .6
    P = lambda o, t=0: (x + nx * o * s + tx * t * s, y + ny * o * s + ty * t * s)          # o: out from the wall; t: along it
    if k in ("R", "G", "D", "WP", "Q"):
        a.add_patch(Circle(P(.4), .27 * s, fc="white", ec=K, lw=lw, zorder=z))
        for o in ((-.13, 0, .13) if k == "Q" else (-.09, .09)):
            a.plot(*zip(P(0, o), P(.82, o)), color=K, lw=lw, zorder=z + .1, solid_capstyle="butt")
        lab = {"G": "GFCI", "WP": "WP", "Q": d.get("lab", "")}.get(k, "")        # dedicated outlets: the appliance is named on the plan
        if lab and d.get("labels", True): _lab(a, *P(.42, .78), lab, 2.8, z + 1)
    elif k in ("J", "JC"):
        a.add_patch(Circle((x, y), .3 * s, fc="white", ec=K, lw=lw, zorder=z)); _lab(a, x, y, "J", 3.4, z + 1)
    elif k == "X":
        a.add_patch(Rectangle((x - .3 * s, y - .3 * s), .6 * s, .6 * s, fc="white", ec=K, lw=lw, zorder=z))
        a.plot([x - .18 * s, x + .2 * s], [y - .18 * s, y + .22 * s], color=K, lw=lw, zorder=z + .1)
    elif k == "P":
        h = d.get("half", .6)
        a.add_patch(MPoly([P(dd, e) for e, dd in ((-h, -.05), (h, -.05), (h, .3), (-h, .3))], closed=True, fc=K, ec=K, lw=.5, zorder=z))
    elif k == "S":
        g = d.get("gang", ["S"]); lab = " ".join(SWTXT.get(g_, g_) for g_ in g)
        a.plot(*zip(P(0), P(.22)), color=K, lw=lw, zorder=z)
        a.text(*(d.get("lab_at") or P(.62)), lab, fontsize=4.6, color=K, ha="center", va="center", zorder=z + 1, bbox=dict(fc="white", ec="none", pad=.3))
    elif k in ("R6", "R6W"):
        a.add_patch(Circle((x, y), .25 * s, fc="white", ec=K, lw=lw, zorder=z))
        if k == "R6W": _lab(a, x + .55 * s, y + .3 * s, "WET", 2.6, z + 1)          # wet-listed trim over a tub ("WL" is the wall light)
    elif k == "C":
        r_ = .34 * s; a.add_patch(Circle((x, y), r_, fc="white", ec=K, lw=lw, zorder=z))
        for sg in (1, -1): a.plot([x - r_ * .71, x + r_ * .71], [y - sg * r_ * .71, y + sg * r_ * .71], color=K, lw=.5, zorder=z + .1)
    elif k == "CL":
        a.add_patch(Circle((x, y), .2 * s, fc="white", ec=K, lw=lw, zorder=z)); _lab(a, x + .5 * s, y + .25 * s, "OS", 2.6, z + 1)
    elif k == "M":
        h = d.get("half", .9) * .72
        a.add_patch(MPoly([P(dd, e) for e, dd in ((-h, .04), (h, .04), (h, .2), (-h, .2))], closed=True, fc="white", ec=K, lw=lw, zorder=z))
        _lab(a, *(P(.5) if s != 1.0 else P(.14, h + .2)), "M", 2.8, z + 1)                    # on a plan: just past the bar's end, off the basin
    elif k == "F":
        a.add_patch(Rectangle((x - .38 * s, y - .38 * s), .76 * s, .76 * s, fc="white", ec=K, lw=lw, zorder=z))         # fan / light combo: square + light
        a.add_patch(Circle((x, y), .24 * s, fc="white", ec=K, lw=lw, zorder=z + .1))
        for sx_, sy_ in ((1, 1), (1, -1), (-1, 1), (-1, -1)): a.plot([x + sx_ * .17 * s, x + sx_ * .38 * s], [y + sy_ * .17 * s, y + sy_ * .38 * s], color=K, lw=.4, zorder=z + .1)
    elif k == "EX":
        ang = math.degrees(math.atan2(ny, nx)); a.add_patch(Wedge((x, y), .32 * s, ang - 90, ang + 90, fc=K, ec=K, lw=lw, zorder=z))
    elif k == "WL":                                                   # interior wall light: a stub off the wall, an open circle with a cross
        c_ = P(.36); r_ = .22 * s; a.plot(*zip(P(0), P(.14)), color=K, lw=lw, zorder=z)
        a.add_patch(Circle(c_, r_, fc="white", ec=K, lw=lw, zorder=z))
        for sg in (1, -1): a.plot([c_[0] - r_ * .7, c_[0] + r_ * .7], [c_[1] - sg * r_ * .7, c_[1] + sg * r_ * .7], color=K, lw=.45, zorder=z + .1)
    elif k in ("SD", "SC"):
        a.add_patch(Circle((x, y), (.36 if k == "SD" else .42) * s, fc="white", ec=K, lw=lw, zorder=z + 2))
        _lab(a, x, y, "SD" if k == "SD" else "S/CO", 2.9 if k == "SD" else 2.5, z + 3)
    elif k == "T":
        a.add_patch(MPoly([P(0), P(.5, -.28), P(.5, .28)], closed=True, fc="white", ec=K, lw=lw, zorder=z))
    elif k == "H":
        a.add_patch(MPoly([P(dd, e) for e, dd in ((-.62, .02), (.62, .02), (.62, .34), (-.62, .34))], closed=True, fc="white", ec=K, lw=lw, zorder=z))
        _lab(a, *P(.18), "EWH", 2.5, z + 1)
    elif k in ("N", "TEL"):
        a.add_patch(Rectangle((x - .45 * s, y - .28 * s), .9 * s, .56 * s, fc="white", ec=K, lw=lw, zorder=z))
        _lab(a, x, y, "SMC" if k == "N" else "TEL", 2.7, z + 1)
    elif k == "AC":
        a.add_patch(Rectangle((x - 1.25 * s, y - 1.25 * s), 2.5 * s, 2.5 * s, fc="white", ec=K, lw=lw, zorder=z)); a.add_patch(Circle((x, y), .9 * s, fc="none", ec=K, lw=.5, zorder=z + .1))
    elif k == "PB":
        a.add_patch(Circle(P(.25), .17 * s, fc="white", ec=K, lw=lw, zorder=z)); a.add_patch(Circle(P(.25), .05 * s, fc=K, ec=K, zorder=z + .1))
    elif k == "CH":
        a.add_patch(Circle(P(.4), .32 * s, fc="white", ec=K, lw=lw, zorder=z)); _lab(a, *P(.4), "CH", 2.6, z + 1)
    elif k == "TR":
        a.add_patch(Rectangle((x - .3 * s, y - .3 * s), .6 * s, .6 * s, fc="white", ec=K, lw=lw, zorder=z)); _lab(a, x, y, "TR", 2.6, z + 1)
    elif k == "MTR":
        a.add_patch(Rectangle((x - 1.5 * s, y - .32 * s), 3 * s, .64 * s, fc="white", ec=K, lw=lw, zorder=z))
        for i in range(3):
            a.add_patch(Circle((x - 1.0 * s + i * s, y), .22 * s, fc="white", ec=K, lw=.5, zorder=z + .1)); _lab(a, x - 1.0 * s + i * s, y, "M", 2.6, z + 1)


def leg(a, p, q_, rad=.22):
    """Switch leg: dashed arc from a switch to its lights."""
    a.add_patch(FancyArrowPatch(p, q_, connectionstyle=f"arc3,rad={rad}", arrowstyle="-", color=FD, lw=.45, ls=(0, (3, 2)), zorder=10, shrinkA=2.0, shrinkB=2.0))


def wire(a, p, q_, rad=.18):
    """Branch-circuit wiring between two devices, concealed in the ceiling or wall: solid arc."""
    a.add_patch(FancyArrowPatch(p, q_, connectionstyle=f"arc3,rad={rad}", arrowstyle="-", color=FD, lw=.45, zorder=10, shrinkA=2.4, shrinkB=2.4))


def homerun(a, p, tgt, hots=1, neutral=True, L_=1.7, s=1.0):
    """Home run from device p toward its panel: arrow with conductor ticks (short = hot, long = neutral). Returns the arrow tip."""
    vx, vy = tgt[0] - p[0], tgt[1] - p[1]; n_ = math.hypot(vx, vy) or 1; ux, uy = vx / n_, vy / n_; px_, py_ = -uy, ux
    a0 = (p[0] + ux * .35 * s, p[1] + uy * .35 * s); a1 = (p[0] + ux * L_ * s, p[1] + uy * L_ * s)
    a.add_patch(FancyArrowPatch(a0, a1, arrowstyle="-|>,head_length=2.4,head_width=1.3", color=FD, lw=.55, zorder=10.5, shrinkA=0, shrinkB=0))
    ticks = [.14] * hots + ([.24] if neutral else [])
    for i, h in enumerate(ticks):
        c = (p[0] + ux * (.75 + i * .16) * s, p[1] + uy * (.75 + i * .16) * s)
        a.plot([c[0] - px_ * h * s, c[0] + px_ * h * s], [c[1] - py_ * h * s, c[1] + py_ * h * s], color=FD, lw=.5, zorder=10.6)
    return a1, (ux, uy)


LEG = [("R", "Duplex receptacle, 20 A"), ("G", "GFCI-protected receptacle (GFCI or DF breaker)"),
       ("D", "Dedicated receptacle: REF, DW, MW, W, MECH (E-008)"), ("Q", "240 V receptacle: range 50 A, dryer 30 A"), ("J", "Junction box / equipment connection"),
       ("X", "Disconnect switch"), ("P", "Panelboard, flush: 200 A, 40 sp."), ("H", "Electric wall heater EWH-1, 240 V"),
       ("N", "Structured media (network) box"), ("TEL", "Telecom entry box, outdoors"), ("T", "Data / TV outlet (Cat 6 + RG6)"),
       ("PB", "Doorbell button, outside the entrance"), ("CH", "Doorbell chime, in the hall"), ("TR", "Doorbell transformer, 16 V, 30 VA, on the\ncommon lighting circuit, beside the panel"),
       ("S", "Switches: S single pole, S3 3-way,\nST bath fan boost timer, GF GFCI dead-front"), ("R6", "Recessed LED downlight, 6 in.; WET = wet-\nlisted shower trim, over a tub (on the bath light)"),
       ("F", "Bath fan / LED light combo, ceiling center"), ("M", "LED mirror, anti-fog, hardwired, own switch"),
       ("EX", "Exterior wall light, dusk to dawn"), ("WL", "LED wall light, stair well (E-102, E-103)"), ("SC", "Smoke / CO alarm, hardwired, interconnected"),
       ("ckt", "Wiring in ceiling or wall"), ("fd", "Feeder, meter to panel (heavy dashed)"), ("fdu", "Feeder conduit turning up into the pipe\nchase (old chimney)"),
       ("ac", "Heat pump circuits HP-A, HP-B, HP-C in the\nceiling, to junction box J (E-201): dash-dot-dot"), ("chase", "Pipe chase (old chimney): feeders and pipes"), ("leg", "Switch leg"),
       ("ds", "Drain stack (plumbing), for reference"),
       ("hr", "Home run to the panel: tag = panel-circuit;\nticks: short = hot, long = neutral")]
POWER_LEG = {"R", "G", "D", "Q", "J", "P", "H", "N", "TEL", "T", "PB", "CH", "TR", "ckt", "hr"}
LEG_LIGHT = {"S", "R6", "M", "F", "EX", "WL", "SC", "ckt", "leg", "hr", "P"}


def feeder_up(a, x, y, s=1.0, z=13):
    """Conduit turning up (Revit's conduit-up mark): a circle with a dot, drawn over the wall."""
    a.add_patch(Circle((x, y), .26 * s, fc="white", ec=FD, lw=.7, zorder=z)); a.add_patch(Circle((x, y), .09 * s, fc=FD, ec=FD, zorder=z + .1))


def legend(bg, x, y, fs=5.3, rh=.19, keys=None, gf=True, over=None):
    for k, txt in LEG:
        if keys is not None and k not in keys: continue
        if k == "S" and not gf: txt = txt.replace(", GF GFCI dead-front", "")
        txt = (over or {}).get(k, txt)
        if k == "leg": leg(bg, (x, y - .02), (x + .36, y - .02), .35)
        elif k == "ckt": wire(bg, (x, y - .02), (x + .36, y - .02), .35)
        elif k == "hr": homerun(bg, (x - .05, y - .02), (x + 1, y - .02), 1, True, L_=1.7, s=.25)
        elif k == "fd": bg.plot([x - .03, x + .36], [y - .02, y - .02], color=FD, lw=1.6, ls=(0, (4, 1.6)), solid_capstyle="butt")
        elif k == "fdu": feeder_up(bg, x + .16, y - .02, s=.3)
        elif k == "ac": bg.plot([x - .03, x + .36], [y - .02, y - .02], color=FD, lw=1.0, ls=AC_LS)
        elif k == "chase": bg.add_patch(Rectangle((x + .02, y - .1), .3, .16, fill=False, ec=FD, lw=.6, ls=(0, (1.5, 1.5))))
        elif k == "ds":
            bg.add_patch(Circle((x + .16, y - .02), .07, fc="white", ec="#8a9099", lw=.6)); bg.text(x + .16, y - .02, "DS", fontsize=2.4, color="#555", ha="center", va="center", fontweight="bold")
        else:
            ctr = {"R": .1, "G": .1, "D": .1, "WP": .1, "Q": .1, "CH": .1, "PB": .063, "T": .042, "EX": .034, "M": .03, "H": .045, "P": .031}.get(k)   # symbol centre above its wall point
            d = dict(k=k, x=x + .1, y=y - .02 - ctr if ctr is not None else y, n=(0, 1), gang=["S", "S3", "FT"] + (["GF"] if gf else []), half=.9, lab={"Q": "50A"}.get(k, ""))
            if k == "S": d.update(x=x + .02, y=y - .02, n=(1, 0))
            sym(bg, d, s=.25)
        for i, ln in enumerate(txt.split("\n")):
            bg.text(x + .47, y - i * .12, ln, fontsize=fs, color=INK, va="center")
        y -= rh + .12 * txt.count("\n") + (.09 if k in ("R", "G", "D", "Q", "EX", "SC", "F", "M", "P", "N", "T", "CH", "TR", "PB") else .03)
    return y


def ekeynote(ax, n, x, y, to=None):
    """Keynote tag: a hexagon with its number and a leader with a dot."""
    if to is not None:                                            # from the hexagon's edge to the point itself, a dot on it
        dd = math.dist((x, y), to) or 1; s_ = (x + (to[0] - x) * .5 / dd, y + (to[1] - y) * .5 / dd)
        ax.plot([s_[0], to[0]], [s_[1], to[1]], color=FD, lw=.45, zorder=19.5); ax.add_patch(Circle(to, .07, fc=FD, ec="none", zorder=19.6))
    r_ = .55; ax.add_patch(MPoly([(x + r_ * math.cos(math.radians(a_)), y + r_ * math.sin(math.radians(a_))) for a_ in range(0, 360, 60)], closed=True, fc="white", ec=FD, lw=.8, zorder=20))
    ax.text(x, y, str(n), fontsize=4.4, color=FD, ha="center", va="center", fontweight="bold", zorder=21, gid=f"keynote:{n}")


# ---------------------------------------------------------------------------------------------- plan sheets
ELAB = {(4, "208"): ((15.2, 8.35, None), (11.4, 8.95, (12.98, 9.05))), (3, "105"): ((23.1, 5.4, None), (22.45, 6.9, None))}    # a crowded closet: its name's spot (lighting, power plan) kept free first; power: next door, with a leader


def elab(fl, r, light=True):
    """A reserved room-name spot: (x, y, box, text)."""
    x, y, _to = ELAB[(fl, r["no"])][0 if light else 1]; t = f"{r['name'].split(' (')[0]}  {r['no']}".replace("Mechanical", "Mech.").replace("mechanical", "mech."); w = .135 * len(t) + .2
    return x, y, box(x - w / 2, y - .2, x + w / 2, y + .2), t


def room_labels(fl, ax, free, add, lead_spot=None, draw_lead=None, light=True):
    """Room name and number: at the plan's label point if clear, else the nearest clear spot in the room."""
    for r in b.LV[fl]["rooms"]:
        if r["kind"] == "closet" or q.skip(r): continue
        if ELAB.get((fl, r["no"]), (None, None))[0 if light else 1]:
            x, y, bb, t = elab(fl, r, light); to_ = ELAB[(fl, r["no"])][0 if light else 1][2]
            ax.text(x, y, t, fontsize=3.6, color="#7a818a", ha="center", va="center", zorder=13, fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=.6, alpha=.92))
            if to_ and draw_lead:
                e0 = LineString([(x, y), to_]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x, y)
                draw_lead(LineString([(e0.x, e0.y), to_])); ax.add_patch(Circle(to_, .05, fc=FD, ec="none", zorder=13.6))
            continue
        x0, y0, x1, y1 = r["rects"][0]; t = f"{r['name'].split(' (')[0]}  {r['no']}"; w = .135 * len(t) + .2
        short = t.replace("mechanical", "mech.").replace("Mechanical", "Mech."); ws = .135 * len(short) + .2
        grid_ = [(x0 + (x1 - x0) * fx_, y0 + (y1 - y0) * fy_) for fx_ in (.5, .35, .65, .2, .8, .27, .73, .12, .88) for fy_ in (.5, .35, .65, .2, .8, .27, .73, .12, .88)]
        cand = [r["lab"]] + sorted(grid_, key=lambda p_: math.dist(p_, r["lab"]))
        room = box(x0, y0, x1, y1).buffer(.2); done = False; at = None
        small = q.shape_of(fl, r["no"]).area < 25                 # closet-size: the short name on every sheet, outside with a leader before crossing outlines
        if small: t, w = short, ws
        for t_, w_ in ((t, w), (short, ws)) if short != t else ((t, w),):
            for lvl in ((3,) if small else (3, 2)):
                for x, y in cand:
                    bb = box(x - w_ / 2, y - .2, x + w_ / 2, y + .2)
                    if room.contains(bb) and free(bb, lvl): at = (x, y, bb); break
                if at: break
            if at: t, w = t_, w_; break
        if at is None: t, w = short, ws
        if at is None and lead_spot:                              # a closet full of equipment: the name just outside, with a leader
            S = q.shape_of(fl, r["no"]); eq_ = S.difference(unary_union(list(hard_fixtures(fl)) + list(body_fixtures(fl))).buffer(.1))
            g_ = max(getattr(eq_, "geoms", [eq_]), key=lambda g: g.area) if not eq_.is_empty else S
            c_ = g_.representative_point(); sp = lead_spot((c_.x, c_.y), w, .4, reach=(1.2, 1.6, 2.0, 2.5, 3.0, 3.6, 4.2), cross_walls=True)
            if sp: x, y, bb, ld = sp; draw_lead(ld); at = (x, y, bb)
        for lvl in (2, 1):
            if at is not None: break
            for x, y in cand:
                bb = box(x - w / 2, y - .2, x + w / 2, y + .2)
                if room.contains(bb) and free(bb, lvl): at = (x, y, bb); break
        if at:
            x, y, bb = at
            ax.text(x, y, t, fontsize=3.6, color="#7a818a", ha="center", va="center", zorder=13, fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=.6, alpha=.92)); add(bb)


def feeder_route(fl):
    """Feeder routes on each level, as polylines in plan feet (drawn heavy dashed): in the ceiling, or in the chase."""
    if fl == 3:
        mx, my = meter_pos(); fy = 2.95
        return [([(mx, my + .3), (mx, fy), (22.2, fy), (22.2, 2.55)], "A"), ([(22.2, fy), (21.0, fy), (21.0, FEEDER_UP[1]), FEEDER_UP], "BC")]
    r_ = FEEDER_UP                                                  # B and C rise in the chase at the same point on every level
    if fl == 4:
        return [([r_, (r_[0], 10.3), (16.3, 10.3), (16.3, 12.42)], "B")]
    if fl == 5:
        return [([r_, (r_[0], 6.6), (16.4, 6.6), (16.4, 2.35), (15.45, 2.35)], "C")]
    return []


PANEL_NOTE = {3: ("PANEL A", (22.2, 3.25)), 4: ("PANEL B", (14.9, 12.4)), 5: ("PANEL C", (14.2, 2.35))}
PANEL_NOTE_AT_L = {4: (15.05, 13.2), 5: (14.3, 1.5)}                                # lighting plans: below, so the home run can point at the panel


def meter_pos():
    """Meter stack on the east wall, north end (the left side seen from Forest Ave): plan point outside the wall on level 3."""
    x = 29.4; return x, ext_face(3, x=x) - .55


LIGHT_K = {"R6", "R6W", "C", "CL", "M", "F", "EX", "WL", "SD", "SC", "S"}
KEYN_P = {3: [("Meter stack, 3 positions with a meter-main breaker each (" + _mains() + "), on the east wall at the north end (the left side seen from Forest Ave), where the meters are today. "
               "Internet entry box beside it. See E-004.", (29.4, -3.6), "MTR"),
              ("Heat pump circuits HP-A (panel A), HP-B (B), HP-C (C): with the line sets in this ceiling to junction box J at the south wall, "
               "through the wall to the shutoffs at the deck's west end (E-201). No outdoor receptacles.", (3.6, 21.8), "JC"),
              ("Lower flat is partly below grade: its receptacles are GFCI protected as a basement (210.8(A)(5)); dual-function breakers.", (8.0, 8.4), "GEN"),
              ("Old electrical panel in the old laundry: removed. Its cables are not reused.", (27.8, 10.3), "GEN"),
              ("Feeders in the lower flat's ceiling: A to panel A; B and C to the conduit-up mark inside the old chimney's footprint, then up the chase (E-004).", (23.4, 5.4), "FDR:BC")],
          4: [("Feeder B rises in the old chimney chase and runs in the hall ceiling to panel B; feeder C continues up the chase to the upper flat "
               "(E-004). Firestop the chase at every floor.", (19.6, 9.4), "FDR:B:0"),
              (f"HP-B's circuit ({q.AC['B']['mocp']} A, 2-pole GFCI) runs from panel B down the chase to the lower flat's ceiling, then to its shutoff (E-201).", (19.2, 6.4), "CH"),
              ("Stair hall 213 belongs to the upper flat: its receptacle and heater EWH-1 (1,000 W, 240 V) are on panel C.", (25.0, 25.2), "EWH"),
              ("Laundry recess: the washer and dryer receptacles stay open to the passage; no doors.", (21.2, 15.4), "D:209")],
          5: [("Panel C on the living room wall. Feeder C comes up the chase and down the closet wall. Keep 30 x 36 in. clear in front; no furniture.", (12.6, 4.2), "PANEL"),
              (f"HP-C's circuit ({q.AC['C']['mocp']} A, 2-pole GFCI) runs down the chase to the lower flat's ceiling, then to its shutoff (E-201).", (21.8, 8.2), "CH")],
          6: [("Attic circuits are on panel C (main floor): cables come up the chase.", (17.3, 4.4), "CH")]}
KEYN_L = {3: [("Every switch on the latch side of its door, never in a door's swing or behind an open door: each checked against every door (E-001). "
               "Each bedroom and its bath on their own lighting circuit; the rest of the flat and all smoke / CO alarms on the common one.", (6.0, 3.5), "GEN"),
              ("Exterior light at the deck door on this flat's lighting circuit; dusk to dawn.", (2.6, 17.0), "EXL")],
          4: [("Stair hall 213 belongs to the upper flat: its lights and alarm are on panel C. 3-way pair: this S3 at the door and the second S3 "
               "of hall 306's bank at the top of the stair (E-103).", (25.0, 25.2), "S:213"),
              ("Stair to the upper flat: no ceiling over its flights and landing (open to the floor above). Four R6 in the hall's ceiling, none over the opening; "
               "two LED wall lights on the well's walls, 7'-0\" over the landing or tread below: WL-4 on the landing's end wall east of the window, WL-5 on the "
               "bath-side wall over flight B. Same 3-way pair. Boxes on the wall framing.", (18.4, 20.4), "WL:213"),
              ("Every switch on the latch side of its door, clear of every door swing (checked against every door, E-001). Bedroom + bath "
               "circuits as on E-101.", (7.0, 22.0), "GEN")],
          5: [("Open kitchen / living / hall: one switch bank at the bath wall for living and kitchen lights (the stacked W/D is in the kitchen).", (11.6, 15.0), "S:301"),
              ("Stair to the attic: 3-way pair, this S3 at the bottom and the S3 in stair hall 405 at the top (E-104), on the common lighting circuit. The second S3 in hall 306's "
               "bank pairs with the S3 at stair hall 213's door (E-102).", (22.6, 22.6), "S:312"),
              ("Attic stair: no ceiling over its landing or upper flight (open to the attic). R6 over the lower flight; three LED wall lights WL on the well's "
               "walls, each 7'-0\" over the treads or landing below it: WL-1 on the landing's end wall clear of the window, WL-2 and WL-3 on the "
               "side walls of the upper flight. Boxes on the attic's wall framing.", (19.0, 25.6), "WL:312"),
              ("Bedrooms 303 and 304 (no bath of their own): their lights share one bedroom lighting circuit.", (27.0, 6.0), "GEN"),
              ("Bath 305 (shared): its fan / light is fed through a GFCI dead-front (GF) in this switch box; the common lighting circuit stays AFCI for "
               "the smoke / CO alarms.", (12.0, 22.0), "S:305")],
          6: [("Bath fan / lights ducted to the outside through the gable or roof, not into the eave.", (17.3, 4.4), "F:403"),
              ("Attic stair: 3-way pair, this S3 at the top and the S3 by stair 312 at the bottom (E-103): the stair's R6 and its three wall lights WL in the well.", (19.5, 19.5), "S:405"),
              ("Baths: one fan / light combo in the middle of the ceiling, LED anti-fog mirror on the vanity wall; 3-gang switch at the door: light, mirror, fan boost.", (9.0, 13.0), "GEN")]}
TITLE = {3: "Lower flat", 4: "Middle flat", 5: "Upper flat main floor", 6: "Attic"}


def panel_pt(fl):
    """Where a level's home runs point: its flat's panel on the level, else the chase (attic, the upper flat's stair hall)."""
    for f in b.LV[fl]["fx"]:
        if f[0] == "panel": return ((f[1] + f[3]) / 2, (f[2] + f[4]) / 2), FLAT_OF[fl]
    c = b.CHIMNEY; return ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), None


DOORBELL = {3: dict(button=["100"], chime=["107"]), 4: dict(button=["200", "208"], chime=["207"]), 5: dict(chime=["306"])}


def level_extras(fl):
    """Devices added to a level's power plan beyond the rooms' outlets: the stair-hall heater, each flat's network box, the heat pumps' junction box."""
    import b390_mr as mr
    out = []
    if fl == 4:
        h = mr.layout(4)["heater"][0]; out.append(dev("H", *h["p"], n=h["n"], flat="C", ckt="EWH", room="213", lab="EWH-1"))
    for f in b.LV[fl]["fx"]:
        if f[0] == "panel":
            x0, y0, x1, y1 = f[1:5]; n = (f[5], 0) if x0 == x1 else (0, f[5]); tx, ty = -n[1], n[0]
            hl = max(abs(x1 - x0), abs(y1 - y0)) / 2 + .75; cx, cy = (x0 + x1) / 2 + tx * hl, (y0 + y1) / 2 + ty * hl
            hl2 = hl - .4; ox, oy = (x0 + x1) / 2 - tx * hl2, (y0 + y1) / 2 - ty * hl2       # doorbell transformer right beside the panel, its other side
            if bad_spot(fl, cx, cy) and not beside_tall(fl, cx, cy):                        # the network box behind a door: swap the two sides
                cx, cy, ox, oy = (x0 + x1) / 2 - tx * hl, (y0 + y1) / 2 - ty * hl, (x0 + x1) / 2 + tx * hl2, (y0 + y1) / 2 + ty * hl2
            out.append(dev("N", cx, cy, n=n, flat=FLAT_OF[fl], ckt="", room="", lab="NET"))
            out.append(dev("TR", ox, oy, n=n, flat=FLAT_OF[fl], ckt="", room=""))
    for no in DOORBELL.get(fl, {}).get("chime", []):                                          # chime in the flat's hall
        r = next(r_ for r_ in b.LV[fl]["rooms"] if r_["no"] == no); (px, py), n = snap(fl, *r["lab"])
        px, py = settle(fl, (px, py), n, .45, avoid=[(d_["x"], d_["y"]) for d_ in all_devices()[fl][0]])
        out.append(dev("CH", px, py, n=n, flat=flat_of(fl, r), ckt="", room=no))
    for tag in DOORBELL.get(fl, {}).get("button", []):                                       # push button outside each entrance, latch side
        d = next(d_ for d_ in b.LV[fl]["doors"] if d_[0] == tag); _t, axis, w, a0, a1, hinge, swing = d[:7]
        along = a1 + 1.2 if hinge == "lo" else a0 - 1.2; x, y = (w - swing * 1.2, along) if axis == "v" else (along, w - swing * 1.2)
        if (fl, tag) in PB_AT: (px, py), n = PB_AT[(fl, tag)]
        else: (px, py), n = snap(fl, x, y); px, py = settle(fl, (px, py), n, .45)
        out.append(dev("PB", px, py, n=n, flat="C" if (fl == 4 and tag == "208") else FLAT_OF[fl], ckt="", room="ext"))
    if fl == 3:
        pm = [tuple(map(float, p_)) for p_ in mr.layout(3)["ls_main"]["path"]]            # chase drop -> ceiling -> sleeve in the south wall
        jx, jy = pm[-2][0], pm[-2][1] - .9                                                   # J in the ceiling 0.9 ft in from the sleeve's wall
        pa = [(21.6, 2.75), (21.6, pm[1][1]), pm[1]]                                         # HP-A from panel A joins the line-set route
        out.append(dev("JC", jx, jy, flat="A", ckt="", room="", path=pm[:-2] + [(jx, jy)], path_a=pa))
    return out


def circuit_runs(fl, D, kinds=("R", "G", "D", "Q", "WP", "J", "H")):
    """Circuits on a level as chains: [(flat, key, [devices in wiring order], home-run target)], each starting at the device nearest its panel."""
    (px, py), fa_here = panel_pt(fl); grp = {}
    for d in D:
        if d["k"] in kinds and d["ckt"]: grp.setdefault((d["flat"], d["ckt"]), []).append(d)
    ch = ((b.CHIMNEY[0] + b.CHIMNEY[2]) / 2, (b.CHIMNEY[1] + b.CHIMNEY[3]) / 2); out = []          # inside the shaft on every level
    def cost(a_, c_):                                     # wire within a room first: a run to another room counts double
        return math.dist((a_["x"], a_["y"]), (c_["x"], c_["y"])) * (1.0 if a_.get("room") == c_.get("room") else 2.0)
    for (fa, key), ds in sorted(grp.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        tgt = (px, py) if fa == fa_here else ch
        start = min(ds, key=lambda d: math.dist((d["x"], d["y"]), tgt)); done = [start]; rest = [d for d in ds if d is not start]; edges = []
        while rest:                                       # a tree, as an electrician wires it: each device fed from its nearest wired neighbour
            a_, c_ = min(((a_, c_) for a_ in done for c_ in rest), key=lambda e_: cost(*e_))
            edges.append((a_, c_)); done.append(c_); rest.remove(c_)
        out.append((fa, key, [start] + [c_ for _a, c_ in edges], tgt, edges))
    return out


def conductors(fa, key):
    """(hots, neutral) of a circuit, for the home-run ticks."""
    if key in ("RNG", "DRY"): return 2, True
    if key in ("AC", "AH", "EWH", "WH"): return 2, False
    return 1, True




TIPS = []


class Keep:
    """Shapes text keeps off, with a spatial index."""
    def __init__(self, g=()): self.g = [x for x in g if x is not None and not x.is_empty]; self.t = None
    def add(self, g):
        if g is not None and not g.is_empty: self.g.append(g); self.t = None
    def hit(self, bb):
        if not self.g: return False
        if self.t is None: self.t = shapely.STRtree(self.g)
        return len(self.t.query(bb, predicate="intersects")) > 0


def arc_line(p0, p1, rad, t0=.04, t1=.96, n=24):
    """The arc a wire or switch leg is drawn as (matplotlib's arc3: a quadratic Bezier), as a line."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]; cx_, cy_ = (p0[0] + p1[0]) / 2 + rad * dy, (p0[1] + p1[1]) / 2 - rad * dx
    return LineString([((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * cx_ + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * cy_ + t * t * p1[1]) for t in np.linspace(t0, t1, n)])


HARD_FX = ("range", "wc", "wh", "twh", "furnace", "tub")        # "furnace": the air handler's fixture key
BODY_FX = ("fridge", "washer", "dryer", "wdstack")                # plain appliance boxes: a tag may sit on one when nothing nearer is clear


@lru_cache(None)
def body_fixtures(fl):
    return tuple(b._fx_geom(f).buffer(.03) for f in b.LV[fl]["fx"] if f[0] in BODY_FX)


@lru_cache(None)
def hard_fixtures(fl):
    """Fixtures no tag or label may sit on: toilets, ranges (burners), heaters, air handlers, appliances, tubs, and the basins of sinks and vanities."""
    from shapely import affinity
    out = []
    for f in b.LV[fl]["fx"]:
        if f[0] in HARD_FX: out.append(b._fx_geom(f).buffer(.03))
        elif f[0] == "van":
            x0, y0, x1, y1 = f[1:5]; bw = b.van_bowls(f); lng = (y1 - y0) > (x1 - x0)          # one basin per bowl (a double vanity: two)
            for bx_, by_ in bw: out.append(affinity.scale(Point(bx_, by_).buffer(1), (x1 - x0) * (.3 if lng or len(bw) == 1 else .3 / len(bw)), (y1 - y0) * (.3 if not lng or len(bw) == 1 else .3 / len(bw))))
        elif f[0] == "sinkbase":
            x0, y0, x1, y1 = f[1:5]; out.append(box(x0 + .22 * (x1 - x0), y0 + .17 * (y1 - y0), x0 + .78 * (x1 - x0), y0 + .83 * (y1 - y0)))
    return tuple(out)


@lru_cache(None)
def soft_lines(fl):
    """Lines a label should not cross: fixture and cabinet outlines, door swings and bifolds."""
    L = b.LV[fl]; out = [b._fx_geom(f).boundary.buffer(.035) for f in L["fx"] if f[0] != "panel"]
    out += [b._swing_geom(d) for d in L["doors"]] + door_swings(fl)           # the arc, the leaf and the swing's area
    for d in L["doors"]:                                          # the opening itself
        w0, a0, a1 = d[2:5]; out.append(box(a0, w0 - .3, a1, w0 + .3) if d[1] == "h" else box(w0 - .3, a0, w0 + .3, a1))
    for bf in L["bifolds"]:
        out.append(box(bf[3], min(bf[2], bf[2] + .5 * bf[5]), bf[4], max(bf[2], bf[2] + .5 * bf[5])) if bf[1] == "h" else
                   box(min(bf[2], bf[2] + .5 * bf[5]), bf[3], max(bf[2], bf[2] + .5 * bf[5]), bf[4]))
    out += [LineString(a).buffer(.04) for a in b.geom(fl)["arcs"] if len(a) >= 2]
    return tuple(out)


def sym_shape(d):
    """The ground a device symbol covers on the plan (text and wires keep off it)."""
    k, x, y = d["k"], d["x"], d["y"]; nx, ny = d["n"]; tx, ty = -ny, nx
    P = lambda o, t=0: (x + nx * o + tx * t, y + ny * o + ty * t)
    if k in ("R", "G", "D", "WP", "Q"): return Point(P(.4)).buffer(.3).union(LineString([P(0), P(.82)]).buffer(.16))
    if k in ("J", "JC"): return Point(x, y).buffer(.33)
    if k in ("X", "TR"): return box(x - .33, y - .33, x + .33, y + .33)
    if k == "P": h = d.get("half", .6); return Polygon([P(dd, e) for e, dd in ((-h, -.05), (h, -.05), (h, .3), (-h, .3))]).buffer(.05)
    if k == "S": return LineString([P(0), P(.25)]).buffer(.12)
    if k in ("R6", "R6W"): return Point(x, y).buffer(.28)
    if k == "C": return Point(x, y).buffer(.37)
    if k == "CL": return Point(x, y).buffer(.23)
    if k == "M": h = d.get("half", .9) * .72; return Polygon([P(dd, e) for e, dd in ((-h, .04), (h, .04), (h, .2), (-h, .2))]).buffer(.05)
    if k == "F": return box(x - .42, y - .42, x + .42, y + .42)
    if k == "EX": return Point(x, y).buffer(.35)
    if k == "WL": return Point(P(.36)).buffer(.27).union(LineString([P(0), P(.2)]).buffer(.08))
    if k in ("SD", "SC"): return Point(x, y).buffer(.46 if k == "SC" else .4)
    if k == "T": return Polygon([P(0), P(.5, -.28), P(.5, .28)]).buffer(.06)
    if k == "H": return Polygon([P(dd, e) for e, dd in ((-.62, .02), (.62, .02), (.62, .34), (-.62, .34))]).buffer(.05)
    if k in ("N", "TEL"): return box(x - .48, y - .31, x + .48, y + .31)
    if k == "AC": return box(x - 1.3, y - 1.3, x + 1.3, y + 1.3)
    if k == "PB": return Point(P(.25)).buffer(.2)
    if k == "CH": return Point(P(.4)).buffer(.35)
    if k == "MTR": return box(x - 1.55, y - .36, x + 1.55, y + .36)
    return Point(x, y).buffer(.3)


WALLB = [None]                                                    # the walls widened 0.2 ft: a home run along a wall face sits in this
WIRES_ = [[]]                                                     # the sheet's wires and legs (set by plan_sheet)
OPEN_ = [[]]                                                      # door openings and swings (set by plan_sheet)


WH_J = {3: (.5, -.15), 4: (-.2, .5), 5: (-.35, .45)}          # each heater's J, from the tank centre (ft): lower toward the aisle, middle and upper toward the doors
HR_AIM = {(3, "A", "WH"): (22.8, 7.2), (4, "B", "WH"): (14.5, 11.5), (5, "C", "WH"): (18.0, 14.6), (4, "B", "AH"): (13.4, 11.5), (4, "B", "MECH"): (15.6, 11.5), (3, "A", "DRY"): (23.5, 4.5), (3, "A", "WSH"): (23.5, 3.2)}      # closet 208: the air handler's home run straight out its door, leaving the door's east half to WH-B's


def _hr_pick(p, tgt, own, walls, fxb, syms, arrows, texts, inside=None, hard=()):
    """A home run's arrow: pointing about toward the panel, the direction and length that cross the fewest walls, appliances,
    symbols, other arrows and text (a drafter's judgement, as done in Revit by dragging the arrow)."""
    th0 = math.atan2(tgt[1] - p[1], tgt[0] - p[0]); best = None
    for dd, L_ in [(d_, l_) for d_ in (0, 15, -15, 30, -30, 45, -45, 60, -60, 75, -75, 95, -95, 120, -120, 150, -150, 180) for l_ in (1.7, 1.45, 1.25)] + \
            [(d_, 1.0) for d_ in (0, 15, -15, 30, -30, 45, -45, 60, -60, 75, -75)]:        # past 75 degrees only when walls leave no choice
        if L_ == 1.0 and best[0] < 14: break                                                 # a short arrow only where every normal one is blocked
        th = th0 + math.radians(dd); u = (math.cos(th), math.sin(th))
        if True:
            seg = LineString([(p[0] + u[0] * .35, p[1] + u[1] * .35), (p[0] + u[0] * (L_ + .35), p[1] + u[1] * (L_ + .35))]); body = seg.buffer(.08)
            full = LineString([(p[0] + u[0] * .02, p[1] + u[1] * .02), seg.coords[-1]])                  # from the device itself: no jumping a wall
            pen = 100 * full.intersection(walls).length + 1.5 * sum(seg.intersection(f_).length for f_ in fxb) + 4 * sum(seg.intersection(h_).length for h_ in hard)
            if inside is not None and not inside.contains(Point(seg.coords[-1])): pen += 200          # never out of the building
            pen += 8 * sum(body.intersects(a_) for a_ in arrows) + 5 * sum(body.intersects(s_) for i_, s_ in syms if i_ != own)
            tip_ = seg.coords[-1]
            pen += 15 * any(h_.contains(Point(tip_)) for h_ in hard)                                    # not ending on a range, toilet or heater
            pen += 8 * any(o_.contains(Point(tip_)) for o_ in OPEN_[0])                                 # nor in a doorway or a door's swing
            tk_ = LineString([(p[0] + u[0] * .6, p[1] + u[1] * .6), (p[0] + u[0] * 1.25, p[1] + u[1] * 1.25)]).buffer(.16)
            pen += 8 * sum(tk_.intersects(t_) for t_ in texts)                                          # its conductor ticks clear of text
            pen += 8 * (walls.distance(Point(tip_)) < .45) + 6 * seg.intersection(WALLB[0]).length / seg.length   # room for its tag; not along a wall face
            pen += 6 * any(Point(tip_).buffer(.3).intersects(s_) for i_, s_ in syms if i_ != own)       # not pointing at another device
            pen += 6 * sum(Point(tip_).buffer(.2).intersects(w_) for w_ in WIRES_[0]) + 1 * sum(body.intersects(w_) for w_ in WIRES_[0])   # head clear of wires
            pen += 8 * sum(body.intersects(t_) for t_ in texts) + .04 * abs(dd) + (6 if abs(dd) > 75 else 0) + 1.0 * (1.7 - L_) + \
                4 * sum(1 for o_ in TIPS if math.dist(tip_, o_) < 1.3)
            if best is None or pen < best[0]: best = (pen, u, L_, body)
    return best[1:]


def switch_labels(fl, D, legs):
    """Where each switch's gang label goes: in front of the switch if that spot is clear, else beside it: never on an appliance,
    toilet or basin, across a fixture outline or door swing, on another symbol or label, or across the switch's own legs."""
    HF_ = unary_union(list(hard_fixtures(fl)) + list(body_fixtures(fl))); SL_ = unary_union(list(soft_lines(fl))); W_ = solid(fl).buffer(-.03)
    OTH = unary_union([sym_shape(o) for o in D if o["k"] != "S"]); own_legs = {}
    for p, q_, _no in legs: own_legs.setdefault((round(p[0], 3), round(p[1], 3)), []).append(arc_line(p, q_, .22))
    done = []
    for d in D:
        if d["k"] != "S": continue
        g = d.get("gang", ["S"]); w = .29 * len(g) - .1; h = .27; nx, ny = d["n"]; tx, ty = -ny, nx
        P = lambda o, t=0: (d["x"] + nx * o + tx * t, d["y"] + ny * o + ty * t)
        side = abs(tx) * w / 2 + abs(ty) * h / 2 + .18                   # half the label along the wall, plus a gap
        mine = own_legs.get((round(d["x"], 3), round(d["y"], 3)), []); best = None
        for o, t_, pen0 in ((.62, 0, 0), (.42, side, .6), (.42, -side, .6), (.9, 0, .5), (.7, side, .9), (.7, -side, .9), (1.15, 0, 1.0),
                            (.42, 2 * side, 1.3), (.42, -2 * side, 1.3), (1.15, side, 1.4), (1.15, -side, 1.4), (1.5, 0, 1.6)):
            c = P(o, t_); bb = box(c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2)
            if bb.intersects(W_): continue
            pen = pen0 + 10 * bb.intersects(HF_) + 3 * bb.intersects(SL_) + 4 * bb.intersects(OTH) + 1.5 * sum(bb.intersects(l_) for l_ in mine) + \
                5 * any(bb.intersects(o_) for o_ in done)
            if best is None or pen < best[0]: best = (pen, c, bb)
        if best: d["lab_at"] = best[1]; done.append(best[2])


def example_tag(fl, light):
    """A circuit tag that really is on the sheet, for its 'This sheet' note: the common one where present."""
    D0, _l = all_devices()[fl]; ks = [k for k in (LIGHT_KINDS if light else POWER_KINDS)]
    on = [(d["flat"], d["ckt"]) for d in D0 if d["k"] in ks and d.get("ckt")]
    pref = [c for c in on if c[1] == ("LTC" if light else "LIV")]
    fa_, key = (pref or on or [(FLAT_OF[fl], "LTC" if light else "LIV")])[0]
    return ckt_no(fa_, key)


LIGHT_KINDS = ("R6", "R6W", "C", "CL", "M", "F", "EX", "WL", "SD", "SC")
POWER_KINDS = ("R", "G", "D", "Q", "WP", "J", "H")


def plan_sheet(pdf, number, fl, mode="power"):
    light = mode == "light"; L = b.LV[fl]; D0, legs = all_devices()[fl]; fa = FLAT_OF[fl]
    D = [dict(d) for d in D0 if (d["k"] in LIGHT_K) == light or d["k"] == "P"] + ([] if light else level_extras(fl))
    title = TITLE[fl] + (": lighting plan" if light else ": power plan")
    if light:
        sw = sum(1 for d in D if d["k"] == "S"); bad = switch_check(fl)
        notes = [("This sheet", [f"Lights, switches and alarms for {L['name'].lower()}." if fl < 5 else "Upper flat: all on panel C (main floor).",
                                 "Fixtures of one circuit are wired together;", "the home run is tagged panel-circuit", f"({example_tag(fl, True)}). Dashed: switch legs.",
                                 "Receptacles: the power plan (E-11x).", "Switches 48 in. to the center."]),
                 ("Switch check", [f"{sw} switches on this level; {len(bad)} in a", "door's swing or behind an open door.", "Each sits on the latch side of its door,",
                                   "or the nearest clear wall where the", "latch side has no wall."])]
    else:
        notes = [("This sheet", [f"Receptacles and power for {L['name'].lower()}." if fl < 5 else "Upper flat: all on panel C (main floor).",
                                 "Devices of one circuit are wired together;", "the home run is tagged panel-circuit", f"({example_tag(fl, False)}), ticks = conductors.",
                                 "Mounting: receptacles 16 in., counters 44 in.,", "panels 6 ft to the top breaker."]),
                 ("Rules used", ["Receptacles: no point on a wall more than", "6 ft from one (210.52(A)); hallways 10 ft", "or longer get one (210.52(H)); bath within",
                                 "3 ft of the basin (210.52(D))."] +
                  (["Counter outlets every 4 ft or less", "(210.52(C)), alternating over the flat's", "3 or 4 counter circuits (20 A): two air", "fryers and a kettle can run at once."] if fl != 6 else []) +
                  ["GFCI / AFCI at the breaker: panel", "schedules E-005 to E-007."])]
    fig, bg, ax = b.bsheet(number, title, fl, notes, sub=f"Rear building · {L['name'].lower()}", view=VIEW[fl])
    b.draw_base(ax, fl, "trade", labels=False)
    for f in L["fx"]:                                             # equipment shown dashed is being taken out: say so
        if f[0] == "xequip" and len(f) > 5 and not f[5]:
            ax.text((f[1] + f[3]) / 2, (f[2] + f[4]) / 2, "existing equipment: remove", fontsize=3.0, color="#8a9099", ha="center", va="center", zorder=6.1, gid="own")
    if light: switch_labels(fl, D, legs)
    for d in D: sym(ax, dict(d, labels=False) if d["k"] in ("Q", "G", "D") else d)
    ax.text(*q.stack_of(fl), "DS", fontsize=2.2, color="#555", ha="center", va="center", zorder=9.7, fontweight="bold")      # the drain stack
    kinds = ("R6", "R6W", "C", "CL", "M", "F", "EX", "WL", "SD", "SC") if light else ("R", "G", "D", "Q", "WP", "J", "H")
    runs = circuit_runs(fl, D, kinds); LEGS_ = []
    if light:
        sws = {(round(d["x"], 3), round(d["y"], 3)) for d in D if d["k"] == "S"}
        for p, q_, _no in legs:
            if (round(p[0], 3), round(p[1], 3)) in sws: leg(ax, p, q_); LEGS_.append((p, q_))
    else:
        if fl == 3:
            mx, my = meter_pos(); sym(ax, dict(k="MTR", x=mx, y=my, n=(0, -1)))
            ax.add_patch(Rectangle((mx - 1.5, my - 3.3), 3.0, 3.0, fill=False, ec=FD, lw=.5, ls=(0, (3, 2)), zorder=9))
            ax.text(mx, my - 2.0, "METERS\n" + "/".join(str(q.MAIN[k]) for k in "ABC") + " A", fontsize=3.4, color=FD, ha="center", va="center", zorder=12, linespacing=1.1, fontweight="bold")
            sym(ax, dict(k="TEL", x=mx - 2.4, y=my + .25, n=(0, -1)))
            jc = next(d for d in D if d["k"] == "JC")
            for pth in (jc["path"], jc["path_a"]):
                ax.plot([p[0] for p in pth], [p[1] for p in pth], color=FD, lw=1.0, ls=AC_LS, zorder=9.4)
            pth = jc["path"]; i_ = max(range(len(pth) - 1), key=lambda i: math.dist(pth[i], pth[i + 1])); (a0, b0), (a1, b1) = pth[i_], pth[i_ + 1]
            ang = math.degrees(math.atan2(b1 - b0, a1 - a0)); ang = ang - 180 if abs(ang) > 90 else ang
            ax.text((a0 + a1) / 2, (b0 + b1) / 2, f"HP-A {ckt_no('A', 'AC')} · HP-B {ckt_no('B', 'AC')} · HP-C {ckt_no('C', 'AC')}", fontsize=3.2, color=FD,
                    ha="center", va="center", rotation=ang, zorder=12, fontweight="bold", bbox=dict(fc="white", ec="none", pad=.6))
        for pts, lab in feeder_route(fl):
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=FD, lw=1.6, ls=(0, (4, 1.6)), zorder=9.5, solid_capstyle="butt")
        if fl in (4, 5):
            c = b.chase_outline(fl); ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec=FD, lw=.6, ls=(0, (1.5, 1.5)), zorder=9.4))
        if fl in (3, 4): feeder_up(ax, *FEEDER_UP)                 # conduits turning up: B and C (lower flat), C (middle flat)
    if fl in PANEL_NOTE:
        t, (x, y) = PANEL_NOTE[fl]; x, y = PANEL_NOTE_AT_L.get(fl, (x, y)) if light else (x, y); ax.text(x, y, t, fontsize=4.0, color=FD, ha="center", va="center", fontweight="bold", zorder=14,
                                            bbox=dict(fc="white", ec="none", pad=.8))
    tips = []; fig.canvas.draw(); rend = fig.canvas.get_renderer(); inv = ax.transData.inverted()
    def ext(t):
        bb = t.get_window_extent(rend); (u0, v0), (u1, v1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1))
        return box(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))
    from shapely import affinity
    busy = unary_union([sym_shape(d) for d in D] + [arc_line(p_, q_, .22).buffer(.04) for p_, q_ in LEGS_]); wl_ = solid(fl).buffer(-.03)
    for t in ax.texts:                                            # the floor plan's own small labels (UP, W, D ...) off the electrical symbols
        if not (t.get_zorder() < 7 or t.get_gid() == "own") or t.get_text() not in ("UP", "DN", "W", "D", "F", "REF", "DW", "WH", "W/D\nstacked", "existing equipment: remove"): continue
        bb = ext(t)
        if not bb.intersects(busy): continue
        x, y = t.get_position(); fx_ = next((box(*f[1:5]) for f in L["fx"] if len(f) >= 5 and all(isinstance(v, (int, float)) for v in f[1:5]) and box(*f[1:5]).contains(Point(x, y))), None)
        for dx, dy in ((0, .35), (0, -.35), (.35, 0), (-.35, 0), (0, .6), (0, -.6), (.6, 0), (-.6, 0), (.45, .45), (-.45, .45), (.45, -.45), (-.45, -.45), (0, .9), (0, -.9), (.9, 0), (-.9, 0)):
            nb = affinity.translate(bb, dx, dy)
            if not nb.intersects(busy) and not nb.intersects(wl_) and (fx_ is None or fx_.contains(nb)): t.set_position((x + dx, y + dy)); break
    texts0 = [ext(t) for t in ax.texts if t.get_text().strip()] + [elab(fl, r_, light)[2] for r_ in b.LV[fl]["rooms"] if ELAB.get((fl, r_["no"]), (None, None))[0 if light else 1]]
    walls_ = solid(fl).buffer(-.03); fxb = [box(*f[1:5]).buffer(-.08) for f in L["fx"] if f[0] != "panel" and len(f) >= 5 and all(isinstance(v, (int, float)) for v in f[1:5])]
    FXH = hard_fixtures(fl); SOFT = soft_lines(fl)                # text never on these: toilets, ranges, heaters, air handlers, tubs, basins; nor across outlines / swings
    shp = {id(d): sym_shape(d) for d in D}
    syms = [(id(d), shp[id(d)]) for d in D]
    if fl in (3, 4) and not light: syms.append((0, Point(*FEEDER_UP).buffer(.3)))
    routes = [] if light else [LineString(pts).buffer(.12) for pts, _l in feeder_route(fl)] + \
        ([LineString(pth).buffer(.1) for d in D if d["k"] == "JC" for pth in (d["path"], d["path_a"])] if fl == 3 else [])     # feeders and the heat pump routes
    arrows = []; inside_ = q.interior_of(fl).buffer(-.3); TIPS.clear(); WALLB[0] = walls_.buffer(.2); WIRES_[0] = []
    OPEN_[0] = door_swings(fl) + [box(a0, w0 - .3, a1, w0 + .3) if ax_ == "h" else box(w0 - .3, a0, w0 + .3, a1) for _t, ax_, w0, a0, a1, *_r in L["doors"]]
    inner = q.interior_of(fl).buffer(.1)
    WIRES = [arc_line(p_, q_, .22).buffer(.05) for p_, q_ in LEGS_]
    for fa_, key, chain, tgt, edges in runs:
        for a_, c_ in edges:                                      # each arc bows the way that misses other devices and labels and stays in the building
            p0, p1 = (a_["x"], a_["y"]), (c_["x"], c_["y"]); best = None
            for rad in (.18, -.18, .3, -.3, .45, -.45, .08, -.08, .6, -.6):
                curve = arc_line(p0, p1, rad, .12, .88)
                pen = 10 * sum(curve.intersects(g_) for i_, g_ in syms if i_ not in (id(a_), id(c_))) + 6 * sum(curve.intersects(t_) for t_ in texts0) + \
                    3 * sum(curve.intersects(w_) for w_ in WIRES) + 10 * curve.difference(inner).length + 2 * sum(curve.intersection(h_).length for h_ in FXH) + \
                    4 * curve.intersection(walls_).length + abs(rad - .18)
                if best is None or pen < best[0]: best = (pen, rad)
            wire(ax, p0, p1, best[1]); WIRES.append(arc_line(p0, p1, best[1]).buffer(.05))
    WIRES_[0] = WIRES
    if light:                                                     # a switch label a wire runs through: moved beside its switch, clear of the wires
        WK = Keep(WIRES); SY = unary_union([sym_shape(o_) for o_ in D if o_["k"] != "S"] + list(soft_lines(fl)) + list(hard_fixtures(fl))); wl_ = solid(fl).buffer(-.03)
        for d in D:
            if d["k"] != "S": continue
            nx, ny = d["n"]; tx, ty = -ny, nx; P = lambda o, t=0: (d["x"] + nx * o + tx * t, d["y"] + ny * o + ty * t)
            at = d.get("lab_at") or P(.62); tl = next((t for t in ax.texts if t.get_position() == tuple(at) or math.dist(t.get_position(), at) < 1e-6), None)
            if tl is None or not WK.hit(ext(tl)): continue
            bb0 = ext(tl); w2, h2 = (bb0.bounds[2] - bb0.bounds[0]) / 2, (bb0.bounds[3] - bb0.bounds[1]) / 2; side = abs(tx) * w2 + abs(ty) * h2 + .18
            others = [ext(t) for t in ax.texts if t is not tl and t.get_text().strip()]
            for o, t_ in ((.42, side), (.42, -side), (.9, 0), (.7, side), (.7, -side), (1.15, 0), (.42, 2 * side), (.42, -2 * side)):
                c = P(o, t_); nb = box(c[0] - w2, c[1] - h2, c[0] + w2, c[1] + h2)
                if not WK.hit(nb) and not nb.intersects(SY) and not nb.intersects(wl_) and not any(nb.intersects(x_) for x_ in others):
                    tl.set_position(c); break
    for fa_, key, chain, tgt, edges in sorted(runs, key=lambda r_: math.dist((r_[2][0]["x"], r_[2][0]["y"]), r_[3])):   # the crowded ones by the panel first
        s_ = chain[0]; h_, n_ = conductors(fa_, key); p_ = (s_["x"], s_["y"])
        u, L_, body = _hr_pick(p_, HR_AIM.get((fl, fa_, key), tgt), id(s_), walls_, fxb, syms, arrows, texts0 + routes, inside_, FXH); arrows.append(body)
        TIPS.append((p_[0] + u[0] * (L_ + .35), p_[1] + u[1] * (L_ + .35)))
        tip, u = homerun(ax, p_, (p_[0] + u[0] * 10, p_[1] + u[1] * 10), h_, n_, L_=L_ + .35); tips.append((tip, u, ckt_no(fa_, key)))
        arrows.append(LineString([(p_[0] + u[0] * .6, p_[1] + u[1] * .6), (p_[0] + u[0] * 1.25, p_[1] + u[1] * 1.25)]).buffer(.27))      # its conductor ticks
    # every tag and label from here on: on a clear spot, nearest its own item
    fig.canvas.draw(); rend = fig.canvas.get_renderer(); inv = ax.transData.inverted()
    TXT = Keep([ext(t).buffer(.04, join_style=2) for t in ax.texts if t.get_text().strip()] + list(shp.values()) + arrows +
               [elab(fl, r_, light)[2] for r_ in b.LV[fl]["rooms"] if ELAB.get((fl, r_["no"]), (None, None))[0 if light else 1]] + [Point(*q.stack_of(fl)).buffer(.32)] +
               ([Point(*FEEDER_UP).buffer(.32)] if fl in (3, 4) and not light else []))
    TXR = Keep(routes); RT = unary_union(routes) if routes else None
    (vx0_, vx1_), (vy0_, vy1_) = VIEW[fl]          # feeder and heat pump routes: text keeps off; a leader may cross one, not run along it
    HARD, WIR, SFT, BODY = Keep(list(FXH) + ([box(*b.CHASE_BOX[fl])] if fl in b.CHASE_BOX else [])), Keep(WIRES), Keep(SOFT + ((box(*b.chase_outline(fl)).boundary.buffer(.04),) if fl in (4, 5) and not light else ())), Keep(body_fixtures(fl))   # a framed chase: no text in it
    def free(bb, lvl):
        """lvl 3: touches nothing; 2: may cross a fixture outline or door swing, or sit on a plain appliance box; 1: may also cross a wire or sit on any fixture."""
        if bb.intersects(walls_) or TXT.hit(bb) or TXR.hit(bb): return False
        if lvl >= 2 and (HARD.hit(bb) or WIR.hit(bb)): return False
        return lvl < 3 or not (SFT.hit(bb) or BODY.hit(bb))
    def put(x_, y_, t, fs, bb, z=14, col=FD):
        ax.text(x_, y_, t, fontsize=fs, color=col, ha="center", va="center", fontweight="bold", zorder=z, path_effects=HALO); TXT.add(bb)
    def lead_spot(tgt, w, h, own=None, reach=(.8, 1.2, 1.6, 2.0, 2.5, 3.0, 3.6), lvls=(3, 2), cross_walls=False, outside_ok=False, prefer=None):
        """A clear spot for a tag that needs a leader to tgt: (x, y, box, leader) with the leader crossing no text or symbol."""
        keep = Point(tgt).buffer(.12) if own is None else own.buffer(.05)
        for lvl in lvls:
            best_ = None
            for r_ in reach:
                for a_ in range(0, 360, 15):
                    x_, y_ = tgt[0] + r_ * math.cos(math.radians(a_)), tgt[1] + r_ * math.sin(math.radians(a_))
                    bb = box(x_ - w / 2, y_ - h / 2, x_ + w / 2, y_ + h / 2)
                    if not free(bb, lvl) or not (outside_ok or inside_.buffer(.3).contains(bb)) or any(bb.distance(Point(t2)) < .45 for t2 in TIPS if math.dist(t2, tgt) > .05): continue
                    if outside_ok and not (vx0_ + .8 < bb.bounds[0] and bb.bounds[2] < vx1_ - .8 and vy0_ + .8 < bb.bounds[1] and bb.bounds[3] < vy1_ - .8): continue
                    seg = LineString([(x_, y_), tgt]); e0 = seg.intersection(bb.boundary)
                    e0 = min(getattr(e0, "geoms", [e0]), key=lambda g: g.distance(Point(tgt))) if not e0.is_empty else Point(x_, y_)
                    ld = LineString([(e0.x, e0.y), tgt])
                    if own is not None:                                 # stop at the item's outline, not on its letters
                        cut = ld.difference(own.buffer(.02)); cut = min(getattr(cut, "geoms", [cut]), key=lambda g: g.distance(Point(e0.x, e0.y))) if not cut.is_empty else ld
                        if cut.geom_type == "LineString" and cut.length > .05: ld = cut
                    if TXT.hit(ld.difference(keep)) or (RT is not None and ld.intersection(RT).length > .35) or (not cross_walls and ld.intersection(walls_).length > .05): continue
                    sc = r_ + .5 * WIR.hit(ld) + .3 * SFT.hit(ld) + 3 * HARD.hit(ld.difference(keep))
                    if prefer is not None: sc += 1.2 * (1 - (math.cos(math.radians(a_)) * prefer[0] + math.sin(math.radians(a_)) * prefer[1]))   # straight out from the wall
                    if best_ is None or sc < best_[0]: best_ = (sc, x_, y_, bb, ld)
                if best_ and best_[0] < r_ + .01 and prefer is None: break
            if best_: return best_[1:]
        return None
    def draw_lead(ld):
        ax.plot(*ld.xy, color=FD, lw=.35, zorder=13.5); TXT.add(ld.buffer(.03))
    def tag_near(x0_, y0_, n_, t, fs=3.6, front=False, optional=False, walls_ok=False, own=None, outside_ok=False):
        """A tag beside a box or mark, on a clear spot nearer to it than to anything else of its kind."""
        nx, ny = n_; tx, ty = -ny, nx; w = .15 * len(t) + .1
        rings = [(o, t_) for o in (.1, .5, .9, 1.3, 1.8, 2.3) for t_ in (0, 1.0, -1.0, 1.5, -1.5, 2.0, -2.0)]
        order = sorted(rings, key=lambda c_: (abs(c_[1]) * .7 + abs(c_[0] - .8))) if front else sorted(rings, key=lambda c_: (abs(c_[0] - .1) + abs(abs(c_[1]) - 1.0) * .8))
        for lvl in (3, 2, 0, 1):
            if lvl == 0:
                sp = lead_spot((x0_, y0_), w, .28, own=own, cross_walls=walls_ok or outside_ok, outside_ok=outside_ok)
                if sp: x_, y_, bb, ld = sp; draw_lead(ld); put(x_, y_, t, fs, bb); return
                if optional: return
                continue
            for o, t_ in order:
                x_, y_ = x0_ + nx * o + tx * t_ * (w / 2 + .45), y0_ + ny * o + ty * t_ * (w / 2 + .45)
                bb = box(x_ - w / 2, y_ - .14, x_ + w / 2, y_ + .14); me_ = math.dist((x_, y_), (x0_, y0_))
                if not free(bb, lvl) or not inside_.buffer(.3).contains(bb) or LineString([(x0_, y0_), (x_, y_)]).intersects(walls_): continue
                near_other = any(math.dist((x_, y_), (o_["x"], o_["y"])) < me_ for o_ in D if (o_["x"], o_["y"]) != (x0_, y0_)) or \
                    any(math.dist((x_, y_), t2) < me_ for t2 in TIPS)
                if lvl >= 2 and (near_other or me_ > 1.1): continue          # farther than that: the nearest clear spot, with a leader
                if lvl == 1 and (near_other or HARD.hit(bb) or BODY.hit(bb)):            # a last resort on a fixture: a leader says what it tags
                    e0 = LineString([(x_, y_), (x0_, y0_)]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x_, y_)
                    tgt_ = LineString([(x0_, y0_), (e0.x, e0.y)]).interpolate(.3); draw_lead(LineString([(e0.x, e0.y), (tgt_.x, tgt_.y)]))
                put(x_, y_, t, fs, bb); return
        print(number, "tag without a clear spot:", t)
        ax.text(x0_ + nx * .9, y0_ + ny * .9, t, fontsize=fs, color=FD, ha="center", va="center", fontweight="bold", zorder=14, path_effects=HALO)
    fu_ = Point(*FEEDER_UP).buffer(.33)
    if fl == 3 and not light: tag_near(FEEDER_UP[0], FEEDER_UP[1], (0, 1), "FDR B, C UP", 3.0, front=True, walls_ok=True, own=fu_)
    if fl == 4 and not light: tag_near(FEEDER_UP[0], FEEDER_UP[1], (1, 0), "FDR C UP", 3.0, front=True, walls_ok=True, own=fu_)     # C goes on up
    if not light:
        for d in D:
            if d["k"] in ("N", "TR") and d.get("flat"):
                t_ = ckt_no(d["flat"], "LIV" if d["k"] == "N" else "LTC")
                if any(tt == t_ and math.dist(tp, (d["x"], d["y"])) < 1.9 for tp, _u, tt in tips): continue      # its home run's arrow ends right there: one tag
                tag_near(d["x"], d["y"], d["n"], t_, own=shp[id(d)], outside_ok=True)        # a box on an outside wall: its tag may sit outside
    for d0 in D:                                                  # receptacle tags (GFCI, REF, DW, MW, W, WH, 30A, 50A) beside their own symbol
        d = d0; lab_ = "GFCI" if d["k"] == "G" else d.get("lab") if d["k"] in ("Q", "D") else None
        if not lab_: continue
        nx, ny = d["n"]; tx, ty = -ny, nx; w = .14 * len(lab_) + .1
        me = (d["x"] + nx * .4, d["y"] + ny * .4); done = False
        cands = [(o, t_) for o in (.42, .8, 1.1, 1.45) for t_ in (.8, -.8, 0, .5, -.5, 1.0, -1.0) if math.hypot(o - .4, t_) <= 1.15]
        cands.sort(key=lambda c_: math.hypot(c_[0] - .42, c_[1]) + (0 if abs(c_[1]) >= .75 or c_[0] >= 1.0 else 9))
        for lvl in (3, 2, 1):
            for o, t_ in cands:
                x_, y_ = d["x"] + nx * o + tx * t_, d["y"] + ny * o + ty * t_; bb = box(x_ - w / 2, y_ - .13, x_ + w / 2, y_ + .13)
                mine = math.dist((x_, y_), me) < min((math.dist((x_, y_), (o_["x"] + o_["n"][0] * .4, o_["y"] + o_["n"][1] * .4)) for o_ in D
                                                      if o_ is not d0 and o_["k"] in ("R", "G", "D", "Q", "WP", "T")), default=99) - .15
                if mine and free(bb, lvl) and not LineString([me, (x_, y_)]).intersects(walls_):
                    _lab(ax, x_, y_, lab_, 2.8, 13); TXT.add(bb); done = True; break
            if done: break
            if lvl == 2 and not done:                             # nothing beside it: the nearest clear spot, with a leader
                sp = lead_spot(me, w, .26, own=shp[id(d0)], prefer=d["n"])
                if sp: x_, y_, bb, ld = sp; draw_lead(ld); _lab(ax, x_, y_, lab_, 2.8, 13); TXT.add(bb); done = True; break
        if not done:
            print(number, "receptacle tag without a clear spot:", lab_, d["room"]); _lab(ax, d["x"] + nx * .42 + tx * .8, d["y"] + ny * .42 + ty * .8, lab_, 2.8, 13)
    for (tx_, ty_), (ux, uy), t in tips:                         # each home-run tag: the nearest clear spot past its arrow; a leader if it had to go farther
        w = .15 * len(t) + .1; best = None
        offs = [(.5, 0), (.5, .45), (.5, -.45), (.9, 0), (.2, .6), (.2, -.6), (1.2, 0), (.9, .7), (.9, -.7), (1.6, 0), (1.3, .9), (1.3, -.9),
                (.4, 1.0), (.4, -1.0), (2.0, 0), (-.4, .7), (-.4, -.7), (1.8, .9), (1.8, -.9), (-.8, .9), (-.8, -.9),
                (2.4, .5), (2.4, -.5), (.9, 1.4), (.9, -1.4), (-1.2, .5), (-1.2, -.5), (2.8, 0), (2.4, 1.2), (2.4, -1.2), (1.4, 1.8), (1.4, -1.8)]
        for lvl in (3, 2, 1):
            amb = []
            for off, side in offs:
                x_, y_ = tx_ + ux * off - uy * side, ty_ + uy * off + ux * side
                bb = box(x_ - w / 2, y_ - .14, x_ + w / 2, y_ + .14)
                if not free(bb, lvl) or LineString([(tx_, ty_), (x_, y_)]).intersects(walls_): continue
                if any(bb.distance(Point(o_[0])) < .45 for o_ in tips if o_[0] != (tx_, ty_)): continue          # never beside another arrow's tip
                me_ = math.dist((x_, y_), (tx_, ty_))
                if me_ > .95:                                       # it will get a leader: that leader must cross nothing
                    e0 = LineString([(x_, y_), (tx_, ty_)]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x_, y_)
                    ld_ = LineString([(e0.x, e0.y), (tx_, ty_)]).difference(Point(tx_, ty_).buffer(.15))
                    if TXT.hit(ld_) or HARD.hit(ld_): continue                    # nor across an air handler, heater, toilet, tub or range
                if me_ > min((math.dist((x_, y_), o_[0]) for o_ in tips if o_[0] != (tx_, ty_)), default=99) - .1: amb.append((me_, x_, y_, bb)); continue
                if best is None or me_ < best[0]: best = (me_, x_, y_, bb)
            if best: break
            if lvl == 2:
                sp = lead_spot((tx_, ty_), w, .28)                 # nothing clear beside the arrow: the nearest clear spot, with a leader
                if sp: best = (math.dist(sp[:2], (tx_, ty_)), sp[0], sp[1], sp[2], sp[3]); break
                if amb: best = min(amb, key=lambda a_: a_[0])
                if best: break
        if best is None:
            print(number, "home-run tag placed without a clear spot:", t); best = (0, tx_ + ux * .5, ty_ + uy * .5, None)
        _me, x_, y_, bb = best[:4]
        if len(best) > 4: draw_lead(best[4])
        elif bb is not None and (_me > .95 or any(math.dist((x_, y_), o_[0]) < _me + .3 for o_ in tips if o_[0] != (tx_, ty_))):   # far, or another arrow about as near
            e0 = LineString([(x_, y_), (tx_, ty_)]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x_, y_)
            draw_lead(LineString([(e0.x, e0.y), (tx_, ty_)]))
        ax.text(x_, y_, t, fontsize=3.6, color=FD, ha="center", va="center", fontweight="bold", zorder=14, path_effects=HALO)
        if bb is not None: TXT.add(bb)
    room_labels(fl, ax, free, TXT.add, lead_spot, draw_lead, light)
    KN_ALL = (KEYN_L if light else KEYN_P).get(fl, [])
    GEN_ = [kn[0] for kn in KN_ALL if len(kn) >= 3 and kn[2] == "GEN"]; KN = [kn for kn in KN_ALL if not (len(kn) >= 3 and kn[2] == "GEN")]
    def dev_pt(d_, o):
        return (d_["x"] + d_["n"][0] * o, d_["y"] + d_["n"][1] * o)
    def anchor(kn):
        """The exact point a keynote's leader lands on."""
        if len(kn) < 3: return None
        a_ = kn[2]
        if isinstance(a_, str) and a_.startswith("FDR:"):
            nm_ = a_.split(":")[1]; pts = next(p_ for p_, l_ in feeder_route(fl) if l_ == nm_)
            i_ = int(a_.split(":")[2]) if a_.count(":") == 2 else max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
            return (pts[i_][0] * .6 + pts[i_ + 1][0] * .4, pts[i_][1] * .6 + pts[i_ + 1][1] * .4)
        if isinstance(a_, str) and ":" in a_:
            k_, no_ = a_.split(":"); d_ = next((d for d in D if d["k"] == k_ and d.get("room") == no_), None)
            if not d_: return None
            return dev_pt(d_, {"S": .12, "D": .4, "R": .4, "G": .4}.get(k_, 0))
        if a_ == "JC": return next((d["x"], d["y"]) for d in D if d["k"] == "JC")
        if a_ == "MTR": mx_, my_ = meter_pos(); return (mx_ - .5, my_ - .3)          # the stack's edge, between two meters
        if a_ == "PANEL": return next((dev_pt(d, .12) for d in D if d["k"] == "P"), None)
        if a_ == "EWH": return next((dev_pt(d, .18) for d in D if d["k"] == "H"), None)
        if a_ == "CH":                                               # a clear point inside the chase, off the heater, stack and symbols
            from shapely.ops import polylabel
            busy_ = list(FXH) + list(shp.values()) + [Point(*q.stack_of(fl)).buffer(.45), Point(*FEEDER_UP).buffer(.45)] + arrows + \
                [r_.buffer(.15) for r_ in routes] + [Point(t2).buffer(.4) for t2 in TIPS]
            free_ = box(*b.chase_box(fl)).difference(unary_union(busy_).buffer(.1))      # off the heater, stack, feeders, arrows and symbols
            g_ = max(getattr(free_, "geoms", [free_]), key=lambda g: g.area) if not free_.is_empty else box(*b.chase_box(fl))
            gi = g_.buffer(-.15)
            if gi.is_empty: p_ = polylabel(g_, .02) if g_.geom_type == "Polygon" else g_.centroid
            else: p_ = nearest_points(gi, Point(*kn[1]))[0]                # the free point nearest where the keynote is wanted: a short leader
            return (p_.x, p_.y)
        if a_ == "EXL": return next(((d["x"], d["y"]) for d in D if d["k"] == "EX"), None)
        return a_
    kpos = []; walls = solid(fl); (vx0, vx1), (vy0, vy1) = VIEW[fl]
    STAIRS_ = unary_union([box(*st[:4]) for st in b.LV[fl]["stairs"]]) if b.LV[fl]["stairs"] else Point(-99, -99)
    for i, kn in enumerate(KN):                                  # each keynote near where it is wanted, its leader crossing no text, symbol or wire
        x0_, y0_ = kn[1]; to = anchor(kn); best = None
        own = next((shp[id(d_)] for d_ in D if to is not None and shp[id(d_)].distance(Point(to)) < .02), None)
        keep = own.buffer(.04) if own is not None else Point(to).buffer(.25) if to is not None else None
        ns_ = unary_union([g_.buffer(.45) for g_ in shp.values() if g_ is not own])      # crossing a wire next to another device reads as pointing at it
        for lvl in (2, 1):
            for r_ in (0, .7, 1.2, 1.7, 2.3, 3.0, 3.8, 4.6, 5.5, 6.5, 7.5):
                for a_ in (range(0, 360, 20) if r_ else (0,)):
                    x_, y_ = x0_ + r_ * math.cos(math.radians(a_)), y0_ + r_ * math.sin(math.radians(a_)); c_ = Point(x_, y_).buffer(.66)
                    if not (vx0 + 1 < x_ < vx1 - 1 and vy0 + 1 < y_ < vy1 - 1): continue
                    if any(math.dist((x_, y_), k_) < 1.7 for k_ in kpos) or not free(c_, lvl) or c_.intersects(walls): continue
                    pen = r_ + 3 * c_.intersects(STAIRS_)                    # off the stair treads where it can
                    if to is not None:
                        dd = math.dist((x_, y_), to)
                        if dd < .9: continue
                        ln_ = LineString([(x_, y_), to]).difference(keep).difference(c_)
                        far_ = ln_.difference(Point(to).buffer(.4)).difference(keep.buffer(.12)); near_ = ln_.intersection(Point(to).buffer(.4))   # own symbol aside
                        pen += 12 * TXT.hit(far_.buffer(.12)) + 12 * TXT.hit(near_.buffer(.03)) + (20 * ln_.intersection(RT).length if RT is not None else 0) + 3 * WIR.hit(ln_) + 9 * WIR.hit(ln_.intersection(ns_)) + 2 * SFT.hit(ln_) + 6 * ln_.intersection(walls).length + 4 * HARD.hit(ln_) + .15 * dd   # 0.12 ft clear of text and symbols
                    if best is None or pen < best[0]: best = (pen, x_, y_)
            if best: break
        best = (best[1], best[2]) if best else (x0_, y0_); kpos.append(best); TXT.add(Point(*best).buffer(.66))
        if to is not None and own is not None:                     # the leader stops at the symbol's outline
            hit_ = LineString([best, to]).intersection(own.boundary)
            if not hit_.is_empty: hit_ = min(getattr(hit_, "geoms", [hit_]), key=lambda g: g.distance(Point(best))); to = (hit_.x, hit_.y)
        if to is not None: TXT.add(LineString([best, to]).difference(Point(*best).buffer(.6)).buffer(.04))
        ekeynote(ax, i + 1, *best, to=to)
    used = {d["k"] for d in D} | ({"J"} if any(d["k"] in ("JC", "J") for d in D) else set()) | ({"TEL"} if (fl == 3 and not light) else set())
    pk = (POWER_LEG & used) | {"ckt", "hr"} | ({"fd"} if feeder_route(fl) else set()) | ({"fdu", "ac"} if fl == 3 else {"fdu"} if fl == 4 else set()) | ({"chase"} if fl in (4, 5) else set())
    lk = (LEG_LIGHT & used) | {"ckt", "hr", "leg"}
    gf_ = any("GF" in d.get("gang", []) for d in D if d["k"] == "S")
    y = legend(bg, 10.6, 9.95, keys=(lk if light else pk) | {"ds"}, gf=gf_,
               over={"R": "Duplex receptacle, 20 A: on this sheet each is\nGFCI-protected by its DF breaker (sheet note)"} if (fl == 3 and not light) else None) - .1
    bg.text(10.6, y, "KEYNOTES", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .2
    for i, kn in enumerate(KN):
        hx, hy = 10.68, y; bg.add_patch(MPoly([(hx + .075 * math.cos(math.radians(a_)), hy + .075 * math.sin(math.radians(a_))) for a_ in range(0, 360, 60)], closed=True, fc="white", ec=FD, lw=.6))
        bg.text(hx, hy, str(i + 1), fontsize=4.6, color=FD, fontweight="bold", va="center", ha="center")
        for j, ln in enumerate(b.wrap(kn[0], 56)): bg.text(10.85, y - j * .12, ln, fontsize=5.2, color=INK, va="center")
        y -= .12 * len(b.wrap(kn[0], 56)) + .07
    if GEN_:
        y -= .1; bg.text(10.6, y, "SHEET NOTES", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .2
        for t_ in GEN_:
            for j, ln in enumerate(b.wrap(t_, 60)): bg.text(10.6, y - j * .12, ln, fontsize=5.2, color=INK, va="center")
            y -= .12 * len(b.wrap(t_, 60)) + .07
    bad = b.clarity(fig, ax, None, bg)
    print(number, "text clashes:", len(bad))
    for m in bad[:12]: print("   ", m)
    b.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------- panel and feeder schedules
PANEL = dict(bus=200, spaces=40, aic="10 kA min.", mount="flush", encl="NEMA 1")      # every flat: 200 A, 40-space panel; its main breaker: b390_eq.MAIN
FEEDER_LEN = {"A": 15, "B": 40, "C": 55}                                                       # ft, meter stack to panel (E-004 riser)
CM = {"2": 66360, "1": 83690, "1/0": 105600, "2/0": 133100, "3/0": 167800, "4/0": 211600}


def panel_room(k):
    fl = {"A": 3, "B": 4, "C": 5}[k]
    f = next(f for f in b.LV[fl]["fx"] if f[0] == "panel")
    n = (f[5], 0) if f[1] == f[3] else (0, f[5]); r = room_of(fl, (f[1] + f[3]) / 2 + n[0], (f[2] + f[4]) / 2 + n[1])
    return f"{r['name'].split(' (')[0].lower()} {r['no']}"


def vdrop(k, al=False):
    """Feeder voltage drop at the calculated load, % of 240 V: 2 x K x I x L / CM."""
    I = q.flat_load(k)[0] / q.V; s = q.T31012[q.MAIN[k]][1 if al else 0]; K = 21.2 if al else 12.9
    return 100 * 2 * K * I * FEEDER_LEN[k] / CM[s] / q.V


SCHED_NOTES = [("Panels", ["Each flat: 200 A, 40-space main-breaker", "load center, 120/240 V, copper bus; mains", _mains() + "; Type 2 surge protector", "(230.67). Neutral isolated, ground bar",
                           "bonded to the enclosure (250.24). Typed", "directory on the door (408.4)."]),
               ("Protection", ["AFCI: combination type (210.12).", "GFCI (210.8): baths, kitchen counters and", "within 6 ft of a sink, laundry incl. the", "dryer, dishwasher (210.8(D)), heat pumps, ranges.",
                               "DF = dual function AFCI + GFCI breaker:", "kitchen, laundry and bath-suite lighting", "circuits; the lower flat's receptacles", "(partly below grade: a basement), except",
                               "its bath receptacles (GFCI breakers).",
                               "Heat pumps: 2-pole GFCI breakers (210.8(F)).", "Air handlers: 240 V, no AFCI / GFCI."]),
               ("Wire (copper)", ["14 AWG on 15 A, 12 on 20 A, 10 on 30 A,", "6 on the 50 A range. Air handlers: NM-B", "at 60 C (334.80): 10 on 30 A, 6 on 45 A.", "Heat pumps 12 AWG; THWN-2 in conduit", "outdoors (E-201)."])]


def _scale(fig, txt):
    """Replace the title block's default scale line with what the sheet really uses."""
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text(txt)


TELECOM = dict(conduit="1 in.", box="28 in. structured-media enclosure")


def equipment_rows():
    """Equipment connection schedule: each mechanical item, its power, circuit and disconnect (ties M-001 to the panels)."""
    rows = [["Tag", "Equipment (M-001)", "Where", "Power", "Load", "Circuit", "Breaker", "Disconnect / control", "Notes"]]
    loc = {"A": "laundry / mech. 105", "B": "mech. closet 208", "C": "mech. closet 307"}
    for k in q.FLATS:
        ac = q.AC[k]
        rows.append([f"AH-{k}", f"Air handler, {ac['kw']} kW strips ({ac['ah']})", loc[k], "240 V, 1 ph", f"MCA {ac['ah_mca']:g} A", ckt_no(k, "AH"), f"{ac['ah_mop']} A, 2 P",
                     "pull-out disconnect on the unit", AH_WIRE(ac["ah_mca"]).split(" (")[0] + "; 24 V to its thermostat" + (" and ZP-C" if k == "C" else "")])
        rows.append([f"HP-{k}", f"Heat pump, {ac['ton']:g} ton ({ac['hp']})", "west pocket (M-201)", "240 V, 1 ph", f"MCA {ac['mca']:g} A", ckt_no(k, "AC"), f"{ac['mocp']} A, 2 P, GFCI",
                     f"D-{k}, 30 A non-fused, on 390's south wall", "size to the nameplate bought (E-201)"])
    rows += [["EWH-1", "Electric wall heater, built-in thermostat", "stair hall 213", "240 V, 1 ph", "1,000 W, 4.2 A", ckt_no("C", "EWH"), "15 A, 2 P", "its thermostat with OFF (424.19)", "upper flat (panel C)"],
             ["ZP-C", "Zone panel for a heat pump (e.g. HZ322)", "on AH-C", "24 V", "-", "from AH-C", "-", "-", "cable to T1, T2, MD-1..3 and its leaving-air sensor"],
             ] + [r_ for k_ in "ABC" for r_ in (
                 [f"WH-{k_}", ("55" if k_ == "C" else "50") + f" gal electric water heater, {q.APPL['wh'][1]:,} W", loc[k_], "240 V, 1 ph", f"{q.APPL['wh'][1] / q.V:.2f} A",
                  ckt_no(k_, "WH"), "30 A, 2 P", "breaker, lockable (422.31(B))", "10/2 NM-B; 125 % = 23.4 A (422.13)"],
                 ["", "Mech. receptacle: " + {"A": "service (210.63)"}.get(k_, "CD pump, service"), "beside WH-" + k_,
                  "120 V", "under 2 A", ckt_no(k_, "MECH"), f"20 A, 1 P, {prot_of(k_, 'MECH')}", "cord and plug", "duplex receptacle (P-001 detail 1)"])] + [
             ["EF", "Bath fan / light (M-001 fan schedule)", "every bath", "120 V", "about 0.5 A (65 W)", "lighting ckt", "15 A, 1 P, DF / AFCI", "ST boost timer", "bath 305: AFCI + GFCI dead-front"],
             ["T", "Thermostats T-A, T-B, T1, T2", "M-101 to M-104", "24 V", "-", "-", "-", "-", "18/5 cable (18/8 for C)"]]
    return rows


def lowvolt_block(bg, x, y):
    bg.text(x, y, "INTERNET, CABLE AND PHONE", fontsize=7.0, fontweight="bold", color=INK, va="center"); y -= .17
    for t in [f"Entry box (provider's demarcation, NEMA 3R) on the east wall beside the meter stack, where the service comes in. One {TELECOM['conduit']} conduit",
              f"from it into the lower flat's ceiling, then one {TELECOM['conduit']} conduit to each flat's network box (a {TELECOM['box']} beside the panel),",
              "B and C up the chase beside the feeders. Pull string in each. Each data / TV outlet: Cat 6 + RG6 home-run to its flat's network box.",
              "Intersystem bonding bar at the stack (250.94); the entry box's ground to it. Provider brings fiber or coax to the entry box."]:
        bg.text(x, y, t, fontsize=4.9, color=INK, va="center"); y -= .13
    return y


CLASS = [("Lighting", ("LT", "LT1", "LT2")), ("Receptacles", ("BR-", "LIV", "EXT", "BA-")), ("Kitchen counters and laundry", ("CT", "WSH")),
         ("Fixed appliances", ("DW", "MW", "FR", "MECH", "WH")), ("Range", ("RNG",)), ("Dryer", ("DRY",)), ("HVAC", ("AC", "AH")), ("Electric heat", ("EWH",))]


def _cls(key):
    for nm, pre in CLASS:
        if any(key == p_ or (p_.endswith("-") and key.startswith(p_)) or (p_ == "CT" and key.startswith("CT")) for p_ in pre): return nm
    return "Other"


def revit_panel(bg, k, x0, ytop):
    """Panel schedule in the layout of Revit's branch-panel schedule, with wire and AFCI / GFCI columns (Option B)."""
    rows, ph = schedules()[k]; f = q.FLATS[k]; nsp = PANEL["spaces"]
    info = {}
    for r in rows:
        for j, p_ in enumerate(int(p_) for p_ in r[0].split(",")): info[p_] = (r, j)
    free = [p_ for p_ in range(1, nsp + 1) if p_ not in info]; spare = set(free[:4])        # four spare 20 A breakers, the rest spaces
    W_ = dict(ckt=.4, desc=2.25, wire=.86, prot=.62, trip=.46, poles=.44, va=.62); rh = .2; fs = 6.0; K = "black"
    LC = [("CKT", "ckt"), ("Circuit Description", "desc"), ("Wire", "wire"), ("AFCI / GFCI", "prot"), ("Trip", "trip"), ("Poles", "poles")]
    RC = LC[::-1]; tw = sum(W_[c] for _n, c in LC) * 2 + 4 * W_["va"]; y = ytop
    def cell(x, y_, w, h, t="", bold=False, ha="left", size=fs, col=K, lw=.45):
        bg.add_patch(Rectangle((x, y_ - h), w, h, fc="none", ec=K, lw=lw))
        if t != "": bg.text(x + (.05 if ha == "left" else w / 2 if ha == "center" else w - .05), y_ - h / 2, t, fontsize=size, ha=ha, va="center", fontweight="bold" if bold else "normal", color=col)
    cell(x0, y, tw, .3, f"Branch Panel: {k}", bold=True, size=10, lw=.7); y -= .3
    f3 = tw / 3
    fb = next(b_ for b_ in q.fault_study() if b_["name"] == f"Panel {k}")
    for row in [[("Location:", panel_room(k).capitalize()), ("Volts:", "120/240 Single"), ("A.I.C. Rating:", f"{fb['need']:,} (fault {fb['top']:,.0f} A, E-008)")],
                [("Supply From:", f"Meter-main {k}, feeder F{k}"), ("Phases:", "1"), ("Mains Type:", "MCB")],
                [("Mounting:", "Flush"), ("Wires:", "3"), ("Mains Rating:", f"{PANEL['bus']} A")],
                [("Enclosure:", "Type 1"), ("Serves:", f['name'].split(' (')[0]), ("MCB Rating:", f"{q.MAIN[k]} A")]]:
        for i, (kk, v) in enumerate(row):
            cell(x0 + i * f3, y, f3, rh); bg.text(x0 + i * f3 + .06, y - rh / 2, kk, fontsize=fs, va="center"); bg.text(x0 + i * f3 + 1.3, y - rh / 2, v, fontsize=fs, va="center")
        y -= rh
    cell(x0, y, tw, rh, "Notes:  Type 2 surge protective device (230.67).  Typed directory on the door (408.4).  Neutral isolated, ground bar bonded to the enclosure."); y -= rh + .06
    x = x0; hh = .34
    for n_, c in LC: cell(x, y, W_[c], hh, n_, bold=True, ha="center"); x += W_[c]
    for p_ in "AB":
        cell(x, y, 2 * W_["va"], hh / 2, p_, bold=True, ha="center"); cell(x, y - hh / 2, W_["va"], hh / 2); cell(x + W_["va"], y - hh / 2, W_["va"], hh / 2); x += 2 * W_["va"]
    for n_, c in RC: cell(x, y, W_[c], hh, n_, bold=True, ha="center"); x += W_[c]
    y -= hh
    def entry(p_):
        if p_ in info:
            r, j = info[p_]; wire_ = r[6].replace(" NM-B Cu", " NM-B").replace(" Cu, conduit outdoors", "/2 NM-B/THWN-2")
            return dict(desc=r[2][:56], wire=wire_[:16], prot=r[7], trip=f"{r[4]} A", poles=str(r[5]), va=r[3] / r[5], j=j, n=r[5], grey=False)
        if p_ in spare: return dict(desc="Spare", wire="", prot="", trip="20 A", poles="1", va=0, j=0, n=1, grey=True)
        return dict(desc="Space", wire="", prot="", trip="", poles="", va=0, j=0, n=1, grey=True)
    tot = {"A": 0.0, "B": 0.0}
    for i in range(nsp // 2):
        phs = "A" if i % 2 == 0 else "B"; L_, R_ = entry(2 * i + 1), entry(2 * i + 2); x = x0
        for side, e_, cols, ckt in (("L", L_, LC, 2 * i + 1), ("R", R_, RC, 2 * i + 2)):
            if side == "R": x += 4 * W_["va"]
            for n_, c in cols:
                w = W_[c]
                if c == "ckt": cell(x, y, w, rh, str(ckt), ha="center")
                elif e_["j"] == 0: cell(x, y, w, rh * e_["n"], e_[c], ha="left" if c in ("desc",) else "center", col="#666" if e_["grey"] else K)
                x += w
            if side == "L": xl = x
        x = xl
        for p_ in "AB":
            lv = L_["va"] if p_ == phs else 0; rv = R_["va"] if p_ == phs else 0
            cell(x, y, W_["va"], rh, f"{lv:,.0f} VA" if lv else "", ha="center"); cell(x + W_["va"], y, W_["va"], rh, f"{rv:,.0f} VA" if rv else "", ha="center"); x += 2 * W_["va"]
        tot[phs] += L_["va"] + R_["va"]; y -= rh
    xa = x0 + sum(W_[c] for _n, c in LC); rest = tw - (xa - x0) - 4 * W_["va"]
    for lab_, va_ in (("Total Load:", {p_: f"{tot[p_]:,.0f} VA" for p_ in "AB"}), ("Total Amps:", {p_: f"{tot[p_] / 120:,.0f} A" for p_ in "AB"})):
        cell(x0, y, xa - x0, rh, lab_, bold=True, ha="right"); cell(xa, y, 2 * W_["va"], rh, va_["A"], ha="center"); cell(xa + 2 * W_["va"], y, 2 * W_["va"], rh, va_["B"], ha="center")
        cell(xa + 4 * W_["va"], y, rest, rh); y -= rh
    y -= .14
    # load classification: NEC 220 Part III, the standard method (E-002); panel totals: the lower legal result (220.82), which sizes the main
    srows, _st = q.standard(k); ot, meth = q.flat_load(k)
    cw = [2.55, 1.05, 2.4, 1.05]; yc = y
    for i, t_ in enumerate(["Load Classification (NEC 220 Part III, E-002)", "Connected Load", "Demand Factor", "Estimated Demand"]): cell(x0 + sum(cw[:i]), yc, cw[i], rh, t_, bold=True, ha="center")
    yc -= rh
    for nm, _how, load, dem in srows:
        sub = nm.startswith("  ")
        lab_ = "Lighting, receptacles, small-appliance, laundry" if sub else nm.split(",")[0].replace("General lighting and receptacles", "General lighting + receptacles (3 VA / sf)")
        fac = {True: "3 kVA at 100 %, rest at 35 %"}.get(sub) or ("into the Table 220.42 subtotal" if dem is None else
               "75 % (220.53)" if nm.startswith("Fixed") else "100 %, 5 kVA min. (220.54)" if nm.startswith("Clothes") else
               "Table 220.55 Column C" if nm.startswith("Range") else "larger of heat / cool (220.60)")
        for i, t_ in enumerate([lab_, f"{load:,.0f} VA", fac, f"{dem:,.0f} VA" if dem is not None else ""]): cell(x0 + sum(cw[:i]), yc, cw[i], rh, t_, bold=sub, ha="left" if i == 0 else "center")
        yc -= rh
    tc = sum(r[3] for r in rows); xp = x0 + sum(cw) + .35; wp = tw - (xp - x0)
    cell(xp, y, wp, rh, "Panel Totals", bold=True, ha="center")
    for j, (kk, v) in enumerate([("Total Conn. Load:", f"{tc:,.0f} VA"), (f"Est. Demand ({meth}):", f"{ot:,.0f} VA"), ("Total Conn. Current:", f"{tc / q.V:,.0f} A"),
                                 (f"Est. Demand Current:", f"{ot / q.V:,.0f} A"), ("Main breaker:", f"{q.MAIN[k]} A ({ot / q.V / q.MAIN[k] * 100:.0f} % loaded)"),
                                 ("Spaces:", f"{nsp - len(free)} used, {len(spare)} spare, {len(free) - len(spare)} space")]):
        cell(xp, y - rh * (j + 1), wp, rh); bg.text(xp + wp * .5, y - rh * (j + 1.5), kk, fontsize=fs, ha="right", va="center"); bg.text(xp + wp * .54, y - rh * (j + 1.5), v, fontsize=fs, va="center")
    yn = min(yc, y - rh * 7) - .1
    cell(x0, yn, tw, rh * 2)
    bg.text(x0 + .06, yn - rh * .55, "Notes:", fontsize=fs, fontweight="bold", va="center")
    bg.text(x0 + .6, yn - rh * .55, "AFCI = combination AFCI breaker; GFCI = GFCI breaker; DF = dual-function AFCI + GFCI breaker. GFCI protection is at the breaker: standard TR receptacles."
             + (" * Bath fan / light through a GFCI dead-front in its switch box; the circuit stays AFCI for the alarms." if any("*" in r_[2] for r_ in schedules()[k][0]) else "")
             + (" A.I.C. 22 kA: fully rated, or a listed series rating with meter-main A (240.86(B)), field marked (110.22(C)); E-008." if k == "A" else ""), fontsize=fs, va="center")
    bg.text(x0 + .6, yn - rh * 1.45, f"Total amps and connected current add every circuit at full load at once. The estimated demand is the NEC {meth} calculation on E-002 (the lower legal "
             f"result; the standard method on the left gives {_st:,.0f} VA), which sizes the main.", fontsize=fs, va="center")
    return yn - rh * 2


def panel_sheet(pdf, k):
    n = {"A": "E-005", "B": "E-006", "C": "E-007"}[k]
    fig, bg, _ = b.bsheet(n, f"Panel schedule {k}", 0, SCHED_NOTES, sub=f"Rear building · panel {k}, {q.FLATS[k]['name'].split(' (')[0].lower()}"); _scale(fig, "No scale · on 11 x 17")
    revit_panel(bg, k, .55, 10.35)
    bad = b.clarity(fig, None, None, bg); print(n, "text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, n, pdf)


def feeder_sheet(pdf):
    fig, bg, _ = b.bsheet("E-008", "Feeders, equipment and internet", 0, SCHED_NOTES[1:], sub="Rear building · feeders, equipment connections"); _scale(fig, "No scale · on 11 x 17")
    stot, smeth = q.service_load(); sa = stot / q.V; cu_s, cu_a = q.smallest(sa); al_s, al_a = q.smallest(sa, True)
    rows = [["Tag", "From", "To", "OCPD", "Conductors (2 hots + neutral)", "Ground", "Raceway", "Length", "Calc. load", "Voltage drop"],
            ["SVC", "Mon Power drop", "meter stack, east wall", "-", f"3 x {cu_s} Cu THWN-2 or 3 x {al_s} Al XHHW-2", "-", f"{q.conduit(cu_s)} (Cu) / {q.conduit(al_s, True)} (Al) Sch 80 PVC", "about 25 ft", f"{sa:,.0f} A ({smeth}, E-002)", "-"]]
    for k in "ABC":
        I = q.flat_load(k)[0] / q.V; cu, al = q.T31012[q.MAIN[k]]
        rows.append([f"F{k}", f"meter-main {k}, {q.MAIN[k]} A", f"panel {k}, {panel_room(k)}", f"{q.MAIN[k]} A, 2 P", f"3 x {cu} Cu THWN-2 or 3 x {al} Al XHHW-2 (310.12)", "6 Cu",
                     "2 in. PVC / EMT: fits 200 A later", f"about {FEEDER_LEN[k]} ft", f"{I:,.0f} A", f"{vdrop(k):.1f} % Cu, {vdrop(k, True):.1f} % Al"])
    y = table(bg, .5, 10.1, [.38, 1.05, 1.75, .66, 2.55, .45, 2.0, .65, .8, 1.05], rows, fs=5.0, rh=.17, title="FEEDER AND SERVICE SCHEDULE") - .14
    for t in ["Voltage drop = 2 x K x I x L / circular mils (K = 12.9 copper, 21.2 aluminum), at the calculated load: all well under 3 % for feeders (215.2(A)(1) Informational Note No. 2).",
              "Later upgrade to 200 A per flat: 2/0 Cu or 4/0 Al in the same 2 in. conduits, 200 A meter-mains and panel mains; the building would then need a larger service (Mon Power).",
              "B and C run in the lower flat's ceiling to the old chimney chase, then up it (E-004 section). Firestop at every floor."]:
        bg.text(.5, y, t, fontsize=5.0, color=INK, va="center"); y -= .14
    y -= .2
    S = q.SOURCE; fs_ = q.fault_study()
    rows = [["Bus", "Through", "Z (ohm)", "Fault L-L (A)", "Fault L-N (A)", "Highest (A)", "Rating needed", "Specified"]]
    for b_ in fs_:
        spec = "-" if b_["name"].startswith("Transformer") else (f"{b_['need'] // 1000} kA meter-mains" if b_["name"].startswith("Meter") else f"{b_['need'] // 1000} kA panel and breakers")
        rows.append([b_["name"], b_["note"], f"{b_['z']:.4f}", f"{b_['ill']:,.0f}", f"{b_['iln']:,.0f}", f"{b_['top']:,.0f}", f"{b_['need']:,}", spec])
    y = table(bg, .5, y, [1.45, 2.6, .6, .85, .85, .8, .85, 1.75], rows, fs=5.0, rh=.17, title="AVAILABLE FAULT CURRENT (SHORT-CIRCUIT) STUDY, OHMIC METHOD (R + jX) · NEC 110.9, 110.10, 110.24") - .14
    met = next(b_ for b_ in fs_ if b_["name"].startswith("Meter"))
    for t_ in [f"Assumed until Mon Power gives its figures: a {S['kva']} kVA single-phase transformer, {S['z']} % impedance less 10 % tolerance, X/R {S['xr']:g}, unlimited supply behind it, "
               f"and a short {S['drop'][1]} ft drop (a short drop and copper conductors give the most current: the safe side).",
               "Method: Z = transformer + both conductors x length x (R + jX), NEC Chapter 9 Table 9 for the service and feeders and an assumed 0.030 ohm / 1,000 ft "
               "reactance for the overhead triplex drop; L-L fault = 240 / Z; L-N fault taken as 1.5 x L-L at the transformer.",
               f"Result: the meter-main breakers need a 22 kA rating, and so does panel A (or a series rating listed by the maker); panels B and C are under 10 kA.",
               f"Field label on the meter stack (110.24): \"Maximum available fault current {met['top']:,.0f} A, calculated Nov 2026\". Ask Mon Power for the real figure: if higher, rework this table and the label; if lower, panel A may drop to 10 kA.",
               "Panel A at 22 kA: fully rated breakers, or a listed series rating of the meter-main with panel A's branch breakers (240.86(B)), same maker, "
               "field marked (110.22(C)); many AFCI / DF breakers are rated 10 kA on their own."]:
        bg.text(.5, y, t_, fontsize=5.0, color=INK, va="center"); y -= .14
    y -= .2
    y = table(bg, .5, y, [.55, 1.75, 1.15, .66, .82, .6, 1.0, 1.85, 1.98], equipment_rows(), fs=5.0, rh=.17, title="EQUIPMENT CONNECTION SCHEDULE (mechanical equipment, M-001)") - .3
    lowvolt_block(bg, .5, y)
    bad = b.clarity(fig, None, None, bg); print("E-008 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "E-008", pdf)


# ---------------------------------------------------------------------------------------------- service, meters and feeders
def service_sheet(pdf):
    stot, smeth = q.service_load(); sa = stot / q.V
    cu_s, cu_a = q.smallest(sa); al_s, al_a = q.smallest(sa, True)
    notes = [("Existing (inspection 9 Oct 2026)", ["Overhead drop, one service cable down the", "east wall to an old 3-meter socket on the", "stone foundation, north end. Cable not",
                                                    "strapped; ground rod top exposed; three", "100 A panels inside."]),
             ("Is the old cable big enough?", ["Its size cannot be read in the photos.", "A socket like this is normally fed by 4/0", "aluminum SE cable: 180 A at 75 C.",
                                               f"The building needs {sa:,.0f} A (E-002), so it is", "NOT big enough. The socket also has no", "main breakers. Replace the whole service",
                                               "entrance in the same place, as drawn."]),
             ("Utility", ["Mon Power (FirstEnergy) sets the drop,", "meters and meter height. Apply for the", "upgrade first; their rules govern where", "they differ from this sheet."])]
    fig, bg, _ = b.bsheet("E-004", "Service, meters, feeders and grounding", 0, notes, sub="Rear building · east wall, north end")
    _scale(fig, "Elevation 1 in. = 5 ft; riser and section not to scale")
    bg.text(.5, 10.25, "SERVICE ENTRANCE, METERS, FEEDERS AND GROUNDING · " + q.CODE, fontsize=9.0, fontweight="bold", color=INK, va="center")
    # ================================================================ elevation, 1 in. = 5 ft
    S = .2; X0, Y0 = .62, 2.75; Ex = lambda x: X0 + (x - 13.0) * S; Ez = lambda z: Y0 + z * S       # x = plan x (north to the right), z = ft above grade
    bg.text(.5, 9.95, "ELEVATION: EAST WALL, NORTH END, AS NEW", fontsize=6.6, fontweight="bold", color=INK, va="center")
    bg.text(.5, 9.8, "looking west · Forest Ave is to the right · 1 in. = 5 ft · heights approximate", fontsize=4.8, color=GREY, va="center")
    def R(x0, z0, x1, z1, **kw): bg.add_patch(Rectangle((Ex(x0), Ez(z0)), (x1 - x0) * S, (z1 - z0) * S, **kw))
    def Ln(pts, **kw): bg.plot([Ex(p[0]) for p in pts], [Ez(p[1]) for p in pts], **kw)
    xs, xe, ft, eave = 13.6, 31.6, 6.9, 30.0
    R(xs, 0, xe, ft, fc="#ebe6dc", ec="#8a8172", lw=.6, hatch="...", zorder=1)                     # stone foundation (stuccoed)
    R(xs, ft, xe, eave, fc="#f4f6f8", ec="#8a9099", lw=.6, zorder=1)                                # siding
    for z in np.arange(ft + .45, eave, .45): Ln([(xs, z), (xe, z)], color="#dde2e7", lw=.3, zorder=1.1)
    R(xs - .6, eave, xe + .6, eave + .7, fc="#d9dde2", ec=INK, lw=.6, zorder=2)                     # eave and gutter
    bg.add_patch(MPoly([(Ex(xs - .6), Ez(eave + .7)), (Ex(xe + .6), Ez(eave + .7)), (Ex(xe + .6), Ez(eave + 3.6)), (Ex(xs - .6), Ez(eave + 3.6))], closed=True, fc="#c9ced4", ec="#8a9099", lw=.5, zorder=1.5))
    bg.text(Ex((xs + xe) / 2), Ez(eave + 2.2), "roof", fontsize=4.4, color=GREY, ha="center", va="center", zorder=3)
    Ln([(xs, -.02), (xs, eave + .7)], color=INK, lw=.5, ls=(0, (6, 2, 1, 2)), zorder=2)              # break line: the wall continues south
    R(21.95, 21.0, 24.95, 25.6, fc="#cfe3f7", ec="#1f5fa8", lw=.6, zorder=3)                         # upper flat window on this face
    Ln([(12.6, 0), (34.6, 0)], color=INK, lw=1.0, zorder=4)
    for i in np.arange(12.6, 34.6, .7): Ln([(i, 0), (i - .5, -.5)], color=GREY, lw=.3, zorder=4)
    for lv, z in {"lower flat floor": -1.5, "middle flat floor": 7.9, "upper flat floor": 18.0, "attic floor": 27.4}.items():
        Ln([(xs, z), (xe, z)], color="#9aa0a8", lw=.4, ls=(0, (3, 2)), zorder=1.2)
        bg.text(Ex(xs + .3), Ez(z) + .05, lv, fontsize=4.0, color=GREY, ha="left", va="bottom", zorder=3)
    mx = q_mx = meter_pos()[0]; mz0, mz1 = 2.8, 6.3; hx = mx + 1.0; att = eave - 2.0; head = eave - 1.3
    # meter stack, three meters, three meter-main breakers (b390_eq.MAIN)
    R(mx - 1.6, mz0, mx + 1.6, mz1, fc="white", ec=FD, lw=1.0, zorder=6)
    for i, k in enumerate("ABC"):
        xm = mx - 1.07 + i * 1.07
        bg.add_patch(Circle((Ex(xm), Ez(mz0 + 2.55)), .38 * S, fc="#eef4fb", ec=FD, lw=.6, zorder=7))
        R(xm - .25, mz0 + .35, xm + .25, mz0 + 1.45, fc="#d9dde2", ec=FD, lw=.5, zorder=7)
        bg.text(Ex(xm), Ez(mz0 + .9), k, fontsize=4.0, color=FD, ha="center", va="center", fontweight="bold", zorder=8)
    # service mast and head
    Ln([(hx, mz1), (hx, head)], color=FD, lw=2.4, zorder=5, solid_capstyle="butt")
    bg.add_patch(MPoly([(Ex(hx) - .05, Ez(head)), (Ex(hx) + .05, Ez(head)), (Ex(hx) + .09, Ez(head + .55)), (Ex(hx) - .09, Ez(head + .55))], closed=True, fc=FD, zorder=6))
    straps = [mz1 + 2.5] + list(np.arange(mz1 + 7.5, head - 2.5, 5.0)) + [head - 1.5]
    for z in straps: Ln([(hx - .35, z), (hx + .35, z)], color=INK, lw=1.3, zorder=6)
    bg.add_patch(Circle((Ex(hx - .6), Ez(att)), .03, fc=INK, zorder=7)); Ln([(hx, att), (hx - .6, att)], color=INK, lw=.6, zorder=6)
    Ln([(hx - .1, head + .55), (hx - .75, head - .5), (hx - .6, att)], color=INK, lw=.6, zorder=6)           # drip loop
    Ln([(hx - .6, att), (hx - .25, att + .1)], color=INK, lw=1.0, zorder=6); Ln([(hx + .25, att + .2), (34.2, att + .9)], color=INK, lw=1.0, zorder=6)   # drop, behind the mast
    # feeders out of the top of the stack into the rim joist
    for i, xf in enumerate((mx - 1.15, mx - .7, mx - .25)):
        Ln([(xf, mz1), (xf, 7.25)], color=FD, lw=1.1, zorder=5)
        R(xf - .17, 7.1, xf + .17, 7.55, fc="white", ec=FD, lw=.5, zorder=6)
    # working space
    R(mx - 1.6, 0, mx + 1.6, 6.5, fill=False, ec=FD, lw=.5, ls=(0, (3, 2)), zorder=5.5)
    # grounding
    gx = mx + 1.9; Ln([(mx + 1.6, mz0 + .4), (gx, mz0 + .4), (gx, 0)], color="#2f7d32", lw=.9, zorder=6)
    for rx in (gx, gx - 6.4):
        Ln([(rx, 0), (rx, -8.0)], color="#2f7d32", lw=1.4, zorder=6)
    Ln([(gx, -.4), (gx - 6.4, -.4)], color="#2f7d32", lw=.8, ls=(0, (2, 1)), zorder=6)
    # internet / cable / phone entry box beside the stack, its conduit up into the rim joist
    tx0, tx1 = 25.7, 26.7
    R(tx0, 3.0, tx1, 4.3, fc="white", ec="#444", lw=.7, zorder=6); bg.text(Ex((tx0 + tx1) / 2), Ez(3.65), "TEL", fontsize=3.6, color="#444", ha="center", va="center", zorder=7)
    Ln([((tx0 + tx1) / 2, 4.3), ((tx0 + tx1) / 2, 7.25)], color="#444", lw=.9, zorder=5); R((tx0 + tx1) / 2 - .17, 7.1, (tx0 + tx1) / 2 + .17, 7.55, fc="white", ec="#444", lw=.5, zorder=6)
    # numbered callouts on the elevation
    marks = [(1, (33.0, att + .65), (33.2, 34.0)), (2, (hx - .6, att), (hx - 3.6, att - 2.2)), (3, (hx, head + .3), (hx - 3.6, head + 2.4)),
             (4, (hx, 17.0), (hx + 2.4, 17.0)), (5, (hx, straps[1]), (hx + 2.4, straps[1] + 1.4)), (6, (mx - 1.6, mz0 + 2.1), (27.05, mz0 + 2.1)),
             (7, (mx - 1.6, 1.0), (mx - 3.4, 1.6)), (8, (mx - 1.15, 7.6), (mx - 4.2, 9.3)), (9, (gx - 6.4, -6.0), (gx - 9.6, -6.0)), (10, (26.2, 3.0), (23.4, 1.5))]
    for n, (px, pz), (tx, tz) in marks:
        Ln([(px, pz), (tx, tz)], color=GREY, lw=.35, zorder=8)
        bg.add_patch(Circle((Ex(tx), Ez(tz)), .085, fc="white", ec=FD, lw=.7, zorder=9))
        bg.text(Ex(tx), Ez(tz), str(n), fontsize=4.6, color=FD, ha="center", va="center", fontweight="bold", zorder=10)
    items = [f"Service drop: Mon Power's conductors from their pole (pole position not known: verify). Mon Power decides if the drop is upsized for the {sa:,.0f} A load.",
             "Point of attachment for the drop: at least 10 ft above grade (230.26), 3 ft or more from any window that opens (230.9).",
             "Service head above the point of attachment, with drip loops (230.54(C), (F)).",
             f"Service conductors: 3\u00a0x\u00a0{cu_s} Cu THWN-2 ({cu_a} A) or 3\u00a0x\u00a0{al_s} Al XHHW-2 ({al_a} A), neutral full size, in {q.conduit(cu_s)} (Cu) or {q.conduit(al_s, True)} (Al) Sch 80 PVC. "
             f"Load {sa:,.0f} A by NEC {smeth}, the lower legal method (E-002); ampacity from Table 310.16 at 75 C.",
             "Straps within 3 ft of the head, every fitting and the stack, then at most 5 ft apart (Table 352.30). The old cable was found loose.",
             f"Meter stack, ringless, 3 positions, 400 A bus, positions rated 200 A (they take the 150 and 200 A meter-mains), a meter-main breaker under each meter ({q.MAIN['A']} / {q.MAIN['B']} / {q.MAIN['C']} A): the 3 service disconnects (230.71), marked LOWER, MIDDLE, UPPER FLAT (230.70(B), 110.22(A)). "
             "Neutral bonded here (main bonding jumper, 250.28). Meter height per Mon Power (about 4 to 6 ft to the meter center). Rated 22 kA; mark the available "
             "fault current on it (110.24, E-008).",
             "Working space kept clear in front: 36 in. deep, 30 in. or the stack's width, 6.5 ft high (110.26).",
             f"Feeders A, B and C: out of the top of the stack in three 2 in. conduits with LB fittings (big enough for 200 A later), through the rim joist into the floor "
             f"framing above the lower flat. " + _feeders(lambda ks, a: f"{ks}: {q.T31012[a][0]} Cu or {q.T31012[a][1]} Al ({a} A)") + "; 2 hots + neutral + 6 Cu ground (310.12). Feeder schedule: E-008.",
             "Grounding: two 5/8 in. x 8 ft rods, 6 ft or more apart, tops at or below grade (the old rod is exposed); 6 AWG Cu to the rods (250.66(A)). Metal water pipe (if any) bonded with "
             "2 AWG Cu (Table 250.102(C)(1) for this service) within 5 ft of where it enters. No gas pipe: the building is all electric "
             "(Mountaineer Gas removes the meters and caps the service). Bonding bar for phone and cable at the stack (250.94).",
             "Internet, cable and phone: one entry box (NEMA 3R) here, for the provider; one 1 in. conduit into the lower flat's ceiling, then one to each flat's network box "
             "beside its panel (E-008). Bonded to the bar at the stack."]
    y = 9.95; cx0 = 5.25
    bg.text(cx0, y, "NOTES TO THE ELEVATION", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .2
    for n, t in enumerate(items, 1):
        bg.add_patch(Circle((cx0 + .07, y), .075, fc="white", ec=FD, lw=.6)); bg.text(cx0 + .07, y, str(n), fontsize=4.4, color=FD, ha="center", va="center", fontweight="bold")
        ls_ = b.wrap(t, 58)
        for j, ln in enumerate(ls_): bg.text(cx0 + .22, y - j * .122, ln, fontsize=4.9, color=INK, va="center")
        y -= .122 * len(ls_) + .07
    y -= .1
    bg.text(cx0, y, "OLD SERVICE CABLE: IS IT BIG ENOUGH?", fontsize=6.4, fontweight="bold", color=INK, va="center"); y -= .16
    chk = [["", "Ampacity at 75 C", "Needed", "OK?"], ["Old cable, if 4/0 Al SE (typical)", "180 A", f"{sa:,.0f} A", "No"], ["Old cable, if 2/0 Cu SE", "175 A", f"{sa:,.0f} A", "No"],
           [f"New: {cu_s} Cu", f"{cu_a} A", f"{sa:,.0f} A", "Yes"], [f"New: {al_s} Al", f"{al_a} A", f"{sa:,.0f} A", "Yes"]]
    table(bg, cx0, y, [1.35, .7, .5, .35], chk, fs=4.9, rh=.15)
    # ================================================================ riser diagram
    rx = 8.45
    bg.text(rx, 9.95, "RISER DIAGRAM", fontsize=6.6, fontweight="bold", color=INK, va="center")
    def boxl(x, y, w, h, t, col=FD, fs=4.6):
        bg.add_patch(Rectangle((x, y), w, h, fc="white", ec=col, lw=.8, zorder=5))
        ls_ = t.split("\n")
        for j, ln in enumerate(ls_): bg.text(x + w / 2, y + h / 2 + (len(ls_) - 1) * .06 - j * .12, ln, fontsize=fs, color=col, ha="center", va="center", zorder=6)
    boxl(9.85, 9.45, 1.6, .36, "Mon Power overhead drop")
    bg.plot([10.65, 10.65], [9.45, 9.05], color=FD, lw=1.5); bg.text(10.72, 9.25, f"{cu_s} Cu or {al_s} Al, {sa:,.0f} A load", fontsize=4.5, color=FD, va="center")
    bg.add_patch(Rectangle((9.2, 8.2), 2.9, .85, fc="white", ec=FD, lw=.9, zorder=5))
    bg.text(10.65, 8.95, "METER STACK (outdoors)", fontsize=4.7, color=FD, ha="center", va="center", fontweight="bold", zorder=6)
    for i, k in enumerate("ABC"):
        bx = 9.45 + i * .9
        bg.add_patch(Circle((bx + .2, 8.62), .12, fc="#eef4fb", ec=FD, lw=.6, zorder=6)); bg.add_patch(Rectangle((bx + .07, 8.26), .26, .16, fc="#d9dde2", ec=FD, lw=.5, zorder=6))
        bg.text(bx + .52, 8.45, f"main {k}\n{q.MAIN[k]} A", fontsize=4.2, color=FD, va="center", zorder=6, linespacing=1.0)
    for i, (k, t, ln_) in enumerate((("A", f"PANEL A, lower flat\n200 A, 40 sp.\n{q.MAIN['A']} A main", "about 15 ft"), ("B", f"PANEL B, middle flat\n200 A, 40 sp.\n{q.MAIN['B']} A main", "about 40 ft"),
                                     ("C", f"PANEL C, upper flat\n200 A, 40 sp.\n{q.MAIN['C']} A main", "about 55 ft"))):
        bx = 9.65 + i * .9
        bg.plot([bx, bx], [8.2, 7.25], color=FD, lw=1.2, ls=(0, (4, 1.5)))
        bg.text(bx + .05, 7.72, f"{ln_}", fontsize=4.0, color=FD, va="center", rotation=90)
        boxl(bx - .4, 6.6, .8, .62, t, fs=3.8)
    bg.text(rx, 6.42, "Feeders: " + _feeders(lambda ks, a: f"{ks} {q.T31012[a][0]} Cu / {q.T31012[a][1]} Al") + "; + 6 Cu ground, 2 in. conduit (fits 200 A later).", fontsize=4.4, color=INK, va="center")
    bg.plot([12.1, 12.55, 12.55], [8.5, 8.5, 7.95], color="#2f7d32", lw=.9)
    bg.text(12.6, 7.9, "6 Cu to\n2 rods;\nwater pipe\nbonded", fontsize=4.0, color="#2f7d32", va="top", linespacing=1.05)
    # ================================================================ schematic section: where the feeders go
    sx0, sy0 = 8.45, 3.55
    bg.text(rx, 6.15, "WHERE THE FEEDERS GO: SECTION THROUGH THE HOUSE (schematic, looking north)", fontsize=6.0, fontweight="bold", color=INK, va="center")
    Xs = lambda yy: sx0 + 4.4 - (yy + 3.0) * .135; Zs = lambda z: sy0 + (z + 1.5) * .068          # east on the right
    for z0, z1, lab in ((-1.5, 7.9, "LOWER FLAT"), (7.9, 18.0, "MIDDLE FLAT"), (18.0, 27.4, "UPPER FLAT"), (27.4, 35.0, "ATTIC (upper flat)")):
        bg.add_patch(Rectangle((Xs(27.5), Zs(z0)), Xs(0.3) - Xs(27.5), Zs(z1) - Zs(z0), fc="#f7f8f9", ec="#8a9099", lw=.6, zorder=2))
        bg.text(Xs(24.0), Zs(max(z0, 0)) + .1, lab, fontsize=4.0, color=GREY, va="bottom", zorder=3)
    bg.plot([Xs(30), Xs(-4)], [Zs(0)] * 2, color=INK, lw=.8, zorder=3)
    bg.add_patch(Rectangle((Xs(8.5), Zs(-1.5)), Xs(6.1) - Xs(8.5), Zs(35.0) - Zs(-1.5), fc="none", ec=FD, lw=.6, ls=(0, (2, 1.5)), zorder=4, hatch="////", alpha=.5))
    bg.text(Xs(8.5) - .04, Zs(31.0), "chase", fontsize=4.0, color=FD, ha="right", va="center", zorder=5)
    bg.add_patch(Rectangle((Xs(-.6) - .05, Zs(2.8)), .2, Zs(6.3) - Zs(2.8), fc="white", ec=FD, lw=.8, zorder=6))
    bg.text(Xs(-.6) + .18, Zs(4.5), "meters", fontsize=4.0, color=FD, va="center", zorder=6)
    fz = 6.5; pa, pb, pc = (2.4, 4.5), (12.4, 13.5), (2.35, 23.0)
    def fl_(pts, lab=None, **kw): bg.plot([Xs(p[0]) for p in pts], [Zs(p[1]) for p in pts], color=FD, lw=1.1, ls=(0, (4, 1.4)), zorder=7, **kw)
    fl_([(-.4, 6.3), (-.4, fz), (pa[0], fz), (pa[0], pa[1] + .6)])                                              # each feeder out of the stack
    fl_([(-1.1, 6.3), (-1.1, fz + .5), (7.6, fz + .5), (7.6, 17.0), (pb[0], 17.0), (pb[0], pb[1] + .6)])
    fl_([(-1.6, 6.3), (-1.6, fz + 1.0), (6.8, fz + 1.0), (6.8, 18.6), (pc[0] + .3, 18.6), (pc[0] + .3, pc[1] - .6)])
    for (yy, zz), k in ((pa, "A"), (pb, "B"), (pc, "C")):
        bg.add_patch(Rectangle((Xs(yy) - .07, Zs(zz - .6)), .14, Zs(zz + .6) - Zs(zz - .6), fc=FD, ec=FD, zorder=8))
        bg.text(Xs(yy) - .12, Zs(zz), f"panel {k}", fontsize=4.2, color=FD, ha="right", va="center", fontweight="bold", zorder=8)
    bg.text(Xs(-.4), Zs(-1.5) - .12, "east wall", fontsize=4.0, color=GREY, ha="center", va="top")
    bg.text(Xs(27.0), Zs(-1.5) - .12, "west wall", fontsize=4.0, color=GREY, ha="center", va="top")
    for t, yy in (("A: 15 ft in the lower flat's ceiling to panel A.", 3.25), ("B, C: in the same ceiling to the old chimney chase, then up it. B leaves at the", 3.12),
                  ("middle flat's ceiling for panel B; C at the upper flat's floor for panel C.", 2.99), ("Firestop the chase at every floor.", 2.86)):
        bg.text(rx, yy, t, fontsize=4.6, color=INK, va="center")
    # ================================================================ key plan
    kx, ky, ks = 9.35, 1.08, .04
    bg.text(rx, 2.62, "KEY PLAN", fontsize=6.0, fontweight="bold", color=INK, va="center")
    P = q.outline(4); xs_, ys_ = P.exterior.xy
    bg.add_patch(MPoly([(kx + (27.5 - y_) * ks, ky + x_ * ks) for x_, y_ in zip(xs_, ys_)], closed=True, fc="#f4f6f8", ec=INK, lw=.7))
    bg.plot([kx - 2 * ks, kx + 30 * ks], [ky + 36.2 * ks] * 2, color=INK, lw=1.0)
    bg.text(kx + 13.5 * ks, ky + 37.4 * ks, "FOREST AVE", fontsize=5.2, color=INK, ha="center", va="center", fontweight="bold")
    mxp, myp = meter_pos()
    bg.add_patch(Rectangle((kx + (27.5 - myp) * ks - .01, ky + (mxp - 1.6) * ks), .09, 3.2 * ks, fc=FD, ec=FD))
    bg.annotate("meters: east wall, north end\n= LEFT side seen from Forest Ave", xy=(kx + (27.5 - myp) * ks + .1, ky + mxp * ks), xytext=(kx + 1.75, ky + 1.35),
                fontsize=4.6, color=FD, arrowprops=dict(arrowstyle="->", color=FD, lw=.6), va="center")
    import b390_m as m_
    L3 = m_.bay_layout()
    for x in m_.pocket()["units"]:
        cx_, cy_ = L3["xs"] - x["vc"], (x["u0"] + x["u1"]) / 2 + L3["ye"]
        bg.add_patch(Rectangle((kx + (27.5 - cy_) * ks - .035, ky + cx_ * ks - .035 - .06), .07, .07, fc="#f3e9f7", ec=HV, lw=.5))   # (shown a little off the wall)
    nb = b.de.FX["north_in_building_frame"]; nv = (-nb[1], nb[0]); ncx, ncy = kx - .42, ky + .55
    bg.add_patch(Circle((ncx, ncy), .13, fill=False, ec=INK, lw=.5))
    bg.annotate("", xy=(ncx + nv[0] * .12, ncy + nv[1] * .12), xytext=(ncx - nv[0] * .1, ncy - nv[1] * .1), arrowprops=dict(arrowstyle="-|>", lw=.8, color=INK))
    bg.text(ncx + nv[0] * .23, ncy + nv[1] * .23, "N", fontsize=4.6, fontweight="bold", ha="center", va="center", color=INK)
    bg.text(kx + .18, ky - .3, "Heat pumps: west pocket,\nshutoffs on the south wall (E-201)", fontsize=4.4, color=HV, va="center", ha="left")
    bg.text(kx + 13.5 * ks, ky + 14 * ks, "390 FOREST\n(rear building)", fontsize=4.4, color=GREY, ha="center", va="center")
    bad = b.clarity(fig, None, None, bg); print("E-004 text clashes:", len(bad)); [print("   ", m) for m in bad[:10]]
    b.save(fig, "E-004", pdf)


# ---------------------------------------------------------------------------------------------- E-201: heat pump circuits and shutoffs
def cond_runs():
    """Each heat pump circuit's run, ft: inside (panel up, to its chase, down it, along the line-set route in the lower flat's ceiling to the
    junction box at the south wall) and outside (through the wall, wireway, shutoff, down, buried along the units' west side, whip)."""
    import b390_m as m
    import b390_mr as mr
    PK = m.pocket(); SH = m.SHUT; L3 = m.bay_layout(); pm = mr.layout(3)["ls_main"]["path"]
    jb = (pm[2][0], SH["way"][0] + 1.6 + L3["ye"])                       # junction box on the route, behind the wireway (plan x, y)
    seg = 0.0
    for a_, c_ in zip(pm[:-1], pm[1:]):
        if c_[1] >= jb[1] and a_[1] < jb[1]: seg += math.dist(a_, (c_[0], jb[1])); break
        seg += math.dist(a_, c_)
    def to(fl, p0, p1): return abs(p0[0] - p1[0]) + abs(p0[1] - p1[1])
    pan = {k: next(f for f in b.LV[fl]["fx"] if f[0] == "panel") for k, fl in (("A", 3), ("B", 4), ("C", 5))}
    pc = {k: ((f[1] + f[3]) / 2, (f[2] + f[4]) / 2) for k, f in pan.items()}
    ch = {fl: ((c_[0] + c_[2]) / 2, (c_[1] + c_[3]) / 2) for fl, c_ in mr.CHASE.items()}
    inside = {"A": 2 + to(3, pc["A"], pm[0]) + seg, "B": 2 + to(4, pc["B"], ch[4]) + 8.5 + seg, "C": 2 + to(5, pc["C"], ch[5]) + 17.5 + seg}
    out = {}
    for x in PK["units"]:
        k = x["k"]; a_, c_ = SH["d"][k]
        o = 1.0 + (SH["way"][2] - SH["h"][1]) + SH["h"][0] + (24.9 - (a_ + c_) / 2) + (SH["conduit_u"] - 24.9) + (x["vc"] + .3 - SH["conduit_v"]) + 2.0 + 1.5
        out[k] = dict(inside=inside[k], outside=o, total=inside[k] + o + 3.0)
    return out


def condenser_sheet(pdf):
    import b390_m as m
    PK = m.pocket(); P_ = m.POCKET; SH = m.SHUT; S = PK["S"]; U = PK["units"]; face = PK["st"].face441; R_ = cond_runs()
    notes = [("This sheet", ["Power for 390's three heat pumps in the", "west pocket: where each circuit runs, the", "shutoffs on 390's south wall at the deck's", "west end, the wire."]),
             ("Rules used", ["Shutoff within sight of each unit and", "readily reached (440.14); 3'-0\" clear in", "front (110.26). No service outlet (Code", "Enforcement). Outdoor GFCI (210.8(F)).",
                             "Wire at least the unit's MCA; breaker no", "more than its MOCP (440.32, 440.22).", "Size every one to the nameplate bought."])]
    fig, bg, _ = b.bsheet("E-201", "Heat pumps: circuits and shutoffs", 0, notes, sub="Rear yard · west pocket and 390's south wall")
    _scale(fig, "Plan and elevation 3/8 in. = 1 ft · on 11 x 17")
    bg.text(.5, 10.25, "HEAT PUMP CIRCUITS AND SHUTOFFS", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")

    # ============ 1 how each circuit gets there (schematic)
    head(.5, 9.95, "1  HOW EACH CIRCUIT GETS THERE (not to scale)")
    def bx(x, y, w, h, t, col=FD, fs=4.2, fc="white"):
        bg.add_patch(Rectangle((x, y), w, h, fc=fc, ec=col, lw=.7)); ls_ = t.split("\n")
        for j, ln in enumerate(ls_): bg.text(x + w / 2, y + h / 2 + (len(ls_) - 1) * .055 - j * .11, ln, fontsize=fs, color=col if fc == "white" else "white", ha="center", va="center")
    ys = {"C": 9.2, "B": 8.6, "A": 8.0}; chx = 2.15; ceil_y = 7.55; jx = 3.35; wx = 3.95
    for k, y_ in ys.items():
        bx(.6, y_ - .2, 1.15, .42, f"PANEL {k}\n{panel_room(k)}", fs=3.9)
        if k == "A": bg.plot([1.75, 1.95, 1.95, jx], [y_, y_, ceil_y - .12, ceil_y - .12], color=PW, lw=1.0)
        else:
            o = {"B": 0, "C": .1}[k]; bg.plot([1.75, chx + o, chx + o, jx], [y_, y_, ceil_y + o, ceil_y + o], color=PW, lw=1.0)
    bg.add_patch(Rectangle((chx - .08, ceil_y - .03), .34, ys["C"] - ceil_y + .13, fc="none", ec=FD, lw=.5, ls=(0, (1.5, 1.5))))
    bg.text(chx + .1, ys["C"] + .2, "old chimney chase", fontsize=3.9, color=FD, ha="center", va="center")
    bg.text((1.95 + jx) / 2 + .25, ceil_y + .25, "lower flat's ceiling, with the line sets", fontsize=3.9, color=PW, ha="center", va="center")
    bx(jx, ceil_y - .25, .35, .45, "J", fs=4.6)
    bg.add_patch(Rectangle((wx - .12, 6.75), .1, 1.6, fc="#e7e2d3", ec="#6b6555", lw=.5)); bg.text(wx - .07, 8.5, "390's south\nwall", fontsize=3.8, ha="center", va="center", linespacing=1.05)
    bg.plot([jx + .35, wx + .1], [ceil_y, ceil_y], color=PW, lw=1.6)
    bx(wx + .1, ceil_y - .12, .7, .24, "wireway", fs=3.8, col="#4a5059")
    for i, k in enumerate("ABC"):
        y_ = 7.15 - i * .38
        bg.plot([wx + .45, wx + .45, wx + .95], [ceil_y - .12, y_ + .1, y_ + .1], color=PW, lw=.8)
        bx(wx + .95, y_ - .02, .38, .24, f"D-{k}", fs=3.8, col=INK, fc="#4a5059")
        bg.plot([wx + 1.33, wx + 1.6], [y_ + .1, y_ + .1], color=PW, lw=.8, ls=(0, (3, 1)))
        bx(wx + 1.6, y_ - .04, .42, .28, f"HP-{k}", fs=3.9, col=HV)
    for t_, (x_, y_) in (("NM-B inside", (2.6, 7.3)), ("THWN-2 in conduit outside", (wx + 1.45, ceil_y + .25))):
        bg.text(x_, y_, t_, fontsize=3.9, color=GREY, ha="center", va="center")

    # ============ 2 plan
    sc = .375; ua, ub, va, vb = 20.5, 31.5, -3.5, 14.5; Xp, Yp = 13.1 - 3.5 * sc, 5.45
    Pp = lambda u, v: (Xp - v * sc, Yp + (u - ua) * sc)
    head(6.35, 9.95, "2  PLAN: SHUTOFFS, CONDUITS AND UNITS (3/8 in. = 1 ft), turned like the floor plans")
    from shapely.geometry import box as sbox
    def poly_(g, **kw):
        for G_ in (g.geoms if hasattr(g, "geoms") else [g]):
            if not G_.is_empty and G_.geom_type == "Polygon": bg.add_patch(MPoly([Pp(x, y) for x, y in G_.exterior.coords], closed=True, **kw))
    def R(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = Pp(u0, v0), Pp(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    win = sbox(ua, va, ub, vb)
    poly_(PK["w390"].intersection(win), fc="#f1ede3", ec="#6b6555", lw=.8)
    deck = sbox(ua, 0, P_["u_deck"], vb).difference(S["b441"]); poly_(deck.intersection(win), fc="#efe4cf", ec="none")
    poly_(S["b441"].intersection(win), fc="#eef0f2", ec="#6b7480", lw=.6)
    vv = np.linspace(va, vb, 30); bg.plot([Pp(PK["lot_u"](v), v)[0] for v in vv], [Pp(PK["lot_u"](v), v)[1] for v in vv], color="#444", lw=.9, ls=(0, (6, 2, 1.5, 2)))
    bg.plot([Pp(P_["u_deck"], 0)[0], Pp(P_["u_deck"], min(vb, face(P_["u_deck"])))[0]], [Pp(P_["u_deck"], 0)[1]] * 2, color=INK, lw=1.6)
    g0, g1 = P_["gate"]; bg.plot([Pp(P_["u_deck"], g0)[0], Pp(P_["u_deck"], g1)[0]], [Pp(P_["u_deck"], 0)[1]] * 2, color="#efe4cf", lw=2.4, solid_capstyle="butt")
    for x in U:
        R(x["u0"], x["v0"], x["u1"], x["v1"], fc="white", ec=HV, lw=.9)
        R(x["u1"] - .22, x["v0"] + .35, x["u1"], x["v1"] - .35, fc="white", ec=HV, lw=.4)
        cx_, cy_ = Pp((x["u0"] + x["u1"]) / 2, x["vc"])
        bg.text(cx_, cy_ + .07, x["tag"], fontsize=4.8, fontweight="bold", color=HV, ha="center", va="center")
        bg.text(cx_, cy_ - .1, f"{ckt_no(x['k'], 'AC')}, {q.AC[x['k']]['mocp']} A 2P", fontsize=3.9, color=PW, ha="center", va="center", fontweight="bold")
    for k, (a_, c_) in SH["d"].items():
        R(a_, .02, c_, .3, fc="white", ec=INK, lw=.5); bg.plot([Pp(a_ + .08, .06)[0], Pp(c_ - .08, .26)[0]], [Pp(a_ + .08, .06)[1], Pp(c_ - .08, .26)[1]], color=INK, lw=.5); bg.text(*Pp((a_ + c_) / 2, 1.05), f"D-{k}", fontsize=3.6, color=INK, ha="center", va="center", rotation=90)
    R(SH["way"][0], -.02, SH["way"][1], .12, fc="#b9bec4", ec="#4a5059", lw=.4)
    R(P_["u_deck"] - .29, .85, P_["u_deck"], 1.14, fc="#c8ab7c", ec="#6b5235", lw=.5, zorder=6)          # the rail's end post, set off the wall
    R(SH["work"][0], .35, SH["work"][1], SH["work"][2], fc="none", ec=INK, lw=.45, ls=(0, (1.5, 1.5)))
    bg.text(*Pp(sum(SH["work"][:2]) / 2, 2.15), "3'-0\" clear\n(110.26)", fontsize=3.6, color=INK, ha="center", va="center", linespacing=1.05)
    # inside: the cables along the line-set route to the junction box
    jbu = SH["way"][0] + 1.6; vin = -(2.39 - .76)
    bg.plot([Pp(ua, vin)[0], Pp(jbu, vin)[0], Pp(jbu, -.25)[0]], [Pp(ua, vin)[1], Pp(jbu, vin)[1], Pp(jbu, -.25)[1]], color=PW, lw=1.0, ls=AC_LS)
    R(jbu - .2, vin - .2, jbu + .2, vin + .2, fc="white", ec=PW, lw=.7); bg.text(*Pp(jbu, vin - .6), "J", fontsize=4.2, color=PW, ha="center", va="center", fontweight="bold")
    # outside: conduits west along the wall, buried along the units' west side, a whip into each control box
    cu, cv = SH["conduit_u"], SH["conduit_v"]
    for x in U:                                                    # nested: the farthest unit's conduit outermost, none crossing
        i = "ABC".index(x["k"]); ov, ou = (i - 1) * .12, (1 - i) * .12; a_, c_ = SH["d"][x["k"]]; m_ = (a_ + c_) / 2
        pts = [(m_, .3), (m_, cv + ov), (cu + ou, cv + ov), (cu + ou, x["vc"] + .3), (x["u1"], x["vc"] + .3)]
        bg.plot([Pp(*p)[0] for p in pts], [Pp(*p)[1] for p in pts], color=PW, lw=.8)
    lab = lambda u, v, t, fs=4.0, col=INK, ha="center": bg.text(*Pp(u, v), t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.1, path_effects=HALO)
    lab(25.3, -2.4, "390: lower flat\n(scan)", fs=4.0)
    lab(21.8, 7.5, "DECK", fs=4.4, col="#6b5235")
    bg.text(*Pp(22.2, vin - .45), "3 circuits in the ceiling (1)", fontsize=3.8, color=PW, ha="center", va="center", rotation=90, path_effects=HALO)
    lab(cu + .5, 9.0, "3/4 in. Sch 80 PVC, buried 18 in.; LFNC whip into each unit", col=PW, ha="center", fs=3.8)
    lab(P_["u_deck"] - .5, (g0 + g1) / 2, "gate", fs=3.8)
    lab(PK["lot"] + .35, 6.0, "lot line (county map)", col="#444", fs=3.8)
    _north(bg, 12.9, 5.1, PK["S"]) if False else None
    d_ = np.array([-S["s"][1], S["w"][1]]); d_ /= np.linalg.norm(d_)
    nx_, ny_ = 12.85, 5.05
    bg.annotate("", xy=(nx_ + d_[0] * .14, ny_ + d_[1] * .14), xytext=(nx_ - d_[0] * .14, ny_ - d_[1] * .14), arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=INK, lw=.9))
    bg.text(nx_ + d_[0] * .27, ny_ + d_[1] * .27, "N", fontsize=5.0, fontweight="bold", ha="center", va="center", color=INK)

    # ============ 3 circuit schedule
    head(.5, 5.55, "3  CIRCUITS")
    rows = [["Serves", "Panel / ckt", "Breaker", "Inside (NM-B)", "Outside (THWN-2, conduit)", "Shutoff", "Run", "V drop at MCA"]]
    for x in sorted(U, key=lambda u_: u_["k"]):
        k = x["k"]; ac = q.AC[k]; wire = {15: "12", 20: "12", 30: "10"}[ac["mocp"]]; cmil = {"12": 6530, "10": 10380}[wire]; L_ = R_[k]["total"]
        vd = 100 * 2 * 12.9 * ac["mca"] * L_ / cmil / q.V
        rows.append([f"HP-{k}, MCA {ac['mca']:g} A", ckt_no(k, 'AC'), f"{ac['mocp']} A, 2 P, GFCI", f"{wire}/2 with ground", f"2 #{wire} + #{wire} G, 3/4 in.", f"D-{k}, 30 A", f"about {L_:.0f} ft", f"{vd:.1f} %"])
    y = table(bg, .5, 5.4, [.95, .55, .7, .72, 1.05, .52, .52, .6], rows, fs=4.4, rh=.135) - .14
    for t_ in ["Inside: the cables run with the line sets (M-202): B and C down the chase, all three across the lower flat's ceiling to a",
               "4-11/16 in. junction box at the south wall. Bundled, they still carry their load (334.80: 6 conductors at 80 % of the 90 C",
               "rating: 12 AWG 24 A, more than the 15-20 A breakers). 1-1/4 in. nipple through the wall into the wireway.",
               "Outside: wireway 6 x 6 in. rain-tight; shutoffs 30 A, 240 V, non-fused, rain-tight (NEMA 3R), lockable; each load side in its",
               "own 3/4 in. Sch 80 PVC, west along the wall just above the deck, into the ground past the rail post, buried 18 in. (Table 300.5)",
               "along the units' west side; up at each pad into a 3/4 in. liquidtight whip (LFNC, 6 ft max.) to the control box.",
               "No service outlet at the units: Morgantown Code Enforcement agreed to no outdoor receptacles (210.63); keep that approval with the permit.",
               "The heat pump breakers are 2-pole GFCI (210.8(F)): confirm with the maker that the unit runs on one.",
               "Breakers and wire: Goodman GLZS4B, MCA 11.2 A, max. 15 A; 12 AWG gives room for another unit up to 20 A (its own breaker).",
               "Junction box J in the lower flat's ceiling stays accessible: an access panel if the ceiling is closed (314.29).",
               "The rail's end post stands about 10 in. off the wall so the conduits pass behind it; fill the gap between the post and the wall so no",
               "4 in. sphere passes (guard rule). At the deck's end the conduits go down into the ground: 18 in. of cover (Table 300.5)."]:
        bg.text(.5, y, t_, fontsize=4.55, color=INK, va="center"); y -= .122

    # ============ 4 elevation
    head(6.35, 4.55, "4  SHUTOFFS ON 390's SOUTH WALL, FROM THE DECK (3/8 in. = 1 ft)")
    m.shutoff_elev(bg, 6.7, 1.25, .375, dims_west=True)
    bad = b.clarity(fig, None, None, bg); print("E-201 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "E-201", pdf)



# ---------------------------------------------------------------------------------------------- general notes sheet
GEN = ["Scope: full gut. Every panel, circuit, box, device, fixture and the service entrance are new; nothing existing is reused. Design intent "
       "to NEC 2020 (confirm the edition Morgantown enforces) and Mon Power's rules; the licensed electrician confirms, pulls the permit and adjusts to the inspector.",
       "Service: replace the service entrance in its present place, east wall north end (left side seen from Forest Ave): new conductors, "
       "3-position meter stack with a meter-main for each flat (" + _mains() + "), new grounding. Mon Power to set the drop and meters. See E-004.",
       "Panels: one 200 A, 40-space main-breaker load center in each flat (A lower, B middle, C upper incl. the attic and its stair hall), mains "
       + _mains() + ": each flat's load by the lower legal NEC method (220.82; the standard method is also shown) is 90 % of its main or less (E-002). Type 2 surge protector in each; feeders "
       "in 2 in. conduit so a 200 A main and feeder can follow. Directories typed. Working space 30 x 36 in., 6.5 ft high, clear at all three (E-005 to E-007). "
       "Interrupting ratings (fault study E-008): meter-mains and panel A 22 kA (fully rated, or a listed series rating with the meter-main, 240.86(B)); "
       "panels B and C 10 kA. Available fault current marked on the meter stack (110.24).",
       "Wiring: copper NM-B in walls and floors of each flat; feeders in conduit (E-004, E-008). A flat's cables stay in that flat or the chase, except "
       "the heat pump circuits HP-B and HP-C, which cross the lower flat's ceiling to junction box J (E-201). Boxes in the "
       "fire-rated walls and floors between flats: listed, putty pads where boxes are back to back, firestop every penetration.",
       "Kitchens: 3 or 4 counter circuits per flat, 20 A each, counter receptacles alternating between them so high-wattage appliances "
       "(air fryers, kettles, toasters) are spread out; refrigerator, dishwasher and microwave-hood each on their own 20 A circuit; range 50 A, 240 V.",
       "Laundry: washer 20 A circuit of its own; dryer 30 A, 240 V, 4-wire receptacle (NEMA 14-30), kept as drawn: the ventless heat-pump dryer (owner, 20 Dec 2026: "
       "LG DLHC5502W, 15 A nameplate) runs on it; no dryer vent.",
       "Baths: one fan / LED light combination in the middle of the ceiling (UL listed for tub / shower use on a GFCI circuit: the suite lighting "
       "circuits are dual-function AFCI + GFCI; shared bath 305, on the common circuit, through a GFCI dead-front in its switch box so the smoke / CO "
       "alarms stay off GFCI, NFPA 72), and an LED anti-fog mirror (the owner's front + back lit style, UL listed, about 40 W) as wide as "
       "the vanity (24, 30 or 36 in.; 48 in. over bath 305's double vanity, its GFCI on the side wall; the 60 in. size does not fit), hardwired from a box behind it on its own switch; its touch dimmer and memory "
       "stay in the mirror. 3-gang at the door: light, mirror, fan boost (bath 305: a 4th gang, its GFCI dead-front). The bath's receptacle has its own 20 A GFCI circuit (210.11(C)(3)).",
       "Circuit groups: each bedroom with its own bath has a suite lighting circuit (bedroom lights, the bath's fan / light and mirror) and a "
       "separate bedroom receptacle circuit; bedrooms without a bath of their own (303, 304) share one bedroom lighting circuit; the living room, "
       "kitchen, halls, laundry, shared bath, entry light, doorbell transformer and all smoke / CO alarms are on the flat's common lighting circuit "
       "(AFCI); living room and hall receptacles and the network box share one circuit. GFCI protection is at the breaker (GFCI or DF, E-005 to E-007): "
       "receptacles are standard tamper resistant; GFCI on the plans marks the outlets that need it anywhere (counters, baths, laundry). In the "
       "lower flat (partly below grade) every receptacle is GFCI protected by its DF breaker (210.8(A)(5)).",
       "Heating and cooling (M-001), all electric: each air handler (backup strips built in) on its own 240 V 2-pole circuit to the pull-out disconnect on "
       "the unit, NM-B sized at 60 C (334.80): " + "; ".join(f"{k} {q.AC[k]['ah_mop']} A, {AH_WIRE(q.AC[k]['ah_mca']).split('/')[0]} AWG" for k in "ABC") + ". Heat pumps in the west pocket on 2-pole "
       "GFCI circuits at their nameplate (" + ", ".join(f"{k} {q.AC[k]['mocp']} A" for k in "ABC") + "), shutoffs on 390's south wall at the deck's west end (E-201). "
       "Upper flat's stair hall: 1,000 W wall heater EWH-1 on panel C. Zone panel, dampers and heat pump thermostats are 24 V from the air handlers. Condensate pump "
       "(if needed) on the mechanical circuit. Equipment connection schedule: E-008.",
       "Switches: on the latch side of each door, 48 in. to the center; never behind a door, inside its swing or beside tall equipment. Every switch "
       "is checked against every door; where the latch side has no wall, the switch goes on the nearest clear wall (E-101 to E-104). 3-way pairs "
       "across floors are named in the keynotes.",
       "Lighting: LED recessed downlights throughout, laid out and checked point by point (E-003, E-301 to E-304) on each room's real shape: average "
       "at the target, never below the minimum (fc, average / minimum: living rooms, bedrooms, halls and stairs 15 / 10; kitchens 30 / 20 on the counters; "
       "laundry 30 / 20; mechanical 20 / 10), lights in full, even rows, 1.5 ft or more from every wall (centered in stair flights and closet-size "
       "rooms), none over tall equipment or in front of a closet; walls block direct light in the calculation. Kitchen cans over the counters' front "
       "edge, 2 ft from the wall; no under-cabinet lights. Stairs lit over every flight, 3-way switches top and bottom (IRC R303.7, NEC 210.70(A)(2)); "
       "where a stair has no ceiling over it (open well) LED wall lights WL go on the well's walls, 7'-0\" over the treads: the attic stair's landing and "
       "upper flight, WL-1 to WL-3 (E-103); the upper flat's entrance stair in hall 213, WL-4 and WL-5 (E-102). "
       "Plain switches: no dimmers or sensors. "
       "Closets: no light. Exterior: dusk-to-dawn light at each entrance on the flat's common lighting circuit.",
       "Smoke and CO alarms: combination smoke / CO alarms everywhere (every bedroom, outside each sleeping area, every level), hardwired with "
       "battery backup, interconnected within each flat, on its common lighting circuit. Each bedroom's alarm just inside its door, 3 ft or more from a bath door "
       "and a supply register (IRC R314.3.3).",
       "Doorbells: a button outside each flat's entrance, a chime in its hall, a 16 V, 30 VA transformer beside the panel on the flat's common "
       "lighting circuit (no circuit of its own); a video doorbell runs on the same wiring.",
       "Internet, cable and phone: one entry box beside the meters for the provider; a 1 in. conduit to a network box (28 in. structured-media "
       "enclosure) beside each panel, with a receptacle inside on the living room circuit; a data / TV outlet (Cat 6 and RG6) in each bedroom and "
       "living room, home-run to it (E-004, E-008).",
       "Plan conventions: lighting E-101 to E-104, power E-111 to E-114. The devices of one circuit are wired together with arcs; "
       "the home run arrow toward the panel carries the panel-circuit tag (A-14, or A-1,3 for a 2-pole breaker), and its ticks are the conductors "
       "(short = hot, long = neutral; every cable has a ground). Dashed arcs: switch legs. Symbols: the legend on this sheet.",
       "Mounting heights to the center: receptacles 16 in., counters 44 in., switches 48 in., microwave-hood receptacle in the cabinet above the "
       "range (about 66 in.). Receptacles tamper resistant (406.12). "
       "No outdoor receptacles, including at the heat pumps: agreed with Morgantown Code Enforcement (210.52(E), 210.63); keep their approval with the permit.",
       "Water heaters (P-001): electric tanks, 4,500 W at 240 V (A, B 50 gal; C 55 gal). Each on its own 30 A 2-pole breaker in its flat's panel, "
       "10/2 NM-B with ground (422.13: 18.75 A x 125 % = 23.4 A), to junction box J on the heater. Disconnect: that breaker, lockable in the open "
       "position (422.31(B)), or a switch within sight of the heater. A 20 A receptacle MECH beside each heater: the air handler's "
       "service receptacle (210.63) and the condensate pump (B, C). No separate leak shutoff valves (owner); WH-C has its own built in. "
       "The air handler's junction box placed so the ducts and condensate run clear of it (M-101 to M-104, P-101 to P-103)."]


def notes_sheet(pdf):
    notes = [("Read with", ["E-002 loads, E-003 lighting calculations,", "E-004 service, E-005 to E-007 panel", "schedules, E-008 feeders and equipment,", "E-101 to E-104 lighting and E-111 to",
                            "E-114 power plans, E-201 heat pump", "circuits, E-301 to E-304 lighting", "calculation points. Mechanical: M-001,", "M-101 to M-104, M-201, M-202."]),
             ("Owner's choices built in", ["Electric ranges, dryers and water heaters", "(tenants pay utilities); heat pumps with", "backup heat: all electric, no gas.", "Student rentals: 3 or 4 kitchen counter", "circuits and a data outlet in each bedroom.",
                                         "Every bath: one fan / light combo and an", "LED anti-fog mirror on its own switch.", "Recessed lights (stair well: wall lights);", "no dimmers, sensors,", "closet lights or outdoor receptacles;",
                                         "smoke / CO alarms everywhere."])]
    fig, bg, _ = b.bsheet("E-001", "Electrical general notes and legend", 0, notes, sub="Rear building · all flats"); _scale(fig, "No scale · on 11 x 17")
    bg.text(.5, 10.25, "ELECTRICAL GENERAL NOTES AND LEGEND", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.95
    for i, t in enumerate(GEN):
        bg.text(.55, y, f"{i + 1}.", fontsize=5.1, color=INK, va="center", fontweight="bold")
        for j, ln in enumerate(b.wrap(t, 124)):
            bg.text(.8, y - j * .118, ln, fontsize=5.1, color=INK, va="center")
        y -= .118 * len(b.wrap(t, 124)) + .055
    bg.text(7.3, 9.95, "LEGEND", fontsize=7.0, fontweight="bold", color=INK, va="center")
    yl = legend(bg, 7.35, 9.68, fs=5.6, rh=.19)
    S = schedules(); yy = yl - .25
    bg.text(7.3, yy, "CIRCUIT COUNT", fontsize=7.0, fontweight="bold", color=INK, va="center"); yy -= .2
    rows = [["Panel", "Flat", "Circuits", "2-pole", "Counter"]] + [[k, q.FLATS[k]["name"].split(" (")[0], f"{len(S[k][0])}", f"{sum(1 for r in S[k][0] if r[5] == 2)}", f"{q.FLATS[k]['sa']}"] for k in q.FLATS]
    table(bg, 7.3, yy, [.45, 1.15, .55, .5, .55], rows, fs=5.5, rh=.18)
    bad = b.clarity(fig, None, None, bg); print("E-001 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "E-001", pdf)


SHEETS = [("E-001", "Electrical general notes and legend", notes_sheet), ("E-002", "Electrical load calculations", q.load_sheet),
          ("E-003", "Lighting calculation summary", q.light_sheet), ("E-004", "Service, meters, feeders and grounding", service_sheet),
          ("E-005", "Panel schedule A", lambda pdf: panel_sheet(pdf, "A")), ("E-006", "Panel schedule B", lambda pdf: panel_sheet(pdf, "B")),
          ("E-007", "Panel schedule C", lambda pdf: panel_sheet(pdf, "C")), ("E-008", "Feeders, equipment and internet", feeder_sheet)] + [
          (n, t, (lambda fl_, n_, m_: (lambda pdf: plan_sheet(pdf, n_, fl_, m_)))(fl, n, md)) for n, t, fl, md in
          [(f"E-10{i + 1}", f"{TITLE[fl]}: lighting", fl, "light") for i, fl in enumerate((3, 4, 5, 6))] +
          [(f"E-11{i + 1}", f"{TITLE[fl]}: power", fl, "power") for i, fl in enumerate((3, 4, 5, 6))]] + \
         [(f"E-30{i + 1}", f"{TITLE[fl]}: lighting calculation points", (lambda fl_, n_: (lambda pdf: q.light_plan(pdf, n_, fl_)))(fl, f"E-30{i + 1}"))
          for i, fl in enumerate((3, 4, 5, 6))] + [("E-201", "Heat pumps: circuits and shutoffs", condenser_sheet)]

if __name__ == "__main__":
    _check_mech()
    from matplotlib.backends.backend_pdf import PdfPages
    out = os.path.join(b.HERE, "drawings", "390-Forest_Electrical_Rev3.pdf" if len(sys.argv) < 2 else "_test_e.pdf")
    with PdfPages(out) as pdf:
        for n, _t, fn in SHEETS:
            if len(sys.argv) < 2 or n in sys.argv[1:]: fn(pdf)
    print("wrote", out)
