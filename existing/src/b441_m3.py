"""441 Baird St: the mechanical set's picture sheets (called from b441_m.py, which passes itself in as m).

MB-401  the two stacked mech. closets drawn as built: a plan of each
MB-402  the section through both closets, and the same thing in 3D (cut open)
MB-501  3D: the two heat pumps in the open notch (held)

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


# ---------------------------------------------------------------------------------------------- the heat pumps in the open notch
def iso_sheet(pdf, m):
    B = m.bay(); u1 = B["units"]["1"]
    notes = [("This sheet", ["The two heat pumps in the open notch in", "3D, for the installer. Drawn from the", "same numbers as MB-201 and MB-202:", "measure from those."]),
             ("The view", ["The yard between 441 and 390, seen", "from over 390's roof, looking south-east.", "390 itself is left out. The deck is drawn", "as glass so the units show."]),
             ("The ground", ["From the county's LiDAR: good to", "about a foot. Survey before setting the", "pads."]),
             ("Open sky", ["The notch has nothing over it, so the", "fans blow straight up. Keep it open:", "no roof, deck or awning over the units."])]
    fig, bg = m.sheet("MB-501", "3D: the heat pumps in the open notch", "North side · the notch behind the kitchens, between 441 and 390", notes, scale="3D view: not to scale · measure from MB-201")
    m.head(bg, "The two heat pumps in the open notch, in 3D", "The notch behind the kitchens' north wall, between 441 and 390. HP-1 serves Apt A (first floor + basement); HP-2 serves Apt B (second floor).")
    import b441_m4
    b441_m4.bay(bg, m, .7, 2.5, 13.2, 9.85)
    y = 2.2; x = .7
    m.h2(bg, x, y, "WHAT TO TAKE FROM THIS VIEW", 6.2); y -= .2
    for t in [f"The notch behind the kitchens is open to the sky (the deck stops at 441's north wall): ordinary top-discharge units, {u1['sky']:.0f} ft or more of open air over them.",
              "Each unit sits on a raised pad 12 in. off the recess wall, 18 in. between them; keep 24 in. clear in front (north) for service.",
              "Each line set leaves its kitchen's north wall, drops down the recess wall into the notch and runs along its foot, behind HP-2, to each unit. Nothing crosses the yard.",
              "The shutoffs D-1 and D-2 are on the recess wall just west of HP-1, in sight of both units. 390's HP-A sits about 9 in. beyond HP-1's corner, at the notch's west end (MB-201)."]:
        y = m.para(bg, x, y, "• " + t, 200, fs=5.0, lh=.135) - .04
    m.sx.save(fig, "MB-501", pdf, dpi=b441_m4.r3d.DPI)


# ---------------------------------------------------------------------------------------------- the closets' plans and section
GASC, CWC, HWC, CDC, ELC = "#b9860b", "#2f6fa8", "#c0392b", "#7a4a1e", "#5b6168"      # gas, cold, hot, condensate / pan drain (brown, like the relief pipe), electrical
PCOL = {"G": GASC, "CW": CWC, "HW": HWC, "CD": CDC}


def _x_box(bg, P, a, b, c, d_, fc="#e2c999", ec=WOOD_E, lw=.35, z=5):
    """A piece of lumber cut by the section: a rectangle with its two diagonals."""
    (x0, y0), (x1, y1) = P(a, b), P(c, d_)
    bg.add_patch(MPoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    bg.plot([x0, x1], [y0, y1], color=ec, lw=lw * .7, zorder=z + .01); bg.plot([x0, x1], [y1, y0], color=ec, lw=lw * .7, zorder=z + .01)


def closet_plan(bg, m, k, px, py, s, win):
    """One mech. closet in plan at s in. per ft (north down, like the floor plans), drawn as it is built: framed walls, the air handler's cabinet, the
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
    # the risers' corner at the back: OPEN (owner, 11 Dec 2026): no framing or gypsum, the pipes stand exposed, straight up and down
    poly(box(*ch), fc="none", ec="#9aa1a9", lw=.35, ls=(0, (1, 1)), zorder=4)
    # the air handler's cabinet (AH-1 AMST 17-9/16 x 21 in.; AH-2 AWST 20-1/4 x 16-1/8 in.), its front to the hall
    poly(box(*f), fc="#e9ebee", ec=STEEL_E, lw=.9, zorder=5)
    poly(box(f[0], f[1], f[0] + .12, f[3]), fc="#cfd3d8", ec=STEEL_E, lw=.5, zorder=5.1)                    # the door panel's edge
    line([(f[0] + .12, f[1] + .1), (f[0] + .12, f[3] - .1)], color=STEEL_E, lw=.3, zorder=5.2)
    op = box(*(mr.F1_OPENING if k == "1" else mr.F2_OPENING)); poly(op, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.3)
    if k == "2": poly(box(*mr.AH2_PLEN), fc="none", ec=SUP, lw=.6, ls=(0, (4, 1.5)), zorder=5.35)                      # AH-2's supply plenum on its top, offset over the opening
    line([(op.bounds[0], op.bounds[1]), (op.bounds[2], op.bounds[3])], color=SUP, lw=.3, zorder=5.3); line([(op.bounds[0], op.bounds[3]), (op.bounds[2], op.bounds[1])], color=SUP, lw=.3, zorder=5.3)
    # the water heater (electric): pan, jacket, tank, its 240 V junction box on top, hot and cold
    circ(wh, mr.PAN_R, fc="#eef3f8", ec="#3f7fbf", lw=.7, zorder=4.5); circ(wh, mr.PAN_R - .04, fc="none", ec="#3f7fbf", lw=.3, zorder=4.6)
    circ(wh, mr.WH_R, fc="#f4f4f1", ec=STEEL_E, lw=.9, zorder=5); circ(wh, mr.WH_R - .12, fc="none", ec="#9aa1a9", lw=.35, zorder=5.1)
    jb = mr.WH_JBOX; poly(box(jb[0] - .1, jb[1] - .1, jb[0] + .1, jb[1] + .1), fc="white", ec=ELC, lw=.5, zorder=5.2)
    for q, col in ((mr.WH_HOT, HWC), (mr.WH_COLD, CWC)): circ(q, .045, fc=col, ec=col, lw=.3, zorder=7.4)
    circ(mr.WH_RELIEF, .04, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=5.4)
    circ(mr.WH_PAN_OUT, .04, fc="white", ec=CDC, lw=.6, zorder=7.4)
    if k == "1":
        poly(box(*mr.KSTACK), fc=m.SUPF, ec=SUP, lw=.7, zorder=5); kb = mr.KSTACK
        line([(kb[0], kb[1]), (kb[2], kb[3])], color=SUP, lw=.3, zorder=5.1); line([(kb[0], kb[3]), (kb[2], kb[1])], color=SUP, lw=.3, zorder=5.1)
        for a_, b_ in mr.R1B_BAYS:
            poly(box(a_, mr.R1B_WALL[0], b_, mr.R1B_WALL[1]), fc="#dbe8f4", ec=RET, lw=.6, zorder=5)
            line([(a_, mr.R1B_WALL[0]), (b_, mr.R1B_WALL[1])], color=RET, lw=.3, zorder=5.1); line([(a_, mr.R1B_WALL[1]), (b_, mr.R1B_WALL[0])], color=RET, lw=.3, zorder=5.1)
    else:
        plat = box(c[0], mr.R2_PLAT_Y, f[2], c[3]).difference(box(*ch)).difference(box(*f))
        poly(plat, fc="#e6eff8", ec=RET, lw=.5, zorder=3.5)
    # no vent pipes (all-electric). Closet 2: a firestop ring where the drain stack and CW-B pass the 1-hr floor below
    if k == "2":
        import b441_pr as pr_
        for q_, r_ in ((mr.CD_STACK, mr.OD[2] / 24), (pr_.RB, 1.125 / 24)): circ(q_, r_ + .05, fc="none", ec=m.RATED, lw=.6, zorder=7.6)
    # the small pipes, from the plumbing model: cold and hot water, condensate and the pan's drain; their risers as rings
    import b441_pr as pr
    for p_ in pr.PIPES:
        if p_["lvl"] != fl or p_["sy"] not in PCOL: continue
        g_ = LineString(p_["pts"]).intersection(W)
        for q in (g_.geoms if hasattr(g_, "geoms") else [g_]):
            if q.geom_type == "LineString" and not q.is_empty: line(list(q.coords), color=PCOL[p_["sy"]], lw=1.5 if p_["size"] in ("3/4", "1") else 1.1, zorder=7.2, solid_capstyle="round")
    for r_ in pr.RISERS:
        if r_["lvl"] == fl and r_["sy"] in PCOL and W.contains(Point(r_["p"])): circ(r_["p"], .05, fc="white", ec=PCOL[r_["sy"]], lw=.9, zorder=7.5)
    for v_ in pr.VALVES:
        if v_["lvl"] == fl and W.contains(Point(v_["p"])):
            x_, y_ = v_["p"]
            kk = {"house": 1.7, "apt": 1.3}.get(v_.get("main"), 1.0)                                              # the house's main valve drawn largest, an apartment's valve larger
            for sg in (-1, 1):
                q_ = [(x_, y_), (x_ - .06 * kk, y_ + sg * .09 * kk), (x_ + .06 * kk, y_ + sg * .09 * kk)] if v_.get("vert", True) else [(x_, y_), (x_ + sg * .09 * kk, y_ - .06 * kk), (x_ + sg * .09 * kk, y_ + .06 * kk)]
                bg.add_patch(MPoly([P(*t_) for t_ in q_], closed=True, fc=CWC if v_.get("main") == "house" else "white", ec=CWC, lw=.6 * min(kk, 1.3), zorder=7.9 if v_.get("main") == "house" else 7.6))
    xt_ = mr.WH_XTANK; circ(xt_["p"], xt_["r"], fc="none", ec=CWC, lw=.8, zorder=7.3)                                       # the expansion tank over the cold pipe (included)
    fc_ = mr.F_CD[k]; poly(box(fc_[0] - .06, fc_[1] - .16, fc_[0] + .06, fc_[1] - .04), fc="white", ec=CDC, lw=.6, zorder=7.6)      # the condensate trap at the coil's drain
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
    txt((f[0] + f[2]) / 2 - .25, fy, f"AH-{k}", fs=5.0, col=SUP, bold=True)
    txt(wh[0] + .53, wh[1] + .12, f"WH-{k}", fs=4.2, col=INK, bold=True)
    txt(xa + .12, yb - .14, "HALL", fs=3.8, col=GREY, ha="left"); txt(21.74, ya + .1, "KITCHEN", fs=3.8, col=GREY); txt(xa + .12, 20.4, "BEDROOM 2", fs=3.8, col=GREY, ha="left")
    txt(xb - .19, ya + .1, "BATH 2", fs=3.8, col=GREY, ha="right")
    # dimensions: along the back wall (west, right) and across the air handler (south, top)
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
    dim_h(yd, f[0], f[2], m.ftin(f[2] - f[0]) + " air handler"); dim_h(yd + .29, c[0], c[2], m.ftin(c[2] - c[0]) + " inside")
    return P


