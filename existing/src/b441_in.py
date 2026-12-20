"""441 Baird St insulation and air sealing draft (I sheets): the thermal and air boundary of the interior gut.

I-001  basis, targets, assemblies, rough quantities     I-002  air sealing rules, ducts and ventilation, testing, order of work
I-101  basement   I-102  first floor   I-103  second floor (plans: where each assembly goes)     I-201  six typical details

The envelope itself (foundation, exterior walls, siding, windows, roof) stays: only the inside is gutted, so insulation goes into walls that
are open to the studs. Code basis: 2015 IECC with West Virginia amendments (in force since 1 Aug 2022), climate zone 5A ASSUMED (the state
spans 4A and 5A); the building official decides how it treats an alteration, so every number is a design target, checked with the city.
Owner, 14 Dec 2026: STANDARD insulation, nothing special: no spray foam. Fiberglass or mineral wool batts in the walls (R-15 in a 2x4), standard air
sealing (caulk / can foam at plates, holes and the rim), blown R-49 on the attic floor, a vented low roof (baffles + R-30 batts), and the basement's
2 in. foam board kept (the code's continuous insulation on a masonry wall, the standard build there).
Run: python3 src/b441_in.py  ->  drawings/441-Baird_Insulation_Draft.pdf and drawings/png/I-*.png"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import Circle, Polygon as MPoly, Rectangle  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_cg as cg  # noqa: E402
import b441_cx as cx  # noqa: E402
import b441_dm as dm  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_m as m  # noqa: E402
from b441_cx import AMB, BLUE, BRN, GRN, RED, LVL, SUB  # noqa: E402
from common import GREY, INK  # noqa: E402

ISSUE = "INSULATION DRAFT · REV 19 DEC 2026"
NUM = {"B": "I-101", "1": "I-102", "2": "I-103"}
SAY = {"B": "BASEMENT", "1": "FIRST FLOOR", "2": "SECOND FLOOR"}
SHELL_KEY = {"B": "B", "1": "1", "2": "2"}                    # the first floor WITH the west recess closed in
FOAM, FILL, WOOL, EPS, ATT = "#f3dc6a", "#e7dcc6", "#f4b6c2", "#bcd8f0", "#f6e9b8"
H_WALL, H_BASE = 9.0, 8.0                                     # ASSUMED wall heights (ft): confirm when the gut is open
ATTIC_Y = 14.46                                               # the attic is over the south part only (M sets: the gable eave is at y 14.46); the north part has a low-slope roof, no attic
WIN_H = 4.0                                                   # ASSUMED window height (ft)
CLOSURE = box(d.SHELL["1"][4][0] - d.T, 16.92, d.SHELL["1"][4][0], 23.04)   # the new west wall that closes the recess (D-102)


def setup():
    cx.setup("INSULATION AND AIR SEALING · DRAFT", ISSUE, "Targets from the 2015 IECC (zone 5A assumed): the city\nconfirms zone and how it treats an alteration.")


# ---------------------------------------------------------------------------------------------------------------- quantities
def shell_poly(fl):
    return Polygon(d.SHELL[SHELL_KEY[fl]])


def wins(fl):
    return d.basement()["windows"] if fl == "B" else d.flat(fl)["windows"]


def qty():
    """Rough areas and lengths from the shells (ft) and the layout's windows; wall heights are assumed."""
    out = {}
    for fl in ("B", "1", "2"):
        sp = shell_poly(fl); per = sp.length
        if fl == "B": per_ext = per; ht = H_BASE
        else: per_ext = per; ht = H_WALL
        wl = sum(w[4] - w[3] for w in wins(fl))
        gross = per_ext * ht; win = wl * WIN_H if fl != "B" else 0.0
        out[fl] = dict(per=per, wall=gross - win, win=win, nwin=len(wins(fl)), floor=sp.buffer(-d.T, join_style=2).area)
    out["recess"] = CLOSURE.bounds[3] - CLOSURE.bounds[1]
    in2 = shell_poly("2").buffer(-d.T, join_style=2)
    out["att"] = in2.intersection(box(-1, ATTIC_Y, 40, 40)).area                # ceiling under the attic (south part)
    out["nroof"] = in2.intersection(box(-1, -1, 40, ATTIC_Y)).area              # ceiling under the low-slope roof (north part: no attic)
    x0, y0, x1, y1 = in2.bounds; oc = 16 / 12
    out["baf_s"] = math.ceil((x1 - x0) / oc) + 1                                  # baffles: one per rafter bay at the south eave (C1)
    out["baf_n"] = math.ceil((x1 - x0) / oc) + 1                                  # and at the north eave of the low roof (C2)
    out["batt_w"] = out["1"]["wall"] + out["2"]["wall"]                           # R-15 / R-21 batts, 1st + 2nd floor walls
    out["batt_w21"] = out["recess"] * H_WALL                                       # of it, the new 2x6 wall's R-21
    return out


