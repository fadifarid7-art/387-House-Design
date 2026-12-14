"""390 Forest Ave builder set: plumbing and gas sheets P-001 (notes, schedules, risers) and P-101 to P-104 (one per level).
The house is gutted to the studs: every pipe, fixture and water heater here is new. Every position is worked out from the plan
model in build390 (rooms, fixtures, stack, range fuel); only small offsets are typed here.
Design intent only, IPC / IFGC used as the layout guide: to be confirmed by the licensed plumber and gas fitter."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matplotlib.patches import Rectangle, Polygon as MPoly  # noqa: E402

import build390 as b  # noqa: E402
b.REV_A.update({n: "REV 1 · 2 DEC 2026" for n in ("P-001", "P-101", "P-102", "P-103", "P-104")})   # re-issued: 50-gal tanks, pans and funnel drains, current plans
from common import INK, GREY, table, plt  # noqa: E402

DRC, VTC, CWC, HWC, GSC = "#2a2f36", "#2e7d32", "#1565c0", "#c62828", "#a8760a"
COL = dict(D=DRC, V=VTC, C=CWC, H=HWC, G=GSC, P="#6a4c93", E=GREY, K=INK)
DASH = dict(V=(3, 2), H=(7, 2), G=(6, 2, 1.2, 2), P=(1.3, 1.6))          # dash patterns in points; D and C are solid
LWD = {"4": 2.6, "3": 2.1, "2": 1.4, "1.5": 1.0, "1": 1.9, "3/4": 1.5, "1/2": 0.8, "v": 0.9, "pd": 0.8}
DV = {"x+": (1, 0), "x-": (-1, 0), "y+": (0, 1), "y-": (0, -1)}
TUBEND = {3: ("x-", "x-"), 4: ("y+", "y+"), 5: ("x-",), 6: ("x-", "x+")}      # valve end of each tub in L["fx"] order (the access panels on the A sheets)
GASCAP = {40: (81, 170, 320), 50: (72, 151, 284), 70: (60, 126, 237)}        # IFGC Table 402.4(2): cfh for 1/2, 3/4, 1 in. Sch. 40 pipe, 0.5 in. w.c. drop
GASRUN = {3: ("Lower", 40, 40), 4: ("Middle", 50, 40), 5: ("Upper", 70, 40)}  # kitchen level: (flat, ASSUMED longest run in ft, furnace input in 1000 Btu/h: M-001)
# water heaters: ELECTRIC tanks (owner, tenants pay utilities): no gas, no vent. A, B 50 gal (Rheem XE50T06ST45U1: 20-1/4 x 58-7/8 in.);
# C 55 gal (Rheem Gladiator XE55T12CS45U0: 22-1/4 x 57 in., leak shutoff built in). 4,500 W, 240 V each, own 30 A 2-pole breaker (E-008)
WHS = {"A": ("50", "61", "Rheem XE50T06ST45U1", 24), "B": ("50", "61", "Rheem XE50T06ST45U1", 24), "C": ("55", "74", "Rheem Gladiator XE55T12CS45U0", 26)}   # gal, first hour, e.g., pan in.
RANGE_FUEL = {**b.RANGE_FUEL, 5: "electric"}                                  # every range is electric (E sheets, design basis); build390 records the old gas range upstairs


def gas(fl):
    """Gas pipe sections of one flat: (name, load cfh, size, table capacity). Longest-run method; the main is never under 3/4 in.
    The furnace is the only gas load: the water heaters, ranges and dryers are electric."""
    _, run, furn = GASRUN[fl]; rng = 65 if RANGE_FUEL[fl] == "gas" else 0; out = []
    for j, (sec, load) in enumerate([("Meter to closet", furn + rng), ("Furnace drop", furn)] + ([("Branch to range", rng)] if rng else [])):
        i = max(next(i for i, c in enumerate(GASCAP[run]) if c >= load), 1 if j == 0 else 0)
        out.append((sec, load, ("1/2", "3/4", "1")[i], GASCAP[run][i]))
    return out


def X(v): return ("x", v)
def Y(v): return ("y", v)


def R(p, *mv):
    """Pipe route: start point, then X(to)/Y(to) square moves or plain points."""
    pts = [tuple(p)]
    for m in mv:
        x, y = pts[-1]; pts.append((m[1], y) if m[0] == "x" else (x, m[1]) if m[0] == "y" else tuple(m))
    return pts


def rm(fl, no): return next(r for r in b.LV[fl]["rooms"] if r["no"] == no)["rects"][0]
def fxs(fl, k): return [f for f in b.LV[fl]["fx"] if f[0] == k]
def flange(f): return (f[1] + DV[f[3]][0], f[2] + DV[f[3]][1])            # toilet flange 12 in. off the wall on the bowl axis
def mid(f): return ((f[1] + f[3]) / 2, (f[2] + f[4]) / 2)


def tub(f, end):
    """Valve point (middle of the valve end) and drain point (7 in. in from it) of a tub."""
    (cx, cy), d = mid(f), DV[end]
    v = (f[3] if d[0] > 0 else f[1] if d[0] < 0 else cx, f[4] if d[1] > 0 else f[2] if d[1] < 0 else cy)
    return v, (v[0] - 0.6 * d[0], v[1] - 0.6 * d[1])


# The four new stacks (design intent, set out on site). S1 is stack S of the A, E and M sheets, in the chase strip on levels 4 to 6; in the lower
# flat it offsets in the floor framing into the 2x6 wet wall, where the plans draw it. S2 stands in the boxed-out section by the west wall that all three
# flats show (A-101 note 18, A-102 note 21, A-103 note 10): likely the old stack. S3 in the wall behind the toilet of bath 205; S4 where the middle
# flat's kitchen wall meets the wall below.
S1 = b.STACK; S1L = {3: (17.68, 8.9)}
def s1(fl): return S1L.get(fl, S1)
VR0 = (17.55, 6.6); RH, RC = (16.9, 6.55), (17.15, 6.55)      # vent riser, attic hot + cold risers: in the chase strip (the 2x6 wet wall below)
S2 = (8.5, 26.8)                                             # fits the boxed-out sections of levels 4 and 5
S2L3 = (6.67, 26.46)                                         # level 3: in the new box-out on the pier between the north windows (A-101 note 18)
FR = (17.7, 8.25)                                            # feeder rise (b390_e.FEEDER_UP): B and C go up on level 3, C on level 4
S3 = {fl: (fxs(4, "wc")[1][1] - 0.2, y) for fl, y in ((3, rm(3, "101")[1] - 0.17), (4, rm(4, "205")[1] - 0.17), (5, rm(5, "301")[3] + 0.17))}
S4 = {fl: (x, rm(4, "202")[3] + 0.17) for fl, x in ((3, (rm(3, "102")[2] + rm(3, "104")[0]) / 2), (5, 20.8), (6, (rm(6, "405")[2] + rm(6, "407")[0]) / 2))}   # level 5: inside the stair wall
S4[4] = S4[3]
PANR = {3: 1.04, 4: 1.04, 5: 1.12}                           # 24 in. pan (C: 26 in.), about 1 in. more outside


def pair(p, z, pts, d=0.25, hot_first=False):
    """Cold along pts and hot beside it, d ft to the left of the direction of travel (right if d < 0)."""
    from shapely.geometry import LineString
    q = LineString(pts).offset_curve(d, join_style=2); p("C", z, list(pts)); p("H", z, list(q.coords))


def base(fl):
    """Recorders for one level, the tubs (valve point, drain point, rect), a drain mark at every bath fixture, and the dishwasher's hot line and drain hose."""
    P, S = [], []
    tubs = [tub(f, e) + (f,) for f, e in zip(fxs(fl, "tub"), TUBEND[fl])]
    for (tv, td, f), w, v in zip(tubs, fxs(fl, "wc"), fxs(fl, "van")):
        S.extend([("trap", td[0], td[1], 0.13), ("trap",) + flange(w) + (0.22,), ("trap",) + mid(v) + (0.13,)])
    for d in fxs(fl, "dw"):             # both lines drawn on the room side of the counter, clear of the supply lines at the wall
        a, c, k = mid(d), mid(fxs(fl, "sinkbase")[0]), mid((0,) + next(r for r in b.LV[fl]["rooms"] if r["kind"] == "kitchen")["rects"][0])
        n = math.hypot(c[0] - a[0], c[1] - a[1]); nx, ny = -(c[1] - a[1]) / n, (c[0] - a[0]) / n; sg = 1 if nx * (k[0] - a[0]) + ny * (k[1] - a[1]) > 0 else -1
        for sy, o in (("H", 0.3 * sg), ("D", 0.55 * sg)): P.append((sy, "1/2", [(c[0] + nx * o, c[1] + ny * o), (a[0] + nx * o, a[1] + ny * o)]))
        S.append(("dot", a[0] + nx * 0.3 * sg, a[1] + ny * 0.3 * sg, "H"))
    for a in b.LV[fl].get("ap", []):    # access panels, as on the A sheets
        S.append(("ap", (a[0] + a[2]) / 2, (a[1] + a[3]) / 2, "v" if a[0] == a[2] else "h"))
    s = lambda *a: S.append(a)
    return P, S, (lambda sy, z, *a: P.append((sy, z, R(*a)))), s, (lambda x, y, t, c, w="m", ha="center", va="center": s("tag", x, y, t, c, w, ha, va)), tubs


def kit(p, s, fl, fd, pd, tp, cd, dv, ls, fdv, cw=None):
    """What every water heater gets on the plans (its valve train is detail 1 on P-001): the 24 in. pan with leak sensor LS, the funnel drain FD
    beside it, and dotted into FD: the pan drain PD, the T&P relief pipe and the furnace + coil condensate CD. DV: the heater's drain valve.
    fdv: the FD's vent, from the FD to where it goes up a wall. cw: (heater SOV, ASV, ET) points on the heater's cold line."""
    wh = fxs(fl, "wh")[0][1:]
    s("pan", *wh, PANR[fl]); s("fd", *fd); s("dv", *dv)
    if ls: s("ls", *ls)                                          # WH-C: its leak shutoff is built in (no LS, no ASV)
    for q in (pd, tp, cd): p("P", "pd", *q)
    p("V", "v", *fdv); s("vup", *fdv[-1])
    if cw:
        (vx, vy, vo), asv, et = cw; s("valve", vx, vy, "C", vo)
        if asv: s("asv", *asv)
        if et: s("et", *et)


KSTAG = "Sink: 1-1/2\" trap, 2\" drain %s;\nvent: %s.\nDW: hot off the sink stop; drain to the sink\ntailpiece with a high loop."
MCTAG = "%s: see the enlarged plan and P-001 detail 1.\nNew 3/4\" CW and %s\" gas arrive here: the meters\nexist, but where they are is not recorded"


