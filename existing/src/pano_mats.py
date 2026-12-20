"""Procedural Cycles materials for the panorama tour (no image textures: everything is built from shader nodes)."""
import os
import bpy

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tour", "assets", "tex")


def scan(name):
    """paths of a scanned texture set (diff, rough, disp), or None when it has not been fetched (see fetch_assets.py)"""
    if name in os.environ.get("TOUR_NO_SCAN", "").split(","): return None      # timing tests: TOUR_NO_SCAN=plaster
    d = os.path.join(TEX, name)
    r = {k: os.path.join(d, k + ".jpg") for k in ("diff", "rough", "disp")}
    return r if all(os.path.exists(v) for v in r.values()) else None


SCANS = ("oak", "plaster", "marble", "fabric", "wool", "rugpile", "steel", "leather")
_REPORTED = [False]


def asset_report():
    """One line in the render log saying which scanned sets loaded and which fell back to generated materials (printed once)."""
    if _REPORTED[0]: return
    _REPORTED[0] = True
    have = [n for n in SCANS if scan(n)]; miss = [n for n in SCANS if n not in have]
    print("scanned textures loaded: %s%s" % (", ".join(have) or "none", ("   FELL BACK to generated materials: " + ", ".join(miss) + "  (run fetch_assets.py)") if miss else ""), flush=True)


_MEAN = {}


def scan_mean(path):
    """mean grey level (0..1) of a texture, so a scan can modulate a chosen colour without darkening or lightening it"""
    if path not in _MEAN:
        try:
            from PIL import Image
            import numpy as _np
            _MEAN[path] = max(0.05, float(_np.asarray(Image.open(path).convert("L").resize((64, 64)), float).mean() / 255.0))
        except Exception:
            _MEAN[path] = 0.6
    return _MEAN[path]


def scan_maps(m, name, tile_m, rot=0.0):
    """(detail, rough, disp) from a scanned set, tiled every tile_m metres on the box-projected UVs. `detail` is a grey colour
    with mean 1.0 (multiply a colour by it); None when the set has not been fetched (the caller keeps its procedural look)."""
    sp = scan(name)
    if not sp: return None
    uvm = m.mapv(m.uv(), (1.0 / tile_m, 1.0 / tile_m, 1.0), rot=(0, 0, rot))
    d = m.image(sp["diff"], True, uvm)
    g = m.hsv(d, 0.5, 0.0, 1.0 / scan_mean(sp["diff"]))
    return g, m.image(sp["rough"], False, uvm), m.image(sp["disp"], False, uvm)


class NT:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.p = self.t.nodes["Principled BSDF"]
        self.out = [n for n in self.t.nodes if n.type == "OUTPUT_MATERIAL"][0]

    def n(self, typ, **kw):
        nd = self.t.nodes.new(typ)
        for k, v in kw.items(): setattr(nd, k, v)
        return nd

    def put(self, sock, val):
        if val is None: return
        if hasattr(val, "is_output") or isinstance(val, bpy.types.NodeSocket): self.t.links.new(val, sock)
        else:
            try: sock.default_value = val
            except Exception:
                if isinstance(val, (tuple, list)) and len(val) == 3: sock.default_value = (*val, 1.0)
                else: raise

    def P(self, **kw):
        for k, v in kw.items(): self.put(self.p.inputs[k.replace("_", " ")], v)
        return self

    def image(self, path, color=True, vec=None):
        nd = self.n("ShaderNodeTexImage")
        im = bpy.data.images.load(path, check_existing=True)
        im.colorspace_settings.name = "sRGB" if color else "Non-Color"
        nd.image = im; nd.interpolation = "Cubic"; nd.extension = "REPEAT"
        if vec is not None: self.put(nd.inputs["Vector"], vec)
        return nd.outputs["Color"]

    def sep(self, vec):
        s = self.n("ShaderNodeSeparateXYZ"); self.put(s.inputs[0], vec)
        return s.outputs[0], s.outputs[1], s.outputs[2]

    def comb(self, x, y, z=0.0):
        c = self.n("ShaderNodeCombineXYZ")
        self.put(c.inputs[0], x); self.put(c.inputs[1], y); self.put(c.inputs[2], z)
        return c.outputs[0]

    # coordinates
    def pos(self): return self.n("ShaderNodeNewGeometry").outputs["Position"]
    def uv(self): return self.n("ShaderNodeTexCoord").outputs["UV"]
    def attr(self, name, out="Vector"): return self.n("ShaderNodeAttribute", attribute_name=name).outputs[out]

    def gcr(self):
        """local grain coordinate offset by the per-primitive random value."""
        a = self.n("ShaderNodeVectorMath", operation="ADD")
        s = self.n("ShaderNodeVectorMath", operation="SCALE")
        self.put(s.inputs[0], (13.1, 7.7, 3.3)); self.put(s.inputs["Scale"], self.attr("rnd", "Fac"))
        self.put(a.inputs[0], self.attr("gc")); self.put(a.inputs[1], s.outputs[0])
        return a.outputs[0]

    def mapv(self, vec, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0)):
        m = self.n("ShaderNodeMapping")
        self.put(m.inputs["Vector"], vec); m.inputs["Scale"].default_value = scale; m.inputs["Location"].default_value = loc
        m.inputs["Rotation"].default_value = rot
        return m.outputs[0]

    def noise(self, vec, scale=5.0, detail=4.0, rough=0.55, dist=0.0, col=False):
        nd = self.n("ShaderNodeTexNoise")
        self.put(nd.inputs["Vector"], vec); nd.inputs["Scale"].default_value = scale; nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough; nd.inputs["Distortion"].default_value = dist
        return nd.outputs[1 if col else 0]

    def voronoi(self, vec, scale=5.0, feature="F1", out=0):
        nd = self.n("ShaderNodeTexVoronoi", feature=feature)
        self.put(nd.inputs["Vector"], vec); nd.inputs["Scale"].default_value = scale
        return nd.outputs[out]

    def wave(self, vec, scale=5.0, dist=2.0, detail=2.0, dscale=1.0, bands="X"):
        nd = self.n("ShaderNodeTexWave", bands_direction=bands)
        self.put(nd.inputs["Vector"], vec); nd.inputs["Scale"].default_value = scale; nd.inputs["Distortion"].default_value = dist
        nd.inputs["Detail"].default_value = detail; nd.inputs["Detail Scale"].default_value = dscale
        return nd.outputs[1]

    def ramp(self, fac, stops, interp="LINEAR"):
        nd = self.n("ShaderNodeValToRGB"); cr = nd.color_ramp; cr.interpolation = interp
        while len(cr.elements) < len(stops): cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p; e.color = (*c, 1.0) if len(c) == 3 else c
        self.put(nd.inputs[0], fac)
        return nd.outputs[0]

    def math(self, op, a, b=None, clamp=False):
        nd = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.put(nd.inputs[0], a)
        if b is not None: self.put(nd.inputs[1], b)
        return nd.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        nd = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.put(nd.inputs[0], fac); self.put(nd.inputs[6], a); self.put(nd.inputs[7], b)
        return nd.outputs[2]

    def hsv(self, col, h=0.5, s=1.0, v=1.0):
        nd = self.n("ShaderNodeHueSaturation")
        self.put(nd.inputs["Hue"], h); self.put(nd.inputs["Saturation"], s); self.put(nd.inputs["Value"], v); self.put(nd.inputs["Color"], col)
        return nd.outputs[0]

    def bump(self, height, strength=0.3, dist=0.002, normal=None):
        nd = self.n("ShaderNodeBump")
        nd.inputs["Strength"].default_value = strength; nd.inputs["Distance"].default_value = dist
        self.put(nd.inputs["Height"], height)
        if normal is not None: self.put(nd.inputs["Normal"], normal)
        return nd.outputs[0]

    def lin(self, a, lo, hi):
        """lo + a*(hi-lo)"""
        return self.math("ADD", self.math("MULTIPLY", a, hi - lo), lo)


