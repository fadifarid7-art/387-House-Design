"""390 Forest Ave / 441 Baird St: the lot lines (sheet G-002), from the county GIS parcels and building outlines in the repository's data/
folder, with the county tax map excerpt and the owner's aerial photo of the deck. North up. Writes drawings/390-Forest_Lot-Lines.pdf.

The parcel lines are the county's GIS lines, not a survey: they can be a few feet off. Building outlines are roof edges traced from aerial
photos."""
import json
import math
import os
import sys

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, Polygon as MPoly
from PIL import Image
from shapely.geometry import Polygon, box
from shapely.ops import nearest_points

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build390 as b  # noqa: E402
import b390_site as st  # noqa: E402
from common import INK, GREY, table  # noqa: E402

RED = "#b3261e"


def ftin(v):
    t = round(abs(v) * 12); f, i = divmod(t, 12)
    return f"{f}'-{i}\""


def lot():
    P = json.load(open(os.path.join(st.ROOT, "parcels_wgs84.json")))
    B = json.load(open(os.path.join(st.ROOT, "building_footprints_wgs84.json")))
    pars = {f["attributes"]["Parcel"]: (Polygon(st._loc(f["geometry"]["rings"][0])), f["attributes"]) for f in P["features"]}
    p83 = pars["0083"][0]
    bs = [Polygon(st._loc(f["geometry"]["rings"][0])) for f in B["features"]]
    two = sorted([g for g in bs if g.intersection(p83).area / g.area > .9], key=lambda g: -g.centroid.y)
    return pars, p83, two, [g for g in bs if g not in two]


