"""441 Baird St: SAMPLE sheets for the plumbing trades, to pick a drawing style from. Not a design.

X-1  water: hot and cold on their own plan
X-2  drains and vents on their own plan
X-3  gas: the closet enlarged, a diagram of both apartments, the sizing table
X-4  a riser diagram (drains and vents of one bath group, drawn in the air)
X-5  everything on one plan, as 390's plumbing set, to compare

All five are drawn on today's first-floor layout (D-102) with a first-pass routing, so the sheets look like the real thing; nothing here
is checked or sized for building. Drawn frame: x west, y south; true north is down the sheet.   python3 b441_samples.py"""
import math
import os
import sys

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, Polygon as MPoly, Rectangle
from matplotlib.text import Text
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
import b441_m as m  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_mr as mr  # noqa: E402
import sheetx as sx  # noqa: E402

INK, GREY = m.INK, m.GREY
COLD, HOT, DRN, VNT, GAS, PAN = "#1f5fbf", "#c62828", "#22262c", "#2e7d32", "#b06a00", "#6a2c91"
F_IN, WH_IN = 40, 62                                # kBtu/h: each furnace, each water heater (MB-001)
GASCAP = {40: (81, 170, 320), 50: (72, 151, 284), 60: (65, 137, 257)}   # IFGC Table 402.4(2): cfh for 1/2, 3/4, 1 in. Sch. 40 pipe, 0.5 in. w.c. drop

# ---------------------------------------------------------------------------------------------- where things are (first floor, ft)
CL = mr.CLOSET; WH = mr.WH["1"]; FU = mr.FURN["1"]
S1 = (23.36, 15.45)                                 # drain stack in the wall between the closet and bath 2
S2 = (11.3, 15.2)                                   # bath 1's drop into the basement ceiling
RIS = (20.45, 15.45)                                # cold water up from the basement shut-offs
GR = (20.45, 17.55)                                 # gas up from the basement
FD = (22.9, 15.05)                                  # funnel drain in the closet
WB = (19.36, 6.0)                                   # washer box, on the laundry's inside (west) wall
B2 = dict(lav=(24.52, 15.6), wc=(26.85, 15.78), tub=(29.36, 15.5), wall=14.62)
B1 = dict(lav=(10.55, 11.8), wc=(7.7, 11.96), tub=(5.15, 11.6), wall=10.8)
SINK = (29.6, 11.4)


def setup():
    sx.KIND[:] = ["TRADE SHEET SAMPLES · 441", "PICK A STYLE · NOT A DESIGN"]
    sx.ISSUE2[:] = ["SAMPLES · 3 DEC 2026"]
    sx.WARN[:] = ["SAMPLE · STYLE ONLY", "Drawn on today's first floor to show how the sheet\nwould look. First-pass routing: not checked, not sized."]


def sheet(number, title, notes):
    sx.LEGEND[:] = ["Sample · today's first-floor layout (D-102) · north down"]
    return sx.sheet(number, title, "441 Baird St", "Front building · first-floor flat (Apt A)", notes)


def plan(fig):
    ax = sx.axes(fig, .75, 1.05, (-2.0, 33.0), (-1.5, 31.5), 4.0)
    hard = m.base(ax, "1"); m.north_arrow(ax, 31.6, 27.0)
    return ax, hard


def run(ax, pts, col, lw, ls="-", z=9.0):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=lw, ls=ls, zorder=z, solid_capstyle="round", solid_joinstyle="round", dash_capstyle="butt")
    return LineString(pts).buffer(.12)


def off(pts, dx, dy):
    return [(p[0] + dx, p[1] + dy) for p in pts]


def dot(ax, p, col, r=.13, fill=True, z=9.6, lw=.9):
    ax.add_patch(Circle(p, r, fc=col if fill else "white", ec=col, lw=lw, zorder=z)); return Point(p).buffer(r + .08)


def slope(ax, a, b, col=DRN):
    """A small arrow on a drain, pointing the way the water runs."""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; L = math.dist(a, b); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    ax.annotate("", xy=(mx + ux * .32, my + uy * .32), xytext=(mx - ux * .32, my - uy * .32), arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.22", color=col, lw=.01, shrinkA=0, shrinkB=0),
                zorder=9.4)


