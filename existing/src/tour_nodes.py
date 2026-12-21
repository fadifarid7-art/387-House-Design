"""Pick the panorama viewpoints for every level from the walk grid and link them; writes existing/tour/tour.json.

Viewpoints: the most open spot near the middle of every real room (closets, chases and mechanical closets are
skipped), a second one in big rooms, all on free walk cells with at least 0.75 ft clearance. Two viewpoints are
linked when the walking path between them is nearly straight (so an arrow never points through a wall); the
graph of each level is then made connected by its shortest remaining walking links.
"""
import json, math, os, re, heapq
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "tour")
EYE = 5.4
SPACING = 4.0          # ft: no open floor farther than this from a viewpoint
DOOR_OFF = 1.7         # ft either side of a doorway
SKIP = ("Closet", "CHASE", "Wardrobe", "Mech", "Laundry", "Pantry")
ORDER = [("441", 1), ("390", 0), ("390", 1), ("441", 0), ("390", 2), ("390", 3), ("441", 2)]


def clearance(free, cell):
    """distance (ft) from each free cell to the nearest blocked cell (chamfer 3-4)."""
    ny, nx = free.shape; INF = 10 ** 6
    d = np.where(free, INF, 0).astype(np.int64)
    d = np.pad(d, 1, constant_values=0)
    for j in range(1, ny + 1):
        for i in range(1, nx + 1):
            if d[j, i]: d[j, i] = min(d[j, i], d[j, i - 1] + 3, d[j - 1, i] + 3, d[j - 1, i - 1] + 4, d[j - 1, i + 1] + 4)
    for j in range(ny, 0, -1):
        for i in range(nx, 0, -1):
            if d[j, i]: d[j, i] = min(d[j, i], d[j, i + 1] + 3, d[j + 1, i] + 3, d[j + 1, i + 1] + 4, d[j + 1, i - 1] + 4)
    return d[1:-1, 1:-1] / 3.0 * cell


def geodesic(free, src):
    ny, nx = free.shape; dist = np.full((ny, nx), np.inf); dist[src] = 0; pq = [(0.0, src)]
    while pq:
        dd, (j, i) = heapq.heappop(pq)
        if dd > dist[j, i]: continue
        for dj, di, c in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            a, b = j + dj, i + di
            if 0 <= a < ny and 0 <= b < nx and free[a, b] and dd + c < dist[a, b]:
                dist[a, b] = dd + c; heapq.heappush(pq, (dd + c, (a, b)))
    return dist


def ceil_z(lv, x, y):
    if "ceil_quads" not in lv: return lv["h"]
    best = None
    for q in lv["ceil_quads"]:
        xs = [p[0] for p in q]; ys = [p[1] for p in q]
        if min(xs) - 1e-6 <= x <= max(xs) + 1e-6 and min(ys) - 1e-6 <= y <= max(ys) + 1e-6:
            A = np.array([[p[0], p[1], 1] for p in q]); co = np.linalg.lstsq(A, np.array([p[2] for p in q]), rcond=None)[0]
            z = co[0] * x + co[1] * y + co[2]; best = z if best is None else min(best, z)
    return best if best is not None else lv["h"]


