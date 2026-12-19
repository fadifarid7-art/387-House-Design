"""441 Baird St structure draft (S sheets): what the moved walls carry, and what holds the building up where they come out. PRELIMINARY, for pricing
and as the engineer's starting point: nothing here is sized by an engineer, and the joists are ASSUMED (north-south, 2 x 10 at 16 in.) until a ceiling is opened.

S-001  basis, findings, order of work, what the engineer decides      S-101 basement    S-102 first floor    S-103 second floor
S-201  beams, posts and footings: a rough load check                  S-202 framing details

Walls: b441_cg.py (the scan against the approved layout). Beams: b441_draft.BEAMS (checked against every trade by b441_st.py).
Run: python3 src/b441_sr.py  ->  drawings/441-Baird_Structure_Draft.pdf and drawings/png/S-*.png"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import Circle, FancyArrowPatch, Polygon as MPoly, Rectangle  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_cg as cg  # noqa: E402
import b441_cx as cx  # noqa: E402
import b441_dm as dm  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_m as m  # noqa: E402
from b441_cx import AMB, BLUE, BRN, GRN, RED, LVL, SUB  # noqa: E402
from common import GREY, INK  # noqa: E402

ISSUE = "STRUCTURE DRAFT · REV 19 DEC 2026"
NUM = {"B": "S-101", "1": "S-102", "2": "S-103"}
NEWF, KEEP = "#cfe0f3", "#6f7680"

# ------------------------------------------------------------------------------------------------ the rough load check (every number stated on S-201)
LL_FLOOR, DL_FLOOR, LL_ATTIC, DL_ATTIC, DL_WALL = 40, 12, 20, 15, 85       # psf, psf, psf, psf, plf (an 8 ft wall at 10 psf, a little over)
FB, FV, E_ = 2600 * (12 / 9.25) ** (1 / 9), 285, 2.0e6                      # 2.0E LVL: bending (with the depth factor), shear, modulus (psi)
SOIL, BRICK = 1500, 150                                                    # psf allowable soil (assumed); psi old brick, lime mortar (assumed)
PLY, DEPTH = 1.75, 9.25                                                    # in.
TRIB = {"B-1": 14.65, "B-2": 14.65, "B-3": 7.15, "B-4": 7.5}               # ft: half of each joist span either side of the beam's line
LOADS = {"B-1": ("2nd-floor floor", LL_FLOOR, DL_FLOOR, 1), "B-2": ("attic floor (ceiling joists)", LL_ATTIC, DL_ATTIC, 1),
         "B-3": ("2nd-floor floor", LL_FLOOR, DL_FLOOR, 1), "B-4": ("1st floor + 2nd floor + attic floor, two stacked walls", None, None, 0)}


def plies(b):
    return int(b["size"].split("-ply")[0])


def beam_calc(cont=False):
    """The rough check of every beam on the layout (d.BEAMS), or, with cont=True, of the contingency beam (d.CONTINGENT: not drawn, not priced)."""
    rows = []
    for b in (d.CONTINGENT if cont else d.BEAMS):
        L = b["x1"] - b["x0"]; n = plies(b); t = TRIB[b["tag"]]
        if b["tag"] == "B-4":
            dl = (LL_FLOOR + DL_FLOOR) * t * 2 + DL_WALL * 2 + (LL_ATTIC + DL_ATTIC) * t; ll = (LL_FLOOR * 2 + LL_ATTIC) * t
        else:
            what, lv, dv, _ = LOADS[b["tag"]]; dl = (lv + dv) * t; ll = lv * t
        w = dl                                                              # plf, total
        M = w * L ** 2 / 8; V = w * L / 2                                    # lb-ft, lb
        S = n * PLY * DEPTH ** 2 / 6; I = n * PLY * DEPTH ** 3 / 12; A = n * PLY * DEPTH
        Mcap = FB * S / 12; Vcap = FV * A * 2 / 3
        defl = 5 * (ll / 12) * (L * 12) ** 4 / (384 * E_ * I)                # in., live load only
        rows.append(dict(tag=b["tag"], L=L, n=n, t=t, w=w, M=M, Mcap=Mcap, V=V, Vcap=Vcap, R=V, ratio=max(M / Mcap, V / Vcap), lim=(L * 12) / defl if defl else 9999,
                         size=b["size"], need=b.get("need", False)))
    return rows


POSTS = [  # id, x, y, beams carried, where it lands
    ("P1", 12.565, 14.62, ("B-1", "B-2"), "the basement's north brick wall"),
    ("P2", 20.065, 14.62, ("B-1", "B-2"), "the basement's north brick wall"),
    ("P3", 0.165, 10.8, ("B-3",), "the east exterior wall (sill and foundation)"),
    ("P4", 14.4, 10.8, ("B-3",), "a new footing at the first floor (solid ground)"),
    ("P5", 12.565, 19.945, ("B-4",), "a new footing in the basement slab"),
    ("P6", 20.065, 19.945, ("B-4",), "a new footing in the basement slab"),
]


def post_calc(cont=False):
    bc = {r["tag"]: r for r in beam_calc(cont)}; out = []
    for pid, x, y, tags, where in POSTS:
        if not all(t in bc for t in tags): continue
        P = sum(bc[t]["R"] for t in tags) + 150                              # + the post's own weight and the wall's studs
        if "brick" in where: land = f"bearing plate {math.ceil(math.sqrt(P / BRICK) / 2) * 2:.0f} x {math.ceil(math.sqrt(P / BRICK) / 2) * 2:.0f} in. min. (brick {BRICK} psi)"
        elif "footing" in where:
            s = math.sqrt(P / SOIL) * 12; s = math.ceil(s / 2) * 2; s = max(s, 24)
            land = f"footing {s:.0f} x {s:.0f} x 12 in. (soil {SOIL} psf)"
        else: land = "stud pack to the sill; engineer checks the sill and wall"
        out.append(dict(id=pid, at=(x, y), tags=tags, P=P, where=where, land=land, ok=all(bc[t]["ratio"] < 1 for t in tags)))
    return out


# ------------------------------------------------------------------------------------------------ plan sheets
def setup():
    cx.setup("STRUCTURE · DRAFT", ISSUE, "Preliminary, for pricing: the engineer sizes every beam,\npost and footing. Joists assumed until a ceiling is opened.")


JOIST_AT = {"B": ((8.0, 17.2), (20.8, 28.0)), "1": ((6.5, 4.0), (23.5, 10.0)), "2": ((6.5, 4.0), (23.5, 10.0))}


def joist_arrows(ax, fl):
    for (x, y) in JOIST_AT[fl][:1]:
        for dx in (-.6, 0, .6): ax.add_patch(FancyArrowPatch((x + dx, y + 1.3), (x + dx, y - 1.3), arrowstyle="<->", mutation_scale=4, lw=.5, color=BRN, zorder=6))
        ax.text(x, y - 1.9, "joists, 2 x 10 at 16 in.\n(assumed: verify)", fontsize=4.0, color=BRN, ha="center", va="top", zorder=7, linespacing=1.15)


def beams_on(ax, fl):
    for b in d.BEAMS:
        if b["lvl"] != fl: continue
        for yy in (b["y"] - d.BEAM_W / 2, b["y"] + d.BEAM_W / 2): ax.plot([b["x0"], b["x1"]], [yy, yy], color=d.STRC, lw=.9, ls=(0, (6, 1.5, 1, 1.5)), zorder=7)
    for pid, x, y, tags, where in POSTS:
        if tags == ("B-4",): continue                                       # the contingency's posts are not drawn
        lv = {("B-1", "B-2"): ("B", "1", "2"), ("B-3",): ("1",)}[tags]
        if fl in lv:
            ax.add_patch(Rectangle((x - .22, y - .22), .44, .44, fc=d.STRC, ec="white", lw=.4, zorder=8))
            ax.text(x, y + (-.75 if pid in ("P1", "P3") else .75 if pid in ("P2", "P4") else (-.7 if x < 16 else .7)), pid, fontsize=4.4, color=d.STRC, fontweight="bold", ha="center", va="center", zorder=8.5,
                    bbox=dict(fc="white", ec="none", pad=.3, alpha=.9))
    for fl_, tag, at in (("1", "B-1", (16.3, 13.0)), ("2", "B-2", (16.3, 13.0)), ("1", "B-3", (7.4, 10.1))):
        if fl_ == fl:
            b = next(x for x in d.BEAMS if x["tag"] == tag)
            ax.text(at[0], at[1], f"{tag}{'' if b['need'] else ' (if bearing)'}\n{b['size'].replace(' x ', '×')}", fontsize=3.8, color=d.STRC, fontweight="bold", ha="center", va="center", zorder=8.5,
                    bbox=dict(fc="white", ec="none", pad=.4, alpha=.92), linespacing=1.1)


def new_tags(ax, mdl, fl):
    placed = []
    for s in mdl["new"]:
        ok, words = cg.supported_below(fl, s)
        x = (s["a"][0] + s["b"][0]) / 2; y = (s["a"][1] + s["b"][1]) / 2
        ux, uy = (s["b"][0] - s["a"][0]) / max(s["len"], .01), (s["b"][1] - s["a"][1]) / max(s["len"], .01)
        for k in range(8):
            if all(math.dist((x, y), q) > 1.1 for q in placed): break
            sgn = 1 if k % 2 == 0 else -1; x += sgn * ux * .7 * (k // 2 + 1); y += sgn * uy * .7 * (k // 2 + 1)
        placed.append((x, y)); col = BLUE if ok else AMB
        ax.add_patch(Circle((x, y), .42, fc="white", ec=col, lw=.8, zorder=9)); ax.text(x, y, s["id"], fontsize=3.8, color=col, fontweight="bold", ha="center", va="center", zorder=9.1)


def plan_sheet(pdf, fl):
    number = NUM[fl]; mdl = cg.model(fl)
    notes = [("Read with", ["DM-10x (what comes out), S-001 (basis, order of work),", "S-201 (beam / post / footing check), S-202 details."]),
             ("This sheet", ["Old walls out and their support, new walls and what", "carries them, beams and posts. Joists north-south,", "2 x 10 at 16 in.: ASSUMED."])]
    fig, bg = cx.sheet(number, f"{LVL[fl]}: structural plan", SUB[fl], notes)
    cx.head(bg, f"{LVL[fl]}: structural plan (moved walls, beams, posts)",
            "Old walls against the approved layout; every stretch and its support worked out from the scan and the layout. Preliminary: the engineer confirms. True north is down the sheet.")
    ax = cx.plan_axes(fig, fl)
    if fl == "B": dm.solid_ground(ax)
    inner = Polygon(d.SHELL[dm.SHELL_KEY[fl]]).buffer(-d.T, join_style=2)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=.5))
    bearing = [s for s in mdl["rem"] if cg.carries(fl, s)[0] in ("BEARING", "MAYBE BEARING", "CHECK")]
    free = [s for s in mdl["rem"] if s not in bearing]
    rem_free = unary_union([cg.seg_shape(s) for s in free]) if free else Polygon()
    rem_b = unary_union([cg.seg_shape(s) for s in bearing]) if bearing else Polygon()
    ch = box(*mdl["chimney"])
    keep_u = mdl["today"].difference(unary_union([cg.seg_shape(s) for s in mdl["rem"]]).buffer(.03)).difference(ch.buffer(.2))
    cx.fill(ax, keep_u, fc=KEEP, ec="none", zorder=4)
    if not rem_free.is_empty: cx.fill(ax, rem_free, fc="#f4f4f4", ec="#b9bdc3", lw=.4, ls=(0, (3, 2)), zorder=4.4)
    if not rem_b.is_empty: cx.fill(ax, rem_b, fc="#fde9e6", ec=RED, lw=.6, hatch="xxxx", zorder=4.5)
    new_u = unary_union([cg.seg_shape(s, d.T) for s in mdl["new"]]) if mdl["new"] else Polygon()
    if not new_u.is_empty: cx.fill(ax, new_u, fc=NEWF, ec=BLUE, lw=.5, zorder=4.7)
    ax.add_patch(Rectangle((ch.bounds[0], ch.bounds[1]), ch.bounds[2] - ch.bounds[0], ch.bounds[3] - ch.bounds[1], fc="#f6c9c4", ec=RED, lw=.7, hatch="////", zorder=4.6))
    ax.text((ch.bounds[0] + ch.bounds[2]) / 2, (ch.bounds[1] + ch.bounds[3]) / 2,
            "OLD CHIMNEY\nout; slab\npatched" if fl == "B" else "FLOOR\nOPENING:\nframe in\n(S-202 D4)", fontsize=3.8, color=RED, fontweight="bold", ha="center", va="center", zorder=8, linespacing=1.1,
            bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
    for _k, axis, w, a0, a1 in cg.windows(fl):
        r_ = (a0, w - d.T / 2, a1 - a0, d.T) if axis == "h" else (w - d.T / 2, a0, d.T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=BLUE, lw=.4, zorder=4.8))
    beams_on(ax, fl); dm.tags(ax, bearing); new_tags(ax, mdl, fl); joist_arrows(ax, fl)
    if fl == "B":
        ax.text(24.2, 26.0, "No beam in the basement: nothing here today, so the walls above\nprobably never bore here (B-4 is a contingency:\nS-001 and S-201)", fontsize=3.8, color=BRN, ha="center", va="center", zorder=8, bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
        ax.text(17.7, 17.3, "Storage, one room (no wall under the first\nfloor's mech. closet overhead): the engineer\nchecks the joists under WH-1 (55 gal, about\n650 lb full) and AH-1; doubles them if needed", fontsize=3.8, color=BRN, ha="center", va="center", zorder=8, bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
        ax.text(7.0, 13.2, "brick foundation wall, y 14.5: P1 and P2 land here", fontsize=3.8, color=BRN, ha="center", va="center", zorder=8, bbox=dict(fc="white", ec="none", pad=.4, alpha=.9))
    m.north_arrow(ax, 31.6, 27.0 if fl == "B" else 26.0); m.scale_bar(bg, 1.3, .62)
    x = 9.75
    y = cx.legend(bg, x, 9.95, [(dict(fc="#fde9e6", ec=RED, hatch="xxxx", lw=.5), "Old wall out that may carry load (shore first)"),
                                (dict(fc="#f4f4f4", ec="#b9bdc3", ls=(0, (3, 2)), lw=.4), "Old wall out, non-bearing (along the joists)"),
                                (dict(fc=KEEP, ec=KEEP), "Old wall that stays"),
                                (dict(fc=NEWF, ec=BLUE, lw=.5), "New wall, supported (tag N, blue)"),
                                (dict(fc=NEWF, ec=AMB, lw=.8), "New wall that needs a doubled joist (tag N, amber)"),
                                (dict(fc=d.STRC, ec=d.STRC), "Post (P) · dash-dot = beam in this ceiling")])
    y -= .06
    # ---- what each removed wall carries
    grp = {}                                                                   # stretches with the same status and words share one row
    for s in bearing: grp.setdefault((cg.carries(fl, s)[0].title(), cg.carries(fl, s)[1]), []).append(s["id"])
    rows = [(", ".join(ids), st, wd) for (st, wd), ids in grp.items()]
    nfree = [s["id"] for s in free if cg.carries(fl, s)[0] == "NON-BEARING"]; chim = [s["id"] for s in free if cg.carries(fl, s)[0] == "CHIMNEY"]
    if nfree: rows.append((", ".join(nfree), "Non-bearing", "north-south, along the joists: assumed to carry nothing; check each for a post or point load above"))
    if chim: rows.append((", ".join(chim), "Chimney", "come down with the chimney; frame the floor opening (S-202 D4)"))
    cols = {(i, 1): RED for i, r in enumerate(rows) if r[1] in ("Bearing", "Maybe Bearing")}
    y = cx.h2(bg, x, y, "OLD WALLS OUT: WHAT THEY CARRY", fs=6.0)
    y = cx.table(bg, x, y, ["ID", "Status", "Notes"], rows, [.62, .72, 2.15], [10, 12, 42], fs=4.5, lh=.104, colors=cols)
    # ---- new walls and what carries them
    y -= .1
    nrows = [(s["id"], cg.fmt(s), f"{s['len']:.1f}", cg.supported_below(fl, s)[1]) for s in mdl["new"]]
    ncols = {(i, 3): AMB for i, s in enumerate(mdl["new"]) if not cg.supported_below(fl, s)[0]}
    if nrows:
        y = cx.h2(bg, x, y, "NEW WALLS: WHAT CARRIES THEM", fs=6.0)
        y = cx.table(bg, x, y, ["ID", "Where", "ft", "Carried by"], nrows, [.3, 1.2, .28, 1.71], [4, 25, 4, 33], fs=4.5, lh=.104, colors=ncols)
    cx.save(fig, number, pdf)


# ------------------------------------------------------------------------------------------------ S-001
def notes_sheet(pdf):
    number = "S-001"
    notes = [("Read with", ["DM-001 (hazards, order of work); D-101..103 beams;", "I-001 (insulation changes the wall build-up)."]),
             ("Scope", ["Interior gut, walls moved (owner, 5 Dec 2026).", "The foundation, exterior frame and roof stay."])]
    fig, bg = cx.sheet(number, "Structure: basis, findings, order of work", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Structure: basis, findings, order of work, what the engineer decides",
            "Preliminary for pricing and for the engineer: nothing is sized or stamped. The framing is ASSUMED until a ceiling is opened.")
    X = [.7, 4.85, 9.0]; n = 88; FS = 6.0
    y = 9.75; y = cx.h2(bg, X[0], y, "WHAT IS ASSUMED (OPEN A CEILING TO CONFIRM)")
    for t in ["JOISTS run north-south, 2 x 10 at 16 in., on every floor (D-101). So east-west walls can bear on them; north-south walls cannot, unless a post or a point load sits on them.",
              "BEARING LINES: the middle line (y 14.6) stands on the basement's north foundation wall; B-3 (y 10.8) only if the engineer finds that line bearing. B-1, B-2 are needed either way. The old closet and laundry walls at y 18.6 have nothing under them in the basement, so they were probably only partitions: no beam in the basement (B-4 is a contingency, below).",
              "BUILDING: a 1911 wood-frame duplex with wood siding on a brick foundation (inspection report). Wall studs, plates and rafters unknown until opened; brick strength unknown.",
              "LOADS used for the check on S-201: floors 40 psf live + 12 dead; attic 20 live + 15 dead; an 8 ft wall 85 lb per ft. Roof assumed to bear on the exterior walls, not on the middle line (verify: the report found rafter separation; S-201 shows what it would add).",
              "SOIL 1500 psf (assumed; the engineer or a probe decides). Old brick 150 psi bearing (assumed; lime mortar, cracks and moisture reported)."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS, lh=.146, gap=.08, bullet="•")
    y -= .06; y = cx.h2(bg, X[0], y, "WHAT THE INSPECTION REPORT FOUND (FRAMING)")
    for t in ["Cracked and split floor joists; moisture and mold on floor framing; wood-destroying insect damage; rafter separation in the attic; settlement cracks in the foundation and slab; floors out of level.",
              "So: every member is looked at once the finishes are off. Sister cracked joists (S-202 D5), replace rotted or insect-eaten framing, treat, re-level where needed. Budget an allowance: the extent is unknown today."]:
        y = cx.para(bg, X[0], y, t, n, fs=FS, lh=.146, gap=.08, bullet="•")
    y = 9.75; y = cx.h2(bg, X[1], y, "ORDER OF WORK FOR A MOVED BEARING WALL")
    for i, t in enumerate(["Engineer's shoring plan on site (DM-001, ★ 1). Temporary posts and a beam both sides of the wall, on the floor below, on blocking that spreads the load.",
                           "Check the posts land on something: the floor below needs a wall or beam under each. In the basement that means the slab: a temporary footing plate.",
                           "Open the wall and look: studs, any post or header inside, plumbing or wire. Do not cut the old wall's plates yet.",
                           "Install the new beam (flush, in hangers), its posts and their footings or bearing plates (S-201). The posts are fixed BEFORE the old wall comes out.",
                           "Take out the old wall. Tighten the temporary shoring only if the engineer says so.",
                           "Frame the new walls and floor openings (S-102, S-202). Remove the shoring last, after the new framing carries the load.",
                           "Inspection: the city's framing inspection before anything is closed in."]):
        y = cx.para(bg, X[1], y, f"{i + 1}.  " + t, n - 4, fs=FS, lh=.146, gap=.09)
    y -= .06; y = cx.h2(bg, X[1], y, "WHAT THE ENGINEER DECIDES")
    for t in ["Is each east-west stretch tagged on S-101..103 bearing? (B-3, and the old closet walls at y 18.6: do the joists above lap or splice over them? Do the 15 ft joist spans south of the middle line hold on their own?)",
              "Beam sizes (S-201 is a rough hand check that passes, with the roof assumption below), post sizes and bearing, footing sizes and depth.",
              "Where the posts stand on brick (P1, P2): the bearing plate or a concrete pad; the brick's condition.",
              "CONTINGENCY, not drawn and not priced: B-4 in the basement ceiling at y 19.9 with posts P5, P6, only if the open framing shows the old walls at y 18.6 carried the joists (crushed sill, sag, doubled joists, a lap over the wall). In the approved basement P6 (x 20.1) would stand free in the storage room, beside AL-RET's return box (MB-101).",
              "Repairs the open framing needs: sistering, replacement, re-leveling, the rafters."]:
        y = cx.para(bg, X[1], y, t, n - 6, fs=FS, lh=.146, gap=.07, bullet="•")
    y = 9.75; y = cx.h2(bg, X[2], y, "RULES FOR EVERY TRADE (IRC R502)")
    for t in ["Never cut, notch or drill LVL or a beam. Pipes, ducts and wires go around it (the layout set is checked against the beams on every sheet).",
              "Holes in a joist: 3 in. at most in a 2 x 10, at least 2 in. from the top and bottom, none in a notch. Notches: not in the middle third of the span; at most 1/6 of the depth (1-1/2 in.), or 1/4 at the ends.",
              "No joist is cut for a drain, a duct or a floor opening without a header and a trimmer (S-202 D4) or the engineer's written OK.",
              "Plumbing walls are 2 x 6 so the 3 in. drains fit (P sheets). New exterior wall at the recess: 2 x 6, with the wall's insulation on I-102.",
              "New partitions 2 x 4 at 16 in. (24 in. for non-bearing if the engineer allows), not on the finished floor alone: blocking and plates fastened to the framing."]:
        y = cx.para(bg, X[2], y, t, n - 6, fs=FS, lh=.146, gap=.08, bullet="•")
    y -= .06; y = cx.h2(bg, X[2], y, "THE ONE PIECE OF EXTERIOR STRUCTURE")
    y = cx.para(bg, X[2], y, "The first-floor west recess is closed in (D-102): a new exterior wall stands on the existing floor edge, under the existing second-floor wall. The engineer checks that the floor edge, the sill and the joists under it can carry the wall and what bears on it, and how the recess's old roof or deck was framed.", n - 6, fs=FS, lh=.146, gap=.08, bullet="•")
    cx.save(fig, number, pdf)


# ------------------------------------------------------------------------------------------------ S-201
def calc_sheet(pdf):
    number = "S-201"
    notes = [("Read with", ["S-001 (assumptions), S-101..103 (where the beams and", "posts are), D-101..103 (the beams on the layout)."]),
             ("This sheet", ["A rough hand check so the sizes can be priced.", "Not a design: the engineer sizes and stamps."])]
    fig, bg = cx.sheet(number, "Beams, posts and footings: rough check", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Beams, posts and footings: a rough load check",
            "Simple spans, uniform load, 2.0E LVL plies fastened together. Every beam size on the layout passes this rough check; the post loads give the footing sizes to price.")
    rows = []
    for r in beam_calc():
        rows.append((r["tag"] + ("" if r["need"] else " (if bearing)"), r["size"].replace(" x ", "×"), f"{r['L']:.1f}", f"{r['t']:.1f}", f"{r['w']:.0f}",
                     f"{r['M'] / 1000:.1f} / {r['Mcap'] / 1000:.1f}", f"{r['V'] / 1000:.1f} / {r['Vcap'] / 1000:.1f}", f"L/{r['lim']:.0f}", f"{r['R'] / 1000:.1f}", f"{round(r['ratio'] * 100)} %"))
    y = 9.75; y = cx.h2(bg, .7, y, "BEAMS (SIMPLE SPAN)")
    y = cx.table(bg, .7, y, ["Beam", "Size (preliminary)", "Span, ft", "Trib. width, ft", "Load, plf", "Moment, k-ft: load / capacity", "Shear, k: load / capacity", "Live deflection", "End reaction, k", "Used"],
                 rows, [1.0, 1.6, .55, .75, .6, 1.3, 1.15, .8, .85, .5], [14, 22, 7, 9, 7, 20, 18, 10, 11, 6], fs=5.2, lh=.125)
    y -= .08
    for t in ["Loads (psf): 2nd-floor floor 40 live + 12 dead; attic floor 20 live + 15 dead (R-49 insulation, ceiling); walls 85 plf each. Contingency B-4 (the note above the posts table) carries the first floor, the second floor and the attic floor through two stacked walls at y 19.9.",
              "Capacity: 2.0E LVL, Fb 2600 psi with the depth factor, Fv 285 psi, E 2.0 million psi, plies acting together. Live deflection limit L/360. All three pass the rough check on strength and deflection (B-3's live deflection uses 63 % of its limit). The sizes are on D-102 and D-103; the engineer can go lighter or keep them.",
              "ROOF NOT IN THESE LOADS: the check lets the roof bear on the exterior walls only. If the roof framing bears on the middle line (the north part has a low-slope roof, and the report found rafter separation), add about 15 ft of roof width x 45 psf (30 snow + 15 dead; both assumed) = 0.68 klf: B-2 then uses about 81 %, and P1 and P2 rise to about 8 k (7.8), which on a 6x6 plate is 217 psi, over the 150 psi the old brick is assumed to take (an 8x8 plate gives 122 psi): use an 8x8 plate or a spreader. P1 and P2 are already near that limit (143 of 150 psi). Open the roof framing and confirm before B-2 and the plates are priced.",
              "Trib. width: half of each joist span either side of the beam's line (joists north-south, bearing at the foundation wall, the exterior walls and the beam lines)."]:
        y = cx.para(bg, .7, y, t, 150, fs=5.4, lh=.13, gap=.05, bullet="•")
    cb = beam_calc(True)[0]; cp = post_calc(True)
    y = cx.para(bg, .7, y, "CONTINGENCY, NOT DRAWN AND NOT PRICED: B-4 with P5 and P6 (at y 19.9) near the old closet and laundry walls at y 18.6, only if the open framing shows those walls carried the joists. "
                f"Rough check: {cb['size'].replace(' x ', '×')}, {cb['L']:.1f} ft, {round(cb['ratio'] * 100)} % used, {cp[0]['P'] / 1000:.1f} k on each post, a new 24 x 24 x 12 in. footing each, slab cut and patched. "
                "Nothing in the basement holds those walls today, so it is expected NOT to be needed.", 150, fs=5.4, lh=.13, gap=.05, bullet="•", col=BRN)
    y -= .06; y = cx.h2(bg, .7, y, "POSTS AND WHAT THEY STAND ON")
    prow = []
    for p in post_calc():
        prow.append((p["id"], f"{p['at'][0]:.1f}, {p['at'][1]:.1f}", " + ".join(p["tags"]), f"{p['P'] / 1000:.1f}", p["where"], p["land"]))
    y = cx.table(bg, .7, y, ["Post", "At (x, y), ft", "Carries", "Load, k", "Lands on", "Bearing / footing to price"], prow, [.45, .9, .85, .5, 2.7, 3.0], [6, 12, 12, 6, 40, 44], fs=5.2, lh=.125)
    y -= .08
    for t in ["Post load = the end reactions of every beam stacked on it + 150 lb for the post and the wall studs round it. A post in line below another (P1, P2: B-2 over B-1) is one continuous stack down to the foundation.",
              "Footings: a new 12 in. thick pad at the first floor (P4), sized at 1500 psf and never less than 24 x 24 in. P1 and P2 do not need a footing: the brick wall is the footing, but its old lime mortar and cracks (report) mean a steel plate at least as wide as shown, or a concrete pad the engineer designs.",
              "Footings are poured BEFORE the old wall above comes out, and cured (7 days minimum, engineer's call). The slab is saw-cut and patched; the basement's dimple mat and moisture notes (D-101) are run over the patch."]:
        y = cx.para(bg, .7, y, t, 150, fs=5.4, lh=.13, gap=.05, bullet="•")
    # ---- the P1 / P2 stack, drawn (right of the tables)
    bc = {r["tag"]: r for r in beam_calc()}; pc = {p["id"]: p for p in post_calc()}
    bg.text(10.45, 8.3, "P1 / P2: ONE POST STACK, ATTIC TO BRICK", fontsize=6.6, fontweight="bold", color=INK, va="center")
    cxp = 11.45
    bg.add_patch(Rectangle((10.5, 1.2), 2.4, .8, fc="#e8d6c4", ec=INK, lw=.6, hatch="xxx")); bg.text(11.7, .98, "basement north wall: brick", fontsize=4.8, ha="center", va="center")
    bg.add_patch(Rectangle((cxp - .5, 2.0), 1.0, .06, fc=INK, ec=INK)); bg.text(cxp + .6, 2.12, "steel bearing plate", fontsize=4.4, va="center")
    for yy, lab in ((2.1, "first-floor framing (bears on the wall)"), (4.6, "B-1, in the 2nd-floor floor framing"), (7.2, "B-2, in the attic floor framing")):
        if yy == 2.1:                                                           # the floor framing runs up to the post, not through it
            yy = 2.25
            bg.add_patch(Rectangle((10.5, yy), cxp - .08 - 10.5, .3, fc="#d9b98b", ec=d.STRC, lw=.8)); bg.add_patch(Rectangle((cxp + .08, yy), 12.9 - cxp - .08, .3, fc="#d9b98b", ec=d.STRC, lw=.8))
        else:                                                                   # the beam ends AT the post and bears on it; the joists run on past, lighter
            bg.add_patch(Rectangle((10.5, yy), cxp - .08 - 10.5, .3, fc="#d9b98b", ec=d.STRC, lw=.8)); bg.add_patch(Rectangle((cxp + .08, yy), 12.9 - cxp - .08, .3, fc="#efe3d0", ec=d.STRC, lw=.5))
        bg.text(cxp + .15, yy + .5, lab, fontsize=4.8, color=d.STRC, fontweight="bold", va="center")
    bg.add_patch(Rectangle((cxp - .08, 2.06), .16, 5.35, fc="#efe3c8", ec=INK, lw=.6))
    for yy, lab in ((7.2, f"{bc['B-2']['R'] / 1000:.1f} k, B-2"), (4.6, f"{bc['B-1']['R'] / 1000:.1f} k, B-1")):       # the reaction arrives from the beam's end, onto the post
        bg.annotate("", xy=(cxp - .3, yy - .02), xytext=(cxp - .3, yy + .45), arrowprops=dict(arrowstyle="-|>", lw=.9, color=RED)); bg.text(cxp - .4, yy - .17, lab, fontsize=4.8, color=RED, ha="right", va="center")
    bg.annotate("", xy=(cxp - .3, 2.1), xytext=(cxp - .3, 3.3), arrowprops=dict(arrowstyle="-|>", lw=.9, color=RED))
    bg.text(cxp - .4, 2.95, f"{pc['P1']['P'] / 1000:.1f} k down the stack\nto the plate on the brick", fontsize=4.8, color=RED, ha="right", va="center")
    bg.text(10.5, .7, "Each stack is continuous: no post on a joist, no framing cut for it.", fontsize=4.8, color=INK, va="center")
    # ---- what to price
    yy = 9.75; bg.text(10.45, yy, "PRICE IN TWO PARTS", fontsize=6.6, fontweight="bold", color=INK, va="center")
    yy = cx.para(bg, 10.45, yy - .22, "NEEDED ON THE ASSUMED FRAMING: B-1, B-2, P1, P2 with their plates, the shoring and the floor-opening framing.", 56, fs=5.4, lh=.13, gap=.04)
    yy = cx.para(bg, 10.45, yy, "ONLY IF THE OLD LIVING-ROOM WALL ABOVE BEARS (engineer): B-3, P3, P4 (one footing).", 56, fs=5.4, lh=.13, gap=.04)
    cx.para(bg, 10.45, yy - .06, "NOT DRAWN, NOT PRICED: the contingency B-4, P5, P6 (the note under the posts table).", 56, fs=5.4, lh=.13, gap=.04, col=BRN)
    cx.save(fig, number, pdf)


# ------------------------------------------------------------------------------------------------ S-202
def detail_sheet(pdf):
    number = "S-202"
    notes = [("Read with", ["S-001 (rules for every trade), S-201 (loads)."]), ("This sheet", ["Typical details. Diagrams, not shop drawings:", "the engineer sizes and the carpenter follows."])]
    fig, bg = cx.sheet(number, "Framing details", "Front building · all levels", notes, scale="Not to scale · on 11 x 17")
    cx.head(bg, "Framing details", "Six typical conditions. Sizes are preliminary: the engineer's drawings govern.")
    for i, (title, fn) in enumerate([("D1  FLUSH BEAM IN HANGERS", d1), ("D2  POST UNDER A BEAM, ON A FOOTING", d2), ("D3  PARTITION ALONG THE JOISTS", d3),
                                      ("D4  FLOOR OPENING WHERE THE CHIMNEY CAME OUT", d4), ("D5  SISTERING A CRACKED JOIST", d5), ("D6  HOLES AND NOTCHES IN JOISTS", d6)]):
        col, row = i % 3, i // 3
        x0 = .8 + col * 4.15; y0 = 9.6 - row * 4.45
        bg.add_patch(Rectangle((x0 - .1, y0 - 4.05), 3.95, 4.15, fill=False, ec="#c9ced4", lw=.6))
        bg.text(x0 + .05, y0 - .08, title, fontsize=6.4, fontweight="bold", color=INK, va="center")
        fn(bg, x0 + .15, y0 - 3.95)
    cx.save(fig, number, pdf)


def _t(bg, x, y, s, fs=4.8, ha="left", col=INK, **k):
    bg.text(x, y, s, fontsize=fs, color=col, ha=ha, va="center", **k)


def _wood(bg, x, y, w, h, fc="#efe3c8"):
    bg.add_patch(Rectangle((x, y), w, h, fc=fc, ec=INK, lw=.5))


def d1(bg, x, y):                                     # section along the joists at a flush beam: the joists butt the beam, same depth
    _wood(bg, x + .1, y + 1.7, 1.2, .8); _wood(bg, x + 1.8, y + 1.7, 1.2, .8)
    bg.add_patch(Rectangle((x + 1.3, y + 1.7), .5, .8, fc="#d9b98b", ec=d.STRC, lw=1.0)); _t(bg, x + 1.55, y + 2.7, "LVL beam", ha="center", col=d.STRC)
    for xx, sg in ((1.3, -1), (1.8, 1)):                                              # face-mount hangers
        bg.plot([x + xx, x + xx, x + xx + sg * .22], [y + 2.3, y + 1.9, y + 1.9], color=INK, lw=1.3)
    _t(bg, x + .1, y + 1.45, "joist", fs=4.4, col=GREY); _t(bg, x + 2.55, y + 1.45, "joist", fs=4.4, col=GREY); _t(bg, x + 1.55, y + 1.45, "hangers", ha="center", fs=4.4, col=GREY)
    _t(bg, x + .1, y + .6, "Beam flush with the joists' top and bottom: the ceiling stays\nflat. Joists hang from the beam in face-mount hangers\n(size for joist and load, nails in every hole). The beam\nbears on a post at each end, never on a notch or a pipe.\nNo hole, notch or cut in the beam: ducts, pipes and wires\ngo under or around it (the layout set is checked for this).", fs=4.6)


def d2(bg, x, y):
    bg.add_patch(Rectangle((x + .3, y + 2.2), 1.6, .35, fc="#d9b98b", ec=d.STRC, lw=.9)); _t(bg, x + 1.1, y + 2.75, "LVL beam", ha="center", col=d.STRC)
    bg.add_patch(Rectangle((x + .95, y + .85), .3, 1.35, fc="#efe3c8", ec=INK, lw=.6)); _t(bg, x + 1.5, y + 1.55, "post (stud pack\nor solid, engineer)", fs=4.4)
    bg.add_patch(Rectangle((x + .8, y + 2.15), .6, .06, fc=INK, ec=INK)); bg.add_patch(Rectangle((x + .8, y + .8), .6, .06, fc=INK, ec=INK))
    bg.add_patch(Rectangle((x + .4, y + .15), 1.4, .55, fc="#cfcfcf", ec=INK, lw=.6, hatch="..")); _t(bg, x + 2.0, y + .42, "footing 24 x 24 x 12\nmin. (S-201), rebar\nper engineer", fs=4.4)
    _t(bg, x + 2.05, y + 2.4, "steel post cap\n(beam to post)", fs=4.4); _t(bg, x + 2.05, y + .95, "steel base plate\nanchored, set on\nnon-shrink grout", fs=4.4)
    _t(bg, x + .1, y + 3.45, "Stack the posts: the post under a beam\nlines up with the post below it, down to\nthe footing. On brick (P1, P2) the plate\nspreads the load: size from S-201.", fs=5.0, col=INK)


def d3(bg, x, y):                                     # section ACROSS the joists, a partition parallel to them
    for xx in (.2, .7, 1.2, 1.9, 2.4):                                                  # joist ends: 2 x 10
        _wood(bg, x + xx, y + 1.0, .2, .95)
    _wood(bg, x + 1.4, y + 1.0, .2, .95, "#d9b98b"); _t(bg, x + 1.5, y + .82, "doubled joist", ha="center", fs=4.4, col=RED)
    bg.add_patch(Rectangle((x + .15, y + 1.95), 2.5, .1, fc="#cfa86a", ec=INK, lw=.4)); _t(bg, x + 2.7, y + 2.0, "subfloor", fs=4.2)
    _wood(bg, x + 1.1, y + 2.05, .9, .1, "#e8d9b5"); _wood(bg, x + 1.5, y + 2.15, .1, .55, "#efe3c8")
    _t(bg, x + 1.55, y + 2.9, "partition: plate on the subfloor\nover the doubled joist", ha="center", fs=4.4)
    _t(bg, x + .1, y + .4, "Where a partition falls on a joist line, DOUBLE the joist. Between joists, 2 x 10 blocking at 24 in.\nbetween the two nearest. Bearing walls: a wall or beam directly below (S-102 shows each, amber\ntags). Wet walls (tubs) always get the doubled joist.", fs=4.6)


def d4(bg, x, y):                                     # plan of the floor framing round a hole
    bg.add_patch(Rectangle((x + .2, y + 1.0), 2.8, 2.0, fill=False, ec=INK, lw=.4))
    for xx in (.3, .8, 2.45, 2.9): bg.plot([x + xx, x + xx], [y + 1.0, y + 3.0], color="#8a8a8a", lw=.8)
    for xx in (1.25, 1.35, 2.0, 2.1): bg.plot([x + xx, x + xx], [y + 1.0, y + 3.0], color=d.STRC, lw=.9)
    bg.add_patch(Rectangle((x + 1.35, y + 1.7), .65, .8, fc="#f6c9c4", ec=RED, lw=.6, hatch="////"))
    for yy in (1.7, 2.5): bg.add_patch(Rectangle((x + 1.35, y + yy - .04), .65, .08, fc="#d9b98b", ec=INK, lw=.5))
    _t(bg, x + 1.68, y + 2.1, "old\nhole", ha="center", fs=4.4, col=RED, linespacing=1.0)
    _t(bg, x + 2.2, y + 1.6, "double header", fs=4.4, col=d.STRC); _t(bg, x + .25, y + 3.2, "double trimmer joists each side", fs=4.4, col=d.STRC)
    _t(bg, x + .1, y + .55, "Cut joists end on a DOUBLE HEADER in hangers; the trimmers each side are doubled. Infill the old hole\nwith subfloor (3/4 in., glued and screwed); same on every floor. The slab hole is patched with\nconcrete to the slab's level and the moisture layers carried over it (D-101).", fs=4.6)


def d5(bg, x, y):                                     # elevation of a joist with a sister lapped over the damage
    _wood(bg, x + .2, y + 2.0, 2.6, .5, "#e6d4a8"); bg.plot([x + 1.35, x + 1.5, x + 1.3, x + 1.5], [y + 2.5, y + 2.3, y + 2.2, y + 2.0], color=RED, lw=.9)
    _t(bg, x + 1.5, y + 2.7, "crack / split / insect damage", ha="center", fs=4.4, col=RED)
    bg.add_patch(Rectangle((x + .75, y + 1.9), 1.5, .5, fc="#f3e8c9", ec=INK, lw=.6, zorder=3))
    for xx in (.9, 1.2, 1.5, 1.8, 2.1): bg.plot([x + xx, x + xx], [y + 1.95, y + 2.35], color=INK, lw=.6, ls=(0, (2, 2)), zorder=4)
    _t(bg, x + 1.5, y + 1.65, "sister (same depth), 3 ft past the damage each way", ha="center", fs=4.4)
    _t(bg, x + .1, y + .55, "Sister each side of a damaged joist (one side if only one can be reached); cut out what is rotted or eaten.\nGlue and nail, two rows of 16d at 12 in., staggered, or the bolts the engineer specifies; bear on the wall\nor beam at both ends where the damage is near a bearing. Treat the wood (pest control) first.", fs=4.6)


def d6(bg, x, y):
    _wood(bg, x + .3, y + 1.4, 2.4, 1.3, "#f3e8c9")
    bg.add_patch(Circle((x + 1.1, y + 2.05), .21, fc="white", ec=INK, lw=.7)); _t(bg, x + 1.1, y + 1.55, "hole: 3 in. max\n(2 x 10)", ha="center", fs=4.2)
    bg.plot([x + .3, x + .3], [y + 2.7, y + 1.4], color=INK); bg.plot([x + 2.7, x + 2.7], [y + 2.7, y + 1.4], color=INK)
    bg.add_patch(Rectangle((x + 2.0, y + 2.49), .35, .21, fc="white", ec=INK, lw=.7)); _t(bg, x + 2.1, y + 3.0, "notch: 1-1/2 in. max\nnot in the middle third", ha="center", fs=4.2)
    bg.annotate("", xy=(x + .15, y + 2.7), xytext=(x + .15, y + 2.42), arrowprops=dict(arrowstyle="<->", lw=.5)); _t(bg, x + .1, y + 3.0, "2 in. min. to the edge", fs=4.2)
    _t(bg, x + .1, y + .75, "IRC R502.8: a hole no wider than 1/3 of the depth (3 in. in a 2 x 10), its edge at least 2 in. from the\ntop and bottom, no hole in a notch. A notch no deeper than 1/6 of the depth, never in the middle\nthird of the span; 1/4 at the end. The mechanical, plumbing and electrical sheets keep to this: a\nlarger hole needs the engineer's OK.", fs=4.6)


SHEETS = [("S-001", notes_sheet)] + [(NUM[fl], (lambda pdf, fl=fl: plan_sheet(pdf, fl))) for fl in ("B", "1", "2")] + [("S-201", calc_sheet), ("S-202", detail_sheet)]


def main():
    setup()
    cx.run(SHEETS, os.path.join(d.HERE, "drawings", "441-Baird_Structure_Draft.pdf"), "S")


if __name__ == "__main__":
    if "calc" in sys.argv:
        for r in beam_calc(): print(r["tag"], f"L {r['L']:.2f} w {r['w']:.0f} M {r['M']:.0f}/{r['Mcap']:.0f} V {r['V']:.0f}/{r['Vcap']:.0f} L/{r['lim']:.0f} used {r['ratio']:.2f}")
        for p in post_calc(): print(p["id"], f"{p['P']:.0f} lb", p["land"])
    else:
        main()
