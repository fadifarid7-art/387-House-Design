"""Photometric lighting for the tour's lighting check: the designed fixtures at their schedule lumens, nothing else.

Units. Blender lights are given in watts. Every light here is coloured as a 3000 K blackbody (CIE 1931 fit), in scene-linear Rec.709,
scaled to luminance Y = 1, so 1 Blender W of it is 683 lm and a render's Y (W/m2) times 683 is lux. Checked by light_check.py calib:
    disk area light facing down = a Lambertian emitter, I = P / pi cos(theta)   (the sheets' cos^n model with n = 1)
    spot light (any cone)       = I = P / (4 pi) inside its cone
    rectangle area light        = Lambertian, flux P
Fixture models (lumens from each building's FIXT table, read with ast: the sheet modules need matplotlib, which the bpy venv lacks):
    R6 / R4 / R6H / R6W cans    disk area light just under the trim lip, the lens's size, lm / 683 W
    FL fan / light              0.5 ft square area light under the fan's lens
    WL wall light               180 deg spot out of the wall, 2 x lm / 683 W  (I = lm / 2 pi over the front half space, as the sheets)
    LED mirror                  rectangle area light the mirror's size, facing the room (441: 1,600 lm; 390: MIRROR_STYLE scaled to the vanity)
The lit lenses (material 'can', the mirrors' 'mirrorled' border) glow for the camera only and add no light: the lights above carry it.

Two pictures per viewpoint (render_panos.py --lighting):
    night   the scene as built, lit only by the designed fixtures, black sky, fixed exposure (rooms can be compared)
    fc      'white for the camera': every surface the camera sees is shaded as an ideal white diffuser (light still bounces off the real
            materials), so the pixel is irradiance / pi; shown as maintained foot-candles (x LLF 0.80, as the sheets) in false-colour bands.
"""
import ast, json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
F = 0.3048
LM_PER_W = 683.0                 # lm per W of light whose luminance-weighted power is 1 W (Y = 1)
LUX_PER_FC = 10.764
LLF = 0.80                       # light loss factor of the sheets (LED depreciation x dirt): the pictures show maintained light
CCT = 3000.0
BANDS = [0, 5, 10, 15, 20, 30, 50]                  # fc: band i is BANDS[i] .. BANDS[i + 1]; the last is 50+
BAND_RGB = [(40, 40, 120), (40, 90, 200), (40, 170, 200), (60, 175, 75), (225, 210, 50), (240, 140, 40), (215, 45, 45)]
NIGHT_EXPOSURE = 3.0             # stops, for the night picture (photometric lights; the photo mode's lights are about 22x brighter)
DEFAULT_LM = {"R6": 900, "R4": 650, "R6H": 1800, "R6W": 900, "FL": 900, "WL": 1800}


# ---------------------------------------------------------------------------------------------- colour
def _cmf(lam):
    """CIE 1931 2-degree colour matching functions, multi-lobe Gaussian fit (Wyman, Sloan and Shirley 2013). lam in nm."""
    def g(x, mu, s1, s2):
        s = np.where(x < mu, s1, s2); return np.exp(-0.5 * ((x - mu) / s) ** 2)
    x = 1.056 * g(lam, 599.8, 37.9, 31.0) + 0.362 * g(lam, 442.0, 16.0, 26.7) - 0.065 * g(lam, 501.1, 20.4, 26.2)
    y = 0.821 * g(lam, 568.8, 46.9, 40.5) + 0.286 * g(lam, 530.9, 16.3, 31.1)
    z = 1.217 * g(lam, 437.0, 11.8, 36.0) + 0.681 * g(lam, 459.0, 26.0, 13.8)
    return x, y, z


def blackbody_rgb(T=CCT):
    """A blackbody's colour in linear Rec.709 with luminance Y = 1."""
    lam = np.arange(360.0, 831.0, 1.0); l = lam * 1e-9
    B = 1.0 / (l ** 5 * (np.exp(1.4387769e-2 / (l * T)) - 1.0))
    X, Y, Z = (np.sum(B * c) for c in _cmf(lam))
    M = np.array([[3.2404542, -1.5371385, -0.4985314], [-0.9692660, 1.8760108, 0.0415560], [0.0556434, -0.2040259, 1.0572252]])
    rgb = M @ np.array([X, Y, Z]) / Y
    return tuple(float(v) for v in np.clip(rgb, 0, None))


def luminance(a):
    """Y of linear Rec.709 RGB (last axis)."""
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def to_fc(Y, maintained=True):
    """Pixel Y of the 'white for the camera' render (= irradiance / pi, W/m2) -> foot-candles (maintained: x LLF)."""
    return Y * math.pi * LM_PER_W / LUX_PER_FC * (LLF if maintained else 1.0)


