"""390 Forest Ave electrical: design inputs, NEC load calculations (sheet E-002) and lighting calculations (sheet E-003).

Every number on the two sheets is computed here from the plan model in build390.py and the inputs at the top of this file,
so the sheets show their own arithmetic. Change an input (a nameplate, an area rule, a target) and rebuild.
"""
import math
from functools import lru_cache
import os
import sys

import numpy as np
from shapely.geometry import box, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build390 as b  # noqa: E402
from common import INK, GREY  # noqa: E402
from matplotlib.patches import Rectangle as _Rect  # noqa: E402


def rtable(bg, x, y, widths, rows, fs=6.2, rh=0.2, head=True, zebra=True, title=None):
    """Schedule table in the look of a Revit schedule: every cell ruled in black, bold header row, optional title row spanning the width.
    Same call as common.table; returns the y below the table."""
    W = sum(widths)
    if title:
        bg.add_patch(_Rect((x, y - rh * 1.25), W, rh * 1.25, fc="none", ec="black", lw=.6)); bg.text(x + .06, y - rh * .62, title, fontsize=fs + 1.2, va="center", color="black", fontweight="bold")
        y -= rh * 1.25
    for r, row in enumerate(rows):
        yy = y - r * rh; cx = x
        for wd, cell in zip(widths, row):
            bg.add_patch(_Rect((cx, yy - rh), wd, rh, fc="none", ec="black", lw=.4))
            bg.text(cx + 0.05, yy - rh / 2, str(cell), fontsize=fs, va="center", color="black", fontweight="bold" if (head and r == 0) else "normal")
            cx += wd
    bg.add_patch(_Rect((x, y - len(rows) * rh), W, len(rows) * rh, fill=False, ec="black", lw=.7))
    return y - len(rows) * rh


table = rtable

V = 240                                     # 120/240 V single phase, 3-wire
CODE = "NEC 2020 (confirm the edition Morgantown enforces)"

# ---------------------------------------------------------------------------------------------- equipment assumed per flat
# Nameplates are typical values for the class of appliance; the electrician confirms them against what is bought.
APPL = dict(range=("Electric range, 30 in. freestanding", 12000), dryer=("Electric clothes dryer", 5500), dw=("Dishwasher", 1200),
            mw=("Over-range microwave with vented hood", 1650), fridge=("Refrigerator (own circuit)", 720),
            fan=("Bath exhaust fan, 80 cfm, humidity sensing", 50), mirror=("LED mirror, built-in light and anti-fog pad", 60),
            whv=("Gas water heater, power-vent fan", 200))
# Gas furnace with a split air conditioner (outdoor condenser + coil on the furnace). MCA = minimum circuit ampacity on the
# condenser nameplate (125 % of the compressor current + the fan); MOCP = largest breaker it allows. Blower = furnace fan current.
# From the mechanical design (M-001; b390_mq.AC_ELEC): sizes 1.5 / 1.5 / 2 ton, MCA and MOCP the worst case of the condensers
# compared (SK-203), so any unit bought fits the circuit; blower about 7 A (variable-speed furnace). b390_e checks these match.
AC = {"A": dict(ton=1.5, mca=16.0, mocp=20, blower=7.0), "B": dict(ton=1.5, mca=16.0, mocp=20, blower=7.0), "C": dict(ton=2.0, mca=27.7, mocp=30, blower=7.0)}
EWH = {"C": ("Electric wall heater EWH-1, stair hall 213", 1000)}         # 240 V, built-in thermostat (M-001): heat only, on panel C
FLATS = {"A": dict(name="Lower flat", short="lower", levels=(3,), sa=3, baths=2, beds=2),
         "B": dict(name="Middle flat", short="middle", levels=(4,), sa=4, baths=2, beds=2),
         "C": dict(name="Upper flat (main floor, attic and its entrance stair hall)", short="upper", levels=(5, 6), sa=4, baths=3, beds=4)}
STAIR_HALL_C = (19.6, 20.9, 31.5, 27.8)       # on the middle flat's level, but part of the upper flat


# ---------------------------------------------------------------------------------------------- floor areas (NEC 220.12: outside dimensions)
def outline(fl):
    """Outer outline of a level: walls and rooms merged, holes filled."""
    g = b.geom(fl); L = b.LV[fl]
    parts = [g["walls"]] + [b.wshape(r) for r in L["new"] + L["fix"]] + [box(*q) for r in L["rooms"] for q in r["rects"]]
    u = unary_union(parts).buffer(0.25).buffer(-0.25)
    return Polygon(max((list(u.geoms) if hasattr(u, "geoms") else [u]), key=lambda p: p.area).exterior)


def areas():
    o = {fl: outline(fl).area for fl in (3, 4, 5, 6)}
    sh = outline(4).intersection(box(*STAIR_HALL_C)).area
    raw = {"A": o[3], "B": o[4] - sh, "C": o[5] + o[6] + sh}
    how = {"A": f"lower level {o[3]:.0f} sf", "B": f"middle level {o[4]:.0f} sf less the upper flat's stair hall {sh:.0f} sf",
           "C": f"main floor {o[5]:.0f} + attic {o[6]:.0f} + stair hall {sh:.0f} sf"}
    return {k: int(round(v / 10.0)) * 10 for k, v in raw.items()}, how


AREA, AREA_HOW = areas()


# ---------------------------------------------------------------------------------------------- per-flat loads
def ac_va(k):
    a = AC[k]; return a["mca"] * V + a["blower"] * 120


def heat_va(k):
    return (AC[k]["blower"] + 1.0) * 120 + EWH.get(k, ("", 0))[1]      # gas furnace: blower + inducer and igniter (about 1 A); + EWH-1 (C)