def plan3():
    P, S, p, s, T, tubs = base(3); B1, B2, HA, MC, KT = (rm(3, n) for n in ("106", "108", "107", "105", "102"))
    (TV1, TD1, t1), (TV2, TD2, t2) = tubs; f1, f2 = [flange(w) for w in fxs(3, "wc")]; l1, l2 = [mid(v) for v in fxs(3, "van")]
    wh, fu, wd, sk, dw = fxs(3, "wh")[0][1:], fxs(3, "furnace")[0], fxs(3, "wdstack")[0], fxs(3, "sinkbase")[0], fxs(3, "dw")[0]
    S1_, ww, xb, ks, s4, xw2 = s1(3), (B1[2] + MC[0]) / 2, B1[2] - 0.33, mid(sk), S4[3], B2[0] + 0.32     # ww: the 2x6 wet wall; xb, xw2: bath branches
    wb, fd, ybd = (ww, mid(wd)[1] + 0.65), (20.35, MC[3] - 0.26), HA[1] + 0.35          # washer box behind the stacked W/D; FD-A by the hall wall, off the aisle; building drain
    # drains, all below the floor. A 4 in. building drain under the hall: bath 1 and the washer at its head, then S1's base, then FD-A 30 in. min.
    # downstream (IPC 704.3); bath 2 on its own to the building drain; kitchen to S4
    p("D", "2", TD1, Y(t1[4] + 0.3), X(xb), Y(f1[1])); p("D", "3", f1, X(xb), Y(ybd)); p("D", "1.5", l1, X(xb)); p("D", "2", wb, X(xb))
    p("D", "4", (xb - 0.3, ybd), X(21.6)); s("arrow", 21.6, ybd, 22.45, ybd, "D"); p("D", "3", S1_, Y(ybd)); p("D", "2", fd, Y(ybd))
    p("D", "1.5", l2, X(xw2)); p("D", "2", (xw2, l2[1]), Y(f2[1])); p("D", "3", f2, X(xw2), Y(t2[4] + 0.25)); p("D", "2", TD2, X(xw2), Y(t2[4] + 0.25))
    s("arrow", xw2, t2[4] + 0.25, MC[2] - 0.15, t2[4] + 0.25, "D"); p("D", "2", ks, X(s4[0] - 0.45), Y(s4[1]), X(s4[0]))
    p("V", "v", (xb, t1[4] + 0.3), X(ww + 0.14), Y(l1[1])); p("V", "v", (B2[0] - 0.17, TV2[1] + 0.45), Y(l2[1])); p("V", "v", (B2[0] - 0.17, wd[4] + 0.12), X(VR0[0]), Y(VR0[1]))
    for q in ((ww + 0.14, l1[1]), (ww + 0.14, f1[1] + 0.4), (ww + 0.14, wb[1] + 0.45), (ww + 0.14, t1[4] + 0.3), (B2[0] - 0.17, l2[1]), (B2[0] - 0.17, f2[1] + 0.45),
              (B2[0] - 0.17, TV2[1] + 0.45)): s("vup", *q)
    for q in (ks, wb): s("trap", q[0], q[1], 0.13)
    for q in (S1_, S2L3, S3[3], s4): s("stk", *q)
    p("D", "3", S2, (S2[0] - 0.34, S2L3[1]), S2L3); s("up", S2[0], S2[1], "K")                      # S2 offsets in this ceiling, two 45s, into the pier box
    s("co", xb - 0.3, ybd); s("co", S2L3[0], S2L3[1] - 0.8); s("co", S3[3][0] - 0.45, S3[3][1] + 0.3); s("co", s4[0], s4[1] + 0.95)
    s("co", xw2 + 0.35, t2[4] + 0.55); s("vr", *VR0); s("fr", *FR)
    # water heater WH-A: pan, leak sensor, heater SOV, ASV, ET; funnel drain FD-A by the hall wall, its vent up that wall (P-001 detail 1)
    kit(p, s, 3, fd, [(wh[0] + 0.75, wh[1] + 0.72), (fd[0] - 0.13, fd[1] - 0.11)], [(wh[0] + 0.92, wh[1]), (fd[0] + 0.13, wh[1]), (fd[0] + 0.13, fd[1] - 0.15)],
        [(fu[1] + 0.15, fu[4]), (fu[1] + 0.15, fu[4] + 0.13), (MC[0] + 0.02, fu[4] + 0.13), (MC[0] + 0.02, fd[1] + 0.08), (fd[0] - 0.17, fd[1] + 0.08)],
        (wh[0] + 0.8, wh[1] - 0.46), (wh[0] - 0.69, wh[1] - 0.69), [(fd[0] + 0.12, fd[1] + 0.12), (fd[0] + 0.2, MC[3] + 0.17)],
        ((fd[0] - 0.07, wh[1] + 0.5, "h"), (wh[0] + 0.84, wh[1] + 0.5), (fd[0] - 0.15, wh[1] + 0.25)))
    # water: service at the hall wall, flat shutoff, heater; trunks in the ceiling: the hall, then bath 1 (down its wet wall), bath 2, kitchen
    IN = (fu[3] + 0.28, MC[3] - 0.16); xc, xh, yc, yh = IN[0] + 0.3, IN[0] + 0.55, HA[1] + 0.73, HA[1] + 0.98
    p("C", "3/4", IN, Y(wh[1] + 0.5), X(wh[0] + 0.58)); p("H", "3/4", (wh[0] + 0.58, wh[1] - 0.25), X(xh), Y(yh)); p("C", "3/4", (IN[0], wh[1] + 0.85), X(xc), Y(yc))
    s("in", IN[0], IN[1], "C"); s("valve", IN[0], IN[1] - 0.33, "C", "v")
    xbc, xbh, xkc, xkh = B1[0] + 3.1, B1[0] + 2.85, HA[0] + 1.48, HA[0] + 1.73
    p("C", "3/4", (xc, yc), X(xkc)); p("H", "3/4", (xh, yh), X(xkh)); p("C", "3/4", (xc, yc), X(MC[2] - 0.19), Y(TV2[1] - 0.15), X(TV2[0] - 0.12)); p("H", "3/4", (xh, yh), X(MC[2] + 0.06), Y(TV2[1] + 0.15), X(TV2[0] - 0.12))
    p("C", "1/2", (xbc, yc), Y(t1[4] + 0.55), X(TV1[0] + 0.45), Y(TV1[1] + 0.15)); p("H", "1/2", (xbh, yh), Y(t1[4] + 0.8), X(TV1[0] + 0.2), Y(TV1[1] - 0.15))
    p("C", "1/2", (xbc, wb[1] + 0.15), X(wb[0] - 0.12)); p("H", "1/2", (xbh, wb[1] - 0.12), X(wb[0] - 0.12)); p("C", "1/2", (xbc, l1[1] + 0.15), X(l1[0])); p("H", "1/2", (xbh, l1[1] - 0.15), X(l1[0]))
    p("C", "1/2", (xbc, f1[1] + 0.35), X(f1[0] + 0.55))
    p("C", "3/4", (xkc, yc), Y(KT[1] + 0.35), X(sk[1] - 0.55), Y(ks[1] - 0.15), X(sk[1] + 0.25)); p("H", "3/4", (xkh, yh), Y(KT[1] + 0.1), X(sk[1] - 0.3), Y(ks[1] + 0.15), X(sk[1] + 0.25))
    for q in ((xbc, l1[1] + 0.15, "C"), (xbh, l1[1] - 0.15, "H"), (f1[0] + 0.55, f1[1] + 0.35, "C"), (wb[0] - 0.12, wb[1] + 0.15, "C"), (wb[0] - 0.12, wb[1] - 0.12, "H"),
              (MC[2] - 0.19, l2[1] + 0.15, "C"), (MC[2] + 0.06, l2[1] - 0.15, "H"), (MC[2] - 0.19, f2[1] + 0.35, "C"), (sk[1] + 0.25, ks[1] - 0.15, "C"), (sk[1] + 0.25, ks[1] + 0.15, "H")):
        s("dot", *q)
    s("tv", TV1[0] + 0.12, TV1[1]); s("tv", TV2[0] - 0.12, TV2[1])
    # gas: the furnace only (the water heater and range are electric), arriving clear of the return drop at the furnace's corner
    gz = gas(3); G0 = (fu[3] + 0.28, fu[4] + 0.19)
    p("G", gz[1][2], G0, Y(mid(fu)[1]), X(fu[3])); s("in", G0[0], G0[1], "G")
    s("gv", G0[0], mid(fu)[1] + 0.3, "v")
    rg = fxs(3, "range")[0]; T(rg[1] - 0.75, mid(rg)[1], "electric range:\nno gas", "E", "m", "right")
    # tags on the plan
    T(xb - 0.12, S1_[1] + 0.15, "3\"", "D", "m", "right"); T(14.2, t1[4] + 0.26, "2\"", "D", "m", "center", "top")
    s("lead", S1_[0], S1_[1] + 0.27, HA[0] + 2.2, HA[3] - 0.85, "S1 3\" (stack S) from above, in the 2x6\nwall; its base turns into a 4\" building\ndrain below the hall: bath 1 + washer at\nits head, S1 next, FD-A 30 in. min. past\nS1 (IPC 704.3). Route to the sewer: to\nbe found.", "D", "m", "left")
    s("lead", ww + 0.14, l1[1] - 0.9, B1[0] - 0.45, l1[1] + 0.55, "bath 1 and washer vents up in the\nwet wall, joined over 42\" into VR", "V", "m", "right")
    s("lead", VR0[0], VR0[1], B1[0] - 0.45, VR0[1] - 1.2, "VR 2\" vent riser: up the chase,\njoins S1 above the attic", "V", "m", "right")
    s("lead", B2[0] - 0.17, f2[1] + 0.45, B2[0] + 1.85, f2[1] + 1.4, "Bath 2: 3\" below the floor to the\nbuilding drain (CO); vents up this\nwall, across 105's ceiling to VR", "D", "m", "left")
    s("lead", S2L3[0], S2L3[1], S2L3[0] + 2.3, S2L3[1] - 2.0, "S2 3\" from above offsets in this ceiling\n(two 45s) into the new 7 in. box-out on\nthe pier (A-101 note 18); its CO behind an\naccess plate. Open the boxes above first:\nif they hold a flue, S2 moves (P-001)", "D", "m", "left")
    s("lead", S3[3][0], S3[3][1], S3[3][0] - 0.3, S3[3][1] + 1.5, "S3 3\" down from above in this wall;\nCO at base, on to the building drain", "D", "m", "center")
    s("lead", s4[0], s4[1], s4[0] + 0.7, s4[1] - 1.4, "S4 2\" in this wall: kitchen from above\nand this sink + DW; CO at base", "D", "m", "left")
    T(sk[1] - 0.9, dw[4] - 0.2, KSTAG % ("below the floor to S4", "an AAV under the sink (S4\nabove is a wet stack)"), "D", "m", "right", "top")
    s("lead", wh[0] + 0.5, wh[1] + 0.6, 21.3, HA[3] + 3.4, MCTAG % ("WH-A, F-A, FD-A in 105", gz[0][2]), "K", "m", "left")
    T(xh + 1.15, yh + 0.12, "3/4\" H+C in the hall ceiling", "C", "m", "center", "bottom"); T(xbc + 0.15, (yc + l1[1]) / 2, "1/2\"\nH+C", "C", "m", "left")
    T(xkh + 0.15, (HA[3] + KT[1]) / 2 + 0.2, "3/4\" H+C\nto kitchen", "C", "m", "left"); T(TV1[0] + 0.3, t1[4] + 0.92, "1/2\" H+C to the tub valve", "C", "m", "left", "bottom")
    s("lead", wb[0], wb[1], B1[0] - 0.45, wb[1] - 0.5, "washer box in the wet wall: 1/2\" H+C, HA;\n2\" standpipe and trap to the bath 1 line", "C", "m", "right")
    T(G0[0] + 0.15, G0[1] + 0.05, gz[1][2] + "\" G", "G", "m", "left", "bottom")
    # enlarged plan only
    s("lead", fd[0] - 0.12, fd[1] - 0.04, 19.35, fd[1] - 0.07, "FD-A", "D", "i", "right"); T(wh[0] + 0.96, wh[1] - 0.43, "DV", "P", "i", "left")
    T(fu[1] + 0.2, fu[4] + 0.06, "CD", "P", "i", "left", "bottom")
    s("lead", IN[0] + 0.1, IN[1] - 0.33, 21.0, 8.25, "flat\nSOV", "C", "i", "left")
    return P, S


