"""Render the panorama tour with Blender Cycles (GPU when there is one, else CPU): one equirectangular image per viewpoint in tour/tour.json.

    python tour_nodes.py                       # (re)pick the viewpoints -> ../tour/tour.json
    python render_panos.py                     # every level, in the order listed in tour.json; finished images are skipped
    python render_panos.py --level 441_1       # one level (building_levelindex)
    python render_panos.py --only 441_1_02     # single viewpoints
    options: --res 4096 --samples 10 --noise 0.06 --force --out DIR --device auto|gpu|cpu   (auto: Metal on an Apple-silicon Mac, else NVIDIA/AMD/Intel, else CPU)
             --depth-res 2048 (depth / normal maps' width) --no-depth (photo only)
    python render_panos.py --lighting --samples 64   # the lighting check pictures instead of the photos (pano_light): designed fixtures only

Each level is built once (blender_scene.build_level) and all of its viewpoints are rendered from that scene.
Output: ../tour/img/<id>.jpg (quality 85) and <id>_s.jpg (512 x 256 preview), and the depth / normal maps <id>_depth.png (16-bit) and
<id>_normal.png (see ../tour/DEPTH_MAPS.md). With --lighting: <id>_night.jpg, <id>_fc.jpg, their _s previews and img/lighting.json (never <id>.jpg).
Without --force a viewpoint is redone when any of its expected files is missing (only the missing part: maps alone are cheap).
"""
import argparse, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOUR = os.path.join(HERE, "..", "tour")


