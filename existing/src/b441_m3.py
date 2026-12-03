"""441 Baird St: the mechanical set's picture sheets (called from b441_m.py, which passes itself in as m).

MB-401  the two stacked mech. closets drawn as built: a plan of each
MB-402  the section through both closets, and the same thing in 3D (cut open)
MB-501  3D: the two condensers under the deck

The 3D pictures themselves are modelled in b441_m4.py and rendered by r3d.py. Everything is drawn from the same numbers as the plans
(b441_mr.py): nothing here is placed by eye. Drawn frame: x west, y south, z up (ft over the first floor)."""
import math

import numpy as np
from matplotlib.patches import Circle, Polygon as MPoly

import b441_mq as mq
import b441_mr as mr
from common import INK, GREY

WOOD, WOOD_E = "#ead9b6", "#8a6a3a"
GYP, GYP_E = "#f1f2f4", "#8d949c"
STEEL, STEEL_E = "#e3e6ea", "#4a4f57"
EARTH, EARTH_E = "#ddd3bd", "#b9ad92"
PVC_F = "#fbfbf8"
F2Z = 9.0                                            # the second floor over the first (8'-0" ceiling + the 1 ft floor)


def rf(y):
    """The roof's underside over the first floor (ft)."""
    return F2Z + mr.roof2(y)


# ---------------------------------------------------------------------------------------------- the condensers under the deck
def iso_sheet(pdf, m):
    B = m.bay(); u1 = B["units"]["1"]
    notes = [("This sheet", ["The two condensers under the deck in", "3D, for the installer. Drawn from the", "same numbers as MB-201 and MB-202:", "measure from those."]),
             ("The view", ["The yard between 441 and 390, seen", "from over 390's roof, looking south-east.", "390 itself is left out. The deck is drawn", "as glass so the units show."]),
             ("The ground", ["From the county's LiDAR: good to", "about a foot. Survey before setting the", "pads."]),
             ("No grate", ["Two units move about 4,700 CFM. The", "bay's two open ends pass that at a slow", "drift (MB-201). Keep both ends open:", "no skirting, no lattice, and gapped",
                           "deck boards, not a solid surface."])]
    fig, bg = m.sheet("MB-501", "3D: the condensers under the deck", "North yard · under the deck, between 441 and 390", notes, scale="3D view: not to scale · measure from MB-201")
    m.head(bg, "The two condensers under the deck, in 3D", "North side of 441, between 441 and 390. AC-1 serves Apt A (first floor + basement); AC-2 serves Apt B (second floor).")
    import b441_m4
    b441_m4.bay(bg, m, .7, 2.5, 13.2, 9.85)
    y = 2.2; x = .7
    m.h2(bg, x, y, "WHAT TO TAKE FROM THIS VIEW", 6.2); y -= .2
    for t in [f"The deck is at the second floor, so its framing is about {u1['clear']:.0f} ft over the ground at the wall: the units fit under it with no digging.",
              "No grate or slat panel over the units: their fans blow north and the warm air drifts out of the bay's two open ends. Keep both ends open (no skirting, no lattice).",
              "Each line set leaves its kitchen's north wall, drops down the recess wall and runs in one cover along the foot of the walls. Nothing crosses the yard.",
              "The shutoffs D-1 and D-2 are on the recess wall in the open pocket, in sight of both units. 390's three units stay in the pocket, 12 ft away."]:
        y = m.para(bg, x, y, "• " + t, 200, fs=5.0, lh=.135) - .04
    m.sx.save(fig, "MB-501", pdf, dpi=b441_m4.r3d.DPI)