def plan4():
    P, S, p, s, T, tubs = base(4); B2, B1, HL, MC, PS, KT = (rm(4, n) for n in ("206", "205", "207", "208", "210", "202"))
    (TV, TD, t2), (TV1, TD1, t1) = tubs; (f2, f1), w1 = [flange(w) for w in fxs(4, "wc")], fxs(4, "wc")[1]; v2, v1 = fxs(4, "van"); l2, l1 = mid(v2), mid(v1)
    wh, fu, rg, wa, sk, dw = fxs(4, "wh")[0][1:], fxs(4, "furnace")[0], fxs(4, "range")[0], fxs(4, "washer")[0], fxs(4, "sinkbase")[0], fxs(4, "dw")[0]
    s3, s4, ks, xb, xm, fd = S3[4], S4[4], mid(sk), wa[1] + 0.42, S1[0] - 0.3, (16.85, MC[3] - 0.4)
    # drains and vents. Bath 2, the washer and FD-B to S1 in the chase (S1 offsets below this floor at 45 degrees: IPC 704.3); bath 1 to S3 behind
    # its toilet; kitchen below the floor to S4. Each bath is a wet-vented group
    p("D", "3", f2, Y(l2[1] + 0.58), X(S1[0]), Y(S1[1])); p("D", "1.5", l2, Y(l2[1] + 0.58)); p("D", "2", (l2[0], l2[1] + 0.58), X(f2[0])); p("D", "2", TD, X(S1[0]), Y(l2[1] + 0.58))
    p("V", "v", (l2[0] - 0.45, B2[3] + 0.08), X(xm - 0.25), Y(VR0[1]), X(VR0[0]))
    p("D", "2", (xb, wa[2] + 0.1), Y(MC[3] + 0.38), X(16.6), Y(fd[1])); p("V", "v", (xb - 0.25, wa[2] - 0.03), Y(8.6), X(16.82), Y(VR0[1]))   # washer: drain to FD-B's line; vent over the chase wall, west of S1 and clear of the feeder rise, into the lavatory vent
    p("D", "2", fd, X(16.6), Y(S1[1] + 0.2), X(S1[0] - 0.25), S1)
    p("D", "3", f1, X(s3[0]), Y(s3[1])); p("D", "2", l1, X(f1[0]), Y(f1[1])); p("D", "2", TD1, X(f1[0] - 0.92), Y(f1[1]), X(s3[0]))     # bath 1: lavatory (wet vent) and tub to the toilet's line
    p("V", "v", (l1[0], s3[1] - 0.14), X(s3[0] + 0.23), s3); p("D", "2", ks, Y(s4[1]), X(s4[0]))
    for q in ((l2[0] - 0.45, B2[3] + 0.08), (xb - 0.25, wa[2] - 0.03), (l1[0], s3[1] - 0.14), (ks[0], s4[1] + 0.1)): s("vup", *q)
    for q in (S1, S2, s3, s4): s("stk", *q)
    s("vr", *VR0); s("trap", ks[0], ks[1], 0.13); s("trap", xb, wa[2] + 0.1, 0.13); s("fr", *FR)
    # water heater WH-B: pan, leak sensor, heater SOV, ASV, ET; funnel drain FD-B in the strip west of the chase, vented into the chase (P-001 detail 1)
    kit(p, s, 4, fd, [(wh[0] + 0.7, wh[1] + 0.76), (wh[0] + 0.97, wh[1] + 1.03), (wh[0] + 0.97, fd[1] - 0.12), (fd[0] - 0.16, fd[1] - 0.12)],
        [(wh[0] + 0.88, wh[1] + 0.25), (MC[2] - 0.06, wh[1] + 0.25), (MC[2] - 0.06, fd[1] - 0.37), (fd[0], fd[1] - 0.37), (fd[0], fd[1] - 0.17)],
        [(mid(fu)[0] - 0.35, fu[4]), (mid(fu)[0] - 0.35, MC[3] - 0.37), (fd[0] - 0.18, MC[3] - 0.37)],
        (wh[0] + 0.62, wh[1] - 0.68), (wh[0] - 0.69, wh[1] - 0.69), [(fd[0] + 0.15, fd[1] + 0.08), (17.37, fd[1] + 0.08)],      # FD-B vent ties into the washer vent
        ((fu[3] + 0.61, MC[3] - 0.97, "h"), (fu[3] + 0.81, MC[3] - 1.37), None))
    # water, in the ceiling: the service arrives in the hall ceiling at the closet front; flat shutoff, then every branch; hot beside the cold, clear of F-B
    xg = fu[3] + 0.13; IN = (xg, MC[3] + 0.48); xt, xht, yc5, yh5, ytc, yth = mid(fu)[0] + 0.3, xg + 0.25, B2[3] + 0.21, B2[3] + 0.41, PS[1] + 1.94, PS[1] + 2.19
    ysov, ytee = MC[3] + 0.1, MC[3] - 0.12
    p("C", "3/4", IN, Y(yc5), X(l2[0] - 0.25)); p("C", "1/2", (xg, yc5), X(TV[0] - 0.12)); p("C", "3/4", (xg, MC[3] - 0.97), X(fu[3] + 0.81), Y(wh[1] + 0.77))   # heater branch: its SOV + ASV
    p("H", "3/4", (wh[0] - 0.65, wh[1] + 0.65), X(xht), Y(yh5), X(l2[0] + 0.15)); p("H", "1/2", (xht, yh5), X(TV[0] + 0.12))
    p("C", "3/4", (xg, ytee), X(xt), Y(ytc), X(KT[0] + 6.44), Y(ks[1] + 0.62), X(ks[0] - 0.15)); p("H", "3/4", (xht, wh[1] + 0.65), Y(yth), X(KT[0] + 6.19), Y(ks[1] + 0.87), X(ks[0] + 0.15))
    p("C", "1/2", (xt, ytc), X(v1[3] + 0.35), Y(B1[3] + 0.17), X(TV1[0] + 0.12)); p("H", "1/2", (xht, yth), X(v1[3] + 0.6), Y(B1[3] + 0.42), X(TV1[0] - 0.12))
    p("C", "1/2", (v1[3] + 0.35, ytc), Y(B1[1] - 0.2), X(w1[1] + 0.8)); p("C", "1/2", (xb + 0.35, ytc), Y(wa[2] + 0.15)); p("H", "1/2", (xb + 0.6, yth), Y(wa[2] + 0.15))
    s("in", IN[0], IN[1], "C"); s("valve", IN[0], ysov, "C", "v")
    for q in ((l2[0] - 0.25, yc5, "C"), (l2[0] + 0.15, yh5, "H"), (f2[0] + 0.5, yc5, "C"), (xb + 0.35, wa[2] + 0.15, "C"), (xb + 0.6, wa[2] + 0.15, "H"), (ks[0] - 0.15, ks[1] + 0.62, "C"), (ks[0] + 0.15, ks[1] + 0.87, "H"),
              (w1[1] + 0.8, B1[1] - 0.2, "C"), (v1[3] + 0.35, l1[1] + 0.15, "C"), (v1[3] + 0.6, l1[1] - 0.15, "H"), (TV1[0] + 0.12, B1[3] + 0.17, "C"), (TV1[0] - 0.12, B1[3] + 0.42, "H")):
        s("dot", *q)
    s("tv", TV[0], TV[1] + 0.12)
    # gas: arrives in the hall ceiling beside the water, across the closet ceiling to the furnace only (the water heater and range are electric)
    gz = gas(4); G0, yg = (wh[0] - 0.23, MC[3] + 0.43), MC[3] - 0.57
    p("G", gz[0][2], G0, Y(yg)); p("G", gz[1][2], (G0[0], yg), X(mid(fu)[0] + 0.25), Y(fu[4])); s("in", G0[0], G0[1], "G")
    s("gv", mid(fu)[0] + 0.62, yg, "h")
    T(rg[1] - 0.15, mid(rg)[1], "electric range:\nno gas", "E", "m", "right")
    # tags on the plan
    T((f2[0] + xm) / 2 + 0.1, B2[3] - 0.37, "3\"", "D", "m", "center", "top"); s("lead", 13.0, l2[1] + 0.58, 12.6, 3.2, "2\" wet vent", "D", "m", "center")
    s("lead", TD[0], TD[1], B2[2] + 0.75, TD[1] - 1.2, "tub trap 1-1/2\", 2\" arm through\nthe wet wall to S1", "D", "m", "left")
    s("lead", l2[0] - 0.45, B2[3] + 0.08, B2[0] - 0.85, B2[1] + 2.4, "lavatory vent up in the wet wall,\nacross the closet ceiling to VR", "V", "m", "right")
    s("lead", VR0[0], VR0[1], B2[2] + 0.75, VR0[1] + 0.5, "VR 2\" vent riser in the chase: the lower\nflat's bath vents, this bath and washer", "V", "m", "left")
    s("lead", S1[0], S1[1], B2[2] + 0.75, S1[1] + 0.95, "S1 3\" (stack S) in the chase: bath 2, washer\nand FD-B join here; below this floor S1\noffsets 1.1 ft at 45 degrees (IPC 704.3)", "D", "m", "left")
    s("lead", s3[0], s3[1], s3[0] - 0.5, s3[1] - 0.7, "S3 3\" stack in this wall;\non up as a 2\" vent", "D", "m", "right");
    T(l1[0] + 0.35, s3[1] - 0.45, "1-1/2\" V to S3", "V", "m", "center", "top")
    s("lead", s4[0], s4[1], s4[0] + 0.4, s4[1] + 1.3, "S4 2\" stack in this wall;\non up as a vent", "D", "m", "left")
    s("lead", S2[0], S2[1], S2[0] + 1.6, S2[1] - 1.1, "S2 3\" passes down in the old boxed-out\nsection (note 21, A-102): open it and\nconfirm before setting out (P-001)", "D", "m", "left")
    T(xt + 0.15, HL[1] + 2.15, "3/4\"\nH+C", "C", "m", "left"); T(xt + 1.35, yth + 0.12, "1/2\" H+C to bath 1", "C", "m", "center", "bottom")
    T(KT[0] + 0.9, ytc - 0.12, "3/4\" H+C to the kitchen", "C", "m", "left", "top"); s("lead", TV[0], TV[1] + 0.12, B2[2] + 0.75, TV[1] - 0.25, "tub valve: 1/2\" H+C along the wet wall; no\naccess panel (A-102 note 2): serviced\nthrough its trim", "K", "m", "left")
    s("lead", xb, wa[2] + 0.1, KT[0] + 2.2, wa[2] - 0.75, "washer box: 1/2\" H+C, HA;\n2\" standpipe to FD-B's line, vent to VR", "C", "m", "left")
    T(dw[3] + 0.05, dw[2] - 0.45, KSTAG % ("below the floor to S4\n(trap arm 7.7 ft, 8 ft max.)", "the stack vent above, or an AAV"), "D", "m", "right", "top")
    T(TV1[0] + 0.6, B1[3] + 0.55, "AP", "K", "m", "left", "bottom"); s("lead", 14.6, MC[3] - 0.25, 4.4, 11.0, MCTAG % ("WH-B, F-B, FD-B in closet 208", gz[0][2]), "K", "m", "center")
    s("lead", MC[0] + 0.48, MC[3] - 0.5, 11.35, 8.95, "", "K", "m", "center")
    T(G0[0] + 0.15, G0[1] + 0.05, gz[1][2] + "\" G", "G", "m", "left", "bottom")
    # enlarged plan only
    T(16.4, fd[1] + 0.21, "FD-B", "D", "i", "right"); T(wh[0] + 0.78, wh[1] - 0.88, "DV", "P", "i", "left", "top")
    T(MC[0] + 0.42, fu[4] + 0.24, "CD", "P", "i", "right")
    s("lead", IN[0] - 0.1, ysov, 13.2, MC[3] - 0.12, "flat SOV", "C", "i", "right")
    return P, S


