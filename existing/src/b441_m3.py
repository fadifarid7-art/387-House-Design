"""441 Baird St: the mechanical set's picture sheets (called from b441_m.py, which passes itself in as m).

MB-401  the two stacked mech. closets drawn as built: a plan of each
MB-402  the section through both closets, and the same thing in 3D (cut open)
MB-501  3D: the two condensers under the deck
MB-502  3D: Apt A's ducts and registers (first floor + basement)
MB-503  3D: Apt B's ducts and registers (second floor)

Everything is drawn from the same numbers as the plans (b441_mr.py): nothing here is placed by eye. Drawn frame: x west, y south, z up
(ft over the first floor)."""
import math

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle, Polygon as MPoly

import b441_mq as mq
import b441_mr as mr
from common import INK, GREY

WOOD, WOOD_E = "#ead9b6", "#8a6a3a"
GYP, GYP_E = "#f1f2f4", "#8d949c"
STEEL, STEEL_E = "#e3e6ea", "#4a4f57"
EARTH, EARTH_E = "#ddd3bd", "#b9ad92"
PVC_F = "#fbfbf8"
F2Z = 9.0                                            # the second floor over the first (8'-0" ceiling + the 1 ft floor)


def shade(col, k):
    """A colour lit by k (0 dark side to 1 facing the light)."""
    r, g, b = to_rgb(col); f = .74 + .26 * max(0.0, min(1.0, k))
    return (r * f, g * f, b * f)


class Scene:
    """A painter's-algorithm drawing in true axonometric: faces and lines sorted back to front, faces lit from the upper left."""
    def __init__(self, bg, az=32, el=30):
        a, e = math.radians(az), math.radians(el)
        self.bg = bg; self.d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        self.r = np.array([-math.sin(a), math.cos(a), 0.0]); self.up = np.cross(self.d, self.r)
        L = self.d * .55 - self.r * .55 + self.up * .65; self.L = L / np.linalg.norm(L)
        self.items = []; self.texts = []; self.names = []; self.ox = self.oy = 0.0; self.sc = 1.0

    def P(self, p):
        p = np.array(p, float); return (self.ox + p @ self.r * self.sc, self.oy + p @ self.up * self.sc)

    def face(self, pts, fc, ec=STEEL_E, lw=.35, alpha=1.0, cull=True, z=0.0, lit=True, hatch=None, gid=None):
        pts = np.array(pts, float); n = np.cross(pts[1] - pts[0], pts[2] - pts[0]); ln = np.linalg.norm(n)
        if ln < 1e-12: return
        n = n / ln
        if n @ self.d < 0:
            if cull: return
            n = -n
        if lit: fc = shade(fc, .5 + .5 * (n @ self.L))
        self.items.append((float(pts.mean(0) @ self.d) + z, "f", pts, dict(fc=fc, ec=ec if ec is not None else fc, lw=lw, alpha=alpha, hatch=hatch, gid=gid)))

    def box(self, x0, y0, z0, x1, y1, z1, fc, ec=STEEL_E, lw=.35, alpha=1.0, sides=None, z=0.0, cull=True):
        F = {"bottom": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], "top": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
             "y0": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "y1": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
             "x0": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], "x1": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]}
        for k, f in F.items():
            if sides is None or k in sides: self.face(f, fc, ec, lw, alpha, z=z, cull=cull)

    def tube(self, p0, p1, r, fc, ec=STEEL_E, n=10, lw=.35, alpha=1.0, caps=True, z=0.0):
        """A round pipe or duct from p0 to p1: lit facets, its two outline edges and its end caps."""
        p0, p1 = np.array(p0, float), np.array(p1, float); a = p1 - p0; ln = np.linalg.norm(a)
        if ln < 1e-6: return
        a = a / ln; u = np.cross(a, [0, 0, 1.0])
        if np.linalg.norm(u) < 1e-6: u = np.array([1.0, 0, 0])
        u = u / np.linalg.norm(u); v = np.cross(a, u)
        ring = [(math.cos(t) * u + math.sin(t) * v) * r for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        for i in range(n):
            j = (i + 1) % n; self.face([p0 + ring[i], p0 + ring[j], p1 + ring[j], p1 + ring[i]], fc, None, .2, alpha, z=z)
        s = np.cross(a, self.d)
        if np.linalg.norm(s) > 1e-6:
            s = s / np.linalg.norm(s) * r
            for sg in (1, -1): self.line([p0 + sg * s, p1 + sg * s], color=ec, lw=lw, z=z + .02, solid_capstyle="butt")
        if caps:
            self.face([p0 + q for q in ring[::-1]], fc, ec, lw, alpha, z=z); self.face([p1 + q for q in ring], fc, ec, lw, alpha, z=z)

    def pipe(self, pts, r, fc, ec=STEEL_E, n=10, lw=.35, alpha=1.0, z=0.0):
        """A run of pipe through several points; a ball at each turn stands for the elbow."""
        pts = [np.array(p, float) for p in pts]
        for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            u = (b - a) / max(np.linalg.norm(b - a), 1e-9)                    # run each piece on by the pipe's radius at a turn, so the corner closes
            self.tube(a - u * (r * .9 if i else 0), b + u * (r * .9 if i < len(pts) - 2 else 0), r, fc, ec, n, lw, alpha, z=z)

    def cyl(self, cx, cy, z0, z1, r, fc, ec=STEEL_E, n=24, lw=.35, alpha=1.0, z=0.0):
        self.tube((cx, cy, z0), (cx, cy, z1), r, fc, ec, n, lw, alpha, z=z)

    def line(self, pts, z=0.0, **kw):
        pts = np.array(pts, float); self.items.append((float(pts.mean(0) @ self.d) + z, "l", pts, kw))

    def mesh(self, x0, x1, y0, y1, zf, fc, ec, step=1.5, lw=.2, alpha=1.0, z=0.0):
        """A surface z = zf(x, y) as small lit quads (so the painter's order holds)."""
        xs = np.linspace(x0, x1, max(2, int(round(abs(x1 - x0) / step)) + 1)); ys = np.linspace(y0, y1, max(2, int(round(abs(y1 - y0) / step)) + 1))
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                q = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
                self.face([(x, y, zf(x, y)) for x, y in q], fc, ec, lw, alpha, cull=False, z=z)

    def fit(self, x0, y0, x1, y1):
        """Scale and place the scene so everything in it fills the box (inches on the sheet)."""
        self.ox = self.oy = 0.0; self.sc = 1.0
        pts = np.array([self.P(p) for _d, _k, ps, _kw in self.items for p in ps])
        w, h = np.ptp(pts[:, 0]), np.ptp(pts[:, 1]); s = min((x1 - x0) / w, (y1 - y0) / h)
        self.sc = s; self.ox = x0 - pts[:, 0].min() * s + ((x1 - x0) - w * s) / 2; self.oy = y0 - pts[:, 1].min() * s + ((y1 - y0) - h * s) / 2
        return s

    def draw(self):
        for _dp, kind, pts, kw in sorted(self.items, key=lambda t: t[0]):
            q = [self.P(p) for p in pts]
            if kind == "f": self.bg.add_patch(MPoly(q, closed=True, joinstyle="round", **kw))
            else: self.bg.plot([a[0] for a in q], [a[1] for a in q], **kw)
        for p, t, kw in self.texts: self.bg.text(*self.P(p), t, **kw)

    def arrow(self, p, q, col, lw=.9, head=.35):
        self.bg.annotate("", xy=self.P(q), xytext=self.P(p), arrowprops=dict(arrowstyle=f"-|>,head_length={head},head_width={head / 2}", color=col, lw=lw), zorder=30)

    def text(self, p, t, fs=4.6, col=INK, ha="center", bold=False, rot=0, halo=None, gid=None):
        """Text at a point of the model (drawn with the scene, after it is fitted)."""
        self.texts.append((p, t, dict(fontsize=fs, color=col, ha=ha, va="center", fontweight="bold" if bold else "normal", linespacing=1.12, rotation=rot, zorder=40,
                                      path_effects=halo or [], gid=gid)))

    def place_names(self, fs=4.3, col="#8a9199"):
        """The rooms' names, each on a clear piece of its own floor: called last, so it keeps off the walls, the ducts, the leaders and the
        other labels already drawn. A room with no clear piece of floor gets no name (its registers' labels name it)."""
        from matplotlib.text import Annotation
        from shapely.geometry import LineString, Point, Polygon, box as sbox
        from shapely.strtree import STRtree
        bg = self.bg; fig = bg.figure; rd = fig.canvas.get_renderer(); G = []
        for a in bg.patches:
            if a.get_gid() == "floor": continue
            if isinstance(a, Circle): G.append(Point(a.center).buffer(a.radius)); continue
            v = a.get_xy() if hasattr(a, "get_xy") else None
            if v is not None and len(v) >= 3: G.append(Polygon(v).buffer(0))
        for a in bg.lines:
            v = a.get_xydata()
            if len(v) > 1: G.append(LineString(v))
        for t in bg.texts:
            if isinstance(t, Annotation):
                if t.arrow_patch is not None: G.append(LineString([t.xyann, t.xy]))
                continue
            if not t.get_text().strip(): continue
            e = t.get_window_extent(rd); G.append(sbox(e.x0 / fig.dpi, e.y0 / fig.dpi, e.x1 / fig.dpi, e.y1 / fig.dpi))
        G = [g_ for g_ in G if not g_.is_empty]; tree = STRtree(G)
        for (x0, y0, x1, y1), z, name in self.names:
            t = bg.text(0, 0, name, fontsize=fs, color=col, ha="center", va="center", zorder=40, gid="floor")
            e = t.get_window_extent(rd); w, h = e.width / fig.dpi + .05, e.height / fig.dpi + .04
            room = Polygon([self.P((x0, y0, z)), self.P((x1, y0, z)), self.P((x1, y1, z)), self.P((x0, y1, z))]).buffer(0)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; best = None
            for xi in np.arange(x0 + .3, x1 - .29, .25):
                for yi in np.arange(y0 + .3, y1 - .29, .25):
                    px, py = self.P((xi, yi, z)); b = sbox(px - w / 2, py - h / 2, px + w / 2, py + h / 2)
                    if not room.contains(b): continue
                    if any(G[i].intersects(b) for i in tree.query(b)): continue
                    dd = (xi - cx) ** 2 + (yi - cy) ** 2
                    if best is None or dd < best[0]: best = (dd, px, py)
            if best is None: t.remove(); continue
            t.set_position(best[1:]); e = sbox(best[1] - w / 2, best[2] - h / 2, best[1] + w / 2, best[2] + h / 2)
            G.append(e); tree = STRtree(G)

    def row_notes(self, notes, xa, xb, ytop, ybot, fs=4.5):
        """Labels in a row above ("T") and a row below ("B") the model, in the order of their points, each with a leader."""
        for sd in ("T", "B"):
            items = sorted([n_ for n_ in notes if n_[1] == sd], key=lambda n_: self.P(n_[0])[0])
            if not items: continue
            w = (xb - xa) / len(items)
            for i, (anchor, _s, t, col, bold) in enumerate(items):
                x = xa + w * (i + .5); ax_, ay_ = self.P(anchor); h = (t.count("\n") + 1) * fs * .0185
                y = ytop if sd == "T" else ybot
                self.bg.text(x, y, t, fontsize=fs, color=col, ha="center", va="top" if sd == "T" else "bottom", fontweight="bold" if bold else "normal", linespacing=1.15, zorder=40)
                ye = y - h - .03 if sd == "T" else y + h + .03
                self.bg.plot([x, ax_], [ye, ay_], color="#5b6168", lw=.35, zorder=39); self.bg.add_patch(Circle((ax_, ay_), .022, fc="#5b6168", ec="none", zorder=39))

    def margin_notes(self, notes, xl, xr, ytop, ybot, fs=4.9, gap=.09):
        """Labels stacked in the left and right margins, each with a leader to its point: notes = [(anchor, side, text, colour, bold)].
        Returns the lowest y used on each side."""
        low = {}
        for sd in ("L", "R"):
            items = sorted([n_ for n_ in notes if n_[1] == sd], key=lambda n_: -self.P(n_[0])[1])
            hs = [(t.count("\n") + 1) * fs * .0185 for _a, _s, t, _c, _b in items]
            want = [self.P(a)[1] for a, *_ in items]; ys = []
            y = ytop
            for h, w_ in zip(hs, want):                                   # top down: as near its point as the ones above allow
                yc = min(y - h / 2, w_); ys.append(yc); y = yc - h / 2 - gap
            y = ybot
            for i in range(len(items) - 1, -1, -1):                       # then pushed back up off the bottom
                yc = max(ys[i], y + hs[i] / 2); ys[i] = yc; y = yc + hs[i] / 2 + gap
            for (anchor, _s, t, col, bold), yc in zip(items, ys):
                ax_, ay_ = self.P(anchor); x = xl if sd == "L" else xr
                self.bg.text(x, yc, t, fontsize=fs, color=col, ha="right" if sd == "L" else "left", va="center", fontweight="bold" if bold else "normal",
                             linespacing=1.15, zorder=40)
                self.bg.plot([x + (.05 if sd == "L" else -.05), ax_], [yc, ay_], color="#5b6168", lw=.35, zorder=39)
                self.bg.add_patch(Circle((ax_, ay_), .022, fc="#5b6168", ec="none", zorder=39))
            low[sd] = min(ys) - hs[ys.index(min(ys))] / 2 if ys else ytop
        return low


def rf(y):
    """The roof's underside over the first floor (ft)."""
    return F2Z + mr.roof2(y)


# ---------------------------------------------------------------------------------------------- the two stacked closets, cut open
def furnace3d(sc, m, f, z0, z1, col=STEEL):
    """A furnace cabinet with its front (east, to the hall) drawn: two door panels, the louvres and the maker's plate."""
    sc.box(f[0], f[1], z0, f[2], f[3], z1, col, STEEL_E, .45)
    x = f[0] - .004; y0, y1 = f[1] + .06, f[3] - .06; zm = z0 + (z1 - z0) * .52
    for a, b in ((z0 + .06, zm - .03), (zm + .03, z1 - .06)):
        sc.line([(x, y0, a), (x, y1, a), (x, y1, b), (x, y0, b), (x, y0, a)], color=STEEL_E, lw=.35, z=.05)
    for i in range(5):
        zz = z0 + .22 + i * .09; sc.line([(x, y0 + .15, zz), (x, y1 - .15, zz)], color="#7a8088", lw=.3, z=.06)
    sc.face([(x, y0 + .3, zm + .25), (x, y1 - .3, zm + .25), (x, y1 - .3, zm + .5), (x, y0 + .3, zm + .5)], "#c9ced4", STEEL_E, .25, cull=False, z=.06, lit=False)


def heater3d(sc, m, c, z0):
    """A 50 gal power-vent water heater: pan, stand, tank with its bands, the blower on top, the gas valve and the relief pipe."""
    x, y = c
    sc.cyl(x, y, z0, z0 + .17, mr.PAN_R, "#dfe6ee", "#3f7fbf", lw=.5)
    sc.cyl(x, y, z0 + .02, z0 + .5, mr.WH_R - .12, "#8d949c", STEEL_E)
    sc.cyl(x, y, z0 + .5, z0 + 5.0, mr.WH_R, "#f4f4f1", STEEL_E, lw=.5)
    for zz in (.62, 4.88):                                                 # the jacket's top and bottom bands
        ring = [(x + math.cos(t) * (mr.WH_R + .004), y + math.sin(t) * (mr.WH_R + .004), z0 + zz) for t in np.linspace(math.pi * .55, math.pi * 1.75, 24)]
        sc.line(ring, color="#9aa1a9", lw=.35, z=.08)
    sc.box(x - .38, y - .32, z0 + 5.0, x + .38, y + .32, z0 + 5.6, "#c9ced4", STEEL_E, .4)             # the blower
    sc.box(x - mr.WH_R - .22, y - .16, z0 + .95, x - mr.WH_R, y + .16, z0 + 1.4, "#b8bec6", STEEL_E, .4)   # the gas valve, on the hall side
    sc.pipe([(x - .55, y + mr.WH_R + .05, z0 + 4.6), (x - .55, y + mr.WH_R + .05, z0 + .35)], .035, "#c98a4b", "#8a5a2b", n=6, lw=.25)   # relief pipe to the pan
    for dx, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")):                    # hot and cold stubs (plumbing set)
        sc.cyl(x + dx, y - .45, z0 + 5.0, z0 + 5.45, .045, col, col, n=6)


def closets3d(sc, m):
    """Everything in and through the two stacked closets, from the basement plenum to the kits over the roof."""
    SUP, SUPF, RET, PVC, LS, RATED = m.SUP, m.SUPF, m.RET, m.PVC, m.LS, m.RATED
    c = mr.CLOSET; T = mr.T; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; ch = mr.CHASE
    X0, X1, Y0, Y1 = 19.35, c[2] + T, c[1] - T, c[3] + T; XD = c[0] - T                # the slabs' outline; the door wall's hall face
    RP = mr.OD[3] / 24                                                                 # a 3 in. PVC pipe's radius
    # ---- the basement: plenum, the trunk leaving east, AL-RET's two stacks coming up
    p = mr.PLEN1; zp = -1.0 - mr.PLEN1_D / 12
    sc.box(p[0], p[1], zp, p[2], p[3], -1.0, SUPF, SUP, .5)
    ty = mr.TRUNK["B"][0][1]; tw = mr.TRUNK_W["B"] / 2
    sc.box(X0 - .9, ty - tw, zp, p[0], ty + tw, -1.0, SUPF, SUP, .5)
    r_ba = next(r for r in m.D["regs"] if r["tag"] == "AL-BA")
    sc.face([(r_ba["p"][0] - .42, p[1] - .01, zp + .15), (r_ba["p"][0] + .42, p[1] - .01, zp + .15), (r_ba["p"][0] + .42, p[1] - .01, -1.12), (r_ba["p"][0] - .42, p[1] - .01, -1.12)],
            "white", SUP, .6, cull=False, z=.1, lit=False)
    ks = mr.KSTACK
    sc.box(ks[0], ks[1], -1.9, ks[2], ks[3], -1.0, SUPF, SUP, .45)                     # A1-KIT's stack, from the basement ceiling
    for a, b in mr.R1B_BAYS: sc.box(a, mr.R1B_WALL[0], -2.3, b, mr.R1B_WALL[1], -1.0, "#dbe8f4", RET, .45)
    # ---- the floors (cut slabs), each with its joists showing on the north cut
    def slab(z0, z1, fc, ec, joists=True, alpha=1.0, hatch=None):
        sc.box(X0, Y0, z0, X1, Y1, z1, fc, ec, .5, alpha=alpha)
        if joists:
            for jx in mr.joist_xs():
                if X0 + .05 < jx < X1 - .05:
                    sc.face([(jx - .0625, Y0 - .003, z0 + .02), (jx + .0625, Y0 - .003, z0 + .02), (jx + .0625, Y0 - .003, z1 - .07), (jx - .0625, Y0 - .003, z1 - .07)],
                            "#d6bf8f", WOOD_E, .3, cull=False, z=.05, lit=False)
    slab(-1.0, 0.0, WOOD, WOOD_E)
    slab(8.0, F2Z, "#f3d3da", RATED)
    slab(F2Z + mr.C2, F2Z + mr.C2 + .6, WOOD, WOOD_E)
    # ---- the walls of both closets: back (west) and south solid, north and the door wall glass
    for z0 in (0.0, F2Z):
        z1 = z0 + 8.0
        sc.box(c[2], Y0, z0, X1, Y1, z1, GYP, GYP_E, .4)
        sc.box(XD, c[3], z0, c[2], Y1, z1, GYP, GYP_E, .4)
        sc.box(XD, Y0, z0, c[2], c[1], z1, "#e9edf1", GYP_E, .35, alpha=.28, cull=False)
        a0, a1 = mr.MDOOR; zh = z0 + 6.67
        for ya, yb in ((c[1], a0), (a1, c[3])): sc.box(XD, ya, z0, c[0], yb, z1, GYP, GYP_E, .35, alpha=.5, cull=False)      # the jambs' wall
        sc.box(XD, a0, zh, c[0], a1, z1, GYP, GYP_E, .35, alpha=.5, cull=False)                                              # over the doors
        for ya, sg in ((a0, 1), (a1, -1)):                                                                                   # the bifolds, folded open
            for i in (0, 1): sc.box(XD - 1.1, ya + sg * (.03 + i * .13), z0 + (1.33 if z0 else .05), XD, ya + sg * (.13 + i * .13), zh, "#efe6d4", WOOD_E, .35, alpha=.9)
    # ---- the vent chase, glass, on both floors
    for z0 in (0.0, F2Z):
        sc.box(ch[0], ch[1], z0, ch[2], ch[3], z0 + 8.0, "#dfe7e6", "#7d8a8a", .4, alpha=.3, cull=False)
    # ---- Apt A's equipment (first floor)
    sc.box(f[0], f[1], Z1["coil"][0], f[2], f[3], Z1["coil"][1], "#dbe7f2", STEEL_E, .45)
    furnace3d(sc, m, f, *Z1["furn"])
    sc.box(f[0], f[1], Z1["ret"][0], f[2], f[3], Z1["ret"][1], "#dbe8f4", RET, .45)
    rt = next(r for r in m.D["rets"] if r["name"] == "A1-RET"); a0, a1 = rt["at"] - rt["w"] / 2, rt["at"] + rt["w"] / 2
    sc.box(XD, a0, 6.9, f[0], a1, 7.5, "#dbe8f4", RET, .4)                                                                    # the boxed return over the doors
    sc.face([(XD - .01, a0, 6.87), (XD - .01, a1, 6.87), (XD - .01, a1, 7.55), (XD - .01, a0, 7.55)], "white", RET, .7, cull=False, z=.3, lit=False)
    for i in range(1, 5): sc.line([(XD - .012, a0 + .08, 6.87 + i * .136), (XD - .012, a1 - .08, 6.87 + i * .136)], color=RET, lw=.3, z=.35)
    for a, b in mr.R1B_BAYS: sc.box(a, c[3] - .02, 0.0, b, c[3], 6.6, "#dbe8f4", RET, .4, z=.05)                                # AL-RET's stacks, on the south wall
    sc.box(ks[0], ks[1], 0.0, ks[2], ks[3], 7.5, SUPF, SUP, .45)
    rk = next(r for r in m.D["regs"] if r["tag"] == "A1-KIT")
    sc.face([(rk["p"][0] - .5, Y0 - .01, 7.0), (rk["p"][0] + .5, Y0 - .01, 7.0), (rk["p"][0] + .5, Y0 - .01, 7.5), (rk["p"][0] - .5, Y0 - .01, 7.5)], "white", SUP, .7,
            cull=False, z=.4, lit=False)
    heater3d(sc, m, mr.WH["1"], 0.0)
    # ---- Apt B's equipment (second floor)
    py = mr.R2_PLAT_Y; zpl = F2Z + Z2["plat"][1]
    sc.box(c[0], py, F2Z, ch[0], c[3], zpl, "#dbe8f4", RET, .45); sc.box(ch[0], ch[3], F2Z, f[2], c[3], zpl, "#dbe8f4", RET, .45)
    rb = next(r for r in m.D["rets"] if r["name"] == "B-RET"); a0, a1 = rb["at"] - rb["w"] / 2, rb["at"] + rb["w"] / 2
    sc.face([(c[0] - .01, a0, F2Z + .08), (c[0] - .01, a1, F2Z + .08), (c[0] - .01, a1, zpl - .08), (c[0] - .01, a0, zpl - .08)], "white", RET, .7, cull=False, z=.3, lit=False)
    for i in range(1, 6): sc.line([(c[0] - .012, a0 + .08, F2Z + .08 + i * .195), (c[0] - .012, a1 - .08, F2Z + .08 + i * .195)], color=RET, lw=.3, z=.35)
    furnace3d(sc, m, f, F2Z + Z2["furn"][0], F2Z + Z2["furn"][1])
    sc.box(f[0], f[1], F2Z + Z2["coil"][0], f[2], f[3], F2Z + Z2["coil"][1], "#dbe7f2", STEEL_E, .45)
    o = mr.F2_OPENING; zc = F2Z + mr.C2; zt = zc + .6 + mr.INS["trunk"]
    sc.box(o[0], o[1], F2Z + Z2["sup"][0], o[2], o[3], zc, SUPF, SUP, .45)
    p2 = mr.PLEN2; sc.box(p2[0], p2[1], zt, p2[2], p2[3], zt + 8 / 12, SUPF, SUP, .5)
    ty2 = mr.TRUNK["A"][0][1]; tw2 = mr.TRUNK_W["A"] / 2
    sc.box(X0 - .9, ty2 - tw2, zt, p2[0], ty2 + tw2, zt + 8 / 12, SUPF, SUP, .5)
    heater3d(sc, m, mr.WH["2"], F2Z)
    # ---- the vent pipes, each cut at the floors so it sorts with what is on that floor
    cuts = [8.0, F2Z, zc, zc + .6]
    def riser(x, y, za, zb, fc):
        zs = [za] + [z for z in cuts if za < z < zb] + [zb]
        for a, b in zip(zs[:-1], zs[1:]): sc.tube((x, y, a), (x, y, b), RP, fc, PVC, n=10, lw=.4, caps=False)
    for who, v in mr.VENTS.items():
        f0 = 0.0 if v["unit"] == "1" else F2Z
        for kind, pth in v["pipes"].items():
            fc = "#a9d6cf" if kind == "exhaust" else "#e3f0ee"
            zr = v.get("zk", {}).get(kind, v["zrun"]); z0_ = v["z0"] - (v["zrun"] - zr)
            pts = [(pth[0][0], pth[0][1], f0 + z0_)] + [(q[0], q[1], f0 + zr) for q in pth]
            pts = [q for i, q in enumerate(pts) if i == 0 or math.dist(q, pts[i - 1]) > 1e-6]
            sc.pipe(pts, RP, fc, PVC, lw=.4)
            x, y = pth[-1]; riser(x, y, f0 + zr, rf(y) - .05, fc)
            if v["unit"] == "1":
                for zz in (7.84, F2Z):                                                                                         # firestop collars, under and over the 1-hr floor
                    sc.cyl(x, y, zz, zz + .16, RP * 1.6, "#b3261e", "#7a1410", n=10, lw=.3)
        kx, ky = v["kit"]; top = mr.kit_el(who) - mr.els()["ff1"]; rk_ = mr.KIT_OD[v["dia"]] / 24
        sc.cyl(kx, ky, rf(ky) - .45, top, rk_, "#e3f0ee", PVC, n=12, lw=.45, z=.6)
        sc.cyl(kx, ky, top, top + .12, rk_ * 1.5, "#a9d6cf", PVC, n=12, lw=.4, z=.6)                                           # the kit's cap
        sc.cyl(kx, ky, rf(ky) + mr.ROOF_T, rf(ky) + mr.ROOF_T + .25, rk_ * 1.9, "#4a4f57", "#2c3036", n=12, lw=.3, z=.55)      # the roof boot
    lx = mr.LINES2; sc.pipe([((lx[0] + lx[2]) / 2, (lx[1] + lx[3]) / 2, -1.6), ((lx[0] + lx[2]) / 2, (lx[1] + lx[3]) / 2, F2Z + .5)], .05, "#3f7fbf", "#2b5c8f", n=6, lw=.25)
    # ---- the line sets: up the closets' front corner, under the ceiling, out through the north wall
    for k_, f0 in (("1", 0.0), ("2", F2Z)):
        lc = mr.LS_CLOSET; pts = [(lc[0][0], lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][0], lc[0][1], f0 + mr.LS_Z)] + [(q[0], q[1], f0 + mr.LS_Z) for q in lc[1:-1]]
        pts += [(lc[-1][0], c[1], f0 + mr.LS_WALL_Z), (lc[-1][0], Y0 - .7, f0 + mr.LS_WALL_Z)]
        sc.pipe(pts, .07, "#e8b4ae", LS, n=6, lw=.4)
    # ---- the roof over the closets: glass, 6/12 (assumed), eave on the north
    ya, yb = Y0 - .9, Y1 + .15; n_ = 6; ys = np.linspace(ya, yb, n_ + 1)
    for a, b in zip(ys[:-1], ys[1:]):
        for dz, al in ((mr.ROOF_T, .32),):
            sc.face([(X0, a, rf(a) + dz), (X1, a, rf(a) + dz), (X1, b, rf(b) + dz), (X0, b, rf(b) + dz)], "#cdb38a", WOOD_E, .35, alpha=al, cull=False, z=.3)
    sc.face([(X0, ya, rf(ya)), (X0, yb, rf(yb)), (X0, yb, rf(yb) + mr.ROOF_T), (X0, ya, rf(ya) + mr.ROOF_T)], "#d9c7a7", WOOD_E, .45, cull=False, z=.35)
    return dict(X0=X0, X1=X1, Y0=Y0, Y1=Y1, XD=XD, zp=zp, zt=zt, zpl=zpl)