def fixed_items(k):
    f = FLATS[k]
    return [("Dishwasher", APPL["dw"][1]), ("Microwave / hood", APPL["mw"][1]), ("Water heater vent fan", APPL["whv"][1]),
            (f"Bath fans x {f['baths']}", APPL["fan"][1] * f["baths"]), (f"LED anti-fog mirrors x {f['baths']}", APPL["mirror"][1] * f["baths"])]


def standard(k):
    """NEC 220 Part III, one dwelling unit (sizes the flat's own feeder and panel)."""
    f = FLATS[k]; A = AREA[k]; rows = []
    lt = 3 * A; sa = 1500 * f["sa"]; ld = 1500; s = lt + sa + ld
    d1 = min(s, 3000) + 0.35 * max(0, s - 3000)
    rows += [("General lighting and receptacles, 220.12", f"3 VA x {A:,} sf", lt, None),
             ("Small-appliance circuits, 220.52(A)", f"1,500 VA x {f['sa']} kitchen counter circuits", sa, None),
             ("Laundry circuit, 220.52(B)", "1,500 VA x 1", ld, None),
             ("  Subtotal, demand by Table 220.42", f"3,000 at 100 % + {s - 3000:,} at 35 %", s, d1)]
    fx = fixed_items(k); sfx = sum(v for _n, v in fx); dfx = 0.75 * sfx if len(fx) >= 4 else sfx
    rows += [("Fixed appliances, 220.53 (4 or more: 75 %)", ", ".join(f"{n} {v:,}" for n, v in fx), sfx, dfx),
             ("Clothes dryer, 220.54", f"nameplate {APPL['dryer'][1]:,} VA (at least 5,000)", APPL["dryer"][1], max(5000, APPL["dryer"][1])),
             ("Range, Table 220.55 Column C", "one range, 12 kW or less: 8 kW", APPL["range"][1], 8000)]
    c, h = ac_va(k), heat_va(k)
    rows.append(("Cooling or heating, larger only, 220.60", f"cooling {c:,.0f} (condenser MCA {AC[k]['mca']:g} A x 240 + blower {AC[k]['blower']:g} A x 120) vs heat {h:,.0f}", c, max(c, h)))
    tot = d1 + dfx + max(5000, APPL["dryer"][1]) + 8000 + max(c, h)
    return rows, tot


def optional(k):
    """NEC 220.82, one dwelling unit (the method normally used for a dwelling feeder)."""
    f = FLATS[k]; A = AREA[k]
    items = [("3 VA per sf, 220.82(B)(1)", f"3 x {A:,} sf", 3 * A),
             ("Small-appliance and laundry circuits, (B)(2)", f"1,500 x ({f['sa']} + 1)", 1500 * (f["sa"] + 1)),
             ("Range, (B)(3) nameplate", APPL["range"][0], APPL["range"][1]), ("Dryer, (B)(3)", APPL["dryer"][0], APPL["dryer"][1]),
             ("Refrigerator on its own circuit, (B)(3)", "nameplate", APPL["fridge"][1])] + [(n + ", (B)(3)", "nameplate", v) for n, v in fixed_items(k)]
    g = sum(v for _n, _h, v in items); dg = min(g, 10000) + 0.4 * max(0, g - 10000)
    c = ac_va(k)
    return items, g, dg, c, dg + c


def service():
    """NEC 220.84, optional method for a multifamily dwelling: 3 or more units, each with electric cooking and air conditioning."""
    per = {}
    for k in FLATS:
        f = FLATS[k]
        per[k] = [("3 VA per sf", 3 * AREA[k]), ("Small-appliance and laundry circuits", 1500 * (f["sa"] + 1)), ("Range", APPL["range"][1]),
                  ("Dryer", APPL["dryer"][1]), ("Refrigerator", APPL["fridge"][1])] + fixed_items(k) + [("Air conditioning (larger than gas heat)", ac_va(k))]
    conn = {k: sum(v for _n, v in it) for k, it in per.items()}
    tot = sum(conn.values()); dem = 0.45 * tot
    return per, conn, tot, dem


def service_standard():
    """The building service: NEC 220 Part III applied to the whole building (the conservative method, owner's choice)."""
    s = sum(3 * AREA[k] + 1500 * FLATS[k]["sa"] + 1500 for k in FLATS); d1 = 3000 + 0.35 * (s - 3000)
    fx = sum(v for k in FLATS for _n, v in fixed_items(k)); dfx = 0.75 * fx
    dry = 3 * max(5000, APPL["dryer"][1]); rng = 14000; c = sum(max(ac_va(k), heat_va(k)) for k in FLATS)
    rows = [("Lighting, small-appliance and laundry, Table 220.42", s, d1), ("Fixed appliances at 75 %", fx, dfx), ("Dryers, Table 220.54 (3 dryers: 100 %)", dry, dry),
            ("Ranges, Table 220.55 Column C (3 ranges: 14 kW)", 3 * APPL["range"][1], rng), ("Cooling (larger than heat), 100 %, 220.60", c, c)]
    return rows, d1 + dfx + dry + rng + c


# ---------------------------------------------------------------------------------------------- conductor sizing tables (copper / aluminium, 75 C column of Table 310.16)
T31016 = [("8", 50, None), ("6", 65, 50), ("4", 85, 65), ("3", 100, 75), ("2", 115, 90), ("1", 130, 100), ("1/0", 150, 120), ("2/0", 175, 135), ("3/0", 200, 155),
          ("4/0", 230, 180), ("250 kcmil", 255, 205), ("300 kcmil", 285, 230), ("350 kcmil", 310, 250), ("400 kcmil", 335, 270), ("500 kcmil", 380, 310)]
T31012 = {100: ("4", "2"), 110: ("3", "1"), 125: ("2", "1/0"), 150: ("1", "2/0"), 175: ("1/0", "3/0"), 200: ("2/0", "4/0"), 225: ("3/0", "250 kcmil")}