# ---------------------------------------------------------------------------------------------- the closets' plans and section
def _x_box(bg, P, a, b, c, d_, fc="#e2c999", ec=WOOD_E, lw=.35, z=5):
    """A piece of lumber cut by the section: a rectangle with its two diagonals."""
    (x0, y0), (x1, y1) = P(a, b), P(c, d_)
    bg.add_patch(MPoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    bg.plot([x0, x1], [y0, y1], color=ec, lw=lw * .7, zorder=z + .01); bg.plot([x0, x1], [y1, y0], color=ec, lw=lw * .7, zorder=z + .01)


def closet_plan(bg, m, k, px, py, s, win):
    """One mech. closet in plan at s in. per ft (north down, like the floor plans), drawn as it is built: framed walls, the furnace cabinet, the
    tank in its pan, each pipe at its real width, the bifolds open. Labels to the right."""
    from shapely.geometry import LineString, Point, box
    from shapely.ops import unary_union
    SUP, RET, PVC, LS = m.SUP, m.RET, m.PVC, m.LS; D = m.D; fl = k
    xa, ya, xb, yb = win; W = box(*win); w = (xb - xa) * s; hgt = (yb - ya) * s
    P = lambda x, y: (px + (x - xa) * s, py + (y - ya) * s)
    def poly(g, **kw):
        g = g.intersection(W)
        for q in (g.geoms if hasattr(g, "geoms") else [g]):
            if q.geom_type == "Polygon" and not q.is_empty:
                kw2 = dict(kw); bg.add_patch(MPoly([P(*c_) for c_ in q.exterior.coords], closed=True, **kw2))
    def line(pts, **kw): bg.plot([P(*q)[0] for q in pts], [P(*q)[1] for q in pts], **kw)
    def circ(c_, r, **kw): bg.add_patch(Circle(P(*c_), r * s, **kw))
    def txt(x, y, t, fs=4.0, col=INK, rot=0, ha="center", bold=False, z=12):
        bg.text(*P(x, y), t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot, fontweight="bold" if bold else "normal", linespacing=1.1, zorder=z, path_effects=m.HALO)
    bg.add_patch(MPoly([P(xa, ya), P(xb, ya), P(xb, yb), P(xa, yb)], closed=True, fc="#fcfcfa", ec="#c8ccd2", lw=.4, zorder=1))
    c = mr.CLOSET; f = mr.FURN[k]; wh = mr.WH[k]; ch = mr.CHASE; T = mr.T
    # walls: gypsum both faces, the stud space between
    L = mq.layout(fl); walls = mr.wall_shape(fl)
    gaps = [box(w0 - .2, a0, w0 + .2, a1) if ax_ == "v" else box(a0, w0 - .2, a1, w0 + .2) for ax_, w0, a0, a1, *_ in L["bifolds"] + L["pair"] + L["doors"]]
    walls = walls.difference(unary_union(gaps))
    poly(walls, fc="#f4f4f1", ec="#5b6168", lw=.6, zorder=3); poly(walls.buffer(-.052, join_style=2), fc="#eadfc4", ec="#b9ad92", lw=.25, zorder=3.1)
    for jx in mr.joist_xs():
        if xa < jx < xb: line([(jx, ya), (jx, yb)], color="#c9a971", lw=.4, ls=(0, (5, 3)), zorder=2)
    for sv in mr.SERVICE: poly(sv, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5)), zorder=2.5)
    # the chase: 2x2 framing and gypsum on three sides, the closet's back wall behind
    ci = mr.CHASE_IN; ring = box(*ch).difference(box(*ci))
    poly(ring, fc="#f4f4f1", ec="#5b6168", lw=.5, zorder=4, hatch="/////"); poly(box(*ci), fc="white", ec="#9aa1a9", lw=.3, zorder=4.1)
    # the furnace cabinet (14 in. wide, 29-1/2 in. deep), its front to the hall
    poly(box(*f), fc="#e9ebee", ec=STEEL_E, lw=.9, zorder=5)
    poly(box(f[0], f[1], f[0] + .12, f[3]), fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=5.1)                    # the door panel's edge
    line([(f[0] + .12, f[1] + .1), (f[0] + .12, f[3] - .1)], color=STEEL_E, lw=.3, zorder=5.2)
    op = box(*(mr.F1_OPENING if k == "1" else mr.F2_OPENING)); poly(op, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.3)
    line([(op.bounds[0], op.bounds[1]), (op.bounds[2], op.bounds[3])], color=SUP, lw=.3, zorder=5.3); line([(op.bounds[0], op.bounds[3]), (op.bounds[2], op.bounds[1])], color=SUP, lw=.3, zorder=5.3)
    # the water heater: pan, jacket, tank, the blower on top, the gas valve to the hall, hot and cold
    circ(wh, mr.PAN_R, fc="#eef3f8", ec="#3f7fbf", lw=.7, zorder=4.5); circ(wh, mr.PAN_R - .04, fc="none", ec="#3f7fbf", lw=.3, zorder=4.6)
    circ(wh, mr.WH_R, fc="#f4f4f1", ec=STEEL_E, lw=.9, zorder=5); circ(wh, mr.WH_R - .12, fc="none", ec="#9aa1a9", lw=.35, zorder=5.1)
    poly(box(wh[0] - .38, wh[1] - .32, wh[0] + .38, wh[1] + .32), fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=5.2)
    poly(box(wh[0] - mr.WH_R - .22, wh[1] - .16, wh[0] - mr.WH_R + .02, wh[1] + .16), fc="#b8bec6", ec=STEEL_E, lw=.5, zorder=5.2)
    for dx, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")): circ((wh[0] + dx, wh[1] - .55), .045, fc=col, ec=col, lw=.3, zorder=5.4)
    circ((wh[0] - .55, wh[1] + mr.WH_R - .05), .04, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=5.4)
    if k == "1":
        poly(box(*mr.KSTACK), fc=m.SUPF, ec=SUP, lw=.7, zorder=5); kb = mr.KSTACK
        line([(kb[0], kb[1]), (kb[2], kb[3])], color=SUP, lw=.3, zorder=5.1); line([(kb[0], kb[3]), (kb[2], kb[1])], color=SUP, lw=.3, zorder=5.1)
        for a_, b_ in mr.R1B_BAYS:
            poly(box(a_, mr.R1B_WALL[0], b_, mr.R1B_WALL[1]), fc="#dbe8f4", ec=RET, lw=.6, zorder=5)
            line([(a_, mr.R1B_WALL[0]), (b_, mr.R1B_WALL[1])], color=RET, lw=.3, zorder=5.1); line([(a_, mr.R1B_WALL[1]), (b_, mr.R1B_WALL[0])], color=RET, lw=.3, zorder=5.1)
    else:
        plat = box(c[0], mr.R2_PLAT_Y, f[2], c[3]).difference(box(*ch)).difference(box(*f))
        poly(plat, fc="#e6eff8", ec=RET, lw=.5, zorder=3.5)
    # the pipes at their real width, each with its centre line; risers as rings
    for v in D["vent"]:
        wv = mr.OD[v["dia"]] / 12; ex = v["kind"] == "exhaust"
        if v["fl"] == fl:
            poly(mr.band(v["path"], wv), fc="#bfe0da" if ex else "white", ec=PVC, lw=.55, zorder=6)
            line(v["path"], color=PVC, lw=.25, ls=(0, (6, 2, 1, 2)), zorder=6.1)
        if v["fl"] == fl or v["unit"] == "1":
            circ(v["riser"], wv / 2, fc="#bfe0da" if ex else "white", ec=PVC, lw=.7, zorder=6.2); circ(v["riser"], wv / 2 - .022, fc="none", ec=PVC, lw=.25, zorder=6.3)
            if v["unit"] == "1" and fl == "2": circ(v["riser"], wv / 2 + .05, fc="none", ec=m.RATED, lw=.6, zorder=6.3)
    poly(box(*mr.LINES2), fc="#3f7fbf", ec="#2b5c8f", lw=.3, zorder=6)
    if k == "2":
        for kt in D["kits"]: circ(kt["term"], mr.KIT_OD[kt["dia"]] / 24, fc="none", ec=PVC, lw=.5, ls=(0, (2, 1)), zorder=6.4)
    # the line set, the return grille, the bifolds
    lc = mr.LS_CLOSET; line(lc, color=LS, lw=1.0, ls=(0, (1, 1.2)), zorder=6.6); circ(lc[0], .06, fc="white", ec=LS, lw=.7, zorder=6.7)
    rt = next(r for r in D["rets"] if r["fl"] == fl); xw = c[0] - T / 2; g0, g1 = rt["at"] - rt["w"] / 2, rt["at"] + rt["w"] / 2
    poly(box(xw - T / 2 - .04, g0, xw - T / 2 + .1, g1), fc="white", ec=RET, lw=.8, zorder=7, ls=(0, (3, 1.5)) if rt["high"] else "-")
    for i in range(1, 8): line([(xw - T / 2 - .04, g0 + (g1 - g0) * i / 8), (xw - T / 2 + .1, g0 + (g1 - g0) * i / 8)], color=RET, lw=.25, zorder=7.1)
    a0, a1 = mr.MDOOR; pw = (a1 - a0) / 4; th = math.radians(68)
    line([(xw, a0), (xw, a1)], color="#8d949c", lw=.3, ls=(0, (2, 2)), zorder=4)                              # the track
    for ys_, sg in ((a0, 1), (a1, -1)):
        p0 = (xw, ys_); p1 = (xw - pw * math.sin(th), ys_ + sg * pw * math.cos(th)); p2 = (xw, ys_ + sg * 2 * pw * math.cos(th))
        for a_, b_ in ((p0, p1), (p1, p2)): poly(LineString([a_, b_]).buffer(.057, cap_style=2), fc="#efe6d4", ec=WOOD_E, lw=.5, zorder=7.5)
    # names inside the things
    fx = (f[0] + f[2]) / 2 + .1; fy = (f[1] + f[3]) / 2
    txt((f[0] + op.bounds[0]) / 2 + .06, fy, f"F-{k}", fs=5.0, col=SUP, bold=True)
    txt(wh[0] + .53, wh[1] + .12, f"WH-{k}", fs=4.2, col=INK, bold=True)
    txt(xa + .12, yb - .14, "HALL", fs=3.8, col=GREY, ha="left"); txt(21.74, ya + .1, "KITCHEN", fs=3.8, col=GREY); txt(xa + .12, 20.4, "BEDROOM 2", fs=3.8, col=GREY, ha="left")
    txt(xb - .19, ya + .1, "BATH 2", fs=3.8, col=GREY, ha="right")
    # dimensions: along the back wall (west, right) and across the furnace (south, top)
    def dim_v(x, y0, y1, t, side=1):
        line([(x, y0), (x, y1)], color="#333", lw=.35, zorder=9)
        for q in (y0, y1): bg.plot([P(x, q)[0] - .035, P(x, q)[0] + .035], [P(x, q)[1] - .035, P(x, q)[1] + .035], color="#333", lw=.55, zorder=9)
        bg.text(P(x, 0)[0] + .06 * side, P(0, (y0 + y1) / 2)[1], t, fontsize=3.6, rotation=90, ha="center", va="center", color=INK, zorder=12, path_effects=m.HALO)
    def dim_h(y, x0_, x1_, t, up=1):
        line([(x0_, y), (x1_, y)], color="#333", lw=.35, zorder=9)
        for q in (x0_, x1_): bg.plot([P(q, y)[0] - .035, P(q, y)[0] + .035], [P(q, y)[1] - .035, P(q, y)[1] + .035], color="#333", lw=.55, zorder=9)
        bg.text(P((x0_ + x1_) / 2, 0)[0], P(0, y)[1] + .06 * up, t, fontsize=3.6, ha="center", va="center", color=INK, zorder=12, path_effects=m.HALO)
    xd = c[2] + T + .13
    for y0_, y1_ in ((c[1], ch[1]), (ch[1], ch[3]), (f[1], f[3])): dim_v(xd, y0_, y1_, m.ftin(y1_ - y0_), side=-1)   # the text on the wall's side: a joist line runs just past the dimension
    yd = c[3] + T + .16
    dim_h(yd, f[0], f[2], m.ftin(f[2] - f[0]) + " furnace"); dim_h(yd + .29, c[0], c[2], m.ftin(c[2] - c[0]) + " inside")
    return P


