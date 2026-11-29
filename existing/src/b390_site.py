"""The ground between 390 Forest Ave and 441 Baird St, from county data in the repository's data/ folder (no site survey yet):

- building footprints (roof outlines traced from aerial imagery, WGS84): the two buildings on parcel 29-83;
- the parcel lines (WGS84);
- the state 1 m LiDAR bare-earth model (UTM 17N, metres).

Everything is given in the bay's frame used on M-201: u along 390's south roof edge from its south-east corner toward the west, v out from
that edge toward 441, feet. Footprints are roof edges, so the walls are a little further apart (the eaves); LiDAR next to walls and under a
deck is interpolated. Good to a foot or so: measure on site before building.
"""
import json
import math
import os
from functools import lru_cache

import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Polygon

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data"))
LAT0, LON0 = 39.6305, -79.9515
KX, KY = 111320 * math.cos(math.radians(LAT0)) / .3048, 110950 / .3048          # feet per degree


def _loc(ring):
    return [((x - LON0) * KX, (y - LAT0) * KY) for x, y in ring]


@lru_cache(None)
def site():
    B = json.load(open(os.path.join(ROOT, "building_footprints_wgs84.json")))
    P = json.load(open(os.path.join(ROOT, "parcels_wgs84.json")))
    par = next(Polygon(_loc(f["geometry"]["rings"][0])) for f in P["features"] if f["attributes"]["Parcel"] == "0083")
    near = [Polygon(_loc(f["geometry"]["rings"][0])) for f in P["features"]]
    bs = [Polygon(_loc(f["geometry"]["rings"][0])) for f in B["features"]]
    two = sorted([g for g in bs if g.intersection(par).area / g.area > .9], key=lambda g: -g.centroid.y)
    b390, b441 = two
    c = list(b390.simplify(.5).exterior.coords)
    edges = [(np.array(c[i]), np.array(c[i + 1])) for i in range(len(c) - 1)]
    a, bb = min([e for e in edges if np.linalg.norm(e[1] - e[0]) > 15], key=lambda e: (e[0][1] + e[1][1]) / 2)
    w = (bb - a) if bb[0] < a[0] else (a - bb); w = w / np.linalg.norm(w); s = np.array([w[1], -w[0]])
    if s[1] > 0: s = -s
    se = a if a[0] > bb[0] else bb
    M = [w[0], w[1], s[0], s[1], -(se @ w), -(se @ s)]
    T = lambda g: affine_transform(g, M)
    others = [T(g) for g in bs if g not in two and g.distance(b390) < 60]
    return dict(b390=T(b390.simplify(.3)), b441=T(b441.simplify(.3)), parcel=T(par), parcels=[T(g) for g in near if g.distance(par) < 40],
                others=others, se=se, w=w, s=s, north=math.degrees(math.atan2(-s[1], -s[0])))


def face441(u):
    """v of 441's roof edge facing 390 at a station u (the county outline)."""
    g = site()["b441"]; L = LineString([(u, -5), (u, 60)]); i = L.intersection(g)
    if i.is_empty: return None
    pts = i.coords if not hasattr(i, "geoms") else [q for gg in i.geoms for q in gg.coords]
    return min(p[1] for p in pts)


@lru_cache(None)
def _dem():
    from PIL import Image
    A = np.array(Image.open(os.path.join(ROOT, "lidar_dem_1m_utm17n.tif")), dtype=float)
    x0, y0, x1, y1 = [float(v) for v in open(os.path.join(ROOT, "lidar_dem_bbox_utm17n.txt")).read().split(",")]
    return A, x0, y0, x1, y1


@lru_cache(None)
def _tr():
    from pyproj import Transformer
    return Transformer.from_crs(4326, 32617, always_xy=True)


def ground(u, v):
    """Ground elevation (ft, NAVD88) at a point of the bay frame, from the 1 m LiDAR model (bilinear)."""
    S = site(); A, x0, y0, x1, y1 = _dem(); ny, nx = A.shape; dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    p = S["se"] + u * S["w"] + v * S["s"]; lon, lat = p[0] / KX + LON0, p[1] / KY + LAT0
    e, n = _tr().transform(lon, lat)
    cx, cy = (e - x0) / dx - .5, (y1 - n) / dy - .5; i, j = int(cx), int(cy); fx, fy = cx - i, cy - j
    q = A[j:j + 2, i:i + 2]
    return float(((q[0, 0] * (1 - fx) + q[0, 1] * fx) * (1 - fy) + (q[1, 0] * (1 - fx) + q[1, 1] * fx) * fy) / .3048)


if __name__ == "__main__":
    S = site(); print("north on paper (deg from +v toward +u):", round(S["north"], 1))
    for u in (0, 6, 12, 18, 20, 24): print(u, "gap to 441's roof edge", round(face441(u), 2), "ground at 390", round(ground(u, .5), 1), "at 441", round(ground(u, face441(u) - .5), 1))


@lru_cache(None)
def scan441():
    """441's first-floor flat from its phone scan (existing/data/441_polycam_plan.json, level 2, inches), placed on the county outline:
    its east wall about 1 ft inside the outline's north-east roof corner. Returns the entry opening and the bedroom windows on the
    north wall (the wall facing 390), as u ranges in feet, and the wall's v."""
    P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "441_polycam_plan.json")))["2"]
    xs = [p[0] for w in P["walls"] for p in w["pts"]]; ys = [p[1] for w in P["walls"] for p in w["pts"]]
    xe, yn = max(xs), max(ys)                                                # east wall, north wall (scan axes)
    g = site()["b441"]; ue = min(x for x, y in g.exterior.coords if y < face441(0.0) + 3) + 1.0
    U = lambda x: ue + (xe - x) / 12
    ent = next(r for r in P["rooms"] if r["name"] == "Other 6")
    ex = [p[0] for p in ent["pts"]]
    wins = []
    for o in P["windows"]:
        oy = [p[1] for p in o["pts"]]; ox = [p[0] for p in o["pts"]]
        if min(oy) > yn - 6 and max(ox) - min(ox) > 12: wins.append((round(U(max(ox)), 2), round(U(min(ox)), 2)))
    wins = sorted(set(wins))
    return dict(entry=(U(max(ex)), U(min(ex))), windows=wins, ue=ue, v=face441(U((max(ex) + min(ex)) / 2)) + 1.0)
