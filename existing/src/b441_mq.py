"""441 Baird St mechanical: room-by-room heating and cooling loads (Manual J method, simplified and written out, as at 390), equipment
(Manual S), whole-house ventilation and room airflow. Every number on sheets MB-002 / MB-003 comes from here.

Geometry: the owner-approved layout (b441_draft.py, draft 14, c66bf4e: walls, rooms, windows, doors), in feet. The drawings' +x is TRUE
WEST and +y is TRUE SOUTH (the house is turned 180 deg from the scan sheets' labels; its grid is about 8 deg off true north): the drawn
y = 0 wall faces north (390, the deck), x = 0 faces east (the first-floor doors, the outside stair), y = 29.95 faces south (Baird St, the
basement door), x = 30.94 faces west. Design conditions, U-values, solar factors and sizing rules are 390's (b390_mq.py), so the two
houses are sized the same way, including the owner's -15 F / 105 F extremes check.

Two systems (2 dwelling units, IRC):
  '1' = Apt A: the first-floor flat + the basement (same unit), air handler AH-1 (downflow) in the first floor's mech. closet over the basement
        (the old W/D + linen spot, M8); ONE zone (owner):
        thermostat T-1 on the first floor (the main floor has priority), the basement set by manual balancing dampers. The basement is
        only the scanned south half: the north half (drawn y < 14.46) is solid ground, not dug (owner), and the first floor's north half
        sits over it (a floor over earth or a sealed void).
  '2' = Apt B: the second-floor flat, air handler AH-2 (upflow) in its mech. closet directly above AH-1's.
All-electric (owner, 14 Dec 2026: the tenants pay every utility, no gas at all): each system is a heat-pump split, an outdoor heat pump HP-n in the
open notch and an indoor air handler AH-n with electric backup (auxiliary / emergency) heat strips sized to the design heat loss at 9 F.
Layout draft 14 (owner, 3 Dec 2026): bath 1 in bedroom 1's north-east corner on both floors; the old bath 1 and the laundry room are part
of one open living / dining / kitchen; a 24 in. washer and vented dryer under the kitchen's south counter."""
import math
import os
import sys
from functools import lru_cache

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b390_mq as M3  # noqa: E402   (390's design conditions and sizing rules: imported, not copied)
import b441_draft as d  # noqa: E402

DES = M3.DES; EXTREME = M3.EXTREME; CAP_105 = M3.CAP_105; MAX_CFM = M3.MAX_CFM
U = dict(M3.U); U["roofn"] = 0.036            # the second floor's NORTH part (no attic, low roof): vented, baffles + R-30 batts in the furred bays (I-001 C2)
CLTD = dict(M3.CLTD); SOLAR = M3.SOLAR; SHGC = M3.SHGC; F_SLAB = M3.F_SLAB
ACH_H, ACH_C = M3.ACH_H, M3.ACH_C
PEOPLE_S, PEOPLE_L, APPL_KIT, APPL_BED, LIGHT_W = M3.PEOPLE_S, M3.PEOPLE_L, M3.APPL_KIT, M3.APPL_BED, M3.LIGHT_W
round_duct, register, sidewall, wall_return, jump, LINESET = M3.round_duct, M3.register, M3.sidewall, M3.wall_return, M3.jump, M3.LINESET

# ---------------------------------------------------------------------------------------------- 441's own assumptions (verify on site)
CEIL = {"B": 7.58, "1": 8.0, "2": 8.0}       # basement 7'-7" (scan); flats 8'-0" assumed (the export's heights are not usable)
WIN_H = {"B": 4.0, "1": 5.0, "2": 5.0}       # window heights (the scan gives widths only); basement: none: the basement has no window (owner)
FOOT = Polygon(d.SHELL["1"])                 # the building's footprint (outside faces); same for both flats
BFOOT = Polygon(d.SHELL["B"])                # the basement: only the scanned south half (drawn y 14.46 to 29.95)
NORTH_Y = 14.46                              # north of this (drawn y < 14.46) the first floor sits over solid ground, not dug (owner)
EL_BASE = 910.0                              # basement floor: its door (south wall, x 0.4 to 3.3) is at grade (photo), LiDAR about EL 910.2
# The fit to the county data (QC M3): a drawn point turned 2.25 deg counter-clockwise, then u = x' - 1.8, v = y' + 10.7, is b390_site's bay
# frame (u west along 390's south roof edge, v from it toward 441); fitted to the county roof outline with a 1 ft eave (IoU 0.93).
FIT_A, FIT_DU, FIT_DV = math.radians(2.25), -1.8, 10.7