def smallest(amps, al=False):
    for s, cu, a in T31016:
        amp = a if al else cu
        if amp and amp >= amps: return s, amp
    return None, None


def next_rating(a, ratings=(100, 110, 125, 150, 175, 200, 225, 250, 300, 350, 400)):
    return next(r for r in ratings if r >= a)


CONDUCTOR_AREA = {"1": .1562, "1/0": .1855, "2/0": .2223, "3/0": .2679, "4/0": .3237, "250 kcmil": .3970, "300 kcmil": .4608, "350 kcmil": .5242,
                  "400 kcmil": .5863, "500 kcmil": .7073}                                    # THWN-2 / XHHW-2, sq in (Chapter 9 Table 5)
SCH80_40 = [("1-1/4 in.", .495), ("1-1/2 in.", .684), ("2 in.", 1.150), ("2-1/2 in.", 1.647), ("3 in.", 2.577), ("3-1/2 in.", 3.475), ("4 in.", 4.503)]   # 40 % fill


def conduit(size, al=False, n=3):
    """Smallest Sch 80 PVC conduit for n conductors of a size at 40 % fill (Chapter 9 Tables 1, 4, 5)."""
    a = n * CONDUCTOR_AREA[size]
    return next(c for c, f in SCH80_40 if f >= a)


# ---------------------------------------------------------------------------------------------- available fault current (point-to-point, NEC 110.9, 110.10, 110.24)
R_CU = {"2": .19, "1": .15, "1/0": .12, "2/0": .10, "3/0": .077, "4/0": .062, "250 kcmil": .052, "300 kcmil": .044, "350 kcmil": .038, "500 kcmil": .027}
R_AL = {"2": .31, "1": .25, "1/0": .20, "2/0": .16, "3/0": .13, "4/0": .10, "250 kcmil": .085, "300 kcmil": .071, "350 kcmil": .061, "500 kcmil": .043}
X_PVC = {"2": .045, "1": .046, "1/0": .044, "2/0": .043, "3/0": .042, "4/0": .041, "250 kcmil": .041, "300 kcmil": .041, "350 kcmil": .040, "500 kcmil": .039}   # ohms / 1,000 ft, Ch. 9 Table 9
SOURCE = dict(kva=100, z=1.5, tol=.9, xr=2.0, drop=("4/0", 40), sec=25)       # assumed utility transformer and drop until Mon Power gives its figure
RATINGS = (10000, 22000, 42000, 65000)


def fault_study():
    """Available fault current at the meter stack and each panel, 120/240 V single phase, copper conductors (the higher-current case).
    Transformer: Z = %Z x 0.9 (tolerance) of its base; L-N fault at a centre-tapped secondary taken as 1.5 x the L-L fault (Z_T / 3).
    Conductors: both legs (L-L) or leg + neutral (L-N): 2 x length x (R + jX)."""
    S = SOURCE; zb = 240 ** 2 / (S["kva"] * 1000); zt = zb * S["z"] / 100 * S["tol"]
    rt = zt / math.sqrt(1 + S["xr"] ** 2); ZT = complex(rt, rt * S["xr"])
    def run(r, x, L): return complex(2 * L * r / 1000, 2 * L * x / 1000)
    drop = run(R_AL[S["drop"][0]], .030, S["drop"][1])                              # overhead triplex: lower reactance than in conduit
    svc = smallest(service_standard()[1] / V)[0]; sec = run(R_CU[svc], X_PVC[svc], S["sec"])
    buses = []; zs = drop + sec
    def bus(name, z_up, note):
        ill, iln = 240 / abs(ZT + z_up), 120 / abs(ZT / 3 + z_up); top = max(ill, iln)
        buses.append(dict(name=name, z=abs(ZT + z_up), ill=ill, iln=iln, top=top, need=next(r for r in RATINGS if r >= top), note=note))
    bus("Transformer terminals", 0, f"{S['kva']} kVA, {S['z']} % Z (assumed)")
    bus("Meter stack (service)", zs, f"drop {S['drop'][1]} ft {S['drop'][0]} Al + {S['sec']} ft {svc} Cu")
    import b390_e as e_                                                                # feeder lengths live with the schedules
    for k in FLATS:
        cu = T31012[MAIN[k]][0]; bus(f"Panel {k}", zs + run(R_CU[cu], X_PVC[cu], e_.FEEDER_LEN[k]), f"+ {e_.FEEDER_LEN[k]} ft {cu} Cu feeder")
    return buses


MARGIN = 0.90                         # each flat's main and feeder: the calculated load (standard method) is 90 % of it or less
MAIN = {k: next_rating(standard(k)[1] / V / MARGIN) for k in FLATS}


# ---------------------------------------------------------------------------------------------- lighting: lumen method
FIXT = {"R6": ("6 in. LED recessed downlight, 3000 K, damp", 900, 12),
        "FL": ("Bath fan / LED light combo, mid-ceiling", 900, 15)}       # UL listed for tub / shower on a GFCI circuit; typical 700-1,150 lm
MIRROR_LM, MIRROR_CREDIT = 1600, 0.5          # LED mirror light; half counted, since it faces the user rather than the floor
LLF = 0.80                                    # LED lumen depreciation x dirt: maintained light
CU_TAB = [(0, 0.95), (1, 0.88), (2, 0.79), (3, 0.71), (4, 0.64), (5, 0.58), (6, 0.52), (7, 0.47), (8, 0.43), (9, 0.39), (10, 0.36)]
TARGET = {"living": (15, 2.5, "R6"), "bed": (10, 2.5, "R6"), "kitchen": (20, 3.0, "R6"), "bath": (20, 2.5, "FL"), "hall": (10, 0.0, "R6"), "stair": (10, 0.0, "R6"),
          "mech": (20, 3.0, "R6"), "laundry": (30, 3.0, "R6"), "laundrymech": (30, 3.0, "R6")}          # closets: no light (owner)
