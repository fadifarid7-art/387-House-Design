"""441 Baird St electrical: loads, service, panels, feeders, voltage drop and available fault current.

Two dwelling units (IRC): Apt A = first floor + basement (P-1 for the first floor, its own panel SP-B for the basement, each on its own service disconnect at the meter), Apt B = second floor (P-2).
Each apartment its own meter on the south wall; Apt A has two service disconnects at its meter (MB-A1 for P-1, MB-A2 for SP-B), Apt B one (MB-B), beside the basement door, where the meters are today (owner); the utility confirms the
service point. ALL-ELECTRIC (owner, 14 Dec 2026): heat pumps with electric backup heat, no gas.
Loads (owner, 14 Dec 2026: new calcs): NEC 220 Part III (standard method) for every unit, panel and the service, AND the optional methods the NEC allows:
220.82 for a dwelling unit whose whole load is on ONE set of feeder or service conductors of 100 A or more (Apt B; Apt A has two, MB-A1 to P-1 and MB-A2 to
SP-B, so 220.82(A) does not apply to it and P-1 / SP-B stay on Part III), and 220.85 for the two-unit service (the lesser of Part III or 220.84 for three units,
taken as three units like the larger, Apt A; 220.84(A)(1) also asks that no unit be fed by more than one feeder, which Apt A is). The lower LEGAL result sizes each.
Same style and rules as 390 (b390_eq): MARGIN 0.90, Table 310.12 for each apartment's main feeder, 310.16 75 C otherwise.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b390_eq as e390  # noqa: E402  (tables only)
import b441_draft as d  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_ed as ed  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

V = 240
CODE = "NEC 2020 (confirm the edition Morgantown enforces)"
MARGIN = e390.MARGIN
T31016, T31012, smallest, next_rating, conduit = e390.T31016, e390.T31012, e390.smallest, e390.next_rating, e390.conduit
rhu = e390.rhu

# ---------------------------------------------------------------------------------------------- floor areas, outside dimensions (220.11, 220.14(J))
AREA_LV = {fl: Polygon(d.SHELL[fl]).area for fl in ("B", "1", "2")}
AREA = {"A": math.ceil(AREA_LV["1"] + AREA_LV["B"]), "B": math.ceil(AREA_LV["2"]), "SP-B": math.ceil(AREA_LV["B"]), "P-1": math.ceil(AREA_LV["1"])}
AREA_HOW = {"A": f"first floor {AREA_LV['1']:.1f} + basement {AREA_LV['B']:.1f} sf, rounded up", "B": f"second floor {AREA_LV['2']:.1f} sf, rounded up",
            "SP-B": f"basement {AREA_LV['B']:.1f} sf, rounded up", "P-1": f"first floor {AREA_LV['1']:.1f} sf, rounded up"}

# ---------------------------------------------------------------------------------------------- equipment (typical nameplates; the electrician confirms what is bought)
APPL = dict(range=("Electric range, 30 in. freestanding", 12000), dryer=("Heat-pump dryer, ventless (240 V, 30 A)", 5500), dw=("Dishwasher", 1200),
            hood=("Range hood, ducted, fan + light", 360), hoodr=("Range hood, recirculating", 150), fridge=("Refrigerator", 720),
            fan=("Bath fan / light, 80 cfm", 50), efd=("Living-area fan EF-1D, continuous", 30), mirror=("LED mirror, light + anti-fog", 60),
            wh=("Electric water heater, 4,500 W at 240 V", 4500), dh=("Dehumidifier DH-1 (basement storage)", 780))   # wh: WH-1 (P-1), WH-2 (P-2), tenants pay their power (owner); DH-1 on P-1 (owner, 5 Dec): 6.5 A at 120 V
def ac(apt):
    """Apt A or B's heat pump split (b441_mq): the outdoor unit HP-n at its MCA x 240 V (conservative, as before), the air handler AH-n's blower at its FLA,
    its backup strips at their kW at 240 V. Cooling = HP + blower; heating = HP + blower + strips (a heat pump with supplementary heat counts together, 220.60)."""
    s = mq.system("1" if apt == "A" else "2"); mca, br = mq.UNIT["mca"][s["tons"]]; a = s["ah"]; k = "1" if apt == "A" else "2"
    hp = rhu(mca * V); fan = rhu(a["fla"] * V); strips = rhu(a["kw240"] * 1000)
    return dict(tag=f"HP-{k}", ah=f"AH-{k}", tons=s["tons"], mca=mca, mocp=br, hp=hp, fan=fan, strips=strips, kw=a["kw"], ahm=a,
                cool=hp + fan, heat=hp + fan + strips, opt=hp + fan + rhu(.65 * strips))


# dryers: the first floor's 5.5 kW dryer only (ventless heat pump, owner 20 Dec 2026; 5,500 VA kept until its nameplate is read); the basement's washer / dryer is ONE 120 V ventless combo (owner, 15 Dec 2026) on its 1,500 VA laundry circuit
UNITS = {"A": dict(name="Apt A (first floor + basement)", panel="P-1", sa=4, laundry=2, dryers=1, ranges=2,
                   fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-1", APPL["hood"][1]), ("Hood RH-1B", APPL["hoodr"][1]), ("Water heater WH-1", APPL["wh"][1]),
                          ("Bath fans x 3", 3 * APPL["fan"][1]), ("Fan EF-1D", APPL["efd"][1]), ("Mirrors x 3", 3 * APPL["mirror"][1]),
                          ("Dehumidifier DH-1", APPL["dh"][1])]),
         "B": dict(name="Apt B (second floor)", panel="P-2", sa=2, laundry=1, dryers=1, ranges=1,
                   fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-2", APPL["hood"][1]), ("Water heater WH-2", APPL["wh"][1]),
                          ("Bath fans x 2", 2 * APPL["fan"][1]), ("Mirrors x 2", 2 * APPL["mirror"][1])]),
         "P-1": dict(name="Panel P-1 (Apt A's first floor)", panel="P-1", sa=2, laundry=1, dryers=1, ranges=1,
                     fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-1", APPL["hood"][1]), ("Water heater WH-1", APPL["wh"][1]), ("Bath fans x 2", 2 * APPL["fan"][1]),
                            ("Mirrors x 2", 2 * APPL["mirror"][1]), ("Dehumidifier DH-1", APPL["dh"][1])]),
         "SP-B": dict(name="Basement panel SP-B (Apt A, its own service disconnect MB-A2)", panel="SP-B", sa=2, laundry=1, dryers=0, ranges=1,
                      fixed=[("Hood RH-1B", APPL["hoodr"][1]), ("Bath fan EF-1C", APPL["fan"][1]), ("Fan EF-1D", APPL["efd"][1]), ("Mirror", APPL["mirror"][1])])}
RANGE_C = {1: 8000, 2: 11000, 3: 14000, 4: 17000}           # Table 220.55 Column C, ranges of 12 kW or less
DRYER_DF = {0: 0.0, 1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: .85}          # Table 220.54


def standard(k):
    """NEC 220 Part III for one unit or panel. Returns (rows, total VA); a row is (item, how, connected, demand or None)."""
    u = UNITS[k]; A = AREA[k]; rows = []
    lt, sa, ld = 3 * A, 1500 * u["sa"], 1500 * u["laundry"]; s = lt + sa + ld
    d1 = rhu(min(s, 3000) + 0.35 * max(0, s - 3000))
    rows += [("General lighting and receptacles, 220.14(J)", f"3 VA x {A:,} sf", lt, None),
             ("Small-appliance circuits, 220.52(A)", f"1,500 VA x {u['sa']} kitchen counter circuits", sa, None),
             ("Laundry circuits, 220.52(B)", f"1,500 VA x {u['laundry']}", ld, None),
             ("  Subtotal, demand by Table 220.42", f"3,000 at 100 % + {s - 3000:,} at 35 %", s, d1)]
    fx = u["fixed"]; sfx = sum(v for _n, v in fx); dfx = rhu(0.75 * sfx) if len(fx) >= 4 else sfx
    rows.append(("Fixed appliances, 220.53 (4 or more: 75 %)", ", ".join(f"{n} {v:,}" for n, v in fx), sfx, dfx))
    nd = u["dryers"]; dry = rhu(nd * max(5000, APPL["dryer"][1]) * DRYER_DF[nd])
    if nd: rows.append(("Clothes dryers, 220.54 (Table 220.54: 100 %)" if nd > 1 else "Clothes dryer, 220.54", f"{nd} x {APPL['dryer'][1]:,} VA (at least 5,000)", nd * APPL["dryer"][1], dry))
    else: rows.append(("Clothes dryer, 220.54: none", "ventless 120 V washer / dryer combo on the laundry circuit (counted above)", 0, 0))
    nr = u["ranges"]; rng = RANGE_C[nr]
    rows.append(("Ranges, Table 220.55 Column C" if nr > 1 else "Range, Table 220.55 Column C", f"{nr} range{'s' if nr > 1 else ''}, 12 kW or less: {rng // 1000} kW", nr * APPL["range"][1], rng))
    hv = 0
    if k in ("A", "B", "P-1"):
        a = ac("A" if k == "P-1" else k); hv = max(a["cool"], a["heat"])
        rows.append(("Heating or cooling, larger only, 220.60", f"heat {a['heat']:,} = {a['tag']} {a['hp']:,} (MCA {a['mca']:g} A x 240) + {a['ah']} blower {a['fan']:,} + strips {a['strips']:,} "
                     f"(220.51, 100 %) vs cooling {a['cool']:,}", a["heat"], hv))
    tot = d1 + dfx + dry + rng + hv
    return rows, tot


def service_standard():
    """The building service (both meters on one service): NEC 220 Part III over both apartments."""
    s = sum(3 * AREA[k] + 1500 * UNITS[k]["sa"] + 1500 * UNITS[k]["laundry"] for k in ("A", "B")); d1 = rhu(3000 + 0.35 * (s - 3000))
    fx = sum(v for k in ("A", "B") for _n, v in UNITS[k]["fixed"]); dfx = rhu(0.75 * fx)
    n_d = UNITS["A"]["dryers"] + UNITS["B"]["dryers"]; n_r = UNITS["A"]["ranges"] + UNITS["B"]["ranges"]
    dry = rhu(n_d * max(5000, APPL["dryer"][1]) * DRYER_DF[n_d]); rng = RANGE_C[n_r]; c = sum(max(ac(k)["cool"], ac(k)["heat"]) for k in ("A", "B"))
    rows = [("Lighting, small-appliance and laundry, Table 220.42", s, d1), ("Fixed appliances at 75 %, 220.53", fx, dfx),
            (f"Dryers, Table 220.54 ({n_d} dryers: 100 %)", n_d * APPL["dryer"][1], dry), (f"Ranges, Table 220.55 Column C ({n_r} ranges: {rng // 1000} kW)", n_r * APPL["range"][1], rng),
            ("Heat pumps + backup heat (larger than cooling), 100 %, 220.51 / 220.60", c, c)]
    return rows, d1 + dfx + dry + rng + c


OPT_DF = {3: .45, 4: .45, 5: .45}                            # Table 220.84, 3 to 5 units


def optional(k):
    """NEC 220.82 for one dwelling unit (k = 'A' or 'B'): (B) every general load at nameplate (3 VA / sf, 1,500 VA per small-appliance and laundry circuit,
    appliances fastened in place, the ranges and dryers at nameplate): the first 10 kVA at 100 %, the rest at 40 %; (C) the largest of the heating / cooling
    items: 100 % cooling, or 100 % the heat pump compressor (and its blower) + 65 % of the supplementary heat (220.82(C)(1), (3)). Returns (rows, total VA)."""
    u = UNITS[k]; A = AREA[k]; rows = []
    lt, sa, ld = 3 * A, 1500 * u["sa"], 1500 * u["laundry"]; sfx = sum(v for _n, v in u["fixed"])
    dry = u["dryers"] * APPL["dryer"][1]; rng = u["ranges"] * APPL["range"][1]
    gen = lt + sa + ld + sfx + dry + rng; dg = rhu(10000 + .4 * max(0, gen - 10000))
    rows += [("General lighting and receptacles, 220.82(B)(1)", f"3 VA x {A:,} sf", lt, None),
             ("Small-appliance and laundry, 220.82(B)(2)", f"1,500 VA x {u['sa'] + u['laundry']}", sa + ld, None),
             ("Appliances fastened in place, 220.82(B)(3)", ", ".join(f"{n} {v:,}" for n, v in u["fixed"]), sfx, None),
             ("Ranges and dryers at nameplate, 220.82(B)(3)", f"{u['ranges']} x {APPL['range'][1]:,} + {u['dryers']} x {APPL['dryer'][1]:,}", rng + dry, None),
             ("  General loads, 220.82(B)", f"first 10,000 at 100 % + {gen - 10000:,} at 40 %", gen, dg)]
    a = ac(k); hv = max(a["cool"], a["opt"])
    rows.append(("Heating / cooling, largest, 220.82(C)", f"(3) heat pump {a['hp']:,} + blower {a['fan']:,} + 65 % of strips {a['strips']:,} = {a['opt']:,} vs (1) cooling {a['cool']:,}",
                 a["heat"], hv))
    return rows, dg + hv


def connected_84(k):
    """One unit's connected load as 220.84(C) counts it (the larger of heating or cooling, 100 %)."""
    u = UNITS[k]; a = ac(k)
    return 3 * AREA[k] + 1500 * (u["sa"] + u["laundry"]) + sum(v for _n, v in u["fixed"]) + u["dryers"] * APPL["dryer"][1] + u["ranges"] * APPL["range"][1] + max(a["heat"], a["cool"])


