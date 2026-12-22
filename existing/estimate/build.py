"""Material list workbook for 441 Baird St and 390 Forest Ave.
python3 build.py <out.xlsx>
Inputs: catalog.py (items), qty.py (quantities per house), prices_*.json (offers found by web search, Dec 2026)."""
import json, os, sys, re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.chart import BarChart, Reference
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import catalog, qty
OUT = sys.argv[1]
MARGIN = 0.15                                   # default: an online price must beat the stores by this much (input on Summary)

# ------------------------------------------------------------------ offers
P = {}; LOCAL = []; MEN = None
for g in ("mech", "plumb", "elec", "ida", "fin", "costco"):
    f = os.path.join(HERE, f"prices_{g}.json")
    if not os.path.exists(f): continue
    d = json.load(open(f))
    for it in d.get("items", []):
        P.setdefault(it["id"], {"offers": [], "notes": ""})
        P[it["id"]]["offers"] += it.get("offers") or []
        if it.get("notes"): P[it["id"]]["notes"] = (P[it["id"]]["notes"] + " " + it["notes"]).strip()
    LOCAL += d.get("local_suppliers", []) or []
    MEN = MEN or d.get("menards")
# offers found after the first round (owner's relaxed specs, 12 Dec 2026)
EXTRA = json.load(open(os.path.join(HERE, "extra_offers.json")))
for k, v in EXTRA.items():
    P.setdefault(k, {"offers": [], "notes": ""})["offers"] += [dict(o, found=True, usable=True) for o in v]
LOCALKEY = ("ferguson", "koval", "local", "84 lumber", "preferred surfaces", "air service", "state electric", "mayer", "ced ", "hughart", "sherwin", "daikin dealer", "floor & decor")
def kind(s):
    t = (s or "").lower()
    if "/" in t and ("home depot" in t or "lowe" in t): return None
    for k, n in (("home depot", "Home Depot"), ("lowe", "Lowe's"), ("menard", "Menards"), ("amazon", "Amazon"), ("costco", "Costco")):
        if k in t: return n
    if any(k in t for k in LOCALKEY): return "Local"
    return "Online"
def ppu(o):
    for k in ("price_per_unit", "price"):
        v = o.get(k)
        if isinstance(v, (int, float)) and v > 0: return float(v)
    return None
SKIP = {"A08": lambda o: "DLHC5502" not in (o.get("product") or ""), "A09": lambda o: "KSTK4" not in (o.get("product") or ""), "A06": lambda o: "DV25B6800" not in (o.get("product") or ""), "F02": lambda o: True, "F03": lambda o: True, "D03": lambda o: True,
        "E12": lambda o: "250 ft" not in (o.get("product") or ""), "E30": lambda o: "250 ft" not in (o.get("product") or ""),
        "E34": lambda o: "125 ft" not in (o.get("product") or ""),
        "F01": lambda o: "cedar point" not in (o.get("product") or "").lower(),
        "P01": lambda o: "electric" not in ((o.get("product") or "") + " " + (o.get("model") or "")).lower(),
        "P06": lambda o: "82603" not in (o.get("product") or ""),
        "I01": lambda o: "a side" in (o.get("pack") or "").lower() or "estimate" in (o.get("store") or "").lower(),
        "E14": lambda o: kind(o.get("store")) == "Menards",
        "M24": lambda o: kind(o.get("store")) == "Costco",
        "M01": lambda o, ms=('AWST18',): not any(m in ((o.get('product') or '') + ' ' + (o.get('model') or '')).upper() for m in ms), "M03": lambda o: "AWST24SU1310" not in (o.get("product") or "").upper(), "M01B": lambda o: "AWST18SU1308" not in (o.get("product") or "").upper(), "M06": lambda o, ms=('GLZS4BA1810',): not any(m in ((o.get('product') or '') + ' ' + (o.get('model') or '')).upper() for m in ms), "M07": lambda o, ms=('GLZS4BA2410',): not any(m in ((o.get('product') or '') + ' ' + (o.get('model') or '')).upper() for m in ms),
        "M02": lambda o: True, "M04": lambda o: True, "M05": lambda o: True, "M13": lambda o: True, "M14": lambda o: True, "M15": lambda o: True,
        "M26": lambda o: True, "P23": lambda o: True, "P24": lambda o: True, "P25": lambda o: True, "I02": lambda o: True,
        "E07": lambda o, ms=('215',): not any(m in ((o.get('product') or '') + ' ' + (o.get('model') or '')).upper() for m in ms)}                    # Costco's is a portable unit, not ducted
