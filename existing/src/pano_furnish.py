"""Fixtures and staging furniture for the panorama tour (kitchens, baths, mechanical, beds, seating, decor).

Every builder works in the item's own frame: local x = width, local y = depth measured from the FRONT (the side
that faces the room), z up, feet. Footprints and facings come from the walk3d data; the forms are modelled here.
"""
import math
import numpy as np
from pano_geom import T, Rz, Rx, Ry
from blender_scene import orient, OPP, frame
import pano_equipment
import pano_modern as PM


def rrect(cx, cy, hx, hy, rad, z, n=6):
    rad = max(min(rad, hx - 1e-3, hy - 1e-3), 1e-3)
    pts = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n + 1):
            a = math.pi / 2 * (k + i / n)
            pts.append((cx + sx * (hx - rad) + rad * math.cos(a), cy + sy * (hy - rad) + rad * math.sin(a), z))
    return pts


def local_span(M, b):
    """x-interval and y-interval of a drawn box in the frame M."""
    Mi = np.linalg.inv(M)
    P = np.array([[b[0], b[1], 0, 1], [b[2], b[1], 0, 1], [b[2], b[3], 0, 1], [b[0], b[3], 0, 1.0]]) @ Mi.T
    return P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max()


def inside(b, c):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return c[0] - 0.05 <= cx <= c[2] + 0.05 and c[1] - 0.05 <= cy <= c[3] + 0.05


# ----------------------------------------------------------------------------------------------- cabinetry
def shaker(B, x0, x1, z0, z1, y=0.0, t=0.065, pull=None, mat="cab"):
    """A five-piece shaker front on the plane y (proud towards -y)."""
    rw = min(0.19, (x1 - x0) * 0.28, (z1 - z0) * 0.3)
    ya, yb = y - t, y
    if (z1 - z0) < 0.62:             # slab drawer front
        B.rbox(mat, x0, ya, z0, x1, yb, z1, r=0.008)
    else:
        B.rbox(mat, x0, ya, z0, x0 + rw, yb, z1, r=0.008); B.rbox(mat, x1 - rw, ya, z0, x1, yb, z1, r=0.008)
        B.rbox(mat, x0 + rw, ya, z0, x1 - rw, yb, z0 + rw, r=0.008, flat="x- x+"); B.rbox(mat, x0 + rw, ya, z1 - rw, x1 - rw, yb, z1, r=0.008, flat="x- x+")
        B.rbox(mat, x0 + rw - 0.02, ya + 0.028, z0 + rw - 0.02, x1 - rw + 0.02, yb, z1 - rw + 0.02, r=0.003)
    if pull == "h":
        xm = (x0 + x1) / 2; zm = (z0 + z1) / 2; L = min(0.25, (x1 - x0) * 0.3)
        bar(B, (xm - L, ya, zm), (xm + L, ya, zm))
    elif pull in ("l", "r"):
        xx = x0 + 0.1 if pull == "l" else x1 - 0.1
        zc = z1 - 0.38 if z0 < 3 else z0 + 0.38
        bar(B, (xx, ya, zc - 0.2), (xx, ya, zc + 0.2))


def bar(B, a, b, off=0.085, rad=0.017, mat="black"):
    """Bar pull standing off the face (towards -y)."""
    a = np.array(a, float); b = np.array(b, float); d = (b - a) / np.linalg.norm(b - a)
    o = np.array([0, -off, 0])
    B.tube(mat, [a - d * 0.05 + o, b + d * 0.05 + o], rad, 8)
    for p in (a + d * 0.03, b - d * 0.03): B.tube(mat, [p, p + o], rad * 0.8, 6)


def cut_spans(spans, cuts, keep=0.05):
    for a, b in cuts:
        nx = []
        for s in spans:
            if b <= s[0] or a >= s[1]: nx.append(s)
            else:
                if a > s[0] + keep: nx.append((s[0], a))
                if b < s[1] - keep: nx.append((b, s[1]))
        spans = nx
    return spans


def blocked(M, w, y, test, step=0.05):
    """x-intervals of a run (frame M) whose probe line at local y fails test(worldx, worldy) -> True = blocked."""
    out = []; cur = None; n = max(2, int(w / step))
    for i in range(n + 1):
        x = w * i / n; p = M @ np.array([x, y, 0, 1.0]); bl = bool(test(p[0], p[1]))
        if bl and cur is None: cur = x
        if not bl and cur is not None: out.append((cur, x)); cur = None
    if cur is not None: out.append((cur, w))
    return out


CABLOG = []
STD = [0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0]          # 12 ... 36 in. cabinet boxes
DRW = 0.5                                                   # drawer-front height, the same along every run
GAP = 0.012                                                 # 1/8 in. reveal between fronts


def std_fill(L):
    """Standard cabinet widths that fill a length L (ft) with the least filler: (widths, filler)."""
    import itertools
    if L < 0.5: return [], max(L, 0.0)
    if L < STD[0] + 0.26: return [L], 0.0
    best = None
    for k in range(1, 5):
        for c in itertools.combinations_with_replacement(STD, k):
            t = sum(c)
            if t > L + 0.012: continue
            key = (round(L - t, 3) > 0.26, k, round(L - t, 3), max(c) - min(c))
            if best is None or key < best[0]: best = (key, c)
    c = sorted(best[1], reverse=True)
    return list(c), max(L - sum(c), 0.0)


def cab_front(B, a, b, z0, z1, y, kind, side="r", mat="cab"):
    """One cabinet's fronts between a and b. kind: door (drawer over one door), pair (drawer(s) over two doors),
    drawers (three-drawer stack), sink (false front over two doors), full / fullpair (doors only), filler."""
    g = GAP; a += g / 2; b -= g / 2
    if kind == "filler":
        B.rbox(mat, a, y - 0.065, z0, b, y, z1, r=0.006); return
    if kind == "drawers":
        hs = [(z1 - DRW, z1), (z1 - DRW - g - 0.92, z1 - DRW - g), (z0, z1 - DRW - 2 * g - 0.92)]
        for (u, v) in hs: shaker(B, a, b, u, v, y, pull="h", mat=mat)
        return
    zd = z1
    if kind == "pair1": kind = "pair"; one = True                   # one full-width drawer over two doors (441's 30 in. base: owner, 21 Dec 2026)
    else: one = False
    if kind in ("door", "pair", "sink"):
        zd = z1 - DRW - g
        if kind == "pair" and b - a > 2.45 and not one:
            m = (a + b) / 2
            shaker(B, a, m - g / 2, z1 - DRW, z1, y, pull="h", mat=mat); shaker(B, m + g / 2, b, z1 - DRW, z1, y, pull="h", mat=mat)
        else:
            shaker(B, a, b, z1 - DRW, z1, y, pull=None if kind == "sink" else "h", mat=mat)
    if kind in ("door", "full"):
        shaker(B, a, b, z0, zd, y, pull=side, mat=mat)
    else:
        m = (a + b) / 2
        shaker(B, a, m - g / 2, z0, zd, y, pull="r", mat=mat); shaker(B, m + g / 2, b, z0, zd, y, pull="l", mat=mat)


def lay_cabs(B, a, b, z0, z1, y, mat, drawers, tag, edge=("end", "end"), stack=False):
    """Fill [a, b] with standard cabinets; a filler strip closes the remainder against a corner or wall.
    edge = what lies beyond each end ('corner', 'appl', 'end'): single doors hinge on the corner / end side."""
    L = b - a
    if L < 0.1: return
    ws, fil = std_fill(L)
    if not ws:
        cab_front(B, a, b, z0, z1, y, "filler", mat=mat); CABLOG.append((tag, "filler %.0f in." % (L * 12))); return
    # filler goes against a corner if there is one, else it is shared by the two ends of the run of boxes
    f0 = fil if edge[0] == "corner" else (0.0 if edge[1] == "corner" else fil / 2); f1 = fil - f0
    if fil < 0.06: f0 = f1 = 0.0; ws = [w_ + fil / len(ws) for w_ in ws]
    if f0 > 0.05: cab_front(B, a, a + f0, z0, z1, y, "filler", mat=mat)
    if f1 > 0.05: cab_front(B, b - f1, b, z0, z1, y, "filler", mat=mat)
    x = a + f0; desc = []
    for i, w_ in enumerate(ws):
        if w_ >= 2.0 - 1e-6: kind = "pair" if drawers else "fullpair"
        elif stack and drawers and w_ <= 1.76 and i == len(ws) - 1 and len(ws) > 1: kind = "drawers"
        else: kind = "door" if drawers else "full"
        side = "r" if (i == 0 and len(ws) > 1) or (len(ws) == 1 and edge[0] == "corner") or (len(ws) == 1 and edge[1] != "corner") else "l"
        if len(ws) == 1 and "stop" in edge and edge[0] != edge[1]: side = "l" if edge[1] == "stop" else "r"     # pull away from the run's end (hinge on it)
        cab_front(B, x, x + w_, z0, z1, y, kind, side, mat)
        B.rbox("cabd", x + w_ - 0.004, y - 0.004, z0, x + w_ + 0.004, y + 0.002, z1, r=0.001) if i < len(ws) - 1 else None
        desc.append("%.0f %s" % (w_ * 12, kind)); x += w_
    CABLOG.append((tag, " | ".join(desc) + (" + filler %.1f in." % (fil * 12) if fil >= 0.06 else "")))


def base_run(B, x0, x1, d, top=2.88, skip=(), drawers=True, mat="cab", hidden=(), sinks=(), tag="base"):
    """A run of base cabinets from x0 to x1 made of standard boxes: continuous recessed toe kick, carcass, fronts.
    'skip' = appliance slots; 'hidden' = stretches buried behind another run (blind corner, no fronts);
    'sinks' = (centre, half bowl width): a sink base (false front over a pair of doors) centred on each bowl."""
    B.rbox("cabd", x0, 0.27, 0, x1, d, 0.34, r=0.004)
    B.rbox(mat, x0, 0.07, 0.33, x1, d, top, r=0.006)
    z0, z1 = 0.36, top - 0.03
    fixed = sorted([(a, b, "appl") for a, b in skip] + [(a, b, "corner") for a, b in hidden])
    free = []; cur = x0; prev = "end"
    for (a, b, k) in fixed:
        if a > cur + 0.02: free.append((cur, a, prev, k))
        cur = max(cur, b); prev = k
    if cur < x1 - 0.02: free.append((cur, x1, prev, "end"))
    for (a, b, e0, e1) in free:
        sk = [s_ for s_ in sinks if a < s_[0] < b]
        if not sk:
            lay_cabs(B, a, b, z0, z1, 0.07, mat, drawers, tag, (e0, e1), stack=True); continue
        cx, hx = sk[0]
        ws = next((v for v in (2.5, 2.75, 3.0) if v >= 2 * hx + 0.3), 3.0) if drawers else (b - a if b - a <= 4.0 else 3.0)
        ws = min(ws, b - a)
        sa = min(max(cx - ws / 2, a), b - ws); sb = sa + ws
        if sa - a < 0.5: sa = a                      # too little left for a cabinet: the sink base grows to the end
        if b - sb < 0.5: sb = b
        cab_front(B, sa, sb, z0, z1, 0.07, "sink" if drawers else "fullpair", mat=mat)
        CABLOG.append((tag, "%.0f in. sink base (%s)" % ((sb - sa) * 12, "false front over two doors" if drawers else "two doors")))
        lay_cabs(B, a, sa, z0, z1, 0.07, mat, drawers, tag, (e0, "appl"), stack=True)
        lay_cabs(B, sb, b, z0, z1, 0.07, mat, drawers, tag, ("appl", e1), stack=False)


CABNAME = {"door": "drawer over door", "pair": "drawer(s) over two doors", "pair1": "one drawer over two doors", "drawers": "three drawers", "sink": "sink base", "filler": "filler",
           "lsdoor": "lazy Susan corner door", "hidden": "blind corner (closed)", "full": "door", "fullpair": "two doors"}


