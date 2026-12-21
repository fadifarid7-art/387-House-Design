"""390 Forest Ave electrical: design inputs, NEC load calculations (sheet E-002) and lighting calculations (sheet E-003).

Every number on the two sheets is computed here from the plan model in build390.py and the inputs at the top of this file,
so the sheets show their own arithmetic. Change an input (a nameplate, an area rule, a target) and rebuild.
"""
import math
from functools import lru_cache
import os
import sys

import numpy as np
from shapely.geometry import box, Point, Polygon, LineString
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
APPL = dict(range=("Electric range, 30 in. freestanding", 12000), dryer=("Heat-pump dryer, ventless, 15 A", 3600), dw=("Dishwasher", 1200),
            mw=("Over-range microwave with vented hood", 1650), fridge=("Refrigerator (own circuit)", 720),
            fan=("Bath exhaust fan, 80 cfm, humidity sensing", 50), mirror=("LED mirror, built-in light and anti-fog pad", 60),
            wh=("Electric water heater, 4,500 W, 240 V", 4500))                   # tank heaters (owner: tenants pay utilities): A, B 50 gal, C 55 gal (P-001)
# All electric (owner, 14 Dec 2026): per flat a heat pump outdoors (Goodman GLZS4B: MCA 11.2 A, max. breaker 15 A, 240 V) and a wall-mount
# air handler with electric backup strips (Goodman AWST: strips kW, MCA and max. breaker on its nameplate; blower about 2 A at 240 V).
# MCA = minimum circuit ampacity (125 % of the largest motor + the rest). From the mechanical design (M-001; b390_mq.HP / AH); b390_e checks
# these match. Loads: heat pump = its MCA x 240 V (the worst case, as for an air conditioner); air handler = strips kW + blower.
AC = {"A": dict(ton=1.5, mca=11.2, mocp=15, blower=2.0, kw=5, ah="AWST18SU1305", ah_mca=28.3, ah_mop=30, hp="GLZS4BA1810"),
      "B": dict(ton=1.5, mca=11.2, mocp=15, blower=2.0, kw=5, ah="AWST18SU1305", ah_mca=28.3, ah_mop=30, hp="GLZS4BA1810"),
      "C": dict(ton=2.0, mca=11.2, mocp=15, blower=2.0, kw=10, ah="AWST24SU1310", ah_mca=53.3, ah_mop=60, hp="GLZS4BA2410")}   # 10 kW: owner, 14 Dec 2026 (cold snaps)
EWH = {"C": ("Electric wall heater EWH-1, stair hall 213", 1000)}         # 240 V, built-in thermostat (M-001): heat only, on panel C
FLATS = {"A": dict(name="Lower flat", short="lower", levels=(3,), sa=3, baths=2, beds=2),
         "B": dict(name="Middle flat", short="middle", levels=(4,), sa=3, baths=2, beds=2),
         "C": dict(name="Upper flat (main floor, attic and its entrance stair hall)", short="upper", levels=(5, 6), sa=4, baths=3, beds=4)}
STAIR_HALL_C = (19.6, 20.9, 31.5, 27.8)       # on the middle flat's level, but part of the upper flat


# ---------------------------------------------------------------------------------------------- floor areas (NEC 220.11, 220.14(J): outside dimensions)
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
    how = {"A": f"lower level {o[3]:.1f} sf, rounded up", "B": f"middle level {o[4]:.1f} less the upper flat's stair hall {sh:.1f} = {raw['B']:.1f} sf, rounded up",
           "C": f"main floor {o[5]:.1f} + attic {o[6]:.1f} + stair hall {sh:.1f} = {raw['C']:,.1f} sf, rounded up"}
    return {k: int(math.ceil(v)) for k, v in raw.items()}, how                 # rounded up to the whole sf


AREA, AREA_HOW = areas()


# ---------------------------------------------------------------------------------------------- per-flat loads
def hp_va(k):
    """Heat pump compressor and outdoor fan: its MCA x 240 V."""
    return AC[k]["mca"] * V


def blower_va(k):
    return AC[k]["blower"] * V


def strips_va(k):
    return AC[k]["kw"] * 1000


def ac_va(k):
    """Cooling: the heat pump + the air handler's blower."""
    return hp_va(k) + blower_va(k)


def heat_va(k):
    """Heating, all of it can run at once: heat pump + backup strips (second stage, not locked out) + blower; + EWH-1 (C)."""
    return hp_va(k) + strips_va(k) + blower_va(k) + EWH.get(k, ("", 0))[1]


def heat_82(k):
    """220.82(C)(3)/(4): heat pump compressor (and blower) at 100 % + 65 % of the supplementary strips (and of EWH-1: fewer than 4 separate units)."""
    return hp_va(k) + blower_va(k) + 0.65 * (strips_va(k) + EWH.get(k, ("", 0))[1])


def fixed_items(k):
    f = FLATS[k]
    return [("Dishwasher", APPL["dw"][1]), ("Microwave / hood", APPL["mw"][1]), ("Water heater", APPL["wh"][1]),
            (f"Bath fans x {f['baths']}", APPL["fan"][1] * f["baths"]), (f"LED anti-fog mirrors x {f['baths']}", APPL["mirror"][1] * f["baths"])]


def rhu(x):
    """Round half up to the whole VA, so the lines shown always add up to the total shown."""
    return math.floor(x + .5)


def standard(k):
    """NEC 220 Part III, one dwelling unit (sizes the flat's own feeder and panel)."""
    f = FLATS[k]; A = AREA[k]; rows = []
    lt = 3 * A; sa = 1500 * f["sa"]; ld = 1500; s = lt + sa + ld
    d1 = rhu(min(s, 3000) + 0.35 * max(0, s - 3000))
    rows += [("General lighting and receptacles, 220.14(J)", f"3 VA x {A:,} sf", lt, None),
             ("Small-appliance circuits, 220.52(A)", f"1,500 VA x {f['sa']} kitchen counter circuits", sa, None),
             ("Laundry circuit, 220.52(B)", "1,500 VA x 1", ld, None),
             ("  Subtotal, demand by Table 220.42", f"3,000 at 100 % + {s - 3000:,} at 35 %", s, d1)]
    fx = fixed_items(k); sfx = sum(v for _n, v in fx); dfx = rhu(0.75 * sfx) if len(fx) >= 4 else sfx
    rows += [("Fixed appliances, 220.53 (4 or more: 75 %)", ", ".join(f"{n} {v:,}" for n, v in fx), sfx, dfx),
             ("Clothes dryer, 220.54", f"nameplate {APPL['dryer'][1]:,} VA (at least 5,000)", APPL["dryer"][1], max(5000, APPL["dryer"][1])),
             ("Range, Table 220.55 Column C", "one range, 12 kW or less: 8 kW", APPL["range"][1], 8000)]
    c, h = rhu(ac_va(k)), rhu(heat_va(k))
    rows.append(("Heating or cooling, larger only, 220.51 + 220.60", f"heat {h:,.0f} (heat pump + {AC[k]['kw']} kW strips + blower{' + EWH-1' if k in EWH else ''}) vs cooling {c:,.0f}", h, max(c, h)))
    tot = d1 + dfx + max(5000, APPL["dryer"][1]) + 8000 + max(c, h)
    return rows, tot


def optional(k):
    """NEC 220.82, one dwelling unit (the method normally used for a dwelling feeder)."""
    f = FLATS[k]; A = AREA[k]
    items = [("3 VA per sf, 220.82(B)(1)", f"3 x {A:,} sf", 3 * A),
             ("Small-appliance and laundry circuits, (B)(2)", f"1,500 x ({f['sa']} + 1)", 1500 * (f["sa"] + 1)),
             ("Range, (B)(3) nameplate", APPL["range"][0], APPL["range"][1]), ("Dryer, (B)(3)", APPL["dryer"][0], APPL["dryer"][1]),
             ("Refrigerator on its own circuit, (B)(3)", "nameplate", APPL["fridge"][1])] + [(n + ", (B)(3)", "nameplate", v) for n, v in fixed_items(k)]
    g = sum(v for _n, _h, v in items); dg = rhu(min(g, 10000) + 0.4 * max(0, g - 10000))
    c = rhu(max(ac_va(k), heat_82(k)))                              # 220.82(C): the largest of (1) cooling 100 % and (3)/(4) heat pump + 65 % strips
    return items, g, dg, c, dg + c


def service():
    """NEC 220.84, optional method for a multifamily dwelling: 3 or more units, each with electric cooking and electric heat and air conditioning.
    Connected load per unit (C)(1) to (5), the larger of the cooling and the fixed electric space heating at nameplate; Table 220.84: 3 units 45 %."""
    per = {}
    for k in FLATS:
        f = FLATS[k]
        per[k] = [("3 VA per sf", 3 * AREA[k]), ("Small-appliance and laundry circuits", 1500 * (f["sa"] + 1)), ("Range", APPL["range"][1]),
                  ("Dryer", APPL["dryer"][1]), ("Refrigerator", APPL["fridge"][1])] + fixed_items(k) + [("Electric heat (larger than cooling), (C)(5)", rhu(max(ac_va(k), heat_va(k))))]
    conn = {k: sum(v for _n, v in it) for k, it in per.items()}
    tot = sum(conn.values()); dem = rhu(0.45 * tot)
    return per, conn, tot, dem


def service_standard():
    """The building service: NEC 220 Part III applied to the whole building (the conservative method, owner's choice)."""
    s = sum(3 * AREA[k] + 1500 * FLATS[k]["sa"] + 1500 for k in FLATS); d1 = 3000 + 0.35 * (s - 3000)
    fx = sum(v for k in FLATS for _n, v in fixed_items(k)); dfx = 0.75 * fx
    dry = 3 * max(5000, APPL["dryer"][1]); rng = 14000; c = sum(max(ac_va(k), heat_va(k)) for k in FLATS)
    d1, dfx, c = rhu(d1), rhu(dfx), rhu(c)
    rows = [("Lighting, small-appliance and laundry, Table 220.42", s, d1), ("Fixed appliances at 75 %", fx, dfx), ("Dryers, Table 220.54 (3 dryers: 100 %)", dry, dry),
            ("Ranges, Table 220.55 Column C (3 ranges: 14 kW)", 3 * APPL["range"][1], rng), ("Electric heat (larger than cooling), 100 %, 220.51, 220.60", c, c)]
    return rows, d1 + dfx + dry + rng + c


# ---------------------------------------------------------------------------------------------- the result used for sizing: the lower legal one
FULL_LOAD = True   # owner (14 Dec 2026): cold snaps run every heat pump and backup heater flat out for days (two weeks last year), so the
                   # feeders, mains and service are sized on the standard method (Part III, heat at 100 %), never the optional ones.


def flat_load(k):
    """(VA, method) for one flat's feeder and main: the standard method (Part III), owner's choice (FULL_LOAD); the optional 220.82
    is still worked out and shown for reference."""
    st, op = standard(k)[1], optional(k)[4]
    if FULL_LOAD: return (st, "Part III")
    return (op, "220.82") if op < st else (st, "Part III")