def level_nodes(bid, li, lv):
    nv = lv["nav"]; cell = nv["cell"]
    free = np.array([[c == "1" for c in row] for row in nv["rows"]], bool)
    cl = clearance(free, cell)
    X = nv["x0"] + (np.arange(free.shape[1]) + 0.5) * cell; Y = nv["y0"] + (np.arange(free.shape[0]) + 0.5) * cell
    XX, YY = np.meshgrid(X, Y)
    # keep clear of anything hanging at eye height
    for f in lv["furn"]:
        if f["t"] == "pendant":
            b = f["box"]; cl = np.where(np.hypot(XX - b[0], YY - b[1]) < 2.0, 0, cl)
    if "ceil_quads" in lv:
        low = np.array([[ceil_z(lv, x, y) < 6.7 for x in X] for y in Y]); cl = np.where(low, 0, cl)
    groups = {}
    for r in lv["rooms"]:
        nm = re.sub(r" \(\d+\)$", "", r["name"]).strip()
        if nm.startswith(SKIP) and not (nm.startswith("Laundry /") ): continue
        groups.setdefault(nm, []).append(r)
    nodes = []
    for nm, rs in groups.items():
        if all(r.get("small") for r in rs) and not nm.startswith(("Hall", "Stair", "Storage")): continue
        mask = np.zeros_like(free)
        for r in rs:
            a = r["rect"]; mask |= (XX >= a[0]) & (XX <= a[2]) & (YY >= a[1]) & (YY <= a[3])
        big = max(rs, key=lambda r: (r["rect"][2] - r["rect"][0]) * (r["rect"][3] - r["rect"][1]))["rect"]
        cx, cy = (big[0] + big[2]) / 2, (big[1] + big[3]) / 2
        area = sum((r["rect"][2] - r["rect"][0]) * (r["rect"][3] - r["rect"][1]) for r in rs)
        ok = mask & free & (cl >= 0.75)
        if not ok.any(): continue
        pen = np.zeros_like(cl)
        for o in nodes: pen += np.where(np.hypot(XX - o["pos"][0], YY - o["pos"][1]) < 4.5, 3.0, 0.0)
        sc = np.where(ok, np.minimum(cl, 2.0) - 0.2 * np.hypot(XX - cx, YY - cy) - pen, -1e9)
        j, i = np.unravel_index(np.argmax(sc), sc.shape)
        nodes.append(dict(name=nm, pos=[round(float(X[i]), 2), round(float(Y[j]), 2)], cell=(int(j), int(i))))
        longd = max(big[2] - big[0], big[3] - big[1])
        if area > 170 and longd > 13.5:
            ok2 = mask & free & (cl >= 1.2)
            d1 = np.hypot(XX - X[i], YY - Y[j])
            pen = np.zeros_like(cl)
            for o in nodes: pen += np.where(np.hypot(XX - o["pos"][0], YY - o["pos"][1]) < 5.0, 100.0, 0.0)
            sc2 = np.where(ok2 & (d1 > 6.5), np.minimum(d1, 11) + np.minimum(cl, 2.5) - pen, -1e9)
            if sc2.max() > 0:
                j2, i2 = np.unravel_index(np.argmax(sc2), sc2.shape)
                nodes.append(dict(name=nm, pos=[round(float(X[i2]), 2), round(float(Y[j2]), 2)], cell=(int(j2), int(i2))))
    # owner R5: many more render points. A greedy cover of every open room cell so no spot is more than SPACING ft from a viewpoint (about a 7 ft grid
    # where the floor is clear), then two viewpoints at every doorway (one each side, so you can step through it and see what is beyond).
    def room_at(x, y):
        best = None
        for r in lv["rooms"]:
            a = r["rect"]
            if a[0] <= x <= a[2] and a[1] <= y <= a[3]:
                ar = (a[2] - a[0]) * (a[3] - a[1])
                if best is None or ar < best[0]: best = (ar, re.sub(r" \(\d+\)$", "", r["name"]).strip())
        return best[1] if best else None
    allowed = np.zeros_like(free)
    for nm, rs in groups.items():
        if all(r.get("small") for r in rs) and not nm.startswith(("Hall", "Stair", "Storage")): continue
        for r in rs:
            a = r["rect"]; allowed |= (XX >= a[0]) & (XX <= a[2]) & (YY >= a[1]) & (YY <= a[3])
    cand = allowed & free & (cl >= 1.0)
    dmin = np.full(free.shape, 1e9)
    for o in nodes: dmin = np.minimum(dmin, np.hypot(XX - o["pos"][0], YY - o["pos"][1]))
    while True:
        sc = np.where(cand, dmin, -1.0)
        j, i = np.unravel_index(np.argmax(sc), sc.shape)
        if sc[j, i] < SPACING: break
        nm = room_at(X[i], Y[j]) or "Hall"
        nodes.append(dict(name=nm, pos=[round(float(X[i]), 2), round(float(Y[j]), 2)], cell=(int(j), int(i))))
        dmin = np.minimum(dmin, np.hypot(XX - X[i], YY - Y[j]))
    for o in lv["doors"]:
        if o["kind"] == "bifold": continue
        hz = o["axis"] == "h"; m = (o["a0"] + o["a1"]) / 2
        for sgn in (-1, 1):
            px, py = (m, o["w"] + sgn * DOOR_OFF) if hz else (o["w"] + sgn * DOOR_OFF, m)
            if o["kind"] == "entry" and not (np.hypot(px - lv["entrance"][0], py - lv["entrance"][1]) < 6 or True): continue
            i = int((px - nv["x0"]) / cell); j = int((py - nv["y0"]) / cell)
            if not (0 <= j < free.shape[0] and 0 <= i < free.shape[1]) or not free[j, i] or cl[j, i] < 0.6: continue
            nm = room_at(px, py)
            if nm is None or nm.startswith(SKIP): continue
            if any(math.hypot(px - q["pos"][0], py - q["pos"][1]) < 3.0 for q in nodes): continue
            nodes.append(dict(name=nm, pos=[round(float(X[i]), 2), round(float(Y[j]), 2)], cell=(j, i)))
    # links
    n = len(nodes); G = [geodesic(free, nd["cell"]) for nd in nodes]
    geo = np.array([[G[a][nodes[b]["cell"]] * cell for b in range(n)] for a in range(n)])
    euc = np.array([[math.hypot(nodes[a]["pos"][0] - nodes[b]["pos"][0], nodes[a]["pos"][1] - nodes[b]["pos"][1]) for b in range(n)] for a in range(n)])
    link = [set() for _ in range(n)]
    def los(a, b):
        pa, pb = nodes[a]["pos"], nodes[b]["pos"]; m = max(2, int(euc[a, b] / (cell * 0.5))); bad = 0
        for t in np.linspace(0, 1, m):
            i = int((pa[0] + (pb[0] - pa[0]) * t - nv["x0"]) / cell); j = int((pa[1] + (pb[1] - pa[1]) * t - nv["y0"]) / cell)
            bad += not (0 <= j < free.shape[0] and 0 <= i < free.shape[1] and free[j, i])
        return bad / m
    for a in range(n):
        for b in range(a + 1, n):
            if euc[a, b] <= 14 and geo[a, b] <= 1.12 * euc[a, b] + 0.8 and los(a, b) <= 0.08: link[a].add(b); link[b].add(a)
    for a in range(n):                      # at most six arrows per viewpoint: the nearest ones
        keep = sorted(link[a], key=lambda v: euc[a, v])[:6]
        for v in list(link[a]):
            if v not in keep: link[a].discard(v); link[v].discard(a)
    def comps():
        seen = {}; k = 0
        for s in range(n):
            if s in seen: continue
            st = [s]; seen[s] = k
            while st:
                u = st.pop()
                for v in link[u]:
                    if v not in seen: seen[v] = k; st.append(v)
            k += 1
        return seen, k
    while True:
        seen, k = comps()
        if k <= 1: break
        best = None
        for a in range(n):
            for b in range(n):
                if seen[a] != seen[b] and np.isfinite(geo[a, b]) and (best is None or geo[a, b] < best[0]): best = (geo[a, b], a, b)
        if best is None: break
        link[best[1]].add(best[2]); link[best[2]].add(best[1])
    # names: number the repeats
    cnt = {}
    for nd in nodes: cnt[nd["name"]] = cnt.get(nd["name"], 0) + 1
    seen = {}
    out = []
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    solid = prep(unary_union([Polygon(p["r"][0], p["r"][1:]).buffer(0) for p in lv["pieces"] if p["z0"] == 0 and p["z1"] > 3.5]))
    shell = prep(Polygon(lv["shell"][0]).buffer(0))
    def open_at(x, y):
        return shell.contains(Point(x, y)) and not solid.contains(Point(x, y))
    def openview(pos):                      # the heading (degrees, 0 = +y, positive towards +x) with the longest clear view
        d = []
        for a in range(72):
            th = a * math.pi / 36; r = 0.0
            while r < 40:
                if not open_at(pos[0] + math.sin(th) * r, pos[1] + math.cos(th) * r): break
                r += 0.25
            d.append(min(r, 18.0))
        sm = [sum(d[(a + q) % 72] for q in range(-5, 6)) for a in range(72)]
        return int(np.argmax(sm)) * 5
    for k, nd in enumerate(nodes):
        seen[nd["name"]] = seen.get(nd["name"], 0) + 1
        nm = nd["name"] if cnt[nd["name"]] == 1 else "%s %s" % (nd["name"], "ab"[seen[nd["name"]] - 1] if cnt[nd["name"]] <= 2 else seen[nd["name"]])
        nid = "%s_%d_%02d" % (bid, li, k)
        out.append(dict(id=nid, building=bid, level=li, name=nm, room=nd["name"], pos=[nd["pos"][0], nd["pos"][1], EYE], yaw0=0, view=openview(nd["pos"]),
                        links=["%s_%d_%02d" % (bid, li, v) for v in sorted(link[k], key=lambda v: euc[k, v])], img="img/%s.jpg" % nid, preview="img/%s_s.jpg" % nid))
    return out