def explicit_base(B, d, top, cabs, mat="cab", tag="base"):
    """Base cabinets exactly as drawn (owner's review: standard widths, fillers 3 in. or less, lazy Susan at the corner):
    cabs = [(a, b, kind)] in the run's local x. Carcass and toe kick run the full length; appliance slots are simply not listed."""
    z0, z1 = 0.36, top - 0.03
    hid = [(a, b) for a, b, k in cabs if k == "hidden"]
    for a, b, k in cabs:
        if k == "hidden": continue
        B.rbox("cabd", a, 0.27, 0, b, d, 0.34, r=0.004)
        B.rbox(mat, a, 0.07, 0.33, b, d, top, r=0.006)
        if k == "lsdoor":
            near0 = any(abs(hb - a) < 0.1 for ha, hb in hid)                   # the corner is at this end: the pull goes on the far edge
            cab_front(B, a, b, z0, z1, 0.07, "full", "r" if near0 else "l", mat)
            B.rbox("cabd", (a if near0 else b) - 0.004, 0.0, z0, (a if near0 else b) + 0.004, 0.07, z1, r=0.001)
        else:
            cab_front(B, a, b, z0, z1, 0.07, k, "r", mat)
        CABLOG.append((tag, "%.1f in. %s" % ((b - a) * 12, CABNAME.get(k, k))))


def upper_run(B, a, b, z0, z1, y, tag, edge=("end", "end")):
    lay_cabs(B, a, b, z0, z1, y, "cab", False, tag, edge)


def counter_top(B, x0, x1, d, z, cuts=(), th=0.12, over=0.09, mat="counter", noover=(), sq0=False, sq1=False):
    """Stone top with an eased edge; cuts = [(xa, xb, ya, yb)] openings (ya/yb None = full depth). 'noover' = stretches with
    no front overhang (where another run's top butts against the front); sq0 / sq1 = square end that butts a neighbour."""
    xs = sorted(set([x0, x1] + [v for c in cuts for v in c[:2]] + [v for n in noover for v in n]))
    xs = [v for v in xs if x0 - 1e-6 <= v <= x1 + 1e-6]
    segs = []
    for a, b in zip(xs[:-1], xs[1:]):
        if b - a < 1e-3: continue
        m = (a + b) / 2
        cut = next(((c[2], c[3]) for c in cuts if c[0] < m < c[1]), 0)
        ov = 0.0 if any(n[0] < m < n[1] for n in noover) else over
        segs.append((a, b, cut, ov))
    for i, (a, b, cut, ov) in enumerate(segs):
        fl = (" x-" if (i > 0 or sq0) else "") + (" x+" if (i < len(segs) - 1 or sq1) else "") + (" y-" if ov == 0.0 else "")
        if cut == 0:
            B.rbox(mat, a, -ov, z, b, d, z + th, r=0.014, seg=2, flat=fl)
        elif cut[0] is not None:
            B.rbox(mat, a, -ov, z, b, cut[0], z + th, r=0.014, seg=2, flat=fl)
            B.rbox(mat, a, cut[1], z, b, d, z + th, r=0.014, seg=2, flat=fl)
        # where the overhang stops, close the step with a short return so no open end shows
    return segs


def run_frame(C, g):
    fr = C.front(g["box"], g.get("back")); M, w, d = orient(g["box"], fr)
    return fr, M, w, d


def run_ext(C, lv, f, M, w, d):
    """How far this run's uppers reach past its two ends to meet the uppers of a run it butts into (inside corner),
    and whether each end butts another counter at all."""
    e0 = e1 = 0.0; j0 = j1 = False
    for g in lv["fx"]:
        if g is f or g["t"] != "counter": continue
        ga, gb, gya, gyb = local_span(M, g["box"])
        if gyb < d - 0.3 and gya > 0.3: continue
        if gya > d - 0.05 or gyb < 0.05: continue
        if abs(ga - w) < 0.15:
            j1 = True
            if gb - ga > 1.3 and gyb > d - 0.1 and gyb - gya > d + 0.3: e1 = max(e1, (gb - 1.05) - w)
        if abs(gb) < 0.15:
            j0 = True
            if gb - ga > 1.3 and gyb > d - 0.1 and gyb - gya > d + 0.3: e0 = min(e0, (ga + 1.05))
    return e0, e1, j0, j1


def basin(B, cx, cy, hx, hy, ztop, depth, mat="steel", rad=0.12, drain="chrome"):
    rings = [rrect(cx, cy, hx, hy, rad, ztop), rrect(cx, cy, hx - 0.01, hy - 0.01, rad, ztop - depth * 0.5),
             rrect(cx, cy, hx - 0.03, hy - 0.03, rad, ztop - depth * 0.85), rrect(cx, cy, hx - 0.12, hy - 0.12, rad, ztop - depth),
             rrect(cx, cy, hx * 0.3, hy * 0.3, rad * 0.5, ztop - depth - 0.01)]
    B.loft(mat, rings, cap1=True, flip=True)
    B.lathe(drain, [(0, ztop - depth - 0.005), (0.09, ztop - depth - 0.005), (0.1, ztop - depth + 0.004), (0.06, ztop - depth + 0.006), (0, ztop - depth)], cx, cy, 16)


def faucet_kitchen(B, x, y, z, mat="steel"):
    """Gooseneck with a side lever; the spout reaches towards -y (the front)."""
    B.cyl(mat, x, y, z, z + 0.16, 0.09)
    pts = [(x, y, z + 0.1), (x, y, z + 0.95)]
    for k in range(1, 9):
        a = math.pi * k / 8
        pts.append((x, y - 0.3 + 0.3 * math.cos(a), z + 0.95 + 0.3 * math.sin(a)))
    pts.append((x, y - 0.6, z + 0.72))
    B.tube(mat, pts, 0.042, 12)
    B.tube(mat, [(x, y - 0.6, z + 0.74), (x, y - 0.6, z + 0.62)], 0.055, 12)
    B.tube(mat, [(x + 0.08, y, z + 0.22), (x + 0.2, y, z + 0.26), (x + 0.3, y - 0.02, z + 0.42)], 0.024, 8)


def faucet_bath(B, x, y, z, mat="chrome"):
    B.cyl(mat, x, y, z, z + 0.05, 0.085)
    B.tube(mat, [(x, y, z + 0.03), (x, y, z + 0.38), (x, y - 0.06, z + 0.5), (x, y - 0.3, z + 0.52), (x, y - 0.42, z + 0.47)], 0.04, 12)
    B.tube(mat, [(x, y + 0.02, z + 0.5), (x, y + 0.02, z + 0.6), (x, y + 0.2, z + 0.66)], 0.022, 8)


def laundry_machine(B, w, d, top, door=True):
    """Front-load washer / dryer body in the current frame (front at y = 0)."""
    B.rbox("white", 0.02, 0.04, 0.02, w - 0.02, d, top, r=0.03, seg=2)
    B.rbox("blackgloss", 0.12, 0.02, top - 0.42, w - 0.12, 0.05, top - 0.12, r=0.01)
    B.tube("chrome", [(w - 0.35, 0.03, top - 0.27), (w - 0.35, -0.03, top - 0.27)], 0.09, 16)
    if door:
        zc = (top - 0.5) / 2 + 0.12; rr = min(w * 0.36, (top - 0.7) * 0.42)
        B.push(T(w / 2, 0.04, zc) @ Rx(math.pi / 2))
        B.lathe("chrome", [(rr * 0.72, 0.0), (rr * 0.76, 0.07), (rr, 0.07), (rr * 1.02, 0.0)], 0, 0, 32)
        B.lathe("blackgloss", [(0, 0.03), (rr * 0.5, 0.05), (rr * 0.74, 0.03)], 0, 0, 32, smooth=True)
        B.pop()


def _elbows(pts, r):
    """A pipe's polyline with each turn rounded into a short elbow (a quadratic curve, bend radius 1.5 x the pipe's radius), so a
    90-degree turn keeps the pipe's full section instead of pinching at a mitre."""
    import numpy as np
    P = [np.asarray(q, float) for q in pts]
    if len(P) < 3: return pts
    out = [tuple(P[0])]
    for i in range(1, len(P) - 1):
        a, c, e = P[i - 1], P[i], P[i + 1]; la, le = np.linalg.norm(a - c), np.linalg.norm(e - c)
        R = min(1.5 * r, 0.45 * la, 0.45 * le)
        if R < 1e-4: out.append(tuple(c)); continue
        A, E = c + (a - c) / la * R, c + (e - c) / le * R
        for t in (0.0, 0.25, 0.5, 0.75, 1.0): out.append(tuple((1 - t) ** 2 * A + 2 * (1 - t) * t * c + t ** 2 * E))
    out.append(tuple(P[-1]))
    return out


def build_fixtures(B, lv, C):
    h = lv["h"]; fx = lv["fx"]
    # a range, dishwasher, sink or under-counter machine drawn on its own (not inside a counter box) gets a counter
    # run of its own footprint, so it is built and finished exactly like the ones inside a run
    cs = [g["box"] for g in fx if g["t"] == "counter"]
    for g in list(fx):
        if g["t"] in ("sink", "range", "dw", "uw") and not any(inside(g["box"], c) for c in cs):
            fx.append(dict(t="counter", box=list(g["box"]), back=g.get("back"), tag="", own=True))
    for fi, f in enumerate(fx):
        B.tag = "fx%d_%s" % (fi, f["t"])
        b = f["box"]; t = f["t"]; bk = f.get("back")
        x0, y0, x1, y1 = b
        if f.get("eq") and pano_equipment.build(B, lv, C, f, laundry_machine, OPP): continue        # real-size equipment (equipment.py)
        if t == "counter": kitchen_run(B, lv, C, f)
        elif t == "ref": fridge(B, lv, C, f)
        elif t == "tfill":                                          # a tall filler panel (3 in. or less) beside a refrigerator, floor to the uppers' top
            B.rbox("cab", x0, y0, 0.0, x1, y1, upper_top(lv["h"]), r=0.004)
        elif t == "van": vanity(B, lv, C, f)
        elif t == "wc": toilet(B, lv, C, f)
        elif t == "tub": tub(B, lv, C, f)
        elif t == "bed": bed(B, lv, C, f)
        elif t == "chase": B.rbox("wall", x0, y0, 0, x1, y1, min(h, C.ceil_z((x0 + x1) / 2, (y0 + y1) / 2)), r=0.006)
        elif t == "risers":                                         # 441's mech. closets: exposed pipes, straight up and down (no chase)
            for pp in f.get("pipes", []):
                pts = [tuple(q) for q in pp["pts"]]; r_ = pp["r"]
                B.tube(pp["mat"], _elbows(pts, r_), r_, 14)
                (bx_, by_, bz_), (tx_, ty_, tz_) = pts[0], pts[-1]
                if "bot" in pp.get("collar", []): B.cyl("redh", bx_, by_, 0.0, 0.1, r_ + 0.03, seg=16)           # listed firestop collar at the 1-hr floor
                if "top" in pp.get("collar", []): B.cyl("redh", tx_, ty_, tz_ - 0.1, tz_, r_ + 0.03, seg=16)
                if pp.get("cap"): B.cyl(pp["mat"], tx_, ty_, tz_ - 0.02, tz_ + 0.035, r_ + 0.012, seg=14)          # cap / cleanout at the top
                if pp.get("drip"):                                                                                  # gas: shutoff above, sediment trap below the appliance's inlet
                    B.cyl("black", tx_, ty_, max(0.05, tz_ - 0.35), tz_, r_ + 0.008, seg=10)
                    B.cyl("yellow", tx_, ty_, tz_ + 0.25, tz_ + 0.31, r_ + 0.03, seg=10)
        elif t == "wd":
            fr = C.front(b, bk); M, w, d = orient(b, fr)
            B.push(M)
            B.push(T(0, 0, 0)); laundry_machine(B, w / 2 - 0.02, d, 3.2); B.pop()
            B.push(T(w / 2 + 0.02, 0, 0)); laundry_machine(B, w / 2 - 0.02, d, 3.2); B.pop()
            B.pop()
        elif t == "furn":
            fr = C.front(b, bk); M, w, d = orient(b, fr)
            B.push(M)
            B.rbox("panel", 0, 0, 0, w, d, 4.3, r=0.02)
            B.rbox("whitesat", 0.05, -0.02, 0.2, w - 0.05, 0.02, 2.1, r=0.01); B.rbox("whitesat", 0.05, -0.02, 2.2, w - 0.05, 0.02, 4.1, r=0.01)
            B.rbox("black", w / 2 - 0.3, -0.03, 3.2, w / 2 + 0.3, 0.0, 3.5, r=0.01)
            zc = C.ceil_z((x0 + x1) / 2, (y0 + y1) / 2)
            B.rbox("steel", w * 0.2, d * 0.2, 4.3, w * 0.8, d * 0.8, zc, r=0.02)
            B.pop()
        elif t == "wh":
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            B.lathe("whitesat", [(0, 0.35), (0.76, 0.35), (0.78, 0.45), (0.78, 4.85), (0.72, 5.0), (0, 5.05)], cx, cy, 32)
            B.cyl("black", cx, cy, 0, 0.36, 0.7)
            zc = C.ceil_z(cx, cy)
            for dx in (-0.3, 0.3): B.tube("terra", [(cx + dx, cy, 5.0), (cx + dx, cy, zc)], 0.035, 8)
            B.rbox("panel", cx - 0.2, cy - 0.83, 1.0, cx + 0.2, cy - 0.74, 1.5, r=0.01)
        elif t == "panel":
            vx = (x1 - x0) < (y1 - y0)
            # a flush grey breaker panel on the wall it backs on
            nrm = OPP.get(bk or ("x-" if vx else "y-"))
            if vx:
                s = 1 if nrm == "x+" else -1
                B.rbox("panel", x0 - (0.02 if s > 0 else 0.11), y0, 3.2, x0 + (0.11 if s > 0 else 0.02), y1, 6.0, r=0.012)
                B.rbox("whitesat", x0 + s * 0.11 - 0.008, y0 + 0.1, 3.3, x0 + s * 0.11 + 0.008, y1 - 0.1, 5.9, r=0.004)
            else:
                s = 1 if nrm == "y+" else -1
                B.rbox("panel", x0, y0 - (0.02 if s > 0 else 0.11), 3.2, x1, y0 + (0.11 if s > 0 else 0.02), 6.0, r=0.012)
                B.rbox("whitesat", x0 + 0.1, y0 + s * 0.11 - 0.008, 3.3, x1 - 0.1, y0 + s * 0.11 + 0.008, 5.9, r=0.004)
    # smoke alarms
    B.tag = "alarms"
    for rm in lv["rooms"]:
        if getattr(C, "devs", False): break                  # smoke detectors come from the electrical set (pano_devices)
        if rm.get("small") or rm.get("wet") or rm["floor"] == "tile": continue
        r = rm["rect"]; cx, cy = r[0] + (r[2] - r[0]) * 0.5, r[1] + (r[3] - r[1]) * 0.36
        z = C.ceil_z(cx, cy)
        if z < h - 0.05 or C.is_wall(cx, cy, 0.4) or any(math.hypot(cx - c[0], cy - c[1]) < 0.8 for c in lv["cans"]): continue
        B.lathe("whitesat", [(0, z - 0.11), (0.2, z - 0.11), (0.23, z - 0.08), (0.23, z)], cx, cy, 24)


