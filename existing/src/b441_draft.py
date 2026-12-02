"""441 Baird St: layout drafts (D-101 to D-103). The owner approved draft 12 (2 Dec 2026); layout QC follows, then the trades.

Owner's brief (30 Nov 2026): full gut like 390. Each flat becomes 2 bedrooms, 2 baths, each bath private to its bedroom; least
disruptive. Each flat keeps its own entrance. The "storage" room on the first floor is the old staircase (it was one house). The
basement becomes a private apartment that shares the first-floor flat's electric (a sub-panel to shut it off), heating and cooling,
and water (shut-off valves). The structure in the middle of the basement is a chimney: it comes out, basement to roof.

Owner's decisions for the trade sets (2 Dec 2026): mechanical first, then electrical, then plumbing. Electric ranges, as at 390
(dryers assumed electric too; gas only for the furnaces and water heaters). Central air: two condensers in the under-deck bay
between 390 and 441 (the studies kept as SK-201 to SK-205): one for F-1 (first floor + basement), one for F-2. Electrical choices
as at 390 (recessed downlights only, combo bath fan / lights, no outdoor outlets, Cat 6 + TV, doorbells).

Geometry is the scan export (Polycam, 5 Oct 2026) in feet, x east, y north as on EX-202 / EX-203, walls drawn 4 in. thick.
Run: python3 src/b441_draft.py  ->  drawings/441-Baird_Layout-Draft.pdf and drawings/png/D-101..D-103.png
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Arc, Circle, Ellipse, Rectangle, Polygon as MPoly  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheetx as sx  # noqa: E402
from sheetx import HERE  # noqa: E402

INK, GREY, AMB, RED = "#20242a", "#7a818a", "#b8860b", "#b3261e"
WALL, NEWW, FXE, MECH, OLD = "#2a2e33", "#a33a2c", "#1f5fa8", "#6a2c91", "#c9ced4"
T = 1 / 3                                        # drawn wall thickness (ft), as the scan sheets
D = os.path.join(HERE, "data")
SCAN = json.load(open(os.path.join(D, "441_polycam_plan.json")))
ORG = {"B": (7.68, 203.78 - (359.42 - 185.95)), "1": (453.32, 30.31), "2": (7.68, 486.78)}
SCAN_FL = {"B": "1", "1": "2", "2": "3"}

# outer faces of the shell (ft). The first floor has a recess on the east side (U9 on EX-202) that the second floor does not.
SHELL = {"1": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 29.95), (0, 29.95)],       # the east recess (U9) is closed in: owner, draft 5
         "1_today": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 16.92), (27.71, 16.92), (27.71, 23.04), (30.94, 23.04), (30.94, 29.95), (0, 29.95)],
         "2": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 29.95), (0, 29.95)],
         "B": [(0, 14.46), (30.94, 14.46), (30.94, 29.95), (0, 29.95)]}
CHIMNEY = (12.4, 20.4, 15.02, 24.77)             # basement scan; it rises through the closets between the bedrooms


def H(y, x0, x1):
    return (x0, y - T / 2, x1, y + T / 2)


def V(x, y0, y1):
    return (x - T / 2, y0, x + T / 2, y1)


# ------------------------------------------------------------------------------------------------ the flats (x, y in ft)
def flat(fl):
    """Partitions, rooms, doors and fixtures of one flat. fl '1' = first floor, '2' = second floor."""
    one = fl == "1"
    walls = [
        H(10.795, 3.57, 11.9),                                 # living / bath 1
        V(3.735, 10.63, 16.29),                                # entry (2nd floor: coat closet) / bath 1
        H(14.62, 0.33, 3.57),                                  # entry / bedroom 1
        H(16.125, 3.57, 12.73),                                # bath 1 / bedroom 1
        V(12.065, 10.63, 16.29),                               # bath 1 / hall (the hall is open to the kitchen: owner)
        H(14.62, 19.9, 30.61),                                 # kitchen / W-D closet, bath 2 (west of them the bedroom hall is open)
        V(12.565, 16.29, 29.62),                               # bedroom 1 / hall, wardrobe
        H(19.945, 12.73, 30.61),                               # hall, bath 2 / bedroom 2, wardrobe
        V(14.855, 20.11, 29.62),                               # wardrobe / bedroom 2
        V(22.915, 14.78, 19.78),                               # W/D closet, hall / bath 2 (bath 2 against the east wall: owner)
        V(27.545, 23.2, 29.62), H(23.2, 27.71, 30.61),         # bedroom 2's closet, 6'-3"
        V(20.065, 14.78, 19.78), H(17.965, 19.9, 22.75),       # washer / dryer closet 3'-0" deep (opens to the kitchen); linen closet behind it (to the hall)
        V(14.375, 0.33, 8.0) if one else V(13.825, 0.33, 8.0),             # old bath: mech. closet, its front flush with the fridge's (owner)
        H(7.835, 14.21 if one else 13.66, 19.65),
        V(19.48, 0.33, 8.0),
    ]
    old_x0 = 14.54 if one else 13.99
    old_y1 = 7.67                                                  # mech. closet front: flush with the fridge front, y 8.0
    lx1 = 14.21 if one else 13.66                                # living room: to the old bath's wall face
    liv = round((lx1 - 0.33) * 10.3 + (0 if one else 3.24 * 3.83))           # 2nd floor: the old coat closet is part of the living room
    br2 = round(12.36 * 9.51 + 2.9 * 3.09)                                    # plus the corner beside the 6'-3" closet
    rooms = [  # (name, inside faces, kind, label: at = position, size = text instead of W x L, rot = along y)
        ("Living / dining", (0.33, 0.33, lx1, 10.63), None, dict(size=f"{liv} sf")),
        ("Kitchen", (15.34, 5.42, 30.61, 14.46), "L", dict(at=(25.6, 10.3), size="open to the hall and living")),
        ("Bedroom 1", (0.33, 16.29, 12.4, 29.62), None, dict(at=(6.4, 20.6), size="166 sf")),   # with the corner west of bath 1
        ("Bath 1", (3.9, 10.96, 11.9, 15.96), None, dict(at=(7.8, 14.3))),
        ("Bedroom 2", (15.02, 20.11, 27.38, 29.62), None, dict(at=(23.9, 26.3), size=f"{br2} sf")),
        ("Bath 2", (23.08, 14.78, 30.61, 19.78), None, dict(at=(26.5, 18.3))),
        ("", (20.23, 14.78, 22.75, 17.8), "small", dict(at=(21.5, 15.45))),         # W/D closet: the fixture names it
        ("Hall", (12.73, 14.62, 19.9, 19.78), "hall", dict(at=(17.2, 18.4), size="open to the kitchen")),
        ("Linen", (20.23, 18.13, 22.75, 19.78), "small", dict(at=(21.6, 18.95))),
        ("Wardrobe", (12.73, 20.11, 14.69, 29.62), "small", dict(at=(13.8, 26.6), rot=True)),
        ("Closet", (27.71, 23.36, 30.61, 29.62), "small", {}),
        (("Mech.\nF-1, WH-1" if one else "Mech.\nF-2, WH-2"), (old_x0, 0.33, 19.32, old_y1), "small", dict(at=(17.05 if one else 16.7, 5.6))),
    ]
    if one: rooms += [("Entry", (0.33, 10.96, 3.57, 14.46), "small", dict(at=(2.95, 13.95), size=""))]
    dims = [(0.33, 3.0, lx1, 3.0, .5), (5.0, 0.33, 5.0, 10.63, .5),            # living / dining (inside faces)
            (12.23, 11.8, 30.61, 11.8, .45), (23.5, 5.42, 23.5, 14.46, .5),    # kitchen: from bath 1's wall (the hall is open to it)
            (12.73, 16.5, 19.9, 16.5, .5),                                     # the hall to the bedrooms
            (0.33, 21.7, 12.4, 21.7, .5), (8.5, 16.29, 8.5, 29.62, .55),      # bedroom 1 (clear of bath 1's door)
            (3.9, 13.65, 11.9, 13.65, .45), (8.75, 10.96, 8.75, 15.96, .25),  # bath 1: below its label, clear of the door
            (15.02, 22.8, 30.61, 22.8, .55), (25.5, 20.11, 25.5, 29.62, .5),  # bedroom 2, into the corner beside its closet
            (23.08, 17.4, 30.61, 17.4, .45), (27.79, 14.78, 27.79, 19.78, .3)]  # bath 2
    odims = [(0, 30.9, 30.94, 30.9, .5, 29.95), (-1.0, 0, -1.0, 29.95, .5, 0)]   # outside faces, with extension lines from the wall
    doors = [  # (wall axis 'h'/'v', wall coordinate, from, to, hinge 'lo'/'hi', swing +1/-1 toward +x / +y)
        ("v", 12.565, 16.8, 19.3, "hi", -1),                   # bedroom 1 from the hall
        ("h", 19.945, 15.6, 18.1, "lo", 1),                    # bedroom 2 from the hall
        ("h", 16.125, 8.9, 11.2, "hi", -1),                    # bath 1 from bedroom 1
        ("h", 19.945, 23.53, 25.83, "lo", -1),                 # bath 2 from bedroom 2
    ]
    bifolds = [("v", 12.565, 21.0, 28.0), ("h", 14.62, 20.33, 22.63), ("v", 27.545, 23.8, 28.6),   # wardrobe; W/D from the kitchen; closet
               ("v", 20.065, 18.25, 19.65)]                                                 # linen, from the hall
    if one:
        doors += [("v", 0.165, 11.34, 13.82, "lo", 1)]          # the flat's entrance (existing opening, west wall)
    else:
        doors += [("h", 0.165, 9.3, 11.7, "lo", 1)]             # the flat's entrance (existing opening, south wall: outside stair)
    pair = [("h", 7.835, 14.6, 18.6)] if not one else [("h", 7.835, 15.0, 18.9)]     # mech closet: pair of doors to the kitchen
    fx = [("tub", 3.9, 10.96, 6.4, 15.96), ("wc", 7.7, 10.96, "y+"), ("van", 9.3, 10.96, 11.8, 12.7),
          ("van", 23.08, 14.78, 25.58, 16.53, [24.33]), ("wc", 26.85, 14.78, "y+"), ("tub", 28.11, 14.78, 30.61, 19.78),   # bath 2: lav 15 in. off the wall, 30 in. to the WC
          ("ref", 19.85, 5.42, 22.75, 8.0), ("counter", 22.75, 5.42, 30.61, 7.42),
          ("counter", 28.61, 7.42, 30.61, 14.46), ("counter", 23.08, 12.46, 28.61, 14.46), ("range", 24.6, 5.42, 27.1, 7.42),   # U-shaped: no island
          ("sink", 28.61, 10.2, 30.61, 12.6), ("dw", 28.61, 8.15, 30.61, 10.15),         # sink and dishwasher stack on both floors (QC)
          ("wd", 20.38, 15.05, 22.6, 17.6), ("bed", 1.2, 22.95, 6.2, 29.62), ("bed", 15.02, 23.3, 21.69, 28.3, "x")]   # bed 2: headboard on the west wall, clear of the closet
    if not one:
        fx += [("furn", 14.24, 0.58, 15.41, 3.0), ("wh", 16.7, 1.65), ("panel", 0.35, 7.5, 0.35, 9.5, "P-2", (0.33, 7.25, 3.33, 9.75))]
    else:
        fx += [("furn", 14.79, 0.58, 15.96, 3.0), ("wh", 17.25, 1.65),           # F-1, WH-1: 3 in. round the furnace, pan clear of it
               ("panel", 12.25, 12.9, 12.25, 14.2, "P-1", (12.23, 12.3, 15.23, 14.8))]   # panel P-1 on the hall side of bath 1's wall
    windows = [w for w in openings_of(fl) if w[0] == "win" and not (one and w[1] == "h" and 16.4 < w[2] < 17.1)]   # 1st: the old pantry window goes with the recess wall
    return dict(walls=walls, rooms=rooms, doors=doors, bifolds=bifolds, pair=pair, fx=fx, windows=windows, dims=dims, odims=odims)


def basement():
    walls = [V(12.565, 14.78, 29.62),                            # living / the rest
             H(19.945, 19.9, 30.61),                             # bath, W/D / bedroom: the row is 5'-0" deep (owner: 60 in. bath)
             V(20.065, 14.78, 24.33),                            # storage / bath, bedroom: SP-B and the water shut-offs on its bedroom face
             V(27.9, 14.78, 19.78),                              # bath / W-D closet (no nook: owner; the bath and W/D shift east)
             H(24.165, 12.73, 20.23)]                            # storage / bedroom
    bed = round(17.88 * 5.29 + 10.38 * 4.22)
    rooms = [("Living / kitchen", (0.33, 14.78, 12.4, 29.62), None, {}),
             ("Storage\n(door from the living room)", (12.73, 14.78, 19.9, 24.0), "small",
              dict(at=(16.4, 18.4), size=f"{ftin(7.17)} x {ftin(9.22)} · {round(7.17 * 9.22)} sf")),   # old hall, hall closet, chimney, nook
             ("Bath", (20.23, 14.78, 27.73, 19.78), None, dict(at=(20.8, 18.5))),             # 7'-6": lav and WC at full clearance (owner)
             ("Bedroom", (12.73, 20.11, 30.61, 29.62), None, dict(at=(23.6, 26.5), size=f"{bed} sf")),
             ("", (28.06, 14.78, 30.61, 19.78), "small", dict(at=(29.33, 18.55)))]           # W/D closet: the fixture names it
    dims = [(0.33, 21.0, 12.4, 21.0, .5), (3.8, 14.78, 3.8, 29.62, .6),        # living / kitchen
            (20.23, 17.3, 27.73, 17.3, .25), (24.9, 14.78, 24.9, 19.78, .3),   # bath: 7'-6" x 5'-0", the tub fits wall to wall
            (12.73, 22.6, 19.9, 22.6, .5), (14.0, 14.78, 14.0, 24.0, .5),      # storage
            (20.23, 20.6, 30.61, 20.6, .3), (25.0, 20.11, 25.0, 29.62, .5)]    # bedroom
    odims = [(-1.0, 14.46, -1.0, 29.95, .5, 0)]
    doors = [("h", 29.785, 0.4, 3.3, "lo", -1),                 # the apartment's entrance (existing, north wall)
             ("v", 12.565, 25.3, 27.7, "lo", 1),                # bedroom, straight from the living room
             ("v", 12.565, 18.0, 20.8, "hi", -1),               # storage, from the living room (owner); opens out, hinged clear of the fridge
             ("h", 19.945, 22.15, 24.55, "lo", -1)]             # bath from the bedroom
    bifolds = [("h", 19.945, 28.2, 30.5)]                        # W/D closet, from the bedroom
    fx = [("counter", 0.6, 14.78, 9.6, 16.78), ("sink", 4.0, 14.78, 6.2, 16.78), ("range", 6.6, 14.78, 9.0, 16.78), ("ref", 9.6, 14.78, 12.3, 17.4),
          ("tub", 25.23, 14.78, 27.73, 19.78), ("wc", 23.98, 14.78, "y+"), ("van", 20.23, 14.78, 22.73, 16.53, [21.48]),
          ("panel", 20.25, 22.05, 20.25, 23.25, "SP-B", None), ("wd", 28.23, 15.0, 30.38, 17.3),   # SP-B on the bedroom face of the storage wall
          ("bed", 25.61, 22.95, 30.61, 29.62, "x")]                                  # in the north-east corner, head to the north wall (owner)
    return dict(walls=walls, rooms=rooms, doors=doors, bifolds=bifolds, pair=[], fx=fx,
                windows=[w for w in openings_of("B") if w[0] == "win"] + [("win", "h", 29.785, 21.5, 24.1)],   # the new egress window
                egress=[(21.2, 29.95, 24.4)], openings=[], dims=dims, odims=odims)


def openings_of(fl):
    """Windows from the scan, in ft: ('win', axis, wall coordinate, from, to)."""
    F = SCAN[SCAN_FL[fl]]; ox, oy = ORG[fl]; out = []
    for w in F["windows"]:
        xs = [(p[0] - ox) / 12 for p in w["pts"]]; ys = [(p[1] - oy) / 12 for p in w["pts"]]
        if max(xs) - min(xs) < 0.05 or max(ys) - min(ys) < 0.05: continue      # the scan's centre-lines; keep the boxes
        if max(xs) - min(xs) > max(ys) - min(ys): out.append(("win", "h", (min(ys) + max(ys)) / 2, min(xs), max(xs)))
        else: out.append(("win", "v", (min(xs) + max(xs)) / 2, min(ys), max(ys)))
    return out


# ------------------------------------------------------------------------------------------------ drawing
def ftin(v):
    i = round(v * 12); return f"{i // 12}'-{i % 12}\""


def door_gap(axis, w, a0, a1):
    return box(a0, w - .3, a1, w + .3) if axis == "h" else box(w - .3, a0, w + .3, a1)


def draw(ax, fl, L):
    shell = Polygon(SHELL[fl]); inner = shell.buffer(-T, join_style=2)
    walls = shell.difference(inner).union(unary_union([box(*r) for r in L["walls"]]))
    gaps = [door_gap(*d[:4]) for d in L["doors"]] + [door_gap(*b[:4]) for b in L["bifolds"]] + [door_gap(*p_) for p_ in L["pair"]] + \
        [door_gap(*o_) for o_ in L.get("openings", [])] + \
        [door_gap(w[1], w[2], w[3], w[4]) for w in L["windows"]]
    walls = walls.difference(unary_union(gaps))
    sc = SCAN[SCAN_FL[fl]]; ox, oy = ORG[fl]                       # today's walls, faint, for comparison
    for w in sc["walls"]:
        ax.plot([(p[0] - ox) / 12 for p in w["pts"]], [(p[1] - oy) / 12 for p in w["pts"]], color="#aab1b9", lw=.45, zorder=1)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=0.5))
    for g in getattr(walls, "geoms", [walls]):
        if g.geom_type != "Polygon": continue
        ax.add_patch(MPoly(list(g.exterior.coords), closed=True, fc=WALL, ec="none", zorder=4))
        for h_ in g.interiors: ax.add_patch(MPoly(list(h_.coords), closed=True, fc="#fbfbf9", ec="none", zorder=4.1))
    for _k, axis, w, a0, a1 in L["windows"]:
        r_ = (a0, w - T / 2, a1 - a0, T) if axis == "h" else (w - T / 2, a0, T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=FXE, lw=.5, zorder=4.5))
    for axis, w, a0, a1, hinge, sw in L["doors"]:
        r = a1 - a0; hp = a0 if hinge == "lo" else a1; d_ = 1 if hinge == "lo" else -1
        if axis == "h":
            c_ = (hp, w); ax.plot([hp, hp], [w, w + sw * r], color=INK, lw=.7, zorder=5)
            th0, th1 = sorted([90 * sw, 90 * sw + (-90 * d_ * sw if True else 0)])
            ang = [0, 90] if (d_ == 1 and sw == 1) else [90, 180] if (d_ == -1 and sw == 1) else [270, 360] if (d_ == 1 and sw == -1) else [180, 270]
        else:
            c_ = (w, hp); ax.plot([w, w + sw * r], [hp, hp], color=INK, lw=.7, zorder=5)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [270, 360] if (d_ == -1 and sw == 1) else [90, 180] if (d_ == 1 and sw == -1) else [180, 270]
        ax.add_patch(Arc(c_, 2 * r, 2 * r, theta1=ang[0], theta2=ang[1], color=GREY, lw=.45, zorder=5))
    for axis, w, a0, a1 in L["bifolds"] + L["pair"]:
        n = 4; pts = [(a0 + (a1 - a0) * i / n, w + (.35 if i % 2 else 0)) for i in range(n + 1)] if axis == "h" else \
            [(w + (.35 if i % 2 else 0), a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=INK, lw=.55, zorder=5)
    for f in L["fx"]: fixture(ax, f)
    for name, (x0, y0, x1, y1), kind, o in L["rooms"]:
        cx, cy = o.get("at", ((x0 + x1) / 2, (y0 + y1) / 2))
        if kind not in ("small", "hall"):                          # main rooms: name and area; the dimension lines give the sizes
            ax.text(cx, cy + .32, name.upper(), fontsize=6.2, color=INK, ha="center", va="center", fontweight="bold", zorder=7)
            ax.text(cx, cy - .22, o.get("size", f"{round((x1 - x0) * (y1 - y0))} sf"), fontsize=5.2, color="#3d434a", ha="center", va="center", zorder=7)
        else:                                                      # closets and halls: name, then width x depth
            sz = o.get("size", f"{ftin(x1 - x0)} x {ftin(y1 - y0)}")
            ax.text(cx, cy, (name + (" · " if o.get("rot") else "\n") + sz).strip("\n") if name and sz else (name or sz), fontsize=4.4, color=INK,
                    ha="center", va="center", zorder=7, linespacing=1.15, rotation=90 if o.get("rot") else 0,
                    bbox=dict(fc="white", ec="none", pad=0.6) if o.get("box") else None)
    for x0, y0, x1, y1, at in L.get("dims", []): dim(ax, x0, y0, x1, y1, at)
    for x0, y0, x1, y1, at, face in L.get("odims", []):           # overall, outside the walls
        dim(ax, x0, y0, x1, y1, at)
        for a, b_ in ((x0, y0), (x1, y1)):
            if y0 == y1: ax.plot([a, a], [face + (.15 if b_ > face else -.15), b_ + (.3 if b_ > face else -.3)], color="#555", lw=.3, zorder=10.9)
            else: ax.plot([face + (.15 if a > face else -.15), a + (.3 if a > face else -.3)], [b_, b_], color="#555", lw=.3, zorder=10.9)
    if fl == "1":
        ax.text(31.55, 19.98, "new outside wall: the recess is closed in", fontsize=3.8, color=RED, rotation=90, ha="center", va="center", zorder=7)
    if fl != "B":
        c = CHIMNEY; ax.add_patch(Rectangle((12.56, 19.17), 14.86 - 12.56, 24.6 - 19.17, fill=False, ec=RED, lw=.6, ls=(0, (2, 1.6)), zorder=6))
        ax.text(13.7, 20.3, "old chimney\n(removed)", fontsize=3.4, color=RED, ha="center", va="bottom", zorder=7)
    else:
        c = CHIMNEY; ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec=RED, lw=.7, ls=(0, (2, 1.6)), hatch="//", alpha=.6, zorder=6))
        ax.text(17.3, 23.4, "chimney: remove", fontsize=4.0, color=RED, ha="center", va="center", zorder=7)
        ax.add_patch(Rectangle((0, 0.2), 30.94, 14.2, fill=False, ec=AMB, lw=.7, ls=(0, (3, 2)), zorder=2))
        ax.text(15.5, 7.3, "SOUTH HALF NOT SCANNED\ncrawl space or more basement? Verify on site.\nIf it is basement, the apartment can grow into it.",
                fontsize=5.4, color=AMB, ha="center", va="center", zorder=7)
        ax.add_patch(Rectangle((20.23, 21.4), 3.0, 2.5, fill=False, ec="#123a6b", lw=.5, ls=(0, (2, 1.5)), zorder=6.6))   # SP-B's 36 x 30 in. working space
        ax.text(21.73, 22.65, "SP-B + water\nshut-offs:\nkeep clear", fontsize=3.8, color="#123a6b", ha="center", va="center", zorder=7, linespacing=1.1)
        for x0, y, x1 in L.get("egress", []):
            ax.add_patch(Rectangle((x0, y), x1 - x0, 3.0, fill=False, ec=FXE, lw=.6, ls=(0, (2, 1.5)), zorder=5))
            ax.text((x0 + x1) / 2, y + 1.5, "egress\nwindow + well", fontsize=4.0, color=FXE, ha="center", va="center", zorder=7)


def dim(ax, x0, y0, x1, y1, at=0.5, fs=4.8):
    """Dimension line with slash ticks; the figure sits at 'at' along it, on a white ground."""
    t = ftin(abs(x1 - x0) + abs(y1 - y0))
    ax.plot([x0, x1], [y0, y1], color="#333", lw=0.4, zorder=11)
    for a, b_ in ((x0, y0), (x1, y1)):
        ax.plot([a - 0.17, a + 0.17], [b_ - 0.17, b_ + 0.17], color="#333", lw=0.6, zorder=11)
    ax.text(x0 + (x1 - x0) * at, y0 + (y1 - y0) * at, t, fontsize=fs, color="#111", ha="center", va="center", rotation=0 if abs(x1 - x0) > abs(y1 - y0) else 90,
            zorder=11.1, bbox=dict(fc="white", ec="none", pad=0.3))


def fixture(ax, f):
    k = f[0]
    if k in ("tub", "shower"):
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=FXE, lw=.6, zorder=6))
        ax.add_patch(Rectangle((x0 + .2, y0 + .2), x1 - x0 - .4, y1 - y0 - .4, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
        ax.text((x0 + x1) / 2, y0 + (y1 - y0) * (.3 if y1 - y0 > x1 - x0 else .5), f"tub {ftin(max(x1 - x0, y1 - y0))}" if k == "tub" else "shower", fontsize=3.6, color=FXE, ha="center", va="center", rotation=90 if y1 - y0 > x1 - x0 else 0, zorder=6.2)
    elif k == "wc":
        x, y, face = f[1:4]; ax.add_patch(Rectangle((x - .8, y), 1.6, .65, fc="white", ec=FXE, lw=.5, zorder=6))
        ax.add_patch(Ellipse((x, y + .65 + .8), 1.25, 1.6, fc="white", ec=FXE, lw=.5, zorder=6))
    elif k == "van":
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=FXE, lw=.5, zorder=6))
        if len(f) > 5:                                         # long vanity: a sink at each given x
            for xs in f[5]: ax.add_patch(Ellipse((xs, (y0 + y1) / 2), 1.4, (y1 - y0) * .5, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
        else:
            ax.add_patch(Ellipse(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) * .55, (y1 - y0) * .5, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
    elif k in ("counter", "sink", "range", "ref", "wd", "furn", "bed", "island", "dw"):
        x0, y0, x1, y1 = f[1:5]
        lab = {"counter": "", "sink": "sink", "range": "range", "ref": "REF", "wd": "W/D", "furn": "F", "bed": "queen", "island": "island", "dw": "DW"}[k]
        ec = {"furn": MECH, "bed": "#b9a77f"}.get(k, FXE); fc = {"furn": "#f3e9f7", "bed": "#fbf5ea"}.get(k, "white")
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fc, ec=ec, lw=.5, zorder=5.8 if k in ("counter", "bed") else 6))
        if lab: ax.text((x0 + x1) / 2, (y0 + y1) / 2, lab, fontsize=3.6, color=ec, ha="center", va="center", zorder=6.2,
                        rotation=90 if (y1 - y0) > 1.6 * (x1 - x0) and k != "furn" else 0)
        if k == "range":
            for dx in (-.5, .5):
                for dy in (-.4, .4): ax.add_patch(Circle(((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy), .3, fill=False, ec=FXE, lw=.4, zorder=6.1))
    elif k == "wh":
        x, y = f[1:3]; ax.add_patch(Circle((x, y), 1.0, fill=False, ec=MECH, lw=.5, ls=(0, (2, 1.5)), zorder=5.9))   # 24 in. pan
        ax.add_patch(Circle((x, y), .92, fc="#f3e9f7", ec=MECH, lw=.6, zorder=6)); ax.text(x, y, "WH\n50 gal", fontsize=3.4, color=MECH, ha="center", va="center", zorder=6.2)
    elif k == "panel":
        x0, y0, x1, y1 = f[1:5]; ax.plot([x0, x1], [y0, y1], color="#123a6b", lw=3.2, solid_capstyle="butt", zorder=6.5)
        if len(f) > 5:                                         # its tag and its 30 x 36 in. working space (NEC 110.26)
            tag, ws = f[5], f[6]
            if ws: ax.add_patch(Rectangle(ws[:2], ws[2] - ws[0], ws[3] - ws[1], fill=False, ec="#123a6b", lw=.5, ls=(0, (2, 1.5)), zorder=6.6))
            ax.text(x0 + (.42 if x0 < 15 else .42), (y0 + y1) / 2, tag, fontsize=4.0, color="#123a6b", fontweight="bold", ha="left", va="center",
                    rotation=90, zorder=7)


SHEETS = [("D-101", "B", "Basement (part of the first-floor flat): layout", "Front building · basement"),
          ("D-102", "1", "First-floor flat: layout", "Front building · first-floor flat"),
          ("D-103", "2", "Second-floor flat: layout", "Front building · second-floor flat")]

HEAD = ("Layout", ["Owner-approved (draft 12) with the QC", "round 1 fixes. Not for building yet."])
NOTES = {
    "B": [HEAD,
          ("This level", ["Part of the first-floor flat (2 units):", "the city accepts it with its own outside",
                          "door and no inside stair (owner, 2 Dec", "2026): get that in writing.",
                          "1 bedroom, 1 bath (7'-6\" x 5'-0\", the tub", "wall to wall), living and kitchen, in the",
                          "scanned north half (about 450 sf).",
                          "One storage room, 7'-2\" x 9'-3\", its door", "(opening out) from the living room.",
                          "F-1 and WH-1 in the first-floor mech.", "closet serve this level too: a zone",
                          "damper (in the duct above the storage)", "and its own thermostat; shut-offs.",
                          "SP-B and the water shut-offs on the", "bedroom wall by the storage, 30 x 36 in.",
                          "kept clear. Smoke and CO alarms.", "Chimney removed, basement to roof."]),
          ("Verify", ["Ceiling 7 ft min. (IRC R305; beams and", "ducts to 6'-4\"); scan says 7'-7\": tape it.",
                      "Egress window and well (drawn).", "No windows in the living room: fans.",
                      "Dry walls and floor; radon test. Sewer", "depth (an ejector?). The south half and",
                      "the scan's placement (U8, U9)."])],
    "1": [HEAD,
          ("This level", ["Full gut. 2 bedrooms, 2 baths, each", "bath private to its bedroom; 5 ft tubs.",
                          "Bath 1 takes the old stair (storage)", "and 1'-6\" of bedroom 1.",
                          "Bath 2 and the stacked W/D (3'-0\" deep", "closet, opens to the kitchen) are on the",
                          "east wall; a linen closet behind it.", "The hall is open to the kitchen.",
                          "The east recess (under the floor above)", "is closed in: a new outside wall.",
                          "Kitchen: U-shaped counters and a", "dishwasher; no island (9 ft deep).",
                          "Mech. closet (old bath), front flush with", "the fridge: F-1 (14 in.), WH-1 (50 gal),",
                          "vented through the south wall; they also", "serve the basement (same flat).",
                          "2 units (IRC): 1-hr floor to the flat above", "(R302.3). Smoke and CO alarms."]),
          ("Verify", ["Room sizes are from the phone scan.", "Entrance door 2'-6\" (existing): the city", "to accept it (IRC R311.2 asks 32 in.).",
                      "EX-202: a 2'-8\" opening in the west wall", "at the living room. The gap in the north",
                      "wall (U5); what is in the east recess.", "Walls out along the middle may carry",
                      "the floor above: beams by an engineer."])],
    "2": [HEAD,
          ("This level", ["Full gut. Same plan as the first floor:", "the baths, kitchen sink, laundry and",
                          "mech. closet sit over the first floor's.", "5 ft tubs in both baths.",
                          "No coat closet: that corner is living room.",
                          "Bedroom 2: 6'-3\" closet and the corner", "beside it, as below.",
                          "Sink under the window's south end (it", "stacks over the first floor's).",
                          "Entrance in the south wall (outside stair).",
                          "Mech. closet: F-2 (14 in.), WH-2 (50 gal),", "vented through the south wall.",
                          "Smoke and CO alarms."]),
          ("Verify", ["Room sizes are from the phone scan.", "Entrance door 2'-5\" (existing): the city", "to accept it (IRC R311.2 asks 32 in.).",
                      "The outside stair and its landing: draw", "from a site measure."])],
}

def main():
    sx.KIND[:] = ["LAYOUT · OWNER-APPROVED", "FULL GUT · 2 UNITS"]
    sx.ISSUE2[:] = ["LAYOUT · 2 DEC 2026 · QC FIXES"]
    sx.LEGEND[:] = ["Scale 1/4 in. = 1 ft on 11 x 17 · grey = today's walls"]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", "Layout from a phone scan, for the owner to review.\nSizes approximate; structure not checked."]
    out = os.path.join(HERE, "drawings", "441-Baird_Layout-Draft.pdf")
    with PdfPages(out) as pdf:
        for number, fl, title, sub in SHEETS:
            fig, bg = sx.sheet(number, title, "441 Baird St", sub, NOTES[fl])
            ax = sx.axes(fig, 1.2, 1.6, (-2.0, 33.0), (0.7, 33.7) if fl == "B" else (-1.5, 31.5), 4.0)   # basement: room for the egress well
            draw(ax, fl, basement() if fl == "B" else flat(fl))
            bg.text(0.7, 10.3, title.upper(), fontsize=10, fontweight="bold", color=INK, va="center")
            bg.text(0.7, 10.05, "Owner-approved layout with the QC fixes. Sizes are clear, between finished inside faces, from the phone scan (about \u00b1 2 in.). "
                    "Grey = today's walls; dark = proposed.", fontsize=6.6, color=GREY, va="center")
            sx.save(fig, number, pdf)
    print("wrote", out)


if __name__ == "__main__":
    main()
