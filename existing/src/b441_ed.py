"""441 Baird St electrical: the device model (receptacles, switches, lights, alarms, data) and the circuits.

Built from the owner-approved layout (b441_draft, draft 14) and the mechanical model (b441_mr: bath fans, closets, heat pumps), with
390's rules (owner): recessed downlights only, plain switches, no closet lights, one fan / light combo per bath (its place from the
mechanical sheets), combination smoke / CO alarms, kitchen cans over the counters' front edge, suite lighting circuits for a bedroom with
its own bath, each bath's receptacle on its own 20 A GFCI circuit, the common lighting circuit carrying the alarms (AFCI only).

Every device: dict(k=kind, p=(x, y) on the wall face or ceiling, n=(nx, ny) the wall's normal into the room (ceiling: (0, 0)),
lvl, room, ckt=circuit key, tag=text beside it). Every circuit: dict(key, panel, desc, va, amps, poles, wire, prot, cls).
"""
import math
import os
import sys
from functools import lru_cache

import numpy as np
from shapely.geometry import box, Point, Polygon, LineString
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_draft as d  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_mr as mr  # noqa: E402

T = d.T
LEVELS = ("B", "1", "2")
PANEL_OF = {"B": "SP-B", "1": "P-1", "2": "P-2"}
APT_OF = {"B": "A", "1": "A", "2": "B"}

# ---------------------------------------------------------------------------------------------- rooms: real shapes, kinds, ceilings
CEIL = {"B": 7.58, "1": 8.0, "2": 8.0}                         # basement: 7'-7" to the joists (scan); flats 8'-0" assumed
BATH_CEIL = {"1": 8.0 - mr.BATH_DROP / 12 if hasattr(mr, "BATH_DROP") and mr.BATH_DROP > 1 else 8.0 - (mr.BATH_DROP if hasattr(mr, "BATH_DROP") else 0)}


def _rooms(fl):
    L = mq.layout(fl); out = []
    for rr in L["rooms"]:
        nm, r, kind, _lab = rr
        name = nm.replace("\n", " ")
        rects = list(d.room_rects(rr))
        if name == "Bedroom 1": rects.append(d.BR1_LEG)                                       # its door end beside bath 1
        if name == "Bedroom 2": rects.append((27.38, 20.11, 30.61, 23.2))                    # the corner beside its closet
        if name.startswith("Living / dining"): rects.append((15.34, 0.33, 19.31, 5.42))      # the open part east of the fridge wall
        k = ("living" if name.startswith("Living / dining") else "livkit" if name.startswith("Living / kitchen") else "kitchen" if name == "Kitchen"
             else "bed" if name.startswith("Bedroom") else "bath" if name.startswith("Bath") else "mech" if name.startswith("Mech") else "hall" if name == "Hall"
             else "storage" if name.startswith("Storage") else "laundry" if name == "" else "closet")
        if name == "": name = "W/D closet"
        if name.startswith("Storage"): name = "Storage"
        if name.startswith("Mech"): name = "Mech. closet"
        out.append(dict(name=name, kind=k, rects=rects, lvl=fl))
    return out


ROOMS = {fl: _rooms(fl) for fl in LEVELS}


def ceil_of(fl, r):
    if r["kind"] == "bath" and fl == "1": return 8.0 - mr.BATH_DROP / 12
    if r["name"] == "Hall" and fl == "2": return 8.0                 # the soffit is along the hall's east side only; lights in the hall's open part
    return CEIL[fl]


def shape(r):
    return unary_union([box(*q) for q in r["rects"]])


def room_at(fl, p):
    pt = Point(p)
    for r in ROOMS[fl]:
        if shape(r).buffer(.05).contains(pt): return r
    return None


def room(fl, name):
    return next(r for r in ROOMS[fl] if r["name"] == name)


@lru_cache(None)
def walls(fl):
    return mr.wall_shape(fl)


@lru_cache(None)
def swings(fl):
    """Every door swing as a quarter disc, and the space behind an open door."""
    L = mq.layout(fl); out = []
    for axis, w, a0, a1, hinge, sw in L["doors"]:
        r_ = a1 - a0; hp = a0 if hinge == "lo" else a1
        c = (hp, w) if axis == "h" else (w, hp)
        disc = Point(c).buffer(r_)
        half = box(min(a0, a1), w, max(a0, a1), w + sw * r_) if axis == "h" else box(w, min(a0, a1), w + sw * r_, max(a0, a1))
        half = box(*half.bounds)
        out.append(disc.intersection(half))
    for axis, w, a0, a1 in L["bifolds"]:
        out.append(box(a0, w - .7, a1, w + .7) if axis == "h" else box(w - .7, a0, w + .7, a1))
    return unary_union(out) if out else Polygon()


TALL = ("ref", "range", "furn", "wh", "wd", "tub")


@lru_cache(None)
def fx_shapes(fl):
    L = mq.layout(fl); out = {}
    for f in L["fx"]:
        try: out.setdefault(f[0], []).append(mr.fx_shape(f))
        except Exception: pass
    return out


def fx_union(fl, kinds):
    s = fx_shapes(fl); g = [x for k in kinds for x in s.get(k, [])]
    return unary_union(g) if g else Polygon()


# ---------------------------------------------------------------------------------------------- devices
DEV = {fl: [] for fl in LEVELS}


def dev(fl, k, p, n=(0, 0), ckt="", tag="", **kw):
    x = dict(k=k, p=(round(p[0], 3), round(p[1], 3)), n=n, lvl=fl, ckt=ckt, tag=tag, **kw)
    r = room_at(fl, (p[0] + n[0] * .2, p[1] + n[1] * .2)); x["room"] = r["name"] if r else ""
    DEV[fl].append(x); return x


# ---- the wall line of a room: its perimeter less door openings, less cabinets, tubs, tall appliances and closets' bifolds
def perimeter(r):
    P = shape(r).buffer(0)
    return P.exterior


