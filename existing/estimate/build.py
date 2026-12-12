import json, os, sys, re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import FormulaRule, CellIsRule
from openpyxl.chart import BarChart, Reference
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import catalog, qty
OUT = sys.argv[1]
P = {}; LOCAL = []; MEN = None
for g in ("mech", "plumb", "elec", "ida", "fin"):
    d = json.load(open(os.path.join(HERE, f"prices_{g}.json")))
    for it in d.get("items", []): P[it["id"]] = it
    LOCAL += d.get("local_suppliers", []) or []
    MEN = MEN or d.get("menards")
LOCALKEY = ("ferguson", "koval", "local", "84 lumber", "preferred surfaces", "air service", "state electric", "mayer", "ced ", "hughart", "sherwin", "daikin dealer")
def kind(s):
    t = (s or "").lower()
    if "home depot" in t and "/" not in t: return "Home Depot"
    if "lowe" in t and "/" not in t: return "Lowe's"
    if "menard" in t and "/" not in t: return "Menards"
    if "amazon" in t and "/" not in t: return "Amazon"
    if "/" in t and ("home depot" in t or "lowe" in t): return None            # combined labels: not one store
    if any(k in t for k in LOCALKEY): return "Local"
    return "Online"
def ppu(o):
    for k in ("price_per_unit", "price"):
        v = o.get(k)
        if isinstance(v, (int, float)) and v > 0: return float(v)
    return None
# items where some offers price a different thing than the line (excluded from the columns)
SKIP = {"P06": lambda o: "trim only" in (o.get("pack") or "").lower(),
        "I01": lambda o: "a side" in (o.get("pack") or "").lower(),
        "E14": lambda o: kind(o.get("store")) == "Menards",
        }
SKIP_I01 = SKIP["I01"]; SKIP["I01"] = lambda o: SKIP_I01(o) or "estimate" in (o.get("store") or "").lower()             # Menards price is a multi-pack, not per box
# Allowances / combined estimates where no single store price fits the line (shown orange; replace with quotes)
ALLOW = {
 "M01D": (2200, "Allowance: Carrier 59TP6 is dealer-only, no price online. Get a Carrier dealer quote (or another 14 in. multipoise 96 % furnace)."),
 "M02": (2000, "Allowance: Daikin DM96VC is dealer-only; the only prices seen were for a Goodman downflow unit (not this spec)."),
 "M03": (3000, "Allowance: Daikin DM97MC modulating is dealer-only. Get a Daikin dealer / Ferguson quote."),
 "M06": (2800, "Allowance: Daikin Fit 1.5 ton is dealer-only (no store price). Get a Daikin Comfort Pro quote; Daikin advertises a $500 instant rebate on full Fit systems."),
 "M07": (3200, "Allowance: Daikin Fit 2 ton is dealer-only (no store price). Get a Daikin Comfort Pro quote."),
 "M08": (250, "Allowance: copper 3/8 x 3/4 line set, 50 ft, from the HVAC supply house (the only big-box 3/8 x 3/4 set is a $722 pre-charged MRCOOL kit, not for Daikin)."),
 "M11": (120, "Allowance: Honeywell T6 Pro class programmable thermostat."),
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
 "P02": (228, "Combined: leak shutoff valve (Home Depot $202.85) + 24 in. pan (~$25, not priced)."),
}
EXTRA = {"F09": [dict(store="Home Depot", product="JELD-WEN 30 in. x 80 in. 5-Panel Shaker Primed Solid Core Prehung Interior Door JW253000013", price=233.0,
                     price_per_unit=233.0, url="https://www.homedepot.com/p/JELD-WEN-30-in-x-80-in-5-Panel-Shaker-Right-Hand-Primed-White-Solid-Core-Wood-Single-Prehung-Interior-Door-w-Bore-Hole-JW253000013/327962551",
                     found=True, usable=True, note="search snapshot; 1-panel versions listed $220-235")]}