# ---------------------------------------------------------------------------------------------- the three systems
def water(ax, say=True):
    """Hot and cold: a 3/4 in. pair as the trunk, 1/2 in. to each fixture. Returns (obstacles, labels)."""
    hard = []; lab = []; g = .17; W2 = 14.54; W1 = 10.88                     # hot runs beside cold, this far apart; the two wet walls
    H = lambda pts, lw=.85: hard.append(run(ax, pts, HOT, lw, (0, (4, 1.6))))
    C = lambda pts, lw=.85: hard.append(run(ax, pts, COLD, lw))
    # the riser, the heater
    hard.append(dot(ax, RIS, COLD, .17, fill=False, lw=1.3)); ax.add_patch(Circle(RIS, .06, fc=COLD, ec="none", zorder=9.7))
    xc, xh = WH[0] + .25, WH[0] - .25
    C([RIS, (RIS[0], W2)], 1.3); C([(xc, W2), (xc, WH[1] - .5)], 1.3); H([(xh, W2 + g), (xh, WH[1] - .5)], 1.3)
    hard.append(dot(ax, (xc, 15.0), COLD, .1))                                # the heater's shut-off
    # west, in bath 2's north wall, then north inside the kitchen's base cabinets to the sink
    C([(RIS[0], W2), (30.25, W2), (30.25, SINK[1])], 1.3); H([(xh, W2 + g), (30.25 - g, W2 + g)], 1.3); H([(30.25 - g, W2 + g), (30.25 - g, SINK[1])], .85)
    for x, both in ((B2["lav"][0], True), (B2["wc"][0], False), (B2["tub"][0], True)):
        hard.append(dot(ax, (x, W2), COLD, .09))
        if both: hard.append(dot(ax, (x - .22, W2 + g), HOT, .09))
    hard.append(dot(ax, (30.25, SINK[1]), COLD, .09)); hard.append(dot(ax, (30.25 - g, SINK[1]), HOT, .09))
    # east, under the floor over the basement, then under bath 1's floor to its north wall (not in the wall panel P-1 hangs on)
    ye, xe = 15.0, 11.55; U = (0, (1.2, 1.2))
    C([(RIS[0], ye), (xe, ye)], 1.3); H([(xh, ye + g), (xe + g, ye + g)], 1.3)
    hard.append(run(ax, [(xe, ye), (xe, W1)], COLD, 1.3, U)); hard.append(run(ax, [(xe + g, ye + g), (xe + g, W1 - g)], HOT, 1.3, U))
    C([(xe, W1), (B1["tub"][0], W1)], 1.3); H([(xe + g, W1 - g), (B1["tub"][0], W1 - g)], 1.3)
    for x, both in ((B1["lav"][0], True), (B1["wc"][0], False), (B1["tub"][0], True)):
        hard.append(dot(ax, (x, W1), COLD, .09))
        if both: hard.append(dot(ax, (x + .22, W1 - g), HOT, .09))
    # the laundry: under the floor (the void over the ground), into its inside wall
    lz = [(RIS[0], W2), (19.85, W2), (19.85, WB[1]), (WB[0] + .1, WB[1])]
    hard.append(run(ax, lz, COLD, .85, (0, (1.2, 1.2)))); hard.append(run(ax, [(xh, W2 + g), (19.85 + g, W2 + g), (19.85 + g, WB[1] + g), (WB[0] + .1, WB[1] + g)], HOT, .85, (0, (1.2, 1.2))))
    ax.add_patch(Rectangle((WB[0] - .12, WB[1] - .28), .3, .75, fc="white", ec=COLD, lw=.9, zorder=9.6)); hard.append(box(WB[0] - .2, WB[1] - .35, WB[0] + .3, WB[1] + .55))
    if say:
        lab += [((RIS[0], RIS[1]), "COLD IN 3/4 in.\nup from the basement\nshut-offs (SP-B wall)", COLD), ((WH[0] + .25, 15.0), "WH-1 50 gal: shut-off\non the cold", PAN),
                ((27.6, W2), "3/4 in. hot + cold in\nbath 2's north wall", COLD), ((B2["lav"][0], W2), "lav 1/2 in. H+C", COLD), ((B2["wc"][0], W2), "WC 1/2 in. C", COLD),
                ((B2["tub"][0], W2), "tub valve 1/2 in. H+C\n(pressure-balance)", COLD), ((30.15, 12.9), "1/2 in. H+C inside the base\ncabinets, not in the outside wall", COLD),
                ((30.15, SINK[1]), "sink 1/2 in. H+C;\ndishwasher off the hot stop", COLD), ((16.0, ye), "3/4 in. hot + cold under the floor\n(basement ceiling), insulated", COLD),
                ((xe, 13.2), "3/4 in. H+C under bath 1's floor (dotted),\nthen in its north wall: clear of panel P-1", COLD), ((B1["lav"][0], W1), "lav 1/2 in. H+C", COLD), ((B1["wc"][0], W1), "WC 1/2 in. C", COLD),
                ((B1["tub"][0], W1), "tub valve 1/2 in. H+C", COLD), ((19.9, 10.0), "1/2 in. H+C under the floor over SOLID\nGROUND (dotted): insulate, keep it warm", COLD),
                ((WB[0], WB[1] + .2), "washer box: 1/2 in. H+C,\nhammer arrestors", COLD)]
    return hard, lab