# ----------------------------------------------------------------------------------------------- kitchen
def upper_top(h):
    """Top of the wall cabinets: 7 ft 7 in. under an 8 ft ceiling; under a low (7 ft) ceiling they run to within 1-1/4 in. of it,
    so the 18 in. cabinet over the microwave still fits above the 66 in. microwave mounting line."""
    return min(h - 0.9, 7.05) if h >= 7.5 else h - 0.1


def kitchen_run(B, lv, C, f):
    h = lv["h"]; b = f["box"]
    fr = C.front(b, f.get("back")); M, w, d = orient(b, fr)
    inn = [g for g in lv["fx"] if g is not f and g["t"] in ("sink", "range", "dw", "uw") and inside(g["box"], b)]
    skip = []; cuts = []; items = []
    for g in inn:
        a, bb, ya, yb = local_span(M, g["box"])
        a = max(a, 0); bb = min(bb, w)
        if g["t"] == "sink":
            hx = min((bb - a) / 2 - 0.22, 1.25 if bb - a > 2.6 else 1.0); cxs = (a + bb) / 2
            cuts.append((cxs - hx, cxs + hx, 0.32, d - 0.42)); items.append(("sink", cxs, hx))
        elif g["t"] == "range":
            skip.append((a, bb)); cuts.append((a, bb, None, None)); items.append(("range", a, bb))
        else:
            skip.append((a, bb)); items.append((g["t"], a, bb, g.get("tag"), (g.get("size_in") or [None, None])[1]))
    top = f.get("top", 2.88)
    others = [g["box"] for g in lv["fx"] if g is not f and g["t"] in ("counter", "ref", "wd", "furn", "wh", "chase", "tub", "van")]
    def hit(x, y): return any(o[0] - 0.02 < x < o[2] + 0.02 and o[1] - 0.02 < y < o[3] + 0.02 for o in others) or C.is_wall(x, y, 0.0)
    hidden = blocked(M, w, -0.25, hit)
    sinkspans = [(i[1], i[2]) for i in items if i[0] == "sink"]
    e0, e1, j0, j1 = run_ext(C, lv, f, M, w, d)
    B.push(M)
    tagb = "%s kitchen base @%.1f,%.1f" % (lv["label"], b[0], b[1])
    breaks = sorted(set([v for s_ in skip for v in s_]))
    if f.get("cabs"):
        vert = f.get("back", "y-")[0] == "x"
        cabs = []
        for ca, cb, k in f["cabs"]:
            la, lb, _, _ = local_span(M, [b[0], ca, b[2], cb] if vert else [ca, b[1], cb, b[3]])
            cabs.append((max(la, 0.0), min(lb, w), k))
        explicit_base(B, d, top, sorted(cabs), tag=tagb)
        breaks = sorted(set(breaks + [v for c in cabs for v in c[:2] if c[2] not in ("filler", "hidden", "lsdoor")]))   # uppers line up with the base boxes (the corner keeps its own upper)
    else:
        base_run(B, 0, w, d, top, skip, hidden=hidden, sinks=sinkspans, tag=tagb)
    counter_top(B, 0, w, d, top, cuts, noover=hidden, sq0=j0, sq1=j1)
    busy = [(a, bb) for (_, a, bb) in [(i[0], i[1], i[2]) for i in items if i[0] != "sink"]]
    for it in items:
        if it[0] == "sink":
            cxs, hx = it[1], it[2]
            basin(B, cxs, (0.32 + d - 0.42) / 2, hx, (d - 0.74) / 2, top + 0.005, 0.72)
            faucet_kitchen(B, cxs, d - 0.24, top + 0.12)
            busy.append((cxs - hx - 0.3, cxs + hx + 0.3))
        elif it[0] == "range": kitchen_range(B, it[1], it[2], d, top, h)
        elif it[0] == "dw":
            a, bb = it[1], it[2]
            B.rbox("steel", a + 0.012, 0.0, 0.36, bb - 0.012, 0.08, top - 0.25, r=0.01)
            B.rbox("steeld", a + 0.012, 0.0, top - 0.24, bb - 0.012, 0.08, top - 0.03, r=0.01)
            bar(B, (a + 0.22, 0.0, top - 0.42), (bb - 0.22, 0.0, top - 0.42), 0.11, 0.026, "steel")
            CABLOG.append(("%s kitchen base @%.1f,%.1f" % (lv["label"], b[0], b[1]), "24 in. stainless dishwasher, bar handle at the top"))
        elif it[0] == "uw":
            a, bb = it[1], it[2]
            # real sizes: 27 in. LG WM3400CW washer 39 x 30-1/4 in. deep / ventless heat-pump dryer LG DLHC5502W 39 x 32-1/4 in. (owner, 20 Dec 2026:
            # every dryer ventless, no duct or wall cap); 24 in. compact LG WM1455HWA washer 33-1/2 x 22-1/4 in. / ventless heat-pump dryer (441: Samsung DV25B6800HW,
            # equipment.UW_DRYER_441; drawn at the earlier 33-1/2 x 26-3/8 in. box, within 5/8 in. of its 25.8 in. depth); the front sits at the cabinet face (a deeper machine stands proud of it)
            full = bb - a > 2.1; dry = len(it) > 3 and it[3] == "D"
            mh = 39.0 / 12 if full else 33.5 / 12
            mdf = lambda dr, sz=None: (sz / 12 if sz else ((32.25 if dr else 30.25) / 12 if full else (26.375 if dr else 22.25) / 12))
            md = mdf(dry, it[4] if len(it) > 4 else None)
            mh = min(mh, top - 0.02)
            pair = [i_ for i_ in items if i_[0] == "uw"]                # 441 (owner, 21 Dec 2026: the dryer stood proud of the washer): a pair's fronts in one line,
            fr_ = max(mdf(len(i_) > 3 and i_[3] == "D", i_[4] if len(i_) > 4 else None) for i_ in pair) if lv.get("align_uw") else md   # at the deeper machine's
            B.push(T(a + 0.01, -max(0.0, fr_ - (d - 0.02)), 0.0)); laundry_machine(B, bb - a - 0.02, md, mh); B.pop()
            CABLOG.append(("%s kitchen base @%.1f,%.1f" % (lv["label"], b[0], b[1]), "%.0f in. under-counter front-load %s (data fixture 'uw')" % ((bb - a) * 12, "ventless heat-pump dryer" if dry else "washer")))
    # wall behind: painted (no backsplash tile), upper cabinets, hood; windows interrupt both
    back = OPP[fr]
    wall_line = {"y-": b[1], "y+": b[3], "x-": b[0], "x+": b[2]}[back]
    if not _has_wall(C, b, back):
        B.pop(); decor_counter(B, M, w, d, top, busy, lv, None); return
    # uppers only where there is a wall to hang them on, and not inside a chase or return wall
    def nowall(x, y): return not (C.is_wall(x, y, 0.08) or not C.inside(x, y))
    def solid(x, y): return C.is_wall(x, y, 0.0)
    spans = cut_spans([(e0, w + e1)], blocked(M, w, d + 0.17, nowall) + blocked(M, w, d - 0.5, solid), keep=0.3)
    # the part of the upper run buried in a perpendicular run's uppers or a tall fridge gets no door fronts
    tall = []
    for g in lv["fx"]:
        if g is f or g["t"] not in ("counter", "ref"): continue
        if g["t"] == "ref": tall.append(g["box"]); continue
        gfr, gM, gw, gd = run_frame(C, g); gb = g["box"]
        if not _has_wall(C, gb, OPP[gfr]): continue
        ge0, ge1, _, _ = run_ext(C, lv, g, gM, gw, gd)
        pa = gM @ np.array([ge0, gd - 1.05, 0, 1.0]); pb = gM @ np.array([gw + ge1, gd, 0, 1.0])
        tall.append((min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[0], pb[0]), max(pa[1], pb[1])))
    def uhit(x, y): return any(o[0] - 0.02 < x < o[2] + 0.02 and o[1] - 0.02 < y < o[3] + 0.02 for o in tall)
    uhidden = blocked(M, w, d - 1.25, uhit)
    wins = []
    for o in lv["windows"]:
        if (o["axis"] == "h") != (back[0] == "y"): continue
        if abs(o["w"] - wall_line) > 0.6: continue
        bx = (o["a0"], o["w"], o["a1"], o["w"]) if o["axis"] == "h" else (o["w"], o["a0"], o["w"], o["a1"])
        a, bb, _, _ = local_span(M, bx)
        if bb > e0 and a < w + e1: wins.append((max(a, e0), min(bb, w + e1), o["z0"], 0.34))   # QC: as far as the run's corner ends (tile stops at the casing there too)
        a -= 0.42; bb += 0.42; nx = []
        for s in spans:
            if bb <= s[0] or a >= s[1]: nx.append(s)
            else:
                if a > s[0] + 0.3: nx.append((s[0], a))
                if bb < s[1] - 0.3: nx.append((bb, s[1]))
        spans = nx
    for o in lv["windows"]:                                         # QC: a window in an END wall (perpendicular to the back wall) whose opening
        if (o["axis"] == "h") == (back[0] == "y"): continue          # reaches into the uppers' 13 in. depth band: stop the uppers short of that
        bx = (o["a0"], o["w"], o["a1"], o["w"]) if o["axis"] == "h" else (o["w"], o["a0"], o["w"], o["a1"])   # wall (clear of the corner counter), so
        a, bb, c0, c1 = local_span(M, bx)                           # no cabinet stands in front of the glass
        if min(c1, d) - max(c0, d - 1.15) < 0.05: continue
        if a < e0 - 0.4 or a > w + e1 + 0.4 or (e0 + 0.8 < a < w + e1 - 0.8): continue
        cut = (a - 2.25, a + 1.0) if a > w / 2 else (a - 1.0, a + 2.25)
        spans = cut_spans(spans, [cut], keep=0.3)
    zt = top + 0.12
    utop = upper_top(h); ubot = 4.55
    ranges = [(i[1], i[2]) for i in items if i[0] == "range"]
    # a return wall or tall unit at either end limits the uppers (ends that run into a side wall are fine)
    # tile right up to the window casings; where a low window sill dips below the counter a stone upstand and a tiled
    # sill block close the gap so the faucet stands in front of solid work
    tsp = cut_spans(cut_spans([(e0, w + e1)], blocked(M, w, d + 0.17, nowall) + blocked(M, w, d - 0.5, solid), keep=0.3), [(wa - 0.27, wb + 0.27) for (wa, wb, _, _) in wins], keep=0.1)
    # no backsplash tile (owner, 15 Dec 2026): the painted wall shows between the counter and the uppers (tsp kept for the sill upstand below)
    for (wa, wb, wz0, wD) in wins:
        if wz0 < zt + 0.3:
            B.rbox("counter", wa - 0.27, d - 0.05, zt, wb + 0.27, d, zt + 0.36, r=0.008)
            B.rbox("counter", wa + 0.06, d - 0.02, wz0 + 0.05, wb - 0.06, d + 0.16, zt + 0.36, r=0.008)
    if f.get("uppers"):                                             # 441 (owner's render review, 21 Dec 2026): the wall cabinets exactly as listed, along the run
        vert = back[0] == "x"                                       # in drawn units: 'pair' two equal doors, 'single' one door, 'blind' the corner box behind
        tagu = "%s kitchen upper @%.1f,%.1f" % (lv["label"], b[0], b[1])   # the other run's end, 'filler'; nothing over the sink, nothing against a window
        Mi = np.linalg.inv(M)
        for u in f["uppers"]:
            ua_, ub_, k_ = u[:3]
            la, lb, _, _ = local_span(M, [b[0], ua_, b[2], ub_] if vert else [ua_, b[1], ub_, b[3]])
            B.rbox("cab", la, d - 1.05, ubot, lb, d, utop, r=0.006)
            if k_ == "pair": cab_front(B, la, lb, ubot + 0.02, utop - 0.01, d - 1.05, "fullpair")
            elif k_ == "single":                                    # u[3] = 'a' / 'b': the drawn end it hinges on (the corner side); the pull on the other
                hb = (u[3] if len(u) > 3 else "a") == "b"; q = (b[0], ub_ if hb else ua_) if vert else (ub_ if hb else ua_, b[1])
                lh = (Mi @ np.array([q[0], q[1], 0.0, 1.0]))[0]
                cab_front(B, la, lb, ubot + 0.02, utop - 0.01, d - 1.05, "full", "r" if abs(lh - la) < abs(lh - lb) else "l")
            else: cab_front(B, la, lb, ubot + 0.02, utop - 0.01, d - 1.05, "filler")
            CABLOG.append((tagu, "%.1f in. %s" % ((lb - la) * 12, {"pair": "two equal doors", "single": "one door", "blind": "blind corner (closed)", "filler": "filler"}[k_])))
        for (ra, rb) in ranges: otr_microwave(B, ra, rb, d, utop, tagu)
        B.pop()
        decor_counter(B, M, w, d, top, busy, lv, [tuple(sorted(local_span(M, [b[0], u[0], b[2], u[1]] if vert else [u[0], b[1], u[1], b[3]])[:2])) for u in f["uppers"]])
        return
    for (a, bb) in spans:
        us = [(a, bb)]
        for (ra, rb) in ranges:
            nx = []
            for s in us:
                if rb <= s[0] or ra >= s[1]: nx.append(s)
                else:
                    if ra > s[0] + 0.4: nx.append((s[0], ra))
                    if rb < s[1] - 0.4: nx.append((rb, s[1]))
            us = nx
        for (ua, ub) in us:
            if ub - ua < 0.7 or utop - ubot < 1.0: continue
            B.rbox("cab", ua, d - 1.05, ubot, ub, d, utop, r=0.006)
            for (va0, vb0) in cut_spans([(ua, ub)], uhidden):
              cuts_ = [v for v in breaks if va0 + 0.7 < v < vb0 - 0.7]
              pcs = list(zip([va0] + cuts_, cuts_ + [vb0]))
              for (va, vb) in pcs:
                ed = ("corner" if (va == va0 and (va > ua + 0.05 or (va <= 0.02 and e0 < -0.05))) else "end",
                      "corner" if (vb == vb0 and (vb < ub - 0.05 or (vb >= w - 0.02 and e1 > 0.05))) else "end")
                if lv.get("bid") == "390" and len(pcs) > 1:                # 390 (render note 33): a lone door at the end of the uppers hinges on that end
                    ed = (ed[0] if va > va0 + 0.05 else ("stop" if ed[0] == "end" else ed[0]), ed[1] if vb < vb0 - 0.05 else ("stop" if ed[1] == "end" else ed[1]))
                upper_run(B, va, vb, ubot + 0.02, utop - 0.01, d - 1.05, "%s kitchen upper @%.1f,%.1f" % (lv["label"], b[0], b[1]), ed)
                if vb < vb0: B.rbox("cabd", vb - 0.004, d - 1.055, ubot + 0.02, vb + 0.004, d - 1.0, utop - 0.01, r=0.001)
            B.rbox("undercab", ua + 0.15, d - 0.55, ubot - 0.012, ub - 0.15, d - 0.45, ubot + 0.002, r=0.004)
            B.lamps.append(tuple((B.M @ np.array([(ua + ub) / 2, d - 0.5, ubot - 0.15, 1.0]))[:3]) + (4.0 * (ub - ua) / 3.0, 0.3))
    for (ra, rb) in ranges:
        if not any(sa - 0.05 <= ra and rb <= sb + 0.05 for (sa, sb) in tsp + spans): continue
        otr_microwave(B, ra, rb, d, utop, "%s kitchen upper @%.1f,%.1f" % (lv["label"], b[0], b[1]))
    B.pop()
    decor_counter(B, M, w, d, top, busy, lv, spans)