def table(iid, big):
    """store columns (best usable per store), local, online, budget reference."""
    cols = {}; budget = None
    offs = list(P.get(iid, {}).get("offers") or []) + EXTRA.get(iid, [])
    for o in offs:
        pr = ppu(o)
        if pr is None or o.get("found") is False: continue
        k = kind(o.get("store"))
        if k is None: continue
        if iid in SKIP and SKIP[iid](o): continue
        rec = (pr, o.get("url", ""), o.get("store", ""), o.get("product", ""))
        ok = o.get("usable", True) is not False and not (big and k in ("Amazon", "Online"))
        if not ok:
            if budget is None or pr < budget[0]: budget = rec
            continue
        if k not in cols or pr < cols[k][0]: cols[k] = rec
    return cols, budget

FONT = "Arial"
def F(bold=False, color="000000", size=10, italic=False, u=None): return Font(name=FONT, bold=bold, color=color, size=size, italic=italic, underline=u)
HDR = PatternFill("solid", fgColor="1F3A5F"); SUB = PatternFill("solid", fgColor="D9E1F2")
DES = PatternFill("solid", fgColor="FCE4E4"); YEL = PatternFill("solid", fgColor="FFF2CC"); GRY = PatternFill("solid", fgColor="E7E6E6"); ORG = PatternFill("solid", fgColor="FBE5D6")
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BLUE = "0000FF"; GREEN = "008000"
MONEY = '$#,##0.00;($#,##0.00);"-"'; MONEY0 = '$#,##0;($#,##0);"-"'; PCT = '0.0%;(0.0%);"-"'
def hdr(ws, row, names, widths=None):
    for i, c in enumerate(names, 1):
        cl = ws.cell(row=row, column=i, value=c); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
        cl.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        if widths: ws.column_dimensions[L(i)].width = widths[i - 1]

wb = Workbook(); S = wb.active; S.title = "Summary"
M = wb.create_sheet("Materials")
cols = ["ID", "House", "Trade", "Item", "Buy this (spec / model)", "Design-specific?", "Why it can't change", "Unit", "Qty", "Qty basis",
        "Home Depot", "Lowe's", "Menards", "Amazon", "Local store (Morgantown)", "Local $", "Online store", "Online $", "Large item (buy local)?",
        "Best price", "Best at", "Budget / allowance $", "Budget basis", "Price used", "Extended cost", "Price status", "Link",
        "HD link", "Lowe's link", "Menards link", "Amazon link", "Local link", "Online link", "Budget link", "Notes"]
