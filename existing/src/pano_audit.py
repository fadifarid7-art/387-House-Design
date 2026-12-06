"""Contact audit for the panorama scenes: every primitive must touch the floor, a wall, the ceiling or another
grounded primitive (nothing may float). Run:  python pano_audit.py   -> prints the floating groups per level."""
import sys
import numpy as np
import blender_scene as bs


def audit(bid, li, tol=0.04):
    scene, lv, C, B = bs.build_level(bid, li, {})
    L = [(m, t, a, b) for (m, t, a, b) in B.log if t not in ("outdoors", "shell", "floor", "cans") and not t.startswith(("door", "win", "stair"))]
    lo = np.array([a for (_, _, a, _) in L]); hi = np.array([b for (_, _, _, b) in L]); n = len(L)
    h = lv["h"]
    wb = C.walls.buffer(tol + 0.03)
    from shapely.geometry import box as sbox
    grounded = np.zeros(n, bool)
    for i in range(n):
        if lo[i][2] <= tol + 0.03: grounded[i] = True
        elif hi[i][2] >= min(h, C.ceil_z((lo[i][0] + hi[i][0]) / 2, (lo[i][1] + hi[i][1]) / 2)) - tol - 0.05: grounded[i] = True
        elif wb.intersects(sbox(lo[i][0], lo[i][1], hi[i][0], hi[i][1])): grounded[i] = True
    # union-find over touching boxes
    par = list(range(n))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i in range(n):
        t = np.all(lo[i] - tol <= hi, axis=1) & np.all(hi[i] + tol >= lo, axis=1)
        for j in np.nonzero(t)[0]:
            if j > i: par[find(i)] = find(int(j))
    comp = {}
    for i in range(n): comp.setdefault(find(i), []).append(i)
    bad = [c for c in comp.values() if not any(grounded[i] for i in c)]
    print(bid, li, lv["label"], "primitives", n, "groups", len(comp), "FLOATING", len(bad))
    for c in bad[:12]:
        i = c[0]; print("   ", L[i][1], L[i][0], np.round(lo[i], 2), np.round(hi[i], 2), "x%d" % len(c))
    return len(bad)


if __name__ == "__main__":
    tot = 0
    for bid, n in (("441", 3), ("390", 4)):
        for li in range(n): tot += audit(bid, li)
    print("FLOATING TOTAL:", tot)
