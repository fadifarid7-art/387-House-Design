"""Render the panorama tour with Blender Cycles (GPU when there is one, else CPU): one equirectangular image per viewpoint in tour/tour.json.

    python tour_nodes.py                       # (re)pick the viewpoints -> ../tour/tour.json
    python render_panos.py                     # every level, in the order listed in tour.json; finished images are skipped
    python render_panos.py --level 441_1       # one level (building_levelindex)
    python render_panos.py --only 441_1_02     # single viewpoints
    options: --res 4096 --samples 10 --noise 0.06 --force --out DIR --device auto|gpu|cpu   (auto: Metal on an Apple-silicon Mac, else NVIDIA/AMD/Intel, else CPU)

Each level is built once (blender_scene.build_level) and all of its viewpoints are rendered from that scene.
Output: ../tour/img/<id>.jpg (quality 85) and <id>_s.jpg (512 x 256 preview).
"""
import argparse, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOUR = os.path.join(HERE, "..", "tour")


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
    todo = [n for n in nodes if args.force or not os.path.exists(os.path.join(out, n["id"] + ".jpg"))]
    if not todo:
        print("level", key, "nothing to do"); return
    t0 = time.time()
    scene, lv, C, B = bs.build_level(bid, li, {})
    cam = bs.setup_render(scene, args.res, args.samples, noise=args.noise, device=args.device)
    print("level", key, lv["label"], "built in %.1fs," % (time.time() - t0), len(todo), "viewpoints", flush=True)
    for n in todo:
        t = time.time()
        png = os.path.join(out, n["id"] + ".png")
        bs.render_at(scene, cam, n["pos"][:2], png, n["pos"][2])
        im = Image.open(png).convert("RGB")
        q = 86
        while True:
            jp = os.path.join(out, n["id"] + ".jpg")
            im.save(jp, quality=q, optimize=True, progressive=True)
            if os.path.getsize(jp) < args.maxkb * 1024 or q <= 70: break
            q -= 3
        im.resize((512, 256), Image.LANCZOS).save(os.path.join(out, n["id"] + "_s.jpg"), quality=72, optimize=True)
        os.remove(png)
        a = np.asarray(im.resize((256, 128))).astype(float)
        print("  %s %-22s %5.0fs  %4d KB q%d  mean %.0f p95 %.0f" % (n["id"], n["name"], time.time() - t, os.path.getsize(jp) // 1024, q, a.mean(), np.percentile(a, 95)), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level"); ap.add_argument("--only", nargs="*"); ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--samples", type=int, default=10); ap.add_argument("--noise", type=float, default=0.06)
    ap.add_argument("--force", action="store_true"); ap.add_argument("--out"); ap.add_argument("--maxkb", type=int, default=900)
    ap.add_argument("--device", default="auto", choices=["auto", "gpu", "cpu"])
    args = ap.parse_args()
    if args.level:
        render_level(args.level, args); return
    tour = json.load(open(os.path.join(TOUR, "tour.json")))
    keys = tour["order"]
    if args.only: keys = [k for k in keys if any(o.startswith(k + "_") for o in args.only)]
    for k in keys:        # one process per level keeps memory flat and a crash local
        cmd = [sys.executable, os.path.abspath(__file__), "--level", k, "--res", str(args.res), "--samples", str(args.samples), "--noise", str(args.noise), "--maxkb", str(args.maxkb), "--device", args.device]
        if args.force: cmd.append("--force")
        if args.out: cmd += ["--out", args.out]
        if args.only: cmd += ["--only"] + args.only
        subprocess.call(cmd, cwd=HERE)
    print("done")


if __name__ == "__main__":
    main()
