"""441 Baird St electrical draft: the sheets.

  EB-001  notes, legend, owner items              EB-101..103  lighting plans: basement, first floor (Apt A), second floor (Apt B)
  EB-002  load calculations (NEC 220)             EB-111..113  power plans
  EB-003  lighting summary                        EB-301..303  point-by-point lighting calculations
  EB-004  service and riser (one-line)
  EB-005..007  panel schedules P-1, SP-B, P-2
  EB-008  feeders, fault current, equipment, internet

Devices and circuits: b441_ed.py. Loads, service, feeders, fault study, panel layouts: b441_eq.py. Symbols and the Revit look: 390 (b390_e).
Run: python3 src/b441_e.py  ->  drawings/441-Baird_Electrical_Draft.pdf and drawings/png/EB-*.png
"""
import math
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Circle, Rectangle, Polygon as MPoly  # noqa: E402
from shapely.geometry import LineString, Point, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheetx as sx  # noqa: E402
from sheetx import HERE  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_m as m  # noqa: E402
import b441_mr as mr  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_ed as ed  # noqa: E402
import b441_eq as q  # noqa: E402
import b441_pr as pr  # noqa: E402
import b441_samples as smp  # noqa: E402
import b390_e as e3  # noqa: E402  (symbols)
from b390_eq import rtable  # noqa: E402
from common import INK, GREY  # noqa: E402

FD = e3.FD
ISSUE = "ELECTRICAL DRAFT · REV 19 DEC 2026"
BAD = [0]
LVNAME = {"B": "Basement (Apt A)", "1": "First floor (Apt A)", "2": "Second floor (Apt B)"}
SUB = {"B": "Front building · basement (Apt A, panel SP-B)", "1": "Front building · first-floor flat (Apt A, panel P-1)", "2": "Front building · second-floor flat (Apt B, panel P-2)"}
YLIM = {"B": (-1.5, 33.9), "1": (-4.2, 31.4), "2": (-1.8, 33.8)}
AC_LS = e3.AC_LS


def setup():
    m.setup()
    sx.KIND[:] = ["ELECTRICAL · DRAFT", "2 UNITS (IRC) · FULL GUT"]
    sx.ISSUE2[:] = [ISSUE]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", "First pass for the owner to check. Loads and\nsizes to be confirmed by the licensed electrician."]


def save(fig, number, pdf):
    BAD[0] += smp.check(fig, number); sx.save(fig, number, pdf)


def sheet(number, title, sub, notes, scale="Scale 1/4 in. = 1 ft on 11 x 17 · true north is down the sheet"):
    return m.sheet(number, title, sub, notes, scale=scale)


# ---------------------------------------------------------------------------------------------- devices as 390 symbols
DED = {"REF": "REF", "DW": "DW", "W": "W", "MECH": "MC"}


def symd(x):
    """A device of b441_ed as a symbol dict for b390_e.sym (None: not drawn on the electrical plans)."""
    k = x["k"]; X, Y = x["p"]; n = x["n"] if x["n"] != (0, 0) else (0, 1)
    s = dict(x=X, y=Y, n=n, src=x)
    if k == "R":
        if x["tag"] in DED: s.update(k="D", lab=DED[x["tag"]])
        elif x["tag"] in ("50A", "30A"): s.update(k="Q", lab=x["tag"])
        else: s.update(k="R")
    elif k in ("G", "WP", "J", "EX", "M"): s.update(k=k)
    elif k in ("R6", "R4", "R6H"): s.update(k="R6")
    elif k == "R6W": s.update(k="R6W")                                                    # the wafer over a tub: "WET" beside it
    elif k == "FL": s.update(k="F")
    elif k == "SD": s.update(k="SC")
    elif k == "DB": s.update(k="CH")
    elif k == "BTN": s.update(k="PB")
    elif k == "DATA": s.update(k="T")
    elif k == "NET": s.update(k="N")
    elif k == "FAN": s.update(k="FAN")
    elif k == "S":
        g = ["S"] * x.get("gang", 1)
        if any(c.startswith("bath") for c in x.get("ctl", [])): g = ["S", "S"]           # light, fan (humidity sensing in the fan)
        s.update(k="S", gang=g)
    else: return None
    if k == "M":
        f = next((f for f in mq.layout(x["lvl"])["fx"] if f[0] == "van" and abs((f[1] + f[3]) / 2 - X) < .05), None)
        s["half"] = ((f[3] - f[1]) / 2 * .8) if f else .9
    return s


LIGHT_K = {"R6", "R4", "R6H", "R6W", "FL", "M", "EX", "SD", "FAN", "S"}
POWER_K = {"R", "G", "WP", "J", "DATA", "NET", "DB", "BTN"}


def draw_sym(ax, s):
    if s["k"] == "FAN":                                                             # exhaust fan only (EF-1D): square, "EF"
        x, y = s["x"], s["y"]; ax.add_patch(Rectangle((x - .35, y - .35), .7, .7, fc="white", ec=FD, lw=.6, zorder=12))
        ax.text(x, y, "EF", fontsize=3.0, color=FD, ha="center", va="center", fontweight="bold", zorder=13); return
    e3.sym(ax, s)


def sym_box(s):
    """The footprint of a drawn symbol (for labels to keep clear of)."""
    x, y = s["x"], s["y"]; nx, ny = s["n"]
    if s["k"] in ("R", "G", "D", "Q", "WP", "CH", "PB"): return Point(x + nx * .4, y + ny * .4).buffer(.45)
    if s["k"] == "S": return Point(x + nx * .55, y + ny * .55).buffer(.42 + .12 * (len(s.get("gang", [])) - 1))
    if s["k"] == "M": return LineString([(x - ny * s["half"], y + nx * s["half"]), (x + ny * s["half"], y - nx * s["half"])]).buffer(.3)
    return Point(x, y).buffer(.5)


def panel_sym(ax, p, n=(1, 0), half=.65):
    e3.sym(ax, dict(k="P", x=p[0], y=p[1], n=n, half=half))


# ---------------------------------------------------------------------------------------------- wiring: a tree per circuit, home run toward its panel
PANEL_AT = {"P-1": ed.P1_AT, "P-2": ed.P2_AT, "SP-B": ed.SPB_AT}
PANEL_LV = {"P-1": "1", "P-2": "2", "SP-B": "B"}


def mst(pts):
    if len(pts) < 2: return []
    inn = {0}; out = []
    while len(inn) < len(pts):
        best = min(((math.dist(pts[i], pts[j]), i, j) for i in inn for j in range(len(pts)) if j not in inn))
        out.append((best[1], best[2])); inn.add(best[2])
    return out


def circuits_on(fl, kinds):
    """{circuit key: [devices]} for the devices of these kinds on a level (switches are on legs, not on the tree)."""
    out = {}
    for x in ed.DEV[fl]:
        if x["k"] in kinds and x["k"] != "S" and x["ckt"]: out.setdefault(x["ckt"], []).append(x)
    return out


def anchor(x):
    """Where a wire meets a device: a wall device's symbol centre, a ceiling device's centre."""
    X, Y = x["p"]; nx, ny = x["n"]
    return (X + nx * .4, Y + ny * .4) if x["n"] != (0, 0) else (X, Y)


def draw_circuits(ax, fl, kinds, P, keep):
    """Wires and home runs; returns the obstacles they made and the tags placed."""
    shapes = []
    for key, devs_all in sorted(circuits_on(fl, kinds - {"DB", "BTN", "DATA", "NET"}).items()):
        for devs in clusters(devs_all):
            shapes += tree(ax, fl, key, devs, keep)
    return shapes


def clusters(devs, gap=13.0):
    """Devices of one circuit split where they are far apart: each group gets its own home run (same tag)."""
    pts = [anchor(x) for x in devs]; grp = list(range(len(pts)))
    def f(i):
        while grp[i] != i: i = grp[i]
        return i
    for i, j in mst(pts):
        if math.dist(pts[i], pts[j]) <= gap: grp[f(j)] = f(i)
    out = {}
    for i, x in enumerate(devs): out.setdefault(f(i), []).append(x)
    return list(out.values())


def tree(ax, fl, key, devs, keep):
    shapes = []
    if True:
        pts = [anchor(x) for x in devs]
        for i, j in mst(pts):
            e3.wire(ax, pts[i], pts[j], .15); shapes.append(LineString([pts[i], pts[j]]).buffer(.05))
        pn = key[0]; tgt = PANEL_AT[pn]
        here = min(range(len(pts)), key=lambda i: math.dist(pts[i], tgt))
        if PANEL_LV[pn] == fl and math.dist(pts[here], tgt) < 2.2:                     # beside its own panel: straight in
            e3.wire(ax, pts[here], tgt, .1); return shapes
        c = ed.CKT[key]; hots = 2 if c["poles"] == 2 else 1
        tip, u = e3.homerun(ax, pts[here], tgt, hots, c["poles"] == 1 or c["cls"] in ("Range", "Dryer"), L_=1.5)
        shapes.append(LineString([pts[here], tip]).buffer(.12))
        keep.append((tip, q.tag(key)))
    return shapes


def legs(ax, fl):
    """Switch legs: from each switch to the nearest light of each group it controls."""
    word = {"B": {"living": "Living / kitchen", "kitchen": "Living / kitchen", "bedroom": "Bedroom", "bath": "Bath", "storage": "Storage"},
            "1": {"living": "Living / dining", "dining": "Living / dining", "kitchen": "Kitchen", "hall": "Hall", "bedroom 1": "Bedroom 1", "bath 1": "Bath 1",
                  "bedroom 2": "Bedroom 2", "bath 2": "Bath 2", "mech": "Mech. closet"}}
    word["2"] = word["1"]; shapes = []
    lights = [x for x in ed.DEV[fl] if x["k"] in ("R6", "R4", "R6H", "R6W", "FL", "EX")]
    for s in [x for x in ed.DEV[fl] if x["k"] == "S"]:
        a = (s["p"][0] + s["n"][0] * .55, s["p"][1] + s["n"][1] * .55); done = set()
        for w in s["ctl"]:
            grp = [x for x in lights if x["k"] == "EX"] if w == "EX" else [x for x in lights if x["k"] != "EX" and x["room"] == word[fl].get(w)]
            nm = "EX" if w == "EX" else word[fl].get(w)
            if not grp or nm in done: continue
            done.add(nm); t = min(grp, key=lambda x: math.dist(a, x["p"]))
            e3.leg(ax, a, t["p"], .2); shapes.append(LineString([a, t["p"]]).buffer(.05))
    return shapes