def _has_wall(C, b, side):
    x0, y0, x1, y1 = b
    p = {"x-": (x0 - 0.15, (y0 + y1) / 2), "x+": (x1 + 0.15, (y0 + y1) / 2), "y-": ((x0 + x1) / 2, y0 - 0.15), "y+": ((x0 + x1) / 2, y1 + 0.15)}[side]
    return C.is_wall(p[0], p[1], 0.06) or not C.inside(*p)


def kitchen_range(B, a, bb, d, top, h):
    w = bb - a
    top = top + 0.035                                                          # cooktop 36 in. over the floor (GE JB645: 35-3/4 to 36-1/2 in., 29-7/8 W, 25-1/2 deep + handle)
    B.rbox("steel", a + 0.01, 0.02, 0.3, bb - 0.01, d, top + 0.06, r=0.012)
    B.rbox("black", a + 0.03, 0.28, 0, bb - 0.03, d, 0.31, r=0.004)
    B.rbox("blackgloss", a + 0.012, 0.03, top + 0.06, bb - 0.012, d, top + 0.085, r=0.006)
    B.rbox("steel", a + 0.01, -0.07, 0.75, bb - 0.01, 0.03, top - 0.36, r=0.012)        # oven door
    B.rbox("blackgloss", a + 0.3, -0.078, 1.1, bb - 0.3, -0.06, top - 0.75, r=0.01)
    bar(B, (a + 0.2, -0.07, top - 0.5), (bb - 0.2, -0.07, top - 0.5), 0.12, 0.03, "steel")
    B.rbox("steel", a + 0.01, -0.07, 0.36, bb - 0.01, 0.03, 0.72, r=0.012)              # drawer
    B.rbox("steel", a + 0.01, -0.05, top - 0.33, bb - 0.01, 0.03, top + 0.05, r=0.012)  # control fascia
    for k in range(5):
        xx = a + w * (k + 0.5) / 5
        B.tube("steeld", [(xx, -0.05, top - 0.14), (xx, -0.13, top - 0.14)], 0.055, 14)
    for (u, v, r) in ((0.27, 0.3, 0.3), (0.27, 0.72, 0.22), (0.73, 0.3, 0.22), (0.73, 0.72, 0.3)):
        B.lathe("black", [(r - 0.04, top + 0.086), (r - 0.03, top + 0.089), (r, top + 0.089), (r + 0.01, top + 0.086)], a + w * u, d * v, 28)


def otr_microwave(B, a, bb, d, utop, tag):
    """Owner's review: an over-the-range microwave (vented, no hood) hung from an 18 in. cabinet whose underside is 30 in. over the
    cooktop (66 in. above the floor); the microwave is 30 x 16-3/8 x 15-1/2 in., so its underside is about 50 in. above the floor."""
    zc = 5.5; zb = zc - 1.365; dm = 1.29
    B.rbox("steel", a + 0.01, d - dm, zb, bb - 0.01, d, zc - 0.005, r=0.02, seg=2)
    B.rbox("blackgloss", a + 0.06, d - dm - 0.012, zb + 0.12, bb - 0.62, d - dm + 0.01, zc - 0.12, r=0.012)    # glass door
    B.rbox("blackgloss", bb - 0.55, d - dm - 0.012, zb + 0.12, bb - 0.08, d - dm + 0.01, zc - 0.12, r=0.01)   # touch panel
    bar(B, (bb - 0.66, d - dm, zb + 0.25), (bb - 0.66, d - dm, zc - 0.25), 0.09, 0.022, "steel")
    B.rbox("steeld", a + 0.08, d - dm + 0.05, zb - 0.01, bb - 0.08, d - 0.1, zb + 0.004, r=0.003)          # vent grille under
    if utop - zc > 0.9:
        B.rbox("cab", a, d - 1.05, zc, bb, d, utop, r=0.006)
        cab_front(B, a, bb, zc + 0.02, utop - 0.01, d - 1.05, "fullpair")
        CABLOG.append((tag, "%.0f in. over-the-range microwave, %.0f in. cabinet above (two doors)" % ((bb - a) * 12, (utop - zc) * 12)))