def service_load():
    """(VA, method) for the building service: the lower of Part III for the whole building and the multifamily optional method 220.84."""
    st, op = service_standard()[1], service()[3]
    if FULL_LOAD: return (st, "Part III")
    return (op, "220.84") if op < st else (st, "Part III")


# ---------------------------------------------------------------------------------------------- conductor sizing tables (copper / aluminum, 75 C column of Table 310.16)
T31016 = [("8", 50, None), ("6", 65, 50), ("4", 85, 65), ("3", 100, 75), ("2", 115, 90), ("1", 130, 100), ("1/0", 150, 120), ("2/0", 175, 135), ("3/0", 200, 155),
          ("4/0", 230, 180), ("250 kcmil", 255, 205), ("300 kcmil", 285, 230), ("350 kcmil", 310, 250), ("400 kcmil", 335, 270), ("500 kcmil", 380, 310), ("600 kcmil", 420, 340), ("750 kcmil", 475, 385)]
T31012 = {100: ("4", "2"), 110: ("3", "1"), 125: ("2", "1/0"), 150: ("1", "2/0"), 175: ("1/0", "3/0"), 200: ("2/0", "4/0"), 225: ("3/0", "250 kcmil")}


def smallest(amps, al=False):
    for s, cu, a in T31016:
        amp = a if al else cu
        if amp and amp >= amps: return s, amp
    return None, None


def next_rating(a, ratings=(100, 110, 125, 150, 175, 200, 225, 250, 300, 350, 400)):
    return next(r for r in ratings if r >= a)


CONDUCTOR_AREA = {"1": .1562, "1/0": .1855, "2/0": .2223, "3/0": .2679, "4/0": .3237, "250 kcmil": .3970, "300 kcmil": .4608, "350 kcmil": .5242,
                  "400 kcmil": .5863, "500 kcmil": .7073, "600 kcmil": .8676, "750 kcmil": 1.0496}                                    # THWN-2 / XHHW-2, sq in (Chapter 9 Table 5)
SCH80_40 = [("1-1/4 in.", .495), ("1-1/2 in.", .684), ("2 in.", 1.150), ("2-1/2 in.", 1.647), ("3 in.", 2.577), ("3-1/2 in.", 3.475), ("4 in.", 4.503)]   # 40 % fill


def conduit(size, al=False, n=3):
    """Smallest Sch 80 PVC conduit for n conductors of a size at 40 % fill (Chapter 9 Tables 1, 4, 5)."""
    a = n * CONDUCTOR_AREA[size]
    return next(c for c, f in SCH80_40 if f >= a)


# ---------------------------------------------------------------------------------------------- available fault current (point-to-point, NEC 110.9, 110.10, 110.24)
R_CU = {"2": .19, "1": .15, "1/0": .12, "2/0": .10, "3/0": .077, "4/0": .062, "250 kcmil": .052, "300 kcmil": .044, "350 kcmil": .038, "400 kcmil": .033, "500 kcmil": .027, "600 kcmil": .023, "750 kcmil": .019}
R_AL = {"2": .31, "1": .25, "1/0": .20, "2/0": .16, "3/0": .13, "4/0": .10, "250 kcmil": .085, "300 kcmil": .071, "350 kcmil": .061, "400 kcmil": .054, "500 kcmil": .043, "600 kcmil": .036, "750 kcmil": .029}
X_PVC = {"2": .045, "1": .046, "1/0": .044, "2/0": .043, "3/0": .042, "4/0": .041, "250 kcmil": .041, "300 kcmil": .041, "350 kcmil": .040, "400 kcmil": .040, "500 kcmil": .039, "600 kcmil": .039, "750 kcmil": .038}   # ohms / 1,000 ft, Ch. 9 Table 9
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
    svc = smallest(service_load()[0] / V)[0]; sec = run(R_CU[svc], X_PVC[svc], S["sec"])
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


MARGIN = 0.90                         # each flat's main and feeder: the calculated load (the lower legal method) is 90 % of it or less
OWNER_MIN = 150                       # owner (14 Dec 2026): every flat at least 150 A, for margin and later additions (covers the standard-method loads too);
                                      # the meter stack must take a 150 A meter-main in each position (230.90(A) Exc. 3: their sum may exceed the service; the calculated load does not)
MAIN = {k: max(OWNER_MIN, next_rating(flat_load(k)[0] / V / MARGIN)) for k in FLATS}
STACK_BUS = 400                       # the 3-position meter stack's bus rating, A


# ---------------------------------------------------------------------------------------------- lighting: lumen method
FIXT = {"R6": ("6 in. LED recessed downlight, 3000 K, damp", 900, 12),
        "FL": ("Bath fan / LED light combo, mid-ceiling", 900, 15),       # UL listed for tub / shower on a GFCI circuit; typical 700-1,150 lm
        "R6W": ("6 in. LED recessed downlight, wet-listed shower trim, 3000 K (over the tub)", 900, 12),   # render note 25: every bath was near half its target
        "WL": ("LED wall light, 3000 K, opal diffuser, damp (stair wells)", 1800, 20)}     # surface wall bracket, light all round its front (half space); 1,800 lm since the 21 Dec stair walls (wider well: 1,600 lm gave 14.7 fc)

# The attic stair (312, owner 20 Dec 2026: it had no light of its own). It climbs in a DOUBLE-HEIGHT WELL open to the attic's stair-hall wing (3D scan):
# flight 1 (5 risers) under the attic's shelf bulkhead, a landing 3'-7" up across the outside wall, then flight 2 (8 risers) over the stair down.
# There is no ceiling over the landing or flight 2 (the dormer's flat ceiling is about 17 ft up): the old layout's three downlights over the well had
# nothing to hang from. Its light: the downlight over flight 1 (flat ceiling) and three LED wall lights on the well's walls, each 7'-0" over the
# treads or landing below it (6'-8" headroom kept, R311.7.2; relamped from the treads with a step stool). Calculated on the treads and landing at
# their own heights. The well's walls above the attic floor line (9'-6 1/2" up) are the attic's: the lights' x / y are those faces.
STAIR_WELL = {(5, "312"): dict(flight1=(21.0, 21.0, 23.75, 24.0), landing=(16.85, 24.0, 23.75, 27.39), flight2=(16.85, 18.8, 20.4, 24.0),
                               land=3.58, top=9.55, ceil=9.55 + 7.68, mid_wall=(20.4, 20.2, 21.0, 24.0))}   # walls flush (render notes 39, 48, 52: 21 Dec 2026)
WALL_LT = {(5, "312"): [dict(tag="WL-1", x=22.7, y=27.39, n=(0.0, -1.0), z=10.58, above=7.0, on="the landing's end (outside) wall, east of the attic window, over the top of flight 1"),
                        dict(tag="WL-2", x=16.85, y=23.2, n=(1.0, 0.0), z=11.5, above=7.0, on="the well's west wall, over the foot of flight 2"),
                        dict(tag="WL-3", x=20.4, y=21.0, n=(-1.0, 0.0), z=14.02, above=7.0, on="the well's east wall, over the upper half of flight 2")]}


# Stair hall 213 (the upper flat's entrance stair, on the middle flat's floor; tour QC 20 Dec 2026): the stair to the upper flat climbs flight A
# (7 risers, west along the outside wall), a landing, then flight B (9 risers, south), and all of it is OPEN to the floor above (the upper flat's
# stair and the attic stair are built over it). The old layout's downlights over the landing and flight B, and the one over flight A's foot, had no
# ceiling to hang from. Its light now: four R6 in the hall's real ceiling (one moved 15 in. off flight A's foot) and two LED wall lights on the
# well's walls, 7'-0" over the landing or tread below (as WL-1 to WL-3). Treads, landing and hall floor are calculated at their own heights.
R4_213 = 8.76 / 16                                     # riser (scan floor to floor 8.76 ft, 16 risers)
S213 = dict(fA=(19.9, 24.7, 24.5, 27.39), land=(16.85, 24.7, 19.9, 27.39), fB=(16.85, 21.63, 19.52, 24.7), zl=7 * R4_213, runB=5.0, riseB=9 * R4_213)


def _z213(x, y):
    a, l_, f = S213["fA"], S213["land"], S213["fB"]
    if a[0] <= x <= a[2] and a[1] <= y <= a[3]: return S213["zl"] * (a[2] - x) / (a[2] - a[0])
    if l_[0] <= x <= l_[2] and l_[1] <= y <= l_[3]: return S213["zl"]
    if f[0] <= x <= f[2] and f[1] <= y <= f[3]: return S213["zl"] + (f[3] - y) / S213["runB"] * S213["riseB"]
    return 0.0


STAIR_WELL[(4, "213")] = dict(whole=True, zf=_z213, ceil=9.75)          # the whole hall is calculated; the well's walls rise past the 8'-9" ceiling
WALL_LT[(4, "213")] = [dict(tag="WL-4", x=19.3, y=27.39, n=(0.0, -1.0), z=round(S213["zl"] + 7.0, 2), above=7.0,
                            on="the landing's end (outside) wall, east of the landing window, over the landing and the top of flight A"),
                       dict(tag="WL-5", x=16.85, y=22.2, n=(1.0, 0.0), z=round(_z213(18.2, 22.2) + 7.0, 2), above=7.0,
                            on="the well's west wall (bath side), over flight B")]


def well_z(fl, no, x, y):
    """Walking surface under (x, y) in a stair well (ft over the level's floor): flight 1, the landing, flight 2 (nosing line)."""
    w = STAIR_WELL[(fl, no)]
    if "zf" in w: return w["zf"](x, y)
    f1 = w["flight1"]
    if f1[0] <= x <= f1[2] and f1[1] <= y < f1[3]: return w["land"] * (y - f1[1]) / (f1[3] - f1[1])
    if y >= w["landing"][1]: return w["land"]
    f2 = w["flight2"]; return w["land"] + (f2[3] - y) / (f2[3] - f2[1]) * (w["top"] - w["land"])


def wall_light(fl, no, x, y):
    return next(w for w in WALL_LT[(fl, no)] if abs(w["x"] - x) < 1e-6 and abs(w["y"] - y) < 1e-6)
MIRROR_LM, MIRROR_CREDIT = 1600, 0.5          # LED mirror light; half counted, since it faces the user rather than the floor
LLF = 0.80                                    # LED lumen depreciation x dirt: maintained light
CU_TAB = [(0, 0.95), (1, 0.88), (2, 0.79), (3, 0.71), (4, 0.64), (5, 0.58), (6, 0.52), (7, 0.47), (8, 0.43), (9, 0.39), (10, 0.36)]
TARGET = {"living": (15, 2.5, "R6"), "bed": (15, 2.5, "R6"), "kitchen": (30, 3.0, "R6"), "bath": (20, 2.5, "FL"), "hall": (15, 0.0, "R6"), "stair": (15, 0.0, "R6"),
          "mech": (20, 3.0, "R6"), "laundry": (30, 3.0, "R6"), "laundrymech": (30, 3.0, "R6")}          # average to stay near (fc); closets: no light (owner)