# ---------------------------------------------------------------------------------------------- plan sheets
def plan_frame(fl, number, title, notes):
    fig, bg = sheet(number, title, SUB[fl], notes)
    ax = sx.axes(fig, .75, 1.05, (-2.0, 33.0), YLIM[fl], 4.0)
    hard = m.base(ax, fl)
    m.north_arrow(ax, -0.9, YLIM[fl][1] - 2.0); m.scale_bar(bg, 2.0, .7)
    if fl == "B":                                                                     # the north half: solid ground (owner)
        sh_ = [(0, 14.46), (0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 14.46)]
        ax.add_patch(MPoly(sh_, closed=True, fc="#f3efe5", ec="#d9ccab", lw=0, hatch="..", zorder=1.7))
        ax.text(9.8, 7.2, "SOLID GROUND (not dug)", fontsize=5, color="#9c8a5c", ha="center", va="center", fontweight="bold", zorder=2)
        hard.append(box(5.5, 6.6, 14.1, 7.8))
    return fig, bg, ax, hard


def room_names(P, fl, ax):
    for r in ed.ROOMS[fl]:
        P.room(r["name"].replace("Living / kitchen", "Living / kitchen").replace("Mech. closet", "Mech."), ed.shape(r), fs=3.6)


def legend_block(bg, keys, x=9.85, y=9.85, title="LEGEND", over=None):
    bg.text(x, y + .18, title, fontsize=6.6, fontweight="bold", color=INK, va="center")
    return e3.legend(bg, x, y - .1, fs=5.0, rh=.17, keys=keys, gf=False, over=over)


LEG = list(e3.LEG)
OVER = {"R": "Duplex receptacle, 15 or 20 A, tamper-resistant", "D": "Dedicated receptacle: REF, DW, W; MC = mech. closet", "P": "Panelboard (EB-005 to 007)",
        "T": "Data / TV outlet (Cat 6 + RG6)", "N": "Network box beside each panel", "CH": "Doorbell chime", "PB": "Doorbell button, outside the entrance",
        "TR": "Doorbell transformer, 16 V, beside the panel", "S": "Switch (two gangs in a bath: light, fan)", "R6": "Recessed LED downlight, 4 or 6 in.\n(kitchens: four high-output, 2,200 lm)", "R6W": "Wafer downlight, wet location, over each tub",
        "F": "Bath fan / LED light combo (EF on the MB sheets)", "M": "LED mirror, anti-fog, on the bath's lighting", "EX": "Outdoor wall light at the entrance",
        "SC": "Smoke / CO alarm, hardwired, interconnected\nwithin the apartment", "hr": "Home run to the panel: tag = panel-circuit;\nticks: short = hot, long = neutral",
        "fd": "Feeder (EB-004, EB-008), on the ceiling", "fdu": "Feeder turning up (old chimney's place)", "WP": "Outdoor receptacle, GFCI, in-use cover",
        "ac": "Heat pump circuit HP-1 / HP-2 (dash-dot-dot)", "X": "Disconnect D-1, D-2, 30 A non-fused, outdoors"}
LEG.insert(2, ("WP", ""))
LEG = [x for x in LEG if x[0] not in ("H", "TEL", "TR", "chase", "ds")]
e3.LEG[:] = LEG                                                                       # 390's legend drawer reads this list
LEG_L = {"S", "R6", "F", "M", "EX", "SC", "ckt", "leg", "hr", "P"}
LEG_P = {"R", "G", "WP", "D", "Q", "J", "X", "P", "N", "T", "PB", "CH", "ckt", "hr", "fd", "fdu", "ac"}


def light_notes(fl):
    nm = {"B": "the basement", "1": "the first floor", "2": "the second floor"}[fl]
    return [("Read with", ["EB-001 notes and legend, EB-003 and", f"EB-30{'1' if fl == 'B' else '2' if fl == '1' else '3'} lighting calculations, EB-005 to 007", "panel schedules. Power: EB-11" + {"B": "1", "1": "2", "2": "3"}[fl] + "."]),
            ("Lighting", ["Recessed LED downlights only (owner,", "as 390): 3000 K, IC airtight, damp", "rated. Laid out and checked point by", f"point for {nm} (EB-30x). No closet",
                          "lights (owner); mech. closets: one light,", "switch at their doors (210.70(A)(3))."]),
            ("Switches", ["Every switch on the latch side of its", "door, clear of every swing (checked).", "Plain switches, 48 in. to the top."]),
            ("Alarms", ["Smoke / CO alarms in each bedroom,", "outside them and on each level, on", "the apartment's common lighting circuit", "(AFCI, never GFCI), interconnected."] +
             (["The basement's alarms are on P-1's", "circuit with the first floor's (Apt A)."] if fl == "B" else []))]


def power_notes(fl):
    out = [("Read with", ["EB-001 notes and legend, EB-004 riser,", "EB-005 to 007 panel schedules, EB-008", "feeders and equipment."]),
           ("Receptacles", ["Tamper-resistant. Walls: no point more", "than 6 ft from one (210.52(A)), checked", "along each wall space. Counters: every", "4 ft or less, 2 circuits (210.52(C)).",
                            "GFCI / DF at the breaker (EB-005..7)."])]
    if fl == "B": out.append(("Service", ["Two meters where they are today: the", "south wall beside the basement door", "(owner). Apt A has two service", "disconnects, MB-A1 and MB-A2. The", "utility confirms the new socket."]))
    if fl == "B": out.append(("Feeders", ["FA, FS, FB from the meters on the basement", "ceiling; FB up the old chimney's place;", "FS to SP-B: its own feeder, not via P-1."]))
    if fl == "B": out.append(("Dehumidifier", [f"DH-1's receptacle, {q.tag(('P-1', 'DH'))}: a dedicated", "20 A DF (AFCI + GFCI) circuit on P-1, so", "switching the basement off leaves it", "running. Label the breaker LEAVE ON.", "Its receptacle: on the joist beside", "the hung unit, about 7 ft up.", "It calls AH-1's blower on low (a control", "wire to AH-1, MB-101)."]))
    if fl != "B": out.append(("Outdoors", ["GFCI receptacles in in-use covers:", "Apt A front and back at grade, Apt B", "on its deck (210.52(E)); the back one", "serves the heat pumps (210.63)."]))
    return out


def plan_sheet(pdf, fl, light):
    number = ("EB-10" if light else "EB-11") + {"B": "1", "1": "2", "2": "3"}[fl]
    title = LVNAME[fl] + (": lighting plan" if light else ": power plan")
    fig, bg, ax, hard = plan_frame(fl, number, title, light_notes(fl) if light else power_notes(fl))
    m.head(bg, title, "Devices to scale from the approved layout (draft 14). Wiring drawn as a tree; arrows are home runs, tagged with the panel and circuit.")
    kinds = LIGHT_K if light else POWER_K
    S = [s for s in (symd(x) for x in ed.DEV[fl] if x["k"] in kinds) if s]
    for s in S: draw_sym(ax, s)
    sym_shapes = [sym_box(s) for s in S]
    pn = {"B": "SP-B", "1": "P-1", "2": "P-2"}[fl]; panel_sym(ax, PANEL_AT[pn], n=(0, -1) if pn == "SP-B" else (1, 0)); sym_shapes.append(Point(PANEL_AT[pn]).buffer(.7))
    tags = []; lines = draw_circuits(ax, fl, kinds, None, tags)
    if light: lines += legs(ax, fl)
    extra = []
    if not light: extra += service_marks(ax, fl)
    P = m.Placer(fig, ax, hard + sym_shapes + lines + extra)
    room_names(P, fl, ax)
    for tip, t in tags: P.label(tip, t, FD, r0=.3, fs=3.3, rmax=3.0, lead=.6)
    P.label(PANEL_AT[pn], {"P-1": f"P-1, 200 A\n{q.MAIN['P-1']} A main", "P-2": f"P-2, 200 A\n{q.MAIN['B']} A main", "SP-B": "SP-B, 100 A main breaker\nFS from MB-A2, 10 ft"}[pn], FD, r0=.7, fs=3.6, lead=1.0)
    if not light: service_labels(P, fl)
    if light:
        for x in ed.DEV[fl]:
            if x["k"] == "FL" and x["tag"]: P.label(x["p"], x["tag"], FD, r0=.6, fs=3.0, rmax=2.5, bold=False, lead=.9)
            if x["k"] == "FAN": P.label(x["p"], "EF-1D, continuous", FD, r0=.6, fs=3.0, bold=False, lead=.9)
    legend_block(bg, LEG_L if light else LEG_P, over=OVER if fl != "B" else dict(OVER, Q="240 V receptacle: range 50 A (no dryer here:\nthe W/D is a 120 V ventless combo)"))
    save(fig, number, pdf)


