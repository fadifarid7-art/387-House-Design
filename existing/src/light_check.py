"""Lighting check: Cycles against the lighting sheets' point-by-point numbers.

    python3 light_check.py points [--only 441|390] [--out FILE]        # (system python: needs matplotlib) the sheets' calculation points,
                                                                         # values and fixtures -> lightcheck_points.json
    <bpy python> light_check.py calib [--out DIR]                       # Cycles photometry against inverse square / cosine and total flux
    <bpy python> light_check.py measure [--rooms ...] [--furnished] [--direct] [--samples 512] [--points FILE] [--out FILE]
                                                                         # every calculation point as a 0.3 ft probe at work-plane height, rendered
    <bpy python> light_check.py table [--in FILE]                       # the comparison table (sheet avg / min against Cycles avg / min)
    <bpy python> light_check.py plan --level 441_1 [--res 1600] [--out PNG]   # a top-down false-colour plan at work-plane height

Measure: rooms unfurnished (fixtures and cabinets stay: wall cabinets shade the counters), lit by the designed fixtures only
(blender_scene lighting mode, pano_light), maintained fc (x LLF 0.80). Each probe is an ideal white diffuser seen only by a top-down
orthographic camera; everything else is invisible to that camera but still casts shadows and reflects. Points inside solid things (a
fridge, a chase, equipment, a cabinet, a bed's headboard) are left out; a point just inside a counter top is lifted onto it; points on a
cooktop under an over-the-range microwave are left out. On stairs the probe is set onto the tread by a ray cast down.
"""
import argparse, json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SCR = os.environ.get("LIGHTCHECK_DIR", os.path.join(HERE, "..", "lightcheck"))
F = 0.3048
LVL441 = {"B": 0, "1": 1, "2": 2}