MIN_FC = {"living": 10, "bed": 10, "hall": 10, "stair": 10, "kitchen": 20, "mech": 10, "laundry": 20, "laundrymech": 20}   # never below (fc); kitchens: on the counters
CAN_OFF = 2.0                                 # kitchen cans: over the counter's front edge, 2 ft out from the wall (in front of the wall cabinets)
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
    return sorted((r for r in b.LV[fl]["rooms"] if not skip(r) and kind(r) in TARGET), key=lambda r: r["no"])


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
STAT_AT = {(4, "208"): ((11.25, 8.95), (12.75, 9.05))}      # statistics label spot, leader dot: mech 208 (its name is next door on E-112 too)
EQ_CLR = (.5, .3)              # ft from a calculation point to tall equipment (a closet-size room that would keep under two points: 0.3)
WALL_CLR = 1.5                # ft from a light's centre to any wall (never on a stud or a wall)
MIRROR_STYLE = (60, 28, 2200)  # the owner's mirror style: 60 x 28 in., about 2,200 lm (comparable listings); sized to each vanity


@lru_cache(None)
def walls_of(fl):
    L = b.LV[fl]
    return unary_union([b.geom(fl)["walls"]] + [b.wshape(x) for x in L["new"] + L["fix"]])


ROOM_ADD = {"213": [(17.05, 21.83, 19.86, 27.19)],      # the stair's landing and upper flight up to the upper flat: in no room of the plan data
            "306": [(9.94, 13.3, 15.0, 17.8)]}           # the open corridor in front of bath 305 and mechanical 307: in no room either
TALL = ("fridge", "range", "wdstack", "furnace", "wh", "twh")       # ("xequip" is equipment being removed: no keep-out)


def stack_of(fl):
    """The new 3 in. drain stack: in the shaft on levels 4 to 6, in the wet wall by the laundry on level 3 (as the plans draw it)."""
    return b.STACK if fl != 3 else (17.68, 8.9)


def room_rects(r):
    return list(r["rects"]) + ROOM_ADD.get(r["no"], [])


def room_poly(r):
    """A room's rectangles as one shape, small gaps between them (an alcove's mouth) closed."""
    P = unary_union([box(*q) for q in room_rects(r)])
    return P.buffer(.6, join_style=2).buffer(-.6, join_style=2).union(P)


@lru_cache(None)
def keepout_of(fl):
    """Where no ceiling light goes: over tall equipment (fridge, range and its hood, stacked washer / dryer, air handler, water heater),
    the drain stack, and the old chimney chase."""
    L = b.LV[fl]; parts = [Point(*stack_of(fl)).buffer(.3)]
    for f in L["fx"]:
        if f[0] not in TALL: continue
        if len(f) == 3: parts.append(Point(f[1], f[2]).buffer(.9))
        elif len(f) >= 5 and all(isinstance(v, (int, float)) for v in f[1:5]): parts.append(box(*f[1:5]))
    if fl in (4, 5): parts.append(box(*b.chase_box(fl)))
    return unary_union(parts).buffer(.3)


@lru_cache(None)
def clear_of(fl):
    """What a light keeps WALL_CLR from: the walls and the closets' bifold openings."""
    L = b.LV[fl]; ln = []
    for d in L["bifolds"]:
        _t, ax_, w, a0, a1 = d[:5]; ln.append(LineString([(a0, w), (a1, w)] if ax_ == "h" else [(w, a0), (w, a1)]).buffer(.05))
    return unary_union([walls_of(fl)] + ln)


def vanity(fl, r):
    return next((f for f in b.LV[fl]["fx"] if f[0] == "van" and any(box(*f[1:5]).intersects(box(*q)) for q in r["rects"])), None)


def mirror_lm(fl, r):
    """The LED mirror's light: the owner's style sized to the vanity (width = vanity, 32 in. high), lumens in proportion to its edge length."""
    v = vanity(fl, r)
    if not v: return 0, 0
    w = round(max(v[3] - v[1], v[4] - v[2]) * 12); W0, H0, L0 = MIRROR_STYLE
    return w, L0 * (w + 32) / (W0 + H0)


@lru_cache(None)
def interior_of(fl):
    """The level's floor as scanned (room outlines plus new floor): a room's real shape is its rectangles cut to this, less its walls."""
    L = b.LV[fl]
    return unary_union([Polygon(r_["pts"]).buffer(0) for r_ in b.geom(fl)["rooms"] if len(r_["pts"]) >= 3] + [box(*f[:4]) for f in L.get("floor", [])]).buffer(.25).buffer(-.25)


@lru_cache(None)
def shape_of(fl, no):
    """A room's open floor: its rectangles inside the scanned walls (an angled bay cuts the corners off), less any wall standing in it,
    less the chase, and less any smaller room drawn inside it (a laundry or pantry in a kitchen: the smaller room keeps the overlap)."""
    L = b.LV[fl]; r = next(x for x in L["rooms"] if x["no"] == no); P = room_poly(r); mine = [box(*q) for q in room_rects(r)]
    for x in L["rooms"]:
        if x is r: continue
        for q_ in room_rects(x):
            bq = box(*q_)
            if bq.intersection(P).area < .3: continue
            big = max((m.area for m in mine if m.intersection(bq).area > .1), default=0)
            if bq.area < big: P = P.difference(bq)
    S = P.intersection(interior_of(fl)).difference(walls_of(fl))
    if fl in (4, 5): S = S.difference(box(*b.chase_box(fl)))
    parts = sorted((g for g in getattr(S, "geoms", [S]) if g.geom_type == "Polygon"), key=lambda g: -g.area)
    parts = parts[:1] + [g for g in parts[1:] if g.area >= 20]                 # the room plus any real alcove; corners outside an angled wall dropped
    return unary_union(parts) if parts else room_poly(r)


def calc_shape(fl, no):
    """The calculated floor: the room's open floor (shape_of), or a stair well's flights and landing (at their own heights)."""
    if (fl, no) in STAIR_WELL and not STAIR_WELL[(fl, no)].get("whole"):
        w = STAIR_WELL[(fl, no)]; return unary_union([box(*w["flight1"]), box(*w["landing"]), box(*w["flight2"])])
    return shape_of(fl, no)


@lru_cache(None)
def calc_points(fl, no):
    """The calculation grid: GRID apart, centered in the room both ways, every point at least 0.5 ft inside the room's real shape. In an
    L-shaped room the grid may shift up to 0.75 ft from the centre of the overall box if that sits it more evenly in the room."""
    S = calc_shape(fl, no); x0, y0, x1, y1 = S.bounds; edge = S.boundary
    L = b.LV[fl]; eq = unary_union([box(*f[1:5]) for f in L["fx"] if f[0] in TALL and f[0] != "twh" and len(f) >= 5 and all(isinstance(v, (int, float)) for v in f[1:5])] +
                                   [Point(f[1], f[2]).buffer(.9) for f in L["fx"] if f[0] in TALL and len(f) == 3])
    hung = unary_union([box(*f[1:5]).buffer(.15) for f in L["fx"] if f[0] == "twh"] or [Point(-99, -99)])   # a wall-hung heater: no point under it (0.15 ft margin)
    G = GRID if S.area >= 25 else 1.0                                 # small rooms: a 1 ft grid

    def axis(a0, a1, sh):
        n = max(1, int(math.floor((a1 - a0 - 1.0) / G + 1e-9)) + 1); s0 = a0 + (a1 - a0 - (n - 1) * G) / 2 + sh * G / GRID
        return [s0 + i * G - G for i in range(n + 2)]
    for clr in EQ_CLR:                                                # points EQ_CLR[0] clear of a fridge, air handler, water heater or stacked W/D
        Pi = S.buffer(-.5, join_style=2).difference(eq.buffer(clr)).difference(hung); best = None      # (and 0.5 ft from walls); a closet-size room: EQ_CLR[1]
        for dx in (0, -.25, .25, -.5, .5, -.75, .75):
            for dy in (0, -.25, .25, -.5, .5, -.75, .75):
                pts = [(x, y) for y in axis(y0, y1, dy) for x in axis(x0, x1, dx) if Pi.contains(Point(x, y))]
                if not pts: continue
                sc = len(pts) + .5 * float(np.mean([min(edge.distance(Point(p_)), 1.0) for p_ in pts])) - .02 * (abs(dx) + abs(dy))
                if best is None or sc > best[0] + 1e-9: best = (sc, pts)
        if best and len(best[1]) >= 2: break
    return best[1] if best else [(S.representative_point().x, S.representative_point().y)]


def counters(fl, r):
    return unary_union([box(*f[1:5]) for f in b.LV[fl]["fx"] if f[0] in ("base", "dw", "sinkbase") and box(*f[1:5]).intersects(room_poly(r))])


def min_vals(fl, r, pts, vals):
    """The values the minimum applies to: a kitchen's points over its counters; every point elsewhere."""
    if kind(r) == "kitchen":
        C = counters(fl, r).buffer(.01); v = [v_ for p_, v_ in zip(pts, vals) if C.contains(Point(p_))]
        if v: return v
    return list(vals)


def meets(fl, r, pts, vals):
    k = kind(r); E = TARGET[k][0]; s = stats(vals)
    return round(s["avg"], 1) >= round(E * .97, 1) and s["avgmin"] <= U_MAX and round(min(min_vals(fl, r, pts, vals)), 1) >= MIN_FC[k]


@lru_cache(None)
def _occluders(fl, no):
    """Walls that stand between parts of a room (a stair's middle wall, the corner of an L): they block direct light. None if the room is clear."""
    from shapely.prepared import prep
    if "mid_wall" in STAIR_WELL.get((fl, no), {}): return prep(box(*STAIR_WELL[(fl, no)]["mid_wall"]).buffer(-.05))       # the wall between the flights
    S = shape_of(fl, no); x0, y0, x1, y1 = S.bounds
    g = walls_of(fl).intersection(box(x0 - .1, y0 - .1, x1 + .1, y1 + .1)).buffer(-.05)
    hull = S.convex_hull.buffer(-.05)
    inner = g.intersection(hull)
    return prep(inner) if not inner.is_empty and inner.area > .02 else None