def to_bay(x, y):
    xr = x * math.cos(FIT_A) - y * math.sin(FIT_A); yr = x * math.sin(FIT_A) + y * math.cos(FIT_A)
    return xr + FIT_DU, yr + FIT_DV


def from_bay(u, v):
    xr, yr = u - FIT_DU, v - FIT_DV
    return xr * math.cos(FIT_A) + yr * math.sin(FIT_A), -xr * math.sin(FIT_A) + yr * math.cos(FIT_A)


@lru_cache(None)
def ground(x, y):
    """LiDAR ground (ft, NAVD88) at a drawn point."""
    import b390_site as st
    return st.ground(*to_bay(x, y))


def wall_grade(n, shape):
    """Mean LiDAR grade just outside the basement's outside wall a room has on side n (its stretch of that wall)."""
    x0, y0, x1, y1 = shape.bounds
    if n == (0, 1): pts = [(x, 30.5) for x in np.linspace(x0, x1, 7)]
    elif n == (-1, 0): pts = [(-.6, y) for y in np.linspace(y0, y1, 7)]
    elif n == (1, 0): pts = [(31.5, y) for y in np.linspace(y0, y1, 7)]
    else: return None                                                        # the north side: solid ground, all below grade
    return float(np.mean([ground(round(a, 2), round(b, 2)) for a, b in pts]))
SYSTEMS = {"1": dict(levels=("1", "B"), name="Apt A: first-floor flat + basement", short="Apt A", beds=3, baths=3),
           "2": dict(levels=("2",), name="Apt B: second-floor flat", short="Apt B", beds=2, baths=2)}
LEVEL_NAME = {"B": "basement", "1": "first floor", "2": "second floor"}
NOT_SERVED = {"closet", "mech", "storage"}
MERGE = {("1", "Hall"): ("1", "Kitchen"), ("2", "Hall"): ("2", "Kitchen")}    # the hall is open to the kitchen
FAN_CONT = 5                                 # continuous fan rates rounded up to 5 CFM


def rooms(fl):
    """[(name, kind, shape)] of one level for the loads: the layout's rooms, with the open areas given to the room they open into."""
    if fl == "B":
        R = [("Living / kitchen", "living", box(0.33, 14.78, 12.4, 29.62)),
             ("Bedroom", "bed", unary_union([box(12.73, 24.33, 20.23, 29.62), box(20.23, 20.11, 30.61, 29.62)])),
             ("Bath", "bath", box(20.23, 14.78, 27.73, 19.78)),
             ("W/D closet", "closet", box(28.06, 14.78, 30.61, 19.78)),
             ("Storage", "storage", box(12.73, 14.78, 19.9, 24.0))]                 # one room, full size (owner, M8)
        return R
    liv = unary_union([box(*r_) for r_ in d.LIVING])                             # one open room: the old bath 1, the entry and the laundry are part of it
    R = [("Living / dining", "living", liv),
         ("Kitchen", "kitchen", unary_union([box(15.34, 8.0, 30.61, 14.46), box(19.65, 5.42, 30.61, 8.0)])),
         ("Bedroom 1", "bed", unary_union([box(0.33, d.BR1_Y, 12.4, 29.62), box(*d.BR1_LEG)])),       # with its door end, west of bath 1
         ("Bath 1", "bath", box(*d.B1)),                                              # bedroom 1's north-east corner (owner, 3 Dec)
         ("Bedroom 2", "bed", unary_union([box(15.02, 20.11, 27.38, 29.62), box(27.38, 20.11, 30.61, 23.2)])),
         ("Bath 2", "bath", box(d.BATH2_X + d.T / 2, 14.78, 30.61, 19.78)),          # its east wall 5-1/4 in. west (M8)
         ("Hall", "hall", box(12.73, 14.62, 19.9, 19.78)),
         ("Mech. closet", "mech", box(*d.MECH_BOX)),                                                  # M8: F-n and WH-n, over the basement
         ("Wardrobe", "closet", box(12.73, 20.11, 14.69, 29.62)), ("Closet", "closet", box(27.71, 23.36, 30.61, 29.62))]
    return R