def plan5():
    P, S, p, s, T, tubs = base(5); B1, HL, MC, C9, KT, LR, PN = (rm(5, n) for n in ("305", "306", "307", "309", "302", "301", "313"))
    (TV1, TD1, t1), = tubs; TV1 = (TV1[0], 25.2)          # valve 8 in. toward the apron: inside the pantry AP (y 24.55 to 25.45); glued waste and overflow
    w1, v1 = fxs(5, "wc")[0], fxs(5, "van")[0]; f1, l1 = flange(w1), mid(v1)
    wh, fu, wa, sk, dw = fxs(5, "wh")[0][1:], fxs(5, "furnace")[0], fxs(5, "washer")[0], fxs(5, "sinkbase")[0], fxs(5, "dw")[0]
    tw, xm, ks, s3, s4, fd = (KT[2] + B1[0]) / 2, B1[0] + 0.25, mid(sk), S3[5], S4[5], (wh[0] + 0.65, MC[3] - 1.7)     # tw: the 11 in. wall between bath 1 and pantry / laundry
    wb = (tw, mid(wa)[1])
    # drains, in the floor framing over the middle flat: bath 1 (a wet-vented group), the washer and the kitchen sink + DW to S2; FD-C to S1, jogging
    # clear of the feeder rise where it enters the chase
    p("D", "3", f1, Y(f1[1] + 0.65), X(xm), Y(S2[1]), X(S2[0])); p("D", "1.5", l1, X(xm)); p("D", "2", (xm, l1[1]), Y(f1[1] + 0.65)); p("D", "2", TD1, X(xm))
    p("D", "2", wb, Y(S2[1] - 0.25), X(S2[0] + 0.1), S2); p("D", "2", ks, Y(S2[1]), X(S2[0]))
    p("D", "2", fd, Y(fd[1] + 0.25), X(fu[3] + 0.1), Y(8.75), X(17.42), Y(S1[1]), X(S1[0]))
    p("V", "v", (S3[4][0], S3[4][1] + 0.3), Y(B1[1] + 0.8), X(tw))
    for q in ((tw, l1[1]), (tw, wb[1] + 0.4), (S2[0] - 0.3, S2[1] + 0.45)): s("vup", *q)
    for q in (ks, wb): s("trap", q[0], q[1], 0.13)
    for q in (S1, S2): s("stk", *q)
    for q in (VR0, (tw, B1[1] + 0.8), s4): s("vr", *q)
    s("up", RH[0], RH[1], "H"); s("up", RC[0], RC[1], "C"); s("fr", *FR)
    # water heater WH-C (leak shutoff built in: no LS, no ASV): 26 in. pan, heater SOV; funnel drain FD-C beside it, vented up the closet's wall to the bedroom (P-001 detail 1);
    # the pumped CD drops tight to that wall
    kit(p, s, 5, fd, [(wh[0] + 0.36, wh[1] + 0.98), (fd[0] - 0.13, fd[1] - 0.12)], [(wh[0] + 0.65, wh[1] + 0.65), (fd[0], fd[1] - 0.17)],
        [(mid(fu)[0], fu[2]), (mid(fu)[0], MC[1] + 0.12), (MC[2] - 0.1, MC[1] + 0.12), (MC[2] - 0.1, fd[1] - 0.1), (fd[0] + 0.15, fd[1] - 0.1)],
        (wh[0] - 0.46, wh[1] + 0.8), None, [(fd[0] + 0.12, fd[1] + 0.12), (MC[2] + 0.17, fd[1] + 0.12)],
        ((wh[0] + 0.45, MC[3] - 1.35, "h"), None, None))
    # water, in the ceiling: the service at the closet front, flat shutoff, heater; hot + cold up the chase to the attic; trunks through the hall
    IN = (wh[0] + 0.75, MC[3] - 0.22); yc, yh, xa, xah, yt, yth, xb, xbh, xk, xkh = MC[3] - 1.15, MC[3] - 0.92, MC[0] + 0.22, MC[0] + 0.42, HL[1] + 0.55, HL[1] + 0.8, B1[0] + 2.2, B1[0] + 2.45, KT[0] + 7.0, KT[0] + 6.75
    p("C", "3/4", IN, Y(fd[1] + 0.35), X(wh[0] + 0.1), Y(wh[1] + 0.8)); p("C", "3/4", (IN[0], yc), X(xa), Y(6.4), X(RC[0]), Y(RC[1])); p("H", "3/4", (wh[0] - 0.3, wh[1] + 0.75), Y(yh), X(xah), Y(6.85), X(RH[0]), Y(RH[1]))   # clear of S1
    p("C", "3/4", (fu[1] + 0.6, yc), Y(yt), X(xk), Y(ks[1] - 0.6)); p("H", "3/4", (fu[1] + 0.85, yh), Y(yth), X(xkh), Y(ks[1] - 0.35))
    p("C", "1/2", (xb, yt), Y(TV1[1] - 0.55), X(TV1[0] + 0.3), Y(TV1[1] - 0.12)); p("H", "1/2", (xbh, yth), Y(TV1[1] - 0.3), X(TV1[0] + 0.5), Y(TV1[1] + 0.12))
    p("C", "1/2", (xb, wb[1] + 0.12), X(tw + 0.12)); p("H", "1/2", (xbh, wb[1] - 0.12), X(tw + 0.12)); p("C", "1/2", (xb, f1[1] - 0.2), X(f1[0] + 0.5))
    s("in", IN[0], IN[1], "C"); s("valve", IN[0], IN[1] - 0.32, "C", "v")
    for q in ((xb, l1[1] + 0.15, "C"), (xbh, l1[1] - 0.15, "H"), (tw + 0.12, wb[1] + 0.12, "C"), (tw + 0.12, wb[1] - 0.12, "H"), (f1[0] + 0.5, f1[1] - 0.2, "C"),
              (xk, ks[1] - 0.6, "C"), (xkh, ks[1] - 0.35, "H")):
        s("dot", *q)
    s("tv", TV1[0] + 0.12, TV1[1])
    # gas: the furnace only; the water heater and range are electric (E sheets)
    gz = gas(5); G0 = (fu[3] + 0.26, MC[3] - 0.2)
    p("G", gz[1][2], G0, X(mid(fu)[0] + 0.3), Y(fu[4])); s("in", G0[0], G0[1], "G"); s("gv", mid(fu)[0] + 0.3, MC[3] - 0.65, "v")
    rg = fxs(5, "range")[0]; T(rg[3] + 0.25, mid(rg)[1], "electric range:\nno gas", "E", "m", "left")
    # tags on the plan
    T((xm + f1[0]) / 2 + 0.8, f1[1] + 0.15, "3\"", "D", "m", "center", "bottom"); T(xm + 0.15, v1[4] + 0.45, "2\" wet vent", "D", "m", "left")
    s("lead", S2[0], S2[1], 6.0, 28.25, "S2 3\" in the old closed-in\nbox (A-103 note 10): bath 1,\nwasher, sink + DW; on up as\na 3\" vent. Open the box and\nconfirm before setting out", "D", "m", "right")
    s("lead", tw, B1[1] + 0.8, S3[5][0] + 0.42, HL[1] + 2.75, "S3 2\" vent from below: offset\nin this floor (the kitchen\nwall is gone), up this wall,\njoins the S2 vent in the attic\nfloor, above every fixture", "V", "m", "left")
    s("lead", S1[0], S1[1], C9[0] - 0.5, S1[1] - 1.4, "S1 3\" (stack S), VR 2\" and the attic\nH+C risers in the chase; FD-C on S1", "D", "m", "right")
    s("lead", s4[0], s4[1], s4[0] + 1.1, s4[1] - 2.5, "S4 2\" vent up in\nthe stair wall", "V", "m", "center")
    s("lead", TV1[0] + 0.12, TV1[1], 11.0, 28.0, "tub valve offset 8 in. toward the apron,\ninside the pantry AP; glued waste and\noverflow, no slip joints (IPC 405.8)", "K", "m", "left")
    T(xb - 0.15, B1[1] + 1.2, "1/2\" H+C", "C", "m", "right"); T((xk + fu[1]) / 2 + 2.6, yth + 0.12, "3/4\" H+C in the ceiling", "C", "m", "center", "bottom")
    T(xk + 0.15, wa[2] - 1.0, "3/4\"\nH+C", "C", "m", "left"); s("lead", xa, 7.75, xa - 0.85, 7.85, "3/4\" H+C up\nto the attic", "C", "m", "right")
    s("lead", wb[0], wb[1], xkh - 0.25, wa[2] + 0.3, "washer box in the 11 in.\nwall: 1/2\" H+C, HA;\n2\" standpipe to S2", "C", "m", "right")
    T(KT[0] + 2.35, sk[2] - 0.2, "1/2\" H+C up through the cabinet\nfloor. Sink: 1-1/2\" trap, 2\" drain\nbelow the floor to S2; vent to the\nstack vent, or an AAV. DW: hot off\nthe sink stop; drain to the sink\ntailpiece with a high loop.", "D", "m", "left", "top")
    s("lead", wh[0] - 0.4, wh[1] + 0.55, MC[2] + 1.9, MC[1] - 1.3, MCTAG % ("WH-C, F-C, FD-C in closet 307", gz[0][2]), "K", "m", "left")
    T(G0[0] + 0.25, G0[1] - 0.05, gz[0][2] + "\" G", "G", "m", "left", "top")
    # enlarged plan only
    T(20.0, fd[1] + 0.35, "FD-C", "D", "i", "left"); T(wh[0] - 0.5, wh[1] + 0.98, "DV", "P", "i", "right", "bottom")
    T(mid(fu)[0] - 0.12, fu[2] - 0.05, "CD (pump)", "P", "i", "right", "top")
    T(IN[0] + 0.12, IN[1] - 0.32, "flat SOV", "C", "i", "left")
    return P, S


def plan6():
    P, S, p, s, T, tubs = base(6); BA, BB = rm(6, "403"), rm(6, "404"); kw = 6.57 - 0.17     # kw: the knee walls behind the toilets
    (TVA, TDA, tA), (TVB, TDB, tB) = tubs; (wA, wB), (vA, vB) = fxs(6, "wc"), fxs(6, "van"); fA, fB, lA, lB = flange(wA), flange(wB), mid(vA), mid(vB)
    cw, yd = (BA[2] + BB[0]) / 2, S1[1]                                                     # cw: the 7 in. wall between the baths
    # drains, in the attic floor framing: both baths to S1 in the chase. The lavatories are back to back on the common wall
    p("D", "3", fA, Y(yd), X(S1[0])); p("D", "2", TDA, Y(yd), X(fA[0])); p("D", "3", fB, Y(yd), X(S1[0])); p("D", "2", TDB, Y(yd), X(fB[0]))
    p("D", "1.5", lA, X(cw)); p("D", "1.5", lB, X(cw)); p("D", "2", (cw, lA[1]), Y(BB[1] + 0.25), X(S1[0] - 0.1), Y(S1[1] + 0.27), S1)
    p("V", "v", (S3[5][0] + 1.35, BA[3] + 4.6), Y(S2[1] - 0.4), X(S2[0]), Y(S2[1]))
    for q in ((cw, lA[1] + 0.35), (TVA[0] - 0.25, TVA[1] - 0.4), (TVB[0] + 0.25, TVB[1] - 0.4), (fA[0] + 0.45, kw), (fB[0] - 0.45, kw)): s("vup", *q)
    for q in (VR0, S4[6], S2, (S3[5][0] + 1.35, BA[3] + 4.6)): s("vr", *q)
    s("stk", *S1); s("up", RH[0], RH[1], "H"); s("up", RC[0], RC[1], "C")
    # water: hot and cold up the chase from closet 307, along the common wall; toilets on floor supplies (no water in the eave walls)
    ycw, yhw, xc, xh = BA[1] + 0.95, BA[1] + 1.2, cw - 0.12, cw + 0.12
    p("C", "3/4", RC, Y(7.25), X(16.75), Y(8.6), X(xc), Y(tA[2] - 0.07), X(TVA[0] + 0.3), Y(TVA[1] - 0.15)); p("C", "1/2", (xc, ycw - 0.2), X(fA[0] + 0.5), Y(fA[1] - 0.3))   # up the chase strip, across the hot below S1, then off the lavatory drain
    p("C", "1/2", (xc, ycw), X(fB[0] + 0.5), Y(fB[1] - 0.3)); p("C", "1/2", (xc, tA[2] - 0.07), X(TVB[0] - 0.3), Y(TVB[1] - 0.15))
    p("H", "3/4", RH, Y(yhw), X(xh), Y(tA[2] + 0.13), X(TVB[0] - 0.5), Y(TVB[1] + 0.15)); p("H", "1/2", (xh, tA[2] + 0.13), X(TVA[0] + 0.5), Y(TVA[1] + 0.15))
    for q in ((fA[0] + 0.5, fA[1] - 0.3, "C"), (fB[0] + 0.5, fB[1] - 0.3, "C"), (xc, lA[1] - 0.15, "C"), (xh, lA[1] + 0.15, "H")): s("dot", *q)
    s("tv", TVA[0] + 0.12, TVA[1]); s("tv", TVB[0] - 0.12, TVB[1])
    # tags
    T((fA[0] + S1[0]) / 2 - 0.5, yd + 0.12, "3\"", "D", "m", "center", "bottom"); T((fB[0] + S1[0]) / 2 + 0.5, yd + 0.12, "3\"", "D", "m", "center", "bottom")
    T(TDA[0] + 0.1, 8.3, "2\"", "D", "m", "left"); T(TDB[0] - 0.1, 8.3, "2\"", "D", "m", "right")
    s("lead", cw, lA[1] - 0.8, BB[2] + 1.3, 10.6, "lavatories back to back on the common wall:\n1-1/2\" each, 2\" down the wall to S1;\none common vent up the wall", "D", "m", "left")
    s("lead", S1[0], S1[1], BB[2] + 0.55, S1[1] - 1.9, "S1 3\" (stack S): both baths; on\nup as a 3\" vent through the roof\nat the old chimney opening. VR\njoins it 6 in. min. above the flood\nrims. Firestop at the floor", "D", "m", "left")
    s("lead", fA[0] + 0.45, kw, BA[0] - 2.4, kw - 1.2, "vents: toilets in the knee walls, tubs in\ntheir valve walls; joined in the attic ceiling\nto S1 above the flood rims", "V", "m", "center")
    s("lead", S3[5][0] + 1.35, BA[3] + 4.6, BA[0] - 2.2, BA[3] + 2.6, "S3 2\" vent from P-103 (up the bath 1 wall):\nin this floor framing to the S2 vent", "V", "m", "center")
    s("lead", S2[0], S2[1], S2[0] + 2.6, S2[1] - 1.2, "S2 3\" vent: up in the eave\nspace, through the roof", "V", "m", "left")
    s("lead", S4[6][0], S4[6][1], S4[6][0] + 2.2, S4[6][1] - 1.9, "S4 2\" vent: offset in the floor from\nbelow, up in this wall, through the roof", "V", "m", "left")
    s("lead", xc, BA[1] + 2.55, BA[0] - 0.5, BA[1] + 1.7, "3/4\" H+C risers from closet 307,\nup the chase; along the common wall", "C", "m", "right")
    T(fA[0] + 0.9, 7.05, "floor\nsupply", "C", "m", "left"); T(fB[0] + 0.65, 7.75, "floor supply", "C", "m", "left")
    return P, S


