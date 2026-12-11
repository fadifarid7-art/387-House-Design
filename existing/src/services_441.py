"""441's basement services, baked into the tour data (level B, key 'svc') at export time.

The basement ceiling stays open (owner, 6 Dec 2026; confirmed on site 11 Dec 2026: the first floor's joists are exposed), so every duct, pipe and
cable is seen from below. The renderer's Python (the Mac's venv_bpy: bpy, numpy, pillow, shapely) has no matplotlib, so it cannot import the
trade models (b441_mr / b441_pr / b441_ed): this module turns them into plain polylines here, and pano_exposed only draws them.

  ducts   b441_mr.bands() layers 'B' (hung under the joists, 1/4 in. clear) and 'Bj' (runs up in one joist bay): round galvanized branches and
          exhausts with long-radius elbows, hanger straps every 4 ft, a boot up through the subfloor at each first-floor register.
          The trunk and plenum stay drawn by pano_exposed itself (unchanged).
  pipes   b441_pr.PIPES zones 'bj' (in the joists, bored) and 'bu' (hung under them).
  cables  NM-B from panel SP-B to the tour's devices and lights (devices_441.json / the level's cans), grouped like the E set's circuits:
          along a joist's side (stapled, 4 in. up) and across the joists through bored holes (NEC 334.15(C), 300.4(A)(1)); into each wall at its
          top plate; up into a 2x blocking at each light that is out in a bay.

The trade sets still draw the old basement (task #60). Where an old route now clashes with the approved layout the tour moves it (ROUTE_441B,
listed in tour/QC_PRE_RENDER.md as coordination items for #60). clashes() reports what is still in the way; the exporter prints it.
"""
import math

import numpy as np

JOIST_D = 9.25 / 12
JW = 1.5 / 12
GAP = 0.02                                  # a hung duct's top under the joists (never coplanar)
CABLE_R = {"14": 0.42 / 24, "12": 0.48 / 24, "6": 0.80 / 24}
CABLE_MAT = {"14": "white", "12": "yellow", "6": "black"}
# Heights over the joists' bottom (ft). Every hole meets IRC R502.8.1 on the assumed 2x10 (9-1/4 in.): 2 in. or more from the top, the bottom
# and any other hole, no bigger than 1/3 of the depth; NM-B 1-1/4 in. or more from the edge (NEC 300.4(A)(1)). holes() checks each one.
CABLE_Z0, CABLE_ZB = 0.36, 0.08             # the cables' band, 4.3 to 5.3 in. (each circuit its own height in it: never two in one place)
Z_BORE = {"G": 0.24, "CW": 0.24, "HW": 0.52}   # pipes across the joists: gas and cold 2.9 in. up, hot 6.2 in. up (a hot over a cold in one lane: 2.4 in.
                                                # between their holes); 1 to 1-1/2 in. holes
Z_BAY = {"G": 0.12, "CW": 0.64, "HW": 0.64}     # pipes along a bay (no holes): gas under the cables' band, water over it
HOLE_EDGE, HOLE_GAP = 2.0 / 12, 2.0 / 12    # R502.8.1
PEX_OD = {"1-1/4": 1.375, "1": 1.125, "3/4": 0.875, "1/2": 0.625}                     # the P set's water is PEX-A
STEEL_OD = {"1-1/4": 1.66, "1": 1.32, "3/4": 1.05, "1/2": 0.84, "2": 2.375, "3": 3.5, "1-1/2": 1.9, "4": 4.5}

# Tour moves of the trade routes (approved basement layout), each a #60 coordination item
DROP_441B = {"DV-1B", "DH-1 discharge", "trunk 1", "plenum 1"}            # ventless W/D now; DH-1 draws its own duct; trunk / plenum: pano_exposed
ROUTE_441B = {
    "A1-BA1": [(13.2, 18.28), (13.2, 16.75), (9.5, 16.75), (9.5, 16.1), (4.4, 16.1), (4.4, 19.3)],     # off the kitchen lights' row (y 16.78, x 8.85
                                                                                                     # and west): over the wall cabinets' fronts there
    "A1-LIV": [(14.0, 18.283), (14.0, 16.07), (10.15, 16.07), (10.15, 15.45), (9.74, 15.45), (9.74, 15.15)],   # beside A1-BA1, never in it
    "A1-KIT": [(18.75, 18.28), (18.75, 15.15), (20.61, 15.15)],            # east of DH-1 and its discharge (x 17.25 to 18.25)
}