def bearing(n):
    """True compass of an outward normal in the drawn frame (+y = south, +x = west)."""
    return {(0, 1): "S", (0, -1): "N", (1, 0): "W", (-1, 0): "E"}[n]


def ext_edges(shape, probe=0.6, foot=None):
    """Outside wall runs of a room: [(length ft, outward normal, bearing)], found by probing past each edge of the room's shape:
    if the point beyond the wall is outside the footprint (the basement's own for the basement: earth beyond), it is an outside wall."""
    foot = FOOT if foot is None else foot
    from shapely.geometry.polygon import orient
    out = {}
    for P in (shape.geoms if hasattr(shape, "geoms") else [shape]):
        c = list(orient(P, 1.0).exterior.coords)
        for a, b_ in zip(c[:-1], c[1:]):
            L = math.dist(a, b_)
            if L < .3: continue
            u = ((b_[0] - a[0]) / L, (b_[1] - a[1]) / L); n = (round(u[1]), round(-u[0]))
            if abs(n[0]) + abs(n[1]) != 1: continue
            k = 0
            for t in [i * .25 + .125 for i in range(int(L / .25))]:
                p = (a[0] + u[0] * t, a[1] + u[1] * t)
                if not foot.contains(Point(p[0] + n[0] * probe, p[1] + n[1] * probe)): k += 1
            if k * .25 >= .5: out[n] = out.get(n, 0.0) + k * .25
    return [(L, n, bearing(n)) for n, L in out.items()]


def layout(fl):
    return d.basement() if fl == "B" else d.flat(fl)


def windows(fl):
    """[(centre x, y, width, height, outward normal)] of one level."""
    out = []
    for _k, axis, w, a0, a1 in layout(fl)["windows"]:
        c = ((a0 + a1) / 2, w) if axis == "h" else (w, (a0 + a1) / 2)
        n = (0, 1 if w > 15 else -1) if axis == "h" else (1 if w > 15 else -1, 0)
        out.append((c[0], c[1], a1 - a0, WIN_H[fl], n))
    return out


ENTRANCES = {"1": ("v", 0.165, 11.34, 13.82), "2": ("h", 0.165, 9.3, 11.7), "B": ("h", 29.785, 0.4, 3.3)}


def room_windows(fl, shape, R):
    out = []
    for cx, cy, w, h, n in windows(fl):
        best = min(R, key=lambda r_: r_[2].distance(Point(cx, cy)))
        if best[2] is shape and shape.distance(Point(cx, cy)) < 1.2: out.append((cx, cy, w, h, n, bearing(n)))
    return out


def room_doors(fl, shape, R):
    axis, w, a0, a1 = ENTRANCES[fl]; c = ((a0 + a1) / 2, w) if axis == "h" else (w, (a0 + a1) / 2)
    best = min(R, key=lambda r_: r_[2].distance(Point(c)))
    if best[2] is not shape: return []
    n = (0, 1 if w > 15 else -1) if axis == "h" else (1 if w > 15 else -1, 0)
    return [((a1 - a0) * 6.67, n)]