def sym(ax, r, k=1.0, ins=False):
    """One symbol or tag. k scales the symbol (1 on plans in feet, 0.25 to 0.3 on the sheet in inches)."""
    kind, x, y = r[0], r[1], r[2]; z = 26
    circ = lambda rad, **kw: ax.add_patch(plt.Circle((x, y), rad * k, zorder=kw.pop("zorder", z), **kw))
    if kind == "stk": circ(0.27, fc="white", ec=DRC, lw=1.6); circ(0.1, fc=DRC, ec=DRC, lw=0.3, zorder=z + 1)
    elif kind == "vr": circ(0.17, fc="white", ec=VTC, lw=1.1)
    elif kind == "trap": circ(r[3], fc="white", ec=DRC, lw=0.9)
    elif kind == "vup": circ(0.11, fc=VTC, ec="white", lw=0.4)
    elif kind == "dot": circ(0.085, fc=COL[r[3]], ec="white", lw=0.3)
    elif kind == "up": circ(0.15, fc="white", ec=COL[r[3]], lw=1.0); circ(0.05, fc=COL[r[3]], ec=COL[r[3]], lw=0.2, zorder=z + 1)
    elif kind == "in": circ(0.17, fc=COL[r[3]], ec="white", lw=0.5); circ(0.06, fc="white", ec="white", lw=0.2, zorder=z + 1)
    elif kind == "et": circ(0.17, fc="white", ec=CWC, lw=0.9)
    elif kind == "tv": circ(0.14, fc="white", ec=HWC, lw=0.9); ax.plot([x - 0.14 * k, x + 0.14 * k], [y, y], color=CWC, lw=0.7, zorder=z + 1)
    elif kind == "pan": circ(r[3], fill=False, ec=COL["P"], lw=0.7, ls=(0, (2.5, 1.5)), zorder=20)
    elif kind == "fd": circ(0.17, fc="white", ec=DRC, lw=1.1); circ(0.08, fc="white", ec=COL["P"], lw=0.8, zorder=z + 1)
    elif kind == "ls": ax.add_patch(MPoly([(x, y + 0.1 * k), (x - 0.09 * k, y - 0.06 * k), (x + 0.09 * k, y - 0.06 * k)], closed=True, fc=COL["P"], ec="white", lw=0.3, zorder=z))
    elif kind == "dv": ax.add_patch(MPoly([(x - 0.09 * k, y - 0.06 * k), (x - 0.09 * k, y + 0.06 * k), (x + 0.09 * k, y - 0.06 * k), (x + 0.09 * k, y + 0.06 * k)], closed=True, fc="white", ec=COL["P"], lw=0.7, zorder=z))
    elif kind == "asv":
        a, w = 0.17 * k, 0.1 * k
        ax.add_patch(MPoly([(x - a, y - w), (x - a, y + w), (x + a, y - w), (x + a, y + w)], closed=True, fc="white", ec=CWC, lw=0.8, zorder=z))
        ax.add_patch(Rectangle((x - 0.06 * k, y + w), 0.12 * k, 0.1 * k, fc=CWC, ec=CWC, lw=0.3, zorder=z))
    elif kind == "co": circ(0.15, fc=DRC, ec="white", lw=0.4); ax.plot([x - 0.08 * k, x + 0.08 * k], [y, y], color="white", lw=0.6, zorder=z + 1)
    elif kind in ("valve", "gv"):
        c = GSC if kind == "gv" else COL[r[3]]; h = (r[3] if kind == "gv" else r[4] if len(r) > 4 else "h") == "h"; a, w = 0.17 * k, 0.1 * k
        ax.add_patch(MPoly([(x + (u if h else v), y + (v if h else u)) for u, v in [(-a, -w), (-a, w), (a, -w), (a, w)]], closed=True, fc="white", ec=c, lw=0.8, zorder=z))
        if kind == "gv": ax.plot([x, x + (0 if h else 0.24 * k)], [y, y - (0.24 * k if h else 0)], color=c, lw=1.4, zorder=z - 1, solid_capstyle="butt")
    elif kind == "fr": circ(0.1, fc="#d9dde2", ec=GREY, lw=0.7, zorder=13); ax.plot([x - 0.07 * k, x + 0.07 * k], [y - 0.07 * k, y + 0.07 * k], color=GREY, lw=0.6, zorder=13.1)
    elif kind == "box": ax.add_patch(Rectangle((x, y), r[3] - x, r[4] - y, fill=False, ec=DRC, lw=0.7, ls=(0, (3, 2)), zorder=z - 1))
    elif kind == "ap":
        w, h = (0.9, 0.16) if r[3] == "h" else (0.16, 0.9)
        ax.add_patch(Rectangle((x - w * k / 2, y - h * k / 2), w * k, h * k, fc="#ffd54f", ec=INK, lw=0.6, zorder=z))
    elif kind == "arrow":
        ax.annotate("", xy=(r[3], r[4]), xytext=(x, y), arrowprops=dict(arrowstyle="-|>", color=COL[r[5]], lw=1.6, mutation_scale=7), zorder=z)
    elif kind == "tag" and r[5] in ("", "i" if ins else "m"):
        ax.text(x, y, r[3], fontsize=4.6 if ins else 3.7, color=COL[r[4]], ha=r[6], va=r[7], zorder=32, linespacing=1.12, clip_on=ins, bbox=dict(fc="white", ec="none", pad=0.25, alpha=0.88))
    elif kind == "lead" and r[7] in ("", "i" if ins else "m"):
        ax.annotate(r[5], xy=(x, y), xytext=(r[3], r[4]), fontsize=4.6 if ins else 3.7, color=COL[r[6]], ha=r[8], va="center", zorder=32, linespacing=1.12, annotation_clip=False,
                    bbox=dict(fc="white", ec="none", pad=0.25, alpha=0.9), arrowprops=dict(arrowstyle="-", color=COL[r[6]], lw=0.45, shrinkA=1, shrinkB=0))


def pipes(ax, P, ins=False):
    for i, (sy, z, pts) in enumerate(P):
        lw = LWD[z] * (1.25 if ins else 1.0); ds = DASH.get(sy)
        ax.plot([q[0] for q in pts], [q[1] for q in pts], color=COL[sy], lw=lw, ls=(0, tuple(v / lw for v in ds)) if ds else "-", zorder=14 + "DPVGCH".index(sy) + i * 1e-3,
                solid_capstyle="round", solid_joinstyle="round", dash_capstyle="butt")


LEG = [("D", "3", "Drain / waste, PVC. Size in inches;\nslope 1/4 in. per ft"), ("V", "v", "Vent: in wall or ceiling, 42 in. min\nabove the floor before it turns"),
       ("C", "3/4", "Cold water, PEX (thick 3/4, thin 1/2 in.)"), ("H", "3/4", "Hot water, PEX (thick 3/4, thin 1/2 in.)"), ("G", "3/4", "Gas, black steel or CSST. Size shown"),
       ("P", "pd", "Pan drain PD, T&P relief, condensate\nCD: each ends over the funnel drain FD")]
LSYM = [(("stk", 0, 0), "S1 to S4  drain stack (S1 = stack S)"), (("vr", 0, 0), "VR vent riser, or a stack going on\nup as a vent"), (("trap", 0, 0, 0.18), "Fixture drain: toilet flange 12 in. off\nthe wall; trap of tub, sink, standpipe"),
        (("vup", 0, 0), "Vent goes up in this wall"), (("dot", 0, 0, "C"), "Fixture stop / connection"), (("valve", 0, 0, "C"), "Shutoff valve (SOV)"), (("gv", 0, 0, "h"), "GV+DL  gas cock and drip leg"),
        (("tv", 0, 0), "Tub valve, pressure-balance"), (("ap", 0, 0, "h"), "AP  access panel 12 x 12 in. behind"), (("co", 0, 0), "CO  cleanout"), (("up", 0, 0, "C"), "Riser: goes on up or down"),
        (("in", 0, 0, "C"), "Supply arrives (route to be found)"), (("fd", 0, 0), "FD funnel drain: 2 in., trapped and\nvented, rim 2 in. above the floor (detail 1)"),
        (("ls", 0, 0), "LS leak sensor in the heater pan"), (("asv", 0, 0), "ASV auto shutoff on the heater's cold,\nclosed by LS"),
        (("et", 0, 0), "ET expansion tank, on the cold"), (("dv", 0, 0), "DV heater drain valve: yearly flush"), (("fr", 0, 0), "Feeder rise, E sheets (for reference)")]


def legend(bg, P, S, y=9.9):
    """Legend of the pipe kinds and symbols this sheet draws (nothing it does not)."""
    kinds, types = {r[0] for r in S}, {q[0] for q in P}
    bg.text(10.6, y, "LEGEND", fontsize=7, fontweight="bold", color=INK, va="center"); y -= 0.22
    for sy, z, t in LEG:
        if sy not in types: continue
        pipes(bg, [(sy, z, [(10.6, y), (10.98, y)])])
        for i, ln in enumerate(t.split("\n")): bg.text(11.08, y - i * 0.115, ln, fontsize=5.2, color=INK, va="center")
        y -= 0.16 + 0.115 * t.count("\n")
    for r, t in LSYM:
        if r[0] not in kinds and not (r[0] == "gv" and "gv" in kinds): continue
        sym(bg, (r[0], 10.79, y) + r[3:], 0.25)
        for i, ln in enumerate(t.split("\n")): bg.text(11.08, y - i * 0.115, ln, fontsize=5.2, color=INK, va="center")
        y -= 0.16 + 0.115 * t.count("\n")
    for ln in (("HA hammer arrestor · DW dishwasher · CW cold water", "T&P relief valve · AAV air admittance valve") if "pan" in kinds else ("HA hammer arrestor · AAV air admittance valve",)) + \
              ("All piping, fixtures and heaters are new. Pipes are drawn", "beside walls so they read; run them in the wall or joists."):
        bg.text(10.6, y, ln, fontsize=5.0, color=INK, va="center"); y -= 0.125
    return y


