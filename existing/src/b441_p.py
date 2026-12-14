"""441 Baird St plumbing and gas draft (PB sheets), in the fabrication look the owner picked: two-line pipes at their real width, one
colour per system, fittings, heights and a material list. One system per sheet (water, drains, vents, gas), then combined sheets with
the ducts for coordination. Every pipe comes from ONE model, b441_pr.py; the ducts from the mechanical model, b441_mr.py.

PB-001 notes, fixtures, sizing              PB-101..103 water (basement, first, second)
PB-201..203 drains                           PB-301..303 vents
PB-401 gas                                   PB-501..503 everything together, with the ducts (coordination)
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Circle, Rectangle, Polygon as MPoly  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
import b441_draft as d  # noqa: E402
import b441_looks as lk  # noqa: E402
import b441_m as m  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_mr as mr  # noqa: E402
import b441_pr as pr  # noqa: E402
import b441_samples as smp  # noqa: E402
import sheetx as sx  # noqa: E402

FPI = 8 / 3                                                # 3/8 in. = 1 ft
ISSUE = "PLUMBING DRAFT 1 · 5 DEC 2026"
lk.OD.update({("CW", "1"): .094, ("HW", "1"): .094, ("SAN", "4"): .375, ("V", "3"): .292, ("G", "1"): .11, ("CD", "3/4"): .0875, ("CD", "1"): .11, ("CD", "2"): .198, ("CW", "1-1/4"): .115})
lk.CC["CD"] = ("#dccbf2", "#6a3fa0")
NAME = {"CW": "Cold water", "HW": "Hot water", "SAN": "Drain", "V": "Vent", "G": "Gas", "CD": "Condensate"}
MAT = {"CW": "PEX-A, cold", "HW": "PEX-A, hot (insulated)", "SAN": "PVC DWV drain", "V": "PVC DWV vent", "G": "Black steel, Sch. 40", "CD": "PVC DWV, condensate"}
LVL = {"B": "Basement", "1": "First floor", "2": "Second floor"}
SUB = {"B": "Front building · basement (Apt A)", "1": "Front building · first-floor flat (Apt A)", "2": "Front building · second-floor flat (Apt B)"}
YL = {"B": (13.9, 30.2), "1": (4.6, 20.9), "2": (4.6, 20.9)}
C = "C"
BAD = [0]


def setup():
    m.setup()
    sx.KIND[:] = ["PLUMBING AND GAS · DRAFT", "2 UNITS (IRC) · FULL GUT"]
    sx.ISSUE2[:] = [ISSUE]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", "First pass for the owner to check. Sizes and\nroutes to be confirmed by the licensed plumber."]


def sheet(number, title, lvl, notes, sub=None, scale=None):
    fig, bg = m.sheet(number, title, sub or SUB[lvl], notes, scale=scale or "Scale 3/8 in. = 1 ft on 11 x 17 · true north is down the sheet")
    return fig, bg


def save(fig, number, pdf):
    BAD[0] += smp.check(fig, number); sx.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------- the plan behind the pipes
def base(ax, lvl, joists=False):
    keep = (m.WALLG, m.FXG, m.SUP)
    m.WALLG, m.FXG, m.SUP = "#d3d7dc", "#a3aab3", "#a394b5"
    try: m.base(ax, lvl)
    finally: m.WALLG, m.FXG, m.SUP = keep
    for t in list(ax.texts): t.remove()
    m.beams(ax, lvl, lines=False)                                         # the beams' tags again (their lines stay)
    if lvl == "2": ax.add_patch(Rectangle(d.PBOX2[:2], d.PBOX2[2] - d.PBOX2[0], d.PBOX2[3] - d.PBOX2[1], fill=False, ec="#8a8f96", lw=.5, ls=(0, (3, 1.5)), zorder=5))   # the pipes' box
    if lvl == "B":                                                        # the north half: solid ground
        ax.add_patch(Rectangle((0, 13.0), 30.94, 1.46, fc="#f3efe5", ec="none", hatch="..", zorder=1.7))
        ax.text(15.5, 14.17, "SOLID GROUND, NOT DUG (owner): nothing runs north of this wall", fontsize=4.6, color="#6d5416", ha="center", va="center", zorder=7,
                bbox=dict(boxstyle="square,pad=0.3", fc="#f3efe5", ec="none"))
    if joists:
        y0, y1 = (14.62, 29.8) if lvl in ("B", "1") else (0.2, 29.8)
        for x in pr.JX: ax.plot([x, x], [max(y0, YL[lvl][0]), min(y1, YL[lvl][1])], color="#c9b99a", lw=.35, ls=(0, (5, 3)), zorder=3.2)
    for c_ in ((pr.PC1, pr.PC2) if lvl != "B" else ()):
        ax.text((c_[0] + c_[2]) / 2 + (1.9 if c_ is pr.PC1 else -1.2), c_[1] - .17, "pipe chase", fontsize=3.4, color="#7b828c", ha="center", va="center", zorder=7)
    names = {"B": (((5.1, 17.1), "KS"), ((22.45, 17.05), "LAV"), ((23.98, 17.05), "WC"), ((26.48, 18.6), "TUB"), ((30.3, 17.7), "W/D"), ((7.9, 17.1), "range")),
             "1": (((1.58, 18.2), "TUB"), ((4.25, 17.55), "WC"), ((6.97, 16.3), "LAV"), ((24.52, 16.3), "LAV"), ((26.85, 17.55), "WC"), ((29.36, 18.2), "TUB"), ((29.3, 10.5), "KS"),
                   ((29.6, 9.15), "DW"), ((25.38, 13.3), "W"), ((27.48, 13.3), "D"), ((21.71, 16.3), "WH-1"), ((21.7, 18.95), "F-1"))}
    names["2"] = tuple((p, s.replace("-1", "-2")) for p, s in names["1"])
    for p, s in names[lvl]: lk.txt(ax, C, p[0], p[1], s, fs=4.6, bold=True, col="#6b7480", z=8.3)


def view(fig, lvl, joists=False):
    ax = sx.axes(fig, .75, 3.3, (-.6, 31.5), YL[lvl], FPI); base(ax, lvl, joists)
    return ax


def north(bg, x=12.95, y=9.75):
    lk.north(bg, x, y)


SIZE_SAY = {"1-1/2": '1½"', "1/2": '½"', "3/4": '¾"', "1-1/4": '1¼"'}


def draw(ax, lvl, systems, zones=None, tags=True, by_zone=False, skip=()):
    """Every pipe, riser, valve and mark of these systems on this level (or, for the combined sheets, in these zones)."""
    out = []
    for p in pr.PIPES:
        if p["sy"] not in systems: continue
        if zones is None and p["lvl"] != lvl: continue
        if zones is not None and p["zone"] not in zones: continue
        below = p["zone"] in (pr.BELOW[lvl] if zones is None else by_zone)
        lk.pipe(ax, C, p["sy"], p["size"], p["pts"], below=below, z=9.0 + {"SAN": 0, "V": .1, "G": .2, "CD": .25, "CW": .3, "HW": .35}[p["sy"]])
        out.append(p)
        if not tags or p.get("drop") or p.get("notag") or pr.length(p) < 2.2 or p["size"] in skip: continue
        a, b = max(zip(p["pts"][:-1], p["pts"][1:]), key=lambda s: math.dist(*s)); L = math.dist(a, b)
        if L < 2.2: continue
        f_ = p.get("tf", .5); mx, my = a[0] + (b[0] - a[0]) * f_, a[1] + (b[1] - a[1]) * f_; ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        if not (YL[lvl][0] + .3 < my < YL[lvl][1] - .3): continue
        vert = abs(ux) < .5
        if (uy if vert else ux) < 0: ux, uy = -ux, -uy                       # one normal for every run: +y for east-west runs, -x for north-south ones
        off = (lk.OD[(p["sy"], p["size"])] / 2 + .2) * p.get("ts", {"CW": -1, "HW": 1, "V": 1, "SAN": -1}.get(p["sy"], 1))
        lk.txt(ax, C, mx - uy * off, my + ux * off, SIZE_SAY.get(p["size"], p["size"] + '"'), fs=4.0, rot=90 if vert else 0, col=lk.CC[p["sy"]][1], bold=True, z=12)
    return out


def symbols(ax, lvl, systems):
    for r in pr.RISERS:
        if r["lvl"] == lvl and r["sy"] in systems: lk.updown(ax, C, r["p"], r["sy"], r["size"], up=r["up"])
    if "CW" in systems:
        for v in pr.VALVES:
            if v["lvl"] == lvl: lk.valve(ax, C, v["p"], vert=v.get("vert", False), k=v.get("k", 1.0) * (1.25 if v.get("bv") else 1.0))
    for k in pr.MARKS:
        if k["lvl"] != lvl: continue
        p = k["p"]
        if k["kind"] == "co" and "SAN" in systems:
            ax.add_patch(Circle(p, .17, fc="white", ec=lk.CC["SAN"][1], lw=.8, zorder=11.5)); ax.plot([p[0] - .12, p[0] + .12], [p[1] - .12, p[1] + .12], color=lk.CC["SAN"][1], lw=.6, zorder=11.6)
        elif k["kind"] == "vtr" and "V" in systems:
            ax.add_patch(Circle(p, .3, fc="white", ec=lk.CC["V"][1], lw=1.1, zorder=11.5))
            for sg in (1, -1): ax.plot([p[0] - .21, p[0] + .21], [p[1] - .21 * sg, p[1] + .21 * sg], color=lk.CC["V"][1], lw=.9, zorder=11.6)
        elif k["kind"] == "gm" and "G" in systems:
            ax.add_patch(Rectangle((p[0] - .22, p[1] + .05), .44, .5, fc=lk.CC["G"][0], ec=lk.CC["G"][1], lw=.8, zorder=11.5, clip_on=False))
        elif k["kind"] == "ws" and "CW" in systems:
            ax.add_patch(Rectangle((p[0] - .55, p[1] - .12), 1.1, .24, fc="#eaf2fd", ec=lk.CC["CW"][1], lw=.8, zorder=11.5))
        elif k["kind"] == "hb" and "CW" in systems:
            ax.add_patch(MPoly([(p[0] - .2, p[1]), (p[0] + .2, p[1]), (p[0], p[1] + .4)], closed=True, fc=lk.CC["CW"][0], ec=lk.CC["CW"][1], lw=.8, zorder=11.5))
        elif k["kind"] == "wb" and ("CW" in systems or "SAN" in systems):
            ax.add_patch(Rectangle((p[0] - .3, p[1] - .1), .6, .2, fc="white", ec="#4a5562", lw=.7, zorder=11.4)); lk.txt(ax, C, p[0], p[1], "WB", fs=3.0, bold=True, col="#4a5562", z=11.5, halo=False)
        elif k["kind"] == "cr" and ("CD" in systems or "SAN" in systems):                  # the condensate receptor: a trapped 2 in. standpipe, open on top
            ax.add_patch(Rectangle((p[0] - .16, p[1] - .1), .32, .2, fc="white", ec=lk.CC["CD"][1], lw=.8, zorder=11.4)); lk.txt(ax, C, p[0], p[1], "CR", fs=2.8, bold=True, col=lk.CC["CD"][1], z=11.5, halo=False)
        elif k["kind"] == "fdb" and ("SAN" in systems or "V" in systems):                 # FD-B: DH-1's floor drain, grate on the storage floor
            ax.add_patch(Rectangle((p[0] - .13, p[1] - .13), .26, .26, fc="white", ec=lk.CC["SAN"][1], lw=.8, zorder=11.4)); ax.add_patch(Circle(p, .07, fc="none", ec=lk.CC["SAN"][1], lw=.5, zorder=11.5))
        elif k["kind"] == "cdco" and "CD" in systems:
            ax.add_patch(Circle(p, .14, fc="white", ec=lk.CC["CD"][1], lw=.8, zorder=11.5)); ax.plot([p[0] - .1, p[0] + .1], [p[1] - .1, p[1] + .1], color=lk.CC["CD"][1], lw=.6, zorder=11.6)
        elif k["kind"] == "exit" and "SAN" in systems:
            ax.annotate("", xy=(p[0], p[1] + .75), xytext=(p[0], p[1] + .1), arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.22", color=lk.CC["SAN"][1], lw=1.0), zorder=12)


def notes_on(ax, items, fs=4.8):
    for it in items:
        anchor, pos, s = it[:3]; sy = it[3] if len(it) > 3 else None
        lk.note(ax, C, anchor, pos, s, fs=fs, sy=sy)


def legend(bg, x, y, rows, title="On this sheet"):
    lk.txt(bg, C, x, y, title, fs=6.2, ha="left", bold=True, halo=False); y -= .27; k = 1 / FPI
    for row in rows:
        kind = row[0]
        if kind in lk.CC and len(row) >= 3: lk.pipe(bg, C, kind, row[1], [(x, y), (x + .6, y)], k=max(k, .05 / lk.OD[(kind, row[1])]), below=len(row) > 3); s = row[2]
        elif kind in ("up", "down"): lk.updown(bg, C, (x + .3, y), row[1], row[2], up=kind == "up", k=.085 / max(.16, lk.OD[(row[1], row[2])] * .75)); s = row[3]
        elif kind == "gm": bg.add_patch(Rectangle((x + .22, y - .07), .16, .14, fc=lk.CC["G"][0], ec=lk.CC["G"][1], lw=.8)); s = row[1]
        elif kind == "valve": lk.valve(bg, C, (x + .3, y), k=k * 2.2); s = row[1]
        elif kind == "co": bg.add_patch(Circle((x + .3, y), .06, fc="white", ec=lk.CC["SAN"][1], lw=.8)); bg.plot([x + .26, x + .34], [y - .04, y + .04], color=lk.CC["SAN"][1], lw=.6); s = row[1]
        elif kind == "vtr": bg.add_patch(Circle((x + .3, y), .09, fc="white", ec=lk.CC["V"][1], lw=1.1)); [bg.plot([x + .237, x + .363], [y - .063 * sg, y + .063 * sg], color=lk.CC["V"][1], lw=.9) for sg in (1, -1)]; s = row[1]
        elif kind == "duct": bg.add_patch(Rectangle((x, y - .05), .6, .1, fc="#efe6f6", ec="#8a6aa8", lw=.5)); s = row[1]
        elif kind == "joist": bg.plot([x, x + .6], [y, y], color="#c9b99a", lw=.6, ls=(0, (5, 3))); s = row[1]
        elif kind == "clash": bg.add_patch(Circle((x + .3, y), .08, fc="none", ec="#c62828", lw=1.1)); s = row[1]
        else: s = row[1]
        lk.txt(bg, C, x + .78, y, s, fs=4.8, ha="left", halo=False); y -= .215
    return y


def material(bg, x, y, lvl, systems, extra=(), title=None):
    rows = [["Item", "Size", "Length"]]
    for (sy, size), L in sorted(pr.takeoff(lvl, systems).items(), key=lambda kv: (list(lk.CC).index(kv[0][0]), -lk.OD[kv[0]])):
        rows.append([MAT[sy], size + " in.", f"{math.ceil(L * 1.1 / 5) * 5:.0f} ft"])
    rows += [list(r) for r in extra]
    return lk.tbl(bg, C, x, y, title or "Material list · this sheet (plan runs + 10 %)", [1.75, .62, 1.0], rows, fs=4.6, rh=.165)


def para(bg, x, y, title, lines, fs=4.8, lh=.152):
    lk.txt(bg, C, x, y, title, fs=6.2, ha="left", bold=True, halo=False); y -= .25
    for ln in lines: lk.txt(bg, C, x, y, ln, fs=fs, ha="left", halo=False, col="#1d2530"); y -= lh
    return y


def on_sheet(row, lvl):
    """A legend row stays only if its symbol is on this level's sheet."""
    if row[0] in ("up", "down"): return any(r["lvl"] == lvl and r["sy"] == row[1] and r["up"] == (row[0] == "up") for r in pr.RISERS)
    if len(row) == 4 and row[3] is True: return any(p["lvl"] == lvl and p["sy"] == row[0] and p["zone"] in pr.BELOW[lvl] for p in pr.PIPES)
    return True