def room_load(fl, name, kind, shape, R, C):
    """Heat loss and sensible gain of one room, every surface listed: rows [(item, area, U, heat, cool)]. C: the conditions."""
    A = shape.area; hgt = CEIL[fl]; vol = A * hgt; rows = []
    below = fl == "B"
    wins = room_windows(fl, shape, R); drs = room_doors(fl, shape, R)
    edges = ext_edges(shape, foot=BFOOT if below else FOOT)
    for L, n, br in edges:
        gross = L * hgt; wa = sum(w * h for cx, cy, w, h, nn, bb in wins if nn == n); da = sum(a for a, nn in drs if nn == n)
        net = max(0.0, gross - wa - da)
        if not below:
            rows.append((f"Wall {br}", f"{net:.0f} sf", U["wall"], net * U["wall"] * C["dth"], net * U["wall"] * C["cltd"]["wall"])); continue
        g = wall_grade(n, shape)                                             # the basement: above grade on the south and east (LiDAR)
        up = 0.0 if g is None else min(hgt, max(0.0, EL_BASE + hgt - g))
        a_up = max(0.0, L * up - wa - da); a_dn = max(0.0, net - a_up)
        if a_up > .5: rows.append((f"Wall {br} (above grade)", f"{a_up:.0f} sf", U["wall"], a_up * U["wall"] * C["dth"], a_up * U["wall"] * C["cltd"]["wall"]))
        if a_dn > .5: rows.append((f"Foundation wall {br}", f"{a_dn:.0f} sf", U["stone"], a_dn * U["stone"] * C["dth"], a_dn * U["stone"] * C["cltd"]["stone"]))
    for cx, cy, w, h, n, br in wins:
        a = w * h; rows.append((f"Window {br} {w:.1f} x {h:.1f}", f"{a:.0f} sf", U["window"], a * U["window"] * C["dth"],
                                a * (U["window"] * C["dtc"] + SHGC * SOLAR[br])))
    for a, n in drs:
        rows.append(("Door", f"{a:.0f} sf", U["door"], a * U["door"] * C["dth"], a * U["door"] * C["cltd"]["door"]))
    if fl == "2":                                                            # south part: the attic floor, R-49; north part: the vented low roof, R-30 (I-001)
        a_s = shape.intersection(box(-1, NORTH_Y, 32, 31)).area; a_n = A - a_s
        if a_s > .5: rows.append(("Ceiling (attic above)", f"{a_s:.0f} sf", U["ceil"], a_s * U["ceil"] * C["dth"], a_s * U["ceil"] * C["cltd"]["ceil"]))
        if a_n > .5: rows.append(("Ceiling (low roof above, R-30)", f"{a_n:.0f} sf", U["roofn"], a_n * U["roofn"] * C["dth"], a_n * U["roofn"] * C["cltd"]["roof"]))
    if below:
        per = sum(L for L, n, br in edges)
        if per > 0: rows.append(("Floor on earth (perimeter)", f"{per:.0f} ft", F_SLAB, per * F_SLAB * C["dth"], 0.0))
    if fl == "1":                                                            # the first floor's north half: over solid ground (owner)
        part = shape.intersection(box(0, -1, 31, NORTH_Y))
        per = sum(L for L, n, br in ext_edges(part)) if not part.is_empty and part.area > .5 else 0.0
        if per > 0: rows.append(("Floor over earth (perimeter)", f"{per:.0f} ft", F_SLAB, per * F_SLAB * C["dth"], 0.0))
    exp = sum(float(x[1].split()[0]) for x in rows if x[0].startswith(("Wall", "Foundation", "Window", "Door")))
    return dict(name=name, kind=kind, fl=fl, shape=shape, A=A, hgt=hgt, vol=vol, rows=rows, wins=wins, edges=edges, exp=exp,
                key=(fl, name))


def internal(x):
    k = x["kind"]; s = LIGHT_W * x["A"] * 3.412
    if k in ("kitchen",) or (x["fl"] == "B" and k == "living"): s += APPL_KIT
    if k == "bed": s += APPL_BED
    return s + PEOPLE_S * (1 if k == "bed" or (k == "living" and x["fl"] != "B") else 0)     # beds + 1 people, as the latent count