def srgb(h):
    r, g, b = ((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


def simple(name, col, rough, metal=0.0, **kw):
    m = NT(name); m.P(Base_Color=(*col, 1.0), Roughness=rough, Metallic=metal, **kw); return m


def make_materials(can_strength=18.0, lamp_strength=9.0):
    M = {}

    # ---- painted surfaces
    m = NT("wall")
    big = m.noise(m.pos(), 0.7, 3, 0.5)
    col = m.mix(big, (0.835, 0.828, 0.808, 1), (0.855, 0.848, 0.830, 1))
    peel = m.noise(m.pos(), 520, 2, 0.5)
    roll = m.noise(m.pos(), 60, 3, 0.6)
    hgt = m.math("ADD", m.math("MULTIPLY", peel, 0.6), m.math("MULTIPLY", roll, 0.4))
    # scanned plaster relief: off by default (no visible change on new drywall at 4096 px, about 30% more render time); TOUR_PLASTER=1 turns it on
    sp = scan("plaster") if os.environ.get("TOUR_PLASTER") else None
    if sp:
        uvm = m.mapv(m.uv(), (1.0, 1.0, 1.0))
        dsp = m.image(sp["disp"], False, uvm); rgh = m.image(sp["rough"], False, uvm)
        hgt = m.math("ADD", m.math("MULTIPLY", hgt, 0.5), m.math("MULTIPLY", dsp, 0.5))
        m.P(Base_Color=col, Roughness=m.math("ADD", m.math("MULTIPLY", rgh, 0.22), 0.40), Normal=m.bump(hgt, 0.30, 0.0007))
    else:
        m.P(Base_Color=col, Roughness=m.lin(roll, 0.50, 0.62), Normal=m.bump(hgt, 0.22, 0.0006))
    M["wall"] = m
    m = NT("ceil")
    if sp:
        uvm = m.mapv(m.uv(), (0.8, 0.8, 0.8))
        dsp = m.image(sp["disp"], False, uvm); rgh = m.image(sp["rough"], False, uvm)
        m.P(Base_Color=(0.875, 0.878, 0.880, 1), Roughness=m.math("ADD", m.math("MULTIPLY", rgh, 0.1), 0.80),
            Normal=m.bump(m.math("ADD", m.math("MULTIPLY", dsp, 0.6), m.math("MULTIPLY", m.noise(m.pos(), 400, 2, 0.5), 0.4)), 0.22, 0.0006))
    else:
        m.P(Base_Color=(0.875, 0.878, 0.880, 1), Roughness=0.9, Normal=m.bump(m.noise(m.pos(), 400, 2, 0.5), 0.15, 0.0005))
    M["ceil"] = m
    m = NT("trim")
    m.P(Base_Color=(0.84, 0.838, 0.825, 1), Roughness=m.lin(m.noise(m.pos(), 30, 3, 0.6), 0.24, 0.36),
        Normal=m.bump(m.noise(m.mapv(m.pos(), (30, 30, 400)), 3, 3, 0.6), 0.05, 0.0004))
    M["trim"] = m
    M["door"] = simple("door", (0.83, 0.828, 0.815), 0.30)
    m = NT("cab")
    g = srgb(0x7f858c)
    m.P(Base_Color=(*g, 1), Roughness=m.lin(m.noise(m.pos(), 25, 3, 0.6), 0.32, 0.44), Normal=m.bump(m.noise(m.pos(), 900, 2, 0.5), 0.10, 0.0003))
    M["cab"] = m
    M["cabd"] = simple("cabd", srgb(0x3d4247), 0.5)
    M["plastic"] = simple("plastic", (0.80, 0.80, 0.79), 0.35)

    # ---- honey oak planks (each plank is its own solid; rnd varies per plank)
    m = NT("oak")
    v = m.gcr()
    rnd = m.attr("rnd", "Fac")
    streak = m.noise(m.mapv(v, (0.35, 26, 26)), 3.0, 3, 0.6, 0.4)      # long straight grain along the plank
    fine = m.noise(m.mapv(v, (2.0, 190, 190)), 3.0, 4, 0.6)
    tone = m.noise(m.mapv(v, (0.25, 2.5, 2.5)), 1.2, 2, 0.5)
    f = m.math("ADD", m.math("MULTIPLY", streak, 0.40), m.math("ADD", m.math("MULTIPLY", fine, 0.30), m.math("MULTIPLY", tone, 0.30)))
    base = m.ramp(f, [(0.25, (0.285, 0.150, 0.056)), (0.50, (0.385, 0.215, 0.085)), (0.78, (0.465, 0.280, 0.120))])
    hue = m.lin(m.math("FRACT", m.math("MULTIPLY", rnd, 7.31)), 0.496, 0.504)
    base = m.hsv(base, hue, m.lin(m.math("FRACT", m.math("MULTIPLY", rnd, 3.17)), 0.94, 1.02), m.lin(rnd, 0.93, 1.06))
    lp = m.n("ShaderNodeLightPath")
    base = m.mix(lp.outputs["Is Camera Ray"], m.hsv(base, 0.5, 0.42, 1.05), base)
    so = scan("oak")
    if so:        # scanned oak veneer: every plank shows its own random slice of the sheet, grain along the plank
        gx, gy, _ = m.sep(v)
        uvv = m.comb(m.math("DIVIDE", gy, 1.83), m.math("DIVIDE", gx, 1.83))
        sd = m.image(so["diff"], True, uvv); rg = m.image(so["rough"], False, uvv); dp = m.image(so["disp"], False, uvv)
        sd = m.hsv(sd, 0.5, 1.08, 0.95)                                       # honey, matched to the floor tone of the published tour
        sd = m.hsv(sd, hue, m.lin(m.math("FRACT", m.math("MULTIPLY", rnd, 3.17)), 0.94, 1.02), m.lin(rnd, 0.94, 1.06))
        sd = m.mix(lp.outputs["Is Camera Ray"], m.hsv(sd, 0.5, 0.42, 1.05), sd)
        m.P(Base_Color=sd, Roughness=m.math("ADD", m.math("MULTIPLY", rg, 0.45), 0.18), Coat_Weight=0.35,
            Coat_Roughness=m.lin(m.noise(m.pos(), 3, 2, 0.5), 0.26, 0.36),
            Normal=m.bump(m.math("ADD", m.math("MULTIPLY", dp, 0.6), m.math("MULTIPLY", fine, 0.4)), 0.12, 0.0003))
    else:
        m.P(Base_Color=base, Roughness=m.lin(f, 0.50, 0.40), Coat_Weight=0.35, Coat_Roughness=m.lin(m.noise(m.pos(), 3, 2, 0.5), 0.26, 0.36),
            Normal=m.bump(m.math("ADD", m.math("MULTIPLY", fine, 0.6), m.math("MULTIPLY", streak, 0.4)), 0.08, 0.0003))
    M["oak"] = m
    M["oakgap"] = simple("oakgap", (0.05, 0.03, 0.015), 0.8)

    # ---- furniture woods (grain along gc.x)
    def wood(name, stops, rough=0.38, coat=0.25):
        m = NT(name); v = m.gcr()
        rings = m.wave(m.mapv(v, (0.3, 10, 6)), 5.0, 4.5, 3.0, 1.3, bands="Y")
        fine = m.noise(m.mapv(v, (3, 180, 180)), 3.0, 4, 0.6)
        f = m.math("ADD", m.math("MULTIPLY", rings, 0.6), m.math("MULTIPLY", fine, 0.4))
        m.P(Base_Color=m.ramp(f, stops), Roughness=rough, Coat_Weight=coat, Coat_Roughness=0.2, Normal=m.bump(fine, 0.08, 0.0003))
        M[name] = m
    wood("wood", [(0.2, (0.075, 0.040, 0.022)), (0.55, (0.150, 0.082, 0.045)), (0.85, (0.230, 0.130, 0.070))])       # walnut
    wood("woodl", [(0.2, (0.38, 0.235, 0.115)), (0.55, (0.52, 0.345, 0.180)), (0.85, (0.62, 0.435, 0.245))], 0.42, 0.15)  # white oak
    wood("deck", [(0.2, (0.25, 0.17, 0.10)), (0.55, (0.34, 0.24, 0.15)), (0.85, (0.42, 0.31, 0.20))], 0.7, 0.0)

    # ---- tile and stone
    m = NT("tile")                      # floor porcelain, real tiles: rnd per tile
    v = m.gcr(); rnd = m.attr("rnd", "Fac")
    vein = m.noise(m.mapv(v, (1, 1, 1)), 2.2, 6, 0.65, 1.2)
    base = m.ramp(vein, [(0.30, (0.30, 0.305, 0.31)), (0.55, (0.40, 0.40, 0.40)), (0.75, (0.47, 0.47, 0.46))])
    base = m.hsv(base, 0.5, 1.0, m.lin(rnd, 0.96, 1.03))
    sm = scan("marble")
    if sm:        # porcelain with a stone print: every tile takes its own random slice of a scanned (grout-free) marble sheet
        ux, uy, _ = m.sep(m.uv())
        rnd2 = m.math("FRACT", m.math("MULTIPLY", rnd, 5.37))
        uvt = m.comb(m.math("ADD", m.math("DIVIDE", ux, 1.2), m.math("MULTIPLY", rnd, 3.1)), m.math("ADD", m.math("DIVIDE", uy, 1.2), rnd2))
        sd = m.image(sm["diff"], True, uvt); sdp = m.image(sm["disp"], False, uvt); srg = m.image(sm["rough"], False, uvt)
        grey = m.hsv(sd, 0.5, 0.0, 1.0 / scan_mean(sm["diff"]))
        base = m.mix(0.55, base, m.mix(1.0, base, grey, "MULTIPLY"))
        m.P(Base_Color=base, Roughness=m.math("ADD", m.math("MULTIPLY", srg, 0.2), 0.14), Coat_Weight=0.12, Coat_Roughness=0.08,
            Normal=m.bump(m.math("ADD", m.math("MULTIPLY", sdp, 0.5), m.math("MULTIPLY", m.noise(v, 90, 2, 0.5), 0.5)), 0.04, 0.0003))
    else:
        m.P(Base_Color=base, Roughness=m.lin(vein, 0.22, 0.34), Normal=m.bump(m.noise(v, 90, 2, 0.5), 0.03, 0.0003))
    M["tile"] = m
    M["grout"] = simple("grout", (0.16, 0.16, 0.16), 0.9)

    def brick(name, bw, rh, mortar, c1, c2, cm, rough=0.12, stagger=0.5):
        m = NT(name)
        b = m.n("ShaderNodeTexBrick", offset=stagger, squash=1.0)
        m.put(b.inputs["Vector"], m.uv())
        b.inputs["Color1"].default_value = (*c1, 1); b.inputs["Color2"].default_value = (*c2, 1); b.inputs["Mortar"].default_value = (*cm, 1)
        b.inputs["Scale"].default_value = 1.0; b.inputs["Mortar Size"].default_value = mortar; b.inputs["Mortar Smooth"].default_value = 0.35
        b.inputs["Bias"].default_value = 0.0; b.inputs["Brick Width"].default_value = bw; b.inputs["Row Height"].default_value = rh
        wob = m.noise(m.pos(), 14, 2, 0.5)
        h = m.math("ADD", m.math("MULTIPLY", m.math("SUBTRACT", 1.0, b.outputs[1]), 1.0), m.math("MULTIPLY", wob, 0.12))
        m.P(Base_Color=b.outputs[0], Roughness=m.lin(b.outputs[1], rough, 0.85), Normal=m.bump(h, 0.55, 0.0012))
        M[name] = m
    brick("subway", 0.1524, 0.0762, 0.0018, (0.80, 0.80, 0.785), (0.755, 0.757, 0.745), (0.50, 0.50, 0.49))
    brick("showertile", 0.6096, 0.3048, 0.0016, (0.78, 0.78, 0.77), (0.745, 0.745, 0.735), (0.55, 0.55, 0.54), 0.16, 0.5)

    m = NT("counter")                   # white quartz with a faint grey vein
    v = m.gcr()
    w = m.noise(m.mapv(v, (1, 1, 1)), 1.6, 5, 0.6, 2.2)
    veins = m.math("ABSOLUTE", m.math("SUBTRACT", w, 0.5))
    vf = m.ramp(veins, [(0.0, (1, 1, 1)), (0.012, (0.45, 0.45, 0.45)), (0.05, (0, 0, 0))])
    speck = m.ramp(m.noise(v, 260, 2, 0.5), [(0.60, (0, 0, 0)), (0.72, (1, 1, 1))])
    col = m.mix(m.math("MULTIPLY", vf, 0.55), (0.80, 0.80, 0.79, 1), (0.52, 0.53, 0.54, 1))
    col = m.mix(m.math("MULTIPLY", speck, 0.10), col, (0.60, 0.60, 0.60, 1))
    sm = scan("marble")
    if sm:        # scanned white marble, one continuous slab (box-projected in metres)
        uvm = m.mapv(m.uv(), (1 / 1.4, 1 / 1.4, 1.0))
        cd = m.image(sm["diff"], True, uvm); rg = m.image(sm["rough"], False, uvm); dp = m.image(sm["disp"], False, uvm)
        m.P(Base_Color=cd, Roughness=m.math("ADD", m.math("MULTIPLY", rg, 0.5), 0.07), Coat_Weight=0.2, Coat_Roughness=0.05,
            Normal=m.bump(dp, 0.05, 0.0002))
    else:
        m.P(Base_Color=col, Roughness=0.14, Coat_Weight=0.2, Coat_Roughness=0.05)
    M["counter"] = m

    # ---- metals, glass, ceramics
    m = NT("steel")                     # brushed stainless
    br = m.noise(m.mapv(m.pos(), (2, 2, 600)), 4, 2, 0.5)
    sm = scan_maps(m, "steel", 0.5)
    if sm:        # scanned brushed stainless: the grain direction, scratches and fingerprints of a real appliance front
        g, rg, dp = sm
        m.P(Base_Color=m.mix(1.0, (0.58, 0.59, 0.60, 1), g, "MULTIPLY"), Metallic=0.9, Roughness=m.math("ADD", m.math("MULTIPLY", rg, 0.35), 0.18),
            Normal=m.bump(m.math("ADD", m.math("MULTIPLY", dp, 0.7), m.math("MULTIPLY", br, 0.3)), 0.25, 0.0003))
    else:
        m.P(Base_Color=(0.50, 0.51, 0.52, 1), Metallic=0.85, Roughness=m.lin(br, 0.34, 0.50), Normal=m.bump(br, 0.04, 0.0002))
    M["steel"] = m
    M["steeld"] = simple("steeld", (0.33, 0.34, 0.35), 0.38, 1.0)
    M["chrome"] = simple("chrome", (0.86, 0.87, 0.88), 0.07, 1.0)
    M["nickel"] = simple("nickel", (0.60, 0.59, 0.56), 0.28, 1.0)
    M["black"] = simple("black", (0.012, 0.012, 0.013), 0.42)
    M["blackgloss"] = simple("blackgloss", (0.004, 0.004, 0.005), 0.06, Coat_Weight=0.5)
    M["white"] = simple("white", (0.82, 0.825, 0.82), 0.07, Coat_Weight=0.4, Coat_Roughness=0.03)       # glazed ceramic / acrylic
    M["whitesat"] = simple("whitesat", (0.80, 0.80, 0.79), 0.35)
    M["metal"] = simple("metal", (0.32, 0.33, 0.34), 0.45, 0.8)
    M["panel"] = simple("panel", (0.42, 0.43, 0.44), 0.45, 0.3)
    # ---- mechanical equipment (equipment.py / pano_equipment.py)
    M["galv"] = simple("galv", (0.50, 0.51, 0.52), 0.32, 0.9)                  # galvanized sheet metal (plenums, ducts)
    M["pvc"] = simple("pvc", (0.86, 0.86, 0.84), 0.28)                         # white PVC vent / drain pipe
    M["copper"] = simple("copper", srgb(0xb87333), 0.32, 1.0)                  # copper water pipe
    M["brass"] = simple("brass", srgb(0xb5a165), 0.3, 1.0)                     # valve bodies
    M["yellow"] = simple("yellow", srgb(0xe8c21e), 0.45)                       # gas valve handles
    M["redh"] = simple("redh", srgb(0xb3261e), 0.45)                           # water valve handles
    M["furncab"] = simple("furncab", (0.52, 0.54, 0.55), 0.42, 0.25)           # furnace / coil cabinet (painted steel)
    M["expblue"] = simple("expblue", srgb(0x3d6fb6), 0.35, 0.2)                # expansion tank
    M["mirror"] = simple("mirror", (0.92, 0.92, 0.92), 0.0, 1.0)
    m = NT("glass")                     # architectural glass: clear to light and shadows, a faint reflection to the eye
    t = m.t
    tr = m.n("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.97, 0.985, 0.975, 1)
    gl = m.n("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.0
    geo = m.n("ShaderNodeNewGeometry")
    dt = m.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    t.links.new(geo.outputs["Normal"], dt.inputs[0]); t.links.new(geo.outputs["Incoming"], dt.inputs[1])
    cosv = m.math("ABSOLUTE", dt.outputs["Value"])
    fres = m.math("ADD", m.math("MULTIPLY", m.math("POWER", m.math("SUBTRACT", 1.0, cosv), 5.0), 0.9), 0.05)
    lp = m.n("ShaderNodeLightPath")
    cam = m.math("MULTIPLY", fres, m.math("MAXIMUM", lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"]))
    mx = m.n("ShaderNodeMixShader")
    t.links.new(cam, mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(gl.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], m.out.inputs["Surface"])
    M["glass2"] = m
    m = NT("glass")                     # window glass: the same, but the view out is held back for the eye only so the
    t = m.t                             # daylit street keeps its colour instead of burning out (light still passes in full)
    lp = m.n("ShaderNodeLightPath")
    tr = m.n("ShaderNodeBsdfTransparent")
    m.put(tr.inputs[0], m.mix(lp.outputs["Is Camera Ray"], (0.97, 0.985, 0.975, 1), (0.30, 0.31, 0.32, 1)))
    gl = m.n("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.0
    geo = m.n("ShaderNodeNewGeometry")
    dt = m.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    t.links.new(geo.outputs["Normal"], dt.inputs[0]); t.links.new(geo.outputs["Incoming"], dt.inputs[1])
    cosv = m.math("ABSOLUTE", dt.outputs["Value"])
    fres = m.math("ADD", m.math("MULTIPLY", m.math("POWER", m.math("SUBTRACT", 1.0, cosv), 5.0), 0.9), 0.05)
    cam = m.math("MULTIPLY", fres, m.math("MAXIMUM", lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"]))
    mx = m.n("ShaderNodeMixShader")
    t.links.new(cam, mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(gl.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], m.out.inputs["Surface"])
    M["glass"] = m

    # ---- textiles
    def fabric(name, col, sheen=0.35, weave=900, bump=0.25, mott=0.05, tex="fabric", tile=0.5):
        m = NT(name)
        w = m.noise(m.pos(), weave, 2, 0.6)
        big = m.noise(m.pos(), 9, 3, 0.5)
        c = m.hsv((*col, 1), 0.5, 1.0, m.lin(m.math("ADD", m.math("MULTIPLY", w, 0.5), m.math("MULTIPLY", big, 0.5)), 1 - mott * 2, 1 + mott * 2))
        sm = scan_maps(m, tex, tile)
        if sm:        # scanned cloth weave: it carries the detail, the colour and the soft mottling stay ours
            g, rg, dp = sm
            c = m.mix(1.0, m.hsv((*col, 1), 0.5, 1.0, m.lin(big, 1 - mott * 2, 1 + mott * 2)), g, "MULTIPLY")
            m.P(Base_Color=c, Roughness=m.math("ADD", m.math("MULTIPLY", rg, 0.3), 0.62), Sheen_Weight=sheen, Sheen_Roughness=0.5,
                Normal=m.bump(dp, 0.35 + bump, 0.0005))
        else:
            m.P(Base_Color=c, Roughness=0.92, Sheen_Weight=sheen, Sheen_Roughness=0.5, Normal=m.bump(w, bump, 0.0006))
        M[name] = m
    fabric("fabsand", srgb(0xc8bfb1), 0.4)    # contemporary sofa: warm light greige
    fabric("fabstone", srgb(0xa9a398), 0.35)  # bed frame and headboard: stone greige
    fabric("fabchar", srgb(0x3e4043))          # charcoal accent
    fabric("boucle", srgb(0xe8e2d5), 0.7, 300, 0.6, 0.08, "wool", 0.22)   # cream bouclé: pillows and accent chairs
    fabric("fab", srgb(0x8a8d8c))             # sofa: warm mid grey
    fabric("fab2", srgb(0xd9d0c0))            # oatmeal
    fabric("fab3", srgb(0x7f9189))            # sage accent
    fabric("fab4", srgb(0xb9856a), 0.4)       # terracotta accent
    fabric("fabnavy", srgb(0x394a5c))
    fabric("linen", (0.80, 0.79, 0.76), 0.25, 700, 0.3, 0.02, "wool", 0.35)
    fabric("duvet", (0.78, 0.78, 0.765), 0.3, 500, 0.3, 0.02, "wool", 0.45)
    fabric("towel", (0.80, 0.80, 0.79), 0.8, 1500, 0.6, 0.03, "wool", 0.18)
    fabric("throw", srgb(0x5d6b73), 0.6, 300, 0.5, 0.08, "wool", 0.6)
    m = NT("leather")
    cr = m.voronoi(m.pos(), 260, "DISTANCE_TO_EDGE")
    big = m.noise(m.pos(), 6, 3, 0.5)
    sm = scan_maps(m, "leather", 0.6)
    if sm:        # scanned leather grain and creases, in the leather's own brown
        g, rg, dp = sm
        m.P(Base_Color=m.mix(1.0, m.mix(big, (0.30, 0.135, 0.055, 1), (0.36, 0.17, 0.07, 1)), g, "MULTIPLY"),
            Roughness=m.math("ADD", m.math("MULTIPLY", rg, 0.35), 0.22), Coat_Weight=0.15, Coat_Roughness=0.3, Normal=m.bump(dp, 0.5, 0.0008))
    else:
        m.P(Base_Color=m.mix(big, (0.30, 0.135, 0.055, 1), (0.36, 0.17, 0.07, 1)), Roughness=m.lin(big, 0.34, 0.48), Normal=m.bump(cr, 0.12, 0.0004))
    M["leather"] = m

    def rug(name, c1, c2, c3):
        m = NT(name)
        v = m.attr("gc")
        pat = m.noise(m.mapv(v, (1, 1, 0.2)), 14, 3, 0.7)
        mid = tuple((a + b2) / 2 for a, b2 in zip(c1, c2))
        col = m.ramp(pat, [(0.35, mid), (0.65, c2)])
        pile = m.noise(m.pos(), 260, 3, 0.7)
        col = m.hsv(col, 0.5, 1.0, m.lin(pile, 0.90, 1.08))
        sm = scan_maps(m, "rugpile", 0.45)
        if sm:        # scanned wool pile: tufts and pits, in the rug's own colours
            g, rg, dp = sm
            m.P(Base_Color=m.mix(1.0, col, g, "MULTIPLY"), Roughness=1.0, Sheen_Weight=0.6, Sheen_Roughness=0.6,
                Normal=m.bump(m.math("ADD", m.math("MULTIPLY", dp, 0.6), m.math("MULTIPLY", pile, 0.4)), 0.6, 0.002))
        else:
            m.P(Base_Color=col, Roughness=1.0, Sheen_Weight=0.6, Sheen_Roughness=0.6, Normal=m.bump(pile, 0.5, 0.002))
        M[name] = m
    rug("rug1", (0.40, 0.37, 0.32), (0.52, 0.49, 0.43), (0.27, 0.26, 0.245))
    rug("rug2", (0.20, 0.25, 0.29), (0.40, 0.43, 0.44), (0.52, 0.50, 0.45))
    m = NT("curtain")
    fold = m.noise(m.pos(), 800, 2, 0.6)
    tl = m.n("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = (0.82, 0.81, 0.78, 1)
    df = m.n("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = (0.80, 0.79, 0.76, 1)
    m.put(df.inputs["Normal"], m.bump(fold, 0.2, 0.0005))
    mx = m.n("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.45
    m.t.links.new(df.outputs[0], mx.inputs[1]); m.t.links.new(tl.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], m.out.inputs["Surface"])
    M["curtain"] = m
    m = NT("showercurtain")                     # a plain white woven polyester shower curtain: mostly opaque, a little light through it, soft weave bump
    weave = m.noise(m.pos(), 1400, 2, 0.5)
    tl = m.n("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = (0.86, 0.86, 0.84, 1)
    df = m.n("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = (0.86, 0.86, 0.845, 1)
    m.put(df.inputs["Normal"], m.bump(weave, 0.15, 0.0004))
    mx = m.n("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.18
    m.t.links.new(df.outputs[0], mx.inputs[1]); m.t.links.new(tl.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], m.out.inputs["Surface"])
    M["showercurtain"] = m

    # ---- art (abstract colour fields), books
    pal = [[(0.80, 0.72, 0.58), (0.56, 0.16, 0.05), (0.04, 0.10, 0.15), (0.75, 0.42, 0.07)],
           [(0.72, 0.78, 0.75), (0.15, 0.27, 0.24), (0.03, 0.07, 0.09), (0.58, 0.50, 0.32)],
           [(0.82, 0.78, 0.70), (0.26, 0.07, 0.045), (0.69, 0.35, 0.10), (0.10, 0.15, 0.10)]]
    for k in range(3):
        m = NT("art%d" % k); v = m.attr("gc")
        a = m.noise(m.mapv(v, (1, 1, 0.05), (k * 3.1, k * 1.7, 0)), 1.6, 2, 0.4, 2.5)
        P = pal[k]
        col = m.ramp(a, [(0.34, P[0]), (0.45, P[1]), (0.56, P[2]), (0.68, P[3])], "CONSTANT")
        brush = m.noise(m.mapv(v, (40, 4, 4)), 6, 3, 0.6)
        col = m.hsv(col, 0.5, 0.85, m.lin(brush, 0.9, 1.08))
        m.P(Base_Color=col, Roughness=0.6, Normal=m.bump(brush, 0.2, 0.0005))
        M["art%d" % k] = m
    m = NT("book")
    rnd = m.attr("rnd", "Fac")
    col = m.ramp(rnd, [(0.0, (0.72, 0.70, 0.64)), (0.25, (0.10, 0.16, 0.22)), (0.45, (0.55, 0.30, 0.18)), (0.65, (0.25, 0.32, 0.27)), (0.85, (0.70, 0.62, 0.45))], "CONSTANT")
    m.P(Base_Color=col, Roughness=0.6)
    M["book"] = m
    m = NT("cardboard")
    m.P(Base_Color=m.mix(m.noise(m.pos(), 30, 3, 0.6), (0.42, 0.30, 0.18, 1), (0.48, 0.35, 0.22, 1)), Roughness=0.85)
    M["cardboard"] = m
    M["lemon"] = simple("lemon", (0.80, 0.62, 0.05), 0.45)
    M["apple"] = simple("apple", (0.35, 0.45, 0.08), 0.35)

    # ---- plants
    m = NT("green")
    rnd = m.attr("rnd", "Fac")
    c = m.ramp(rnd, [(0.0, (0.035, 0.085, 0.022)), (0.6, (0.06, 0.13, 0.03)), (1.0, (0.10, 0.19, 0.045))])
    m.P(Base_Color=c, Roughness=0.32, Coat_Weight=0.3, Coat_Roughness=0.2)
    M["green"] = m
    M["stem"] = simple("stem", (0.10, 0.075, 0.045), 0.8)
    M["soil"] = simple("soil", (0.03, 0.022, 0.016), 1.0)
    M["pot"] = simple("pot", (0.74, 0.73, 0.70), 0.45)
    M["potd"] = simple("potd", (0.10, 0.105, 0.11), 0.5)
    M["terra"] = simple("terra", srgb(0xa86a45), 0.8)

    # ---- lights
    m = NT("can"); m.P(Base_Color=(1, 1, 1, 1), Emission_Color=(1.0, 0.90, 0.76, 1), Emission_Strength=can_strength); M["can"] = m
    m = NT("lamp")       # fabric shade lit from inside
    m.P(Base_Color=(0.82, 0.76, 0.66, 1), Roughness=0.9, Emission_Color=(1.0, 0.70, 0.42, 1), Emission_Strength=lamp_strength)
    M["lamp"] = m
    m = NT("bulb"); m.P(Emission_Color=(1.0, 0.78, 0.52, 1), Emission_Strength=lamp_strength * 6); M["bulb"] = m
    m = NT("undercab"); m.P(Base_Color=(1, 1, 1, 1), Emission_Color=(1.0, 0.86, 0.70, 1), Emission_Strength=can_strength * 0.5); M["undercab"] = m
    m = NT("screen"); m.P(Base_Color=(0.004, 0.004, 0.005, 1), Roughness=0.08); M["screen"] = m

    # ---- exterior
    m = NT("grass")
    a = m.noise(m.pos(), 0.12, 4, 0.65); b = m.noise(m.pos(), 2.2, 4, 0.7); c = m.noise(m.pos(), 45, 3, 0.7)
    f = m.math("ADD", m.math("MULTIPLY", a, 0.40), m.math("ADD", m.math("MULTIPLY", b, 0.35), m.math("MULTIPLY", c, 0.25)))
    col = m.ramp(f, [(0.30, (0.022, 0.045, 0.005)), (0.48, (0.045, 0.085, 0.008)), (0.62, (0.075, 0.120, 0.012)), (0.80, (0.115, 0.140, 0.028))])
    m.P(Base_Color=col, Roughness=0.95, Normal=m.bump(m.math("ADD", c, m.math("MULTIPLY", b, 0.6)), 1.0, 0.03))
    M["grass"] = m
    m = NT("hedge")
    rnd = m.attr("rnd", "Fac")
    m.P(Base_Color=m.ramp(rnd, [(0.0, (0.022, 0.060, 0.014)), (1.0, (0.045, 0.100, 0.022))]), Roughness=0.8)
    M["hedge"] = m
    m = NT("trunk")
    m.P(Base_Color=m.mix(m.noise(m.mapv(m.pos(), (20, 20, 2)), 4, 4, 0.7), (0.05, 0.038, 0.028, 1), (0.13, 0.10, 0.075, 1)), Roughness=0.95,
        Normal=m.bump(m.noise(m.mapv(m.pos(), (30, 30, 3)), 4, 4, 0.7), 1.0, 0.01))
    M["trunk"] = m
    for nm, c0, c1 in (("leaf", (0.030, 0.085, 0.016), (0.09, 0.19, 0.035)), ("leaf2", (0.05, 0.11, 0.02), (0.15, 0.24, 0.05))):
        m = NT(nm)
        rnd = m.attr("rnd", "Fac")
        col = m.ramp(rnd, [(0.0, c0), (1.0, c1)])
        tl = m.n("ShaderNodeBsdfTranslucent"); df = m.n("ShaderNodeBsdfDiffuse")
        m.put(tl.inputs[0], m.hsv(col, 0.48, 1.1, 1.6)); m.put(df.inputs[0], col)
        mx = m.n("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.35
        m.t.links.new(df.outputs[0], mx.inputs[1]); m.t.links.new(tl.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], m.out.inputs["Surface"])
        M[nm] = m

    def siding(name, col):
        m = NT(name)
        lap = m.math("FRACT", m.math("MULTIPLY", m.n("ShaderNodeSeparateXYZ").outputs[2], 1.0))
        sx = m.n("ShaderNodeSeparateXYZ"); m.put(sx.inputs[0], m.pos())
        lap = m.math("FRACT", m.math("MULTIPLY", sx.outputs[2], 8.0))
        m.P(Base_Color=m.hsv((*col, 1), 0.5, 1.0, m.lin(lap, 0.82, 1.05)), Roughness=0.7, Normal=m.bump(lap, 0.6, 0.01))
        M[name] = m
    siding("house", srgb(0xb7ab93)); siding("house2", srgb(0x73889a)); siding("house3", srgb(0xa58a62)); siding("house4", srgb(0x86927a)); siding("house5", srgb(0x8f5b4a)); siding("ownsiding", srgb(0xe4e1da))
    M["extrim"] = simple("extrim", (0.70, 0.70, 0.68), 0.5)
    M["exdoor"] = simple("exdoor", (0.10, 0.045, 0.03), 0.4)
    m = NT("roof")
    m.P(Base_Color=m.mix(m.noise(m.pos(), 12, 3, 0.7), (0.10, 0.095, 0.09, 1), (0.17, 0.16, 0.15, 1)), Roughness=0.9)
    M["roof"] = m
    M["winglass"] = simple("winglass", (0.02, 0.03, 0.04), 0.03)
    m = NT("asphalt"); m.P(Base_Color=m.mix(m.noise(m.pos(), 40, 3, 0.7), (0.10, 0.10, 0.105, 1), (0.16, 0.16, 0.165, 1)), Roughness=0.85); M["asphalt"] = m
    m = NT("conc"); m.P(Base_Color=m.mix(m.noise(m.pos(), 6, 4, 0.7), (0.36, 0.355, 0.34, 1), (0.48, 0.47, 0.455, 1)), Roughness=0.9); M["conc"] = m
    M["fence"] = M["trim"]
    asset_report()
    return {k: v.mat for k, v in M.items()}


def make_world(scene, sun_elev=38.0, sun_az=205.0, sky_strength=0.25, sun_strength=3.2):
    """Physical sky (no sun disc: the sun is a separate lamp so it is sampled directly).
    sun_az is the compass bearing of the sun (deg, 180 = due south). North is -y in the scene."""
    import math
    w = bpy.data.worlds.new("sky"); w.use_nodes = True; scene.world = w
    nt = w.node_tree; bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    try: sky.sky_type = "MULTIPLE_SCATTERING"
    except Exception: sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(sun_elev)
    # compass bearing b: direction vector (east, north) = (sin b, cos b); scene x = west, y = south
    dx, dy = -math.sin(math.radians(sun_az)), -math.cos(math.radians(sun_az))
    # the sky texture's sun_rotation is measured about z; align it with the lamp direction below
    sky.sun_rotation = math.atan2(dx, dy)
    for k, v in (("altitude", 300.0), ("air_density", 1.0), ("aerosol_density", 1.2), ("dust_density", 1.2), ("ozone_density", 1.0)):
        if hasattr(sky, k):
            try: setattr(sky, k, v)
            except Exception: pass
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 3.2)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.3; nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = 0.62
    nz.inputs["Distortion"].default_value = 0.5; nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.50; cr.color_ramp.elements[1].position = 0.70
    nt.links.new(nz.outputs[0], cr.inputs[0])
    bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(sky.outputs[0], bw.inputs[0])
    ml = nt.nodes.new("ShaderNodeMath"); ml.operation = "MULTIPLY"; ml.inputs[1].default_value = 1.9; nt.links.new(bw.outputs[0], ml.inputs[0])
    cc = nt.nodes.new("ShaderNodeCombineColor"); [nt.links.new(ml.outputs[0], cc.inputs[i]) for i in range(3)]
    mk = nt.nodes.new("ShaderNodeMath"); mk.operation = "MULTIPLY"; mk.inputs[1].default_value = 0.85; nt.links.new(cr.outputs[0], mk.inputs[0])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
    nt.links.new(mk.outputs[0], mx.inputs[0]); nt.links.new(sky.outputs[0], mx.inputs[6]); nt.links.new(cc.outputs[0], mx.inputs[7])
    nt.links.new(mx.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = sky_strength
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = sun_strength; sun.angle = math.radians(2.2); sun.color = (1.0, 0.93, 0.82)
    ob = bpy.data.objects.new("sun", sun); scene.collection.objects.link(ob)
    el = math.radians(sun_elev)
    d = (dx * math.cos(el), dy * math.cos(el), math.sin(el))          # towards the sun
    from mathutils import Vector
    ob.rotation_euler = Vector(d).to_track_quat("Z", "Y").to_euler()
    return sky, d