DEF_CEIL = {3: 7.0, 4: 7.33, 5: 7.42, 6: 7.75}
CAB = ("base", "dw", "sinkbase", "range", "fridge", "washer", "dryer")


def kind(r):
    return "laundrymech" if (r["kind"] == "mech" and "laundry" in r["name"].lower()) else r["kind"]


def ceil_ft(fl, r):
    s = r["ceil"]
    if not s: return DEF_CEIL[fl]
    f, i = s.replace('"', "").split("'-"); return int(f) + int(i) / 12


def cu(rcr):
    for (a, ua), (c_, uc) in zip(CU_TAB[:-1], CU_TAB[1:]):
        if rcr <= c_: return ua + (uc - ua) * (rcr - a) / (c_ - a)
    return CU_TAB[-1][1]


def skip(r):
    return r["name"].upper() == "CHASE"


def lit_rooms(fl):
    return [r for r in b.LV[fl]["rooms"] if not skip(r) and kind(r) in TARGET]


def geo(fl, r):
    P = unary_union([box(*q) for q in r["rects"]]); A = P.area
    E, wp, ft = TARGET[kind(r)]; h = max(1.0, ceil_ft(fl, r) - wp); rcr = 2.5 * h * P.length / A; u = cu(rcr)
    return dict(area=A, h=h, rcr=rcr, cu=u, E=E, ft=ft, need=E * A / (u * LLF))


def grid(z, n):
    """n or a few more points in an even grid over rectangle z, cells as square as possible."""
    x0, y0, x1, y1 = z; W, H = x1 - x0, y1 - y0; best = None
    for c in range(1, n + 1):
        r_ = math.ceil(n / c); asp = (W / c) / (H / r_); key = 0.6 * (c * r_ - n) + abs(math.log(asp))
        if best is None or key < best[0]: best = (key, c, r_)
    _k, c, r_ = best
    return [(x0 + W * (i + 0.5) / c, y0 + H * (j + 0.5) / r_) for j in range(r_) for i in range(c)]


def aisle(fl, r):
    """A kitchen's open floor: its rectangle less the cabinet and appliance strips along its walls."""
    x0, y0, x1, y1 = r["rects"][0]; fx = [f for f in b.LV[fl]["fx"] if f[0] in CAB and box(*f[1:5]).intersects(box(x0, y0, x1, y1))]
    z = [x0, y0, x1, y1]
    for side, ax_, lo in ((0, 0, True), (2, 0, False), (1, 1, True), (3, 1, False)):
        edge = z[side]; on = [f for f in fx if abs((f[1 + ax_] if lo else f[3 + ax_]) - edge) < 0.4]
        cover = sum((f[4 - ax_] - f[2 - ax_]) if ax_ == 0 else (f[3] - f[1]) for f in on); span = (y1 - y0) if ax_ == 0 else (x1 - x0)
        if on and cover / span >= 0.3:
            z[side] = max(f[3 + ax_] for f in on) if lo else min(f[1 + ax_] for f in on)
    return tuple(z)


# ---------------------------------------------------------------------------------------------- lighting: point by point (the way ElumTools / AGi32 report it)
REFL = dict(ceiling=.80, wall=.50, floor=.20)
GRID = 2.0                    # ft between calculation points (ElumTools' usual room grid)
N_EXP = 1.0                   # generic wide-beam downlight: I(theta) = I0 cos^n(theta); replace with the IES file of the fixture bought
U_MAX = 3.0                   # uniformity: average / minimum on the grid no more than this (baths: owner's one fan / light)
MIN_FRAC = 0.5                # and no point below half the target: every part of an odd-shaped room gets its light
WALL_CLR = 1.5                # ft from a light's centre to any wall (never on a stud or a wall)
MIRROR_STYLE = (60, 28, 2200)  # the owner's mirror style: 60 x 28 in., about 2,200 lm (comparable listings); sized to each vanity


@lru_cache(None)
def walls_of(fl):
    L = b.LV[fl]
    return unary_union([b.geom(fl)["walls"]] + [b.wshape(x) for x in L["new"] + L["fix"]])


def room_poly(r):
    return unary_union([box(*q) for q in r["rects"]])


def vanity(fl, r):
    return next((f for f in b.LV[fl]["fx"] if f[0] == "van" and any(box(*f[1:5]).intersects(box(*q)) for q in r["rects"])), None)


def mirror_lm(fl, r):
    """The LED mirror's light: the owner's style sized to the vanity (width = vanity, 32 in. high), lumens in proportion to its edge length."""
    v = vanity(fl, r)
    if not v: return 0, 0
    w = round(max(v[3] - v[1], v[4] - v[2]) * 12); W0, H0, L0 = MIRROR_STYLE
    return w, L0 * (w + 32) / (W0 + H0)


@lru_cache(None)
def calc_points(fl, no):
    r = next(x for x in b.LV[fl]["rooms"] if x["no"] == no); P = room_poly(r).difference(walls_of(fl)); Pi = P.buffer(-.5, join_style=2)
    x0, y0, x1, y1 = P.bounds; pts = []
    for x in np.arange(x0 + GRID / 2, x1, GRID):
        for y in np.arange(y0 + GRID / 2, y1, GRID):
            if Pi.contains(Point(x, y)): pts.append((float(x), float(y)))
    return pts or [(P.representative_point().x, P.representative_point().y)]