def conditions(extreme=False):
    if not extreme:
        return dict(dth=DES["t_in_h"] - DES["t_out_h"], dtc=DES["t_out_c"] - DES["t_in_c"], cltd=dict(CLTD), gr=DES["gr"])
    up = EXTREME["t_out_c"] - DES["t_out_c"]
    return dict(dth=DES["t_in_h"] - EXTREME["t_out_h"], dtc=EXTREME["t_out_c"] - DES["t_in_c"], cltd={k: v + up for k, v in CLTD.items()}, gr=EXTREME["gr"])


def floor_area(k):
    """Floor area for ASHRAE 62.2 (outside faces): the flat, plus for Apt A the basement (the scanned south half; the north half is
    solid ground)."""
    return FOOT.area + (BFOOT.area if k == "1" else 0.0)


def vent_rate(area, beds):
    return 0.03 * area + 7.5 * (beds + 1)


def _loads(k, C):
    S = SYSTEMS[k]; rl = []
    for fl in S["levels"]:
        R = rooms(fl)
        for name, kind, shape in R: rl.append(room_load(fl, name, kind, shape, R, C))
    vol = sum(x["vol"] for x in rl); exp_tot = sum(x["exp"] for x in rl) or 1
    inf_h = ACH_H * vol / 60; inf_c = ACH_C * vol / 60; vent = vent_rate(floor_area(k), S["beds"])
    for x in rl:
        sh = x["exp"] / exp_tot
        x["inf_h"] = 1.08 * inf_h * sh * C["dth"]; x["inf_c"] = 1.08 * inf_c * sh * C["dtc"]
        x["vent_h"] = 1.08 * vent * sh * C["dth"]; x["vent_c"] = 1.08 * vent * sh * C["dtc"]
        x["int"] = internal(x)
        x["H"] = sum(r_[3] for r_ in x["rows"]) + x["inf_h"] + x["vent_h"]
        x["C"] = sum(r_[4] for r_ in x["rows"]) + x["inf_c"] + x["vent_c"] + x["int"]
    npeople = S["beds"] + 1
    lat = 0.68 * (inf_c + vent) * C["gr"] + PEOPLE_L * npeople
    H = sum(x["H"] for x in rl); Cs = sum(x["C"] for x in rl)
    return dict(rl=rl, vol=vol, inf_h=inf_h, inf_c=inf_c, vent=vent, lat=lat, H=H, Cs=Cs, Ct=Cs + lat, npeople=npeople)