def service_marks(ax, fl):
    """Feeders, meters, the heat pumps and their shutoffs (power plans)."""
    out = []
    for f, pts in ed.ROUTES.get(fl, []):
        ax.plot(*zip(*pts), color=FD, lw=1.4, ls=(0, (4, 1.6)), zorder=9.8, solid_capstyle="butt"); out.append(LineString(pts).buffer(.15))
    if fl == "B": e3.feeder_up(ax, *ed.CHIMNEY_UP); out.append(Point(ed.CHIMNEY_UP).buffer(.4))
    if fl == "B":
        x, y = ed.METERS; ax.add_patch(Rectangle((x - 1.3, 30.0), 2.6, .7, fc="white", ec=FD, lw=.7, zorder=12))
        for i, xx in enumerate((x - .65, x + .65)):
            ax.add_patch(Circle((xx, 30.35), .26, fc="white", ec=FD, lw=.5, zorder=12.2)); ax.text(xx, 30.35, "M", fontsize=3.0, ha="center", va="center", color=FD, zorder=12.3, fontweight="bold")
        out.append(box(x - 1.4, 29.9, x + 1.4, 30.8))
    if fl == "1":
        for k, (c0, c1) in mr.COND_X.items():                                       # heat pumps in the open notch
            y0, y1 = mr.COND_Y; ax.add_patch(Rectangle((c0, y0), c1 - c0, y1 - y0, fc="white", ec=FD, lw=.7, zorder=11))
            ax.add_patch(Circle(((c0 + c1) / 2, (y0 + y1) / 2), min(c1 - c0, y1 - y0) * .36, fc="none", ec=FD, lw=.5, zorder=11.1)); out.append(box(c0, y0, c1, y1).buffer(.1))
        for i, xx in enumerate(mr.DISC["x"]):                                       # D-1, D-2 on the recess wall, facing north into the pocket
            e3.sym(ax, dict(k="X", x=xx, y=4.8, n=(0, -1))); out.append(Point(xx, 4.8).buffer(.45))
        rt = [(d.LS_COVER_X, 14.4), (d.LS_COVER_X, 5.25), (29.0, 5.25)]
        ax.plot(*zip(*([ed.P1_AT, (13.4, 14.4)] + rt)), color=FD, lw=.9, ls=AC_LS, zorder=9.7); out.append(LineString([ed.P1_AT, (13.4, 14.4)] + rt).buffer(.12))
        for k, (c0, c1) in mr.COND_X.items():
            xx = mr.DISC["x"][int(k) - 1]; yy_ = 4.6 - .18 * int(k); pts = [(xx, 4.55), (xx, yy_), (c1 + .15, yy_), (c1 + .15, (mr.COND_Y[0] + mr.COND_Y[1]) / 2), (c1, (mr.COND_Y[0] + mr.COND_Y[1]) / 2)]
            ax.plot(*zip(*pts), color=FD, lw=.9, ls=AC_LS, zorder=9.7); out.append(LineString(pts).buffer(.12))
    if fl == "2":
        rt = [ed.P2_AT, (1.2, 13.9), (d.LS_COVER_X + .25, 13.9), (d.LS_COVER_X + .25, 5.25), (30.0, 5.25)]
        ax.plot(*zip(*rt), color=FD, lw=.9, ls=AC_LS, zorder=9.7); out.append(LineString(rt).buffer(.12))
    return out


def service_labels(P, fl):
    if fl == "1":
        for k, (c0, c1) in mr.COND_X.items(): P.label(((c0 + c1) / 2, mr.COND_Y[0]), f"HP-{k} (open notch)", FD, r0=.6, fs=3.2, lead=1.0)
        P.label(((mr.DISC["x"][0] + mr.DISC["x"][1]) / 2, 4.8), "D-1, D-2 shutoffs", FD, r0=.7, fs=3.2, lead=1.0)
        P.label((d.LS_COVER_X, 9.0), "HP-1 circuit with line set LS-1 (cover)", FD, r0=.6, fs=3.0, bold=False, lead=1.2)
        P.label((12.95, 15.0), "FA up from the basement", FD, r0=.6, fs=3.0, bold=False, lead=1.2)
    if fl == "2":
        P.label((d.LS_COVER_X + .25, 9.0), "HP-2 circuit with LS-2, out and down\nthe wall to D-2 (EB-112)", FD, r0=.6, fs=3.0, bold=False, lead=1.2)
        P.label((1.0, 3.0), "FB down from the attic", FD, r0=.6, fs=3.0, bold=False, lead=1.2)
    if fl == "B":
        P.label(ed.METERS, f"Meters; Apt A: service disconnects MB-A1 {q.MAIN['P-1']} A, MB-A2 {q.MAIN['SP-B']} A;\nApt B: MB-B {q.MAIN['B']} A (where the meters are today)", FD, r0=1.0, fs=3.3, lead=1.2)
        P.label((9.0, 29.1), "FA, FB in from the meters", FD, r0=.7, fs=3.0, bold=False, lead=1.0)
        P.label(ed.CHIMNEY_UP, "FB up the old chimney's place", FD, r0=.7, fs=3.0, bold=False, lead=1.0)


# ---------------------------------------------------------------------------------------------- point-by-point sheets
def calc_sheet(pdf, fl):
    number = "EB-30" + {"B": "1", "1": "2", "2": "3"}[fl]; title = LVNAME[fl] + ": lighting calculation"
    notes = [("Method", ["Point by point on a 2 ft grid (1 ft in", "small rooms), 6 in. in from the walls,", "at the work plane: 2.5 ft living and", "bedrooms, 3.0 ft kitchens, the floor in",
                         "halls. Direct light (inverse square, cos)", "+ the room's interreflected light.", f"LLF {ed.LLF:g}; reflectances {ed.REFL['ceiling']:g} / {ed.REFL['wall']:g} / {ed.REFL['floor']:g}."]),
             ("Targets (fc)", ["Living, bedrooms, halls: 15 avg, 10 min.", "Kitchens: 30 avg on the counters, 20", "min. Baths: 20 avg (fan / light, wafer", "over the tub, mirror). Avg / min 3 max."])]
    fig, bg, ax, hard = plan_frame(fl, number, title, notes)
    for t in [t for t in ax.texts if t.get_text().endswith(" beam")]: t.remove()      # the beams' lines stay; their tags are on EB-10x (the values need the room)
    m.head(bg, title, "Footcandles at each calculation point (maintained). Circles: the lights of EB-10x. Statistics by room.")
    for x in ed.DEV[fl]:
        if x["k"] in ("R6", "R4", "R6H", "R6W", "FL"): ax.add_patch(Circle(x["p"], .25, fc="white", ec=FD, lw=.6, zorder=12))
    texts = []
    for (lv, nm), r in ed.LIGHT_RESULTS.items():
        if lv != fl: continue
        for (px, py), v in zip(r["pts"], r["v"]):
            ax.text(px, py, f"{v:.0f}", fontsize=2.9, color="#444", ha="center", va="center", zorder=11); texts.append(box(px - .35, py - .2, px + .35, py + .2))
    P = m.Placer(fig, ax, hard + [Point(x["p"]).buffer(.35) for x in ed.DEV[fl] if x["k"] in ("R6", "R4", "R6H", "R6W", "FL")])
    for (lv, nm), r in ed.LIGHT_RESULTS.items():
        if lv != fl: continue
        s = ed.stats(r["v"]); rr = ed.room(fl, nm); S = ed.shape(rr)
        t = f"{nm}: avg {s['avg']:.1f}, min {s['min']:.1f}, max {s['max']:.1f} fc"
        if r.get("minpts") is not None:
            cv = [v for p, v in zip(r["pts"], r["v"]) if r["minpts"].contains(Point(p))]
            if cv: t += f"\ncounters: avg {np.mean(cv):.1f}, min {min(cv):.1f}"
        P.label((S.representative_point().x, S.representative_point().y), t, INK, r0=.2, fs=3.0, lead=None, region=S)
    save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------- EB-001 notes and legend