def closet_section2(bg, m, bx, by, s, YN, YS, zb, ztop):
    """The section through both closets looking west, at s in. per ft, drawn as it is built: framing cut, the air handlers' fronts, the tanks,
    each pipe at its width. No vents, no gas (all-electric)."""
    SUP, SUPF, RET, PVC, LS, RATED = m.SUP, m.SUPF, m.RET, m.PVC, m.LS, m.RATED
    S = lambda y, z: (bx + (YS - y) * s, by + (z - zb) * s)
    def R(y0, z0, y1, z1, **kw):
        (a, b), (c_, d_) = S(y0, z0), S(y1, z1); bg.add_patch(MPoly([(a, b), (c_, b), (c_, d_), (a, d_)], closed=True, **kw))
    def ln(pts, **kw): bg.plot([S(*q)[0] for q in pts], [S(*q)[1] for q in pts], **kw)
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    c = mr.CLOSET; ch = mr.CHASE; T = mr.T; f = mr.FURN["1"]; f2 = mr.FURN["2"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; C2z = F2Z + mr.C2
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
    # ---- the risers' corner at the back: open, nothing framed (owner, 11 Dec 2026); its pipes are drawn exposed below
    # ---- the basement plenum under AH-1 and the trunk leaving toward the viewer
    zp = -1.0 - mr.PLEN1_D / 12; R(mr.PLEN1[1], zp, mr.PLEN1[3], -1.0, fc=SUPF, ec=SUP, lw=.7, zorder=5)
    ty = mr.TRUNK["B"][0][1]; tw = mr.TRUNK_W["B"] / 2; R(ty - tw, zp + .03, ty + tw, -1.03, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=5.1)
    ln([(ty - tw, zp + .03), (ty + tw, -1.03)], color=SUP, lw=.3, zorder=5.2); ln([(ty - tw, -1.03), (ty + tw, zp + .03)], color=SUP, lw=.3, zorder=5.2)
    R(mr.F1_OPENING[1], -1.0, mr.F1_OPENING[3], 0.0, fc=SUPF, ec=SUP, lw=.5, zorder=5)
    # ---- an air handler's front: cabinet, its two panels (blower / heat strips over the coil), the disconnect, the plate
    def furnace(z0, z1, fb=f):
        R(fb[1], z0, fb[3], z1, fc="#e9ebee", ec=STEEL_E, lw=.8, zorder=6); zm = z0 + (z1 - z0) * .5
        R(fb[1] + .06, z0 + .06, fb[3] - .06, zm - .03, fc="#eaf1f8", ec=STEEL_E, lw=.35, zorder=6.1); R(fb[1] + .06, zm + .03, fb[3] - .06, z1 - .06, fc="#f1f2f4", ec=STEEL_E, lw=.35, zorder=6.1)
        R(fb[1] + .25, zm + .25, fb[1] + .45, zm + .55, fc="white", ec=ELC, lw=.5, zorder=6.2)                  # its disconnect (heat kit breaker / pull-out)
        R(fb[1] + .55, zm + .3, fb[3] - .25, zm + .5, fc="#cfd3d8", ec=STEEL_E, lw=.3, zorder=6.2)
    H = mr.HOOK; import b441_pr as pr
    def tube(pts, col, lw=1.1, z=7.3, ls="-"): ln(pts, color=col, lw=lw, zorder=z, ls=ls, solid_capstyle="round", solid_joinstyle="round")
    def knob(y, z, col): bg.add_patch(Circle(S(y, z), .022, fc="white", ec=col, lw=.8, zorder=7.7))                     # a pipe turning away from the viewer
    def valve(y, z, col):                                                                                             # a shutoff on a vertical pipe
        a, b = S(y, z); e = .03
        for sg in (-1, 1): bg.add_patch(MPoly([(a, b), (a - e, b + sg * e * 1.5), (a + e, b + sg * e * 1.5)], closed=True, fc="white", ec=col, lw=.6, zorder=7.7))
    def drip(y, z, col):                                                                                              # the capped leg under a gas tee
        a, b = S(y, z); bg.add_patch(MPoly([(a - .022, b - .012), (a + .022, b - .012), (a + .022, b + .012), (a - .022, b + .012)], closed=True, fc=col, ec=col, lw=.3, zorder=7.7))
    def trap(y, z):                                                                                                   # a condensate trap at an outlet
        a, b = S(y, z); bg.add_patch(MPoly([(a - .03, b - .04), (a + .03, b - .04), (a + .03, b + .03), (a - .03, b + .03)], closed=True, fc="white", ec=CDC, lw=.6, zorder=7.8))
    def stubs(fb, zc):
        for dz in (-.08, .08): bg.add_patch(Circle(S(fb[3] - .14, zc + dz), .016, fc="#c98a4b", ec="#8a5a2b", lw=.3, zorder=8.1))              # the coil's two stubs, where the line set lands
    def heater(z0, k):
        y = wh[1]; r = mr.WH_R; zb_ = .1                                                                    # electric: the tank stands in its pan, no stand
        R(y - mr.PAN_R, z0, y + mr.PAN_R, z0 + .17, fc="#eef3f8", ec="#3f7fbf", lw=.6, zorder=6)
        from matplotlib.patches import FancyBboxPatch
        (a, b), (c_, d_) = S(y + r, z0 + zb_), S(y - r, z0 + H["wh_top"])
        bg.add_patch(FancyBboxPatch((a + .03, b), c_ - a - .06, d_ - b, boxstyle="round,pad=0,rounding_size=0.05", fc="#f4f4f1", ec=STEEL_E, lw=.8, zorder=6.2, mutation_aspect=1))
        bg.add_patch(MPoly([(a, b), (c_, b), (c_, b + .08), (a, b + .08)], closed=True, fc="#f4f4f1", ec=STEEL_E, lw=.6, zorder=6.25))
        for zz in (.3, H["wh_top"] - .15): ln([(y - r, z0 + zz), (y + r, z0 + zz)], color="#9aa1a9", lw=.3, zorder=6.3)
        for zz in (.9, 3.75): R(y - .16, z0 + zz, y + .16, z0 + zz + .35, fc="#e3e6ea", ec=STEEL_E, lw=.5, zorder=6.4)   # the two elements' access covers (on the hall side: in front)
        R(y - .3, z0 + 2.6, y + .3, z0 + 3.3, fc="white", ec="#9aa1a9", lw=.3, zorder=6.4)                   # the label
        ln([(y - r + .02, z0 + 4.6), (y - r - .045, z0 + 4.6), (y - r - .045, z0 + .67)], color="#c98a4b", lw=.9, zorder=6.4)   # relief valve pipe, to 6 in. over the pan
        yc_, yh_ = mr.WH_COLD[1], mr.WH_HOT[1]                                                              # cold in (shutoff on the drop), hot out, along the north wall to bath 2's chase
        tube([(yc_, z0 + H["wh_top"]), (yc_, z0 + H["cw_z"]), (pr.YCW, z0 + H["cw_z"])], CWC); valve(yc_, z0 + H["wh_top"] + .5, CWC); knob(pr.YCW, z0 + H["cw_z"], CWC)
        tube([(yh_, z0 + H["wh_top"]), (yh_, z0 + H["hw_z"]), (pr.YHW, z0 + H["hw_z"])], HWC); knob(pr.YHW, z0 + H["hw_z"], HWC)
        tube([(y + mr.PAN_R, z0 + H["pan_z"]), (mr.CD_STACK[1], z0 + .04)], CDC, lw=.9)                        # the pan's drain to the exposed stack at the back
        xt_ = mr.WH_XTANK; R(xt_["p"][1] - xt_["r"], z0 + xt_["z"][0], xt_["p"][1] + xt_["r"], z0 + xt_["z"][1], fc="#eaf2fb", ec=CWC, lw=.6, zorder=7.1)   # the expansion tank (included)
        R(c[1], z0 + 5.2, c[1] + .09, z0 + 5.5, fc="white", ec=ELC, lw=.5, zorder=7)                           # the closet's 120 V receptacle on the north wall (servicing, 210.63)
        jy = mr.WH_JBOX[1]; R(jy - .09, z0 + H["wh_top"], jy + .09, z0 + H["wh_top"] + .18, fc="white", ec=ELC, lw=.5, zorder=7)   # the heater's 240 V junction box on its top
        ln([(jy, z0 + H["wh_top"] + .18), (jy, z0 + 7.9)], color=ELC, lw=.5, ls=(0, (2, 1.5)), zorder=7)           # its 10/2 cable from the ceiling (its own 30 A 2-pole breaker)
    furnace(*Z1["furn"]); stubs(f, mr.LS_COIL_Z["1"])
    R(f[1], Z1["ret"][0], f[3], Z1["ret"][1], fc="#dbe8f4", ec=RET, lw=.8, zorder=6)
    R(f[1] - .04, Z1["ret"][0] + .05, f[3] + .04, Z1["ret"][0] + .2, fc="white", ec=RET, lw=.5, zorder=6.1)   # the filter rack
    heater(0.0, "1")
    # Apt B: the platform with B-RET's grille in its face, AH-2 on it, its supply plenum on top, up to the attic plenum
    rb = next(r for r in m.D["rets"] if r["name"] == "B-RET"); zpl = F2Z + Z2["plat"][1]
    R(mr.R2_PLAT_Y, F2Z, c[3], zpl, fc="#e6eff8", ec=RET, lw=.8, zorder=5.5)
    g0, g1 = rb["at"] - rb["w"] / 2, rb["at"] + rb["w"] / 2; R(g0, F2Z + .08, g1, zpl - .08, fc="white", ec=RET, lw=.8, zorder=5.6)
    for i in range(1, 9): ln([(g0 + .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9), (g1 - .05, F2Z + .08 + i * (zpl - F2Z - .16) / 9)], color=RET, lw=.3, zorder=5.7)
    furnace(F2Z + Z2["furn"][0], F2Z + Z2["furn"][1], f2); stubs(f2, F2Z + mr.LS_COIL_Z["2"])
    zt = C2z + .6 + mr.INS["trunk"]
    R(mr.AH2_PLEN[1], F2Z + Z2["sup"][0], mr.AH2_PLEN[3], C2z, fc=SUPF, ec=SUP, lw=.6, zorder=6)                # the supply plenum on its top, to the ceiling
    R(mr.F2_OPENING[1], C2z, mr.F2_OPENING[3], zt, fc=SUPF, ec=SUP, lw=.6, zorder=6)
    R(mr.PLEN2[1], zt, mr.PLEN2[3], zt + 8 / 12, fc=SUPF, ec=SUP, lw=.7, zorder=6.2)
    heater(F2Z, "2")
    ry = pr.RS[1]; tube([(ry, -.75), (ry, H["cw_z"])], CWC, lw=1.5, z=7.4); knob(ry, -.75, CWC); tube([(ry, H["cw_z"]), (ry, F2Z + H["cw_z"])], CWC, lw=1.2, z=7.4)   # the service riser, in front of the tanks; on up as CW-B
    a_, b_ = S(ry, 4.0)
    for sg in (-1, 1): bg.add_patch(MPoly([(a_, b_), (a_ - .045, b_ + sg * .07), (a_ + .045, b_ + sg * .07)], closed=True, fc=CWC, ec=CWC, lw=.7, zorder=7.9))   # THE MAIN VALVE of the house
    knob(ry, H["cw_z"], CWC); knob(ry, F2Z + H["cw_z"], CWC)                                                # each apartment's stub (its valve on it) turns away from the viewer to its header
    bg.add_patch(MPoly([S(ry - .1, F2Z - .04), S(ry + .1, F2Z - .04), S(ry + .1, F2Z + .05), S(ry - .1, F2Z + .05)], closed=True, fc="none", ec=RATED, lw=.8, zorder=7.9))   # its firestop at the 1-hr floor
    # ---- each air handler's small connections: condensate to the stack (exposed at the back), its 240 V cable from the ceiling
    cdy = mr.CD_STACK[1]
    tube([(cdy, -1.5), (cdy, F2Z + H["cd_run"]["2"] - .05)], CDC, lw=1.0, z=6.6)                              # the drain stack, down to the basement
    for k_, f0, fb in (("1", 0.0, f), ("2", F2Z, f2)):
        yc_ = mr.F_CD[k_][1]; zc = f0 + H["cd_coil"][k_]; zr = f0 + H["cd_run"][k_]
        tube([(yc_, zc), (yc_, zr), (cdy, zr - .05)], CDC, lw=.9, z=7.4); trap(yc_, zc)
        zt_ = f0 + (Z1["furn"][1] if k_ == "1" else Z2["furn"][1]); ym_ = fb[1] + .35
        ln([(ym_, zt_), (ym_, f0 + 7.9)], color=ELC, lw=.5, ls=(0, (2, 1.5)), zorder=7)   # its 240 V cable down from the ceiling
    for k_, f0 in (("1", 0.0), ("2", F2Z)):
        lc = mr.LS_CLOSET
        fb = f if k_ == "1" else f2
        ln([(fb[3] - .14, f0 + mr.LS_COIL_Z[k_]), (lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][1], f0 + mr.LS_Z), (lc[1][1] - .2, f0 + mr.LS_Z), (c[1], f0 + mr.LS_WALL_Z), (YN, f0 + mr.LS_WALL_Z)], color=LS, lw=1.0,
           ls=(0, (1, 1.2)), zorder=8)
    # A1-RET's box over the doors comes into AH-1's return box from the front (toward the viewer): its opening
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
             ("Joists", ["Dashed tan lines: north-south (owner),", "16 in. o.c. ASSUMED, on every level. Each riser,", "the supply opening and A1-KIT's stack", "sit between two joists. Measure them",
                         "in the open basement; if they run", "elsewhere, shift or head off (structural)."]),
             ("Clearances", ["Each air handler 1 in. or more clear at", "its sides and back (0 in. to combustibles", "ASSUMED); 30 x 30 in. of working space", "in the hall in front of each appliance",
                             "with the doors open (IRC M1305.1).", "Either one comes out through the 4'-5\"", "doors without moving the other."]),
             ("Verify", ["Cabinet sizes and clearances against", "the chosen models' manuals before", "framing. No vents, no gas: all-electric."])]
    fig, bg = m.sheet("MB-401", "Mech. closets: plans", "Front building · both apartments", notes, scale="Plans 3/4 in. = 1 ft on 11 x 17 · north is down")
    m.head(bg, "The two mech. closets as built: Apt A's on the first floor, Apt B's over it on the second",
           "Plans at 3/4 in. = 1 ft. North is down the sheet, as on the floor plans; the hall and the doors are on the left of each plan.")
    c = mr.CLOSET; wh = mr.WH["1"]
    import b441_pr as pr
    s = .75; win = (19.05, 14.25, 23.85, 20.75); pw = (win[2] - win[0]) * s; ph = (win[3] - win[1]) * s
    yt = 9.72; LW, RW = 1.08, 1.42; a0, a1 = mr.MDOOR; xw = c[0] - mr.T / 2
    for i, k in enumerate(("1", "2")):
        bx = .7 + i * (LW + pw + RW + .1); px = bx + LW; py = yt - .2 - ph
        bg.text(bx, yt, f"{i + 1}  CLOSET {k}: {'FIRST FLOOR (Apt A)' if k == '1' else 'SECOND FLOOR (Apt B)'}", fontsize=6.2, fontweight="bold", color=INK, va="center")
        P = closet_plan(bg, m, k, px, py, s, win)
        rt = next(r for r in m.D["rets"] if r["fl"] == k); f = mr.FURN[k]; a = mr.AH[k]
        if k == "1":
            right = [((f[2] - .2, f[3] - .2), f"AIR HANDLER AH-1 (downflow):\n{a['model']} + {a['kit']}, {a['kw']} kW,\n17-9/16 x 21 in., 45 in. tall", SUP, True),
                     (((mr.R1B_BAYS[1][0] + mr.R1B_BAYS[1][1]) / 2 + .3, (mr.R1B_WALL[0] + mr.R1B_WALL[1]) / 2), "AL-RET's two metal stacks in\nthe wall, up from the basement", RET, False),
                     ((mr.F1_OPENING[2] - .1, mr.F1_OPENING[1] + .2), "Supply opening DOWN through\nthe floor (crossed), under AH-1", SUP, False),
                     ((mr.F_CD["1"][0], mr.F_CD["1"][1] - .1), "Condensate (brown), 1 in.:\nthe coil's drain, a trap,\nto the drain stack", CDC, False),
                     ((mr.CD_STACK[0] + .06, mr.CD_STACK[1]), "Exposed at the back (no chase):\nthe 2 in. drain stack (brown);\nApt B's drains go down it", INK, False),
                     ((22.3, 17.0), "Pan drain, 1 in., to the\nsame stack", CDC, False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-1: electric, 55 gal,\n22-1/4 in. across, in a 26 in. pan; leak\nshutoff built in; relief pipe (tan dot)\nto 6 in. over the pan; 240 V box on top", INK, True),
                     ((mr.WH_XTANK["p"][0] + .2, mr.WH_XTANK["p"][1] + .2), "EXPANSION TANK, 2 gal (blue ring),\non the cold pipe over the heater.\nRings behind it: Apt A's cold and hot\nDOWN to the basement ceiling", CWC, True),
                     ((mr.WH_COLD[0] + .3, pr.YCW), "Cold in (blue, shutoff on the\ndrop), hot out (red), 3/4 in.:\nto bath 2's pipe chase", CWC, False)]
            left = [((xw - .1, rt["at"] + .6), "RETURN A1-RET\n30 x 8 in. grille OVER\nthe doors (dashed),\nboxed into AH-1's\nreturn box", RET, True),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((19.5, mr.SERVICE[1].centroid.y - .3), "Working space\n30 x 30 in. in front\nof each appliance\n(dashed)", SUP, False),
                    ((mr.LS_CLOSET[0][0], mr.LS_CLOSET[0][1] - .9), "Line set LS-1 (red\ndots): up the front\ncorner, under the\nceiling, out through\nthe kitchen wall", LS, False),
                    ((pr.RS[0] - .03, pr.RS[1]), "WATER SERVICE RISER,\n1-1/4 in., just inside the\ndoors: the MAIN VALVE OF\nTHE HOUSE on it, 4 ft up\n(solid bow-tie). Apt A's\nvalve on the stub beside it", CWC, True),
                    (((mr.KSTACK[0] + mr.KSTACK[2]) / 2, mr.KSTACK[1] + .1), "A1-KIT's 4 x 8 in.\nstack, up from the\nbasement to the\nkitchen register", SUP, True)]
        else:
            right = [((f[2] - .2, f[3] - .2), f"AIR HANDLER AH-2 (upflow):\n{a['model']}, {a['kw']} kW strips,\nwall-mount, 20-1/4 x 16-1/8 in.,\non a 16 in. return platform", SUP, True),
                     ((mr.F2_OPENING[2] - .1, mr.F2_OPENING[1] + .2), "Supply opening UP between\ntwo ceiling joists (crossed);\nits plenum on AH-2 (dashed)", SUP, False),
                     ((mr.F_CD["2"][0], mr.F_CD["2"][1] - .1), "Condensate (brown), 1 in.:\nthe coil's drain, a trap,\nto the drain stack", CDC, False),
                     ((mr.CD_STACK[0] + .06, mr.CD_STACK[1]), "The 2 in. drain stack (a capped\ncleanout tee at its top), exposed", INK, False),
                     ((22.3, 17.0), "Pan drain, 1 in., to the stack", CDC, False),
                     ((wh[0] + .75, wh[1] - .5), "WATER HEATER WH-2: electric, 50 gal,\nin a 26 in. pan (no leak valve:\nowner); relief pipe (tan dot)", INK, True),
                     ((mr.WH_XTANK["p"][0] + .2, mr.WH_XTANK["p"][1] + .2), "EXPANSION TANK, 2 gal (blue ring),\non the cold pipe over the heater", CWC, True),
                     ((mr.WH_COLD[0] + .3, pr.YCW), "Cold in (shutoff on the drop),\nhot out, to bath 2's pipe chase", CWC, False)]
            left = [((c[0] + .05, rt["at"] + .6), "RETURN B-RET\n24 x 14 in. filter grille,\nlow, in the platform's\nface under the\nshortened doors", RET, True),
                    ((pr.RB[0] - .03, pr.RB[1]), "Cold riser CW-B, 1 in.,\nfrom the main valve below:\nApt B's VALVE on its stub\n(bow-tie), inside the doors", CWC, True),
                    ((xw - .45, a0 + .5), "Bifold doors, 4'-5\"\nwide, shown open", "#6b4f22", False),
                    ((mr.LS_CLOSET[1][0], mr.LS_CLOSET[1][1] + .9), "Line set LS-2\n(red dots)", LS, False),
                    ((20.32, pr.YHW), "Cold and hot on to\nbath 1, in the hall's\nsoffit (PB-103)", CWC, False)]
        _col_notes(bg, P, px + pw + .1, py, py + ph - .02, right); _col_notes(bg, P, px - .1, py, py + ph - .02, left, ha="right")
    # ---- key and notes under the plans
    yk = yt - .2 - ph - .32; xk = .7
    m.h2(bg, xk, yk, "IN THE PLANS", 6.0); yk -= .2
    key = [("joist", "Joist as ASSUMED: look before cutting"), ("wall", "Framed wall: gypsum each face, studs between"), ("ring", "Riser: a pipe going up"),
           ("ls", "Refrigerant line set"), ("svc", "30 x 30 in. working space, doors open"), ("open", "Opening through the floor or ceiling (crossed)"),
           ("water", "Cold (blue) and hot (red) water; bow-tie = shutoff"), ("cd", "Condensate, pan drain: 1 in. PVC, 2 in. stack; box = trap"), ("fire", "Firestop ring where a pipe passes the 1-hr floor")]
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
        elif kind == "gas": bg.plot([x, x + .34], [y, y], color=GASC, lw=1.3)
        elif kind == "water": bg.plot([x, x + .34], [y + .025, y + .025], color=CWC, lw=1.3); bg.plot([x, x + .34], [y - .025, y - .025], color=HWC, lw=1.3)
        elif kind == "cd": bg.plot([x, x + .34], [y, y], color=CDC, lw=1.3)
        elif kind == "svc": bg.add_patch(MPoly([(x + .06, y - .055), (x + .28, y - .055), (x + .28, y + .055), (x + .06, y + .055)], closed=True, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5))))
        elif kind == "open":
            bg.add_patch(MPoly([(x + .08, y - .055), (x + .26, y - .055), (x + .26, y + .055), (x + .08, y + .055)], closed=True, fc="#f7f1fb", ec=SUP, lw=.5, ls=(0, (2, 1.2))))
            bg.plot([x + .08, x + .26], [y - .055, y + .055], color=SUP, lw=.3); bg.plot([x + .08, x + .26], [y + .055, y - .055], color=SUP, lw=.3)
        bg.text(x + .44, y, t, fontsize=4.8, color=INK, va="center")
    yk -= 4 * .19 + .14; yh = yk
    m.h2(bg, xk, yk, "HOW THE TWO CLOSETS WORK", 6.0); yk -= .2
    a1, a2 = mr.AH["1"], mr.AH["2"]
    for t in [f"CLOSET 1 (Apt A). AH-1, {a1['model']} with heat kit {a1['kit']} ({a1['kw']} kW) and downflow kit {a1['downkit']}, stands over its supply opening and blows DOWN through the floor "
              "into a plenum on the basement ceiling. Its return box on top takes A1-RET (the grille over the doors) and AL-RET's two stacks in the south wall. WH-1: electric.",
              f"CLOSET 2 (Apt B). AH-2, {a2['model']} ({a2['kw']} kW strips built in), stands upright on a 16 in. platform that reaches the doors; B-RET is the filter grille in the platform's "
              "face, under the shortened door leaves. Its supply plenum on its top steps west over the joist bay and rises between two ceiling joists into the attic. WH-2: electric.",
              "ALL-ELECTRIC (owner, 14 Dec 2026): no furnace, no gas, no vent or intake pipes, nothing through the roof. Each air handler: 240 V from its own breaker (EB-008), "
              "its disconnect at the unit (AH-1: the heat kit's breaker; AH-2: its pull-out), a heat-pump thermostat (heat pump + auxiliary heat).",
              "SMALL PIPES. Each coil's condensate (a trap; no neutralizer) and each pan's drain run in 1 in. pipes to ONE 2 in. drain stack in the back corner (exposed), oversized on purpose, "
              "down to its own trapped receptor in the basement (PB-201). WATER: the service rises just inside closet 1's doors with the MAIN VALVE OF THE HOUSE "
              "4 ft up; each apartment's 1 in. valve is on its stub there. A listed firestop at each pipe in the 1-hour floor. No chase: every pipe in the closets is exposed."]:
        yk = m.para(bg, xk, yk, t, 118, fs=5.0, lh=.135) - .06
    # ---- the checklist: every connection each appliance needs, and whether the model joins it
    xt = 7.35; yt2 = yh
    m.h2(bg, xt, yt2, "EVERY HOOKUP TO THE AIR HANDLERS AND WATER HEATERS", 6.0); yt2 -= .15
    bg.text(xt, yt2, "joined = checked by the model, in plan: the pipe lands on the connection and runs unbroken to its own apartment's riser or stack. "
            "drawn = drawn here and on MB-402, not checked. Heights: MB-402.", fontsize=4.3, color=m.MUTE if hasattr(m, "MUTE") else INK, va="center"); yt2 -= .14
    rows = [["Appliance", "Connection", "What it is, where it goes", "Apt A", "Apt B", "Drawn on"]]
    for g_, c_, w_, st_, sh_ in pr.hookups(): rows.append([g_, c_, w_, st_["1"], st_["2"], sh_])
    yt2 = m.table(bg, xt, yt2, [.78, .92, 2.62, .44, .44, .78], rows, fs=3.7, rh=.118)
    if min(yk, yt2) < .8: print(f"   MB-401 notes run off the sheet (y {min(yk, yt2):.2f})")
    m.sx.save(fig, "MB-401", pdf)