def closets_iso(bg, m, x0, y0, x1, y1):
    """The cut-open closets fitted into a box on the sheet, with labels in both margins."""
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED
    sc = Scene(bg, az=198, el=17); G = closets3d(sc, m)
    s = sc.fit(x0 + 1.75, y0 + .1, x1 - 1.75, y1 - .1); sc.draw()
    c = mr.CLOSET; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; ch = mr.CHASE; V = mr.VENTS
    fm = ((f[0]), (f[1] + f[3]) / 2); top = lambda who: mr.kit_el(who) - mr.els()["ff1"]
    notes = [
        ((V["F-2"]["kit"][0], V["F-2"]["kit"][1], top("F-2")), "L", "Four vent kits, 2 ft over the roof:\nF-1, WH-1, F-2, WH-2", PVC, True),
        ((G["X0"], G["Y1"], rf(G["Y1"]) + .3), "L", "Roof (6/12 assumed): one boot\nper kit, with the reroof", INK, False),
        ((G["X0"] - .5, mr.TRUNK["A"][0][1], G["zt"] + .33), "L", "Apt B's supply trunk 14 x 8 in.\nin the attic, to the rooms", SUP, True),
        ((f[0], fm[1], F2Z + sum(Z2["coil"]) / 2), "L", "Cooling coil CC-2\non top of the furnace", INK, False),
        ((f[0], fm[1], F2Z + sum(Z2["furn"]) / 2), "L", "FURNACE F-2 (upflow):\nair in at the bottom, out the top", SUP, True),
        ((c[0], 18.9, F2Z + .7), "L", "Return B-RET: 24 x 14 in. filter grille\nin the 16 in. platform F-2 stands on", RET, True),
        ((G["X0"], G["Y1"], 8.5), "L", "1-HOUR FLOOR between the\napartments: every pipe through it\ngets a listed firestop (red collars)", RATED, True),
        ((G["XD"], 18.3, 7.2), "L", "Return A1-RET: 30 x 8 in. grille\nover the doors, into the box on F-1", RET, True),
        ((f[0], fm[1], sum(Z1["ret"]) / 2), "L", "Return box on top of F-1", RET, False),
        ((f[0], fm[1], sum(Z1["furn"]) / 2), "L", "FURNACE F-1 (downflow):\nair in at the top, out the bottom", SUP, True),
        ((f[0], fm[1], sum(Z1["coil"]) / 2), "L", "Cooling coil CC-1\nunder the furnace", INK, False),
        ((G["X0"], G["Y1"] - .8, -.5), "L", "First floor (joists assumed\nnorth-south: look before cutting)", "#6b4f22", False),
        ((G["X0"], G["Y1"] - .8, F2Z + mr.C2 + .3), "L", "Apt B's ceiling; the attic is above", "#6b4f22", False),
        ((G["X0"] - .5, mr.TRUNK["B"][0][1], G["zp"] + .3), "L", "Plenum and Apt A's supply trunk 16 x 8 in.\non the basement ceiling, to the east", SUP, True),
        (((mr.R1B_BAYS[1][0] + mr.R1B_BAYS[1][1]) / 2, mr.R1B_WALL[0], -1.9), "L", "Return AL-RET: two metal stacks up\nthe wall from the basement bedroom", RET, False),
        ((V["WH-2"]["kit"][0], V["WH-2"]["kit"][1] - .2, rf(V["WH-2"]["kit"][1]) + mr.ROOF_T + .12), "R", "Roof boot at each kit", INK, False),
        ((ch[0], ch[1], F2Z + 7.0), "R", "VENT CHASE (shown as glass):\nclosed and gypsum-lined up here;\nApt A's four pipes pass inside", INK, True),
        ((20.72, 16.0, F2Z + 7.4), "R", "WH-2's two pipes (3 in. PVC)", PVC, False),
        ((mr.LS_X, G["Y0"] - .5, F2Z + mr.LS_WALL_Z), "R", "Line set LS-2 to the kitchen ceiling,\nthen outside to AC-2", LS, True),
        ((wh[0] - mr.WH_R, wh[1], F2Z + 3.0), "R", "WATER HEATER WH-2\n50 gal, in a pan with a drain", INK, True),
        ((20.72, 17.66, F2Z + 6.0), "R", "F-2's two pipes (3 in. PVC):\nexhaust and air intake", PVC, False),
        ((mr.LS_X, G["Y0"] - .5, mr.LS_WALL_Z), "R", "Line set LS-1 to the kitchen ceiling,\nthen outside to AC-1", LS, True),
        ((next(r for r in m.D["regs"] if r["tag"] == "A1-KIT")["p"][0], G["Y0"], 7.25), "R", "A1-KIT: kitchen register,\nfed by a 4 x 8 stack in the corner", SUP, True),
        ((22.65, 15.9, 6.6), "R", "WH-1's two pipes into the chase", PVC, False),
        ((wh[0] - mr.WH_R, wh[1], 3.0), "R", "WATER HEATER WH-1\n50 gal, in a pan with a drain", INK, True),
        ((wh[0] - mr.WH_R - .2, wh[1], 1.2), "R", "Gas valve, on the hall side", INK, False),
        ((G["XD"] - .8, mr.MDOOR[0] + .1, 3.0), "R", "Bifold doors, 4'-5\" wide (open)", INK, False),
        ((next(r for r in m.D["regs"] if r["tag"] == "AL-BA")["p"][0], mr.PLEN1[1], G["zp"] + .3), "R", "AL-BA: basement bath register\nin the plenum's side", SUP, False),
    ]
    sc.margin_notes(notes, x0 + 1.68, x1 - 1.68, y1 - .15, y0 + .1, fs=4.5, gap=.07)
    return sc, s