W = [6, 7, 13, 34, 36, 13, 40, 8, 7, 34, 10, 10, 10, 10, 20, 10, 18, 10, 9, 11, 15, 11, 40, 11, 12, 18, 7, 8, 8, 8, 8, 8, 8, 8, 50]
hdr(M, 1, cols, W); M.row_dimensions[1].height = 34; M.freeze_panes = "E2"
STORECOL = {"Home Depot": 11, "Lowe's": 12, "Menards": 13, "Amazon": 14}
LINKCOL = {"Home Depot": 28, "Lowe's": 29, "Menards": 30, "Amazon": 31, "Local": 32, "Online": 33}
r = 2
for c in catalog.C:
    iid, trade, item, spec, unit, design, big = c
    q441, q390, basis = qty.Q[iid]
    cols_, budget = table(iid, big)
    note = (P.get(iid, {}).get("notes") or "").strip()
    for house, q in (("441", q441), ("390", q390)):
        if not q: continue
        R = r
        vals = [iid, house, trade, item, spec, "DESIGN - do not substitute" if design else "Any equivalent",
                design.replace("DESIGN: ", "") if design else "", unit, q, basis]
        for i, x in enumerate(vals, 1): M.cell(row=R, column=i, value=x)
        for k, rec in cols_.items():
            if k in STORECOL: M.cell(row=R, column=STORECOL[k], value=round(rec[0], 2))
            elif k == "Local": M.cell(row=R, column=15, value=rec[2]); M.cell(row=R, column=16, value=round(rec[0], 2))
            else: M.cell(row=R, column=17, value=rec[2]); M.cell(row=R, column=18, value=round(rec[0], 2))
            if rec[1]: M.cell(row=R, column=LINKCOL[k], value=rec[1])
        if "Local" not in cols_:
            loc = [o.get("store") for o in (P.get(iid, {}).get("offers") or []) if kind(o.get("store")) == "Local"]
            if loc: M.cell(row=R, column=15, value=loc[0] + " - call for quote")
        M.cell(row=R, column=19, value="Yes" if big else "No")
        if iid in ALLOW:
            M.cell(row=R, column=22, value=ALLOW[iid][0]); M.cell(row=R, column=23, value=ALLOW[iid][1])
        elif budget and not cols_:
            M.cell(row=R, column=22, value=round(budget[0], 2))
            why = "online only (large item: buy local)" if big else "reference only (spec or listing not a match)"
            M.cell(row=R, column=23, value=f"Reference price, {why}: {budget[2]} - {budget[3]}"[:300])
            if budget[1]: M.cell(row=R, column=34, value=budget[1])
        # formulas
        cand_all = f"K{R},L{R},M{R},N{R},P{R},R{R}"; cand_big = f"K{R},L{R},M{R},P{R}"
        M.cell(row=R, column=20, value=f'=IF(S{R}="Yes",IF(COUNT({cand_big})=0,"",MIN({cand_big})),IF(COUNT({cand_all})=0,"",MIN({cand_all})))')
        M.cell(row=R, column=21, value=f'=IF(T{R}="","",IF(K{R}=T{R},"Home Depot",IF(L{R}=T{R},"Lowe\'s",IF(M{R}=T{R},"Menards",IF(P{R}=T{R},O{R},IF(AND(S{R}="No",N{R}=T{R}),"Amazon",IF(AND(S{R}="No",R{R}=T{R}),Q{R},"")))))))')
        M.cell(row=R, column=24, value=f'=IF(T{R}<>"",T{R},IF(ISNUMBER(V{R}),V{R},""))')
        M.cell(row=R, column=25, value=f'=IF(X{R}="",0,I{R}*X{R})')
        M.cell(row=R, column=26, value=f'=IF(T{R}<>"","Store price",IF(ISNUMBER(V{R}),IF(LEFT(W{R},9)="Reference","Budget - buy local","Allowance - get quote"),"No price - get quote"))')
        M.cell(row=R, column=27, value=(f'=IF(T{R}="",IF(AH{R}="","",HYPERLINK(AH{R},"ref")),IF(U{R}="Home Depot",IF(AB{R}="","",HYPERLINK(AB{R},"open")),IF(U{R}="Lowe\'s",IF(AC{R}="","",HYPERLINK(AC{R},"open")),'
                                        f'IF(U{R}="Menards",IF(AD{R}="","",HYPERLINK(AD{R},"open")),IF(U{R}="Amazon",IF(AE{R}="","",HYPERLINK(AE{R},"open")),IF(U{R}=O{R},IF(AF{R}="","",HYPERLINK(AF{R},"open")),IF(AG{R}="","",HYPERLINK(AG{R},"open"))))))))'))
        extra = []
        if big: extra.append("Large item: buy from a Morgantown store or local supplier, not Amazon or an online shipper.")
        if note: extra.append(note)
        M.cell(row=R, column=35, value=" ".join(extra)[:1500])
        for i in range(1, len(cols) + 1):
            cl = M.cell(row=R, column=i); cl.font = F(); cl.border = BOX
            cl.alignment = Alignment(vertical="top", wrap_text=i in (4, 5, 7, 10, 15, 17, 23, 35))
        for i in (11, 12, 13, 14, 16, 18, 22): M.cell(row=R, column=i).font = F(color=BLUE); M.cell(row=R, column=i).number_format = MONEY
        M.cell(row=R, column=9).font = F(color=BLUE)
        for i in (20, 24): M.cell(row=R, column=i).number_format = MONEY
        M.cell(row=R, column=20).font = F(True); M.cell(row=R, column=25).number_format = MONEY0; M.cell(row=R, column=25).font = F(True)
        M.cell(row=R, column=27).font = F(color="0563C1", u="single")
        if design: M.cell(row=R, column=6).fill = DES; M.cell(row=R, column=6).font = F(True, "9C0006")
        if big: M.cell(row=R, column=14).fill = GRY; M.cell(row=R, column=18).fill = GRY
        r += 1