def plan_note(lvl, wb=True):
    t = {"B": ["Dotted box with a dark bar: the electric", "panel SP-B and its 30 x 36 in. clear", "space. Tan rectangle: a bed."],
         "1": ["Only the north part of the floor is", "shown: the south rooms have no", "plumbing. Dotted box with a dark bar:", "the electric panel and its clear space."],
         "2": ["Only the north part of the floor is", "shown: the south rooms have no", "plumbing. Dotted box with a dark bar:", "the electric panel and its clear space."]}[lvl]
    return ("The grey plan", t + (["WB: the washer box."] if wb else []))


def roof_key(ax, org=(11.3, 5.3), k=.176):
    """A small plan of the whole roof on the second floor's vent sheet: the two plumbing vents and the two furnace vent kits (north down, as the plans)."""
    T = lambda q: (org[0] + q[0] * k, org[1] + q[1] * k)
    b = mr.FOOT.bounds; col = lk.CC["V"][1]
    ax.add_patch(Rectangle((org[0] - .25, org[1] - .25), b[2] * k + .5, b[3] * k + 1.15, fc="white", ec="#4a5562", lw=.7, zorder=14))
    ax.add_patch(MPoly([T(q) for q in mr.FOOT.exterior.coords], closed=True, fc="#f4f4f1", ec="#4a5562", lw=.8, zorder=14.1))
    ax.text(org[0] - .1, org[1] + b[3] * k + .62, "ROOF KEY PLAN (whole house, north down)", fontsize=4.6, fontweight="bold", color="#1d2530", va="center", zorder=15)
    ax.text(org[0] - .1, org[1] + b[3] * k + .28, "the two plumbing vents and the two furnace vent kits", fontsize=3.8, color="#4a5562", va="center", zorder=15)
    kits = [v["kit"] for v in mr.VENTS.values()]
    for q in kits: ax.add_patch(Circle(T(q), .07, fc="#bfe0da", ec="#1f7a6d", lw=.5, zorder=14.4))
    kc = (sum(q[0] for q in kits) / len(kits), sum(q[1] for q in kits) / len(kits))
    ax.text(T(kc)[0], T(kc)[1] - .42, f"{len(kits)} vent kits\n(MB-103)", fontsize=3.4, color="#1f7a6d", ha="center", va="center", zorder=15, linespacing=1.0)
    for nm, t in (("VTR-E", pr.VTR_E), ("VTR-W", pr.VTR_W)):
        near = min(kits, key=lambda q: math.dist(q, t)); dd = math.dist(near, t)
        ax.plot(*zip(T(t), T(near)), color=col, lw=.4, ls=(0, (2, 1.5)), zorder=14.2)
        ax.add_patch(Circle(T(t), .13, fc="white", ec=col, lw=.9, zorder=14.5))
        mid = ((T(t)[0] + T(near)[0]) / 2, (T(t)[1] + T(near)[1]) / 2)
        ax.text(mid[0] + (.38 if nm == "VTR-W" else 0), mid[1] + (.0 if nm == "VTR-W" else .2), f"{dd:.1f} ft", fontsize=3.4, color=col, ha="center", va="center", zorder=15)
        ax.text(T(t)[0] - (.62 if nm == "VTR-W" else 0), T(t)[1] + (.0 if nm == "VTR-W" else -.34), nm, fontsize=3.8, fontweight="bold", color=col, ha="center", va="center", zorder=15)
    w = pr.VTR_W; fx, fy = b[2] - w[0], b[3] - w[1]                              # VTR-W from the outside faces of the west and south walls
    ax.plot(*zip(T(w), T((b[2], w[1]))), color="#4a5562", lw=.35, zorder=14.2); ax.plot(*zip(T(w), T((w[0], b[3]))), color="#4a5562", lw=.35, zorder=14.2)
    ax.text(T((19.9, 2.5))[0], T((19.9, 2.5))[1], f"VTR-W: {m.ftin(fx, 1)} from the west\nwall, {m.ftin(fy, 1)} from the south\nwall (outside faces)", fontsize=3.3, color="#4a5562", ha="left", va="center", zorder=15, linespacing=1.15)
    e = pr.VTR_E; ax.plot(*zip(T(e), T((0, e[1]))), color="#4a5562", lw=.35, zorder=14.2)
    ax.text((T(e)[0] + T((0, e[1]))[0]) / 2, T(e)[1] + .16, m.ftin(e[0]), fontsize=3.3, color="#4a5562", ha="center", va="center", zorder=15)
    ax.text(T((b[2] / 2, 0))[0], T((0, 0))[1] + .14, "north wall", fontsize=3.2, color="#7b828c", ha="center", va="center", zorder=15)
    ax.text(T((b[2] / 2, b[3]))[0], T((0, b[3]))[1] - .14, "south wall (street)", fontsize=3.2, color="#7b828c", ha="center", va="center", zorder=15)