@lru_cache(None)
def system(k):
    """All loads of one unit, the equipment (Manual S, as 390) and each room's airflow."""
    D = _loads(k, conditions()); X = _loads(k, conditions(True))
    rl = D["rl"]; H, Ct = D["H"], D["Ct"]
    tons_calc = next(t for t in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5) if t * 12000 >= Ct * 0.95)
    tons_min = max(1.5, tons_calc); tons = tons_min
    while CAP_105 * tons * 12000 < 0.9 * X["Ct"]: tons += 0.5
    Hc = H * (DES["t_in_h"] - M3.COLD) / (DES["t_in_h"] - DES["t_out_h"])     # backup heat (owner, 14 Dec 2026): strips alone carry the -15 F loss,
    out = lambda k_: (AMST_KIT[k_][1] if k_ in AMST_KIT else k_) * 3412         # and with the heat pump's 0 F output the -25 F loss (as 390, b390_mq.strip_kw)
    kw = next(k_ for k_ in STRIP_KW if out(k_) >= X["H"] and out(k_) + M3.HP_0F[tons] >= Hc)
    cfm = int(round(min(400 * tons, MAX_CFM) / 25) * 25)
    by = {(x["fl"], x["name"]): x for x in rl}
    for (fs, ns), (fh, nh) in MERGE.items():
        if (fs, ns) in by and (fh, nh) in by: by[(fs, ns)]["via"] = nh; by[(fh, nh)].setdefault("plus", []).append(by[(fs, ns)])
    eff = lambda x, key: x[key] + sum(p[key] for p in x.get("plus", []))
    served = [x for x in rl if x["kind"] not in NOT_SERVED and "via" not in x]
    sH = sum(eff(x, "H") for x in served) or 1; sC = sum(eff(x, "C") for x in served) or 1
    for x in served: x["cfm_raw"] = max(eff(x, "H") / sH, eff(x, "C") / sC)
    tot = sum(x["cfm_raw"] for x in served)
    for x in served: x["cfm_old"] = max(30, int(round(cfm * x["cfm_raw"] / tot / 5) * 5))
    fixed = {}
    while True:
        rest = [x for x in served if id(x) not in fixed]; left = cfm - sum(fixed.values()); tr = sum(x["cfm_raw"] for x in rest) or 1
        low = [x for x in rest if left * x["cfm_raw"] / tr < 30]
        if not low: break
        for x in low: fixed[id(x)] = 30
    share = {id(x): left * x["cfm_raw"] / tr for x in rest}
    for x in rest: x["cfm"] = int(share[id(x)] // 5 * 5)
    for x in sorted(rest, key=lambda x: -(share[id(x)] - x["cfm"]))[:int(round((left - sum(x["cfm"] for x in rest)) / 5))]: x["cfm"] += 5
    for x in served:
        if id(x) in fixed: x["cfm"] = 30
        x["cfm_size"] = max(x["cfm"], x["cfm_old"])
    bsmt = sum(x["cfm"] for x in served if x["fl"] == "B")
    return dict(k=k, rooms=rl, served=served, vol=D["vol"], inf_h=D["inf_h"], inf_c=D["inf_c"], vent=D["vent"], lat=D["lat"], H=H, Cs=D["Cs"], Ct=Ct,
                tons=tons, tons_calc=tons_calc, tons_min=tons_min, kw=kw, ah=air_handler(k, tons, kw), cfm=cfm, shr=D["Cs"] / Ct, npeople=D["npeople"], ext=X, bsmt=bsmt)


def room(k, fl, name):
    return next((x for x in system(k)["rooms"] if x["fl"] == fl and x["name"] == name), None)


# ---------------------------------------------------------------------------------------------- ventilation (IRC M1505.4 / ASHRAE 62.2)
def fans(k):
    """Continuously running fans of a unit and their low-speed rates. Apt B: the whole-house rate shared equally, rounded up to 5 CFM.
    Apt A: the three bath fans at 20 CFM and the basement living-room fan (the basement has no windows: IRC R303.1 exceptions 1 and 2) raised
    to make up the rest, rounded up to 5 CFM."""
    v = system(k)["vent"]
    if k == "1":
        names = ["first-floor bath 1", "first-floor bath 2", "basement bath", "basement living / kitchen"]
        rates = [20, 20, 20]; rates.append(max(20, math.ceil((v - sum(rates)) / FAN_CONT) * FAN_CONT))
    else:
        names = ["bath 1", "bath 2"]; each = math.ceil(v / len(names) / FAN_CONT) * FAN_CONT; rates = [each] * len(names)
    return dict(names=names, rates=rates, each=rates[0], total=sum(rates), need=v)


def ret_grille(cfm):
    """Filter return grille in a wall, W x H in. (14 in. = one stud bay): 300 fpm or less through the filter face."""
    for sz, area in (("14x20", 1.94), ("14x25", 2.43), ("14x30", 2.92), ("20x25", 3.47)):
        if cfm / area <= 300: return sz
    return "2 x 14x30"


def basement_vent():
    """The basement's own 62.2 rate (its one bedroom), against its two fans (EF-1C, EF-1D)."""
    a = BFOOT.area; need = vent_rate(a, 1); f = fans("1")
    return dict(area=a, need=need, have=f["rates"][2] + f["rates"][3])


# ---------------------------------------------------------------------------------------------- the heat pumps (owner, 14 Dec 2026: all-electric, no gas)
# Outdoor: Goodman GLZS4B heat pump, R-32, single stage, TOP discharge, in the open notch behind the kitchens' north (recess) wall, west of the deck
# (the deck stops at 441's north wall line, so there is open sky over them). Cabinet 29 x 29 x 32-1/2 in. for both sizes; MCA 11.2 A, max. fuse
# / breaker 15 A at 240 V; factory charge for 15 ft of line set; liquid 3/8, suction 3/4 in.
UNIT = dict(name="Heat pump, Goodman GLZS4B, R-32, single stage, top discharge", ref="R-32", W=29.0, D=29.0, H=32.5,
            models={1.5: "GLZS4BA1810", 2.0: "GLZS4BA2410"}, mca={1.5: (11.2, 15), 2.0: (11.2, 15)}, rear=12 / 12, gap=18 / 12, above=60 / 12,
            front=24 / 12, charge_ft=15, liquid="3/8", suction="3/4")
STRIP_KW = (5, 8, 10)                        # backup heat sizes offered
# Indoor: an air handler with electric backup heat in each mech. closet in place of the furnace + coil.
#   AWST (wall-mount, upright only, upflow: supply out the top, return at the bottom front, heat strips and a pull-type disconnect built in)
#   where the unit blows UP; AMST (multi-position) where it blows DOWN (Apt A: into the basement plenum), with a field heat kit (its own breaker disconnect).
AWST = {(1.5, 5): ("AWST18SU1305", 28.3, 30), (2.0, 5): ("AWST24SU1305", 28.3, 30), (2.0, 8): ("AWST24SU1308", 41.3, 45), (2.0, 10): ("AWST24SU1310", 53.3, 60),
        (1.5, 8): ("AWST18SU1308", 41.3, 45)}
AMST_KIT = {5: ("HKTSD05X1", 4.8, 30.8, 35), 8: ("HKTSD08X1", 8.0, 47.0, 50), 10: ("HKTSD10X1", 9.6, 56.0, 60)}
AH_FLOW = {"1": "down", "2": "up"}


def air_handler(k, tons, kw):
    """The air handler of system k: model, cabinet (W x D x H in.), heat, electrical (MCA, max. overcurrent at 240 V)."""
    if AH_FLOW[k] == "up":
        m_, mca, mop = AWST[(tons, kw)]
        return dict(tag=f"AH-{k}", kind="AWST", model=m_, kit="built in", kw=kw, kw240=kw, mca=mca, mop=mop, W=20.25, D=16.125, H=36.0, flow="up",
                    fla=2.6, disc="factory pull-type disconnect in the unit", cfm=(520, 845), filt="14 x 18 x 1 in. in its rack",
                    why="upflow: the wall-mount AWST, heat strips and disconnect built in")
    kit, kw2, mca, mop = AMST_KIT[kw]
    return dict(tag=f"AH-{k}", kind="AMST", model="AMST24BU1300" if tons <= 2 else "AMST30BU1300", kit=kit, kw=kw, kw240=kw2, mca=mca, mop=mop, W=17.5625, D=21.0, H=45.0,
                flow="down", fla=4.6, disc="the heat kit's breaker disconnect", cfm=(660, 1100), filt="16 x 20 x 1 in., in the return box on top",
                downkit="DFKE-02", why="downflow: the AWST mounts upright only, so the multi-position AMST with its downflow kit DFKE-02 and a field heat kit")


if __name__ == "__main__":
    for k in SYSTEMS:
        s = system(k)
        print(f"{k}: heat {s['H']:,.0f}  cool S {s['Cs']:,.0f} L {s['lat']:,.0f} T {s['Ct']:,.0f} (SHR {s['shr']:.2f}) -> {s['tons']} ton, {s['ah']['model']} {s['kw']} kW, "
              f"{s['cfm']} CFM, vent {s['vent']:.1f} CFM, vol {s['vol']:.0f}; extremes heat {s['ext']['H']:,.0f} cool {s['ext']['Ct']:,.0f}")
        for x in s["rooms"]:
            print(f"    {x['fl']} {x['name'][:24]:24s} A {x['A']:5.0f} H {x['H']:6.0f} C {x['C']:6.0f} wins {len(x['wins'])} "
                  f"edges {[(round(L, 1), br) for L, n, br in x['edges']]} cfm {x.get('cfm', '-')} {x.get('via', '')}")
        print("   fans", fans(k), "bsmt", s["bsmt"])
    print("basement vent", basement_vent())