LAST = r - 1
for i in range(28, 35): M.column_dimensions[L(i)].hidden = True
M.auto_filter.ref = f"A1:{L(len(cols))}{LAST}"
M.conditional_formatting.add(f"Z2:Z{LAST}", CellIsRule(operator="equal", formula=['"Allowance - get quote"'], fill=ORG))
M.conditional_formatting.add(f"Z2:Z{LAST}", CellIsRule(operator="equal", formula=['"Budget - buy local"'], fill=ORG))
M.conditional_formatting.add(f"Z2:Z{LAST}", CellIsRule(operator="equal", formula=['"No price - get quote"'], fill=YEL))
T = LAST + 2
M.cell(row=T, column=4, value="TOTAL, materials before tax").font = F(True)
M.cell(row=T, column=25, value=f"=SUM(Y2:Y{LAST})").font = F(True); M.cell(row=T, column=25).number_format = MONEY0
M.cell(row=T + 1, column=4, value=("Blue numbers are inputs (prices found online, Dec 2026; quantities from the drawings): overwrite them with quotes and everything recalculates. "
                                   "Pink 'DESIGN' = buy exactly this or an approved equal. Grey Amazon / online cells = large item, not bought there. "
                                   "Orange status = allowance or budget figure, get a local quote. Yellow = no price yet.")).font = F(italic=True, size=9)
M.cell(row=T + 1, column=4).alignment = Alignment(wrap_text=True); M.merge_cells(start_row=T + 1, start_column=4, end_row=T + 1, end_column=10); M.row_dimensions[T + 1].height = 60
RNG = lambda col: f"Materials!${col}$2:${col}${LAST}"

# ------------------------------------------------------------------ Summary
S.column_dimensions["A"].width = 44
for col in "BCDEFG": S.column_dimensions[col].width = 15
S["A1"] = "Material list: 441 Baird St and 390 Forest Ave"; S["A1"].font = F(True, size=14)
S["A2"] = "Interior gut, materials only (no labor except where a line says installed). Prices are online snapshots from Dec 2026: check before buying."; S["A2"].font = F(italic=True, size=9)
S["A4"] = "Inputs"; S["A4"].font = F(True)
S["A5"] = "Sales tax (WV 6 % + Morgantown 1 %)"; S["B5"] = 0.07
S["A6"] = "Contingency (quantities ± 10-15 %, price changes)"; S["B6"] = 0.10
S["A7"] = "441 Baird: finished floor area (sf)"; S["B7"] = 2106
S["A8"] = "390 Forest: finished floor area (sf)"; S["B8"] = 3058
for a in ("B5", "B6"): S[a].number_format = "0.0%"
for a in ("B5", "B6", "B7", "B8"): S[a].font = F(color=BLUE); S[a].fill = YEL
S["C5"] = "Assumption: WV state 6 % plus Morgantown's 1 % municipal sales tax. Confirm with the city."
S["C6"] = "Assumption: 10 % for missed items, waste and price moves."
S["C7"] = "From the drawing model (rooms of all three levels)."
S["C8"] = "From the drawing model (four levels incl. the attic)."
for a in ("C5", "C6", "C7", "C8"): S[a].font = F(italic=True, size=9)
for a in ("A4", "A5", "A6", "A7", "A8"): S[a].font = F(bold=(a == "A4"))
TR = ["Mechanical", "Plumbing", "Electrical", "Insulation", "Drywall & framing", "Finishes", "Appliances"]
row0 = 10
for i, h in enumerate(["Trade", "441 Baird", "390 Forest", "Both houses", "441 share of trade", "390 share of trade", "Cost per sf 441 / 390"], 1):
    cl = S.cell(row=row0, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.alignment = Alignment(wrap_text=True, horizontal="center"); cl.border = BOX
S.row_dimensions[row0].height = 30
for j, t in enumerate(TR):
    R = row0 + 1 + j
    S.cell(row=R, column=1, value=t)
    S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"441",{RNG("C")},$A{R})')
    S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"390",{RNG("C")},$A{R})')
    S.cell(row=R, column=4, value=f"=B{R}+C{R}")
    S.cell(row=R, column=5, value=f"=IF(D{R}=0,0,B{R}/D{R})"); S.cell(row=R, column=6, value=f"=IF(D{R}=0,0,C{R}/D{R})")
    S.cell(row=R, column=7, value=f'=TEXT(B{R}/$B$7,"$0.00")&" / "&TEXT(C{R}/$B$8,"$0.00")')