def frame(pdf, number, title, lvl, head_sub, side, systems, items, leg, extra, how, joists=False, after=None):
    leg = [r for r in leg if on_sheet(r, lvl)]; side = list(side) + [plan_note(lvl, "CW" in systems or "SAN" in systems)]
    fig, bg = sheet(number, title, lvl, side)
    m.head(bg, title, head_sub)
    ax = view(fig, lvl, joists); north(bg)
    draw(ax, lvl, systems); symbols(ax, lvl, systems); notes_on(ax, items)
    if after: after(ax)
    legend(bg, .75, 3.0, leg); material(bg, 4.05, 3.08, lvl, systems, extra)
    para(bg, 7.85, 3.0, how[0], how[1])
    save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------- water
def water(pdf, lvl):
    n = {"B": "PB-101", "1": "PB-102", "2": "PB-103"}[lvl]; apt = "B" if lvl == "2" else "A"; k = "2" if lvl == "2" else "1"
    leg = [("CW", "1-1/4", "Water service, 1-1/4 in. PEX") if lvl == "B" else ("CW", "1", "Cold water main, 1 in. PEX"), ("CW", "3/4", "Cold water, PEX"), ("HW", "3/4", "Hot water, PEX, insulated"),
           ("valve", "Ball valve, full port"), ("up", "CW", "1", "Pipe going up"), ("down", "HW", "3/4", "Pipe going down")]
    if lvl == "B":
        bx = (pr.BV[0][0] + pr.BV[1][0]) / 2
        items = [(pr.WS, (25.3, 21.6), "WS: the water service comes in, ASSUMED here (find the\nmeter and the line). At the wall: a service valve, a gauge,\na PRV if over 80 psi. The MAIN VALVE is upstairs,\nin the first floor's mech. closet (owner).", "CW"),
                 ((27.0, pr.YB), (24.3, 18.75), "Service, 1-1/4 in. PEX: through the joists\n(1-5/8 in. holes at mid-depth) to the riser\nunder mech. closet 1", "CW"),
                 (pr.RS, (17.3, 21.75), "UP into mech. closet 1, just inside its doors: the service\nriser, 1-1/4 in. On it, 4 ft over the first floor: the\nMAIN VALVE OF THE HOUSE. Apt A's cold and hot\ncome back DOWN 2 ft to the west (PB-102)", "CW"),
                 ((bx, pr.YB + .1), (15.9, 18.95), "BASEMENT DISCONNECT: two 3/4 in. ball\nvalves (cold, hot) on the storage room's\nceiling, tagged. Closed: every basement\nfixture and HB-1 is off; the first floor stays on", "HW"),
                 ((12.0, pr.YA), (9.9, 19.4), "Four 3/4 in. lines through the joists (1-1/8 in. holes at\nmid-depth, 3-5/8 in. apart). Two go ON to bath 1 upstairs:\nnot behind the disconnect. Two are the basement's own cold\nand hot, with 1/2 in. drops in the furred north wall to the\nlavatory, toilet, tub valve, washer box and kitchen sink", "CW"),
                 ((5.5, 15.2), (3.4, 21.3), "Up to bath 1's chase: 3/4 in. CW + HW.\nDown in the wall furring:\n1/2 in. CW + HW to the kitchen sink", "CW"),
                 ((5.9, 24.0), (9.3, 24.6), "HB-1: 1/2 in. between two joists to a\nfrost-proof hose bibb with a vacuum\nbreaker on the south wall (owner: wanted?)", "CW")]
        side = [("This sheet", ["Water on the basement's ceiling: the", "service to the riser under mech.", "closet 1, Apt A's cold and hot along", "the north wall, the BASEMENT",
                                "DISCONNECT and the drops to the", "basement's own fixtures."]),
                ("How it runs", ["PEX through holes in the joists,", "never hung under them: the ducts own", "the space below (MB-101). Holes at", "mid-depth, 2 in. from the joist's edges,",
                                 "not in the end 6 in. Hot pipes: 1/2 in.", "wall insulation, R-3."]),
                ("Assumed: verify", ["Where the service comes in, its size", "and pressure. The joists (north-south,", "16 in. o.c., 2x10). Every hole size",
                                    "against the real joists (structural)."])]
        how = ("How this level is fed", ["One service, one meter (ASSUMED). It runs to mech. closet 1 on the first floor: the house's MAIN VALVE", "and each apartment's own valve are there (PB-102, MB-401). Apt A's cold and hot come back down to this",
                                         "ceiling. Two lines go on to bath 1 upstairs; the basement's own two lines hang off them through the", "BASEMENT DISCONNECT (two valves), so the basement can be shut off alone, any time.",
                                         "Sizes: IRC Table P2903.7 at 40 to 49 psi (assumed): verify the street pressure.", "Test: 100 psi water or 50 psi air (PEX maker's limits), 15 min, before closing in."])
        extra = [("Ball valve (service, at the wall)", "1-1/4 in.", "1"), ("Ball valve (basement disconnect)", "3/4 in.", "2"), ("Hose bibb, frost-proof, 12 in.", "1/2 in.", "1"), ("Fixture stops, quarter-turn", "1/2 in.", "8")]
    else:
        wh, f_, cl = f"WH-{k}", f"F-{k}", f"closet {k}"
        rr = pr.RA if lvl == "1" else pr.RB
        t1 = ("Mech. closet 1: the water service comes UP just inside the doors.\nOn the riser, 4 ft up: the MAIN VALVE OF THE HOUSE (owner).\nOn the stub beside it: a 1 in. ball valve = Apt A's own valve.\nThen 3/4 in. cold to WH-1 (its shutoff, a 2 gal expansion tank),\n3/4 in. hot out. At the closet's back: Apt A's cold and hot go\nDOWN to the basement ceiling. The riser goes on UP as CW-B"
              if lvl == "1" else "Mech. closet 2: Apt B's 1 in. cold riser comes UP just inside the\ndoors, from the main valve in closet 1. On its stub: a 1 in. ball\nvalve = Apt B's own valve, in its own flat. Then 3/4 in. cold to\nWH-2 (its shutoff, a 2 gal expansion tank), 3/4 in. hot out")
        items = [((rr[0] + .05, rr[1] - .05), (17.8, 12.6), t1, "CW"),
                 ((23.9, pr.YCW), (21.6, 10.6), "Bath 2's chase: 3/4 in. CW + HW,\ncold CL +1'-6\", hot CL +1'-10\".\n1/2 in. stubs: lavatory, toilet (cold)", "CW"),
                 ((25.38, 14.62), (22.9, 8.4), "Washer box in the wall,\n+3'-6\": 1/2 in. CW + HW\nfrom the chase behind it", "HW"),
                 ((29.0, 14.6), (26.5, 11.4), "Tub valve: 1/2 in. CW + HW in the wall,\npressure-balanced, 120 F max.", "CW"),
                 ((30.35, 13.0), (26.3, 9.3), "Kitchen sink: 1/2 in. CW + HW inside the\nbase cabinets (not in the outside wall),\n10-1/2 in. over the floor where they pass\nthe dryer's duct (PB-50" + ("2" if lvl == "1" else "3") + "); DW off the hot stop", "CW"),
                 ((4.0, pr.YCW), (6.0, 12.4), "Bath 1's chase: 3/4 in. CW + HW,\n1/2 in. stubs to the lavatory, toilet\n(cold) and the tub valve in the wall", "CW")]
        if lvl == "1":
            items += [((5.6, 15.0), (11.6, 12.4), "CW + HW up from the\nbasement ceiling (PB-101)", "HW")]
        else:
            items += [((16.0, 14.54), (13.5, 11.2), "To bath 1: 3/4 in. CW + HW at the top of the hall soffit,\nalong its north face, over the two registers' boots. They\npass SOUTH of beam B-2's posts at each end of the hall:\na 3 x 4 in. box in bedroom 1's entry corner, then in the\nwall of its entry (1 in. holes in the studs, not the post).", "CW")]
        side = [("This sheet", [f"Apt {apt}'s water on this floor: the", f"heater {wh} in the mech. closet, the", "two chases behind the baths' toilets", "and sinks, the washer box and the",
                                "kitchen sink."]),
                ("Chases", ["6 in. deep, behind the toilet and the", "vanity of each bath (D-102, D-103).", "All water, drain and vent pipes of a", "bath stand in its chase; an access",
                            "panel at each tub valve."]),
                ("Verify", ["Fixture rough-in heights against the", "chosen fixtures. Closet at large scale,", "with every hookup: MB-401, MB-402."])]
        how = (f"How Apt {apt} is fed", [f"Cold comes up just inside the closet's doors to {'the main valve and ' if lvl == '1' else ''}Apt {apt}'s valve, then to {wh} and the chases. Hot leaves {wh} and", "follows the cold. Bath 2, the washer and the kitchen are fed from the closet through its west wall;",
                                        ("bath 1 from the basement ceiling (PB-101), up into its chase." if lvl == "1" else "bath 1 across the hall in the soffit: no water pipe goes in the attic or in an outside wall."),
                                        "Farthest hot tap: about " + ("25" if lvl == "1" else "30") + " ft of pipe from the heater. A 2 gal expansion tank on the heater's cold pipe",
                                        "(MB-401; needed wherever the service has a PRV or check valve). Relief valve piped to the heater's pan;", "the pan's 1 in. drain goes to the 2 in. drain stack, exposed at the closet's back (PB-201)."])
        extra = ([("Ball valve (the HOUSE's main)", "1-1/4 in.", "1")] if lvl == "1" else []) + [("Ball valve (the flat's own valve)", "1 in.", "1"), ("Ball valve (at the heater)", "3/4 in.", "1"), ("Expansion tank, 2 gal", "3/4 in.", "1"),
                 ("Fixture stops, quarter-turn", "1/2 in.", "9"), ("Washer box, recessed", "-", "1"), ("Tub / shower valve, pressure-bal.", "1/2 in.", "2")] + ([("Firestop at the 1-hr floor, PEX main", "1 in.", "1")] if lvl == "2" else [])
    frame(pdf, n, f"{LVL[lvl]}: water (cold and hot)", lvl, f"Water only. Drains: PB-20{'123'['B12'.index(lvl)]}. Vents: PB-30{'123'['B12'.index(lvl)]}. Everything together with the ducts: PB-50{'123'['B12'.index(lvl)]}. "
          "Pipes at their real width; dashed = not on this floor (below it or above it).", side, ("CW", "HW"), items, leg, extra, how)


