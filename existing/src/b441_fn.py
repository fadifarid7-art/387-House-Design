"""441 Baird St interior finishes draft (F sheets): what is on the floors, walls and ceilings of every room, and numbered samples to choose from.

F-001  finish codes, rules for every trade, rough quantities     F-002  finish schedule, room by room (all three levels)
F-101  basement   F-102  first floor   F-103  second floor (finish plans)     F-201  samples: numbered pictures, the owner picks

Rooms come from the approved layout (b441_draft.py: d.flat / d.basement). Nothing here changes a wall: the finishes follow the layout.
Run: python3 src/b441_fn.py  ->  drawings/441-Baird_Finishes_Draft.pdf and drawings/png/F-*.png"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["hatch.linewidth"] = .3
from matplotlib.patches import Circle, Polygon as MPoly, Rectangle  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_cg as cg  # noqa: E402
import b441_cx as cx  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_m as m  # noqa: E402
from b441_cx import AMB, BLUE, BRN, GRN, RED, LVL, SUB  # noqa: E402
from common import GREY, INK  # noqa: E402

ISSUE = "FINISHES DRAFT · REV 19 DEC 2026"
NUM = {"B": "F-101", "1": "F-102", "2": "F-103"}
SAY = {"B": "BASEMENT", "1": "FIRST FLOOR", "2": "SECOND FLOOR"}
SHELL_KEY = {"B": "B", "1": "1", "2": "2"}
H_BASE_ROOM = 7.6                                             # the basement ceiling: 7'-7" (M sets)
H_ROOM = 8.0                                                   # ASSUMED wall height for quantities (the M sets use 8'-0" up, 7'-7" in the basement)
LVP, SLAB = "#e6cfa6", "#dedcd6"
FLOOR_RULE = ("Continuous floor, no transitions; follow the maker's max run / expansion gap rules, undercut door casings, quarter round or base covers the gap.")


def setup():
    cx.setup("INTERIOR FINISHES · DRAFT", ISSUE, "Finishes are the owner's choice: pick from F-201. The\nschedule gives the build; the pictures give the look.")


# ---------------------------------------------------------------------------------------------------------------- what goes where
CODES = [
    ("FL-1", "Floor", "ONE FLOOR EVERYWHERE (owner, 15 Dec 2026): waterproof rigid-core vinyl plank (LVP), NuCore Cedar Point, attached pad, floated, in every room of both flats and the "
                      "basement: living areas, bedrooms, halls, closets, kitchens, BATHS, the laundry and the mechanical closets. No tile, no membrane, no underlayment plywood. " + FLOOR_RULE +
                      " In the basement it floats over a dimple-mat subfloor panel (D-101). Toilets set on the finished LVP (closet flange height to suit); the LVP stops at the tub's apron with the maker's gap, sealed. Sample A."),
    ("FL-3", "Floor", "Slab sealed with epoxy, no covering: the basement storage room only (floor drain, dehumidifier; D-101 moisture notes). OPEN: the owner to confirm, or FL-1 here too."),
    ("WL-1", "Walls", "1/2 in. drywall, smooth (level 4) finish, one coat primer and two of washable eggshell latex. Kitchens: NO backsplash tile; the walls behind the counters and the range are this "
                      "drywall in washable satin (a 4 in. factory backsplash on the counter is fine). Sample C."),
    ("WL-2", "Walls", "Moisture-resistant board (paperless fiberglass-faced in the basement), same paint in satin. Baths (every wall but the tub's three), the mechanical closets, every basement wall."),
    ("WL-3", "Walls", "Tub walls: a 3-piece DIRECT-TO-STUD tub wall surround kit (e.g. Sterling STORE+ 60 x 30 in., 59-1/4 in. tall, composite, white) over the 60 x 30 in. alcove tub "
                      "(American Standard Princeton, tile flange). No tile and no cement board: studs and blocking as the kit's instructions say. Its top is 73-1/4 in. over the floor "
                      "(the Princeton's rim 14 in. + 59-1/4 in.), over the 72 in. IRC R307.2 asks. Sample B."),
    ("CL-1", "Ceiling", "1/2 in. drywall on the joists (the M and E sets draw 5/8 in. Type X under Apt B; fire separation is not being changed (owner), so Type X is optional until those sets are reconciled), flat white. The old ceiling heights stay."),
    ("CL-2", "Ceiling", "Moisture-resistant board, mold-resistant flat paint: the first- and second-floor baths and the mechanical closets. The baths' dropped ceilings are on the M sheets."),
    ("CL-3", "Ceiling", "Basement: OPEN, no drywall (owner, 6 Dec 2026; the joists are exposed, seen on site 11 Dec 2026). The first floor's joists, the subfloor's underside and the ducts, pipes and cables hung under and between them stay in view: cleaned and sprayed one flat white after the rough-in inspections; lights and alarms are surface fixtures on 2x blocking. IRC R302.13 exception 4: no gypsum membrane under 2x10 (or deeper) sawn joists: measure them, and confirm with the city."),
    ("TR-1", "Trim", "Painted wood or MDF: 3-1/4 in. base, 2-1/4 in. casing, window stool and apron. The old trim is lead-painted and stays out (DM-001)."),
    ("DR-1", "Doors", "Interior doors: solid-core (1-3/8 in.) on the bedrooms and baths for sound (owner, D-102), primed flat or shaker panel, lever hardware; bifolds at the wardrobes and closets as the layout draws them. The entrance doors and windows stay. Samples F, G."),
]
RULES = [
    "ORDER: rough-ins and inspections, insulation (I sheets) and its inspection, the tubs set and their wall kits fastened to the studs, THEN drywall; floors last. Paint after the drywall is sanded; LVP after paint, trim after LVP, so nothing is scuffed.",
    "BLOCKING: solid wood in every wall behind a grab bar, wall cabinet, shelf, TV, handrail and closet pole, put in before the drywall closes. The electrician and plumber locate the boxes; the carpenter locates the blocking and writes it on the wall.",
    "TUB WALLS: the surround kit (WL-3) goes straight onto the studs and laps OVER the tub's flange, so water sheds into the tub; no cement board, no tile anywhere in the baths; the drywall meets the kit's edge as its instructions say. The shower head comes with the tub / shower valve trim kit.",
    "MOISTURE: nothing goes over a wet floor or wall. The slab is moisture-tested before the basement floor goes down (D-101); the LVP is a floating floor so it can come up if water ever gets in.",
    "ONE FLOOR: FL-1 runs through every room, baths, laundry and mech. closets included. " + FLOOR_RULE + " Subfloor: where the gut finds a patched, sagging or squeaking one, fix it first (S-001) and flatten it to the LVP maker's tolerance; no underlayment plywood.",
    "PAINT: lead-safe work practices apply to every old surface left (RRP); new drywall and trim only need primer and paint. Low-VOC paint in every room.",
    "NOTHING IN THIS SET MOVES A WALL, DOOR OR WINDOW: the finishes follow the approved layout (D-101 to D-103). The kitchens' cabinets and counters follow the layout's fixtures; the plumbing and electrical sets give the rough-in positions.",
]


def room_fin(fl, name):
    """Finish codes of one room of the layout: (floor, base, walls, ceiling, notes)."""
    n = name.replace("\n", " ").lower()
    if "bath" in n: return ("FL-1", "TR-1", "WL-2 + WL-3 at the tub", "CL-3" if fl == "B" else "CL-2", "tub wall kit WL-3 (no tile); the other walls WL-2; LVP to the tub apron, toilet on the LVP; solid-core door (DR-1)")
    if "mech" in n: return ("FL-1", "TR-1", "WL-2", "CL-2", "air handler and water heater closet: the pan sits on the LVP; the pan's drain line goes to the stack (P sets)")
    if "storage" in n: return ("FL-3", "none (painted slab edge)", "WL-2", "CL-1" if fl != "B" else "CL-3", "dehumidifier room: a floor drain, a louvered door (louvres stay)")
    if "kitchen" in n and fl != "B": return ("FL-1", "TR-1", "WL-1", "CL-1", "cabinets and counters on the layout's fixtures; no backsplash tile: WL-1 in satin behind the counters; the 24 in. washer and dryer sit under the south counter")
    if "living / kitchen" in n: return ("FL-1", "TR-1", "WL-2", "CL-3" if fl == "B" else "CL-1", "basement living with its kitchen: floating LVP over the dimple panel; no backsplash tile (satin paint); the laundry is here: ONE 24 in. ventless washer / dryer combo under the counter's east end, its washer box recessed in the wall (P set)")
    if "closet" in n or "wardrobe" in n: return ("FL-1", "TR-1", "WL-1", "CL-1", "shelf and rod on blocking; bifold doors (layout)")
    if "hall" in n: return ("FL-1", "TR-1", "WL-1", "CL-1", "")
    if "bed" in n: return ("FL-1", "TR-1", "WL-1" if fl != "B" else "WL-2", "CL-1" if fl != "B" else "CL-3", "solid-core door (DR-1)" + ("; wardrobe bifolds as the layout draws them" if fl != "B" else ""))
    return ("FL-1", "TR-1", "WL-1" if fl != "B" else "WL-2", "CL-1" if fl != "B" else "CL-3", "")


def rooms_of(fl):
    out = []
    for r in (d.basement()["rooms"] if fl == "B" else d.flat(fl)["rooms"]):
        name, (x0, y0, x1, y1) = r[0], r[1]
        sz = (r[3] or {}).get("size", "") if len(r) > 3 else ""
        stated = None
        if " sf" in sz:
            try: stated = float(sz.split(" sf")[0].split()[-1].replace("·", ""))
            except ValueError: stated = None
        area = sum((q[2] - q[0]) * (q[3] - q[1]) for q in d.room_rects(r))                 # an L-shaped room (the basement bedroom): both legs
        out.append(dict(name=name.replace("\n", " "), raw=name, box=(x0, y0, x1, y1), area=area, sf=stated, fin=room_fin(fl, name)))
    return out


def fin_floor(code):
    return {"FL-1": LVP, "FL-3": SLAB}[code]


def qty():
    """Areas from the shell and the layout: the whole inside is plank unless a room says slab (the L-shaped rooms are bigger than their boxes)."""
    out = {}
    for fl in ("B", "1", "2"):
        rs = rooms_of(fl); inner = Polygon(d.SHELL[SHELL_KEY[fl]]).buffer(-d.T, join_style=2)
        walls = unary_union(list(cg.layout_walls(fl))).intersection(inner)
        net = inner.area - walls.area
        fa = {"FL-3": 0.0}
        for r in rs:
            if r["fin"][0] in fa: fa[r["fin"][0]] += r["area"]
        fa["FL-1"] = net - fa["FL-3"]
        parts = cg.layout_walls(fl)[len(d.SHELL[SHELL_KEY[fl]]):]                      # the partitions only: the shell's own sides come first
        wall_len = inner.length + 2 * sum(max(b.bounds[2] - b.bounds[0], b.bounds[3] - b.bounds[1]) for b in parts)   # exterior walls: ONE finished face; partitions: both
        wins = d.basement()["windows"] if fl == "B" else d.flat(fl)["windows"]
        hh = H_BASE_ROOM if fl == "B" else H_ROOM
        wall = wall_len * hh - sum(w[4] - w[3] for w in wins) * 4.0
        out[fl] = dict(floor=fa, ceil=net, wall=wall, wall_len=wall_len, rooms=len(rs))
    return out


# ---------------------------------------------------------------------------------------------------------------- plan sheets
def draw_fx(ax, fl):
    fx = d.basement()["fx"] if fl == "B" else d.flat(fl)["fx"]
    for f in fx:
        try:
            x0, y0, x1, y1 = [float(v) for v in f[1:5]]
        except (TypeError, ValueError):
            continue
        if f[0] == "panel" or abs(x1 - x0) < .2 or abs(y1 - y0) < .2: continue
        ax.add_patch(Rectangle((min(x0, x1), min(y0, y1)), abs(x1 - x0), abs(y1 - y0), fill=False, ec="#8d939b", lw=.4, zorder=5))
        if f[0] == "tub": ax.add_patch(Rectangle((min(x0, x1), min(y0, y1)), abs(x1 - x0), abs(y1 - y0), fc="none", ec=BLUE, lw=.7, hatch="xx", zorder=5.1))


def tubs_of(fl):
    fx = d.basement()["fx"] if fl == "B" else d.flat(fl)["fx"]
    return [tuple(float(v) for v in f[1:5]) for f in fx if f[0] == "tub"]


def label(ax, r, tubs=()):
    x0, y0, x1, y1 = r["box"]; w, h = x1 - x0, y1 - y0
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    nm = r["name"]
    if "mech" in nm.lower(): nm = "Mech. closet"
    if nm == "Living / dining": nm = "Living / dining"
    if min(w, h) < 3.2:
        rot = 90 if h > w * 1.6 else 0
        ax.text(cxm, cym, nm, fontsize=3.6, ha="center", va="center", rotation=rot, zorder=8, color=INK, bbox=dict(fc="white", ec="none", pad=.5, alpha=.85)); return
    f, b, wl, c = r["fin"][0], r["fin"][1], r["fin"][2], r["fin"][3]
    tw, th = .105 * max(len(nm), len(f"{f} · {wl} · {c}")) + .3, .85                 # the label's rough extent in feet
    def hits(px, py): return any(min(tx0, tx1) < px + tw / 2 and max(tx0, tx1) > px - tw / 2 and min(ty0, ty1) < py + th / 2 and max(ty0, ty1) > py - th / 2 for tx0, ty0, tx1, ty1 in tubs)
    if hits(cxm, cym):                                                                   # slide it off the tub, inside the room
        best = None
        for dx in [i * .4 for i in range(-12, 13)]:
            for dy in [i * .4 for i in range(-12, 13)]:
                px, py = cxm + dx, cym + dy
                if px - tw / 2 < x0 or px + tw / 2 > x1 or py - th / 2 < y0 or py + th / 2 > y1 or hits(px, py): continue
                if best is None or dx * dx + dy * dy < best[0]: best = (dx * dx + dy * dy, px, py)
        if best: cxm, cym = best[1], best[2]
    ax.text(cxm, cym, f"{nm}\n{f} · {wl} · {c}", fontsize=4.0, ha="center", va="center", zorder=8, color=INK, linespacing=1.35, bbox=dict(fc="white", ec="none", pad=.7, alpha=.88))


def plan_sheet(pdf, fl):
    number = NUM[fl]
    notes = [("Read with", ["F-001 (codes, rules), F-002 (room schedule), F-201 (samples);", "D-10x layout (walls, doors, fixtures)."]),
             ("This sheet", [f"{SAY[fl].title()}: the floor finish of every room (colour)", "and its three codes. Nothing here moves a wall."])]
    fig, bg = cx.sheet(number, f"{LVL[fl]}: finish plan", SUB[fl], notes)
    cx.head(bg, f"{LVL[fl]}: finish plan", "Floor finish by colour; each room's tag reads FLOOR · WALLS · CEILING. Codes and builds on F-001, room by room on F-002. True north is down the sheet.")
    ax = cx.plan_axes(fig, fl)
    if fl == "B":
        from b441_dm import solid_ground
        solid_ground(ax)
    sp = Polygon(d.SHELL[SHELL_KEY[fl]]); inner = sp.buffer(-d.T, join_style=2)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=.5))
    cx.fill(ax, sp.difference(inner), fc="#a9aeb5", ec=INK, lw=.6, zorder=4)
    rs = rooms_of(fl)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc=LVP, ec="#c9b48f", lw=0, hatch="--", zorder=1))     # the whole inside is plank unless a room says otherwise
    for r in rs:
        x0, y0, x1, y1 = r["box"]; code = r["fin"][0]
        if code == "FL-1": continue
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fin_floor(code), ec="#aaa", lw=0, hatch="..", zorder=1.2))
    for bx in cg.layout_walls(fl):
        b_ = bx.bounds; ax.add_patch(Rectangle(b_[:2], b_[2] - b_[0], b_[3] - b_[1], fc="#7a8088", ec="none", zorder=4))
    for _k, axis, w, a0, a1 in (d.basement()["windows"] if fl == "B" else d.flat(fl)["windows"]):
        r_ = (a0, w - d.T / 2, a1 - a0, d.T) if axis == "h" else (w - d.T / 2, a0, d.T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=BLUE, lw=.5, zorder=4.8))
    draw_fx(ax, fl)
    tb = tubs_of(fl)
    for r in rs: label(ax, r, tb)
    m.north_arrow(ax, 31.6, 27.0 if fl == "B" else 26.0); m.scale_bar(bg, 1.3, .62)
    x = 9.75
    y = cx.legend(bg, x, 9.95, [(dict(fc=LVP, ec="#c9b48f", hatch="--", lw=.4), "FL-1 plank (LVP), one floor"),
                                (dict(fc=SLAB, ec="#aaa", hatch="..", lw=.4), "FL-3 sealed slab"), (dict(fc="none", ec=BLUE, hatch="xx", lw=.6), "Tub: wall surround kit (WL-3)"),
                                (dict(fc="#7a8088", ec="#7a8088"), "Wall (layout)"), (dict(fc="#cfe3f7", ec=BLUE), "Window (stays)")])
    y -= .08
    q = qty()[fl]; fa = q["floor"]
    rows = [("Floor FL-1 (plank)", f"{fa.get('FL-1', 0):.0f} sf"), ("Floor FL-3 (slab, epoxy)", f"{fa.get('FL-3', 0):.0f} sf"),
            ("Ceilings, drywall" if fl != "B" else "Ceiling, open joists sprayed (CL-3)", f"{q['ceil']:.0f} sf"), ("Walls: inside face of exterior walls, both faces of partitions (8 ft; basement 7 ft 7 in.; before door openings)", f"{q['wall']:.0f} sf")]
    y = cx.h2(bg, x, y, "ROUGH QUANTITIES (± 10 %)", fs=6.0)
    y = cx.table(bg, x, y, ["Item", "Quantity"], rows, [2.65, .9], [42, 12], fs=4.8)
    y -= .1
    y = cx.h2(bg, x, y, "ON THIS LEVEL", fs=6.0)
    for t in {"B": ["Floor last: one LVP floor floats over the dimple-mat panel, bath and kitchen included, no transitions; the storage slab is sealed, not covered (open: F-001).",
                    "Walls: moisture-resistant, paperless board over the W3 wall (I-101): no paper face on a basement wall.",
                    "Ceiling: open joists (CL-3, owner): the ducts, pipes and cables hang under and between them, all sprayed flat white with the joists."],
              "1": ["Kitchen: no backsplash tile, washable satin paint behind the counters; counters and cabinets as the layout. One LVP floor runs through every room, baths included, with no transitions.",
                    "Baths: LVP floor, a direct-to-stud surround kit on the tub walls (WL-3), no tile; the dropped ceiling is on the M sheets.",
                    "The closed-in recess (west wall): drywall, trim and floor like the room beside it."],
              "2": ["Same finishes as the first floor; same rules.",
                    "Apt B's soffit along the hall and the bath 1 lowered ceiling (M sheets) are finished like a ceiling: drywall, flat paint.",
                    "The stairs to the attic, if kept, get the hall's finishes."]}[fl]:
        y = cx.para(bg, x, y, t, 62, fs=4.8, lh=.112, bullet="•", gap=.03)
    cx.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------------------------- F-001, F-002
def notes_sheet(pdf):
    number = "F-001"
    notes = [("Read with", ["F-002 room schedule; F-10x plans; F-201 samples;", "I sheets (insulation first); D-10x layout."]),
             ("Scope", ["Interior gut: every finish is new. Layout walls,", "doors and fixtures are as D-101 to D-103; this set", "only says what covers them."])]
    fig, bg = cx.sheet(number, "Finishes: codes, rules, quantities", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Interior finishes: codes, rules for every trade, rough quantities",
            f"{ {9: 'Nine', 10: 'Ten', 11: 'Eleven', 12: 'Twelve'}[len(CODES)] } codes cover every room of both flats and the basement; the colour, tone and style are the owner's pick from F-201.")
    X = [.7, 6.3, 9.8]; FS = 5.6
    y = 9.75; y = cx.h2(bg, X[0], y, "FINISH CODES")
    for code, kind, t in CODES:
        bg.text(X[0], y, f"{code}  {kind}", fontsize=FS + .4, fontweight="bold", color=INK, va="center"); y -= .16
        y = cx.para(bg, X[0], y, t, 104, fs=FS, lh=.128, gap=.1)
    y = 9.75; y = cx.h2(bg, X[1], y, "RULES FOR EVERY TRADE")
    for t in RULES: y = cx.para(bg, X[1], y, t, 56, fs=FS, lh=.128, gap=.09, bullet="•")
    y = 9.75; y = cx.h2(bg, X[2], y, "ROUGH QUANTITIES")
    qq = qty(); rows = []
    for fl in ("B", "1", "2"):
        q = qq[fl]; fa = q["floor"]
        rows.append((LVL[fl], f"{fa.get('FL-1', 0):.0f}", f"{fa.get('FL-3', 0):.0f}", f"{q['ceil']:.0f}", f"{q['wall']:.0f}"))
    tot = ["Total"] + [f"{sum(float(r[i]) for r in rows):.0f}" for i in range(1, 5)]
    rows.append(tuple(tot))
    y = cx.table(bg, X[2], y, ["Level", "Plank sf", "Slab sf", "Ceiling sf", "Wall sf"], rows, [.8, .6, .75, .6, .55], [11, 8, 9, 8, 8], fs=4.8)
    y -= .08
    y = cx.para(bg, X[2], y, "From the shells, the layout's walls and 8 ft walls, ± 10 %. Order 10 % extra plank for cuts and the day something breaks. Cabinets, counters, doors and hardware are counted on the layout sheets.", 42, fs=5.0, lh=.118)
    y -= .08; y = cx.h2(bg, X[2], y, "OPEN")
    for t in ["The owner picks the samples (F-201): nothing is ordered before.",
              "Whether the ceilings stay 5/8 in. Type X where the M, P, E and layout sets draw a 1-hr floor: fire separation is not being changed (owner), so those sets and this one need one decision.",
              "Basement storage: drawn as sealed slab (FL-3; floor drain FD-B, DH-1). 'One floor everywhere' may mean LVP there too: the owner to confirm (a floating floor over a floor drain needs a cut-out and its grate)."]:
        y = cx.para(bg, X[2], y, t, 42, fs=5.0, lh=.118, bullet="•", gap=.05)
    cx.save(fig, number, pdf)


def schedule_sheet(pdf):
    number = "F-002"
    notes = [("Read with", ["F-001 (what each code is), F-10x (where), F-201 (samples)."]),
             ("This sheet", ["Every room of every level: floor, base, walls, ceiling,", "and any note. First floor and second floor are alike."])]
    fig, bg = cx.sheet(number, "Finish schedule, room by room", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Finish schedule, room by room", "Floor · base · walls · ceiling for every room, from the approved layout. Areas are the layout's where it states one, else the room's box (~, high for an L-shaped room).")
    rows = []
    for fl in ("B", "1", "2"):
        for r in rooms_of(fl):
            f, b, wl, c, nt = r["fin"]
            rows.append((LVL[fl], r["name"], f"{r['sf']:.0f}" if r["sf"] else f"~{r['area']:.0f}", f, b, wl, c, nt))
    y = cx.table(bg, .7, 9.75, ["Level", "Room", "sf", "Floor", "Base", "Walls", "Ceiling", "Notes"], rows,
                 [.85, 1.9, .4, .5, 1.2, 1.7, .6, 5.3], [13, 28, 5, 7, 18, 26, 8, 80], fs=5.0, lh=.112, pad=.04)
    cx.para(bg, .7, y - .1, "Room areas are the layout's labelled sizes. The living / dining L overlaps the kitchen box by about 11 to 12 sf, so the first-floor and second-floor rows each add to about 806 sf against 794 and 795 sf of floor and ceiling (F-102, F-103). Ceiling heights: 8 ft in the flats, 7 ft 7 in. in the basement (M sets).", 150, fs=4.8, lh=.112, col=GREY)
    cx.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------------------------- F-201 samples
def _dot(bg, x, y, t, col=RED):
    bg.add_patch(Circle((x, y), .1, fc="white", ec=col, lw=.9, zorder=5))
    bg.text(x, y, t, fontsize=4.8, color=col, fontweight="bold", ha="center", va="center", zorder=6)


def _cap(bg, x, y, t, w=1.25):
    bg.text(x + w / 2, y - .13, t, fontsize=4.8, color=INK, ha="center", va="center")


def floors(bg, x, y, i, tone, name, W=1.25, H=.95):
    bg.add_patch(Rectangle((x, y), W, H, fc=tone[0], ec=INK, lw=.5))
    for k in range(5):
        yy = y + k * H / 5
        bg.add_patch(Rectangle((x, yy), W, H / 5, fc=tone[k % 2], ec="#5a4a36", lw=.25))
        for xx in ((.35, .9) if k % 2 else (.6, 1.1)): bg.plot([x + xx, x + xx], [yy, yy + H / 5], color="#5a4a36", lw=.25)
    _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name)


def tubkit(bg, x, y, i, name, W=1.25, H=.95):
    """A 3-piece tub wall surround kit seen from the front: back panel between two end panels, molded shelves, over the tub."""
    bg.add_patch(Rectangle((x, y), W, H, fc="#e9e6df", ec=INK, lw=.5))
    bg.add_patch(Rectangle((x + .08, y + .06), W - .16, .2, fc="#ffffff", ec="#9aa0a6", lw=.4))                     # the tub's apron
    for x0, w in ((x + .08, .18), (x + .26, W - .52), (x + W - .26, .18)):                                           # end, back, end
        bg.add_patch(Rectangle((x0, y + .26), w, H - .34, fc="#fbfbfa", ec="#9aa0a6", lw=.4))
    for yy in (.5, .66): bg.add_patch(Rectangle((x + W - .25, y + yy), .16, .05, fc="#eceeef", ec="#9aa0a6", lw=.3))    # molded shelves
    bg.plot([x + .55, x + .55], [y + .62, y + .78], color="#8d939b", lw=.6); bg.add_patch(Circle((x + .55, y + .6), .035, fc="#b9bcc0", ec="#8d939b", lw=.3))   # valve trim, head
    _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name)


def paint(bg, x, y, i, col, name, W=.95, H=.7):
    bg.add_patch(Rectangle((x, y), W, H, fc=col, ec=INK, lw=.5)); _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name, W)


def cab(bg, x, y, i, kind, name, W=1.25, H=1.0):
    fc = {"white": "#f5f5f3", "wood": "#c9a06a", "two": "#f5f5f3"}[kind]
    bg.add_patch(Rectangle((x, y), W, H, fc="#e9e6df", ec=INK, lw=.5))
    for c in range(2):
        x0 = x + .08 + c * (W / 2 - .02)
        col = fc if not (kind == "two" and True) else "#f5f5f3"
        bg.add_patch(Rectangle((x0, y + .08), W / 2 - .12, H * .55, fc=col, ec=INK, lw=.5))
        if kind == "white": bg.add_patch(Rectangle((x0 + .06, y + .14), W / 2 - .24, H * .55 - .12, fill=False, ec="#9a9a96", lw=.4))
        bg.plot([x0 + W / 4 - .06, x0 + W / 4 - .06], [y + .08 + H * .55 - .15, y + .08 + H * .55 - .06], color=INK, lw=1.0)
    lo = "#3c4a56" if kind == "two" else fc
    for c in range(2):
        x0 = x + .08 + c * (W / 2 - .02)
        bg.add_patch(Rectangle((x0, y + .12 + H * .55), W / 2 - .12, H * .3 - .04, fc=lo, ec=INK, lw=.5))
    _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name)


def counters(bg, x, y, i, kind, name, W=1.25, H=.7):
    fc = {"white": "#f1f1ef", "wood": "#c8a06a", "dark": "#3d4349"}[kind]
    bg.add_patch(Rectangle((x, y), W, H, fc=fc, ec=INK, lw=.5))
    if kind == "wood":
        for k in range(1, 7): bg.plot([x, x + W], [y + k * H / 7, y + k * H / 7], color="#a07c48", lw=.35)
    else:
        for k in range(22): bg.add_patch(Circle((x + (k * .37) % W, y + (k * .23) % H), .012, fc="#9a9ea3" if kind == "white" else "#7a8289", ec="none"))
    _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name)


def doors(bg, x, y, i, kind, name, W=.62, H=1.25):
    bg.add_patch(Rectangle((x, y), W, H, fc="#f4f4f2", ec=INK, lw=.6))
    if kind == "flat": pass
    elif kind == "shaker":
        for r0, h in ((.1, .5), (.7, .45)): bg.add_patch(Rectangle((x + .1, y + r0), W - .2, h, fill=False, ec="#8d8d89", lw=.5))
    else:
        for r0, h in ((.08, .25), (.4, .3), (.8, .38)):
            for c in range(2): bg.add_patch(Rectangle((x + .08 + c * (W / 2 - .02), y + r0), W / 2 - .13, h, fill=False, ec="#8d8d89", lw=.4))
    bg.add_patch(Circle((x + W - .07, y + H * .45), .025, fc=INK, ec="none"))
    _dot(bg, x + .1, y + H - .12, i); _cap(bg, x, y, name, W)


def hardware(bg, x, y, i, col, name, W=.95, H=.7):
    bg.add_patch(Rectangle((x, y), W, H, fc="#efefed", ec=INK, lw=.5))
    bg.add_patch(Circle((x + .3, y + H / 2), .15, fc=col, ec=INK, lw=.4)); bg.add_patch(Rectangle((x + .3, y + H / 2 - .035), .5, .07, fc=col, ec=INK, lw=.4))
    _dot(bg, x + .12, y + H - .12, i); _cap(bg, x, y, name, W)


def samples_sheet(pdf):
    number = "F-201"
    notes = [("Read with", ["F-001 (codes), F-002 (rooms)."]),
             ("How to use", ["Each picture has a letter and a number. Tell me", "the ones you like: A2, B1, C3 ... The picture is only", "an idea: a screen or print never shows a true", "colour or grain; order real samples before buying."])]
    fig, bg = cx.sheet(number, "Finish samples: pick by letter and number", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Samples: simple numbered pictures to choose from", "The floor is chosen (A). Tub wall kit, paint, cabinets, counters, doors and hardware: say the letter and number you want for each. No tile anywhere.")
    X0 = .8
    def group(x, y, title, sub): bg.text(x, y, title, fontsize=6.6, fontweight="bold", color=INK, va="center"); bg.text(x, y - .17, sub, fontsize=4.8, color=GREY, va="center")
    # row 1: the floor (chosen) and the tub wall kit
    yy = 9.35; group(X0, yy + .25, "A  PLANK FLOOR (FL-1): CHOSEN", "NuCore Cedar Point, rigid-core, waterproof: every room, baths included (owner, 15 Dec 2026)")
    floors(bg, X0, yy - 1.3, "A1", ("#c8a676", "#bf9c6b"), "Cedar Point (tone approximate)")
    bg.text(X0 + 1.45, yy - .55, "One floor everywhere, no transitions\nbetween rooms: no tile, no thresholds.\nTone approximate: order the real sample.", fontsize=4.8, color=GREY, va="center", linespacing=1.4)
    group(7.0, yy + .25, "B  TUB WALL KIT (WL-3)", "3-piece direct-to-stud surround over the 60 x 30 in. tub, white (e.g. Sterling STORE+)")
    tubkit(bg, 7.0, yy - 1.3, "B1", "White, molded shelves")
    # row 2: paint
    yy = 6.7; group(X0, yy + .25, "C  WALL PAINT (WL-1, WL-2)", "Washable eggshell; satin in the baths and behind the kitchen counters; ceilings flat white")
    for k, (col, nm) in enumerate([("#f2efe8", "Warm white"), ("#d9d3c7", "Greige"), ("#c9d3c2", "Soft sage"), ("#c8d4de", "Pale blue"), ("#d8c7b8", "Sand"), ("#a7b0b7", "Slate gray")]):
        paint(bg, X0 + k * 1.2, yy - .95, f"C{k + 1}", col, nm)
    group(8.3, yy + .25, "G  DOOR AND CABINET HARDWARE", "Levers, knobs and pulls in one finish")
    for k, (col, nm) in enumerate([("#2b2d30", "Matte black"), ("#b9bcc0", "Brushed nickel"), ("#b99a52", "Brushed brass")]): hardware(bg, 8.3 + k * 1.15, yy - .95, f"G{k + 1}", col, nm)
    # row 3: cabinets, counters, doors
    yy = 4.45; group(X0, yy + .25, "D  KITCHEN CABINETS", "Door fronts: the layout's cabinets in any of them")
    for k, (kind, nm) in enumerate([("white", "White shaker"), ("wood", "Natural slab"), ("two", "Two-tone")]): cab(bg, X0 + k * 1.45, yy - 1.3, f"D{k + 1}", kind, nm)
    group(5.4, yy + .25, "E  COUNTERS", "Kitchens and bath vanities")
    for k, (kind, nm) in enumerate([("white", "White quartz"), ("wood", "Butcher block"), ("dark", "Dark quartz")]): counters(bg, 5.4 + k * 1.45, yy - 1.0, f"E{k + 1}", kind, nm)
    group(10.1, yy + .25, "F  INTERIOR DOORS (DR-1)", "Primed, painted with the trim")
    for k, (kind, nm) in enumerate([("flat", "Flat panel"), ("shaker", "Shaker"), ("five", "Five panel")]): doors(bg, 10.1 + k * .85, yy - 1.55, f"F{k + 1}", kind, nm)
    # picks
    bg.add_patch(Rectangle((X0, .75), 12.0, 1.55, fill=False, ec="#c9ced4", lw=.6))
    bg.text(X0 + .12, 2.12, "OWNER'S PICKS (fill in)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    for k, t in enumerate(["A  plank floor: Cedar Point (chosen)", "B  tub wall kit (white): ____", "C  paint (walls): ____", "D  cabinets: ____", "E  counters: ____", "F  interior doors: ____", "G  hardware: ____"]):
        bg.text(X0 + .12 + (k % 4) * 3.0, 1.7 - (k // 4) * .4, t, fontsize=5.4, color=INK, va="center")
    bg.text(X0 + .12, .95, "Cabinets and counters take the layout's sizes; the floor is chosen and the paint needs no other choice to start. Tell me the picks and the F-002 schedule and F-001 are updated to them.", fontsize=4.8, color=GREY, va="center")
    cx.save(fig, number, pdf)


SHEETS = [("F-001", notes_sheet), ("F-002", schedule_sheet)] + [(NUM[fl], (lambda pdf, fl=fl: plan_sheet(pdf, fl))) for fl in ("B", "1", "2")] + [("F-201", samples_sheet)]


def main():
    setup()
    cx.run(SHEETS, os.path.join(d.HERE, "drawings", "441-Baird_Finishes_Draft.pdf"), "F")


if __name__ == "__main__":
    main()