RT = row0 + 1 + len(TR)
S.cell(row=RT, column=1, value="Materials subtotal")
for col in "BCD": S[f"{col}{RT}"] = f"=SUM({col}{row0 + 1}:{col}{RT - 1})"
S[f"E{RT}"] = f"=IF(D{RT}=0,0,B{RT}/D{RT})"; S[f"F{RT}"] = f"=IF(D{RT}=0,0,C{RT}/D{RT})"; S[f"G{RT}"] = f'=TEXT(B{RT}/$B$7,"$0.00")&" / "&TEXT(C{RT}/$B$8,"$0.00")'
S.cell(row=RT + 1, column=1, value="Sales tax")
for col in "BC": S[f"{col}{RT + 1}"] = f"={col}{RT}*$B$5"
S[f"D{RT + 1}"] = f"=B{RT + 1}+C{RT + 1}"
S.cell(row=RT + 2, column=1, value="Contingency")
for col in "BC": S[f"{col}{RT + 2}"] = f"=({col}{RT}+{col}{RT + 1})*$B$6"
S[f"D{RT + 2}"] = f"=B{RT + 2}+C{RT + 2}"
S.cell(row=RT + 3, column=1, value="TOTAL with tax and contingency")
for col in "BCD": S[f"{col}{RT + 3}"] = f"=SUM({col}{RT}:{col}{RT + 2})"
S.cell(row=RT + 4, column=1, value="Per apartment (3 in each house)")
for col in "BC": S[f"{col}{RT + 4}"] = f"={col}{RT + 3}/3"
for R in range(row0 + 1, RT + 5):
    for i in range(1, 8):
        cl = S.cell(row=R, column=i); cl.border = BOX
        if cl.font is None or not cl.font.bold: cl.font = F(bold=R in (RT, RT + 3))
    for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
    for col in "EF": S[f"{col}{R}"].number_format = PCT
# where the money is not firm yet
R2 = RT + 7
S.cell(row=R2, column=1, value="How firm are these numbers?").font = F(True)
for i, h in enumerate(["Price status", "441 Baird", "390 Forest", "Both houses", "Lines"], 1):
    cl = S.cell(row=R2 + 1, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
for j, stt in enumerate(["Store price", "Budget - buy local", "Allowance - get quote", "No price - get quote"]):
    R = R2 + 2 + j
    S.cell(row=R, column=1, value=stt)
    S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"441",{RNG("Z")},$A{R})')
    S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"390",{RNG("Z")},$A{R})')
    S.cell(row=R, column=4, value=f"=B{R}+C{R}")
    S.cell(row=R, column=5, value=f'=COUNTIF({RNG("Z")},$A{R})')
    for i in range(1, 6): S.cell(row=R, column=i).border = BOX; S.cell(row=R, column=i).font = F()
    for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
