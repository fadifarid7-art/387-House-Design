"""441 Baird St: the SAME pipes drawn in three software looks, to pick the look of the plumbing and gas set. Not a design.

Look A  Revit: black line work, a line pattern per system, size-and-system tags, fitting ticks, hexagon fixture tags, ruled schedules
Look B  AutoCAD: the classic CAD drafting look: letters set in the lines (-CW-, -SAN-, -G-), capitals, keyed notes in hexagons
Look C  Fabrication model: pipes drawn two-line at their real width, colour by system, fittings, heights, dimensions, a material list

Sheets W-A W-B W-C (water), D-A D-B D-C (drains and vents), G-A G-B G-C (gas). One window of today's first floor (bath 2, the mech.
closet, the kitchen sink), first-pass routing.   python3 b441_looks.py [W-A ...]"""
import math
import os
import sys

import numpy as np
from matplotlib import patheffects as pe
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyBboxPatch, Polygon as MPoly, Rectangle, RegularPolygon
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
import b441_m as m  # noqa: E402
import b441_mr as mr  # noqa: E402
import b441_samples as smp  # noqa: E402
import sheetx as sx  # noqa: E402

FONT = {"A": dict(fontfamily="Liberation Sans"), "B": dict(fontfamily="JetBrains Mono", fontweight="light"), "C": dict(fontfamily="Inter"), "D": dict(fontfamily="Inter")}
NAME = {"A": "Look A · Revit", "B": "Look B · AutoCAD", "C": "Look C · Fabrication model", "D": "Look D · Colour, plain words"}
CD = {"CW": ("#1f5fbf", 1.7, "-"), "HW": ("#c62828", 1.7, (0, (4, 1.6))), "SAN": ("#22262c", 2.6, "-"), "V": ("#2e7d32", 1.1, (0, (3, 1.6))), "G": ("#b06a00", 1.6, (0, (5, 1.4, 1, 1.4)))}   # look D
CC = {"CW": ("#a9cbf7", "#1f5fbf"), "HW": ("#f5b0b0", "#c62828"), "SAN": ("#bfe3b6", "#2e7d32"), "V": ("#f7e9a6", "#9a7b00"), "G": ("#ffd54a", "#8a6d00")}
OD = {("CW", "3/4"): .073, ("CW", "1/2"): .052, ("HW", "3/4"): .073, ("HW", "1/2"): .052, ("SAN", "3"): .292, ("SAN", "2"): .198, ("SAN", "1-1/2"): .158,
      ("V", "1-1/2"): .158, ("V", "2"): .198, ("G", "3/4"): .0875, ("G", "1/2"): .07}
AL = {"CW": (1.2, (0, (7, 2, 1.5, 2))), "HW": (1.2, (0, (7, 2, 1.5, 2, 1.5, 2))), "SAN": (2.0, "-"), "V": (.9, (0, (4.5, 2.2))), "G": (1.3, (0, (9, 2, 3, 2)))}
HALO = [pe.withStroke(linewidth=1.8, foreground="white")]
FPI = 1.55
WH, FU = mr.WH["1"], mr.FURN["1"]
W2, GP = 14.54, .17                                 # cold in bath 2's north wall; hot runs beside it, this far away
XC, XH = WH[0] + .25, WH[0] - .25
RIS, GR, S1, SINK = (20.45, 15.45), (20.45, 17.55), (23.36, 15.78), (29.6, 11.4)
LAV, WC, TUB, FD = (24.52, 15.5), (26.85, 15.78), (29.36, 15.45), (22.9, 15.2)


def setup():
    sx.KIND[:] = ["DRAWING LOOKS · 441", "PICK A LOOK · NOT A DESIGN"]
    sx.ISSUE2[:] = ["SAMPLES · 3 DEC 2026"]
    sx.WARN[:] = ["SAMPLE · LOOK ONLY", "The same pipes in each look, on a piece of today's\nfirst floor. First-pass routing: not checked."]


def sheet(number, title, notes):
    sx.LEGEND[:] = ["Sample · part of today's first floor (D-102) · north down"]
    return sx.sheet(number, title, "441 Baird St", "Front building · first-floor flat (Apt A)", notes)


# ---------------------------------------------------------------------------------------------- drawing in a look
def txt(ax, look, x, y, s, fs=5.2, rot=0, ha="center", va="center", col="black", bold=False, halo=True, z=15, box=None):
    kw = dict(FONT[look])
    if bold: kw["fontweight"] = "bold"
    if look == "B": s = s.upper()
    return ax.text(x, y, s, fontsize=fs, rotation=rot, ha=ha, va=va, color=col, zorder=z, linespacing=1.15, rotation_mode="anchor" if rot else "default",
                   path_effects=HALO if (halo and box is None) else None, bbox=box, **kw)


def base(ax, look):
    """The architect's plan behind the pipes: outlined and halftone (A), screened solid (B), grey with colour kept (C)."""
    keep = (m.WALLG, m.FXG, m.SUP)
    m.WALLG, m.FXG, m.SUP = {"A": ("#fdfdfd", "#8c8c8c", "#8c8c8c"), "B": ("#c9c9c9", "#9a9a9a", "#9a9a9a"), "C": ("#d3d7dc", "#9aa1aa", "#7d6a93")}[look]
    try: m.base(ax, "1")
    finally: m.WALLG, m.FXG, m.SUP = keep
    for t in list(ax.texts): t.remove()
    for p in ax.patches:
        fc = p.get_facecolor()
        if look in "AB":                                                      # the background prints grey: no colour in it
            for get, put in ((p.get_facecolor, p.set_facecolor), (p.get_edgecolor, p.set_edgecolor)):
                c = get()
                if c[3] > 0: g = .3 * c[0] + .59 * c[1] + .11 * c[2]; put((g, g, g, c[3]))
        if look == "A" and abs(fc[0] - 253 / 255) < 1e-3 and abs(fc[1] - 253 / 255) < 1e-3: p.set_edgecolor("#7a7a7a"); p.set_linewidth(.6); p.set_facecolor("white")
        if look == "A" and p.get_zorder() <= .6: p.set_facecolor("white")
    if look in "AB":
        for l_ in ax.lines: l_.set_color("#8c8c8c")