def wall_runs(fl, r, skip_kinds=("counter", "ref", "range", "tub", "uw", "wd", "van", "chase", "furn", "wh", "dw", "sink", "panel")):
    """Runs of the room's wall line (around corners) that count for NEC 210.52(A): the floor line less doors, bifolds, built-in
    cabinets and fixed appliances. Returns LineStrings, each one continuous wall space."""
    L = mq.layout(fl); line = perimeter(r)
    cut = []
    for axis, w, a0, a1, *_ in L["doors"]: cut.append(box(a0, w - .4, a1, w + .4) if axis == "h" else box(w - .4, a0, w + .4, a1))
    for axis, w, a0, a1 in L["bifolds"]: cut.append(box(a0, w - .4, a1, w + .4) if axis == "h" else box(w - .4, a0, w + .4, a1))
    for f in L["fx"]:
        if f[0] in skip_kinds:
            try: cut.append(mr.fx_shape(f).buffer(.12))
            except Exception: pass
    # walls inside the room's box that belong to another room (a closet's side) are not this room's: the room's own outline is the line
    rest = line.difference(unary_union(cut)) if cut else line
    rest = rest.intersection(walls(fl).buffer(.25))                                                # only real walls: open sides do not count
    parts = [g for g in getattr(rest, "geoms", [rest]) if g.length >= 2.0]                          # wall spaces under 2 ft do not count
    from shapely.ops import linemerge
    merged = linemerge(parts) if len(parts) > 1 else (parts[0] if parts else None)
    if merged is None: return []
    return [g for g in getattr(merged, "geoms", [merged]) if g.length >= 2.0]


def normal_in(fl, r, p):
    """The unit normal from the wall at p into room r."""
    P = shape(r); x, y = p
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if P.contains(Point(x + nx * .15, y + ny * .15)) and not P.contains(Point(x - nx * .15, y - ny * .15)): return (nx, ny)
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if P.contains(Point(x + nx * .15, y + ny * .15)): return (nx, ny)
    return (0, 1)


def corner_shift(run, s, L):
    """Keep a receptacle 0.6 ft off a corner of the run (a box needs its stud bay)."""
    coords = list(run.coords); acc = 0.0
    for a, b_ in zip(coords[:-1], coords[1:]):
        seg = math.dist(a, b_)
        for c in (acc, acc + seg):
            if abs(s - c) < .6 and 0 < c < L: s = c + (.6 if s >= c else -.6)
        acc += seg
    return min(max(s, .3), L - .3)


def place_general(fl, r, ckt, avoid=None, extra=()):
    """NEC 210.52(A): no point along the wall line more than 6 ft from a receptacle. Each run: start with n = ceil(L / 12), evenly
    spread; a spot in a door's swing or behind an open door slides along the run (up to 2 ft) to a clear one; if the run then fails
    the 6 ft rule, add one and try again."""
    out = []; sw = swings(fl); bad = sw if avoid is None else sw.union(avoid)
    for run in wall_runs(fl, r):
        Ln = run.length
        for n in range(max(1, math.ceil(Ln / 12.0 - 1e-6)), 12):
            ss = []
            for i in range(n):
                s0 = Ln * (2 * i + 1) / (2 * n); best = None
                for ds in sorted(np.arange(-2.0, 2.01, .1), key=abs):
                    s = corner_shift(run, s0 + ds, Ln)
                    if not bad.buffer(.15).contains(run.interpolate(s)): best = s; break
                ss.append(best if best is not None else corner_shift(run, s0, Ln))
            ss.sort(); gaps = [b_ - a for a, b_ in zip(ss[:-1], ss[1:])]
            if ss[0] <= 6.0 and Ln - ss[-1] <= 6.0 and all(g <= 12.0 for g in gaps): break
        for s in ss:
            q = run.interpolate(s); out.append(dev(fl, "R", (q.x, q.y), normal_in(fl, r, (q.x, q.y)), ckt))
    for p in extra: out.append(dev(fl, "R", p, normal_in(fl, r, p), ckt))
    return out


def check_210_52(fl, r, devs):
    """Every point of every wall run within 6 ft (along the run, around corners) of a receptacle on that run."""
    bad = []
    for run in wall_runs(fl, r):
        ss = sorted(run.project(Point(x["p"])) for x in devs if run.distance(Point(x["p"])) < .3)
        if not ss: bad.append(f"{fl} {r['name']}: a {run.length:.1f} ft wall space has no receptacle"); continue
        gaps = [ss[0]] + [b_ - a for a, b_ in zip(ss[:-1], ss[1:])] + [run.length - ss[-1]]
        if ss[0] > 6.01 or run.length - ss[-1] > 6.01 or any(g > 12.01 for g in gaps[1:-1]):
            bad.append(f"{fl} {r['name']}: wall space {run.length:.1f} ft, gaps {[round(g, 1) for g in gaps]}")
    return bad


# ---- kitchen counters: NEC 210.52(C): every counter space 12 in. or wider; no point along the wall line more than 24 in. from one
def counter_runs(fl):
    """The counters' backsplash lines (the wall side of each counter strip), cut at the sink and the range; ('line', strip)."""
    L = mq.layout(fl); cs = [f for f in L["fx"] if f[0] == "counter"]
    brk = unary_union([box(*f[1:5]).buffer(.05) for f in L["fx"] if f[0] in ("range", "sink")] or [Polygon()])
    W = walls(fl); out = []
    for f in cs:
        x0, y0, x1, y1 = f[1:5]
        edges = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
        # the backsplash: the long edge against a wall
        long_ = [e for e in edges if math.dist(*e) >= max(x1 - x0, y1 - y0) - .01]
        back = max(long_, key=lambda e: W.buffer(.25).intersection(LineString(e)).length)
        ln = LineString(back).difference(brk)
        for g in getattr(ln, "geoms", [ln]):
            if g.length >= 1.0: out.append((g, f))
    return out