def section_sheet(pdf, m):
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED; E = mr.els()
    hold = getattr(m, "HOLD_3D", False)                                   # owner: no 3D renders until asked
    notes = [("This sheet", ["The two stacked mech. closets in", "section, to build from. Plans of each", "closet: MB-401. The 3D view of the", "same: on hold until the owner asks."] if hold else
              ["The two stacked mech. closets twice:", "a section to build from, and the same", "thing in 3D to see how it goes together.", "Plans of each closet: MB-401."]),
             ("The section", ["Cut north-south through both closets,", "looking west from the hall side. South", "is on the left. Framing sizes, the 8'-0\"", "ceilings and the 6/12 roof are ASSUMED:",
                              "check on site."]),
             ("The 3D view", ["Seen from the hall with the door wall", "and the kitchen wall taken away;", "north is on the right. Not to scale."]),
             ("Colours", ["Purple: supply air. Blue: return air.", "Red dots: refrigerant line sets. Dark", "red: the 1-hour floor and its firestops.", "Thin blue and red: cold and hot",
                          "water. Brown: relief pipe, condensate", "and the pans' drains. Grey dashes:", "power (electrical set)."]),
             ("Hookups", ["Every connection each air handler and", "heater needs is drawn joined here", "and listed, with its check, on MB-401.",
                          "Heights of the small pipes are typical:", "the chosen models' manuals govern.", "No vents, no gas (all-electric)."])]
    if hold: notes = [n for n in notes if n[0] != "The 3D view"]
    fig, bg = m.sheet("MB-402", "Mech. closets: section" + ("" if hold else " and 3D"), "Front building · both apartments", notes,
                      scale="Section 3/8 in. = 1 ft on 11 x 17" + ("" if hold else " · 3D view not to scale"))
    m.head(bg, "The two stacked mech. closets: a section to build from" + ("" if hold else ", and the same thing in 3D"))
    s2 = .375; YN, YS = 14.05, 22.75; zb, ztop = -2.0, 21.9
    m.h2(bg, .7, 9.9, "1  SECTION THROUGH BOTH CLOSETS, LOOKING WEST", 6.2)
    bg.text(.7, 9.75, "3/8 in. = 1 ft · south is on the left · roof 6/12 assumed", fontsize=4.6, color=GREY, va="center")
    bx = 1.95; by = 9.6 - (ztop - zb) * s2
    S, G = closet_section2(bg, m, bx, by, s2, YN, YS, zb, ztop)
    c = mr.CLOSET; f = mr.FURN["1"]; f2 = mr.FURN["2"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; wh = mr.WH["1"]; ch = mr.CHASE; fy = (f[1] + f[3]) / 2; fy2 = (f2[1] + f2[3]) / 2
    import b441_pr as pr
    H = mr.HOOK; jy = mr.WH_JBOX[1]; cdy = mr.CD_STACK[1]
    def lab(y, z, t, col=INK, ha="center", rot=0, fs=3.9, bold=False):
        bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=m.HALO, rotation=rot, linespacing=1.08, zorder=12, fontweight="bold" if bold else "normal")
    lab(fy, sum(Z1["furn"]) / 2 + .7, "AH-1", col=SUP, fs=5.0, bold=True)
    lab(fy, sum(Z1["ret"]) / 2 + .2, "return\nbox", col=RET, fs=3.8); lab(wh[1] + .38, 3.9, "WH-1", fs=5.0, bold=True)
    lab(fy2, F2Z + sum(Z2["furn"]) / 2 + .7, "AH-2", col=SUP, fs=5.0, bold=True)
    lab(wh[1] + .38, F2Z + 3.9, "WH-2", fs=5.0, bold=True)
    lab((ch[1] + ch[3]) / 2 + .32, 2.2, "RISERS, EXPOSED", col="#55606a", fs=3.6, rot=90); lab((ch[1] + ch[3]) / 2 + .47, F2Z + 2.3, "RISERS, EXPOSED", col="#55606a", fs=3.6, rot=90)
    lab(21.5, 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90); lab(21.5, F2Z + 4.2, "BEDROOM 2", col=GREY, fs=3.7, rot=90)
    lab(14.2, 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90); lab(14.2, F2Z + 3.6, "KITCHEN", col=GREY, fs=3.7, rot=90)
    lab(21.7, G["C2z"] + 1.3, "ATTIC", col="#8a7420", fs=3.7); lab(15.6, -1.5, "BASEMENT", col=GREY, fs=3.7)
    PS = lambda y, z: S(y, z)
    right = [((18.5, G["rr"](18.5) + mr.ROOF_T + .2), "Roof: no appliance vent or\nboot (all-electric)", INK, False),
             ((15.3, G["C2z"] + 1.0), "Attic: R-49 blown insulation;\nthe trunk wrapped R-8", "#8a7420", False),
             ((YN, F2Z + mr.LS_WALL_Z), "LS-2 out under the kitchen\nceiling to HP-2 (MB-202)", LS, True),
             ((pr.YCW, F2Z + H["cw_z"]), "Cold in (blue, with its shutoff) and hot\nout (red), 3/4 in., to bath 2's chase.\nBlue box: the 2 gal expansion tank", CWC, False),
             ((c[1] + .05, F2Z + 5.35), "120 V receptacle for servicing\n(electrical set)", ELC, False),
             ((jy, F2Z + H["wh_top"] + .09), "240 V box on the tank's top: its\nown 30 A 2-pole breaker, 10/2,\nhard-wired (electrical set)", ELC, False),
             ((wh[1] - mr.WH_R - .045, F2Z + 2.9), "Relief valve pipe, down to\n6 in. over the pan", "#8a5a2b", False),
             ((wh[1] - 1.0, F2Z + .1), "26 in. pan; its 1 in. drain (brown)\nto the 2 in. drain stack at the back", CDC, False),
             ((15.0, 8.5), "1-HOUR FLOOR: in the back corner\nonly the 2 in. drain stack passes,\nfirestopped (red collar). All\nthe floor's crossings: MB-003", RATED, True),
             ((YN, mr.LS_WALL_Z), "LS-1 out under the kitchen\nceiling to HP-1", LS, True),
             ((pr.RS[1], 4.0), "WATER SERVICE RISER (blue), in\nfront of the tank, just inside the\ndoors: the MAIN VALVE OF THE\nHOUSE, 4 ft up. On up as CW-B\nto Apt B's valve in closet 2", CWC, True),
             ((pr.YCW, H["cw_z"]), "Cold in, hot out, receptacle:\nas on the second floor", CWC, False),
             ((jy, H["wh_top"] + .09), "240 V box, relief pipe, pan and\nits drain: as on the second floor", ELC, False),
             ((15.2, -.5), "First floor: joists assumed\nnorth-south (seen from the side)", "#6b4f22", False)]
    left = [((fy + .4, G["zt"] + .33), "Supply plenum and the\n14 x 8 trunk in the attic", SUP, True),
            ((fy + .5, F2Z + Z2["sup"][0] + 1.2), "AH-2's supply plenum, up\nbetween two ceiling joists", SUP, False),
            ((fy2 + .58, F2Z + sum(Z2["furn"]) / 2), f"AH-2, upflow ({mr.AH['2']['kw']} kW):\nair in at the bottom", SUP, False),
            ((18.9, F2Z + .7), "B-RET: 24 x 14 filter\ngrille in the 16 in.\nplatform's face", RET, True),
            ((fy + .58, sum(Z1["ret"]) / 2), "Return box: A1-RET\n(over the doors) and\nAL-RET's two stacks\nenter here", RET, True),
            ((fy + .58, sum(Z1["furn"]) / 2), f"AH-1, downflow ({mr.AH['1']['kw']} kW):\nair in at the top, coil\nand strips inside", SUP, False),
            ((fy + .7, G["zp"] + .3), "Plenum on the basement\nceiling; the 16 x 8 trunk\nleaves east (toward you)", SUP, True)]
    left += [((f2[3] - .14, F2Z + mr.LS_COIL_Z["2"] + .12), "Line set LS-2 onto\nthe coil's two stubs", LS, False),
             ((f2[1] + .35, F2Z + 6.0), "240 V from the ceiling: its own\nbreaker; pull-out disconnect\nbuilt in (electrical set)", ELC, False),
             ((mr.F_CD["2"][1], F2Z + H["cd_run"]["2"]), "Condensate, 1 in. PVC: the\ncoil's drain, a trap, to the\n2 in. stack (no neutralizer)", CDC, False),
             ((f[1] + .35, 7.0), "240 V: its own breaker; the\nheat kit's breaker at the unit", ELC, False),
             ((mr.F_CD["1"][1], H["cd_run"]["1"]), "Condensate: the coil's drain,\na trap, to the stack", CDC, False),
             ((f[3] - .14, mr.LS_COIL_Z["1"] - .12), "Line set LS-1 onto\nthe coil's stubs", LS, False),
             ((cdy, -1.3), "The drain stack (brown), down\nto the basement (plumbing set)", INK, False)]
    for z, t in ((0.0, f"FIRST FLOOR\nEL {E['ff1']:.1f}"), (F2Z, f"SECOND FLOOR\nEL {E['ff2']:.1f}")):
        left.append(((YS, z), t, INK, True))
    _col_notes(bg, PS, S(YN, 0)[0] + .32, by + .05, 9.55, right, fs=3.9); _col_notes(bg, PS, S(YS, 0)[0] - .12, by + .05, 9.55, left, fs=3.9, ha="right")
    def dim(y, z0, z1, t, dx=.07):
        (a, b), (c_, d_) = S(y, z0), S(y, z1); bg.plot([a, c_], [b, d_], color="#333", lw=.35, zorder=10)
        for e_ in (b, d_): bg.plot([a - .03, a + .03], [e_ - .03, e_ + .03], color="#333", lw=.55, zorder=10)
        bg.text(a + dx, (b + d_) / 2, t, fontsize=3.5, rotation=90, ha="center", va="center", color=INK, path_effects=m.HALO, zorder=12)
    dim(20.6, 0.0, 8.0, "8'-0\" (assumed)"); dim(20.6, F2Z, F2Z + 8.0, "8'-0\" (assumed)")
    if hold:
        m.sx.save(fig, "MB-402", pdf); return
    m.h2(bg, 7.0, 9.9, "2  THE SAME, IN 3D: BOTH CLOSETS CUT OPEN", 6.2)
    bg.text(7.0, 9.75, "Seen from the hall; the door wall and the kitchen wall are taken away · not to scale", fontsize=4.6, color=GREY, va="center")
    import b441_m4
    b441_m4.closets(bg, m, 7.0, .75, 13.2, 9.6)
    m.sx.save(fig, "MB-402", pdf, dpi=b441_m4.r3d.DPI)