# ================================================================================================ points (system python)
def points_441():
    import b441_ed as ed
    from shapely.geometry import Point
    if not any(ed.DEV.values()): ed.build()
    out = []
    for (fl, nm), res in sorted(ed.LIGHT_RESULTS.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        r = next((r_ for r_ in ed.ROOMS[fl] if r_["name"] == nm), {}); kind = r.get("kind")
        wp = ed.TARGET[kind][2] if kind in ed.TARGET else 2.5
        mp = res.get("minpts")
        pts = [dict(x=round(p[0], 3), y=round(p[1], 3), v=round(float(v), 2), counter=bool(mp is not None and mp.contains(Point(p)))) for p, v in zip(res["pts"], res["v"])]
        if kind == "livkit":                         # the basement's kitchen strip: its counter points at counter height (3.0 ft), not the room's 2.5
            for q in pts:
                if q["counter"]: q["wp"] = 3.0
        out.append(dict(b="441", level=LVL441[str(fl)], fl=str(fl), room=nm, kind=kind, wp=wp, target=list(ed.TARGET.get(kind, (0, 0, 0))[:2]), pts=pts,
                        lights=[[round(x, 3), round(y, 3), l] for x, y, l in res["lights"]]))
    cans = {}
    for fl in ("B", "1", "2"):
        cans[str(LVL441[fl])] = [[round(float(x["p"][0]), 2), round(float(x["p"][1]), 2), x["k"]] for x in ed.DEV[fl] if x["k"] in ("R6", "R4", "R6H", "R6W", "FL")]
    return out, cans


def points_390():
    import b390_eq as q
    import export3d_390 as x3
    from shapely.geometry import Point
    out = []
    for fl in (3, 4, 5, 6):
        for r in q.lit_rooms(fl):
            c = q.calc(fl, r); k = q.kind(r); E, wp, _t = q.TARGET[k]
            well = q.STAIR_WELL.get((fl, r["no"]))
            C = q.counters(fl, r).buffer(.01) if k == "kitchen" else None
            pts = []
            for p, v in zip(c["pts"], c["vals"]):
                u, w = x3.P(*p)
                pts.append(dict(x=round(u, 3), y=round(w, 3), v=round(float(v), 2), counter=bool(C is not None and C.contains(Point(p))),
                                zs=round(float(q.well_z(fl, r["no"], *p)), 3) if well else None))
            lights = []
            for t, x_, y_ in c["items"]:
                u, w = x3.P(x_, y_); lights.append([round(u, 3), round(w, 3), q.FIXT[t][1], t])
            out.append(dict(b="390", level=fl - 3, fl=fl, room=str(r["no"]), name=r["name"], kind=k, wp=wp, target=[E, q.MIN_FC.get(k)], pts=pts, lights=lights,
                            stair=bool(well) or k in ("stair",)))
    return out


def cmd_points(a):
    res = dict(rooms=[], cans={})
    if a.only in (None, "441"):
        r4, cans = points_441(); res["rooms"] += r4; res["cans"]["441"] = cans
    if a.only in (None, "390"):
        res["rooms"] += points_390()
    out = a.out or os.path.join(SCR, "lightcheck_points%s.json" % ("_" + a.only if a.only else ""))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump(res, open(out, "w"), indent=0)
    print("wrote", out, len(res["rooms"]), "rooms,", sum(len(r["pts"]) for r in res["rooms"]), "points")


# ================================================================================================ calibration (bpy)
def _calib_scene(samples):
    import bpy
    import pano_light as pl
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    pl.photometric_settings(sc, samples=samples, denoise=False)
    sc.render.film_transparent = False
    pl.black_world(sc)
    return sc


def _plane(sc, R):
    import bpy
    me = bpy.data.meshes.new("plane"); me.from_pydata([(-R, -R, 0), (R, -R, 0), (R, R, 0), (-R, R, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("plane", me); sc.collection.objects.link(ob)
    m = bpy.data.materials.new("white"); m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = (1, 1, 1, 1); bs.inputs["Roughness"].default_value = 1.0
    try: bs.inputs["Specular IOR Level"].default_value = 0.0
    except Exception: pass
    me.materials.append(m)
    return ob


def _ortho(sc, R, res):
    import bpy
    cam = bpy.data.cameras.new("top"); cam.type = "ORTHO"; cam.ortho_scale = 2 * R; cam.clip_end = 100
    ob = bpy.data.objects.new("top", cam); ob.location = (0, 0, 10); sc.collection.objects.link(ob); sc.camera = ob
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.cycles.filter_width = 0.01
    return ob


def cmd_calib(a):
    import numpy as np
    import bpy
    import pano_light as pl
    out = a.out or SCR; os.makedirs(out, exist_ok=True)
    h, R, res = 2.0, 5.0, 400
    px = 2 * R / res; c = (np.arange(res) + 0.5) * px - R
    X, Y = np.meshgrid(c, -c)                      # rows top first: y down the image
    rr = np.hypot(X, Y); d = np.sqrt(rr ** 2 + h * h)
    report = {}

    def run(name, make, model, flux_model=None):
        sc = _calib_scene(a.samples); _plane(sc, R); _ortho(sc, R, res)
        make(sc)
        t = time.time(); im = pl.render_exr(sc, os.path.join(out, "calib_%s.exr" % name))
        E = pl.luminance(im[..., :3]) * math.pi                      # W/m2 (Y-weighted): the plane is an ideal white diffuser
        M = model
        bins = []
        for r0 in np.arange(0.0, 4.51, 0.5):
            sel = (rr >= max(0, r0 - 0.1)) & (rr < r0 + 0.1)
            bins.append((float(r0), float(E[sel].mean() / M[sel].mean())))
        fl = float(E.sum() / M.sum())
        report[name] = dict(ratio_by_r=bins, flux=fl, seconds=round(time.time() - t, 1))
        print("%-10s flux %.4f   E/model by r: %s" % (name, fl, " ".join("%.1f:%.3f" % b for b in bins)), flush=True)

    def disk(sc): pl._light(sc, "d", "AREA", 1.0, (0, 0, h / F), shape="DISK", size=0.1)
    run("disk", disk, 1.0 / math.pi * h * h / d ** 4)
    def spot(sc): pl._light(sc, "s", "SPOT", 1.0, (0, 0, h / F), spot_size=math.pi, spot_blend=0.0, shadow_soft_size=0.0)
    run("spot180", spot, 1.0 / (4 * math.pi) * h / d ** 3)
    def rect(sc): pl._light(sc, "r", "AREA", 1.0, (0, 0, h / F), shape="RECTANGLE", size=0.5, size_y=0.3)
    run("rect", rect, 1.0 / math.pi * h * h / d ** 4)
    def wl(sc):                                      # the wall-light model: a 180 deg spot sideways; I = 2 lm / 4 pi = lm / 2 pi on its front half
        pl.wall_light(sc, 0, 0, h / F, (1.0, 0.0), pl.LM_PER_W / 2.0)
    run("wallspot", wl, np.where(X > 0.16 * F, 1.0 / (4 * math.pi) * h / np.sqrt((X - 0.16 * F) ** 2 + Y ** 2 + h * h) ** 3, 0.0))

    # integrating sphere: radius 1 m, albedo 0.5, 1 W point light in the middle: E = phi / (4 pi R^2 (1 - rho)) everywhere
    sc = _calib_scene(a.samples)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.0)
    sp = bpy.context.active_object; bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode="OBJECT")
    m = bpy.data.materials.new("half"); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED": nt.nodes.remove(n)
    df = nt.nodes.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
    nt.links.new(df.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); sp.data.materials.append(m)
    pl.hook_materials([m]); pl.set_white(True)
    pt = pl._light(sc, "p", "POINT", 1.0, (0, 0, 0.0), shadow_soft_size=0.0)
    cam = bpy.data.cameras.new("pano"); cam.type = "PANO"
    try: cam.panorama_type = "EQUIRECTANGULAR"
    except Exception: cam.cycles.panorama_type = "EQUIRECTANGULAR"
    co = bpy.data.objects.new("pano", cam); co.location = (0.3, 0.2, 0.1); sc.collection.objects.link(co); sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 256, 128
    t = time.time(); im = pl.render_exr(sc, os.path.join(out, "calib_sphere.exr"))
    E = float((pl.luminance(im[..., :3]) * math.pi).mean()); Em = 1.0 / (4 * math.pi * (1 - 0.5))
    report["sphere"] = dict(E=E, model=Em, ratio=E / Em, seconds=round(time.time() - t, 1))
    print("sphere     E %.5f  model %.5f  ratio %.4f   (12 diffuse bounces: 1 - 0.5^13 = %.4f)" % (E, Em, E / Em, 1 - 0.5 ** 13))
    report["light_rgb_3000K"] = pl.blackbody_rgb(); report["lm_per_W"] = pl.LM_PER_W
    json.dump(report, open(os.path.join(out, "calib.json"), "w"), indent=1)
    print("rgb 3000 K (Y = 1):", ["%.4f" % v for v in pl.blackbody_rgb()])


# ================================================================================================ measure (bpy)
def _ray_down(scene, dg, x, y, z0, z1):
    from mathutils import Vector
    hit, loc, nrm, _i, ob, _m = scene.ray_cast(dg, Vector((x * F, y * F, z0 * F)), Vector((0, 0, -1)), distance=(z0 - z1) * F)
    return (loc.z / F, ob) if hit else (None, None)


def _inside(scene, dg, x, y, z):
    """Is (x, y, z) inside a closed solid? A ray straight up meets a face that looks up (its inside)."""
    from mathutils import Vector
    hit, loc, nrm, _i, ob, _m = scene.ray_cast(dg, Vector((x * F, y * F, z * F)), Vector((0, 0, 1)), distance=12 * F)
    if not hit: return False, None
    nm = ob.name if ob else ""
    return (nrm.z > 0.2 and not nm.startswith(("g_ceil", "g_wall"))), nm


def cmd_measure(a):
    import numpy as np
    import bpy
    import blender_scene as bs
    import pano_light as pl
    P = json.load(open(a.points or os.path.join(SCR, "lightcheck_points.json")))
    rooms = P["rooms"]
    if a.rooms: rooms = [r for r in rooms if any(_rid(r) == k or _rid(r).startswith(k) for k in a.rooms)]
    tour = json.load(open(os.path.join(HERE, "..", "tour", "tour.json")))
    by = {}
    for r in rooms: by.setdefault((r["b"], r["level"]), []).append(r)
    out = a.out or os.path.join(SCR, "lightcheck_measure%s%s.json" % ("_furn" if a.furnished else "", "_direct" if a.direct else ""))
    prev = json.load(open(out)) if os.path.exists(out) else {}
    for (bid, li), rs in sorted(by.items()):
        stack = sorted({li} | {s for r in rs if r.get("stair") for s in _stack_for(tour, bid, li)})
        cans = (P.get("cans", {}).get(bid) or {}).get(str(li))
        t0 = time.time()
        opts = dict(lighting=True, no_furniture=not a.furnished, stack=stack)
        if cans and not a.data_cans: opts["cans_override"] = {li: cans}
        scene, lv, C, B = bs.build_level(bid, li, opts)
        bs.setup_render(scene, 256, a.samples, device="cpu")
        pl.photometric_settings(scene, samples=a.samples, denoise=False, bounces=0 if a.direct else 12)
        if a.direct: scene.cycles.max_bounces = 0
        dg = bpy.context.evaluated_depsgraph_get()
        # probes
        mat = bpy.data.materials.new("probe"); mat.use_nodes = True; nt = mat.node_tree
        for n in list(nt.nodes):
            if n.type == "BSDF_PRINCIPLED": nt.nodes.remove(n)
        df = nt.nodes.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (1, 1, 1, 1)
        nt.links.new(df.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
        fx = lv["fx"]; ranges = [f["box"] for f in fx if f["t"] == "range"]
        otr = any(f.get("otr") or f.get("mw") for f in fx if f["t"] == "range")
        probes = []; V = []; Fc = []
        for r in rs:
            for i, p in enumerate(r["pts"]):
                x, y = p["x"], p["y"]; why = None
                wp = p.get("wp", r["wp"]); z = wp + (p.get("zs") or 0.0)
                if r.get("stair") or wp == 0:
                    zh, ob = _ray_down(scene, dg, x, y, z + 1.0 if r.get("stair") else 4.0, -12.0)
                    if zh is None: why = "no floor"
                    else: z = zh + wp + 0.01
                else:
                    ins, nm = _inside(scene, dg, x, y, z)
                    if ins:
                        zt, ob = _ray_down(scene, dg, x, y, z + 0.45, z - 0.05)
                        top_ok = zt is not None and zt >= z - 0.05 and not _inside(scene, dg, x, y, zt + 0.01)[0]
                        if top_ok and zt - z < 0.4: z = max(z, zt) + 0.01             # on a counter top (at or just over the work plane)
                        else: why = "inside %s" % (nm or "?")
                    if why is None and any(b[0] < x < b[2] and b[1] < y < b[3] for b in ranges): why = "on the cooktop under the microwave"
                probes.append(dict(room=_rid(r), i=i, x=x, y=y, z=round(z, 3), sheet=p["v"], counter=p.get("counter", False), skip=why))
                if why: continue
                s = 0.15
                V += [(x - s, y - s, z), (x + s, y - s, z), (x + s, y + s, z), (x - s, y + s, z)]
                k = len(V) - 4; Fc.append((k, k + 1, k + 2, k + 3))
        me = bpy.data.meshes.new("probes"); me.from_pydata([tuple(c * F for c in v) for v in V], [], Fc); me.materials.append(mat)
        pob = bpy.data.objects.new("probes", me); scene.collection.objects.link(pob)
        for ob in scene.objects:
            if ob is pob or ob.type == "CAMERA": continue
            ob.visible_camera = False
        for prop in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter", "visible_shadow"): setattr(pob, prop, False)
        xs = [p["x"] for p in probes]; ys = [p["y"] for p in probes]
        x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
        ppf = a.ppf; W = int((x1 - x0) * ppf); H = int((y1 - y0) * ppf)
        cam = bpy.data.cameras.new("top"); cam.type = "ORTHO"; cam.ortho_scale = max(x1 - x0, y1 - y0) * F; cam.clip_start = 0.01; cam.clip_end = 200
        co = bpy.data.objects.new("top", cam); co.location = ((x0 + x1) / 2 * F, (y0 + y1) / 2 * F, (max(p["z"] for p in probes) + 40) * F)
        co.rotation_euler = (0, 0, 0); scene.collection.objects.link(co); scene.camera = co
        scene.render.resolution_x, scene.render.resolution_y = W, H; scene.cycles.filter_width = 0.01
        t1 = time.time(); im = pl.render_exr(scene, os.path.join(SCR, "measure_%s_%d.exr" % (bid, li)))
        fcm = pl.to_fc(pl.luminance(im[..., :3]))
        lights = [(ob.matrix_world.translation / F, -ob.matrix_world.col[2].xyz.normalized(), ob.data) for ob in scene.objects if ob.type == "LIGHT"]
        S = max(x1 - x0, y1 - y0)
        for p in probes:
            if p["skip"]: continue
            # camera looks down -z with +y up in the image: image row 0 is the largest y
            u = (p["x"] - ((x0 + x1) / 2 - S / 2)) / S * W if W >= H else None
            sx = W / S; cx = (p["x"] - (x0 + x1) / 2) * (max(W, H) / S) + W / 2; cy = H / 2 - (p["y"] - (y0 + y1) / 2) * (max(W, H) / S)
            rpx = 0.09 * max(W, H) / S
            ii, jj = int(round(cx)), int(round(cy)); k = max(1, int(rpx))
            win = fcm[max(0, jj - k):jj + k + 1, max(0, ii - k):ii + k + 1]
            p["cycles"] = round(float(win.mean()), 2) if win.size else None
            if a.direct: p["model_direct"] = round(_direct(lights, p, scene, dg), 2)
        prev["%s_%d" % (bid, li)] = dict(probes=probes, seconds=round(time.time() - t1, 1), build=round(t1 - t0, 1), samples=a.samples, stack=stack,
                                          cans=("sheet" if "cans_override" in opts else "data"))
        json.dump(prev, open(out, "w"), indent=0)
        print("level %s_%d: %d probes (%d left out), render %.0fs" % (bid, li, len(probes), sum(1 for p in probes if p["skip"]), time.time() - t1), flush=True)
        _table(prev, rooms)


def _direct(lights, p, scene=None, dg=None):
    """The sheets' direct term from the scene's own lights (no shadows): Lambertian disks / squares / panels lm / pi cos(e) cos(i) / d^2,
    the wall spot lm / 2 pi cos(i) / d^2 on its front half; maintained (x LLF)."""
    import numpy as np
    import pano_light as pl
    P = np.array([p["x"], p["y"], p["z"]]); e = 0.0
    for c, n, li in lights:
        v = P - np.array(c[:]); d = float(np.linalg.norm(v)); v /= d; n = np.array(n[:])
        ce = float(v @ n); ci = float(-v[2])                         # emission angle; incidence on the level probe (normal +z)
        if ce <= 0 or ci <= 0: continue
        if scene is not None:                                          # a clear line of sight to the light's centre
            from mathutils import Vector
            o = Vector((p["x"], p["y"], p["z"] + 0.02)) * F; dv = (Vector(c[:]) * F - o)
            hit, loc, *_r = scene.ray_cast(dg, o, dv.normalized(), distance=dv.length - 0.01)
            if hit: continue
        if li.type == "AREA": e += li.energy * pl.LM_PER_W / math.pi * ce * ci / (d * F) ** 2
        elif li.type == "SPOT": e += li.energy * pl.LM_PER_W / (4 * math.pi) * ci / (d * F) ** 2
        elif li.type == "POINT": e += li.energy * pl.LM_PER_W / (4 * math.pi) * ci / (d * F) ** 2
    return e / pl.LUX_PER_FC * pl.LLF


def _stack_for(tour, bid, li):
    st = set()
    for n in tour["nodes"]:
        if n["building"] == bid and n["level"] == li and n.get("stack"): st |= set(n["stack"])
    return st


def _rid(r):
    return "%s %s %s" % (r["b"], r["fl"], r["room"])


def _table(M, rooms=None):
    import numpy as np
    rows = {}
    for lv in M.values():
        for p in lv["probes"]: rows.setdefault(p["room"], []).append(p)
    tg = {_rid(r): r for r in (rooms or [])}
    print("%-26s %4s  %13s  %13s  %13s  %13s  %s" % ("room", "pts", "sheet avg/min", "cycles avg/min", "counters sh.", "counters cyc.", "left out"))
    for k, ps in rows.items():
        ok = [p for p in ps if not p["skip"] and p.get("cycles") is not None]
        if not ok: continue
        sv = np.array([p["sheet"] for p in ok]); cv = np.array([p["cycles"] for p in ok])
        cn = [p for p in ok if p["counter"]]
        cs = ("%5.1f / %5.1f" % (np.mean([p["sheet"] for p in cn]), min(p["sheet"] for p in cn))) if cn else ""
        cc = ("%5.1f / %5.1f" % (np.mean([p["cycles"] for p in cn]), min(p["cycles"] for p in cn))) if cn else ""
        t = tg.get(k, {}).get("target")
        dm = [p for p in ok if p.get("model_direct")]
        if dm:
            rt = np.array([p["cycles"] / p["model_direct"] for p in dm])
            print("   direct: cycles / unshadowed model  median %.3f  p90 %.3f  max %.3f" % (np.median(rt), np.percentile(rt, 90), rt.max()))
        print("%-26s %4d  %5.1f / %5.1f  %5.1f / %5.1f  %13s  %13s  %d %s" % (k, len(ok), sv.mean(), sv.min(), cv.mean(), cv.min(), cs, cc, len(ps) - len(ok), ("target %s" % t) if t else ""))


def cmd_table(a):
    M = json.load(open(a.inp or os.path.join(SCR, "lightcheck_measure.json")))
    rooms = json.load(open(a.points or os.path.join(SCR, "lightcheck_points.json")))["rooms"] if os.path.exists(a.points or os.path.join(SCR, "lightcheck_points.json")) else None
    _table(M, rooms)


# ================================================================================================ plan (bpy)
def cmd_plan(a):
    """Top-down false-colour plan of one level: an ideal white diffuser sheet at work-plane height (2.5 ft; --wp) over the whole floor."""
    import numpy as np
    import bpy
    import blender_scene as bs
    import pano_light as pl
    from PIL import Image
    bid, li = a.level.split("_"); li = int(li)
    scene, lv, C, B = bs.build_level(bid, li, dict(lighting=True, no_furniture=not a.furnished))
    bs.setup_render(scene, 256, a.samples, device="cpu")
    pl.photometric_settings(scene, samples=a.samples, denoise=True)
    x0, y0, x1, y1 = C.floorp.bounds
    mat = bpy.data.materials.new("probe"); mat.use_nodes = True; nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED": nt.nodes.remove(n)
    df = nt.nodes.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(df.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    z = a.wp; me = bpy.data.meshes.new("sheet")
    me.from_pydata([(x0 * F, y0 * F, z * F), (x1 * F, y0 * F, z * F), (x1 * F, y1 * F, z * F), (x0 * F, y1 * F, z * F)], [], [(0, 1, 2, 3)]); me.materials.append(mat)
    sob = bpy.data.objects.new("sheet", me); scene.collection.objects.link(sob)
    for ob in scene.objects:
        if ob is not sob and ob.type != "CAMERA": ob.visible_camera = False
    for prop in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow"): setattr(sob, prop, False)
    S = max(x1 - x0, y1 - y0)
    cam = bpy.data.cameras.new("top"); cam.type = "ORTHO"; cam.ortho_scale = S * F; cam.clip_end = 200
    co = bpy.data.objects.new("top", cam); co.location = ((x0 + x1) / 2 * F, (y0 + y1) / 2 * F, 40 * F); scene.collection.objects.link(co); scene.camera = co
    W = a.res; scene.render.resolution_x = int(W * (x1 - x0) / S); scene.render.resolution_y = int(W * (y1 - y0) / S)
    im = pl.render_exr(scene, os.path.join(SCR, "plan_%s.exr" % a.level))
    fc = pl.smooth(pl.to_fc(pl.luminance(im[..., :3])))
    pic = pl.fc_picture(fc, legend=False)
    lg = pl.legend_image(max(1.0, W / 1600))
    canvas = Image.new("RGB", (pic.width, pic.height + lg.height + 10), (255, 255, 255)); canvas.paste(pic, (0, 0)); canvas.paste(lg, (0, pic.height + 5))
    out = a.out or os.path.join(SCR, "plan_%s.png" % a.level); canvas.save(out); print("wrote", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["points", "calib", "measure", "table", "plan"])
    ap.add_argument("--only"); ap.add_argument("--out"); ap.add_argument("--points"); ap.add_argument("--in", dest="inp")
    ap.add_argument("--rooms", nargs="*"); ap.add_argument("--furnished", action="store_true"); ap.add_argument("--direct", action="store_true")
    ap.add_argument("--data-cans", action="store_true", help="441: use the walk3d data's can positions, not the sheet's current ones")
    ap.add_argument("--samples", type=int, default=512); ap.add_argument("--ppf", type=float, default=40.0, help="pixels per ft of the probe render")
    ap.add_argument("--level"); ap.add_argument("--res", type=int, default=1600); ap.add_argument("--wp", type=float, default=2.5)
    a = ap.parse_args()
    if a.cmd == "calib" and a.samples == 512: a.samples = 256
    {"points": cmd_points, "calib": cmd_calib, "measure": cmd_measure, "table": cmd_table, "plan": cmd_plan}[a.cmd](a)


if __name__ == "__main__":
    main()