def place_counters(fl, ckts):
    out = []; i = 0
    runs = counter_runs(fl)
    for ln, f in runs:
        Ln = ln.length; n = max(1, math.ceil(Ln / 4.0 - 1e-6))
        for j in range(n):
            q = ln.interpolate(Ln * (2 * j + 1) / (2 * n))
            nrm = (0, 1) if abs(q.y - f[2]) < .05 and f[4] - f[2] < f[3] - f[1] else (0, -1) if abs(q.y - f[4]) < .05 and f[4] - f[2] < f[3] - f[1] else (1, 0) if abs(q.x - f[1]) < .05 else (-1, 0)
            out.append(dev(fl, "G", (q.x, q.y), nrm, ckts[i % len(ckts)], tag="GFCI")); i += 1
    if len(out) < 2 and out:                                                                  # NEC 210.52(B)(3): both small-appliance circuits at the counter
        x0 = out[0]; ln, f = max(runs, key=lambda t: t[0].length); DEV[fl].remove(x0); out = []
        for j, s_ in enumerate((ln.length / 4, 3 * ln.length / 4)):
            q = ln.interpolate(s_); out.append(dev(fl, "G", (q.x, q.y), x0["n"], ckts[j], tag="GFCI"))
    return out


# ---------------------------------------------------------------------------------------------- lighting
FIXT = {"R6": ("6 in. LED recessed downlight, 3000 K, IC airtight, damp", 900, 12),
        "R4": ("4 in. LED recessed downlight, 3000 K, IC airtight, damp", 650, 9),
        "R6H": ("6 in. LED recessed downlight, HIGH OUTPUT, selectable lumens set at 2,200 (or the next step up, not below 2,000), 3000 K, IC airtight, damp, deep baffle trim", 2200, 24),   # the kitchens' four (owner, 21 Dec 2026)
        "R6W": ("6 in. LED canless wafer downlight, WET location (over a tub), 3000 K, remote box", 1200, 15),          # over each tub (owner, 21 Dec 2026)
        "FL": ("Bath fan / LED light combo (EF on the MB sheets)", 900, 15),
        "EX": ("LED wall light at the entrance, wet location, dusk-to-dawn", 800, 10)}
MIRROR = (1600, 0.5)                    # LED mirror light; half counted (it faces the user, not the floor)
LLF = 0.80
REFL = dict(ceiling=.80, wall=.50, floor=.20)
TARGET = {"living": (15, 10, 2.5), "livkit": (15, 10, 2.5), "bed": (15, 10, 2.5), "hall": (15, 10, 0.0), "kitchen": (30, 20, 3.0), "laundry": (7.5, 5, 3.0),
          "mech": (7.5, 5, 0.0), "storage": (10, 5, 0.0), "bath": (20, 0, 2.5)}       # (average, never below, work plane ft); baths: one combo (owner)
GRID = 2.0
WALL_CLR = 1.5
U_MAX = 3.0


def calc_points(fl, zone, G=None):
    S = zone if hasattr(zone, "geom_type") else box(*zone)
    x0, y0, x1, y1 = S.bounds; G = G or (GRID if S.area >= 25 else 1.0)
    inner = S.buffer(-.5, join_style=2)
    def axis(a0, a1):
        n = max(1, int(math.floor((a1 - a0 - 1.0) / G + 1e-9)) + 1); s0 = a0 + (a1 - a0 - (n - 1) * G) / 2
        return [s0 + i * G for i in range(n)]
    pts = [(x, y) for y in axis(y0, y1) for x in axis(x0, x1) if inner.contains(Point(x, y))]
    return pts or [(S.centroid.x, S.centroid.y)]


def pbp(fl, r, zone, lights, credit=0.0, pts=None):
    """Illuminance (fc) at each point: direct (inverse square, cos^n with n = 1) + the room's interreflected light."""
    E, mn, wp = TARGET[r["kind"]]; Hc = ceil_of(fl, r); h = max(1.0, Hc - wp)
    S = zone if hasattr(zone, "geom_type") else box(*zone); A = S.area; Pm = S.length
    As = 2 * A + Pm * Hc; rho = (REFL["ceiling"] * A + REFL["floor"] * A + REFL["wall"] * Pm * Hc) / As
    e_ir = (sum(l for _x, _y, l in lights) + credit) * LLF * rho / (As * (1 - rho))
    pts = pts or calc_points(fl, S); out = []
    for px, py in pts:
        e = 0.0
        for x, y, l in lights:
            d2 = (px - x) ** 2 + (py - y) ** 2 + h * h; c = h / math.sqrt(d2)
            e += l * 2 / (2 * math.pi) * c * c / d2
        out.append(e * LLF + e_ir)
    return pts, out


def stats(v):
    v = np.array(v); a, mx, mn = float(v.mean()), float(v.max()), float(v.min())
    return dict(avg=a, max=mx, min=mn, avgmin=a / mn if mn > 0 else float("inf"))


def even_grid(z, nx, ny):
    x0, y0, x1, y1 = z
    return [(x0 + (x1 - x0) * (i + .5) / nx, y0 + (y1 - y0) * (j + .5) / ny) for j in range(ny) for i in range(nx)]


def grid_search(fl, r, zone, keep_out=Polygon(), lm=900, fixed=(), minpts=None, credit=0.0, two_rows=True):
    """The fewest lights in one even grid over 'zone' (inset WALL_CLR from its walls) that meets the room's target; lights in keep_out
    dropped (over a fridge, range, tall equipment). Returns (lights, pts, vals)."""
    E, mn, _wp = TARGET[r["kind"]]; S = box(*zone); x0, y0, x1, y1 = zone; W, H = x1 - x0, y1 - y0
    pts = calc_points(fl, S); best = None
    for n in range(1, 25):
        for nx in range(1, n + 1):
            if n % nx: continue
            ny = n // nx
            if two_rows and ((W >= 8 and nx < 2) or (H >= 8 and ny < 2)): continue
            cw, ch = W / nx, H / ny
            if max(cw, ch) / min(cw, ch) > 2.2 and n > 1: continue
            g = [off_beams(fl, (x, y)) for x, y in even_grid(zone, nx, ny) if not keep_out.contains(Point(x, y))]
            L_ = [(x, y, lm) for x, y in g] + list(fixed)
            _p, v = pbp(fl, r, S, L_, credit, pts=pts); s = stats(v)
            mv = min(v if minpts is None else [vv for pp, vv in zip(pts, v) if minpts.contains(Point(pp))] or v)
            if s["avg"] >= E * .97 and mv >= mn and s["avgmin"] <= U_MAX:
                key = (len(g), abs(math.log(cw / ch)))
                if best is None or key < best[0]: best = (key, L_, pts, v)
        if best: return best[1], best[2], best[3]
    raise RuntimeError(f"{fl} {r['name']}: no grid meets the target")