# where to buy
R3 = R2 + 8
S.cell(row=R3, column=1, value="Where the cheapest price is (store-priced lines)").font = F(True)
for i, h in enumerate(["Store", "441 Baird", "390 Forest", "Both houses", "Lines"], 1):
    cl = S.cell(row=R3 + 1, column=i, value=h); cl.font = F(True, "FFFFFF"); cl.fill = HDR; cl.border = BOX
stores = ["Home Depot", "Lowe's", "Menards", "Amazon"]
others = sorted({x for c in catalog.C for x in [table(c[0], c[6])[0].get(k, (0, 0, None))[2] for k in ("Local", "Online")] if x})
for j, stn in enumerate(stores + others):
    R = R3 + 2 + j
    S.cell(row=R, column=1, value=stn)
    S.cell(row=R, column=2, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"441",{RNG("U")},$A{R})')
    S.cell(row=R, column=3, value=f'=SUMIFS({RNG("Y")},{RNG("B")},"390",{RNG("U")},$A{R})')
    S.cell(row=R, column=4, value=f"=B{R}+C{R}"); S.cell(row=R, column=5, value=f'=COUNTIF({RNG("U")},$A{R})')
    for i in range(1, 6): S.cell(row=R, column=i).border = BOX; S.cell(row=R, column=i).font = F()
    for col in "BCD": S[f"{col}{R}"].number_format = MONEY0
# chart
ch = BarChart(); ch.type = "bar"; ch.grouping = "clustered"; ch.title = "Materials by trade (before tax)"
data = Reference(S, min_col=2, max_col=3, min_row=row0, max_row=RT - 1); cats = Reference(S, min_col=1, min_row=row0 + 1, max_row=RT - 1)
ch.add_data(data, titles_from_data=True); ch.set_categories(cats); ch.height = 9; ch.width = 18
ch.roundedCorners = False; ch.legend.overlay = False; ch.title.overlay = False; ch.x_axis.delete = False; ch.y_axis.delete = False
ch.y_axis.numFmt = '$#,##0'; ch.y_axis.majorGridlines = None
S.add_chart(ch, "I4")
S.freeze_panes = "A4"

# ------------------------------------------------------------------ Local suppliers
LS = wb.create_sheet("Local suppliers")
hdr(LS, 1, ["Name", "Trade", "Address", "Phone", "Website", "Carries", "Sells to", "Note"], [32, 16, 34, 16, 34, 40, 20, 50])
seen = set(); r = 2
for s_ in LOCAL:
    nm = (s_.get("name") or "").strip()
    key = re.sub(r"[^a-z]", "", nm.lower())[:18]
    if not nm or key in seen: continue
    seen.add(key)
    vals = [nm, s_.get("trade", ""), s_.get("address", ""), s_.get("phone", ""), s_.get("url", ""), s_.get("carries", ""), s_.get("sells_to", ""), s_.get("note", "")]
    for i, v in enumerate(vals, 1):
        cl = LS.cell(row=r, column=i, value=v); cl.font = F(); cl.border = BOX; cl.alignment = Alignment(wrap_text=True, vertical="top")
    r += 1
if MEN:
    vals = ["Menards (nearest store)", "All trades", MEN.get("nearest_store", ""), "", MEN.get("url", ""), "Lumber, drywall, plumbing, electrical, flooring, appliances", "Public",
            f"Delivers to Morgantown: {MEN.get('delivers_to_morgantown')}. {MEN.get('note', '')}"]
    for i, v in enumerate(vals, 1):
        cl = LS.cell(row=r, column=i, value=v); cl.font = F(); cl.border = BOX; cl.alignment = Alignment(wrap_text=True, vertical="top")