def drains(ax, say=True):
    """Drains below the floor (solid, with the way they fall) and vents in the walls (green dashes)."""
    hard = []; lab = []
    D = lambda pts, lw: hard.append(run(ax, pts, DRN, lw, z=8.8))
    V = lambda pts: hard.append(run(ax, pts, VNT, .8, (0, (3, 1.6)), z=8.9))
    def stack(p, t):
        ax.add_patch(Circle(p, .26, fc="white", ec=DRN, lw=1.5, zorder=9.6)); ax.add_patch(Circle(p, .1, fc=DRN, ec="none", zorder=9.7)); hard.append(Point(p).buffer(.34))
    def fx(p): hard.append(dot(ax, p, DRN, .14, fill=False, lw=1.0))
    def vent(p): hard.append(dot(ax, p, VNT, .1))
    y2 = B2["wc"][1]
    # bath 2: tub (its own vent) -> WC (wet vented by the tub's drain) -> lav -> S1
    D([(B2["tub"][0], B2["tub"][1]), (B2["tub"][0], y2), (B2["wc"][0], y2)], 1.5); D([(B2["wc"][0], y2), (S1[0], y2), S1], 2.3)
    D([(B2["lav"][0], B2["wall"]), (B2["lav"][0], y2)], 1.5); D([B2["lav"], (B2["lav"][0], B2["wall"])], 1.0)
    for k in ("lav", "wc", "tub"): fx(B2[k])
    slope(ax, (28.6, y2), (27.4, y2)); slope(ax, (26.0, y2), (25.0, y2))
    V([(B2["tub"][0], B2["tub"][1]), (B2["tub"][0] - .5, B2["tub"][1]), (B2["tub"][0] - .5, B2["wall"] + .02)]); vent((B2["tub"][0] - .5, B2["wall"])); vent((B2["lav"][0], B2["wall"]))
    V([(B2["tub"][0] - .5, B2["wall"] - .12), (S1[0], B2["wall"] - .12), (S1[0], S1[1] - .3)])
    # the kitchen sink: its own 2 in. to S1, clear of the bath's wet vent
    kx = 30.2; ky = 15.1
    D([SINK, (kx, SINK[1]), (kx, ky), (S1[0] + .3, ky), (S1[0] + .3, S1[1] - .05)], 1.5); fx(SINK); slope(ax, (kx, 13.4), (kx, 14.0)); slope(ax, (27.6, ky), (26.6, ky))
    # the closet's funnel drain
    D([FD, (S1[0] - .05, FD[1]), (S1[0] - .05, S1[1] - .2)], 1.0); ax.add_patch(Circle(FD, .2, fc="white", ec=DRN, lw=1.0, zorder=9.6)); ax.add_patch(Circle(FD, .09, fc="white", ec=DRN, lw=.8, zorder=9.7))
    hard.append(Point(FD).buffer(.28)); stack(S1, "S1")
    # bath 1: over solid ground, so its branch runs south in the floor to a drop over the basement
    y1 = B1["wc"][1]
    D([B1["tub"], (B1["tub"][0], y1), (B1["wc"][0], y1)], 1.5); D([(B1["wc"][0], y1), (S2[0], y1), S2], 2.3)
    D([(B1["lav"][0], B1["wall"]), (B1["lav"][0], y1)], 1.5); D([B1["lav"], (B1["lav"][0], B1["wall"])], 1.0)
    for k in ("lav", "wc", "tub"): fx(B1[k])
    slope(ax, (6.0, y1), (7.0, y1)); slope(ax, (8.6, y1), (9.6, y1)); slope(ax, (S2[0], 13.0), (S2[0], 14.0))
    V([B1["tub"], (B1["tub"][0] + .5, B1["tub"][1]), (B1["tub"][0] + .5, B1["wall"] - .02)]); vent((B1["tub"][0] + .5, B1["wall"])); vent((B1["lav"][0], B1["wall"]))
    V([(B1["tub"][0] + .5, B1["wall"] + .12), (B1["lav"][0], B1["wall"] + .12)]); stack(S2, "S2")
    # the laundry: a standpipe in its inside wall, to the old bath's drain under it
    D([(WB[0] + .1, WB[1] + 1.0), (WB[0] + .1, 2.2), (17.2, 2.2)], 1.5); fx((WB[0] + .1, WB[1] + 1.0)); slope(ax, (WB[0] + .1, 4.6), (WB[0] + .1, 3.6))
    ax.add_patch(Rectangle((16.75, 1.75), .9, .9, fc="white", ec=DRN, lw=1.0, ls=(0, (2, 1.4)), zorder=9.6)); hard.append(box(16.6, 1.6, 17.8, 2.8))
    vent((WB[0] + .1, WB[1] + 1.45))
    if say:
        lab += [(S1, "S1: 3 in. stack down to the basement,\nup as the vent through the roof", DRN), (B2["wc"], "WC 3 in., flange\n12 in. off the wall", DRN),
                (B2["tub"], "tub 1-1/2 in. trap,\n2 in. drain", DRN), (B2["lav"], "lav 1-1/4 in. trap,\n2 in. drain in the wall", DRN),
                ((27.0, B2["wall"] - .12), "vents 1-1/2 in. in the wall, joined 42 in.\nabove the floor, then into S1's vent", VNT),
                ((kx, 12.6), "kitchen sink + dishwasher: 2 in. below the floor,\nits own way to S1 (vent or AAV at the sink)", DRN),
                (FD, "FD: funnel drain 2 in. (pan,\nrelief pipe, condensate)", DRN), (S2, "S2: 3 in. drop into the\nbasement ceiling", DRN),
                ((S2[0], 13.4), "3 in. in the floor over SOLID GROUND:\n1/4 in. per ft, so 3-1/4 in. of fall is needed here", DRN), (B1["wc"], "WC 3 in.", DRN),
                (B1["tub"], "tub 2 in.", DRN), (B1["lav"], "lav 2 in.", DRN), ((8.0, B1["wall"] + .12), "vents 1-1/2 in. in bath 1's north wall, up to the roof", VNT),
                ((17.2, 2.2), "the old bath's drain, under the floor:\nscope it with a camera before reuse", DRN), ((WB[0] + .1, WB[1] + 1.0), "washer standpipe 2 in.,\ntrap and vent in the wall", DRN)]
    return hard, lab


def gas(ax, say=True, k=1.0):
    hard = [dot(ax, GR, GAS, .17 * k, fill=False, lw=1.3)]; ax.add_patch(Circle(GR, .06 * k, fc=GAS, ec="none", zorder=9.7)); lab = []
    G = lambda pts, lw=1.1: hard.append(run(ax, pts, GAS, lw, (0, (5, 1.4, 1, 1.4))))
    G([GR, (GR[0], FU[1] - .25), (FU[0] + .5, FU[1] - .25), (FU[0] + .5, FU[1] + .1)]); G([GR, (GR[0], WH[1] + .9), (WH[0] - .55, WH[1] + .9), (WH[0] - .55, WH[1] + .55)])
    for p in ((FU[0] + .5, FU[1] - .25), (WH[0] - .55, WH[1] + .9)): hard.append(dot(ax, p, GAS, .1 * k))
    if say:
        lab += [(GR, "GAS up from the basement:\n3/4 in., 102,000 Btu/h", GAS), ((FU[0] + .5, FU[1] - .25), "F-1: 1/2 in., cock,\nunion, drip leg", GAS),
                ((WH[0] - .55, WH[1] + .9), "WH-1: 1/2 in., cock,\nunion, drip leg", GAS)]
    return hard, lab