# ---------------------------------------------------------------------------------------------- the condensers under the deck
def condenser3d(sc, m, u, zg, tag):
    """One side-discharge condenser on its pad: the fan grille on its north face, the coil's fins round the back, the valves on the control side."""
    U = mq.UNIT; x0, x1, y0, y1 = u["x0"], u["x1"], u["y0"], u["y1"]; zp = zg + .25; zt = zp + U["H"] / 12
    sc.box(x0 - 2 / 12, y0 - 2 / 12, zg - .05, x1 + 2 / 12, y1 + 2 / 12, zp, "#cfd3d8", "#6b7480", .4)
    sc.box(x0, y0, zp, x1, y1, zt, "#eceef1", STEEL_E, .5)
    cx = x0 + (x1 - x0) * .42; cz = (zp + zt) / 2; R = min((zt - zp), (x1 - x0)) * .43
    for rr in (R, R * .72, R * .44, R * .16):
        sc.line([(cx + math.cos(t) * rr, y0 - .006, cz + math.sin(t) * rr) for t in np.linspace(0, 2 * math.pi, 36)], color="#4a4f57", lw=.4 if rr == R else .25, z=.1)
    for t in np.linspace(0, math.pi, 7)[:-1]:
        sc.line([(cx - math.cos(t) * R, y0 - .006, cz - math.sin(t) * R), (cx + math.cos(t) * R, y0 - .006, cz + math.sin(t) * R)], color="#7a8088", lw=.2, z=.1)
    for zz in np.arange(zp + .12, zt - .05, .12):                          # the coil's fins on the control side
        sc.line([(x1 + .004, y0 + .1, zz), (x1 + .004, y1 - .1, zz)], color="#9aa1a9", lw=.2, z=.1)
    sc.box(x1, y0 + .25, zp + .25, x1 + .12, y0 + .6, zp + .7, "#b8bec6", STEEL_E, .35)                # the service valves


def bay3d(bg, m, x0, y0, x1, y1):
    """The bay under the deck from the north-west and above: 441's wall behind, the ground from LiDAR, the deck as glass."""
    B = m.bay(); E = mr.els(); ff = E["ff1"]; SUP, LS, EXH = m.SUP, m.LS, m.EXH
    g = lambda x, y: B["gnd"](x, y) - ff
    sc = Scene(bg, az=-62, el=30)
    e_, w_ = B["east"], B["west"]; y3 = B["y390"]; XW = 30.94; RY = 5.09; RX = 19.64
    YN = min(y3(e_), y3(w_)) + .6                                           # the ground drawn as far as 390's wall line
    sc.mesh(-1.0, RX, YN, 0.0, g, EARTH, EARTH_E, step=1.6)
    sc.mesh(RX, XW + .5, YN, 0.0, g, EARTH, EARTH_E, step=1.6)
    sc.mesh(RX, XW + .5, 0.0, RY, g, EARTH, EARTH_E, step=1.6)
    ZT = 14.2                                                              # walls drawn to here (cut)
    def wall_x(xa, xb, y):                                                 # a wall on a line of constant y, facing north
        xs = np.linspace(xa, xb, max(2, int(abs(xb - xa) / 2.5) + 1))
        for a, b in zip(xs[:-1], xs[1:]):
            sc.face([(a, y, g(a, y - .2) - .3), (b, y, g(b, y - .2) - .3), (b, y, ZT), (a, y, ZT)], "#eef0f2", "#c9ced4", .25, cull=False, z=-200)
    wall_x(0.0, RX, 0.0); wall_x(RX, XW, RY)
    ys = np.linspace(0.0, RY, 3)
    for a, b in zip(ys[:-1], ys[1:]): sc.face([(RX, a, g(RX + .2, a) - .3), (RX, b, g(RX + .2, b) - .3), (RX, b, ZT), (RX, a, ZT)], "#e4e7eb", "#c9ced4", .25, cull=False, z=-200)
    for zz in np.arange(4.0, ZT, .75): sc.line([(0.0, 0.0, zz), (RX, 0.0, zz)], color="#dfe2e6", lw=.25, z=-190)                 # siding
    # openings in 441's north wall: the first floor's window at grade, the second floor's door onto the deck
    sc.face([(3.875, -.01, 3.4), (5.965, -.01, 3.4), (5.965, -.01, 6.6), (3.875, -.01, 6.6)], "#cfe0ee", "#4a5866", .5, cull=False, z=-180, lit=False)
    sc.face([(9.3, -.01, F2Z), (11.7, -.01, F2Z), (11.7, -.01, F2Z + 6.67), (9.3, -.01, F2Z + 6.67)], "#b89a78", "#4a3a2a", .5, cull=False, z=-180, lit=False)
    # the deck: its framing's underside and its boards, as glass
    zu = B["under"] - ff; zd = B["zdk"] - ff
    def deck_strip(xa, xb, ya_f, yb_f, n=5):
        xs = np.linspace(xa, xb, n + 1)
        for a, b in zip(xs[:-1], xs[1:]):
            sc.face([(a, ya_f(a), zd), (b, ya_f(b), zd), (b, yb_f(b), zd), (a, yb_f(a), zd)], "#d9c7a7", "#8a6a3a", .3, alpha=.3, cull=False, z=1.2)
    deck_strip(e_, RX, y3, lambda x: 0.0, 7); deck_strip(RX, w_, y3, lambda x: RY, 3)
    for xa, xb in ((e_, RX), (RX, w_)):                                    # the rim along 390's side, and the two ends
        sc.face([(xa, y3(xa), zu), (xb, y3(xb), zu), (xb, y3(xb), zd), (xa, y3(xa), zd)], "#d9c7a7", "#8a6a3a", .5, alpha=.55, cull=False, z=1.3)
    sc.face([(e_, y3(e_), zu), (e_, 0.0, zu), (e_, 0.0, zd), (e_, y3(e_), zd)], "#d9c7a7", "#8a6a3a", .5, alpha=.55, cull=False, z=1.3)
    sc.face([(w_, y3(w_), zu), (w_, RY, zu), (w_, RY, zd), (w_, y3(w_), zd)], "#d9c7a7", "#8a6a3a", .5, alpha=.55, cull=False, z=1.3)
    for x in np.arange(e_ + 2.0, w_, 2.0):                                 # a few boards' joints, to read as a deck
        sc.line([(x, y3(x), zd), (x, 0.0 if x < RX else RY, zd)], color="#b79b6c", lw=.2, z=1.25)
    # the two condensers
    for k, u in B["units"].items(): condenser3d(sc, m, u, u["ground"] - ff, f"AC-{k}")
    # the line sets: out of the recess wall under each ceiling, down it, along the walls' foot to each unit
    lx = mr.LS_ROOM[-1]; u1, u2 = B["units"]["1"], B["units"]["2"]
    for k, off, u, zo in (("1", .35, u1, mr.LS_WALL_Z), ("2", .7, u2, F2Z + mr.LS_WALL_Z)):
        xa = RX + off; yf = -.4 - (off - .35); zf = lambda x, y: g(x, y) + .35
        pts = [(lx[0] + (off - .5) * .5, RY - .09, zo), (lx[0] + (off - .5) * .5, RY - .09, zf(lx[0], RY - 1) + .0), (xa, RY - .09, zf(xa, RY - 1)), (xa, yf, zf(xa, yf)),
               (u["x1"] + .15, yf, zf(u["x1"], yf)), (u["x1"] + .15, (u["y0"] + u["y1"]) / 2, zf(u["x1"], yf))]
        sc.pipe(pts, .09, "#e8b4ae", LS, n=6, lw=.45, z=.4)
    # the shutoffs on the recess wall, in the open pocket
    ds = B["disc"]
    for i, t in enumerate(("D-1", "D-2")):
        xa = ds["x"][0] + i * .55; zg = g(xa, RY - .5)
        sc.box(xa, RY - .3, zg + 4.0, xa + .45, RY, zg + 4.9, "#5b6168", "#2c3036", .4, z=.4)
    dv = next(x for x in m.D["dry"] if x["tag"] == "DV-1"); zc = g(RX + .3, dv["cap"][1]) + dv["above"]
    sc.box(RX, dv["cap"][1] - .25, zc - .25, RX + .25, dv["cap"][1] + .25, zc + .25, "#e7c9ab", EXH, .5, z=.4)
    # 390's side: its wall's line on the ground, and its three units' pads as outlines
    xs = np.linspace(e_ - 1.5, XW + .5, 16)
    sc.line([(x, y3(x), g(x, y3(x) + .3) + .05) for x in xs], color="#6b6555", lw=.9, ls=(0, (5, 2)), z=2.0)
    for u in B["u390"]:
        pp = u["poly"] + [u["poly"][0]]
        if max(p[1] for p in pp) < YN: continue
        sc.line([(p[0], max(p[1], YN), g(p[0], max(p[1], YN)) + .08) for p in pp], color=SUP, lw=.6, ls=(0, (2, 1.5)), z=2.0)
    sc.fit(x0 + .6, y0 + .7, x1 - .6, y1 - .7); sc.draw()
    # the air: out of each fan to the north, then out the two open ends
    for k, u in B["units"].items():
        zc = u["ground"] - ff + 1.4
        for t in (.25, .5):
            xa = u["x0"] + (u["x1"] - u["x0"]) * t; sc.arrow((xa, u["y0"] - .4, zc), (xa, u["y0"] - 3.2, zc + .4), EXH, lw=.9)
    ym = y3(e_) * .55
    sc.arrow((e_ + 2.5, ym, g(e_ + 2.5, ym) + 3.0), (e_ - 1.6, ym, g(e_ - 1.0, ym) + 3.0), EXH, lw=1.1, head=.45)
    sc.arrow((w_ - 5.0, ym, g(w_ - 5.0, ym) + 3.2), (w_ + .6, ym, g(w_ - .2, ym) + 3.2), EXH, lw=1.1, head=.45)
    U = mq.UNIT
    notes = [
        ((e_ + 1.0, y3(e_ + 1.0) * .35, zd), "T", f"DECK at the second floor\n(drawn as glass): framing\n{u1['clear']:.1f} ft over the ground at AC-1", "#6b4f22", True),
        ((4.9, 0.0, 5.0), "T", "Apt A's window,\nat grade", INK, False),
        ((10.5, 0.0, F2Z + 5.5), "T", "Apt B's door\nonto the deck", INK, False),
        ((RX, dv["cap"][1], zc + .25), "T", "DV-1: Apt A's\ndryer cap", EXH, False),
        ((lx[0] + .1, RY - .09, F2Z + mr.LS_WALL_Z), "T", "LS-2 out of Apt B's\nkitchen wall, then\ndown the wall", LS, True),
        ((lx[0] - .08, RY - .09, mr.LS_WALL_Z - 1.2), "T", "LS-1 out of Apt A's\nkitchen wall, under\nthe deck", LS, True),
        ((ds["x"][0] + .5, RY - .3, g(29.0, RY - .5) + 4.9), "T", "Shutoffs D-1, D-2\non the recess wall", INK, True),
        ((e_ - 1.3, ym, g(e_ - 1.0, ym) + 3.0), "B", "WARM AIR OUT the open\neast end: no skirting,\nno lattice", EXH, True),
        ((u1["x0"] + .6, u1["y0"], u1["ground"] - ff + .9), "B", f"AC-1 (Apt A, 2 ton): low\nside-discharge unit on a\n3 in. pad, 12 in. off the wall", SUP, True),
        ((u1["x0"] + 1.4, u1["y0"] - 3.0, u1["ground"] - ff + 1.75), "B", "Fans blow north,\ntoward 390: keep\n70 in. clear in front", EXH, False),
        ((u2["x0"] + 1.6, u2["y0"], u2["ground"] - ff + .9), "B", "AC-2 (Apt B,\n1.5 ton): the\nsame cabinet", SUP, True),
        ((16.6, -.4, g(16.6, -.4) + .35), "B", "Both line sets in one cover\nalong the foot of the walls,\nbehind AC-2 to AC-1", LS, False),
        ((w_ + .3, ym, g(w_ - .2, ym) + 3.2), "B", "WARM AIR OUT the\nopen west end,\ninto the pocket", EXH, True),
        ((28.6, max(YN, -4.0), g(28.6, max(YN, -4.0)) + .1), "B", "390's three units\nare in the open pocket\n(390's M-201)", SUP, False),
    ]
    sc.row_notes(notes, x0, x1, y1 - .08, y0 + .05, fs=5.0)
    xw, yw = sc.P((2.0, y3(2.0), g(2.0, y3(2.0) + .3)))
    bg.text(xw + .1, yw - .13, "390's south wall stands on this dashed line (not drawn)", fontsize=4.8, color="#6b6555", va="center", gid="own", rotation=math.degrees(
        math.atan2(sc.P((12.0, y3(12.0), g(12.0, y3(12.0) + .3)))[1] - yw, sc.P((12.0, y3(12.0), g(12.0, y3(12.0) + .3)))[0] - xw)), rotation_mode="anchor", zorder=40)
    return sc