ALLOW = {
 "M01D": (1810, "Goodman AMST24BU1300 $1,571 + HKTSD10X1 10 kW kit $179 (Got Ductless, Dec 2026) + DFKE-02 downflow kit ~$60 (estimate)."),
 "F24": (50, "NuCore matching flush stair nose, 94 in., about $45-55 at Floor & Decor (Home Depot's LVP flush stair noses are $54-60). Confirm the Cedar Point match in store."),
 "E39": (250, "4/2 NM-B, 50 ft, about $4.50-5.50/ft (estimate)."),
 "E07": (115, "Square D Homeline 15 A 2-pole GFCI (HOM215GFI), about $105-125 (estimate)."),
 "E35": (2400, "Allowance: 3-gang 400 A meter stack with 150 A positions + three 150 A meter-main breakers, about $1,800-3,000 at an electrical supply house. Get a quote."),
 "E36": (1600, "Allowance: 2-position meter socket + 175 / 100 / 150 A disconnects, about $1,200-2,000. Get a quote."),
 "E37": (1100, "Allowance: service conductors (aluminum; 600-750 kcmil, full-load sizing), conduit, weatherhead, 2 ground rods and bonding, about $800-1,400 per house."),
 "P29": (2.5, "1/2 in. foam pipe insulation, about $2-3 per 6 ft (estimate)."),
 "M27": (95, "18 in. snow stand for a 29 x 29 in. heat pump, about $70-120 (estimate)."),
 "E38": (5.0, "Aluminum SER 2/0 to 4/0, about $4-6.50 per ft (estimate)."),
 "E32": (22, "Homeline 45 A 2-pole, about $20-25 (estimate)."), "E33": (25, "Homeline 60 A 2-pole, about $22-28 (estimate)."),
 "I07": (0.80, "R-15 batts about $0.75-0.85 per sq ft at the stores (estimate)."), "I08": (1.05, "R-21 batts about $1 per sq ft (estimate)."),
 "I09": (1.45, "R-30C high-density batts about $1.35-1.55 per sq ft (estimate)."),
 "I11": (200, "Soffit vent strips + shingle-over ridge vent / high vents for the vented slopes (estimate)."),
 "M08": (250, "Allowance: copper 3/8 x 3/4 line set, 50 ft, HVAC supply house (the big-box 3/8 x 3/4 set is a $722 pre-charged MRCOOL kit, not for these units)."),
 "M11": (120, "Allowance: programmable / smart thermostat (Honeywell T6 Pro class). Costco's ecobee pack is in the Costco column."),
 "M12": (520, "Combined: 2-zone panel (~$165 online) + 3 motorized dampers (~$85 each) + 10 in. barometric bypass damper (~$100), estimate."),
 "M14": (8, "Allowance per 3 in. PVC fitting incl. primer and cement."),
 "M18": (40, "Allowance per 5 ft of trunk / plenum from a local sheet-metal shop."),
 "M19": (9, "Allowance per 4 x 10 x 6 boot."),
 "M23": (35, "Allowance: 4 in. rigid dryer vent pipe, elbows and wall cap."),
 "M25": (60, "Allowance per system: mastic, foil tape, hangers, screws."),
 "M26": (35, "Allowance: condensate neutralizer kit."),
 "P16": (25, "Allowance per fixture: PEX fittings, rings, stub-outs, clips (ProPEX rings ~$0.43 each at Home Depot)."),
 "P21": (30, "Allowance per fixture: DWV fittings, cleanouts, hangers (fittings ~$2 each at Home Depot)."),
 "P25": (45, "Allowance per gas appliance: shutoff, union, sediment trap, nipples (~$10-13 per fitting at Home Depot)."),
 "E26": (19.44, "Combined: 50 A range receptacle (Menards $10.54) + 30 A dryer receptacle (Lowe's $8.90)."),
 "E27": (37, "Combined: 60 A non-fused disconnect (Menards $12.98) + whip (~$24). Amazon kit with whip is $50.47."),
 "E28": (75, "Allowance per apartment: wire connectors (~$31 per 40 at Home Depot), staples, straps."),
 "I06": (120, "Allowance per apartment: fire-block foam (~$11 per can), acoustic sealant, fire caulk."),
 "E29": (15, "Square D Homeline 30 A 2-pole (HOM230CP), store shelf price about $13-16 (estimate)."),
 "P02P": (35, "26 in. drain pan with fitting, about $30-40 (estimate)."),
 "D01": (20, "4 x 12 x 1/2 in. lightweight board on the Lowe's Pro quote, about $19-22 a sheet (estimate: confirm on the quote)."),
 "F05": (85, "Lowe's Pro tier contractor paint, about $80-90 per 5 gal (estimate: confirm on the quote)."),
 "E20H": (45, "6 in. selectable-lumen downlight set at about 2,200 lm, about $35-60 each at the stores, more for spec grade with a housing (estimate: confirm the lumen setting on the box)."),
 "E20W": (18, "6 in. canless wafer downlight listed for wet locations, about $12-25 each (estimate; many 6 in. wafers are wet-rated: check the box)."),
 "P09L": (750, "48 in. double-sink vanity with top, about $550-1,000 at the stores (estimate)."),
 "F26": (850, "Estimate: oak handrail 1-3/4 in. ~$6/ft x 28 ft + 2 turn fittings ~$60 + ~10 brackets ~$120 + 7 spindles ~$70 + 13 primed 1x10 x 8 ft ~$330 + returns, glue, fasteners."),
 "F27": (180, "Estimate: one sheet 3/4 in. birch plywood ~$75 + 1x2 trim, screws, paint."),
 "E23S": (60, "LED wall light about 1,800 lm, about $45-80 at the stores (estimate: check the lumens on the box)."),
 "F20W": (190, "48 x 32 in. black-frame lit LED mirror, about $150-250 online (estimate)."),
 "P02": (25, "24 in. drain pan with fitting, about $20-30 (owner: no separate leak valve)."),
}
# spec level (owner, 12 Dec 2026: be less strict; only what has to fit or pass code is fixed)
FIT = {
 "M01D": "Multi-position air handler that installs DOWNFLOW (blows down to the basement plenum), 2 ton, 8 kW kit. Any brand, matched to the heat pump.",
 "M01": "Air handler with built-in 5 kW strips, about 20 x 16 x 36 in. or smaller (closets), matched (AHRI) to the heat pump. Any brand.",
 "M04": "Same width as the furnace (14 in.), 1.5 / 2 ton, matched to the condenser's refrigerant.",
 "M06": "Heat pump, top-discharge, 29 x 29 in. or smaller (441 notch; 390 pocket up to 32 in.), R-32 or R-454B, matched to its air handler. Any brand.",
 "M07": "Heat pump, as the 1.5 ton.",
 "M12": "2 zones on one furnace (390 upper flat + attic), panel with 2-stage heat and a leaving-air sensor, plus a 10 in. barometric bypass (BP-C).",
 "M13": "Vent pipe as the furnace / heater manual says (3 in. solid-core PVC here).",
 "M15": "The furnace maker's listed kit.",
 "M24": "Ducted and hung in a 14-1/2 in. joist bay (12-1/2 in. wide max.): Santa Fe Compact70 or AprilAire E070.",
 "P01": "Electric, 50 gal, 4,500 W, 240 V, 22 in. max. diameter for the closet. Any brand.",
 "P01L": "Electric, 55 gal or larger first-hour delivery (about 74 gal), 22-1/4 in. max. diameter, 26 in. pan. A built-in leak shutoff saves the separate valve. Any brand.",
 "P04": "Elongated, 29-3/4 in. deep or less (24 in. must stay clear in front).",
 "P05": "60 x 30 alcove: the baths are sized to it.",
 "P07": "24 in. wide.", "P08": "30 in. wide.", "P09": "33-36 in. wide.",
 "P22": "A listed firestop for that pipe and floor (code, between apartments).",
 "E01": "200 A, 40 spaces, fits a 14-1/4 x 39-3/8 in. box. Any brand, but then all breakers must be that brand.",
 "E02": "100 A, 20 spaces.",
 "E03": "Same brand as the panel (Square D Homeline priced).", "E04": "Same brand as the panel.", "E05": "Same brand as the panel.",
 "E06": "Same brand as the panel.", "E07": "Same brand as the panel.", "E08": "Same brand as the panel.", "E09": "Same brand as the panel.",
 "E19": "Hardwired and interconnected (code).",
 "A01": "29-3/4 in. wide max. (30 in. opening).", "A02": "Electric (no gas at the ranges).",
 "A05": "24 in. wide, fits under the counter (33-1/2 in. tall).", "A06": "24 in. wide, under the counter, 30 A electric.",
 "A07": "27 in., stackable front-load.", "A08": "27 in. electric, stackable.",
}
OWNER = {"F09": "Solid core on bedrooms and baths (sound).", "E22": "Fan / light combo in each bath.", "F01": "Rigid-core waterproof LVP with pad.",
         "E20": "About 900 lm, 3000 K (the lighting layouts use it).", "F16": "White counters (priced as laminate; quartz is an upgrade).",
         "F19": "Black frame, lit, anti-fog, about 24 in. wide or less.", "F20": "Black frame, lit, anti-fog, 28-32 in. wide."}