# ---------------------------------------------------------------------------------------------------------------- plan sheets
def plan_base(ax, fl, shade_ceiling=False):
    key = SHELL_KEY[fl]; sp = Polygon(d.SHELL[key]); inner = sp.buffer(-d.T, join_style=2)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=.5))
    if shade_ceiling:
        for part, fc_, ht in ((inner.intersection(box(-1, ATTIC_Y, 40, 40)), ATT, "...."), (inner.intersection(box(-1, -1, 40, ATTIC_Y)), "#d9ecd3", "////")):
            if not part.is_empty: ax.add_patch(MPoly(list(part.exterior.coords), closed=True, fc=fc_, ec="none", hatch=ht, alpha=.55, zorder=.7))
    band = sp.difference(inner)
    col = EPS if fl == "B" else FOAM
    new = band.intersection(CLOSURE.buffer(.02)) if fl == "1" else Polygon()
    cx.fill(ax, band.difference(CLOSURE.buffer(.02)) if fl == "1" else band, fc=col, ec=INK, lw=.7, zorder=4)
    if not new.is_empty: cx.fill(ax, new, fc="#e9c9a0", ec=BRN, lw=.9, zorder=4.2)
    for bx in cg.layout_walls(fl):                                                  # the approved layout, for reference only
        b_ = bx.bounds; ax.add_patch(Rectangle(b_[:2], b_[2] - b_[0], b_[3] - b_[1], fc="#e4e6e9", ec="#b9bdc3", lw=.35, zorder=3.5))
    for _k, axis, w, a0, a1 in wins(fl):
        r_ = (a0, w - d.T / 2, a1 - a0, d.T) if axis == "h" else (w - d.T / 2, a0, d.T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=BLUE, lw=.5, zorder=4.8))
    return sp, inner


def tag(ax, x, y, t, color=RED, r=.52, fs=4.2):
    ax.add_patch(Circle((x, y), r, fc="white", ec=color, lw=.9, zorder=9))
    ax.text(x, y, t, fontsize=fs, color=color, fontweight="bold", ha="center", va="center", zorder=9.1)


ROWS = {                                                       # assembly id -> (where, build, R, code target)
    "W1": ("First and second floor exterior walls (existing)", "Stripped to the studs. Air-seal first: caulk or can foam at the top and bottom plates, round every wire, pipe and box, and the sheathing's gaps. Then R-15 fiberglass or mineral wool batts (high density, 3-1/2 in.) filling each 2x4 bay, cut round wires and boxes, no gaps or folds; drywall sealed at its edges is the air barrier. A 2x6 found when open: R-21 batts.", "R-15 in a 2x4 (R-21 in a 2x6)", "R-20 or 13+5. Existing exposed cavities: filled (R503.1.1 as read; city)"),
    "W2": ("The new west wall that closes the recess (first floor)", "NEW framing: 2x6 at 16 in., R-21 batts (fiberglass or mineral wool); plates sealed to the old sill and the old floor above with sealant and can foam, as W1.", "R-21", "R-20 or 13+5: meets the new-construction value"),
    "W3": ("Basement brick walls: east, west, south, and the north earth wall", "Masonry repaired and the water source fixed first (D-101). 2 in. XPS foam board (R-10), or 2-1/2 in. EPS for the same R-10, glued to the brick, seams taped (the standard continuous layer on masonry: no spray foam), then a 2x4 wall 1/2 in. off the foam with R-15 mineral wool batts (no poly), 1/2 in. drywall (foam must be covered).", "R-10 + R-15 = R-25", "R-15 continuous or R-19 cavity (R-10 c.i. + R-15 beats both)"),
    "C1": ("2nd-floor ceiling, SOUTH part: under the attic", "Air-seal the ceiling plane first (top plates, chases, wire and pipe holes, the old chimney opening). Baffles at the eaves. Blown fiberglass or cellulose to R-49, at least R-38 over the exterior top plate. Insulated, gasketed attic hatch.", "R-49 (about 17 to 20 in. fiberglass, 14 in. cellulose): measure the attic first, it is low", "R-49"),
    "C2": ("2nd-floor ceiling, NORTH part: no attic (the low roof)", "VENTED, the simplest standard build (owner: no spray foam): air-seal the ceiling plane; in each roof-joist bay a baffle keeps a 1 in. air path under the deck from a soffit vent at the north eave to the south attic (vented at its ridge and gables) or a vent at the high edge; R-30 high-density batts (7-1/4 in.) under the baffle; fur the joists down (2x strips) where they are too shallow for baffle + batt. The roofer and the city confirm with the reroof.", "R-30, vented", "R-49, or R-30 where the roof leaves no room (IECC R402.2.2: up to 500 sf or 20 %; city confirms)"),
    "RJ": ("Rim joists at the first and second floor decks", "Cut-and-seal: 2 in. rigid foam board (XPS or foil-faced polyiso) cut to fit every joist bay at the exterior wall, its edges sealed with can foam to the sill, the rim and the subfloor (standard air sealing, no spray foam). Not insulated from the outside: the siding stays. Where the basement ceiling is left open, the board gets a 1/2 in. drywall cover or a mineral wool batt with a sealed rigid air barrier instead (IRC R316.4).", "R-10 to R-13", "R-20 or 13+5 (same as the wall)"),
    "X1": ("The floor between the flats, and walls between rooms (optional)", "Mineral wool batts for sound in the joist bays between flats and in the bathroom and bedroom walls. Not an energy item; fire separation is not being changed (owner); the code status is to be confirmed.", "R-15 to R-23", "none required for energy"),
    "F1": ("The basement slab, and the floor over the north half (unknown)", "Slab: a dimple mat and a sealed vapor layer under the finish floor (D-101). No insulation: the slab is existing and is not being replaced (a NEW slab in zone 5 would need R-10 for 2 ft). The first floor's north half over the 'solid ground' is checked when the floor is opened: a crawl needs R-30 under the joists, a floor on grade needs nothing.", "-", "Floor over unconditioned: R-30"),
}