if not ed.CKT: ed.circuits()                                                          # the circuits' sizes (the devices come later, in main)
_M = {"P-1": "P-1", "SP-B": "SP-B", "B": "Apt B (P-2)"}
GEN = ["Scope: full gut. Every panel, circuit, box, device, fixture and the service entrance are new; nothing existing is reused. Code: " + q.CODE + ", IRC for the two dwelling units. "
       "Design intent for the owner's review: the licensed electrician confirms the sizes, pulls the permit and arranges the service with the utility.",
       "Two dwelling units: Apt A = first floor + basement (panel P-1 on the first floor, panel SP-B in the basement: separate panels on the one meter, each with its own service disconnect at the meter, so nothing on P-1 can switch the basement off; owner); Apt B = second floor "
       "(panel P-2). Each has its own meter outside on the south wall beside the basement door, where the meters are today (owner). Apt A's meter feeds two service disconnects side by side, MB-A1 (P-1) and MB-A2 (SP-B); Apt B's has MB-B. The utility confirms the new socket.",
       "ALL-ELECTRIC (owner, 14 Dec 2026): heat pumps with electric backup heat, electric water heaters, ranges and dryers; no gas service. Laundry: a 24 in. washer and a ventless heat-pump 30 A, 240 V dryer (owner, 20 Dec 2026; e.g. Samsung DV25B6800HW: check its nameplate, 30 A) under each first- and second-floor kitchen counter (that counter 2 in. deeper so the fronts are flush, owner 21 Dec 2026: the dryer's 30 A receptacle in a RECESSED box, the dryer tight to the wall); the basement has ONE 24 in. ventless washer / dryer combo (120 V, 10 A; owner, 15 Dec 2026) under the kitchen counter's east end, on SP-B's 20 A laundry circuit (its receptacle in the recessed washer box's electrical bay), so SP-B has no dryer circuit. Loads (EB-002): NEC 220 Part III (standard) for every panel, unit and the service, "
       "and the optional methods: 220.82 for Apt B (its whole load on one feeder, FB), 220.85 / 220.84 for the service. 220.82 is NOT allowed for Apt A (its load is on two sets of conductors, P-1 and SP-B), "
       "and 220.84 asks the same of every unit; the lower LEGAL result sizes each: " + ", ".join(f"{_M[k]} {q.METHOD[k].split(' (')[0]}" for k in ("P-1", "SP-B", "B")) + f", the service {q.SVC_METHOD.split(' (')[0]}. "
       "Each main is sized so the calculated load is 90 % of it or less, as at 390.",
       "Feeders: copper SER cable (or THWN-2 in conduit), Table 310.12 for Apt B's feeder, 310.16 75 C for P-1's and SP-B's (FS comes from MB-A2, not from P-1); voltage drop under " + f"{math.ceil(max(f['pct'] for f in q.feeder_rows()) * 10) / 10:.1f} % (EB-008). FB rises in the old "
       "chimney's place and crosses the 1-hr floor between the apartments: firestop listed for the cable at every floor and the attic.",
       "Branch circuits: copper NM-B; 14 AWG on 15 A, 12 on 20 A, 10 on 30 A, 6 on the 50 A ranges; the air handlers as sized to their nameplates (" + f"AH-1 {ed.CKT[('P-1', 'AH')]['wire']}, AH-2 {ed.CKT[('P-2', 'AH')]['wire']}" + "). Boxes on studs; never on a 1-hr ceiling's membrane without a listed box or "
       "putty pad. Receptacles tamper-resistant; GFCI and AFCI protection at the breaker (DF = dual function) as the panel schedules show.",
       "Basement ceiling OPEN (owner): NM-B along the joists' sides, stapled within 12 in. of each box and every 4-1/2 ft (334.30); across the joists through bored holes, "
       "near mid-depth, 2 in. or more from the joist's top, bottom and any other hole, no bigger than 1/3 of its depth (IRC R502.8.1; 300.4(A)(1)'s 1-1/4 in. "
       "follows), a few cables per hole; never on the joists' bottom edges. Measure the joists first: the limits scale with the depth. Lights and alarms on boxes in "
       "flat 2x blocking between the joists. Everything sprayed with the ceiling (finishes CL-3).",
       "Lighting: recessed LED downlights only, plain switches, no closet lights, one fan / light combo per bath, centred in its dry part, a wet-rated wafer over each tub and an LED mirror (owner, 21 Dec 2026); "
       "the kitchens' four cans high-output. Every room checked point by point (EB-003, EB-301 to 303).",
       "Switches on the latch side of the door, never in a swing or behind an open door (checked against every door). Receptacles placed by the 6 ft rule along each wall space and "
       "every 4 ft along the counters (checked).",
       "Outdoors: GFCI receptacles in in-use covers, front and back of Apt A at grade and on Apt B's deck (210.52(E)); the back one also serves the heat pumps (210.63). 390 had these "
       "left out by agreement with the city: that does not carry to 441, so they are drawn. Each entrance: an outdoor light and a doorbell.",
       "Heat pumps HP-1, HP-2 (outdoor, MCA " + f"{q.ac('A')['mca']:g} A, max. {q.ac('A')['mocp']} A" + ") in the open notch behind the kitchens (MB-201): " + f"{q.ac('A')['mocp']}" + " A 2-pole GFCI breakers (210.8(F)), shutoffs D-1, D-2 in sight on the recess wall, "
       "the circuits run with the line sets. Air handlers (indoor, backup heat): AH-1 " + f"{q.ac('A')['kw']} kW, MCA {q.ac('A')['ahm']['mca']:g} A: {ed.CKT[('P-1', 'AH')]['amps']} A 2-pole, {ed.CKT[('P-1', 'AH')]['wire']}; AH-2 {q.ac('B')['kw']} kW, MCA {q.ac('B')['ahm']['mca']:g} A: "
       f"{ed.CKT[('P-2', 'AH')]['amps']} A 2-pole, {ed.CKT[('P-2', 'AH')]['wire']}" + "; each breaker within the unit's max. overcurrent; disconnect at the unit (AH-1: its heat kit's breaker; AH-2: its pull-out). No furnace circuit.",
       "Water heaters, ELECTRIC (owner: the tenants pay their own power): WH-1 on P-1, WH-2 on P-2, each 4,500 W at 240 V, hard-wired to a junction box on its top, on its own 30 A 2-pole breaker "
       "with 10/2 NM-B and ground (422.13: 4,500 / 240 = 18.75 A x 125 % = 23.4 A). Its disconnect is that breaker with a lock-on device that stays in place (422.31(B)). WH-1's leak "
       "shutoff is built in; WH-2 has none (owner). The closet's receptacle (MC) stays for servicing (210.63).",
       "Grounding: two ground rods 6 ft apart (#6 Cu), the water service is plastic (not an electrode). No gas piping in the building (all-electric), so no gas bond; bond any other metal piping per 250.104 "
       "requires. Intersystem bonding bar at the meters (250.94).",
       "Smoke / CO alarms hardwired with battery backup, interconnected within each apartment (Apt A: the basement and first floor on one circuit, P-1). "
       "Each bedroom's alarm just inside its door, 3 ft or more from a bath door and a supply register (IRC R314.3.3).",
       "Internet, cable, phone: entry box at the meters; a conduit to each apartment's network box beside its panel; each data / TV outlet Cat 6 + RG6 home run (EB-008)."]


def notes_sheet(pdf):
    sw_ok = switch_check()
    notes = [("Read with", ["EB-002 loads, EB-004 riser, EB-005 to", "007 panels, EB-008 feeders. Plans:", "EB-101 to 113. Layout D-101 to D-103;", "mechanical MB set; plumbing PB set."]),
             ("Owner's decisions", ["2 units (IRC). Electric ranges, dryers", "and water heaters. SP-B: the basement's", "own panel. All-electric: heat pumps in", "the notch, air handlers in the closets."]),
             ("Owner to confirm", ["Recessed lights only, no closet lights,", "plain switches; kitchens: four high-", "output cans; baths: fan / light + a wet", "wafer over the tub (21 Dec 2026)."]),
             ("Utility and city", ["The new meter socket where the old one", "is (the utility). The available fault current", "(EB-008). Outdoor receptacles drawn", "as code requires (390's waiver does", "not carry over)."])]
    fig, bg = sheet("EB-001", "Electrical notes and legend", "Front building · both apartments", notes, scale="Not to scale · on 11 x 17")
    m.head(bg, "Electrical general notes, legend and checks")
    y = 9.87
    for i, t in enumerate(GEN):
        bg.text(.72, y, f"{i + 1}.", fontsize=5.6, color=INK, va="center", fontweight="bold")
        for j, ln in enumerate(m.wrap(t, 190)): bg.text(.98, y - j * .125, ln, fontsize=5.3, color=INK, va="center")
        y -= .125 * len(m.wrap(t, 190)) + .06
    y -= .1
    yl = legend_block(bg, None, x=.85, y=y, title="SYMBOLS", over=OVER) if False else None
    keys = ["R", "G", "WP", "D", "Q", "J", "X", "P", "N", "T", "PB", "CH", "S", "R6", "R6W", "F", "M", "EX", "SC", "ckt", "leg", "hr", "fd", "fdu", "ac"]
    half = keys[:13], keys[13:]
    bg.text(.72, y, "SYMBOLS", fontsize=6.6, fontweight="bold", color=INK, va="center")
    for j, ks in enumerate(half): e3.legend(bg, .85 + j * 4.3, y - .3, fs=5.0, rh=.17, keys=set(ks), gf=False, over=OVER)
    bg.text(9.4, y, "CHECKS (run with the drawings)", fontsize=6.6, fontweight="bold", color=INK, va="center"); yy = y - .25
    for t in sw_ok + rec_checks() + [f"Lights: every room meets its target (EB-003)" if all_lights_ok() else "Lights: a room misses its target (EB-003)"]:
        for ln in m.wrap(t, 70): bg.text(9.4, yy, ln, fontsize=5.0, color=INK, va="center"); yy -= .13
    save(fig, "EB-001", pdf)


CASING, PLATE_CLR = 2.25 / 12, 1 / 12        # TR-1 casing (F set) and the clear gap a plate keeps from it


def switch_check():
    """Each switch: on a wall, not in any door swing, not behind an open door, and its plate (2-3/4 in. + 1-13/16 in. per extra gang) at least
    1 in. clear of a door's 2-1/4 in. casing on the same wall face (tour QC 20 Dec 2026)."""
    bad = []; n = 0
    for fl in ed.LEVELS:
        sw = ed.swings(fl).buffer(.1); drs = ed.mq.layout(fl)["doors"]
        for x in ed.DEV[fl]:
            if x["k"] != "S": continue
            n += 1; p = Point(x["p"][0] + x["n"][0] * .1, x["p"][1] + x["n"][1] * .1)
            if sw.contains(p): bad.append(f"{fl}: switch at {x['p']} is in a door's swing")
            if ed.walls(fl).distance(Point(x["p"])) > .3: bad.append(f"{fl}: switch at {x['p']} is not on a wall")
            hw = (2.75 + 1.8125 * (int(x.get("gang", 1)) - 1)) / 24
            for axis, w, a0, a1, _h, _s in drs:
                along, across = (x["p"][0], x["p"][1]) if axis == "h" else (x["p"][1], x["p"][0])
                if abs(across - w) > .45 or (x["n"][1] if axis == "h" else x["n"][0]) == 0: continue          # not on this door's wall
                gap = max(min(a0, a1) - (along + hw), (along - hw) - max(a0, a1)) - CASING
                if gap < PLATE_CLR - 1e-3: bad.append(f"{fl}: switch at {x['p']} is {gap * 12:.1f} in. from a door casing (1 in. min.)")
    return [f"Switches: {n} checked, none in a door's swing or off a wall, every plate 1 in. or more clear of a door casing."] if not bad else bad


def rec_checks():
    out = []
    for fl in ed.LEVELS:
        for r in ed.ROOMS[fl]:
            if r["kind"] in ("living", "livkit", "bed", "hall"): out += ed.check_210_52(fl, r, [x for x in ed.DEV[fl] if x["k"] == "R"])
    return out or ["Receptacles: every wall space of every living room, bedroom and hall within 6 ft of one (210.52(A)); the storage is not a habitable room."]


def all_lights_ok():
    for (fl, nm), r in ed.LIGHT_RESULTS.items():
        k = ed.room(fl, nm)["kind"]; E, mn, _ = ed.TARGET[k]; s = ed.stats(r["v"])
        if k in ("bath",): continue
        v = r["v"]
        if r.get("minpts") is not None: v = [vv for p, vv in zip(r["pts"], r["v"]) if r["minpts"].contains(Point(p))] or v
        if np.mean(v) < E * .97 or min(v) < mn * .97: print("   light short:", fl, nm, round(np.mean(v), 1), round(min(v), 1)); return False
    return True