# ---------------------------------------------------------------------------------------------- drains
def drains(pdf, lvl):
    n = {"B": "PB-201", "1": "PB-202", "2": "PB-203"}[lvl]; i = "B12".index(lvl)
    leg = [("SAN", "3", "Drain, PVC, on this floor"), ("SAN", "3", "Drain under this floor (dashed)", True), ("down", "SAN", "3", "Stack, through the floor"),
           ("co", "Cleanout"), ("joist", "Joist, ASSUMED (16 in. o.c.)")]
    if lvl == "B":
        items = [((14.0, 17.6), (13.5, 21.0), "Building drain, 3 in., under the slab at 1/4 in. per ft,\nfrom S-1 west along the north rooms. PROPOSED route:\ncamera the existing drain first and reuse it if sound.", "SAN"),
                 ((28.4, 24.0), (23.2, 26.2), "4 in. from here to the outside.\nWhere it leaves and how deep the\nsewer is: NOT KNOWN (ASSUMED south,\ntoward Baird St). If the sewer is too\nhigh: a sewage ejector for this level.", "SAN"),
                 ((24.8, 16.5), (20.5, 22.6), "Basement bath, wet-vented (IPC 912):\nthe lavatory's 2 in. drain vents the toilet\nand the tub on one 3 in. branch;\nnothing else joins this branch", "SAN"),
                 (pr.S1, (3.2, 19.9), "S-1, 3 in.: bath 1 of both floors.\nCleanout at its foot. The basement\nkitchen sink joins it in the furring.", "SAN"),
                 (pr.WD, (27.6, 21.5)[::1], "S-2 (3 in.) and S-3 (2 in.) meet on the\nceiling over the tub and drop together\nin the bath / W-D wall; cleanout", "SAN"),
                 ((29.3, 15.6), (30.3, 13.2)[::1], "", None)]
        items = items[:-1] + [((29.3, 16.0), (29.45, 20.45), "Washer: 2 in. standpipe\nand trap in the furring", "SAN"),
                              ((25.0, 17.15), (17.9, 19.75), "Condensate and pan drains: a 2 in. PVC line, oversized on\npurpose (owner: never a clog). Down the closets' back corner\n(exposed), through the joists (2-1/2 in. holes at mid-depth), 1/8 in. per ft or\nmore; a cleanout at each turn (circles)", "CD"),
                              ((19.6, 16.4), (16.3, 15.7), "FD-B: DH-1's floor drain, 2 in., under the slab into the\nbuilding drain (no pump). Its hose ends open over the\ngrate, 1 in. or more above it (air gap). A trap-seal device\n(the trap dries when DH-1 is off). Vented up the storage's west wall (PB-301).\nIf the sewer is too high, FD-B drains to the ejector's sealed basin instead", "SAN"),
                              (pr.CR, (30.1, 12.75), "CR: the condensate line's OWN\nreceptor, a 2 in. standpipe with a\ntrap and a vent, in the furring.\nThe line ends open over it (air\ngap); nothing else drains into it", "CD")]
        side = [("This sheet", ["The drains under the basement slab", "(dashed), the basement's own fixtures,", "and where the stacks from the two", "floors above land."]),
                ("Not known", ["The existing building drain: where", "it is, its size, its state, where it", "leaves and the sewer's depth. Camera", "it before pricing. A backwater valve",
                               "if the street's manhole is higher than", "this floor (IPC 715)."]),
                ("Slab", ["Saw-cut only the trenches drawn;", "bed the pipe in sand; a sleeve under", "each wall footing (structural)."])]
        how = ("How the drains work", ["Three stacks bring the two floors down: S-1 behind bath 1's toilets, S-2 behind bath 2's, S-3 for the", "two tubs of bath 2 and the two kitchen sinks. S-2 and S-3 join on the basement ceiling (over the tub,",
                                       "below the joists) and drop in the wall between the bath and the W/D. All drains 1/4 in. per ft.", "Load: Apt A 28 (with FD-B) + Apt B 16 = 44 drainage fixture units: 3 in. carries S-1's 14 and FD-B's 2; the last run is 4 in.",
                                       "Condensate and the heaters' pan drains: one 2 in. line (oversized) to its own trapped receptor CR, ending open (air gap).", "Test: 10 ft head of water or 5 psi air, 15 min, before the slab is patched."])
        extra = [("Cleanout, flush with the floor", "3 / 4 in.", "4"), ("Washer box with standpipe", "2 in.", "1"), ("Receptor CR: standpipe and trap", "2 in.", "1"), ("Cleanout tee, condensate line", "2 in.", "2")]
    else:
        ap = "A" if lvl == "1" else "B"; un = "in the basement's ceiling" if lvl == "1" else "inside this floor's joists (the 1-hr floor)"
        items = [((2.3, 15.45), (2.6, 12.3), "Tub: 1-1/2 in. trap and arm under\nthe floor, through two joists\n(2-1/8 in. holes at mid-depth),\nvent at the chase's end, on to S-1", "SAN"),
                 (pr.S1, (7.6, 12.3), "S-1, 3 in. stack in the chase.\nToilet: 3 in. arm between two\njoists, straight to the stack", "SAN"),
                 ((6.0, pr.YD), (12.4, 12.3), "Lavatory: 2 in. in the chase,\nCL +10 in., 1/4 in. per ft\nto the stack", "SAN"),
                 ((25.4, pr.YD), (21.5, 11.3), "Lavatory + washer standpipe:\n2 in. in the chase to S-2;\nthe washer's trap is in the chase,\nits box in the kitchen wall", "SAN"),
                 (pr.S2, (25.0, 8.9), "S-2, 3 in. stack behind the toilet", "SAN"),
                 ((30.25, 13.0), (27.2, 11.2), "Kitchen sink (+ DW): 2 in. arm in the\nbase cabinets, through the wall,\nvent in the wall, down under the\ntub's rim, then one joist to S-3", "SAN"),
                 ((28.9, 15.45), (25.9, 19.25), "Tub 2: 1-1/2 in. through one joist to\nits vent at the chase's end, then S-3 (2 in.)", "SAN"),
                 ((20.87, 17.95), (16.8, 9.6), "Mech. closet: the coil's and furnace's\ncondensate and the heater's pan drain,\n1 in., to the 2 in. drain stack at the\ncloset's back, exposed (MB-401)", "CD")]
        side = [("This sheet", [f"Apt {ap}'s drains: every fixture's arm", "to its stack. Dashed = under this", f"floor, {un.split(' (')[0]}.", "Solid = in a chase, wall or cabinet."]),
                ("Why the chases", ["The baths' north wall stands on the", "basement's foundation wall: no pipe", "can go down inside it. So every stack", "and drop is in a 6 in. chase just",
                                    "south of it (owner to approve: each", "toilet and vanity sits 6 in. forward)."]),
                ("Joists: ASSUMED", ["North-south, 16 in. o.c., 2x10. Each", "toilet arm lies between two joists.", "Open the ceiling and look before", "ordering; hole sizes by the engineer."])]
        if lvl == "2": side[0][1].append("Each stack: a listed firestop collar"); side[0][1].append("where it passes the 1-hr floor.")
        how = (f"How Apt {ap}'s fixtures drain", ["Toilets: a 3 in. arm lying between two joists, straight north to the stack behind the toilet.", "Lavatories and the washer: above the floor, inside the chase, to the same stack.",
                                               "Tubs: the trap under the floor, a 1-1/2 in. arm through one or two joists to the chase.", "Kitchen sink: the floor under it is over solid ground, so its drain runs in the cabinets to bath 2's",
                                               "wall and drops under the tub's rim. Trap arms: 6 ft max. for 1-1/2 in., 8 ft for 2 in. (IPC 909.1).",
                                               "Under this floor everything is " + un + "."])
        extra = [("Closet flange", "3 in.", "2"), ("Tub waste and overflow", "1-1/2 in.", "2"), ("Washer box with standpipe", "2 in.", "1"), ] + ([("Firestop collar at the 1-hr floor, stacks", "2 / 3 in.", "3"), ("Firestop collar, drain stack (mech. chase)", "2 in.", "1")] if lvl == "2" else [])
    frame(pdf, n, f"{LVL[lvl]}: drains", lvl, f"Drains only. Water: PB-10{i + 1}. Vents: PB-30{i + 1}. Everything together with the ducts: PB-50{i + 1}. Pipes at their real width; all drains fall 1/4 in. per ft.",
          side, ("SAN", "CD"), items, leg + [("CD", "1", "Condensate, pan drains (1 in.; stack 2 in.)")], extra, how, joists=True)