def _load_live():
    """live.json (checked from Claude's cloud session) + local_live.json (checked on the owner's computer,
    local_checker/check_prices.py): for each link the newest check wins."""
    out = {}
    for nm in ("live.json", "local_live.json"):
        p = os.path.join(HERE, nm)
        if not os.path.exists(p): continue
        for u, rec in json.load(open(p)).items():
            if u not in out or (rec.get("checked") or "") > (out[u].get("checked") or ""): out[u] = rec
    return out
LIVE = _load_live()
HANDCHECK = {"www.lowes.com": "Lowe's", "lowes.com": "Lowe's", "www.menards.com": "Menards", "www.amazon.com": "Amazon", "us.amazon.com": "Amazon",
             "www.costco.com": "Costco", "hvacdirect.com": "HVACDirect", "www.supplyhouse.com": "SupplyHouse", "build.com": "Build.com", "hdsupplysolutions.com": "HD Supply"}
def live_of(o, pr):
    """(price per unit to use or None to drop the offer, check text). Uses live.json from price_check.py."""
    u = o.get("url") or ""; lv = LIVE.get(u)
    if not lv or not lv.get("checkable"):
        h = u.split("/")[2] if "//" in u else ""
        if lv and lv.get("why", "").startswith("category"): return pr, None
        return pr, (f"{HANDCHECK[h]} blocks automatic checks - check by hand" if h in HANDCHECK else None)
    day = (lv.get("checked") or "")[:10]
    if lv.get("dead") or (lv.get("http") or 0) >= 400: return None, f"Link dead when checked {day} - find the current product"
    if lv.get("discontinued"): return None, f"Discontinued (checked {day}) - dropped; find a replacement"
    if lv.get("buyable") is False: return None, f"Not buyable online (checked {day}) - dropped; check the store"
    lp = lv.get("price")
    if not lp: return pr, f"Checked {day}: page read but no price shown - check by hand"
    base = o.get("price") if isinstance(o.get("price"), (int, float)) and o.get("price") else None
    new = lp * (pr / base) if base else lp                                   # keep the pack-to-unit ratio
    if new > pr * 3 or new < pr / 3:
        return pr, f"Checked {day}: live page shows ${lp:,.2f}, far from the list price - check it's the same item"
    stock = "" if (lv.get("avail") or "InStock") in ("", "InStock") and not lv.get("online_oos") and not lv.get("oos_text") else ", OUT OF STOCK (or not for delivery) when checked"
    if lv.get("discontinued_text"): stock += ", page mentions 'discontinued' - check"
    moved = "" if abs(new - pr) < 0.01 else f" (was ${pr:,.2f})"
    return new, f"Checked live {day}: ${lp:,.2f}{moved}{stock}"
def table(iid, big):
    cols = {}; budget = None
    if iid in ALLOW: return cols, budget             # allowance / combined lines: single-part prices found don't price the whole line
    for o in (P.get(iid, {}).get("offers") or []):
        pr = ppu(o)
        if pr is None and o.get("livefill"): pr = (LIVE.get(o.get("url") or "") or {}).get("price")       # added from a live check only
        if pr is None or o.get("found") is False: continue
        k = kind(o.get("store"))
        if k is None or (iid in SKIP and SKIP[iid](o)): continue
        pr, lchk = live_of(o, pr)
        if pr is None: continue
        rec = (pr, o.get("url", ""), o.get("store", ""), o.get("product", ""), " ".join(str(o.get(k) or "") for k in ("note", "product")), lchk)
        if o.get("usable", True) is False or (big and k == "Amazon"):
            if budget is None or pr < budget[0]: budget = rec
            continue
        if k not in cols or pr < cols[k][0]: cols[k] = rec
    return cols, budget
CHK = [(r"discontinu|phas\w* out|no longer", "Possibly discontinued - find the current model"),
       (r"out of stock|sold out|unavailable|not available|backorder", "Was out of stock when found - check stock"),
       (r"(\d+|several|few)[ -]?(yrs?|years?)|\d{3,4} days|very old|old (listing|snapshot|cache)|older|stale|~?\d+ yr", "Old listing - price likely changed"),
       (r"expired|ended|clearance|valid (thru|to)|promo|rebate|sale", "Sale or rebate price - may have ended"),
       (r"estimate|split|sum of|category page|collection|search page", "Approximate - check the exact product")]
def check_of(rec):
    if rec and len(rec) > 5 and rec[5] and (rec[5].startswith("Checked") or "dead" in rec[5]): return rec[5]
    t = (rec[4] if rec and len(rec) > 4 else "") or ""
    for pat, msg in CHK:
        if re.search(pat, t, re.I): return msg + ("; " + rec[5] if rec and len(rec) > 5 and rec[5] else "")
    return (rec[5] if rec and len(rec) > 5 and rec[5] else "Seen in search results Dec 2026 - confirm at checkout")
def best_py(cols, big):
    st = [(cols[k][0], k) for k in ("Home Depot", "Lowe's", "Menards", "Local") if k in cols]
    on = [(cols[k][0], k) for k in (("Costco", "Online") if big else ("Amazon", "Costco", "Online")) if k in cols]
    s = min(st) if st else None; o = min(on) if on else None
    if s and o: return o if o[0] <= s[0] * (1 - MARGIN) else s
    return s or o