BEAM_CLR = .45                                                     # a can's housing stays this far off a flush beam (layout D-101 to D-103)


def off_beams(fl, p):
    """A ceiling light moved just clear of any beam in this level's ceiling (across the beam, to the nearer side)."""
    for b in d.beams_in_ceiling(fl):
        if d.beam_shape(b, BEAM_CLR).contains(Point(p)):
            p = (p[0], b["y"] - d.BEAM_W / 2 - BEAM_CLR if p[1] < b["y"] else b["y"] + d.BEAM_W / 2 + BEAM_CLR)
    return p


def kitchen_cans(fl, lm=900):
    """Cans over each counter's front edge, 2 ft out from the wall, 4.5 ft apart or less, one at each end (and so each corner)."""
    L = mq.layout(fl); cs = [f for f in L["fx"] if f[0] == "counter"]
    W = walls(fl); seen = []
    for f in cs:
        x0, y0, x1, y1 = f[1:5]
        if x1 - x0 >= y1 - y0:                                     # a strip along x: its wall at y0 or y1
            on = lambda e_: W.buffer(.3).intersection(LineString(e_)).length / LineString(e_).length
            yw = y0 if on([(x0, y0), (x1, y0)]) > on([(x0, y1), (x1, y1)]) else y1; yc = yw + (2.0 if yw == y0 else -2.0) * 1.0
            a, b_ = x0 + .75, x1 - .75; n = max(2, math.ceil((b_ - a) / 4.5) + 1)
            pts = [(a + (b_ - a) * i / (n - 1), yc) for i in range(n)]
        else:
            on = lambda e_: W.buffer(.3).intersection(LineString(e_)).length / LineString(e_).length
            xw = x0 if on([(x0, y0), (x0, y1)]) > on([(x1, y0), (x1, y1)]) else x1; xc = xw + (2.0 if xw == x0 else -2.0)
            a, b_ = y0 + .75, y1 - .75; n = max(2, math.ceil((b_ - a) / 4.5) + 1)
            pts = [(xc, a + (b_ - a) * i / (n - 1)) for i in range(n)]
        for p in pts:
            p = off_beams(fl, p)
            if all(math.dist(p, q) > 1.6 for q in seen): seen.append(p)
    return [(x, y, lm) for x, y in seen]


LIGHT_RESULTS = {}


def light_room(fl, r):
    """Lights for one room, checked point by point. Returns [(x, y, kind)] and stores the calculation."""
    k = r["kind"]; S = shape(r); nm = r["name"]; key = (fl, nm)
    tall = fx_union(fl, TALL + ("counter",)) if k not in ("kitchen", "livkit") else fx_union(fl, ("ref", "range", "furn", "wh"))
    out = []
    if k in ("closet",): return []
    if k == "bath":                                                                        # owner, 21 Dec 2026 ("dark, especially in the tub"): the fan / light
        f = next(f for f in mr.layout()["fans"] if f["fl"] == fl and f["room"].startswith(nm.split()[0]) and (f["room"] == nm or (fl == "B" and f["room"] == "Bath")))
        tubs = [t for t in fx_shapes(fl).get("tub", []) if t.intersection(S).area > 1.0]  # combo centred in the dry part, a wet-rated wafer centred over the tub
        wet = [t.centroid for t in tubs]                                                   # (where the combo is over the tub, Apt B's bath 2: the wafer centred in the dry part)
        if tubs and any(t.buffer(.1).contains(Point(f["p"])) for t in tubs): wet = [S.difference(unary_union(tubs)).centroid]
        L_ = [(f["p"][0], f["p"][1], FIXT["FL"][1])] + [(round(c.x, 2), round(c.y, 2), FIXT["R6W"][1]) for c in wet]
        pts, v = pbp(fl, r, S, L_, credit=MIRROR[0] * MIRROR[1]); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=L_, note="fan / light + wafer over the tub + mirror")
        return [(f["p"][0], f["p"][1], "FL", f["tag"])] + [(x, y, "R6W", "WET") for x, y, _l in L_[1:]]
    if k == "kitchen":                                                                     # owner, 21 Dec 2026: four, in a square, centred on the U's aisle.
        minpts = fx_union(fl, ("counter",)).buffer(.01)                                    # Four 900 lm cans give the counters about 15 fc (target 30), so
        cx, cy, s_ = 26.4, 9.95, 3.5                                                       # they are high-output. Rendered check with the wall cabinets (22 Dec 2026):
        # a 3'-6" square, cans 2.5-2.8 ft off the walls (2 ft off is worse: the 13 in. uppers shade the counter); each in a joist bay (N-S joists at
        # 16 in. o.c. from x 1.07, assumed). At 1,800 lm Apt A's inside corner under the uppers read 18.9 fc; at 2,200 lm: counters 38.9 / 22.8
        # (Apt A), 40.6 / 27.4 (Apt B) against 30 / 20.
        Lx = [(cx + a * s_ / 2, cy + b * s_ / 2, FIXT["R6H"][1]) for b in (-1, 1) for a in (-1, 1)]
        pts, v = pbp(fl, r, S, Lx); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx, minpts=minpts)
        return [(x, y, "R6H", "") for x, y, _l in Lx]
    if k == "livkit":                                                                      # the basement: kitchen strip on the north wall + living
        rk = dict(r, kind="kitchen"); zk = (0.33, 14.78, 12.4, 20.4); cans = [(x, y, l) for x, y, l in kitchen_cans(fl)]
        minpts = fx_union(fl, ("counter",)).buffer(.01)
        _p, v1 = pbp(fl, rk, box(*zk), cans)
        zl = (0.33, 20.4, 12.4, 29.62)
        Ll, pts2, v2 = grid_search(fl, r, (zl[0] + .0, zl[1], zl[2], zl[3]))
        Lx = cans + Ll; pts, v = pbp(fl, r, S, Lx)
        LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx, minpts=minpts)
        return [(x, y, "R6", "") for x, y, _l in Lx]
    zone = S.bounds
    if nm == "Bedroom 1": zone = (0.33, 20.12, 12.4, 29.62)
    if nm == "Bedroom 2": zone = (15.02, 20.11, 27.38, 29.62)
    if nm == "Bedroom" and fl == "B": zone = r["rects"][0]                                  # the L's long part; its leg by the bath gets its own light below if dark
    if nm == "Hall" and fl == "2": zone = (14.07, 16.0, 19.9, 19.78)                         # the open part beside the soffit
    if k == "mech": zone = (20.23, 14.78, 20.23 + .01, 19.78)
    if k == "mech":                                                                        # one light in front of the appliances, by the doors
        L_ = [(20.55, 17.25, FIXT["R6"][1])]; pts, v = pbp(fl, r, S, L_); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=L_, note="service light")
        return [(20.55, 17.25, "R6", "")]
    if k == "laundry":                                                                     # the W/D closet: one light in front of the machines
        x0, y0, x1, y1 = S.bounds; wd = fx_union(fl, ("wd",)); c = (wd.centroid.x if not wd.is_empty else (x0 + x1) / 2, (wd.bounds[3] + y1) / 2 if not wd.is_empty else (y0 + y1) / 2)
        L_ = [(c[0], c[1], FIXT["R4"][1])]; pts, v = pbp(fl, r, S, L_); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=L_, note="closet light")
        return [(c[0], c[1], "R4", "")]
    if k == "storage" and fl == "B":                                                       # the approved storage (10'-0" x 9'-2"): four cans set by hand clear of what
        lm = FIXT["R6"][1]                                                                 # hangs under its open ceiling: DH-1, the trunk, AL-RET's box and the branches
        Lx = [(15.45, 17.08, lm), (20.05, 17.08, lm), (15.45, 22.75, lm), (20.05, 22.75, lm)]
        pts, v = pbp(fl, r, S, Lx); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx, note="set clear of the hung ducts and DH-1")
        return [(x, y, "R6", "") for x, y, _l in Lx]
    if k == "storage":
        lm = FIXT["R4"][1] if k == "laundry" else FIXT["R6"][1]
        Lx, pts, v = grid_search(fl, r, zone, lm=lm, two_rows=False)
        pts, v = pbp(fl, r, S, Lx); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx)
        return [(x, y, "R4" if k == "laundry" else "R6", "") for x, y, _l in Lx]
    keep = tall.buffer(.3)
    if k == "hall":                                                                        # owner, 21 Dec 2026: four in a square, not three in a row
        Lx = [(16.6 + a * 1.3, 17.4 + b * 1.3, FIXT["R6"][1]) for b in (-1, 1) for a in (-1, 1)]
        pts, v = pbp(fl, r, S, Lx); LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx)
        return [(x, y, "R6", "") for x, y, _l in Lx]
    Lx, pts, v = grid_search(fl, r, zone, keep_out=keep, two_rows=k != "hall")
    pts, v = pbp(fl, r, S, Lx)
    for q in r["rects"][1:]:                                                            # the bedroom's leg / corner: a light of its own if dark
        if min(vv for pp, vv in zip(pts, v) if box(*q).contains(Point(pp))) < TARGET[k][1] if any(box(*q).contains(Point(pp)) for pp in pts) else False:
            c = box(*q).centroid; Lx = Lx + [(c.x, c.y, FIXT["R4"][1])]; pts, v = pbp(fl, r, S, Lx)
    LIGHT_RESULTS[key] = dict(pts=pts, v=v, zone=S, lights=Lx)
    return [(x, y, "R4" if l == FIXT["R4"][1] else "R6", "") for x, y, l in Lx]


