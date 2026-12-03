"""A small software renderer for the 3D sheets (numpy and PIL only).

True axonometric (parallel projection, so the model keeps its proportions), a depth buffer (what is behind is hidden, whatever the order
things are drawn in), a sun with cast shadows, sky light with contact shading in the corners, outline edges, glass, and a few surface
finishes (boards, concrete, earth, insulation, tile, shingles). The picture comes out as an image placed on the sheet; the labels stay
vector text on top of it and are placed where they cover nothing that matters (place_tags).

Frame: x, y on the ground and z up, in feet. `d` points from the model to the eye, `r` is the picture's right, `up` its up."""
import math
import os

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle
from PIL import Image, ImageDraw

DPI = int(os.environ.get("R3D_DPI", "220"))          # the picture's resolution on the sheet
SS = int(os.environ.get("R3D_SS", "2"))              # samples per pixel each way (smooth edges)

PLAIN, BOARDS, CONCRETE, EARTH, FLUFF, TILE, SHINGLE, METAL, CARPET, SIDING, GRASS = range(11)
_rng = np.random.RandomState(7)
_NOISE = _rng.rand(64, 64).astype(np.float32)
_HASH = _rng.rand(4096).astype(np.float32)


def vnoise(x, y, scale):
    """Smooth noise 0..1 over the plane (period 64 cells of `scale` ft)."""
    u = x / scale; v = y / scale
    i = np.floor(u).astype(np.int32); j = np.floor(v).astype(np.int32); fu = (u - i).astype(np.float32); fv = (v - j).astype(np.float32)
    fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv); i0 = i & 63; j0 = j & 63; i1 = (i + 1) & 63; j1 = (j + 1) & 63
    return (_NOISE[j0, i0] * (1 - fu) + _NOISE[j0, i1] * fu) * (1 - fv) + (_NOISE[j1, i0] * (1 - fu) + _NOISE[j1, i1] * fu) * fv


def rgb(c):
    return np.array(to_rgb(c), np.float32)