def pbp(fl, r, lights, credit=0.0):
    """Illuminance (fc) at each calculation point: direct from each light (inverse square and cosine) plus the room's average
    interreflected light, Phi x LLF x rho / (A_surfaces x (1 - rho)). lights: [(x, y, lumens)]."""
    E_, wp, _ft = TARGET[kind(r)]; Hc = ceil_ft(fl, r); h = max(1.0, Hc - wp); P = calc_shape(fl, r["no"]); A = P.area; Pm = P.length
    well = STAIR_WELL.get((fl, r["no"])); Hw = well["ceil"] if well else Hc          # a well: its walls run up to the attic's ceiling (less light comes back)
    As = 2 * A + Pm * Hw; rho = (REFL["ceiling"] * A + REFL["floor"] * A + REFL["wall"] * Pm * Hw) / As
    e_ir = (sum(l_[2] for l_ in lights) + credit) * LLF * rho / (As * (1 - rho))
    pts = calc_points(fl, r["no"]); out = []; occ = _occluders(fl, r["no"])
    for px, py in pts:
        e = 0.0; zp = well_z(fl, r["no"], px, py) if well else 0.0
        for lt_ in lights:
            x, y, l = lt_[:3]; t_ = lt_[3] if len(lt_) > 3 else "R6"
            if t_ == "WL":                                                     # wall light: light into the half space in front of its wall, I = lumens / 2 pi
                w_ = wall_light(fl, r["no"], x, y); sx, sy = x + w_["n"][0] * .25, y + w_["n"][1] * .25; dz = w_["z"] - zp - wp
                if dz <= .1 or (occ is not None and occ.intersects(LineString([(sx, sy), (px, py)]))): continue
                d2 = (px - sx) ** 2 + (py - sy) ** 2 + dz * dz; e += l / (2 * math.pi) * (dz / math.sqrt(d2)) / d2; continue
            if occ is not None and occ.intersects(LineString([(x, y), (px, py)])): continue        # a wall between: no direct light
            hh = (Hc - zp - wp) if well else h                                 # in a well: from the ceiling down to that tread
            if hh <= .1: continue
            d2 = (px - x) ** 2 + (py - y) ** 2 + hh * hh; c = hh / math.sqrt(d2)
            e += l * (N_EXP + 1) / (2 * math.pi) * c ** N_EXP * c / d2
        out.append(e * LLF + e_ir)
    return pts, out


def stats(v):
    v = np.array(v); avg, mx, mn = float(v.mean()), float(v.max()), float(v.min())
    return dict(avg=avg, max=mx, min=mn, avgmin=avg / mn if mn > 0 else float("inf"), maxmin=mx / mn if mn > 0 else float("inf"))


def _push(W, P, p, z, want=None, T=None):
    """Move a light WALL_CLR from every wall (and closet opening), off any keep-out zone T, staying within about 1.5 ft of where the grid
    put it, along its row or column where that works; in a space too narrow the clearance steps down so the light ends up centred."""
    from shapely.ops import nearest_points as _np
    pt = Point(p); want = want or min(WALL_CLR, (min(z[2] - z[0], z[3] - z[1])) / 2 - .05)
    if W.distance(pt) >= want - 1e-6 and P.buffer(1e-6).contains(pt) and (T is None or not T.contains(pt)): return p
    area_ = box(*z).intersection(P); last = None
    if T is not None: area_ = area_.difference(T)
    for w_ in (want, want * .75, want * .5, want * .3):
        free = area_.difference(W.buffer(w_))
        if free.is_empty: continue
        loc = free.intersection(pt.buffer(1.5)); last = last or free
        if loc.is_empty: continue
        q_ = _np(loc, pt)[0]; dg = pt.distance(q_); best = (dg, (q_.x, q_.y)); ax_best = None
        for ln in (LineString([(pt.x - 1.5, pt.y), (pt.x + 1.5, pt.y)]), LineString([(pt.x, pt.y - 1.5), (pt.x, pt.y + 1.5)])):
            g = loc.intersection(ln)
            if g.is_empty: continue
            a_ = _np(g, pt)[0]; da = pt.distance(a_)
            if da <= dg * 1.6 + .3 and (ax_best is None or da < ax_best[0]): ax_best = (da, (a_.x, a_.y))
        return (ax_best or best)[1]
    if last is not None:
        q_ = _np(last, pt)[0]; return (q_.x, q_.y)
    return p


def _align(raw, ls_, W, S, T, want):
    """After the push: a row (or column) whose lights moved unevenly is set to one line again, where every light in it can take it."""
    ls_ = list(ls_)
    def ok(p_):
        pt = Point(p_); return S.contains(pt) and W.distance(pt) >= want * .95 - 1e-6 and (T is None or not T.contains(pt))
    for ax_ in (1, 0):                                             # rows (same raw y), then columns (same raw x)
        groups = {}
        for i, p_ in enumerate(raw): groups.setdefault(round(p_[ax_], 3), []).append(i)
        for idx in groups.values():
            vals = sorted({round(ls_[i][ax_], 3) for i in idx})
            if len(vals) < 2: continue
            best = None
            for v in vals:
                new = [tuple(v if a == ax_ else ls_[i][a] for a in (0, 1)) for i in idx]
                if all(ok(n_) for n_ in new):
                    cost = sum(abs(v - ls_[i][ax_]) for i in idx)
                    if best is None or cost < best[0]: best = (cost, new)
            if best:
                for i, n_ in zip(idx, best[1]): ls_[i] = n_
    return ls_


def _misalign(raw, ls_):
    """How crooked the pushed rows and columns are: the spread of y within each row plus the spread of x within each column."""
    out = 0.0
    for ax_ in (1, 0):
        groups = {}
        for p_, q_ in zip(raw, ls_): groups.setdefault(round(p_[ax_], 3), []).append(q_[ax_])
        out += sum(max(v) - min(v) for v in groups.values())
    return out


def _extent(S, p_, ax_):
    """The room's width through p_ across a row (ax_ = 1: up and down) or across a column (ax_ = 0)."""
    x, y = p_; ln = LineString([(x, y - 60), (x, y + 60)]) if ax_ == 1 else LineString([(x - 60, y), (x + 60, y)])
    g = S.intersection(ln); segs = [g_ for g_ in getattr(g, "geoms", [g]) if g_.length > 0]
    seg = min(segs, key=lambda g_: g_.distance(Point(p_)), default=None)
    return seg.length if seg is not None else 0.0


def even_grid(z, n):
    """At least n lights in a full, even grid over rectangle z: two or more rows across any side of 8 ft or more, every cell filled,
    cells as square as possible (no single row where 2 x 2 fits)."""
    x0, y0, x1, y1 = z; W, H = x1 - x0, y1 - y0; best = None
    cmin = 2 if (n >= 2 and W >= 8) else 1; rmin = 2 if (n >= 2 and H >= 8) else 1
    for c in range(cmin, max(cmin, n) + 1):
        for r_ in range(rmin, max(rmin, n) + 1):
            if c * r_ < n: continue
            key = 0.6 * (c * r_ - n) + abs(math.log((W / c) / (H / r_)))
            if best is None or key < best[0]: best = (key, c, r_)
    _k, c, r_ = best
    return [(x0 + W * (i + 0.5) / c, y0 + H * (j + 0.5) / r_) for j in range(r_) for i in range(c)]


def counter_lines(fl, r):
    """Where a kitchen's cans go: a line CAN_OFF out from the wall along each counter run (over its front edge), runs meeting at a corner joined."""
    import b390_e as e_
    from shapely.geometry import LineString
    runs = e_.counter_runs(fl, r); lines, bands = [], []
    for w, n, ax_, s0, s1, _sink, _fs in runs:
        if ax_ == 1:
            x = w + n[0] * CAN_OFF; lines.append([(x, s0), (x, s1)]); bands.append(box(min(w, x), s0 - 2.5, max(w, x), s1 + 2.5))
        else:
            y = w + n[1] * CAN_OFF; lines.append([(s0, y), (s1, y)]); bands.append(box(s0 - 2.5, min(w, y), s1 + 2.5, max(w, y)))
    segs = []
    for i, ln in enumerate(lines):                                   # stop each line where it meets a run around the corner
        g_ = LineString(ln)
        for j, bd in enumerate(bands):
            if j != i and g_.intersects(bd.buffer(-.01)): g_ = g_.difference(bd)
        segs += [list(q_.coords) for q_ in getattr(g_, "geoms", [g_]) if q_.length >= .5]
    merged = True
    while merged:                                                    # join lines whose ends meet at a corner
        merged = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a_, c_ = segs[i], segs[j]
                for A_, C_ in ((a_, c_), (a_, c_[::-1]), (a_[::-1], c_), (a_[::-1], c_[::-1])):
                    if math.dist(A_[-1], C_[0]) < .4:
                        (p1, p2), (c1, c2) = A_[-2:], C_[:2]
                        if abs(p1[0] - p2[0]) < 1e-6 and abs(c1[1] - c2[1]) < 1e-6: corner = [(p2[0], c1[1])]
                        elif abs(p1[1] - p2[1]) < 1e-6 and abs(c1[0] - c2[0]) < 1e-6: corner = [(c1[0], p2[1])]
                        else: corner = None
                        segs[i] = (A_[:-1] + corner + C_[1:]) if corner else (A_ + C_); del segs[j]; merged = True; break
                if merged: break
            if merged: break
    return [LineString(q_) for q_ in segs]


# Odd-shaped rooms laid out by hand, as a lighting designer would: rows and columns carried through the wing, alcove or stair flight.
# The same calculation checks them (E-003, E-301 to E-304); the generator's check fails the build if one stops meeting its target.
LAYOUT_HAND = {(5, "312"): [(22.37, 21.5)] + [(w["x"], w["y"], "WL") for w in WALL_LT[(5, "312")]],        # downlight over flight 1 (flat ceiling); wall lights in the well
               (3, "107"): [(14.68, 11.25), (18.68, 11.25), (22.68, 11.25), (14.68, 14.5)],         # corridor row lined up with the leg's light
               (3, "102"): [(18.8, 22.9), (18.8, 25.27), (15.77, 18.6), (15.77, 21.93), (15.77, 25.27)],
               (3, "105"): [(21.6, 3.9), (21.6, 5.9), (21.6, 7.9)],
               (4, "202"): [(29.1, 18.7), (24.97, 18.7), (23.6, 14.65), (26.0, 14.65), (23.6, 16.7), (26.0, 16.7)],
               (4, "208"): [(14.31, 9.08), (17.2, 9.127)],             # the east one centred in the 9 in. strip north of the chase, clear of feeder B (x 17.7)
               (5, "307"): [(16.8, 12.3), (19.09, 12.3)],
               (5, "304"): [(27.65, 15.42), (27.65, 18.76), (27.65, 22.09), (27.65, 25.43)],                    # 4 (lumen method)
               (4, "201"): [(21.66, 2.4), (26.83, 2.4), (21.66, 6.0), (26.83, 6.0), (32.0, 6.0), (21.66, 9.6), (26.83, 9.6), (32.0, 9.6)],   # 3 rows; the bay's corner cell left out
               (4, "203"): [(3.44, 21.4), (12.46, 21.4), (3.44, 24.5), (12.46, 24.5), (3.44, 17.0)],
               (4, "213"): [(24.05, 22.7), (28.72, 22.7), (25.3, 25.8), (28.72, 25.8)] + [(w["x"], w["y"], "WL") for w in WALL_LT[(4, "213")]],   # no light over the open well (tour QC)
               (5, "302"): [(2.1, 18.41), (2.1, 25.1), (5.83, 25.1), (4.65, 15.4), (4.65, 19.0), (4.65, 22.6), (8.5, 15.4), (7.94, 23.1)],   # + the north run (pantry out, owner 11 Dec 2026)
               (6, "401"): [(2.93, 10.03), (8.28, 10.03), (2.93, 14.4), (8.28, 14.4), (2.93, 18.77), (8.28, 18.77), (13.7, 18.77), (8.28, 5.1)],   # 3 rows (lumen method: 8)
               (6, "402"): [(24.2, 9.58), (28.9, 9.58), (24.2, 14.09), (28.9, 14.09), (24.2, 18.6), (28.9, 18.6), (22.8, 4.07)]}           # 3 rows (lumen method: 7)