def pbp(fl, r, lights, credit=0.0):
    """Illuminance (fc) at each calculation point: direct from each light (inverse square and cosine) plus the room's average
    interreflected light, Phi x LLF x rho / (A_surfaces x (1 - rho)). lights: [(x, y, lumens)]."""
    E_, wp, _ft = TARGET[kind(r)]; Hc = ceil_ft(fl, r); h = max(1.0, Hc - wp); P = room_poly(r); A = P.area; Pm = P.length
    As = 2 * A + Pm * Hc; rho = (REFL["ceiling"] * A + REFL["floor"] * A + REFL["wall"] * Pm * Hc) / As
    e_ir = (sum(l for _x, _y, l in lights) + credit) * LLF * rho / (As * (1 - rho))
    pts = calc_points(fl, r["no"]); out = []
    for px, py in pts:
        e = 0.0
        for x, y, l in lights:
            d2 = (px - x) ** 2 + (py - y) ** 2 + h * h; c = h / math.sqrt(d2)
            e += l * (N_EXP + 1) / (2 * math.pi) * c ** N_EXP * c / d2
        out.append(e * LLF + e_ir)
    return pts, out


def stats(v):
    v = np.array(v); avg, mx, mn = float(v.mean()), float(v.max()), float(v.min())
    return dict(avg=avg, max=mx, min=mn, avgmin=avg / mn if mn > 0 else float("inf"), maxmin=mx / mn if mn > 0 else float("inf"))


def _push(W, P, p, z):
    """Move a light at least WALL_CLR from every wall (or as far as the space allows), staying in the room."""
    pt = Point(p); d = W.distance(pt); want = min(WALL_CLR, (min(z[2] - z[0], z[3] - z[1])) / 2 - .05)
    if d >= want - 1e-6: return p
    for w_ in (want, want * .75, want * .5):                       # the nearest spot of open ceiling that far from every wall
        free = box(*z).intersection(P).difference(W.buffer(w_))
        if not free.is_empty:
            from shapely.ops import nearest_points as _np
            q_ = _np(free, pt)[0]; return (q_.x, q_.y)
    return p


@lru_cache(None)
def _layout(fl, no):
    r = next(x for x in b.LV[fl]["rooms"] if x["no"] == no); k = kind(r); E_, wp, ft = TARGET[k]; lm = FIXT[ft][1]
    if k == "bath":
        main = r["rects"][0]; tub = next((f for f in b.LV[fl]["fx"] if f[0] == "tub" and any(box(*f[1:5]).intersects(box(*q).buffer(-0.1)) for q in r["rects"])), None)
        z = list(main)
        if tub and box(*tub[1:5]).intersects(box(*main).buffer(-0.1)):
            if (tub[3] - tub[1]) < (tub[4] - tub[2]):
                if abs(tub[1] - main[0]) < abs(main[2] - tub[3]): z[0] = tub[3]
                else: z[2] = tub[1]
            else:
                if abs(tub[2] - main[1]) < abs(main[3] - tub[4]): z[1] = tub[4]
                else: z[3] = tub[2]
        return (("FL", (z[0] + z[2]) / 2, (z[1] + z[3]) / 2),), mirror_lm(fl, r)[1] * MIRROR_CREDIT      # one fan / light mid-floor (owner)
    W = walls_of(fl); P = room_poly(r); area = lambda q: (q[2] - q[0]) * (q[3] - q[1])
    zones = []                                                     # the open ceiling: each rectangle less any wall inside it (a stair's middle wall)
    for q_ in ([aisle(fl, r)] if k == "kitchen" else r["rects"]):
        g_ = box(*q_).difference(W)
        zones += [G_.bounds for G_ in (g_.geoms if hasattr(g_, "geoms") else [g_]) if G_.area >= 8]
    zones = sorted(set(zones), key=area, reverse=True) or [r["rects"][0]]
    At = sum(area(z) for z in zones); n0 = max(1, math.ceil(geo(fl, r)["need"] / lm - .02))
    counts = [max(1, round(n0 * area(zones[0]) / At))] + [0] * (len(zones) - 1)        # the main area first; nooks get a light when they need one
    for _it in range(20):
        lights = [(*_push(W, P, p, z), lm) for z, n in zip(zones, counts) if n for p in grid(z, n)]
        pts, vals = pbp(fl, r, lights); s = stats(vals)
        if s["avg"] >= E_ * .97 and s["avgmin"] <= U_MAX and s["min"] >= MIN_FRAC * E_: break
        if s["avg"] >= E_ * .97 or s["min"] < MIN_FRAC * E_:                    # a dark spot: one more light in the area it is in
            dark = Point(pts[int(np.argmin(vals))]); i = min(range(len(zones)), key=lambda j: box(*zones[j]).distance(dark) * 1000 - area(zones[j]) * 1e-6)
        else:                                                                   # too little light overall: the least-lit area per square foot
            i = min(range(len(zones)), key=lambda j: counts[j] / area(zones[j]))
        counts[i] += 1
    return tuple((ft, x, y) for x, y, _l in lights), 0.0


def layout(fl, r):
    """Ceiling fixtures in a room [(type, x, y)] and lumens credited from the mirror. The plans and both calculations use this."""
    items, credit = _layout(fl, r["no"])
    return list(items), credit


def calc(fl, r):
    g = geo(fl, r); items, credit = layout(fl, r); cnt = {}
    for t, _x, _y in items: cnt[t] = cnt.get(t, 0) + 1
    pts, vals = pbp(fl, r, [(x, y, FIXT[t][1]) for t, x, y in items], credit); s = stats(vals)
    lm = sum(FIXT[t][1] for t, _x, _y in items) + credit
    g.update(items=items, cnt=cnt, credit=credit, lm=lm, pts=pts, vals=vals, ach=s["avg"], st=s, w=sum(FIXT[t][2] for t, _x, _y in items) + (40 if credit else 0),
             desc=" + ".join(f"{n} {t}" for t, n in cnt.items()) + (" + mirror" if credit else ""))
    return g