class R3:
    def __init__(self, bg, az=104, el=36, sun=(-.45, .75, .8)):
        a, e = math.radians(az), math.radians(el)
        self.bg = bg; self.d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        self.r = np.array([-math.sin(a), math.cos(a), 0.0]); self.up = np.cross(self.d, self.r)
        L = self.r * sun[0] + self.d * sun[1] + np.array([0, 0, 1.0]) * sun[2]; self.L = L / np.linalg.norm(L)     # toward the sun: from the upper left
        self.V = []; self.N = []; self.C = []; self.A = []; self.O = []; self.G = []; self.S = []; self.M = []; self.K = []
        self.lines = []; self.nobj = 0; self.groups = {}; self.ox = self.oy = 0.0; self.sc = 1.0; self.box_in = None; self.names = []
        self.key_objs = set(); self.img = None

    # ------------------------------------------------------------------ building the model
    def obj(self, key=False):
        self.nobj += 1
        if key: self.key_objs.add(self.nobj)
        return self.nobj

    def _grp(self, fam, n, p):
        k = (fam, round(float(n[0]), 3), round(float(n[1]), 3), round(float(n[2]), 3), round(float(n @ p), 3))
        return self.groups.setdefault(k, len(self.groups) + 1)

    def poly(self, pts, col, alpha=1.0, obj=None, mat=PLAIN, fam=None, two=True, shadow=True):
        """A flat convex face. Faces of one family that lie in one plane get no line between them."""
        pts = np.array(pts, float); n = np.cross(pts[1] - pts[0], pts[2] - pts[0]); ln = np.linalg.norm(n)
        if ln < 1e-12: return
        n = n / ln
        if n @ self.d < 0:
            if not two: return
            n = -n
        o = obj if obj is not None else self.obj(); g = self._grp(fam if fam is not None else ("o", o), n, pts[0]); c = rgb(col)
        for i in range(1, len(pts) - 1):
            self.V.append((pts[0], pts[i], pts[i + 1])); self.N.append((n, n, n)); self.C.append(c); self.A.append(alpha); self.O.append(o); self.G.append(g)
            self.S.append(False); self.M.append(mat); self.K.append(shadow)

    def box(self, x0, y0, z0, x1, y1, z1, col, alpha=1.0, obj=None, mat=PLAIN, fam=None, sides=None, top=None, top_mat=None, shadow=True):
        o = obj if obj is not None else self.obj()
        F = {"bottom": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], "top": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
             "y0": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "y1": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
             "x0": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], "x1": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]}
        for k, f in F.items():
            if sides is not None and k not in sides: continue
            c_ = top if (k == "top" and top is not None) else col
            self.poly(f, c_, alpha, o, top_mat if (k == "top" and top_mat is not None) else mat, fam, two=False, shadow=shadow)
        return o

    def _ring(self, a, n, ref=None):
        u = np.cross(a, ref if ref is not None else [0, 0, 1.0])
        if np.linalg.norm(u) < 1e-6: u = np.cross(a, [1.0, 0, 0])
        u = u / np.linalg.norm(u); v = np.cross(a, u)
        return [math.cos(t) * u + math.sin(t) * v for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]

    def _skin(self, c0, ring0, c1, ring1, r0, r1, col, alpha, o, g, mat, smooth=True, shadow=True):
        n = len(ring0); c = rgb(col)
        for i in range(n):
            j = (i + 1) % n
            a, b, c2, d_ = c0 + ring0[i] * r0, c0 + ring0[j] * r0, c1 + ring1[j] * r1, c1 + ring1[i] * r1
            fn = np.cross(b - a, d_ - a)
            if np.linalg.norm(fn) < 1e-12: fn = ring0[i]
            for tri, nn in (((a, b, c2), (ring0[i], ring0[j], ring1[j])), ((a, c2, d_), (ring0[i], ring1[j], ring1[i]))):
                self.V.append(tri); self.N.append(nn); self.C.append(c); self.A.append(alpha); self.O.append(o); self.G.append(g); self.S.append(smooth); self.M.append(mat)
                self.K.append(shadow)

    def tube(self, p0, p1, r, col, n=28, alpha=1.0, obj=None, mat=METAL, caps=True, r1=None, shadow=True):
        """A round pipe or duct from p0 to p1 (a cone if r1 is given)."""
        p0, p1 = np.array(p0, float), np.array(p1, float); a = p1 - p0; ln = np.linalg.norm(a)
        if ln < 1e-6: return obj
        a = a / ln; o = obj if obj is not None else self.obj(); g = self._grp(("t", o, len(self.V)), a, p0); ring = self._ring(a, n)
        self._skin(p0, ring, p1, ring, r, r if r1 is None else r1, col, alpha, o, g, mat, shadow=shadow)
        if caps:
            self.poly([p0 + q * r for q in ring[::-1]], col, alpha, o, mat, shadow=shadow); self.poly([p1 + q * (r if r1 is None else r1) for q in ring], col, alpha, o, mat, shadow=shadow)
        return o

    def pipe(self, pts, r, col, n=28, alpha=1.0, obj=None, mat=METAL, bend=1.5, gores=4, caps=True, seams=None, seam_col=None):
        """A run of round pipe through several points, with a swept elbow at each turn (in gores, as sheet-metal and PVC elbows are)."""
        pts = [np.array(p, float) for p in pts]; o = obj if obj is not None else self.obj(); m = len(pts)
        ends = []                                                           # for each corner: where the straight stops, the arc's centre
        for i in range(1, m - 1):
            u = pts[i] - pts[i - 1]; v = pts[i + 1] - pts[i]; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / lu, v / lv
            cs = float(np.clip(u @ v, -1, 1)); th = math.acos(cs)
            if th < 1e-3: ends.append(None); continue
            R = r * bend; t = min(R * math.tan(th / 2), lu * .48, lv * .48); R = t / math.tan(th / 2)
            a = pts[i] - u * t; b = pts[i] + v * t; nb = (v - u); nb = nb / np.linalg.norm(nb); cen = pts[i] + nb * (R / math.cos(th / 2))
            ends.append((a, b, cen, u, v, th, R))
        start = pts[0]
        for i in range(m - 1):
            e = ends[i] if i < m - 2 else None
            stop = e[0] if e else pts[i + 1]
            if np.linalg.norm(stop - start) > 1e-4:
                self.tube(start, stop, r, col, n, alpha, o, mat, caps=caps and (i == 0 or i == m - 2))
                if seams:
                    L_ = np.linalg.norm(stop - start); ax = (stop - start) / L_
                    for s_ in np.arange(seams, L_ - .2, seams): self.tube(start + ax * (s_ - .02), start + ax * (s_ + .02), r * 1.035, seam_col or col, n, alpha, o, mat, caps=False)
            if e:
                a, b, cen, u, v, th, R = e; axis = np.cross(u, v); axis = axis / np.linalg.norm(axis); prev = None
                for k in range(gores + 1):
                    ang = th * k / gores; ca, sa = math.cos(ang), math.sin(ang); w = a - cen
                    q = cen + w * ca + np.cross(axis, w) * sa + axis * (axis @ w) * (1 - ca)
                    tdir = u * ca + np.cross(axis, u) * sa
                    ring = self._ring(tdir, n, ref=axis)
                    if prev is not None:
                        g = self._grp(("e", o, len(self.V)), tdir, q); self._skin(prev[0], prev[1], q, ring, r, r, col, alpha, o, g, mat)
                    prev = (q, ring)
                start = b
            else:
                start = pts[i + 1]
        return o

    def duct(self, pts, w, h, col, obj=None, seams=4.0, seam_col=None, mat=METAL, z_is="bottom"):
        """A rectangular duct w wide and h deep along a level path of right-angle runs (pts give its centre line and its underside's z)."""
        o = obj if obj is not None else self.obj()
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = np.array(a, float), np.array(b, float); dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1]); z0 = a[2]
            if dx >= dy:
                x0, x1 = sorted((a[0], b[0])); self.box(x0, a[1] - w / 2, z0, x1, a[1] + w / 2, z0 + h, col, obj=o, mat=mat, fam=("duct", o))
                if seams:
                    for s_ in np.arange(x0 + seams, x1 - .3, seams): self.box(s_ - .03, a[1] - w / 2 - .025, z0 - .025, s_ + .03, a[1] + w / 2 + .025, z0 + h + .025, seam_col or col, obj=o, mat=mat)
            else:
                y0, y1 = sorted((a[1], b[1])); self.box(a[0] - w / 2, y0, z0, a[0] + w / 2, y1, z0 + h, col, obj=o, mat=mat, fam=("duct", o))
                if seams:
                    for s_ in np.arange(y0 + seams, y1 - .3, seams): self.box(a[0] - w / 2 - .025, s_ - .03, z0 - .025, a[0] + w / 2 + .025, s_ + .03, z0 + h + .025, seam_col or col, obj=o, mat=mat)
        return o

    def surface(self, x0, x1, y0, y1, zf, col, step=1.0, obj=None, mat=PLAIN):
        """A surface z = zf(x, y), smooth-shaded."""
        o = obj if obj is not None else self.obj(); g = self._grp(("s", o), np.array([0, 0, 1.0]), np.array([x0, y0, 0.0])); c = rgb(col)
        xs = np.linspace(x0, x1, max(2, int(round(abs(x1 - x0) / step)) + 1)); ys = np.linspace(y0, y1, max(2, int(round(abs(y1 - y0) / step)) + 1))
        Z = np.array([[zf(x, y) for y in ys] for x in xs]); e = .05
        def nrm(x, y):
            n = np.array([-(zf(x + e, y) - zf(x - e, y)) / (2 * e), -(zf(x, y + e) - zf(x, y - e)) / (2 * e), 1.0]); return n / np.linalg.norm(n)
        Nn = [[nrm(x, y) for y in ys] for x in xs]
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                P_ = [np.array((xs[a], ys[b], Z[a][b])) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                Q_ = [Nn[a][b] for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                for t in ((0, 1, 2), (0, 2, 3)):
                    self.V.append(tuple(P_[k] for k in t)); self.N.append(tuple(Q_[k] for k in t)); self.C.append(c); self.A.append(1.0); self.O.append(o); self.G.append(g)
                    self.S.append(True); self.M.append(mat); self.K.append(True)
        return o

    def skirt(self, pts, zb, col, obj=None, mat=PLAIN, deep=None):
        """The cut edge of a block of ground: from a line of points on its top down to level zb, or `deep` below the top all along."""
        o = obj if obj is not None else self.obj()
        for a, b in zip(pts[:-1], pts[1:]):
            self.poly([a, b, (b[0], b[1], b[2] - deep if deep else zb), (a[0], a[1], a[2] - deep if deep else zb)], col, obj=o, mat=mat, fam=("skirt", o))
        return o

    def arrow(self, p, q, col, lw=1.0, head=.4, zorder=41, gid="own"):
        """An arrow over the finished picture, from model point p to q."""
        a = self.P(p); b = self.P(q)
        return self.bg.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=f"-|>,head_length={head},head_width={head * .45}", color=col, lw=lw, shrinkA=0, shrinkB=0),
                                zorder=zorder, gid=gid)

    def line(self, pts, col, lw=.6, dash=None, alpha=1.0, test=True, bias=.08):
        """A line in the model (lw in points; dash = (on, off) in points). Hidden where the model is in front of it, unless test is off."""
        self.lines.append((np.array(pts, float), rgb(col), lw, dash, alpha, test, bias))

    # ------------------------------------------------------------------ the picture
    def P(self, p):
        p = np.array(p, float); return (self.ox + p @ self.r * self.sc, self.oy + p @ self.up * self.sc)

    def fit(self, x0, y0, x1, y1, pad=.06):
        """Scale and place the model so it fills the box (inches on the sheet)."""
        V = np.array(self.V, float).reshape(-1, 3); extra = [l[0] for l in self.lines]
        if extra: V = np.vstack([V] + extra)
        u = V @ self.r; v = V @ self.up; w, h = np.ptp(u), np.ptp(v); s = min((x1 - x0 - 2 * pad) / w, (y1 - y0 - 2 * pad) / h)
        self.sc = s; self.ox = x0 - u.min() * s + ((x1 - x0) - w * s) / 2; self.oy = y0 - v.min() * s + ((y1 - y0) - h * s) / 2
        self.box_in = (self.ox + u.min() * s - pad, self.oy + v.min() * s - pad, self.ox + u.max() * s + pad, self.oy + v.max() * s + pad)
        return s

    @staticmethod
    def _raster(X, Y, Z, W, H, order=None, zbuf=None, tid=None, test_only=None):
        """Triangles (n, 3) in pixel coordinates with a depth each (greater = nearer) into a depth buffer and a triangle-index buffer."""
        n = len(X)
        if zbuf is None: zbuf = np.full((H, W), -1e9, np.float32)
        x0 = np.clip(np.floor(X.min(1)).astype(int), 0, W); x1 = np.clip(np.ceil(X.max(1)).astype(int) + 1, 0, W)
        y0 = np.clip(np.floor(Y.min(1)).astype(int), 0, H); y1 = np.clip(np.ceil(Y.max(1)).astype(int) + 1, 0, H)
        ax, ay, bx, by, cx, cy = X[:, 0], Y[:, 0], X[:, 1], Y[:, 1], X[:, 2], Y[:, 2]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax); ok = np.abs(area) > 1e-9; sg = np.where(area < 0, -1.0, 1.0)
        # edge functions e = A x + B y + C, made positive inside
        E = []
        for (px, py, qx, qy) in ((ax, ay, bx, by), (bx, by, cx, cy), (cx, cy, ax, ay)):
            A = -(qy - py) * sg; B = (qx - px) * sg; C = -(A * px + B * py); E.append((A, B, C))
        with np.errstate(divide="ignore", invalid="ignore"):
            gzx = ((Z[:, 1] - Z[:, 0]) * (cy - ay) - (Z[:, 2] - Z[:, 0]) * (by - ay)) / area
            gzy = ((Z[:, 2] - Z[:, 0]) * (bx - ax) - (Z[:, 1] - Z[:, 0]) * (cx - ax)) / area
        z00 = Z[:, 0] - gzx * ax - gzy * ay
        XS = (np.arange(W) + .5).astype(np.float32); YS = (np.arange(H) + .5).astype(np.float32)
        E = [(a.astype(np.float32), b.astype(np.float32), c.astype(np.float32)) for a, b, c in E]
        gzx = gzx.astype(np.float32); gzy = gzy.astype(np.float32); z00 = z00.astype(np.float32)
        for i in (range(n) if order is None else order):
            if not ok[i] or x1[i] <= x0[i] or y1[i] <= y0[i]: continue
            xs = XS[x0[i]:x1[i]]; ys = YS[y0[i]:y1[i]]
            m = ((E[0][0][i] * xs)[None, :] + (E[0][1][i] * ys + E[0][2][i])[:, None]) >= 0
            m &= ((E[1][0][i] * xs)[None, :] + (E[1][1][i] * ys + E[1][2][i])[:, None]) >= 0
            m &= ((E[2][0][i] * xs)[None, :] + (E[2][1][i] * ys + E[2][2][i])[:, None]) >= 0
            z = (gzx[i] * xs)[None, :] + (gzy[i] * ys + z00[i])[:, None]
            zb = zbuf[y0[i]:y1[i], x0[i]:x1[i]]
            m &= z > zb
            if test_only is not None: test_only(i, slice(y0[i], y1[i]), slice(x0[i], x1[i]), m); continue
            np.copyto(zb, z, where=m)
            if tid is not None: np.copyto(tid[y0[i]:y1[i], x0[i]:x1[i]], i, where=m)
        return zbuf

    def render(self):
        bx0, by0, bx1, by1 = self.box_in; q = DPI * SS; W = int(math.ceil((bx1 - bx0) * q)); H = int(math.ceil((by1 - by0) * q)); s = self.sc * q
        V = np.array(self.V, np.float64); N = np.array(self.N, np.float32); C = np.array(self.C, np.float32); A = np.array(self.A, np.float32)
        O = np.array(self.O, np.int32); G = np.array(self.G, np.int32); S = np.array(self.S, bool); M = np.array(self.M, np.int32); K = np.array(self.K, bool)
        U_ = V @ self.r; V_ = V @ self.up; D_ = V @ self.d
        X = ((self.ox - bx0) * q + U_ * s).astype(np.float64); Y = ((by1 - self.oy) * q - V_ * s).astype(np.float64); Z = D_
        opaque = A >= .999; io = np.nonzero(opaque)[0]
        tid = np.full((H, W), -1, np.int32); zbuf = self._raster(X[io], Y[io], Z[io], W, H, tid=tid)
        valid = tid >= 0; tid_g = np.where(valid, io[np.clip(tid, 0, None)], 0)                      # index into the full triangle list
        # ---- the sun's depth map (for cast shadows)
        Lr = np.cross(self.L, [0, 0, 1.0]); Lr = Lr / np.linalg.norm(Lr); Lu = np.cross(Lr, self.L)
        ic = np.nonzero(opaque & K)[0]; a_ = V[ic] @ Lr; b_ = V[ic] @ Lu; c_ = V[ic] @ self.L
        SM = 3072; span = max(np.ptp(a_), np.ptp(b_)) * 1.02; ks = SM / span; a0, b0 = a_.min() - span * .01, b_.min() - span * .01
        smap = self._raster((a_ - a0) * ks, (b_ - b0) * ks, c_, SM, SM)
        # ---- light on each triangle (flat faces) and on each pixel (round ones)
        Nf = N[:, 0, :]; lam_t = np.clip(Nf @ self.L.astype(np.float32), 0, 1); dv = self.d.astype(np.float32)
        sky_t = .60 * (.78 + .22 * Nf[:, 2]) + .30 * np.clip(Nf @ dv, 0, 1)             # sky light, and a fill from the eye's side
        lam = lam_t[tid_g]; sky = sky_t[tid_g]
        sm = np.nonzero(S & opaque)[0]
        if len(sm):
            def shade_smooth(k, ys, xs, m):
                i = sm[k]
                sub = tid[ys, xs] == pos[i]
                if not sub.any(): return
                xx = (np.arange(xs.start, xs.stop) + .5)[None, :]; yy = (np.arange(ys.start, ys.stop) + .5)[:, None]
                ax, ay, bx, by, cx, cy = X[i, 0], Y[i, 0], X[i, 1], Y[i, 1], X[i, 2], Y[i, 2]
                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(den) < 1e-12: return
                w0 = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / den; w1 = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / den; w2 = 1 - w0 - w1
                nn = [w0 * N[i, 0, j] + w1 * N[i, 1, j] + w2 * N[i, 2, j] for j in range(3)]
                ln = np.sqrt(nn[0] ** 2 + nn[1] ** 2 + nn[2] ** 2) + 1e-9
                l_ = np.clip((nn[0] * self.L[0] + nn[1] * self.L[1] + nn[2] * self.L[2]) / ln, 0, 1)
                s_ = .60 * (.78 + .22 * nn[2] / ln) + .30 * np.clip((nn[0] * dv[0] + nn[1] * dv[1] + nn[2] * dv[2]) / ln, 0, 1)
                np.copyto(lam[ys, xs], l_.astype(np.float32), where=sub); np.copyto(sky[ys, xs], s_.astype(np.float32), where=sub)
            pos = np.full(len(V), -1, np.int32); pos[io] = np.arange(len(io))
            zfar = np.full((H, W), -1e9, np.float32)
            self._raster(X[sm], Y[sm], Z[sm], W, H, zbuf=zfar, test_only=shade_smooth)
        # ---- contact shading: how much of the sky each point sees, from the depth buffer (at a quarter of the samples)
        f = 2; zs = zbuf[::f, ::f]; vs = valid[::f, ::f]; ao = np.zeros(zs.shape, np.float32); cnt = 0
        zq = np.where(vs, zs, -1e9)
        # the surface's own slope across the picture (the smaller of the two one-sided differences, so an edge does not spoil it)
        def slope(z, ax_):
            fwd = np.roll(z, -1, ax_) - z; bwd = z - np.roll(z, 1, ax_); g_ = np.where(np.abs(fwd) < np.abs(bwd), fwd, bwd)
            return np.clip(g_, -.5, .5)
        gx = slope(zq, 1); gy = slope(zq, 0)
        for rad_ft in (.2, .5, 1.0):
            rp = max(1, int(rad_ft * s / f))
            for k in range(8):
                ang = 2 * math.pi * (k + .5 * (rad_ft > .5)) / 8; dx = int(round(rp * math.cos(ang))); dy = int(round(rp * math.sin(ang)))
                sh = np.roll(np.roll(zq, dy, 0), dx, 1); dz = sh - zs + (gx * dx + gy * dy)       # how far the neighbour stands out of this point's own plane
                # a neighbour standing out toward the eye shades this point, unless it is far in front (another thing altogether)
                ao += np.clip(dz / rad_ft, 0, 1) * (dz < rad_ft * 2.2); cnt += 1
        ao = 1 - .80 * (ao / cnt)
        ao_img = Image.fromarray((np.clip(ao, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
        ao = np.asarray(ao_img, np.float32) / 255
        # ---- colour, in bands of rows (shadows and finishes need each point's place in the model)
        out = np.zeros((H, W, 3), np.uint8); CH = 384
        ru, rv, rw = self.r, self.up, self.d; col_u = ((np.arange(W) + .5) / s - (self.ox - bx0) * q / s).astype(np.float32)
        for r0 in range(0, H, CH):
            r1 = min(H, r0 + CH); t = tid_g[r0:r1]; vm = valid[r0:r1]
            if not vm.any(): continue
            row_v = (((by1 - self.oy) * q - (np.arange(r0, r1) + .5)) / s).astype(np.float32)[:, None]; u = col_u[None, :]; w = zbuf[r0:r1]
            px = u * ru[0] + row_v * rv[0] + w * rw[0]; py = u * ru[1] + row_v * rv[1] + w * rw[1]; pz = row_v * rv[2] + w * rw[2]
            # the sun's shadow: a few taps round the point, compared with the sun's depth map
            la = (px * Lr[0] + py * Lr[1] + pz * Lr[2] - a0) * ks; lb = (px * Lu[0] + py * Lu[1] + pz * Lu[2] - b0) * ks; lc = px * self.L[0] + py * self.L[1] + pz * self.L[2]
            lit = np.zeros(w.shape, np.float32); bias = .045 + .10 * (1 - lam[r0:r1])
            for ox_, oy_ in ((0, 0), (1.3, .4), (-.4, 1.3), (-1.3, -.4), (.4, -1.3)):
                ia = np.clip((la + ox_).astype(np.int32), 0, SM - 1); ib = np.clip((lb + oy_).astype(np.int32), 0, SM - 1)
                lit += (lc >= smap[ib, ia] - bias)
            lit /= 5
            base = C[t].copy(); mt = M[t]
            self._finish(base, mt, px, py, pz, Nf[t][..., 2])
            a_o = ao[r0:r1]
            light = (sky[r0:r1] * a_o + .36 * lam[r0:r1] * lit)[..., None]
            spec = ((mt == METAL) * (lam[r0:r1] ** 6) * lit * .08)[..., None]
            c3 = np.clip(base * light + spec, 0, 1) ** .82
            out[r0:r1] = np.where(vm[..., None], (c3 * 255).astype(np.uint8), 0)
        alpha = valid.astype(np.float32)
        # ---- outline edges: where the thing, or the face of it, changes between neighbouring samples
        gid = np.where(valid, G[tid_g], 0); oid = np.where(valid, O[tid_g], 0)
        e_obj = np.zeros((H, W), bool); e_face = np.zeros((H, W), bool)
        for ax_ in (0, 1):
            a = [slice(None)] * 2; b = [slice(None)] * 2; a[ax_] = slice(0, -1); b[ax_] = slice(1, None); a = tuple(a); b = tuple(b)
            do = oid[a] != oid[b]; dg = (gid[a] != gid[b]) & ~do
            near_a = zbuf[a] >= zbuf[b]                                     # the line goes on the nearer of the two
            e_obj[a] |= do & near_a; e_obj[b] |= do & ~near_a; e_face[a] |= dg & near_a; e_face[b] |= dg & ~near_a
        e_obj &= valid; e_face &= valid
        if SS > 1:                                                          # one more sample of width for the outlines of things
            e2 = e_obj.copy(); e2[:, 1:] |= e_obj[:, :-1]; e2[1:, :] |= e_obj[:-1, :]; e_obj = e2 & valid
        k = np.where(e_obj, .58, np.where(e_face, .34, 0.0)).astype(np.float32)[..., None]
        out = (out * (1 - k) + (out * .25) * k).astype(np.uint8)
        # outline against the paper, where the model stops
        edge_out = np.zeros((H, W), bool); edge_out[:, 1:] |= valid[:, 1:] & ~valid[:, :-1]; edge_out[:, :-1] |= valid[:, :-1] & ~valid[:, 1:]
        edge_out[1:, :] |= valid[1:, :] & ~valid[:-1, :]; edge_out[:-1, :] |= valid[:-1, :] & ~valid[1:, :]
        out[edge_out] = (out[edge_out] * .45).astype(np.uint8)
        # ---- glass, far to near, over what is behind it
        ig = np.nonzero(~opaque)[0]
        if len(ig):
            outf = out; ig = ig[np.argsort(Z[ig].mean(1))]
            lg = np.clip(sky_t[ig] + .36 * np.clip(Nf[ig] @ self.L.astype(np.float32), 0, 1), 0, 1) ** .82
            def blend(k_, ys, xs, m):
                if not m.any(): return
                i = ig[k_]; a = A[i]; c = (C[i] * lg[k_] * 255)
                blk = outf[ys, xs]; al = alpha[ys, xs]
                blk[m] = (blk[m] * (1 - a) * al[m][:, None] + c * (a + (1 - a) * (1 - al[m][:, None]))).astype(np.uint8); al[m] = np.maximum(al[m], a + (1 - a) * al[m])
            self._raster(X[ig], Y[ig], Z[ig], W, H, zbuf=zbuf.copy(), test_only=blend)
        # ---- lines in the model
        if self.lines:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(lay); ptp = q / 72.0
            for pts, c, lw, dash, al, test, bias in self.lines:
                u = pts @ self.r; v = pts @ self.up; dd = pts @ self.d
                lx = (self.ox - bx0) * q + u * s; ly = (by1 - self.oy) * q - v * s; wpx = max(1, int(round(lw * ptp))); colr = tuple(int(x * 255) for x in c) + (int(al * 255),)
                acc = 0.0
                for j in range(len(pts) - 1):
                    L_ = math.hypot(lx[j + 1] - lx[j], ly[j + 1] - ly[j]); nst = max(2, int(L_ / 1.5) + 1); tt = np.linspace(0, 1, nst)
                    sx_ = lx[j] + (lx[j + 1] - lx[j]) * tt; sy_ = ly[j] + (ly[j + 1] - ly[j]) * tt; sz_ = dd[j] + (dd[j + 1] - dd[j]) * tt
                    ix = np.clip(sx_.astype(int), 0, W - 1); iy = np.clip(sy_.astype(int), 0, H - 1)
                    vis = np.ones(nst, bool) if not test else (sz_ >= zbuf[iy, ix] - bias)
                    if dash:
                        per = (dash[0] + dash[1]) * ptp; vis &= ((acc + tt * L_) % per) < dash[0] * ptp
                    acc += L_; k0 = None
                    for k_ in range(nst + 1):
                        on = k_ < nst and vis[k_]
                        if on and k0 is None: k0 = k_
                        if not on and k0 is not None:
                            if k_ - 1 > k0: dr.line([(sx_[k0], sy_[k0]), (sx_[k_ - 1], sy_[k_ - 1])], fill=colr, width=wpx)
                            k0 = None
            la_ = np.asarray(lay, np.float32) / 255; a = la_[..., 3:4]
            out = (out * (1 - a) + la_[..., :3] * 255 * a).astype(np.uint8); alpha = np.maximum(alpha, a[..., 0])
        # ---- down to the sheet's resolution
        Hh, Ww = H // SS, W // SS
        rgb_ = out[:Hh * SS, :Ww * SS].reshape(Hh, SS, Ww, SS, 3).astype(np.float32); al = alpha[:Hh * SS, :Ww * SS].reshape(Hh, SS, Ww, SS)
        wsum = al.sum((1, 3)); col = (rgb_ * al[..., None]).sum((1, 3)) / np.maximum(wsum, 1e-6)[..., None]
        img = np.dstack([np.clip(col, 0, 255), wsum / (SS * SS) * 255]).astype(np.uint8)
        self.img = img; self.oid = oid[SS // 2::SS, SS // 2::SS][:Hh, :Ww]; self.ext = (bx0, bx0 + Ww / DPI, by1 - Hh / DPI, by1)
        self.tmap = tid_g[SS // 2::SS, SS // 2::SS][:Hh, :Ww]
        self.zb = zbuf.reshape(H, W)[:Hh * SS, :Ww * SS].reshape(Hh, SS, Ww, SS).max((1, 3))    # the nearest solid thing at each pixel
        return img

    @staticmethod
    def _finish(base, mt, px, py, pz, nz):
        """Surface finishes, from each point's place in the model."""
        m = mt == BOARDS
        if m.any():
            bw = .42; j = np.floor(py / bw).astype(np.int32); tone = _HASH[j & 4095]; fr = py / bw - j
            jx = np.floor((px + tone * 40) / 5.0).astype(np.int32); frx = (px + tone * 40) / 5.0 - jx
            k = 1 + (tone - .5) * .14 + (_HASH[(j * 31 + jx * 7) & 4095] - .5) * .08 + (vnoise(px * 6, py, .5) - .5) * .05
            k = k * np.where((fr < .035) | (frx < .008), .80, 1.0)
            base[m] *= k[m][:, None]
        m = mt == CONCRETE
        if m.any():
            k = 1 + (vnoise(px, py, 3.0) - .5) * .10 + (vnoise(px, py, .35) - .5) * .06 + (vnoise(px + pz, py + pz, .06) - .5) * .05
            base[m] *= k[m][:, None]
        m = mt == EARTH
        if m.any():
            h = px + pz * .7; v = py + pz * .7
            k = 1 + (vnoise(h, v, 2.2) - .5) * .22 + (vnoise(h, v, .45) - .5) * .16 + (vnoise(h, v, .09) - .5) * .14
            base[m] *= k[m][:, None]
        m = mt == FLUFF
        if m.any():
            k = 1 + (vnoise(px, py, .9) - .5) * .16 + (vnoise(px, py, .25) - .5) * .12 + (vnoise(px, py, .07) - .5) * .08
            base[m] *= k[m][:, None]
        m = mt == TILE
        if m.any():
            fx = px - np.floor(px); fy = py - np.floor(py); k = np.where((fx < .03) | (fy < .03), .86, 1.0) * (1 + (vnoise(px, py, 1.0) - .5) * .04)
            base[m] *= k[m][:, None]
        m = mt == CARPET
        if m.any():
            k = 1 + (vnoise(px, py, .08) - .5) * .10 + (vnoise(px, py, 1.5) - .5) * .05
            base[m] *= k[m][:, None]
        m = mt == SIDING
        if m.any():
            row = pz / .42; fr = row - np.floor(row); k = np.where(fr > .93, .74, 1.0 - fr * .07) * (1 + (vnoise(px + py, pz, 2.0) - .5) * .03)
            base[m] *= k[m][:, None]
        m = mt == GRASS
        if m.any():
            k = 1 + (vnoise(px, py, 2.5) - .5) * .20 + (vnoise(px, py, .4) - .5) * .16 + (vnoise(px, py, .07) - .5) * .20
            base[m] *= k[m][:, None]
        m = mt == SHINGLE
        if m.any():
            row = pz / .23; j = np.floor(row).astype(np.int32); fr = row - j; tab = (px + (j & 1) * .5) / 1.0; ft = tab - np.floor(tab)
            k = (1 + (_HASH[(j * 13 + np.floor(tab).astype(np.int32) * 5) & 4095] - .5) * .16) * np.where((fr < .10) | (ft < .04), .78, 1.0)
            base[m] *= k[m][:, None]

    def draw(self, zorder=2):
        if self.img is None: self.render()
        xl, yl = self.bg.get_xlim(), self.bg.get_ylim()
        self.bg.imshow(self.img, extent=self.ext, zorder=zorder, interpolation="antialiased", aspect="auto")
        self.bg.set_xlim(xl); self.bg.set_ylim(yl)

    # ------------------------------------------------------------------ labels on the picture
    def _px(self, x, y):
        """Sheet inches to the picture's pixel (col, row)."""
        return (x - self.ext[0]) * DPI, (self.ext[3] - y) * DPI

    def _covers(self, x0, y0, x1, y1, mask):
        c0, r1 = self._px(x0, y0); c1, r0 = self._px(x1, y1); H, W = mask.shape
        c0, c1, r0, r1 = int(max(0, c0)), int(min(W, c1 + 1)), int(max(0, r0)), int(min(H, r1 + 1))
        if c1 <= c0 or r1 <= r0: return 0.0
        return float(mask[r0:r1, c0:c1].mean())

    def in_front(self, p):
        """What is drawn at a model point's place in the picture: (colour, the triangle's corners). For finding out what hides a label's point."""
        from matplotlib.colors import to_hex
        x, y = self.P(p); c, r = self._px(x, y); i = int(self.tmap[int(r), int(c)])
        return to_hex(self.C[i]), np.round(np.array(self.V[i]), 2).tolist()

    def hidden(self, p, tol=1.05):
        """How far (ft) a model point lies behind the nearest solid thing drawn at its place in the picture; 0 if it shows."""
        x, y = self.P(p); c, r = self._px(x, y); H, W = self.zb.shape; c0, c1, r0, r1 = int(c) - 1, int(c) + 2, int(r) - 1, int(r) + 2
        if c0 < 0 or r0 < 0 or c1 > W or r1 > H: return 0.0
        gap = float(self.zb[r0:r1, c0:c1].min() - np.array(p, float) @ self.d)
        return gap if gap > tol else 0.0

    def _check_anchors(self, items):
        bad = [f"{t.splitlines()[0]} ({g:.1f} ft behind {self.in_front(p)[0]})" for p, t in items for g in [self.hidden(p)] if g]
        if bad: print("   3D labels pointing at something hidden:", "; ".join(bad))

    def place_tags(self, tags, fs=4.6, reach=(.22, 4.2), bounds=None):
        """Labels on the picture, each a short leader away from its point and covering nothing that matters (the ducts, registers and
        equipment marked as key things), nor one another. tags = [(point, text, colour, bold)]; nearest free place wins. A fifth
        item, True, says the thing is behind what the picture shows at that place: its leader is dashed."""
        from shapely.geometry import LineString, box as sbox
        bg = self.bg; fig = bg.figure; rd = fig.canvas.get_renderer(); tags = [list(t_) for t_ in tags]
        for t_ in tags:                                                     # a point just hidden (a floor register beside a tub) slides onto the part that shows
            if (len(t_) > 4 and t_[4]) or not self.hidden(t_[0]): continue
            p = np.array(t_[0], float)
            for q in (p + np.array((dx * k, dy * k, 0.0)) for k in (.12, .22) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))):
                if not self.hidden(q, 0.3): t_[0] = tuple(q); break
        key = np.isin(self.oid, list(self.key_objs)) if self.key_objs else np.zeros(self.oid.shape, bool)
        bounds = bounds or self.ext_box(); placed = []; leaders = []; missed = []
        order = sorted(range(len(tags)), key=lambda i: -self.P(tags[i][0])[1]); dots = [sbox(*(c_ - .05 for c_ in self.P(t_[0])), *(c_ + .05 for c_ in self.P(t_[0]))) for t_ in tags]
        dirs = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
        for n_, i in enumerate(order):
            p, text, col, bold = tags[i][:4]; ax_, ay_ = self.P(p); gid = f"tag{i}"
            t = bg.text(0, 0, text, fontsize=fs, color=col, ha="center", va="center", fontweight="bold" if bold else "normal", linespacing=1.12, zorder=45, gid=gid)
            e = t.get_window_extent(rd); w, h = e.width / fig.dpi + .07, e.height / fig.dpi + .06; best = None
            for rr in np.arange(reach[0], reach[1], .11):
                for dx, dy in dirs:
                    cx = ax_ + dx * (rr + w / 2 * abs(dx)) ; cy = ay_ + dy * (rr + h / 2 * abs(dy) + .02)
                    b = sbox(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                    if not (bounds[0] <= b.bounds[0] and b.bounds[2] <= bounds[2] and bounds[1] <= b.bounds[1] and b.bounds[3] <= bounds[3]): continue
                    if any(b.buffer(.03).intersects(o) for o in placed) or any(b.intersects(dots[j]) for j in range(len(tags)) if j != i): continue
                    if self._covers(*b.bounds, key) > .002: continue
                    ld = LineString([(ax_, ay_), (cx, cy)])
                    if any(ld.intersects(o) for o in placed) or any(b.intersects(l_) for l_ in leaders): continue
                    cross = sum(1 for l_ in leaders if ld.crosses(l_))
                    cost = rr + cross * .8 + (.15 if dy < -.3 else 0)
                    if best is None or cost < best[0]: best = (cost, cx, cy, b, ld)
                if best is not None and best[0] < rr + .2: break
            if best is None: t.remove(); missed.append(text.split("\n")[0]); continue
            _c, cx, cy, b, ld = best; t.set_position((cx, cy)); placed.append(b); leaders.append(ld)
            bg.add_patch(_round(b.bounds, col, gid))
            # the leader stops at the label's edge
            ex, ey = _edge_point(b.bounds, (ax_, ay_))
            behind = len(tags[i]) > 4 and tags[i][4]
            bg.plot([ex, ax_], [ey, ay_], color=col, lw=.5, zorder=44, gid=gid, solid_capstyle="round", ls=(0, (3.2, 2.2)) if behind else "-")
            bg.add_patch(Circle((ax_, ay_), .028, fc="white", ec=col, lw=.6, zorder=44, gid=gid))
        if missed: print("   3D labels with no clear place:", ", ".join(missed))
        self._check_anchors([(t_[0], t_[1]) for t_ in tags if not (len(t_) > 4 and t_[4])])
        self.tag_boxes = placed
        return placed

    def ext_box(self):
        return (self.ext[0], self.ext[2], self.ext[1], self.ext[3])

    def place_names(self, fs=4.2, col="#6f7780", floor_objs=None):
        """The rooms' names on a clear piece of their own floor (not behind a wall, not under a label)."""
        from shapely.geometry import box as sbox
        bg = self.bg; fig = bg.figure; rd = fig.canvas.get_renderer(); taken = list(getattr(self, "tag_boxes", []))
        for (x0, y0, x1, y1), z, name, o in self.names:
            t = bg.text(0, 0, name, fontsize=fs, color=col, ha="center", va="center", zorder=43, gid="own")
            e = t.get_window_extent(rd); w, h = e.width / fig.dpi + .05, e.height / fig.dpi + .04; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; best = None
            mask = self.oid != o
            for xi in np.arange(x0 + .3, x1 - .29, .25):
                for yi in np.arange(y0 + .3, y1 - .29, .25):
                    px, py = self.P((xi, yi, z)); b = sbox(px - w / 2, py - h / 2, px + w / 2, py + h / 2)
                    if self._covers(*b.bounds, mask) > .0: continue
                    if any(b.intersects(o_) for o_ in taken): continue
                    dd = (xi - cx) ** 2 + (yi - cy) ** 2
                    if best is None or dd < best[0]: best = (dd, px, py, b)
            if best is None: t.remove(); continue
            t.set_position(best[1:3]); taken.append(best[3])

    def margin_notes(self, notes, xl, xr, ytop, ybot, fs=4.6, gap=.09):
        """Labels stacked in the left and right margins, each with a leader to its point: notes = [(point, side, text, colour, bold)]."""
        self._check_anchors([(n_[0], n_[2]) for n_ in notes])
        for sd in ("L", "R"):
            items = sorted([n_ for n_ in notes if n_[1] == sd], key=lambda n_: -self.P(n_[0])[1])
            hs = [(t.count("\n") + 1) * fs * .0185 for _a, _s, t, _c, _b in items]; want = [self.P(a)[1] for a, *_ in items]; ys = []; y = ytop
            for h, w_ in zip(hs, want):
                yc = min(y - h / 2, w_); ys.append(yc); y = yc - h / 2 - gap
            y = ybot
            for i in range(len(items) - 1, -1, -1):
                yc = max(ys[i], y + hs[i] / 2); ys[i] = yc; y = yc + hs[i] / 2 + gap
            for (anchor, _s, t, col, bold), yc in zip(items, ys):
                ax_, ay_ = self.P(anchor); x = xl if sd == "L" else xr
                self.bg.text(x, yc, t, fontsize=fs, color=col, ha="right" if sd == "L" else "left", va="center", fontweight="bold" if bold else "normal", linespacing=1.15, zorder=45)
                self.bg.plot([x + (.05 if sd == "L" else -.05), ax_], [yc, ay_], color=col, lw=.4, zorder=44)
                self.bg.add_patch(Circle((ax_, ay_), .026, fc="white", ec=col, lw=.6, zorder=44))


def _round(b, col, gid):
    from matplotlib.patches import FancyBboxPatch
    return FancyBboxPatch((b[0] + .02, b[1] + .02), b[2] - b[0] - .04, b[3] - b[1] - .04, boxstyle="round,pad=0.02,rounding_size=0.03", fc=(1, 1, 1, .93), ec=col, lw=.45, zorder=44.5, gid=gid)


def _edge_point(b, p):
    """Where the line from a box's centre to p leaves the box."""
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; dx, dy = p[0] - cx, p[1] - cy
    if abs(dx) < 1e-9 and abs(dy) < 1e-9: return cx, cy
    t = min((b[2] - b[0]) / 2 / abs(dx) if abs(dx) > 1e-9 else 1e9, (b[3] - b[1]) / 2 / abs(dy) if abs(dy) > 1e-9 else 1e9)
    return cx + dx * t, cy + dy * t