def iso_sheet(pdf, m):
    B = m.bay(); u1 = B["units"]["1"]
    notes = [("This sheet", ["The two condensers under the deck in", "3D, for the installer. Drawn from the", "same numbers as MB-201 and MB-202:", "measure from those."]),
             ("The view", ["The yard between 441 and 390, seen", "from over 390's roof, looking south-east.", "390 itself is left out. The deck is drawn", "as glass so the units show."]),
             ("The ground", ["From the county's LiDAR: good to", "about a foot. Survey before setting the", "pads."]),
             ("No grate", ["Two units move about 4,700 CFM. The", "bay's two open ends pass that at a slow", "drift (MB-201). Keep both ends open:", "no skirting, no lattice, and gapped",
                           "deck boards, not a solid surface."])]
    fig, bg = m.sheet("MB-501", "3D: the condensers under the deck", "North yard · under the deck, between 441 and 390", notes, scale="3D view: not to scale · measure from MB-201")
    m.head(bg, "The two condensers under the deck, in 3D", "North side of 441, between 441 and 390. AC-1 serves Apt A (first floor + basement); AC-2 serves Apt B (second floor).")
    bay3d(bg, m, .7, 2.5, 13.2, 9.85)
    y = 2.2; x = .7
    m.h2(bg, x, y, "WHAT TO TAKE FROM THIS VIEW", 6.2); y -= .2
    for t in [f"The deck is at the second floor, so its framing is about {u1['clear']:.0f} ft over the ground at the wall: the units fit under it with no digging.",
              "No grate or slat panel over the units: their fans blow north and the warm air drifts out of the bay's two open ends. Keep both ends open (no skirting, no lattice).",
              "Each line set leaves its kitchen's north wall, drops down the recess wall and runs in one cover along the foot of the walls. Nothing crosses the yard.",
              "The shutoffs D-1 and D-2 are on the recess wall in the open pocket, in sight of both units. 390's three units stay in the pocket, 12 ft away."]:
        y = m.para(bg, x, y, "• " + t, 200, fs=5.0, lh=.135) - .04
    m.sx.save(fig, "MB-501", pdf)