# ---------------------------------------------------------------------------------------------- the circuits, per panel
# key: (panel, short) ; desc ; amps ; poles ; prot ; cls
CKT = {}


def ckt(panel, key, desc, amps=15, poles=1, prot="AFCI", cls="Lighting", va=None, wire=None):
    CKT[(panel, key)] = dict(panel=panel, key=key, desc=desc, amps=amps, poles=poles, prot=prot, cls=cls, va=va,
                             wire=wire or {15: "14/2 NM-B", 20: "12/2 NM-B", 30: "10/3 NM-B", 50: "6/3 NM-B", 40: "8/3 NM-B"}.get(amps, ""))
    return (panel, key)


def circuits():
    CKT.clear()
    for pn, apt in (("P-1", "A"), ("P-2", "B")):
        one = pn == "P-1"; f = "1" if one else "2"; F = "first floor" if one else "second floor"
        ckt(pn, "LT", "Lighting: living, kitchen, hall; alarms" + (" (incl. bsmt)" if one else "") + ", chime", 15, 1, "AFCI")
        ckt(pn, "LT1", "Bedroom 1 + bath 1: lights, fan / light, mirror", 15, 1, "DF")
        ckt(pn, "LT2", "Bedroom 2 + bath 2: lights, fan / light, mirror", 15, 1, "DF")
        ckt(pn, "BR1", "Receptacles: bedroom 1", 15, 1, "AFCI", "Receptacles")
        ckt(pn, "BR2", "Receptacles: bedroom 2", 15, 1, "AFCI", "Receptacles")
        ckt(pn, "LIV", "Receptacles: living / dining, hall", 15, 1, "AFCI", "Receptacles")
        ckt(pn, "BA1", "Receptacle: bath 1", 20, 1, "GFCI", "Receptacles", va=1500)
        ckt(pn, "BA2", "Receptacle: bath 2", 20, 1, "GFCI", "Receptacles", va=1500)
        ckt(pn, "CT1", "Kitchen counters 1", 20, 1, "DF", "Kitchen and laundry", va=1500)
        ckt(pn, "CT2", "Kitchen counters 2", 20, 1, "DF", "Kitchen and laundry", va=1500)
        ckt(pn, "FR", "Refrigerator", 20, 1, "DF", "Fixed appliances", va=720)
        ckt(pn, "DW", "Dishwasher", 20, 1, "DF", "Fixed appliances", va=1200)
        ckt(pn, "HD", f"Range hood RH-{1 if one else 2} (fan + light)", 15, 1, "AFCI", "Fixed appliances", va=360)
        ckt(pn, "RNG", "Electric range, 50 A receptacle", 50, 2, "GFCI", "Range", va=12000)
        ckt(pn, "WSH", "Washer (under the counter)", 20, 1, "DF", "Kitchen and laundry", va=1500)
        ckt(pn, "DRY", "Heat-pump dryer, ventless, 30 A receptacle", 30, 2, "GFCI", "Dryer", va=5500)   # owner, 20 Dec 2026: ventless (e.g. Samsung DV25B6800HW, 240 V 30 A); 5,500 VA kept (220.54: 5,000 min.) until the nameplate is read
        a = mq.system("1" if one else "2")["ah"]                                       # the air handler with its backup heat (owner, 14 Dec 2026: all-electric)
        awg = next(g for g, amp in (("10", 30), ("8", 40), ("6", 55), ("4", 70)) if amp >= a["mca"])          # NM-B at its 60 C ampacity (334.80) >= the MCA
        brk = next(b for b in (15, 20, 25, 30, 35, 40, 45, 50, 60) if b >= a["mca"])                          # the smallest standard breaker >= the MCA, never over its max.
        assert brk <= a["mop"], (a, brk)
        ckt(pn, "AH", f"Air handler AH-{1 if one else 2}, {a['kw']} kW backup heat", brk, 2, "-", "HVAC", va=round(a["kw240"] * 1000 + a["fla"] * 240), wire=f"{awg}/2 NM-B")
        ckt(pn, "MECH", "Mech. closet receptacle", 20, 1, "DF", "Receptacles", va=180)   # 210.63 servicing
        ckt(pn, "WH", f"Water heater WH-{1 if one else 2}, 4,500 W, hard-wired", 30, 2, "-", "Fixed appliances", va=4500, wire="10/2 NM-B")   # 422.13: 18.75 A x 125 % = 23.4 A; the breaker is its lockable disconnect (422.31(B))
        s = mq.system("1" if one else "2"); mca, br = mq.UNIT["mca"][s["tons"]]
        ckt(pn, "AC", f"Heat pump HP-{1 if one else 2}, via shutoff D-{1 if one else 2}", br, 2, "GFCI", "HVAC", va=round(mca * 240),
            wire=f"{12 if br == 20 else 14}/2 NM-B *")
        ckt(pn, "EXT", "Outdoor receptacles: front and back (at grade)" if one else "Outdoor receptacle: the deck", 20, 1, "GFCI", "Receptacles")
        if one: ckt(pn, "DH", "Dehumidifier DH-1: LEAVE ON", 20, 1, "DF", "Fixed appliances", va=mr.DH["va"])   # on P-1, not SP-B: shutting the basement off keeps it running (owner, 5 Dec)
    pn = "SP-B"
    ckt(pn, "LT", "Lighting: living / kitchen, storage, entrance; EF-1D, chime", 15, 1, "AFCI")
    ckt(pn, "LT1", "Bedroom + bath: lights, fan / light, mirror", 15, 1, "DF")
    ckt(pn, "BR", "Receptacles: bedroom", 15, 1, "DF", "Receptacles")
    ckt(pn, "LIV", "Receptacles: living / kitchen, storage", 15, 1, "DF", "Receptacles")
    ckt(pn, "BA", "Receptacle: bath", 20, 1, "GFCI", "Receptacles", va=1500)
    ckt(pn, "CT1", "Kitchen counters 1", 20, 1, "DF", "Kitchen and laundry", va=1500)
    ckt(pn, "CT2", "Kitchen counters 2", 20, 1, "DF", "Kitchen and laundry", va=1500)
    ckt(pn, "FR", "Refrigerator", 20, 1, "DF", "Fixed appliances", va=720)
    ckt(pn, "HD", "Range hood RH-1B (recirculating)", 15, 1, "DF", "Fixed appliances", va=150)
    ckt(pn, "RNG", "Electric range, 50 A receptacle", 50, 2, "GFCI", "Range", va=12000)
    ckt(pn, "WSH", "Washer / dryer combo, 24 in. ventless, 120 V 10 A", 20, 1, "DF", "Kitchen and laundry", va=1500)   # owner, 15 Dec 2026: ONE all-in-one, no 240 V dryer circuit