def fitting(ax, look, sy, size, v, dirs, k=1.0, z=9.2):
    """What a fitting looks like at v, with pipes leaving along dirs: ticks (A), sockets (C), nothing (B)."""
    for ux, uy in dirs:
        if look == "A":
            c = (v[0] + ux * .17 * k, v[1] + uy * .17 * k); h = .1 * k
            ax.plot([c[0] - uy * h, c[0] + uy * h], [c[1] + ux * h, c[1] - ux * h], color="black", lw=.55, zorder=z + .1)
        elif look == "C" and sy in ("SAN", "V", "G"):
            od = OD[(sy, size)] * k; a = (v[0] + ux * od * .62, v[1] + uy * od * .62); b = (v[0] + ux * od * 1.05, v[1] + uy * od * 1.05)
            m.patch(ax, LineString([a, b]).buffer(od * .63, cap_style=2), fc=CC[sy][0], ec=CC[sy][1], lw=.45, zorder=z + .1)


def pipe(ax, look, sy, size, pts, below=False, k=1.0, z=9.0, word=None, every=3.0, least=1.3):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]; seg = list(zip(pts[:-1], pts[1:]))
    if look == "C":
        od = OD[(sy, size)] * k
        m.patch(ax, LineString(pts).buffer(od / 2, cap_style=2, join_style=1, resolution=6), fc=CC[sy][0], ec=CC[sy][1], lw=.45, zorder=z, ls=(0, (3, 1.5)) if below else "-")
    elif look == "A":
        lw, ls = AL[sy]; ax.plot(xs, ys, color="black", lw=lw, ls=ls, zorder=z, solid_joinstyle="miter", dash_capstyle="butt", solid_capstyle="butt")
    elif look == "D":
        col, lw, ls = CD[sy]; ax.plot(xs, ys, color=col, lw=lw * (.65 if size in ("1/2", "2", "1-1/2") and sy != "V" else 1), ls=ls, zorder=z, solid_joinstyle="round", solid_capstyle="round", dash_capstyle="butt")
    else:
        ax.plot(xs, ys, color="black", lw=1.5 if sy == "SAN" else 1.0, ls=(0, (4, 2)) if (sy == "V" or below) else "-", zorder=z, solid_joinstyle="miter", dash_capstyle="butt")
        for a, b in seg:                                                      # the system's letters set in the line, as a CAD linetype
            L = math.dist(a, b)
            if L < least * k: continue
            n = max(1, int(L / (every * k))); rot = 90 if abs(b[0] - a[0]) < 1e-6 else 0
            for i in range(n):
                f = (i + .5) / n
                txt(ax, "B", a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, word or sy, fs=5.0, rot=rot, z=z + .5, box=dict(boxstyle="square,pad=0.12", fc="white", ec="none"))
    for i in range(1, len(pts) - 1):
        v = pts[i]; d_ = []
        for q in (pts[i - 1], pts[i + 1]):
            L = math.dist(v, q); d_.append(((q[0] - v[0]) / L, (q[1] - v[1]) / L))
        fitting(ax, look, sy, size, v, d_, k, z)


def valve(ax, look, p, vert=False, k=1.0, col=None):
    s = .16 * k; col = col or ("black" if look != "C" else "#333")
    q = [(-s, s * .6), (s, -s * .6), (s, s * .6), (-s, -s * .6)]
    if vert: q = [(b, a) for a, b in q]
    ax.add_patch(MPoly([(p[0] + a, p[1] + b) for a, b in q], closed=True, fc="white" if look != "C" else "#ffe9a8", ec=col, lw=.7, zorder=11))


def updown(ax, look, p, sy, size, up=True, k=1.0):
    """A pipe turning up or down through the floor."""
    r = max(.16, OD[(sy, size)] * .75) * k
    if look == "D": ax.add_patch(Circle(p, r, fc="white", ec=CD[sy][0], lw=1.4, zorder=11)); ax.add_patch(Circle(p, r * .4, fc=CD[sy][0], ec="none", zorder=11.1))
    elif look == "C": ax.add_patch(Circle(p, r, fc=CC[sy][0], ec=CC[sy][1], lw=.9, zorder=11)); ax.add_patch(Circle(p, r * .45, fc=CC[sy][1] if up else "white", ec=CC[sy][1], lw=.6, zorder=11.1))   # up = solid centre, down = open centre
    elif look == "A":
        ax.add_patch(Circle(p, r, fc="white", ec="black", lw=.8, zorder=11))
        if up: ax.add_patch(Circle(p, r * .35, fc="black", ec="none", zorder=11.1))
        else: ax.add_patch(MPoly([(p[0] + r * math.cos(t), p[1] + r * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 14)], closed=True, fc="black", ec="none", zorder=11.1))
    else:
        ax.add_patch(Circle(p, r, fc="white", ec="black", lw=.8, zorder=11)); ax.plot([p[0] - r * .7, p[0] + r * .7], [p[1] - r * .7, p[1] + r * .7], color="black", lw=.6, zorder=11.1)


def hexa(ax, look, p, s, k=1.0, fs=4.6, r=.36):
    ax.add_patch(RegularPolygon(p, 6, radius=r * k, orientation=math.pi / 6, fc="white", ec="black", lw=.6, zorder=14)); txt(ax, look, p[0], p[1], s, fs=fs, halo=False, z=14.5, bold=look == "A")


def note(ax, look, anchor, pos, s, fs=5.2, ha="center", va="center", col="black", sy=None):
    """Words with a leader: an arrow (A, B) or a dot and a boxed tag (C)."""
    kw = dict(FONT[look]); box = None; s = s.upper() if look == "B" else s
    if look == "C":
        ec = CC[sy][1] if sy else "#444"; box = dict(boxstyle="round,pad=0.25", fc="white", ec=ec, lw=.6); col = "#1d2530"
        ap = dict(arrowstyle="-", color=ec, lw=.5, shrinkA=0, shrinkB=0); ax.add_patch(Circle(anchor, .05, fc=ec, ec="none", zorder=14))
    elif look == "D":
        col = CD[sy][0] if sy else "#333"; ap = dict(arrowstyle="-", color=col, lw=.5, shrinkA=1.5, shrinkB=0); ax.add_patch(Circle(anchor, .05, fc=col, ec="none", zorder=14))
    else:
        ap = dict(arrowstyle="-|>,head_length=0.5,head_width=0.16", color="black", lw=.45, shrinkA=1.5, shrinkB=0)
    return ax.annotate(s, xy=anchor, xytext=pos, fontsize=fs, ha=ha, va=va, color=col, zorder=15, linespacing=1.15, arrowprops=ap, bbox=box,
                       path_effects=HALO if box is None else None, **kw)