def free_near(lv, p, rad=2.0, need=0.5):
    """The free walk cell nearest p (within rad ft) with at least `need` ft of clearance; returns (x, y, cell) or None."""
    nv = lv["nav"]; cell = nv["cell"]
    free = np.array([[c == "1" for c in row] for row in nv["rows"]], bool); cl = clearance(free, cell)
    X = nv["x0"] + (np.arange(free.shape[1]) + 0.5) * cell; Y = nv["y0"] + (np.arange(free.shape[0]) + 0.5) * cell
    XX, YY = np.meshgrid(X, Y); d = np.hypot(XX - p[0], YY - p[1])
    ok = free & (cl >= need) & (d <= rad)
    if not ok.any(): return None
    j, i = np.unravel_index(np.argmin(np.where(ok, d, 1e9)), d.shape)
    return float(X[i]), float(Y[j]), (int(j), int(i))


def flight_ends(box, d):
    """(foot, top) points 1.6 ft beyond the two ends of a flight, on its centre line (plan frame)."""
    x0, y0, x1, y1 = box; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; o = 1.6
    return {"x+": ((x0 - o, cy), (x1 + o, cy)), "x-": ((x1 + o, cy), (x0 - o, cy)),
            "y+": ((cx, y0 - o), (cx, y1 + o)), "y-": ((cx, y1 + o), (cx, y0 - o))}[d]