class Tags(m.Placer):
    """The sheet placer, stricter: every label that is not right beside its point gets a leader, and the leader may cross no other
    label or leader (and, if it can be helped, no other pipe)."""
    def __init__(self, fig, ax, hard, pipes):
        super().__init__(fig, ax, list(hard) + list(pipes)); self.pipes = unary_union(pipes)

    def put(self, p, txt, col, fs=4.9, r0=.6, rmax=9.0, near=.25, bold=False):
        x, y = p; self.n += 1; gid = f"L{self.n}"; P0 = Point(p)
        t = self.ax.text(x, y, txt, fontsize=fs, color=col, ha="center", va="center", fontweight="bold" if bold else "normal", zorder=14, path_effects=m.HALO, linespacing=1.1, gid=gid)
        for strict in (True, False):
            for r_ in np.arange(r0, rmax, .2):
                for ang in range(0, 360, 15):
                    c = (x + r_ * math.cos(math.radians(ang)), y + r_ * math.sin(math.radians(ang))); t.set_position(c); bb = self.bbox(t)
                    if not self.ok(bb): continue
                    ln = None
                    if bb.distance(P0) > near:
                        e = bb.exterior.interpolate(bb.exterior.project(P0)); ln = LineString([(e.x, e.y), p])
                        if any(ln.intersects(o) for o in self.soft) or any(ln.intersects(o) for o in self.leaders): continue
                        if strict and ln.difference(P0.buffer(.4)).intersects(self.pipes): continue
                        self.ax.plot([e.x, x], [e.y, y], color=col, lw=.35, zorder=13.5, gid=gid); self.ax.add_patch(Circle(p, .05, fc=col, ec="none", zorder=13.6, gid=gid))
                        self.leaders.append(ln.buffer(.03))
                    self.soft.append(bb); return c
        t.remove(); print(f"   no clear spot for '{txt[:30]}'")


def place(fig, ax, hard, pipes, labels, fs=4.9):
    P = Tags(fig, ax, hard, pipes)
    for p, t, col in labels: P.put(p, t, col, fs=fs)
    return P