def plan_sheet(pdf, fl):
    number = NUM[fl]
    notes = [("Read with", ["I-001 (targets and assemblies), I-002 (air sealing, testing),", "I-201 (details), S-10x (new recess wall), M sets (ducts, fans)."]),
             ("This sheet", [f"{SAY[fl].title()}: where each insulation assembly goes and", "where the thermal and air boundary runs.", "Walls and windows stay: only the inside is gutted."])]
    fig, bg = cx.sheet(number, f"{LVL[fl]}: insulation and air boundary", SUB[fl], notes)
    cx.head(bg, f"{LVL[fl]}: insulation and air sealing plan",
            "The thermal and air boundary is the heavy band round the outside; every tag is an assembly on I-001. True north is down the sheet.")
    ax = cx.plan_axes(fig, fl)
    if fl == "B": dm.solid_ground(ax)
    sp, inner = plan_base(ax, fl, shade_ceiling=(fl == "2"))
    x0, y0, x1, y1 = sp.bounds
    if fl == "B":
        for (x, y) in ((.17, 22.0), (30.77, 22.0), (15.5, 29.78), (15.5, 14.46)): tag(ax, x, y, "W3")
        ax.text(15.5, 12.4, "north wall: earth on the other side,\nfix any seepage BEFORE the foam goes on (D-101)", fontsize=4.0, color=BRN, ha="center", va="center", zorder=8, linespacing=1.2)
    else:
        for (x, y) in ((.17, 10.0), (.17, 24.0), (9.8, .17), (25.2, 5.26), (15.5, 29.78)): tag(ax, x, y, "W1")
        tag(ax, 30.77, 10.0, "W1"); tag(ax, 30.77, 27.0, "W1")
        for (x, y) in ((6.0, 29.78), (24.0, 29.78), (.17, 15.0), (30.77, 14.0)): tag(ax, x, y, "RJ", color=BLUE, r=.5)
        if fl == "1":
            tag(ax, 30.77, 19.98, "W2", color=BRN)
            ax.text(28.6, 15.6, "NEW 2x6 wall:\nrecess closed in (W2)", fontsize=3.8, color=BRN, ha="center", va="center", zorder=8, linespacing=1.2, bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
            ax.text(15.5, 2.3, "North half: floor over 'solid ground' (F1): check", fontsize=4.0, color=GREY, ha="center", va="center", zorder=8)
        else:
            tag(ax, 24.0, 18.2, "C1", color=GRN, r=.6); tag(ax, 15.5, 8.0, "C2", color=GRN, r=.6)
            ax.text(15.5, 9.6, "NORTH PART: no attic. Air-seal; baffles + R-30 batts in the\n(furred) roof-joist bays, vented (C2). Roofer confirms.", fontsize=4.0, color=GRN, ha="center", va="center", zorder=8, linespacing=1.3, bbox=dict(fc="white", ec="none", pad=.5, alpha=.9))
            ax.text(24.0, 16.6, "ATTIC FLOOR (south part): air-seal, then R-49.\nHatch: gasketed and insulated.", fontsize=4.0, color=GRN, ha="center", va="center", zorder=8, linespacing=1.3, bbox=dict(fc="white", ec="none", pad=.5, alpha=.9))
            ch = box(*cg.model("2")["chimney"])
            ax.add_patch(Rectangle((ch.bounds[0], ch.bounds[1]), ch.bounds[2] - ch.bounds[0], ch.bounds[3] - ch.bounds[1], fc="#f6c9c4", ec=RED, lw=.7, hatch="////", zorder=4.6))
            ax.text((ch.bounds[0] + ch.bounds[2]) / 2, (ch.bounds[1] + ch.bounds[3]) / 2, "OLD\nCHIMNEY\nOPENING", fontsize=3.4, color=RED, fontweight="bold", ha="center", va="center", zorder=8, linespacing=1.1, bbox=dict(fc="white", ec="none", pad=.3, alpha=.9))
            ax.text(15.5, 27.0, "chimney hole: frame, deck and roof it over (roofer),\nthen air-seal and insulate the ceiling over it", fontsize=3.8, color=RED, ha="center", va="center", zorder=8, linespacing=1.2, bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
    m.north_arrow(ax, 31.6, 27.0 if fl == "B" else 26.0); m.scale_bar(bg, 1.3, .62)
    x = 9.75
    sw = [(dict(fc=EPS if fl == "B" else FOAM, ec=INK, lw=.7), "Basement brick wall: foam board + insulated wall (W3)" if fl == "B" else "Exterior wall: R-15 batts + air sealing (W1)")]
    if fl == "1": sw.append((dict(fc="#e9c9a0", ec=BRN, lw=.9), "New 2x6 wall closing the recess, R-21 (W2)"))
    if fl == "2": sw.append((dict(fc=ATT, ec=GRN, hatch="....", lw=.5), "Attic floor insulation, R-49, south part (C1)"))
    if fl == "2": sw.append((dict(fc="#d9ecd3", ec=GRN, hatch="////", lw=.5), "North part, no attic: baffles + R-30 batts, vented (C2)"))
    sw += [(dict(fc="#cfe3f7", ec=BLUE), "Window: stays; seal its rough opening (D5)"), (dict(fc="#e4e6e9", ec="#b9bdc3", lw=.35), "New layout wall (reference)")]
    if fl != "B": sw.append((dict(fc="white", ec=BLUE, lw=.9), "RJ tag: rim joist insulated and sealed (D2)"))
    y = cx.legend(bg, x, 9.95, sw)
    y -= .08
    need = {"B": ["W3", "RJ", "F1"], "1": ["W1", "W2", "RJ", "F1", "X1"], "2": ["W1", "RJ", "C1", "C2", "X1"]}[fl]
    rows = [(k, ROWS[k][0], ROWS[k][2], ROWS[k][3]) for k in need]
    y = cx.h2(bg, x, y, "ASSEMBLIES ON THIS LEVEL (FULL BUILD ON I-001)", fs=6.0)
    y = cx.table(bg, x, y, ["ID", "Where", "R", "Code target"], rows, [.3, 1.35, .75, 1.14], [4, 26, 15, 21], fs=4.4, lh=.102)
    y -= .1
    y = cx.h2(bg, x, y, "ON THIS LEVEL, DO", fs=6.0)
    todo = {"B": ["Repair the brick, fix water first; then foam, wall, wool, drywall (D3).",
                  "Rim joist: foam board cut to fit each joist bay, sealed with can foam (D2), after the plumbing and wiring are through.",
                  "Seal every pipe, wire and duct that goes up into the first floor at its hole.",
                  "Slab: dimple mat and vapor layer under the finish floor (D-101); no insulation needed. This level is conditioned (Apt A's ducts and equipment are in it)."],
            "1": ["Seal the top and bottom plates of every exterior wall; seal behind each tub and shower on an outside wall.",
                  "Old dryer-vent opening(s) in the west wall (dryers now ventless): block the hole, R-21 batt in the bay, sheathe, patch the siding, seal air-tight (DM-001).",
                  "Block each balloon-framed bay at the floor line before the batts (I-002).",
                  "New wall (W2): frame, sheathe, flash, seal the plates, then R-21 batts (D1)."],
            "2": ["Wall build as the first floor (W1 and D1).",
                  "Attic floor: seal first, then blow R-49 (D4). Baffles at every eave bay.",
                  "North part (C2): baffles in every roof-joist bay, then R-30 batts; fur the joists if shallow.",
                  "Bath fan ducts: sealed to the housing, insulated through the attic, with caps and dampers (M sets). Dryers: ventless; close any old dryer-vent hole in the west wall as on the first floor."]}[fl]
    for t in todo: y = cx.para(bg, x, y, t, 62, fs=4.8, lh=.112, bullet="•", gap=.03)
    cx.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------------------------- I-001, I-002
def notes_sheet(pdf):
    number = "I-001"
    notes = [("Read with", ["I-002 air sealing and testing; I-10x plans; I-201 details;", "D-101 moisture notes; S-001; M and E sets (penetrations)."]),
             ("Scope", ["Interior gut only: exterior walls, siding, windows, roof", "stay. Insulation goes in the walls that are open.", "Fire separation: not being changed (owner); code status to be confirmed."])]
    fig, bg = cx.sheet(number, "Insulation: basis, targets, assemblies", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Insulation and air sealing: basis, targets, assemblies, rough quantities",
            "Fill every open wall, ceiling and rim-joist cavity as the table shows (the code's alteration rule, as I read it); the city confirms it.")
    X = [.7, 4.85, 9.0]; n = 74; FS = 7.2
    y = 9.75; y = cx.h2(bg, X[0], y, "BASIS")
    for t in ["CODE: 2015 IECC with West Virginia amendments, in force since 1 Aug 2022 (U.S. DOE status page; Insulation Institute summary). The city's building official decides how it treats an alteration, and a reader of the older 2009 IECC finds looser numbers: the design takes the stricter.",
              "CLIMATE ZONE: West Virginia spans zones 4A and 5A; no source I found names Monongalia County. 5A is ASSUMED (the stricter). Ask the city.",
              "EXISTING BUILDING (IECC R503.1.1, as I read it): new framing must meet the table; an existing wall, ceiling or floor cavity that is exposed need only be FILLED; windows that stay need not change. The new west wall (the closed-in recess) is new work and meets the full value. Ask the city to confirm each point.",
              "THE LIMIT HERE: an old 1911 duplex. The stud size, the sheathing and the fill in the walls are unknown until the plaster is off. The walls are opened by the gut, so the build below is cheap to do now and costly to do later."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS, lh=.175, gap=.08, bullet="•")
    y -= .06; y = cx.h2(bg, X[0], y, "TARGETS AND WHAT THIS DESIGN DOES (ZONE 5A)")
    rows = [("Attic floor (south)", "R-49", "R-49 blown (C1)"), ("Roof, north (no attic)", "R-49 or R-30", "R-30 batts, vented (C2)"), ("Frame wall", "R-20 or 13+5", "R-15 (2x4) batts; new 2x6 wall R-21"),
            ("Basement wall", "R-15 c.i. or R-19", "R-10 foam + R-15 wool (W3)"), ("Floor over unheated", "R-30", "not applicable; verify the north half (F1)"),
            ("Air leakage", "3 ACH50 (new buildings)", "goal 5 ACH50 or better; test twice (I-002)"), ("Ducts outside", "sealed, R-8, tested", "Apt B only (I-002)")]
    y = cx.table(bg, X[0], y, ["Element", "2015 IECC, zone 5", "This design"], rows, [.95, 1.2, 1.8], [14, 18, 28], fs=5.0)
    # ---- assemblies
    y = 9.75; y = cx.h2(bg, X[1], y, "ASSEMBLIES (TAGS ON I-101 TO I-103)")
    for k in ("W1", "W2", "W3", "C1", "C2", "RJ"):
        w, b, r, c = ROWS[k]
        bg.text(X[1], y, f"{k}   {w}", fontsize=FS, fontweight="bold", color=INK, va="center"); y -= .17
        y = cx.para(bg, X[1], y, b, n - 4, fs=6.6, lh=.16, gap=.0)
        y = cx.para(bg, X[1], y, f"R: {r}.   Code: {c}.", n - 4, fs=6.2, lh=.16, col=BRN, gap=.16)
    # ---- quantities
    y = 9.75; y = cx.h2(bg, X[2], y, "ROUGH QUANTITIES (SHELLS; HEIGHTS ASSUMED)")
    q = qty(); wall = q["1"]["wall"] + q["2"]["wall"]
    rows = [("Exterior walls, 1st + 2nd", f"{wall:.0f} sf", "after windows (4 ft tall, assumed); 9 ft = 8 ft room + floor depth"),
            ("   of it: R-15 batts (2x4)", f"{wall - q['batt_w21']:.0f} sf", "fiberglass or mineral wool, 3-1/2 in."),
            ("   of it: R-21 batts (2x6)", f"{q['batt_w21']:.0f} sf", f"the new recess wall, {q['recess']:.0f} ft long"),
            ("Basement brick walls", f"{q['B']['wall']:.0f} sf", f"{q['B']['per']:.0f} ft perimeter, 8 ft high to the rim (assumed)"),
            ("Attic floor, R-49 (C1)", f"{q['att']:.0f} sf", "south part of the 2nd-floor ceiling"),
            ("Low roof bays, R-30 batts (C2)", f"{q['nroof']:.0f} sf", "north part, no attic; vented"),
            ("Baffles (16 in. bays)", f"{q['baf_s'] + q['baf_n']}", f"{q['baf_s']} at the south eave (C1), {q['baf_n']} at the north (C2)"),
            ("Rim joists, 2 floors", f"{q['1']['per'] + q['2']['per']:.0f} ft", "about 10 in. tall"),
            ("Windows to seal", f"{q['1']['nwin'] + q['2']['nwin'] + q['B']['nwin']}", "rough openings (D5); the 3 doors too")]
    y = cx.table(bg, X[2], y, ["Item", "Quantity", "Note"], rows, [1.45, .75, 1.8], [22, 11, 30], fs=5.0)
    y -= .14; y = cx.h2(bg, X[2], y, "FIRST, BEFORE ANY INSULATION")
    for t in ["The roof leak, the attic ventilation and the rafter separation the inspection found: the roofer and engineer fix them first (S-001). Nothing goes over wet or rotted wood.",
              "Wood moisture under 19 % in every stud and joist the insulation touches (meter readings written on the walk).",
              "Pest treatment done and the lead and mold work finished (DM-001) before the cavities close.",
              "Wiring, plumbing and ducts roughed in and inspected: insulation goes in after them, not before them (I-002 order)."]:
        y = cx.para(bg, X[2], y, t, n - 6, fs=FS, lh=.175, gap=.08, bullet="•")
    cx.save(fig, number, pdf)


def air_sheet(pdf):
    number = "I-002"
    notes = [("Read with", ["I-001 assemblies; I-201 details; MB-001 and MB-003 (ducts, fans),", "E sets (boxes), P sets (penetrations)."]),
             ("This sheet", ["Where air leaks, who seals it, and how it is tested.", "The same sealing is also the draft stop in a balloon wall."])]
    fig, bg = cx.sheet(number, "Air sealing, ducts, testing, order of work", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Air sealing rules, ducts and ventilation, testing, order of work",
            "An old house often leaks at its framing (balloon framing is confirmed when the walls are open): seal the holes while every wall and ceiling is open.")
    X = [.7, 4.85, 9.0]; n = 74; FS = 7.2
    y = 9.75; y = cx.h2(bg, X[0], y, "SEAL THESE (EACH TRADE SEALS ITS OWN HOLES)")
    for t in ["TOP AND BOTTOM PLATES of every exterior wall and every wall that rises to the attic: caulk or foam the plate to the framing and the drywall edge.",
              "BALLOON-FRAMED CAVITIES (the studs may run from the sill to the roof: confirm when open): block each bay at every floor line and at the top with solid wood or mineral wool and sealant. This also stops the chimney effect.",
              "RIM JOISTS at the basement top and the second-floor deck: D2. Every joist bay on an exterior wall.",
              "WINDOWS AND DOORS: low-expansion foam and backer rod round every rough opening, then flashing tape; D5.",
              "WIRES, PIPES, DUCTS and FLUES through plates, floors and the attic floor: foam or fire-rated caulk at each (E, P, M trades; the carpenters check them before drywall).",
              "BOXES on an exterior wall: airtight boxes, sealed to the drywall. No box back to back on the same stud bay.",
              "TUBS AND SHOWERS on an outside wall: an air barrier (rigid foam or board, sealed) behind them before they are set.",
              "THE OLD CHIMNEY OPENING: the floor frames, the roof, and the ceiling over it are sealed like any other part of the plane (S-202 D4).",
              "LIGHTS under the attic: only airtight, IC-rated fixtures sealed to the drywall (the electrical set's downlights); no vented cans.",
              "ATTIC HATCH or door: gasketed, insulated to R-49 with a dam to hold the fill."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS - .2, lh=.166, gap=.06, bullet="•")
    y = 9.75; y = cx.h2(bg, X[1], y, "DUCTS AND VENTILATION")
    for t in ["APT A: ducts run on the basement ceiling, inside the conditioned space: seal them with mastic anyway; no duct insulation or test is required for ducts wholly inside the envelope.",
              "APT B: the air handler is in the second-floor mech. closet (inside); its trunk, the south-room branches and the fan ducts run in the low attic, OUTSIDE the envelope. Seal every joint with mastic, wrap R-8, and the 2015 IECC (R403.3.3) asks the total leakage to be tested: 4 cfm or less per 100 sq ft. The R-49 blown insulation buries the ducts; bury them only as the mechanical engineer allows.",
              "NO COMBUSTION: all-electric (owner, 14 Dec 2026: heat pumps, electric water heaters, ranges and dryers; no gas), so tightening the shell starves nothing. The combination smoke / CO alarms stay (E set).",
              "FANS: ducted to outside, sealed at the housing and the cap, backdraft damper, insulated where they cross the attic (M sets). Dryers are ventless (no duct): each old dryer-vent hole in the west wall is closed, insulated, sheathed, siding patched and sealed (DM-001).",
              "FRESH AIR: a tight shell needs whole-dwelling ventilation (2015 IECC R403.6; IRC M1505). The M set's bath and kitchen fans are not yet a continuous-ventilation scheme: OPEN, the mechanical engineer sizes a continuous low-speed fan or an ERV per flat before the walls close.",
              "MOISTURE: zone 5 asks a Class I or II vapor retarder on the warm side (IRC R702.7): kraft-faced batts, or unfaced batts and a vapor-retarder primer on the drywall. No polyethylene sheet (or a smart membrane instead)."]:
        y = cx.para(bg, X[1], y, t, n - 2, fs=FS - .2, lh=.166, gap=.07, bullet="•")
    y = 9.75; y = cx.h2(bg, X[2], y, "TESTING")
    for t in ["BLOWER DOOR before drywall, with the walls and ceiling still open: finds the leaks while they can be fixed. The code number for a NEW building is 3 ACH50; an old frame house under alteration is not required to test, so the goal here is 5 ACH50 or better (the owner and the city decide).",
              "BLOWER DOOR AGAIN after drywall: the number that goes in the file.",
              "DUCT LEAKAGE test, Apt B (R403.3.3), after the ducts are sealed and before they are buried.",
              "THERMAL IMAGE on a cold day: shows missed bays."]:
        y = cx.para(bg, X[2], y, t, n - 6, fs=FS - .2, lh=.166, gap=.07, bullet="•")
    y -= .08; y = cx.h2(bg, X[2], y, "ORDER OF WORK")
    steps = ["Roof, rafters and attic ventilation fixed. Pest treatment done. Moisture checked.",
             "Rough-in: framing, plumbing, wiring, ducts, fans (no gas: all-electric). Rough-in inspections.",
             "Air sealing of every hole listed here; blocking; boxes; window and door openings.",
             "Rim-joist foam board, sealed; batts in the exterior walls; basement foam board and walls; baffles and R-30 batts in the north roof bays; blow the attic last (D1 to D5).",
             "Blower-door test (open walls), duct test (Apt B), insulation inspection by the city.",
             "Drywall. Second blower-door test."]
    for i, t in enumerate(steps): y = cx.para(bg, X[2], y, f"{i + 1}.  " + t, n - 10, fs=FS - .2, lh=.166, gap=.06)
    cx.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------------------------- I-201 details
def _t(bg, x, y, s, fs=4.5, ha="left", col=INK, **k):
    bg.text(x, y, s, fontsize=fs, color=col, ha=ha, va="center", **k)


def _r(bg, x, y, w, h, fc, ec=INK, lw=.5, **k):
    bg.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, **k))