# Pipe moves (each a #60 coordination item): the water mains cross the joists in two lanes between the register boots on the north wall
# (y 15.15) and DH-1's bay (y 16.08 on), hot over cold; the gas crosses south of DH-1 and its duct (y 18.73) and clear of EF-1D's housing;
# the 2 in. condensate hangs under the joists, sloped 1/8 in. per ft.
WATER_Y = {"CW": {15.85: 15.55, 16.15: 15.85, 15.32: 15.85}, "HW": {16.75: 15.55, 16.45: 15.85}}
WATER_Y_125 = {16.15: 16.2}                 # the 1-1/4 in. main (east of x 20.45): its own lane
GAS_441B = {8.2: [(8.2, 29.62), (8.2, 18.9), (21.8, 18.9), (21.8, 17.3)],         # riser moved 3-1/2 in. west, off the second line's
            8.62: [(8.62, 29.62), (8.62, 19.25), (22.17, 19.25), (22.17, 17.7)]}
CD_441B = [(22.11, 17.5), (22.11, 16.85), (29.85, 16.85), (29.85, 15.25)]          # hung: under EF-1C's run (y 17.28), north of it


def tour_pipe(p):
    """A P-model pipe as the tour draws it: (2D path, 'bored' | 'hung', od ft)."""
    sz = str(p["size"]); pts = [tuple(q) for q in p["pts"]]
    if p["sy"] in ("CW", "HW"):
        m = WATER_Y_125 if sz == "1-1/4" else WATER_Y[p["sy"]]
        pts = [(x, next((v for k, v in m.items() if abs(y - k) < 0.011), y)) for x, y in pts]
        od = PEX_OD.get(sz, 0.875) / 12
    else:
        od = STEEL_OD.get(sz, 0.84) / 12
    if p["sy"] == "G": pts = GAS_441B.get(round(pts[0][0], 2), pts)
    if p["sy"] == "CD": return CD_441B, "hung", od
    out = [pts[0]]
    for q in pts[1:]:
        if math.dist(q, out[-1]) < 1e-6: continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            if abs((b[0] - a[0]) * (q[1] - b[1]) - (b[1] - a[1]) * (q[0] - b[0])) < 1e-9: out[-1] = q; continue
        out.append(q)
    return out, ("hung" if p["zone"] == "bu" else "bored"), od


def fillet(pts, rad, n=6):
    """Round the corners of a 2D or 3D polyline (long-radius elbows)."""
    P = [np.asarray(p, float) for p in pts]
    if len(P) < 3 or rad <= 0: return [tuple(p) for p in P]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        u = a - b; v = c - b; lu = np.linalg.norm(u); lv = np.linalg.norm(v)
        if lu < 1e-6 or lv < 1e-6: continue
        u /= lu; v /= lv
        ang = math.acos(max(-1.0, min(1.0, float(u @ v))))
        if ang > math.pi - 1e-3: out.append(b); continue
        t = min(rad / math.tan(ang / 2), lu * 0.45, lv * 0.45)
        p0 = b + u * t; p1 = b + v * t
        for k in range(n + 1):                                         # quadratic Bezier through the corner: smooth enough for an elbow
            s = k / n
            out.append((1 - s) ** 2 * p0 + 2 * (1 - s) * s * b + s ** 2 * p1)
    out.append(P[-1])
    return [tuple(round(float(x), 4) for x in p) for p in out]


def joists(x0, x1):
    import pano_exposed as PX
    return PX.joist_xs(x0, x1)