def service_85():
    """220.85: two dwelling units on one service may use the lesser of Part III or 220.84 for THREE identical units; the units differ, so three units like
    the larger (Apt A). 220.84(A)(1) also asks that no unit be supplied by more than one feeder: Apt A has two (MB-A1, MB-A2), so it may not be used here anyway."""
    big = max(("A", "B"), key=connected_84); c = connected_84(big)
    return dict(unit=big, each=c, conn=3 * c, df=OPT_DF[3], va=rhu(3 * c * OPT_DF[3]), legal=False,
                why="220.84(A)(1): Apt A is supplied by two sets of conductors (MB-A1 to P-1, MB-A2 to SP-B)")


OPT_OK = {"A": False, "B": True}                             # 220.82(A): the unit's whole load on one set of conductors (Apt A: two, P-1 and SP-B)
OPT_WHY = {"A": "not allowed: Apt A's load is on two sets of conductors (MB-A1 to P-1, MB-A2 to SP-B); 220.82(A) asks for one",
           "B": "allowed: Apt B's whole load is on feeder FB from MB-B (one set, 100 A or more)"}


def method(k):
    """The legal load that sizes k's main and feeder: ('NEC 220.82' or 'NEC 220 Part III', VA)."""
    st = standard(k)[1]
    if e390.FULL_LOAD: return "NEC 220 Part III (standard)", st       # owner (14 Dec 2026): full heat for days in a cold snap: standard method only (as 390)
    if k in OPT_OK and OPT_OK[k]:
        op = optional(k)[1]
        if op < st: return "NEC 220.82 (optional)", op
    return "NEC 220 Part III (standard)", st