# ---------------------------------------------------------------------------------------------- the side of each sheet
def legend(bg, x, y, rows, title="LEGEND"):
    m.h2(bg, x, y, title, 6.4); y -= .24
    for kind, t in rows:
        if kind in ("cold", "hot", "drain3", "drain2", "vent", "gas", "under"):
            col, lw, ls = {"cold": (COLD, 1.3, "-"), "hot": (HOT, 1.3, (0, (4, 1.6))), "drain3": (DRN, 2.3, "-"), "drain2": (DRN, 1.5, "-"), "vent": (VNT, .8, (0, (3, 1.6))),
                           "gas": (GAS, 1.1, (0, (5, 1.4, 1, 1.4))), "under": (COLD, .85, (0, (1.2, 1.2)))}[kind]
            bg.plot([x, x + .5], [y, y], color=col, lw=lw, ls=ls)
        elif kind == "stack": bg.add_patch(Circle((x + .25, y), .075, fc="white", ec=DRN, lw=1.3)); bg.add_patch(Circle((x + .25, y), .028, fc=DRN, ec="none"))
        elif kind == "fx": bg.add_patch(Circle((x + .25, y), .045, fc="white", ec=DRN, lw=1.0))
        elif kind == "vdot": bg.add_patch(Circle((x + .25, y), .032, fc=VNT, ec="none"))
        elif kind == "stop": bg.add_patch(Circle((x + .25, y), .03, fc=COLD, ec="none"))
        elif kind == "riser": bg.add_patch(Circle((x + .25, y), .055, fc="white", ec=COLD, lw=1.2)); bg.add_patch(Circle((x + .25, y), .02, fc=COLD, ec="none"))
        elif kind == "fall":
            bg.plot([x, x + .3], [y, y], color=DRN, lw=1.5); bg.annotate("", xy=(x + .42, y), xytext=(x + .08, y), arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.22", color=DRN, lw=.01, shrinkA=0, shrinkB=0))
        for i, ln in enumerate(t.split("\n")): bg.text(x + .68, y - i * .13, ln, fontsize=5.2, color=INK, va="center")
        y -= .2 + .13 * t.count("\n")
    return y


def table(bg, x, y, hdr, rows, widths, fs=5.0, rh=.17):
    xs = [x] + [x + sum(widths[:i + 1]) for i in range(len(widths))]
    bg.add_patch(Rectangle((x, y - rh), xs[-1] - x, rh, fc="#eef1f4", ec="none"))
    for i, h in enumerate(hdr): bg.text(xs[i] + .05, y - rh / 2, h, fontsize=fs, fontweight="bold", color=INK, va="center")
    yy = y - rh
    for r in rows:
        for i, c_ in enumerate(r): bg.text(xs[i] + .05, yy - rh / 2, str(c_), fontsize=fs, color=INK, va="center")
        yy -= rh; bg.plot([x, xs[-1]], [yy, yy], color="#c9ced4", lw=.3)
    bg.add_patch(Rectangle((x, yy), xs[-1] - x, y - yy, fill=False, ec=INK, lw=.5))
    return yy


WX = 9.85                                           # where the side column of each sheet starts (in.)


def x1(pdf):
    notes = [("Sample X-1", ["WATER on its own plan: cold in blue,", "hot in red dashes, the trunk thick and", "the branches thin."]),
             ("What the real sheet carries", ["Every pipe's size and where it runs", "(wall, ceiling below, under the floor),", "every shut-off, the heater's piping,", "a fixture table. One sheet per level."]),
             ("Why separate", ["The plumber roughs water in after", "the drains. On its own sheet nothing", "hides it, and the pipes over solid", "ground (freeze) stand out."])]
    fig, bg = sheet("X-1", "Sample: water, hot and cold", notes)
    m.head(bg, "Sample X-1 · Water: hot and cold on their own plan", "First-pass routing on today's first floor, to show the style. Each label says the pipe's size and where it runs.")
    ax, hard = plan(fig); h, lab = water(ax); place(fig, ax, hard, h, lab)
    y = legend(bg, WX, 9.55, [("cold", "Cold water, PEX (thick 3/4 in., thin 1/2 in.)"), ("hot", "Hot water, PEX (thick 3/4 in., thin 1/2 in.)"), ("under", "Under the floor over solid ground"),
                              ("riser", "Riser from the level below"), ("stop", "Fixture stop or shut-off")])
    m.h2(bg, WX, y - .15, "FIXTURES (SAMPLE)", 6.4)
    table(bg, WX, y - .32, ["Fixture", "Cold", "Hot", "Note"], [["Lavatory", "1/2", "1/2", "stops at the wall"], ["Water closet", "1/2", "", "stop at the wall"], ["Tub / shower", "1/2", "1/2", "pressure-balance valve"],
                                                                ["Kitchen sink", "1/2", "1/2", "dishwasher off the hot"], ["Washer box", "1/2", "1/2", "hammer arrestors"], ["Water heater", "3/4", "3/4", "shut-off, expansion tank"]],
          [1.05, .42, .42, 1.5])
    m.sx.save(fig, "X-1", pdf)


def x2(pdf):
    notes = [("Sample X-2", ["DRAINS AND VENTS on their own plan:", "drains black with the way they fall,", "vents in green dashes, stacks ringed."]),
             ("What the real sheet carries", ["Every drain's size and slope, where", "it drops, cleanouts, every vent and", "where it joins, the roof vents, a", "fixture-unit table. One per level."]),
             ("Why separate", ["Drains are the first pipes in and the", "ones that cannot bend round things:", "they need fall. Where the floor is over", "solid ground that decides the layout."])]
    fig, bg = sheet("X-2", "Sample: drains and vents", notes)
    m.head(bg, "Sample X-2 · Drains and vents on their own plan", "First-pass routing on today's first floor, to show the style. Drains run below this floor; vents rise in the walls.")
    ax, hard = plan(fig); h, lab = drains(ax); place(fig, ax, hard, h, lab)
    y = legend(bg, WX, 9.55, [("drain3", "Drain 3 in., below the floor (PVC)"), ("drain2", "Drain 2 in. or 1-1/2 in., below the floor"), ("fall", "The way it falls: 1/4 in. per ft"), ("vent", "Vent, in the wall"),
                              ("stack", "Stack or drop to the level below"), ("fx", "Fixture's drain (trap)"), ("vdot", "Vent rises here")])
    m.h2(bg, WX, y - .15, "FIXTURES (SAMPLE)", 6.4)
    table(bg, WX, y - .32, ["Fixture", "Trap", "Drain", "Vent", "Units"], [["Water closet", "", "3", "2", "3"], ["Lavatory", "1-1/4", "2", "1-1/2", "1"], ["Tub / shower", "1-1/2", "2", "1-1/2", "2"],
                                                                         ["Kitchen sink + DW", "1-1/2", "2", "1-1/2", "2"], ["Washer standpipe", "2", "2", "1-1/2", "2"], ["Funnel drain", "2", "2", "1-1/2", "2"]],
          [1.3, .5, .5, .55, .5])
    m.sx.save(fig, "X-2", pdf)


def x3(pdf):
    notes = [("Sample X-3", ["GAS on one sheet for the whole house:", "the closet enlarged, a diagram of both", "apartments, the sizing table."]),
             ("What the real sheet carries", ["Meter to every appliance: sizes,", "lengths, loads, shut-offs, drip legs,", "the pressure test. Ranges and dryers", "are electric: gas goes to the two", "closets only."]),
             ("Why separate", ["Four appliances, one fitter, its own", "permit and pressure test. One sheet", "does it; it need not ride on every", "floor's plan."]),
             ("Assumed here", ["One meter per apartment and where", "they stand: NOT known for 441. The", "lengths are placeholders."])]
    fig, bg = sheet("X-3", "Sample: gas", notes)
    m.head(bg, "Sample X-3 · Gas: one sheet for the whole house", "Left: Apt A's closet enlarged. Right: a diagram of both apartments and the sizing. Lengths are placeholders until the meters are found.")
    m.h2(bg, .75, 9.62, "1  APT A'S MECH. CLOSET, ENLARGED", 6.4); bg.text(.75, 9.44, "1 in. = 1 ft · Apt B's closet above is the same", fontsize=4.8, color=GREY, va="center")
    ax = sx.axes(fig, .75, 1.6, (18.6, 24.6), (13.7, 21.2), 1.0); hard = m.base(ax, "1")
    for t in list(ax.texts):                                                  # the base plan's words outside this window
        x_, y_ = t.get_position()
        if not (18.6 < x_ < 24.6 and 13.7 < y_ < 21.2): t.remove()
    h, lab = gas(ax, k=.45); P = Tags(fig, ax, hard, h)
    for p, t, col in lab: P.put(p, t, col, fs=5.4, r0=.3, rmax=3.0, near=.1)
    P.label((FU[0] + 1.2, FU[1] + .6), "FURNACE F-1\n40,000 Btu/h", PAN, r0=0, fs=5.2, bold=True); P.label((WH[0] + .1, WH[1] - .1), "WH-1\n62,000 Btu/h", PAN, r0=0, fs=5.2, bold=True)
    # ---- the diagram
    X0 = 7.6; Y0 = 9.62; m.h2(bg, X0, Y0, "2  DIAGRAM: BOTH APARTMENTS (NOT TO SCALE)", 6.4)
    def pipe(pts, lw=1.3): bg.plot([p[0] for p in pts], [p[1] for p in pts], color=GAS, lw=lw, ls=(0, (5, 1.4, 1, 1.4)), solid_capstyle="round")
    def app(x, y, t, b):
        bg.add_patch(Rectangle((x - .42, y - .2), .84, .4, fc="#f4ecfa", ec=PAN, lw=.8)); bg.text(x, y + .05, t, fontsize=5.4, fontweight="bold", color=PAN, ha="center", va="center")
        bg.text(x, y - .1, b, fontsize=4.4, color=PAN, ha="center", va="center")
    def cock(x, y): bg.add_patch(MPoly([(x - .07, y + .05), (x + .07, y - .05), (x + .07, y + .05), (x - .07, y - .05)], closed=True, fc="white", ec=GAS, lw=.8, zorder=5))
    rows = []
    for i, (apt, fl, run_, yy) in enumerate((("B", "second floor", 50, 8.3), ("A", "first floor", 40, 6.2))):
        k = "2" if apt == "B" else "1"; xm = X0 + .45
        bg.add_patch(Rectangle((xm - .3, yy - .25), .6, .5, fc="white", ec=GAS, lw=1.0)); bg.text(xm, yy, f"METER\n{apt}", fontsize=5.0, fontweight="bold", color=GAS, ha="center", va="center", linespacing=1.1)
        xt = X0 + 3.0; pipe([(xm + .3, yy), (xt, yy)], 1.6); cock(xm + .6, yy)
        pipe([(xt, yy), (xt, yy + .55), (xt + 1.0, yy + .55)], 1.0); pipe([(xt, yy), (xt, yy - .55), (xt + 1.0, yy - .55)], 1.0)
        for dy, nm, b in ((.55, f"F-{k}", f"{F_IN},000 Btu/h"), (-.55, f"WH-{k}", f"{WH_IN},000 Btu/h")):
            cock(xt + .45, yy + dy); app(xt + 1.42, yy + dy, nm, b); bg.text(xt + .45, yy + dy + .14, "1/2 in.", fontsize=4.8, color=GAS, ha="center", va="center")
        bg.text((xm + xt) / 2 + .3, yy + .14, f"3/4 in. · {F_IN + WH_IN},000 Btu/h", fontsize=5.0, color=GAS, ha="center", va="center", fontweight="bold")
        bg.text((xm + xt) / 2 + .3, yy - .14, f"to Apt {apt}'s closet, {fl}: longest run {run_} ft (ASSUMED)", fontsize=4.6, color=GREY, ha="center", va="center")
        cap = GASCAP[run_]
        rows += [[f"Apt {apt} trunk", f"{F_IN + WH_IN}", f"{run_} ft", "3/4", f"{cap[1]}"], [f"F-{k} branch", f"{F_IN}", f"{run_} ft", "1/2", f"{cap[0]}"], [f"WH-{k} branch", f"{WH_IN}", f"{run_} ft", "1/2", f"{cap[0]}"]]
    bg.text(X0, 5.2, "Each appliance: a gas cock, a union and a drip leg within reach, in the closet.", fontsize=5.0, color=INK, va="center")
    m.h2(bg, X0, 4.75, "3  SIZING (SAMPLE)", 6.4)
    yb = table(bg, X0, 4.58, ["Section", "Load, cu ft/h", "Longest run", "Pipe, in.", "Carries, cu ft/h"], rows, [1.25, .95, .95, .75, 1.15])
    bg.text(X0, yb - .16, "Longest-run method, IFGC Table 402.4(2): Sch. 40 steel, under 2 psi, 0.5 in. w.c. drop, 1,000 Btu per cu ft.", fontsize=4.8, color=GREY, va="center")
    m.sx.save(fig, "X-3", pdf)


def x4(pdf):
    notes = [("Sample X-4", ["A RISER DIAGRAM: the drains and", "vents of bath 2, the kitchen sink and", "the closet's drain, drawn in the air", "as a plumber sketches them."]),
             ("What it is for", ["A plan cannot show height. This", "shows what joins what, in what order,", "and how high each vent ties in: the", "sheet an inspector asks for."]),
             ("Pick", ["One per stack, added to the drain", "plans (my advice), or left out."])]
    fig, bg = sheet("X-4", "Sample: riser diagram", notes)
    m.head(bg, "Sample X-4 · Riser diagram: one stack's drains and vents", "Not to scale. The same pipes as sample X-2's west half, lifted off the plan. Solid black = drains, green dashes = vents.")
    ox, oy, s = 3.4, 3.55, .58; segs = []; fig._segs = segs; boxes = []; r = fig.canvas.get_renderer(); inv = bg.transData.inverted()
    def I(x, y, z): return (ox + ((x - 23.0) * .866 - (y - 15.8) * .866) * s, oy + ((x - 23.0) * .5 + (y - 15.8) * .5) * s * .8 + z * s * .62)
    def L(pts, col, lw, ls="-"):
        q = [I(*p) for p in pts]; bg.plot(*zip(*q), color=col, lw=lw, ls=ls, solid_capstyle="round", solid_joinstyle="round", zorder=5); segs.append(LineString(q))
    def fixture(p):
        a = I(*p); bg.add_patch(Circle(a, .06, fc="white", ec=DRN, lw=1.1, zorder=7)); segs.append(Point(a).buffer(.07).exterior)
    def note(p, t, col, want=90, bold=False, far=(.3, 2.2)):
        """Words beside the point they name: the nearest spot (trying the wanted direction first) clear of every pipe and every other
        note, with a leader that crosses no pipe."""
        a = I(*p); T = bg.text(a[0], a[1], t, fontsize=5.6, color=col, ha="center", va="center", linespacing=1.15, zorder=8, fontweight="bold" if bold else "normal")
        bb = T.get_window_extent(r); (x0, y0), (x1, y1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1)); hw, hh = (x1 - x0) / 2 + .04, (y1 - y0) / 2 + .03
        for d in np.arange(far[0], far[1], .1):
            for da in (0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90, 120, -120, 150, -150, 180):
                ang = math.radians(want + da); ux, uy = math.cos(ang), math.sin(ang)
                k = d + min(hw / abs(ux) if abs(ux) > 1e-6 else 9, hh / abs(uy) if abs(uy) > 1e-6 else 9); c = (a[0] + ux * k, a[1] + uy * k)
                B = box(c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh); ld = LineString([(a[0] + ux * .09, a[1] + uy * .09), (a[0] + ux * d, a[1] + uy * d)])
                if B.bounds[0] < .8 or B.bounds[2] > 13.1 or B.bounds[1] < 1.2 or B.bounds[3] > 9.5: continue
                if any(B.intersects(g) for g in segs) or any(B.intersects(o) for o in boxes) or any(ld.intersects(g) for g in segs) or any(ld.intersects(o) for o in boxes): continue
                T.set_position(c); boxes.append(B.buffer(.03)); bg.plot([a[0], a[0] + ux * d], [a[1], a[1] + uy * d], color=col, lw=.4, zorder=6); segs.append(ld)
                return
        print(f"   X-4: no clear spot for '{t[:25]}'")
    VD = (0, (3, 1.6)); zf = -1.0; zk = -1.7; zv = 4.2; yb = 15.8; w = 14.6; sx_ = S1[0]
    lx, wx, tx = sx_ + 2.4, sx_ + 4.7, sx_ + 7.2                              # spread out along the branch: this is a diagram
    # the stack and its vent, with the levels marked on it
    L([(sx_, yb, -4.2), (sx_, yb, zv)], DRN, 2.8); L([(sx_, yb, zv), (sx_, yb, 12.4)], VNT, 1.7, VD)
    for z, t in ((0, "FIRST FLOOR"), (9.0, "SECOND FLOOR"), (-3.0, "BASEMENT CEILING")):
        a = I(sx_, yb, z); bg.plot([a[0] - 1.6, a[0] - 1.25], [a[1], a[1]], color=GREY, lw=.6); T = bg.text(a[0] - 1.66, a[1], t, fontsize=4.8, color=GREY, ha="right", va="center")
        boxes.append(box(a[0] - 2.7, a[1] - .07, a[0] - 1.2, a[1] + .07))
    # bath 2's branch under the floor: tub (2 in.) -> WC joins (3 in.) -> lav joins -> the stack
    L([(tx - .8, yb, zf), (wx, yb, zf)], DRN, 1.7); L([(wx, yb, zf), (sx_, yb, zf)], DRN, 2.8)
    L([(tx, yb, .9), (tx, yb, zf + .45), (tx - .35, yb, zf + .45), (tx - .35, yb, zf), (tx - .8, yb, zf)], DRN, 1.7); fixture((tx, yb, .9))
    L([(wx, yb, zf), (wx, yb, .9)], DRN, 2.8); fixture((wx, yb, .9))
    L([(lx, yb, zf), (lx, w, zf), (lx, w, 1.5), (lx, w + .75, 1.5), (lx, w + .75, 2.3)], DRN, 1.7); fixture((lx, w + .75, 2.3))
    # vents: off the tub's drain and up the wall, the lav's straight up; joined high in the wall and into the stack's vent
    L([(tx - .8, yb, zf), (tx - .8, w, zf + 1.0), (tx - .8, w, zv), (sx_, w, zv), (sx_, yb, zv)], VNT, 1.2, VD); L([(lx, w, 1.5), (lx, w, zv)], VNT, 1.2, VD)
    # the kitchen sink: its own 2 in. branch, lower, to the stack
    kq, kx, ks, ke = sx_ + 8.6, sx_ + 9.2, SINK[1], 13.6
    L([(kq, ks, 2.3), (kq, ks, 1.5), (kx, ks, 1.5), (kx, ks, zk), (kx, ke, zk), (sx_, ke, zk), (sx_, yb, zk)], DRN, 1.7); fixture((kq, ks, 2.3))
    L([(kx, ks, 1.5), (kx, ks, 3.6)], VNT, 1.2, VD)
    # the closet's funnel drain
    fx_ = sx_ - 1.3
    L([(fx_, yb, .5), (fx_, yb, zf + .4), (fx_ + .5, yb, zf + .4), (fx_ + .5, yb, -.3)], DRN, 1.4); L([(fx_ + .5, yb, -.3), (sx_, yb, -.3)], DRN, 1.4); fixture((fx_, yb, .5))
    note((sx_, yb, 12.4), "3 in. VENT THROUGH THE ROOF\n(up Apt B's same wall)", VNT, 15, True); note((sx_, yb, -4.2), "S1: 3 in. STACK, to the basement\nfloor and out to the sewer", DRN, -15, True)
    note((tx, yb, .9), "TUB\n1-1/2 in. trap, 2 in. drain", DRN, 100, True); note((wx, yb, .9), "WC\n3 in.", DRN, 100, True)
    note((lx, w + .75, 2.3), "LAV\n1-1/4 in. trap,\n2 in. in the wall", DRN, 150, True); note((kq, ks, 2.3), "KITCHEN SINK + DISHWASHER\n1-1/2 in. trap", DRN, 120, True)
    note((fx_, yb, .5), "FD: funnel drain 2 in.\n(heater pan, relief pipe,\ncondensate)", DRN, 120, True)
    note((sx_ + 4.0, w, zv), "vents join 42 in. above the floor\nor higher, then into the stack's vent", VNT, 110)
    note((tx - .8, w, 2.4), "tub's vent 1-1/2 in.: the tub's\n2 in. drain then vents the WC\n(wet vent)", VNT, 0)
    note((kx, ks, 3.6), "vent 1-1/2 in.\n(or an AAV under the sink)", VNT, 60)
    note((sx_ + 5.0, ke, zk), "kitchen 2 in. at 1/4 in. per ft, its own way to\nthe stack (not through the bath's wet vent)", DRN, -60)
    note((sx_ + 1.3, yb, zf), "3 in. at 1/4 in. per ft", DRN, 120); note((sx_ + 5.6, yb, zf), "2 in. at\n1/4 in. per ft", DRN, 120)
    legend(bg, WX + .6, 9.55, [("drain3", "Drain 3 in."), ("drain2", "Drain 2 in. and smaller"), ("vent", "Vent"), ("fx", "Fixture")])
    m.sx.save(fig, "X-4", pdf)