def d1(bg, x, y):                                                 # plan section through an exterior wall; outside at the top
    top = y + 3.3; s = .24; W = 2.55                              # 1 real inch = .24 sheet inch
    sid, sh, foam, dw, sw_ = .5 * s, .75 * s, 2.0 * s, .5 * s, 1.5 * s
    _r(bg, x, top - sid, W, sid, "#d8c8a8"); _r(bg, x, top - sid - sh, W, sh, "#cfa86a")
    yf = top - sid - sh; dep = 3.5 * s
    for xx in (0, W - sw_): _r(bg, x + xx, yf - dep, sw_, dep, "#efe3c8")
    _r(bg, x + sw_, yf - dep, W - 2 * sw_, dep, WOOL, hatch="||", ec="#c47c8c", lw=.3)                 # the batt fills the bay
    _r(bg, x, yf - dep - dw, W, dw, "#f2f2f2")
    xl = x + W + .1; ys = [top - sid / 2, top - sid - sh / 2, yf - dep / 2, yf - dep - dw / 2]
    for yy, tt in zip(ys, ["siding (stays)", "old sheathing", "R-15 batt (R-21 in 2x6)", "1/2 in. drywall"]): _t(bg, xl, yy, tt, fs=4.2)
    _t(bg, x + .1, top + .12, "OUTSIDE", fs=4.2, col=GREY); _t(bg, x + .1, yf - dep - dw - .12, "INSIDE (stud 3-1/2 in.; 5-1/2 in. in the new wall)", fs=4.2, col=GREY)
    _t(bg, x, y + .1, "Seal the plates, the sheathing's gaps and every hole first (caulk, can foam). Batts fill the\nbay full depth, split round wires, cut round boxes, no gaps or folds. 2x4: R-15; 2x6: R-21.\nKraft facing (or vapor-retarder primer) on the warm side; the drywall, sealed at its edges,\nis the air barrier. No spray foam.", fs=4.4)