# ---------------------------------------------------------------------------------------------- fixture tables
def _assign(path, name):
    src = open(path).read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def fixtures(bid):
    """{kind: lumens} of a building's lighting schedule (441: b441_ed.FIXT; 390: b390_eq.FIXT), plus 'MIRROR' data."""
    bid = str(bid)
    if bid == "441":
        T = _assign(os.path.join(HERE, "b441_ed.py"), "FIXT") or {}; mir = _assign(os.path.join(HERE, "b441_ed.py"), "MIRROR") or (1600, 0.5)
        out = {k: v[1] for k, v in T.items()}; out["_mirror"] = ("fixed", mir[0])
    else:
        T = _assign(os.path.join(HERE, "b390_eq.py"), "FIXT") or {}; st = _assign(os.path.join(HERE, "b390_eq.py"), "MIRROR_STYLE") or (60, 28, 2200)
        out = {k: v[1] for k, v in T.items()}; out["_mirror"] = ("style",) + tuple(st)
    for k, v in DEFAULT_LM.items(): out.setdefault(k, v)
    return out


def mirror_lm(bid, vanity_w_ft):
    """An LED mirror's lumens: 441 a fixed 1,600 lm; 390 the owner's style (60 x 28 in., 2,200 lm) scaled to the vanity width (b390_eq.mirror_lm)."""
    m = fixtures(bid)["_mirror"]
    if m[0] == "fixed": return float(m[1])
    W0, H0, L0 = m[1:]; w = round(vanity_w_ft * 12)
    return L0 * (w + 32) / (W0 + H0)


# ---------------------------------------------------------------------------------------------- lights
def _light(scene, name, kind, energy, loc, direction=(0, 0, -1), **kw):
    import bpy
    from mathutils import Vector
    li = bpy.data.lights.new(name, kind); li.energy = energy; li.color = blackbody_rgb()
    for k, v in kw.items(): setattr(li, k, v)
    try: li.use_soft_falloff = False                     # point / spot: true inverse square right up to the source
    except Exception: pass
    ob = bpy.data.objects.new(name, li); ob.location = Vector(loc) * F
    ob.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = False
    scene.collection.objects.link(ob)
    return ob


def can_light(scene, x, y, z, lm, k=1.0, exposed=False):
    """A recessed can (z = ceiling) or the basement's surface disc: a down-facing disk the lens's size just under the trim."""
    zl = z - (0.082 if exposed else 0.035)
    r = (0.26 if exposed else 0.2) * k
    return _light(scene, "pl_can", "AREA", lm / LM_PER_W, (x, y, zl), shape="DISK", size=2 * r * F)


def fan_light(scene, x, y, z, lm):
    """Bath fan / light: a 0.5 ft square under the fan's flat lens (pano_devices FAN)."""
    return _light(scene, "pl_fan", "AREA", lm / LM_PER_W, (x, y, z - 0.05), shape="SQUARE", size=0.5 * F)


def wall_light(scene, x, y, z, n, lm):
    """LED wall light: a 180 deg spot out of the wall just in front of the lens; I = lm / 2 pi over the front half space."""
    return _light(scene, "pl_wall", "SPOT", 2 * lm / LM_PER_W, (x + n[0] * 0.16, y + n[1] * 0.16, z), direction=(n[0], n[1], 0.0),
                  spot_size=math.pi, spot_blend=0.0, shadow_soft_size=0.04 * F)


def mirror_light(scene, c, n, w, h, lm, up=(0, 0, 1)):
    """LED mirror: a rectangle the mirror's size on its face, facing the room (n), w along the wall, h up."""
    import bpy
    from mathutils import Vector, Matrix
    zax = -Vector(n).normalized(); yax = Vector(up).normalized(); xax = yax.cross(zax)
    li = bpy.data.lights.new("pl_mirror", "AREA"); li.shape = "RECTANGLE"; li.size = w * F; li.size_y = h * F
    li.energy = lm / LM_PER_W; li.color = blackbody_rgb()
    ob = bpy.data.objects.new("pl_mirror", li)
    ob.matrix_world = Matrix.Translation(Vector(c) * F) @ Matrix((xax, yax, zax)).transposed().to_4x4()
    ob.visible_camera = False
    scene.collection.objects.link(ob)
    return ob


def black_world(scene):
    import bpy
    w = bpy.data.worlds.new("black"); w.use_nodes = True; scene.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0, 0, 0, 1); bg.inputs[1].default_value = 0.0
    return w