FONT = "Arial"
def F(bold=False, color="000000", size=10, italic=False, u=None): return Font(name=FONT, bold=bold, color=color, size=size, italic=italic, underline=u)
HDR = PatternFill("solid", fgColor="1F3A5F"); TOT = PatternFill("solid", fgColor="D9E1F2")
FITF = PatternFill("solid", fgColor="FCE4E4"); OWNF = PatternFill("solid", fgColor="EDE7F6"); YEL = PatternFill("solid", fgColor="FFF2CC"); GRY = PatternFill("solid", fgColor="E7E6E6"); ORG = PatternFill("solid", fgColor="FBE5D6"); GRN = PatternFill("solid", fgColor="E2F0D9")
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BLUE = "0000FF"; GREEN = "008000"
MONEY = '$#,##0.00;($#,##0.00);"-"'; MONEY0 = '$#,##0;($#,##0);"-"'; PCT = '0.0%;(0.0%);"-"'
def hdr(ws, row, names, widths=None):
    for i, c in enumerate(names, 1):
        cl = ws.cell(row=row, column=i, value=c); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
        cl.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        if widths: ws.column_dimensions[L(i)].width = widths[i - 1]
    ws.row_dimensions[row].height = 34

wb = Workbook(); S = wb.active; S.title = "Summary"
MARG = "Summary!$B$7"
# ------------------------------------------------------------------ Materials (master)
M = wb.create_sheet("All materials")
cols = ["ID", "House", "Trade", "Item", "Buy this (spec / model)", "Spec level", "What has to match", "Unit", "Qty", "Qty basis",
        "Home Depot", "Lowe's", "Menards", "Local supplier", "Local $", "Amazon", "Costco", "Online supplier", "Online $", "Large item?",
        "Best in a store", "Best online", "Best price", "Buy at", "Budget / allowance $", "Budget basis", "Price used", "Extended cost", "Price status", "Link",
        "HD link", "Lowe's link", "Menards link", "Local link", "Amazon link", "Costco link", "Online link", "Budget link", "Price check", "Notes"]
W = [6, 7, 13, 34, 38, 14, 40, 8, 7, 30, 10, 10, 10, 18, 10, 10, 10, 18, 10, 8, 10, 10, 11, 15, 11, 40, 11, 12, 18, 7, 8, 8, 8, 8, 8, 8, 8, 8, 30, 50]
hdr(M, 1, cols, W); M.freeze_panes = "E2"
CI = {c: i + 1 for i, c in enumerate(cols)}; CL = {c: L(i + 1) for i, c in enumerate(cols)}
PRICECOL = {"Home Depot": "Home Depot", "Lowe's": "Lowe's", "Menards": "Menards", "Amazon": "Amazon", "Costco": "Costco", "Local": "Local $", "Online": "Online $"}
LINKCOL = {"Home Depot": "HD link", "Lowe's": "Lowe's link", "Menards": "Menards link", "Local": "Local link", "Amazon": "Amazon link", "Costco": "Costco link", "Online": "Online link"}
ORDER = ["Mechanical", "Plumbing", "Electrical", "Insulation", "Drywall & framing", "Finishes", "Appliances"]
rows = []                                        # (sheet row, iid, house, trade, buy_at)
r = 2
for c in sorted(catalog.C, key=lambda c: (ORDER.index(c[1]), c[0])):
    iid, trade, item, spec, unit, design, big = c
    q441, q390, basis = qty.Q[iid]
    cols_, budget = table(iid, big)
    note = (P.get(iid, {}).get("notes") or "").strip()
    lvl = "Must fit / code" if iid in FIT else ("Owner's pick" if iid in OWNER else "Any brand")
    for house, q in (("441", q441), ("390", q390)):
        if not q: continue
        R = r; v = lambda k: f"{CL[k]}{R}"
        vals = {"ID": iid, "House": house, "Trade": trade, "Item": item, "Buy this (spec / model)": spec, "Spec level": lvl,
                "What has to match": FIT.get(iid) or OWNER.get(iid) or "", "Unit": unit, "Qty": q, "Qty basis": basis, "Large item?": "Yes" if big else "No"}
        for k, x in vals.items(): M.cell(row=R, column=CI[k], value=x)
        for k, rec in cols_.items():
            M.cell(row=R, column=CI[PRICECOL[k]], value=round(rec[0], 2))
            if k == "Local": M.cell(row=R, column=CI["Local supplier"], value=rec[2])
            if k == "Online": M.cell(row=R, column=CI["Online supplier"], value=rec[2])
            if rec[1]:
                M.cell(row=R, column=CI[LINKCOL[k]], value=rec[1])
                pc = M.cell(row=R, column=CI[PRICECOL[k]]); pc.hyperlink = rec[1]
        if "Local" not in cols_:
            loc = [o.get("store") for o in (P.get(iid, {}).get("offers") or []) if kind(o.get("store")) == "Local"]
            if loc: M.cell(row=R, column=CI["Local supplier"], value=loc[0] + " - call for quote")
        if iid in ALLOW:
            M.cell(row=R, column=CI["Budget / allowance $"], value=ALLOW[iid][0]); M.cell(row=R, column=CI["Budget basis"], value=ALLOW[iid][1])
        elif budget and not cols_:
            M.cell(row=R, column=CI["Budget / allowance $"], value=round(budget[0], 2))
            M.cell(row=R, column=CI["Budget basis"], value=f"Reference price only (wrong spec or not for purchase): {budget[2]} - {budget[3]}"[:300])
            if budget[1]: M.cell(row=R, column=CI["Budget link"], value=budget[1])
        K_, L_, M_, O_, P_, Q_, S_ = v("Home Depot"), v("Lowe's"), v("Menards"), v("Local $"), v("Amazon"), v("Costco"), v("Online $")
        big_ = v("Large item?"); U_, V_, W_, X_ = v("Best in a store"), v("Best online"), v("Best price"), v("Buy at")
        M[U_] = f'=IF(COUNT({K_},{L_},{M_},{O_})=0,"",MIN({K_},{L_},{M_},{O_}))'
        M[V_] = f'=IF({big_}="Yes",IF(COUNT({Q_},{S_})=0,"",MIN({Q_},{S_})),IF(COUNT({P_},{Q_},{S_})=0,"",MIN({P_},{Q_},{S_})))'
        M[W_] = f'=IF(AND({U_}="",{V_}=""),"",IF({U_}="",{V_},IF({V_}="",{U_},IF({V_}<={U_}*(1-{MARG}),{V_},{U_}))))'
        M[X_] = (f'=IF({W_}="","",IF({W_}={U_},IF({K_}={W_},"Home Depot",IF({L_}={W_},"Lowe\'s",IF({M_}={W_},"Menards",{v("Local supplier")}))),'
                 f'IF(AND({big_}<>"Yes",{P_}={W_}),"Amazon",IF({Q_}={W_},"Costco",{v("Online supplier")}))))')
        Y_, Z_, AA_ = v("Budget / allowance $"), v("Budget basis"), v("Price used")
        M[AA_] = f'=IF({W_}<>"",{W_},IF(ISNUMBER({Y_}),{Y_},""))'
        M[v("Extended cost")] = f'=IF({AA_}="",0,{v("Qty")}*{AA_})'
        M[v("Price status")] = (f'=IF({W_}<>"",IF({W_}={U_},IF({X_}={v("Local supplier")},"Local supplier","In store"),"Order online"),'
                                f'IF(ISNUMBER({Y_}),IF(LEFT({Z_},9)="Reference","Budget - get quote","Allowance - get quote"),"No price - get quote"))')
        b0 = best_py(cols_, big)
        url0 = (cols_[b0[1]][1] if b0 else "") or (budget[1] if (budget and not cols_) else "")
        if url0:
            M[v("Link")] = "open" if b0 else "ref"; M[v("Link")].hyperlink = url0
        extra = []
        if big: extra.append("Large item: a Morgantown store, local supplier, or an online HVAC / appliance seller (order ahead); not Amazon.")
        if note: extra.append(note)
        M.cell(row=R, column=CI["Notes"], value=" ".join(extra)[:1500])
        for i in range(1, len(cols) + 1):
            cl = M.cell(row=R, column=i); cl.font = F(); cl.border = BOX
            cl.alignment = Alignment(vertical="top", wrap_text=cols[i - 1] in ("Item", "Buy this (spec / model)", "What has to match", "Qty basis", "Local supplier", "Online supplier", "Budget basis", "Price check", "Notes"))
        for k in ("Home Depot", "Lowe's", "Menards", "Local $", "Amazon", "Costco", "Online $", "Budget / allowance $"):
            M[v(k)].font = F(color=BLUE, u="single" if M[v(k)].hyperlink else None); M[v(k)].number_format = MONEY
        M[v("Qty")].font = F(color=BLUE)
        for k in ("Best in a store", "Best online", "Best price", "Price used"): M[v(k)].number_format = MONEY
        M[W_].font = F(True); M[v("Extended cost")].number_format = MONEY0; M[v("Extended cost")].font = F(True)
        M[v("Link")].font = F(color="0563C1", u="single")
        if lvl == "Must fit / code": M[v("Spec level")].fill = FITF; M[v("Spec level")].font = F(True, "9C0006")
        elif lvl == "Owner's pick": M[v("Spec level")].fill = OWNF
        if big: M[P_].fill = GRY
        b = best_py(cols_, big)
        buy = None if b is None else (b[1] if b[1] in ("Home Depot", "Lowe's", "Menards", "Amazon", "Costco") else ("Local" if b[1] == "Local" else "Online"))
        prod = "" if b is None else (cols_[b[1]][3] or "")
        if b is None and iid in ALLOW: prod = ALLOW[iid][1]
        chk = check_of(cols_[b[1]]) if b else ("Estimate - get a quote" if iid in ALLOW else "No price")
        M.cell(row=R, column=CI["Price check"], value=chk)
        rows.append(dict(row=R, iid=iid, house=house, trade=trade, buy=buy, unit=unit, prod=prod, url=url0, chk=chk))
        r += 1