# ---------------------------------------------------------------------------------------------- mains, feeders, service
LOAD = {k: method(k)[1] for k in UNITS}
METHOD = {k: method(k)[0] for k in UNITS}
OWNER_MIN = {"B": 150}                                        # owner (14 Dec 2026): Apt B at least 150 A, for margin and later additions (covers its standard-method load too)
MAIN = {k: max(OWNER_MIN.get(k, 0), next_rating(LOAD[k] / V / MARGIN, (100, 125, 150, 175, 200, 225))) for k in UNITS}
SVC85 = service_85()
SVC_VA = service_standard()[1] if not SVC85["legal"] else min(service_standard()[1], SVC85["va"]); SVC_A = SVC_VA / V
SVC_METHOD = "NEC 220 Part III (standard)" if SVC_VA == service_standard()[1] else "NEC 220.85 / 220.84 (optional)"
SVC_COND = smallest(SVC_A)[0]                                  # copper, 75 C (Table 310.16): 310.12 is for one dwelling only
SVC_COND_AL = smallest(SVC_A, al=True)[0]
METER_X = (4.3, 6.9)                                           # the meters: south wall, west of the basement door (owner: where they are today)
EGC = {100: "8", 125: "6", 150: "6", 175: "6", 200: "6", 225: "4"}              # Table 250.122, copper
GEC = {"250 kcmil": "2", "300 kcmil": "2", "350 kcmil": "2", "400 kcmil": "1/0", "500 kcmil": "1/0"}[SVC_COND]   # Table 250.66 (Cu); #6 Cu to rods (250.66(A))