LUMEN_MIN = {(5, "303"), (5, "304"), (4, "201"), (5, "301"), (6, "401"), (6, "402")}     # big rooms: at least the lumen method's count too (owner: the safe side)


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
        items = [("FL", (z[0] + z[2]) / 2, (z[1] + z[3]) / 2)]; credit = mirror_lm(fl, r)[1] * MIRROR_CREDIT      # the fan / light mid-floor (owner)
        # render note 25 (owner, 21 Dec 2026: "is this enough light?"): one fan / light and the mirror gave every bath about half its 20 fc. A wet-listed
        # downlight over the tub, then a 6 in. downlight at the darkest point until the average reaches the target.
        if tub: items.append(("R6W", (tub[1] + tub[3]) / 2, (tub[2] + tub[4]) / 2))
        W = clear_of(fl); S = shape_of(fl, no); T = keepout_of(fl)
        for _it in range(3):
            pts, vals = pbp(fl, r, [(x_, y_, FIXT[t_][1], t_) for t_, x_, y_ in items], credit)
            if round(stats(vals)["avg"], 1) >= round(E_ * .97, 1): break
            for _v, p_ in sorted(zip(vals, pts)):
                q_ = _push(W, S, p_, S.bounds, None, T)
                if min(math.dist(q_, (x_, y_)) for _t, x_, y_ in items) >= 1.8: items.append(("R6", *q_)); break
            else: break
        return tuple(items), credit
    W = clear_of(fl); S = shape_of(fl, no); T = keepout_of(fl)
    if (fl, no) in LAYOUT_HAND: return tuple(((p_[2] if len(p_) > 2 else ft), p_[0], p_[1]) for p_ in LAYOUT_HAND[(fl, no)]), 0.0
    if k == "kitchen": return _kitchen(fl, r, W, S, ft, lm, T), 0.0
    x0, y0, x1, y1 = S.bounds; Wd, Ht = x1 - x0, y1 - y0; best, near = None, None
    keep = unary_union([Polygon(g.exterior) for g in getattr(S, "geoms", [S])])     # a light drops out only where most of its cell is outside the room (an L)
    for c in range(1, 9):                                          # one even grid across the whole room; lights falling outside an L dropped
        for rr in range(1, 9):
            if (Wd >= 8 and c < 2) or (Ht >= 8 and rr < 2): continue      # two rows or more across any side of 8 ft or more
            asp = (Wd / c) / (Ht / rr)
            raw = [(x0 + Wd * (i + .5) / c, y0 + Ht * (j + .5) / rr) for j in range(rr) for i in range(c)]
            cw, ch = Wd / c, Ht / rr
            raw = [p_ for p_ in raw if keep.intersection(box(p_[0] - cw / 2, p_[1] - ch / 2, p_[0] + cw / 2, p_[1] + ch / 2)).area >= .5 * cw * ch]
            if not raw: continue
            ch_ = float(np.median([_extent(S, p_, 1) for p_ in raw])) if rr == 1 else Ht / rr    # a single row: the room's own width there
            cw_ = float(np.median([_extent(S, p_, 0) for p_ in raw])) if c == 1 else Wd / c
            asp = cw_ / max(ch_, .1)
            if not .5 <= asp <= 2.0: continue                          # cells near square: no long thin rows of lights
            want = max(.9, min(WALL_CLR, .5 * min(Wd / c, Ht / rr) - .05))                 # half a cell from a wall is as even as it gets
            if (fl, no) in LUMEN_MIN and len(raw) < math.ceil(geo(fl, r)["need"] / lm): continue          # the lumen method's count at least
            ls_ = _align(raw, [_push(W, S, p_, S.bounds, want, T) for p_ in raw], W, S, T, want); mv_ = [math.dist(p_, q_) for p_, q_ in zip(raw, ls_)]; moved = sum(mv_)
            if max(mv_) > 1.6 or any(math.dist(ls_[i_], ls_[j_]) < max(1.0, min(2.0, .8 * math.dist(raw[i_], raw[j_])))
                                     for i_ in range(len(ls_)) for j_ in range(i_ + 1, len(ls_))): continue   # the grid has to fit the room
            pts, vals = pbp(fl, r, [(*q_, lm) for q_ in ls_]); key = len(ls_) + 1.0 * _misalign(raw, ls_) + .3 * moved + abs(math.log(asp))
            if meets(fl, r, pts, vals):
                if best is None or key < best[0]: best = (key, ls_)
                continue
            if near is None or min(vals) > near[0]: near = (min(vals), ls_)
            if stats(vals)["avg"] >= .8 * E_:                              # close: the grid plus one light where it is darkest, in an alcove or nook
                cells = unary_union([box(p_[0] - cw / 2, p_[1] - ch / 2, p_[0] + cw / 2, p_[1] + ch / 2) for p_ in raw])   # (outside the grid's own cells)
                for _v, p_ in [t_ for t_ in sorted(zip(vals, pts)) if not cells.contains(Point(t_[1]))][:6]:
                    q_ = _push(W, S, p_, S.bounds, want, T)
                    if min(math.dist(q_, o_) for o_ in ls_) < 2.5: continue
                    pts2, vals2 = pbp(fl, r, [(*o_, lm) for o_ in ls_ + [q_]])
                    if meets(fl, r, pts2, vals2):
                        k2 = key + 1.5
                        if best is None or k2 < best[0]: best = (k2, ls_ + [q_])
                        break
    if best: return tuple((ft, x, y) for x, y in best[1]), 0.0
    ls_ = list(near[1])                                            # no plain grid does it: one more light at the darkest point until it does
    for _it in range(12):
        pts, vals = pbp(fl, r, [(*q_, lm) for q_ in ls_])
        if meets(fl, r, pts, vals): break
        for _v, p_ in sorted(zip(vals, pts)):                              # the darkest point whose light lands 1.8 ft or more from every other
            q_ = _push(W, S, p_, S.bounds, None, T)
            if min(math.dist(q_, o_) for o_ in ls_) >= 1.8: ls_.append(q_); break
        else: break
    return tuple((ft, x, y) for x, y in ls_), 0.0


def line_spots(ln, n):
    """n cans along a counter line: one at each inside corner, the rest spread evenly along each stretch, half a space in from a free end."""
    pts = list(ln.coords); corners = pts[1:-1]; L = ln.length
    if not corners: return [(q_.x, q_.y) for q_ in (ln.interpolate((i + .5) / n, normalized=True) for i in range(n))]
    segs = [(pts[i], pts[i + 1], i == 0, i == len(pts) - 2) for i in range(len(pts) - 1)]; k_ = [0] * len(segs)
    space = lambda i: math.dist(segs[i][0], segs[i][1]) / (k_[i] + (.5 if (segs[i][2] or segs[i][3]) else 1.0))
    for _ in range(max(0, n - len(corners))):
        i = max(range(len(segs)), key=space); k_[i] += 1
    out = list(corners)
    for i, (a_, b_, af, bf) in enumerate(segs):
        L = math.dist(a_, b_); sp = space(i)
        ds = [L - sp * j for j in range(1, k_[i] + 1)] if af else [sp * j for j in range(1, k_[i] + 1)]
        out += [(a_[0] + (b_[0] - a_[0]) * d / L, a_[1] + (b_[1] - a_[1]) * d / L) for d in ds]
    return out


def line_start(ln, most=4.5):
    """The fewest cans along a counter line with none more than `most` ft apart."""
    n = max(1, len(ln.coords) - 2)
    while True:
        sp = line_spots(ln, n); pts = list(ln.coords)
        order = sorted(sp, key=lambda q_: ln.project(Point(q_)))
        gaps = [ln.project(Point(order[0]))] + [ln.project(Point(b_)) - ln.project(Point(a_)) for a_, b_ in zip(order, order[1:])] + [ln.length - ln.project(Point(order[-1]))]
        if max(gaps[1:-1] + [0]) <= most + 1e-6 and max(gaps[0], gaps[-1]) <= 2.5 or n > 12: return n
        n += 1


def _kitchen(fl, r, W, S, ft, lm, T=None):
    """Kitchens: cans over the counters' front edge (one at each corner, about 4 ft apart, never closer than 2.5 ft), plus the fewest aisle
    lights in an even grid, each 2 ft or more from every can, that bring the kitchen to its target."""
    lines = counter_lines(fl, r); a_ = aisle(fl, r); C = counters(fl, r).buffer(.01)
    import itertools
    cands, seen = [((1, 1, 1, 1), [])], set()
    for base, ins in itertools.product((a_, S.bounds), itertools.product((0, 1.5, 2.5), repeat=4)):   # the aisle or the whole kitchen, either set in from a counter
        bx = (base[0] + ins[0], base[1] + ins[1], base[2] - ins[2], base[3] - ins[3]); aw, ah = bx[2] - bx[0], bx[3] - bx[1]
        if aw < 1 or ah < 1: continue
        for c in range(1, 5):
            for rr in range(1, 5):
                asp = (aw / c) / (ah / rr)
                if (c > 1 and rr > 1) and not .4 <= asp <= 2.5: continue
                rw = [(bx[0] + aw * (i + .5) / c, bx[1] + ah * (j + .5) / rr) for j in range(rr) for i in range(c)]
                wa = min(WALL_CLR, min(aw, ah) / 2 - .05)
                A = _align(rw, [_push(W, S, p_, bx, None, T) for p_ in rw], W, S, T, max(wa, .9))
                k_ = tuple(sorted((round(x, 1), round(y, 1)) for x, y in A))
                if any(math.dist(A[i_], A[j_]) < 2.2 for i_ in range(len(A)) for j_ in range(i_ + 1, len(A))): continue   # aisle lights 2.2 ft apart or more
                if k_ not in seen: seen.add(k_); cands.append(((aw / c, ah / rr, c, rr), A))
    best = None
    for (cw, ch, c, rr), A in sorted(cands, key=lambda t: len(t[1])):
        if best and len(A) >= best[0]: break
        counts = [line_start(ln) for ln in lines]
        for _it in range(10):
            cans = [_push(W, S, q_, S.bounds, None, T) for ln, n in zip(lines, counts) for q_ in line_spots(ln, n)]
            gap = min((math.dist(p_, q_) for p_ in A for q_ in cans), default=9.0)
            if gap < 2.2: break
            pts, vals = pbp(fl, r, [(*q_, lm) for q_ in cans + A])
            if meets(fl, r, pts, vals):
                key = (len(cans) + len(A), -round(min(gap, 4.0), 1), abs(math.log(cw / ch)))
                if best is None or key < best[:3]: best = (*key, cans + A)
                break
            cv = [(p_, v_) for p_, v_ in zip(pts, vals) if C.contains(Point(p_))]
            if not (cv and round(min(v_ for _p, v_ in cv), 1) < MIN_FC["kitchen"]): break        # the counters are fine: the aisle needs more
            dark = Point(min(cv, key=lambda t: t[1])[0]); j = min(range(len(lines)), key=lambda j_: lines[j_].distance(dark))
            sp = line_spots(lines[j], counts[j] + 1)
            if min((math.dist(a2, b2) for i2, a2 in enumerate(sp) for b2 in sp[i2 + 1:]), default=9) < 2.5: break   # cans no closer than 2.5 ft
            counts[j] += 1
    if best is None:                                               # nothing fits: the counter cans plus the darkest points
        ls_ = [_push(W, S, q_, S.bounds, None, T) for ln in lines for q_ in line_spots(ln, line_start(ln))]
        for _it in range(12):
            pts, vals = pbp(fl, r, [(*q_, lm) for q_ in ls_])
            if meets(fl, r, pts, vals): break
            for _v, p_ in sorted(zip(vals, pts)):
                q_ = _push(W, S, p_, S.bounds, None, T)
                if min(math.dist(q_, o_) for o_ in ls_) >= 1.8: ls_.append(q_); break
            else: break
        return tuple((ft, x, y) for x, y in ls_)
    return tuple((ft, x, y) for x, y in best[3])


