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


def switch(B, gang=1):
    zt = 4.0; z = zt - 0.1875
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


def build_devices(B, lv, C, bid, li):
    devs = load(bid, li)
    if devs is None: return False
    h = lv["h"]; skipped = []
    B.tag = "devices"
    for d in devs:
        k, p, n = d["k"], d["p"], d["n"]
        if k in ("SD", "FAN", "REGF", "REGC"):
            x, y = p
            if not C.inside(x, y) or C.is_wall(x, y, 0.05): skipped.append(d); continue
            zc = C.ceil_z(x, y)
            if k == "SD":
                B.lathe("whitesat", [(0, zc - 0.11), (0.2, zc - 0.11), (0.23, zc - 0.08), (0.23, zc)], x, y, 24)
            elif k == "FAN":             # bath fan / light: a square grille with slots round a flat lens
                s = 0.48
                B.rbox("whitesat", x - s, y - s, zc - 0.035, x + s, y + s, zc + 0.01, r=0.012, seg=2)
                B.rbox("white", x - 0.26, y - 0.26, zc - 0.045, x + 0.26, y + 0.26, zc - 0.03, r=0.006)
                for o in (-0.39, -0.33, 0.33, 0.39):
                    B.rbox("black", x + o - 0.012, y - 0.4, zc - 0.037, x + o + 0.012, y + 0.4, zc - 0.03, r=0.002)
            else:                        # floor / ceiling register: long side along 'ax'
                a, b = (d["hgt"] / 2, d["w"] / 2) if d.get("ax", "y") == "y" else (d["w"] / 2, d["hgt"] / 2)
                z0, z1 = (0.0, 0.016) if k == "REGF" else (zc - 0.02, zc + 0.004)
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
        zd = {"R": 1.33, "DATA": 1.33, "NET": 1.33, "G": 3.67, "S": 3.8, "T": 5.0, "DB": 6.9, "RETL": 1.0}.get(k, zc - 0.7)
        M = wall_frame(C, p, n, zd)
        if M is None: skipped.append(d); continue
        B.push(M)
        if k == "R": duplex(B, PLATE_Z["R"])
        elif k == "G": gfci(B, 3.67, out=0.03)
        elif k == "S": switch(B, d.get("gang", 1))
        elif k == "T":
            B.rbox("whitesat", -0.19, -0.07, 5.0 - 0.14, 0.19, 0.004, 5.0 + 0.14, r=0.02, seg=2)
            B.rbox("screen", -0.13, -0.074, 5.0 - 0.06, 0.13, -0.066, 5.0 + 0.09, r=0.006)
        elif k in ("DATA", "NET"):
            plate(B, 1.33)
            for xo in ((-0.03, 0.03) if k == "NET" else (0.0,)): B.rbox("black", xo - 0.022, -0.021, 1.33 - 0.02, xo + 0.022, -0.016, 1.33 + 0.02, r=0.002)
        elif k == "DB":
            B.rbox("whitesat", -0.33, -0.12, 6.9 - 0.22, 0.33, 0.004, 6.9 + 0.22, r=0.03, seg=2)
        elif k == "REG": grille(B, d["w"], d["hgt"], zc - 0.5 - d["hgt"])
        elif k == "RETH": grille(B, d["w"], d["hgt"], zc - 0.33 - d["hgt"], slat=0.06)
        elif k == "RETL": grille(B, d["w"], d["hgt"], 0.62, slat=0.06)
        B.pop()
    if skipped: print("devices: %d placed, %d not on a wall face / floor: %s" % (len(devs) - len(skipped), len(skipped), [(s["k"], s["p"], s.get("room")) for s in skipped]), flush=True)
    return True