LAST = r - 1
for k in ("HD link", "Lowe's link", "Menards link", "Local link", "Amazon link", "Costco link", "Online link", "Budget link"): M.column_dimensions[CL[k]].hidden = True
M.auto_filter.ref = f"A1:{L(len(cols))}{LAST}"
ST = CL["Price status"]
for txt, fill in (("Allowance - get quote", ORG), ("Budget - get quote", ORG), ("No price - get quote", YEL), ("Order online", GRN)):
    M.conditional_formatting.add(f"{ST}2:{ST}{LAST}", CellIsRule(operator="equal", formula=[f'"{txt}"'], fill=fill))
PC = CL["Price check"]
M.conditional_formatting.add(f"{PC}2:{PC}{LAST}", FormulaRule(formula=[f'AND(LEFT(${PC}2,12)="Checked live",ISERROR(SEARCH("OUT OF STOCK",${PC}2)))'], fill=GRN, stopIfTrue=True))
M.conditional_formatting.add(f"{PC}2:{PC}{LAST}", FormulaRule(formula=[f'AND(${PC}2<>"",LEFT(${PC}2,4)<>"Seen")'], fill=ORG))
EXT = CL["Extended cost"]
def total_rows(ws, last, label_col, ext_col, first=2):
    t = last + 2
    ws.cell(row=t, column=label_col, value="TOTAL of the rows shown (follows your filters)").font = F(True)
    ws.cell(row=t, column=ext_col, value=f"=SUBTOTAL(109,{L(ext_col)}{first}:{L(ext_col)}{last})")
    ws.cell(row=t + 1, column=label_col, value="Total of all rows (no filter)").font = F(italic=True)
    ws.cell(row=t + 1, column=ext_col, value=f"=SUM({L(ext_col)}{first}:{L(ext_col)}{last})")
    for rr in (t, t + 1):
        ws.cell(row=rr, column=ext_col).number_format = MONEY0; ws.cell(row=rr, column=ext_col).font = F(rr == t)
        for i in range(1, ext_col + 1): ws.cell(row=rr, column=i).fill = TOT
    return t
total_rows(M, LAST, CI["Item"], CI["Extended cost"])
M.cell(row=LAST + 5, column=CI["Item"], value=("Blue = inputs (prices found online Dec 2026, quantities from the drawings): type a quote over any of them. Best price = the cheapest store "
    "(Home Depot, Lowe's, Menards, local supplier) unless an online price (Amazon, Costco, other online seller) beats it by the margin on the Summary sheet. "
    "Spec level: red = must fit / code, purple = owner's pick (OK to change), plain = any brand. Grey Amazon cell = large item, not from Amazon.")).font = F(italic=True, size=9)
M.cell(row=LAST + 5, column=CI["Item"]).alignment = Alignment(wrap_text=True); M.merge_cells(start_row=LAST + 5, start_column=CI["Item"], end_row=LAST + 5, end_column=CI["Qty basis"]); M.row_dimensions[LAST + 5].height = 60
RNG = lambda col: f"'All materials'!${CL[col]}$2:${CL[col]}${LAST}"

# ------------------------------------------------------------------ one sheet per place
PLACES = [("Home Depot", "Home Depot"), ("Lowe's", "Lowe's"), ("Menards", "Menards"), ("Amazon", "Amazon"), ("Costco", "Costco"),
          ("Online suppliers", "Online"), ("Local suppliers + quotes", "Local")]
