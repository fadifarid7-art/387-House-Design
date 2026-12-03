"""441 Baird St: PREVIEW of a layout change, for the owner to look at before anything is redrawn.

Bath 1 moves to bedroom 1's north-east corner on both floors, the laundry room goes, and a 24 in. washer and dryer
sit under the kitchen counter. Nothing here changes the approved layout (b441_draft) or any PDF set.

Run: python3 src/b441_preview.py  ->  drawings/preview/441-Layout-Preview-1st.png, -2nd.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, Rectangle, Polygon as MPoly  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheetx as sx  # noqa: E402
import b441_draft as d  # noqa: E402
from b441_draft import H, V, T, INK, GREY, RED, WALL, FXE, MECH, ftin  # noqa: E402

NEW = "#0f766e"                                   # walls that are new in this preview
OUT = os.path.join(sx.HERE, "drawings", "preview")

# ------------------------------------------------------------------------------------------------ the changed flat
B1 = (0.33, 14.62 + T / 2, 8.33, 14.62 + T / 2 + 5.0)          # bath 1, inside faces: 8'-0" x 5'-0", on the east outside wall
B1S = B1[3] + T / 2                                             # its south wall (centre line)
B1W = B1[2] + T / 2                                             # its west wall (centre line)
BR_Y = B1[3] + T                                                # bedroom 1's north face, south of the bath
LEG = (B1[2] + T, B1[1], 12.4, BR_Y)                            # bedroom 1's door end, west of the bath
WASH = (26.45, 12.46, 28.5, 14.46)                              # 24 in. washer, under the counter on bath 2's wet wall
DRY = (24.35, 12.46, 26.4, 14.46)                               # 24 in. dryer beside it
OLD_BATH = (3.57, 10.63, 12.23, 16.29)                          # the approved bath 1 (outer faces): taken out
LIVING = [(0.33, 0.33, 19.31, 8.0), (0.33, 8.0, 15.34, 14.45)]  # the open room, east of the fridge's wall and the kitchen


def flat(fl):
    one = fl == "1"; L = d.flat(fl)
    new = [H(14.62, 0.33, 12.73),                               # bath 1 and bedroom 1's door end / living room (and the entry)
           H(B1S, 0.33, B1W + T / 2),                           # bath 1 / bedroom 1
           V(B1W, B1[1], BR_Y)]                                 # bath 1 / bedroom 1's door end
    keep = [V(12.565, 14.62, 29.62),                            # bedroom 1 / hall, wardrobe (3 ft longer, to the new wall)
            H(14.62, 19.9, 30.61), H(19.945, 12.73, 30.61), V(14.855, 20.11, 29.62), V(d.BATH2_X, 14.78, 19.78),
            V(27.545, 23.2, 29.62), H(23.2, 27.71, 30.61), V(20.065, 14.78, 19.78),
            V(19.48, 5.09, 8.0)]                                # the short wall beside the fridge stays
    liv = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in LIVING)
    br1 = (12.4 - 0.33) * (29.62 - BR_Y) + (LEG[2] - LEG[0]) * (LEG[3] - LEG[1])
    rooms = [r for r in L["rooms"] if r[0].split("\n")[0] in ("Bedroom 2", "Bath 2", "Wardrobe", "Closet") or r[0].startswith("Mech")]
    rooms += [("Living / dining", (0.33, 0.33, 15.34, 14.45), None, dict(at=(8.4, 6.3), size=f"about {round(liv / 5) * 5} sf, open to the kitchen")),
              ("Kitchen", (15.34, 5.42, 30.61, 14.46), None, dict(at=(24.2, 9.9), size="open to the living room")),
              ("Bedroom 1", (0.33, BR_Y, 12.4, 29.62), None, dict(at=(9.2, 24.6), size=f"{round(br1)} sf")),
              ("Bath 1", B1, None, dict(at=(4.25, 18.55), size="40 sf")),
              ("Hall", (12.73, 14.62, 19.9, 19.78), "hall", dict(at=(16.6, 19.0), size=""))]
    dims = [(0.33, 2.2, 19.31, 2.2, .4), (13.2, 0.33, 13.2, 14.45, .28),                 # the open room
            (27.85, 7.42, 27.85, 12.46, .5),                                             # the kitchen's aisle
            (12.73, 18.05, 19.9, 18.05, .62),                                              # hall (to the closet's working space)
            (0.33, 21.4, 12.4, 21.4, .62), (10.9, BR_Y, 10.9, 29.62, .55),              # bedroom 1
            (LEG[0], 15.45, LEG[2], 15.45, .5),                                          # its door end
            (B1[0], 17.25, B1[2], 17.25, .72), (5.32, B1[1], 5.32, B1[3], .82),          # bath 1
            (15.02, 22.8, 30.61, 22.8, .55), (25.5, 20.11, 25.5, 29.62, .5),             # bedroom 2
            (d.BATH2_X + T / 2, 17.4, 30.61, 17.4, .45), (27.79, 14.78, 27.79, 19.78, .3)]
    doors = [("v", 12.565, 16.8, 19.3, "hi", -1),               # bedroom 1 from the hall (where it is now)
             ("h", 19.945, 15.6, 18.1, "lo", 1),                # bedroom 2 from the hall
             ("h", B1S, 5.6, 8.1, "hi", -1),                    # bath 1 from bedroom 1
             ("h", 19.945, 23.78, 26.08, "lo", -1)]             # bath 2 from bedroom 2
    doors += [("v", 0.165, 11.34, 13.82, "lo", 1)] if one else [("h", 0.165, 9.3, 11.7, "lo", 1)]
    fx = [("tub", B1[0], B1[1], B1[0] + 2.5, B1[3]), ("wc", 4.25, B1[1], "y+"), ("van", 5.6, B1[1], B1[2], B1[1] + 1.75)]
    fx += [f for f in L["fx"] if f[0] in ("ref", "counter", "range", "sink", "dw", "bed", "furn", "wh") or (f[0] in ("tub", "wc", "van") and f[1] > 20)]
    fx += [("panel", 0.35, 7.5, 0.35, 9.5, "P-2", (0.33, 7.25, 3.33, 9.75))] if not one else \
          [("panel", 12.75, 15.05, 12.75, 16.35, "P-1", (12.73, 14.8, 15.73, 17.3))]      # P-1: on the hall's east wall
    return dict(walls=keep, new=new, rooms=rooms, doors=doors, bifolds=L["bifolds"], pair=[], fx=fx, windows=L["windows"], dims=dims, odims=L["odims"])


# ------------------------------------------------------------------------------------------------ drawing
def note(ax, xy, at, s, col=NEW, ha="center", va="center", fs=4.6):
    ax.annotate(s, xy=xy, xytext=at, fontsize=fs, color=col, ha=ha, va=va, zorder=12, linespacing=1.15,
                bbox=dict(fc="white", ec=col, lw=.4, pad=1.6), arrowprops=dict(arrowstyle="-", lw=.45, color=col, shrinkA=0, shrinkB=0))
    ax.plot([xy[0]], [xy[1]], marker="o", ms=2.0, color=col, zorder=12)


def draw(ax, fl, L):
    one = fl == "1"
    shell = Polygon(d.SHELL[fl]); inner = shell.buffer(-T, join_style=2)
    gaps = unary_union([d.door_gap(*x[:4]) for x in L["doors"]] + [d.door_gap(*b[:4]) for b in L["bifolds"]] +
                       [d.door_gap(w[1], w[2], w[3], w[4]) for w in L["windows"]])
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=0.5))
    for x0, y0, x1, y1 in LIVING:                               # the open room, tinted
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f1f7f3", ec="none", zorder=0.6))
    old = unary_union([shell.difference(inner)] + [box(*r) for r in L["walls"]]).difference(gaps)
    new = unary_union([box(*r) for r in L["new"]]).difference(gaps).difference(old)
    for shp, col, z in ((old, WALL, 4), (new, NEW, 4.2)):
        for g in getattr(shp, "geoms", [shp]):
            if g.geom_type != "Polygon": continue
            ax.add_patch(MPoly(list(g.exterior.coords), closed=True, fc=col, ec="none", zorder=z))
            for h_ in g.interiors: ax.add_patch(MPoly(list(h_.coords), closed=True, fc="#fbfbf9", ec="none", zorder=z + .1))
    lx = 14.21 if one else 13.66                                # walls of the approved layout that come out
    gone = [box(*OLD_BATH).difference(box(*OLD_BATH).buffer(-T, join_style=2)), box(lx, 0.33, lx + T, 8.0), box(lx, 7.67, 19.31, 8.0),
            box(19.313, 0.33, 19.4, 5.09).buffer(0)]
    if one: gone.append(box(3.57, 10.63, 3.9, 14.45))
    gone = unary_union(gone[:3] + gone[4:]).intersection(unary_union([box(*r) for r in LIVING]))      # only where the room is now open
    for g in getattr(gone, "geoms", [gone]):
        ax.add_patch(MPoly(list(g.exterior.coords), closed=True, fc="#fde9e7", ec=RED, lw=.5, ls=(0, (2.2, 1.6)), zorder=1.5))
        for h_ in g.interiors: ax.add_patch(MPoly(list(h_.coords), closed=True, fc="#f1f7f3", ec=RED, lw=.5, ls=(0, (2.2, 1.6)), zorder=1.6))
    for _k, axis, w, a0, a1 in L["windows"]:
        r_ = (a0, w - T / 2, a1 - a0, T) if axis == "h" else (w - T / 2, a0, T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=FXE, lw=.5, zorder=4.5))
    for axis, w, a0, a1, hinge, sw in L["doors"]:
        r = a1 - a0; hp = a0 if hinge == "lo" else a1; d_ = 1 if hinge == "lo" else -1
        if axis == "h":
            c_ = (hp, w); ax.plot([hp, hp], [w, w + sw * r], color=INK, lw=.7, zorder=5)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [90, 180] if (d_ == -1 and sw == 1) else [270, 360] if (d_ == 1 and sw == -1) else [180, 270]
        else:
            c_ = (w, hp); ax.plot([w, w + sw * r], [hp, hp], color=INK, lw=.7, zorder=5)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [270, 360] if (d_ == -1 and sw == 1) else [90, 180] if (d_ == 1 and sw == -1) else [180, 270]
        ax.add_patch(Arc(c_, 2 * r, 2 * r, theta1=ang[0], theta2=ang[1], color=GREY, lw=.45, zorder=5))
    for axis, w, a0, a1 in L["bifolds"]:
        n = 4; pts = [(a0 + (a1 - a0) * i / n, w + (.35 if i % 2 else 0)) for i in range(n + 1)] if axis == "h" else \
            [(w + (.35 if i % 2 else 0), a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=INK, lw=.55, zorder=5)
    for f in L["fx"]: d.fixture(ax, f)
    for b_, lab in ((WASH, "W"), (DRY, "D")):                   # under the counter: dashed, with the door swing space in front
        ax.add_patch(Rectangle(b_[:2], b_[2] - b_[0], b_[3] - b_[1], fc="#e6f4f1", ec=NEW, lw=.7, ls=(0, (2.5, 1.5)), zorder=6.3))
        ax.text((b_[0] + b_[2]) / 2, (b_[1] + b_[3]) / 2, lab, fontsize=5.6, color=NEW, fontweight="bold", ha="center", va="center", zorder=6.4)
    c_ = d.MCHASE; ax.add_patch(Rectangle(c_[:2], c_[2] - c_[0], c_[3] - c_[1], fc="#e9eaec", ec=WALL, lw=.6, hatch="////", zorder=5.6))
    for name, (x0, y0, x1, y1), kind, o in L["rooms"]:
        cx, cy = o.get("at", ((x0 + x1) / 2, (y0 + y1) / 2))
        if kind not in ("small", "hall"):
            ax.text(cx, cy + .32, name.upper(), fontsize=6.2, color=INK, ha="center", va="center", fontweight="bold", zorder=7)
            ax.text(cx, cy - .22, o.get("size", f"{round((x1 - x0) * (y1 - y0))} sf"), fontsize=5.2, color="#3d434a", ha="center", va="center", zorder=7)
        else:
            sz = o.get("size", f"{ftin(x1 - x0)} x {ftin(y1 - y0)}")
            ax.text(cx, cy, (name + (" · " if o.get("rot") else "\n") + sz).strip("\n· ") if name and sz else (name or sz), fontsize=4.4, color=INK,
                    ha="center", va="center", zorder=7, linespacing=1.15, rotation=90 if o.get("rot") else 0)
    for x0, y0, x1, y1, at in L["dims"]: d.dim(ax, x0, y0, x1, y1, at)
    for x0, y0, x1, y1, at, face in L["odims"]:
        d.dim(ax, x0, y0, x1, y1, at)
        for a, b_ in ((x0, y0), (x1, y1)):
            if y0 == y1: ax.plot([a, a], [face + (.15 if b_ > face else -.15), b_ + (.3 if b_ > face else -.3)], color="#555", lw=.3, zorder=10.9)
            else: ax.plot([face + (.15 if a > face else -.15), a + (.3 if a > face else -.3)], [b_, b_], color="#555", lw=.3, zorder=10.9)
    ax.text(31.55, 19.98, "new outside wall: the recess is closed in" if one else "", fontsize=3.8, color=RED, rotation=90, ha="center", va="center", zorder=7)
    # what moved, in words
    ax.text(7.9, 12.6, "bath 1 was here", fontsize=4.6, color=RED, ha="center", va="center", zorder=7)
    ax.text(16.9, 4.6, "laundry room\nwas here", fontsize=4.6, color=RED, ha="center", va="center", zorder=7, linespacing=1.15)
    note(ax, (4.3, 14.62), (6.9, 9.4), "BATH 1, NEW PLACE\n8'-0\" x 5'-0\", tub, toilet and sink\nall on this one wall (one wet wall)")
    note(ax, (26.4, 12.9), (20.3, 11.0), "24 in. WASHER + DRYER\nunder the counter, backed on\nbath 2's wet wall", va="center")
    note(ax, (0.33, 17.2), (-1.25, 17.2), "bath fan straight\nout this wall", ha="center", fs=4.0)
    note(ax, (19.48, 6.6), (17.4, 9.3), "short wall stays\n(fridge side)", fs=4.0, col=GREY)
    if one:
        note(ax, (12.76, 15.7), (15.6, 13.3), "panel P-1 moves\nto the hall wall", fs=4.0, col="#123a6b")
        ax.text(1.3, 12.25, "front door", fontsize=4.4, color=INK, ha="center", va="center", zorder=7)
    else:
        ax.text(10.2, 1.1, "door to\nthe deck", fontsize=4.4, color=INK, ha="center", va="center", zorder=7, linespacing=1.1)


NOTES = {
    "1": [("Preview only", ["For the owner to look at. Nothing in the", "approved layout or the PDF sets has", "changed yet. North is down the sheet."]),
          ("What changed", ["Bath 1 moves to bedroom 1's north-east", "corner: 8'-0\" x 5'-0\", door from bedroom 1.",
                            "Tub, toilet and sink on one wall.",
                            "The old bath 1 and the laundry room come", "out: the front door opens into one open",
                            "living / dining / kitchen.",
                            "A 24 in. washer and 24 in. dryer under", "the kitchen counter, on bath 2's wall.",
                            "Panel P-1 moves to the hall wall."]),
          ("Sizes", ["Bedroom 1: 135 sf (was 166). Bedroom 2", "stays 127 sf. Living / dining: about",
                     "240 sf in one open room with the walkway", "(was 143). Opening, living to kitchen:",
                     "about 14 ft (was 3'-3\")."]),
          ("Plumbing", ["The new bath sits over the dug part of", "the basement, so its drains run in the",
                        "basement ceiling. The old bath and the", "laundry sat over solid ground."]),
          ("To settle", ["24 in. machines only. A ventless heat-", "pump dryer needs no duct. About 4 ft of",
                         "base cabinets go. The basement already", "has a washer and dryer: is this pair",
                         "still wanted? Walls out: an engineer."])],
    "2": [("Preview only", ["For the owner to look at. Nothing in the", "approved layout or the PDF sets has", "changed yet. North is down the sheet."]),
          ("What changed", ["The same as the first floor, so the baths,", "the washer and the kitchen sink stack.",
                            "Bath 1 moves to bedroom 1's north-east", "corner: 8'-0\" x 5'-0\", door from bedroom 1.",
                            "The old bath 1 and the laundry room come", "out: one open living / dining / kitchen.",
                            "A 24 in. washer and 24 in. dryer under", "the kitchen counter.",
                            "Panel P-2 stays on the east wall."]),
          ("Sizes", ["Bedroom 1: 135 sf (was 166). Bedroom 2", "stays 127 sf.",
                     "Living / dining: about 240 sf in one open", "room with the walkway (was 150).",
                     "Opening, living to kitchen: about 14 ft", "(was about 3 ft).",
                     "Bath 1's south wall ends 9 in. short of", "bedroom 1's window: tight but clear."]),
          ("To settle", ["24 in. machines only. A ventless heat-", "pump dryer needs no duct (the wall cap",
                         "under the deck goes away). About 4 ft of", "base cabinets go.",
                         "Walls out: beams by an engineer.", "The small ceiling soffit by the old bath",
                         "would show in the open room: it is", "re-routed when heating is redrawn."])],
}


def main():
    os.makedirs(OUT, exist_ok=True)
    sx.KIND[:] = ["LAYOUT PREVIEW · NOT APPROVED YET", "BATH 1 MOVED · LAUNDRY ROOM OUT"]
    sx.ISSUE2[:] = ["PREVIEW · 3 DEC 2026"]
    sx.LEGEND[:] = ["Green = new walls · red dashed = walls taken out"]
    sx.WARN[:] = ["PREVIEW · NOT FOR CONSTRUCTION", "For the owner's OK before redrawing.\nSizes approximate; structure not checked."]
    for number, fl, title, sub, name in (("PV-1", "1", "First floor: layout preview", "Front building · first-floor flat", "1st"),
                                         ("PV-2", "2", "Second floor: layout preview", "Front building · second-floor flat", "2nd")):
        fig, bg = sx.sheet(number, title, "441 Baird St", sub, NOTES[fl])
        ax = sx.axes(fig, 1.2, 1.6, (-3.2, 33.0), (-1.5, 31.5), 4.0)
        L = flat(fl); draw(ax, fl, L)
        sx.north(ax, 31.9, 28.6, d.NORTH_VEC, r=.75)
        bg.text(0.7, 10.3, title.upper(), fontsize=10, fontweight="bold", color=INK, va="center")
        bg.text(0.7, 10.05, "Bath 1 moved to bedroom 1's corner, the laundry room taken out, washer and dryer under the kitchen counter. "
                "Green = new walls; red dashed = walls of the approved layout that come out.", fontsize=6.6, color=GREY, va="center")
        clash(fig, number)
        p = os.path.join(OUT, f"441-Layout-Preview-{name}.png"); fig.savefig(p, dpi=200); plt.close(fig); print("wrote", p)


def clash(fig, number):
    """Words that touch other words: printed, so they get fixed before anyone sees the sheet."""
    fig.canvas.draw(); r = fig.canvas.get_renderer(); bb = []
    from matplotlib.text import Text
    for a in fig.axes:
        for t in a.texts:
            if t.get_text().strip(): bb.append((t.get_text().split("\n")[0][:28], Text.get_window_extent(t, r)))
    n = 0
    for i in range(len(bb)):
        for j in range(i + 1, len(bb)):
            a, b = bb[i][1], bb[j][1]
            if a.x0 < b.x1 - 1 and b.x0 < a.x1 - 1 and a.y0 < b.y1 - 1 and b.y0 < a.y1 - 1: n += 1; print("  clash", number, bb[i][0], "|", bb[j][0])
    print(number, "text clashes:", n)


if __name__ == "__main__":
    main()