def build(lv, devices):
    import b441_mr as mr
    import b441_pr as pr
    h = lv["h"]; top = h + JOIST_D
    fl = lv["floor"][0]; X0 = min(p[0] for p in fl); X1 = max(p[0] for p in fl)
    JX = joists(X0, X1)
    svc = dict(ducts=[], pipes=[], cables=[], blocks=[])
    obst = []                                                         # 3D boxes the cables keep clear of: (x0, y0, z0, x1, y1, z1)

    # ---- ducts
    L = mr.bands()
    bay = {}
    for it in L["Bj"]:
        if it["kind"] == "bayrun": bay[it["obj"]] = [tuple(p) for p in it["path"]]
    for it in L["B"]:
        if it["tag"] in DROP_441B or it["kind"] not in ("supply", "exhaust"): continue
        d = it["w"]; r = d / 2; zc = h - GAP - r
        path = ROUTE_441B.get(it["tag"], [tuple(p) for p in it["path"]])
        pts = [(x, y, zc) for x, y in path]
        tag = it["tag"]; ends_up = False
        if it["kind"] == "exhaust":                                    # out of the fan's housing in the bay above its grille
            pts = [(path[0][0], path[0][1], h + 0.25)] + pts
        if tag in bay:                                                 # up into its joist bay, along it, up into the boot
            zb = top - 0.02 - r; bp = bay[tag]
            pts += [(bp[0][0], bp[0][1], zb)] + [(x, y, zb) for x, y in bp[1:]] + [(bp[-1][0], bp[-1][1], top + 0.05)]
            xs = [p[0] for p in bp]; ys = [p[1] for p in bp]
            obst.append((min(xs) - r - 0.03, min(ys) - r - 0.03, h, max(xs) + r + 0.03, max(ys) + r + 0.03, top))
        elif it["kind"] == "supply" and tag.startswith("A1-"):         # a first-floor register: up through the subfloor (boot or stack)
            pts.append((path[-1][0], path[-1][1], top + 0.05)); ends_up = True
            obst.append((path[-1][0] - r - 0.03, path[-1][1] - r - 0.03, h, path[-1][0] + r + 0.03, path[-1][1] + r + 0.03, top))
        if it["kind"] == "exhaust":
            obst.append((path[0][0] - 0.45, path[0][1] - 0.45, h, path[0][0] + 0.45, path[0][1] + 0.45, top))   # the fan's housing in its bay
        svc["ducts"].append(dict(tag=tag, d=round(d, 4), pts=fillet(pts, max(d, 0.45)), plan=[list(p) for p in path], ends_up=ends_up,
                                 hung=[round(h - GAP - d, 3), round(h - GAP, 3)]))
    # the plenum and the trunk's take-offs rise through the bay (pano_exposed draws them): keep the cables off
    px0, py0, px1, py1 = mr.PLEN1
    obst.append((px0 - 0.05, py0 - 0.05, h, px1 + 0.05, py1 + 0.05, top))

    # ---- pipes
    for p in pr.PIPES:
        if p["lvl"] != "B" or p["zone"] not in ("bj", "bu") or len(p["pts"]) < 2: continue
        path, how, od = tour_pipe(p)
        if how == "hung":                                              # under the joists on clevis hangers, sloped to its end
            fall = (0.125 if p["sy"] == "CD" else 0.25) / 12
            z = h - 0.03 - od / 2; P3 = []
            if p["sy"] == "CD": P3.append((path[0][0], path[0][1], top + 0.05))                 # down from the furnace closet above
            run = 0.0
            for i, (a, b) in enumerate(path):
                if i: run += math.dist(path[i - 1], (a, b))
                P3.append((a, b, z - fall * run))
        else:                                                          # across the joists in bored holes, along a bay over or under the cables
            k = p["sy"]
            zs = [h + (Z_BORE[k] if abs(b[0] - a[0]) > abs(b[1] - a[1]) else Z_BAY[k]) for a, b in zip(path, path[1:])]
            P3 = [(path[0][0], path[0][1], zs[0])]
            for i in range(1, len(path)):
                P3.append((path[i][0], path[i][1], zs[i - 1]))
                if i < len(zs) and abs(zs[i] - zs[i - 1]) > 1e-6: P3.append((path[i][0], path[i][1], zs[i]))
        svc["pipes"].append(dict(sy=p["sy"], od=round(od, 4), hung=how == "hung", plan=[list(q) for q in path],
                                 pts=[tuple(round(float(v), 4) for v in q) for q in fillet(P3, 1.5 * od, 4)]))

    # ---- DH-1 (hung in its bay, its discharge duct to the trunk) and the trunk under the joists: from the level's fixtures
    for f in lv["fx"]:
        if f["t"] == "dh":
            x0, y0, x1, y1 = f["box"]
            obst.append((x0 - 0.1, y0 - 0.1, h - 0.4, x1 + 0.1, 18.7, top))

    # ---- cables
    cans = [c for c in lv["cans"]]
    room_of = lambda d: d.get("room", "")
    groups = {}
    def grp(key, wire, pts):
        groups.setdefault(key, dict(wire=wire, pts=[]))["pts"] += pts
    for c in cans:
        rm = room_at(lv, c[0], c[1])
        key = "LT-bed" if rm in ("Bedroom", "Bath") else ("LT-sto" if rm == "Storage" else "LT-liv")
        grp(key, "14", [("can" if (len(c) < 3 or c[2] != "FL") else "ceil", c[0], c[1])])
    for d in devices:
        k = d["k"]; x, y = d["p"]; nx, ny = d["n"]; rm = room_of(d)
        if k in ("S", "SD", "FAN"):
            key = "LT-bed" if rm in ("Bedroom", "Bath") else ("LT-sto" if rm == "Storage" else "LT-liv")
            if k == "S": grp(key, "14", [("wall", x - nx * 0.2, y - ny * 0.2, x + nx * 0.3, y + ny * 0.3)])
            elif k == "FAN": pass                                     # the combo / fan in the bath: its light is a can; EF-1D sits on the kitchen's
            else: grp(key, "14", [("sd", x, y)])                     # smoke / CO alarm: on a blocking like a light
        elif k in ("R", "G"):
            if not room_at(lv, x + nx * 0.3, y + ny * 0.3) or room_at(lv, x - nx * 0.15, y - ny * 0.15): continue   # off a wall (the E set's old basement): not drawn
            key = "R-" + rm
            if k == "G": key = f"CT-{x:.1f}"
            if rm == "Living / kitchen" and abs(y - 14.78) < 0.05 and k == "R": key = f"K-{x:.1f}"   # range, refrigerator: their own
            wire = "6" if (key.startswith("K-") and abs(x - 7.8) < 0.3) else "12"
            if rm == "Storage" and abs(x - 19.9) < 0.1: continue
            if rm == "W/D closet": continue                            # the old W/D closet's two receptacles (E set's old basement): behind the tub now      # DH-1's plug is on P-1 (first floor): it comes down from above, not from SP-B
            grp(key, wire, [("wall", x - nx * 0.2, y - ny * 0.2, x + nx * 0.3, y + ny * 0.3)])
    panel = next((f for f in lv["fx"] if f["t"] == "panel"), None)
    pnl = ((panel["box"][0] + panel["box"][2]) / 2, panel["box"][1] + 0.2) if panel else (5.6, 29.7)

    def side_x(x):
        j = min(JX, key=lambda q: abs(q - x)); s = 1 if x >= j else -1
        return j + s * (JW / 2 + 0.036)                              # stapled to its side: the 6 AWG's 0.8 in. clears the joist too

    def clear(seg, rr, ends):
        (a, b) = seg; a = np.array(a); b = np.array(b); n = max(2, int(np.linalg.norm(b - a) / 0.05))
        for s in np.linspace(0, 1, n):
            p = a + (b - a) * s
            if any(math.dist(p[:2], e) < 0.5 for e in ends): continue        # its own fixture's housing or box
            for o in obst:
                if o[0] - rr <= p[0] <= o[3] + rr and o[1] - rr <= p[1] <= o[4] + rr and o[2] - rr <= p[2] <= o[5] + rr: return False
        return True

    def route(A, B, z, rr):
        """A, B: (kind, x, y[, ax, ay]). Up from A (a wall's top plate, or a box), out over the room (ax, ay), along a joist side, across
        through bored holes, and down into B the same way."""
        A, B = off_joist(A, rr), off_joist(B, rr)
        za = h + (0.0 if A[0] == "wall" else 0.13); zb = h + (0.0 if B[0] == "wall" else 0.13)
        a = A[3:5] if len(A) > 3 else A[1:3]; b = B[3:5] if len(B) > 3 else B[1:3]
        head = [(A[1], A[2], za), (A[1], A[2], z), (a[0], a[1], z)]; tail = [(b[0], b[1], z), (B[1], B[2], z), (B[1], B[2], zb)]
        cands = []
        for xs in (side_x(a[0]), side_x(b[0])):
            cands.append(head + [(xs, a[1], z), (xs, b[1], z)] + tail)
        for yc in (b[1], a[1], 29.3, 28.95, 19.95, 14.95, 24.6):      # 28.95: past the bay runs' boots, 4 in. off the 29.3 lane's holes; 19.95: over the bath's wall
            xa, xb = side_x(a[0]), side_x(b[0])
            cands.append(head + [(xa, a[1], z), (xa, yc, z), (xb, yc, z), (xb, b[1], z)] + tail)
        for c in cands:
            c = [p for i, p in enumerate(c) if i == 0 or np.linalg.norm(np.subtract(p, c[i - 1])) > 1e-4]
            if all(clear((c[i], c[i + 1]), rr, (A[1:3], B[1:3])) for i in range(1, len(c) - 2)): return c, True
        return cands[0], False

    def off_joist(E, rr):
        """A cable's drop never inside a joist: beside it."""
        c = JW / 2 + rr + 0.01
        def mv(x):
            j = min(JX, key=lambda q: abs(q - x))
            return x if abs(x - j) >= c else j + (c if x >= j else -c)
        return (E[0], mv(E[1]), E[2]) + ((mv(E[3]), E[4]) if len(E) > 3 else ())

    def slide(E, t):
        """A wall end moved t ft along its wall (the cable enters the top plate beside the box and runs down inside the wall)."""
        if E[0] != "wall" or len(E) < 5: return E
        nx, ny = E[3] - E[1], E[4] - E[2]; L_ = math.hypot(nx, ny) or 1.0; tx, ty = -ny / L_, nx / L_
        return (E[0], E[1] + tx * t, E[2] + ty * t, E[3] + tx * t, E[4] + ty * t)

    def route_any(A, B, z, rr):
        best = None
        for ta in (0.0, 0.45, -0.45):
            for tb in (0.0, 0.45, -0.45):
                c, ok = route(slide(A, ta), slide(B, tb), z, rr)
                if ok: return c, True
                best = best or c
        return best, False

    bad = []
    for gi, (key, g) in enumerate(sorted(groups.items())):
        pts = g["pts"]; z = h + CABLE_Z0 + CABLE_ZB * ((gi * 0.6180339887) % 1.0); rr = CABLE_R[g["wire"]]
        P = [(p[1], p[2]) for p in pts]
        edges = mst(P)
        here = min(range(len(P)), key=lambda i: math.dist(P[i], pnl))
        hr_end = ("wall", pnl[0] + (gi % 8 - 3.5) * 0.06, pnl[1], pnl[0] + (gi % 8 - 3.5) * 0.06, pnl[1] - 0.35)
        segs = [(pts[i], pts[j]) for i, j in edges] + [(pts[here], hr_end)]
        for A, B in segs:
            c, ok = route_any(A, B, z, rr)
            if not ok: bad.append(f"{key}: no clear way from {A[1]:.2f},{A[2]:.2f} to {B[1]:.2f},{B[2]:.2f}")
            svc["cables"].append(dict(c=key, wire=g["wire"], pts=[tuple(round(float(v), 4) for v in p) for p in c]))
        for p in pts:                                                  # a light out in a bay: on a flat 2x blocking between the joists
            if p[0] not in ("can", "sd"): continue
            js = sorted(JX, key=lambda q: abs(q - p[1]))[:2]
            if abs(js[0] - p[1]) < 0.3: continue
            a, b = sorted(js)
            svc["blocks"].append([round(a + JW / 2 + 0.003, 4), round(p[2] - 0.23, 4), round(h + 0.003, 4), round(b - JW / 2 - 0.003, 4), round(p[2] + 0.23, 4), round(h + 0.128, 4)])
    svc["notes"] = bad
    return svc