def d2(bg, x, y):                                                 # section through a rim joist at the top of a foundation wall
    _r(bg, x + .2, y + 1.3, .62, 1.0, "#d9b99b", hatch="////", ec="#8a6d4b", lw=.4)
    _r(bg, x + .2, y + 2.3, .62, .07, "#efe3c8"); _r(bg, x + .2, y + 2.37, .12, .78, "#efe3c8")          # sill plate, rim joist
    _r(bg, x + .32, y + 2.5, 2.4, .62, "#efe3c8"); _r(bg, x + .2, y + 3.15, 2.52, .08, "#cfa86a")       # joist, subfloor
    _r(bg, x + .2, y + 3.23, .62, .06, "#efe3c8"); _r(bg, x + .2, y + 3.29, .12, .2, "#efe3c8")
    _r(bg, x + .32, y + 2.44, .34, .68, FOAM)
    _t(bg, x + 2.85, y + 1.8, "brick foundation", fs=4.2); bg.plot([x + .85, x + 2.8], [y + 1.8, y + 1.8], color=GREY, lw=.4)
    _t(bg, x + 2.85, y + 2.75, "joist", fs=4.2); _t(bg, x + 1.0, y + 2.28, "sealant under the sill", fs=4.0, col=BRN); bg.plot([x + .55, x + .45], [y + 2.28, y + 2.33], color=BRN, lw=.4)
    _t(bg, x + 1.1, y + 2.0, "rigid foam board, cut to fit and sealed, in EVERY joist bay", fs=4.2, col=BRN)
    bg.plot([x + .5, x + .5], [y + 1.95, y + 2.4], color=BRN, lw=.4)
    _t(bg, x, y + .15, "The rim joist is the leakiest part of an old house: the bays at the exterior walls get 2 in. rigid\nfoam board cut to fit, its edges sealed with can foam to the sill below, the rim and the subfloor\nabove (cut-and-seal), on both the basement top and the second-floor deck. Done after the\nwiring and plumbing are through it. Open basement ceiling: cover it (R316.4).", fs=4.4)