# ---------------------------------------------------------------------------------------------- sheets
def _flat_block(bg, x, y, k):
    """One flat, NEC 220 Part III (standard method), item by item with the arithmetic written out."""
    f = FLATS[k]; A = AREA[k]; rows, tot = standard(k)
    lt, sa, ld = 3 * A, 1500 * f["sa"], 1500; s3 = lt + sa + ld; d3 = min(s3, 3000) + 0.35 * max(0, s3 - 3000)
    fx = fixed_items(k); sfx = sum(v for _n, v in fx); dfx = 0.75 * sfx
    short = {"Dishwasher": "DW", "Microwave / hood": "MW/hood", "Water heater vent fan": "WH fan"}
    fxt = " + ".join((f"{short[n]} {v:,}" if n in short else (f"{f['baths']} fans {v:,}" if "fans" in n else f"{f['baths']} mirrors {v:,}")) for n, v in fx)
    bg.text(x, y, f"PANEL {k} · {f['name'].upper()} · {A:,} sf ({AREA_HOW[k]})", fontsize=6.4, fontweight="bold", color=INK, va="center"); y -= .17
    T = [["Item", "Rule and arithmetic", "Load VA", "Demand VA"],
         ["General lighting and receptacles", f"3 VA x {A:,} sf (220.12)", f"{lt:,}", ""],
         ["Kitchen small-appliance circuits", f"1,500 VA x {f['sa']} counter circuits (220.52(A))", f"{sa:,}", ""],
         ["Laundry circuit", "1,500 VA x 1 (220.52(B))", f"{ld:,}", ""],
         ["  Lines 1 to 3, Table 220.42", f"{s3:,}: first 3,000 at 100 % + {s3 - 3000:,} at 35 %", "", f"{d3:,.0f}"],
         ["Range (electric)", "Table 220.55 Column C: one range up to 12 kW = 8 kW", f"{APPL['range'][1]:,}", "8,000"],
         ["Clothes dryer (electric)", f"220.54: nameplate {APPL['dryer'][1]:,}, not less than 5,000", f"{APPL['dryer'][1]:,}", f"{max(5000, APPL['dryer'][1]):,}"],
         ["Fixed appliances", fxt + f" = {sfx:,}; 75 % (220.53)", f"{sfx:,}", f"{dfx:,.0f}"],
         ["Cooling or heating, larger only", f"cooling: MCA {AC[k]['mca']:g} A x 240 + blower {AC[k]['blower']:g} A x 120, {AC[k]['ton']:g} ton; heat {heat_va(k):,.0f} (220.60)",
          f"{ac_va(k):,.0f}", f"{max(ac_va(k), heat_va(k)):,.0f}"],
         ["TOTAL", "VA / 240 V", "", f"{tot:,.0f} = {tot / V:,.0f} A"]]
    y = table(bg, x, y, [1.6, 4.25, .62, .95], T, fs=5.0, rh=.158) - .02
    bg.text(x, y - .08, f"Panel {k}: {tot / V:,.0f} A calculated, so a {MAIN[k]} A feeder and main breaker ({tot / V / MAIN[k] * 100:.0f} % loaded); the panel is 200 A, 40 spaces.",
            fontsize=5.1, color=INK, va="center", fontweight="bold"); return y - .3


def load_sheet(pdf):
    srows, stot = service_standard(); sa = stot / V; cu_s, cu_a = smallest(sa); al_s, al_a = smallest(sa, True)
    notes = [("What this sheet does", ["Sizes each flat's panel and feeder, and the", "building's service, by the NEC. Every value", "is worked out in the tables: area x rate,", "nameplate, then the code's demand factor."]),
             ("Method", ["NEC 220 Part III, the standard method,", "for each flat and for the whole building:", "the more conservative of the code's", "methods (the optional ones, 220.82 and",
                         "220.84, give less and are not used).", "Each main is sized so the calculated", "load is 90 % of it or less."]),
             ("Inputs", ["Areas: measured to the outside faces of", "the walls on the plans (220.12).", "Electric range and dryer, dishwasher,", "microwave-hood, bath fan / lights, LED",
                         "mirrors; gas furnace and water heater", "(fans only). Central air 1.5, 1.5 and 2 ton", "(M-001) at the worst-case nameplate.", "Upper flat: 1 kW heater. Confirm the",
                         "nameplates when bought, then rebuild."])]
    fig, bg, _ = b.bsheet("E-002", "Electrical load calculations", 0, notes, sub="Rear building · all three flats")
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("No scale · on 11 x 17")
    bg.text(0.5, 10.25, "ELECTRICAL LOAD CALCULATIONS · NEC 220 STANDARD METHOD · " + CODE + " · 120/240 V single phase", fontsize=9.0, fontweight="bold", color=INK, va="center")
    y = 9.98
    for k in ("A", "B", "C"):
        y = _flat_block(bg, 0.5, y, k)
    x = 8.6; yy = 10.0
    bg.text(x, yy, "BUILDING SERVICE · NEC 220 PART III, WHOLE BUILDING", fontsize=6.6, fontweight="bold", color=INK, va="center"); yy -= 0.17
    for t in ("All three flats together, with the code's demand factors", "for the combined loads (3 ranges, 3 dryers)."):
        bg.text(x, yy, t, fontsize=5.0, color=GREY, va="center"); yy -= 0.13
    r2 = [["Item", "Load VA", "Demand VA"]] + [[n, f"{v:,.0f}", f"{d:,.0f}"] for n, v, d in srows] + [["TOTAL", "", f"{stot:,.0f} = {sa:,.0f} A"]]
    yy = table(bg, x, yy - .04, [2.25, 0.6, 0.85], r2, fs=4.9, rh=0.145) - 0.12
    for t, bold in ((f"Service load: {stot:,.0f} VA / 240 V = {sa:,.0f} A.", True), ("No house loads: everything is on the flats' panels.", False)):
        bg.text(x, yy, t, fontsize=5.4, color=INK, va="center", fontweight="bold" if bold else "normal"); yy -= 0.15
    yy -= 0.12
    bg.text(x, yy, "CONDUCTORS", fontsize=6.6, fontweight="bold", color=INK, va="center"); yy -= 0.17
    cond = [["Run", "Carries", "Copper", "Aluminium"], ["Service: weatherhead to meters", f"{sa:,.0f} A", f"{cu_s} ({cu_a} A)", f"{al_s} ({al_a} A)"]]
    for mr_ in sorted(set(MAIN.values())):
        ks = ", ".join(k for k in FLATS if MAIN[k] == mr_)
        cond.append([f"Feeder{'s' if len(ks) > 1 else ''} {ks}", f"{mr_} A", f"{T31012[mr_][0]} (310.12)", f"{T31012[mr_][1]} (310.12)"])
    cond += [["Equipment ground in each feeder", "up to 200 A", "6 (250.122)", "4 (250.122)"], ["Grounding electrode conductor", "to the rods", "6 (250.66(A))", "-"]]
    yy = table(bg, x, yy, [1.45, 0.55, 0.72, 0.95], cond, fs=4.9, rh=0.145) - 0.08
    for t in ("Service conductors: Table 310.16, 75 C. The 83 % rule of", "310.12 is for one dwelling's own service or feeder, so it", "applies to the three feeders but not to the building service.",
              f"The meter-main breakers ({' + '.join(str(MAIN[k]) for k in FLATS)} A) add to more than the service", "conductors carry: allowed by 230.90(A) Exc. 3 because the",
              "calculated load is within the conductors' ampacity."):
        bg.text(x, yy, t, fontsize=5.0, color=GREY, va="center"); yy -= 0.13
    b.save(fig, "E-002", pdf)