SPB_MAIN = 100


# ---------------------------------------------------------------------------------------------- building the devices
def build():
    for fl in LEVELS: DEV[fl].clear()
    LIGHT_RESULTS.clear(); circuits()
    for fl in LEVELS: (basement_devices if fl == "B" else flat_devices)(fl)
    return DEV


def C(fl, key):
    return (PANEL_OF[fl], key)


def flat_devices(fl):
    one = fl == "1"; L = mq.layout(fl)
    # ---- lights
    for r in ROOMS[fl]:
        lt = {"Bedroom 1": "LT1", "Bath 1": "LT1", "Bedroom 2": "LT2", "Bath 2": "LT2"}.get(r["name"], "LT")
        for x, y, k, tag in light_room(fl, r):
            dev(fl, k, (x, y), ckt=C(fl, lt), tag=tag)["room"] = r["name"]          # the room whose switch controls it
    # mirrors over the vanities (owner's style)
    for f in L["fx"]:
        if f[0] == "van":
            x0, y0, x1, y1 = f[1:5]; r_ = room_at(fl, ((x0 + x1) / 2, (y0 + y1) / 2))
            lt = "LT1" if r_["name"] == "Bath 1" else "LT2"
            dev(fl, "M", ((x0 + x1) / 2, y0), (0, 1), C(fl, lt), tag="MIR")
    # entrance light outside the flat's door
    if one: dev(fl, "EX", (-0.1, 14.3), (-1, 0), C(fl, "LT"))
    else: dev(fl, "EX", (8.8, -0.1), (0, -1), C(fl, "LT"))
    # ---- switches (latch side, inside the room, clear of swings)
    sw = SWITCHES[fl]
    for p, n, keys, ck, tag in sw: dev(fl, "S", p, n, C(fl, ck), tag=tag, gang=len(keys), ctl=keys)
    # ---- alarms: each bedroom just inside its door (owner, 11 Dec 2026: 1-1/2 ft or more from a light, 3 ft from a register or a bath door),
    #      the hall outside them, the living room (each level)
    for p in ((10.5, 19.2), (16.4, 22.3), (16.6, 17.0), (7.8, 7.2)): dev(fl, "SD", p, ckt=C(fl, "LT"))   # the hall's in its four lights' square (1.6 ft from each)
    # ---- receptacles
    for nm, ck in (("Bedroom 1", "BR1"), ("Bedroom 2", "BR2"), ("Living / dining", "LIV"), ("Hall", "LIV")):
        r = room(fl, nm)
        # first floor: a receptacle keeps out of the stud bay of a LOW wall register's boot (owner, 21 Dec 2026: A1-BR1 back under bedroom 1's window)
        lows = [q for q in mr.REGS["1"] if q.get("low") and q["room"] == nm] if fl == "1" else []
        place_general(fl, r, C(fl, ck), avoid=unary_union([Point(q["wall"]).buffer(.75) for q in lows]) if lows else None)
    place_counters(fl, [C(fl, "CT1"), C(fl, "CT2")])
    # baths (owner, 21 Dec 2026): on the wall at the vanity's side, 48 in. to the centre (about 13 in. over the top), within 3 ft of the basin (210.52(D))
    dev(fl, "R", (8.33, 16.15), (-1, 0), C(fl, "BA1"), tag="GFCI", z=4.0)                    # bath 1: the vanity's west side wall
    dev(fl, "R", (23.52, 16.15), (1, 0), C(fl, "BA2"), tag="GFCI", z=4.0)                    # bath 2: right of the vanity, its east side wall
    dev(fl, "R", (21.3, 5.42), (0, 1), C(fl, "FR"), tag="REF")                               # behind the fridge, high
    dev(fl, "R", (29.4, 9.15), (-1, 0), C(fl, "DW"), tag="DW")                               # dishwasher: in the sink base beside it
    dev(fl, "J", (26.75, 6.4), (0, 0), C(fl, "HD"), tag="HOOD")                             # the hood, over the range
    dev(fl, "R", (25.85, 5.42 + .05), (0, 1), C(fl, "RNG"), tag="50A")                       # range: 50 A behind it, low
    dev(fl, "R", (25.0, 14.46), (0, -1), C(fl, "WSH"), tag="W")                              # washer, behind it
    dev(fl, "R", (27.6, 14.46), (0, -1), C(fl, "DRY"), tag="30A")                            # dryer, behind it: a RECESSED box (the 26 in. counter, owner 21 Dec 2026: the dryer tight to the wall, flush)
    dev(fl, "R", (20.6, 14.78), (0, 1), C(fl, "MECH"), tag="MECH", z=1.5)                    # mech. closet, north wall by its doors, clear of the heater (owner, 21 Dec 2026: was behind it): servicing (210.63), a leak alarm
    dev(fl, "J", mr.WH_JBOX, (0, 0), C(fl, "WH"), tag="WH")                                  # the water heater, hard-wired: 240 V junction box on its top
    dev(fl, "J", (20.38, 18.9), (1, 0), C(fl, "AH"), tag="AH")                               # the air handler: 240 V to its disconnect (built in / its heat kit's breaker)
    # ---- outdoors (NEC 210.52(E); the back one also serves the heat pumps, 210.63)
    if one:
        dev(fl, "WP", (10.7, -0.1), (0, -1), C(fl, "EXT"), tag="WP")                           # back: under the deck, within 25 ft of the heat pumps in the notch (210.63)
    else:
        dev(fl, "WP", (5.0, -0.1), (0, -1), C(fl, "EXT"), tag="WP")                            # on the deck
    # ---- low voltage
    dev(fl, "DB", (18.65, 19.78), (0, -1), C(fl, "LT"), tag="CH")                            # chime: hall's north wall
    dev(fl, "BTN", (-0.1, 11.28) if one else (12.0, -0.1), (-1, 0) if one else (0, -1), C(fl, "LT"))                # the bell button outside, on the latch-side casing (clear of B-3's post)
    for p, n in (((6.3, 29.62), (0, -1)), ((21.0, 29.62), (0, -1)), ((0.33, 1.6), (1, 0))):
        dev(fl, "DATA", p, n)
    dev(fl, "NET", (19.45, 19.78) if one else (0.33, 6.6), (0, -1) if one else (1, 0))       # network box near the panel
    t = next(t for t in mr.layout()["tstat"] if t["fl"] == fl); dev(fl, "T", t["p"], t["n"], tag=t["tag"])


