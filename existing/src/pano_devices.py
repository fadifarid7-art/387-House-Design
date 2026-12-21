"""Wall and ceiling devices of the panorama tour (outlets, switches, thermostats, smoke detectors, registers, return grilles, bath fans),
placed from ../walk3d/devices_<bid>.json, which export_devices.py writes from the electrical and mechanical sets.

build_devices returns False when a building has no device file; the caller then keeps its own door-side switch and smoke alarms."""
import json, math, os
from shapely.geometry import Point
from shapely.ops import nearest_points
from pano_geom import T, Rz

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "walk3d")
PLATE_Z = dict(R=1.33, DATA=1.33, NET=1.33, T=5.0, DB=6.9)          # ft to the centre (switches: 48 in. to the top, E-001)


def load(bid, li):
    p = os.path.join(DATA, "devices_%s.json" % bid)
    if not os.path.exists(p): return None
    lv = json.load(open(p))["levels"]
    return lv[li] if li < len(lv) else None


def wall_frame(C, p, n, z):
    """Frame on the wall face nearest p at height z: local x along the wall, local -y out into the room (so y > 0 is inside the wall).
    None if there is no wall face there (a soffit or plenum the tour does not model, for example)."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    if not hasattr(C, "_wz"): C._wz = {}
    key = round(z * 2) / 2
    if key not in C._wz:
        ps = [Polygon(q["r"][0], q["r"][1:]).buffer(0) for q in C.lv["pieces"] if q["z0"] <= key + 0.01 and q["z1"] >= key - 0.01]
        ps += [box(*f["box"]) for f in C.lv["fx"] if f["t"] == "chase"]
        C._wz[key] = unary_union(ps)
    W = C._wz[key]
    if W.is_empty: return None
    q = nearest_points(W.boundary, Point(*p))[0]
    if q.distance(Point(*p)) > 0.45: return None
    x, y = q.x, q.y
    if W.contains(Point(x + n[0] * 0.08, y + n[1] * 0.08)) or not W.contains(Point(x - n[0] * 0.08, y - n[1] * 0.08)): return None
    return T(x, y, 0.0) @ Rz(math.atan2(n[0], -n[1]))


def plate(B, z, w=0.229, h=0.375, out=0.018):
    B.rbox("plastic", -w / 2, -out, z - h / 2, w / 2, 0.004, z + h / 2, r=0.012, seg=2)


def duplex(B, z, out=0.018):
    plate(B, z, out=out)
    for zo in (z - 0.08, z + 0.08):
        B.rbox("whitesat", -0.055, -out - 0.006, zo - 0.055, 0.055, -out + 0.006, zo + 0.055, r=0.02, seg=2)
        for xo in (-0.022, 0.022): B.rbox("black", xo - 0.006, -out - 0.0075, zo - 0.025, xo + 0.006, -out - 0.0055, zo + 0.02, r=0.001)


def gfci(B, z, out=0.018):
    plate(B, z, out=out)
    B.rbox("whitesat", -0.055, -out - 0.006, z - 0.135, 0.055, -out + 0.006, z + 0.135, r=0.008, seg=2)
    for zo in (z - 0.085, z + 0.085):
        for xo in (-0.022, 0.022): B.rbox("black", xo - 0.006, -out - 0.0075, zo - 0.022, xo + 0.006, -out - 0.0055, zo + 0.022, r=0.001)
    for zo in (z - 0.018, z + 0.018): B.rbox("plastic", -0.03, -out - 0.009, zo - 0.012, 0.03, -out - 0.004, zo + 0.012, r=0.003)


def switch(B, gang=1, z=4.0 - 0.1875):
    w = 0.229 + 0.151 * (gang - 1)
    plate(B, z, w=w)
    for g in range(gang):
        xc = (g - (gang - 1) / 2) * 0.151
        B.rbox("whitesat", xc - 0.045, -0.026, z - 0.105, xc + 0.045, -0.012, z + 0.105, r=0.006)      # rocker


def grille(B, w, h, z0, out=0.02, slat=0.045, lip=0.07):
    """Stamped steel face: a frame with a margin and horizontal blades over a dark opening."""
    B.rbox("whitesat", -w / 2 - lip, -out, z0 - lip, w / 2 + lip, 0.004, z0 + h + lip, r=0.006)
    B.rbox("black", -w / 2, -out - 0.002, z0, w / 2, -out + 0.004, z0 + h, r=0.002)
    n = max(2, int(round(h / slat)))
    for i in range(n):
        zc = z0 + (i + 0.5) * h / n
        B.rbox("whitesat", -w / 2, -out - 0.012, zc - h / n * 0.32, w / 2, -out - 0.001, zc + h / n * 0.32, r=0.003)
    B.rbox("whitesat", -0.008, -out - 0.014, z0, 0.008, -out - 0.001, z0 + h, r=0.002)                 # centre bar


# plan half-width (ft) and height range (ft) of each wall device, for the clearance test
def _extent(d, zc, bid):
    k = d["k"]
    if k in ("R", "G") and d.get("z"): return 0.13, d["z"] - 0.2, d["z"] + 0.2          # a device at its own height (441's baths, mech. closets)
    if k in ("R", "DATA", "NET"): return 0.13, 1.33 - 0.2, 1.33 + 0.2
    if k == "G": return 0.13, 3.67 - 0.2, 3.67 + 0.2
    if k == "S":
        z = 4.0 if str(bid) == "390" else 4.0 - 0.1875
        return 0.13 + 0.076 * (d.get("gang", 1) - 1), z - 0.2, z + 0.2
    if k == "T": return 0.2, 4.85, 5.15
    if k == "DB": return 0.34, 6.68, 7.12
    if k == "REG": return d["w"] / 2 + 0.08, zc - 0.5 - d["hgt"] - 0.08, zc - 0.42
    if k == "RETH": return d["w"] / 2 + 0.08, zc - 0.1 - d["hgt"] - 0.07, zc - 0.03
    if k == "REGL": return d["w"] / 2 + 0.08, 0.5 - 0.08, 0.5 + d["hgt"] + 0.08
    return d["w"] / 2 + 0.08, 0.54, 0.62 + d["hgt"] + 0.08          # RETL


def build_devices(B, lv, C, bid, li):
    """Every device is tested against what is already built (B.log): a plate that would sit inside a cabinet, an appliance, a mirror or a piece of
    furniture standing on the wall is left out (hidden in real life too); one that touches a door casing slides along its wall until it is clear."""
    import numpy as np
    devs = load(bid, li)
    if devs is None: return False
    h = lv["h"]; skipped = []; hidden = []; moved = 0; slid = []
    dz = float(B.M[2, 3])                                   # a stacked scene builds this level shifted up or down: test in its own frame, against its own parts
    solid = [(m, t, lo - np.array([0, 0, dz]), hi - np.array([0, 0, dz])) for (m, t, lo, hi) in B.log[getattr(B, "log_start", 0):]
             if t not in ("shell", "floor", "showercurtain") and m not in ("wall", "ceil", "oak", "oakgap", "tile", "grout", "subway", "showertile")]
    LO = np.array([e[2] for e in solid]); HI = np.array([e[3] for e in solid])
    isdoor = np.array([e[1].startswith("door") for e in solid])
    cans = [(c[0], c[1]) for c in lv.get("cans", []) if not (len(c) > 2 and c[2] == "FL")]   # round downlights; a fan / light combo's light sits in the FAN grille itself
    lamps = [(c[0], c[1]) for c in lv.get("cans", [])]

    def hits(lo, hi):
        if not len(solid): return np.zeros(0, bool)
        return np.all(LO < np.asarray(hi) - 0.004, axis=1) & np.all(HI > np.asarray(lo) + 0.004, axis=1)

    def wall_box(x, y, n, hw, z0, z1):
        t = (-n[1], n[0])                                   # along the wall
        xs = [x - t[0] * hw, x + t[0] * hw, x - t[0] * hw + n[0] * 0.07, x + t[0] * hw + n[0] * 0.07]
        ys = [y - t[1] * hw, y + t[1] * hw, y - t[1] * hw + n[1] * 0.07, y + t[1] * hw + n[1] * 0.07]
        return (min(xs), min(ys), z0), (max(xs), max(ys), z1)

    B.tag = "devices"
    for d in devs:
        k, p, n = d["k"], list(d["p"]), d["n"]
        if k in ("SD", "FAN", "REGF", "REGC"):
            x, y = p
            if not C.inside(x, y) or C.is_wall(x, y, 0.05): skipped.append(d); continue
            zc = C.ceil_z(x, y)
            near = lambda q, r, L=cans: any(math.hypot(q[0] - c[0], q[1] - c[1]) < r for c in L)
            if k == "SD":
                if near((x, y), 0.8, lamps):                 # never on a light: step off it
                    for dx, dy in ((1.0, 0), (-1.0, 0), (0, 1.0), (0, -1.0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
                        q = (x + dx, y + dy)
                        if C.inside(*q) and not C.is_wall(q[0], q[1], 0.3) and not near(q, 0.8, lamps): x, y = q; moved += 1; break
                    zc = C.ceil_z(x, y)
                B.lathe("whitesat", [(0, zc - 0.11), (0.2, zc - 0.11), (0.23, zc - 0.08), (0.23, zc)], x, y, 24)
            elif k == "FAN":             # bath fan / light: a square grille with slots round a flat lens (round the can, where the tour has one there)
                s = 0.48
                if near((x, y), 0.5):
                    c = min(cans, key=lambda c: math.hypot(x - c[0], y - c[1])); x, y = c
                    for (ax0, ay0, ax1, ay1) in ((-s, -s, s, -0.32), (-s, 0.32, s, s), (-s, -0.32, -0.32, 0.32), (0.32, -0.32, s, 0.32)):
                        B.rbox("whitesat", x + ax0, y + ay0, zc - 0.03, x + ax1, y + ay1, zc + 0.01, r=0.008)
                else:
                    B.rbox("whitesat", x - s, y - s, zc - 0.035, x + s, y + s, zc + 0.01, r=0.012, seg=2)
                    lit = any(math.hypot(x - c[0], y - c[1]) < 0.5 for c in lamps)          # the combo's own light (FL in the cans): its lens glows
                    B.rbox("can" if lit else "white", x - 0.26, y - 0.26, zc - 0.045, x + 0.26, y + 0.26, zc - 0.03, r=0.006)
                for o in (-0.42, -0.37, 0.37, 0.42):
                    B.rbox("black", x + o - 0.012, y - 0.4, zc - 0.037, x + o + 0.012, y + 0.4, zc - 0.028, r=0.002)
            else:                        # floor / ceiling register: long side along 'ax'
                a, b = (d["hgt"] / 2, d["w"] / 2) if d.get("ax", "y") == "y" else (d["w"] / 2, d["hgt"] / 2)
                z0, z1 = (0.0, 0.016) if k == "REGF" else (zc - 0.02, zc + 0.004)
                if k == "REGF" and hits((x - a, y - b, 0.0), (x + a, y + b, 0.25)).any(): hidden.append(d); continue      # under a rug or a piece of furniture
                mat = "steel" if k == "REGF" else "whitesat"
                B.rbox(mat, x - a - 0.05, y - b - 0.05, z0, x + a + 0.05, y + b + 0.05, z1, r=0.006)
                dz0, dz1 = (z1 - 0.004, z1 + 0.002) if k == "REGF" else (z0 - 0.002, z0 + 0.004)
                nb = max(3, int(round(2 * max(a, b) / 0.07)))
                for i in range(nb):
                    t = -max(a, b) + (i + 0.5) * 2 * max(a, b) / nb
                    if a < b: B.rbox("black", x - a, y + t - 0.012, dz0, x + a, y + t + 0.012, dz1, r=0.001)
                    else: B.rbox("black", x + t - 0.012, y - b, dz0, x + t + 0.012, y + b, dz1, r=0.001)
            continue
        zc = C.ceil_z(p[0] + n[0] * 0.3, p[1] + n[1] * 0.3)
        hw, z0, z1 = _extent(d, zc, bid)
        zd = (z0 + z1) / 2
        M = None; first_hit = None
        for sl in (0.0, 0.1, -0.1, 0.2, -0.2, 0.3, -0.3, 0.4, -0.4, 0.5, -0.5, 0.6, -0.6):      # slide along the wall off a door casing
            q = (p[0] - n[1] * sl, p[1] + n[0] * sl)
            Mq = wall_frame(C, q, n, zd)
            if Mq is None: continue
            # the frame's origin is the point on the wall face
            fx, fy = float(Mq[0, 3]), float(Mq[1, 3])
            hh = hits(*wall_box(fx, fy, n, hw, z0, z1))
            if first_hit is None: first_hit = sorted(set(solid[q][1] for q in np.nonzero(hh)[0]))
            if not hh.any():
                M = Mq
                if sl != 0.0: moved += 1; slid.append((k, p, sl, d.get("room"), first_hit))
                break
            if not isdoor[hh].all(): break                   # behind furniture, a cabinet, an appliance or a mirror: leave it out
        if M is None:
            (hidden if wall_frame(C, p, n, zd) is not None else skipped).append(d); continue
        B.push(M)
        if k == "R": duplex(B, d.get("z") or PLATE_Z["R"])
        elif k == "G": gfci(B, d.get("z") or 3.67, out=0.03)
        elif k == "S": switch(B, d.get("gang", 1), 4.0 if str(bid) == "390" else 4.0 - 0.1875)      # 390: 48 in. to the centre; 441: 48 in. to the top
        elif k == "T":
            B.rbox("whitesat", -0.19, -0.07, 5.0 - 0.14, 0.19, 0.004, 5.0 + 0.14, r=0.02, seg=2)
            B.rbox("screen", -0.13, -0.074, 5.0 - 0.06, 0.13, -0.066, 5.0 + 0.09, r=0.006)
        elif k in ("DATA", "NET"):
            plate(B, 1.33)
            for xo in ((-0.03, 0.03) if k == "NET" else (0.0,)): B.rbox("black", xo - 0.022, -0.021, 1.33 - 0.02, xo + 0.022, -0.016, 1.33 + 0.02, r=0.002)
        elif k == "DB":
            B.rbox("whitesat", -0.33, -0.12, 6.9 - 0.22, 0.33, 0.004, 6.9 + 0.22, r=0.03, seg=2)
        elif k == "REG": grille(B, d["w"], d["hgt"], zc - 0.5 - d["hgt"])
        elif k == "RETH": grille(B, d["w"], d["hgt"], zc - 0.1 - d["hgt"], slat=0.06)
        elif k == "RETL": grille(B, d["w"], d["hgt"], 0.62, slat=0.06)
        elif k == "REGL": grille(B, d["w"], d["hgt"], 0.5)                                        # low wall supply register: 6 in. over the floor
        B.pop()
    f = lambda L: [(s_["k"], s_["p"], s_.get("room")) for s_ in L]
    print("devices %s L%d: %d placed (%d moved clear), %d hidden behind furniture / fixtures %s, %d with no wall face %s"
          % (bid, li, len(devs) - len(skipped) - len(hidden), moved, len(hidden), sorted(set(s_["k"] for s_ in hidden)), len(skipped), f(skipped)), flush=True)
    if os.environ.get("DEV_HIDDEN"): print("  hidden:", f(hidden), flush=True)
    if slid: print("  slid off a door casing or leaf (kind, drawn spot, ft along the wall, room, what it touched there):", slid, flush=True)
    return True