def room_at(lv, x, y):
    for r in lv["rooms"]:
        x0, y0, x1, y1 = r["rect"]
        if x0 <= x <= x1 and y0 <= y <= y1: return r["name"]
    return ""


def mst(pts):
    if len(pts) < 2: return []
    inn = {0}; out = []
    while len(inn) < len(pts):
        best = min(((abs(pts[i][0] - pts[j][0]) + abs(pts[i][1] - pts[j][1]), i, j) for i in inn for j in range(len(pts)) if j not in inn))
        out.append((best[1], best[2])); inn.add(best[2])
    return out


def clashes(lv, svc):
    """What a hung duct or pipe hits: the lights, DH-1, the tall furniture and fixtures, a door's head. Plan boxes plus a height."""
    h = lv["h"]; out = []
    things = []
    for c in lv["cans"]:
        things.append((f"light {c[0]},{c[1]}", (c[0] - 0.31, c[1] - 0.31, c[0] + 0.31, c[1] + 0.31), h - 0.08))
    for f in lv["fx"]:
        b = f["box"]
        if f["t"] == "dh": things.append(("DH-1 and its duct", (b[0], b[1], b[2], 18.7), h - 0.4))
        if f["t"] == "ref": things.append(("refrigerator", tuple(b), 5.6))
    for f in lv["furn"]:
        if f["t"] == "shelf": things.append((f"shelving {f['box']}", tuple(f["box"]), 6.3))
    for o in lv["doors"]:
        w = o["w"]; a0, a1 = o["a0"], o["a1"]
        bx = (w - 0.4, a0, w + 0.4, a1) if o["axis"] == "v" else (a0, w - 0.4, a1, w + 0.4)
        things.append((f"door head {o['axis']} {w} {a0}-{a1}", bx, 6.96))
    hung = [dict(tag=d["tag"], lo=d["hung"][0], r=d["d"] / 2, plan=d["plan"], own=d["plan"][0] if d["tag"].startswith("EF-") else None) for d in svc["ducts"]]
    hung += [dict(tag=f"{p['sy']} pipe", lo=min(q[2] for q in p["pts"]) - p["od"] / 2, r=p["od"] / 2, plan=p["plan"], own=None)
             for p in svc["pipes"] if p.get("hung")]
    for d in hung:
        lo = d["lo"]; r = d["r"]
        P = d["plan"]; own = d["own"]
        for i in range(len(P) - 1):
            (x0, y0), (x1, y1) = P[i], P[i + 1]
            for name, bx, ztop in things:
                if ztop < lo: continue
                if own and bx[0] <= own[0] <= bx[2] and bx[1] <= own[1] <= bx[3]: continue        # an exhaust fan's own light (the combo)
                if min(x0, x1) - r < bx[2] and max(x0, x1) + r > bx[0] and min(y0, y1) - r < bx[3] and max(y0, y1) + r > bx[1]:
                    out.append(f"{d['tag']} over {name}")
    return sorted(set(out)) + touches(lv, svc) + holes(lv, svc)


