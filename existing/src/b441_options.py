"""Design options for the plumbing drawings: one tall picture per option, on a made-up bathroom and utility closet (NOT this house).

Each picture shows water, drains and vents, gas and a schedule in one drawing style, so a style can be picked by number:
  1 Revit   2 AutoCAD   3 fabrication model (shop drawing)   4 colour with plain words
Writes drawings/options/Plumbing-Option-<n>.png and Plumbing-Design-Options.pdf.   python3 b441_options.py [1 2 3 4]"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Arc, Circle, Ellipse, FancyBboxPatch, Rectangle  # noqa: E402
from shapely.geometry import box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
import b441_m as m  # noqa: E402
import b441_looks as lk  # noqa: E402
import b441_samples as smp  # noqa: E402

W_IN, H_IN = 8.5, 17.0
KF = .523                                           # inches per foot on the plans
OPT = {"A": ("1", "Revit", ["Black line work. Each system has its own dash pattern, and a tag on each pipe gives its size and system.", "Hexagon tags name the fixtures; schedules are fully ruled. This matches the electrical set you picked."]),
       "B": ("2", "AutoCAD", ["Classic CAD drafting. The system's letters sit in the line itself (CW, HW, SAN, V, G), all in capitals.", "Numbered notes in hexagons on the plan, with the words in a list beside it."]),
       "C": ("3", "Fabrication model (shop drawing)", ["What a plumbing contractor's own shop drawings look like. Every pipe is drawn two-line at its real width,", "coloured by system, with each fitting, heights, dimensions and a material list."]),
       "D": ("4", "Colour, plain words", ["Colour by system in thick single lines, with labels in everyday words right on the pipes.", "The easiest to read without training; this is how the mechanical set is drawn now."])}
# ---- the made-up rooms (ft): a 5 x 8 bath, a utility closet on its left, one wet wall along the bottom
RIS, VAL, S, FD = (-3.2, .45), (-1.75, .25), (-.25, 1.0), (-1.0, .45)
YC, YH, YV = -.17, -.34, -.25                       # cold, hot and the vent header inside the wet wall
LAV, WC, TUB = (1.75, .9), (4.2, 1.0), (6.75, .65)


def room(ax, look):
    wall = unary_union([box(-3.9, -.5, 8.4, 0), box(-3.9, 5, 8.4, 5.4), box(-3.9, -.5, -3.5, 5.4), box(8, -.5, 8.4, 5.4), box(-.5, 0, 0, 5)])
    wall = wall.difference(box(2.7, 4.9, 5.0, 5.5)).difference(box(-3.0, 4.9, -1.0, 5.5))
    fl, wf, we, fe, f1, f2 = {"A": ("white", "white", "#7a7a7a", "#8c8c8c", "white", "#efefef"), "B": ("#fafafa", "#c9c9c9", "none", "#9a9a9a", "white", "#ededed"),
                              "C": ("#fafaf8", "#d3d7dc", "none", "#9aa1aa", "#edf3fb", "#f3e9f8"), "D": ("#fbfbf9", "#b7bcc3", "none", "#9aa1aa", "#edf3fb", "#f3e9f8")}[look]
    ax.add_patch(Rectangle((-3.5, 0), 11.5, 5, fc=fl, ec="none", zorder=.5)); m.patch(ax, wall, fc=wf, ec=we, lw=.7, zorder=4)
    K = dict(ec=fe, lw=.6, zorder=3)
    ax.add_patch(Rectangle((5.5, 0), 2.5, 5, fc="white", **K)); ax.add_patch(FancyBboxPatch((5.75, .25), 2.0, 4.5, boxstyle="round,pad=0,rounding_size=0.3", fc=f1, **K))          # tub
    ax.add_patch(Rectangle((3.55, 0), 1.3, .65, fc="white", **K)); ax.add_patch(Ellipse((4.2, 1.45), 1.15, 1.6, fc="white", **K))                                                     # WC
    ax.add_patch(Rectangle((.5, 0), 2.5, 1.75, fc="white", **K)); ax.add_patch(Ellipse(LAV, 1.3, .85, fc=f1, **K))                                                                  # vanity
    ax.add_patch(Circle((-2.0, 1.35), .9, fc=f2, **K)); ax.add_patch(Rectangle((-3.3, 3.3), 2.4, 1.4, fc=f2, **K))                                                                  # heater, furnace
    ax.plot([2.7, 2.7], [5.0, 2.7], color=fe, lw=.6, zorder=3); ax.add_patch(Arc((2.7, 5.0), 4.6, 4.6, theta1=270, theta2=360, color=fe, lw=.45, zorder=3))
    ax.plot([-3.0, -2.5, -2.0, -1.5, -1.0], [5.2, 4.85, 5.2, 4.85, 5.2], color=fe, lw=.6, zorder=3)


def panel(fig, bottom, xl=(-6.4, 8.7), yl=(-1.95, 5.75), left=.3, k=KF):
    ax = fig.add_axes([left / W_IN, bottom / H_IN, (xl[1] - xl[0]) * k / W_IN, (yl[1] - yl[0]) * k / H_IN]); ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_aspect("equal"); ax.axis("off")
    return ax


def arrow(ax, a, b):
    ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.16", color="black", lw=.5, shrinkA=0, shrinkB=0), zorder=13)


def strip(bg, look, y, rows, notes=None):
    """Under a panel: what the lines and marks mean in this look, and (AutoCAD) the keyed notes."""
    x = .35
    for row in rows:
        if row[0] in lk.CC: lk.pipe(bg, look, row[0], row[1], [(x, y), (x + .62, y)], k=KF, every=9, least=.2); t = row[2]
        elif row[0] == "valve": lk.valve(bg, look, (x + .31, y), k=KF * 1.3); t = row[1]
        elif row[0] in ("up", "down"): lk.updown(bg, look, (x + .31, y), row[2], row[3], up=row[0] == "up", k=KF); t = row[1]
        elif row[0] == "hex": lk.hexa(bg, look, (x + .31, y), row[2], k=KF, fs=4.6, r=.3); t = row[1]
        elif row[0] == "fall": bg.plot([x + .05, x + .58], [y, y], color="black" if look != "C" else lk.CC["SAN"][1], lw=1.2); lk.fall(bg, look, (x + .05, y), (x + .58, y), k=KF); t = row[1]
        T = lk.txt(bg, look, x + .72, y, t, fs=6, ha="left", halo=False); bb = T.get_window_extent(bg.figure.canvas.get_renderer()); x += .72 + bb.width / bg.figure.dpi + .28
    for i, s in enumerate(notes or []):
        cx, cy = .5 + (i % 2) * 4.0, y - .32 - (i // 2) * .25
        lk.hexa(bg, look, (cx, cy), str(i + 1), k=KF, fs=5.0, r=.2); lk.txt(bg, look, cx + .2, cy, s, fs=5.3, ha="left", halo=False)


def names(ax, look, items, fs=6.2):
    for p, a, c in items:
        if look == "A": lk.hexa(ax, look, p, a, fs=5.2, r=.5)
        elif look in "CD": lk.txt(ax, look, p[0], p[1], c if look == "C" else a, fs=fs, bold=True, col="#55606e")


# ---------------------------------------------------------------------------------------------- the three trades
def water(ax, look):
    P = lambda *a, **k: lk.pipe(ax, look, *a, **k); N = lambda a, p, s, sy=None: lk.note(ax, look, a, p, s, fs=6.2, sy=sy); T = lambda x, y, s, fs=6.2, **k: lk.txt(ax, look, x, y, s, fs=fs, **k)
    P("CW", "3/4", [RIS, (RIS[0], YC), (6.75, YC)]); P("CW", "3/4", [(VAL[0], YC), (VAL[0], .6)]); P("HW", "3/4", [(-2.25, .6), (-2.25, YH), (6.53, YH)])
    for x, both in ((1.9, True), (3.75, False), (6.75, True)):
        P("CW", "1/2", [(x, YC), (x, .3)]); lk.fitting(ax, look, "CW", "1/2", (x, YC), [(1, 0), (-1, 0), (0, 1)])
        if both: P("HW", "1/2", [(x - .25, YH), (x - .25, .3)]); lk.fitting(ax, look, "HW", "1/2", (x - .25, YH), [(1, 0), (-1, 0), (0, 1)])
    lk.updown(ax, look, RIS, "CW", "3/4", up=True); lk.valve(ax, look, VAL, vert=True)
    if look == "A":
        names(ax, look, [((1.75, 2.55), "L-1", ""), ((4.2, 3.0), "WC-1", ""), ((6.75, 2.8), "T-1", ""), ((-2.0, 1.55), "WH-1", "")])
        N((.3, YC), (0.0, -1.2), '3/4" CW'); N((3.0, YH), (3.3, -1.2), '3/4" HW'); N(RIS, (-5.2, 1.0), '3/4" CW UP\nFROM BELOW'); N(VAL, (-2.4, -1.25), '3/4" BALL VALVE'); N((6.62, .3), (6.5, -1.25), '1/2" CW & HW\nTO T-1')
    elif look == "B":
        for p, s, a in (((-5.2, 1.0), "1", RIS), ((1.75, 2.55), "2", (1.78, .32)), ((4.2, 3.0), "2", (3.75, .32)), ((6.75, 2.8), "3", (6.64, .32)), ((-2.4, -1.25), "4", VAL)):
            lk.hexa(ax, look, p, s, fs=5.6, r=.42); L = math.dist(p, a); arrow(ax, a, (p[0] + (a[0] - p[0]) / L * .44, p[1] + (a[1] - p[1]) / L * .44))
        T(2.6, -.95, '3/4" CW & HW IN WALL')
    else:
        names(ax, look, [((1.75, 2.75), "Sink", "LAV"), ((4.2, 2.62), "Toilet", "WC"), ((6.75, 2.8), "Tub", "TUB"), ((-2.0, 1.55), "Water\nheater", "WH-1")])
        C = look == "C"
        N((.3, YC), (0.0, -1.3), '3/4" PEX cold · in wall\ncentre +1\'-6"' if C else "Cold water, 3/4 in.,\nin the wall", "CW"); N((3.0, YH), (3.5, -1.3), '3/4" PEX hot · in wall\ncentre +1\'-10"' if C else "Hot water, 3/4 in.,\nin the wall", "HW")
        N(RIS, (-5.15, 1.0), '3/4" cold riser\nfrom below' if C else "Cold comes in here,\nup from below", "CW"); N(VAL, (-2.7, -1.3), '3/4" ball valve,\nfull port' if C else "Shut-off valve\nfor the heater", "CW")
        N((6.75, .3), (6.8, -1.3), '1/2" stub-outs,\nquarter-turn stops' if C else "1/2 in. hot + cold\nto each fixture", "CW")
        if C: lk.dim(ax, look, (0, 2.1), (1.9, 2.1), "1'-11\"", off=.2); lk.dim(ax, look, (6.75, 3.7), (8, 3.7), "1'-3\"", off=.2)


def drains(ax, look):
    P = lambda *a, **k: lk.pipe(ax, look, *a, **k); N = lambda a, p, s, sy=None: lk.note(ax, look, a, p, s, fs=6.2, sy=sy); T = lambda x, y, s, fs=6.2, **k: lk.txt(ax, look, x, y, s, fs=fs, **k)
    P("SAN", "3", [WC, (3.0, 1.0)], least=1.0); P("SAN", "3", [(3.0, 1.0), S], least=99)
    P("SAN", "2", [TUB, (TUB[0], 1.0), (6.0, 1.0)], least=99); P("SAN", "2", [(6.0, 1.0), (4.9, 1.0)], least=.9); P("SAN", "2", [(4.9, 1.0), WC], least=99); P("SAN", "2", [(LAV[0], YV), (1.2, YV), (1.2, 1.0)], every=9); P("SAN", "1-1/2", [LAV, (LAV[0], YV)], every=9); P("SAN", "2", [FD, (FD[0], 1.0), S], every=9)
    P("V", "1-1/2", [(6.3, 1.0), (6.3, YV)], every=9); P("V", "1-1/2", [(6.3, YV), (2.05, YV)]); P("V", "1-1/2", [(2.05, YV), (LAV[0], YV)], every=9)
    lk.fitting(ax, look, "SAN", "3", (1.2, 1.0), [(1, 0), (-1, 0), (0, -1)]); lk.fitting(ax, look, "SAN", "3", WC, [(1, 0), (-1, 0)]); lk.updown(ax, look, S, "SAN", "3", up=False)
    ec = "black" if look in "AB" else lk.CC["SAN"][1] if look == "C" else lk.CD["SAN"][0]
    for p in (LAV, TUB): ax.add_patch(Circle(p, .13, fc="white", ec=ec, lw=.8, zorder=11))
    ax.add_patch(Circle(WC, .2, fc="white", ec=ec, lw=.9, zorder=11)); ax.add_patch(Rectangle((FD[0] - .17, FD[1] - .17), .34, .34, fc="white", ec=ec, lw=.8, zorder=11)); ax.add_patch(Circle(FD, .09, fc="none", ec=ec, lw=.6, zorder=11.1))
    for a, b in (((3.3, 1.0), (2.5, 1.0)), ((5.0, 1.0), (4.5, 1.0))): lk.fall(ax, look, a, b)
    if look == "A":
        names(ax, look, [((1.75, 2.55), "L-1", ""), ((4.2, 3.0), "WC-1", ""), ((6.75, 2.8), "T-1", "")])
        T(2.95, 1.32, '3" SAN'); T(5.4, 1.32, '2" SAN'); T(2.4, .68, '1/4" / 12"', fs=5.4); N((4.3, YV), (4.4, -1.25), '1-1/2" V UP IN WALL TO 42" A.F.F.,\nTHEN TO 3" V STACK'); N((1.47, YV), (.6, -1.25), '2" SAN\nDN IN WALL')
        N(S, (-1.9, 2.8), '3" SAN DN\n3" V UP THRU ROOF'); N((FD[0], FD[1] - .17), (-2.4, -1.25), 'FD-1: 2" FUNNEL DRAIN')
    elif look == "B":
        for p, s, a in (((1.75, 2.55), "1", (1.75, 1.05)), ((4.2, 3.0), "2", (4.2, 1.22)), ((6.75, 2.8), "3", (6.75, .8)), ((-2.4, -1.25), "4", (FD[0], FD[1] - .17)), ((-1.9, 2.8), "5", S), ((4.4, -1.25), "6", (4.3, YV))):
            lk.hexa(ax, look, p, s, fs=5.6, r=.42); L = math.dist(p, a); arrow(ax, a, (p[0] + (a[0] - p[0]) / L * .44, p[1] + (a[1] - p[1]) / L * .44))
        T(3.35, 1.32, '3"'); T(5.0, 1.32, '2"'); T(1.6, -1.0, 'SLOPE DRAINS 1/4" PER FT')
    else:
        C = look == "C"; names(ax, look, [((.9, 2.4), "Sink", "LAV"), ((4.2, 2.62), "Toilet", "WC"), ((6.75, 2.8), "Tub", "TUB")])
        N((2.0, 1.0), (1.5, 3.9), '3" PVC · top -0\'-10"\nfalls 1/4" per ft' if C else "Main drain 3 in.,\nfalls 1/4 in. per ft", "SAN"); N((5.0, 1.0), (4.3, 4.3), '2" PVC wet vent' if C else "Tub drain 2 in.", "SAN")
        N((4.3, YV), (4.4, -1.3), '1-1/2" PVC vent in wall,\nheader at +3\'-6"' if C else "Vents 1-1/2 in. in the wall,\njoined 42 in. above the floor", "V")
        N(S, (-1.9, 2.8), '3" stack: down to\nbasement, vent to roof' if C else "Stack 3 in.: drain down,\nvent up to the roof", "SAN"); N((FD[0], FD[1] - .17), (-2.4, -1.3), '2" funnel drain' if C else "Floor drain 2 in.", "SAN")
        if C: lk.dim(ax, look, (5.15, 0), (5.15, 1.0), '12"', off=.2)


def gas(ax, look):
    N = lambda a, p, s, sy=None: lk.note(ax, look, a, p, s, fs=6.2, sy=sy); k = 1.15; ec = "black" if look in "AB" else lk.CC["G"][1] if look == "C" else lk.CD["G"][0]
    ax.add_patch(Rectangle((-5.75, 2.15), .9, .9, fc="white" if look in "AB" else "#fff4cc", ec=ec, lw=1.0, zorder=12)); lk.txt(ax, look, -5.3, 2.6, "GAS\nMETER" if look in "AB" else "Gas\nmeter", fs=5.4, bold=True, halo=False, z=13)
    lk.pipe(ax, look, "G", "3/4", [(-4.85, 2.6), (-3.2, 2.6)], k=k, every=9, least=.5)
    lk.pipe(ax, look, "G", "1/2", [(-3.2, 2.6), (-3.2, 3.05), (-2.6, 3.05), (-2.6, 3.35)], k=k, every=9, least=9); lk.pipe(ax, look, "G", "1/2", [(-3.2, 2.6), (-3.2, 2.45 - .3), (-2.6, 2.15), (-2.6, 1.9)], k=k, every=9, least=9)
    lk.fitting(ax, look, "G", "3/4", (-3.2, 2.6), [(-1, 0), (0, 1), (0, -1)], k)
    for p in ((-4.45, 2.6), (-2.9, 3.05), (-2.9, 2.15)): lk.valve(ax, look, p, k=.9)
    C = look == "C"; cap = look in "AB"
    lk.txt(ax, look, -2.1, 4.0, "F-1\n40 MBH" if cap else "Furnace\n40,000 Btu/h", fs=6.2, bold=True); lk.txt(ax, look, -1.85, 1.15, "WH-1\n40 MBH" if cap else "Water heater\n40,000 Btu/h", fs=6.2, bold=True)
    if look == "B":
        for p, s, a in (((-4.9, 4.4), "1", (-3.9, 2.62)), ((-1.3, 2.7), "2", (-2.78, 3.02)), ((-5.3, .8), "3", (-4.45, 2.5))):
            lk.hexa(ax, look, p, s, fs=5.6, r=.42); L = math.dist(p, a); arrow(ax, a, (p[0] + (a[0] - p[0]) / L * .44, p[1] + (a[1] - p[1]) / L * .44))
    else:
        N((-3.9, 2.6), (-4.9, 4.4), '3/4" G\n80 MBH' if look == "A" else '3/4" black steel\n80,000 Btu/h' if C else "Gas 3/4 in.\nfrom the meter", "G")
        N((-2.9, 3.05), (-1.45, 2.68), '1/2" G, GAS COCK,\nUNION, DRIP LEG (TYP.)' if look == "A" else '1/2" · gas cock, union,\ndrip leg at each' if C else "1/2 in. to each, with a\nshut-off beside it", "G")
        N((-4.45, 2.6), (-5.2, .8), "GAS COCK\nAT METER" if look == "A" else "Shut-off at\nthe meter", "G")


# ---------------------------------------------------------------------------------------------- one picture per option
def option(look):
    num, name, why = OPT[look]; fig = plt.figure(figsize=(W_IN, H_IN), dpi=200); fig.patch.set_facecolor("white")
    bg = fig.add_axes([0, 0, 1, 1]); bg.set_xlim(0, W_IN); bg.set_ylim(0, H_IN); bg.axis("off"); fig.canvas.draw()
    bg.add_patch(Rectangle((0, 15.72), W_IN, 1.28, fc="#1d2530", ec="none")); bg.text(.35, 16.55, f"OPTION {num}", fontsize=22, fontweight="bold", color="white", va="center")
    bg.text(2.75, 16.55, name, fontsize=15, fontweight="bold", color="#ffd166", va="center")
    for i, s in enumerate(why): bg.text(.35, 16.13 - i * .2, s, fontsize=6.9, color="white", va="center")
    H = lambda y, s: (bg.text(.35, y, s, fontsize=9.5, fontweight="bold", color="#1d2530", va="center"), bg.plot([.35, W_IN - .35], [y - .17, y - .17], color="#c9ced4", lw=.6))
    cap = look in "AB"; f = (lambda s: s) if cap else (lambda s: s.capitalize())
    # water
    H(15.45, "WATER · hot and cold"); ax = panel(fig, 11.2); room(ax, look); water(ax, look)
    strip(bg, look, 11.02, [("CW", "3/4", {"A": "CW  COLD WATER", "B": "COLD WATER", "C": "Cold, PEX", "D": "Cold water"}[look]), ("HW", "3/4", {"A": "HW  HOT WATER", "B": "HOT WATER", "C": "Hot, PEX", "D": "Hot water"}[look]),
                              ("valve", f("VALVE")), ("up", f("RISER"), "CW", "3/4")] + ([("hex", "FIXTURE TAG", "L-1")] if look == "A" else [("hex", "KEYED NOTE", "1")] if look == "B" else []),
          ['3/4" CW UP FROM BASEMENT SHUT-OFF', '1/2" CW & HW DN IN WALL TO STOPS (WC: CW ONLY)', '1/2" CW & HW TO PRESSURE-BALANCE TUB VALVE', '3/4" BALL VALVE ON CW TO WATER HEATER'] if look == "B" else None)
    # drains
    H(10.05, "DRAINS AND VENTS"); ax = panel(fig, 5.8); room(ax, look); drains(ax, look)
    strip(bg, look, 5.62, [("SAN", "3", {"A": "SAN  SANITARY", "B": "SANITARY", "C": "Drain, PVC", "D": "Drain, under the floor"}[look]), ("V", "1-1/2", {"A": "V  VENT", "B": "VENT", "C": "Vent, PVC", "D": "Vent, in the wall"}[look]),
                             ("fall", {"A": "SLOPE", "B": "FALL", "C": "Falls this way", "D": "Falls this way"}[look]), ("down", f("STACK"), "SAN", "3")],
          ['LAV: 1-1/4" TRAP, 2" SAN DN IN WALL, 1-1/2" V UP', 'WC: 3" SAN, FLANGE 12" OFF FINISHED WALL', 'TUB: 1-1/2" TRAP, 2" SAN, 1-1/2" V UP IN WALL', '2" FUNNEL DRAIN: PAN, RELIEF, CONDENSATE',
           '3" SAN STACK DN; 3" V UP THRU ROOF', 'VENTS JOIN 42" A.F.F. MIN., THEN TO V STACK'] if look == "B" else None)
    # gas, and a schedule
    H(4.5, "GAS"); bg.text(4.75, 4.5, "SCHEDULE" if look != "C" else "MATERIAL LIST", fontsize=9.5, fontweight="bold", color="#1d2530", va="center")
    ax = panel(fig, .62, (-6.4, .45), (-.6, 5.7), .3, .585); room(ax, look); gas(ax, look)
    strip(bg, look, .42, [("G", "3/4", {"A": "G  NATURAL GAS", "B": "NATURAL GAS", "C": "Gas, black steel", "D": "Gas"}[look]), ("valve", f("GAS COCK") if look != "D" else "Shut-off")])
    X = 4.75
    if look in "AB":
        y = lk.tbl(bg, look, X, 4.15, "PLUMBING FIXTURE SCHEDULE", [.5, 1.05, .42, .42, .5, .5], [["MARK", "FIXTURE", "CW", "HW", "WASTE", "VENT"], ["L-1", "LAVATORY", '1/2"', '1/2"', '2"', '1-1/2"'], ["WC-1", "WATER CLOSET", '1/2"', "-", '3"', '2"'],
                                                                                               ["T-1", "TUB / SHOWER", '1/2"', '1/2"', '2"', '1-1/2"'], ["FD-1", "FUNNEL DRAIN", "-", "-", '2"', '1-1/2"'], ["WH-1", "WATER HEATER", '3/4"', '3/4"', "-", "-"]], fs=5.4, rh=.22)
        lk.tbl(bg, look, X, y - .3, "GAS PIPE SIZING SCHEDULE", [1.05, .7, .75, .45, .44], [["SECTION", "LOAD", "RUN", "PIPE", "CAP."], ["METER TO TEE", "80 CFH", "40 FT", '3/4"', "170"], ["F-1 BRANCH", "40 CFH", "40 FT", '1/2"', "81"],
                                                                                         ["WH-1 BRANCH", "40 CFH", "40 FT", '1/2"', "81"]], fs=5.4, rh=.22)
        if look == "B":
            for i, s in enumerate(['3/4" G FROM METER, 80 MBH', '1/2" G, GAS COCK, UNION, DRIP LEG (TYP.)', "GAS COCK AT METER"]):
                lk.hexa(bg, look, (X + .12, .82 - i * .23), str(i + 1), k=KF, fs=5.0, r=.2); lk.txt(bg, look, X + .32, .82 - i * .23, s, fs=5.3, ha="left", halo=False)
    elif look == "C":
        lk.tbl(bg, look, X, 4.2, "This area", [1.75, .75, .85], [["Item", "Size", "Quantity"], ["PEX-A pipe, cold", '3/4"', "12 ft"], ["PEX-A pipe, hot", '3/4"', "10 ft"], ["PVC DWV pipe", '3"', "5 ft"], ["PVC DWV pipe", '2"', "7 ft"],
                                                                 ["PVC DWV pipe", '1-1/2"', "6 ft"], ["Closet flange", '4 x 3"', "1"], ["Wye + 1/8 bend", '3 x 2"', "2"], ["Sanitary tee", '2 x 1-1/2"', "2"], ["Black steel pipe", '3/4"', "2 ft"],
                                                                 ["Gas cock", '1/2"', "2"], ["Ball valve, full port", '3/4"', "1"]], fs=5.6, rh=.22)
    else:
        y = lk.tbl(bg, look, X, 4.2, "What each fixture needs", [1.15, .55, .55, .6, .5], [["Fixture", "Cold", "Hot", "Drain", "Vent"], ["Sink", "1/2", "1/2", "2", "1-1/2"], ["Toilet", "1/2", "", "3", "2"], ["Tub / shower", "1/2", "1/2", "2", "1-1/2"],
                                                                                           ["Floor drain", "", "", "2", "1-1/2"], ["Water heater", "3/4", "3/4", "", ""]], fs=5.8, rh=.22)
        lk.tbl(bg, look, X, y - .3, "Gas pipe sizes", [1.3, .9, .6, .55], [["Section", "Load, cu ft/h", "Pipe", "Carries"], ["Meter to the tee", "80", "3/4", "170"], ["To the furnace", "40", "1/2", "81"], ["To the water heater", "40", "1/2", "81"]], fs=5.8, rh=.22)
    bg.text(W_IN / 2, .12, "A made-up bathroom and utility closet, to show the drawing style only. Not this house; sizes are typical.", fontsize=5.6, color="#6b7480", ha="center", va="center")
    return fig


def main(only=None):
    m.setup(); out = os.path.join(HERE, "drawings", "options"); os.makedirs(out, exist_ok=True); bad = 0; figs = []
    for look in "ABCD":
        num = OPT[look][0]
        if only and num not in only: continue
        fig = option(look); bad += smp.check(fig, f"option {num}"); fig.savefig(os.path.join(out, f"Plumbing-Option-{num}.png"), dpi=200); figs.append(fig); print("option", num)
    if not only:
        with PdfPages(os.path.join(out, "Plumbing-Design-Options.pdf")) as pdf:
            for fig in figs: pdf.savefig(fig, dpi=200)
    print("text clashes:", bad)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a in "1234"] or None)