def layout(fl, r):
    """Ceiling fixtures in a room [(type, x, y)] and lumens credited from the mirror. The plans and both calculations use this."""
    items, credit = _layout(fl, r["no"])
    return list(items), credit


def calc(fl, r):
    g = geo(fl, r); items, credit = layout(fl, r); cnt = {}
    for t, _x, _y in items: cnt[t] = cnt.get(t, 0) + 1
    pts, vals = pbp(fl, r, [(x, y, FIXT[t][1], t) for t, x, y in items], credit); s = stats(vals)
    lm = sum(FIXT[t][1] for t, _x, _y in items) + credit
    g.update(items=items, cnt=cnt, credit=credit, lm=lm, pts=pts, vals=vals, ach=s["avg"], st=s, Emin=MIN_FC.get(kind(r)),
             cmin=min(min_vals(fl, r, pts, vals)) if kind(r) == "kitchen" else None, w=sum(FIXT[t][2] for t, _x, _y in items) + (40 if credit else 0),
             desc=" + ".join(f"{n} {t}" for t, n in cnt.items()) + (" + mirror" if credit else ""))
    return g


# ---------------------------------------------------------------------------------------------- sheets
def _flat_block(bg, x, y, k):
    """One flat: NEC 220 Part III (standard method) and 220.82 (optional method), item by item with the arithmetic written out."""
    f = FLATS[k]; A = AREA[k]; rows, tot = standard(k)
    lt, sa, ld = 3 * A, 1500 * f["sa"], 1500; s3 = lt + sa + ld; d3 = rhu(min(s3, 3000) + 0.35 * max(0, s3 - 3000))
    fx = fixed_items(k); sfx = sum(v for _n, v in fx); dfx = rhu(0.75 * sfx)
    short = {"Dishwasher": "DW", "Microwave / hood": "MW/hood", "Water heater": "WH"}
    fxt = " + ".join((f"{short[n]} {v:,}" if n in short else (f"{f['baths']} fans {v:,}" if "fans" in n else f"{f['baths']} mirrors {v:,}")) for n, v in fx)
    a = AC[k]; ew = EWH.get(k, ("", 0))[1]; h, c = rhu(heat_va(k)), rhu(ac_va(k))
    bg.text(x, y, f"PANEL {k} · {f['name'].upper()} · {A:,} sf ({AREA_HOW[k]})", fontsize=6.0, fontweight="bold", color=INK, va="center"); y -= .15
    T = [["Standard method, Part III", "Rule and arithmetic", "Load VA", "Demand VA"],
         ["General lighting and receptacles", f"3 VA x {A:,} sf (220.14(J))", f"{lt:,}", ""],
         ["Kitchen small-appliance circuits", f"1,500 VA x {f['sa']} counter circuits (220.52(A))", f"{sa:,}", ""],
         ["Laundry circuit", "1,500 VA x 1 (220.52(B))", f"{ld:,}", ""],
         ["  Lines 1 to 3, Table 220.42", f"{s3:,}: first 3,000 at 100 % + {s3 - 3000:,} at 35 %", "", f"{d3:,.0f}"],
         ["Range (electric)", "Table 220.55 Column C: one range up to 12 kW = 8 kW", f"{APPL['range'][1]:,}", "8,000"],
         ["Clothes dryer (electric)", f"220.54: nameplate {APPL['dryer'][1]:,}, not less than 5,000", f"{APPL['dryer'][1]:,}", f"{max(5000, APPL['dryer'][1]):,}"],
         ["Fixed appliances", fxt + f" = {sfx:,}; 75 % (220.53)", f"{sfx:,}", f"{dfx:,.0f}"],
         ["Heating or cooling, larger only", f"heat (220.51, 100 %): HP {hp_va(k):,.0f} + strips {strips_va(k):,.0f} + blower {blower_va(k):,.0f}" + (f" + EWH-1 {ew:,}" if ew else "")
          + f" = {h:,}; cool {c:,} (220.60)", f"{h:,}", f"{max(c, h):,}"],
         ["TOTAL, standard method", "VA / 240 V", "", f"{tot:,.0f} = {tot / V:,.0f} A"]]
    y = table(bg, x, y, [1.6, 4.25, .62, .95], T, fs=4.6, rh=.132) - .04
    items, g, dg, cc, ot = optional(k)
    T = [["Optional method, 220.82", "Rule and arithmetic", "Load VA", "Demand VA"],
         ["General loads, 220.82(B)", f"3 VA x {A:,} sf + 1,500 x ({f['sa']} + 1) + range, dryer, fridge, DW, MW, WH, fans, mirrors at nameplate", f"{g:,}", ""],
         ["  First 10 kVA 100 %, rest 40 %", f"10,000 + 40 % x {g - 10000:,}", "", f"{dg:,}"],
         ["Heat or cooling, 220.82(C), largest", f"(3) HP {hp_va(k):,.0f} + blower {blower_va(k):,.0f} + 65 % x (strips {strips_va(k):,.0f}" + (f" + EWH-1 {ew:,}" if ew else "")
          + f") = {rhu(heat_82(k)):,}; (1) cool {c:,}", "", f"{cc:,}"],
         ["TOTAL, 220.82", "VA / 240 V", "", f"{ot:,.0f} = {ot / V:,.0f} A"]]
    y = table(bg, x, y, [1.6, 4.25, .62, .95], T, fs=4.6, rh=.132) - .02
    use, how = flat_load(k)
    bg.text(x, y - .07, f"Panel {k}: standard {tot / V:,.0f} A, 220.82 {ot / V:,.0f} A. Sized on {how} (owner: full heat for days): {MAIN[k]} A feeder and main ({use / V / MAIN[k] * 100:.0f} % loaded; covers standard too); panel 200 A, 40 spaces.",
            fontsize=4.9, color=INK, va="center", fontweight="bold"); return y - .25