def d3(bg, x, y):                                                 # plan section through a basement brick wall; the earth is at the top
    top = y + 3.3; s = .17; W = 2.55
    _r(bg, x, top - 8 * s, W, 8 * s, "#d9b99b", hatch="////", ec="#8a6d4b", lw=.4)
    yf = top - 8 * s
    _r(bg, x, yf - 2 * s, W, 2 * s, EPS)
    yw = yf - 2 * s - .5 * s; dep = 3.5 * s; sw_ = 1.5 * s
    for xx in (0, W - sw_): _r(bg, x + xx, yw - dep, sw_, dep, "#efe3c8")
    _r(bg, x + sw_, yw - dep, W - 2 * sw_, dep, WOOL, hatch="||", ec="#c47c8c", lw=.3)
    _r(bg, x, yw - dep - .5 * s, W, .5 * s, "#f2f2f2")
    xl = x + W + .1
    for yy, tt in ((top - 4 * s, "old brick wall"), (yf - s, "2 in. XPS"), (yw - dep / 2, "mineral wool"), (yw - dep - .25 * s, "drywall")): _t(bg, xl, yy, tt, fs=4.2)
    _t(bg, x + .1, top + .12, "EARTH / OUTSIDE", fs=4.2, col=GREY)
    _t(bg, x, y + .1, "Water first: repair the masonry, fix the seepage, then foam (glued, taped, tight to the brick)\nand a 2x4 wall 1/2 in. off the foam, mineral wool. No poly, no paper-faced board. The foam\nhas to be covered by drywall. Slab: dimple mat and a vapor layer under the finish floor.\nThe wall's base sits on a sill gasket, 1 in. above the slab.", fs=4.4)