def feeder_size(k):
    """Main feeders (each apartment's whole load): Table 310.12 (83 %). SP-B: Table 310.16, 75 C (SER cable not in insulation)."""
    m = MAIN[k]
    if k in ("A", "B"): return T31012[m][0], T31012[m][1], "Table 310.12"
    cu, _a = smallest(m); al, _b = smallest(m, al=True); return cu, al, "Table 310.16, 75 C"


# routes (ft, with 10 % slack and the verticals), from the plan positions
FEEDERS = {
    "FA": dict(frm="Service disconnect MB-A1 (south wall)", to="P-1 (first-floor hall)", k="P-1", L=35,
               route="through the wall beside the basement door, on the basement ceiling to the storage wall and along it, up into the hall wall behind P-1"),
    "FB": dict(frm="Meter-main MB-B (south wall)", to="P-2 (second-floor living)", k="B", L=70,
               route="basement ceiling to the old chimney's place, up behind the wardrobes through both floors (firestopped at the 1-hr floor), "
                     "across the attic, down the east wall to P-2"),
    "FS": dict(frm="Service disconnect MB-A2, 100 A (south wall)", to="SP-B (basement, south wall)", k="SP-B", L=10,
               route="from MB-A2 straight through the south wall behind the meters and down to SP-B just inside the entrance; it never touches P-1"),
}
CM = {"14": 4110, "12": 6530, "10": 10380, "8": 16510, "6": 26240, "4": 41740, "3": 52620, "2": 66360, "1": 83690, "1/0": 105600, "2/0": 133100,
      "3/0": 167800, "4/0": 211600, "250 kcmil": 250000, "300 kcmil": 300000}