def _ok(r, c):
    s = c["st"]; E = c["E"]
    if kind(r) == "bath": return "owner: 1 fan / light" if s["avg"] < E * .97 else "meets"
    return "meets" if (s["avg"] >= E * .97 and s["avgmin"] <= U_MAX and s["min"] >= MIN_FRAC * E) else "check"


def light_sheet(pdf):
    """E-003: calculation summary and luminaire schedule, laid out like an ElumTools / AGi32 report."""
    notes = [("Method", ["Point by point: light at every point of a", f"{GRID:g} ft grid on the work plane, direct from", "each luminaire (inverse square and", "cosine laws) plus the room's",
                         "interreflected light. Same rule as", "ElumTools (Revit) and AGi32."]),
             ("Criteria", ["Average at least the target (IES", "residential); average / minimum 3 or less;", "no point below half the target, so", "every part of an L-shaped room is lit.",
                           "Lights 1.5 ft or more from every wall."]),
             ("Before ordering", ["Load the chosen fixtures' IES files in", "ElumTools or AGi32 and rerun: the", "generic wide-beam downlight here is", "for the layout."])]
    fig, bg, _ = b.bsheet("E-003", "Lighting calculation summary", 0, notes, sub="Rear building · all rooms")
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("No scale · on 11 x 17")
    bg.text(0.5, 10.25, "LIGHTING CALCULATIONS · POINT BY POINT · CALCULATION SUMMARY", fontsize=9.5, fontweight="bold", color=INK, va="center")
    rows = [["Label", "Calc type", "Units", "Avg", "Max", "Min", "Avg/Min", "Max/Min", "Target", "Work plane", "Pts", "Luminaires", "Result"]]
    qty = {}; nm = 0; mir = []
    for fl in (3, 4, 5, 6):
        for r in lit_rooms(fl):
            c = calc(fl, r); s = c["st"]; E, wp, _ft = TARGET[kind(r)]
            for t, n in c["cnt"].items(): qty[t] = qty.get(t, 0) + n
            if c["credit"]: nm += 1; mir.append(mirror_lm(fl, r)[0])
            rows.append([f"{r['no']} {r['name'].split(' (')[0][:20]}", "Illuminance", "Fc", f"{s['avg']:.1f}", f"{s['max']:.1f}", f"{s['min']:.1f}", f"{s['avgmin']:.2f}", f"{s['maxmin']:.2f}",
                         f"{E}", "floor" if wp == 0 else f"{wp:g} ft", f"{len(c['pts'])}", c["desc"], _ok(r, c)])
    y = table(bg, .5, 9.98, [1.45, .62, .36, .42, .42, .42, .52, .52, .45, .62, .32, .95, 1.05], rows, fs=4.5, rh=.148, title="CALCULATION SUMMARY")
    bg.text(.5, y - .14, "Baths: one fan / light combo in the middle by the owner's choice, plus the LED mirror (counted at half, as it faces the user): below the 20 fc target.",
            fontsize=4.9, color=INK, va="center")
    bg.text(.5, y - .27, "Same size and ceiling height give the same count; an L-shaped room or a higher ceiling needs more, as the minimum sets it there.", fontsize=4.9, color=INK, va="center")
    x = 8.85; yy = 9.98
    ws = sorted(set(mir)); mtxt = ", ".join(f"{w} in." for w in ws)
    sched = [["Label", "Qty", "Description", "Lumens", "LLF", "Watts"],
             ["R6", f"{qty.get('R6', 0)}", "6 in. LED recessed downlight, 3000 K, damp", f"{FIXT['R6'][1]}", f"{LLF:.2f}", f"{FIXT['R6'][2]}"],
             ["FL", f"{qty.get('FL', 0)}", "Bath fan / LED light combo, mid-ceiling", f"{FIXT['FL'][1]}", f"{LLF:.2f}", f"{FIXT['FL'][2]}"],
             ["M", f"{nm}", f"LED mirror, front + back lit ({mtxt} wide)", "about 1,400-1,700", f"{LLF:.2f}", "about 40"]]
    yy = table(bg, x, yy, [.38, .32, 2.25, .8, .35, .45], sched, fs=4.6, rh=.15, title="LUMINAIRE SCHEDULE") - .2
    for t in ["FL: UL listed for tub / shower use on a GFCI circuit; typical 700 to 1,150 lm.", "M: the owner's style (60 x 28 in., about 2,200 lm, IP44) is too wide for these",
              f"vanities ({mtxt}): the same style sized to each vanity, 32 in. high.", "Exterior wall lights at the entrances are not in the interior calculations."]:
        bg.text(x, yy, t, fontsize=4.8, color=INK, va="center"); yy -= .13
    yy -= .15
    sett = [["Setting", "Value"], ["Calculation grid", f"{GRID:g} ft x {GRID:g} ft, 0.5 ft in from the walls"], ["Work plane", "2.5 ft rooms; 3.0 ft kitchens, laundry, mech.; floor in halls, stairs"],
            ["Reflectances", f"ceiling {REFL['ceiling']:.0%}, walls {REFL['wall']:.0%}, floor {REFL['floor']:.0%}"], ["Light loss factor", f"{LLF:.2f} (LED depreciation x dirt)"],
            ["Distribution", f"generic wide-beam downlight, I = I0 cos^{N_EXP:g}(angle)"], ["Interreflection", "room average: lumens x LLF x rho / (surface area x (1 - rho))"],
            ["Criteria", f"avg at least target; avg / min {U_MAX:g} or less; min at least {MIN_FRAC:.0%} of target"]]
    table(bg, x, yy, [1.1, 3.45], sett, fs=4.6, rh=.15, title="CALCULATION SETTINGS")
    bad = b.clarity(fig, None, None, bg); print("E-003 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "E-003", pdf)


def light_plan(pdf, number, fl):
    """E-301 to E-304: each room's calculation points with their values, as ElumTools / AGi32 print them."""
    import b390_e as e_
    L = b.LV[fl]; title = {3: "Lower flat", 4: "Middle flat", 5: "Upper flat main floor", 6: "Attic"}[fl] + ": lighting calculation points"
    notes = [("This sheet", ["Foot-candles at each calculation point", f"({GRID:g} ft grid) on the work plane, with the", "luminaires as on the lighting plan.", "Summary and settings: E-003."]),
             ("Reading it", ["+ = calculation point and its value.", "Under each room name: average,", "minimum and average / minimum.", "Baths: one fan / light by the owner."])]
    fig, bg, ax = b.bsheet(number, title, fl, notes, sub=f"Rear building · {L['name'].lower()}", view=e_.VIEW[fl])
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("Scale 1/4 in. = 1 ft on 11 x 17 · values in foot-candles")
    b.draw_base(ax, fl, "trade", labels=False)
    rows = [["Room", "Avg", "Max", "Min", "Avg/Min", "Result"]]; cs = []
    for r in lit_rooms(fl):
        c = calc(fl, r); s = c["st"]; cs.append((r, c))
        for t, x, y in c["items"]: e_.sym(ax, dict(k="F" if t == "FL" else t, x=x, y=y, n=(0, 1)))
        lx, ly = r["lab"]; lab = f"{r['no']}  avg {s['avg']:.1f} / min {s['min']:.1f} / {s['avgmin']:.1f}:1"
        ax.text(lx, ly, lab, fontsize=3.0, color="#111", ha="center", va="center", fontweight="bold", zorder=15, path_effects=e_.HALO)
    fig.canvas.draw(); rend = fig.canvas.get_renderer(); inv = ax.transData.inverted(); placed = []
    for t_ in ax.texts:
        bb = t_.get_window_extent(rend); (u0, v0), (u1, v1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1))
        placed.append(box(min(u0, u1) - .05, min(v0, v1) - .05, max(u0, u1) + .05, max(v0, v1) + .05))
    for r, c in cs:
        s = c["st"]; fx = [Point(x, y).buffer(.45) for _t, x, y in c["items"]]
        for (px, py), v in zip(c["pts"], c["vals"]):
            ax.plot([px - .1, px + .1], [py, py], color="#555", lw=.3, zorder=14); ax.plot([px, px], [py - .1, py + .1], color="#555", lw=.3, zorder=14)
            tb = box(px - .4, py - .42, px + .4, py - .12)
            if not any(tb.intersects(p_) for p_ in placed) and not any(tb.intersects(f_) for f_ in fx):
                ax.text(px, py - .27, f"{v:.1f}", fontsize=2.5, color="#111", ha="center", va="center", zorder=14)
        rows.append([f"{r['no']} {r['name'].split(' (')[0][:14]}", f"{s['avg']:.1f}", f"{s['max']:.1f}", f"{s['min']:.1f}", f"{s['avgmin']:.2f}", _ok(r, c).split(":")[0]])
    table(bg, 10.45, 9.98, [1.05, .3, .3, .3, .4, .42], rows, fs=4.4, rh=.15, title="STATISTICS (fc)")
    bad = b.clarity(fig, ax, None, bg); print(number, "text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, number, pdf)


if __name__ == "__main__":
    for k in FLATS:
        rows, tot = standard(k)
        print(k, FLATS[k]["name"], "area", AREA[k], "| standard", round(tot), round(tot / V), "A | main", MAIN[k])
    srows, stot = service_standard()
    print("standard building", round(stot), round(stot / V), "A; service conductors:", smallest(stot / V), smallest(stot / V, True))
    for fl in (3, 4, 5, 6):
        for r in lit_rooms(fl):
            c = calc(fl, r); print(f"  L{fl} {r['no']} {r['name'][:20]:20s} A {c['area']:5.0f} RCR {c['rcr']:4.1f} CU {c['cu']:.2f} need {c['need']:5.0f} drawn {c['desc']:18s} {c['ach']:4.0f} fc of {c['E']}")
