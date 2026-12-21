"""The interior stairs, laid out once from the walk-through data's `stairways` (one definition per stair, absolute heights), for:

  - blender_scene (draws the parts in the panorama renders),
  - export3d_390 (writes the parts into walk3d/data_390.json for the web viewer, with each flight's headroom profile),
  - tour_checks (checks them: risers, treads, nosings, rails, brackets, guards, headroom, nothing floating).

A gut rebuild with new finishes on the EXISTING geometry (owner; the code official accepted the existing rise / run, Dec 2026):
LVP (honey oak look) treads, risers and landings with a matching flush stair nose on every tread and landing / floor edge, closed risers,
white painted skirt boards on the walls and closed painted stringers on open sides, a round 1-3/4 in. handrail 36 in. over the nosings
(top of rail), continuous per flight, on black wall brackets 1-1/2 in. off the wall, returned to the wall or into a newel at both ends;
36 in. guards with 1-1/4 in. balusters (less than 4 in. clear) and newel posts where a flight, landing or floor opening has an open side.

Frame: the drawn frame of the plans (feet; x west, y south), z = feet above the lower flat's floor (absolute; a level's own z is
z - level['elev']). Needs numpy and shapely only (no bpy), so the exporter and the checks can run it.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

IN = 1.0 / 12.0
SPEC = dict(
    nose=1.0 * IN,            # stair-nose projection past the riser face (3/4 to 1-1/4 in.)
    nose_face=1.375 * IN,     # height of the flush stair nose's face (it wraps the tread edge)
    tread_t=1.0 * IN,         # finished tread (existing tread + LVP)
    riser_t=0.625 * IN,       # LVP-faced riser board
    rail_top=36 * IN,         # top of the handrail over the nosing line (34 to 38 in.)
    rail_d=1.75 * IN,         # round handrail (graspable: 1-1/4 to 2 in.)
    rail_wall=1.5 * IN,       # clear between rail and wall (1-1/2 in. min)
    rail_in=0.2,              # rail centre line, ft in from the flight's edge (open sides) / from the wall face plus the gap (walls)
    bracket_max=4.0,          # bracket spacing, ft
    guard_h=36 * IN,          # guards at landings and floor openings (36 in. min)
    bal=1.25 * IN,            # square balusters
    bal_clear=3.75 * IN,      # clear between balusters (a 4 in. sphere must not pass)
    newel=3.5 * IN,
    skirt_t=0.75 * IN,        # painted skirt board on a wall side
    skirt_up=3.5 * IN,        # top of the skirt over the nosing line (vertical)
    stringer_t=1.5 * IN,      # closed, painted stringer on an open side
    soffit=10 * IN,           # underside of a flight below its nosing line (vertical): 2x12 stringers, drywall
    landing_t=10 * IN,        # landing framing + finishes
    headroom=80 * IN,         # 6'-8" from the nosing line / landing
    eye=64 * IN,              # tour viewpoints on the stair: 5'-4" over the tread under them
    gap=0.45,                 # a wall within this of a flight's or landing's edge counts as its side wall (the skirt / deck closes the gap)
)
S = SPEC
RAIL_R = S["rail_d"] / 2


# ------------------------------------------------------------------------------------------------ geometry helpers
class Flight:
    """One flight: n risers, n - 1 treads in its box (the last riser lands on the landing or floor at the box's far end)."""
    def __init__(self, f, sw=0, k=0):
        x0, y0, x1, y1 = f["box"]; d = f["dir"]
        if d == "x+": O, u, v, L, W = (x0, y0), (1, 0), (0, 1), x1 - x0, y1 - y0
        elif d == "x-": O, u, v, L, W = (x1, y0), (-1, 0), (0, 1), x1 - x0, y1 - y0
        elif d == "y+": O, u, v, L, W = (x0, y0), (0, 1), (1, 0), y1 - y0, x1 - x0
        else: O, u, v, L, W = (x0, y1), (0, -1), (1, 0), y1 - y0, x1 - x0
        self.f, self.box, self.dir, self.sw, self.k = f, (x0, y0, x1, y1), d, sw, k
        self.O, self.u, self.v, self.L, self.W = np.array(O, float), np.array(u, float), np.array(v, float), L, W
        self.n = int(f["risers"]); self.z0 = float(f["z0"]); self.z1 = float(f["z1"])
        self.r = (self.z1 - self.z0) / self.n; self.g = L / max(1, self.n - 1)
        # underside below the nosing line: 10 in., or deeper on a steep flight so the back of every tread stays above the soffit
        self.soffit = max(S["soffit"], self.r + S["tread_t"] + S["nose"] * self.r / self.g + 0.12)
        self.poly = box(x0, y0, x1, y1)
        self.rail_pref = f.get("rail")          # "left" / "right" going up: the handrail's side (else chosen from the walls and open sides)
        self.guard = f.get("guard", True)        # False: no guard on an open side (the code official's acceptance): a closed stringer only
        self.join_bottom = self.join_top = False  # the rail runs on from / into the next flight's rail through the landing turn

    def P(self, s, c): return self.O + self.u * s + self.v * c

    def sc(self, x, y):
        p = np.array([x, y]) - self.O
        return float(p @ self.u), float(p @ self.v)

    def nose(self, s):
        """The line through the nosings (z)."""
        return self.z0 + self.r + (s + S["nose"]) * self.r / self.g

    def tread(self, s):
        if s < 0: return self.z0
        if s >= self.L - 1e-9: return self.z1
        return self.z0 + (int(s // self.g) + 1) * self.r

    def under(self, s):
        """Underside of the flight (z) at s."""
        return min(self.nose(min(max(s, 0.0), self.L)), self.z1) - self.soffit

    def outward(self, side): return -self.v if side == 0 else self.v

    def c_of(self, side): return 0.0 if side == 0 else self.W


def ring_polys(lv):
    fl = lv["floor"]
    return Polygon(fl[0], fl[1:]).buffer(0)


class World:
    """Walls (every level's pieces and well walls, absolute z), floors, ceilings and stair solids, for side and headroom tests."""
    def __init__(self, data):
        self.data = data; self.L = data["levels"]
        self.items = []
        for li, lv in enumerate(self.L):
            e = lv.get("elev", 0.0)
            for p in lv["pieces"]:
                try: g = Polygon(p["r"][0], p["r"][1:]).buffer(0)
                except Exception: continue
                if g.is_empty: continue
                self.items.append((prep(g), g, e + p["z0"], e + p["z1"], li))
        self.bounds = np.array([g.bounds for (_, g, *_r) in self.items]) if self.items else np.zeros((0, 4))
        self.zr = np.array([(a, b) for (_, _, a, b, _) in self.items]) if self.items else np.zeros((0, 2))
        self.flights = [Flight(f, k, j) for k, sw in enumerate(data.get("stairways", [])) for j, f in enumerate(sw["flights"])]
        self.landings = [dict(q, sw=k) for k, sw in enumerate(data.get("stairways", [])) for q in sw["landings"]]
        self.floor = [prep(ring_polys(lv)) for lv in self.L]
        self.shell = [prep(Polygon(lv["shell"][0]).buffer(0)) for lv in self.L]
        self.fhole = [prep(unary_union([Polygon(r) for r in lv["floor"][1:]])) if lv["floor"][1:] else None for lv in self.L]
        self.chole = [prep(unary_union([Polygon(r) for r in (lv.get("ceil") or [])[1:]])) if (lv.get("ceil") or [])[1:] else None for lv in self.L]

    def elev(self, li): return self.L[li].get("elev", 0.0)

    def wall_at(self, x, y, z, skip_stairs=True, slabs=True):
        m = (self.bounds[:, 0] <= x) & (self.bounds[:, 2] >= x) & (self.bounds[:, 1] <= y) & (self.bounds[:, 3] >= y) & (self.zr[:, 0] <= z) & (self.zr[:, 1] >= z)
        if not m.any(): return slabs and self.slab_at(x, y, z)
        cut = []
        if skip_stairs:                             # a wall standing under a flight is cut at the flight's underside (the renderer does the same)
            for F in self.flights:
                s, c = F.sc(x, y)
                if -1e-6 <= s <= F.L + 1e-6 and -1e-6 <= c <= F.W + 1e-6 and z > F.under(s) - 0.05: cut.append(F.tread(s))
        pt = Point(x, y)
        for i in np.nonzero(m)[0]:
            if cut and self.items[i][2] < max(cut) - 0.05: continue
            if self.items[i][0].contains(pt): return True
        return slabs and not cut and self.slab_at(x, y, z)

    def slab_at(self, x, y, z):
        """Inside the floor structure between a level's ceiling and the next floor (not at an opening)."""
        pt = None
        for li in range(len(self.L) - 1):
            lv = self.L[li]; a = self.elev(li) + lv.get("h", 8.0); b = self.elev(li + 1)
            if not (a <= z <= b) or "ceil_quads" in lv: continue
            pt = pt or Point(x, y)
            if not self.shell[li].contains(pt): continue
            if not (self.chole[li] and self.chole[li].contains(pt)) or not (self.fhole[li + 1] and self.fhole[li + 1].contains(pt)): return True
        return False

    def wall_dist(self, p, n, z, maxd=0.65, step=0.025, slabs=True):
        """Distance from p along n to the first wall at height z (None if none within maxd)."""
        for t in np.arange(0.0, maxd + 1e-9, step):
            if self.wall_at(p[0] + n[0] * t, p[1] + n[1] * t, z, slabs=slabs): return float(t)
        return None

    def wall_far(self, p, n, z, t0, maxd=0.8, step=0.025):
        """From a wall face at distance t0 along n, the distance to the wall's far face (walls only, not slabs)."""
        t = t0
        while t < maxd and self.wall_at(p[0] + n[0] * t, p[1] + n[1] * t, z, slabs=False): t += step
        return float(t)

    def bulk_at(self, x, y):
        for bk in self.data.get("bulkheads", []):
            b = bk["box"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]: return bk
        return None

    def bulk_z(self, bk, x, y):
        """Underside of the bulkhead at (x, y): a sloped soffit clear+ over the nosing line of the flight under it, from the ceiling it rises out of
        up to its lid (bk['over'] = [stairway, flight]); a flat lid at bk['z'] if it names no flight."""
        if "over" not in bk: return bk["z"]
        F = next((f for f in self.flights if [f.sw, f.k] == list(bk["over"])), None)
        if F is None: return bk["z"]
        s, _ = F.sc(x, y)
        return min(bk["z"], max(bk["zc"] + 0.003, F.nose(min(max(s, 0.0), F.L)) + bk["clear"]))

    def through(self, x, y, za, zb):
        """True where a flight passes up through the slab za..zb at (x, y) (the renderer opens that slab over the flight)."""
        for F in self.flights:
            s, c = F.sc(x, y)
            if -1e-6 <= s <= F.L + 1e-6 and -1e-6 <= c <= F.W + 1e-6 and F.under(s) < zb and F.nose(s) > za - 1.0: return True
        return False

    def surface_below(self, x, y, z):
        """Highest floor, landing, tread or slab top at (x, y) not above z + 0.1."""
        best = None; pt = Point(x, y)
        for li, lv in enumerate(self.L):
            e = self.elev(li)
            if self.floor[li].contains(pt) and e <= z + 0.1: best = e if best is None else max(best, e)
            if li + 1 < len(self.L) and self.shell[li].contains(pt) and not (self.chole[li] and self.chole[li].contains(pt)):
                zt = self.elev(li + 1) - 0.06
                if zt <= z + 0.1: best = zt if best is None else max(best, zt)
        for F in self.flights:
            s, c = F.sc(x, y)
            if 0 <= s <= F.L and 0 <= c <= F.W:
                zt = F.tread(s)
                if zt <= z + 0.1: best = zt if best is None else max(best, zt)
        for q in self.landings:
            b = q["box"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3] and q["z"] <= z + 0.1: best = q["z"] if best is None else max(best, q["z"])
        return best

    def obstruction(self, x, y, z, own=None):
        """Lowest solid over (x, y) above z: slabs, ceilings (sloped attic ceilings too), headers of walls hanging over an opening, other flights and landings."""
        best = None; pt = Point(x, y)

        def take(v):
            nonlocal best
            if v > z + 0.05 and (best is None or v < best): best = v
        for li, lv in enumerate(self.L):
            e = self.elev(li)
            if not self.shell[li].contains(pt): continue
            if "ceil_quads" in lv: take(e + ceil_z(lv, x, y)); continue
            bk = self.bulk_at(x, y)
            if bk and e < bk["z"] < e + lv["h"] + 4: take(self.bulk_z(bk, x, y)); continue
            if li + 1 < len(self.L):
                if self.through(x, y, e + lv["h"], self.elev(li + 1)): continue
                if not (self.chole[li] and self.chole[li].contains(pt)): take(e + lv["h"])
                elif not (self.fhole[li + 1] and self.fhole[li + 1].contains(pt)): take(self.elev(li + 1) - 0.06)
            else: take(e + lv["h"])
        for i, (pg, g, za, zb, li) in enumerate(self.items):
            b = self.bounds[i]
            if not (b[0] <= x <= b[2] and b[1] <= y <= b[3]) or not pg.contains(pt): continue
            if za > z + 0.05:
                hz = za
                if li > 0 and abs(za - self.elev(li)) < 0.01:          # a wall standing over a floor opening: its header comes down to the ceiling below
                    bk = self.bulk_at(x, y)
                    if bk: continue                                     # (over the stair bulkhead it stands on the bulkhead's lid, which governs)
                    hz = self.elev(li - 1) + self.L[li - 1]["h"]
                take(hz)
        for F in self.flights:
            if F is own: continue
            s, c = F.sc(x, y)
            if 0 <= s <= F.L and 0 <= c <= F.W: take(F.under(s))
        for q in self.landings:
            b = q["box"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]: take(q["z"] - S["landing_t"])
        return best


def ceil_z(lv, x, y):
    best = None
    for q in lv.get("ceil_quads", []):
        xs = [p[0] for p in q]; ys = [p[1] for p in q]
        if min(xs) - 1e-6 <= x <= max(xs) + 1e-6 and min(ys) - 1e-6 <= y <= max(ys) + 1e-6:
            A = np.array([[p[0], p[1], 1] for p in q]); co = np.linalg.lstsq(A, np.array([p[2] for p in q]), rcond=None)[0]
            zz = co[0] * x + co[1] * y + co[2]; best = zz if best is None else min(best, zz)
    return best if best is not None else lv["h"]


def runs(flags, xs, minlen=0.3):
    """[(x0, x1, flag)] runs of equal flags along xs (sample centres)."""
    out = []; i = 0; n = len(xs)
    if not n: return out
    step = xs[1] - xs[0] if n > 1 else 0.1
    while i < n:
        j = i
        while j + 1 < n and flags[j + 1] == flags[i]: j += 1
        out.append([xs[i] - step / 2, xs[j] + step / 2, flags[i]]); i = j + 1
    changed = True                                  # merge slivers into their neighbours
    while changed and len(out) > 1:
        changed = False
        for k, r_ in enumerate(out):
            if r_[1] - r_[0] < minlen:
                nb = out[k - 1] if k > 0 else out[k + 1]
                nb[0] = min(nb[0], r_[0]); nb[1] = max(nb[1], r_[1]); out.pop(k); changed = True; break
    m = [out[0]]
    for r_ in out[1:]:
        if r_[2] == m[-1][2]: m[-1][1] = r_[1]
        else: m.append(r_)
    return [tuple(r_) for r_ in m]


# ------------------------------------------------------------------------------------------------ layout
def layout(data):
    """Everything the stairs are made of, in absolute coordinates. Returns dict(flights=[...], landings=[...], guards=[...], parts=[...], notes=[...])."""
    Wd = World(data)
    out = dict(flights=[], landings=[], guards=[], parts=[], notes=[])
    if not Wd.flights: return out
    parts = out["parts"]
    for a, b in zip(Wd.flights, Wd.flights[1:]):                    # one rail through a landing turn: both flights' rails on the same (inside) side
        if a.sw == b.sw and a.rail_pref and a.rail_pref == b.rail_pref: a.join_top = b.join_bottom = True
    for F in Wd.flights:
        out["flights"].append(flight_layout(Wd, F, parts))
        if any(abs(F.z1 - Wd.elev(li)) < 0.02 for li in range(len(Wd.L))):          # a flight arriving at a floor: the floor's edge gets the same flush stair nose
            wbox(parts, "oak", F, F.L - S["nose"], F.L + 0.29, 0.0, F.W, F.z1 - S["tread_t"] + 0.005, F.z1 + 0.004, tag="floor_nose", r=0.03)
            wbox(parts, "oak", F, F.L - S["nose"], F.L - S["nose"] + 0.06, 0.0, F.W, F.z1 - S["nose_face"], F.z1 - S["tread_t"] + 0.01, tag="nose", r=0.01)
    for q in Wd.landings:
        out["landings"].append(landing_layout(Wd, q, parts))
    for li in range(len(Wd.L)):
        out["guards"] += well_guards(Wd, li, parts, out)
    out["links"] = rail_links(Wd, out, parts)
    for bk in data.get("bulkheads", []):
        bulkhead_soffit(Wd, bk, parts)
    out["_world"] = Wd
    return out


def rail_links(Wd, out, parts):
    """The rail piece that carries one flight's handrail on into the next one's through the landing turn (render note 37): level-to-raked, round
    the inside corner of an L turn or round the end of the wall between the flights of a U turn, at least 1-1/2 in. clear of that wall."""
    res = []
    FL = {(fl["sw"], fl["k"]): fl for fl in out["flights"]}
    for a, b in zip(Wd.flights, Wd.flights[1:]):
        if not (a.join_top and b.join_bottom): continue
        ra, rb = FL[(a.sw, a.k)].get("rail"), FL[(b.sw, b.k)].get("rail")
        if not (ra and rb): continue
        A = np.array(ra["pts"][-1], float); Bp = np.array(rb["pts"][0], float)
        ua, ub = a.u, b.u
        plan = []
        if abs(float(ua @ ub)) < 0.5:                                # L turn: the corner where the two rail lines meet, eased with a 2 in. radius
            M = np.array([ua, -ub]).T
            t = np.linalg.solve(M, Bp[:2] - A[:2])
            C = A[:2] + ua * t[0]; rad = 0.16
            p0 = C - ua * rad; p1 = C + ub * rad
            plan = [A[:2], p0] + [(1 - w) ** 2 * p0 + 2 * (1 - w) * w * C + w ** 2 * p1 for w in np.linspace(0, 1, 7)[1:-1]] + [p1, Bp[:2]]
        else:                                                        # U turn: a half circle round the end of the wall between the flights
            sa, sb = float(A[:2] @ ua), float(Bp[:2] @ ua)
            sc = max(sa, sb) + 0.2
            pa = A[:2] + ua * (sc - sa); pb = Bp[:2] + ua * (sc - sb)
            ctr = (pa + pb) / 2; rad = float(np.linalg.norm(pb - pa)) / 2; e0 = (pa - ctr) / max(rad, 1e-9)
            plan = [A[:2], pa] + [ctr + rad * (e0 * math.cos(t_) + ua * math.sin(t_)) for t_ in np.linspace(0, math.pi, 13)[1:-1]] + [pb, Bp[:2]]
        L = np.concatenate([[0.0], np.cumsum([np.linalg.norm(q - p) for p, q in zip(plan, plan[1:])])])
        pts = [[float(q[0]), float(q[1]), float(A[2] + (Bp[2] - A[2]) * (l_ / max(L[-1], 1e-9)))] for q, l_ in zip(plan, L)]
        pts = [p for i_, p in enumerate(pts) if i_ == 0 or np.linalg.norm(np.array(p) - np.array(pts[i_ - 1])) > 1e-4]
        parts.append(dict(t="tube", m="woodl", pts=pts, r=RAIL_R, tag="rail"))
        res.append(dict(sw=a.sw, a=a.k, b=b.k, pts=pts))
    return res


def bulkhead_soffit(Wd, bk, parts):
    """The attic stair bulkhead (render note 49): one solid, drywalled box between the flight's two walls, its underside a sloped soffit
    (World.bulk_z) from the hall ceiling up to its lid, its top the attic's bulkhead top; no ledges, no lid ring."""
    if "over" not in bk: return
    F = next((f for f in Wd.flights if [f.sw, f.k] == list(bk["over"])), None)
    if F is None: return
    x0, y0, x1, y1 = bk["box"]
    ss = [F.sc(x, y)[0] for x, y in ((x0, y0), (x1, y1))]
    s0, s1 = max(min(ss), 0.0) + 0.005, min(max(ss), F.L)
    zs = [(s, Wd.bulk_z(bk, *F.P(s, F.W / 2))) for s in np.linspace(s0, s1, 25)]
    top = bk["top"] - 0.004
    prism(parts, "wall", F, [(s1, top), (s0, top)] + zs, 0.006, F.W - 0.006, tag="bulkhead")


def side_samples(Wd, F, side):
    n = F.outward(side); c = F.c_of(side)
    ss = np.arange(0.05, F.L - 0.0499, 0.1) if F.L > 0.2 else np.array([F.L / 2])
    rows = []
    for s in ss:
        E = F.P(s, c); zt = F.tread(s); zn = F.nose(s)
        lo = Wd.wall_dist(E, n, zt + 0.45)
        hi = Wd.wall_dist(E, n, zn + 2.75)
        sb = Wd.surface_below(*(E + n * 0.35), zt + 0.2)
        drop = zt - sb if sb is not None else 99.0
        if lo is not None and lo <= S["gap"]: kind = "wall" if (hi is not None and hi <= S["gap"]) else "knee"
        elif drop > 0.05: kind = "open"                 # a drop beside the flight (to the floor at its foot, or down the well): balusters
        else: kind = "low"                              # floor or a slab beside it at the tread's height: carried up as a knee wall
        rows.append(dict(s=float(s), kind=kind, gap=lo if (lo is not None and lo <= S["gap"]) else None, hi=hi, drop=drop, zt=zt, zn=zn))
    return ss, rows


def rail_z(F, s): return F.nose(s) + S["rail_top"] - RAIL_R


def rects(g, minw=0.06):
    """An axis-aligned polygon (or several) as rectangles (x0, y0, x1, y1), slivers thinner than minw left out."""
    out = []
    for q in ([g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]):
        if q.is_empty: continue
        xs = sorted(set(round(x, 4) for x, _ in q.exterior.coords) | set(round(x, 4) for h in q.interiors for x, _ in h.coords))
        y0, y1 = q.bounds[1] - 1, q.bounds[3] + 1
        for xa, xb in zip(xs, xs[1:]):
            if xb - xa < minw: continue
            st = q.intersection(box(xa, y0, xb, y1))
            for r in ([st] if st.geom_type == "Polygon" else [r for r in getattr(st, "geoms", []) if r.geom_type == "Polygon"]):
                b = r.bounds
                if b[3] - b[1] >= minw and r.area > 0.9 * (b[2] - b[0]) * (b[3] - b[1]): out.append(b)
    return out


def flight_layout(Wd, F, parts):
    sides = []
    for side in (0, 1):
        ss, rows = side_samples(Wd, F, side)
        sides.append(dict(side=side, rows=rows, runs=runs([r_["kind"] for r_ in rows], list(ss))))
    # the handrail: on a side with an open part (its guard carries it); else the side that needs the least added wall; the right-hand side going up on a tie
    right = 0 if np.cross(np.append(F.u, 0), [0, 0, 1])[:2] @ F.v < 0 else 1           # the right-hand side going up
    order = sorted(sides, key=lambda sd: (0 if any(r_["kind"] == "open" for r_ in sd["rows"]) else 1,
                                          sum(r_["kind"] in ("knee", "low") for r_ in sd["rows"]), 0 if sd["side"] == right else 1))
    rail_side = None
    if F.rail_pref in ("left", "right"): rail_side = (1 - right) if F.rail_pref == "left" else right
    for sd in order:
        if rail_side is not None: break
        if rail_clear(Wd, F, sd): rail_side = sd["side"]; break
    if rail_side is None: rail_side = order[0]["side"]
    FL = dict(sw=F.sw, k=F.k, box=list(F.box), dir=F.dir, risers=F.n, riser=F.r, going=F.g, z0=F.z0, z1=F.z1, width=F.W, rail_side=rail_side, sides=[], rail=None)
    draw_treads(F, parts)
    for sd in sides:
        side = sd["side"]; is_rail = side == rail_side
        FL["sides"].append(dict(side=side, runs=[(round(a, 2), round(b, 2), k) for a, b, k in sd["runs"]]))
        draw_side(Wd, F, sd, is_rail, parts, FL)
    draw_underside(Wd, F, parts)
    fill_under(Wd, F, parts)
    return FL


def fill_under(Wd, F, parts):
    """Where a flight passes low over a floor (less than 6'-6" under it), the space under it is closed down to that floor (no dark cavity)."""
    for li in range(len(Wd.L)):
        e = Wd.elev(li)
        if e >= F.z1 - 0.01: continue
        for rb in rects(ring_polys(Wd.L[li]).intersection(F.poly)):
            if (rb[2] - rb[0]) * (rb[3] - rb[1]) < 0.02: continue
            ss = [F.sc(x, y) for x, y in ((rb[0], rb[1]), (rb[2], rb[3]))]
            s0, s1 = max(0.0, min(q[0] for q in ss)), min(F.L, max(q[0] for q in ss)); c0, c1 = max(0.0, min(q[1] for q in ss)), min(F.W, max(q[1] for q in ss))
            lo_s = [s for s in np.arange(s0, s1 + 1e-9, 0.05) if F.under(s) - e < 6.5 and F.under(s) > e + 0.05]
            if len(lo_s) < 2: continue
            a, b = lo_s[0], lo_s[-1]
            prism(parts, "wall", F, [(a, e - 0.07), (b, e - 0.07), (b, F.under(b) + 0.03), (a, F.under(a) + 0.03)], c0 + 0.01, c1 - 0.01, tag="under")


def rail_clear(Wd, F, sd):
    """The rail line on this side must not run into a wall or another flight / landing."""
    side = sd["side"]; c_r = rail_c(F, side, sd["rows"])
    for r_ in sd["rows"][::2]:
        s = r_["s"]; p = F.P(s, c_r[min(len(c_r) - 1, sd["rows"].index(r_))])
        z = rail_z(F, s)
        for dz in (-RAIL_R, RAIL_R):
            if Wd.wall_at(p[0], p[1], z + dz): return False
        ob = Wd.obstruction(p[0], p[1], z - 0.5, own=F)
        if ob is not None and ob < z + RAIL_R + 0.1: return False
    return True


def rail_c(F, side, rows):
    """Rail centre line (c) per sample: rail_in from the flight's edge on open parts, rail_in plus the gap off the wall elsewhere (so 1-1/2 in. clear)."""
    out = []
    for r_ in rows:
        g = r_["gap"] or 0.0
        d = max(S["rail_in"], RAIL_R + S["rail_wall"] - g + 0.005) if r_["kind"] in ("wall", "knee") else S["rail_in"]
        out.append(d if side == 0 else F.W - d)
    return out


def W3(F, s, c, z):
    p = F.P(s, c); return (float(p[0]), float(p[1]), float(z))


def wbox(parts, mat, F, s0, s1, c0, c1, z0, z1, **kw):
    """An axis-aligned box given in a flight's (s, c) frame."""
    a = F.P(s0, c0); b = F.P(s1, c1)
    parts.append(dict(t="box", m=mat, b=[float(min(a[0], b[0])), float(min(a[1], b[1])), float(z0), float(max(a[0], b[0])), float(max(a[1], b[1])), float(z1)], **kw))


def prism(parts, mat, F, pts, c0, c1, **kw):
    """A polygon in the flight's vertical (s, z) plane, extruded across c0..c1."""
    parts.append(dict(t="prism", m=mat, o=[float(F.O[0]), float(F.O[1])], u=[float(F.u[0]), float(F.u[1])], v=[float(F.v[0]), float(F.v[1])],
                      c=[float(min(c0, c1)), float(max(c0, c1))], p=[[float(a), float(b)] for a, b in pts], **kw))


def draw_treads(F, parts):
    t, nose, nf, rt = S["tread_t"], S["nose"], S["nose_face"], S["riser_t"]
    for i in range(F.n):
        s = i * F.g; zb = F.z0 + i * F.r; zt = zb + F.r
        if i < F.n - 1:
            wbox(parts, "oak", F, s - nose, (i + 1) * F.g, 0.0, F.W, zt - t, zt, tag="tread", r=0.03)          # LVP tread, its flush stair nose rounded over the riser
            wbox(parts, "oak", F, s - nose, s - nose + 0.06, 0.0, F.W, zt - nf, zt - t + 0.01, tag="nose", r=0.01)   # the nose's face, wrapping down
        s_r = s if i < F.n - 1 else s - rt                   # (the top riser stands in front of the landing / floor edge, not in its plane)
        wbox(parts, "oak", F, s_r, s_r + rt, 0.0, F.W, zb - (0.0 if i == 0 else t), zt - (t if i < F.n - 1 else 0.0), tag="riser", r=0.003)   # closed LVP riser


def draw_side(Wd, F, sd, is_rail, parts, FL):
    side = sd["side"]; rows = sd["rows"]; n = F.outward(side); c = F.c_of(side); inward = 1 if side == 0 else -1
    zf_lo = F.z0
    # skirt boards (wall) and closed stringers (open), run by run
    for (a, b, kind) in sd["runs"]:
        gaps = [r_["gap"] for r_ in rows if a - 0.06 <= r_["s"] <= b + 0.06 and r_["gap"] is not None]
        g = max(gaps) if gaps else 0.0
        def beyond(s_, z_):                             # a wall beside the floor / landing past the flight's end (else the skirt stops at the riser: render note 36)
            return kind not in ("wall", "knee") or Wd.wall_at(*F.P(s_, c - inward * (g + 0.06)), z_ + 0.4, skip_stairs=False, slabs=False)
        a = max(a, 0.0) if a > 0.05 else (-0.35 if beyond(-0.3, F.z0) else -S["nose"])
        b = min(b, F.L) if b < F.L - 0.05 else (F.L + 0.35 if beyond(F.L + 0.3, F.z1) else F.L)
        if kind in ("wall", "knee"):
            c0, c1 = (c - inward * (g + 0.03), c + inward * S["skirt_t"])
            mat, top, bot = "trim", S["skirt_up"], 0.95
        else:
            c0, c1 = c, c + inward * S["stringer_t"]
            mat, top, bot = "trim", 0.25, F.soffit
        pts = skirt_poly(F, a, b, top, bot, kind)
        prism(parts, mat, F, pts, c0, c1, tag="skirt" if kind in ("wall", "knee") else "stringer")
        if kind in ("open", "low") and F.z0 - lvl_floor(Wd, F) < 0.05:     # a flight from a floor: painted spandrel under its open side down to the floor
            sp = [(max(a, 0.0), F.z0), (b if b <= F.L else F.L, F.z0), (b if b <= F.L else F.L, F.under(min(b, F.L)) + 0.02), (max(a, 0.0), F.under(max(a, 0.0)) + 0.02)]
            prism(parts, "wall", F, sp, c, c + inward * S["stringer_t"], tag="spandrel")
    if not is_rail:
        return
    # the handrail, continuous over the whole flight, from above the bottom riser to above the top riser
    c_r = rail_c(F, side, rows)
    ks = [r_["kind"] for r_ in rows]
    s_pts = [0.0] + [r_["s"] for r_ in rows] + [F.L]
    c_pts = [c_r[0]] + c_r + [c_r[-1]]
    line = [W3(F, s, cc, rail_z(F, s)) for s, cc in zip(s_pts, c_pts)]
    line = simplify(line)
    end_kind = (sd["runs"][0][2], sd["runs"][-1][2])
    # ends: a return to the wall, or into a newel post
    rail = list(line); newels = []
    for e, kind in ((0, end_kind[0]), (1, end_kind[1])):
        s_e = 0.0 if e == 0 else F.L; cc = c_r[0] if e == 0 else c_r[-1]
        z_e = rail_z(F, s_e)
        if (F.join_bottom if e == 0 else F.join_top):              # carried on through the landing turn into the next flight's rail (rail_links)
            continue
        if kind in ("wall", "knee"):
            g = rows[0 if e == 0 else -1]["gap"] or 0.0
            wall_c = c - inward * g
            ret = elbow(F, s_e, cc, wall_c, z_e, 1 if e == 0 else -1)          # the return bends in over the flight, onto the wall beside it
            rail = (ret[::-1] + rail) if e == 0 else (rail + ret)
        else:
            s_n = (-S["nose"] - S["newel"] / 2 - 0.02) if e == 0 else (F.L + S["newel"] / 2 + 0.02)
            zb = F.tread(-1) if e == 0 else F.z1
            newels.append((s_n, cc, zb, z_e + RAIL_R + 0.3 + (F.r if e == 0 else 0.0)))
            face = W3(F, s_n + (S["newel"] / 2 - 0.01) * (1 if e == 0 else -1), cc, z_e)     # the rail runs into the newel's face
            rail = [face] + rail if e == 0 else rail + [face]
    parts.append(dict(t="tube", m="woodl", pts=[list(p) for p in rail], r=RAIL_R, tag="rail"))
    FL["rail"] = dict(pts=[list(map(float, p)) for p in rail], side=side)
    for (s_n, cc, zb, zt) in newels:
        h = S["newel"] / 2
        wbox(parts, "trim", F, s_n - h, s_n + h, cc - h, cc + h, zb, zt, tag="newel", r=0.012)
        wbox(parts, "trim", F, s_n - h - 0.02, s_n + h + 0.02, cc - h - 0.02, cc + h + 0.02, zt, zt + 0.06, tag="newel", r=0.012)
    FL["newels"] = [list(W3(F, s_n, cc, zb)) + [zt] for (s_n, cc, zb, zt) in newels]
    # knee walls where the side wall stops below the rail (or there is none, but the side is not an open drop): painted, sloped, capped
    knees = []
    for (a, b, kind) in sd["runs"]:
        if kind not in ("knee", "low"): continue
        rr = [r_ for r_ in rows if a - 1e-6 <= r_["s"] <= b + 1e-6]
        if not rr: continue
        thick = 0.0
        for r_ in rr:
            g = r_["gap"] or 0.0
            far = Wd.wall_far(F.P(r_["s"], c), n, r_["zt"] + 0.45, g) if r_["gap"] is not None else 0.33
            thick = max(thick, far)
        thick = 0.33 if thick > 0.55 else max(thick, 0.33)
        hole_d = hole_edge_dist(Wd, F, side, rr)
        a_, b_ = max(a, 0.0), min(b, F.L)
        bot_l = knee_bottom(Wd, F, rr[0], c, n); bot_r = knee_bottom(Wd, F, rr[-1], c, n)
        top = lambda s: F.nose(s) + S["rail_top"] + 0.3
        pts = [(a_, bot_l), (b_, bot_r), (b_, top(b_)), (a_, top(a_))]
        prism(parts, "wall", F, pts, c, c - inward * thick, tag="knee")
        if hole_d is not None and hole_d > thick + 0.01:                # out to the floor opening's edge above the ceiling below (no slot beside it)
            zc = ceiling_under(Wd, F, rr)
            prism(parts, "wall", F, [(a_, max(zc, bot_l)), (b_, max(zc, bot_r)), (b_, top(b_)), (a_, top(a_))], c - inward * thick, c - inward * hole_d, tag="knee")
            thick = hole_d
        prism(parts, "trim", F, [(a_, top(a_)), (b_, top(b_)), (b_, top(b_) + 0.06), (a_, top(a_) + 0.06)], c + inward * 0.02, c - inward * (thick + 0.02), tag="knee_cap")
        knees.append((a_, b_, thick))
        for r_ in rr: r_["gap"] = 0.0
    FL["knees"] = [[round(a, 2), round(b, 2), round(t, 2)] for a, b, t in knees]
    # brackets on the wall / knee runs, at most 4 ft apart and within 1 ft of each end of a run
    br = []
    for (a, b, kind) in sd["runs"]:
        if kind == "open": continue
        a_, b_ = max(a, 0.0), min(b, F.L)
        if b_ - a_ < 0.6: continue
        k = max(2, int(math.ceil((b_ - a_ - 0.8) / S["bracket_max"])) + 1)
        for s in np.linspace(a_ + 0.4, b_ - 0.4, k):
            i = min(range(len(rows)), key=lambda j: abs(rows[j]["s"] - s))
            g = rows[i]["gap"] or 0.0; cc = c_r[i]
            zr = rail_z(F, s); zp = zr - 0.24
            wall_c = c - inward * g
            if not (Wd.wall_at(*F.P(s, wall_c - inward * 0.03), zp) or any(ka <= s <= kb for ka, kb, _ in knees)): continue
            plate = (s, wall_c, zp)
            wbox(parts, "black", F, s - 0.1, s + 0.1, wall_c, wall_c + inward * 0.03, zp - 0.1, zp + 0.1, tag="bracket", r=0.02)
            # the arm: out from the plate, a round bend, up to the rail. No segment shorter than the rod is thick: the old 1/4 in. kinks folded the
            # tube inside out and rendered as dark spots near the camera (render QC 20 Dec)
            arm = [W3(F, s, wall_c + inward * 0.03, zp), W3(F, s, cc - inward * 0.08, zp), W3(F, s, cc - inward * 0.023, zp + 0.023), W3(F, s, cc, zp + 0.08),
                   W3(F, s, cc, zr - RAIL_R + 0.005)]
            if abs(cc - wall_c) < 0.14: arm = [arm[0], W3(F, s, cc, zp), arm[-1]]
            parts.append(dict(t="tube", m="black", pts=[list(p) for p in arm], r=0.018, tag="bracket"))
            br.append(dict(p=list(W3(F, *plate)), rail=list(W3(F, s, cc, zr)), top=list(arm[-1]), wall=list(map(float, F.P(s, wall_c))), n=[float(-n[0]), float(-n[1])]))
    FL["brackets"] = br
    # balusters on the open runs: on the treads, at most bal_clear apart
    bal = []
    for (a, b, kind) in sd["runs"]:
        if kind != "open" or not F.guard: continue
        a_, b_ = max(a, 0.0), min(b, F.L)
        for i in range(F.n - 1):
            t0, t1 = i * F.g, (i + 1) * F.g
            lo, hi = max(t0, a_), min(t1, b_)
            if hi - lo < 0.05: continue
            k = max(1, int(math.ceil((hi - lo) / (S["bal_clear"] + S["bal"]))))
            for j in range(k):
                s = lo + (j + 0.5) * (hi - lo) / k
                ii = min(range(len(rows)), key=lambda q: abs(rows[q]["s"] - s)); cc = c_r[ii]
                zb = F.tread(s); zt = rail_z(F, s) - RAIL_R + 0.01
                h = S["bal"] / 2
                wbox(parts, "trim", F, s - h, s + h, cc - h, cc + h, zb, zt, tag="baluster", r=0.004)
                bal.append([float(v) for v in F.P(s, cc)] + [zb, zt])
    FL["balusters"] = bal


def elbow(F, s, c_from, c_to, z, sgn):
    """Rail return: from the rail line at (s, c_from) round a 2 in. bend and across to the wall at c_to (sgn: -1 at the bottom, +1 at the top)."""
    rad = 0.16; d = 1 if c_to > c_from else -1
    pts = []
    for a in np.linspace(0, math.pi / 2, 5)[1:]:
        ds = sgn * rad * math.sin(a); dc = d * rad * (1 - math.cos(a))
        pts.append(W3(F, s + ds, c_from + dc, z))
    pts.append(W3(F, s + sgn * rad, c_to + (-d) * 0.0, z))
    return pts


def simplify(line, tol=0.004):
    if len(line) < 3: return line
    out = [line[0]]
    for i in range(1, len(line) - 1):
        a = np.array(out[-1]); b = np.array(line[i]); c = np.array(line[i + 1])
        ab = c - a; t = np.clip((b - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
        if np.linalg.norm(a + ab * t - b) > tol: out.append(line[i])
    out.append(line[-1]); return out


def skirt_poly(F, a, b, top, bot, kind):
    """Skirt / stringer outline in the (s, z) plane: parallel to the nosing line, easing onto the floor / landing at each end."""
    zlo, zhi = F.z0, F.z1
    def up(s):
        if s <= 0: return zlo + 0.27 if s < -0.2 else max(zlo + 0.27, F.nose(0) + top + s * F.r / F.g)
        if s >= F.L: return zhi + 0.27 if s > F.L + 0.2 else F.nose(F.L) + top
        return F.nose(s) + top
    def lo(s):
        if s <= 0: return zlo
        if s >= F.L: return zhi
        return max(F.tread(s) - F.r - 0.02, F.nose(s) - bot)
    xs = sorted(set([a, b] + [x for x in (0.0, F.L) if a < x < b] + [x for x in np.arange(0, F.L + 1e-9, F.g) if a < x < b]))
    top_pts = [(x, up(x)) for x in xs]
    bot_pts = []
    for x in xs[::-1]:
        bot_pts.append((x, lo(x)))
    if kind in ("open", "low"):
        bot_pts = [(x, min(lo(x), F.under(min(max(x, 0), F.L)))) for x in xs[::-1]]
    return top_pts + bot_pts


def lvl_floor(Wd, F):
    """Elevation of the floor the flight starts from (a level's floor, or its landing)."""
    for li in range(len(Wd.L)):
        if abs(Wd.elev(li) - F.z0) < 0.05: return Wd.elev(li)
    return -99.0


def knee_bottom(Wd, F, r_, c, n):
    if r_["kind"] == "knee":                        # from the top of the wall below (slabs not counted: the knee starts at the wall's top)
        z = r_["zt"] + 0.45; p = F.P(r_["s"], c - 0.0)
        while z < r_["zn"] + 4 and (Wd.wall_dist(p, n, z, slabs=False) or 9) <= S["gap"]: z += 0.05
        return z - 0.1
    return r_["zt"] - 0.4


def ceiling_under(Wd, F, rr):
    """The ceiling of the level the flight's side passes (the bottom of an extension out to the opening's edge)."""
    zs = []
    for li, lv in enumerate(Wd.L):
        e = Wd.elev(li)
        if any(e < r_["zn"] < e + lv["h"] + 1.2 for r_ in rr): zs.append(e + lv["h"])
    return min(zs) if zs else rr[0]["zt"]


def hole_edge_dist(Wd, F, side, rr):
    """Distance out from the flight's side to the edge of the floor opening above it (where that edge is within 0.7 ft), else None."""
    n = F.outward(side); c = F.c_of(side); ds = []
    for r_ in rr:
        p = F.P(r_["s"], c)
        for li in range(len(Wd.L)):
            fh = Wd.fhole[li]
            if fh is None or not (Wd.elev(li) - 1.5 < r_["zn"] + 2.5 < Wd.elev(li) + Wd.L[li]["h"]): continue
            for t in np.arange(0.0, 0.71, 0.02):
                q = Point(p[0] + n[0] * t, p[1] + n[1] * t)
                if not fh.contains(q):
                    if t > 0.02: ds.append(t)
                    break
    return max(ds) if ds else None


def draw_underside(Wd, F, parts):
    """Drywall soffit under the flight (for a flight from a floor it closes against the spandrels / walls)."""
    prism(parts, "wall", F, [(0.0, F.under(0.0)), (F.L, F.under(F.L)), (F.L, F.under(F.L) + 0.08), (0.0, F.under(0.0) + 0.08)], 0.0, F.W, tag="soffit")


class Edge:
    def __init__(self, a, b): self.a = np.array(a, float); self.b = np.array(b, float); self.L = float(np.linalg.norm(self.b - self.a)); self.u = (self.b - self.a) / max(self.L, 1e-9)


def landing_layout(Wd, q, parts):
    """Landing deck (LVP, flush nose where a flight goes down from it), its framing, and guards on open edges."""
    x0, y0, x1, y1 = q["box"]; z = q["z"]
    # the deck runs to a wall that stands within `gap` of an edge
    ext = [x0, y0, x1, y1]
    for k, (nx, ny) in enumerate(((-1, 0), (0, -1), (1, 0), (0, 1))):
        pts = ([(x0, y) for y in np.linspace(y0 + 0.2, y1 - 0.2, 6)] if k == 0 else [(x, y0) for x in np.linspace(x0 + 0.2, x1 - 0.2, 6)] if k == 1
               else [(x1, y) for y in np.linspace(y0 + 0.2, y1 - 0.2, 6)] if k == 2 else [(x, y1) for x in np.linspace(x0 + 0.2, x1 - 0.2, 6)])
        ds = [Wd.wall_dist(p, (nx, ny), z + 0.5) for p in pts]
        ds = [d for d in ds if d is not None and d <= S["gap"]]
        if len(ds) >= 3:
            d = min(ds)
            if k == 0: ext[0] = x0 - d
            elif k == 1: ext[1] = y0 - d
            elif k == 2: ext[2] = x1 + d
            else: ext[3] = y1 + d
    bx = ext
    parts.append(dict(t="box", m="oak", b=[bx[0], bx[1], z - S["tread_t"], bx[2], bx[3], z], tag="landing", r=0.01))
    # framing under it: solid down to the floor where a floor is below and it is low; else a framed slab with a drywall soffit
    parts.append(dict(t="box", m="wall", b=[bx[0], bx[1], z - S["landing_t"], bx[2], bx[3], z - S["tread_t"]], tag="landing_frame", r=0.004))
    deck = box(*bx)
    for li in range(len(Wd.L)):                                         # over a floor and low: closed down to that floor (no dark cavity under it)
        e = Wd.elev(li)
        if not (e < z - S["landing_t"] and z - e < 7.0): continue
        lv = Wd.L[li]
        for b in rects(ring_polys(lv).intersection(deck)):
            if (b[2] - b[0]) * (b[3] - b[1]) < 0.02: continue
            parts.append(dict(t="box", m="wall", b=[b[0], b[1], e - 0.07, b[2], b[3], z - S["landing_t"] + 0.01], tag="landing_frame", r=0.004))   # (down over the floor boards' cut edge)
    # a level skirt board along the landing's walls, joining the flights' skirts (no base on stair walls, render notes 36, 40)
    strips = []
    for k in range(4):
        hz = k in (1, 3)
        a0, a1 = (bx[0], bx[2]) if hz else (bx[1], bx[3])
        w = bx[k]; o = -1 if k in (0, 1) else 1                          # the edge's coordinate and the way out of the deck
        on = []
        for t in np.arange(a0 + 0.05, a1 - 0.0499, 0.1):
            qq = (t, w + o * 0.05) if hz else (w + o * 0.05, t)
            on.append(bool(Wd.wall_at(qq[0], qq[1], z + 0.15, skip_stairs=False, slabs=False)))
        for (t0, t1, f_) in runs(on, list(np.arange(a0 + 0.05, a1 - 0.0499, 0.1)), minlen=0.15):
            if not f_: continue
            t0, t1 = max(t0, a0), min(t1, a1)
            d0, d1 = sorted((w, w - o * S["skirt_t"]))
            strips.append(box(t0, d0, t1, d1) if hz else box(d0, t0, d1, t1))
    if strips:
        g = unary_union(strips)
        for F in Wd.flights:                                             # where a flight's own skirt runs on over the landing, it carries on from there
            for s_e, sg in ((F.L, 1), (0.0, -1)):
                if abs((F.z1 if sg > 0 else F.z0) - z) > 0.05: continue
                pa, pb = F.P(s_e - sg * 0.05, -0.6), F.P(s_e + sg * 0.36, F.W + 0.6)
                g = g.difference(box(min(pa[0], pb[0]), min(pa[1], pb[1]), max(pa[0], pb[0]), max(pa[1], pb[1])))
        for r in rects(g, minw=0.03):
            parts.append(dict(t="box", m="trim", b=[r[0], r[1], z - 0.002, r[2], r[3], z + 0.27], tag="skirt", r=0.004))
    # nosing where a flight goes down from this landing
    for F in Wd.flights:
        if abs(F.z1 - z) < 0.05:
            pe = F.P(F.L, 0); pe2 = F.P(F.L, F.W)
            if x0 - 0.05 <= (pe[0] + pe2[0]) / 2 <= x1 + 0.05 and y0 - 0.05 <= (pe[1] + pe2[1]) / 2 <= y1 + 0.05:
                wbox(parts, "oak", F, F.L - S["nose"], F.L + 0.29, 0.0, F.W, z - S["tread_t"] + 0.005, z + 0.004, tag="landing_nose", r=0.03)
                wbox(parts, "oak", F, F.L - S["nose"], F.L - S["nose"] + 0.06, 0.0, F.W, z - S["nose_face"], z - S["tread_t"] + 0.01, tag="nose", r=0.01)
    return dict(box=list(q["box"]), deck=list(bx), z=z)


def well_guards(Wd, li, parts, out):
    """36 in. guards along each floor opening's edge where the floor beside it is open (no wall, no flight arriving, no knee wall)."""
    lv = Wd.L[li]; e = Wd.elev(li); res = []
    holes = lv["floor"][1:]
    if not holes: return res
    nv = lv["nav"]; rows = nv["rows"]
    def free(x, y):
        i = int((x - nv["x0"]) / nv["cell"]); j = int((y - nv["y0"]) / nv["cell"])
        return 0 <= j < len(rows) and 0 <= i < len(rows[0]) and rows[j][i] == "1"
    ends = []
    for F in Wd.flights:
        if abs(F.z1 - e) < 0.05: ends.append(LineString([tuple(F.P(F.L, 0)), tuple(F.P(F.L, F.W))]))
    for ring in holes:
        n_ = len(ring)
        area = 0.5 * sum(ring[i][0] * ring[(i + 1) % n_][1] - ring[(i + 1) % n_][0] * ring[i][1] for i in range(n_))
        for i in range(n_):
            a = np.array(ring[i], float); b = np.array(ring[(i + 1) % n_], float)
            L = float(np.linalg.norm(b - a))
            if L < 0.3: continue
            u = (b - a) / L
            nrm = np.array([u[1], -u[0]]) if area > 0 else np.array([-u[1], u[0]])      # out of the hole, onto the floor
            ts = np.arange(0.1, L - 0.05, 0.1); flags = []
            for t in ts:
                p = a + u * t; q = p + nrm * 0.45
                wall = Wd.wall_dist(p, nrm, e + 1.5, maxd=0.35) is not None
                arrive = any(seg.distance(Point(*p)) < 0.35 for seg in ends)
                stair_side = ls_ok(Wd, p, e)
                flags.append("g" if (not wall and not arrive and not stair_side and free(*q)) else "-")
            why = {"wall": 0, "arrival": 0, "stair side": 0, "no floor beside (nav)": 0, "guard": 0}
            for t in ts:
                p = a + u * t; q = p + nrm * 0.45
                k_ = ("wall" if Wd.wall_dist(p, nrm, e + 1.5, maxd=0.35) is not None else "arrival" if any(seg.distance(Point(*p)) < 0.35 for seg in ends)
                      else "stair side" if ls_ok(Wd, p, e) else "no floor beside (nav)" if not free(*q) else "guard")
                why[k_] += 1
            out.setdefault("guard_log", []).append(dict(level=li, a=[round(float(v), 2) for v in a], b=[round(float(v), 2) for v in b], why={k: v for k, v in why.items() if v}))
            for (t0, t1, fl) in runs(flags, list(ts), minlen=0.25):
                if fl != "g" or t1 - t0 < 0.4: continue
                pa = a + u * max(t0, 0.0); pb = a + u * min(t1, L)
                guard_parts(parts, pa, pb, nrm, e)
                res.append(dict(level=li, a=[float(v) for v in pa], b=[float(v) for v in pb], z=e, h=S["guard_h"]))
    return res


def ls_ok(Wd, p, e):
    """True where a knee wall / stringer already guards this point of an opening's edge (within 0.5 ft of a flight's side above this floor)."""
    for F in Wd.flights:
        s, c = F.sc(*p)
        if -0.1 <= s <= F.L + 0.1 and -0.55 <= c <= F.W + 0.55 and F.nose(min(max(s, 0), F.L)) + S["rail_top"] > e + S["guard_h"] - 0.2 and F.tread(min(max(s, 0), F.L)) < e + 0.5 and (c < 0.05 or c > F.W - 0.05):
            return True
    return False


def guard_parts(parts, pa, pb, nrm, z):
    """Shoe rail, square balusters, a 36 in. cap rail and newels at both ends, set 0.1 ft back from the opening's edge."""
    u = (pb - pa) / max(np.linalg.norm(pb - pa), 1e-9); L = float(np.linalg.norm(pb - pa))
    off = nrm * 0.12
    a = pa + off; b = pb + off
    def bx(m, p0, p1, w, z0, z1, tag):
        lo = np.minimum(p0, p1) - w / 2 * np.abs(np.array([u[1], u[0]])); hi = np.maximum(p0, p1) + w / 2 * np.abs(np.array([u[1], u[0]]))
        parts.append(dict(t="box", m=m, b=[float(lo[0]), float(lo[1]), z0, float(hi[0]), float(hi[1]), z1], tag=tag, r=0.006))
    bx("trim", a, b, 0.29, z, z + 0.12, "shoe")
    bx("woodl", a, b, 0.23, z + S["guard_h"] - 0.12, z + S["guard_h"], "cap")
    for p in (a, b):
        h = S["newel"] / 2
        parts.append(dict(t="box", m="trim", b=[float(p[0] - h), float(p[1] - h), z, float(p[0] + h), float(p[1] + h), z + S["guard_h"] + 0.3], tag="newel", r=0.012))
    k = max(1, int(math.ceil(L / (S["bal_clear"] + S["bal"]))))
    for i in range(1, k):
        p = a + u * L * i / k; h = S["bal"] / 2
        parts.append(dict(t="box", m="trim", b=[float(p[0] - h), float(p[1] - h), z + 0.12, float(p[0] + h), float(p[1] + h), z + S["guard_h"] - 0.12], tag="baluster", r=0.004))


# ------------------------------------------------------------------------------------------------ headroom
def headroom(Wd, F, ds=0.2):
    """Headroom profile of a flight: for each s, the lowest obstruction over the walking width (absolute z) and the clear height over the nosing line."""
    prof = []
    for s in np.arange(0.0, F.L + 1e-9, ds):
        zn = F.nose(min(s, F.L)) if s > 0 else F.nose(0.0)
        worst = None
        for c in np.linspace(0.3, F.W - 0.3, 5):          # the walking width, clear of the handrail zone
            p = F.P(s, c)
            ob = Wd.obstruction(p[0], p[1], zn, own=F)
            if ob is not None and (worst is None or ob < worst[0]): worst = (ob, float(c))
        prof.append(dict(s=float(s), zn=float(zn), ob=None if worst is None else float(worst[0]), clear=None if worst is None else float(worst[0] - zn),
                         at=list(map(float, F.P(s, worst[1]))) if worst else list(map(float, F.P(s, F.W / 2)))))
    return prof


def landing_headroom(Wd, q):
    x0, y0, x1, y1 = q["box"]; best = None
    for x in np.linspace(x0 + 0.25, x1 - 0.25, 6):
        for y in np.linspace(y0 + 0.25, y1 - 0.25, 6):
            ob = Wd.obstruction(x, y, q["z"])
            if ob is not None and (best is None or ob - q["z"] < best[0]): best = (ob - q["z"], [float(x), float(y)])
    return best


# ------------------------------------------------------------------------------------------------ Blender
def draw(B, parts, dz=0.0, F_=0.3048):
    """Add the parts to a pano_geom.Builder (z shifted by -dz: the scene's base level elevation)."""
    from pano_geom import T
    for p in parts:
        B.tag = "stair_" + p.get("tag", "")
        if p["t"] == "box":
            b = p["b"]
            B.rbox(p["m"], b[0], b[1], b[2] - dz, b[3], b[4], b[5] - dz, r=p.get("r", 0.006), seg=2 if p.get("r", 0) >= 0.02 else 1)
        elif p["t"] == "tube":                                           # drawn in a frame along its run, so the wood grain runs along the rail
            P_ = np.array(p["pts"], float); d_ = P_[-1, :2] - P_[0, :2]; a_ = math.atan2(d_[1], d_[0]) if np.hypot(*d_) > 1e-6 else 0.0
            c_, s_ = math.cos(-a_), math.sin(-a_)
            loc = [(c_ * q[0] - s_ * q[1], s_ * q[0] + c_ * q[1], q[2] - dz) for q in P_]
            from pano_geom import Rz
            B.push(Rz(a_)); B.tube(p["m"], loc, p["r"], 14 if p["r"] > 0.05 else 8); B.pop()
        elif p["t"] == "prism":
            o, u = p["o"], p["u"]
            w = (u[1], -u[0])                                            # local z = u x z_up: a proper rotation
            sgn = p["v"][0] * w[0] + p["v"][1] * w[1]
            c0, c1 = sorted((p["c"][0] * sgn, p["c"][1] * sgn))
            M = np.array([[u[0], 0, w[0], o[0]], [u[1], 0, w[1], o[1]], [0, 1, 0, -dz], [0, 0, 0, 1.0]])
            pts = p["p"]
            area = 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
            if area < 0: pts = pts[::-1]
            if abs(area) < 1e-6: continue
            B.push(M)
            B.poly(p["m"], [pts], c0, c1)
            B.pop()


def rounded(p, nd=3):
    """A part with its numbers rounded (for the JSON the web viewer reads)."""
    def r(v):
        if isinstance(v, (list, tuple)): return [r(x) for x in v]
        if isinstance(v, (float, np.floating)): return round(float(v), nd)
        return v
    return {k: r(v) for k, v in p.items()}


def zmin(p):
    if p["t"] == "box": return p["b"][2]
    if p["t"] == "tube": return min(q[2] for q in p["pts"]) - p["r"]
    return min(q[1] for q in p["p"])


def zmax(p):
    if p["t"] == "box": return p["b"][5]
    if p["t"] == "tube": return max(q[2] for q in p["pts"]) + p["r"]
    return max(q[1] for q in p["p"])


def head_lanes(Wd, F, ds=0.25):
    """For the web viewer: along the flight, the lowest solid over three walking lanes (c = 0.35 ft, the middle, W - 0.35 ft), absolute z."""
    out = []
    for s in np.arange(0.0, F.L + 1e-9, ds):
        zn = F.tread(s)
        row = [round(float(s), 2)]
        for c in (0.35, F.W / 2, F.W - 0.35):
            p = F.P(s, c); ob = Wd.obstruction(p[0], p[1], zn, own=F)
            row.append(round(float(ob), 2) if ob is not None else None)
        out.append(row)
    return out
