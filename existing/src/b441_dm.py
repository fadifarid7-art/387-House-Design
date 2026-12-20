"""441 Baird St demolition draft (DM sheets): what comes out in the interior gut.

DM-001  scope, hazards to test first, order of work, quantities      DM-101  basement     DM-102  first floor     DM-103  second floor

Every old wall stretch comes from b441_cg.py (the phone scan against the approved layout): REMOVE = not on a wall of the approved layout,
KEEP = on one (it stays as bare framing). The scan is good to about 2 in.: every stretch is to be confirmed on site before the first cut.
Run: python3 src/b441_dm.py  ->  drawings/441-Baird_Demolition_Draft.pdf and drawings/png/DM-*.png"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import Circle, Polygon as MPoly, Rectangle  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_cg as cg  # noqa: E402
import b441_cx as cx  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_m as m  # noqa: E402
from b441_cx import AMB, BLUE, RED, LVL, SUB  # noqa: E402
from common import GREY, INK  # noqa: E402

ISSUE = "DEMOLITION DRAFT · REV 19 DEC 2026"
KEEP, REMF = "#6f7680", "#fde9e6"
SHELL_KEY = {"B": "B", "1": "1_today", "2": "2"}
NUM = {"B": "DM-101", "1": "DM-102", "2": "DM-103"}
SAY = {"B": "BASEMENT", "1": "FIRST FLOOR", "2": "SECOND FLOOR"}


def setup():
    cx.setup("DEMOLITION · DRAFT", ISSUE, "Walls from a phone scan (about ± 2 in.): confirm each\nstretch on site, and the engineer's shoring plan, first.")


def draw_today(ax, fl):
    """Today's walls: kept (grey), removed (red, hatched), the old chimney, the windows that stay, and the new layout's walls (blue, dashed) for reference."""
    mdl = cg.model(fl)
    inner = Polygon(d.SHELL[SHELL_KEY[fl]]).buffer(-d.T, join_style=2)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=.5))
    rem_u = unary_union([cg.seg_shape(s) for s in mdl["rem"]])
    ch = box(*mdl["chimney"])
    keep_u = mdl["today"].difference(rem_u.buffer(.03)).difference(ch.buffer(.2))
    cx.fill(ax, keep_u, fc=KEEP, ec="none", zorder=4)
    cx.fill(ax, rem_u, fc=REMF, ec=RED, lw=.5, hatch="xxxx", zorder=4.5)
    ax.add_patch(Rectangle((ch.bounds[0], ch.bounds[1]), ch.bounds[2] - ch.bounds[0], ch.bounds[3] - ch.bounds[1], fc="#f6c9c4", ec=RED, lw=.8, hatch="////", zorder=4.6))
    ax.text((ch.bounds[0] + ch.bounds[2]) / 2, (ch.bounds[1] + ch.bounds[3]) / 2, "OLD\nCHIMNEY", fontsize=4.6, color=RED, fontweight="bold", ha="center", va="center", zorder=8,
            bbox=dict(fc="white", ec="none", pad=.5, alpha=.9))
    for _k, axis, w, a0, a1 in cg.windows(fl):                                     # the windows that stay (the closed-in recess window is not one)
        r_ = (a0, w - d.T / 2, a1 - a0, d.T) if axis == "h" else (w - d.T / 2, a0, d.T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=BLUE, lw=.5, zorder=4.8))
    for bx in cg.layout_walls(fl):                                                 # the new layout, for reference only
        b_ = bx.bounds; ax.add_patch(Rectangle(b_[:2], b_[2] - b_[0], b_[3] - b_[1], fill=False, ec="#7aa6d6", lw=.45, ls=(0, (3, 2)), zorder=3.5))
    for v in mdl["shift"]:                                                         # kept, but the scan puts it off the layout line: amber outline
        ax.add_patch(MPoly(list(cg.seg_shape(v).exterior.coords), closed=True, fill=False, ec=AMB, lw=.9, ls=(0, (2, 1.5)), zorder=4.9))
    return mdl


def tags(ax, segs, color=RED, r=.42):
    placed = []
    for s in segs:
        x = (s["a"][0] + s["b"][0]) / 2; y = (s["a"][1] + s["b"][1]) / 2
        ux, uy = (s["b"][0] - s["a"][0]) / max(s["len"], .01), (s["b"][1] - s["a"][1]) / max(s["len"], .01)
        for k in range(8):                                                         # slide along the wall until clear of the others
            if all(math.dist((x, y), q) > 1.15 for q in placed): break
            sgn = 1 if k % 2 == 0 else -1; x += sgn * ux * .7 * (k // 2 + 1); y += sgn * uy * .7 * (k // 2 + 1)
        placed.append((x, y))
        ax.add_patch(Circle((x, y), r, fc="white", ec=color, lw=.8, zorder=9))
        ax.text(x, y, s["id"], fontsize=3.8, color=color, fontweight="bold", ha="center", va="center", zorder=9.1)


def solid_ground(ax):
    sh_ = [(0, 14.46), (0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 14.46)]
    ax.add_patch(MPoly(sh_, closed=True, fc="#f3efe5", ec="#d9ccab", lw=0, hatch="..", zorder=1.7))
    ax.add_patch(MPoly(sh_, closed=True, fill=False, ec=AMB, lw=.7, ls=(0, (4, 2)), zorder=1.8))
    ax.text(15.5, 7.3, "SOLID GROUND, NOT DUG (owner)", fontsize=5.4, color=AMB, ha="center", va="center", zorder=7, bbox=dict(fc="#f3efe5", ec="none", pad=1.0))


def do_say(fl, s):
    st, words, beam = cg.carries(fl, s)
    if st == "BEARING": return f"SHORE FIRST, then out; beam {beam} (S-10{ {'1': 2, '2': 3, 'B': 1}[fl] })"
    if st == "MAYBE BEARING": return "Shore, then out; the engineer decides (S-001)" + (f"; {beam}" if beam else "")
    if st == "CHIMNEY": return "Comes down with the chimney"
    if st == "CHECK": return "Check above and below, then out"
    return "Out (check for a post or point load above)"


def plan_sheet(pdf, fl):
    number = NUM[fl]
    mdl = cg.model(fl)
    nrem = sum(s["len"] for s in mdl["rem"]); nkeep = 0
    notes = [("Read with", ["D-10x approved layout; S-10x structure (shoring, beams);", "DM-001 hazards and order of work."]),
             ("This sheet", [f"{SAY[fl].title()}: {len(mdl['rem'])} stretches of old wall out ({nrem:.0f} ft),",
                             "everything else inside stripped to the framing.", "Exterior walls, windows, roof, floor framing stay."])]
    fig, bg = cx.sheet(number, f"{LVL[fl]}: demolition plan", SUB[fl], notes)
    cx.head(bg, f"{LVL[fl]}: demolition plan", "Old walls from the phone scan against the approved layout. A red stretch comes out; a grey one stays as bare framing. True north is down the sheet.")
    ax = cx.plan_axes(fig, fl)
    if fl == "B": solid_ground(ax)
    draw_today(ax, fl); tags(ax, mdl["rem"]); tags(ax, mdl["shift"], AMB)
    m.north_arrow(ax, 31.6, 27.0 if fl == "B" else 26.0)
    m.scale_bar(bg, 1.3, .62)
    x = 9.75
    y = cx.legend(bg, x, 9.95, [(dict(fc=cx.RED + "00", ec=RED, hatch="xxxx", lw=.5), "Old wall that comes out (tag = id)"),
                                (dict(fc=KEEP, ec=KEEP), "Old wall that stays, as bare framing"),
                                (dict(fc="#f6c9c4", ec=RED, hatch="////", lw=.6), "Old chimney: comes out, basement to roof"),
                                (dict(fc="none", ec=AMB, ls=(0, (2, 1.5)), lw=.9), "Stays, but off the layout line: verify (V tag)"),
                                (dict(fc="#cfe3f7", ec=BLUE), "Window: stays, protect it"),
                                (dict(fc="none", ec="#7aa6d6", ls=(0, (3, 2)), lw=.5), "New layout wall (reference, not demolition)")])
    rows = [(s["id"], cg.fmt(s), f"{s['len']:.1f}", do_say(fl, s)) for s in mdl["rem"]]
    cols = {(i, 3): RED for i, s in enumerate(mdl["rem"]) if cg.carries(fl, s)[0] in ("BEARING", "MAYBE BEARING")}
    y -= .08
    y = cx.table(bg, x, y, ["ID", "Where (ft from the east / north faces)", "ft", "Action"], rows, [.3, 1.4, .28, 1.5], [4, 30, 4, 29], fs=4.6, lh=.108, colors=cols)
    if mdl["shift"]:
        y -= .1
        y = cx.h2(bg, x, y, "STAYS, BUT THE SCAN PUTS IT OFF THE NEW LINE (VERIFY)", fs=6.0)
        vrows = [(v["id"], cg.fmt(v), f"{v['len']:.1f}", f"{v['off'] * 12:.1f} in. off") for v in mdl["shift"]]
        y = cx.table(bg, x, y, ["ID", "Where (ft from the east / north faces)", "ft", "Offset"], vrows, [.3, 1.4, .28, 1.5], [4, 30, 4, 29], fs=4.6, lh=.108, colors={(i, 3): AMB for i in range(len(vrows))})
        y = cx.para(bg, x, y - .14, "The old wall and the approved line are further apart than the scan's error (about 2 in.): the scans of two levels may not register. Find the real wall on site. If it is on the line, it stays. If it is off, it comes out and a new wall goes on the line, or the layout is adjusted: owner and engineer decide. The layout line governs the new finish.", 62, fs=4.8, lh=.112, gap=.03)
        y -= .08
    if fl == "B":
        y -= .16
        y = cx.h2(bg, x, y, "ONE KEPT STUB", fs=6.0)
        y = cx.para(bg, x, y, "The old wall at x 12.6 (y 17.7 to 20.4) is 2.7 ft long; 2.4 ft of it falls in the new storage door's opening (D-101: y 18.0 to 20.8). Cut it back to the door jamb at y 18.0: only about 0.3 ft of it is left.", 62, fs=4.8, lh=.112, bullet="•", gap=.03)
        y -= .08
    y = cx.h2(bg, x, y, "EVERY ROOM ON THIS LEVEL", fs=6.0)
    for t in ["Out to the studs, joists and subfloor: plaster and lath or drywall, ceilings, floor coverings, trim, doors, cabinets, fixtures, appliances.",
              "Out: all wiring (incl. any knob-and-tube), plumbing, gas piping, ducts, registers, old heating and water-heating equipment.",
              "Stays: exterior walls and siding, windows, the entrance doors, floor and roof framing (repairs on the S sheets)."] + \
             (["Old dryer-vent hole(s) in the west wall: close each (block, insulate, sheathe, patch the siding, seal); see DM-001."] if fl in ("1", "2") else []):
        y = cx.para(bg, x, y, t, 62, fs=4.8, lh=.112, bullet="•", gap=.03)
    cx.save(fig, number, pdf)


def totals():
    """Quantities from the model: wall runs, floor areas from the scan's rooms."""
    out = {}
    for fl in ("B", "1", "2"):
        mdl = cg.model(fl); sc = d.SCAN[d.SCAN_FL[fl]]
        area = sum(r["area_sf"] for r in sc["rooms"] if r.get("area_sf")) if fl == "B" else None
        td = mdl["today"]
        out[fl] = dict(rem=sum(s["len"] for s in mdl["rem"]), n=len(mdl["rem"]), new=sum(s["len"] for s in mdl["new"]),
                       floor=Polygon(d.SHELL[SHELL_KEY[fl]]).buffer(-d.T, join_style=2).area, wall_area=td.area)
    return out