def d4(bg, x, y):                                                 # section at the eave, the attic floor and the roof
    _r(bg, x + .3, y + 1.2, .16, 1.0, "#efe3c8"); _r(bg, x + .3, y + 2.2, .5, .16, "#efe3c8")                # stud, top plate
    _r(bg, x + .3, y + 2.36, 2.2, .34, "#efe3c8")                                                           # ceiling joist
    bg.add_patch(MPoly([(x + .3, y + 2.7), (x + 2.4, y + 3.435), (x + 2.4, y + 3.655), (x + .3, y + 2.92)], closed=True, fc="#e6d4a8", ec=INK, lw=.5, zorder=3))
    bg.add_patch(MPoly([(x + .55, y + 2.7), (x + 2.4, y + 2.7), (x + 2.4, y + 3.12), (x + 1.6, y + 3.12), (x + 1.0, y + 2.92), (x + .55, y + 2.78)], closed=True, fc=ATT, ec="#c4ae6a", lw=.4, hatch="....", zorder=2))
    bg.plot([x + .5, x + 1.0], [y + 2.74, y + 2.92], color=BLUE, lw=1.3, zorder=4)
    _t(bg, x + 1.2, y + 2.53, "ceiling joist", fs=4.2); _t(bg, x + 1.65, y + 2.9, "blown R-49", fs=4.2, col=BRN)
    _t(bg, x + .6, y + 1.95, "air-seal first: plate to ceiling, every hole", fs=4.2, col=BRN)
    _t(bg, x + 1.0, y + 2.15, "at least R-38 over the plate", fs=4.2, col=BRN)
    _t(bg, x + .6, y + 1.7, "blue line: baffle, keeps the soffit air path open", fs=4.2, col=BLUE)
    _t(bg, x + .6, y + 1.45, "rafter and roof deck above (the roofer repairs first)", fs=4.2, col=GREY)
    _t(bg, x, y + .15, "Seal the ceiling plane, then blow the fill; it tapers to at least R-38 over the exterior top plate,\nheld back from the soffit by a baffle that keeps the roof ventilation path open. Depth rulers\nin the attic. Wires and boxes are sealed before the fill; keep it 3 in. off any flue (none stay\nonce the old chimney comes out).", fs=4.4)