def wrap_seam(im, n=None):
    """Blend the equirect's left and right edges (heading 180): the denoiser does not wrap, so they can differ by a few grey levels and show as a vertical crease behind the start view. Steps over 24 levels are real edges and stay."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im).astype(np.float32)
    H, W, _ = a.shape
    n = n or max(8, W // 128)
    d = a[:, -1] - a[:, 0]
    k = max(3, H // 256) | 1
    d = np.stack([np.convolve(np.pad(d[:, c], k // 2, mode="edge"), np.ones(k) / k, mode="valid") for c in range(3)], 1)
    d = np.where(np.abs(d).max(1, keepdims=True) < 24, d, 0.0)
    w = (1 - np.arange(n) / n)[None, :, None]
    a[:, :n] += 0.5 * d[:, None, :] * w
    a[:, -n:] -= 0.5 * d[:, None, :] * w[:, ::-1]
    return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))


def render_level(key, args):
    import numpy as np
    from PIL import Image
    import blender_scene as bs
    tour = json.load(open(os.path.join(TOUR, "tour.json")))
    bid, li = key.split("_"); li = int(li)
    nodes = [n for n in tour["nodes"] if n["building"] == bid and n["level"] == li]
    if args.only: nodes = [n for n in nodes if n["id"] in args.only]
    out = args.out or os.path.join(TOUR, "img")
    os.makedirs(out, exist_ok=True)
    todo = [n for n in nodes if args.force or missing(n["id"], out, args)]
    if not todo:
        print("level", key, "nothing to do"); return
    groups = {}                           # viewpoints on or near a stair list the levels their scene builds ('stack', tour_nodes.stair_route)
    for n in todo: groups.setdefault(tuple(n.get("stack") or ()), []).append(n)
    for stack, todo in sorted(groups.items()):
        render_group(bid, li, key, stack, todo, out, args, bs, np, Image)


def expected(i, args):
    if args.lighting: return [i + "_night.jpg", i + "_night_s.jpg", i + "_fc.jpg", i + "_fc_s.jpg"]
    return [i + ".jpg", i + "_s.jpg"] + ([] if args.no_depth else [i + "_depth.png", i + "_normal.png"])


def missing(i, out, args):
    return [f for f in expected(i, args) if not os.path.exists(os.path.join(out, f))]


def save_jpg(im, path, maxkb, q=86):
    while True:
        im.save(path, quality=q, optimize=True, progressive=True)
        if os.path.getsize(path) < maxkb * 1024 or q <= 70: return q
        q -= 3


def render_group(bid, li, key, stack, todo, out, args, bs, np, Image):
    t0 = time.time()
    scene, lv, C, B = bs.build_level(bid, li, {"stack": list(stack), "lighting": args.lighting})
    cam = bs.setup_render(scene, args.res, args.samples, noise=args.noise, device=args.device)
    print("level", key, lv["label"], ("with levels %s" % (list(stack),)) if stack else "", "built in %.1fs," % (time.time() - t0), len(todo), "viewpoints", flush=True)
    if args.lighting:
        return render_lighting(scene, cam, todo, out, args, bs, np, Image)
    for n in todo:
        t = time.time()
        if not args.force and not missing(n["id"], out, args): continue
        if not args.force and not [f for f in missing(n["id"], out, args) if f.endswith(".jpg")]:      # only the maps are missing
            bs.render_maps(scene, cam, n["pos"][:2], n["pos"][2], os.path.join(out, n["id"] + "_depth.png"), os.path.join(out, n["id"] + "_normal.png"), args.depth_res)
            print("  %s %-22s maps only %5.0fs" % (n["id"], n["name"], time.time() - t), flush=True)
            continue
        png = os.path.join(out, n["id"] + ".png")
        bs.render_at(scene, cam, n["pos"][:2], png, n["pos"][2])
        im = wrap_seam(Image.open(png).convert("RGB"))
        q = 86
        while True:
            jp = os.path.join(out, n["id"] + ".jpg")
            im.save(jp, quality=q, optimize=True, progressive=True)
            if os.path.getsize(jp) < args.maxkb * 1024 or q <= 70: break
            q -= 3
        im.resize((512, 256), Image.LANCZOS).save(os.path.join(out, n["id"] + "_s.jpg"), quality=72, optimize=True)
        os.remove(png)
        a = np.asarray(im.resize((256, 128))).astype(float)
        tm = time.time()
        if not args.no_depth:
            bs.render_maps(scene, cam, n["pos"][:2], n["pos"][2], os.path.join(out, n["id"] + "_depth.png"), os.path.join(out, n["id"] + "_normal.png"), args.depth_res)
        print("  %s %-22s %5.0fs  %4d KB q%d  mean %.0f p95 %.0f%s" % (n["id"], n["name"], tm - t, os.path.getsize(jp) // 1024, q, a.mean(), np.percentile(a, 95),
                                                                     "" if args.no_depth else "  maps %.0fs" % (time.time() - tm)), flush=True)


def render_lighting(scene, cam, todo, out, args, bs, np, Image):
    """The lighting check's two pictures per viewpoint (pano_light): night (designed fixtures only, fixed exposure) and fc (maintained
    foot-candles in false-colour bands); their ids go into img/lighting.json, which tour.html reads to offer the Night / Light levels views."""
    import pano_light as pl
    lj = os.path.join(out, "lighting.json")
    for n in todo:
        t = time.time(); i = n["id"]
        cam.location = (n["pos"][0] * bs.F, n["pos"][1] * bs.F, n["pos"][2] * bs.F)
        pl.set_white(False); pl.night_settings(scene, args.samples)
        png = os.path.join(out, i + "_night.png")
        bs.render_at(scene, cam, n["pos"][:2], png, n["pos"][2])
        night = wrap_seam(Image.open(png).convert("RGB")); os.remove(png)
        qn = save_jpg(night, os.path.join(out, i + "_night.jpg"), args.maxkb)
        night.resize((512, 256), Image.LANCZOS).save(os.path.join(out, i + "_night_s.jpg"), quality=72, optimize=True)
        pl.set_white(True); pl.photometric_settings(scene, samples=args.samples, denoise=True)
        ex = os.path.join(out, i + "_fc.exr")
        a = pl.render_exr(scene, ex); os.remove(ex); pl.set_white(False)
        fc = pl.smooth(pl.to_fc(pl.luminance(a[..., :3])))
        shade = np.asarray(night.convert("L"), np.float32) / 255.0
        if shade.shape != fc.shape: shade = np.asarray(night.convert("L").resize((fc.shape[1], fc.shape[0])), np.float32) / 255.0
        pic = pl.fc_picture(fc, shade=shade)
        save_jpg(pic, os.path.join(out, i + "_fc.jpg"), args.maxkb)
        pic.resize((512, 256), Image.LANCZOS).save(os.path.join(out, i + "_fc_s.jpg"), quality=72, optimize=True)
        H = fc.shape[0]; low = fc[H // 2 + H // 8:, :]                       # below the horizon (more than 22 deg down): floors and work surfaces
        st = dict(floor_median=round(float(np.median(low[low > 0.025])) if (low > 0.025).any() else 0.0, 1))
        J = json.load(open(lj)) if os.path.exists(lj) else {}
        J["legend"] = pl.legend_json(); J.setdefault("nodes", {})[i] = dict(night="img/%s_night.jpg" % i, fc="img/%s_fc.jpg" % i, **st)
        tmp = lj + ".tmp"; json.dump(J, open(tmp, "w"), indent=1); os.replace(tmp, lj)
        print("  %s %-22s %5.0fs  night q%d  fc median below the horizon %.1f" % (i, n["name"], time.time() - t, qn, st["floor_median"]), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level"); ap.add_argument("--only", nargs="*"); ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--samples", type=int, default=10); ap.add_argument("--noise", type=float, default=0.06)
    ap.add_argument("--force", action="store_true"); ap.add_argument("--out"); ap.add_argument("--maxkb", type=int, default=900)
    ap.add_argument("--device", default="auto", choices=["auto", "gpu", "cpu"])
    ap.add_argument("--lighting", action="store_true", help="the lighting check's night and fc pictures (pano_light) instead of the photos")
    ap.add_argument("--depth-res", type=int, default=2048); ap.add_argument("--no-depth", action="store_true")
    args = ap.parse_args()
    if args.level:
        render_level(args.level, args); return
    tour = json.load(open(os.path.join(TOUR, "tour.json")))
    keys = tour["order"]
    if args.only: keys = [k for k in keys if any(o.startswith(k + "_") for o in args.only)]
    for k in keys:        # one process per level keeps memory flat and a crash local
        cmd = [sys.executable, os.path.abspath(__file__), "--level", k, "--res", str(args.res), "--samples", str(args.samples), "--noise", str(args.noise), "--maxkb", str(args.maxkb), "--device", args.device]
        if args.force: cmd.append("--force")
        if args.lighting: cmd.append("--lighting")
        if args.no_depth: cmd.append("--no-depth")
        cmd += ["--depth-res", str(args.depth_res)]
        if args.out: cmd += ["--out", args.out]
        if args.only: cmd += ["--only"] + args.only
        subprocess.call(cmd, cwd=HERE)
    print("done")


if __name__ == "__main__":
    main()