# ---------------------------------------------------------------------------------------------- vents
def vents(pdf, lvl):
    n = {"B": "PB-301", "1": "PB-302", "2": "PB-303"}[lvl]; i = "B12".index(lvl)
    leg = [("V", "2", "Vent, PVC"), ("V", "2", "Vent above this floor (dashed)", True), ("up", "V", "2", "Vent going up")] + ([("vtr", "Vent through the roof, 3 in.")] if lvl == "2" else [])
    if lvl == "B":
        items = [((22.6, 15.1), (19.0, 19.0), "Lavatory's vent, 1-1/2 in.: in the wall furring,\n3'-6\" up, then up into bath 2's chase.\nIt is the dry vent of the wet-vented bath (PB-201).", "V"),
                 ((28.4, 15.1), (26.4, 22.0), "Washer's vent, 1-1/2 in.: in the wall furring,\n3'-6\" up, then up into bath 2's chase. The\ncondensate receptor CR's vent joins it here", "V"),
                 ((4.87, pr.YV), (5.5, 19.4), "Kitchen sink's vent, 1-1/2 in.:\nup in the furring into bath 1's chase", "V"),
                 ((20.0, 15.8), (16.3, 15.7), "FD-B's vent (DH-1's floor drain), 1-1/2 in.: up the storage's\nwest wall from its trap arm, 42 in. up, then along the north\nfurring into the lavatory's vent (the wet-vented bath's dry\nvent: the plumber confirms IPC 912 allows it, else its own vent)", "V")]
        side = [("This sheet", ["The basement's vents. Each rises into", "a first-floor chase and joins that", "floor's vent header 3'-6\" above the", "first floor (PB-302)."]),
                ("Rule", ["A vent stays a dry pipe until it is", "6 in. above the highest fixture it", "serves; it slopes back to its drain."])]
        how = ("How the basement is vented", ["The bath is one wet-vented group (IPC 912): the lavatory's vent serves the toilet and the tub.", "The kitchen sink and the washer have their own vents; the condensate receptor's vent joins the washer's. All three rise into the first floor's chases."])
        extra = []
    else:
        ap = "A" if lvl == "1" else "B"
        items = [((4.0, pr.YV), (5.0, 12.3), "Bath 1: a vent on every trap\n(tub 1-1/2, toilet 2, lavatory 1-1/2 in.),\njoined by a 2 in. header in the chase,\n3'-6\" above the floor", "V"),
                 (pr.VS1, (11.6, 12.3), "VS-1, 2 in. riser" + (":\nup through Apt B's chase" if lvl == "1" else " from Apt A,\njoins here; on up to the attic"), "V"),
                 ((24.1 if lvl == "1" else 24.6, pr.YV), (21.6, 11.3), "Bath 2 + washer: the same,\na 2 in. header in the chase", "V"),
                 (pr.VS2, (25.3, 9.0), "VS-2, 2 in. riser" + (" up" if lvl == "1" else " from Apt A joins; up"), "V"),
                 (pr.KV, (27.05, 9.95), "KV: the kitchen sink's vent,\n" + ("1-1/2 in., up in the\ntub's valve wall" if lvl == "1" else "2 in. from here\n(both sinks), up"), "V")]
        if lvl == "1": items += [((23.95, pr.YV), (18.4, 13.2), "From the basement: the bath's and the\nwasher's vents join this header;\nthe kitchen sink's joins bath 1's", "V")]
        else:
            items += [(pr.VTR_E, (9.5, 17.9), f"VTR-E, 3 in. through the roof,\n12 in. above it; {min(math.dist(pr.VTR_E, v['kit']) for v in mr.VENTS.values()):.1f} ft from\nthe nearest furnace vent kit", "V"),
                      (pr.VTR_W, (22.5, 19.6)[::1], "", None)]
            items = items[:-1] + [((28.3, 19.6), (24.9, 20.48), "In the attic, 2 in., sloped back, to VTR-W on the south\nslope: off this view, placed on the ROOF KEY PLAN below", "V")]
        side = [("This sheet", [f"Apt {ap}'s vents: one on every trap,", "a header in each chase, a riser.", "Dashed = in the attic." if lvl == "2" else "The risers go on up through Apt B's", "" if lvl == "2" else "chases to the attic (PB-303)."]),
                ("Roof", ["Two terminals, 3 in., flashed with the", "reroof: VTR-E over bath 1 (north", "slope), VTR-W on the south slope.", "Each 10 ft or more from the two",
                          "furnace vent kits' air intakes", "(IPC 903.5; MB-103)."]),
                ("1-hr floor", ["VS-1 and VS-2 pass it in the chases,", "KV in the tub's valve wall: each in a", "listed firestop collar (R302.4.1)."])]
        side[0] = (side[0][0], [s for s in side[0][1] if s])
        how = (f"How Apt {ap} is vented", ["Every trap has its own vent: tub and lavatory 1-1/2 in., toilet 2 in. (off the top of its arm), washer", "1-1/2 in., kitchen sink 1-1/2 in. In each chase they join a 2 in. header 3'-6\" above the floor",
                                        "(6 in. over the highest rim), and one 2 in. riser leaves each chase." + (" Apt A's risers pass up through", "Apt B's chases and join Apt B's headers there." if lvl == "1" else ""),
                                        ] if False else ["Every trap has its own vent: tub and lavatory 1-1/2 in., toilet 2 in. (off the top of its arm), washer", "1-1/2 in., kitchen sink 1-1/2 in. In each chase they join a 2 in. header 3'-6\" above the floor",
                                                         "(6 in. over the highest rim), and one 2 in. riser leaves each chase.",
                                                         "Apt A's risers pass up through Apt B's chases and join Apt B's headers there." if lvl == "1" else "In the attic the risers run between the ceiling joists, sloped back, to the two roof terminals.",
                                                         "No air admittance valves."])
        extra = [("Firestop collar at the 1-hr floor", "2 in.", "3")] if lvl == "1" else [("Roof flashing boot", "3 in.", "2"), ("Increaser at the roof", "2 x 3 in.", "2")]
    frame(pdf, n, f"{LVL[lvl]}: vents", lvl, f"Vents only. Drains: PB-20{i + 1}. Water: PB-10{i + 1}. Everything together with the ducts: PB-50{i + 1}.", side, ("V",), items, leg, extra, how, after=roof_key if lvl == "2" else None)