# ---------------------------------------------------------------------------------------------- materials
CAMERA_GLOW = ("can", "mirrorled")              # lit lenses: seen by the camera, add no light
OFF_GLOW = ("undercab", "lamp", "bulb")          # not on the electrical plans: dark


def hook_materials(materials=None):
    """Rewire every material for the lighting check. Each gets an 'lc_white' value node: 1 = the camera sees an ideal white diffuser
    (the fc picture), 0 = the material itself (the night picture). Light paths other than the camera's always see the real material."""
    import bpy
    for m in (materials or bpy.data.materials):
        if not m.use_nodes or m.get("lc_hooked"): continue
        nt = m.node_tree; out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or \
            next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None or not out.inputs["Surface"].links: continue
        src = out.inputs["Surface"].links[0].from_socket
        lp = nt.nodes.new("ShaderNodeLightPath")
        base = m.name.split(".")[0]
        for n in nt.nodes:
            if n.type != "BSDF_PRINCIPLED": continue
            es = n.inputs.get("Emission Strength")
            if es is None: continue
            if base in OFF_GLOW:
                for l in list(es.links): nt.links.remove(l)
                es.default_value = 0.0
            elif base in CAMERA_GLOW:
                mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[0].default_value = es.default_value
                if es.links: nt.links.new(es.links[0].from_socket, mul.inputs[0])
                nt.links.new(lp.outputs["Is Camera Ray"], mul.inputs[1]); nt.links.new(mul.outputs[0], es)
        val = nt.nodes.new("ShaderNodeValue"); val.name = "lc_white"; val.outputs[0].default_value = 0.0
        fac = nt.nodes.new("ShaderNodeMath"); fac.operation = "MULTIPLY"
        nt.links.new(lp.outputs["Is Camera Ray"], fac.inputs[0]); nt.links.new(val.outputs[0], fac.inputs[1])
        wd = nt.nodes.new("ShaderNodeBsdfDiffuse"); wd.inputs["Color"].default_value = (1, 1, 1, 1); wd.inputs["Roughness"].default_value = 0.0
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fac.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(wd.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        if out.inputs.get("Displacement") is not None and out.inputs["Displacement"].links: pass
        m["lc_hooked"] = 1


def set_white(on):
    import bpy
    for m in bpy.data.materials:
        if m.use_nodes and "lc_white" in m.node_tree.nodes: m.node_tree.nodes["lc_white"].outputs[0].default_value = 1.0 if on else 0.0


# ---------------------------------------------------------------------------------------------- render settings
def photometric_settings(scene, samples=64, denoise=True, bounces=12):
    """Unclamped, fixed sample count, 12 diffuse bounces (light inside a room: 0.8 ^ 12 of it left), linear output."""
    cy = scene.cycles
    cy.samples = samples; cy.use_adaptive_sampling = False
    cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 0.0
    cy.max_bounces = max(bounces + 4, 16); cy.diffuse_bounces = bounces; cy.glossy_bounces = 4; cy.transmission_bounces = 6; cy.transparent_max_bounces = 10
    cy.use_denoising = denoise
    cy.caustics_reflective = False; cy.caustics_refractive = False
    vs = scene.view_settings; vs.view_transform = "Standard"; vs.look = "None"; vs.exposure = 0.0; vs.gamma = 1.0
    try: vs.use_white_balance = False
    except Exception: pass


def night_settings(scene, samples=16):
    """The night picture: the tour's AgX look and white balance (3000 K lights read warm, as they would to the eye at night), fixed exposure."""
    cy = scene.cycles
    cy.samples = samples; cy.use_adaptive_sampling = False
    cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 0.0
    cy.max_bounces = 16; cy.diffuse_bounces = 12; cy.use_denoising = True
    vs = scene.view_settings; vs.view_transform = "AgX"
    try: vs.look = "AgX - Medium High Contrast"
    except Exception: pass
    vs.exposure = NIGHT_EXPOSURE
    try: vs.use_white_balance = True; vs.white_balance_temperature = 4200; vs.white_balance_tint = 0
    except Exception: pass


def render_exr(scene, path):
    """Render the scene to a float EXR (scene linear) and return it as an (H, W, 4) array, top row first."""
    import bpy
    s = scene.render.image_settings; keep = (s.file_format, s.color_mode, s.color_depth, scene.render.filepath)
    s.file_format = "OPEN_EXR"; s.color_mode = "RGBA"; s.color_depth = "32"
    try: s.exr_codec = "ZIP"
    except Exception: pass
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    s.file_format, s.color_mode, s.color_depth, scene.render.filepath = keep[0], keep[1], keep[2], keep[3]
    return read_exr(path)


def read_exr(path):
    import bpy
    im = bpy.data.images.load(path, check_existing=False)
    try:
        im.colorspace_settings.name = "Non-Color"
    except Exception: pass
    W, H = im.size; a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(H, W, 4)[::-1].copy()


# ---------------------------------------------------------------------------------------------- the fc picture
def smooth(fc, it=3, sig=0.18):
    """Edge-keeping smoother (a small bilateral filter in log space): takes out the last render noise, keeps the steps at edges and shadows."""
    L = np.log(np.maximum(fc, 0.05))
    for _ in range(it):
        acc = np.zeros_like(L); wsum = np.zeros_like(L)
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                S = np.roll(np.roll(L, dy, 0), dx, 1)
                w = math.exp(-(dx * dx + dy * dy) / 4.5) * np.exp(-((S - L) / sig) ** 2)
                acc += w * S; wsum += w
        L = acc / wsum
    return np.exp(L) * (fc > 0.025)


def band_of(fc):
    return np.clip(np.searchsorted(np.array(BANDS[1:], float), fc, side="right"), 0, len(BANDS) - 1)


def _font(size):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial.ttf"):
        try: return ImageFont.truetype(p, size)
        except Exception: pass
    try: return ImageFont.load_default(size)
    except Exception: return ImageFont.load_default()


def legend_image(scale=1.0):
    from PIL import Image, ImageDraw
    s = scale; sw, sh, pad = int(54 * s), int(22 * s), int(8 * s)
    f = _font(int(15 * s)); ft = _font(int(13 * s))
    labels = ["%d-%d" % (BANDS[i], BANDS[i + 1]) for i in range(len(BANDS) - 1)] + ["%d+" % BANDS[-1]]
    W = pad * 2 + sw * len(labels); H = pad * 3 + sh + int(36 * s)
    im = Image.new("RGB", (W, H), (250, 250, 248)); d = ImageDraw.Draw(im)
    d.text((pad, pad - 2), "Foot-candles, maintained (x0.80)", fill=(20, 20, 20), font=ft)
    y0 = pad + int(20 * s)
    for i, lab in enumerate(labels):
        x0 = pad + i * sw
        d.rectangle([x0, y0, x0 + sw - 2, y0 + sh], fill=BAND_RGB[i])
        tw = d.textlength(lab, font=f); d.text((x0 + (sw - tw) / 2, y0 + sh + 2), lab, fill=(20, 20, 20), font=f)
    d.rectangle([0, 0, W - 1, H - 1], outline=(60, 60, 60), width=max(1, int(s)))
    return im


def fc_picture(fc, shade=None, legend=True):
    """False-colour bands (0 / 5 / 10 / 15 / 20 / 30 / 50+ fc) with dark lines at the band edges; 'shade' (the night picture's
    brightness, 0..1) keeps the room's forms readable. The legend is burned in four times, 45 deg up, at the four headings."""
    from PIL import Image
    H, W = fc.shape
    b = band_of(fc); col = np.array(BAND_RGB, np.float32)[b]
    if shade is not None: col *= (0.62 + 0.38 * np.clip(shade, 0, 1))[..., None]
    edge = (b != np.roll(b, 1, 0)) | (b != np.roll(b, 1, 1))
    col[edge] *= 0.35
    col[fc <= 0.025] = (18, 18, 18)
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
    if legend:
        lg = legend_image(max(1.0, W / 2048.0))
        lw = int(0.13 * W); lh = int(lw / 1.414 * lg.height / lg.width)        # about 33 deg of heading; equirect at 45 deg up: stretched 1/cos 45 across
        lg = lg.resize((max(lw, 8), max(lh, 8)), Image.LANCZOS)
        v = int(H * 0.25)                                       # 45 deg up
        for u in (0.0, 0.25, 0.5, 0.75):
            x = int(u * W - lg.width / 2) % W
            if x + lg.width <= W: im.paste(lg, (x, v - lg.height // 2))
            else:
                a = W - x; im.paste(lg.crop((0, 0, a, lg.height)), (x, v - lg.height // 2)); im.paste(lg.crop((a, 0, lg.width, lg.height)), (0, v - lg.height // 2))
    return im


def legend_json():
    return dict(bands=BANDS, colors=["#%02x%02x%02x" % c for c in BAND_RGB], llf=LLF, units="fc",
                note="Maintained foot-candles (x LLF 0.80, as the lighting sheets), from the designed fixtures only at their schedule lumens; "
                     "walls show light on the wall, floors on the floor.")