def fridge(B, lv, C, f):
    h = lv["h"]; b = f["box"]
    fr = C.front(b, f.get("back")); M, w, d = orient(b, fr)
    B.push(M)
    # owner's review: a standard 30 in. top-freezer refrigerator, freezer door over the fresh-food door. Real size (equipment sizes review):
    # Whirlpool WRT318FZDM, 29-3/4 W x 65-3/8 H case, 65-7/8 to the hinge cap, 28-7/8 case + 2-1/2 doors deep
    ht = 65.375 / 12; m = max(0.0, (w - 29.75 / 12) / 2)
    hl = False                                                      # the hinges at local x = w (handles at x = 0) unless the data names the hinge side
    if f.get("hinge"):                                              # 'x-' / 'x+' / 'y-' / 'y+': the drawn side the doors hinge on (441: owner, 21 Dec 2026)
        ax_ = 0 if f["hinge"][0] == "x" else 1; p0 = (M @ np.array([0.0, 0.0, 0.0, 1.0]))[ax_]; p1 = (M @ np.array([w, 0.0, 0.0, 1.0]))[ax_]
        hl = (p0 < p1) == (f["hinge"][1] == "-")                    # True: the hinge side is local x = 0
    hx = (m + 0.05, m + 0.25) if hl else (w - m - 0.25, w - m - 0.05); px = w - 0.2 if hl else 0.2
    if not f.get("hinge"): px = w - 0.2                             # (unchanged for a fridge with no hinge side given)
    B.rbox("steeld", m, 0.2, 0.03, w - m, d, ht, r=0.02)
    B.rbox("steeld", hx[0], 0.04, ht, hx[1], 0.2, 65.875 / 12, r=0.01)                                # hinge cap
    g = 0.012
    zf = ht - 1.45                                                  # freezer door: the top 17-1/2 in.
    B.rbox("steel", m, 0.0, zf + g, w - m, 0.22, ht, r=0.02, seg=2)
    B.rbox("steel", m, 0.0, 0.22, w - m, 0.22, zf, r=0.02, seg=2)
    bar(B, (px, 0.0, zf + 0.25), (px, 0.0, zf + 1.1), 0.14, 0.03, "steel")
    bar(B, (px, 0.0, zf - 1.6), (px, 0.0, zf - 0.3), 0.14, 0.03, "steel")
    B.rbox("black", 0.08, 0.1, 0, w - 0.08, d - 0.1, 0.2, r=0.01)
    zc = C.ceil_z((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    utop = upper_top(h)
    if utop - 5.75 > 0.7 and zc >= h - 0.05:                       # a 24 in. deep cabinet over the fridge, its top level with the uppers
        fy = 0.065 if lv.get("bid") == "390" else 0.25             # 390 (render note 27): its doors flush with the tall panel beside the fridge
        B.rbox("cab", 0, fy, 5.75, w, d, utop, r=0.006)
        cab_front(B, 0.0, w, 5.77, utop - 0.01, fy, "fullpair"); CABLOG.append(("%s over-fridge @%.1f,%.1f" % (lv["label"], b[0], b[1]), "%.0f in. two doors" % (w * 12)))
    CABLOG.append(("%s fridge @%.1f,%.1f" % (lv["label"], b[0], b[1]), "%.0f in. top-freezer refrigerator" % (w * 12)))
    B.pop()


def decor_counter(B, M, w, d, top, busy, lv, spans):
    """A few staged things on the longest clear stretch of counter."""
    free = [(0.3, w - 0.3)]
    for a, bb in busy:
        nx = []
        for s in free:
            if bb <= s[0] or a >= s[1]: nx.append(s)
            else:
                if a > s[0] + 0.2: nx.append((s[0], a))
                if bb < s[1] - 0.2: nx.append((bb, s[1]))
        free = nx
    free = [s for s in free if s[1] - s[0] > 1.6]
    if not free: return
    s = max(free, key=lambda q: q[1] - q[0]); z = top + 0.12
    B.push(M)
    xm = (s[0] + s[1]) / 2
    # fruit bowl
    bx, by = xm - 0.1, d * 0.5
    B.lathe("pot", [(0.0, z), (0.22, z), (0.3, z + 0.05), (0.5, z + 0.26), (0.52, z + 0.28), (0.47, z + 0.27), (0.27, z + 0.08), (0, z + 0.05)], bx, by, 32, smooth=True)
    rs = np.random.RandomState(int(w * 37))
    for k in range(5):
        a = k * 1.3; r = 0.16 if k else 0.0
        B.ball("lemon" if k % 2 == 0 else "apple", bx + r * math.cos(a), by + r * math.sin(a), z + 0.17 + (0.1 if k == 0 else 0), 0.105, 0.105, 0.115 if k % 2 == 0 else 0.1, 14)
    if spans is not None and s[1] - s[0] > 3.2:
        # a cutting board leaning on the backsplash and a small herb pot
        cxb = min(s[1] - 0.8, xm + 1.5)
        B.push(T(cxb, d - 0.045, z) @ Rx(0.16))
        B.rbox("woodl", -0.42, -0.07, 0.0, 0.42, 0.0, 1.15, r=0.02, seg=2)
        B.pop()
        px = max(s[0] + 0.5, xm - 1.5)
        B.lathe("pot", [(0, z), (0.14, z), (0.19, z + 0.3), (0.17, z + 0.3), (0, z + 0.27)], px, d - 0.5, 20)
        leaves(B, px, d - 0.5, z + 0.27, 0.32, 0.5, 26, rs, small=True)
    B.pop()


# ----------------------------------------------------------------------------------------------- bath

def _mirror_rec(B, sx, d, mw, mz0, mz1, vw):
    """Record an LED mirror for the lighting check (pano_light.mirror_light): its face in world feet, facing the room (local -y)."""
    c = B.M @ np.array([sx, d - 0.095, (mz0 + mz1) / 2, 1.0]); n = -B.M[:3, 1]
    B.mirrors.append(dict(c=tuple(float(v) for v in c[:3]), n=tuple(float(v) for v in n), w=2 * mw, h=mz1 - mz0, vanity_w=float(vw)))

def vanity(B, lv, C, f):
    h = lv["h"]; b = f["box"]
    fr = C.front(b, f.get("back")); M, w, d = orient(b, fr)
    top = 2.76                                                                 # 34-1/4 in. finished, as stock vanities with tops (equipment sizes review)
    sinks = []
    for s in f.get("sinks") or [None]:
        if s is None: sinks.append(w / 2); continue
        bx = (s, (b[1] + b[3]) / 2, s, (b[1] + b[3]) / 2) if (b[2] - b[0]) > (b[3] - b[1]) else ((b[0] + b[2]) / 2, s, (b[0] + b[2]) / 2, s)
        sinks.append(min(max(local_span(M, bx)[0], 0.8), w - 0.8) if w > 1.7 else w / 2)
    B.push(M)
    others = [g["box"] for g in lv["fx"] if g is not f and g["t"] in ("counter", "ref", "wd", "furn", "wh", "chase", "tub", "van", "wc")]
    def hit(x, y): return any(o[0] - 0.02 < x < o[2] + 0.02 and o[1] - 0.02 < y < o[3] + 0.02 for o in others) or C.is_wall(x, y, 0.0)
    hx = min(0.72, w / 2 / len(sinks) - 0.25)
    base_run(B, 0, w, d, top, drawers=False, hidden=blocked(M, w, -0.25, hit), sinks=[(sx, hx) for sx in sinks], tag="%s vanity @%.1f,%.1f" % (lv["label"], b[0], b[1]))
    cuts = [(sx - hx, sx + hx, 0.3, d - 0.42) for sx in sorted(sinks)]
    counter_top(B, 0, w, d, top, cuts, th=0.1, over=0.06)
    zt = top + 0.1
    B.rbox("counter", 0, d - 0.06, zt, w, d, zt + 0.33, r=0.008)
    zc = C.ceil_z((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    wall = _has_wall(C, b, OPP[fr])
    for sx in sinks:
        basin(B, sx, (0.3 + d - 0.42) / 2, hx, (d - 0.72) / 2, zt + 0.004, 0.42, "white", 0.14)
        faucet_bath(B, sx, d - 0.24, zt)
        if not wall or f.get("mirror_w"): continue
        # the owner's LED mirror (material list F19 / F20): black frame, lit border, anti-fog; it IS the vanity light (no fixture above).
        # 24 in. wide x 30 in. tall over a 24 in. vanity, 32 x 28 in. over the 30-36 in. vanities
        span = w / len(sinks)
        mw, mh = ((2.0, 2.5) if span < 2.3 else (2.667, 2.333))
        mw = min(mw, span - 0.16) / 2
        mz0 = zt + 0.55; mz1 = min(mz0 + mh, zc - 0.4)
        if mz1 - mz0 > 1.2:
            B.rbox("black", sx - mw - 0.04, d - 0.07, mz0 - 0.04, sx + mw + 0.04, d, mz1 + 0.04, r=0.012)
            B.rbox("mirrorled", sx - mw, d - 0.08, mz0, sx + mw, d - 0.068, mz1, r=0.004)        # the frosted lit border
            B.rbox("mirror", sx - mw + 0.08, d - 0.09, mz0 + 0.08, sx + mw - 0.08, d - 0.076, mz1 - 0.08, r=0.002)
            B.lamps.append(tuple((B.M @ np.array([sx, d - 0.45, (mz0 + mz1) / 2, 1.0]))[:3]) + (4.0, 0.6))
            _mirror_rec(B, sx, d, mw, mz0, mz1, span)
    if wall and f.get("mirror_w"):
        # opt-in (f["mirror_w"], ft): ONE LED mirror centred over a double vanity, as wide as it, 32 in. tall (390 Apt C bath 1, owner: 48 in. double)
        mw = min(f["mirror_w"], w) / 2 - 0.04; cx = w / 2
        mz0 = zt + 0.55; mz1 = min(mz0 + 2.667, zc - 0.4)
        if mz1 - mz0 > 1.2:
            B.rbox("black", cx - mw - 0.04, d - 0.07, mz0 - 0.04, cx + mw + 0.04, d, mz1 + 0.04, r=0.012)
            B.rbox("mirrorled", cx - mw, d - 0.08, mz0, cx + mw, d - 0.068, mz1, r=0.004)        # the frosted lit border
            B.rbox("mirror", cx - mw + 0.08, d - 0.09, mz0 + 0.08, cx + mw - 0.08, d - 0.076, mz1 - 0.08, r=0.002)
            for sx in sinks: B.lamps.append(tuple((B.M @ np.array([sx, d - 0.45, (mz0 + mz1) / 2, 1.0]))[:3]) + (4.0, 0.6))
            _mirror_rec(B, cx, d, mw, mz0, mz1, w)
    # staged: folded towels and a soap bottle
    tx = 0.42 if sinks[0] > w / 2 - 0.05 and w > 2.4 else None
    if tx is None and w - max(sinks) > 1.0: tx = w - 0.42
    if tx is not None and w > 2.4:
        for k in range(3): B.rbox("towel", tx - 0.3, 0.25, zt + k * 0.11, tx + 0.3, d - 0.35, zt + (k + 1) * 0.11 + 0.01, r=0.05, seg=3, puff=0.01)
    sx = sinks[0]
    B.lathe("potd", [(0, zt), (0.075, zt), (0.08, zt + 0.3), (0.03, zt + 0.36), (0.03, zt + 0.43), (0, zt + 0.43)], sx + hx + 0.14 if sx + hx + 0.25 < w else sx - hx - 0.14, d - 0.24, 16)
    B.pop()


def toilet(B, lv, C, f):
    b = f["box"]
    face = f.get("face") or (OPP[f["back"]] if f.get("back") else C.front(b))
    M, w, d = orient(b, face)
    B.push(M)
    cx = w / 2
    B.rbox("white", cx - 0.62, d - 0.66, 1.22, cx + 0.62, d - 0.04, 2.5, r=0.07, seg=3)
    B.rbox("white", cx - 0.65, d - 0.69, 2.5, cx + 0.65, d - 0.02, 2.59, r=0.03, seg=2)
    B.cyl("chrome", cx, d - 0.36, 2.59, 2.61, 0.07)
    B.rbox("white", cx - 0.3, d - 1.2, 0.0, cx + 0.3, d - 0.3, 1.24, r=0.12, seg=3)
    cy = d - 1.42 - (29.75 / 12 - (1.42 + 0.86))                                  # Kohler Highline K-3999: 29-3/4 in. front to back (equipment sizes review)
    B.lathe("white", [(0.001, 0), (0.6, 0), (0.62, 0.06), (0.52, 0.5), (0.6, 0.9), (0.95, 1.2), (1.0, 1.3), (0.001, 1.3)], cx, cy, 36, 0.6, 0.86, smooth=True)
    B.lathe("white", [(0.001, 1.3), (1.02, 1.3), (1.035, 1.34), (1.0, 1.39), (0.85, 1.41), (0.001, 1.415)], cx, cy, 36, 0.6, 0.86, smooth=True)
    B.rbox("white", cx - 0.45, d - 0.8, 1.3, cx + 0.45, d - 0.62, 1.4, r=0.03)
    B.pop()


def shower_curtain(B, C, Mw, w, rim, e0, e1, end):
    """A curved chrome shower curtain rod across the tub's open side, wall to wall, and a plain white fabric curtain on rings, drawn back to
    the shower-head end (`end`: 0 = local x 0, 1 = local x w), so the tub and its wall kit stay in view. Tub frame: x along the tub, y = 0 at
    the apron face (the room at y < 0), z up. The rod's ends land over the apron face; it bows 5-1/2 in. out at the middle, 6'-7" up (less
    under a low or sloped ceiling). The curtain hangs outside the apron to about 6 in. over the floor (a 72 in. curtain)."""
    import numpy as np
    def world(lx, ly): p = Mw @ np.array([lx, ly, 0.0, 1.0]); return p[0], p[1]
    zr = 6.6
    for lx, ly in ((0.05, 0.0), (w / 2, -0.46), (w - 0.05, 0.0)):
        zr = min(zr, C.ceil_z(*world(lx, ly)) - 0.25)
    bow, y0 = 5.5 / 12, 0.0
    def ry(x): t = min(max(x / w, 0.0), 1.0); return y0 - bow * 4 * t * (1 - t)
    xs = np.linspace(0.02, w - 0.02, 33)
    B.tube("chrome", [(x, ry(x), zr) for x in xs], 0.045, 14)                           # 1-1/16 in. curved rod
    for xe, wall_, s in ((0.0, e0, 1), (w, e1, -1), ):
        if wall_:                                                                       # the wall flange
            B.tube("chrome", [(xe, 0.0, zr), (xe + s * 0.05, 0.0, zr)], [0.11, 0.07], 20)
        else:                                                                           # no wall at this end: a ceiling brace
            B.tube("chrome", [(xe + s * 0.02, 0.0, zr), (xe + s * 0.02, 0.0, C.ceil_z(*world(xe, 0.0)))], 0.018, 8)
    # the curtain: gathered into deep folds over about 15 in. of rod at the shower-head end
    gl = min(1.25, w * 0.26)
    xa, xb = (0.06, 0.06 + gl) if end == 0 else (w - 0.06 - gl, w - 0.06)
    nr = 11
    for i in range(nr):                                                                # the rings
        x = xa + (xb - xa) * i / (nr - 1); y = ry(x); t = np.linspace(0, 2 * np.pi, 13)
        B.tube("chrome", [(x, y + 0.055 * np.cos(a), zr - 0.035 + 0.055 * np.sin(a)) for a in t], 0.007, 6, cap=False)
    zt, zb = zr - 0.1, max(0.45, zr - 6.1)
    nu, nv = 90, 14
    G = np.zeros((nu, nv, 3))
    folds = 6.5
    for i in range(nu):
        u = i / (nu - 1)
        x = xa + (xb - xa) * u
        for j in range(nv):
            v = j / (nv - 1)                                                            # 0 at the top, 1 at the hem
            amp = 0.075 + 0.05 * v                                                      # the folds open a little toward the hem
            ph = u * 2 * np.pi * folds
            off = amp * (0.5 + 0.5 * np.sin(ph))                                        # folds bulge outward only, so the cloth stays outside the tub
            lead = (u if end == 0 else 1 - u)                                           # the free edge swings out a little toward the hem
            dy = -off - 0.06 * v * lead ** 3 - 0.01 * np.sin(u * 23 + v * 3)
            dx = 0.03 * v * np.sin(u * 7.0 + 1.3) + (0.18 * v * v * lead ** 2) * (1 if end == 0 else -1)
            G[i, j] = (x + dx, ry(x) - 0.04 + dy, zt - (zt - zb) * v - 0.04 * v * lead ** 2 * np.sin(u * 9))
    B.sheet("showercurtain", G)


def tub(B, lv, C, f):
    h = lv["h"]; b = f["box"]; x0, y0, x1, y1 = b
    longx = (x1 - x0) > (y1 - y0)
    cands = ("y-", "y+") if longx else ("x-", "x+")
    sc = {k: (0 if _has_wall(C, b, k) else 1) for k in cands}
    fr = max(cands, key=lambda k: (sc[k], 1 if f.get("back") and OPP.get(f["back"]) == k else 0))
    if sc[fr] == 0: fr = C.front(b, f.get("back")) if C.front(b, f.get("back")) in cands else cands[0]
    M, w, d = orient(b, fr)
    zc = min(h, C.ceil_z((x0 + x1) / 2, (y0 + y1) / 2))
    B.push(M)
    rim = 14 / 12                                                              # American Standard Princeton 2391.202: 60 x 30 x 14 in. (equipment sizes review)
    B.rbox("white", 0, 0, 0, w, d, rim - 0.12, r=0.03, seg=2)
    hx, hy = w / 2 - 0.26, d / 2 - 0.24
    cx, cy = w / 2, d / 2 + 0.03
    hole = [(p[0], p[1]) for p in rrect(cx, cy, hx, hy, 0.45, 0, 8)]
    B.poly("white", [[(0, 0), (w, 0), (w, d), (0, d)], hole[::-1]], rim - 0.12, rim, bottom=False)
    rings = [rrect(cx, cy, hx, hy, 0.45, rim, 8), rrect(cx, cy, hx - 0.03, hy - 0.03, 0.43, rim - 0.35, 8), rrect(cx, cy, hx - 0.1, hy - 0.08, 0.4, 0.55, 8),
             rrect(cx, cy, hx - 0.2, hy - 0.14, 0.36, 0.3, 8), rrect(cx, cy, hx - 0.42, hy - 0.3, 0.3, 0.2, 8), rrect(cx, cy, hx * 0.3, hy * 0.3, 0.1, 0.19, 8)]
    B.loft("white", rings, cap1=True, flip=True)
    # which ends are walls: the valve wall is the first one that is
    Mw = B.M
    def wall_at(lx, ly):
        p = Mw @ np.array([lx, ly, 0, 1.0]); return C.is_wall(p[0], p[1], 0.08) or not C.inside(p[0], p[1])
    e0, e1, bw = wall_at(-0.15, d / 2), wall_at(w + 0.15, d / 2), wall_at(w / 2, d + 0.15)
    zt = min(rim - 0.02 + 59.25 / 12, zc - 0.05)                             # a 3-piece direct-to-stud tub wall kit, 59-1/4 in. tall, white (owner, 15 Dec 2026: no tile)
    if bw: B.rbox("white", 0, d - 0.035, rim - 0.02, w, d, zt, r=0.003)
    if e0: B.rbox("white", 0, -0.0, rim - 0.02, 0.035, d - 0.03, zt, r=0.003)
    if e1: B.rbox("white", w - 0.035, 0.0, rim - 0.02, w, d - 0.03, zt, r=0.003)
    end = 0 if e0 else (1 if e1 else None)
    vs = f.get("valve")                                                       # tub_access: the end whose far side can be opened to reach the mixer
    if vs:
        vec = {"x-": (-1, 0), "x+": (1, 0), "y-": (0, -1), "y+": (0, 1)}[vs]
        end = 0 if (vec[0] * M[0, 0] + vec[1] * M[1, 0]) < 0 else 1
    if end is not None:
        xe = 0.035 if end == 0 else w - 0.035; s = 1 if end == 0 else -1
        ym = d / 2 + 0.03
        if (f.get("ap") or {}).get("at"):                                      # a valve placed off the end's centre (the P set's position), world x, y
            ym = float((np.linalg.inv(Mw) @ np.array([f["ap"]["at"][0], f["ap"]["at"][1], 0, 1.0]))[1])
        vz = float((f.get("ap") or {}).get("vz", 3.7))                     # mixer height (a tub/shower valve at 28 in. where its panel is in a kitchen base)
        B.tube("chrome", [(xe, ym, vz), (xe + s * 0.03, ym, vz)], 0.25, 28)
        B.tube("chrome", [(xe + s * 0.03, ym, vz), (xe + s * 0.13, ym, vz)], 0.08, 16)
        B.tube("chrome", [(xe + s * 0.11, ym, vz), (xe + s * 0.13, ym, vz - 0.22)], 0.025, 8)
        B.tube("chrome", [(xe, ym, rim + 0.4), (xe + s * 0.42, ym, rim + 0.4)], 0.065, 14)              # spout about 5 in. over the 14 in. rim
        zs = min(6.45, zc - 0.5)
        B.tube("chrome", [(xe, ym, zs), (xe + s * 0.25, ym, zs + 0.06), (xe + s * 0.5, ym, zs - 0.1)], 0.03, 10)
        B.tube("chrome", [(xe + s * 0.48, ym, zs - 0.07), (xe + s * 0.56, ym, zs - 0.2)], [0.06, 0.3], 24)
        B.tube("chrome", [(xe + s * 0.56, ym, zs - 0.2), (xe + s * 0.575, ym, zs - 0.225)], 0.3, 24)
        ap = f.get("ap")                                                      # access panel behind the mixer: 12 x 12 in. door in a 14 x 14 in. frame
        if ap:
            ysg = ym + (0.95 if ap.get("inside") else 0.0)
            if ap.get("pc"):                                                   # the panel's own centre along the wall (beside the valve, clear of a corner)
                ysg = float((np.linalg.inv(Mw) @ np.array([ap["pc"][0], ap["pc"][1], 0, 1.0]))[1])
            xf = xe if ap.get("inside") else ((0.0 - ap["off"]) if end == 0 else (w + ap["off"]))
            sg = s if ap.get("inside") else -s                                 # out of the wall face into the room it opens to
            zc_ = ap["z"]; hf = ap["frame"] / 2; hd = ap["size"] / 2
            def sl(a, b): return (min(a, b), max(a, b))
            for (m_, g_, z_) in (("trim", hf, 0.02), ("black", hd + 0.008, 0.024), ("white", hd, 0.032)):
                a, b = sl(xf, xf + sg * z_)
                B.rbox(m_, a, ysg - g_, zc_ - g_, b, ysg + g_, zc_ + g_, r=0.004)
            if ap.get("removable"):                                            # a screwed, removable panel: four screws at its corners
                for dy_ in (-hd + 0.12, hd - 0.12):
                    for dz in (-hd + 0.12, hd - 0.12):
                        a, b = sl(xf + sg * 0.03, xf + sg * 0.038)
                        B.rbox("metal", a, ysg + dy_ - 0.016, zc_ + dz - 0.016, b, ysg + dy_ + 0.016, zc_ + dz + 0.016, r=0.008)
            else:
                for dz in (-0.3, 0.3):                                         # two quarter-turn latches
                    a, b = sl(xf + sg * 0.03, xf + sg * 0.05)
                    B.rbox("metal", a, ysg - 0.025, zc_ + dz - 0.025, b, ysg + 0.025, zc_ + dz + 0.025, r=0.006)
    # owner, 20 Dec 2026: no glass screen; a curved shower curtain rod and a plain fabric curtain, drawn back to the shower-head end
    tag0 = B.tag; B.tag = "showercurtain"
    shower_curtain(B, C, Mw, w, rim, e0, e1, 0 if end is None else end)
    B.tag = tag0
    # a folded towel on the rim and a bath mat in front
    B.rbox("towel", w * 0.62, 0.02, rim, w * 0.62 + 0.85, 0.24, rim + 0.09, r=0.04, seg=2) if end != 1 else B.rbox("towel", w * 0.2, 0.02, rim, w * 0.2 + 0.85, 0.24, rim + 0.09, r=0.04, seg=2)
    pm = Mw @ np.array([w / 2, -1.0, 0, 1.0])
    if C.free(pm[0], pm[1]):
        B.rbox("towel", w / 2 - 1.0, -1.75, 0.02, w / 2 + 1.0, -0.2, 0.07, r=0.03, seg=2)
    B.pop()


# ----------------------------------------------------------------------------------------------- bed
def pillow_grid(w, d, th, puff):
    """The stuffed-pillow surface in its own frame (centred on x = y = 0, back face at the bottom): (X, Y, ztop, zbot) grids."""
    T_ = th * 1.05 + puff * 1.4; n = 23
    u = np.linspace(-1, 1, n)
    U, V = np.meshgrid(u, u, indexing="ij")
    h = (T_ / 2) * np.clip(1 - np.abs(U) ** 3.2, 0, 1) ** 0.5 * np.clip(1 - np.abs(V) ** 3.2, 0, 1) ** 0.5
    h *= 1 + 0.06 * np.sin(U * 5.1 + V * 3.3) * np.clip(1 - np.abs(U * V), 0, 1)
    bulge = 1 + 0.06 * h / (T_ / 2)
    e = 0.025                                                                    # a seam's worth of thickness so the two skins never coincide
    return U * (w / 2) * bulge, V * (d / 2) * bulge, T_ / 2 + h + e, T_ / 2 - h - e


def pillow(B, mat, w, d, th, puff=0.1):
    """A stuffed pillow: pinched at the seam all round, crowned in the middle, pointed corners, a little give in the fabric.
    Centred on x = y = 0, resting on z = 0; about th + puff thick at the crown."""
    X, Y, zt, zb = pillow_grid(w, d, th, puff)
    B.sheet(mat, np.stack([X, Y, zt], -1)); B.sheet(mat, np.stack([X, Y, zb], -1).transpose(1, 0, 2))


def lean_pillow(B, mat, w, d, th, puff, x, z_seat, face_y, face_slope, tilt=1.2, yaw=0.0):
    """A throw pillow standing on a seat (top at z_seat) and leaning on a back whose front face is at y = face_y(z) = face_y + face_slope * (z - z_seat)
    (sofa frame, the room in -y). The pillow is tilted `tilt` rad from flat, so its back face rests against the cushion; the position is solved from
    the surface itself: it sinks 0.01 ft into the seat and touches the back at its nearest point."""
    X, Y, zt, zb = pillow_grid(w, d, th, puff)
    R = Rz(yaw) @ Rx(tilt)
    P = np.stack([X.ravel(), Y.ravel(), zb.ravel()], 1) @ R[:3, :3].T            # the back (bottom) face, rotated about its own origin
    tz = z_seat - 0.01 - P[:, 2].min()
    ty = (face_y + face_slope * (P[:, 2] + tz - z_seat) - P[:, 1]).min()
    B.push(T(x, ty, tz) @ R); pillow(B, mat, w, d, th, puff); B.pop()


def bed(B, lv, C, f):
    b = f["box"]; hd = f.get("head") or f.get("back") or "y+"
    M, w, d = orient(b, OPP[hd])
    B.push(M)
    PM.bed_base(B, w, d)
    B.rbox("linen", 0.06, 0.08, 1.0, w - 0.06, d - 0.32, 1.82, r=0.14, seg=3)
    B.rbox("duvet", -0.05, 0.0, 1.2, w + 0.05, d - 2.15, 1.98, r=0.17, seg=4, sub=10, puff=0.09)
    B.rbox("duvet", -0.05, d - 2.75, 1.88, w + 0.05, d - 2.05, 2.1, r=0.1, seg=3, sub=8, puff=0.05)
    B.rbox("linen", 0.02, d - 2.2, 1.6, w - 0.02, d - 0.34, 1.86, r=0.12, seg=3)
    # two sleeping pillows standing on the sheet and leaning on the headboard, a euro-style accent pillow in front, a small lumbar on the duvet fold
    pw = min(2.1, w / 2 - 0.2)
    for k in (0, 1):
        xc = w / 4 + 0.02 + k * (w / 2 - 0.04)
        lean_pillow(B, "linen", pw, 1.45, 0.42, 0.14, xc, 1.88, d - 0.345, 0.0, 1.17, (-0.04 if k == 0 else 0.04))
    lean_pillow(B, "fabchar" if (int(b[0] * 3) % 2) else "boucle", 1.45, 0.95, 0.3, 0.1, w / 2, 1.9, d - 0.345 - 0.78, 0.35, 1.22, 0.0)
    B.rbox("throw", -0.08, 0.5, 1.9, w + 0.08, 1.95, 2.1, r=0.07, seg=3, sub=10, puff=0.07)
    B.pop()


# ----------------------------------------------------------------------------------------------- plants
def leaves(B, x, y, z, rad, ht, n, rs, small=False):
    """A spray of real leaves around a stem at (x, y, z)."""
    for k in range(n):
        a = rs.rand() * 6.28; el = 0.25 + rs.rand() * 1.0; t = rs.rand()
        L = (0.22 if small else 0.75) * (0.7 + 0.5 * rs.rand()); Wd = L * (0.3 if small else 0.42)
        base = np.array([x + math.cos(a) * rad * 0.25 * t, y + math.sin(a) * rad * 0.25 * t, z + ht * t])
        dr = np.array([math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)])
        side = np.cross(dr, [0, 0, 1.0]); side /= np.linalg.norm(side); up = np.cross(side, dr)
        st = base + dr * rad * 0.5
        B.tube("stem", [np.array([x, y, z - 0.02]), base, st] if small else [base, st], 0.006 if small else 0.012, 5)
        nu, nv = 7, 5; G = np.zeros((nu, nv, 3))
        droop = 0.25 + rs.rand() * 0.5
        for i in range(nu):
            u = i / (nu - 1); wv = math.sin(math.pi * u ** 0.75) ** 0.8
            for j in range(nv):
                v = j / (nv - 1) * 2 - 1
                G[i, j] = st + dr * u * L + side * v * Wd * wv + up * (0.12 * L * abs(v) * wv - droop * L * u * u * 0.6)
        B.sheet("green", G, rnd=rs.rand())


def plant(B, f, lv, C):
    b = f["box"]; cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    r = min(b[2] - b[0], b[3] - b[1]) / 2; ht = min(f.get("h", 4.0) + 0.6, C.ceil_z(cx, cy) - 0.8)
    rs = np.random.RandomState(int(cx * 13 + cy * 7))
    pr = r * 0.78
    B.lathe("pot", [(0.001, 0), (pr * 0.72, 0), (pr * 0.8, 0.04), (pr, 1.15), (pr * 0.98, 1.2), (pr * 0.9, 1.2), (pr * 0.88, 1.08), (0.001, 1.08)], cx, cy, 36)
    B.lathe("soil", [(0.001, 1.09), (pr * 0.89, 1.09)], cx, cy, 24)
    top = np.array([cx + (rs.rand() - 0.5) * 0.3, cy + (rs.rand() - 0.5) * 0.3, ht - 0.5])
    pts = [(cx, cy, 1.05), (cx + (rs.rand() - 0.5) * 0.15, cy + (rs.rand() - 0.5) * 0.15, (1.05 + top[2]) / 2), tuple(top)]
    B.tube("stem", pts, [0.07, 0.05, 0.03], 8)
    for (t0, n) in ((0.35, 7), (0.6, 9), (0.85, 12)):
        p = np.array(pts[0]) + (top - np.array(pts[0])) * t0
        leaves(B, p[0], p[1], p[2], 0.5, (top[2] - 1.05) * 0.25, n, rs)


def small_plant(B, x, y, z, rs, s=1.0):
    B.lathe("pot", [(0.001, z), (0.16 * s, z), (0.22 * s, z + 0.36 * s), (0.2 * s, z + 0.36 * s), (0.001, z + 0.32 * s)], x, y, 20)
    leaves(B, x, y, z + 0.3 * s, 0.3 * s, 0.35 * s, 18, rs, small=True)


def books(B, x0, y0, x1, y1, z, n, rs):
    zz = z
    for k in range(n):
        th = 0.07 + rs.rand() * 0.07; ins = rs.rand() * 0.06
        B.rbox("book", x0 + ins, y0 + ins, zz, x1 - rs.rand() * 0.08, y1 - rs.rand() * 0.06, zz + th, r=0.008, rnd=rs.rand())
        zz += th
    return zz


def table_lamp(B, x, y, z, s=1.0, watts=7.0):
    PM.table_lamp(B, x, y, z, s, watts)


def tleg(B, mat, x, y, z0, z1, r0=0.05, r1=0.085, splay=(0, 0)):
    B.tube(mat, [(x + splay[0], y + splay[1], z0), (x, y, z1)], [r0, r1], 12)


def sofa(B, w, d, arm=0.52, seat_n=None, mat="fab", accent=("fab3", "fab4")):
    for (u, v) in ((0.3, 0.3), (w - 0.3, 0.3), (0.3, d - 0.3), (w - 0.3, d - 0.3)): tleg(B, "wood", u, v, 0, 0.36, 0.05, 0.09)
    B.rbox(mat, 0.03, 0.07, 0.3, w - 0.03, d - 0.03, 1.08, r=0.09, seg=3)
    B.rbox(mat, 0, 0.04, 0.3, arm, d, 2.02, r=0.2, seg=4); B.rbox(mat, w - arm, 0.04, 0.3, w, d, 2.02, r=0.2, seg=4)
    B.rbox(mat, arm - 0.15, d - 0.72, 0.9, w - arm + 0.15, d - 0.015, 2.7, r=0.2, seg=4)
    n = seat_n or (3 if w > 6.2 else (2 if w > 4 else 1)); q = (w - 2 * arm) / n
    for i in range(n):
        B.rbox(mat, arm + i * q + 0.012, 0.0, 1.02, arm + (i + 1) * q - 0.012, d - 0.62, 1.6, r=0.14, seg=4, sub=8, puff=0.07)
        B.push(T(arm + (i + 0.5) * q, d - 0.6, 1.5) @ Rx(-0.2))
        B.rbox(mat, -q / 2 + 0.02, -0.42, 0.0, q / 2 - 0.02, 0.0, 1.25, r=0.17, seg=4, sub=8)
        B.pop()
    if n >= 2:
        B.push(T(arm + 0.48, d - 1.05, 1.62) @ Rz(0.25) @ Rx(-0.5)); pillow(B, accent[0], 1.3, 1.3, 0.36, 0.14); B.pop()
        B.push(T(w - arm - 0.48, d - 1.05, 1.62) @ Rz(-0.2) @ Rx(-0.5)); pillow(B, accent[1], 1.25, 1.25, 0.36, 0.14); B.pop()
    else:
        B.push(T(w / 2, d - 1.0, 1.62) @ Rx(-0.5)); pillow(B, accent[0], 1.25, 1.0, 0.32, 0.12); B.pop()


def dining_chair(B, w, d, mat="fab2"):
    for (u, v, sx, sy) in ((0.1, 0.1, -0.03, -0.03), (w - 0.1, 0.1, 0.03, -0.03), (0.1, d - 0.12, -0.03, 0.04), (w - 0.1, d - 0.12, 0.03, 0.04)):
        tleg(B, "woodl", u, v, 0, 1.42, 0.04, 0.062, (sx, sy))
    B.rbox(mat, 0.02, 0.02, 1.38, w - 0.02, d - 0.06, 1.62, r=0.08, seg=3, sub=6, puff=0.035)
    B.push(T(0, d - 0.06, 1.5) @ Rx(-0.16))
    B.rbox(mat, 0.05, -0.13, 0.25, w - 0.05, 0.0, 1.55, r=0.06, seg=3)
    for u in (0.12, w - 0.12): B.tube("woodl", [(u, -0.05, -0.1), (u, -0.05, 0.4)], 0.045, 10)
    B.pop()


def furn_item(B, lv, C, f):
    b = f["box"]; t = f["t"]; h = lv["h"]
    x0, y0, x1, y1 = b; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rs = np.random.RandomState(int(abs(x0 * 31 + y0 * 17 + x1 * 7)) % 100000)
    if t == "rug":
        B.rbox(f.get("c") or "rug1", x0, y0, 0.0, x1, y1, 0.04, r=0.02, seg=2); return
    if t == "plant": plant(B, f, lv, C); return
    if t == "pendant":
        z = C.ceil_z(cx, cy); zb = z - 2.7
        B.cyl("black", cx, cy, z - 0.07, z, 0.2)
        B.tube("black", [(cx, cy, z - 0.05), (cx, cy, zb + 0.7)], 0.008, 6)
        B.lathe("black", [(0.06, zb + 0.72), (0.1, zb + 0.66), (0.42, zb + 0.3), (0.62, zb + 0.0), (0.6, zb - 0.0), (0.4, zb + 0.28), (0.08, zb + 0.62)], cx, cy, 36, smooth=True)
        B.ball("bulb", cx, cy, zb + 0.22, 0.11, 0.11, 0.13, 14)
        p_ = B.M @ np.array([cx, cy, zb + 0.05, 1.0]); B.lamps.append((p_[0], p_[1], p_[2], 14.0, 0.12)); return     # (through B.M: a stacked level is built shifted up or down)
    if t == "table" and f.get("round"):
        hh = f.get("h", 2.45)
        cx, cy = PM.round_table(B, x0, y0, x1, y1, hh)
        small_plant(B, cx, cy, hh, rs, 0.9); return
    if t == "table":
        hh = f.get("h", 2.45)
        if hh < 2:        # coffee table
            PM.coffee_table(B, x0, y0, x1, y1, hh, rs); return
        PM.slab_table(B, x0, y0, x1, y1, hh)
        if f.get("dining"):   # a vase with branches
            B.lathe("pot", [(0.001, hh), (0.16, hh), (0.24, hh + 0.3), (0.2, hh + 0.62), (0.1, hh + 0.75), (0.12, hh + 0.82), (0.08, hh + 0.82), (0.06, hh + 0.74), (0.001, hh + 0.1)], cx, cy, 28, smooth=True)
            for k in range(5):
                a = rs.rand() * 6.28; e = np.array([cx + math.cos(a) * 0.55, cy + math.sin(a) * 0.55, hh + 1.9 + rs.rand() * 0.5])
                B.tube("stem", [(cx, cy, hh + 0.6), ((cx + e[0]) / 2, (cy + e[1]) / 2, hh + 1.4), tuple(e)], 0.012, 5)
                leaves(B, e[0], e[1], e[2] - 0.5, 0.12, 0.5, 9, rs, small=True)
        return
    if t == "art":
        M, w, d = orient(b, f.get("face") or "y-")
        z0, z1 = f["z0"], f["z1"]
        B.push(M)
        fw = 0.07
        B.rbox("black", 0, -0.07, z0, fw, 0.05, z1, r=0.006); B.rbox("black", w - fw, -0.07, z0, w, 0.05, z1, r=0.006)
        B.rbox("black", fw, -0.07, z0, w - fw, 0.05, z0 + fw, r=0.006, flat="x- x+"); B.rbox("black", fw, -0.07, z1 - fw, w - fw, 0.05, z1, r=0.006, flat="x- x+")
        B.rbox("whitesat", fw - 0.01, -0.04, z0 + fw - 0.01, w - fw + 0.01, 0.05, z1 - fw + 0.01, r=0.002)
        m = 0.26
        B.rbox("art%d" % (int(f.get("c", 0)) % 3), fw + m, -0.047, z0 + fw + m, w - fw - m, 0.05, z1 - fw - m, r=0.002, grain=(0, 2, 1))
        B.pop(); return
    M, w, d = orient(b, f.get("face") or "y-")
    B.push(M)
    if t == "sofa": PM.sofa(B, w, d)
    elif t == "chair":
        if f.get("arm"): PM.lounge(B, w, d)
        else: PM.chair(B, w, d)
    elif t == "tv":
        PM.console(B, w, d)
        tw = min(2.05, w / 2 - 0.1)
        B.rbox("screen", w / 2 - tw, d - 0.4, 2.1, w / 2 + tw, d - 0.32, 2.1 + tw * 1.14, r=0.012)
        B.rbox("black", w / 2 - tw, d - 0.33, 2.1, w / 2 + tw, d - 0.27, 2.1 + tw * 1.14, r=0.02)
        B.rbox("black", w / 2 - 0.06, d - 0.33, 1.7, w / 2 + 0.06, d - 0.27, 2.12, r=0.01)
        B.rbox("black", w / 2 - 0.6, d - 0.6, 1.7, w / 2 + 0.6, d - 0.08, 1.73, r=0.01)
        books(B, 0.25, 0.2, 0.9, d - 0.2, 1.7, 2, rs)
        B.lathe("pot", [(0.001, 1.7), (0.1, 1.7), (0.17, 2.0), (0.13, 2.35), (0.06, 2.45), (0.08, 2.5), (0.05, 2.5), (0.001, 1.75)], w - 0.45, d / 2, 24, smooth=True)
    elif t in ("dresser", "night"):
        PM.chest(B, w, d, t, rs)
    elif t == "desk":
        PM.desk(B, w, d, rs)
    elif t == "builtin":                                        # painted built-in open shelves wall to wall in a nook, on a base at z0 (390 attic: the stair bulkhead), to z1
        z0, z1, th = f.get("z0", 0.0), f.get("z1", 6.5), 0.06; n = 4
        B.rbox("trim", 0, 0.02, z0, w, d, z0 + 0.3, r=0.006)                                           # plinth / bottom shelf
        B.rbox("trim", 0, 0.0, z0, th, d, z1, r=0.006); B.rbox("trim", w - th, 0.0, z0, w, d, z1, r=0.006)   # end panels against the nook's side walls
        B.rbox("trim", th, 0.0, z1 - 0.12, w - th, d, z1, r=0.006)                                      # top with a face frame
        for k in range(1, n):
            zz = z0 + 0.3 + k * (z1 - 0.12 - z0 - 0.3) / n
            B.rbox("trim", th, 0.0, zz - th / 2, w - th, d - 0.02, zz + th / 2, r=0.005)
            xx = th + 0.1
            while xx < w - th - 0.45 and k < n:                                                           # a few books and boxes, not full
                run = 0.25 + rs.rand() * 0.45
                if xx + run > w - th - 0.1: break
                if rs.rand() > 0.35:
                    nb = max(2, int(run / 0.08))
                    for j in range(nb): B.rbox("book", xx + j * run / nb, 0.12, zz + th / 2, xx + (j + 0.88) * run / nb, d - 0.1, zz + th / 2 + 0.62 + 0.15 * rs.rand(), r=0.004, rnd=rs.rand())
                xx += run + 0.2 + rs.rand() * 0.5
    elif t == "shelf":
        ns, pitch, ph = (5, 1.2, 5.35) if lv.get("exposed") else (5, 1.5, 6.5)     # open joists: kept under the ducts hung below them (6'-11")
        for s in range(ns): B.rbox("metal", 0, 0, 0.4 + s * pitch, w, d, 0.46 + s * pitch, r=0.006)
        for (u, v) in ((0, 0), (w - 0.09, 0), (0, d - 0.09), (w - 0.09, d - 0.09)): B.rbox("metal", u, v, 0, u + 0.09, v + 0.09, ph, r=0.008)
        for s in range(ns):
            xx = 0.2
            while xx < w - 0.9:
                bw = 0.8 + rs.rand() * 0.9; bh = 0.6 + rs.rand() * 0.6
                if xx + bw > w - 0.15: break
                B.rbox("cardboard" if rs.rand() > 0.35 else "whitesat", xx, 0.08, 0.46 + s * pitch, xx + bw, d - 0.08, 0.46 + s * pitch + min(bh, pitch - 0.2), r=0.015, rnd=rs.rand())
                xx += bw + 0.15 + rs.rand() * 0.6
    elif t == "bookcase":                                       # tall open white-oak bookcase: sides, back, six shelves, books and a few objects
        H = 6.2; th = 0.05
        B.rbox("woodl", 0, 0, 0, th, d, H, r=0.006); B.rbox("woodl", w - th, 0, 0, w, d, H, r=0.006)
        B.rbox("woodl", th, d - 0.03, 0.0, w - th, d, H, r=0.004)
        for k in range(7):
            zz = 0.12 + k * (H - 0.17) / 6
            B.rbox("woodl", th, 0.0, zz, w - th, d - 0.03, zz + th, r=0.005)
        for k in range(6):
            zb = 0.12 + k * (H - 0.17) / 6 + th; xx = th + 0.08
            while xx < w - th - 0.4:
                run = 0.25 + rs.rand() * 0.5
                if xx + run > w - th - 0.08: break
                bh = 0.7 + rs.rand() * 0.25
                if rs.rand() > 0.3:
                    n = max(2, int(run / 0.08))
                    for j in range(n): B.rbox("book", xx + j * run / n, 0.1, zb, xx + (j + 0.88) * run / n, d - 0.12, zb + bh * (0.8 + 0.2 * rs.rand()), r=0.004, rnd=rs.rand())
                else:
                    B.rbox("whitesat", xx, 0.12, zb, xx + run * 0.7, d - 0.14, zb + 0.4 + rs.rand() * 0.25, r=0.03)
                xx += run + 0.12 + rs.rand() * 0.3
    elif t == "lamp":                                           # arc-less floor lamp: round weighted base, slim brass stem, linen drum shade
        if not PM.LAMPS: B.pop(); return                        # owner, 21 Dec 2026: no lamps in either house (only the designed lighting)
        cx, cy = w / 2, d / 2
        B.cyl("black", cx, cy, 0.0, 0.05, 0.4 * min(w, d), seg=32)
        B.cyl("brass", cx, cy, 0.05, 4.7, 0.016)
        B.lathe("lamp", [(0.5 * min(w, d), 4.55), (0.5 * min(w, d), 5.25)], cx, cy, 40)
        p = B.M @ np.array([cx, cy, 4.9, 1.0]); B.lamps.append((p[0], p[1], p[2], 9.0, 0.12))
    elif t == "crate":
        hh = f.get("h", 1.5)
        B.rbox("cardboard", 0, 0, 0, w, d, hh, r=0.02)
        B.rbox("cardboard", 0.15, 0.1, hh, w - 0.2, d - 0.15, hh + 0.9, r=0.02)
    B.pop()


# ----------------------------------------------------------------------------------------------- closets
CLOSET_NAMES = ("Closet", "Wardrobe")
CLOTHES = ("fabsand", "fabstone", "fabchar", "boucle", "linen", "fab3", "fab4", "duvet")


def closets(B, lv, C):
    """Shelf and rod in every bedroom closet and wardrobe (owner, 6 Dec 2026): a 12 in. deep shelf round the walls the door is not in at 6'-1", a
    chrome rod 12 in. off the back wall at 5'-6", and clothes on hangers over part of its length."""
    for ri, r in enumerate(lv["rooms"]):
        if not r["name"].startswith(CLOSET_NAMES): continue
        x0, y0, x1, y1 = r["rect"]
        if x1 - x0 < 1.3 or y1 - y0 < 1.3: continue
        side_of = {"x-": False, "x+": False, "y-": False, "y+": False}
        for o in lv["doors"]:
            if o["axis"] == "v":
                if o["a1"] > y0 + 0.2 and o["a0"] < y1 - 0.2:
                    if abs(o["w"] - x0) < 0.6: side_of["x-"] = True
                    if abs(o["w"] - x1) < 0.6: side_of["x+"] = True
            else:
                if o["a1"] > x0 + 0.2 and o["a0"] < x1 - 0.2:
                    if abs(o["w"] - y0) < 0.6: side_of["y-"] = True
                    if abs(o["w"] - y1) < 0.6: side_of["y+"] = True
        open_sides = [k for k, v in side_of.items() if v]
        if not open_sides: continue
        OPPS = {"x-": "x+", "x+": "x-", "y-": "y+", "y+": "y-"}
        back = OPPS[open_sides[0]]
        rs = np.random.RandomState(int(x0 * 7 + y0 * 13))
        B.tag = "closet%d" % ri
        zc = C.ceil_z((x0 + x1) / 2, (y0 + y1) / 2)
        zs = min(6.1, zc - 0.5)
        if zs < 5.4: continue                                                       # a knee-wall closet: no room for a shelf over a rod
        dep = 1.0
        mx = lambda a, b, c_, d_: (a, c_, b, d_)
        walls_ = [k for k in ("x-", "x+", "y-", "y+") if k not in open_sides]
        for k in walls_:                                                            # shelf along each wall without a door
            if k == "x-": B.rbox("white", x0, y0, zs, x0 + dep, y1, zs + 0.06, r=0.004)
            if k == "x+": B.rbox("white", x1 - dep, y0, zs, x1, y1, zs + 0.06, r=0.004)
            if k == "y-": B.rbox("white", x0, y0, zs, x1, y0 + dep, zs + 0.06, r=0.004)
            if k == "y+": B.rbox("white", x0, y1 - dep, zs, x1, y1, zs + 0.06, r=0.004)
        zr = zs - 0.55
        ax = "y" if back in ("x-", "x+") else "x"                                   # the rod runs along the back wall
        lo, hi = (y0, y1) if ax == "y" else (x0, x1)
        lo += 0.06; hi -= 0.06
        off = 1.0 if back in ("x-", "y-") else -1.0
        pc = ((x0 if back == "x-" else x1) + off * (1.0 if back == "x-" else -1.0) * -0.0)
        ext = (x1 - x0) if ax == "y" else (y1 - y0)
        po = min(1.0, ext / 2)
        if back == "x-": pc = x0 + po
        if back == "x+": pc = x1 - po
        if back == "y-": pc = y0 + po
        if back == "y+": pc = y1 - po
        if ax == "y": B.tube("chrome", [(pc, lo, zr), (pc, hi, zr)], 0.022, 10)
        else: B.tube("chrome", [(lo, pc, zr), (hi, pc, zr)], 0.022, 10)
        for e_ in (lo, hi):                                                         # brackets at the ends
            if ax == "y": B.rbox("chrome", pc - 0.03, e_ - 0.015, zr - 0.04, pc + 0.03, e_ + 0.015, zr + 0.04 + 0.5 * 0, r=0.004)
            else: B.rbox("chrome", e_ - 0.015, pc - 0.03, zr - 0.04, e_ + 0.015, pc + 0.03, zr + 0.04, r=0.004)
        t = lo + 0.15; end = lo + (hi - lo) * 0.7                                  # clothes over the first ~70 %, the rest of the rod empty
        while t < end:
            gw = 0.075 + rs.rand() * 0.06; hh = 1.1 + rs.rand() * 1.3; ww = min(1.1 + rs.rand() * 0.35, ext - 0.3)
            mat = CLOTHES[rs.randint(0, len(CLOTHES))]
            zt = zr - 0.07; zb = max(zt - hh, 1.6)
            if ax == "y": B.rbox(mat, pc - ww / 2, t, zb, pc + ww / 2, t + gw, zt, r=0.02, rnd=rs.rand())
            else: B.rbox(mat, t, pc - ww / 2, zb, t + gw, pc + ww / 2, zt, r=0.02, rnd=rs.rand())
            if ax == "y": B.tube("chrome", [(pc, t + gw / 2, zr + 0.01), (pc, t + gw / 2, zt + 0.0)], 0.006, 5)
            else: B.tube("chrome", [(t + gw / 2, pc, zr + 0.01), (t + gw / 2, pc, zt + 0.0)], 0.006, 5)
            t += gw + 0.012 + (0.0 if rs.rand() > 0.15 else 0.12)


def build_furniture(B, lv, C):
    closets(B, lv, C)
    for i, f in enumerate(lv["furn"]):
        B.tag = "furn%d_%s" % (i, f["t"])
        furn_item(B, lv, C, f)