def vdrop(I, L, size, al=False):
    v = 2 * (21.2 if al else 12.9) * I * L / CM[size]; return v, 100 * v / V


def feeder_rows():
    out = []
    for f, x in FEEDERS.items():
        cu, al, tab = feeder_size(x["k"]); I = LOAD[x["k"]] / V; v, pct = vdrop(I, x["L"], cu)
        out.append(dict(tag=f, **x, main=MAIN[x["k"]], cu=cu, al=al, tab=tab, I=I, v=v, pct=pct, egc=EGC[MAIN[x["k"]]]))
    return out


# ---------------------------------------------------------------------------------------------- available fault current (110.9, 110.10, 110.24)
R_CU, R_AL, X_PVC = e390.R_CU, e390.R_AL, e390.X_PVC
R_CU.update({"3": .25, "4": .31, "6": .49, "8": .78}); X_PVC.update({"3": .048, "4": .048, "6": .051, "8": .052})
SOURCE = dict(kva=100, z=1.5, tol=.9, xr=2.0, drop=("4/0", 40), sec=15)   # assumed utility transformer and drop until the utility gives its figure
RATINGS = e390.RATINGS


def fault_study():
    S = SOURCE; zb = 240 ** 2 / (S["kva"] * 1000); zt = zb * S["z"] / 100 * S["tol"]
    rt = zt / math.sqrt(1 + S["xr"] ** 2); ZT = complex(rt, rt * S["xr"])
    def run(r, x, L): return complex(2 * L * r / 1000, 2 * L * x / 1000)
    drop = run(R_AL[S["drop"][0]], .030, S["drop"][1]); sec = run(R_CU[SVC_COND], X_PVC[SVC_COND], S["sec"])
    buses = []; zs = drop + sec
    def bus(name, z_up, note):
        ill, iln = 240 / abs(ZT + z_up), 120 / abs(ZT / 3 + z_up); top = max(ill, iln)
        buses.append(dict(name=name, z=abs(ZT + z_up), ill=ill, iln=iln, top=top, need=next(r for r in RATINGS if r >= top / 0.9), note=note)); return z_up
    bus("Transformer terminals", 0, f"{S['kva']} kVA, {S['z']} % Z (assumed)")
    bus("Service disconnects MB-A1, MB-A2, MB-B", zs, f"drop {S['drop'][1]} ft {S['drop'][0]} Al + {S['sec']} ft {SVC_COND} Cu")
    F = {f["tag"]: f for f in feeder_rows()}
    za = bus("Panel P-1", zs + run(R_CU[F["FA"]["cu"]], X_PVC[F["FA"]["cu"]], F["FA"]["L"]), f"+ {F['FA']['L']} ft {F['FA']['cu']} Cu (FA)")
    bus("Panel SP-B", zs + run(R_CU[F["FS"]["cu"]], X_PVC[F["FS"]["cu"]], F["FS"]["L"]), f"+ {F['FS']['L']} ft {F['FS']['cu']} Cu (FS, from MB-A2)")
    bus("Panel P-2", zs + run(R_CU[F["FB"]["cu"]], X_PVC[F["FB"]["cu"]], F["FB"]["L"]), f"+ {F['FB']['L']} ft {F['FB']['cu']} Cu (FB)")
    return buses


# ---------------------------------------------------------------------------------------------- circuit loads from the devices, and the panel layouts
DEV_VA = {"R": 180, "G": 180, "R6": 12, "R4": 9, "R6H": 24, "R6W": 15, "FL": 15 + 50, "M": 60, "EX": 10, "SD": 2, "DB": 10, "BTN": 0, "J": 0, "S": 0, "DATA": 0, "NET": 0, "T": 0}
PANELS = {"P-1": dict(bus=200, main=None, spaces=40, apt="A", fed="FA"), "SP-B": dict(bus=100, main=100, spaces=20, apt="A", fed="FS"),
          "P-2": dict(bus=200, main=None, spaces=40, apt="B", fed="FB")}