def add_node(tour_nodes, bd, bid, li, lv, p, name, links_to=()):
    """Append a viewpoint at (about) p on level li and link it to the nearest clear-line viewpoints of that level; returns its id or None."""
    fn = free_near(lv, p)
    if not fn: return None
    mine = [n for n in tour_nodes if n["building"] == bid and n["level"] == li]
    nid = "%s_%d_%02d" % (bid, li, len(mine))
    nv = lv["nav"]; cell = nv["cell"]
    free = np.array([[c == "1" for c in row] for row in nv["rows"]], bool)
    def clear(a, b):
        m = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (cell * 0.5)))
        for t in np.linspace(0, 1, m):
            i = int((a[0] + (b[0] - a[0]) * t - nv["x0"]) / cell); j = int((a[1] + (b[1] - a[1]) * t - nv["y0"]) / cell)
            if not (0 <= j < free.shape[0] and 0 <= i < free.shape[1] and free[j, i]): return False
        return True
    near = sorted(mine, key=lambda n: math.hypot(n["pos"][0] - fn[0], n["pos"][1] - fn[1]))
    lk = [n for n in near if math.hypot(n["pos"][0] - fn[0], n["pos"][1] - fn[1]) < 9 and clear((fn[0], fn[1]), n["pos"][:2])][:3] or near[:1]
    nd = dict(id=nid, building=bid, level=li, name=name, room=name, pos=[round(fn[0], 2), round(fn[1], 2), EYE], yaw0=0, view=0,
              links=[n["id"] for n in lk] + list(links_to), img="img/%s.jpg" % nid, preview="img/%s_s.jpg" % nid)
    for n in lk: n["links"].append(nid)
    tour_nodes.append(nd); bd["levels"][li]["nodes"].append(nid)
    return nd


STAIR_EYE = 64 / 12      # ft: a viewpoint on the stair stands 5'-4" over the tread under it