def d5(bg, x, y):                                                 # plan section through a window jamb: both sides
    top = y + 3.2; dep = .6
    for xx in (.2, 2.55): _r(bg, x + xx, top - dep, .26, dep, "#efe3c8")
    _r(bg, x + .6, top - dep + .05, 1.85, .4, "#cfe3f7", ec=BLUE, lw=.8)
    for xx in (.46, 2.4): _r(bg, x + xx, top - dep + .02, .14 if xx < 1 else .15, dep - .1, FOAM)
    for xx in (.38, 2.35): _r(bg, x + xx, top - .03, .06, .06, "#8a8a8a")
    _t(bg, x + 3.0, top - .1, "flashing tape", fs=4.0, col=GREY); _t(bg, x + 3.0, top - .3, "backer rod + sealant", fs=4.0, col=GREY)
    _t(bg, x + 1.0, top - dep - .15, "window (stays)", fs=4.4, col=BLUE); _t(bg, x + .05, top - dep - .4, "low-expansion foam in the gap each side", fs=4.4, col=BRN)
    _t(bg, x + 2.95, top - dep - .12, "stud", fs=4.2)
    _t(bg, x, y + .15, "With the old casing off, the gap between the window frame and the rough opening is the biggest\nleak in the wall. Fill it with low-expansion foam (the 'window and door' kind, it does not bow\nthe frame), backer rod and sealant on the outside edge, flashing tape lapped over the old\nflashing. Same at all three entrance doors. Fiberglass stuffed in the gap is NOT sealing.", fs=4.4)


def d6(bg, x, y):                                                 # penetrations at the attic floor
    _r(bg, x + .1, y + 2.6, 2.9, .1, "#f2f2f2")                                                              # drywall
    _r(bg, x + .1, y + 2.7, .17, .55, "#efe3c8"); _r(bg, x + 1.3, y + 2.7, .17, .55, "#efe3c8"); _r(bg, x + 2.5, y + 2.7, .17, .55, "#efe3c8")
    _r(bg, x + .3, y + 3.25, 2.5, .3, ATT, hatch="....", ec="#c4ae6a", lw=.3)
    _r(bg, x + .45, y + 2.5, .55, .1, "white", ec=INK, lw=.7); _t(bg, x + .72, y + 2.34, "sealed LED disk", ha="center", fs=3.9, col=BRN)
    bg.plot([x + 1.9, x + 1.9], [y + 2.6, y + 3.6], color=BLUE, lw=2.0); _r(bg, x + 1.82, y + 2.7, .16, .1, FOAM, ec=BRN, lw=.4)
    _t(bg, x + 2.0, y + 3.7, "duct / pipe / wire:\nfoam round the hole", fs=4.0, col=BRN, linespacing=1.1)
    _r(bg, x + 2.25, y + 2.7, .5, .55, "#efe3c8", hatch="//", ec=INK, lw=.4)
    _t(bg, x + 2.5, y + 2.42, "hatch: gasket + dam", fs=3.8, col=BRN, ha="center")
    _t(bg, x + 1.5, y + 2.15, "drywall, taped: part of the air barrier", fs=4.2, ha="center")
    _t(bg, x, y + .15, "Every hole through the ceiling is sealed on the attic side before the fill: wires and pipes with foam,\nducts with mastic and foam, boxes in a sealed housing. Only airtight, IC-rated disk lights go\nunder the attic. A fan duct leaves its housing with a sealed collar, a damper, and insulation\nup to its cap. A hatch has weatherstrip, and a dam of wood to keep the fill from sliding in.", fs=4.4)


def detail_sheet(pdf):
    number = "I-201"
    notes = [("Read with", ["I-001 (assemblies), I-002 (air sealing, testing)."]), ("This sheet", ["Typical details. Diagrams, not shop drawings:", "the contractor follows them, the city inspects."])]
    fig, bg = cx.sheet(number, "Insulation and air sealing details", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Insulation and air sealing details", "Six typical conditions. Drawn thicker than true scale where a layer is thin.")
    for i, (title, fn) in enumerate([("D1  EXTERIOR WALL (W1, W2)", d1), ("D2  RIM JOIST (RJ)", d2), ("D3  BASEMENT BRICK WALL (W3)", d3),
                                      ("D4  ATTIC FLOOR AT THE EAVE (C1)", d4), ("D5  WINDOW AND DOOR OPENING", d5), ("D6  HOLES THROUGH THE CEILING", d6)]):
        col, row = i % 3, i // 3
        x0 = .8 + col * 4.15; y0 = 9.6 - row * 4.45
        bg.add_patch(Rectangle((x0 - .1, y0 - 4.05), 3.95, 4.15, fill=False, ec="#c9ced4", lw=.6))
        bg.text(x0 + .05, y0 - .08, title, fontsize=6.4, fontweight="bold", color=INK, va="center")
        fn(bg, x0 + .15, y0 - 3.95)
    cx.save(fig, number, pdf)


SHEETS = [("I-001", notes_sheet), ("I-002", air_sheet)] + [(NUM[fl], (lambda pdf, fl=fl: plan_sheet(pdf, fl))) for fl in ("B", "1", "2")] + [("I-201", detail_sheet)]


def main():
    setup()
    cx.run(SHEETS, os.path.join(d.HERE, "drawings", "441-Baird_Insulation_Draft.pdf"), "I")


if __name__ == "__main__":
    main()