# ---------------------------------------------------------------------------------------------- each apartment's ducts in 3D
def wall_boxes(fl):
    """A level's walls (doors cut out) as plain rectangles, for a cut-off 'dollhouse' plan."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    L = mq.layout(fl); w = mr.wall_shape(fl)
    gaps = [box(c - .2, a0, c + .2, a1) if ax == "v" else box(a0, c - .2, a1, c + .2) for ax, c, a0, a1, *_ in L["doors"] + L["bifolds"] + L["pair"]]
    if gaps: w = w.difference(unary_union(gaps))
    xs = sorted({x for g in (w.geoms if hasattr(w, "geoms") else [w]) for ring in [g.exterior, *g.interiors] for x, _y in ring.coords})
    xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 1e-7]
    out = []
    for a, b in zip(xs[:-1], xs[1:]):
        piece = w.intersection(box(a, -99, b, 99))
        for g in (piece.geoms if hasattr(piece, "geoms") else [piece]):
            if g.geom_type != "Polygon" or g.area < 1e-4: continue
            r = g.bounds
            if min(r[2] - r[0], r[3] - r[1]) < .05: continue
            if abs(g.area - (r[2] - r[0]) * (r[3] - r[1])) > 1e-4: raise ValueError(f"wall piece on level {fl} is not a rectangle: {r}")
            out.append(r)
    # join the slices of one straight wall back into long pieces
    out.sort(key=lambda r: (round(r[1], 3), round(r[3], 3), r[0])); merged = []
    for r in out:
        if merged and abs(merged[-1][1] - r[1]) < 1e-3 and abs(merged[-1][3] - r[3]) < 1e-3 and abs(merged[-1][2] - r[0]) < 1e-3: merged[-1] = (merged[-1][0], r[1], r[2], r[3])
        else: merged.append(r)
    return merged


def dollhouse(sc, fl, z, shell, hw=1.0, floor="#f5f4ef", step=3.0):
    """One level as a model cut off a foot above its floor: the floor, the walls' stubs and the rooms' names."""
    from shapely.geometry import Point, Polygon
    S = Polygon(shell); x0, y0, x1, y1 = S.bounds
    xs = np.linspace(x0, x1, int((x1 - x0) / step) + 2); ys = np.linspace(y0, y1, int((y1 - y0) / step) + 2)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if S.contains(Point((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)):
                sc.face([(xs[i], ys[j], z), (xs[i + 1], ys[j], z), (xs[i + 1], ys[j + 1], z), (xs[i], ys[j + 1], z)], floor, None, .2, cull=False, z=-.6, lit=False, gid="floor")
    for a, b, c, d_ in wall_boxes(fl):
        n = max(1, int(max(c - a, d_ - b) / 4.0))
        for i in range(n):                                                 # long walls in pieces, so the painter's order holds
            if c - a > d_ - b: sc.box(a + (c - a) * i / n, b, z, a + (c - a) * (i + 1) / n, d_, z + hw, "#c9ced4", "#8d949c", .25, sides=("top", "y0", "y1", "x0", "x1"))
            else: sc.box(a, b + (d_ - b) * i / n, z, c, b + (d_ - b) * (i + 1) / n, z + hw, "#c9ced4", "#8d949c", .25)
    for name, r, at, *_ in [(q[0], q[1], q[3].get("at") if len(q) > 3 else None) for q in mq.layout(fl)["rooms"]]:
        if not name or (r[2] - r[0]) * (r[3] - r[1]) < 14: continue
        nm = name.split("(")[0].replace("\n", " ").strip()
        if nm.startswith("Mech."): continue
        sc.names.append((tuple(r), z + .02, nm.upper()))                   # placed last, on a clear piece of its own floor (place_names)


def seg_dir(path, p):
    """The direction of the piece of a path nearest a point."""
    best = None
    for a, b in zip(path[:-1], path[1:]):
        ab = np.array(b) - np.array(a); t = max(0, min(1, (np.array(p) - np.array(a)) @ ab / max(ab @ ab, 1e-9))); dd = np.linalg.norm(np.array(a) + ab * t - np.array(p))
        if best is None or dd < best[0]: best = (dd, ab / max(np.linalg.norm(ab), 1e-9))
    return best[1]


def grille(sc, p, n, z0, z1, w, col, lw=.7, bias=.5):
    """A wall grille: a white face on the wall at p, facing n."""
    t = (-n[1], n[0]); a = (p[0] - t[0] * w / 2 + n[0] * .03, p[1] - t[1] * w / 2 + n[1] * .03); b = (p[0] + t[0] * w / 2 + n[0] * .03, p[1] + t[1] * w / 2 + n[1] * .03)
    sc.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], "white", col, lw, cull=False, z=bias, lit=False)
    for i in (1, 2): sc.line([(a[0], a[1], z0 + (z1 - z0) * i / 3), (b[0], b[1], z0 + (z1 - z0) * i / 3)], color=col, lw=.25, z=bias + .05)


def ducts3d(bg, m, unit, x0, y0, x1, y1):
    """One apartment's supply and return ducts in 3D, from the south and above. Apt A: the basement with its ceiling ducts, and the first
    floor lifted clear above it so each duct can be followed up to its register. Apt B: the second floor with the attic ducts over it."""
    import b441_draft as d
    SUP, SUPF, RET, THRU = m.SUP, m.SUPF, m.RET, m.THRU
    D = m.D; sc = Scene(bg, az=104, el=27); notes = []
    regs = [r for r in D["regs"] if r["unit"] == unit]; code = lambda r: f"{r['tag']} · {r['cfm']:.0f} CFM"
    side = lambda p: "L" if (np.array(p) @ sc.r) < (np.array((15.5, 17.0, 0)) @ sc.r) else "R"
    def drop(p, za, zb, col=SUP):
        sc.line([(p[0], p[1], za), (p[0], p[1], zb)], color=col, lw=.45, ls=(0, (1, 1.6)), z=.2)
    if unit == "1":
        ZB = -(1.0 + mq.CEIL["B"]); ZC = -1.0; LIFT = 7.5                                       # basement floor, its joists' underside; the first floor drawn this much higher
        dollhouse(sc, "B", ZB, d.SHELL["B"])
        # the solid ground under the north half
        xs = np.linspace(0, 30.94, 11)
        for a, b in zip(xs[:-1], xs[1:]):
            sc.face([(a, mq.NORTH_Y, ZB), (b, mq.NORTH_Y, ZB), (b, mq.NORTH_Y, ZC), (a, mq.NORTH_Y, ZC)], EARTH, EARTH_E, .25, cull=False, z=-3)
            for (ya, yb) in ((mq.NORTH_Y - 5.2, mq.NORTH_Y), (mq.NORTH_Y - 10.4, mq.NORTH_Y - 5.2)):
                sc.face([(a, ya, ZC), (b, ya, ZC), (b, yb, ZC), (a, yb, ZC)], EARTH, EARTH_E, .25, cull=False, z=-3)
        notes.append(((2.0, mq.NORTH_Y, ZC - 3.0), "R", "SOLID GROUND under the north half of\nthe house: no basement there, so the\nrooms over it are fed by the two stacks", "#7a6a45", True))
        # the first floor, lifted
        dollhouse(sc, "1", LIFT, d.SHELL["1"])
        # trunk and plenum on the basement ceiling
        t = mr.TRUNK["B"]; tw = mr.TRUNK_W["B"] / 2; zt0 = ZC - mr.TRUNK_DEPTH["B"] / 12
        xs = np.linspace(t[1][0], t[0][0], 5)
        for a, b in zip(xs[:-1], xs[1:]): sc.box(a, t[0][1] - tw, zt0, b, t[0][1] + tw, ZC, SUPF, SUP, .5)
        p = mr.PLEN1; sc.box(p[0], p[1], zt0, p[2], p[3], ZC, SUPF, SUP, .5)
        notes.append((((t[0][0] + t[1][0]) / 2, t[0][1] + tw, (zt0 + ZC) / 2), "R", f"SUPPLY TRUNK {mr.TRUNK_SIZE['1']} in.\non the basement ceiling", SUP, True))
        # F-1 and WH-1 on the lifted first floor, the air's way down
        f = mr.FURN["1"]; Z1 = mr.FURN_Z["1"]
        sc.box(f[0], f[1], LIFT, f[2], f[3], LIFT + Z1["coil"][1], "#dbe7f2", STEEL_E, .4); sc.box(f[0], f[1], LIFT + Z1["furn"][0], f[2], f[3], LIFT + Z1["furn"][1], STEEL, STEEL_E, .4)
        sc.box(f[0], f[1], LIFT + Z1["ret"][0], f[2], f[3], LIFT + Z1["ret"][1], "#dbe8f4", RET, .4)
        sc.cyl(mr.WH["1"][0], mr.WH["1"][1], LIFT, LIFT + 5.0, mr.WH_R, "#f4f4f1", STEEL_E, n=16)
        o = mr.F1_OPENING; oc = ((o[0] + o[2]) / 2, (o[1] + o[3]) / 2)
        for dx, dy in ((-.4, -.4), (.4, -.4), (.4, .4), (-.4, .4)): drop((oc[0] + dx, oc[1] + dy), ZC, LIFT)
        notes.append(((f[0], f[3], LIFT + 3.3), "R", "FURNACE F-1 in the first-floor closet\n(on its cooling coil): blows DOWN\ninto the plenum", SUP, True))
        notes.append(((p[2], p[3], (zt0 + ZC) / 2), "R", "Plenum under the furnace", SUP, False))
        notes.append(((mr.WH["1"][0], mr.WH["1"][1] - mr.WH_R, LIFT + 4.0), "R", "Water heater WH-1", INK, False))
        for r in regs:
            own = r["fl"] == "B"; rad = r["d"] / 24; zb_ = ZC - rad - .04; pth = r.get("path") or []
            fc, ec = (SUPF, SUP) if own else ("#faf7fd", m.THRU_T)
            if len(pth) > 1: sc.pipe([(q[0], q[1], zb_) for q in pth], rad, fc, ec, n=10, lw=.45)
            bd = next((b_ for b_ in D["bd"] if b_["tag"] == r["tag"]), None)
            if bd and len(pth) > 1:
                u = seg_dir(pth, bd["p"]); c_ = np.array((bd["p"][0], bd["p"][1], zb_)); u3 = np.array((u[0], u[1], 0.0))
                sc.tube(c_ - u3 * .12, c_ + u3 * .12, rad * 1.25, "#5b6168", "#2c3036", n=10, lw=.3, z=.05)
            what = m.REG_SAY[r["kind"]] if not r.get("over_door") else "over the storage door"
            size = r["g"].replace("x", " x ")
            if r["kind"] == "floor":
                e = pth[-1]; b_ = mr.floor_reg_box(r["p"]).bounds
                sc.box(e[0] - .25, e[1] - .4, zb_ - rad, e[0] + .25, e[1] + .4, ZC, "#faf7fd", m.THRU_T, .4)
                drop(r["p"], ZC, LIFT, m.THRU_T)
                sc.face([(b_[0], b_[1], LIFT + .03), (b_[2], b_[1], LIFT + .03), (b_[2], b_[3], LIFT + .03), (b_[0], b_[3], LIFT + .03)], "white", SUP, .8, cull=False, z=.4, lit=False)
                notes.append(((r["p"][0], r["p"][1], LIFT + .03), side((r["p"][0], r["p"][1], LIFT)), f"{code(r)}\nfloor register {size} in {m.ROOM_SAY.get(r['room'], r['room'].lower())}", SUP, True))
            elif r["fl"] == "1":                                           # a stack up inside a wall to a register high on it
                st = mr.STACK_AT[("1", r["room"])]; sw = (.33, .17) if r["room"] != "Kitchen" else ((mr.KSTACK[2] - mr.KSTACK[0]) / 2, (mr.KSTACK[3] - mr.KSTACK[1]) / 2)
                sc.box(st[0] - sw[0], st[1] - sw[1], zb_ - rad, st[0] + sw[0], st[1] + sw[1], ZC, "#faf7fd", m.THRU_T, .4)
                drop(st, ZC, LIFT, m.THRU_T)
                sc.box(st[0] - sw[0], st[1] - sw[1], LIFT, st[0] + sw[0], st[1] + sw[1], LIFT + 7.5, SUPF, SUP, .45)
                grille(sc, r["p"], r["n"], LIFT + 7.0, LIFT + 7.5, int(r["g"].split("x")[0]) / 12, SUP)
                notes.append(((r["p"][0], r["p"][1], LIFT + 7.25), side((r["p"][0], r["p"][1], LIFT + 7)), f"{code(r)}\nhigh wall register {size} in {m.ROOM_SAY.get(r['room'], r['room'].lower())},\nfed by a stack up inside the wall", SUP, True))
            else:
                zr = ZC - .55; w_ = int(r["g"].split("x")[0]) / 12
                if r["kind"] == "plenum": zr = (zt0 + ZC) / 2 - .17
                grille(sc, r["p"], r["n"], zr, zr + .34, w_, SUP)
                if r["kind"] == "wall" and len(pth) > 1: sc.box(pth[-1][0] - .2, pth[-1][1] - .2, zr, pth[-1][0] + .2, pth[-1][1] + .2, zb_ + rad, SUPF, SUP, .4)
                drop((r["p"][0] + r["n"][0] * .05, r["p"][1] + r["n"][1] * .05), ZB, zr)
                where = {"LIV": "the basement living room", "KIT": "the basement living room (kitchen end)", "BR": "the basement bedroom", "BA": "the basement bath"}[r["code"]]
                how = "in the plenum's side" if r["kind"] == "plenum" else "over the storage door, off the trunk's end" if r.get("over_door") else "high on the wall"
                notes.append(((r["p"][0], r["p"][1], zr + .17), side((r["p"][0], r["p"][1], zr)), f"{code(r)}\nregister {size} {how},\n{where}; lever to open and close", SUP, True))
        for rt in [r for r in D["rets"] if r["unit"] == "1"]:
            if rt["fl"] == "B":
                grille(sc, rt["p"], rt["n"], ZB + .5, ZB + 2.17, rt["w"], RET)
                for a, b in mr.R1B_BAYS:
                    xm = (a + b) / 2; ym = (mr.R1B_WALL[0] + mr.R1B_WALL[1]) / 2
                    sc.box(a, mr.R1B_WALL[0], ZB + .5, b, mr.R1B_WALL[1], ZC, "#dbe8f4", RET, .4); drop((xm, ym), ZC, LIFT, RET)
                    sc.box(a, mr.R1B_WALL[0], LIFT, b, mr.R1B_WALL[1], LIFT + 6.0, "#dbe8f4", RET, .4)
                notes.append(((rt["p"][0], rt["p"][1], ZB + 1.3), "R", f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\nfilter grille {rt['size'].replace('x', ' x ')} low on the bedroom wall;\ntwo stacks up the wall to F-1's return box", RET, True))
            else:
                grille(sc, rt["p"], rt["n"], LIFT + 6.9, LIFT + 7.55, rt["w"], RET)
                sc.box(rt["p"][0], rt["at"] - rt["w"] / 2, LIFT + 6.9, f[0], rt["at"] + rt["w"] / 2, LIFT + 7.5, "#dbe8f4", RET, .4)
                notes.append(((rt["p"][0], rt["p"][1], LIFT + 7.2), "L", f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\ngrille {rt['size'].replace('x', ' x ')} over the closet doors,\ninto the box on top of F-1", RET, True))
        for tg in [t for t in D["tgs"] if mr.UNIT_OF[t["fl"]] == "1"]:
            zf = ZB if tg["fl"] == "B" else LIFT
            for q, zz in ((tg["a"], 6.3 if tg["kind"] == "beside" else 7.05), (tg["b"], .4 if tg["kind"] == "beside" else 7.05)):
                n = (np.sign(q[0] - tg["c"]), 0) if tg["axis"] == "v" else (0, np.sign(q[1] - tg["c"]))
                grille(sc, q, n, zf + zz, zf + zz + .5, 14 / 12, RET, lw=.5); drop(q, zf, zf + zz, RET)
        tg = next(t for t in D["tgs"] if t["fl"] == "1" and t["room"] == "Bedroom 1")
        notes.append(((tg["a"][0], tg["a"][1], LIFT + 7.3), "L", "Transfer grille over or beside each\nbedroom door: air gets back to the\nhall with the door shut", RET, False))
        bd0 = next(b_ for b_ in D["bd"] if b_["tag"] == "A1-BA1")
        notes.append(((bd0["p"][0], bd0["p"][1], ZC - .3), "L", "Balancing damper on every\nbranch (dark collar)", INK, False))
        notes.append(((7.5, 28.5, ZB), "L", "BASEMENT (Apt A's lower level)", "#5b6168", True))
        notes.append(((3.0, 27.0, LIFT), "L", "FIRST FLOOR (Apt A), drawn lifted\n7 ft 6 in. higher than it is, so the\nducts under it can be seen", "#5b6168", True))
        r1 = next(r for r in regs if r["tag"] == "A1-BR1"); e = r1["path"][1]
        notes.append(((e[0], e[1] + .8, ZC - .3), "L", "White ducts pass through the basement\nceiling to the first floor (dotted lines\nshow where each comes up)", "#6d5a8c", False))
        r2 = next(r for r in regs if r["tag"] == "AL-BR"); e = r2["path"][0]
        notes.append(((e[0], (e[1] + r2["path"][1][1]) / 2, ZC - .3), "R", "Purple-filled ducts serve the\nbasement's own registers", SUP, False))
    else:
        Z0 = 0.0; ZCL = mr.C2; zt0 = ZCL + .6 + mr.INS["trunk"]
        dollhouse(sc, "2", Z0, d.SHELL["2"])
        from shapely.geometry import Polygon
        t = mr.TRUNK["A"]; tw = mr.TRUNK_W["A"] / 2
        xs = np.linspace(t[1][0], t[0][0], 5)
        for a, b in zip(xs[:-1], xs[1:]): sc.box(a, t[0][1] - tw, zt0, b, t[0][1] + tw, zt0 + 8 / 12, SUPF, SUP, .5)
        p = mr.PLEN2; sc.box(p[0], p[1], zt0, p[2], p[3], zt0 + 8 / 12, SUPF, SUP, .5)
        notes.append((((t[0][0] + t[1][0]) / 2 + 1.5, t[0][1] + tw, zt0 + .33), "R", f"SUPPLY TRUNK {mr.TRUNK_SIZE['2']} in. in the attic,\nwrapped in R-8 insulation", SUP, True))
        f = mr.FURN["2"]; Z2 = mr.FURN_Z["2"]; c = mr.CLOSET
        sc.box(c[0], mr.R2_PLAT_Y, Z0, f[2], c[3], Z0 + Z2["plat"][1], "#dbe8f4", RET, .4)
        sc.box(f[0], f[1], Z0 + Z2["furn"][0], f[2], f[3], Z0 + Z2["furn"][1], STEEL, STEEL_E, .4); sc.box(f[0], f[1], Z0 + Z2["coil"][0], f[2], f[3], Z0 + Z2["coil"][1], "#dbe7f2", STEEL_E, .4)
        o = mr.F2_OPENING; sc.box(o[0], o[1], Z0 + Z2["sup"][0], o[2], o[3], zt0, SUPF, SUP, .45)
        sc.cyl(mr.WH["2"][0], mr.WH["2"][1], Z0, Z0 + 5.0, mr.WH_R, "#f4f4f1", STEEL_E, n=16)
        notes.append(((f[0], f[3], Z0 + 3.0), "R", "FURNACE F-2 in the closet (cooling\ncoil on top): blows UP into the attic", SUP, True))
        notes.append(((mr.WH["2"][0], mr.WH["2"][1] - mr.WH_R, Z0 + 4.0), "R", "Water heater WH-2", INK, False))
        # the soffit along the hall: its duct, the drop into it from the attic, the soffit's outline as glass
        sd = mr.SOFFIT_DUCT; w2 = mr.SOFFIT_DUCT_SIZE[0] / 24; zs0 = mr.SOFFIT2_BOT + 1 / 12; zs1 = zs0 + mr.SOFFIT_DUCT_SIZE[1] / 12
        ys = np.linspace(sd[1][1], sd[0][1], 4)
        for a, b in zip(ys[:-1], ys[1:]): sc.box(sd[0][0] - w2, a, zs0, sd[0][0] + w2, b, zs1, SUPF, SUP, .5)
        dr = mr.SOFFIT_DROP; sc.box(dr[0], dr[1], zs1, dr[2], dr[3], zt0, SUPF, SUP, .45)
        sp = list(Polygon(mr.SOFFIT2).exterior.coords)
        sc.line([(x, y, mr.SOFFIT2_BOT) for x, y in sp], color="#8a6a3a", lw=.5, ls=(0, (3, 1.5)), z=.3)
        notes.append(((sd[0][0] - w2, (sd[0][1] + sd[1][1]) / 2 + 1.5, zs0), "L", f"Duct {mr.SOFFIT_DUCT_SIZE[0]} x {mr.SOFFIT_DUCT_SIZE[1]} in. inside a 16 in. soffit along\nthe hall ceiling (dashed outline; 7'-2\" under it):\nthe north half has no attic over it", SUP, True))
        notes.append((((dr[0] + dr[2]) / 2, dr[3], (zs1 + zt0) / 2), "R", "Drop from the attic trunk\ninto the soffit duct", SUP, False))
        for r in regs:
            rad = r["d"] / 24; pth = r.get("path") or []; size = r["g"].replace("x", " x "); rm = m.ROOM_SAY.get(r["room"], r["room"].lower())
            if r["kind"] == "ceil":
                zb_ = zt0 + rad
                sc.pipe([(q[0], q[1], zb_) for q in pth], rad + mr.INS["supply"] / 2, SUPF, SUP, n=10, lw=.45)
                e = pth[-1]; sc.box(e[0] - .3, e[1] - .45, ZCL, e[0] + .3, e[1] + .45, zb_, SUPF, SUP, .4)
                b_ = mr.floor_reg_box(r["p"]).bounds
                sc.face([(b_[0], b_[1], ZCL), (b_[2], b_[1], ZCL), (b_[2], b_[3], ZCL), (b_[0], b_[3], ZCL)], "white", SUP, .8, cull=False, z=.4, lit=False)
                drop(r["p"], Z0, ZCL)
                notes.append(((r["p"][0], r["p"][1], ZCL), side((r["p"][0], r["p"][1], ZCL)), f"{code(r)}\nceiling register {size} in {rm},\nfed from the attic", SUP, True))
            elif r["kind"] == "soffit":
                grille(sc, r["p"], r["n"], zs0 + .08, zs0 + .58, int(r["g"].split("x")[0]) / 12, SUP); drop((r["p"][0] + r["n"][0] * .05, r["p"][1] + r["n"][1] * .05), Z0, zs0)
                notes.append(((r["p"][0], r["p"][1], zs0 + .33), side((r["p"][0], r["p"][1], zs0)), f"{code(r)}\nregister {size} in the soffit's "
                              f"{'north end' if r['n'][1] else 'side'},\nblowing into {rm}", SUP, True))
            else:
                if len(pth) > 1: sc.pipe([(q[0], q[1], zs0 + .33) for q in pth], rad, SUPF, SUP, n=10, lw=.45)
                grille(sc, r["p"], r["n"], zs0 + .12, zs0 + .46, int(r["g"].split("x")[0]) / 12, SUP); drop((r["p"][0] + r["n"][0] * .05, r["p"][1] + r["n"][1] * .05), Z0, zs0)
                notes.append(((r["p"][0], r["p"][1], zs0 + .3), "L", f"{code(r)}\nhigh wall register {size} in {rm},\na short stub off the soffit duct", SUP, True))
        rt = next(r for r in D["rets"] if r["unit"] == "2")
        grille(sc, (c[0], rt["at"]), (-1, 0), Z0 + .08, Z0 + Z2["plat"][1] - .08, rt["w"], RET)
        notes.append(((c[0], rt["at"], Z0 + .7), "L", f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\nfilter grille {rt['size'].replace('x', ' x ')} in the face of the\nplatform F-2 stands on (under the doors)", RET, True))
        for j in D["jumps"]:
            a, b = j["path"]; zj = zt0 + .1
            sc.box(a[0], a[1] - j["w"] / 24, zj, b[0], b[1] + j["w"] / 24, zj + j["h"] / 12, "#dbe8f4", RET, .45)
            for q in (a, b):
                sc.box(q[0] - .4, q[1] - .33, ZCL, q[0] + .4, q[1] + .33, zj, "#dbe8f4", RET, .4)
                sc.face([(q[0] - .5, q[1] - .33, ZCL), (q[0] + .5, q[1] - .33, ZCL), (q[0] + .5, q[1] + .33, ZCL), (q[0] - .5, q[1] + .33, ZCL)], "white", RET, .7, cull=False, z=.4, lit=False)
                drop(q, Z0, ZCL, RET)
            notes.append((((a[0] + b[0]) / 2, a[1], zj + .25), "L", f"Jump duct {j['size']} in. in the attic:\nbedroom 1's air back to the hall\n(a ceiling grille at each end)", RET, True))
        for tg in [t for t in D["tgs"] if t["fl"] == "2"]:
            for q, zz in ((tg["a"], 6.3), (tg["b"], .4)):
                n = (np.sign(q[0] - tg["c"]), 0) if tg["axis"] == "v" else (0, np.sign(q[1] - tg["c"]))
                grille(sc, q, n, Z0 + zz, Z0 + zz + .5, 14 / 12, RET, lw=.5); drop(q, Z0, Z0 + zz, RET)
            notes.append(((tg["a"][0], tg["a"][1], Z0 + 6.55), "R", "Transfer grille beside bedroom 2's\ndoor (high one side, low the other)", RET, False))
        # where the attic is: the south part's outline at the ceiling
        yN = mq.NORTH_Y
        sc.line([(0, yN, ZCL), (30.94, yN, ZCL), (30.94, 29.95, ZCL), (0, 29.95, ZCL), (0, yN, ZCL)], color="#b08d57", lw=.5, ls=(0, (5, 2)), z=-.3)
        notes.append(((30.94, 26.0, ZCL), "L", "Tan dashed line: the attic over the\nsouth half (ducts run here, above\nthe ceiling)", "#8a6a3a", False))
        notes.append(((25.0, 7.5, Z0), "L", "North half: no attic. Its two\nregisters blow from the soffit", "#5b6168", False))
        notes.append(((8.0, 28.5, Z0), "R", "SECOND FLOOR (Apt B)", "#5b6168", True))
    sc.fit(x0 + 2.05, y0 + .05, x1 - 2.05, y1 - .05); sc.draw()
    sc.margin_notes(notes, x0 + 2.0, x1 - 2.0, y1 - .1, y0 + .05, fs=4.6, gap=.09)
    sc.place_names()
    # compass on the paper
    cx, cy = x1 - 2.6, y0 + .45
    nv = np.array((0.139, -0.990, 0.0)); v = np.array((nv @ sc.r, nv @ sc.up)); v = v / np.linalg.norm(v) * .42
    bg.annotate("", xy=(cx + v[0], cy + v[1]), xytext=(cx, cy), arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.22", color=INK, lw=.9), zorder=40)
    bg.text(cx + v[0] * 1.3, cy + v[1] * 1.3, "N", fontsize=6.2, fontweight="bold", color=INK, ha="center", va="center", zorder=40)
    return sc


def ducts_sheet(pdf, m, unit):
    num = "MB-502" if unit == "1" else "MB-503"; name = "Apt A (first floor + basement)" if unit == "1" else "Apt B (second floor)"
    s = m.SYS[unit]
    if unit == "1":
        notes = [("This sheet", ["Apt A's supply and return ducts in 3D,", "seen from the south (Baird St side) and", "above. For understanding: sizes and", "positions are on MB-101, MB-102 and", "the schedule on MB-003."]),
                 ("How it works", ["The furnace in the first-floor closet", "blows DOWN into a plenum on the", "basement ceiling. One trunk runs east", "from it. Round branches leave the trunk",
                                   "between the joists."]),
                 ("Two kinds of branch", ["White: goes up through the floor to a", "first-floor register (follow the dotted", "line). Purple-filled: feeds a register in", "the basement itself."]),
                 ("Basement registers", ["Four, each with a lever. Close them to", "save heat when the basement is empty,", "but not more than two fully at once;", "installer to confirm at start-up."]),
                 ("Not shown", ["Bath fans, dryer and range hood ducts,", "and the vent pipes: see the plans and", "MB-501."])]
    else:
        notes = [("This sheet", ["Apt B's supply and return ducts in 3D,", "seen from the south (Baird St side) and", "above. For understanding: sizes and", "positions are on MB-103 and the", "schedule on MB-003."]),
                 ("How it works", ["The furnace in the second-floor closet", "blows UP into a trunk in the attic over", "the south half. Bedrooms and bath 2 get", "ceiling registers from it."]),
                 ("The north half", ["There is no attic over it. A duct in a", "soffit along the hall ceiling carries air", "north to the living room and kitchen."]),
                 ("Not shown", ["Bath fans, dryer and range hood ducts,", "and the vent pipes: see MB-103 and", "MB-501. The roof is left off."])]
    fig, bg = m.sheet(num, f"3D: {name.split(' (')[0]}'s ducts", f"Front building · {name}", notes, scale="3D view: not to scale · measure from the plans")
    m.head(bg, f"{name}: every duct and register in 3D", f"Furnace F-{unit}, {s['cfm']} CFM, {s['tons']:g} ton cooling. Each label gives the register's tag, its air (CFM), what it is and its size.")
    ducts3d(bg, m, unit, .7, .75, 13.2, 9.85)
    m.sx.save(fig, num, pdf)


def ducts_a(pdf, m): ducts_sheet(pdf, m, "1")


def ducts_b(pdf, m): ducts_sheet(pdf, m, "2")


# ---------------------------------------------------------------------------------------------- MB-401: the closets as built (plans and section)
def _x_box(bg, P, a, b, c, d_, fc="#e2c999", ec=WOOD_E, lw=.35, z=5):
    """A piece of lumber cut by the section: a rectangle with its two diagonals."""
    (x0, y0), (x1, y1) = P(a, b), P(c, d_)
    bg.add_patch(MPoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    bg.plot([x0, x1], [y0, y1], color=ec, lw=lw * .7, zorder=z + .01); bg.plot([x0, x1], [y1, y0], color=ec, lw=lw * .7, zorder=z + .01)


def closet_plan(bg, m, k, px, py, s, win):
    """One mech. closet in plan at s in. per ft (north down, like the floor plans), drawn as it is built: framed walls, the furnace cabinet, the
    tank in its pan, each pipe at its real width, the bifolds open. Labels to the right."""
    from shapely.geometry import LineString, Point, box
    from shapely.ops import unary_union
    SUP, RET, PVC, LS = m.SUP, m.RET, m.PVC, m.LS; D = m.D; fl = k
    xa, ya, xb, yb = win; W = box(*win); w = (xb - xa) * s; hgt = (yb - ya) * s
    P = lambda x, y: (px + (x - xa) * s, py + (y - ya) * s)
    def poly(g, **kw):
        g = g.intersection(W)
        for q in (g.geoms if hasattr(g, "geoms") else [g]):
            if q.geom_type == "Polygon" and not q.is_empty:
                kw2 = dict(kw); bg.add_patch(MPoly([P(*c_) for c_ in q.exterior.coords], closed=True, **kw2))
    def line(pts, **kw): bg.plot([P(*q)[0] for q in pts], [P(*q)[1] for q in pts], **kw)
    def circ(c_, r, **kw): bg.add_patch(Circle(P(*c_), r * s, **kw))
    def txt(x, y, t, fs=4.0, col=INK, rot=0, ha="center", bold=False, z=12):
        bg.text(*P(x, y), t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot, fontweight="bold" if bold else "normal", linespacing=1.1, zorder=z, path_effects=m.HALO)
    bg.add_patch(MPoly([P(xa, ya), P(xb, ya), P(xb, yb), P(xa, yb)], closed=True, fc="#fcfcfa", ec="#c8ccd2", lw=.4, zorder=1))
    c = mr.CLOSET; f = mr.FURN[k]; wh = mr.WH[k]; ch = mr.CHASE; T = mr.T
    # walls: gypsum both faces, the stud space between
    L = mq.layout(fl); walls = mr.wall_shape(fl)
    gaps = [box(w0 - .2, a0, w0 + .2, a1) if ax_ == "v" else box(a0, w0 - .2, a1, w0 + .2) for ax_, w0, a0, a1, *_ in L["bifolds"] + L["pair"] + L["doors"]]
    walls = walls.difference(unary_union(gaps))
    poly(walls, fc="#f4f4f1", ec="#5b6168", lw=.6, zorder=3); poly(walls.buffer(-.052, join_style=2), fc="#eadfc4", ec="#b9ad92", lw=.25, zorder=3.1)
    for jx in mr.joist_xs():
        if xa < jx < xb: line([(jx, ya), (jx, yb)], color="#c9a971", lw=.4, ls=(0, (5, 3)), zorder=2)
    for sv in mr.SERVICE: poly(sv, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5)), zorder=2.5)
    # the chase: 2x2 framing and gypsum on three sides, the closet's back wall behind
    ci = mr.CHASE_IN; ring = box(*ch).difference(box(*ci))
    poly(ring, fc="#f4f4f1", ec="#5b6168", lw=.5, zorder=4, hatch="/////"); poly(box(*ci), fc="white", ec="#9aa1a9", lw=.3, zorder=4.1)
    # the furnace cabinet (14 in. wide, 29-1/2 in. deep), its front to the hall
    poly(box(*f), fc="#e9ebee", ec=STEEL_E, lw=.9, zorder=5)
    poly(box(f[0], f[1], f[0] + .12, f[3]), fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=5.1)                    # the door panel's edge
    line([(f[0] + .12, f[1] + .1), (f[0] + .12, f[3] - .1)], color=STEEL_E, lw=.3, zorder=5.2)
    op = box(*(mr.F1_OPENING if k == "1" else mr.F2_OPENING)); poly(op, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.3)
    line([(op.bounds[0], op.bounds[1]), (op.bounds[2], op.bounds[3])], color=SUP, lw=.3, zorder=5.3); line([(op.bounds[0], op.bounds[3]), (op.bounds[2], op.bounds[1])], color=SUP, lw=.3, zorder=5.3)
    # the water heater: pan, jacket, tank, the blower on top, the gas valve to the hall, hot and cold
    circ(wh, mr.PAN_R, fc="#eef3f8", ec="#3f7fbf", lw=.7, zorder=4.5); circ(wh, mr.PAN_R - .04, fc="none", ec="#3f7fbf", lw=.3, zorder=4.6)
    circ(wh, mr.WH_R, fc="#f4f4f1", ec=STEEL_E, lw=.9, zorder=5); circ(wh, mr.WH_R - .12, fc="none", ec="#9aa1a9", lw=.35, zorder=5.1)
    poly(box(wh[0] - .38, wh[1] - .32, wh[0] + .38, wh[1] + .32), fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=5.2)
    poly(box(wh[0] - mr.WH_R - .22, wh[1] - .16, wh[0] - mr.WH_R + .02, wh[1] + .16), fc="#b8bec6", ec=STEEL_E, lw=.5, zorder=5.2)
    for dx, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")): circ((wh[0] + dx, wh[1] - .55), .045, fc=col, ec=col, lw=.3, zorder=5.4)
    circ((wh[0] - .55, wh[1] + mr.WH_R - .05), .04, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=5.4)
    if k == "1":
        poly(box(*mr.KSTACK), fc=m.SUPF, ec=SUP, lw=.7, zorder=5); kb = mr.KSTACK
        line([(kb[0], kb[1]), (kb[2], kb[3])], color=SUP, lw=.3, zorder=5.1); line([(kb[0], kb[3]), (kb[2], kb[1])], color=SUP, lw=.3, zorder=5.1)
        for a_, b_ in mr.R1B_BAYS:
            poly(box(a_, mr.R1B_WALL[0], b_, mr.R1B_WALL[1]), fc="#dbe8f4", ec=RET, lw=.6, zorder=5)
            line([(a_, mr.R1B_WALL[0]), (b_, mr.R1B_WALL[1])], color=RET, lw=.3, zorder=5.1); line([(a_, mr.R1B_WALL[1]), (b_, mr.R1B_WALL[0])], color=RET, lw=.3, zorder=5.1)
    else:
        plat = box(c[0], mr.R2_PLAT_Y, f[2], c[3]).difference(box(*ch)).difference(box(*f))
        poly(plat, fc="#e6eff8", ec=RET, lw=.5, zorder=3.5)
    # the pipes at their real width, each with its centre line; risers as rings
    for v in D["vent"]:
        wv = mr.OD[v["dia"]] / 12; ex = v["kind"] == "exhaust"
        if v["fl"] == fl:
            poly(mr.band(v["path"], wv), fc="#bfe0da" if ex else "white", ec=PVC, lw=.55, zorder=6)
            line(v["path"], color=PVC, lw=.25, ls=(0, (6, 2, 1, 2)), zorder=6.1)
        if v["fl"] == fl or v["unit"] == "1":
            circ(v["riser"], wv / 2, fc="#bfe0da" if ex else "white", ec=PVC, lw=.7, zorder=6.2); circ(v["riser"], wv / 2 - .022, fc="none", ec=PVC, lw=.25, zorder=6.3)
            if v["unit"] == "1" and fl == "2": circ(v["riser"], wv / 2 + .05, fc="none", ec=m.RATED, lw=.6, zorder=6.3)
    poly(box(*mr.LINES2), fc="#3f7fbf", ec="#2b5c8f", lw=.3, zorder=6)
    if k == "2":
        for kt in D["kits"]: circ(kt["term"], mr.KIT_OD[kt["dia"]] / 24, fc="none", ec=PVC, lw=.5, ls=(0, (2, 1)), zorder=6.4)
    # the line set, the return grille, the bifolds
    lc = mr.LS_CLOSET; line(lc, color=LS, lw=1.0, ls=(0, (1, 1.2)), zorder=6.6); circ(lc[0], .06, fc="white", ec=LS, lw=.7, zorder=6.7)
    rt = next(r for r in D["rets"] if r["fl"] == fl); xw = c[0] - T / 2; g0, g1 = rt["at"] - rt["w"] / 2, rt["at"] + rt["w"] / 2
    poly(box(xw - T / 2 - .04, g0, xw - T / 2 + .1, g1), fc="white", ec=RET, lw=.8, zorder=7, ls=(0, (3, 1.5)) if rt["high"] else "-")
    for i in range(1, 8): line([(xw - T / 2 - .04, g0 + (g1 - g0) * i / 8), (xw - T / 2 + .1, g0 + (g1 - g0) * i / 8)], color=RET, lw=.25, zorder=7.1)
    a0, a1 = mr.MDOOR; pw = (a1 - a0) / 4; th = math.radians(68)
    line([(xw, a0), (xw, a1)], color="#8d949c", lw=.3, ls=(0, (2, 2)), zorder=4)                              # the track
    for ys_, sg in ((a0, 1), (a1, -1)):
        p0 = (xw, ys_); p1 = (xw - pw * math.sin(th), ys_ + sg * pw * math.cos(th)); p2 = (xw, ys_ + sg * 2 * pw * math.cos(th))
        for a_, b_ in ((p0, p1), (p1, p2)): poly(LineString([a_, b_]).buffer(.057, cap_style=2), fc="#efe6d4", ec=WOOD_E, lw=.5, zorder=7.5)
    # names inside the things
    fx = (f[0] + f[2]) / 2 + .1; fy = (f[1] + f[3]) / 2
    txt((f[0] + op.bounds[0]) / 2 + .06, fy, f"F-{k}", fs=5.0, col=SUP, bold=True)
    txt(wh[0] + .53, wh[1] + .12, f"WH-{k}", fs=4.2, col=INK, bold=True)
    txt(xa + .12, yb - .14, "HALL", fs=3.8, col=GREY, ha="left"); txt(21.74, ya + .1, "KITCHEN", fs=3.8, col=GREY); txt(xa + .12, 20.4, "BEDROOM 2", fs=3.8, col=GREY, ha="left")
    txt(xb - .19, ya + .1, "BATH 2", fs=3.8, col=GREY, ha="right")
    # dimensions: along the back wall (west, right) and across the furnace (south, top)
    def dim_v(x, y0, y1, t, side=1):
        line([(x, y0), (x, y1)], color="#333", lw=.35, zorder=9)
        for q in (y0, y1): bg.plot([P(x, q)[0] - .035, P(x, q)[0] + .035], [P(x, q)[1] - .035, P(x, q)[1] + .035], color="#333", lw=.55, zorder=9)
        bg.text(P(x, 0)[0] + .06 * side, P(0, (y0 + y1) / 2)[1], t, fontsize=3.6, rotation=90, ha="center", va="center", color=INK, zorder=12, path_effects=m.HALO)
    def dim_h(y, x0_, x1_, t, up=1):
        line([(x0_, y), (x1_, y)], color="#333", lw=.35, zorder=9)
        for q in (x0_, x1_): bg.plot([P(q, y)[0] - .035, P(q, y)[0] + .035], [P(q, y)[1] - .035, P(q, y)[1] + .035], color="#333", lw=.55, zorder=9)
        bg.text(P((x0_ + x1_) / 2, 0)[0], P(0, y)[1] + .06 * up, t, fontsize=3.6, ha="center", va="center", color=INK, zorder=12, path_effects=m.HALO)
    xd = c[2] + T + .13
    for y0_, y1_ in ((c[1], ch[1]), (ch[1], ch[3]), (f[1], f[3])): dim_v(xd, y0_, y1_, m.ftin(y1_ - y0_), side=-1)   # the text on the wall's side: a joist line runs just past the dimension
    yd = c[3] + T + .16
    dim_h(yd, f[0], f[2], m.ftin(f[2] - f[0]) + " furnace"); dim_h(yd + .29, c[0], c[2], m.ftin(c[2] - c[0]) + " inside")
    return P


def closet_section2(bg, m, bx, by, s, YN, YS, zb, ztop):
    """The section through both closets looking west, at s in. per ft, drawn as it is built: framing cut, the furnaces' fronts, the tanks,
    each pipe at its width, the kits and their boots."""
    SUP, SUPF, RET, PVC, LS, RATED = m.SUP, m.SUPF, m.RET, m.PVC, m.LS, m.RATED
    S = lambda y, z: (bx + (YS - y) * s, by + (z - zb) * s)
    def R(y0, z0, y1, z1, **kw):
        (a, b), (c_, d_) = S(y0, z0), S(y1, z1); bg.add_patch(MPoly([(a, b), (c_, b), (c_, d_), (a, d_)], closed=True, **kw))
    def ln(pts, **kw): bg.plot([S(*q)[0] for q in pts], [S(*q)[1] for q in pts], **kw)
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    c = mr.CLOSET; ch = mr.CHASE; T = mr.T; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; C2z = F2Z + mr.C2
    # ---- the closets' back wall (beyond), light
    for z0 in (0.0, F2Z): R(c[1], z0, c[3], z0 + 8.0, fc="#fbfaf6", ec="none", zorder=1)
    # ---- floors: a joist seen from its side (they run north-south, assumed), the subfloor on it, gypsum under where there is a ceiling
    def floor(z0, z1, gyp=False, rated=False):
        R(YN, z0 + (.1 if gyp else 0), YS, z1 - .0625, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3)
        for i in (1, 2, 3): ln([(YN, z0 + (z1 - z0) * i / 4 + .03), (YS, z0 + (z1 - z0) * i / 4)], color="#dcc79c", lw=.25, zorder=3.1)       # the grain
        R(YN, z1 - .0625, YS, z1, fc="#d8c08f", ec=WOOD_E, lw=.35, zorder=3.2)
        if gyp: R(YN, z0, YS, z0 + .1, fc="#f6dde3" if rated else "#f4f4f1", ec=RATED if rated else GYP_E, lw=.4, zorder=3.2)
        if rated:
            (a, b), (c_, d_) = S(YN, z0), S(YS, z1)
            bg.add_patch(MPoly([(a, b), (c_, b), (c_, d_), (a, d_)], closed=True, fc="none", ec=RATED, lw=.9, ls=(0, (4, 1.5)), zorder=3.4))
    floor(-1.0, 0.0); floor(8.0, F2Z, gyp=True, rated=True)
    R(YN, C2z, YS, C2z + .05, fc="#f4f4f1", ec=GYP_E, lw=.35, zorder=3.2); R(YN, C2z + .05, YS, C2z + .6, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3)
    # attic insulation: loose fill, drawn as a soft scalloped band
    ys = np.linspace(mr.GABLE["y0"] + .4, YS, 60)
    top = [(y, min(C2z + .6 + 1.05 + .07 * math.sin(y * 9), F2Z + mr.roof2(y) - .05)) for y in ys]
    bg.add_patch(MPoly([S(ys[0], C2z + .6)] + [S(*q) for q in top] + [S(YS, C2z + .6)], closed=True, fc="#fbf1c9", ec="#d1b65a", lw=.3, zorder=2.5))
    # ---- the roof: rafter, sheathing and shingles, 6/12 (assumed)
    rfz = lambda y: F2Z + mr.roof2(y); yr = [y for y in np.linspace(mr.GABLE["y0"] - .9, YS, 40)]; rr = lambda y: C2z + mr.GABLE["pitch"] * min(y - mr.GABLE["y0"], mr.GABLE["y1"] - y)
    bg.add_patch(MPoly([S(y, rr(y)) for y in yr] + [S(y, rr(y) + mr.ROOF_T - .08) for y in yr[::-1]], closed=True, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3))
    bg.add_patch(MPoly([S(y, rr(y) + mr.ROOF_T - .08) for y in yr] + [S(y, rr(y) + mr.ROOF_T) for y in yr[::-1]], closed=True, fc="#5b6168", ec="#2c3036", lw=.3, zorder=3.1))
    # ---- the closets' north and south walls, cut: plates with a cross, the stud space, gypsum each face
    def wall(y0, z0, z1):
        R(y0, z0, y0 + T, z1, fc="#f4f4f1", ec="#5b6168", lw=.5, zorder=4); R(y0 + .052, z0, y0 + T - .052, z1, fc="#eadfc4", ec="#b9ad92", lw=.25, zorder=4.1)
        _x_box(bg, S, y0 + .052, z0, y0 + T - .052, z0 + .125, z=4.2)
        for a in (z1 - .25, z1 - .125): _x_box(bg, S, y0 + .052, a, y0 + T - .052, a + .125, z=4.2)
    for z0 in (0.0, F2Z): wall(c[1] - T, z0, z0 + 8.0); wall(c[3], z0, z0 + 8.0)
    # ---- the chase at the back (its gypsum face seen through), both floors
    for z0 in (0.0, F2Z): R(ch[1], z0, ch[3], z0 + 8.0, fc="#eef2f1", ec="#7d8a8a", lw=.45, ls=(0, (4, 2)), zorder=2)
    # ---- the basement plenum under F-1 and the trunk leaving toward the viewer
    zp = -1.0 - mr.PLEN1_D / 12; R(mr.PLEN1[1], zp, mr.PLEN1[3], -1.0, fc=SUPF, ec=SUP, lw=.7, zorder=5)
    ty = mr.TRUNK["B"][0][1]; tw = mr.TRUNK_W["B"] / 2; R(ty - tw, zp + .03, ty + tw, -1.03, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.1)
    ln([(ty - tw, zp + .03), (ty + tw, -1.03)], color=SUP, lw=.3, zorder=5.2); ln([(ty - tw, -1.03), (ty + tw, zp + .03)], color=SUP, lw=.3, zorder=5.2)
    R(mr.F1_OPENING[1], -1.0, mr.F1_OPENING[3], 0.0, fc=SUPF, ec=SUP, lw=.5, zorder=5)
    # ---- a furnace's front: cabinet, two door panels, louvres, the plate
    def furnace(z0, z1):
        R(f[1], z0, f[3], z1, fc="#e9ebee", ec=STEEL_E, lw=.8, zorder=6); zm = z0 + (z1 - z0) * .52
        R(f[1] + .06, z0 + .06, f[3] - .06, zm - .03, fc="#f1f2f4", ec=STEEL_E, lw=.35, zorder=6.1); R(f[1] + .06, zm + .03, f[3] - .06, z1 - .06, fc="#f1f2f4", ec=STEEL_E, lw=.35, zorder=6.1)
        for i in range(6): ln([(f[1] + .2, z0 + .2 + i * .08), (f[3] - .2, z0 + .2 + i * .08)], color="#7a8088", lw=.3, zorder=6.2)
        R(f[1] + .3, zm + .3, f[3] - .3, zm + .55, fc="#cfd3d8", ec=STEEL_E, lw=.3, zorder=6.2)
    def coil(z0, z1):
        R(f[1], z0, f[3], z1, fc="#dfe9f3", ec=STEEL_E, lw=.8, zorder=6); R(f[1] + .08, z0 + .08, f[3] - .08, z1 - .08, fc="#eaf1f8", ec=STEEL_E, lw=.3, zorder=6.1)
        ym = (f[1] + f[3]) / 2; ln([(f[1] + .16, z0 + .2), (ym, z1 - .2), (f[3] - .16, z0 + .2)], color="#6b93b8", lw=.6, zorder=6.2)          # the A-coil inside
        for dz in (.35, .6): bg.add_patch(Circle(S(f[1] + .2, z0 + dz), .016, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=6.3))
    def heater(z0):
        y = wh[1]; r = mr.WH_R
        R(y - mr.PAN_R, z0, y + mr.PAN_R, z0 + .17, fc="#eef3f8", ec="#3f7fbf", lw=.6, zorder=6)
        R(y - r + .12, z0 + .02, y + r - .12, z0 + .5, fc="#8d949c", ec=STEEL_E, lw=.4, zorder=6.1)
        from matplotlib.patches import FancyBboxPatch
        (a, b), (c_, d_) = S(y + r, z0 + .5), S(y - r, z0 + 5.0)
        bg.add_patch(FancyBboxPatch((a + .03, b), c_ - a - .06, d_ - b, boxstyle="round,pad=0,rounding_size=0.05", fc="#f4f4f1", ec=STEEL_E, lw=.8, zorder=6.2, mutation_aspect=1))
        bg.add_patch(MPoly([(a, b), (c_, b), (c_, b + .08), (a, b + .08)], closed=True, fc="#f4f4f1", ec=STEEL_E, lw=.6, zorder=6.25))
        for zz in (.62, 4.85): ln([(y - r, z0 + zz), (y + r, z0 + zz)], color="#9aa1a9", lw=.3, zorder=6.3)
        R(y - .35, z0 + 5.0, y + .35, z0 + 5.6, fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=6.3)                 # the blower
        R(y - .16, z0 + .95, y + .16, z0 + 1.4, fc="#b8bec6", ec=STEEL_E, lw=.5, zorder=6.4)                 # the gas valve (on the hall side: in front)
        bg.add_patch(Circle(S(y, z0 + 1.17), .022, fc="#3a3f45", ec="none", zorder=6.5))
        R(y - .3, z0 + 2.6, y + .3, z0 + 3.3, fc="white", ec="#9aa1a9", lw=.3, zorder=6.4)                   # the label
        ln([(y - r + .02, z0 + 4.6), (y - r - .09, z0 + 4.6), (y - r - .09, z0 + .3)], color="#c98a4b", lw=.9, zorder=6.4)   # relief valve pipe to the pan
        for dy, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")): ln([(y + dy, z0 + 5.0), (y + dy, z0 + 5.3)], color=col, lw=1.1, zorder=6.2)
    coil(*Z1["coil"]); furnace(*Z1["furn"])
    R(f[1], Z1["ret"][0], f[3], Z1["ret"][1], fc="#dbe8f4", ec=RET, lw=.8, zorder=6)
    R(f[1] - .04, Z1["ret"][0] + .05, f[3] + .04, Z1["ret"][0] + .2, fc="white", ec=RET, lw=.5, zorder=6.1)   # the filter rack
    heater(0.0)
    # Apt B: the platform with B-RET's grille in its face, F-2 on it, CC-2 on top, the supply up to the attic plenum
    rb = next(r for r in m.D["rets"] if r["name"] == "B-RET"); zpl = F2Z + Z2["plat"][1]
    R(mr.R2_PLAT_Y, F2Z, c[3], zpl, fc="#e6eff8", ec=RET, lw=.8, zorder=5.5)
    g0, g1 = rb["at"] - rb["w"] / 2, rb["at"] + rb["w"] / 2; R(g0, F2Z + .08, g1, zpl - .08, fc="white", ec=RET, lw=.8, zorder=5.6)
    for i in range(1, 9): ln([(g0 + .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9), (g1 - .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9)], color=RET, lw=.3, zorder=5.7)
    furnace(F2Z + Z2["furn"][0], F2Z + Z2["furn"][1]); coil(F2Z + Z2["coil"][0], F2Z + Z2["coil"][1])
    zt = C2z + .6 + mr.INS["trunk"]
    R(mr.F2_OPENING[1], F2Z + Z2["sup"][0], mr.F2_OPENING[3], zt, fc=SUPF, ec=SUP, lw=.6, zorder=6)
    R(mr.PLEN2[1], zt, mr.PLEN2[3], zt + 8 / 12, fc=SUPF, ec=SUP, lw=.7, zorder=6.2)
    heater(F2Z)
    # ---- the vent pipes, drawn at their width; collars at the 1-hr floor; the kits with their boots
    def pipe(pts, fc, z=7):
        from shapely.geometry import LineString
        g = LineString(pts).buffer(mr.OD[3] / 24, cap_style=2, join_style=2)
        bg.add_patch(MPoly([S(*q) for q in g.exterior.coords], closed=True, fc=fc, ec=PVC, lw=.5, zorder=z))
    for who, v in mr.VENTS.items():
        f0 = 0.0 if v["unit"] == "1" else F2Z; top = mr.kit_el(who) - mr.els()["ff1"]
        for kind, pth in v["pipes"].items():
            fc = "#bfe0da" if kind == "exhaust" else "white"
            zr = v.get("zk", {}).get(kind, v["zrun"]); z0_ = v["z0"] - (v["zrun"] - zr); yk = pth[-1][1]
            pts = [(pth[0][1], f0 + z0_), (pth[0][1], f0 + zr), (yk, f0 + zr), (yk, rr(yk) - .1)]
            pts = [q for i, q in enumerate(pts) if i == 0 or math.dist(q, pts[i - 1]) > 1e-6]
            pipe(pts, fc, z=7 if kind == "exhaust" else 6.9)
            if v["unit"] == "1":
                for zz in (7.84, F2Z): R(yk - .23, zz, yk + .23, zz + .16, fc="#b3261e", ec="#7a1410", lw=.3, zorder=7.5)
        ky = v["kit"][1]; r_ = mr.KIT_OD[v["dia"]] / 24
        R(ky - r_, rr(ky) - .45, ky + r_, top, fc="#e6f3f1", ec=PVC, lw=.6, zorder=7.6)
        R(ky - r_ * 1.5, top, ky + r_ * 1.5, top + .12, fc="#bfe0da", ec=PVC, lw=.5, zorder=7.7)
        zb_ = rr(ky) + mr.ROOF_T
        bg.add_patch(MPoly([S(ky - r_ * 2.6, rr(ky - r_ * 2.6) + mr.ROOF_T), S(ky + r_ * 2.6, rr(ky + r_ * 2.6) + mr.ROOF_T), S(ky + r_ * 1.15, zb_ + .45), S(ky - r_ * 1.15, zb_ + .45)],
                           closed=True, fc="#4a4f57", ec="#2c3036", lw=.3, zorder=7.8))
    lx = mr.LINES2; ln([((lx[1] + lx[3]) / 2, -1.5), ((lx[1] + lx[3]) / 2, F2Z + .6)], color="#3f7fbf", lw=.9, zorder=6.5)
    for k_, f0 in (("1", 0.0), ("2", F2Z)):
        lc = mr.LS_CLOSET
        ln([(lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][1], f0 + mr.LS_Z), (lc[1][1] - .2, f0 + mr.LS_Z), (c[1], f0 + mr.LS_WALL_Z), (YN, f0 + mr.LS_WALL_Z)], color=LS, lw=1.0,
           ls=(0, (1, 1.2)), zorder=8)
    # A1-RET's box over the doors comes into F-1's return box from the front (toward the viewer): its opening
    ra = next(r for r in m.D["rets"] if r["name"] == "A1-RET"); g0, g1 = max(ra["at"] - ra["w"] / 2, f[1]), min(ra["at"] + ra["w"] / 2, f[3])
    return S, dict(zp=zp, zt=zt, zpl=zpl, rr=rr, C2z=C2z)


def _col_notes(bg, P, xl, y0, y1, items, fs=4.0, ha="left"):
    """Labels in a column beside a drawing, each level with its point where the others allow, with a leader."""
    items = sorted(items, key=lambda q: -P(*q[0])[1]); y = y1
    hs = [(t.count("\n") + 1) * fs * .0185 for _a, t, _c, _b in items]; ys = []
    for (a, t, col, bold), h in zip(items, hs):
        yc = min(y - h / 2, P(*a)[1]); ys.append(yc); y = yc - h / 2 - .07
    y = y0
    for i in range(len(items) - 1, -1, -1):
        yc = max(ys[i], y + hs[i] / 2); ys[i] = yc; y = yc + hs[i] / 2 + .07
    for (a, t, col, bold), yc in zip(items, ys):
        ax_, ay_ = P(*a); bg.plot([ax_, xl + (-.03 if ha == "left" else .03)], [ay_, yc], color="#5b6168", lw=.3, zorder=11)
        bg.add_patch(Circle((ax_, ay_), .016, fc="#5b6168", ec="none", zorder=11))
        bg.text(xl, yc, t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.1, zorder=12, fontweight="bold" if bold else "normal")


def closets_sheet(pdf, m):
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED
    notes = [("This sheet", ["A plan of each mech. closet, drawn as", "it is built. The section through both is", "on MB-402, with the same in 3D."]),
             ("Joists", ["Dashed tan lines: ASSUMED north-south,", "16 in. o.c., on every level. Each riser,", "the supply opening and A1-KIT's stack", "sit between two joists. Push up one",
                         "ceiling tile and look; if they run", "elsewhere, shift or head off (structural)."]),
             ("Clearances", ["Each furnace 3 in. clear at the sides", "and back; 30 x 30 in. of working space", "in the hall in front of each appliance", "with the doors open (IRC M1305.1).",
                             "Either one comes out through the 4'-5\"", "doors without moving the other."]),
             ("Verify", ["Cabinet sizes, vent lengths, kit spacing", "and clearances against the chosen", "models' manuals before framing."])]
    fig, bg = m.sheet("MB-401", "Mech. closets: plans", "Front building · both apartments", notes, scale="Plans 3/4 in. = 1 ft on 11 x 17 · north is down")
    m.head(bg, "The two mech. closets as built: Apt A's on the first floor, Apt B's over it on the second",
           "Plans at 3/4 in. = 1 ft. North is down the sheet, as on the floor plans; the hall and the doors are on the left of each plan.")
    c = mr.CLOSET; f = mr.FURN["1"]; wh = mr.WH["1"]; V = mr.VENTS
    s = .75; win = (19.05, 14.25, 23.85, 20.75); pw = (win[2] - win[0]) * s; ph = (win[3] - win[1]) * s
    yt = 9.72; LW, RW = 1.08, 1.42; a0, a1 = mr.MDOOR; xw = c[0] - mr.T / 2
    for i, k in enumerate(("1", "2")):
        bx = .7 + i * (LW + pw + RW + .1); px = bx + LW; py = yt - .2 - ph
        bg.text(bx, yt, f"{i + 1}  CLOSET {k}: {'FIRST FLOOR (Apt A)' if k == '1' else 'SECOND FLOOR (Apt B)'}", fontsize=6.2, fontweight="bold", color=INK, va="center")
        P = closet_plan(bg, m, k, px, py, s, win)
        rt = next(r for r in m.D["rets"] if r["fl"] == k)
        if k == "1":
            right = [((22.6, f[3] - .2), "FURNACE F-1 (downflow) on\ncooling coil CC-1: 14 x 29-1/2 in.\ncabinet, 3 in. clear all round", SUP, True),
                     (((mr.R1B_BAYS[1][0] + mr.R1B_BAYS[1][1]) / 2 + .3, (mr.R1B_WALL[0] + mr.R1B_WALL[1]) / 2), "AL-RET's two metal stacks in\nthe wall, up from the basement", RET, False),
                     ((mr.F1_OPENING[2] - .1, mr.F1_OPENING[1] + .2), "Supply opening DOWN through\nthe floor (crossed), under F-1", SUP, False),
                     ((22.35, 17.93), "VENT CHASE: 2x2 framing and\n5/8 in. gypsum; all four pipes\nrise inside it", INK, True),
                     ((22.9, 16.6), "WH-1's exhaust (tinted) and\nintake, 3 in. PVC", PVC, False),
                     ((mr.LINES2[2], mr.LINES2[1] + .1), "Apt B's gas, condensate and\npan drain (blue), in the chase", "#2b5c8f", False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-1: 50 gal,\n22 in. across, in a 24 in. pan\nwith a drain", INK, True),
                     ((wh[0] + .3, wh[1] - .55), "Cold (blue) and hot (red):\nplumbing set", GREY, False)]
            left = [((xw - .1, rt["at"] + .6), "RETURN A1-RET\n30 x 8 in. grille OVER\nthe doors (dashed),\nboxed into F-1's\nreturn box", RET, True),
                    ((20.75, 17.9), "F-1's exhaust and\nintake, 3 in. PVC,\ninto the chase", PVC, False),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((19.5, mr.SERVICE[1].centroid.y - .3), "Working space\n30 x 30 in. in front\nof each appliance\n(dashed)", SUP, False),
                    ((mr.LS_CLOSET[0][0], mr.LS_CLOSET[0][1] - .9), "Line set LS-1 (red\ndots): up the front\ncorner, under the\nceiling, out through\nthe kitchen wall", LS, False),
                    (((mr.KSTACK[0] + mr.KSTACK[2]) / 2, mr.KSTACK[1] + .1), "A1-KIT's 4 x 8 in.\nstack, up from the\nbasement to the\nkitchen register", SUP, True)]
        else:
            right = [((22.6, f[3] - .2), "FURNACE F-2 (upflow) under\ncooling coil CC-2, on a 16 in.\nreturn platform (pale blue)", SUP, True),
                     ((mr.F2_OPENING[2] - .1, mr.F2_OPENING[1] + .2), "Supply opening UP between\ntwo ceiling joists (crossed)", SUP, False),
                     ((22.35, 17.93), "VENT CHASE: closed and\ngypsum-lined here. Apt A's four\npipes pass inside (red rings:\nfirestops at the floor)", INK, True),
                     ((mr.LINES2[2], mr.LINES2[1] + .1), "Apt B's gas, condensate and\npan drain go down the chase", "#2b5c8f", False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-2: 50 gal,\nin a 24 in. pan with a drain", INK, True)]
            left = [((c[0] + .05, rt["at"] + .6), "RETURN B-RET\n24 x 14 in. filter grille,\nlow, in the platform's\nface under the\nshortened doors", RET, True),
                    ((V["F-2"]["kit"][0] - .15, V["F-2"]["kit"][1]), "F-2's two pipes rise\nhere, beside the chase", PVC, False),
                    ((V["WH-2"]["kit"][0] - .18, V["WH-2"]["kit"][1]), "WH-2's two pipes rise\nhere. Dashed rings:\nthe kits on the roof", PVC, False),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((mr.LS_CLOSET[1][0], mr.LS_CLOSET[1][1] + .9), "Line set LS-2\n(red dots)", LS, False)]
        _col_notes(bg, P, px + pw + .1, py, py + ph - .02, right); _col_notes(bg, P, px - .1, py, py + ph - .02, left, ha="right")
    # ---- key and notes under the plans
    yk = yt - .2 - ph - .32; xk = .7
    m.h2(bg, xk, yk, "IN THE PLANS", 6.0); yk -= .2
    key = [("joist", "Joist as ASSUMED: look before cutting"), ("wall", "Framed wall: gypsum each face, studs between"), ("pvcx", "PVC exhaust (tinted), with its centre line"),
           ("pvci", "PVC air intake (white)"), ("ring", "Riser: a pipe going up"), ("fire", "Firestop ring where a pipe passes the 1-hr floor"),
           ("ls", "Refrigerant line set"), ("svc", "30 x 30 in. working space, doors open"), ("open", "Opening through the floor or ceiling (crossed)")]
    for i, (kind, t) in enumerate(key):
        x = xk + (i % 3) * 4.1; y = yk - (i // 3) * .19
        if kind == "joist": bg.plot([x, x + .34], [y, y], color="#c9a971", lw=.6, ls=(0, (5, 3)))
        elif kind == "wall":
            bg.add_patch(MPoly([(x, y - .05), (x + .34, y - .05), (x + .34, y + .05), (x, y + .05)], closed=True, fc="#f4f4f1", ec="#5b6168", lw=.6))
            bg.add_patch(MPoly([(x, y - .028), (x + .34, y - .028), (x + .34, y + .028), (x, y + .028)], closed=True, fc="#eadfc4", ec="#b9ad92", lw=.25))
        elif kind in ("pvcx", "pvci"):
            bg.add_patch(MPoly([(x, y - .045), (x + .34, y - .045), (x + .34, y + .045), (x, y + .045)], closed=True, fc="#bfe0da" if kind == "pvcx" else "white", ec=PVC, lw=.55))
            if kind == "pvcx": bg.plot([x, x + .34], [y, y], color=PVC, lw=.25, ls=(0, (6, 2, 1, 2)))
        elif kind == "ring": bg.add_patch(Circle((x + .17, y), .055, fc="white", ec=PVC, lw=.7)); bg.add_patch(Circle((x + .17, y), .038, fc="none", ec=PVC, lw=.25))
        elif kind == "fire": bg.add_patch(Circle((x + .17, y), .06, fc="none", ec=RATED, lw=.7)); bg.add_patch(Circle((x + .17, y), .04, fc="white", ec=PVC, lw=.5))
        elif kind == "ls": bg.plot([x, x + .34], [y, y], color=LS, lw=1.0, ls=(0, (1, 1.2)))
        elif kind == "svc": bg.add_patch(MPoly([(x + .06, y - .055), (x + .28, y - .055), (x + .28, y + .055), (x + .06, y + .055)], closed=True, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5))))
        elif kind == "open":
            bg.add_patch(MPoly([(x + .08, y - .055), (x + .26, y - .055), (x + .26, y + .055), (x + .08, y + .055)], closed=True, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2))))
            bg.plot([x + .08, x + .26], [y - .055, y + .055], color=SUP, lw=.3); bg.plot([x + .08, x + .26], [y + .055, y - .055], color=SUP, lw=.3)
        bg.text(x + .44, y, t, fontsize=4.8, color=INK, va="center")
    yk -= 3 * .19 + .14
    m.h2(bg, xk, yk, "HOW THE TWO CLOSETS WORK", 6.0); yk -= .2
    for t in ["CLOSET 1 (Apt A). F-1 stands on its cooling coil and blows DOWN through the floor into a plenum on the basement ceiling. Its return box on top takes A1-RET (the grille over the "
              "doors) and AL-RET's two stacks in the south wall. Its two PVC pipes and WH-1's two enter the chase and rise.",
              "CLOSET 2 (Apt B). F-2 stands on a 16 in. platform that reaches the doors; B-RET is the filter grille in the platform's face, under the shortened door leaves. Its supply rises "
              "between two ceiling joists into the attic. Its two pipes and WH-2's rise in the closet beside the chase.",
              "THE CHASE takes Apt A's four pipes through Apt B's closet without opening into it: closed and gypsum-lined on the second floor, a listed firestop at each pipe where it "
              "passes the 1-hour floor. All four kits come out on the north slope of the south roof (MB-402)."]:
        yk = m.para(bg, xk, yk, t, 205, fs=5.0, lh=.135) - .06
    if yk < .8: print(f"   MB-401 notes run off the sheet (y {yk:.2f})")
    m.sx.save(fig, "MB-401", pdf)


def section_sheet(pdf, m):
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED; E = mr.els()
    notes = [("This sheet", ["The two stacked mech. closets twice:", "a section to build from, and the same", "thing in 3D to see how it goes together.", "Plans of each closet: MB-401."]),
             ("The section", ["Cut north-south through both closets,", "looking west from the hall side. South", "is on the left. Framing sizes, the 8'-0\"", "ceilings and the 6/12 roof are ASSUMED:",
                              "check on site."]),
             ("The 3D view", ["Seen from the hall with the door wall", "and the kitchen wall taken away;", "north is on the right. Not to scale."]),
             ("Colours", ["Purple: supply air. Blue: return air.", "Green: PVC vent pipe (the tinted one of", "each pair is the exhaust). Red dots or", "tubes: refrigerant line sets. Dark red:",
                          "the 1-hour floor and its firestops."])]
    fig, bg = m.sheet("MB-402", "Mech. closets: section and 3D", "Front building · both apartments", notes, scale="Section 3/8 in. = 1 ft on 11 x 17 · 3D view not to scale")
    m.head(bg, "The two stacked mech. closets: a section to build from, and the same thing in 3D")
    s2 = .375; YN, YS = 14.05, 22.75; zb, ztop = -2.0, 21.9
    m.h2(bg, .7, 9.9, "1  SECTION THROUGH BOTH CLOSETS, LOOKING WEST", 6.2)
    bg.text(.7, 9.75, "3/8 in. = 1 ft · south is on the left · roof 6/12 assumed", fontsize=4.6, color=GREY, va="center")
    bx = 1.95; by = 9.6 - (ztop - zb) * s2
    S, G = closet_section2(bg, m, bx, by, s2, YN, YS, zb, ztop)
    c = mr.CLOSET; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; ch = mr.CHASE; fy = (f[1] + f[3]) / 2
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    lab(fy, sum(Z1["furn"]) / 2 + .24, "F-1", col=SUP, fs=5.0, bold=True); lab(fy, Z1["coil"][0] + .3, "CC-1", col="#2b5c8f", fs=4.0, bold=True)
    lab(fy, sum(Z1["ret"]) / 2 + .2, "return\nbox", col=RET, fs=3.8); lab(wh[1], 3.9, "WH-1", fs=5.0, bold=True)
    lab(fy, F2Z + sum(Z2["furn"]) / 2 + .24, "F-2", col=SUP, fs=5.0, bold=True); lab(fy, F2Z + Z2["coil"][0] + .3, "CC-2", col="#2b5c8f", fs=4.0, bold=True)
    lab(wh[1], F2Z + 3.9, "WH-2", fs=5.0, bold=True)
    lab((ch[1] + ch[3]) / 2 + .32, 2.2, "VENT CHASE", col="#55606a", fs=3.6, rot=90); lab((ch[1] + ch[3]) / 2 + .47, F2Z + 2.3, "VENT CHASE", col="#55606a", fs=3.6, rot=90)
    lab(21.5, 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90); lab(21.5, F2Z + 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90)
    lab(14.2, 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90); lab(14.2, F2Z + 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90)
    lab(21.7, G["C2z"] + 1.3, "ATTIC", col="#8a7420", fs=3.7); lab(15.6, -1.5, "BASEMENT", col=GREY, fs=3.7)
    PS = lambda y, z: S(y, z)
    right = [((mr.VENTS["WH-2"]["kit"][1], mr.kit_el("WH-2") - E["ff1"] - .5), "Four concentric vent kits,\n2 ft over the roof (12 in. +\n12 in. of snow)", PVC, True),
             ((mr.VENTS["WH-2"]["kit"][1] - .3, G["rr"](mr.VENTS["WH-2"]["kit"][1]) + mr.ROOF_T + .2), "Roof boot at each kit:\nwith the reroof", INK, False),
             ((15.3, G["C2z"] + 1.0), "Attic: loose-fill insulation;\nthe trunk wrapped R-8", "#8a7420", False),
             ((YN, F2Z + mr.LS_WALL_Z), "LS-2 out under the kitchen\nceiling to AC-2 (MB-202)", LS, True),
             ((16.52, F2Z + 7.4), "WH-2's exhaust and intake\n(3 in. PVC)", PVC, False),
             ((wh[1] - .16, F2Z + 1.17), "Gas valve, on the hall side", INK, False),
             ((wh[1] - mr.WH_R - .09, F2Z + 2.4), "Relief valve pipe to the pan", "#8a5a2b", False),
             ((wh[1] - 1.0, F2Z + .1), "24 in. pan with a drain", "#2b5c8f", False),
             ((15.0, 8.5), "1-HOUR FLOOR: only these\npipes pass, each in a listed\nfirestop (red collars)", RATED, True),
             ((YN, mr.LS_WALL_Z), "LS-1 out under the kitchen\nceiling to AC-1", LS, True),
             ((wh[1] - .1, 6.6), "WH-1's two pipes rise,\nthen into the chase", PVC, False),
             ((wh[1] - .16, 1.17), "Gas valve; relief pipe; pan", INK, False),
             ((15.2, -.5), "First floor: joists assumed\nnorth-south (seen from the side)", "#6b4f22", False)]
    left = [((fy + .4, G["zt"] + .33), "Supply plenum and the\n14 x 8 trunk in the attic", SUP, True),
            ((fy + .5, F2Z + Z2["sup"][0] + .8), "Supply up between\ntwo ceiling joists", SUP, False),
            ((fy + .58, F2Z + sum(Z2["coil"]) / 2), "Cooling coil on top\nof the furnace", "#2b5c8f", False),
            ((fy + .58, F2Z + sum(Z2["furn"]) / 2), "Upflow furnace:\nair in at the bottom", SUP, False),
            ((18.9, F2Z + .7), "B-RET: 24 x 14 filter\ngrille in the 16 in.\nplatform's face", RET, True),
            ((fy + .58, sum(Z1["ret"]) / 2), "Return box: A1-RET\n(over the doors) and\nAL-RET's two stacks\nenter here", RET, True),
            ((fy + .58, sum(Z1["furn"]) / 2), "Downflow furnace:\nair in at the top", SUP, False),
            ((fy + .58, sum(Z1["coil"]) / 2), "Cooling coil under\nthe furnace", "#2b5c8f", False),
            ((fy + .7, G["zp"] + .3), "Plenum on the basement\nceiling; the 16 x 8 trunk\nleaves east (toward you)", SUP, True)]
    for z, t in ((0.0, f"FIRST FLOOR\nEL {E['ff1']:.1f}"), (F2Z, f"SECOND FLOOR\nEL {E['ff2']:.1f}")):
        left.append(((YS, z), t, INK, True))
    _col_notes(bg, PS, S(YN, 0)[0] + .32, by + .05, 9.55, right, fs=3.9); _col_notes(bg, PS, S(YS, 0)[0] - .12, by + .05, 9.55, left, fs=3.9, ha="right")
    def dim(y, z0, z1, t, dx=.07):
        (a, b), (c_, d_) = S(y, z0), S(y, z1); bg.plot([a, c_], [b, d_], color="#333", lw=.35, zorder=10)
        for e_ in (b, d_): bg.plot([a - .03, a + .03], [e_ - .03, e_ + .03], color="#333", lw=.55, zorder=10)
        bg.text(a + dx, (b + d_) / 2, t, fontsize=3.5, rotation=90, ha="center", va="center", color=INK, path_effects=m.HALO, zorder=12)
    dim(20.6, 0.0, 8.0, "8'-0\" (assumed)"); dim(20.6, F2Z, F2Z + 8.0, "8'-0\" (assumed)")
    kw = mr.VENTS["F-1"]["kit"][1]; dim(kw + .75, G["rr"](kw) + mr.ROOF_T, mr.kit_el("F-1") - E["ff1"], "2'-0\"", dx=-.07)
    m.h2(bg, 7.0, 9.9, "2  THE SAME, IN 3D: BOTH CLOSETS CUT OPEN", 6.2)
    bg.text(7.0, 9.75, "Seen from the hall; the door wall and the kitchen wall are taken away · not to scale", fontsize=4.6, color=GREY, va="center")
    closets_iso(bg, m, 7.0, .75, 13.2, 9.6)
    m.sx.save(fig, "MB-402", pdf)