def stair_route(nodes, bd, bid, data, feet):
    """Viewpoints ON each stair, so the tour climbs it: one in the middle of every flight of 6 or more risers and one on every landing, linked
    foot -> mid-flight -> landing -> mid-flight -> top and back (the foot-to-top shortcut goes). Their pos[2] is the eye over the tread or landing,
    relative to the stair's lower level (whose nodes they join); 'stack' lists the levels their scene builds."""
    L = data["levels"]
    for sw, a, b in feet:
        lo = sw["lo"]; e = L[lo].get("elev", 0.0)
        a["links"].remove(b["id"]); b["links"].remove(a["id"])
        chain = [a]
        mine = lambda: [n for n in nodes if n["building"] == bid and n["level"] == lo]
        def put(name, x, y, z, toward):
            nid = "%s_%d_%02d" % (bid, lo, len(mine()))
            nd = dict(id=nid, building=bid, level=lo, name=name, room="Stair", pos=[round(x, 2), round(y, 2), round(z - e + STAIR_EYE, 2)], yaw0=0,
                      view=openview_at(L[lo], (x, y), toward), links=[], img="img/%s.jpg" % nid, preview="img/%s_s.jpg" % nid, onstair=True)
            nodes.append(nd); bd["levels"][lo]["nodes"].append(nid); chain.append(nd)
        fl = sw["flights"]
        for k, f in enumerate(fl):
            x0, y0, x1, y1 = f["box"]; d = f["dir"]; n = f["risers"]
            L_ = (x1 - x0) if d[0] == "x" else (y1 - y0); g = L_ / max(1, n - 1); r = (f["z1"] - f["z0"]) / n
            top = {"x+": (x1, (y0 + y1) / 2), "x-": (x0, (y0 + y1) / 2), "y+": ((x0 + x1) / 2, y1), "y-": ((x0 + x1) / 2, y0)}[d]
            if n >= 6:
                i = (n - 2) // 2; s = (i + 0.5) * g                  # the middle tread
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                x, y = {"x+": (x0 + s, cy), "x-": (x1 - s, cy), "y+": (cx, y0 + s), "y-": (cx, y1 - s)}[d]
                put("Stair, flight %d" % (k + 1) if len(fl) > 1 else "Stair", x, y, f["z0"] + (i + 1) * r, top)
            if k < len(fl) - 1:
                q = next(q for q in sw["landings"] if abs(q["z"] - f["z1"]) < 0.02)
                bx = q["box"]; nf = fl[k + 1]; nb = nf["box"]
                ntop = {"x+": (nb[2], (nb[1] + nb[3]) / 2), "x-": (nb[0], (nb[1] + nb[3]) / 2), "y+": ((nb[0] + nb[2]) / 2, nb[3]), "y-": ((nb[0] + nb[2]) / 2, nb[1])}[nf["dir"]]
                # stand on the landing where the walking line turns: in line with the arriving flight and the leaving one
                ax = (f["box"][0] + f["box"][2]) / 2 if d[0] == "y" else None; ay = (f["box"][1] + f["box"][3]) / 2 if d[0] == "x" else None
                bxx = (nb[0] + nb[2]) / 2 if nf["dir"][0] == "y" else None; byy = (nb[1] + nb[3]) / 2 if nf["dir"][0] == "x" else None
                x = ax if ax is not None else bxx if bxx is not None else (bx[0] + bx[2]) / 2
                y = ay if ay is not None else byy if byy is not None else (bx[1] + bx[3]) / 2
                x = min(max(x, bx[0] + 0.6), bx[2] - 0.6); y = min(max(y, bx[1] + 0.6), bx[3] - 0.6)
                put("Stair landing", x, y, q["z"], ntop)
        chain.append(b)
        for u, v in zip(chain, chain[1:]):
            if v["id"] not in u["links"]: u["links"].append(v["id"])
            if u["id"] not in v["links"]: v["links"].append(u["id"])
        print(bid, "stair route", sw["name"], " -> ".join(n["id"] for n in chain))
    # the scenes: a viewpoint on a stair, or one that can see a flight, a landing or a stair opening, renders with the neighbouring levels built
    from shapely.geometry import Polygon, LineString, box as sbox
    from shapely.ops import unary_union
    from shapely.prepared import prep
    for li, lv in enumerate(L):
        sws = [sw for sw in data.get("stairways", []) if sw["lo"] <= li <= sw["hi"]]
        if not sws: continue
        walls = prep(unary_union([Polygon(p["r"][0], p["r"][1:]).buffer(0) for p in lv["pieces"] if p["z0"] <= 0.01 and p["z1"] > 6.0]))
        targets = [sbox(*b_) for sw in sws for b_ in [f["box"] for f in sw["flights"]] + [q["box"] for q in sw["landings"]]]
        targets += [Polygon(r) for r in lv["floor"][1:]] + [Polygon(r) for r in (lv.get("ceil") or [])[1:]]
        pts = []
        for g in targets:
            g = g.buffer(-0.1)
            if g.is_empty: continue
            x0, y0, x1, y1 = g.bounds
            for x in np.arange(x0, x1 + 1e-9, 0.5):
                for y in np.arange(y0, y1 + 1e-9, 0.5):
                    pts.append((x, y))
        st = sorted({k for sw in sws for k in range(sw["lo"], sw["hi"] + 1)} | {k for s_ in data["stairways"] for sw in sws for k in range(s_["lo"], s_["hi"] + 1) if s_["lo"] == sw["hi"] or s_["hi"] == sw["lo"]})
        for nd in nodes:
            if nd["building"] != bid or nd["level"] != li: continue
            if nd.get("onstair") or any(not walls.intersects(LineString([nd["pos"][:2], q])) for q in pts if math.hypot(q[0] - nd["pos"][0], q[1] - nd["pos"][1]) < 30):
                nd["stack"] = st