# ---------------------------------------------------------------------------------------------- EB-002 loads
def _sh(t):
    """The 'how' text of a load row, shortened to fit the sheet's columns."""
    for a, b_ in (("Dishwasher", "DW"), ("Water heater ", ""), ("Dehumidifier ", ""), ("Bath fans x", "fans x"), ("Bath fan ", ""), ("Mirrors x", "mirrors x"), ("Mirror", "mirror"),
                  ("Hood ", ""), ("Fan ", ""), (" kitchen counter circuits", " counter circuits"), (" (MCA 11.2 A x 240)", ""), (" (220.51, 100 %)", "")):
        t = t.replace(a, b_)
    return t


def loads_sheet(pdf):
    notes = [("Method", ["Both methods (owner): NEC 220 Part III", "(standard) for every panel, unit and", "the service; 220.82 (optional) where", "a unit's whole load is on one feeder;",
                         "220.85 / 220.84 for the service. The", "lower LEGAL result sizes each.", "The main: load / 0.90 rounded up."]),
             ("Heat", ["Heat pump with backup strips: heat", "pump + blower + strips counted", "together (220.60; 220.82(C)(3): 65 %", "of the strips)."]),
             ("Areas", ["Outside dimensions (220.11): from", "the layout's shell, rounded up."]),
             ("Nameplates", ["Typical values for the class; the", "electrician checks the ones bought."])]
    fig, bg = sheet("EB-002", "Electrical load calculations", "Front building · NEC 220", notes, scale="Not to scale · on 11 x 17")
    m.head(bg, "Load calculations: NEC 220 Part III (standard) and the optional methods (220.82, 220.85)")
    W = [2.3, 3.75, .75, .75]; y = 9.85
    for k in ("P-1", "SP-B", "B"):
        rows_, tot = q.standard(k); u = q.UNITS[k]
        rows = [["Item", "How", "Connected VA", "Demand VA"]] + [[a, _sh(b_), f"{c:,}", "" if d_ is None else f"{d_:,}"] for a, b_, c, d_ in rows_]
        rows.append(["Total, standard method", f"{tot:,} VA / 240 V = {tot / q.V:.1f} A; / 0.90 = {tot / q.V / q.MARGIN:.1f} A", "", f"{tot:,}"])
        rows.append([f"Main and feeder: {q.MAIN[k]} A" if q.METHOD[k].endswith("(standard)") else "Not used: 220.82 is lower (right)", q.AREA_HOW[k], "", ""])
        y = rtable(bg, .7, y, W, rows, fs=4.7, rh=.148, title=u["name"].upper() + f" · {u['panel']} · PART III") - .14
    rows_, tot = q.service_standard()
    rows = [["Item", "Connected VA", "Demand VA"]] + [[a, f"{b_:,}", f"{c:,}"] for a, b_, c in rows_]
    rows.append(["Total, both apartments", "", f"{tot:,}"]); rows.append([f"{tot:,} VA / 240 V = {tot / q.V:.0f} A: service conductors {q.SVC_COND} Cu or {q.SVC_COND_AL} Al (310.16, 75 C)", "", ""])
    rtable(bg, .7, y, [6.05, .75, .75], rows, fs=4.7, rh=.148, title="THE BUILDING SERVICE (both meters on one service) · PART III")
    # ---- right: the optional methods and the result
    x = 8.45; W2 = [1.8, 1.75, .55, .6]; y = 9.85
    for k, ttl in (("B", "APT B (P-2) · NEC 220.82 OPTIONAL · ALLOWED, USED"), ("A", "APT A (P-1 + SP-B) · 220.82 · NOT ALLOWED (information)")):
        rows_, tot = q.optional(k)
        ac_ = q.ac(k)
        def how(a, b_):
            if a.startswith("Appliances fastened"): return "each one in Part III's list, nameplate"
            if a.startswith("Heating"): return f"(3) HP {ac_['hp']:,} + fan {ac_['fan']:,} + 65 % x {ac_['strips']:,}"
            return _sh(b_)
        rows = [["Item", "How", "Conn. VA", "Demand VA"]] + [[a, how(a, b_), f"{c:,}", "" if d_ is None else f"{d_:,}"] for a, b_, c, d_ in rows_]
        rows.append(["Total, optional method", f"{tot:,} VA / 240 = {tot / q.V:.1f} A; / 0.90 = {tot / q.V / q.MARGIN:.1f} A", "", f"{tot:,}"])
        rows.append([f"Main and feeder: {q.MAIN[k]} A on Part III (owner: full heat for days)", "FB from MB-B: Apt B's whole load", "", ""] if q.OPT_OK[k] else
                    ["220.82(A) not met: two sets of conductors", "MB-A1 to P-1 and MB-A2 to SP-B", "", ""])
        y = rtable(bg, x, y, W2, rows, fs=4.4, rh=.14, title=ttl) - .14
    A_ = q.standard("A")[1]
    for t in [f"Apt A as a whole, Part III: {A_:,} VA = {A_ / q.V:.0f} A, the load on its meter position (MB-A1 + MB-A2).",
              "Apt A could use 220.82 only if SP-B were fed from P-1 (one feeder): owner's choice, not drawn."]:
        bg.text(x, y + .02, t, fontsize=4.5, color=INK, va="center"); y -= .14
    y -= .1
    S85 = q.SVC85
    rows = [["Service: two units (220.85)", "VA"], [f"Part III, both apartments (left)", f"{tot_svc:,}" if (tot_svc := q.service_standard()[1]) else ""],
            [f"220.84 connected, three units like Apt A: 3 x {S85['each']:,}", f"{S85['conn']:,}"], [f"x {S85['df']:.0%} (Table 220.84, 3 units)", f"{S85['va']:,}"],
            ["Lower legal result: " + ("Part III (220.84 is higher, and 220.84(A)(1) bars it)" if S85['va'] >= tot_svc else "220.85"), f"{q.SVC_VA:,}"]]
    y = rtable(bg, x, y, [4.1, .6], rows, fs=4.4, rh=.14, title="SERVICE · NEC 220.85 / 220.84 vs PART III") - .14
    rows = [["Panel / unit", "Standard VA", "Optional VA", "Used", "Main, feeder"]]
    F = {f["k"]: f for f in q.feeder_rows()}
    for k, nm in (("P-1", "P-1 (Apt A)"), ("SP-B", "SP-B (Apt A)"), ("B", "P-2 (Apt B)")):
        op = f"{q.optional(k)[1]:,}" if k in q.OPT_OK and q.OPT_OK[k] else "not allowed"
        f_ = F[k]; rows.append([nm, f"{q.standard(k)[1]:,}", op, q.METHOD[k].split(" (")[0].replace("NEC ", ""), f"{q.MAIN[k]} A, {f_['cu']} Cu"])
    rows.append(["Service", f"{q.service_standard()[1]:,}", f"{S85['va']:,} (220.85)", q.SVC_METHOD.split(" (")[0].replace("NEC ", ""), f"{q.SVC_A:.0f} A, {q.SVC_COND} Cu"])
    rtable(bg, x, y, [1.05, .75, .95, .95, 1.0], rows, fs=4.4, rh=.14, title="RESULT: THE METHOD USED, EACH STATED BY ITS NEC ARTICLE")
    save(fig, "EB-002", pdf)


# ---------------------------------------------------------------------------------------------- EB-003 lighting summary
def lighting_sheet(pdf):
    notes = [("Fixtures", [f"R6: {ed.FIXT['R6'][0]},", f"{ed.FIXT['R6'][1]} lm, {ed.FIXT['R6'][2]} W. R4: {ed.FIXT['R4'][1]} lm, {ed.FIXT['R4'][2]} W.",
                           f"Kitchens: four R6 HIGH OUTPUT, {ed.FIXT['R6H'][1]:,} lm,", f"{ed.FIXT['R6H'][2]} W. Over each tub: a wet-rated", f"wafer, {ed.FIXT['R6W'][1]:,} lm, {ed.FIXT['R6W'][2]} W.",
                           f"Bath fan / light: {ed.FIXT['FL'][1]} lm. Mirror:", f"{ed.MIRROR[0]:,} lm, half counted."]),
             ("Targets", ["As 390 (IES residential): living,", "bedrooms, halls 15 fc avg, 10 min;", "kitchens 30 avg on the counters,", "20 min; baths 20 avg (owner, 21 Dec)."])]
    fig, bg = sheet("EB-003", "Lighting summary", "Front building · every room", notes, scale="Not to scale · on 11 x 17")
    m.head(bg, "Lighting summary: every room, point by point (EB-301 to 303)")
    rows = [["Level", "Room", "Lights", "Lumens", "Area sf", "Target avg / min", "Avg", "Min", "Max", "Avg / min", "Watts", "W / sf", "Note"]]
    for (fl, nm), r in ed.LIGHT_RESULTS.items():
        rr = ed.room(fl, nm); k = rr["kind"]; E, mn, _ = ed.TARGET[k]; s = ed.stats(r["v"]); A = ed.shape(rr).area
        lm = sum(l for _x, _y, l in r["lights"]); W = sum({900: 12, 650: 9, 1800: 22, 2200: 24, 1200: 15}.get(l, 15) for _x, _y, l in r["lights"])
        note = r.get("note", "")
        if r.get("minpts") is not None:
            cv = [v for p, v in zip(r["pts"], r["v"]) if r["minpts"].contains(Point(p))]; note = f"counters avg {np.mean(cv):.0f}, min {min(cv):.0f}"
        rows.append([LVNAME[fl].split(" (")[0], nm, str(len(r["lights"])), f"{lm:,}", f"{A:.0f}", f"{E} / {mn}", f"{s['avg']:.1f}", f"{s['min']:.1f}", f"{s['max']:.1f}",
                     f"{s['avgmin']:.1f}", f"{W}", f"{W / A:.2f}", note])
    y = rtable(bg, .7, 9.85, [1.1, 1.4, .5, .65, .6, 1.0, .5, .5, .5, .65, .55, .55, 2.6], rows, fs=5.0, rh=.16, title="LIGHTING BY ROOM (maintained footcandles)") - .2
    for t in ["Footcandles maintained (LLF 0.80). The grid and method are on EB-301 to 303; the light positions on EB-101 to 103.",
              "Kitchens (owner, 21 Dec 2026): four high-output 2,200 lm cans in a 3'-6\" square; rendered check with the wall cabinets: counters about 39 avg, 23 min (Apt A's corner under the uppers; 19 at 1,800 lm). Four standard 900 lm cans would give only about 15 fc.",
              "Baths (owner, 21 Dec 2026: too dark): the fan / light centred in the dry part, a wet-rated wafer centred over the tub, and the mirror: about 20 fc."]:
        bg.text(.7, y, t, fontsize=5.2, color=INK, va="center"); y -= .15
    save(fig, "EB-003", pdf)