LS.freeze_panes = "A2"

# ------------------------------------------------------------------ Notes
N = wb.create_sheet("Notes")
N.column_dimensions["A"].width = 120
notes = [
 ("HOW TO USE", True),
 ("Materials: one line per item per house. Filter by House or Trade (the header row has filters). Blue cells are inputs: replace any price with a quote and the totals update.", False),
 ("Best price = the lowest store price seen for that line. For large items (furnaces, condensers, coils, water heaters, appliances, panels, dehumidifier) only Morgantown-area stores and local suppliers count; Amazon and online shippers are shown greyed for reference only.", False),
 ("Price status: 'Store price' = a listed price. 'Budget - buy local' = only an online/reference price exists; buy the item locally and expect a similar price. 'Allowance - get quote' = no listed price (dealer-only equipment or a mix of small parts); the figure is an estimate. 'No price - get quote' = not priced; it adds $0 to the totals.", False),
 ("DESIGN - do not substitute: the drawings depend on this exact type or size (cabinet width, venting type, side-discharge condenser, breaker brand, door core, appliance width). An equal is only OK if it meets every point in 'Why it can't change'.", False),
 ("", False),
 ("SCOPE AND QUANTITIES", True),
 ("Interior gut only: windows, entry doors, siding, roof and foundation stay (DM-001). Labor is not included, except the spray-foam line, which is priced installed (a sub does it).", False),
 ("Quantities come from the drawing models (rooms, fixtures, devices, circuits, registers, F-001 / I-001 for 441). Pipe, wire and duct lengths are estimates per fixture / circuit / register: about ±15 %. 390 has no insulation or finish set yet, so its insulation and wall areas are measured from the model with stated assumptions.", False),
 ("390 attic baths are counted as tubs until you decide on the walk-in showers.", False),
 ("441 F-1 must be a downflow-capable 14 in. furnace (Carrier 59TP6 class). The Goodman GR9T priced for F-2 and 390 F-B is upflow/horizontal only.", False),
 ("Panels are Square D Homeline, so every breaker must be Homeline (retail 'C'/'CP' packages are the same breaker). Dual-function / GFCI types are what the E sets call for.", False),
 ("Spray foam (I01) is priced as DIY kits (materials only, about $1.57 per board ft). Installed by a Morgantown sub it runs about $1.00-1.60 per board ft including labor, so a sub is likely cheaper than doing it yourself: Ultra Seal (Morgantown) and Ameri-Foam (Albright) quote it.", False),
 ("441 dryers: the M sets give each one a 4 in. vent to the outside, so a cheaper vented 24 in. dryer works as well as the heat-pump model priced.", False),
 ("Countertops: priced as laminate (budget). White quartz from a local fabricator runs roughly $70-100 per sq ft installed: get a quote (Preferred Surfaces, Morgantown).", False),
 ("", False),
 ("PRICES", True),
 ("Found with web searches in December 2026 and read from search-result text, not from live product pages. Some listings are older snapshots or sale prices. Treat them as a comparison, and check the live price and stock before buying.", False),
 ("Menards' nearest store is in Westover (borders Morgantown). Home Depot and Lowe's have Morgantown stores. Local supply houses (Ferguson, State Electric, CED, Koval, 84 Lumber...) don't post prices: call them with this list for a quote; contractor pricing there is often lower than retail for pipe, wire and HVAC parts.", False),
 ("Sales tax and contingency are inputs on the Summary sheet.", False),
]
for i, (t, b) in enumerate(notes, 1):
    cl = N.cell(row=i, column=1, value=t); cl.font = F(bold=b, size=11 if b else 10); cl.alignment = Alignment(wrap_text=True, vertical="top")
wb.move_sheet("Notes", offset=-2)
wb.save(OUT); print("saved", OUT, "lines", LAST - 1)