# switches: (p, normal, controls, circuit, tag). Every one on the latch side, clear of door swings, its plate 1 in. or more clear of the door's
# 2-1/4 in. casing (checked: b441_e.switch_check; tour QC 20 Dec 2026 moved the near ones 1/2 to 6 in. along their walls).
SWITCHES = {
    # entrance 3-gang (tour QC 20 Dec 2026: at 0.33 ft from the jamb its plate hit the 2-1/4 in. casing): only 5-1/4 in. of wall between the casing and
    # bath 1's wall, too little for a 3-gang plate (5-3/4 in.), so it goes round the corner on bath 1's living-room face, just past the tub valve's
    # 14 in. access panel (plate 1-1/2 in. clear of its frame), 2.3 ft from the latch jamb, outside the door's swing
    # owner, 21 Dec 2026: the entrance door now hinges on its south jamb, so its 3-gang moves to the latch (north) side on the east wall, 12 in. off the
    # jamb: past the casing and clear of beam B-3's post in that wall (y 10.8)
    "1": [((0.33, 10.25), (1, 0), ["living", "dining", "EX"], "LT", ""),                    # at the entrance, latch side (the door hinges south)
          ((19.31, 4.4), (-1, 0), ["kitchen"], "LT", ""),                                  # the fridge wall's living-room face, at the kitchen
          ((11.85, 14.45), (0, -1), ["hall"], "LT", ""),                                   # living-room face beside the hall's mouth, clear of B-1's post
          ((12.4, 16.4), (-1, 0), ["bedroom 1"], "LT1", ""),                                # inside bedroom 1, latch side of its door
          ((5.2, 19.79), (0, -1), ["bath 1"], "LT1", ""),                                  # inside bath 1, latch side
          ((18.5, 20.11), (0, 1), ["bedroom 2"], "LT2", ""),                               # inside bedroom 2, latch side
          ((26.48, 19.78), (0, -1), ["bath 2"], "LT2", ""),                                 # inside bath 2, latch side
          ((20.75, 14.78), (0, 1), ["mech"], "LT", "")],                                   # inside the closet at its doors (NEC 210.70(A)(3))
}
SWITCHES["2"] = [((12.3, 0.33), (0, 1), ["living", "dining", "EX"], "LT", "")] + SWITCHES["1"][1:]      # 3-gang plate 2 in. clear of the entry casing (tour QC)