# ---------------------------------------------------------------------------------------------- gas
GASCAP = smp.GASCAP
GAS_LOAD = mq.system("1")["furn"] // 1000                                   # kBtu/h: each apartment's only gas load is its furnace (the water heaters are electric, owner)
assert mq.system("2")["furn"] // 1000 == GAS_LOAD


def gas_runs():
    out = {}
    for k, g, up in (("1", pr.GA, 7.0), ("2", pr.GB, 16.0)):
        main = next(p for p in pr.PIPES if p["sy"] == "G" and p["lvl"] == "B" and p["apt"] == k)
        inside = max(pr.length(p) for p in pr.PIPES if p["sy"] == "G" and p["lvl"] == k and p.get("fx"))
        tot = pr.length(main) + up + 2.0 + inside + 3.0                      # plan run + the rise + the closet + drops and the meter's set
        col = next(c for c in sorted(GASCAP) if c >= tot)
        i = next(j for j, v in enumerate(GASCAP[col]) if v >= GAS_LOAD)                 # the smallest pipe that carries the furnace over the whole run (1,000 Btu per cu ft)
        main = ("1/2", "3/4", "1")[i]
        if main != pr.GAS_MAIN: print(f"   PB-401: closet {k}'s gas main sizes to {main} in., the pipe model has {pr.GAS_MAIN} in. (b441_pr.GAS_MAIN)")
        out[k] = dict(run=tot, col=col, cap=GASCAP[col], main=main, main_cap=GASCAP[col][i])
    return out


def gas(pdf):
    fig, bg = sheet("PB-401", "Gas: meters to the two mech. closets", "B", [
        ("This sheet", ["Gas for the two gas appliances: the", "furnace in each apartment's mech.", "closet. Water heaters, ranges and", "dryers are electric."]),
        ("Meters", ["Where they are today (owner): south", "wall, a couple of feet west of the", "electric meters. The gas company sets", "them and checks their clearance to",
                    "the new electric meter socket."]),
        ("Rules", ["Black steel, Sch. 40, threaded. No", "fitting inside a wall but a coupling.", "Each appliance: a shut-off within 6 ft,", "a union and a sediment trap. Test 3 psi,",
                   "10 min, before covering (IFGC 406.4)."])], sub="Front building · both apartments")
    m.head(bg, "Gas: from the meters to the two mech. closets", "Gas only. Plan of the basement ceiling; the two closets are shown in the diagram below. Everything together with the ducts: PB-501.")
    ax = view(fig, "B", joists=True); north(bg)
    draw(ax, "B", ("G",)); symbols(ax, "B", ("G",))
    notes_on(ax, [((pr.GM[0][0], 29.9), (13.3, 27.4), "GM-A and GM-B: one meter per apartment,\noutside on the south wall, where they\nare today (west of the electric meters)", "G"),
                  ((pr.GM[0][0], 23.0), (12.9, 22.0), f"G-A and G-B, {pr.GAS_MAIN} in. each: side by side\nbetween two joists, strapped at mid-depth", "G"),
                  ((20.3, pr.GA[1]), (15.2, 15.9), f"Through {len(pr.joists_crossed(next(p for p in pr.PIPES if p['sy'] == 'G' and p['lvl'] == 'B')))} joists ({ {'1/2': '1-1/8', '3/4': '1-3/8'}[pr.GAS_MAIN]} in. holes,\n4-3/4 in. apart) to the closets' risers", "G"),
                  (pr.GA, (25.0, 21.4), "G-A up into closet 1.\nG-B up closet 1's back corner\n(firestop at the 1-hr floor) to closet 2", "G")])
    R = gas_runs(); y = 3.0
    legend(bg, .75, y, [("G", "3/4", "Gas, black steel"), ("up", "G", "3/4", "Gas riser"), ("gm", "Gas meter"), ("joist", "Joist, ASSUMED (16 in. o.c.)")])
    rows = [["Apt", "Pipe section", "Load kBtu/h", "Longest run", "Size", "Table"]]
    for k, a in (("1", "A"), ("2", "B")):
        r = R[k]; c = r["cap"]
        rows += [[a, f"Meter to closet {k}", f"{GAS_LOAD}", f"{r['run']:.0f} ft (use {r['col']})", f"{r['main']} in.", f"{r['main_cap']}"], ["", f"To F-{k} ({GAS_LOAD}k)", f"{GAS_LOAD}", "", "1/2 in.", f"{c[0]}"]]
    lk.tbl(bg, C, 3.6, 3.08, "Gas sizing · longest-run method, IFGC Table 402.4(2)", [.4, 1.35, .85, 1.25, .6, .55], rows, fs=4.6, rh=.165)
    # the two closets as a small diagram
    x0, y0 = 9.2, 2.95; lk.txt(bg, C, x0, y0 + .05, "In each closet", fs=6.2, ha="left", bold=True, halo=False)
    for j, (k, yy) in enumerate((("2", y0 - .55), ("1", y0 - 1.55))):
        lk.pipe(bg, C, "G", pr.GAS_MAIN, [(x0 + .2, yy - .6), (x0 + .2, yy), (x0 + 1.2, yy)], k=.6)
        for xx, nm in ((x0 + 2.4, f"F-{k}\n{GAS_LOAD}k"),):
            lk.pipe(bg, C, "G", "1/2", [(x0 + 1.2, yy), (xx, yy), (xx, yy - .33)], k=.6)
            lk.valve(bg, C, (xx, yy - .13), vert=True, k=.5); bg.add_patch(Rectangle((xx - .2, yy - .62), .4, .28, fc="#f3e9f7", ec="#7d6a93", lw=.6))
            lk.txt(bg, C, xx + .28, yy - .47, nm, fs=4.2, ha="left", halo=False)
        lk.txt(bg, C, x0 + .32, yy + .12, (f"closet {k}: 1/2 in. in and on to the furnace" if pr.GAS_MAIN == "1/2" else f"closet {k}: {pr.GAS_MAIN} in. in, 1/2 in. to the furnace"), fs=4.4, ha="left", halo=False)
    lk.txt(bg, C, x0, y0 - 2.33, "Valve, union and sediment trap at the furnace. 1,000 Btu per cu ft, under 2 psi, 0.5 in. w.c. drop. Water heaters: electric.", fs=4.4, ha="left", halo=False, col="#55606e")
    save(fig, "PB-401", pdf)


# ---------------------------------------------------------------------------------------------- everything together, with the ducts
LAYERS = {"B": ("B", "Bj"), "1": ("1", "R1", "C1"), "2": ("S2", "A", "R2", "C2")}
ZONES = {"B": ("slab", "bw", "bj", "bu"), "1": ("w1", "j2"), "2": ("w2", "at")}
DASH = {"B": ("slab",), "1": ("j2",), "2": ("at",)}


DTAG_AT = {"A1-BR2": (21.3, 20.5)}