def sheet(pdf):
    pars, p83, (b390, b441), others = lot()
    c = p83.centroid; S_ = st.site()
    notes = [("This sheet", ["The lot lines of parcel 29-83 (390 Forest", "Ave and 441 Baird St, one parcel), from", "the county GIS, with the tax map and", "the aerial photo of the deck."]),
             ("Accuracy", ["County GIS lines and roof outlines from", "aerial photos: a few feet either way.", "Not a survey. Get a survey before", "building anything near a line."])]
    fig, bg, _ = b.bsheet("G-002", "Site: lot lines and the deck", 0, notes, sub="Parcel 29-83 · 390 Forest Ave and 441 Baird St")
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("Lot plan 1 in. = 12 ft · north up · on 11 x 17")
    bg.text(.5, 10.25, "THE LOT LINES, THE TWO HOUSES AND THE DECK BETWEEN THEM", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")
    sc = 1 / 12; X0, Y0 = 4.0, 5.35; T = lambda x, y: (X0 + (x - c.x) * sc, Y0 + (y - c.y) * sc)
    view = box(c.x - 44, c.y - 52, c.x + 44, c.y + 52)
    head(.5, 9.95, "1  LOT PLAN (1 in. = 12 ft), north up")
    def poly(g, **kw):
        for G in (g.geoms if hasattr(g, "geoms") else [g]):
            if G.is_empty or G.geom_type != "Polygon": continue
            bg.add_patch(MPoly([T(x, y) for x, y in G.exterior.coords], closed=True, **kw))
    bg.add_patch(MPoly([T(view.bounds[0], view.bounds[1]), T(view.bounds[2], view.bounds[1]), T(view.bounds[2], view.bounds[3]), T(view.bounds[0], view.bounds[3])], closed=True, fc="#eceae4", ec="none"))
    for k, (g, a) in pars.items():
        if k == "0083" or not g.intersects(view): continue
        gi = g.intersection(view); poly(gi, fc="white", ec="#9aa1a9", lw=.5)
        pt = gi.representative_point()
        if gi.area > 120:
            addr = (a.get("FullPhysicalAddress") or "").title().replace(" St", " St").replace(" Ave", " Ave")
            bg.text(*T(pt.x, pt.y), f"{a['Map'].lstrip('0')}-{int(a['Parcel'])}" + (f"\n{addr}" if addr else ""), fontsize=4.3, color=GREY, ha="center", va="center", linespacing=1.1)
    for g in others:
        if g.intersects(view): poly(g.intersection(view), fc="#f1f2f4", ec="#c3c8ce", lw=.4)
    poly(p83, fc="#fbf7ee", ec="none")
    poly(b390, fc="#e7e2d3", ec="#6b6555", lw=.7); poly(b441, fc="#eef0f2", ec="#6b7480", lw=.7)
    # the deck between the two houses (from the bay frame of b390_site)
    W, Sv, se = S_["w"], S_["s"], S_["se"]
    UV = lambda u, v: se + u * W + v * Sv
    face = st.face441
    deck = Polygon([UV(0, 0), UV(24.7, 0), UV(24.7, face(24.0)), UV(18.7, face(19.0)), UV(18.7, face(18.0)), UV(0, face(0.0))])
    poly(deck, fc="#d9c7a7", ec="#8a6a3a", lw=.6, hatch="////")
    xs = list(p83.exterior.coords)
    bg.plot([T(x, y)[0] for x, y in xs], [T(x, y)[1] for x, y in xs], color=RED, lw=1.3, ls=(0, (6, 2, 1.5, 2)))
    for x, y in xs[:-1]: bg.add_patch(Circle(T(x, y), .03, fc=RED, ec="none"))
    # each lot line with its length (outside the parcel)
    for (x1, y1), (x2, y2) in zip(xs[:-1], xs[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 4: continue
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2; nx, ny = (y2 - y1) / L, -(x2 - x1) / L
        if p83.contains(__import__("shapely.geometry", fromlist=["Point"]).Point(mx + nx * 1.5, my + ny * 1.5)): nx, ny = -nx, -ny
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1));
        if ang > 90: ang -= 180
        if ang < -90: ang += 180
        bg.text(*T(mx + nx * 3.2, my + ny * 3.2), f"{L:.1f} ft", fontsize=4.6, color=RED, ha="center", va="center", rotation=ang)
    # distances from the houses to the lines and to each other
    bnd = p83.exterior
    def dist(g, side, label):
        cand = []
        for (x1, y1), (x2, y2) in zip(xs[:-1], xs[1:]):
            seg = __import__("shapely.geometry", fromlist=["LineString"]).LineString([(x1, y1), (x2, y2)])
            a_, b_ = nearest_points(g, seg); d = a_.distance(b_)
            dx, dy = b_.x - a_.x, b_.y - a_.y
            ok = {"E": dx > abs(dy) * .6, "W": -dx > abs(dy) * .6, "N": dy > abs(dx) * .6, "S": -dy > abs(dx) * .6}[side]
            if ok: cand.append((d, a_, b_))
        if not cand: return
        d, a_, b_ = min(cand, key=lambda t: t[0])
        bg.annotate("", xy=T(b_.x, b_.y), xytext=T(a_.x, a_.y), arrowprops=dict(arrowstyle="<|-|>,head_length=0.25,head_width=0.1", color=INK, lw=.5))
        ox = {"E": -1.0, "W": 1.0}.get(side, 0); oy = {"N": -1.6, "S": 1.6}.get(side, 0)
        bg.text(*T(a_.x + ox, a_.y + oy), f"{ftin(d)}", fontsize=4.4, color=INK, ha={"E": "right", "W": "left"}.get(side, "center"), va="center")
    for g, sides in ((b390, "EWN"), (b441, "EWS")):
        for s_ in sides: dist(g, s_, "")
    a_, b_ = nearest_points(b390, b441)
    bg.text(*T(c.x - 30, c.y + 4.5), f"between the houses:\n{ftin(face(0))} to {ftin(face(18))} (roof edges),\n{ftin(face(22))} where 441 steps back", fontsize=4.4, color=INK, ha="center", va="center", linespacing=1.1)
    bg.plot([T(c.x - 22, 0)[0], T(UV(2, 6)[0], 0)[0]], [T(0, c.y + 4.5)[1], T(0, UV(2, 6)[1])[1]], color=GREY, lw=.35)
    lab = lambda g, t, fs=5.0: bg.text(*T(g.centroid.x, g.centroid.y), t, fontsize=fs, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.1)
    lab(b390, "390 FOREST AVE\nrear building"); lab(b441, "441 BAIRD ST\nfront building")
    dc = deck.representative_point(); bg.text(*T(dc.x, dc.y), "DECK\n(entrance)", fontsize=4.4, color="#5b4426", ha="center", va="center", fontweight="bold", linespacing=1.05, path_effects=b.HALO if hasattr(b, "HALO") else None)
    bg.text(*T(c.x + 2, c.y + 50), "FOREST AVE (north)", fontsize=5.2, color=GREY, ha="center", va="center", fontweight="bold")
    bg.text(*T(c.x - 2, c.y - 49), "BAIRD ST (south)", fontsize=5.2, color=GREY, ha="center", va="center", fontweight="bold")
    bg.annotate("", xy=(7.75, 9.55), xytext=(7.75, 9.15), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=INK, lw=.9)); bg.text(7.75, 9.68, "N", fontsize=6, fontweight="bold", ha="center", va="center", color=INK)
    for i, t_ in enumerate([f"Red dash-dot: the lot lines of parcel 29-83 ({p83.area:,.0f} sq ft in the GIS) with their lengths. Grey: neighbouring parcels (number, address).",
                            "Building outlines are roof edges from aerial photos; the walls sit a little inside them. Distances are roof edge to lot line."]):
        bg.text(.5, 1.0 - i * .12, t_, fontsize=4.3, color=GREY, va="center")
    # pictures
    def picture(path, x, y, w, h, crop=None):
        im = Image.open(path).convert("RGB")
        if crop: W_, H_ = im.size; im = im.crop((int(crop[0] * W_), int(crop[1] * H_), int(crop[2] * W_), int(crop[3] * H_)))
        r = im.size[0] / im.size[1]; ww, hh = (w, w / r) if w / r <= h else (h * r, h)
        ax = fig.add_axes([x / 17, (y + (h - hh)) / 11, ww / 17, hh / 11]); ax.imshow(np.asarray(im)); ax.set_axis_off()
        return ww, hh
    head(8.45, 9.95, "2  COUNTY TAX MAP, MAP 29 (parcel 83 is both houses)")
    picture(os.path.join(st.ROOT, "taxmap_09-0029_excerpt.png"), 8.45, 5.45, 4.7, 4.3)
    bg.text(8.45, 5.3, "Lengths on the tax map in feet: 37.5 on Forest Ave, 47.4 on Baird St, 87.4 on the east side. The two curved strips", fontsize=4.3, color=INK, va="center")
    bg.text(8.45, 5.18, "east of 83 are parcels 651 and 652 (no address listed).", fontsize=4.3, color=INK, va="center")
    head(8.45, 4.85, "3  THE DECK FROM ABOVE (owner's aerial photo)")
    ww, hh = picture(os.path.join(b.HERE, "data", "evidence", "aerial_390.png"), 8.45, 1.2, 2.75, 3.5, crop=(.1, .6, .9, 1))
    bg.text(8.45, 4.7 - hh - .1, "390's roof at the top; the deck (boards, white rail) below; 441's roof edge at the bottom", fontsize=3.9, color=GREY, ha="left", va="center")
    xt, yt = 11.35, 4.6
    for t_ in ["WHAT THE 3D SCAN SAW OUTSIDE", "The scan was taken inside 390, so it only", "caught bits of the outside through the",
               "lower flat's door and windows:", "", "- the deck surface, about 2 in. below the",
               "  lower flat's floor, as far as the scan", "  reached (about 6 ft out from the wall);", "",
               "- something along 390's east wall, from", "  about 5 ft below the lower flat's floor", "  up to the top floor: most likely the",
               "  wood stair you mentioned.", "", "There is no full picture of the deck in it.", "Photos from the yard would show it."]:
        bg.text(xt, yt, t_, fontsize=4.6, color=INK, va="center", fontweight="bold" if t_.isupper() else "normal"); yt -= .135
    bad = b.clarity(fig, None, None, bg); print("G-002 text clashes:", len(bad)); [print("   ", m) for m in bad[:20]]
    b.save(fig, "G-002", pdf)


if __name__ == "__main__":
    out = os.path.join(b.HERE, "drawings", "390-Forest_Lot-Lines.pdf")
    with PdfPages(out) as pdf: sheet(pdf)
    print("wrote", out)