def closet_section2(bg, m, bx, by, s, YN, YS, zb, ztop):
    """The section through both closets looking west, at s in. per ft, drawn as it is built: framing cut, the furnaces' fronts, the tanks,
    each pipe at its width, the kits and their boots."""
    SUP, SUPF, RET, PVC, LS, RATED = m.SUP, m.SUPF, m.RET, m.PVC, m.LS, m.RATED
    S = lambda y, z: (bx + (YS - y) * s, by + (z - zb) * s)
    def R(y0, z0, y1, z1, **kw):
        (a, b), (c_, d_) = S(y0, z0), S(y1, z1); bg.add_patch(MPoly([(a, b), (c_, b), (c_, d_), (a, d_)], closed=True, **kw))
    def ln(pts, **kw): bg.plot([S(*q)[0] for q in pts], [S(*q)[1] for q in pts], **kw)
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    c = mr.CLOSET; ch = mr.CHASE; T = mr.T; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; C2z = F2Z + mr.C2
    # ---- the closets' back wall (beyond), light
    for z0 in (0.0, F2Z): R(c[1], z0, c[3], z0 + 8.0, fc="#fbfaf6", ec="none", zorder=1)
    # ---- floors: a joist seen from its side (they run north-south, assumed), the subfloor on it, gypsum under where there is a ceiling
    def floor(z0, z1, gyp=False, rated=False):
        R(YN, z0 + (.1 if gyp else 0), YS, z1 - .0625, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3)
        for i in (1, 2, 3): ln([(YN, z0 + (z1 - z0) * i / 4 + .03), (YS, z0 + (z1 - z0) * i / 4)], color="#dcc79c", lw=.25, zorder=3.1)       # the grain
        R(YN, z1 - .0625, YS, z1, fc="#d8c08f", ec=WOOD_E, lw=.35, zorder=3.2)
        if gyp: R(YN, z0, YS, z0 + .1, fc="#f6dde3" if rated else "#f4f4f1", ec=RATED if rated else GYP_E, lw=.4, zorder=3.2)
        if rated:
            (a, b), (c_, d_) = S(YN, z0), S(YS, z1)
            bg.add_patch(MPoly([(a, b), (c_, b), (c_, d_), (a, d_)], closed=True, fc="none", ec=RATED, lw=.9, ls=(0, (4, 1.5)), zorder=3.4))
    floor(-1.0, 0.0); floor(8.0, F2Z, gyp=True, rated=True)
    R(YN, C2z, YS, C2z + .05, fc="#f4f4f1", ec=GYP_E, lw=.35, zorder=3.2); R(YN, C2z + .05, YS, C2z + .6, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3)
    # attic insulation: loose fill, drawn as a soft scalloped band
    ys = np.linspace(mr.GABLE["y0"] + .4, YS, 60)
    top = [(y, min(C2z + .6 + 1.05 + .07 * math.sin(y * 9), F2Z + mr.roof2(y) - .05)) for y in ys]
    bg.add_patch(MPoly([S(ys[0], C2z + .6)] + [S(*q) for q in top] + [S(YS, C2z + .6)], closed=True, fc="#fbf1c9", ec="#d1b65a", lw=.3, zorder=2.5))
    # ---- the roof: rafter, sheathing and shingles, 6/12 (assumed)
    rfz = lambda y: F2Z + mr.roof2(y); yr = [y for y in np.linspace(mr.GABLE["y0"] - .9, YS, 40)]; rr = lambda y: C2z + mr.GABLE["pitch"] * min(y - mr.GABLE["y0"], mr.GABLE["y1"] - y)
    bg.add_patch(MPoly([S(y, rr(y)) for y in yr] + [S(y, rr(y) + mr.ROOF_T - .08) for y in yr[::-1]], closed=True, fc=WOOD, ec=WOOD_E, lw=.4, zorder=3))
    bg.add_patch(MPoly([S(y, rr(y) + mr.ROOF_T - .08) for y in yr] + [S(y, rr(y) + mr.ROOF_T) for y in yr[::-1]], closed=True, fc="#5b6168", ec="#2c3036", lw=.3, zorder=3.1))
    # ---- the closets' north and south walls, cut: plates with a cross, the stud space, gypsum each face
    def wall(y0, z0, z1):
        R(y0, z0, y0 + T, z1, fc="#f4f4f1", ec="#5b6168", lw=.5, zorder=4); R(y0 + .052, z0, y0 + T - .052, z1, fc="#eadfc4", ec="#b9ad92", lw=.25, zorder=4.1)
        _x_box(bg, S, y0 + .052, z0, y0 + T - .052, z0 + .125, z=4.2)
        for a in (z1 - .25, z1 - .125): _x_box(bg, S, y0 + .052, a, y0 + T - .052, a + .125, z=4.2)
    for z0 in (0.0, F2Z): wall(c[1] - T, z0, z0 + 8.0); wall(c[3], z0, z0 + 8.0)
    # ---- the chase at the back (its gypsum face seen through), both floors
    for z0 in (0.0, F2Z): R(ch[1], z0, ch[3], z0 + 8.0, fc="#eef2f1", ec="#7d8a8a", lw=.45, ls=(0, (4, 2)), zorder=2)
    # ---- the basement plenum under F-1 and the trunk leaving toward the viewer
    zp = -1.0 - mr.PLEN1_D / 12; R(mr.PLEN1[1], zp, mr.PLEN1[3], -1.0, fc=SUPF, ec=SUP, lw=.7, zorder=5)
    ty = mr.TRUNK["B"][0][1]; tw = mr.TRUNK_W["B"] / 2; R(ty - tw, zp + .03, ty + tw, -1.03, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.1)
    ln([(ty - tw, zp + .03), (ty + tw, -1.03)], color=SUP, lw=.3, zorder=5.2); ln([(ty - tw, -1.03), (ty + tw, zp + .03)], color=SUP, lw=.3, zorder=5.2)
    R(mr.F1_OPENING[1], -1.0, mr.F1_OPENING[3], 0.0, fc=SUPF, ec=SUP, lw=.5, zorder=5)
    # ---- a furnace's front: cabinet, two door panels, louvres, the plate
    def furnace(z0, z1):
        R(f[1], z0, f[3], z1, fc="#e9ebee", ec=STEEL_E, lw=.8, zorder=6); zm = z0 + (z1 - z0) * .52
        R(f[1] + .06, z0 + .06, f[3] - .06, zm - .03, fc="#f1f2f4", ec=STEEL_E, lw=.35, zorder=6.1); R(f[1] + .06, zm + .03, f[3] - .06, z1 - .06, fc="#f1f2f4", ec=STEEL_E, lw=.35, zorder=6.1)
        for i in range(6): ln([(f[1] + .2, z0 + .2 + i * .08), (f[3] - .2, z0 + .2 + i * .08)], color="#7a8088", lw=.3, zorder=6.2)
        R(f[1] + .3, zm + .3, f[3] - .3, zm + .55, fc="#cfd3d8", ec=STEEL_E, lw=.3, zorder=6.2)
    def coil(z0, z1):
        R(f[1], z0, f[3], z1, fc="#dfe9f3", ec=STEEL_E, lw=.8, zorder=6); R(f[1] + .08, z0 + .08, f[3] - .08, z1 - .08, fc="#eaf1f8", ec=STEEL_E, lw=.3, zorder=6.1)
        ym = (f[1] + f[3]) / 2; ln([(f[1] + .16, z0 + .2), (ym, z1 - .2), (f[3] - .16, z0 + .2)], color="#6b93b8", lw=.6, zorder=6.2)          # the A-coil inside
        for dz in (.35, .6): bg.add_patch(Circle(S(f[1] + .2, z0 + dz), .016, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=6.3))
    def heater(z0):
        y = wh[1]; r = mr.WH_R
        R(y - mr.PAN_R, z0, y + mr.PAN_R, z0 + .17, fc="#eef3f8", ec="#3f7fbf", lw=.6, zorder=6)
        R(y - r + .12, z0 + .02, y + r - .12, z0 + .5, fc="#8d949c", ec=STEEL_E, lw=.4, zorder=6.1)
        from matplotlib.patches import FancyBboxPatch
        (a, b), (c_, d_) = S(y + r, z0 + .5), S(y - r, z0 + 5.0)
        bg.add_patch(FancyBboxPatch((a + .03, b), c_ - a - .06, d_ - b, boxstyle="round,pad=0,rounding_size=0.05", fc="#f4f4f1", ec=STEEL_E, lw=.8, zorder=6.2, mutation_aspect=1))
        bg.add_patch(MPoly([(a, b), (c_, b), (c_, b + .08), (a, b + .08)], closed=True, fc="#f4f4f1", ec=STEEL_E, lw=.6, zorder=6.25))
        for zz in (.62, 4.85): ln([(y - r, z0 + zz), (y + r, z0 + zz)], color="#9aa1a9", lw=.3, zorder=6.3)
        R(y - .35, z0 + 5.0, y + .35, z0 + 5.6, fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=6.3)                 # the blower
        R(y - .16, z0 + .95, y + .16, z0 + 1.4, fc="#b8bec6", ec=STEEL_E, lw=.5, zorder=6.4)                 # the gas valve (on the hall side: in front)
        bg.add_patch(Circle(S(y, z0 + 1.17), .022, fc="#3a3f45", ec="none", zorder=6.5))
        R(y - .3, z0 + 2.6, y + .3, z0 + 3.3, fc="white", ec="#9aa1a9", lw=.3, zorder=6.4)                   # the label
        ln([(y - r + .02, z0 + 4.6), (y - r - .09, z0 + 4.6), (y - r - .09, z0 + .3)], color="#c98a4b", lw=.9, zorder=6.4)   # relief valve pipe to the pan
        for dy, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")): ln([(y + dy, z0 + 5.0), (y + dy, z0 + 5.3)], color=col, lw=1.1, zorder=6.2)
    coil(*Z1["coil"]); furnace(*Z1["furn"])
    R(f[1], Z1["ret"][0], f[3], Z1["ret"][1], fc="#dbe8f4", ec=RET, lw=.8, zorder=6)
    R(f[1] - .04, Z1["ret"][0] + .05, f[3] + .04, Z1["ret"][0] + .2, fc="white", ec=RET, lw=.5, zorder=6.1)   # the filter rack
    heater(0.0)
    # Apt B: the platform with B-RET's grille in its face, F-2 on it, CC-2 on top, the supply up to the attic plenum
    rb = next(r for r in m.D["rets"] if r["name"] == "B-RET"); zpl = F2Z + Z2["plat"][1]
    R(mr.R2_PLAT_Y, F2Z, c[3], zpl, fc="#e6eff8", ec=RET, lw=.8, zorder=5.5)
    g0, g1 = rb["at"] - rb["w"] / 2, rb["at"] + rb["w"] / 2; R(g0, F2Z + .08, g1, zpl - .08, fc="white", ec=RET, lw=.8, zorder=5.6)
    for i in range(1, 9): ln([(g0 + .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9), (g1 - .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9)], color=RET, lw=.3, zorder=5.7)
    furnace(F2Z + Z2["furn"][0], F2Z + Z2["furn"][1]); coil(F2Z + Z2["coil"][0], F2Z + Z2["coil"][1])
    zt = C2z + .6 + mr.INS["trunk"]
    R(mr.F2_OPENING[1], F2Z + Z2["sup"][0], mr.F2_OPENING[3], zt, fc=SUPF, ec=SUP, lw=.6, zorder=6)
    R(mr.PLEN2[1], zt, mr.PLEN2[3], zt + 8 / 12, fc=SUPF, ec=SUP, lw=.7, zorder=6.2)
    heater(F2Z)
    # ---- the vent pipes, drawn at their width; collars at the 1-hr floor; the kits with their boots
    def pipe(pts, fc, z=7):
        from shapely.geometry import LineString
        g = LineString(pts).buffer(mr.OD[3] / 24, cap_style=2, join_style=2)
        bg.add_patch(MPoly([S(*q) for q in g.exterior.coords], closed=True, fc=fc, ec=PVC, lw=.5, zorder=z))
    for who, v in mr.VENTS.items():
        f0 = 0.0 if v["unit"] == "1" else F2Z; top = mr.kit_el(who) - mr.els()["ff1"]
        for kind, pth in v["pipes"].items():
            fc = "#bfe0da" if kind == "exhaust" else "white"
            zr = v.get("zk", {}).get(kind, v["zrun"]); z0_ = v["z0"] - (v["zrun"] - zr); yk = pth[-1][1]
            pts = [(pth[0][1], f0 + z0_), (pth[0][1], f0 + zr), (yk, f0 + zr), (yk, rr(yk) - .1)]
            pts = [q for i, q in enumerate(pts) if i == 0 or math.dist(q, pts[i - 1]) > 1e-6]
            pipe(pts, fc, z=7 if kind == "exhaust" else 6.9)
            if v["unit"] == "1":
                for zz in (7.84, F2Z): R(yk - .23, zz, yk + .23, zz + .16, fc="#b3261e", ec="#7a1410", lw=.3, zorder=7.5)
        ky = v["kit"][1]; r_ = mr.KIT_OD[v["dia"]] / 24
        R(ky - r_, rr(ky) - .45, ky + r_, top, fc="#e6f3f1", ec=PVC, lw=.6, zorder=7.6)
        R(ky - r_ * 1.5, top, ky + r_ * 1.5, top + .12, fc="#bfe0da", ec=PVC, lw=.5, zorder=7.7)
        zb_ = rr(ky) + mr.ROOF_T
        bg.add_patch(MPoly([S(ky - r_ * 2.6, rr(ky - r_ * 2.6) + mr.ROOF_T), S(ky + r_ * 2.6, rr(ky + r_ * 2.6) + mr.ROOF_T), S(ky + r_ * 1.15, zb_ + .45), S(ky - r_ * 1.15, zb_ + .45)],
                           closed=True, fc="#4a4f57", ec="#2c3036", lw=.3, zorder=7.8))
    lx = mr.LINES2; ln([((lx[1] + lx[3]) / 2, -1.5), ((lx[1] + lx[3]) / 2, F2Z + .6)], color="#3f7fbf", lw=.9, zorder=6.5)
    for k_, f0 in (("1", 0.0), ("2", F2Z)):
        lc = mr.LS_CLOSET
        ln([(lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][1], f0 + mr.LS_Z), (lc[1][1] - .2, f0 + mr.LS_Z), (c[1], f0 + mr.LS_WALL_Z), (YN, f0 + mr.LS_WALL_Z)], color=LS, lw=1.0,
           ls=(0, (1, 1.2)), zorder=8)
    # A1-RET's box over the doors comes into F-1's return box from the front (toward the viewer): its opening
    ra = next(r for r in m.D["rets"] if r["name"] == "A1-RET"); g0, g1 = max(ra["at"] - ra["w"] / 2, f[1]), min(ra["at"] + ra["w"] / 2, f[3])
    return S, dict(zp=zp, zt=zt, zpl=zpl, rr=rr, C2z=C2z)


