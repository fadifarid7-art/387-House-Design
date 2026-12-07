"""Download the CC0 scanned PBR textures used by the panorama tour (Poly Haven and ambientCG) into ../tour/assets/tex/<name>/.

    python fetch_assets.py            # fetch whatever is missing (2K JPG: diff.jpg, rough.jpg, disp.jpg)

The files are not committed (see .gitignore); pano_mats.py falls back to its procedural materials when one is missing.
Needs network access to api.polyhaven.com, dl.polyhaven.org, ambientcg.com and acg-download.struffelproductions.com.
"""
import io, json, os, sys, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "tour", "assets", "tex")

# name -> (source, id)
MANIFEST = {
    "oak": ("polyhaven", "oak_veneer_01"),          # 1.83 m sheet, fine straight grain: floor planks
    "plaster": ("polyhaven", "white_plaster_02"),   # 1.0 m, smooth flat white plaster: walls and ceilings
    "marble": ("ambientcg", "Marble019"),           # white marble with fine grey veining: counters
    "fabric": ("ambientcg", "Fabric036"),           # clean smooth woven upholstery: sofas, chairs, bedding
    "wool": ("ambientcg", "Fabric019"),             # white wool weave: duvet, throws, curtains
    "rugpile": ("ambientcg", "Carpet016"),          # beige wool carpet: rugs
    "steel": ("ambientcg", "Metal009"),             # brushed steel: appliances, hoods, sinks
    "leather": ("ambientcg", "Leather028"),         # brown leather: seats
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tour-asset-fetch"})
    return urllib.request.urlopen(req, timeout=120).read()


def polyhaven(aid, dst):
    files = json.loads(get("https://api.polyhaven.com/files/" + aid))
    for key, name in (("Diffuse", "diff"), ("Rough", "rough"), ("Displacement", "disp")):
        open(os.path.join(dst, name + ".jpg"), "wb").write(get(files[key]["2k"]["jpg"]["url"]))


def ambientcg(aid, dst):
    z = zipfile.ZipFile(io.BytesIO(get("https://ambientcg.com/get?file=%s_2K-JPG.zip" % aid)))
    for suffix, name in (("_Color.jpg", "diff"), ("_Roughness.jpg", "rough"), ("_Displacement.jpg", "disp")):
        src = [n for n in z.namelist() if n.endswith(suffix)][0]
        open(os.path.join(dst, name + ".jpg"), "wb").write(z.read(src))


def check():
    """Print whether every texture set is on disk; exit 1 if any is missing."""
    bad = 0
    for name in MANIFEST:
        ok = all(os.path.exists(os.path.join(OUT, name, k + ".jpg")) for k in ("diff", "rough", "disp"))
        print("%-10s %s" % (name, "ok" if ok else "MISSING (the renderer will fall back to a generated material)")); bad += not ok
    return 1 if bad else 0


def main():
    if "--check" in sys.argv[1:]: sys.exit(check())
    for name, (src, aid) in MANIFEST.items():
        dst = os.path.join(OUT, name)
        if all(os.path.exists(os.path.join(dst, f + ".jpg")) for f in ("diff", "rough", "disp")):
            continue
        os.makedirs(dst, exist_ok=True)
        print("fetch", name, src, aid, flush=True)
        (polyhaven if src == "polyhaven" else ambientcg)(aid, dst)
    print("assets ready in", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