def basement_devices(fl):
    L = mq.layout(fl)
    for r in ROOMS[fl]:
        if r["kind"] == "closet": continue
        lt = "LT1" if r["name"] in ("Bedroom", "Bath") else "LT"
        for x, y, k, tag in light_room(fl, r):
            dev(fl, k, (x, y), ckt=C(fl, lt), tag=tag)["room"] = r["name"]
    for f in L["fx"]:
        if f[0] == "van": dev(fl, "M", ((f[1] + f[3]) / 2, f[2]), (0, 1), C(fl, "LT1"), tag="MIR")
    for f in mr.layout()["fans"]:
        if f["fl"] == "B" and f["tag"] == "EF-1D": dev(fl, "FAN", f["p"], ckt=C(fl, "LT"), tag="EF-1D")
    dev(fl, "EX", (1.85, 30.05), (0, 1), C(fl, "LT"))
    for p, n, keys, ck, tag in SWITCHES_B: dev(fl, "S", p, n, C(fl, ck), tag=tag, gang=len(keys), ctl=keys)
    for p in ((11.07, 26.0), (13.8, 27.4)): dev(fl, "SD", p, ckt=("P-1", "LT"))              # both beside the bedroom's door, in joist bays; on Apt A's alarm circuit
    place_general(fl, room(fl, "Living / kitchen"), C(fl, "LIV"))
    place_general(fl, room(fl, "Bedroom"), C(fl, "BR"))
    place_counters(fl, [C(fl, "CT1"), C(fl, "CT2")])
    dev(fl, "R", (23.1, 16.05), (1, 0), C(fl, "BA"), tag="GFCI", z=4.0)                      # bath: right of the vanity, its east side wall, 48 in. up (owner, 21 Dec 2026)
    dev(fl, "R", (12.73, 23.45), (1, 0), C(fl, "LIV"))                                        # storage: one on its east wall, south of the door (not a habitable room: 210.52(A) does not ask more)
    dev(fl, "R", (11.0, 14.793), (0, 1), C(fl, "FR"), tag="REF")
    dev(fl, "R", (8.65, 14.793), (0, 1), C(fl, "RNG"), tag="50A")
    dev(fl, "J", (9.45, 15.5), (0, 0), C(fl, "HD"), tag="HOOD")                              # over the range, in the hood's (microwave's) cabinet space
    dev(fl, "R", (2.1, 14.793), (0, 1), C(fl, "WSH"), tag="W")                                # the ventless washer / dryer combo: in the recessed washer box's receptacle bay (no dryer receptacle)
    dev(fl, "DB", (12.4, 21.6), (-1, 0), C(fl, "LT"), tag="CH")
    dev(fl, "BTN", (3.65, 30.05), (0, 1), C(fl, "LT"))
    dev(fl, "R", mr.DH["plug"], (-1, 0), ("P-1", "DH"), tag="DH")                                 # DH-1's receptacle, in a box on the joist beside the hung unit, 7 ft up (dedicated, DF, P-1)
    dev(fl, "WP", (12.1, 30.05), (0, 1), ("P-1", "EXT"), tag="WP")                            # Apt A's front receptacle: at grade, west of the meters
    for p, n in (((24.0, 29.62), (0, -1)), ((0.33, 24.0), (1, 0))): dev(fl, "DATA", p, n)


SWITCHES_B = [((3.9, 29.62), (0, -1), ["living", "kitchen", "EX"], "LT", ""),                    # at the entrance, latch side: 3-gang plate 2 in. clear of the casing (tour QC)
              ((12.73, 28.1), (1, 0), ["bedroom"], "LT1", ""),                                 # inside the bedroom, latch side
              ((26.1, 19.778), (0, -1), ["bath"], "LT1", ""),                                  # inside the bath, latch side (the door hinges on its east jamb); plate 2 in. clear of the casing
              ((12.73, 21.2), (1, 0), ["storage"], "LT", "")]                                  # inside the storage, latch side (the door hinges at y 18.0)


# ---------------------------------------------------------------------------------------------- service and feeders on the plans
METERS = (5.6, 30.2)                                     # the meters are on the south wall beside the basement door (owner, 3 Dec 2026): the new socket there
P1_AT, P2_AT, SPB_AT = (12.75, 15.7), (0.35, 8.5), (5.6, 29.5)
CHIMNEY_UP = (13.7, 22.6)                                # feeder FB turns up in the old chimney's footprint (behind the wardrobe above)
ROUTES = {"B": [("FA", [(7.0, 29.62), (7.0, 29.1), (12.95, 29.1), (12.95, 15.7)]), ("FB", [(7.5, 29.62), (7.5, 28.85), (13.2, 28.85), (13.2, CHIMNEY_UP[1]), CHIMNEY_UP]),
                ("FS", [(4.7, 29.62), (4.7, 29.2), (5.2, 29.2), (5.2, 29.4)])],
          "1": [("FA", [(12.95, 15.7), P1_AT])], "2": [("FB", [(1.0, 0.6), (1.0, 8.5), P2_AT])]}


if __name__ == "__main__":
    build()
    for fl in LEVELS:
        print(fl, len(DEV[fl]), "devices")
        for r in ROOMS[fl]:
            res = LIGHT_RESULTS.get((fl, r["name"]))
            if res: s = stats(res["v"]); print(f"   {r['name']:18s} lights {len(res['lights'])}  avg {s['avg']:.1f} min {s['min']:.1f} max {s['max']:.1f}")
        for r in ROOMS[fl]:
            if r["kind"] in ("living", "livkit", "bed", "hall", "storage"):
                for b_ in check_210_52(fl, r, [x for x in DEV[fl] if x["k"] == "R"]): print("   210.52:", b_)