PLAN = {3: plan3, 4: plan4, 5: plan5, 6: plan6}
ICAP = {k: f"PD, T&P, CD and the DV hose end over FD-{k} (trapped,\nvented, rim 2 in. up). WH-{k}, electric, on a 6 in. stand; its\n"
           + ("SOV, ASV and ET on the cold: P-001 detail 1." if k != "C" else "SOV and ET on the cold, leak shutoff built in: detail 1.") for k in "ABC"}
LABMOVE = {3: {"107": (22.9, 12.2)}, 4: {"208": (11.35, 8.95), "202": (24.4, 15.5)}, 5: {"307": (19.15, 12.65, "Mech.\n307")},
           6: {"403": (13.3, 9.25, "Bath A\n403"), "404": (19.9, 9.25, "Bath B\n404")}}                     # room names moved off the heater piping on the P sheets
MECH = {3: "105", 4: "208", 5: "307"}; MECHW = {3: (19.0, 4.75, 10.55), 4: (15.0, 5.7, 10.55), 5: (18.0, 8.3, 13.55)}   # heater room; enlarged plan: centre x, y range (5.4 ft wide)
TITLE = {3: "Lower flat: plumbing and gas", 4: "Middle flat: plumbing and gas", 5: "Upper flat main floor: plumbing and gas", 6: "Attic: plumbing"}
COMMON = ("All levels", ["Design intent, to be confirmed by the", "licensed plumber and gas fitter. Joists:", "direction unknown. A 3 in. drain runs with", "them or in a furred ceiling; never notch.", "Pipes share joist bays with the M ducts:", "the trades set them out together.", "Schedules, risers, gas table: P-001."])
KITCH = ("Sinks and heater", ["Each sink: P-trap, and a vent or an air", "admittance valve (AAV). Dishwasher: drain", "to the sink tailpiece with a high loop.", "Heater: electric tank (no gas, no vent) in", "a pan, leak shutoff; P-001 detail 1."])
NOTES = {
    3: [("This level", ["Everything is new. A 4 in. building drain", "under the hall: bath 1 and the washer at", "its head, then S1 (stack S), then FD-A",
                        "30 in. min. past S1's base (IPC 704.3).", "Bath 2 drains on its own to the building", "drain; its vents cross the 105 ceiling to VR.",
                        "Kitchen sink and DW: below the floor to S4.", "S2 offsets in this ceiling (two 45s) into", "the pier box-out (A-101 note 18); S3 drops", "straight. Cleanout at each stack.",
                        "Building drain probably in the crawl space", "(door stuck): route to the sewer unknown.", "If this floor is a slab, saw-cut and trench.",
                        "WH-A: 50 gal electric on a stand, in a pan", "with leak shutoff; FD-A by the hall wall", "takes PD, T&P, CD (gravity), flush hose.", "Gas: furnace only. Range: electric."]), KITCH, COMMON],
    4: [("This level", ["Everything is new.", "Bath 2 (206): a wet-vented group to S1 in", "the chase, through the 2x6 wet wall. Tub",
                        "valve in that wall, no access panel: glued", "waste and overflow (A-102 note 2).", "Washer and FD-B: 2 in. to S1. S1 offsets",
                        "below this floor at 45 degrees (IPC 704.3).", "Bath 1 (205): a wet-vented group to S3.", "Kitchen sink and DW: 2 in. below the floor",
                        "to S4. S2: old boxed-out section (note 21).", "WH-B, 50 gal electric, on a stand, in a pan",
                        "with leak shutoff; FD-B west of the chase", "(trapped, vented) takes PD, T&P, CD (pump)", "and the flush hose. Closet 208: louvered",
                        "doors (a receptor needs a ventilated space,", "IPC 802.4). Gas to the furnace only."]), KITCH, COMMON],
    5: [("This level", ["Everything is new. Bath 1 (305): wet-vented", "group to S2 in the old closed-in box (A-103", "note 10); tub valve 8 in. toward the apron,",
                        "inside the pantry AP. Washer, kitchen sink", "+ DW: 2 in. to S2 in the floor. Bath 1 and", "washer vents go up the 11 in. wall. S1, VR",
                        "and the attic risers pass through the chase;", "S3's vent offsets in this floor (the kitchen", "wall is gone). Firestop at floor and ceiling.",
                        "One heater serves this floor and the attic:", "WH-C, 55 gal electric, own leak shutoff; its",
                        "26 in. pan clears the walls by 2 in. and the", "furnace by 3 in. Working space 30 in.: x 17.0", "to 19.45, past FD-C, out the doors. Closet 307:",
                        "louvered doors (IPC 802.4); open both to move", "the tank. Gas: 3/4 in., to the furnace only."]), KITCH, COMMON],
    6: [("This level", ["Two new baths. No gas in the attic.", "Baths A and B: each fixture vented, both", "to S1 in the chase; the lavatories back to",
                        "back on the common wall, one vent.", "Vents through the roof: S1 (3 in.) at the", "old chimney opening, with VR joined in;",
                        "S2 in the eave over bath 1, with the S3", "vent joined in the floor; S4 in the", "bedroom 2 wall.",
                        "Toilets on the knee walls: floor supplies, no", "water there; their vents go up those walls.", "Hot and cold come up the chase from",
                        "closet 307 and run along the common wall.", "Insulate them where the floor is over", "the eaves.",
                        "Tub valves in the 2x6 walls, access", "panel on the bedroom side of each.", "The toilets meet back to back on S1: a",
                        "double fixture fitting, not a double", "sanitary tee (IPC 706.3)."]), COMMON],
}


def relabel(ax, fl):
    for t in ax.texts:
        no = t.get_text().split("\n")[-1].strip()
        if no in LABMOVE.get(fl, {}):
            v = LABMOVE[fl][no]; t.set_position(v[:2])
            if len(v) > 2: t.set_text(v[2])


def level(pdf, number, fl):
    fig, bg, ax = b.bsheet(number, TITLE[fl], fl, NOTES[fl], None)
    b.draw_base(ax, fl, "trade"); relabel(ax, fl); P, S = PLAN[fl](); pipes(ax, P)
    for r in S: sym(ax, r)
    y = legend(bg, P, S)
    if fl in MECH:                      # enlarged plan of the mechanical closet at 1/2 in. = 1 ft
        cx, y0, y1 = MECHW[fl]; h = (y1 - y0) / 2.0; top = y - 0.25
        bg.text(10.6, top, f"WATER HEATER IN {MECH[fl]}", fontsize=7, fontweight="bold", color=INK, va="center"); bg.text(13.2, top, "1/2 in. = 1 ft", fontsize=5.4, color=GREY, va="center", ha="right")
        ix = b.sx.axes(fig, 10.55, top - 0.15 - h, (cx - 2.7, cx + 2.7), (y0, y1), 2.0); b.draw_base(ix, fl, "trade"); relabel(ix, fl); pipes(ix, P, True)
        for r in S: sym(ix, r, 1.0, True)
        for t in ix.texts:              # keep everything the base plan draws inside the window
            t.set_clip_on(True)
            if getattr(t, "arrow_patch", None): t.set_annotation_clip(True); t.arrow_patch.set_clip_path(ix.patch)
        bg.add_patch(Rectangle((10.55, top - 0.15 - h), 2.7, h, fill=False, ec=INK, lw=0.6))
        bg.text(10.55, top - 0.27 - h, ICAP[{3: "A", 4: "B", 5: "C"}[fl]], fontsize=5.0, color=INK, va="top", linespacing=1.25)
        ax.add_patch(Rectangle((cx - 2.7, y0), 5.4, y1 - y0, fill=False, ec=GREY, lw=0.5, ls=(0, (4, 2)), zorder=11))
    b.save(fig, number, pdf)


# ---------------------------------------------------------------------------------------------- P-001
FLATS = (("Lower", (3,)), ("Middle", (4,)), ("Upper", (5, 6)))