sc = ["Trade", "House", "ID", "Item", "Product listed there (as found)", "Spec level", "What has to match", "Qty", "Unit", "Unit price", "Extended", "Store / supplier", "Link", "Still cheapest here?", "Price check", "Notes"]
sw = [14, 7, 6, 34, 44, 13, 34, 7, 8, 11, 12, 22, 7, 16, 30, 40]
placesheets = []
for title, key in PLACES:
    sel = [x for x in rows if (x["buy"] == key) or (key == "Local" and x["buy"] in (None, "Local"))]
    ws = wb.create_sheet(title[:31]); placesheets.append(ws.title)
    hdr(ws, 1, sc, sw); ws.freeze_panes = "E2"
    rr = 2
    for x in sorted(sel, key=lambda x: (ORDER.index(x["trade"]), x["iid"], x["house"] != "441")):
        R = x["row"]; ref = lambda col: f"'All materials'!{CL[col]}{R}"
        vals = [f"={ref('Trade')}", f"={ref('House')}", f"={ref('ID')}", f"={ref('Item')}", (x["prod"] or "(see 'Buy this' on All materials)")[:250], f"={ref('Spec level')}",
                f'=IF({ref("What has to match")}="","",{ref("What has to match")})', f"={ref('Qty')}", f"={ref('Unit')}", f'={ref("Price used")}', f"={ref('Extended cost')}",
                f'=IF({ref("Buy at")}="",{ref("Price status")},{ref("Buy at")})', ("open" if x["url"] else ""),
                (f'=IF({ref("Buy at")}="",{ref("Price status")},"Yes")' if key == "Local" else f'=IF({ref("Buy at")}="{title if key != "Online" else ""}","Yes","Now: "&{ref("Buy at")})') if key not in ("Online",) else f'=IF({ref("Price status")}="Order online","Yes","Now: "&{ref("Buy at")})',
                x["chk"], f'=IF({ref("Notes")}="","",{ref("Notes")})']
        if key == "Local": vals[13] = f'=IF({ref("Buy at")}="",{ref("Price status")},IF({ref("Price status")}="Local supplier","Yes","Now: "&{ref("Buy at")}))'
        for i, val in enumerate(vals, 1):
            cl = ws.cell(row=rr, column=i, value=val); cl.font = F(); cl.border = BOX
            cl.alignment = Alignment(vertical="top", wrap_text=i in (4, 5, 7, 12, 15, 16))
        ws.cell(row=rr, column=10).number_format = MONEY; ws.cell(row=rr, column=11).number_format = MONEY0; ws.cell(row=rr, column=11).font = F(True)
        ws.cell(row=rr, column=8).font = F(color=GREEN); ws.cell(row=rr, column=13).font = F(color="0563C1", u="single")
        if x["url"]:
            ws.cell(row=rr, column=13).hyperlink = x["url"]; ws.cell(row=rr, column=5).hyperlink = x["url"]; ws.cell(row=rr, column=5).font = F(color="0563C1", u="single")
        rr += 1
    last = max(rr - 1, 2)
    ws.auto_filter.ref = f"A1:{L(len(sc))}{last}"
    ws.conditional_formatting.add(f"N2:N{last}", FormulaRule(formula=['LEFT($N2,4)="Now:"'], fill=YEL))
    ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="equal", formula=['"Must fit / code"'], fill=FITF))
    ws.conditional_formatting.add(f"O2:O{last}", FormulaRule(formula=['AND(LEFT($O2,12)="Checked live",ISERROR(SEARCH("OUT OF STOCK",$O2)))'], fill=GRN, stopIfTrue=True))
    ws.conditional_formatting.add(f"O2:O{last}", FormulaRule(formula=['AND($O2<>"",LEFT($O2,4)<>"Seen")'], fill=ORG))
    t = total_rows(ws, last, 4, 11)
    # by-trade block (all rows of this sheet)
    ws.cell(row=t + 3, column=4, value="By trade (all rows on this sheet)").font = F(True)
    for j, tr in enumerate(ORDER):
        ws.cell(row=t + 4 + j, column=4, value=tr).font = F()
        ws.cell(row=t + 4 + j, column=11, value=f'=SUMIFS(K2:K{last},A2:A{last},D{t + 4 + j})').number_format = MONEY0
    ws.cell(row=t + 4 + len(ORDER), column=4, value="Note: 'Still cheapest here?' turns yellow if a price you typed moved this line to another place.").font = F(italic=True, size=9)

# ------------------------------------------------------------------ Summary
S.column_dimensions["A"].width = 44
for col in "BCDEFG": S.column_dimensions[col].width = 15
S["A1"] = "Material list: 441 Baird St and 390 Forest Ave"; S["A1"].font = F(True, size=14)
S["A2"] = "Interior gut, materials only (no labor). Prices are online snapshots from Dec 2026: check before buying."; S["A2"].font = F(italic=True, size=9)
S["A4"] = "Inputs"; S["A4"].font = F(True)
inp = [("A5", "Sales tax (WV 6 % + Morgantown 1 %)", 0.07, "0.0%", "Assumption: WV state 6 % plus Morgantown's 1 % municipal sales tax. Confirm with the city."),
       ("A6", "Contingency (quantities ± 10-15 %, price changes)", 0.10, "0.0%", "Assumption: 10 % for missed items, waste and price moves."),
       ("A7", "Online must beat the stores by at least", MARGIN, "0.0%", "Owner: buy from Home Depot / Lowe's / Menards unless an online price clearly wins (shipping wait is OK)."),
       ("A8", "441 Baird: finished floor area (sf)", 2106, "#,##0", "From the drawing model (three levels)."),
       ("A9", "390 Forest: finished floor area (sf)", 3058, "#,##0", "From the drawing model (four levels incl. the attic)."),
       ("A10", "Lowe's Pro volume quote: expected discount on in-store items", 0.05, "0.0%", "Owner buys on a Lowe's Pro quote (orders of $1,500+ get volume pricing; often 5-15 %). 5 % assumed: put the quoted figure here, 0 % to leave it out.")]
for a, lab, val, fmt, why in inp:
    rw = int(a[1:]); S[a] = lab; S[a].font = F(); S[f"B{rw}"] = val; S[f"B{rw}"].number_format = fmt; S[f"B{rw}"].font = F(color=BLUE); S[f"B{rw}"].fill = YEL
    S[f"C{rw}"] = why; S[f"C{rw}"].font = F(italic=True, size=9)