def notes_sheet(pdf):
    number = "DM-001"
    notes = [("Read with", ["D-101..103 layout; S-001 structure; I-001 envelope;", "MB / PB / EB sets (old systems come out first)."]),
             ("Scope", ["Interior gut only (owner, 5 Dec 2026): foundation,", "exterior walls, siding, windows, roof and the floor framing", "stay. Everything inside comes out."])]
    fig, bg = cx.sheet(number, "Demolition: scope, hazards, order of work", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Demolition: scope, hazards, order of work, quantities",
            "A 1911 duplex (inspection report): test for lead and asbestos, find the moisture, and have the engineer shore the bearing walls BEFORE anything comes out.")
    X = [.7, 4.85, 9.0]; W = 3.95; n = 88; FS = 6.0
    # ---- column 1: scope and hazards
    y = 9.75; y = cx.h2(bg, X[0], y, "WHAT COMES OUT, WHAT STAYS")
    for t in ["OUT: every interior finish (plaster and lath or drywall, ceilings, floors, trim, doors, cabinets, fixtures, appliances); all wiring (the inspector found knob-and-tube), plumbing, gas piping, ducts and the old furnaces and water heaters; the old walls tagged R on DM-101..103; the old chimney, basement to roof (its roof opening is framed and roofed over: roofer).",
              "FIRST FLOOR, WEST SIDE: the recess is closed in (D-102): the old recess walls come out and a new exterior wall goes up (S-102, I-102). That, and closing the old dryer-vent openings (next), are the only exterior work in this gut.",
              "OLD DRYER VENTS: every dryer is now ventless (owner, 20 Dec 2026), so each old dryer-vent opening in the west wall (a dryer vents there today, near the kitchen's south-west corner, about 14 ft from the north face; find each on site) is closed: cap or remove the old duct, frame or block the hole, insulate it like the wall (I-001), sheathe it, patch the siding to match, and seal it against air, water and pests (flashing at the patch, caulk, no gaps at the siding).",
              "STAYS: foundation, exterior walls and siding, windows, the three entrance doors (basement, first floor, second floor), the stairs outside, roof framing and roofing, floor framing and subfloor. Repairs to any of it are on the S sheets, found only after the gut."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS, lh=.146, gap=.08, bullet="•")
    y -= .08; y = cx.h2(bg, X[0], y, "TEST AND SORT OUT BEFORE ANY DEMOLITION")
    for t in ["LEAD: assume lead paint (1911; peeling paint in the report). An EPA lead-safe (RRP) certified contractor, containment, HEPA vacuum, no dry sanding.",
              "ASBESTOS: survey plaster, floor tile and mastic, pipe and duct wrap, roofing and siding. The federal notice rule exempts buildings of 4 or fewer units; ask the state (WV DEP) and the city anyway, and survey for the crew's sake.",
              "MOLD AND MOISTURE: the report found growth and stains in the attic, framing, basement and interior. Fix the cause first (roof leak, gutters and grade, foundation seepage), then remove what is damaged.",
              "INSECTS: the report found wood-destroying insect damage in framing. A licensed pest inspection and treatment before the walls are closed.",
              "OLD WIRING: knob-and-tube may still be live. The electrician kills and tests each circuit at the panel; nobody cuts a wire until then.",
              "GAS AND CHIMNEY: the furnace and water heater vent into this chimney today. The gas company caps the lines and the appliances leave before the chimney is touched. After the gut the building is all-electric (owner, 14 Dec 2026): Mountaineer Gas removes the meters and caps the service."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS, lh=.146, gap=.08, bullet="•")
    # ---- column 2: order of work
    y = 9.75; y = cx.h2(bg, X[1], y, "ORDER OF WORK (STOP AT THE ★)")
    steps = ["Tests (lead, asbestos), pest inspection, moisture sources found. Permit applied for; dumpster; neighbours told (390 is next door).",
             "Utilities: electric disconnected at the meter, water off at the street valve, gas capped by the utility, sewer cleanout capped so debris stays out of the drain.",
             "Contents, appliances, fixtures and cabinets out.",
             "Ceilings and plaster or drywall, insulation and old finishes out, top down: attic, second floor, first floor, basement. Dust contained; HEPA clean each day.",
             "Old wiring, plumbing, gas and ducts out. Floors up to the subfloor.",
             "★ ENGINEER SHORING PLAN (S-001): temporary posts and beams under every bearing stretch tagged on DM-102 and DM-103, BEFORE the next step.",
             "Tagged walls out, then the old chimney down, from the roof to the slab, a few courses at a time, the brick lowered to the floor (about 15 to 25 tons: a rough figure, about 12 sq ft footprint by about 35 ft).",
             "★ ENGINEER AND OWNER WALK THE OPEN FRAMING: joists, bearing, cracked or insect-damaged members, rafters (the report found rafter separation). The repair list is written now (S-001); no new framing before it.",
             "Clean to bare framing; protect the floor and the openings; then new framing (S sheets)."]
    for i, t in enumerate(steps): y = cx.para(bg, X[1], y, f"{i + 1}.  " + t, n - 4, fs=FS, lh=.146, gap=.09)
    # ---- column 3: quantities
    y = 9.75; y = cx.h2(bg, X[2], y, "ROUGH QUANTITIES (FROM THE SCAN: ± 15 %)")
    tt = totals()
    rows = []
    for fl in ("B", "1", "2"):
        t = tt[fl]; rows.append((LVL[fl], f"{t['n']}", f"{t['rem']:.0f}", f"{t['new']:.0f}", f"{t['floor']:.0f}"))
    rows.append(("Chimney", "1", "-", "-", "about 12 sq ft"))
    y = cx.table(bg, X[2], y, ["Level", "Stretches out", "Wall out, ft", "New wall, ft", "Floor, sf"], rows, [1.05, .8, .8, .75, .55], [14, 10, 10, 10, 10], fs=5.0)
    y -= .14; y = cx.h2(bg, X[2], y, "KEEP IN MIND")
    for t in ["The scan shows wall lines, not what is inside them. Open one wall at each level first: the stud size, any brick or plank fill, any old plumbing or wire in the way.",
              "Plaster and lath, old insulation and paint are heavy and may be hazardous: weigh, bag and haul as the lead and asbestos results say.",
              "Dumpster: plan for several hauls; the lot is tight and the street is narrow (Baird St). A permit may be needed.",
              "Save the old trim and any good wood only if the owner wants it: lead paint on it means it stays out.",
              "The wall quantities are centre-line lengths of the old and new walls; the finish areas are on F-001."]:
        y = cx.para(bg, X[2], y, t, n - 6, fs=FS, lh=.146, gap=.08, bullet="•")
    cx.save(fig, number, pdf)


SHEETS = [("DM-001", notes_sheet)] + [(NUM[fl], (lambda pdf, fl=fl: plan_sheet(pdf, fl))) for fl in ("B", "1", "2")]


def main():
    setup()
    cx.run(SHEETS, os.path.join(d.HERE, "drawings", "441-Baird_Demolition_Draft.pdf"), "DM")


if __name__ == "__main__":
    main()