def riser(bg, x0, y0):
    """Drain and vent riser of the four stacks (not to scale). Fixture boxes are in flow order, the last one nearest where it connects.
    The lower flat's bath 1 and washer join the building drain at its head, S1's base next, FD-A 30 in. min. after it (IPC 704.3)."""
    fy = {3: y0 + 0.55, 4: y0 + 1.4, 5: y0 + 2.25, 6: y0 + 3.1}; roof = y0 + 3.95; yb = y0 + 0.12; xs = dict(S1=x0 + 2.05, S2=x0 + 5.6, S3=x0 + 8.3, S4=x0 + 9.0); xv = xs["S1"] + 0.27
    tx = lambda x, y, t, c=DRC, ha="left": bg.text(x, y, t, fontsize=4.5, color=c, ha=ha, va="center", linespacing=1.15)
    for fl, y in list(fy.items()) + [(0, roof)]:
        bg.plot([x0 + 0.58, x0 + 9.15], [y, y], color=GREY, lw=0.9 if not fl else 0.5); bg.text(x0, y - 0.07, b.LV[fl]["name"].split(",")[0].split(" (")[0].upper() if fl else "ROOF", fontsize=5.0, color=GREY, fontweight="bold", va="center")
    for (nm, x), sz, top in zip(xs.items(), "3332", (6, 5, 4, 4)):      # each stack is a drain up to its top fixture, a vent above
        vt = [(x, fy[top] - 0.13), (x, roof + 0.25)] if nm != "S3" else [(x, fy[top] - 0.13), (x, fy[6] - 0.3), (xs["S2"], fy[6] - 0.3)]
        dr = [(x, yb), (x, fy[top] - 0.13)] if nm != "S2" else [(x - 0.14, yb), (x - 0.14, fy[3] + 0.45), (x, fy[3] + 0.59), (x, fy[top] - 0.13)]   # S2: 45s in the lower ceiling
        pipes(bg, [("D", sz, dr), ("V", "v", vt)]); sym(bg, ("co", dr[0][0] - 0.12, yb + 0.14), 0.3)
        tx(x, roof + 0.34, f"{nm} {sz} in.", DRC, "center") if nm != "S3" else tx(x + 0.06, fy[5] + 0.12, "S3 3 in.", DRC, "left")
    xh = x0 + 1.92                                                            # head of the building drain: the lower bath 1 and washer drop here
    pipes(bg, [("D", "4", [(xh, yb), (x0 + 9.1, yb)]), ("V", "v", [(xv, fy[3] + 0.55), (xv, fy[6] + 0.7), (xs["S1"], fy[6] + 0.7)])])
    bg.annotate("", xy=(x0 + 9.3, yb), xytext=(x0 + 9.05, yb), arrowprops=dict(arrowstyle="-|>", color=DRC, lw=1.4, mutation_scale=7))

    def grp(fl, name, names, x1, dx, to=None, drop=None, dry=(), vto=None, ny=None):
        """Fixtures on one branch; 'to': the x where the branch joins its stack (at the floor); 'drop': it drops instead to the building drain there."""
        y, xf = fy[fl], [x1 + i * dx for i in range(len(names))]; xk = to if to is not None else drop
        iw = names.index("WC") if "WC" in names else len(names); far = max(xf, key=lambda x: abs(x - xk)) if xk is not None else None
        segs = []
        if xk is not None:
            up = [x for x in xf if (x - xk) * (far - xk) >= 0]; xw = xf[iw] if iw < len(names) else None
            segs.append(("D", "2", [(far, y - 0.13), (xw if xw is not None else xk, y - 0.13)]))
            if xw is not None: segs.append(("D", "3", [(xw, y - 0.13), (xk, y - 0.13)]))
            if drop is not None: segs.append(("D", "3", [(xk, y - 0.13), (xk, yb)]))
        for x, t in zip(xf, names):
            bg.add_patch(Rectangle((x - 0.18, y + 0.04), 0.36, 0.19, fc="white", ec=DRC, lw=0.6, zorder=3)); bg.text(x, y + 0.135, t, fontsize=4.4, color=DRC, ha="center", va="center", zorder=4)
            segs.append(("D", "3" if t == "WC" else "1.5", [(x, y + 0.04), (x, y - 0.13 if xk is not None else yb)]))
            if t in dry: segs.append(("V", "v", [(x - 0.12 * dx / abs(dx), y + 0.23), (x - 0.12 * dx / abs(dx), y + 0.55)] + ([(vto, y + 0.55)] if vto else [])))
        pipes(bg, segs); bg.text(min(xf) - 0.05, y + (ny if ny is not None else 0.66 if dry else 0.37), name, fontsize=4.6, color=INK, va="center", fontweight="bold", bbox=dict(fc="white", ec="none", pad=0.2))
    a, c = x0 + 0.8, 0.44
    grp(6, "Bath B (404)", ("LAV", "TUB", "WC"), a, c, xs["S1"], None, ("LAV", "TUB", "WC"), xv); grp(6, "Bath A (403)", ("LAV", "TUB", "WC"), xs["S1"] + 1.55, -c, xs["S1"], None, ("LAV", "TUB", "WC"), xv)
    grp(5, "FD-C", ("FD",), xs["S1"] - 0.55, c, xs["S1"], None, ("FD",), xv); grp(4, "Bath 2 (206)", ("LAV", "WC", "TUB"), a, c, xs["S1"], None, ("LAV",), xv)
    grp(4, "Washer, FD-B", ("CW", "FD"), xs["S1"] + 0.71, c, xs["S1"], None, ("CW", "FD"), xv)
    grp(3, "Bath 1 + washer", ("TUB", "WC", "LAV", "CW"), x0 + 0.62, 0.36, None, xh, ("TUB", "LAV", "CW"), xv, -0.3)
    grp(3, "FD-A", ("FD",), xs["S1"] + 0.71, c, None, xs["S1"] + 0.71, ("FD",), xv)
    grp(3, "Bath 2 (108)", ("LAV", "WC", "TUB"), x0 + 3.75, c, None, None, ("LAV", "WC", "TUB"), xv)
    grp(5, "Bath 1 (305)", ("LAV", "WC", "TUB"), x0 + 4.3, c, xs["S2"], None, ("LAV",), xs["S2"]); grp(5, "Kitchen, washer", ("CW", "KS"), x0 + 6.46, -c, xs["S2"])
    grp(4, "Bath 1 (205)", ("LAV", "WC", "TUB"), x0 + 7.0, c, xs["S3"], None, ("LAV",), xs["S3"]); grp(4, "Kitchen", ("KS",), x0 + 8.65, c, xs["S4"], None, ("KS",), xs["S4"])
    grp(3, "KS: AAV", ("KS",), x0 + 8.65, c, xs["S4"])
    for q in ((xv + 0.06, fy[5] + 0.45, "VR 2 in.: bath and FD vents of the\nlower and middle flats; joins\nS1 above the attic baths", VTC),
              (a + 0.1, fy[4] - 0.215, "2 in. wet vent"), (a + 0.98, fy[4] - 0.215, "3 in."), (x0 + 6.3, fy[5] - 0.26, "2 in. branch"),
              (x0 + 5.75, fy[4] + 0.3, "S2 passes in the old\nboxed-out section: verify", GREY), (x0 + 4.85, fy[3] - 0.25, "3 in. to the\nbuilding drain"),
              (x0 + 5.66, fy[3] + 0.3, "S2 offsets at 45 degrees into the\npier box-out (A-101 note 18)", GREY),
              (xs["S1"] + 0.12, yb - 0.09, "S1 base; FD-A 30 in. min. past it", DRC),
              (x0 + 8.15, fy[6] + 0.3, "S4: vent only above\nthe middle flat", GREY, "right"), (x0 + 6.72, fy[5] + 0.42, "sink, washer:\nvent or AAV", VTC),
              (x0 + 6.2, fy[6] + 0.3, "S3 vent joins S2's\nin the attic floor", VTC),
              (x0 + 0.62, y0 - 0.1, "New 4 in. building drain below the lower flat, probably in the crawl space (access door stuck): route to the sewer to be found. Cleanout at the base of every stack. KS = kitchen sink with the"),
              (x0 + 0.62, y0 - 0.23, "dishwasher on its tailpiece; CW = washer standpipe; FD = funnel drain. Branches join 30 in. min. past a stack base or offset (IPC 704.3). S1, S2, S4 go through the roof.")):
        tx(*q)


def water(bg, x0, y0, flat, groups):
    """Water riser sketch of one flat (not to scale): service, shutoffs, heater, trunks and the fixture groups."""
    yc, yh = y0 + 1.0, y0 + 0.15; xw = x0 + 0.62
    pipes(bg, [("C", "3/4", [(x0, yc), (x0 + 3.75, yc)]), ("C", "3/4", [(xw, yc), (xw, y0 + 0.73)]), ("H", "3/4", [(xw, y0 + 0.45), (xw, yh), (x0 + 3.75, yh)])])
    bg.add_patch(plt.Circle((xw, y0 + 0.59), 0.15, fc="#f3e9f7", ec=b.MECHC, lw=0.8, zorder=30)); bg.text(xw, y0 + 0.59, "WH", fontsize=4.4, color=b.MECHC, ha="center", va="center", zorder=31, fontweight="bold")
    up = flat == "Upper"                                          # WH-C: its leak shutoff is built in (no separate ASV)
    sym(bg, ("in", x0, yc, "C"), 0.3); sym(bg, ("valve", x0 + 0.3, yc, "C"), 0.3); sym(bg, ("valve", xw, y0 + 0.91, "C", "v"), 0.3)
    if not up: sym(bg, ("asv", xw, y0 + 0.8), 0.25)
    pipes(bg, [("C", "1/2", [(xw, y0 + 0.66), (xw - 0.15, y0 + 0.66)])]); sym(bg, ("et", xw - 0.2, y0 + 0.66), 0.3)
    bg.text(x0 - 0.02, yc + 0.13, f"{flat.upper()} FLAT  3/4 in. CW · flat shutoff · heater shutoff · " + ("built-in shutoff" if up else "auto shutoff (ASV)") + " · ET",
            fontsize=4.6, color=INK, va="center", fontweight="bold")
    bg.text(xw - 0.2, y0 + 0.37, "55 gal elec.,\n26 in. pan" if up else "50 gal elec.,\npan, LS + ASV", fontsize=4.2, color=b.MECHC, ha="right", va="center", linespacing=1.1); bg.text(xw - 0.3, y0 + 0.66, "ET", fontsize=4.2, color=CWC, va="center", ha="right")
    for i, t in enumerate(groups):
        x = x0 + 1.25 + i * 0.6
        bg.add_patch(Rectangle((x - 0.27, y0 + 0.4), 0.54, 0.36, fc="white", ec=INK, lw=0.5)); bg.text(x, y0 + 0.58, t, fontsize=4.2, color=INK, ha="center", va="center", linespacing=1.1)
        pipes(bg, [("C", "1/2", [(x - 0.1, yc), (x - 0.1, y0 + 0.76)]), ("H", "1/2", [(x + 0.1, yh), (x + 0.1, y0 + 0.4)])])


def heater_detail(bg, x0, y0):
    """Detail 1: the piping every water heater gets (schematic elevation, not to scale), with the owner's pan drain, flush and leak shutoff.
    The heater and pan stand on a 6 in. stand so the pan drain falls to the funnel drain, whose rim is 2 in. above the floor, with an air gap."""
    bg.text(x0, y0 + 2.08, "DETAIL 1 · HEATER PIPING, PAN, LEAK SHUTOFF", fontsize=6.2, fontweight="bold", color=INK, va="center")
    bg.text(x0, y0 + 1.93, "Electric, WH-A, B, C alike (C: leak shutoff built in) · schematic", fontsize=4.6, color=GREY, va="center")
    fl_, tx, tw_, th, st = y0 + 0.2, x0 + 0.42, 0.52, 0.8, 0.13; bg.plot([x0, x0 + 1.5], [fl_, fl_], color=GREY, lw=1.0)
    bg.add_patch(Rectangle((tx - 0.14, fl_), tw_ + 0.28, st, fc="#e7e9ec", ec=GREY, lw=0.6, hatch="////"))            # the stand
    pb = fl_ + st; tb = pb + 0.02
    bg.add_patch(Rectangle((tx, tb), tw_, th, fc="#f3e9f7", ec=b.MECHC, lw=0.8)); bg.text(tx + tw_ / 2, tb + 0.48, "WH", fontsize=5, color=b.MECHC, ha="center", va="center", fontweight="bold")
    bg.plot([tx - 0.1, tx - 0.1, tx + tw_ + 0.1, tx + tw_ + 0.1], [pb + 0.09, pb, pb, pb + 0.09], color=COL["P"], lw=1.0)                    # the pan, on the stand
    fx_ = x0 + 1.3; rim = fl_ + 0.06                                                                                                 # FD rim 2 in. above the floor
    bg.add_patch(MPoly([(fx_ - 0.08, rim), (fx_ + 0.08, rim), (fx_ + 0.03, fl_), (fx_ - 0.03, fl_)], closed=True, fc="white", ec=DRC, lw=0.8))
    pipes(bg, [("D", "2", [(fx_, fl_), (fx_, fl_ - 0.12), (fx_ + 0.1, fl_ - 0.12), (fx_ + 0.1, fl_ - 0.05)]), ("D", "2", [(fx_ + 0.1, fl_ - 0.08), (fx_ + 0.2, fl_ - 0.08)]),
               ("V", "v", [(fx_ + 0.2, fl_ - 0.08), (fx_ + 0.3, fl_ - 0.08), (fx_ + 0.3, fl_ + 0.45)])])
    pipes(bg, [("P", "pd", [(tx + tw_ + 0.1, pb + 0.04), (fx_ - 0.05, pb + 0.0), (fx_ - 0.05, rim + 0.05)]),                          # PD falls to the hub, air gap
               ("P", "pd", [(tx + tw_, tb + 0.7), (fx_ + 0.01, tb + 0.7), (fx_ + 0.01, rim + 0.05)]),                                     # T&P
               ("P", "pd", [(fx_ + 0.3, tb + 0.92), (fx_ + 0.06, tb + 0.92), (fx_ + 0.06, rim + 0.05)])])                                 # CD
    yw = tb + th + 0.38
    pipes(bg, [("C", "3/4", [(x0, yw), (tx + 0.12, yw), (tx + 0.12, tb + th)]), ("H", "3/4", [(tx + tw_ - 0.12, tb + th), (tx + tw_ - 0.12, yw), (tx + tw_ + 0.45, yw)])])
    for r, k in ((("valve", x0 + 0.1, yw, "C"), 0.3), (("asv", x0 + 0.27, yw), 0.3), (("et", tx + 0.12, tb + th + 0.2), 0.3),
                 (("dv", tx + tw_ / 2, tb + 0.07), 0.3), (("ls", tx - 0.05, pb + 0.04), 0.3)):
        sym(bg, r, k)
    bg.add_patch(Rectangle((tx + 0.22, tb + th), 0.12, 0.09, fc="white", ec=GREY, lw=0.6))                               # J box on top: 240 V, no vent, no gas
    bg.plot([tx - 0.05, x0 + 0.03, x0 + 0.03, x0 + 0.27, x0 + 0.27], [pb + 0.04, pb + 0.04, yw - 0.16, yw - 0.16, yw - 0.06], color=GREY, lw=0.5, ls=(0, (2, 1.5)))   # LS wire to the ASV
    bg.plot([tx + tw_ / 2, tx + tw_ + 0.15, tx + tw_ + 0.15, fx_ - 0.1], [tb + 0.07, tb + 0.07, rim + 0.1, rim + 0.1], color=COL["P"], lw=0.6, ls=(0, (1, 1)))   # DV hose, over the pan rim
    lab = lambda x, y, t, c=INK, ha="left": bg.text(x, y, t, fontsize=4.1, color=c, ha=ha, va="center")
    lab(x0, yw + 0.11, "CW: SOV, ASV", CWC); lab(tx + tw_ + 0.05, yw + 0.11, "HW", HWC); bg.text(tx + tw_ / 2, tb + 0.26, "4,500 W\n240 V", fontsize=3.9, color=b.MECHC, ha="center", va="center", linespacing=1.1)
    lab(tx + tw_ + 0.04, tb + 0.78, "T&P", COL["P"]); lab(fx_ + 0.1, tb + 1.0, "CD", COL["P"]); lab(fx_ - 0.1, fl_ - 0.2, "FD", DRC, "center"); lab(x0 + 0.06, fl_ - 0.1, "LS: wire to ASV", COL["P"])
    lab(tx + tw_ + 0.14, pb + 0.14, "PD", COL["P"]); lab(fx_ + 0.27, fl_ + 0.36, "vent", VTC, "right"); lab(tx + tw_ / 2, fl_ - 0.08, "6 in. stand", GREY, "center")
    lab(tx + 0.22, tb + th + 0.2, "ET", CWC)
    for i, ln in enumerate([
        "PAN: 24 in. metal (C: 26 in.), 1-1/2 in.", "deep min.; 1 in. drain to FD (IPC 504.7).", "Heater and pan on a 6 in. stand: PD to FD.",
        "T&P: full size, no valve or trap; ends", "6 in. max. over FD, air gap (IPC 504.6).", "FD: 2 in. hub, rim 2 in. above the floor;",
        "trapped, vented, with a strainer; indirect", "waste, air gap (IPC 802); trap primer or", "an ASSE 1072 barrier (IPC 1002.4.1).",
        "CD: WH-A by gravity; WH-B, C by a pump", "whose overflow switch stops the furnace;", "coil overflow switch (IMC 307.2.3).",
        "Neutraliser if the maker asks.", "DV: full-port brass: hose to FD, flush", "the sediment once a year. LS + ASV: leak",
        "sensor in the pan closes the cold inlet", "(e.g. Watts LeakDefense); WH-C's is built in.", "Power: 240 V, 30 A 2-pole breaker, J on top;", "a receptacle for LS + ASV, CD pump (E-008)."]):
        bg.text(x0 + 1.62, y0 + 1.78 - i * 0.112, ln, fontsize=4.4, color=INK, va="center")


