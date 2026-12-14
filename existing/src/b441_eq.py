"""441 Baird St electrical: loads, service, panels, feeders, voltage drop and available fault current.

Two dwelling units (IRC): Apt A = first floor + basement (P-1 for the first floor, its own panel SP-B for the basement, each on its own service disconnect at the meter), Apt B = second floor (P-2).
Each apartment its own meter on the south wall; Apt A has two service disconnects at its meter (MB-A1 for P-1, MB-A2 for SP-B), Apt B one (MB-B), beside the basement door, where the meters are today (owner); the utility confirms the
service point. NEC 220 Part III (standard method) for every unit, panel and the service (the conservative method, as 390).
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
APPL = dict(range=("Electric range, 30 in. freestanding", 12000), dryer=("Electric clothes dryer", 5500), dw=("Dishwasher", 1200),
            hood=("Range hood, ducted, fan + light", 360), hoodr=("Range hood, recirculating", 150), fridge=("Refrigerator", 720),
            fan=("Bath fan / light, 80 cfm", 50), efd=("Living-area fan EF-1D, continuous", 30), mirror=("LED mirror, light + anti-fog", 60),
            wh=("Electric water heater, 4,500 W at 240 V", 4500), dh=("Dehumidifier DH-1 (basement storage)", 780))   # wh: WH-1 (P-1), WH-2 (P-2), tenants pay their power (owner); DH-1 on P-1 (owner, 5 Dec): 6.5 A at 120 V
BLOWER = 7.0                                  # A, variable-speed furnace blower (as 390)


def ac(apt):
    s = mq.system("1" if apt == "A" else "2"); mca, br = mq.UNIT["mca"][s["tons"]]
    return dict(tag=f"AC-{1 if apt == 'A' else 2}", tons=s["tons"], mca=mca, mocp=br, cool=rhu(mca * V + BLOWER * 120), heat=rhu((BLOWER + 1.0) * 120))


UNITS = {"A": dict(name="Apt A (first floor + basement)", panel="P-1", sa=4, laundry=2, dryers=2, ranges=2,
                   fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-1", APPL["hood"][1]), ("Hood RH-1B", APPL["hoodr"][1]), ("Water heater WH-1", APPL["wh"][1]),
                          ("Bath fans x 3", 3 * APPL["fan"][1]), ("Fan EF-1D", APPL["efd"][1]), ("Mirrors x 3", 3 * APPL["mirror"][1]),
                          ("Dehumidifier DH-1", APPL["dh"][1])]),
         "B": dict(name="Apt B (second floor)", panel="P-2", sa=2, laundry=1, dryers=1, ranges=1,
                   fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-2", APPL["hood"][1]), ("Water heater WH-2", APPL["wh"][1]),
                          ("Bath fans x 2", 2 * APPL["fan"][1]), ("Mirrors x 2", 2 * APPL["mirror"][1])]),
         "P-1": dict(name="Panel P-1 (Apt A's first floor)", panel="P-1", sa=2, laundry=1, dryers=1, ranges=1,
                     fixed=[("Dishwasher", APPL["dw"][1]), ("Hood RH-1", APPL["hood"][1]), ("Water heater WH-1", APPL["wh"][1]), ("Bath fans x 2", 2 * APPL["fan"][1]),
                            ("Mirrors x 2", 2 * APPL["mirror"][1]), ("Dehumidifier DH-1", APPL["dh"][1])]),
         "SP-B": dict(name="Basement panel SP-B (Apt A, its own service disconnect MB-A2)", panel="SP-B", sa=2, laundry=1, dryers=1, ranges=1,
                      fixed=[("Hood RH-1B", APPL["hoodr"][1]), ("Bath fan EF-1C", APPL["fan"][1]), ("Fan EF-1D", APPL["efd"][1]), ("Mirror", APPL["mirror"][1])])}
RANGE_C = {1: 8000, 2: 11000, 3: 14000, 4: 17000}           # Table 220.55 Column C, ranges of 12 kW or less
DRYER_DF = {1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: .85}          # Table 220.54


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
    rows.append(("Clothes dryers, 220.54 (Table 220.54: 100 %)" if nd > 1 else "Clothes dryer, 220.54", f"{nd} x {APPL['dryer'][1]:,} VA (at least 5,000)", nd * APPL["dryer"][1], dry))
    nr = u["ranges"]; rng = RANGE_C[nr]
    rows.append(("Ranges, Table 220.55 Column C" if nr > 1 else "Range, Table 220.55 Column C", f"{nr} range{'s' if nr > 1 else ''}, 12 kW or less: {rng // 1000} kW", nr * APPL["range"][1], rng))
    hv = 0
    if k in ("A", "B", "P-1"):
        a = ac("A" if k == "P-1" else k); hv = max(a["cool"], a["heat"])
        rows.append(("Cooling or heating, larger only, 220.60", f"cooling {a['cool']:,} ({a['tag']} MCA {a['mca']:g} A x 240 + blower {BLOWER:g} A x 120) vs heat {a['heat']:,}", a["cool"], hv))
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
            ("Cooling (larger than heat), 100 %, 220.60", c, c)]
    return rows, d1 + dfx + dry + rng + c


# ---------------------------------------------------------------------------------------------- mains, feeders, service
LOAD = {k: standard(k)[1] for k in UNITS}
MAIN = {k: next_rating(LOAD[k] / V / MARGIN, (100, 125, 150, 175, 200, 225)) for k in UNITS}
SVC_VA = service_standard()[1]; SVC_A = SVC_VA / V
SVC_COND = smallest(SVC_A)[0]                                  # copper, 75 C (Table 310.16): 310.12 is for one dwelling only
SVC_COND_AL = smallest(SVC_A, al=True)[0]
METER_X = (4.3, 6.9)                                           # the meters: south wall, west of the basement door (owner: where they are today)
EGC = {100: "8", 125: "6", 150: "6", 175: "6", 200: "6", 225: "4"}              # Table 250.122, copper
GEC = "2"                                                                         # Table 250.66: over 3/0 through 350 kcmil Cu (or over 250 through 500 kcmil Al) service conductors; #6 Cu to rods (250.66(A))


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
DEV_VA = {"R": 180, "G": 180, "R6": 12, "R4": 9, "FL": 15 + 50, "M": 60, "EX": 10, "SD": 2, "DB": 10, "BTN": 0, "J": 0, "S": 0, "DATA": 0, "NET": 0, "T": 0}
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
        print(f"{k}: {t:,} VA = {t / V:.1f} A -> main {MAIN[k]} A ({AREA_HOW[k]})")
        for r in rows: print("    ", r)
    rows, t = service_standard(); print(f"service {t:,} VA = {t / V:.1f} A; {SVC_COND} Cu / {SVC_COND_AL} Al"); [print("    ", r) for r in rows]
    for f in feeder_rows(): print(f["tag"], f["main"], f["cu"], f["al"], f["tab"], f"{f['I']:.1f} A {f['L']} ft {f['pct']:.2f} %", "EGC", f["egc"])
    for b in fault_study(): print(f"  {b['name']:24s} {b['top']:8,.0f} A -> {b['need']:,} AIC  ({b['note']})")
    for pn in PANELS:
        s, tot, VA = layout(pn); print(pn, {k_[1]: v for k_, v in s.items()}, {k_: round(v) for k_, v in tot.items()})