row0 = 12
for i, h in enumerate(["Trade", "441 Baird", "390 Forest", "Both houses", "441 share", "390 share", "Per sf 441 / 390"], 1):
    cl = S.cell(row=row0, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.alignment = Alignment(wrap_text=True, horizontal="center"); cl.border = BOX
for j, t in enumerate(ORDER):
    R = row0 + 1 + j
    S.cell(row=R, column=1, value=t)
    S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"441",{RNG("Trade")},$A{R})')
    S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"390",{RNG("Trade")},$A{R})')
    S.cell(row=R, column=4, value=f"=B{R}+C{R}"); S.cell(row=R, column=5, value=f"=IF(D{R}=0,0,B{R}/D{R})"); S.cell(row=R, column=6, value=f"=IF(D{R}=0,0,C{R}/D{R})")
    S.cell(row=R, column=7, value=f'=TEXT(B{R}/$B$8,"$0.00")&" / "&TEXT(C{R}/$B$9,"$0.00")')
RT = row0 + 1 + len(ORDER)
S.cell(row=RT, column=1, value="Materials subtotal")
for col in "BCD": S[f"{col}{RT}"] = f"=SUM({col}{row0 + 1}:{col}{RT - 1})"
S[f"E{RT}"] = f"=IF(D{RT}=0,0,B{RT}/D{RT})"; S[f"F{RT}"] = f"=IF(D{RT}=0,0,C{RT}/D{RT})"; S[f"G{RT}"] = f'=TEXT(B{RT}/$B$8,"$0.00")&" / "&TEXT(C{RT}/$B$9,"$0.00")'
S.cell(row=RT + 1, column=1, value="Lowe's Pro quote discount (in-store lines)")
for col, h in (("B", "441"), ("C", "390")): S[f"{col}{RT + 1}"] = f'=-SUMIFS({RNG("Extended cost")},{RNG("House")},"{h}",{RNG("Price status")},"In store")*$B$10'
S[f"D{RT + 1}"] = f"=B{RT + 1}+C{RT + 1}"
S.cell(row=RT + 2, column=1, value="Sales tax")
for col in "BC": S[f"{col}{RT + 2}"] = f"=({col}{RT}+{col}{RT + 1})*$B$5"
S[f"D{RT + 2}"] = f"=B{RT + 2}+C{RT + 2}"
S.cell(row=RT + 3, column=1, value="Contingency")
for col in "BC": S[f"{col}{RT + 3}"] = f"=({col}{RT}+{col}{RT + 1}+{col}{RT + 2})*$B$6"
S[f"D{RT + 3}"] = f"=B{RT + 3}+C{RT + 3}"
S.cell(row=RT + 4, column=1, value="TOTAL with discount, tax and contingency")
for col in "BCD": S[f"{col}{RT + 4}"] = f"=SUM({col}{RT}:{col}{RT + 3})"
S.cell(row=RT + 5, column=1, value="Per apartment (3 in each house)")
for col in "BC": S[f"{col}{RT + 5}"] = f"={col}{RT + 4}/3"
for R in range(row0 + 1, RT + 6):
    for i in range(1, 8): S.cell(row=R, column=i).border = BOX; S.cell(row=R, column=i).font = F(bold=R in (RT, RT + 4))
    for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
    for col in "EF": S[f"{col}{R}"].number_format = PCT
def small(r0, title, heads, labels, crit_col, cnt=True):
    S.cell(row=r0, column=1, value=title).font = F(True)
    for i, h in enumerate(heads, 1):
        cl = S.cell(row=r0 + 1, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
    for j, lab in enumerate(labels):
        R = r0 + 2 + j
        S.cell(row=R, column=1, value=lab)
        S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"441",{RNG(crit_col)},$A{R})')
        S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"390",{RNG(crit_col)},$A{R})')
        S.cell(row=R, column=4, value=f"=B{R}+C{R}"); S.cell(row=R, column=5, value=f'=COUNTIF({RNG(crit_col)},$A{R})')
        for i in range(1, 6): S.cell(row=R, column=i).border = BOX; S.cell(row=R, column=i).font = F()
        for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
    return r0 + 2 + len(labels)
nr = small(RT + 8, "How firm are these numbers?", ["Price status", "441 Baird", "390 Forest", "Both houses", "Lines"],
           ["In store", "Order online", "Local supplier", "Budget - get quote", "Allowance - get quote", "No price - get quote"], "Price status")
S.cell(row=nr + 1, column=1, value="Live price check (price_check.py; Home Depot + online HVAC sellers)").font = F(True)
for i, h in enumerate(["Price check", "441 Baird", "390 Forest", "Both houses", "Lines"], 1):
    cl = S.cell(row=nr + 2, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
for j, (lab, crit) in enumerate([("Checked live, in stock", "Checked live*"), ("Not re-checked: was out of stock when found", "Was out of stock*"),
                                  ("Store blocks automatic checks: check by hand", "*blocks automatic*"), ("Estimates / allowances", "Estimate*"),
                                  ("Search-result price only", "Seen in search*")]):
    R = nr + 3 + j
    S.cell(row=R, column=1, value=lab)
    S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"441",{RNG("Price check")},"{crit}")')
    S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Extended cost")},{RNG("House")},"390",{RNG("Price check")},"{crit}")')
    S.cell(row=R, column=4, value=f"=B{R}+C{R}"); S.cell(row=R, column=5, value=f'=COUNTIF({RNG("Price check")},"{crit}")')
    for i in range(1, 6): S.cell(row=R, column=i).border = BOX; S.cell(row=R, column=i).font = F()
    for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
S.cell(row=nr + 8, column=1, value="('Checked live' includes any marked out of stock; the rest are older search-result prices: check those by hand.)").font = F(italic=True, size=9)
nr = nr + 8
others = sorted({x for c in catalog.C for k in ("Local", "Online") for x in [table(c[0], c[6])[0].get(k, (0, 0, None))[2]] if x})
nr = small(nr + 2, "Where to buy (cheapest place per line, after the online margin)", ["Buy at", "441 Baird", "390 Forest", "Both houses", "Lines"],
           ["Home Depot", "Lowe's", "Menards", "Amazon", "Costco"] + others, "Buy at")
ch = BarChart(); ch.type = "bar"; ch.grouping = "clustered"; ch.title = "Materials by trade (before tax)"
ch.add_data(Reference(S, min_col=2, max_col=3, min_row=row0, max_row=RT - 1), titles_from_data=True); ch.set_categories(Reference(S, min_col=1, min_row=row0 + 1, max_row=RT - 1))
ch.height = 9; ch.width = 18; ch.roundedCorners = False; ch.legend.overlay = False; ch.title.overlay = False; ch.x_axis.delete = False; ch.y_axis.delete = False
ch.y_axis.numFmt = '$#,##0'; ch.y_axis.majorGridlines = None
S.add_chart(ch, "I4")