def notes_sheet(pdf):
    gen = [("General notes", ["All piping, fixtures and heaters are new;", "all old piping comes out.", "Test before cover, inspector to witness:", "drains 10 ft head of water for 15 min;", "water lines at working pressure 15 min;",
                              "gas at 3 psi min for 10 min.", "Insulate every hot line, and any pipe in an", "outside wall, eave or unheated space.", "Keep water pipes out of outside walls. If", "one must be there, put it on the warm",
                              "side of the insulation.", "Firestop each pipe through a floor or wall", "between flats with a listed system: collar", "on plastic drain, sealant on PEX and steel.",
                              "Holes in joists: middle third of the depth,", "1/3 depth max, 2 in. from the edges. Steel", "plates where a pipe is within 1-1/2 in. of", "a stud face.",
                              "Cleanout at the base of each stack and", "where a branch turns over 45 degrees; a", "toilet or removable trap counts as one.", "PEX: support every 32 in.; metal stubs at", "the heater as its maker requires.",
                              "Gas: shutoff within 6 ft of each furnace,", "and a drip leg. CSST: size by its maker's", "table and bond it.",
                              "Water: test the street pressure, a PRV if", "over 80 psi (IPC 604.8); size the upper", "service once known. Dirty town water: a",
                              "sediment filter on each flat's cold."])]
    fig, bg, _ = b.bsheet("P-001", "Plumbing and gas notes, schedules, riser diagrams", 0, gen, sub="Rear building · all levels")
    for t in bg.texts:                  # no plan on this sheet
        if t.get_text().startswith("Scale 1/4 in."): t.set_text("No scale (diagrams) · on 11 x 17")
    H = lambda x, y, t: bg.text(x, y, t.upper(), fontsize=7, fontweight="bold", color=INK, va="center")
    bg.text(0.5, 10.25, "PLUMBING AND GAS: NOTES, FIXTURE SCHEDULE, RISER DIAGRAMS", fontsize=10, fontweight="bold", color=INK, va="center")

    def row(tag, name, desc, k):
        ks = k if isinstance(k, tuple) else (k,); n = [sum(len(fxs(fl, k_)) for fl in lv for k_ in ks) for _, lv in FLATS]; return [tag, name, desc] + n + [sum(n)]
    rows = [["Tag", "Fixture", "Description and rough-in (all new)", "Lower", "Middle", "Upper", "Total"],
            row("T", "Bathtub", "60 x 30 in. alcove tub, pressure-balance valve; 1-1/2 in. trap, 2 in. drain; access panel, or glued waste + overflow where none", "tub"),
            row("WC", "Toilet", "1.28 gal per flush, elongated (attic: round-front), 12 in. rough-in; 3 in. drain; 1/2 in. cold", "wc"),
            row("L", "Lavatory", "Vanity (21 to 36 in.: A sheets), lavatory and faucet; 1-1/4 in. trap, 1-1/2 in. drain; 1/2 in. hot + cold", "van"),
            row("KS", "Kitchen sink", "Sink and faucet; 1-1/2 in. P-trap, 2 in. drain; vent or air admittance valve; 1/2 in. hot + cold", "sinkbase"),
            row("DW", "Dishwasher hookup", "Hot off the sink stop; drain hose to the sink tailpiece above the trap, with a high loop", "dw"),
            row("WB", "Washer box", "1/2 in. hot + cold, hammer arrestors; 2 in. standpipe 18 to 42 in. above its trap weir (IPC 802.4.3), trap accessible, vented", ("washer", "wdstack")),
            row("FD", "Funnel drain", "At each heater: 2 in. trapped, vented hub with a strainer, rim 2 in. up, air gap (IPC 802), trap primer; PD, T&P, CD, DV hose", "wh"),
            row("WH", "Water heater", "Electric tank, 4,500 W, 240 V (no gas, no vent): 50 gal, 20-1/4 in. across (upper: 55 gal, 22-1/4 in.); pan + leak shutoff", "wh")]
    H(0.5, 9.82, "Fixture schedule"); y = table(bg, 0.5, 9.66, [0.4, 1.1, 5.15, 0.5, 0.55, 0.5, 0.45], rows, fs=5.4, rh=0.18)
    H(0.5, y - 0.19, "Water heater schedule")
    wr = [["Tag", "Where", "Serves", "Electric heater (or equal)", "Power", "With each"]] + [
        [f"WH-{k}", w, f"{fl} flat" + (", levels 5 + 6" if len(lv) > 1 else ""), f"{WHS[k][0]} gal, {WHS[k][1]} gal 1st hour (e.g. {WHS[k][2]})", "4,500 W, 240 V, 30 A",
         f"6 in. stand, {WHS[k][3]} in. pan, " + ("own leak shutoff" if k == "C" else "LS + ASV") + f", DV, ET, T&P to FD-{k}: detail 1"]
        for k, w, (fl, lv) in zip("ABC", ("Laundry / mech. 105", "Mech. closet 208", "Mech. closet 307"), FLATS)]
    y = table(bg, 0.5, y - 0.33, [0.45, 1.05, 1.15, 2.75, 1.0, 2.55], wr, fs=5.2, rh=0.18)
    H(0.5, y - 0.2, "Drain and vent riser: stacks S1 to S4 (not to scale)"); riser(bg, 0.5, 2.3)
    H(0.5, 1.93, "Water risers, one per flat (not to scale): each bath = tub + lavatory (hot + cold) + toilet (cold); 1/2 in. branches; upper flat risers to the attic in the chase")
    G = {"Lower": ["BATH 1", "BATH 2", "KITCHEN\nSINK + DW", "WASHER\n+ HA"], "Middle": ["BATH 2", "BATH 1", "KITCHEN\nSINK + DW", "WASHER\n+ HA"],
         "Upper": ["BATH 1", "KITCHEN\nSINK + DW", "WASHER\n+ HA", "ATTIC\nBATH A", "ATTIC\nBATH B"]}
    for i, (fl, _) in enumerate(FLATS): water(bg, 0.62 + i * 4.2, 0.55, fl, G[fl])
    gr = [["Flat", "Pipe section", "Load cfh", "Run ft", "Size", "Table cfh"]] + [[GASRUN[fl][0] if j == 0 else "", sec, load, GASRUN[fl][1] if j == 0 else "", sz + " in.", cap] for fl in GASRUN for j, (sec, load, sz, cap) in enumerate(gas(fl))]
    H(9.85, 9.82, "Gas load and pipe sizing (all new)"); yg = table(bg, 9.85, 9.66, [0.5, 1.05, 0.5, 0.42, 0.45, 0.48], gr, fs=5.0, rh=0.165)
    TB = lambda y, t, lines: b.text_block(bg, 9.85, y, t, lines, fs=5.0, lh=0.127)
    yg = TB(yg - 0.2, "How the gas table was made", [
        "Natural gas, one meter per flat, under 2 psi. Longest-run", "method, IFGC Table 402.4(2): Sch. 40 steel, 0.5 in. w.c. drop,", "1,000 Btu per cu ft; every section at the flat's longest run.",
        "Runs ASSUMED: lower 40 ft, middle 50 ft, upper 70 ft. The", "meters exist but their place is not recorded: measure, then", "re-check. Load: the furnace, 40,000 Btu/h (M-001), the only",
        "gas load: water heaters, ranges and dryers are electric", "(E sheets). The main stays 3/4 in. (the smallest used)."])
    yg = TB(yg - 0.03, "Basis of design: to confirm", [
        "IPC / IFGC (a 3-unit building), design intent, to be confirmed", "by the licensed plumber and gas fitter. Drains PVC, wet-vented", "bath groups (IPC 912). S1 (stack S, chase): attic baths, middle",
        "bath 2, its washer, FD-B and FD-C. Lower bath 1, washer, FD-A:", "the building drain by S1's base (IPC 704.3). S2 (old box: if it", "is a flue, S2 moves; 45s in the lower ceiling to the pier box,",
        "its CO behind an access plate): upper bath 1, kitchen, washer. S3: middle",
        "bath 1. S4: middle and lower kitchens. Lower bath 2: its own", "line to the building drain. Water: PEX, 3/4 in. trunks."])
    TB(yg - 0.03, "There now (to be removed) · not known", [
        "Three 40 gal heaters (no pans, expansion tanks or full T&P pipes),", "S-traps, all old piping; the meters stay. Not known: joists;", "where the meters, water service and sewer are (crawl space?)."])
    heater_detail(bg, 9.85, 1.95)
    b.save(fig, "P-001", pdf)


SHEETS = [("P-001", "Plumbing and gas notes, fixture schedule, riser diagrams", notes_sheet)] + [
    (n, TITLE[fl], (lambda pdf, n=n, fl=fl: level(pdf, n, fl))) for n, fl in (("P-101", 3), ("P-102", 4), ("P-103", 5), ("P-104", 6))]

if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(os.path.join(b.HERE, "drawings", "390-Forest_Plumbing_Rev1.pdf" if len(sys.argv) < 2 else "_test_plumbing.pdf")) as pdf:
        for n, t, fn in SHEETS:
            if len(sys.argv) < 2 or n in sys.argv[1:]: fn(pdf)
    print("ok")