def x5(pdf):
    notes = [("Sample X-5", ["EVERYTHING ON ONE PLAN, as 390's", "plumbing set: drains, vents, hot, cold", "and gas together."]),
             ("For", ["One sheet per level instead of three.", "Shows the trades crossing each other."]),
             ("Against", ["Crowded: only sizes fit, the words go", "to keynotes. Each trade hunts for its", "own lines. 390's sheets read this way."]),
             ("My advice", ["Separate sheets (X-1, X-2, X-3) with", "a riser per stack (X-4), and no", "combined sheet."])]
    fig, bg = sheet("X-5", "Sample: all on one plan", notes)
    m.head(bg, "Sample X-5 · Everything on one plan (as 390's set), to compare", "The same pipes as X-1, X-2 and X-3 laid over each other. Only the main sizes are labelled: there is no room for more.")
    ax, hard = plan(fig); h1, _ = drains(ax, False); h2_, _ = water(ax, False); h3, _ = gas(ax, False)
    lab = [(S1, "S1 3 in.", DRN), (S2, "S2 3 in.", DRN), ((26.0, B2["wc"][1]), "3 in.", DRN), ((9.4, B1["wc"][1]), "3 in.", DRN), ((27.0, 14.54), "3/4 in. H+C", COLD), ((16.0, 15.0), "3/4 in. H+C", COLD),
           (GR, "gas 3/4 in.", GAS), ((19.9, 10.0), "1/2 in. H+C", COLD), ((30.2, 13.0), "2 in.", DRN), (RIS, "cold in 3/4 in.", COLD)]
    place(fig, ax, hard, h1 + h2_ + h3, lab)
    legend(bg, WX, 9.55, [("drain3", "Drain, below the floor"), ("vent", "Vent, in the wall"), ("cold", "Cold water"), ("hot", "Hot water"), ("gas", "Gas"), ("stack", "Stack"), ("fx", "Fixture's drain")])
    m.sx.save(fig, "X-5", pdf)