def openview_at(lv, pos, toward):
    return int(round(math.degrees(math.atan2(toward[0] - pos[0], toward[1] - pos[1])))) % 360


def main():
    os.makedirs(os.path.join(OUT, "img"), exist_ok=True)
    tour = dict(note="pos = [x, y, eye height] in the drawn frame of the plans (feet; x runs west, y runs south). Every image is an "
                     "equirectangular panorama whose centre column looks along +y (south) and whose columns run towards +x (west) to the right; yaw0 is an extra offset in degrees (0 here).",
                eye=EYE, buildings=[], nodes=[])
    for bid in ("441", "390"):
        data = json.load(open(os.path.join(HERE, "..", "walk3d", "data_%s.json" % bid)))
        bd = dict(id=bid, name=data["name"], short=data["short"], start=data["start"], levels=[])
        for li, lv in enumerate(data["levels"]):
            nodes = level_nodes(bid, li, lv)
            ent = lv["entrance"]
            main = [nd for nd in nodes if nd["room"].startswith(("Living", "Kitchen", "Hall", "Stair", "Rec", "Family"))] or nodes
            start = min(main, key=lambda nd: math.hypot(nd["pos"][0] - ent[0], nd["pos"][1] - ent[1]))["id"]
            rooms = [dict(name=re.sub(r" \(\d+\)$", "", r["name"]), rect=r["rect"], small=bool(r.get("small"))) for r in lv["rooms"] if not r["name"].startswith("CHASE")]
            bd["levels"].append(dict(index=li, id=lv["id"], label=lv["label"], sub=lv.get("sub", ""), outline=lv["shell"][0], rooms=rooms, start=start, nodes=[nd["id"] for nd in nodes],
                                     doors=[dict(axis=o["axis"], w=o["w"], a0=o["a0"], a1=o["a1"]) for o in lv["doors"]]))
            tour["nodes"] += nodes
            print(bid, li, lv["label"], len(nodes), [(nd["name"], nd["pos"][:2], len(nd["links"])) for nd in nodes])
        # stairs: a viewpoint at the foot of every flight run and one at its top (the steps between them: stair_route)
        feet = []
        for sw in data.get("stairways", []):
            lo, hi = sw["lo"], sw["hi"]
            foot = flight_ends(sw["flights"][0]["box"], sw["flights"][0]["dir"])[0]
            top = flight_ends(sw["flights"][-1]["box"], sw["flights"][-1]["dir"])[1]
            a = add_node(tour["nodes"], bd, bid, lo, data["levels"][lo], foot, "Foot of the stair")
            b = add_node(tour["nodes"], bd, bid, hi, data["levels"][hi], top, "Top of the stair")
            if a and b:
                a["links"].append(b["id"]); b["links"].append(a["id"])
                fb = sw["flights"][0]["box"]; a["view"] = openview_at(data["levels"][lo], a["pos"], ((fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2))      # face up the flight
                lb = sw["flights"][-1]["box"]; b["view"] = openview_at(data["levels"][hi], b["pos"], ((lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2))      # face back down it
                a["stair"] = b["id"]; b["stair"] = a["id"]
                feet.append((sw, a, b))
                print(bid, "stair", sw["name"], a["id"], "->", b["id"])
        if bid == "390":                                            # owner R5: the 390 tour starts at Apt C's front door (on the middle floor, foot of its stair) and works up;
            # the level chip keeps going to Apt B (the entrance hall has no door into Apt B), so the building start is its own node
            li = 1; lv1 = data["levels"][li]; ex = (lv1.get("entrance_extra") or [lv1["entrance"]])[0]
            ent = add_node(tour["nodes"], bd, bid, li, lv1, (ex[0], ex[1] + 1.2), "Apt C entrance")
            if ent:
                bd["start"] = li; bd["start_node"] = ent["id"]; ent["view"] = openview_at(lv1, ent["pos"], (26.05, 7.0))
        stair_route(tour["nodes"], bd, bid, data, feet)
        tour["buildings"].append(bd)
    tour["order"] = ["%s_%d" % o for o in ORDER]
    json.dump(tour, open(os.path.join(OUT, "tour.json"), "w"), indent=1)
    print("nodes", len(tour["nodes"]))


if __name__ == "__main__":
    main()