def _col_notes(bg, P, xl, y0, y1, items, fs=4.0, ha="left"):
    """Labels in a column beside a drawing, each level with its point where the others allow, with a leader."""
    items = sorted(items, key=lambda q: -P(*q[0])[1]); y = y1
    hs = [(t.count("\n") + 1) * fs * .0185 for _a, t, _c, _b in items]; ys = []
    for (a, t, col, bold), h in zip(items, hs):
        yc = min(y - h / 2, P(*a)[1]); ys.append(yc); y = yc - h / 2 - .07
    y = y0
    for i in range(len(items) - 1, -1, -1):
        yc = max(ys[i], y + hs[i] / 2); ys[i] = yc; y = yc + hs[i] / 2 + .07
    for (a, t, col, bold), yc in zip(items, ys):
        ax_, ay_ = P(*a); bg.plot([ax_, xl + (-.03 if ha == "left" else .03)], [ay_, yc], color="#5b6168", lw=.3, zorder=11)
        bg.add_patch(Circle((ax_, ay_), .016, fc="#5b6168", ec="none", zorder=11))
        bg.text(xl, yc, t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.1, zorder=12, fontweight="bold" if bold else "normal")


def closets_sheet(pdf, m):
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED
    notes = [("This sheet", ["A plan of each mech. closet, drawn as", "it is built. The section through both is", "on MB-402."]),
             ("Joists", ["Dashed tan lines: ASSUMED north-south,", "16 in. o.c., on every level. Each riser,", "the supply opening and A1-KIT's stack", "sit between two joists. Push up one",
                         "ceiling tile and look; if they run", "elsewhere, shift or head off (structural)."]),
             ("Clearances", ["Each furnace 3 in. clear at the sides", "and back; 30 x 30 in. of working space", "in the hall in front of each appliance", "with the doors open (IRC M1305.1).",
                             "Either one comes out through the 4'-5\"", "doors without moving the other."]),
             ("Verify", ["Cabinet sizes, vent lengths, kit spacing", "and clearances against the chosen", "models' manuals before framing."])]
    fig, bg = m.sheet("MB-401", "Mech. closets: plans", "Front building · both apartments", notes, scale="Plans 3/4 in. = 1 ft on 11 x 17 · north is down")
    m.head(bg, "The two mech. closets as built: Apt A's on the first floor, Apt B's over it on the second",
           "Plans at 3/4 in. = 1 ft. North is down the sheet, as on the floor plans; the hall and the doors are on the left of each plan.")
    c = mr.CLOSET; f = mr.FURN["1"]; wh = mr.WH["1"]; V = mr.VENTS
    s = .75; win = (19.05, 14.25, 23.85, 20.75); pw = (win[2] - win[0]) * s; ph = (win[3] - win[1]) * s
    yt = 9.72; LW, RW = 1.08, 1.42; a0, a1 = mr.MDOOR; xw = c[0] - mr.T / 2
    for i, k in enumerate(("1", "2")):
        bx = .7 + i * (LW + pw + RW + .1); px = bx + LW; py = yt - .2 - ph
        bg.text(bx, yt, f"{i + 1}  CLOSET {k}: {'FIRST FLOOR (Apt A)' if k == '1' else 'SECOND FLOOR (Apt B)'}", fontsize=6.2, fontweight="bold", color=INK, va="center")
        P = closet_plan(bg, m, k, px, py, s, win)
        rt = next(r for r in m.D["rets"] if r["fl"] == k)
        if k == "1":
            right = [((22.6, f[3] - .2), "FURNACE F-1 (downflow) on\ncooling coil CC-1: 14 x 29-1/2 in.\ncabinet, 3 in. clear all round", SUP, True),
                     (((mr.R1B_BAYS[1][0] + mr.R1B_BAYS[1][1]) / 2 + .3, (mr.R1B_WALL[0] + mr.R1B_WALL[1]) / 2), "AL-RET's two metal stacks in\nthe wall, up from the basement", RET, False),
                     ((mr.F1_OPENING[2] - .1, mr.F1_OPENING[1] + .2), "Supply opening DOWN through\nthe floor (crossed), under F-1", SUP, False),
                     ((22.35, 17.93), "VENT CHASE: 2x2 framing and\n5/8 in. gypsum; all four pipes\nrise inside it", INK, True),
                     ((22.9, 16.6), "WH-1's exhaust (tinted) and\nintake, 3 in. PVC", PVC, False),
                     ((mr.LINES2[2], mr.LINES2[1] + .1), "Apt B's gas, condensate and\npan drain (blue), in the chase", "#2b5c8f", False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-1: 50 gal,\n22 in. across, in a 24 in. pan\nwith a drain", INK, True),
                     ((wh[0] + .3, wh[1] - .55), "Cold (blue) and hot (red):\nplumbing set", GREY, False)]
            left = [((xw - .1, rt["at"] + .6), "RETURN A1-RET\n30 x 8 in. grille OVER\nthe doors (dashed),\nboxed into F-1's\nreturn box", RET, True),
                    ((20.75, 17.9), "F-1's exhaust and\nintake, 3 in. PVC,\ninto the chase", PVC, False),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((19.5, mr.SERVICE[1].centroid.y - .3), "Working space\n30 x 30 in. in front\nof each appliance\n(dashed)", SUP, False),
                    ((mr.LS_CLOSET[0][0], mr.LS_CLOSET[0][1] - .9), "Line set LS-1 (red\ndots): up the front\ncorner, under the\nceiling, out through\nthe kitchen wall", LS, False),
                    (((mr.KSTACK[0] + mr.KSTACK[2]) / 2, mr.KSTACK[1] + .1), "A1-KIT's 4 x 8 in.\nstack, up from the\nbasement to the\nkitchen register", SUP, True)]
        else:
            right = [((22.6, f[3] - .2), "FURNACE F-2 (upflow) under\ncooling coil CC-2, on a 16 in.\nreturn platform (pale blue)", SUP, True),
                     ((mr.F2_OPENING[2] - .1, mr.F2_OPENING[1] + .2), "Supply opening UP between\ntwo ceiling joists (crossed)", SUP, False),
                     ((22.35, 17.93), "VENT CHASE: closed and\ngypsum-lined here. Apt A's four\npipes pass inside (red rings:\nfirestops at the floor)", INK, True),
                     ((mr.LINES2[2], mr.LINES2[1] + .1), "Apt B's gas, condensate and\npan drain go down the chase", "#2b5c8f", False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-2: 50 gal,\nin a 24 in. pan with a drain", INK, True)]
            left = [((c[0] + .05, rt["at"] + .6), "RETURN B-RET\n24 x 14 in. filter grille,\nlow, in the platform's\nface under the\nshortened doors", RET, True),
                    ((V["F-2"]["kit"][0] - .15, V["F-2"]["kit"][1]), "F-2's two pipes rise\nhere, beside the chase", PVC, False),
                    ((V["WH-2"]["kit"][0] - .18, V["WH-2"]["kit"][1]), "WH-2's two pipes rise\nhere. Dashed rings:\nthe kits on the roof", PVC, False),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((mr.LS_CLOSET[1][0], mr.LS_CLOSET[1][1] + .9), "Line set LS-2\n(red dots)", LS, False)]
        _col_notes(bg, P, px + pw + .1, py, py + ph - .02, right); _col_notes(bg, P, px - .1, py, py + ph - .02, left, ha="right")
    # ---- key and notes under the plans
    yk = yt - .2 - ph - .32; xk = .7
    m.h2(bg, xk, yk, "IN THE PLANS", 6.0); yk -= .2
    key = [("joist", "Joist as ASSUMED: look before cutting"), ("wall", "Framed wall: gypsum each face, studs between"), ("pvcx", "PVC exhaust (tinted), with its centre line"),
           ("pvci", "PVC air intake (white)"), ("ring", "Riser: a pipe going up"), ("fire", "Firestop ring where a pipe passes the 1-hr floor"),
           ("ls", "Refrigerant line set"), ("svc", "30 x 30 in. working space, doors open"), ("open", "Opening through the floor or ceiling (crossed)")]
    for i, (kind, t) in enumerate(key):
        x = xk + (i % 3) * 4.1; y = yk - (i // 3) * .19
        if kind == "joist": bg.plot([x, x + .34], [y, y], color="#c9a971", lw=.6, ls=(0, (5, 3)))
        elif kind == "wall":
            bg.add_patch(MPoly([(x, y - .05), (x + .34, y - .05), (x + .34, y + .05), (x, y + .05)], closed=True, fc="#f4f4f1", ec="#5b6168", lw=.6))
            bg.add_patch(MPoly([(x, y - .028), (x + .34, y - .028), (x + .34, y + .028), (x, y + .028)], closed=True, fc="#eadfc4", ec="#b9ad92", lw=.25))
        elif kind in ("pvcx", "pvci"):
            bg.add_patch(MPoly([(x, y - .045), (x + .34, y - .045), (x + .34, y + .045), (x, y + .045)], closed=True, fc="#bfe0da" if kind == "pvcx" else "white", ec=PVC, lw=.55))
            if kind == "pvcx": bg.plot([x, x + .34], [y, y], color=PVC, lw=.25, ls=(0, (6, 2, 1, 2)))
        elif kind == "ring": bg.add_patch(Circle((x + .17, y), .055, fc="white", ec=PVC, lw=.7)); bg.add_patch(Circle((x + .17, y), .038, fc="none", ec=PVC, lw=.25))
        elif kind == "fire": bg.add_patch(Circle((x + .17, y), .06, fc="none", ec=RATED, lw=.7)); bg.add_patch(Circle((x + .17, y), .04, fc="white", ec=PVC, lw=.5))
        elif kind == "ls": bg.plot([x, x + .34], [y, y], color=LS, lw=1.0, ls=(0, (1, 1.2)))
        elif kind == "svc": bg.add_patch(MPoly([(x + .06, y - .055), (x + .28, y - .055), (x + .28, y + .055), (x + .06, y + .055)], closed=True, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5))))
        elif kind == "open":
            bg.add_patch(MPoly([(x + .08, y - .055), (x + .26, y - .055), (x + .26, y + .055), (x + .08, y + .055)], closed=True, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2))))
            bg.plot([x + .08, x + .26], [y - .055, y + .055], color=SUP, lw=.3); bg.plot([x + .08, x + .26], [y + .055, y - .055], color=SUP, lw=.3)
        bg.text(x + .44, y, t, fontsize=4.8, color=INK, va="center")
    yk -= 3 * .19 + .14
    m.h2(bg, xk, yk, "HOW THE TWO CLOSETS WORK", 6.0); yk -= .2
    for t in ["CLOSET 1 (Apt A). F-1 stands on its cooling coil and blows DOWN through the floor into a plenum on the basement ceiling. Its return box on top takes A1-RET (the grille over the "
              "doors) and AL-RET's two stacks in the south wall. Its two PVC pipes and WH-1's two enter the chase and rise.",
              "CLOSET 2 (Apt B). F-2 stands on a 16 in. platform that reaches the doors; B-RET is the filter grille in the platform's face, under the shortened door leaves. Its supply rises "
              "between two ceiling joists into the attic. Its two pipes and WH-2's rise in the closet beside the chase.",
              "THE CHASE takes Apt A's four pipes through Apt B's closet without opening into it: closed and gypsum-lined on the second floor, a listed firestop at each pipe where it "
              "passes the 1-hour floor. All four kits come out on the north slope of the south roof (MB-402)."]:
        yk = m.para(bg, xk, yk, t, 205, fs=5.0, lh=.135) - .06
    if yk < .8: print(f"   MB-401 notes run off the sheet (y {yk:.2f})")
    m.sx.save(fig, "MB-401", pdf)