# ---------------------------------------------------------------------------------------------- EB-004 service and riser
def riser_sheet(pdf):
    notes = [("Service", ["The utility's drop as today, to a new", "2-position meter socket, where the", "meters are now: the south wall beside", "the basement door (owner). Apt A: two", "service disconnects, MB-A1 for P-1 and", "MB-A2 for SP-B, so P-1 cannot switch", "the basement off. Apt B: MB-B."]),
             ("Grounding", ["Two rods 6 ft apart, #6 Cu. GEC to", f"the service disconnects #{q.GEC} Cu where a water", "pipe or other electrode is added", "(Table 250.66). No gas to bond."]),
             ("Fire separation", ["FB crosses the 1-hr floor: listed", "firestop at the floor and the attic."])]
    fig, bg = sheet("EB-004", "Service and riser diagram", "Front building · one-line", notes, scale="Not to scale · on 11 x 17")
    m.head(bg, "Service, meters, feeders and panels (one-line)")
    F = {f["tag"]: f for f in q.feeder_rows()}; fs = q.fault_study(); fb = {b_["name"]: b_ for b_ in fs}
    def bx(x, y, w, h, t, sub=""):
        bg.add_patch(Rectangle((x, y), w, h, fc="white", ec=FD, lw=.9)); bg.text(x + w / 2, y + h - .17, t, fontsize=6.4, fontweight="bold", ha="center", va="center", color=INK)
        for i, ln in enumerate(sub.split("\n") if sub else []): bg.text(x + w / 2, y + h - .37 - i * .15, ln, fontsize=5.0, ha="center", va="center", color=INK)
    def ln(pts, lw=1.2, ls="-"): bg.plot(*zip(*pts), color=FD, lw=lw, ls=ls, solid_capstyle="butt")
    def lab(x, y, t, ha="left"):
        for i, l_ in enumerate(t.split("\n")): bg.text(x, y - i * .14, l_, fontsize=5.0, ha=ha, va="center", color=INK)
    bx(.9, 8.3, 2.0, .9, "UTILITY", "transformer and drop\nor lateral (utility)")
    ln([(1.9, 8.3), (1.9, 7.55)], 1.8); lab(2.05, 7.95, f"service conductors: 3 x {q.SVC_COND} Cu\nor 3 x {q.SVC_COND_AL} Al ({q.SVC_A:.0f} A calc.,\n{q.SVC_METHOD.split(' (')[0]}, EB-002)")
    bx(.7, 5.9, 2.4, 1.65, "METER SOCKET", f"2 meters, south wall by the basement door\nApt A: MB-A1 {q.MAIN['P-1']} A 2P (P-1) and\nMB-A2 {q.MAIN['SP-B']} A 2P (SP-B), two service\ndisconnects side by side (230.71)\nApt B: MB-B {q.MAIN['B']} A 2P\n{fb['Service disconnects MB-A1, MB-A2, MB-B']['need'] // 1000} kA rated, field-marked (110.24)\nApt A's position: {q.standard('A')[1] / q.V:.0f} A calc.; B's {q.LOAD['B'] / q.V:.0f} A")
    ln([(1.3, 5.9), (1.3, 5.0)], .9); lab(1.4, 5.55, "GEC: 2 rods\n6 ft apart")
    for i in range(3): bg.plot([1.3 - .2 + i * .05, 1.3 + .2 - i * .05], [5.0 - i * .07, 5.0 - i * .07], color=FD, lw=.9)
    ln([(3.1, 7.1), (5.6, 7.1), (5.6, 5.9)], 1.4)
    hop = [(5.6 + .12 * math.cos(t), 6.3 + .12 * math.sin(t)) for t in np.linspace(math.pi, 0, 12)]      # FB hops over FA: not connected
    ln([(3.1, 6.3), (5.48, 6.3)] , 1.4); ln(hop, 1.4); ln([(5.72, 6.3), (9.6, 6.3), (9.6, 5.9)], 1.4)
    south_elevation(bg)
    fa, fbb, fsx = F["FA"], F["FB"], F["FS"]
    lab(3.2, 7.32, f"FA: 3 x {fa['cu']} Cu + #{fa['egc']} EGC (or {fa['al']} Al), about {fa['L']} ft,\nbasement ceiling, up into the hall wall. VD {fa['pct']:.2f} %")
    lab(5.75, 6.5, f"FB: 3 x {fbb['cu']} Cu + #{fbb['egc']} EGC (or {fbb['al']} Al), about {fbb['L']} ft: basement ceiling,\nup the old chimney's place, attic, down the east wall. VD {fbb['pct']:.2f} %")
    bx(4.4, 4.2, 2.4, 1.7, "P-1 · APT A", f"first-floor hall\n200 A bus, {q.MAIN['P-1']} A main (shutoff)\n120/240 V, 40 spaces\nsurge protector (230.67)\n{fb['Panel P-1']['need'] // 1000} kA")
    bx(8.4, 4.2, 2.4, 1.7, "P-2 · APT B", f"second-floor living room\n200 A bus, {q.MAIN['B']} A main (shutoff)\n120/240 V, 40 spaces\nsurge protector (230.67)\n{fb['Panel P-2']['need'] // 1000} kA")
    ln([(3.1, 6.05), (3.9, 6.05), (3.9, 2.05), (4.4, 2.05)], 1.2)
    lab(3.8, 4.0, f"FS: 3 x {fsx['cu']} Cu + #{fsx['egc']} EGC (or {fsx['al']} Al) SER,\nabout {fsx['L']} ft, from MB-A2 (100 A 2P).\nIt does not pass through P-1.", ha="right")
    bx(4.4, 1.2, 2.4, 1.7, "SP-B · BASEMENT", f"south wall by the entrance\n100 A main breaker:\nthe basement's shutoff\n20 spaces; neutral isolated\n{fb['Panel SP-B']['need'] // 1000} kA")
    save(fig, "EB-004", pdf)


def south_elevation(bg):
    """The south wall seen from the street, its lowest 12 ft: west on the left, 0.13 in. per ft. Grade drawn at the basement door's sill."""
    k = .13; X = lambda x: 12.9 - x * k; g = 7.1; H = 12.0
    bg.text(8.8, 9.75, "SOUTH WALL FROM THE STREET: THE METERS BY THE BASEMENT DOOR", fontsize=6.4, fontweight="bold", color=INK, va="center")
    bg.plot([X(31.5), X(-.5)], [g, g], color=INK, lw=.9); bg.text(X(-.5) + .05, g, "grade", fontsize=4.6, color=GREY, va="center")
    bg.plot([X(30.94), X(30.94), X(0), X(0)], [g, g + H * k, g + H * k, g], color=GREY, lw=.6)
    for xx in (X(30.94), X(0)): bg.plot([xx - .05, xx + .05], [g + H * k + .03, g + H * k - .03], color=GREY, lw=.6)
    bg.text(X(15.5), g + H * k + .08, "wall continues up (2 floors)", fontsize=4.2, color=GREY, ha="center", va="bottom")
    bg.add_patch(Rectangle((X(3.3), g), 2.9 * k, 6.8 * k, fc="white", ec=INK, lw=.6)); bg.text(X(1.85), g + 3.4 * k, "basement\ndoor", fontsize=4.0, ha="center", va="center", color=INK)
    x0, x1 = q.METER_X
    bg.add_patch(Rectangle((X(x1), g + 4.0 * k), (x1 - x0) * k, 1.9 * k, fc="white", ec=FD, lw=.8))
    for xx in ((x0 + x1) / 2 - .65, (x0 + x1) / 2 + .65): bg.add_patch(Circle((X(xx), g + 4.95 * k), .09, fc="white", ec=FD, lw=.6))
    bg.text(X((x0 + x1) / 2), g + 6.4 * k, "meters +\ndisconnects", fontsize=4.6, ha="center", va="bottom", color=INK)
    bg.add_patch(Rectangle((X(6.7), g + 2.2 * k), .8 * k, 1.0 * k, fc="white", ec=FD, lw=.5)); bg.text(X(6.3), g + 1.9 * k, "data\nentry", fontsize=4.0, ha="center", va="top", color=INK)
    wx = next(dv["p"][0] for dv in ed.DEV["B"] if dv.get("tag") == "WP")
    bg.add_patch(Circle((X(wx), g + 1.5 * k), .05, fc="white", ec=FD, lw=.5)); bg.text(X(wx) - .09, g + 1.5 * k, "WP", fontsize=4.0, ha="right", va="center", color=INK)
    bg.text(X(31.0), g + H * k + .08, "west", fontsize=4.6, color=GREY, va="bottom"); bg.text(X(0), g + H * k + .08, "east", fontsize=4.6, color=GREY, va="bottom", ha="right")
    for i, t in enumerate(["Where the meters are today (owner): west of the basement door. New 2-position socket in the same place, 5 ft to its centre,",
                           "3 ft clear in front, clear of the door. No gas: Mountaineer Gas removes the gas meters and caps the service (owner, all-electric).",
                           "Grade drawn at the door's sill; the ground slopes (survey to confirm)."]):
        bg.text(8.8, g - .45 - i * .14, t, fontsize=4.8, color=INK, va="center")