def fall(ax, look, a, b, s=None, k=1.0):
    """The way a drain falls, with the slope written by it."""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; L = math.dist(a, b); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; h = .34 * k
    ax.annotate("", xy=(mx + ux * h, my + uy * h), xytext=(mx - ux * h, my - uy * h), zorder=12,
                arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.2", color="black" if look != "C" else "#1b5e20", lw=.6 if look != "C" else .01, shrinkA=0, shrinkB=0))


def dim(ax, look, a, b, s, off=.0):
    """A dimension between two points on one line (look C): ticks and the figure."""
    ax.plot([a[0], b[0]], [a[1], b[1]], color="#444", lw=.4, zorder=13)
    for p in (a, b): ax.plot([p[0] - .09, p[0] + .09], [p[1] - .09, p[1] + .09], color="#444", lw=.7, zorder=13)
    vert = abs(a[0] - b[0]) < 1e-6
    txt(ax, look, (a[0] + b[0]) / 2 + (off if vert else 0), (a[1] + b[1]) / 2 + (0 if vert else off), s, fs=4.6, rot=90 if vert else 0, col="#333")


def tbl(bg, look, x, y, title, widths, rows, fs=5.0, rh=.19):
    """A schedule the way each program prints one."""
    W = sum(widths); xs = [x + sum(widths[:i]) for i in range(len(widths))]; n = len(rows)
    if look == "A":
        bg.add_patch(Rectangle((x, y - rh * 1.2), W, rh * 1.2, fc="none", ec="black", lw=.7)); txt(bg, look, x + W / 2, y - rh * .6, title, fs=fs + 1, bold=True, halo=False); y -= rh * 1.2
        for r, row in enumerate(rows):
            for cx, wd, c in zip(xs, widths, row):
                bg.add_patch(Rectangle((cx, y - (r + 1) * rh), wd, rh, fc="none", ec="black", lw=.4)); txt(bg, look, cx + .05, y - (r + .5) * rh, str(c), fs=fs, ha="left", bold=r == 0, halo=False)
        bg.add_patch(Rectangle((x, y - n * rh), W, n * rh, fc="none", ec="black", lw=.8))
    elif look == "B":
        txt(bg, look, x + W / 2, y - rh * .55, title, fs=fs + .8, halo=False); bg.plot([x + W * .2, x + W * .8], [y - rh * 1.0, y - rh * 1.0], color="black", lw=.5); y -= rh * 1.35
        for r, row in enumerate(rows):
            for cx, c in zip(xs, row): txt(bg, look, cx + .05, y - (r + .5) * rh, str(c), fs=fs - .5, ha="left", halo=False)
        for cx in xs[1:]: bg.plot([cx, cx], [y, y - n * rh], color="black", lw=.35)
        bg.plot([x, x + W], [y - rh, y - rh], color="black", lw=.35); bg.plot([x, x + W], [y - rh - .025, y - rh - .025], color="black", lw=.35)
        bg.add_patch(Rectangle((x, y - n * rh), W, n * rh, fc="none", ec="black", lw=.5)); bg.add_patch(Rectangle((x - .03, y - n * rh - .03), W + .06, n * rh + .06, fc="none", ec="black", lw=.5))
    elif look == "D":
        txt(bg, look, x, y - rh * .5, title, fs=fs + 1.2, ha="left", bold=True, halo=False, col="#1d2530"); y -= rh * 1.1
        bg.add_patch(Rectangle((x, y - rh), W, rh, fc="#eef1f4", ec="none"))
        for r, row in enumerate(rows):
            for cx, c in zip(xs, row): txt(bg, look, cx + .06, y - (r + .5) * rh, str(c), fs=fs, ha="left", bold=r == 0, halo=False, col="#1d2530")
            bg.plot([x, x + W], [y - (r + 1) * rh, y - (r + 1) * rh], color="#c9ced4", lw=.35)
        bg.add_patch(Rectangle((x, y - n * rh), W, n * rh, fc="none", ec="#1d2530", lw=.5))
    else:
        txt(bg, look, x, y - rh * .5, title, fs=fs + 1.2, ha="left", bold=True, halo=False, col="#1d2530"); y -= rh * 1.1
        bg.add_patch(Rectangle((x, y - rh), W, rh, fc="#22303f", ec="none"))
        for r, row in enumerate(rows):
            if r and r % 2 == 0: bg.add_patch(Rectangle((x, y - (r + 1) * rh), W, rh, fc="#eef1f5", ec="none"))
            for cx, c in zip(xs, row): txt(bg, look, cx + .06, y - (r + .5) * rh, str(c), fs=fs, ha="left", bold=r == 0, halo=False, col="white" if r == 0 else "#1d2530")
        bg.plot([x, x + W], [y - n * rh, y - n * rh], color="#22303f", lw=.7)
    return y - n * rh


def legend(bg, look, x, y, title, rows):
    """rows: (system, size, words) for a line, or (symbol, words)."""
    txt(bg, look, x, y, title, fs=6.4, ha="left", bold=True, halo=False); y -= .34; k = 1 / FPI
    for row in rows:
        if row[0] in CC: pipe(bg, look, row[0], row[1], [(x, y), (x + .85, y)], k=k, every=9, below=len(row) > 3)
        elif row[0] == "valve": valve(bg, look, (x + .42, y), k=k * 1.2)
        elif row[0] in ("up", "down"): updown(bg, look, (x + .42, y), "CW" if look != "C" else row[2], "3/4" if look != "C" else row[3], up=row[0] == "up", k=k * .95)
        elif row[0] == "hex": hexa(bg, look, (x + .42, y), row[2], k=k * .62, fs=3.8)
        elif row[0] == "fall": bg.plot([x + .1, x + .75], [y, y], color="black" if look != "C" else CC["SAN"][1], lw=1.2); fall(bg, look, (x + .1, y), (x + .75, y), k=k)
        txt(bg, look, x + 1.05, y, row[2] if row[0] in CC else row[1], fs=5.2, ha="left", halo=False); y -= .3
    return y


def view(fig, look, xl=(18.0, 31.1), yl=(9.9, 20.2), fpi=FPI, left=.75, bottom=1.25):
    ax = sx.axes(fig, left, bottom, xl, yl, fpi); base(ax, look)
    return ax


def north(bg, x=8.7, y=8.75):
    bg.annotate("", xy=(x + .139 * .45, y - .990 * .45), xytext=(x, y), arrowprops=dict(arrowstyle="-|>,head_length=0.6,head_width=0.22", color="black", lw=.8)); bg.text(x + .1, y - .62, "N", fontsize=6, fontweight="bold", ha="center")


WHY = {"A": [("Look A · Revit", ["Black line work that prints clean.", "Each system has its own line pattern;", "a tag on each pipe gives size and", "system. Ticks mark the fittings,", "hexagons name the fixtures, and the", "schedules are fully ruled."]),
             ("Good", ["Matches the electrical set you", "already picked. The look most", "plan reviewers see every day."]),
             ("Less good", ["Systems differ only by a dash", "pattern: you read the tags."])],
       "B": [("Look B · AutoCAD", ["The classic CAD drafting look: the", "system's letters sit in the line itself", "(CW, HW, SAN, V, G), all capitals,", "numbered notes in hexagons with the", "words in a list at the side."]),
             ("Good", ["A pipe can never be mistaken for", "another, even on a poor photocopy.", "The look older plumbers know."]),
             ("Less good", ["Reads dated beside the electrical", "set. Notes are a look-up, not on", "the pipe."])],
       "C": [("Look C · Fabrication model", ["What a plumbing contractor's own", "shop drawings look like: every pipe", "two-line at its real width, colour by", "system, each fitting drawn, heights", "and dimensions, a material list."]),
             ("Good", ["Shows whether pipes really fit in a", "wall or a joist bay. The installer", "can build and order from it."]),
             ("Less good", ["Needs real heights and joist sizes", "we do not have yet. Colour is lost", "on a black-and-white print."])]}


# ---------------------------------------------------------------------------------------------- water
def water(pdf, look):
    n = f"W-{look}"; fig, bg = sheet(n, f"Water · {NAME[look]}", WHY[look])
    m.head(bg, f"Water (hot and cold) · {NAME[look]}", "The same pipes on all three water sheets: bath 2, the mech. closet and the kitchen sink. Only the look changes.")
    ax = view(fig, look); north(bg); P = lambda *a, **k: pipe(ax, look, *a, **k)
    # cold
    P("CW", "3/4", [RIS, (RIS[0], W2), (TUB[0], W2)]); P("CW", "1/2", [(TUB[0], W2), (30.25, W2), (30.25, SINK[1])]); P("CW", "3/4", [(XC, W2), (XC, WH[1] - .5)])
    P("CW", "3/4", [(RIS[0], 15.0), (18.0, 15.0)]); P("CW", "1/2", [(RIS[0], W2), (19.85, W2), (19.85, 9.9)], below=True)
    # hot
    P("HW", "3/4", [(XH, WH[1] - .5), (XH, W2 + GP), (TUB[0] - .22, W2 + GP)]); P("HW", "1/2", [(TUB[0] - .22, W2 + GP), (30.25 - GP, W2 + GP), (30.25 - GP, SINK[1])])
    P("HW", "3/4", [(XH, 15.0 + GP), (18.0, 15.0 + GP)]); P("HW", "1/2", [(XH, W2 + GP), (19.85 + GP, W2 + GP), (19.85 + GP, 9.9)], below=True)
    # stubs out of the wall to each fixture
    for x, both in ((LAV[0], True), (WC[0] - .45, False), (TUB[0], True)):
        P("CW", "1/2", [(x, W2), (x, 15.0)]); fitting(ax, look, "CW", "1/2", (x, W2), [(1, 0), (-1, 0), (0, 1)])
        if both: P("HW", "1/2", [(x - .22, W2 + GP), (x - .22, 15.0)]); fitting(ax, look, "HW", "1/2", (x - .22, W2 + GP), [(1, 0), (-1, 0), (0, 1)])
    P("CW", "1/2", [(30.25, SINK[1]), (29.85, SINK[1])]); P("HW", "1/2", [(30.25 - GP, SINK[1] + .3), (29.85, SINK[1] + .3)])
    updown(ax, look, RIS, "CW", "3/4", up=True); valve(ax, look, (XC, 15.02), vert=True)
    if look == "A":
        for p, s in (((LAV[0], 16.95), "L-1"), ((WC[0], 17.0), "WC-1"), ((TUB[0], 18.0), "T-1"), ((29.3, 10.55), "KS-1"), ((WH[0] - .3, WH[1] + .15), "WH-1")): hexa(ax, look, p, s)
        txt(ax, look, 26.4, 14.13, '3/4" CW'); txt(ax, look, 24.3, 14.13, '3/4" HW'); txt(ax, look, 29.72, 13.1, '1/2" CW & HW', rot=90)
        txt(ax, look, 19.0, 15.52, '3/4" CW & HW'); txt(ax, look, 19.5, 12.0, '1/2" CW & HW', rot=90)
        note(ax, look, RIS, (18.95, 17.3), '3/4" CW UP\nFROM BASEMENT'); note(ax, look, (XC, 15.02), (22.1, 17.55), '3/4" BALL VALVE')
        note(ax, look, (19.85, 10.6), (22.3, 10.7), '1/2" CW & HW BELOW FLOOR\nTO WASHER BOX'); note(ax, look, (18.3, 15.0), (18.95, 13.6), 'TO BATH 1,\nBELOW FLOOR')
    elif look == "B":
        for p, s in (((LAV[0], 16.95), "1"), ((WC[0], 17.0), "1"), ((TUB[0], 18.0), "2"), ((29.3, 10.55), "3"), ((18.9, 12.0), "4"), ((21.9, 17.5), "5"), ((18.9, 17.0), "6")): hexa(ax, look, p, s, fs=5)
        for a, b in (((LAV[0], 15.0), (LAV[0], 16.6)), ((WC[0] - .45, 15.0), (WC[0] - .15, 16.68)), ((TUB[0], 15.0), (TUB[0], 17.64)), ((29.85, SINK[1]), (29.42, 10.9)), ((19.85, 12.0), (19.26, 12.0)),
                     ((XC, 15.02), (21.9, 17.14)), (RIS, (19.1, 16.7))):
            ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.16", color="black", lw=.45, shrinkA=0, shrinkB=0), zorder=13)
        txt(ax, look, 26.4, 14.15, '3/4"'); txt(ax, look, 24.0, 14.15, '3/4"'); txt(ax, look, 29.72, 13.1, '1/2"', rot=90); txt(ax, look, 19.0, 15.5, '3/4" TO BATH 1'); txt(ax, look, 20.42, 12.9, '1/2"', rot=90)
    else:
        for p, s in (((LAV[0], 16.95), "LAV"), ((WC[0], 17.35), "WC"), ((TUB[0], 18.0), "TUB"), ((29.2, 10.55), "SINK"), ((WH[0] - .35, WH[1] + .15), "WH-1")): txt(ax, look, p[0], p[1], s, fs=5.4, bold=True, col="#55606e")
        note(ax, look, (26.4, W2), (26.3, 13.55), '3/4" PEX CW · in wall\nCL +1\'-6" above floor', sy="CW"); note(ax, look, (24.0, W2 + GP), (23.6, 12.75), '3/4" PEX HW · in wall\nCL +1\'-10" above floor', sy="HW")
        note(ax, look, (19.0, 15.0), (18.95, 13.55), '3/4" CW + HW\nto bath 1\nCL -0\'-9"', sy="CW"); note(ax, look, (19.85, 11.0), (22.2, 10.75), '1/2" CW + HW below floor\nto washer box · insulated', sy="CW")
        note(ax, look, RIS, (18.95, 17.0), '3/4" CW riser\nfrom basement', sy="CW"); note(ax, look, (XC, 15.02), (22.2, 17.55), '3/4" ball valve\nfull port', sy="CW")
        note(ax, look, (30.25, 12.9), (27.4, 11.6), '1/2" CW + HW in the\nbase cabinets', sy="CW")
        dim(ax, look, (23.52, 15.25), (LAV[0], 15.25), "1'-0\""); dim(ax, look, (TUB[0], 15.25), (30.61, 15.25), "1'-3\"")
        for x in np.arange(18.6, 20.3, .8): ax.plot([x, x], [14.9, 15.27], color="#555", lw=1.0, zorder=10)        # hangers
    X = 9.75
    if look == "A":
        y = legend(bg, look, X, 9.45, "PLUMBING LEGEND", [("CW", "3/4", "CW   DOMESTIC COLD WATER"), ("HW", "3/4", "HW   DOMESTIC HOT WATER"), ("valve", "BALL VALVE"), ("up", "PIPE UP"), ("down", "PIPE DOWN"), ("hex", "PLUMBING FIXTURE TAG", "L-1")])
        tbl(bg, look, X, y - .1, "PLUMBING FIXTURE SCHEDULE", [.55, 1.25, .45, .45, .65], [["MARK", "FIXTURE", "CW", "HW", "REMARKS"], ["L-1", "LAVATORY", '1/2"', '1/2"', "STOPS"], ["WC-1", "WATER CLOSET", '1/2"', "-", "STOP"],
                                                                                           ["T-1", "TUB / SHOWER", '1/2"', '1/2"', "P.B. VALVE"], ["KS-1", "KITCHEN SINK", '1/2"', '1/2"', "DW OFF HW"], ["WH-1", "WATER HEATER", '3/4"', '3/4"', "50 GAL"]])
    elif look == "B":
        y = legend(bg, look, X, 9.45, "LEGEND", [("CW", "3/4", "COLD WATER"), ("HW", "3/4", "HOT WATER"), ("CW", "1/2", "BELOW FLOOR (DASHED)", True), ("valve", "BALL VALVE"), ("up", "RISER"), ("hex", "KEYED NOTE", "1")])
        txt(bg, look, X, y - .15, "KEYED NOTES", fs=6.4, ha="left", bold=True, halo=False)
        for i, s in enumerate(['1/2" CW & HW DN IN WALL TO STOPS (WC: CW ONLY)', '1/2" CW & HW TO PRESSURE-BALANCE TUB VALVE', '1/2" CW & HW TO SINK; DISHWASHER OFF HW STOP', '1/2" CW & HW BELOW FLOOR TO WASHER BOX; INSULATE',
                               '3/4" BALL VALVE ON CW TO WATER HEATER WH-1', '3/4" CW UP FROM BASEMENT SHUT-OFFS']):
            hexa(bg, look, (X + .13, y - .45 - i * .3), str(i + 1), k=1 / FPI, fs=4.4, r=.2); txt(bg, look, X + .36, y - .45 - i * .3, s, fs=4.9, ha="left", halo=False)
    else:
        y = legend(bg, look, X, 9.45, "Systems", [("CW", "3/4", "Cold water, PEX"), ("HW", "3/4", "Hot water, PEX"), ("valve", "Ball valve"), ("up", "Riser", "CW", "3/4")])
        tbl(bg, look, X, y - .1, "Material list · this area", [1.75, .6, .9], [["Item", "Size", "Quantity"], ["PEX-A pipe, cold", '3/4"', "27 ft"], ["PEX-A pipe, hot", '3/4"', "25 ft"], ["PEX-A pipe, cold", '1/2"', "15 ft"],
                                                                                ["PEX-A pipe, hot", '1/2"', "13 ft"], ["Tee, expansion", '3/4 x 1/2"', "7"], ["Elbow, expansion", '3/4"', "4"], ["Stop, quarter-turn", '1/2"', "7"], ["Ball valve, full port", '3/4"', "1"]])
    sx.save(fig, n, pdf)


# ---------------------------------------------------------------------------------------------- drains and vents
def drains(pdf, look):
    n = f"D-{look}"; fig, bg = sheet(n, f"Drains and vents · {NAME[look]}", WHY[look])
    m.head(bg, f"Drains and vents · {NAME[look]}", "The same pipes on all three drain sheets: bath 2, the mech. closet and the kitchen sink. Only the look changes.")
    ax = view(fig, look); north(bg); P = lambda *a, **k: pipe(ax, look, *a, **k); yw = 14.62; xv = TUB[0] - .5; xl = LAV[0] - .47; yk = 14.2
    P("SAN", "3", [WC, S1]); P("SAN", "2", [TUB, (TUB[0], WC[1]), WC]); P("SAN", "2", [(LAV[0], yw), (xl, yw), (xl, WC[1])], word="SAN"); P("SAN", "1-1/2", [LAV, (LAV[0], yw)], every=9)
    P("SAN", "2", [SINK, (30.2, SINK[1]), (30.2, yk), (S1[0], yk), (S1[0], S1[1] - .3)]); P("SAN", "2", [FD, (FD[0], S1[1]), S1], every=9)
    P("V", "1-1/2", [(TUB[0], 15.62), (xv, 15.62), (xv, yw)], every=9); P("V", "1-1/2", [(xv, yw), (LAV[0] + .3, yw)]); P("V", "1-1/2", [(LAV[0] + .3, yw), (LAV[0], yw)], every=9)
    fitting(ax, look, "SAN", "3", (xl, WC[1]), [(1, 0), (-1, 0), (0, -1)]); fitting(ax, look, "SAN", "3", WC, [(1, 0), (-1, 0)])
    updown(ax, look, S1, "SAN", "3", up=False)
    for p in (LAV, TUB, SINK): ax.add_patch(Circle(p, .13, fc="white", ec="black" if look != "C" else CC["SAN"][1], lw=.8, zorder=11))
    ax.add_patch(Circle(WC, .2, fc="white", ec="black" if look != "C" else CC["SAN"][1], lw=.9, zorder=11)); ax.add_patch(Rectangle((FD[0] - .17, FD[1] - .17), .34, .34, fc="white", ec="black" if look != "C" else CC["SAN"][1], lw=.8, zorder=11))
    ax.add_patch(Circle(FD, .09, fc="none", ec="black" if look != "C" else CC["SAN"][1], lw=.6, zorder=11.1))
    for a, b in (((29.1, WC[1]), (28.5, WC[1])), ((26.4, WC[1]), (25.4, WC[1])), ((28.4, yk), (27.4, yk)), ((30.2, 13.2), (30.2, 14.0))): fall(ax, look, a, b)
    if look == "A":
        for p, s in (((LAV[0] + .25, 16.95), "L-1"), ((WC[0], 17.0), "WC-1"), ((TUB[0], 18.0), "T-1"), ((29.3, 10.55), "KS-1")): hexa(ax, look, p, s)
        txt(ax, look, 25.6, 16.02, '3" SAN'); txt(ax, look, 28.2, 16.02, '2" SAN'); txt(ax, look, 26.0, 13.95, '2" SAN'); txt(ax, look, 29.95, 13.0, '2" SAN', rot=90); txt(ax, look, 26.9, 14.86, '1-1/2" V', fs=4.8)
        txt(ax, look, 27.0, 13.55, '1/4" / 12"', fs=4.6); txt(ax, look, 28.1, 16.33, '1/4" / 12"', fs=4.6)
        note(ax, look, S1, (21.9, 17.6), '3" SAN DN TO BASEMENT\n3" V UP THRU ROOF'); note(ax, look, (xv, yw), (27.6, 12.6), '1-1/2" V UP IN WALL TO 42" A.F.F.,\nTHEN TO 3" V STACK')
        note(ax, look, (FD[0], FD[1] - .17), (21.2, 13.3), 'FD-1: 2" FUNNEL DRAIN'); note(ax, look, SINK, (26.6, 11.2), '1-1/2" TRAP, 2" SAN DN\nA.A.V. UNDER SINK'); note(ax, look, (xl, 15.2), (24.9, 18.3), '2" SAN FROM L-1,\nDN IN WALL')
    elif look == "B":
        for p, s in (((LAV[0] + .25, 16.95), "1"), ((WC[0], 17.0), "2"), ((TUB[0], 18.0), "3"), ((27.6, 11.2), "4"), ((21.2, 13.3), "5"), ((21.9, 17.5), "6"), ((26.0, 12.6), "7")): hexa(ax, look, p, s, fs=5)
        for a, b in (((xl, 15.25), (LAV[0] + .05, 16.62)), ((WC[0], WC[1] + .2), (WC[0], 16.64)), ((TUB[0], TUB[1] + .13), (TUB[0], 17.64)), (SINK, (27.95, 11.25)), ((FD[0], FD[1] - .17), (21.45, 13.57)),
                     (S1, (22.15, 17.22)), ((xv, yw), (26.3, 12.82))):
            ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.16", color="black", lw=.45, shrinkA=0, shrinkB=0), zorder=13)
        txt(ax, look, 25.6, 16.04, '3"'); txt(ax, look, 28.2, 16.04, '2"'); txt(ax, look, 23.9, 13.95, '2"'); txt(ax, look, 29.9, 13.0, '2"', rot=90); txt(ax, look, 25.6, 13.95, 'SLOPE 1/4" PER FT', fs=4.4)
        txt(ax, look, 28.0, 16.36, 'SLOPE 1/4" PER FT', fs=4.4)
    else:
        for p, s in (((LAV[0], 17.5), "LAV"), ((WC[0], 17.5), "WC"), ((TUB[0], 18.0), "TUB"), ((29.2, 10.55), "SINK")): txt(ax, look, p[0], p[1], s, fs=5.4, bold=True, col="#55606e")
        note(ax, look, (25.1, WC[1]), (25.5, 18.4), '3" PVC DWV\ntop -0\'-10" · falls 1/4"/ft', sy="SAN"); note(ax, look, (28.3, WC[1]), (27.75, 17.55), '2" PVC DWV\nwet vent', sy="SAN")
        note(ax, look, (26.0, yk), (25.6, 12.7), '2" PVC kitchen drain\ntop -1\'-4" · falls 1/4"/ft', sy="SAN"); note(ax, look, (xv, yw), (27.9, 11.3), '1-1/2" PVC vent up in wall,\nheader at +3\'-6"', sy="V")
        note(ax, look, S1, (21.9, 17.6), '3" stack S1\ndown to basement,\nvent up to roof', sy="SAN"); note(ax, look, (FD[0], FD[1] - .17), (21.2, 13.2), 'FD: 2" funnel drain\nwith trap primer', sy="SAN")
        dim(ax, look, (WC[0] + .75, 14.78), (WC[0] + .75, WC[1]), '12"', off=.2); dim(ax, look, (23.52, 17.0), (WC[0], 17.0), "3'-4\"", off=-.17)
    X = 9.75
    if look == "A":
        y = legend(bg, look, X, 9.45, "PLUMBING LEGEND", [("SAN", "3", "SAN  SANITARY, BELOW FLOOR"), ("V", "1-1/2", "V    VENT"), ("fall", 'SLOPE, 1/4" PER 12"'), ("down", "PIPE DOWN (STACK)"), ("hex", "PLUMBING FIXTURE TAG", "L-1")])
        tbl(bg, look, X, y - .1, "PLUMBING FIXTURE SCHEDULE", [.55, 1.2, .5, .5, .55], [["MARK", "FIXTURE", "TRAP", "WASTE", "VENT"], ["L-1", "LAVATORY", '1-1/4"', '2"', '1-1/2"'], ["WC-1", "WATER CLOSET", "INT.", '3"', '2"'],
                                                                                         ["T-1", "TUB / SHOWER", '1-1/2"', '2"', '1-1/2"'], ["KS-1", "KITCHEN SINK", '1-1/2"', '2"', "A.A.V."], ["FD-1", "FUNNEL DRAIN", '2"', '2"', '1-1/2"']])
    elif look == "B":
        y = legend(bg, look, X, 9.45, "LEGEND", [("SAN", "3", "SANITARY, BELOW FLOOR"), ("V", "1-1/2", "VENT"), ("fall", "DIRECTION OF FALL"), ("down", "STACK"), ("hex", "KEYED NOTE", "1")])
        txt(bg, look, X, y - .15, "KEYED NOTES", fs=6.4, ha="left", bold=True, halo=False)
        for i, s in enumerate(['LAV: 1-1/4" TRAP, 2" SAN DN IN WALL, 1-1/2" V UP', 'WC: 3" SAN, FLANGE 12" OFF FINISHED WALL', 'TUB: 1-1/2" TRAP, 2" SAN; 1-1/2" V UP IN WALL', 'SINK: 1-1/2" TRAP, 2" SAN DN; A.A.V. UNDER SINK',
                               '2" FUNNEL DRAIN: PAN, RELIEF, CONDENSATE', '3" SAN STACK DN TO BASEMENT; 3" V UP THRU ROOF', 'VENTS JOIN 42" A.F.F. MIN., THEN TO 3" V STACK']):
            hexa(bg, look, (X + .13, y - .45 - i * .3), str(i + 1), k=1 / FPI, fs=4.4, r=.2); txt(bg, look, X + .36, y - .45 - i * .3, s, fs=4.9, ha="left", halo=False)
    else:
        y = legend(bg, look, X, 9.45, "Systems", [("SAN", "3", "Drain, PVC DWV"), ("V", "1-1/2", "Vent, PVC DWV"), ("fall", "Falls this way"), ("up", "Stack", "SAN", "3")])
        tbl(bg, look, X, y - .1, "Material list · this area", [1.75, .6, .9], [["Item", "Size", "Quantity"], ["PVC DWV pipe", '3"', "4 ft"], ["PVC DWV pipe", '2"', "21 ft"], ["PVC DWV pipe", '1-1/2"', "8 ft"], ["Closet flange", '4 x 3"', "1"],
                                                                                ["Wye + 1/8 bend", '3 x 2"', "2"], ["Long-sweep elbow", '2"', "5"], ["Sanitary tee", '2 x 1-1/2"', "2"], ["P-trap", '1-1/2"', "2"], ["Air admittance valve", '1-1/2"', "1"]])
    sx.save(fig, n, pdf)


# ---------------------------------------------------------------------------------------------- gas
def gas(pdf, look):
    n = f"G-{look}"; fig, bg = sheet(n, f"Gas · {NAME[look]}", WHY[look] + [("Assumed", ["Meter places and pipe lengths are", "not known for 441: placeholders."])])
    m.head(bg, f"Gas · {NAME[look]}", "Left: Apt A's mech. closet. Right: a diagram of both apartments and the sizing. The same on all three gas sheets; only the look changes.")
    f = .82; ax = view(fig, look, (19.6, 23.75), (14.3, 20.25), f, .75, 1.3); k = f / FPI * 1.25
    pf, pw = (FU[0] + .5, FU[1] - .25), (WH[0] - .55, WH[1] + .9)
    pipe(ax, look, "G", "1/2", [(GR[0], pf[1]), pf, (pf[0], FU[1] + .12)], k=k, every=2.2); pipe(ax, look, "G", "1/2", [(GR[0], pw[1]), pw, (pw[0], WH[1] + .5)], k=k, every=2.2)
    pipe(ax, look, "G", "3/4", [(GR[0], pw[1]), (GR[0], GR[1] - .2)], k=k, every=9, least=.3); pipe(ax, look, "G", "3/4", [(GR[0], GR[1] + .2), (GR[0], pf[1])], k=k, every=9, least=.3)
    updown(ax, look, GR, "G", "3/4", up=True, k=k * 1.1); vf, vw = ((GR[0] + pf[0]) / 2, pf[1]), ((GR[0] + pw[0]) / 2, pw[1])
    valve(ax, look, vf, k=k * .8); valve(ax, look, vw, k=k * .8)
    L = (lambda s: s) if look != "C" else (lambda s: s.capitalize())
    txt(ax, look, (FU[0] + FU[2]) / 2, (FU[1] + FU[3]) / 2, "F-1\n40 MBH" if look != "C" else "F-1 furnace\n40,000 Btu/h", fs=6, bold=True); txt(ax, look, WH[0] + .1, WH[1] - .15, "WH-1\n62 MBH" if look != "C" else "WH-1\n62,000 Btu/h", fs=6, bold=True)
    note(ax, look, GR, (21.75, 17.55), '3/4" G UP FROM BASEMENT\n102 MBH' if look != "C" else '3/4" black steel riser\nfrom basement · 102,000 Btu/h', fs=5.4, sy="G", ha="center")
    note(ax, look, vf, (22.0, 18.0), '1/2" G, GAS COCK,\nUNION, DRIP LEG' if look != "C" else '1/2" · gas cock, union,\ndrip leg', fs=5.4, sy="G")
    note(ax, look, vw, (22.1, 17.1), '1/2" G, GAS COCK,\nUNION, DRIP LEG' if look != "C" else '1/2" · gas cock, union,\ndrip leg', fs=5.4, sy="G")
    txt(bg, look, .75, 9.62, "1  MECH. CLOSET, APT A" if look != "C" else "1  Mech. closet, Apt A", fs=6.6, ha="left", bold=True, halo=False)
    # ---- the diagram
    X0 = 6.5; kb = 1 / FPI; txt(bg, look, X0, 9.62, "2  GAS RISER DIAGRAM - NOT TO SCALE" if look != "C" else "2  Gas diagram, both apartments", fs=6.6, ha="left", bold=True, halo=False); rows = []
    for apt, fl, run_, yy in (("B", "SECOND FLOOR", 50, 8.3), ("A", "FIRST FLOOR", 40, 6.3)):
        kk = "2" if apt == "B" else "1"; xm = X0 + .45; xt = X0 + 3.3
        bg.add_patch(Rectangle((xm - .3, yy - .25), .6, .5, fc="white" if look != "C" else "#fff4cc", ec="black" if look != "C" else CC["G"][1], lw=.9, zorder=12)); txt(bg, look, xm, yy, f"METER\n{apt}", fs=5, bold=True, halo=False, z=13)
        pipe(bg, look, "G", "3/4", [(xm + .3, yy), (xt, yy)], k=kb, every=2.0); valve(bg, look, (xm + .62, yy), k=kb)
        for dy, nm, ld in ((.55, f"F-{kk}", 40), (-.55, f"WH-{kk}", 62)):
            pipe(bg, look, "G", "1/2", [(xt, yy), (xt, yy + dy), (xt + 1.25, yy + dy)], k=kb, every=9); valve(bg, look, (xt + .36, yy + dy), k=kb)
            bg.add_patch(Rectangle((xt + 1.25, yy + dy - .2), .95, .4, fc="white" if look != "C" else "#f4ecfa", ec="black" if look != "C" else "#6a2c91", lw=.8, zorder=12))
            txt(bg, look, xt + 1.72, yy + dy, f"{nm}\n{ld} MBH" if look != "C" else f"{nm}\n{ld},000 Btu/h", fs=5, halo=False, z=13, bold=look == "A"); txt(bg, look, xt + .9, yy + dy + .13, '1/2"', fs=4.8)
        fitting(bg, look, "G", "3/4", (xt, yy), [(-1, 0), (0, 1), (0, -1)], kb)
        txt(bg, look, (xm + xt) / 2 + .35, yy + .15, f'3/4" G - 102 MBH' if look != "C" else '3/4" · 102,000 Btu/h', fs=5.2, bold=look != "B")
        txt(bg, look, (xm + xt) / 2 + .35, yy - .16, f"APT {apt}, {fl}: {run_} FT (ASSUMED)" if look != "C" else f"Apt {apt}, {fl.lower()}: {run_} ft (assumed)", fs=4.6, col="black" if look != "C" else "#55606e")
        cap = smp.GASCAP[run_]; rows += [[f"APT {apt} TRUNK", "102", f"{run_} FT", '3/4"', cap[1]], [f"F-{kk} BRANCH", "40", f"{run_} FT", '1/2"', cap[0]], [f"WH-{kk} BRANCH", "62", f"{run_} FT", '1/2"', cap[0]]]
    if look == "C": rows = [[r[0].capitalize().replace("Apt a", "Apt A").replace("Apt b", "Apt B").replace("Wh-", "WH-"), r[1], r[2].lower(), r[3], r[4]] for r in rows]
    hd = ["SECTION", "LOAD, CFH", "LONGEST RUN", "PIPE", "CAPACITY, CFH"] if look != "C" else ["Section", "Load, cu ft/h", "Longest run", "Pipe", "Carries, cu ft/h"]
    yb = tbl(bg, look, X0, 5.1, "GAS PIPE SIZING SCHEDULE" if look != "C" else "3  Gas pipe sizing", [1.3, .95, 1.05, .6, 1.2], [hd] + rows)
    txt(bg, look, X0, yb - .2, "LONGEST-RUN METHOD, IFGC TABLE 402.4(2): SCH. 40 STEEL, 0.5 IN. W.C. DROP" if look != "C" else "Longest-run method, IFGC Table 402.4(2): Sch. 40 steel, 0.5 in. w.c. drop", fs=4.6, ha="left", halo=False)
    yl = legend(bg, look, X0, yb - .6, "LEGEND" if look != "C" else "Systems", [("G", "3/4", "G   NATURAL GAS" if look == "A" else "NATURAL GAS" if look == "B" else "Natural gas, black steel"), ("valve", L("GAS COCK")), ("up", L("RISER"), "G", "3/4")])
    sx.save(fig, n, pdf)


def cover(pdf, _k=None):
    """The nine sheets' drawings side by side: a column per look, a row per trade."""
    from PIL import Image
    notes = [("How to pick", ["Each column is one look; each row is", "one trade. The pipes are the same", "across a row. The full sheets follow,", "with each look's legend and schedule."]),
             ("You can mix", ["For example Revit for the plans and", "the fabrication look for one detail", "sheet per bath."]),
             ("A fourth look", ["The plain-language colour sheets I", "sent before (X-1 to X-5), as the", "mechanical set is drawn now."])]
    fig, bg = sheet("L-0", "The three looks side by side", notes)
    m.head(bg, "The same pipes in three looks: Revit, AutoCAD, fabrication model", "Rows: water, drains and vents, gas. Columns: look A, B, C. The full sheet of each follows (W-A to G-C).")
    D = os.path.join(HERE, "drawings", "png"); X = [1.15, 5.25, 9.35]; Y = [6.72, 3.92, 1.12]; H = 2.62
    for c, k in enumerate("ABC"):
        txt(bg, "C", X[c] + 1.6, 9.52, NAME[k], fs=7.5, bold=True, halo=False)
        for r_, (t, crop) in enumerate((("W", (130, 600, 1830, 2000)), ("D", (130, 600, 1830, 2000)), ("G", (140, 470, 1175, 1950)))):
            im = Image.open(os.path.join(D, f"{t}-{k}.png")).crop(crop); w = H * im.width / im.height; x0 = X[c] + (3.2 - w) / 2
            a = fig.add_axes([x0 / 17, Y[r_] / 11, w / 17, H / 11]); a.imshow(im, interpolation="lanczos"); a.set_xticks([]); a.set_yticks([])
            for sp in a.spines.values(): sp.set_color("#9aa1aa"); sp.set_linewidth(.5)
    for r_, t in enumerate(("WATER", "DRAINS AND VENTS", "GAS")): txt(bg, "C", .9, Y[r_] + H / 2, t, fs=6.6, rot=90, bold=True, halo=False)
    sx.save(fig, "L-0", pdf)


SHEETS = [(f"{t}-{k}", fn, k) for t, fn in (("W", water), ("D", drains), ("G", gas)) for k in "ABC"] + [("L-0", cover, None)]


def main(only=None):
    m.setup(); setup()
    out = os.path.join(HERE, "drawings", "441-Baird_Drawing-Looks.pdf"); save = sx.save; bad = [0]
    def save2(fig, number, pdf, dpi=None):
        bad[0] += smp.check(fig, number); save(fig, number, pdf, dpi)
    sx.save = save2
    try:
        if only:
            class NoPdf:
                def savefig(self, *a, **k): pass
            for n, fn, k in SHEETS:
                if n in only: print(n); fn(NoPdf(), k)
        else:
            with PdfPages(out) as pdf:
                for n, fn, k in SHEETS: print(n); fn(pdf, k)
            from pypdf import PdfReader, PdfWriter                            # the side-by-side page goes first
            R = PdfReader(out); W = PdfWriter(); n = len(R.pages)
            for i in [n - 1] + list(range(n - 1)): W.add_page(R.pages[i])
            with open(out, "wb") as f: W.write(f)
            sx.squeeze(out); print("wrote", out)
    finally:
        sx.save = save
    print("text clashes:", bad[0])


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a[:2] in ("W-", "D-", "G-", "L-")] or None)