def section_sheet(pdf, m):
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED; E = mr.els()
    hold = getattr(m, "HOLD_3D", False)                                   # owner: no 3D renders until asked
    notes = [("This sheet", ["The two stacked mech. closets in", "section, to build from. Plans of each", "closet: MB-401. The 3D view of the", "same: on hold until the owner asks."] if hold else
              ["The two stacked mech. closets twice:", "a section to build from, and the same", "thing in 3D to see how it goes together.", "Plans of each closet: MB-401."]),
             ("The section", ["Cut north-south through both closets,", "looking west from the hall side. South", "is on the left. Framing sizes, the 8'-0\"", "ceilings and the 6/12 roof are ASSUMED:",
                              "check on site."]),
             ("The 3D view", ["Seen from the hall with the door wall", "and the kitchen wall taken away;", "north is on the right. Not to scale."]),
             ("Colours", ["Purple: supply air. Blue: return air.", "Green: PVC vent pipe (the tinted one of", "each pair is the exhaust). Red dots or", "tubes: refrigerant line sets. Dark red:",
                          "the 1-hour floor and its firestops."])]
    if hold: notes = [n for n in notes if n[0] != "The 3D view"]
    fig, bg = m.sheet("MB-402", "Mech. closets: section" + ("" if hold else " and 3D"), "Front building · both apartments", notes,
                      scale="Section 3/8 in. = 1 ft on 11 x 17" + ("" if hold else " · 3D view not to scale"))
    m.head(bg, "The two stacked mech. closets: a section to build from" + ("" if hold else ", and the same thing in 3D"))
    s2 = .375; YN, YS = 14.05, 22.75; zb, ztop = -2.0, 21.9
    m.h2(bg, .7, 9.9, "1  SECTION THROUGH BOTH CLOSETS, LOOKING WEST", 6.2)
    bg.text(.7, 9.75, "3/8 in. = 1 ft · south is on the left · roof 6/12 assumed", fontsize=4.6, color=GREY, va="center")
    bx = 1.95; by = 9.6 - (ztop - zb) * s2
    S, G = closet_section2(bg, m, bx, by, s2, YN, YS, zb, ztop)
    c = mr.CLOSET; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; ch = mr.CHASE; fy = (f[1] + f[3]) / 2
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    lab(fy, sum(Z1["furn"]) / 2 + .24, "F-1", col=SUP, fs=5.0, bold=True); lab(fy, Z1["coil"][0] + .3, "CC-1", col="#2b5c8f", fs=4.0, bold=True)
    lab(fy, sum(Z1["ret"]) / 2 + .2, "return\nbox", col=RET, fs=3.8); lab(wh[1], 3.9, "WH-1", fs=5.0, bold=True)
    lab(fy, F2Z + sum(Z2["furn"]) / 2 + .24, "F-2", col=SUP, fs=5.0, bold=True); lab(fy, F2Z + Z2["coil"][0] + .3, "CC-2", col="#2b5c8f", fs=4.0, bold=True)
    lab(wh[1], F2Z + 3.9, "WH-2", fs=5.0, bold=True)
    lab((ch[1] + ch[3]) / 2 + .32, 2.2, "VENT CHASE", col="#55606a", fs=3.6, rot=90); lab((ch[1] + ch[3]) / 2 + .47, F2Z + 2.3, "VENT CHASE", col="#55606a", fs=3.6, rot=90)
    lab(21.5, 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90); lab(21.5, F2Z + 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90)
    lab(14.2, 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90); lab(14.2, F2Z + 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90)
    lab(21.7, G["C2z"] + 1.3, "ATTIC", col="#8a7420", fs=3.7); lab(15.6, -1.5, "BASEMENT", col=GREY, fs=3.7)
    PS = lambda y, z: S(y, z)
    right = [((mr.VENTS["WH-2"]["kit"][1], mr.kit_el("WH-2") - E["ff1"] - .5), "Four concentric vent kits,\n2 ft over the roof (12 in. +\n12 in. of snow)", PVC, True),
             ((mr.VENTS["WH-2"]["kit"][1] - .3, G["rr"](mr.VENTS["WH-2"]["kit"][1]) + mr.ROOF_T + .2), "Roof boot at each kit:\nwith the reroof", INK, False),
             ((15.3, G["C2z"] + 1.0), "Attic: loose-fill insulation;\nthe trunk wrapped R-8", "#8a7420", False),
             ((YN, F2Z + mr.LS_WALL_Z), "LS-2 out under the kitchen\nceiling to AC-2 (MB-202)", LS, True),
             ((16.52, F2Z + 7.4), "WH-2's exhaust and intake\n(3 in. PVC)", PVC, False),
             ((wh[1] - .16, F2Z + 1.17), "Gas valve, on the hall side", INK, False),
             ((wh[1] - mr.WH_R - .09, F2Z + 2.4), "Relief valve pipe to the pan", "#8a5a2b", False),
             ((wh[1] - 1.0, F2Z + .1), "24 in. pan with a drain", "#2b5c8f", False),
             ((15.0, 8.5), "1-HOUR FLOOR: only these\npipes pass, each in a listed\nfirestop (red collars)", RATED, True),
             ((YN, mr.LS_WALL_Z), "LS-1 out under the kitchen\nceiling to AC-1", LS, True),
             ((wh[1] - .1, 6.6), "WH-1's two pipes rise,\nthen into the chase", PVC, False),
             ((wh[1] - .16, 1.17), "Gas valve; relief pipe; pan", INK, False),
             ((15.2, -.5), "First floor: joists assumed\nnorth-south (seen from the side)", "#6b4f22", False)]
    left = [((fy + .4, G["zt"] + .33), "Supply plenum and the\n14 x 8 trunk in the attic", SUP, True),
            ((fy + .5, F2Z + Z2["sup"][0] + .8), "Supply up between\ntwo ceiling joists", SUP, False),
            ((fy + .58, F2Z + sum(Z2["coil"]) / 2), "Cooling coil on top\nof the furnace", "#2b5c8f", False),
            ((fy + .58, F2Z + sum(Z2["furn"]) / 2), "Upflow furnace:\nair in at the bottom", SUP, False),
            ((18.9, F2Z + .7), "B-RET: 24 x 14 filter\ngrille in the 16 in.\nplatform's face", RET, True),
            ((fy + .58, sum(Z1["ret"]) / 2), "Return box: A1-RET\n(over the doors) and\nAL-RET's two stacks\nenter here", RET, True),
            ((fy + .58, sum(Z1["furn"]) / 2), "Downflow furnace:\nair in at the top", SUP, False),
            ((fy + .58, sum(Z1["coil"]) / 2), "Cooling coil under\nthe furnace", "#2b5c8f", False),
            ((fy + .7, G["zp"] + .3), "Plenum on the basement\nceiling; the 16 x 8 trunk\nleaves east (toward you)", SUP, True)]
    for z, t in ((0.0, f"FIRST FLOOR\nEL {E['ff1']:.1f}"), (F2Z, f"SECOND FLOOR\nEL {E['ff2']:.1f}")):
        left.append(((YS, z), t, INK, True))
    _col_notes(bg, PS, S(YN, 0)[0] + .32, by + .05, 9.55, right, fs=3.9); _col_notes(bg, PS, S(YS, 0)[0] - .12, by + .05, 9.55, left, fs=3.9, ha="right")
    def dim(y, z0, z1, t, dx=.07):
        (a, b), (c_, d_) = S(y, z0), S(y, z1); bg.plot([a, c_], [b, d_], color="#333", lw=.35, zorder=10)
        for e_ in (b, d_): bg.plot([a - .03, a + .03], [e_ - .03, e_ + .03], color="#333", lw=.55, zorder=10)
        bg.text(a + dx, (b + d_) / 2, t, fontsize=3.5, rotation=90, ha="center", va="center", color=INK, path_effects=m.HALO, zorder=12)
    dim(20.6, 0.0, 8.0, "8'-0\" (assumed)"); dim(20.6, F2Z, F2Z + 8.0, "8'-0\" (assumed)")
    kw = mr.VENTS["F-1"]["kit"][1]; dim(kw + .75, G["rr"](kw) + mr.ROOF_T, mr.kit_el("F-1") - E["ff1"], "2'-0\"", dx=-.07)
    if hold:
        m.sx.save(fig, "MB-402", pdf); return
    m.h2(bg, 7.0, 9.9, "2  THE SAME, IN 3D: BOTH CLOSETS CUT OPEN", 6.2)
    bg.text(7.0, 9.75, "Seen from the hall; the door wall and the kitchen wall are taken away · not to scale", fontsize=4.6, color=GREY, va="center")
    import b441_m4
    b441_m4.closets(bg, m, 7.0, .75, 13.2, 9.6)
    m.sx.save(fig, "MB-402", pdf, dpi=b441_m4.r3d.DPI)