def combined(pdf, lvl):
    n = {"B": "PB-501", "1": "PB-502", "2": "PB-503"}[lvl]
    title = {"B": "Basement ceiling and slab: all pipes and ducts together", "1": "First floor and the 1-hr floor over it: all pipes and ducts together",
             "2": "Second floor and attic: all pipes and ducts together"}[lvl]
    chk = pr.checks(); mine = [c for c in chk if c[0] in ("CLASH", "FLAG", "PROBLEM")]
    side = [("This sheet", ["Coordination. Every pipe of the", "plumbing sheets and every duct of the", "mechanical sheets that share this", "space, drawn together to scale."]),
            ("Who goes where", {"B": ["Under the joists: ducts (MB-101) and", "the one drain offset over the tub.", "Through the joists: water, gas,", "condensate. Between two joists: toilet", "arms, gas, duct boots. In the wall",
                                      "furring: the vents. Under the slab:", "drains only."],
                                "1": ["In the chases: stacks, vents, water.", "In the 1-hr floor's joists: Apt B's", "toilet and tub arms. Under it, in the", "baths' dropped ceilings: the two bath", "fans' ducts (MB-102). In the closet: the",
                                      "furnace's vents, gas, water."],
                                "2": ["In the soffit: the 12 x 8 duct and the", "two water pipes to bath 1. In the", "attic: ducts (MB-103), plumbing vents,", "the bath fans (out the gable walls).", "Through the roof: two vent kits and",
                                      "two plumbing vents."]}[lvl]),
            ("Checked by the model", ["Each pipe against each duct in the", "same layer, the joists, and the roof", "terminals' distances. Open items are", "ringed in red and listed below."])]
    fig, bg = sheet(n, title, lvl, side + [plan_note(lvl, False)], sub=SUB[lvl])
    m.head(bg, title, "All systems on one plan, for coordination. Purple = ducts and mechanical (grey labels: see the MB sheets). Build from the single-system sheets; use this one to see who is where.")
    ax = view(fig, lvl, joists=True); north(bg)
    B = mr.bands(); dtags = []
    for lay in LAYERS[lvl]:
        for b in B[lay]:
            if b["shape"].is_empty: continue
            m.patch(ax, b["shape"], fc="#efe6f6", ec="#8a6aa8", lw=.5, zorder=8.2, alpha=.85, ls=(0, (3, 1.5)) if lay in ("A",) else "-")
            c = b["shape"].representative_point()
            if b["tag"] in DTAG_AT: c = m.Point(*DTAG_AT[b["tag"]])                        # a label a pipe would cover: moved along its duct
            if b["kind"] in ("trunk", "supply", "exhaust", "return", "ls") and b["shape"].area > .8 and b["tag"] not in dtags and not b["tag"].startswith("plenum") and YL[lvl][0] + .4 < c.y < YL[lvl][1] - .4:
                dtags.append(b["tag"]); lk.txt(ax, C, c.x, c.y, b["tag"], fs=3.6, col="#6d5a86", z=8.4)
    draw(ax, lvl, ("SAN", "V", "G", "CD", "CW", "HW"), zones=ZONES[lvl], tags=False, by_zone=DASH[lvl])
    for r in pr.RISERS:
        if r["lvl"] == lvl: lk.updown(ax, C, r["p"], r["sy"], r["size"], up=r["up"])
    for k_, t in mine:                                                       # ring each open item where it is
        if "near x" in t:
            xs = float(t.split("near x ")[1].split(",")[0]); ys = float(t.split(", y ")[1])
            if (lvl == "2") == ("soffit" in t): ax.add_patch(Circle((xs, ys), .55, fc="none", ec="#c62828", lw=1.2, zorder=13))
    if lvl == "2":
        notes_on(ax, [((16.0, 14.55), (13.0, 11.3), "The soffit, 3 in. wider here (owner): the 12 x 8 duct and,\nnorth of it, the two 3/4 in. water pipes to bath 1\n(4-3/4 in. kept for them; 3-1/2 in. needed)", "HW"),
                      ((28.3, 19.5), (24.9, 20.48), "Plumbing vent to VTR-W (south slope, PB-303's key plan):\nbetween the ceiling joists, under the ducts' level", "V"),
                      ((30.25, 14.2), (25.2, 8.7), "Corner cabinet: dryer duct DV-2 on the cabinet's\nfloor (4 to 8 in. up); OVER it the sink's drain\n(centre 15 in.) and its water (10-1/2 in.)", "SAN")])
        for k_ in pr.MARKS:                                                  # the roof terminals in view
            if k_["kind"] == "vtr" and YL[lvl][0] < k_["p"][1] < YL[lvl][1]:
                ax.add_patch(Circle(k_["p"], .3, fc="white", ec=lk.CC["V"][1], lw=1.1, zorder=11.5))
                for sg in (1, -1): ax.plot([k_["p"][0] - .21, k_["p"][0] + .21], [k_["p"][1] - .21 * sg, k_["p"][1] + .21 * sg], color=lk.CC["V"][1], lw=.9, zorder=11.6)
    elif lvl == "B":
        notes_on(ax, [((27.4, 15.25), (24.0, 20.9), "The one pipe under the joists: S-2's offset to the\nbath / W-D wall, over the tub. Clear of the plenum\n(5 ft east) and of bath fan EF-1C's duct.", "SAN"),
                      ((9.0, pr.YA), (3.4, 21.5), "Water (cold, hot), through the joists at mid-depth:\nthe ducts hang below, so they never meet", "CW"),
                      ((pr.GM[0][0], 20.5), (13.6, 26.3), "Gas, between two joists, then through\nthem at mid-depth; the ducts hang below", "G"),
                      ((22.8, 17.15), (18.0, 22.6), "Condensate and pan drains, 2 in.,\nthrough the joists to their own\nreceptor CR (ends open: air gap)", "CD")])
    else:
        notes_on(ax, [((4.25, 15.8), (7.4, 12.3), "In the 1-hr floor above: Apt B's toilet and tub arms\n(dashed), each between or through its joists. The bath\nfans' ducts run UNDER the joists, in dropped ceilings", "SAN"),
                      ((26.0, 15.0), (21.6, 11.2), "Bath 2's chase: S-2, S-3, vents,\nwater. All of Apt B's stacks\npass here in firestop collars.", "SAN"),
                      ((30.25, 14.2), (25.2, 8.7), "Corner cabinet: dryer duct DV-1 runs 19 to 23 in.\nover the floor; UNDER it the sink's drain (centre\n15 in.) and its water (10-1/2 in.)", "SAN")])
    has_open = any(c[0] != "OK" and ((lvl == "2") == ("soffit" in c[1])) for c in chk)
    y = legend(bg, .75, 3.0, [("duct", "Duct or mechanical item (MB sheets)"), ("SAN", "3", "Drain"), ("V", "2", "Vent"), ("CW", "3/4", "Cold water"), ("HW", "3/4", "Hot water")]
               + ([("G", "3/4", "Gas")] if lvl != "2" or True else []) + [("CD", "1", "Condensate, pan drains")] + ([("clash", "Open item")] if has_open else []))
    rows = [["Result", "What the model found"]]
    here = [c for c in chk if (c[0] != "OK") and ((lvl == "2") == ("soffit" in c[1])) and not (c[0] == "CLASH" and "soffit duct" in c[1])]   # the soffit's FLAG row says it in full + [c for c in chk if c[0] == "OK" and lvl == "2"]
    for k_, t in here[:6]:
        w = m.wrap(t, 118)
        rows.append([{"CLASH": "OPEN", "FLAG": "OPEN", "PROBLEM": "FIX", "OK": "OK"}[k_], w[0]]); rows += [["", x] for x in w[1:]]
    if len(rows) == 1: rows.append(["OK", "No pipe meets a duct, a duct boot, the furnace's floor opening or a joist in this space."])
    for k_, t in chk:                                                        # the kitchen's corner cabinet, where the dryer's duct, the sink's drain and its water pass by height
        if k_ == "OK" and f"floor {lvl}, kitchen corner cabinet" in t:
            w = m.wrap(t[0].upper() + t[1:], 118); rows.append(["OK", w[0]]); rows += [["", x] for x in w[1:]]
    rows.append(["Not checked", "Wires and lights (the electrical set comes later); pipe heights inside the chases and walls, but for the corner cabinet above; anything not in the two models."])
    lk.tbl(bg, C, 3.9, 3.08, "Checked crossings · this space", [.75, 7.9], rows, fs=4.5, rh=.165)
    save(fig, n, pdf)


# ---------------------------------------------------------------------------------------------- PB-001
FX = [("Toilet, 1.28 gpf tank", 3, 2, "1/2", "-", "3", "2", 3, 2.2), ("Lavatory", 3, 2, "1/2", "1/2", "1-1/2 (2 in. drain)", "1-1/2", 1, .7), ("Tub / shower, pressure-balanced valve", 3, 2, "1/2", "1/2", "1-1/2", "1-1/2", 2, 1.4),
      ("Kitchen sink", 2, 1, "1/2", "1/2", "2", "1-1/2", 2, 1.4), ("Dishwasher (through the sink)", 1, 1, "-", "1/2", "-", "-", 0, 1.4), ("Washer box, 2 in. standpipe", 2, 1, "1/2", "1/2", "2", "1-1/2", 2, 1.4),
      ("Hose bibb, frost-proof", 1, 0, "1/2", "-", "-", "-", 0, 2.5),
      ("Floor drain FD-B, DH-1's condensate (air gap)", 1, 0, "-", "-", "2", "1-1/2", 2, 0)]
GPM = [(1, 3.0), (2, 5.0), (3, 6.5), (4, 8.0), (5, 9.4), (6, 10.7), (7, 11.8), (8, 12.8), (9, 13.7), (10, 14.6), (12, 16.0), (14, 17.0), (16, 18.0), (18, 18.8), (20, 19.6), (25, 21.5), (30, 23.3)]


def gpm(w):
    lo = max(g for g in GPM if g[0] <= w); hi = min(g for g in GPM if g[0] >= w)
    return lo[1] if lo == hi else lo[1] + (hi[1] - lo[1]) * (w - lo[0]) / (hi[0] - lo[0])