# ------------------------------------------------------------------ supplier directory
LS = wb.create_sheet("Supplier directory")
hdr(LS, 1, ["Name", "Trade", "Address", "Phone", "Website", "Carries", "Sells to", "Note"], [32, 16, 34, 16, 34, 40, 20, 50])
seen = set(); r = 2
dirrows = [dict(name="Menards (nearest store)", trade="All trades", address=(MEN or {}).get("nearest_store", "351 Brattice Dr, Westover, WV 26501"), phone="304-983-7400",
                url=(MEN or {}).get("url", ""), carries="Lumber, drywall, plumbing, electrical, flooring, appliances", sells_to="Public", note=f"Delivery line 304-983-7417. {(MEN or {}).get('note', '')}")] + LOCAL
for s_ in dirrows:
    nm = (s_.get("name") or "").strip(); key = re.sub(r"[^a-z]", "", nm.lower())[:18]
    if not nm or key in seen: continue
    seen.add(key)
    for i, k in enumerate(("name", "trade", "address", "phone", "url", "carries", "sells_to", "note"), 1):
        cl = LS.cell(row=r, column=i, value=s_.get(k, "")); cl.font = F(); cl.border = BOX; cl.alignment = Alignment(wrap_text=True, vertical="top")
        if k == "url" and str(s_.get(k) or "").startswith("http"): cl.hyperlink = s_[k]; cl.font = F(color="0563C1", u="single")
    r += 1
LS.freeze_panes = "A2"

# ------------------------------------------------------------------ Notes
N = wb.create_sheet("Notes"); N.column_dimensions["A"].width = 120
notes = [
 ("HOW TO USE", True),
 ("'All materials' has every line (one per item per house). Each store / place has its own sheet with the lines that are cheapest there, sorted by trade. Every sheet has filters on its header row; the TOTAL under each list adds only the rows you can see, so filter by trade, house or anything else and the total follows.", False),
 ("Blue cells on 'All materials' are inputs. Type a quote over any price and every total and store sheet updates. If that moves a line to another store, its 'Still cheapest here?' cell turns yellow on the old store's sheet.", False),
 ("Buying rule (owner, 12 Dec 2026): Home Depot, Lowe's, Menards or a local supplier by default. An online price (Amazon, Costco, an online HVAC / appliance seller) only wins when it is cheaper by at least the margin on the Summary sheet (15 %), since it has to be ordered and waited for. Large items (furnaces, condensers, heaters, appliances, panels) never come from Amazon.", False),
 ("Spec level: 'Must fit / code' = it has to match the size, type or code point in 'What has to match' (any brand that does is fine). 'Owner's pick' = your earlier choice, OK to change. 'Any brand' = buy whatever is cheapest.", False),
 ("Price status: In store / Local supplier / Order online = a listed price. 'Allowance - get quote' = no store lists it (or a mix of small parts); the figure is an estimate. 'Budget - get quote' = only a reference price for a different spec was found.", False),
 ("", False),
 ("CHANGES 12 DEC 2026 (owner: be less strict)", True),
 ("Water heaters: ELECTRIC (owner, 14 Dec 2026: tenants pay utilities): Rheem Performance 50 gal tall for the 2-bath units, Rheem Gladiator 55 gal tall (built-in leak shutoff, 26 in. pan) for 441 Apt A and 390 Apt C. No heater vents or gas; a 30 A 2-pole circuit each. The M, P and E sets are updated.", False),
 ("ALL-ELECTRIC (owner, 14 Dec 2026: tenants pay utilities, one bill): Goodman GLZS4B heat pumps + air handlers with electric backup heat (AWST wall-mount, 441 AH-1 a downflow AMST + 8 kW kit); no gas service, no furnace vents. Apt C keeps two zones. Standard batts instead of spray foam; dual-function breakers kept (cheaper than AFCI + GFCI receptacles); no separate leak valves on the 50 gal heaters.", False),
 ("Condensers: any side-discharge unit (Goodman GXV6SS priced online, about $2,200-2,300) instead of only Daikin Fit.", False),
 ("Dehumidifier: AprilAire E070 at Home Depot / Lowe's is an approved equal of the Santa Fe.", False),
 ("", False),
 ("SCOPE AND QUANTITIES", True),
 ("Interior gut only: windows, entry doors, siding, roof and foundation stay (DM-001). Labor is not included.", False),
 ("Quantities come from the drawing models (rooms, fixtures, devices, circuits, registers; F-001 / I-001 for 441). Pipe, wire and duct lengths are estimates per fixture / circuit / register, about ±15 %. 390 has no insulation or finish set yet, so its areas are measured from the model with stated assumptions. 390 attic baths are counted as tubs until you decide on the showers.", False),
 ("Spray foam is priced as DIY kits (about $1.57 per board ft). A Morgantown installer quotes about $1.00-1.60 per board ft with labor, likely cheaper: Ultra Seal (Morgantown), Ameri-Foam (Albright).", False),
 ("441 dryers vent outside (M sets), so a cheaper vented 24 in. dryer works as well as the heat-pump model priced. Countertops are priced as laminate; white quartz from a local fabricator is about $70-100 per sq ft installed.", False),
 ("", False),
 ("PRICES", True),
 ("Live check: price_check.py reads the Home Depot and online HVAC seller pages (the stores that answer an ordinary request) and records today's price, stock and 'discontinued' flags in live.json; build.py then uses those prices. Lowe's, Menards, Amazon, Costco and some HVAC sellers block automated checks, so those lines say 'check by hand'. Re-run before buying: python3 price_check.py, then python3 build.py Material_List_441_390.xlsx (or ask Claude to do it). Home Depot's page shows its online price; the Morgantown store's shelf price can differ slightly.", False),
 ("Found with web searches in December 2026, read from search-result text, not live product pages. Some are older snapshots or sale prices; Costco's are member prices, many delivered. Check the live price before buying.", False),
]
for i, (t, b) in enumerate(notes, 1):
    cl = N.cell(row=i, column=1, value=t); cl.font = F(bold=b, size=11 if b else 10); cl.alignment = Alignment(wrap_text=True, vertical="top")
wb.move_sheet("Notes", offset=-(len(wb.sheetnames) - 2))
wb.save(OUT); print("saved", OUT, "lines", LAST - 1, "place sheets", placesheets)