_CL = {}


def circuit_loads():
    """VA of each circuit: set ones (counters, appliances) or the sum of its devices (receptacles 180 VA each, 220.14(I))."""
    if _CL: return _CL
    if not ed.CKT or not any(ed.DEV.values()): ed.build()
    out = _CL
    for key, c in ed.CKT.items():
        if c["va"] is not None: out[key] = c["va"]; continue
        out[key] = sum(DEV_VA.get(x["k"], 0) for fl in ed.LEVELS for x in ed.DEV[fl] if x["ckt"] == key)
    return out


_LAY = {}


def layout(pn):
    if pn not in _LAY: _LAY[pn] = _layout(pn)
    return _LAY[pn]


def _layout(pn):
    """Slots: 1-pole circuits and 2-pole loads placed to balance the legs. Returns ({ckt key: (slot, slot2 or None)}, VA per leg)."""
    VA = circuit_loads(); cs = [c for k, c in ed.CKT.items() if c["panel"] == pn]
    PANELS["P-1"]["main"] = MAIN["P-1"]; PANELS["P-2"]["main"] = MAIN["B"]
    leg = lambda n: "A" if ((n - 1) // 2) % 2 == 0 else "B"
    nxt = 1; slots = {}; tot = {"A": 0.0, "B": 0.0}
    order = sorted(cs, key=lambda c: (-c["poles"], 0 if c["cls"] in ("Range", "Dryer", "HVAC", "Feeder") else 1))
    two = [c for c in order if c["poles"] == 2]; one = [c for c in order if c["poles"] == 1]
    free_l = [n for n in range(1, PANELS[pn]["spaces"] + 1, 2)]; free_r = [n for n in range(2, PANELS[pn]["spaces"] + 1, 2)]
    side = 0
    for c in two:
        col = free_l if side == 0 else free_r; a = col.pop(0); b = col.pop(0); side ^= 1
        slots[(pn, c["key"])] = (a, b); v = VA[(pn, c["key"])]; tot[leg(a)] += v / 2; tot[leg(b)] += v / 2
    for c in sorted(one, key=lambda c: -VA[(pn, c["key"])]):
        cand = [col[0] for col in (free_l, free_r) if col]
        a = min(cand, key=lambda n: (tot[leg(n)], n)); (free_l if a % 2 else free_r).remove(a)
        slots[(pn, c["key"])] = (a, None); tot[leg(a)] += VA[(pn, c["key"])]
    return slots, tot, VA


def tag(key):
    """The circuit tag on the plans: panel number - slot (P1-7, SB-3, P2-12)."""
    pn = key[0]; s, s2 = layout(pn)[0][key]
    p = {"P-1": "P1", "P-2": "P2", "SP-B": "SB"}[pn]
    return f"{p}-{s}" + (f",{s2}" if s2 else "")


if __name__ == "__main__":
    for k in UNITS:
        rows, t = standard(k)
        print(f"{k}: standard {t:,} VA = {t / V:.1f} A" + (f"; optional {optional(k)[1]:,} VA = {optional(k)[1] / V:.1f} A ({'legal' if OPT_OK[k] else 'not legal'})" if k in OPT_OK else "")
              + f" -> {METHOD[k]}, main {MAIN[k]} A ({AREA_HOW[k]})")
        for r in rows: print("    ", r)
        if k in OPT_OK:
            for r in optional(k)[0]: print("     opt", r)
    print("220.85:", SVC85)
    rows, t = service_standard(); print(f"service {t:,} VA = {t / V:.1f} A; {SVC_COND} Cu / {SVC_COND_AL} Al"); [print("    ", r) for r in rows]
    for f in feeder_rows(): print(f["tag"], f["main"], f["cu"], f["al"], f["tab"], f"{f['I']:.1f} A {f['L']} ft {f['pct']:.2f} %", "EGC", f["egc"])
    for b in fault_study(): print(f"  {b['name']:24s} {b['top']:8,.0f} A -> {b['need']:,} AIC  ({b['note']})")
    for pn in PANELS:
        s, tot, VA = layout(pn); print(pn, {k_[1]: v for k_, v in s.items()}, {k_: round(v) for k_, v in tot.items()})