def load_sheet(pdf):
    srows, stot = service_standard(); per, conn, ctot, dem = service(); use, how = service_load(); sa = use / V
    cu_s, cu_a = smallest(sa); al_s, al_a = smallest(sa, True)
    notes = [("What this sheet does", ["Sizes each flat's panel and feeder, and the", "building's service, by the NEC. Every value", "is worked out in the tables: area x rate,", "nameplate, then the code's demand factor."]),
             ("Method", ["Both the standard method (Part III) and", "the optional methods are worked out:", "220.82 for each flat's feeder, 220.84", "(3 or more units, each with electric",
                         "cooking and electric heat and cooling)", "for the service. The lower legal result", "sizes the equipment. Each main: the", "calculated load is 90 % of it or less."]),
             ("Inputs", ["Areas: measured to the outside faces of", "the walls on the plans (220.11, 220.14(J)).", "Electric range, dryer, water heater", "4,500 W, dishwasher, microwave-hood, bath",
                         "fans, mirrors. All electric heat: heat pump", "(MCA 11.2 A) + air handler strips 5, 5 and", "8 kW + blower (M-001). Upper flat: 1 kW", "heater. Confirm nameplates, then rebuild."])]
    fig, bg, _ = b.bsheet("E-002", "Electrical load calculations", 0, notes, sub="Rear building · all three flats")
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("No scale · on 11 x 17")
    bg.text(0.5, 10.25, "ELECTRICAL LOAD CALCULATIONS · NEC 220 STANDARD AND OPTIONAL METHODS · " + CODE + " · 120/240 V", fontsize=8.6, fontweight="bold", color=INK, va="center")
    y = 9.98
    for k in ("A", "B", "C"):
        y = _flat_block(bg, 0.5, y, k)
    x = 8.6; yy = 10.0
    bg.text(x, yy, "BUILDING SERVICE · PART III, WHOLE BUILDING", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= 0.15
    r2 = [["Item", "Load VA", "Demand VA"]] + [[n, f"{v:,.0f}", f"{d:,.0f}"] for n, v, d in srows] + [["TOTAL, standard method", "", f"{stot:,.0f} = {stot / V:,.0f} A"]]
    yy = table(bg, x, yy, [2.55, 0.55, 0.85], r2, fs=4.6, rh=0.13) - 0.12
    bg.text(x, yy, "BUILDING SERVICE · 220.84 MULTIFAMILY OPTIONAL METHOD", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= 0.15
    r3 = [["Flat: connected load, 220.84(C)(1) to (5)", "VA"]]
    for k in FLATS:
        hc = dict(per[k])["Electric heat (larger than cooling), (C)(5)"]
        r3.append([f"{k}: 3 VA/sf, small-appl. + laundry, range, dryer, fridge, fixed, heat {hc:,}", f"{conn[k]:,}"])
    r3 += [["Total connected", f"{ctot:,}"], ["Table 220.84: 3 units at 45 %", f"{dem:,} = {dem / V:,.0f} A"]]
    yy = table(bg, x, yy, [3.25, 0.7], r3, fs=4.6, rh=0.13) - 0.1
    for t, bold in ((f"Service: standard {stot / V:,.0f} A, 220.84 {dem / V:,.0f} A (reference). Sized on {how} (owner: full heat for days): {sa:,.0f} A.", True),
                    (f"Meter stack bus {STACK_BUS} A: " + (f"{sa:,.0f} A is within it." if sa <= STACK_BUS else f"{sa:,.0f} A is MORE than the bus: a larger stack (cost item)."), True),
                    (f"Meter-mains {' + '.join(str(MAIN[k]) for k in FLATS)} = {sum(MAIN.values())} A " + ("(within the bus)." if sum(MAIN.values()) <= STACK_BUS else "(over the bus: OK, 230.90(A) Exc. 3; 200 A positions)."), False),
                    ("No house loads: everything is on the flats' panels.", False)):
        bg.text(x, yy, t, fontsize=5.0, color=INK, va="center", fontweight="bold" if bold else "normal"); yy -= 0.14
    yy -= 0.08
    bg.text(x, yy, "CONDUCTORS", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= 0.15
    cond = [["Run", "Carries", "Copper", "Aluminum"], ["Service: weatherhead to meters", f"{sa:,.0f} A", f"{cu_s} ({cu_a} A)", f"{al_s} ({al_a} A)"]]
    for mr_ in sorted(set(MAIN.values())):
        ks = ", ".join(k for k in FLATS if MAIN[k] == mr_)
        cond.append([f"Feeder{'s' if len(ks) > 1 else ''} {ks}", f"{mr_} A", f"{T31012[mr_][0]} (310.12)", f"{T31012[mr_][1]} (310.12)"])
    cond += [["Equipment ground in each feeder", "up to 200 A", "6 (250.122)", "4 (250.122)"], ["Grounding electrode conductor", "to the rods", "6 (250.66(A))", "-"]]
    yy = table(bg, x, yy, [1.45, 0.55, 0.72, 0.95], cond, fs=4.6, rh=0.13) - 0.08
    for t in ("Service conductors: Table 310.16, 75 C. The 83 % rule of", "310.12 is for one dwelling's own service or feeder, so it", "applies to the three feeders but not to the building service.",
              f"The meter-main breakers ({' + '.join(str(MAIN[k]) for k in FLATS)} A) add to more than the service", "conductors carry: allowed by 230.90(A) Exc. 3 because the",
              "calculated load is within the conductors' ampacity.",
              "Heat pumps: compressor and strips can run together (no", "lockout): 100 % of both in Part III and 220.84; 220.82(C)(3)", "takes 65 % of the strips. Refrigerator: own circuit, in",
              "neither line of Part III (220.52(A) Exc.); water-pipe bond", "2 AWG Cu (Table 250.102(C)(1)), E-004."):
        bg.text(x, yy, t, fontsize=4.8, color=GREY, va="center"); yy -= 0.125
    bad = b.clarity(fig, None, None, bg); print("E-002 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "E-002", pdf)


def _ok(fl, r, c):
    s = c["st"]; E = c["E"]
    if kind(r) == "bath": return "owner: 1 fan / light" if s["avg"] < E * .97 else "meets"
    return "meets" if meets(fl, r, c["pts"], c["vals"]) else "check"


def light_sheet(pdf):
    """E-003: calculation summary and luminaire schedule, laid out like an ElumTools / AGi32 report."""
    notes = [("Method", ["Point by point: light at every point of a", f"{GRID:g} ft grid (1 ft under 25 sf), direct from", "each luminaire (inverse square and", "cosine laws; walls block it), plus",
                         "the room's reflected light as one average", "(ElumTools / AGi32 compute it point by", "point: rerun there before ordering)."]),
             ("Criteria", ["Average at the target (within 3 %) or", "over; no point below the minimum", "(kitchens: on the counters); average /", "minimum 3 or less. Lights in full, even",
                           "rows, 1.5 ft from walls (centered in stair", "flights and closet-size rooms), none over", "tall equipment or in front of a closet."]),
             ("Before ordering", ["Load the chosen fixtures' IES files in", "ElumTools or AGi32 and rerun: the", "generic wide-beam downlight here is", "for the layout."])]
    fig, bg, _ = b.bsheet("E-003", "Lighting calculation summary", 0, notes, sub="Rear building · all rooms")
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("No scale · on 11 x 17")
    bg.text(0.5, 10.25, "LIGHTING CALCULATIONS · POINT BY POINT · CALCULATION SUMMARY", fontsize=9.5, fontweight="bold", color=INK, va="center")
    rows = [["Label", "Calc type", "Units", "Avg", "Max", "Min", "Avg/Min", "Max/Min", "Target avg/min", "Work plane", "Pts", "Luminaires", "Result"]]
    qty = {}; nm = 0; mir = []
    for fl in (3, 4, 5, 6):
        for r in lit_rooms(fl):
            c = calc(fl, r); s = c["st"]; E, wp, _ft = TARGET[kind(r)]
            for t, n in c["cnt"].items(): qty[t] = qty.get(t, 0) + n
            if c["credit"]: nm += 1; mir.append(mirror_lm(fl, r)[0])
            if _ok(fl, r, c) == "check": raise SystemExit(f"LIGHTING: room {r['no']} no longer meets its target: fix the layout before issuing.")
            rows.append([f"{r['no']} {r['name'].split(' (')[0][:20]}", "Illuminance", "Fc", f"{s['avg']:.1f}", f"{s['max']:.1f}", f"{s['min']:.1f}", f"{s['avgmin']:.2f}", f"{s['maxmin']:.2f}",
                         (f"{E} / -" if c["cmin"] is not None else f"{E} / {c['Emin']}") if c["Emin"] else f"{E} / -", "floor" if wp == 0 else f"{wp:g} ft", f"{len(c['pts'])}", c["desc"], _ok(fl, r, c)])
            if c["cmin"] is not None:
                rows.append([f"   {r['no']} on the counters", "Illuminance", "Fc", "", "", f"{c['cmin']:.1f}", "", "", f"- / {c['Emin']}", "3 ft", "", "",
                             "meets" if c["cmin"] >= c["Emin"] else "check"])
    y = table(bg, .5, 9.98, [1.45, .62, .36, .42, .42, .42, .52, .52, .72, .55, .32, .95, .85], rows, fs=4.5, rh=.148, title="CALCULATION SUMMARY")
    bg.text(.5, y - .14, "Baths: the fan / light combo in the middle, a wet-listed downlight R6W over the tub and, where needed, one more downlight; LED mirror counted at half.",
            fontsize=4.9, color=INK, va="center")
    bg.text(.5, y - .27, "Targets (fc, average / never below): living rooms, bedrooms, halls and stairs 15 / 10; kitchens 30 / 20 on the counters; laundry 30 / 20; mechanical 20 / 10.",
            fontsize=4.9, color=INK, va="center")
    bg.text(.5, y - .40, "Lights in full, even rows (two rows or more across any room 8 ft or wider); kitchens: cans over the counters' front edge, 2 ft from the wall, 4.5 ft apart or less, none over the range, plus an aisle row.",
            fontsize=4.9, color=INK, va="center")
    x = 8.8; yy = 9.98
    ws = sorted(set(mir)); mtxt = ", ".join(f"{w} in." for w in ws)
    sched = [["Label", "Qty", "Description", "Lumens", "LLF", "Watts"],
             ["R6", f"{qty.get('R6', 0)}", "6 in. LED recessed downlight, 3000 K, damp", f"{FIXT['R6'][1]}", f"{LLF:.2f}", f"{FIXT['R6'][2]}"],
             ["R6W", f"{qty.get('R6W', 0)}", "6 in. LED downlight, wet-listed shower trim: over tubs", f"{FIXT['R6W'][1]}", f"{LLF:.2f}", f"{FIXT['R6W'][2]}"],
             ["FL", f"{qty.get('FL', 0)}", "Bath fan / LED light combo, mid-ceiling", f"{FIXT['FL'][1]}", f"{LLF:.2f}", f"{FIXT['FL'][2]}"],
             ["WL", f"{qty.get('WL', 0)}", "LED wall light, opal, 3000 K: stair wells, 7 ft up", f"{FIXT['WL'][1]:,}", f"{LLF:.2f}", f"{FIXT['WL'][2]}"],
             ["M", f"{nm}", f"LED mirror, front + back lit ({mtxt} wide)", "about 1,400-1,700", f"{LLF:.2f}", "about 40"]]
    yy = table(bg, x, yy, [.36, .3, 2.2, .75, .35, .45], sched, fs=4.6, rh=.15, title="LUMINAIRE SCHEDULE") - .2
    for t in ["FL: UL listed for tub / shower use on a GFCI circuit; typical 700 to 1,150 lm.", "M: the owner's style (60 x 28 in., about 2,200 lm, IP44) is too wide for these",
              f"vanities ({mtxt}): the same style sized to each vanity, 32 in. high.", "Exterior wall lights at the entrances are not in the interior calculations."]:
        bg.text(x, yy, t, fontsize=4.8, color=INK, va="center"); yy -= .13
    yy -= .15
    sett = [["Setting", "Value"], ["Calculation grid", f"{GRID:g} ft x {GRID:g} ft (1 ft in rooms under 25 sf), centered, 0.5 ft in from walls"],
            ["Room shape", "as scanned: walls, bays and angled walls cut the grid"], ["Work plane", "2.5 ft rooms; 3.0 ft kitchens, laundry, mech.; floor in halls, stairs"],
            ["Reflectances", f"ceiling {REFL['ceiling']:.0%}, walls {REFL['wall']:.0%}, floor {REFL['floor']:.0%}"], ["Light loss factor", f"{LLF:.2f} (LED depreciation x dirt)"],
            ["Distribution", f"generic wide-beam downlight, I = I0 cos^{N_EXP:g}(angle)"], ["Interreflection", "room average: lumens x LLF x rho / (surface area x (1 - rho))"],
            ["Criteria", f"avg at the target (within 3 %); min as listed (kitchens: counters); avg / min {U_MAX:g} or less"],
            ["Walls", "block direct light; an overlap between rooms goes to the smaller room"],
            ["Stairs", "flights and landings flat at the floor below; stairs 213, 312 (open wells): on treads and landings, wall lights at height"],
            ["Equipment", f"points {EQ_CLR[0]:g} ft clear of tall equipment ({EQ_CLR[1]:g} ft in a closet-size room); no light over it"],
            ["Big rooms", "201, 301, 303, 304, 401, 402: also at least the lumen method's count (owner: the safe side)"]]
    table(bg, x, yy, [1.05, 3.36], sett, fs=4.6, rh=.15, title="CALCULATION SETTINGS")
    bad = b.clarity(fig, None, None, bg); print("E-003 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "E-003", pdf)


def plt_circle(c, r):
    from matplotlib.patches import Circle
    return Circle(c, r, fc="#111", ec="none", zorder=16.6)


def light_plan(pdf, number, fl):
    """E-301 to E-304: each room's calculation points with their values, as ElumTools / AGi32 print them."""
    import b390_e as e_
    L = b.LV[fl]; title = {3: "Lower flat", 4: "Middle flat", 5: "Upper flat main floor", 6: "Attic"}[fl] + ": lighting calculation points"
    notes = [("This sheet", ["Foot-candles at each calculation point", f"on the work plane ({GRID:g} ft grid; 1 ft in rooms", "under 25 sf), with the luminaires as on the", "lighting plan. Summary and settings: E-003."]),
             ("Reading it", ["+ = calculation point and its value.", "By each room number: average,", "minimum and average / minimum.", "Targets: E-003. Baths: one fan / light", "by the owner."])]
    fig, bg, ax = b.bsheet(number, title, fl, notes, sub=f"Rear building · {L['name'].lower()}", view=e_.VIEW[fl])
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text("Scale 1/4 in. = 1 ft on 11 x 17 · values in foot-candles")
    b.draw_base(ax, fl, "trade", labels=False)
    if fl in (4, 5):
        c_ = b.chase_outline(fl); ax.add_patch(_Rect((c_[0], c_[1]), c_[2] - c_[0], c_[3] - c_[1], fill=False, ec="#111", lw=.6, ls=(0, (1.5, 1.5)), zorder=9.4))
    ax.text(*stack_of(fl), "DS", fontsize=2.2, color="#555", ha="center", va="center", zorder=9.7, fontweight="bold")
    rows = [["Room", "Avg", "Max", "Min", "Avg/Min", "Result"]]; cs = []; labs = []
    for r in lit_rooms(fl):
        c = calc(fl, r); s = c["st"]; cs.append((r, c))
        for t, x, y in c["items"]: e_.sym(ax, dict(k="F" if t == "FL" else t, x=x, y=y, n=wall_light(fl, r["no"], x, y)["n"] if t == "WL" else (0, 1)))
        lx, ly = r["lab"]; lab = f"{r['no']}  avg {s['avg']:.1f} / min {s['min']:.1f} / {s['avgmin']:.1f}:1" + (f" · counters min {c['cmin']:.1f}" if c["cmin"] is not None else "")
        labs.append((r, c, ax.text(lx, ly, lab, fontsize=3.0, color="#111", ha="center", va="center", fontweight="bold", zorder=17, path_effects=e_.HALO)))
    fig.canvas.draw(); rend = fig.canvas.get_renderer(); inv = ax.transData.inverted()

    def ext(t_, pad=.05):
        bb = t_.get_window_extent(rend); (u0, v0), (u1, v1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1))
        return box(min(u0, u1) - pad, min(v0, v1) - pad, max(u0, u1) + pad, max(v0, v1) + pad)
    import shapely
    from matplotlib.lines import Line2D
    from matplotlib.patches import Arc as _Arc
    LINES, AREAS = [], []                                          # what the plan already shows: values and labels keep off it
    for a_ in ax.patches + ax.lines:
        z = a_.get_zorder()
        if z < 2: continue                                         # room fills
        try:
            if isinstance(a_, Line2D):
                v_ = a_.get_xydata()
                if len(v_) > 1: LINES.append(LineString(v_).buffer(.03))
                continue
            for pg in a_.get_path().to_polygons(a_.get_transform(), closed_only=not isinstance(a_, _Arc)):
                v_ = inv.transform(pg)
                if len(v_) < 2: continue
                if 3.8 < z < 4.05: continue                                                     # walls: taken whole below
                if z >= 11 and len(v_) >= 3: AREAS.append(Polygon(v_).buffer(.06))             # light symbols, with a margin
                else: LINES.append(LineString(v_).buffer(.03))
        except Exception:
            pass
    AREAS += list(e_.hard_fixtures(fl)); NWT = shapely.STRtree(AREAS)            # (without the walls: for leaders, which may cross one)
    AREAS += [g_ for g_ in getattr(e_.solid(fl), "geoms", [e_.solid(fl)])]
    LT, AT = shapely.STRtree(LINES), shapely.STRtree(AREAS)
    allpts = [p_ for _r, c in cs for p_ in c["pts"]]
    crosses = [box(p_[0] - .13, p_[1] - .13, p_[0] + .13, p_[1] + .13) for _r, c in cs for p_ in c["pts"]]
    busy = unary_union([sym for sym in AREAS if sym.area < 1.0] + crosses)
    walls_ = e_.solid(fl)
    for t_ in ax.texts:                                            # the plan's own small labels (UP, W, D ...) off the lights and points
        if t_.get_text() not in ("UP", "DN", "W", "D", "F", "REF", "DW", "WH", "W/D\nstacked"): continue
        bb = ext(t_, 0)
        if not bb.intersects(busy): continue
        x0_, y0_ = t_.get_position()
        for dx, dy in ((0, .35), (0, -.35), (.35, 0), (-.35, 0), (0, .6), (0, -.6), (.6, 0), (-.6, 0), (.45, .45), (-.45, .45), (.45, -.45), (-.45, -.45), (0, .9), (0, -.9)):
            nb = box(bb.bounds[0] + dx, bb.bounds[1] + dy, bb.bounds[2] + dx, bb.bounds[3] + dy)
            if not nb.intersects(busy) and not nb.intersects(walls_): t_.set_position((x0_ + dx, y0_ + dy)); break
    TX = [ext(t_) for t_ in ax.texts if t_ not in [l_[2] for l_ in labs]]
    def cost(bb, S=None):
        """0 if bb is clear of everything; more for each thing it touches."""
        c_ = 6 * len(AT.query(bb, predicate="intersects")) + 2 * len(LT.query(bb, predicate="intersects")) + 6 * sum(bb.intersects(x_) for x_ in crosses) + \
            6 * sum(bb.intersects(t2) for t2 in TX)
        return c_ + (8 * bb.difference(S).area / max(bb.area, 1e-6) if S is not None else 0)
    for r, c, t_ in labs:                                          # each room's statistics between two rows of points, clear of everything, in the room
        if (fl, r["no"]) in STAT_AT:                               # a crowded closet: a set spot next door, with a leader
            (x2, y2), d_ = STAT_AT[(fl, r["no"])]; t_.set_text(t_.get_text().replace("  avg", "\navg", 1)); t_.set_fontsize(2.7); t_.set_position((x2, y2)); bb = ext(t_)
            e0 = LineString([(x2, y2), d_]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x2, y2)
            ld = LineString([(e0.x, e0.y), d_]); ax.plot(*ld.xy, color="#111", lw=.3, zorder=16.5); ax.add_patch(plt_circle(d_, .06))
            TX.append(bb); TX.append(ld.buffer(.03)); TX.append(Point(d_).buffer(.08)); continue
        lx, ly = r["lab"]; S = calc_shape(fl, r["no"]); rows_y = sorted({round(p_[1], 3) for p_ in c["pts"]}); g_ = GRID if S.area >= 25 else 1.0
        ys = sorted({round(y_ + d_, 3) for y_ in rows_y for d_ in (-g_ / 2, g_ / 2)}, key=lambda y_: abs(y_ - ly))[:8]
        cand = sorted(((dx, y_) for y_ in ys for dx in (0, -.5, .5, -1, 1, -1.5, 1.5, -2, 2, -2.5, 2.5, -3, 3)), key=lambda t: abs(t[0]) + abs(t[1] - ly))
        txt0 = t_.get_text(); best = None
        for txt in (txt0, txt0.replace("  avg", "\navg", 1)):
            t_.set_text(txt)
            for dx, y_ in cand:
                t_.set_position((lx + dx, y_)); bb = ext(t_); h_ = cost(bb, S)
                if best is None or h_ < best[0] - 1e-9: best = (h_, (lx + dx, y_), txt)
                if h_ == 0: break
            if best[0] == 0: break
        if best[0] > 0 and (S.area < 25 or best[0] >= 6):          # a closet-size room (or nothing usable inside): just outside, a short leader
            t_.set_text(txt0); best2 = None; P_ = c["pts"]; W_ = e_.solid(fl)
            dots = [((a_[0] + b2[0]) / 2, (a_[1] + b2[1]) / 2) for i_, a_ in enumerate(P_) for b2 in P_[i_ + 1:] if math.dist(a_, b2) <= 1.05 * g_] + \
                [(p_[0] + dx_, p_[1] + dy_) for p_ in P_ for dx_, dy_ in ((.3, .3), (-.3, .3), (.3, -.3), (-.3, -.3), (.35, 0), (-.35, 0), (0, .35), (0, -.35))]
            dots = [d_ for d_ in dots if S.buffer(-.15).contains(Point(d_)) and cost(Point(d_).buffer(.09)) <= 2]       # clear, or touching one outline

            for txv in (txt0, txt0.replace("  avg", "\navg", 1)):     # on one line; on two only if one line finds no spot
              if best2 is not None: break
              t_.set_text(txv)
              for d_ in dots:                                         # the dot between two of the room's own points
                for r2 in (1.0, 1.3, 1.6, 2.0, 2.4, 2.8, 3.2, 3.6) + ((4.2, 4.8) if txv != txt0 else ()):
                    if best2 is not None and r2 > best2[0]: break
                    for a2 in range(0, 360, 15):
                        x2, y2 = d_[0] + r2 * math.cos(math.radians(a2)), d_[1] + r2 * math.sin(math.radians(a2))
                        t_.set_position((x2, y2)); bb = ext(t_)
                        if cost(bb): continue
                        e0 = LineString([(x2, y2), d_]).intersection(bb.boundary); e0 = e0 if e0.geom_type == "Point" else Point(x2, y2)
                        ld = LineString([(e0.x, e0.y), d_]); ldb = ld.buffer(.02); tip = Point(d_).buffer(.12)
                        if len(NWT.query(ldb, predicate="intersects")) or any(ldb.difference(tip).intersects(x_) for x_ in crosses + TX) or ld.intersection(W_).length > .6:
                            continue
                        sc = r2 + .6 * len(LT.query(ldb, predicate="intersects"))
                        if best2 is None or sc < best2[0]: best2 = (sc, (x2, y2), ld, d_, txv)
            if best2:
                t_.set_text(best2[4]); t_.set_position(best2[1]); ld = best2[2]; d_ = best2[3]
                ax.plot(*ld.xy, color="#111", lw=.3, zorder=16.5); ax.add_patch(plt_circle(d_, .06))
                TX.append(ext(t_)); TX.append(ld.buffer(.03)); TX.append(Point(d_).buffer(.08)); continue
        t_.set_text(best[2]); t_.set_position(best[1]); TX.append(ext(t_))
    for r, c in cs:
        s = c["st"]
        for (px, py), v in zip(c["pts"], c["vals"]):                # a cross at each point, its value beside it where nothing else is
            ax.plot([px - .1, px + .1], [py, py], color="#555", lw=.3, zorder=18); ax.plot([px, px], [py - .1, py + .1], color="#555", lw=.3, zorder=18)
            vt = f"{v:.1f}"; w_ = .085 * len(vt) + .05; best = None
            for oy, ox in ((-.27, 0), (.27, 0), (0, .5), (0, -.5), (-.27, .4), (-.27, -.4), (.27, .4), (.27, -.4), (-.5, 0), (.5, 0), (0, .75), (0, -.75),
                           (-.45, .55), (-.45, -.55), (.45, .55), (.45, -.55), (-.7, 0), (.7, 0)):
                tb = box(px + ox - w_ / 2, py + oy - .085, px + ox + w_ / 2, py + oy + .085)
                dn = min((math.dist((px + ox, py + oy), q_) for q_ in allpts if q_ != (px, py)), default=9)
                h_ = cost(tb) + .5 * math.hypot(ox, oy) + (3 if dn < math.hypot(ox, oy) + .15 else 0)      # nearer its own point than any other
                if best is None or h_ < best[0]: best = (h_, ox, oy, tb)
                if h_ < 1: break
            _h, ox, oy, tb = best
            ax.text(px + ox, py + oy, vt, fontsize=2.5, color="#111", ha="center", va="center", zorder=18, path_effects=e_.HALO); TX.append(tb)
        rows.append([f"{r['no']} {r['name'].split(' (')[0][:14]}", f"{s['avg']:.1f}", f"{s['max']:.1f}", f"{s['min']:.1f}", f"{s['avgmin']:.2f}", _ok(fl, r, c).split(":")[0]])
        if c["cmin"] is not None:
            rows.append([f"   {r['no']} on the counters", "", "", f"{c['cmin']:.1f}", "", "meets" if c["cmin"] >= c["Emin"] else "check"])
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