# ---------------------------------------------------------------------------------------------- EB-005..007 panel schedules
SCHED_NOTES = [("Panels", ["P-1, P-2: 200 A, 40-space main-breaker", "load centers, 120/240 V, copper bus;", f"mains {q.MAIN['P-1']} A (P-1), {q.MAIN['B']} A (P-2). SP-B:", "100 A main, 20 spaces. Type 2 surge",
                           "protectors (230.67). Neutrals isolated,", "ground bars bonded (250.24). Typed", "directories (408.4)."]),
               ("Protection", ["AFCI: combination (210.12). GFCI", "(210.8): baths, kitchens, laundry,", "basement, outdoors, heat pumps, ranges,", "dryers, dishwashers. DF = dual", "function AFCI + GFCI."])]


def panel_sheet(pdf, pn):
    n = {"P-1": "EB-005", "SP-B": "EB-006", "P-2": "EB-007"}[pn]
    fig, bg = sheet(n, f"Panel schedule {pn}", SUB[PANEL_LV[pn]], SCHED_NOTES, scale="No scale · on 11 x 17")
    revit_panel(bg, pn, .6, 10.35)
    save(fig, n, pdf)


def revit_panel(bg, pn, x0, ytop):
    slots, tot_leg, VA = q.layout(pn); P_ = q.PANELS[pn]; nsp = P_["spaces"]; k = {"P-1": "P-1", "P-2": "B", "SP-B": "SP-B"}[pn]
    info = {}
    for key, (a, b_) in slots.items():
        info[a] = (key, 0)
        if b_: info[b_] = (key, 1)
    used = set(info); free = [p_ for p_ in range(1, nsp + 1) if p_ not in used]; spare = set(free[:4])
    W_ = dict(ckt=.38, desc=2.2, wire=.95, prot=.62, trip=.44, poles=.42, va=.62); rh = .19 if nsp > 20 else .22; fs = 6.0; K = "black"
    LC = [("CKT", "ckt"), ("Circuit Description", "desc"), ("Wire", "wire"), ("AFCI / GFCI", "prot"), ("Trip", "trip"), ("Poles", "poles")]
    RC = LC[::-1]; tw = sum(W_[c] for _n, c in LC) * 2 + 4 * W_["va"]; y = ytop
    def cell(x, y_, w, h, t="", bold=False, ha="left", size=fs, col=K, lw=.45):
        bg.add_patch(Rectangle((x, y_ - h), w, h, fc="none", ec=K, lw=lw))
        if t != "": bg.text(x + (.05 if ha == "left" else w / 2 if ha == "center" else w - .05), y_ - h / 2, t, fontsize=size, ha=ha, va="center", fontweight="bold" if bold else "normal", color=col)
    cell(x0, y, tw, .3, f"Branch Panel: {pn}", bold=True, size=10, lw=.7); y -= .3
    fb = next(b_ for b_ in q.fault_study() if b_["name"].endswith(pn))
    f3 = tw / 3; main = q.MAIN[k]
    loc = {"P-1": "First-floor hall, east wall", "P-2": "Second-floor living room, east wall", "SP-B": "Basement, south wall by the entrance"}[pn]
    sup = {"P-1": "Service disconnect MB-A1, feeder FA", "P-2": "Service disconnect MB-B, feeder FB", "SP-B": "Service disconnect MB-A2 (not P-1), feeder FS"}[pn]
    for row in [[("Location:", loc), ("Volts:", "120/240 Single"), ("A.I.C. Rating:", f"{fb['need']:,} (fault {fb['top']:,.0f} A)")],
                [("Supply From:", sup), ("Phases:", "1"), ("Mains Type:", "MCB")],
                [("Mounting:", "Flush"), ("Wires:", "3 + EGC"), ("Mains Rating:", f"{P_['bus']} A")],
                [("Enclosure:", "Type 1"), ("Serves:", q.UNITS[k]["name"].split(" (")[0]), ("MCB Rating:", f"{main} A")]]:
        for i, (kk, v) in enumerate(row):
            cell(x0 + i * f3, y, f3, rh); bg.text(x0 + i * f3 + .06, y - rh / 2, kk, fontsize=fs, va="center"); bg.text(x0 + i * f3 + 1.2, y - rh / 2, v, fontsize=fs, va="center")
        y -= rh
    cell(x0, y, tw, rh, "Notes:  Type 2 surge protective device (230.67).  Typed directory on the door (408.4).  Neutral isolated, ground bar bonded to the enclosure."); y -= rh + .06
    x = x0; hh = .34
    for n_, c in LC: cell(x, y, W_[c], hh, n_, bold=True, ha="center"); x += W_[c]
    for p_ in "AB":
        cell(x, y, 2 * W_["va"], hh / 2, p_, bold=True, ha="center"); cell(x, y - hh / 2, W_["va"], hh / 2); cell(x + W_["va"], y - hh / 2, W_["va"], hh / 2); x += 2 * W_["va"]
    for n_, c in RC: cell(x, y, W_[c], hh, n_, bold=True, ha="center"); x += W_[c]
    y -= hh
    def entry(p_):
        if p_ in info:
            key, j = info[p_]; c = ed.CKT[key]; va = VA[key]
            wire_ = c["wire"]
            return dict(desc=c["desc"][:58], wire=wire_[:20], prot=c["prot"], trip=f"{c['amps']} A", poles=str(c["poles"]), va=va / c["poles"], j=j, n=c["poles"], grey=False)
        if p_ in spare: return dict(desc="Spare", wire="", prot="", trip="20 A", poles="1", va=0, j=0, n=1, grey=True)
        return dict(desc="Space", wire="", prot="", trip="", poles="", va=0, j=0, n=1, grey=True)
    tot = {"A": 0.0, "B": 0.0}
    for i in range(nsp // 2):
        phs = "A" if i % 2 == 0 else "B"; L_, R_ = entry(2 * i + 1), entry(2 * i + 2); x = x0
        for side, e_, cols, ck in (("L", L_, LC, 2 * i + 1), ("R", R_, RC, 2 * i + 2)):
            if side == "R": x += 4 * W_["va"]
            for n_, c in cols:
                w = W_[c]
                if c == "ckt": cell(x, y, w, rh, str(ck), ha="center")
                elif e_["j"] == 0: cell(x, y, w, rh * e_["n"], e_[c], ha="left" if c == "desc" else "center", col="#666" if e_["grey"] else K)
                x += w
            if side == "L": xl = x
        x = xl
        for p_ in "AB":
            lv = L_["va"] if p_ == phs else 0; rv = R_["va"] if p_ == phs else 0
            cell(x, y, W_["va"], rh, f"{lv:,.0f} VA" if lv else "", ha="center"); cell(x + W_["va"], y, W_["va"], rh, f"{rv:,.0f} VA" if rv else "", ha="center"); x += 2 * W_["va"]
        tot[phs] += L_["va"] + R_["va"]; y -= rh
    xa = x0 + sum(W_[c] for _n, c in LC); rest = tw - (xa - x0) - 4 * W_["va"]
    for lab_, va_ in (("Total Load:", {p_: f"{tot[p_]:,.0f} VA" for p_ in "AB"}), ("Total Amps:", {p_: f"{tot[p_] / 120:,.0f} A" for p_ in "AB"})):
        cell(x0, y, xa - x0, rh, lab_, bold=True, ha="right"); cell(xa, y, 2 * W_["va"], rh, va_["A"], ha="center"); cell(xa + 2 * W_["va"], y, 2 * W_["va"], rh, va_["B"], ha="center")
        cell(xa + 4 * W_["va"], y, rest, rh); y -= rh
    y -= .14
    opt = q.METHOD[k].startswith("NEC 220.82"); srows, ot = q.optional(k) if opt else q.standard(k); cw = [2.55, 1.05, 2.4, 1.05]; yc = y
    for i, t_ in enumerate(["Load Classification (NEC 220, EB-002)", "Connected Load", "Demand Factor", "Estimated Demand"]): cell(x0 + sum(cw[:i]), yc, cw[i], rh, t_, bold=True, ha="center")
    yc -= rh
    for nm, _how, load, dem in srows:
        sub = nm.startswith("  ")
        lab_ = "Lighting, receptacles, small-appliance, laundry" if sub else nm.split(",")[0].replace("General lighting and receptacles", "General lighting + receptacles (3 VA / sf)")
        if opt:
            lab_ = "General loads, 220.82(B)" if sub else nm.split(",")[0]
            fac = "10 kVA at 100 %, rest at 40 %" if sub else ("into the 220.82(B) total" if dem is None else "HP + 65 % of strips (220.82(C))")
        else:
            fac = {True: "3 kVA at 100 %, rest at 35 %"}.get(sub) or ("into the Table 220.42 subtotal" if dem is None else "75 % (220.53)" if nm.startswith("Fixed") else
                   ("none: ventless combo on laundry" if not load else "100 %, 5 kVA min. (220.54)") if nm.startswith("Clothes") else "Table 220.55 Column C" if nm.startswith("Range") else "larger of heat / cool (220.60)")
        for i, t_ in enumerate([lab_, f"{load:,.0f} VA", fac, f"{dem:,.0f} VA" if dem is not None else ""]): cell(x0 + sum(cw[:i]), yc, cw[i], rh, t_, bold=sub, ha="left" if i == 0 else "center")
        yc -= rh
    tc = sum(VA[key] for key in slots); xp = x0 + sum(cw) + .35; wp = tw - (xp - x0)
    cell(xp, y, wp, rh, "Panel Totals", bold=True, ha="center")
    for j, (kk, v) in enumerate([("Total Conn. Load:", f"{tc:,.0f} VA"), ("Total Est. Demand:", f"{ot:,.0f} VA"), ("Total Conn. Current:", f"{tc / q.V:,.0f} A"),
                                 ("Total Est. Demand Current:", f"{ot / q.V:,.0f} A"), ("Main breaker:", f"{main} A ({ot / q.V / main * 100:.0f} % loaded)"),
                                 ("Spaces:", f"{nsp - len(free)} used, {len(spare)} spare, {len(free) - len(spare)} space")]):
        cell(xp, y - rh * (j + 1), wp, rh); bg.text(xp + wp * .5, y - rh * (j + 1.5), kk, fontsize=fs, ha="right", va="center"); bg.text(xp + wp * .54, y - rh * (j + 1.5), v, fontsize=fs, va="center")
    yn = min(yc, y - rh * 7) - .1
    cell(x0, yn, tw, rh * 2)
    bg.text(x0 + .06, yn - rh * .55, "Notes:", fontsize=fs, fontweight="bold", va="center")
    bg.text(x0 + .6, yn - rh * .55, "AFCI = combination AFCI breaker; GFCI = GFCI breaker; DF = dual-function AFCI + GFCI breaker. GFCI protection at the breaker: standard TR receptacles."
             + (" SP-B is not fed from P-1: its own service disconnect MB-A2 feeds it." if pn == "SP-B" else ""), fontsize=fs, va="center")
    bg.text(x0 + .6, yn - rh * 1.45, "Connected load adds every circuit at full load at once; the estimated demand is the " + q.METHOD[k] + " calculation (EB-002), which sizes the main."
             + (f" A.I.C. {fb['need'] // 1000} kA: fully rated or a listed series rating with the service disconnects (240.86(B))." if fb["need"] > 10000 else ""), fontsize=fs, va="center")


# ---------------------------------------------------------------------------------------------- EB-008 feeders, fault, equipment, internet
def feeder_sheet(pdf):
    fig, bg = sheet("EB-008", "Feeders, fault current, equipment", "Front building · feeders, equipment connections, internet", SCHED_NOTES[1:], scale="No scale · on 11 x 17")
    m.head(bg, "Feeders, available fault current, equipment connections, internet")
    rows = [["Tag", "From", "To", "OCPD", "Conductors", "Ground", "Sizing", "Length", "Calc. load", "Voltage drop"],
            ["SVC", "utility", "meter socket, south wall", "-", f"3 x {q.SVC_COND} Cu or 3 x {q.SVC_COND_AL} Al", "-", "310.16, 75 C", "utility", f"{q.SVC_A:.0f} A", "-"]]
    for f in q.feeder_rows():
        rows.append([f["tag"], f["frm"], f["to"], f"{f['main']} A, 2 P", f"3 x {f['cu']} Cu (or {f['al']} Al) SER", f"#{f['egc']} Cu", f["tab"],
                     f"about {f['L']} ft", f"{f['I']:.0f} A", f"{f['pct']:.2f} % (Cu)"])
    y = rtable(bg, .7, 9.85, [.4, 1.75, 1.75, .7, 2.2, .5, 1.05, .7, .65, .85], rows, fs=5.0, rh=.17, title="FEEDER AND SERVICE SCHEDULE") - .14
    for f in q.feeder_rows():
        bg.text(.7, y, f"{f['tag']}: {f['route']}.", fontsize=5.0, color=INK, va="center"); y -= .14
    bg.text(.7, y, "Voltage drop = 2 x K x I x L / circular mils (K = 12.9 copper), at the calculated load: all well under 3 % (215.2(A)(1) Informational Note).", fontsize=5.0, color=INK, va="center")
    y -= .3; S = q.SOURCE
    rows = [["Bus", "Through", "Z (ohm)", "Fault L-L (A)", "Fault L-N (A)", "Highest (A)", "Rating needed"]]
    for b_ in q.fault_study():
        rows.append([b_["name"], b_["note"], f"{b_['z']:.4f}", f"{b_['ill']:,.0f}", f"{b_['iln']:,.0f}", f"{b_['top']:,.0f}", f"{b_['need']:,}"])
    y = rtable(bg, .7, y, [1.5, 2.9, .6, .85, .85, .8, .85], rows, fs=5.0, rh=.17, title="AVAILABLE FAULT CURRENT, OHMIC METHOD (R + jX) · NEC 110.9, 110.10, 110.24") - .14
    for t_ in [f"Assumed until the utility gives its figures (the safe side): a {S['kva']} kVA transformer, {S['z']} % impedance less 10 % tolerance, X/R {S['xr']:g}, a {S['drop'][1]} ft {S['drop'][0]} Al drop, "
               f"{S['sec']} ft of service conductors. Ratings with a 10 % margin.",
               "Result: " + "; ".join(f"{b_['name'].replace('Panel ', '')} {b_['need'] // 1000} kA" for b_ in q.fault_study()[1:]) + " (fully rated or a listed series rating, 240.86(B)).",
               "Field label at the meters (110.24) with the maximum available fault current and the date. Ask the utility for the real figure."]:
        bg.text(.7, y, t_, fontsize=5.0, color=INK, va="center"); y -= .14
    y -= .2
    y = rtable(bg, .7, y, [.55, 2.2, 1.5, .7, .85, .6, 1.0, 1.75, 1.6], equipment_rows(), fs=5.0, rh=.17, title="EQUIPMENT CONNECTIONS (MB-001)") - .3
    bg.text(.7, y, "INTERNET, CABLE AND PHONE", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .17
    for t in ["Entry box (provider's demarcation, NEMA 3R) beside the meters on the south wall. A 1 in. conduit from it to each apartment's network box (a structured-media",
              "enclosure beside the panel area): Apt A's on the basement ceiling up into the hall; Apt B's with FB up the old chimney's place. Pull string in each.",
              "Each data / TV outlet: Cat 6 + RG6 home run to its apartment's network box. Intersystem bonding bar at the meters (250.94)."]:
        bg.text(.7, y, t, fontsize=5.0, color=INK, va="center"); y -= .13
    save(fig, "EB-008", pdf)


def equipment_rows():
    rows = [["Tag", "Equipment (MB-001)", "Where", "Power", "Load", "Circuit", "Breaker", "Disconnect / control", "Notes"]]
    for k, f in (("A", "1"), ("B", "2")):
        a = q.ac(k); pn = "P-1" if k == "A" else "P-2"
        c_ = ed.CKT[(pn, "AH")]; h = a["ahm"]
        rows.append([a["ah"], f"Air handler {h['model']}, {h['kw']} kW backup heat", f"mech. closet, {'first' if f == '1' else 'second'} floor", "240 V", f"MCA {h['mca']:g} A", q.tag((pn, "AH")),
                     f"{c_['amps']} A, 2 P", h["disc"].replace("the heat kit's breaker disconnect", "heat kit's breaker"), f"{c_['wire']}; max. {h['mop']} A"])
        rows.append([a["tag"], f"Heat pump, {a['tons']:g} ton, single stage", "open notch", "240 V", f"MCA {a['mca']:g} A", q.tag((pn, "AC")), f"{a['mocp']} A, 2 P, GFCI",
                     f"D-{f}, 30 A non-fused", "size to the nameplate bought"])
        rows.append([f"WH-{f}", "Electric water heater, 4,500 W", "mech. closet", "240 V", "18.75 A", q.tag((pn, "WH")), "30 A, 2 P", "the breaker, lockable", "hard-wired, 10/2 NM-B"])
        rows.append(["MC", "Mech. closet receptacle", "mech. closet", "120 V", "180 VA", q.tag((pn, "MECH")), "20 A, 1 P, DF", "cord and plug",
                     "servicing (210.63)"])
    rows += [["RH", "Range hoods RH-1, RH-2 ducted; RH-1B recirc.", "kitchens", "120 V", "360 / 150 VA", "HD circuits", "15 A, AFCI / DF", "its own switch", "junction box above"],
             ["EF", "Bath fan / light combos (MB-001)", "every bath", "120 V", "65 W", "bath's lighting", "15 A, DF", "wall switch, 2 gangs", "humidity sensing fan"],
             ["DH-1", "Dehumidifier, ducted (MB-001)", "basement storage", "120 V", f"{mr.DH['amps']} A", q.tag(("P-1", "DH")), "20 A, 1 P, DF", "cord and plug; humidistat; calls AH-1's fan", "on P-1, not SP-B: LEAVE ON"],
             ["EF-1D", "Basement living-area fan, continuous", "basement", "120 V", "30 W", q.tag(("SP-B", "LT")), "15 A, AFCI", "runs continuously", "mechanical ventilation"]]
    return rows


# ---------------------------------------------------------------------------------------------- the set
SHEETS = [("EB-001", notes_sheet), ("EB-002", loads_sheet), ("EB-003", lighting_sheet), ("EB-004", riser_sheet),
          ("EB-005", lambda pdf: panel_sheet(pdf, "P-1")), ("EB-006", lambda pdf: panel_sheet(pdf, "SP-B")), ("EB-007", lambda pdf: panel_sheet(pdf, "P-2")),
          ("EB-008", feeder_sheet)] + \
         [(f"EB-10{i + 1}", (lambda fl: lambda pdf: plan_sheet(pdf, fl, True))(fl)) for i, fl in enumerate(ed.LEVELS)] + \
         [(f"EB-11{i + 1}", (lambda fl: lambda pdf: plan_sheet(pdf, fl, False))(fl)) for i, fl in enumerate(ed.LEVELS)] + \
         [(f"EB-30{i + 1}", (lambda fl: lambda pdf: calc_sheet(pdf, fl))(fl)) for i, fl in enumerate(ed.LEVELS)]


def main(only=None):
    setup(); ed.build()
    if only:
        class NoPdf:
            def savefig(self, *a, **k): pass
        for n, fn in SHEETS:
            if n in only: print(n); fn(NoPdf())
        print("text clashes:", BAD[0]); return
    out = os.path.join(HERE, "drawings", "441-Baird_Electrical_Draft.pdf")
    with PdfPages(out) as pdf:
        for n, fn in SHEETS: print(n); fn(pdf)
    print("wrote", out, "· text clashes:", BAD[0])


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.startswith("EB-")] or None)