def _samples(pts, step=0.04):
    P = np.asarray(pts, float); out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(np.linalg.norm(b - a) / step))
        out += [a + (b - a) * (k / n) for k in range(1, n + 1)]
    return np.array(out)


def touches(lv, svc):
    """Solid clashes between the services, DH-1, the fans' housings and the joists: two tubes closer than their radii, a pipe in a joist."""
    h = lv["h"]; top = h + JOIST_D; out = []
    fl = lv["floor"][0]; JX = joists(min(p[0] for p in fl), max(p[0] for p in fl))
    T = [(f"duct {d['tag']}", "duct", d["d"] / 2, _samples(d["pts"])) for d in svc["ducts"]]
    T += [(f"{p['sy']} {p['plan'][0]}", p["sy"], p["od"] / 2, _samples(p["pts"])) for p in svc["pipes"]]
    T += [(f"cable {c['c']}", "cable", CABLE_R[c["wire"]], _samples(c["pts"])) for c in svc["cables"]]
    boxes = []
    for f in lv["fx"]:
        if f["t"] == "dh":
            x0, y0, x1, y1 = f["box"]
            boxes.append(("DH-1", (x0, y0, h - 0.27, x1, y1, top)))
            cx = (x0 + x1) / 2; zc = top - 0.04 - 0.5; yd = 18.95 - 8 / 12 + 0.35                       # pano_equipment.dehumidifier's duct
            T.append(("DH-1's duct", "duct", 0.25, _samples([(cx, y1 + 0.3, zc), (cx, yd - 0.25, zc), (cx, yd, zc - 0.25), (cx, yd, h - 0.01)])))
    for d in svc["ducts"]:
        if d["tag"].startswith("EF-"):
            x, y = d["plan"][0]; boxes.append((f"{d['tag']}'s housing", (x - 0.35, y - 0.35, h, x + 0.35, y + 0.35, h + 0.6)))
    for i, (na, ka, ra, A) in enumerate(T):
        if ka != "duct":                                              # in a joist: a run along a bay that rubs one
            inz = (A[:, 2] > h + 0.01) & (A[:, 2] < top - 0.01)
            for jx in JX:
                m = inz & (np.abs(A[:, 0] - jx) < JW / 2 + ra - 0.002) & ~_crossing(A, jx)
                if m.any(): out.append(f"{na} rubs the joist at x {jx:.2f}, {np.round(A[m][0], 2).tolist()}"); break
        ends = A[[0, -1], :2]
        for nb, bx in boxes:
            if ka == "duct" and nb.startswith(na[5:]): continue
            near = (np.linalg.norm(A[:, None, :2] - ends[None], axis=2).min(1) < 0.5) if ka == "cable" else np.zeros(len(A), bool)
            m = ~near & (A[:, 0] > bx[0] - ra) & (A[:, 0] < bx[3] + ra) & (A[:, 1] > bx[1] - ra) & (A[:, 1] < bx[4] + ra) & (A[:, 2] > bx[2] - ra) & (A[:, 2] < bx[5] + ra)
            if m.any(): out.append(f"{na} hits {nb} at {np.round(A[m][0], 2).tolist()}")
        for j in range(i + 1, len(T)):
            nb, kb, rb, Bp = T[j]
            if ka == kb == "cable": continue
            lo = np.maximum(A.min(0), Bp.min(0)) - ra - rb; hi = np.minimum(A.max(0), Bp.max(0)) + ra + rb
            if np.any(lo > hi): continue
            a = A[np.all((A >= lo) & (A <= hi), axis=1)]; b = Bp[np.all((Bp >= lo) & (Bp <= hi), axis=1)]
            if not len(a) or not len(b): continue
            dd = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
            k = np.unravel_index(np.argmin(dd), dd.shape)
            if dd[k] >= ra + rb - 0.002: continue
            pa = a[k[0]]
            if "cable" in (ka, kb) and (min(np.linalg.norm(A[[0, -1], :2] - pa[:2], axis=1)) < 0.5 if ka == "cable" else min(np.linalg.norm(Bp[[0, -1], :2] - pa[:2], axis=1)) < 0.5) \
                    and ("EF-" in na + nb):
                continue                                              # a combo fan / light's own feed into its housing
            if ka == kb and ka not in ("duct",) and (min(np.linalg.norm(A[[0, -1]] - pa, axis=1)) < 0.25 or min(np.linalg.norm(Bp[[0, -1]] - pa, axis=1)) < 0.25):
                continue                                              # a tee: a branch starts on its own main
            out.append(f"{na} touches {nb} at {np.round(pa, 2).tolist()}")
    return out