SHEETS = [("X-1", x1), ("X-2", x2), ("X-3", x3), ("X-4", x4), ("X-5", x5)]


def check(fig, number):
    """Texts that touch each other or leave the sheet (a quick self-check for these samples)."""
    fig.canvas.draw(); r = fig.canvas.get_renderer(); T = []
    for ax in fig.axes:
        for t in ax.texts:
            if t.get_text().strip(): bb = Text.get_window_extent(t, r); T.append((t.get_text().replace("\n", "|")[:30], box(bb.x0 + 1, bb.y0 + 1, bb.x1 - 1, bb.y1 - 1)))
    n = 0
    for i, (a, A) in enumerate(T):
        for b, B in T[i + 1:]:
            if A.intersects(B) and A.intersection(B).area > 2: print(f"   {number}: '{a}' touches '{b}'"); n += 1
    return n


def main(only=None):
    m.setup(); setup()
    out = os.path.join(HERE, "drawings", "441-Baird_Trade-Samples.pdf"); save = sx.save; bad = [0]
    def save2(fig, number, pdf, dpi=None):
        bad[0] += check(fig, number); save(fig, number, pdf, dpi)
    sx.save = save2
    try:
        if only:
            class NoPdf:
                def savefig(self, *a, **k): pass
            for n, fn in SHEETS:
                if n in only: print(n); fn(NoPdf())
        else:
            with PdfPages(out) as pdf:
                for n, fn in SHEETS: print(n); fn(pdf)
            print("wrote", out)
    finally:
        sx.save = save
    print("text clashes:", bad[0])


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.startswith("X-")] or None)
