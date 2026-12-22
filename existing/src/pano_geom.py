"""Geometry builder for the path-traced panorama tour.

Everything is authored in the drawn frame of the plans (x west, y south, z up, FEET) and written to
Blender in metres with the same axes (a proper rotation of the real world: nothing is mirrored; north is -y).
Primitives are accumulated in one bucket per material and become one mesh each, with analytic split
normals (so every box has softly rounded edges that catch the light), a box-projected UV in metres,
a per-primitive random value 'rnd' and a local grain coordinate 'gc' (longest side first) for wood.
"""
import math
import numpy as np

F = 0.3048


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]])


def T(x, y, z):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m


class Builder:
    def __init__(self, seed=1):
        self.b = {}
        self.M = np.eye(4)
        self.stack = []
        self.rs = np.random.RandomState(seed)
        self.log = []            # (material, bbox) of every primitive, for the contact audit
        self.tag = ""
        self.lamps = []          # (x, y, z feet, watts, radius ft): point lights created by build_level
        self.mirrors = []        # LED mirrors: {c: face centre (x, y, z ft), n: into the room, w, h (ft), vanity_w (ft)}, for the lighting check

    # ---- transform stack (rigid transforms only)
    def push(self, m):
        self.stack.append(self.M); self.M = self.M @ m

    def pop(self):
        self.M = self.stack.pop()

    # ---- raw add: V (n,3) local feet, N (n,3), quads (k,4) / tris (k,3) index arrays
    def add(self, mat, V, N, quads=None, tris=None, gc=None, rnd=None):
        V = np.asarray(V, float); N = np.asarray(N, float)
        Vw = V @ self.M[:3, :3].T + self.M[:3, 3]
        Nw = N @ self.M[:3, :3].T
        if gc is None: gc = V
        if rnd is None: rnd = self.rs.rand()
        bk = self.b.setdefault(mat, dict(V=[], N=[], Q=[], T=[], G=[], R=[], n=0))
        o = bk["n"]
        bk["V"].append(Vw); bk["N"].append(Nw); bk["G"].append(np.asarray(gc, float) * F)
        bk["R"].append(np.broadcast_to(np.asarray(rnd, float), (len(V),)).copy())
        if quads is not None and len(quads): bk["Q"].append(np.asarray(quads, np.int64) + o)
        if tris is not None and len(tris): bk["T"].append(np.asarray(tris, np.int64) + o)
        bk["n"] += len(V)
        self.log.append((mat, self.tag, Vw.min(0), Vw.max(0)))

    # ---- rounded box (r = edge radius in feet, seg = rounding segments, sub = extra lines on the flats, puff = cushion crown)
    def rbox(self, mat, x0, y0, z0, x1, y1, z1, r=0.012, seg=1, sub=0, puff=0.0, rnd=None, grain=None, flat=""):
        """flat: any of 'x-','x+','y-','y+','z-','z+' (space separated): that end is cut square (no rounding), so
        pieces can butt together without a visible joint."""
        if x1 < x0: x0, x1 = x1, x0
        if y1 < y0: y0, y1 = y1, y0
        if z1 < z0: z0, z1 = z1, z0
        h = np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2])
        if h.min() < 1e-5: return
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
        r = min(r, h.min() * 0.98)
        if puff and not sub: sub = 6
        fl = set(flat.split())
        ilo = np.array([h[i] if ("xyz"[i] + "-") in fl else h[i] - r for i in range(3)])
        ihi = np.array([h[i] if ("xyz"[i] + "+") in fl else h[i] - r for i in range(3)])

        def lines(i):
            t = [r * math.tan(math.radians(45.0 * k / seg)) for k in range(seg + 1)]
            lo = [-h[i]] if ilo[i] == h[i] else [-(ilo[i] + v) for v in reversed(t)]
            hi = [h[i]] if ihi[i] == h[i] else [ihi[i] + v for v in t]
            mid = list(np.linspace(-ilo[i], ihi[i], sub + 2)[1:-1]) if sub else []
            return np.array(lo + mid + hi)
        L = [lines(0), lines(1), lines(2)]
        Vs, Ns, Qs = [], [], []
        o = 0
        for ax in range(3):
            a1, a2 = (ax + 1) % 3, (ax + 2) % 3
            m1, m2 = len(L[a1]), len(L[a2])
            for sg in (-1, 1):
                A, Bm = np.meshgrid(L[a1], L[a2], indexing="ij")
                P = np.zeros((m1, m2, 3)); P[..., a1] = A; P[..., a2] = Bm; P[..., ax] = sg * h[ax]
                C = np.clip(P, -ilo, ihi)
                D = P - C
                nd = np.linalg.norm(D, axis=-1, keepdims=True)
                Dn = D / np.maximum(nd, 1e-12)
                capflat = (ilo[ax] == h[ax]) if sg < 0 else (ihi[ax] == h[ax])
                if capflat:
                    Nn = np.zeros_like(P); Nn[..., ax] = sg
                else:
                    Nn = Dn
                Vs.append((C + r * Dn * (nd > 1e-12)).reshape(-1, 3)); Ns.append(Nn.reshape(-1, 3))
                i, j = np.meshgrid(np.arange(m1 - 1), np.arange(m2 - 1), indexing="ij")
                q = np.stack([i * m2 + j, (i + 1) * m2 + j, (i + 1) * m2 + j + 1, i * m2 + j + 1], -1).reshape(-1, 4)
                if sg < 0: q = q[:, ::-1]
                Qs.append(q + o); o += m1 * m2
        V = np.concatenate(Vs); N = np.concatenate(Ns)
        if puff:
            ax_, ay_ = math.pi / 2 / h[0], math.pi / 2 / h[1]
            w = (V[:, 2] + h[2]) / (2 * h[2])
            cx, cy = np.cos(ax_ * V[:, 0]), np.cos(ay_ * V[:, 1])
            dz = puff * w * cx * cy
            gx = -puff * w * ax_ * np.sin(ax_ * V[:, 0]) * cy
            gy = -puff * w * ay_ * cx * np.sin(ay_ * V[:, 1])
            V = V.copy(); V[:, 2] += dz
            nz = np.clip(N[:, 2], 0, 1)
            N = N + np.stack([-gx * nz, -gy * nz, np.zeros(len(V))], 1)
            N /= np.linalg.norm(N, axis=1, keepdims=True)
        order = np.argsort(-h) if grain is None else np.array(grain)
        gc = V[:, order]
        self.add(mat, V + c, N, quads=np.concatenate(Qs), gc=gc + self.rs.rand(3) * 7, rnd=rnd)

    def box(self, mat, x0, y0, z0, x1, y1, z1, **kw):
        self.rbox(mat, x0, y0, z0, x1, y1, z1, **kw)

    # ---- surface of revolution about z: prof = [(radius, z), ...]
    def lathe(self, mat, prof, cx=0.0, cy=0.0, seg=28, sx=1.0, sy=1.0, smooth=False, rnd=None):
        prof = [(float(a), float(b)) for a, b in prof]
        ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        if rnd is None: rnd = self.rs.rand()

        def ring(rad, z):
            return np.stack([cx + rad * sx * ca, cy + rad * sy * sa, np.full(seg, z)], 1)

        def nrm(nr, nz):
            n = np.stack([nr * ca / sx, nr * sa / sy, np.full(seg, nz)], 1)
            return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        segn = []
        for i in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[i], prof[i + 1]
            dr, dz = r1 - r0, z1 - z0
            ln = math.hypot(dr, dz) or 1e-9
            segn.append((dz / ln, -dr / ln))
        if smooth:
            vn = []
            for i in range(len(prof)):
                a = segn[max(i - 1, 0)]; b = segn[min(i, len(segn) - 1)]
                vn.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            V = np.concatenate([ring(*p) for p in prof]); N = np.concatenate([nrm(*n) for n in vn])
            Q = []
            for i in range(len(prof) - 1):
                for k in range(seg):
                    k2 = (k + 1) % seg
                    Q.append([i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k])
        else:
            Vl, Nl, Q = [], [], []
            for i in range(len(prof) - 1):
                o = len(Vl) * seg
                Vl += [ring(*prof[i]), ring(*prof[i + 1])]; Nl += [nrm(*segn[i]), nrm(*segn[i])]
                for k in range(seg):
                    k2 = (k + 1) % seg
                    Q.append([o + k, o + k2, o + seg + k2, o + seg + k])
            V = np.concatenate(Vl); N = np.concatenate(Nl)
        Q = np.array(Q)
        # orientation: make faces agree with the normals
        p = V[Q]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 3] - p[:, 0]); sn = (fn * N[Q[:, 0]]).sum(1)
        Q[sn < 0] = Q[sn < 0][:, ::-1]
        gc = np.stack([V[:, 2], V[:, 0], V[:, 1]], 1) + self.rs.rand(3) * 7
        self.add(mat, V, N, quads=Q, gc=gc, rnd=rnd)

    def cyl(self, mat, cx, cy, z0, z1, rx, ry=None, seg=24, bev=0.008, rnd=None):
        ry = rx if ry is None else ry
        b = min(bev, rx * 0.4, (z1 - z0) * 0.4)
        self.lathe(mat, [(0, z0), (rx - b, z0), (rx, z0 + b), (rx, z1 - b), (rx - b, z1), (0, z1)], cx, cy, seg, 1.0, ry / rx, rnd=rnd)

    def ball(self, mat, cx, cy, cz, rx, ry=None, rz=None, seg=20, rnd=None):
        ry = rx if ry is None else ry; rz = rx if rz is None else rz
        n = max(6, seg // 2)
        prof = [(math.sin(math.pi * k / n), -math.cos(math.pi * k / n)) for k in range(n + 1)]
        prof[0] = (1e-4, -1); prof[-1] = (1e-4, 1)
        self.push(T(cx, cy, cz))
        self.lathe(mat, [(a * rx, b * rz) for a, b in prof], 0, 0, seg, 1.0, ry / rx, smooth=True, rnd=rnd)
        self.pop()

    # ---- round tube along a polyline (also used for any cylinder that is not vertical)
    def tube(self, mat, pts, rad, seg=10, cap=True, rnd=None):
        P = np.asarray(pts, float); n = len(P)
        radii = np.full(n, rad) if np.isscalar(rad) else np.asarray(rad, float)
        tan = np.zeros_like(P)
        tan[1:-1] = P[2:] - P[:-2]; tan[0] = P[1] - P[0]; tan[-1] = P[-1] - P[-2]
        tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        up = np.array([0, 0, 1.0]) if abs(tan[0][2]) < 0.9 else np.array([1.0, 0, 0])
        u = np.cross(tan[0], up); u /= np.linalg.norm(u)
        V, N = [], []
        ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        for i in range(n):
            u = u - tan[i] * (u @ tan[i]); u /= np.linalg.norm(u)
            v = np.cross(tan[i], u)
            d = np.outer(np.cos(ang), u) + np.outer(np.sin(ang), v)
            V.append(P[i] + radii[i] * d); N.append(d)
        Q = []
        for i in range(n - 1):
            for k in range(seg):
                k2 = (k + 1) % seg
                Q.append([i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k])
        V = np.concatenate(V); N = np.concatenate(N); Tr = []
        if cap:
            for end, tn in ((0, -tan[0]), (n - 1, tan[-1])):
                o = len(V)
                V = np.concatenate([V, V[end * seg:(end + 1) * seg], P[end:end + 1]])
                N = np.concatenate([N, np.tile(tn, (seg + 1, 1))])
                for k in range(seg):
                    k2 = (k + 1) % seg
                    Tr.append([o + k, o + k2, o + seg] if end else [o + k2, o + k, o + seg])
        Q = np.array(Q)
        p = V[Q]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 3] - p[:, 0]); sn = (fn * N[Q[:, 0]]).sum(1)
        Q[sn < 0] = Q[sn < 0][:, ::-1]
        self.add(mat, V, N, quads=Q, tris=Tr, rnd=rnd)

    # ---- smooth sheet from a (nu,nv,3) grid of points (curtains, leaves, throws), normals computed
    def sheet(self, mat, G, rnd=None, closed_u=False):
        G = np.asarray(G, float); nu, nv = G.shape[:2]
        du = np.gradient(G, axis=0); dv = np.gradient(G, axis=1)
        if closed_u:
            du = (np.roll(G, -1, 0) - np.roll(G, 1, 0)) / 2
        N = np.cross(du, dv); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        Q = []
        for i in range(nu - (0 if closed_u else 1)):
            i2 = (i + 1) % nu
            for j in range(nv - 1):
                Q.append([i * nv + j, i2 * nv + j, i2 * nv + j + 1, i * nv + j + 1])
        self.add(mat, G.reshape(-1, 3), N.reshape(-1, 3), quads=Q, rnd=rnd)

    # ---- loft through closed rings (list of (k,3)), smooth, optional end caps (fan to the centroid)
    def loft(self, mat, rings, cap0=False, cap1=False, rnd=None, flip=False):
        G = np.asarray(rings, float)          # (nr, k, 3)
        nr, k = G.shape[:2]
        du = np.gradient(G, axis=0); dv = (np.roll(G, -1, 1) - np.roll(G, 1, 1)) / 2
        N = np.cross(dv, du); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        if flip: N = -N
        V = G.reshape(-1, 3); Nf = N.reshape(-1, 3); Q = []
        for i in range(nr - 1):
            for j in range(k):
                j2 = (j + 1) % k
                Q.append([i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j])
        Q = np.array(Q)
        p = V[Q]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 3] - p[:, 0]); sn = (fn * Nf[Q[:, 0]]).sum(1)
        Q[sn < 0] = Q[sn < 0][:, ::-1]
        Tr = []
        for end, on in ((0, cap0), (nr - 1, cap1)):
            if not on: continue
            cen = G[end].mean(0)
            nrm = np.cross(G[end][1] - G[end][0], G[end][k // 3] - G[end][0]); nrm /= np.linalg.norm(nrm)
            out = G[end].mean(0) - G[1 if end == 0 else nr - 2].mean(0)
            if (nrm @ out < 0) != flip: nrm = -nrm
            o = len(V)
            V = np.concatenate([V, G[end], cen[None]]); Nf = np.concatenate([Nf, np.tile(nrm, (k + 1, 1))])
            for j in range(k):
                j2 = (j + 1) % k
                a, b_, c_ = o + j, o + j2, o + k
                e1 = V[b_] - V[a]; e2 = V[c_] - V[a]
                Tr.append([a, b_, c_] if np.cross(e1, e2) @ nrm > 0 else [b_, a, c_])
        self.add(mat, V, Nf, quads=Q, tris=Tr, rnd=rnd)

    # ---- flat quad / polygon helpers
    def quad(self, mat, p0, p1, p2, p3, rnd=None):
        V = np.array([p0, p1, p2, p3], float)
        n = np.cross(V[1] - V[0], V[3] - V[0]); n /= np.linalg.norm(n)
        self.add(mat, V, np.tile(n, (4, 1)), quads=[[0, 1, 2, 3]], rnd=rnd)

    def poly(self, mat, rings, z0, z1, rnd=None, top=True, bottom=True, sides=True):
        """Extrude a polygon with holes (rings[0] outer) from z0 to z1, flat shaded."""
        from mathutils.geometry import tessellate_polygon
        from mathutils import Vector
        if rnd is None: rnd = self.rs.rand()
        rings = [[(float(p[0]), float(p[1])) for p in r] for r in rings if len(r) >= 3]
        if not rings: return
        if sides:
            for ri, r in enumerate(rings):
                P = np.array(r); n = len(P)
                area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
                V, N, Q = [], [], []
                for i in range(n):
                    a, b_ = P[i], P[(i + 1) % n]
                    d = b_ - a; ln = np.linalg.norm(d)
                    if ln < 1e-6: continue
                    nn = np.array([d[1], -d[0], 0]) / ln * (1 if area > 0 else -1) * (1 if ri == 0 else -1)
                    o = len(V)
                    V += [[a[0], a[1], z0], [b_[0], b_[1], z0], [b_[0], b_[1], z1], [a[0], a[1], z1]]
                    N += [nn] * 4
                    q = [o, o + 1, o + 2, o + 3]
                    e = np.cross(np.array(V[o + 1]) - np.array(V[o]), np.array(V[o + 3]) - np.array(V[o]))
                    if e @ nn < 0: q = q[::-1]
                    Q.append(q)
                if V: self.add(mat, V, N, quads=Q, rnd=rnd)
        flat = [p for r in rings for p in r]
        tri = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in r] for r in rings])
        for z, up, on in ((z1, 1, top), (z0, -1, bottom)):
            if not on: continue
            V = np.array([[p[0], p[1], z] for p in flat]); Tr = []
            for t in tri:
                a, b_, c_ = t
                e = np.cross(V[b_] - V[a], V[c_] - V[a])[2]
                if abs(e) < 1e-9: continue
                Tr.append([a, b_, c_] if (e > 0) == (up > 0) else [a, c_, b_])
            self.add(mat, V, np.tile([0, 0, up], (len(V), 1)), tris=Tr, rnd=rnd)

    # ---- write the buckets to Blender
    def build(self, materials, prefix="g"):
        import bpy
        objs = []
        for name, bk in self.b.items():
            if not bk["n"]: continue
            V = np.concatenate(bk["V"]) * F; N = np.concatenate(bk["N"])
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
            G = np.concatenate(bk["G"]); R = np.concatenate(bk["R"])
            Q = np.concatenate(bk["Q"]) if bk["Q"] else np.zeros((0, 4), np.int64)
            Tt = np.concatenate(bk["T"]) if bk["T"] else np.zeros((0, 3), np.int64)
            me = bpy.data.meshes.new(prefix + "_" + name)
            nl = len(Q) * 4 + len(Tt) * 3
            me.vertices.add(len(V)); me.loops.add(nl); me.polygons.add(len(Q) + len(Tt))
            me.vertices.foreach_set("co", V.astype(np.float32).ravel())
            li = np.concatenate([Q.ravel(), Tt.ravel()])
            me.loops.foreach_set("vertex_index", li.astype(np.int32))
            ls = np.concatenate([np.arange(len(Q)) * 4, len(Q) * 4 + np.arange(len(Tt)) * 3])
            lt = np.concatenate([np.full(len(Q), 4), np.full(len(Tt), 3)])
            me.polygons.foreach_set("loop_start", ls.astype(np.int32))
            me.polygons.foreach_set("loop_total", lt.astype(np.int32))
            me.update(calc_edges=True)
            me.validate(clean_customdata=False)
            # box-projected uv in metres
            a = np.abs(N); dom = a.argmax(1)
            uv = np.where((dom == 2)[:, None], V[:, [0, 1]], np.where((dom == 0)[:, None], V[:, [1, 2]], V[:, [0, 2]]))
            li2 = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li2)
            uvl = me.uv_layers.new(name="UVMap")
            uvl.data.foreach_set("uv", uv[li2].astype(np.float32).ravel())
            ga = me.attributes.new("gc", "FLOAT_VECTOR", "POINT"); ga.data.foreach_set("vector", G.astype(np.float32).ravel())
            ra = me.attributes.new("rnd", "FLOAT", "POINT"); ra.data.foreach_set("value", R.astype(np.float32))
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
            nv = len(me.vertices)
            if nv == len(N):
                me.normals_split_custom_set_from_vertices(N.astype(np.float32).tolist())
            ob = bpy.data.objects.new(prefix + "_" + name, me)
            bpy.context.scene.collection.objects.link(ob)
            if name in materials: me.materials.append(materials[name])
            else: raise KeyError("no material " + name)
            objs.append(ob)
        return objs