def notes_sheet(pdf):
    side = [("Read with", ["PB-101 to 103 water, PB-201 to 203", "drains, PB-301 to 303 vents, PB-401", "gas, PB-501 to 503 everything with", "the ducts. Layout D-101 to D-103;",
                           "mechanical MB-001 to MB-402."]),
            ("Owner decided", ["The main valve on the first floor, in", "mech. closet 1. A basement disconnect.", "A 2 in. condensate drain (oversized).", "Apt B's hall soffit 3 in. wider.",
                               "First-floor bath ceilings at 7'-4\"."]),
            ("Owner to approve", ["A 6 in. pipe chase behind the toilet", "and vanity of each bath, both floors", "(on D-102 and D-103).", "One hose bibb (south wall)."]),
            ("Not known: find out", ["Water service: where it enters, its", "size, the street pressure, one meter", "or two. Sewer: where the drain leaves,", "its depth and state (camera).",
                                    "Gas: where the meters are today.", "The joists: direction, size, spacing."])]
    fig, bg = sheet("PB-001", "Plumbing and gas notes, fixtures and sizing", "B", side, sub="Front building · both apartments", scale="Notes and schedules · no scale")
    m.head(bg, "Plumbing and gas: general notes, fixtures and sizing", "First draft for the owner to check. One system per sheet, then combined sheets with the ducts.")
    G = ["Scope: full gut; all water, drain, vent and gas piping is new from the points of entry. Two dwelling units under the IRC: Apt A = first floor + basement, Apt B = second floor. Design intent to the IRC 2018 "
         "plumbing and fuel-gas chapters (IPC / IFGC rules quoted where clearer) as adopted in West Virginia: confirm the edition Morgantown enforces. This is a FIRST PASS: routes and sizes for pricing and "
         "coordination, to be confirmed by the licensed plumber.",
         "The sheets: each system has its own sheet per floor (water 100s, drains 200s, vents 300s, gas 401). A pipe is drawn at its real width, in its system's colour, solid where it is on that floor (chase, wall, "
         "cabinet, basement ceiling) and dashed where it is under the floor or in the attic. PB-501 to PB-503 put every system and the ducts on one plan for coordination.",
         "Pipe chases (owner to approve): the baths' north wall stands on the basement's foundation wall, so nothing can go down inside it. Each bath gets a 6 in. chase behind its toilet and vanity, just south of "
         "that wall, the same place on both floors: every stack, drain, vent and water riser of the bath stands in it. The toilet and vanity sit 6 in. forward (D-102, D-103).",
         "Water: one 1-1/4 in. service (point of entry ASSUMED: WS, with a service valve at the wall) to a riser just inside the first floor's mech. closet doors. The MAIN VALVE OF THE HOUSE is on that riser, 4 ft up (owner); "
         "each apartment's own 1 in. valve is on its stub in its own closet. BASEMENT DISCONNECT: two 3/4 in. valves on the storage room's ceiling shut every basement fixture and nothing else (PB-101). PEX-A (ASTM F876 / F877) with expansion fittings, "
         f"3/4 in. trunks and 1/2 in. branches; copper or stainless connectors at the heaters. Load: Apt A {sum(f[1] * f[8] for f in FX):.1f} and Apt B {sum(f[2] * f[8] for f in FX):.1f} water supply fixture units, about "
         f"{gpm(sum(f[1] * f[8] for f in FX)):.0f} and {gpm(sum(f[2] * f[8] for f in FX)):.0f} gpm (IPC Table E103.3(3)). All pipes inside the heated building: none in the attic, none in an outside wall. Hot pipes insulated. "
         "Water hammer arresters at the washer boxes and dishwashers.",
         "Hot water: one ELECTRIC tank heater per apartment (owner: the tenants pay their own power), in its mech. closet (MB-401): Apt A WH-1, 55 gal (e.g. Rheem Gladiator XE55T12CS45U0, "
         "its leak detection and water shutoff built in); Apt B WH-2, 50 gal (e.g. Rheem Performance XE50T06ST45U1) with a leak shutoff valve on its cold. Each stands in a 26 in. pan with a 1 in. pan drain, "
         "a relief valve piped to the pan, and a 2 gal thermal expansion tank on its cold pipe (required wherever the "
         "service has a PRV, check valve or backflow preventer, IRC P2903.4; drawn as included: plumber to confirm with the water utility). Tub / shower valves pressure-balanced, 120 F max. (ASSE 1016).",
         "Drains: PVC DWV (ASTM D2665), solvent-welded, 1/4 in. per ft. Three stacks: S-1 (3 in.) behind bath 1's toilets, S-2 (3 in.) behind bath 2's, S-3 (2 in.) for bath 2's tubs and the kitchen sinks. Toilet arms "
         "lie between two joists (ASSUMED north-south); tub arms pass one or two joists in 2-1/8 in. holes at mid-depth. Under the slab: a 3 in. building drain along the north rooms, 4 in. for the last run "
         f"(Apt A {sum(f[1] * f[7] for f in FX)} + Apt B {sum(f[2] * f[7] for f in FX)} = {sum((f[1] + f[2]) * f[7] for f in FX)} drainage fixture units). The existing drain and the sewer are NOT KNOWN: camera them first; reuse what is sound. Cleanouts "
         "at each stack's foot, at the upper end of the building drain and at the wall where it leaves.",
         "Vents: a vent on every trap (the basement bath is one wet-vented group, IPC 912). In each chase the vents join a 2 in. header 3'-6\" above the floor and leave by one 2 in. riser; the kitchen sinks have "
         "their own riser (KV) in the tub's valve wall. Two roof terminals, 3 in., 12 in. above the roof, each 10 ft or more from the appliance vent kits' air intakes (IPC 903.5). No air admittance valves.",
         f"Gas: one meter per apartment, on the south wall west of the electric meters (owner). Black steel, Sch. 40, {pr.GAS_MAIN} in. to each closet's furnace, the only gas appliance; sized by the longest-run method (PB-401). Water heaters, ranges and dryers are "
         "electric. At the furnace: shut-off, union, sediment trap.",
         "The 1-hr floor between the apartments (IRC R302.3): plumbing passes it at the two bath chases (S-1, S-2, S-3, two vent risers, KV in the wall beside bath 2's chase) and in the closets (Apt B's cold main, gas, condensate "
         "and pan drain). Every pipe in a listed firestop system for that pipe and that floor (R302.4.1): PVC in intumescent collars. Apt B's toilet and tub arms lie inside the floor's joists, above its ceiling "
         "membrane. The one complete list of what passes the floor, with each pipe's protection, is the table on MB-003 (made from the same pipe model as these sheets).",
         "Condensate (two coils, two furnaces with neutralizers) and the two heaters' pan drains, OVERSIZED ON PURPOSE (owner: never a clog): 1 in. PVC branches with a cleanout tee at each trap, to ONE 2 in. PVC stack "
         "exposed in the closets' back corner (a capped cleanout tee at its top), a 2 in. line through the basement's joists with a cleanout at each turn, ending open (air gap) over its OWN receptor CR: a 2 in. standpipe with a trap "
         "and a vent, beside the basement washer box. Nothing else drains into it. PLUMBER TO CONFIRM the shared stack.",
         "Testing: water 100 psi (or 50 psi air where the PEX maker allows), drains and vents 10 ft of water or 5 psi air, gas 3 psi: each 15 min (gas 10) with the inspector, before anything is covered."]
    y = 9.72
    for i, t in enumerate(G):
        bg.text(.7, y, f"{i + 1}.", fontsize=5.0, fontweight="bold", color=m.INK, va="center")
        for ln in m.wrap(t, 228): bg.text(1.0, y, ln, fontsize=4.9, color=m.INK, va="center"); y -= .123
        y -= .045
    rows = [["Fixture", "Apt A", "Apt B", "Cold", "Hot", "Trap arm in.", "Vent in.", "DFU each", "WSFU each"]] + [[f[0], f[1], f[2] or "-", f[3], f[4], f[5], f[6], f[7] or "-", f[8]] for f in FX]
    rows.append(["Water heater, electric, 55 / 50 gal", 1, 1, "3/4", "3/4", "pan drain 1", "-", "-", "-"])
    yb = lk.tbl(bg, C, .7, y - .02, "Fixture schedule", [2.3, .45, .45, .4, .4, 1.2, .55, .6, .65], rows, fs=4.6, rh=.16)
    rows = [["Stack / pipe", "Serves", "Size", "DFU", "Limit"], ["S-1", "bath 1, both floors + the basement kitchen sink", "3 in.", "14", "48 (stack)"], ["S-2", "bath 2's toilets, lavatories, the two washers", "3 in.", "12", "48"],
            ["S-3", "bath 2's tubs, the two kitchen sinks", "2 in.", "8", "10"], ["Building drain", "everything (3 in. to x = 28.4 ft: S-1 + FD-B)", "3 in., then 4 in.", "16 / 44", "42 / 216"]]
    lk.tbl(bg, C, 7.95, y - .02, "Drain sizes (IPC Tables 710.1(1), 710.1(2))", [.9, 2.4, .9, .35, .6], rows, fs=4.6, rh=.16)
    if yb < .7: print(f"   PB-001 runs off the sheet (y {yb:.2f})")
    save(fig, "PB-001", pdf)


SHEETS = [("PB-001", notes_sheet)] + [(f"PB-10{i + 1}", lambda pdf, l=l: water(pdf, l)) for i, l in enumerate("B12")] + [(f"PB-20{i + 1}", lambda pdf, l=l: drains(pdf, l)) for i, l in enumerate("B12")] \
    + [(f"PB-30{i + 1}", lambda pdf, l=l: vents(pdf, l)) for i, l in enumerate("B12")] + [("PB-401", gas)] + [(f"PB-50{i + 1}", lambda pdf, l=l: combined(pdf, l)) for i, l in enumerate("B12")]


def main(only=None):
    setup()
    for k, t in pr.checks():
        if k != "OK": print("  ", k, t)
    if only:
        class NoPdf:
            def savefig(self, *a, **k): pass
        for n, fn in SHEETS:
            if n in only: print(n); fn(NoPdf())
        return
    out = os.path.join(HERE, "drawings", "441-Baird_Plumbing_Draft.pdf")
    with PdfPages(out) as pdf:
        for n, fn in SHEETS: print(n); fn(pdf)
    print("wrote", out, "· text clashes:", BAD[0])


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.startswith("PB-")] or None)