def _crossing(A, jx):
    """Samples on a run that crosses the joist (a bored hole), not one along it."""
    d = np.zeros(len(A), bool)
    for k in range(1, len(A)):
        if (A[k - 1, 0] - jx) * (A[k, 0] - jx) <= 0 and abs(A[k, 0] - A[k - 1, 0]) > 1e-6:
            lo, hi = max(0, k - 3), min(len(A), k + 3); d[lo:hi] = True
    return d


def holes(lv, svc):
    """Every hole through a joist (pipes: their own; cables: one hole per bundle) against IRC R502.8.1 and NEC 300.4(A)(1)."""
    h = lv["h"]; out = []
    fl = lv["floor"][0]; JX = joists(min(p[0] for p in fl), max(p[0] for p in fl))
    runs = [(p["sy"], p["od"], p["pts"]) for p in svc["pipes"] if not p.get("hung")] + [("NM", 2 * CABLE_R[c["wire"]], c["pts"]) for c in svc["cables"]]
    for jx in JX:
        hs = []
        for sy, od, pts in runs:
            for a, b in zip(pts[:-1], pts[1:]):
                if (a[0] - jx) * (b[0] - jx) > 0 or abs(b[0] - a[0]) < 1e-6: continue
                t = (jx - a[0]) / (b[0] - a[0]); y = a[1] + t * (b[1] - a[1]); z = a[2] + t * (b[2] - a[2]) - h
                if 0.0 < z < JOIST_D: hs.append([sy, y, z, od])
        holes_ = []
        for sy, y, z, od in sorted(hs, key=lambda q: (q[0] != "NM", q[1])):
            if sy == "NM":
                g = next((g for g in holes_ if g[0] == "NM" and abs(g[1] - y) < 0.12 and abs(g[2] - z) < 0.12), None)
                if g: g[4].append((y, z, od)); continue
                holes_.append(["NM", y, z, od, [(y, z, od)]]); continue
            holes_.append([sy, y, z, od, [(y, z, od)]])
        H = []
        for sy, _, _, _, m in holes_:
            ys = [q[0] for q in m]; zs = [q[1] for q in m]; o = max(q[2] for q in m)
            dia = max(max(ys) - min(ys), max(zs) - min(zs)) + o + 0.125 / 12
            H.append((sy, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2, dia, len(m)))
        for sy, y, z, dia, n in H:
            tag = f"joist x {jx:.2f}, y {y:.2f}: {sy}{f' x{n}' if n > 1 else ''} hole {dia * 12:.2f} in."
            if dia > JOIST_D / 3 + 1e-4: out.append(f"{tag} over 1/3 of the depth")
            e = min(z - dia / 2, JOIST_D - z - dia / 2)
            if e < HOLE_EDGE - 0.001: out.append(f"{tag} {e * 12:.2f} in. from an edge")
        for i in range(len(H)):
            for j in range(i + 1, len(H)):
                a, b = H[i], H[j]
                g = math.hypot(a[1] - b[1], a[2] - b[2]) - a[3] / 2 - b[3] / 2
                if g < HOLE_GAP - 0.001: out.append(f"joist x {jx:.2f}: {a[0]} hole at y {a[1]:.2f} and {b[0]} hole at y {b[1]:.2f} {max(g, 0) * 12:.2f} in. apart")
    return out


def hole_stats(lv, svc):
    """Counts for the notes: holes per joist, the biggest, the closest to an edge."""
    return None
