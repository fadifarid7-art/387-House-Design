"""Lowe's quote workbook: the material list split by building and by project stage, with NO house names or addresses.

Reads Material_List_441_390.xlsx (built by build.py) and writes Lowes_Quote_Lists.xlsx:
  - "How to use"  : stages, columns, rules for the person / chat making the Lowe's lists
  - "Building 1"  : the two-apartment house, one block per stage
  - "Building 2"  : the three-apartment house, one block per stage
  - "Summary"     : estimate vs Lowe's total per stage and building (formulas)
Run: python3 lowes_quotes.py  (after build.py)."""
import math, os, re, sys
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Material_List_441_390.xlsx")
OUT = os.path.join(HERE, "Lowes_Quote_Lists.xlsx")
BUILDING = {"441": "Building 1", "390": "Building 2"}

STAGES = [
    (1, "Framing and blocking", ["D05", "D06"]),
    (2, "Plumbing rough-in (tubs, valves, pipe, water heaters)",
     ["P05", "P06", "F23", "P01", "P01L", "P02", "P02P", "P03", "P13", "P14", "P15", "P16", "P17", "P18", "P19", "P20", "P21", "P22",
      "P26", "P27", "P28", "P29"]),
    (3, "Heating / cooling rough-in (ducts, vents, equipment)",
     ["M01", "M01B", "M01D", "M03", "M06", "M07", "M08", "M09", "M27", "M12", "M16", "M17", "M18", "M19", "M20", "M21", "M22", "M23",
      "M24", "M25", "M11"]),
    (4, "Electrical rough-in (service, panels, breakers, wire, boxes, fans)",
     ["E35", "E36", "E37", "E38", "E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E29", "E31", "E32", "E33", "E10", "E11",
      "E12", "E13", "E13R", "E30", "E30B", "E34", "E39", "E14", "E22", "E24", "E26", "E27", "E28"]),
    (5, "Insulation and air sealing", ["I03", "I04", "I05", "I06", "I07", "I08", "I09", "I10", "I11"]),
    (6, "Drywall", ["D01", "D02", "D04"]),
    (7, "Finishes (paint, trim, doors, cabinets, counters, floors)",
     ["F06", "F05", "F07", "F08", "F09", "F10", "F11", "F12", "F13", "F14", "F15", "F16", "F01", "F24", "F26", "F27", "F04", "F17", "F21", "F22"]),
    (8, "Fixtures and trim-out (toilets, vanities, faucets, devices, lights)",
     ["P04", "P07", "P08", "P09", "P09L", "P10", "P11", "P12", "F25", "E15", "E16", "E17", "E18", "E19", "E20", "E20H", "E20W", "E21", "E23", "E23S", "E25", "F18", "F19", "F20", "F20W"]),
    (9, "Appliances", ["A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10"]),
]
NOT_LOWES = {  # bought elsewhere and Lowe's has no real equivalent: listed for the stage total only
    "M01": "HVAC supplier (matched system)", "M01B": "HVAC supplier (matched system)", "M01D": "HVAC supplier (matched system)",
    "M03": "HVAC supplier (matched system)", "M06": "HVAC supplier (matched system)", "M07": "HVAC supplier (matched system)",
    "M18": "sheet-metal shop", "E35": "electrical supply house + power company OK", "E36": "electrical supply house + power company OK",
    "E37": "electrical supply house", "E38": "electrical supply house"}
COMPARE = {  # owner plans to buy elsewhere; price the closest Lowe's equivalent to compare
    "F01": "owner's pick is NuCore Cedar Point (Floor & Decor)", "F24": "must match the floor (Floor & Decor)",
    "F19": "owner's pick is an Amazon LED mirror", "F20": "owner's pick is an Amazon LED mirror", "F18": "Amazon set is cheaper",
    "A01": "Costco price to beat", "A02": "Costco price to beat", "M24": "ducted AprilAire-type unit, online",
    "F16": "may go to a local fabricator / laminate shop"}
SHARED = {"E12", "E13", "E13R", "E34"}  # one reel / coil covers both buildings

NAMES = re.compile(r"441|390|baird|forest|morgantown", re.I)


def scrub(t):
    """Remove house numbers, street names and the drawing tags that would identify a house."""
    t = str(t or "")
    t = re.sub(r"\s*\([^()]*(?:441|390)[^()]*\)", "", t)                 # "(441 AH-2)", "(390 A and C)"
    t = re.sub(r",?\s*(?:441|390)\b[^,;)]*", "", t)                       # ", 390 Apt C E/S windows"
    t = re.sub(r"\b(?:AH|HP|WH|SP|MB|DV|DH|EF|RH)-[A-Z0-9]+\b", "", t)     # equipment tags
    t = re.sub(r"\s{2,}", " ", t).replace(" ,", ",").replace("( )", "").replace("()", "").strip(" ,;:")
    if NAMES.search(t): t = NAMES.sub("", t)
    return t.strip()


src = openpyxl.load_workbook(SRC, data_only=True)["All materials"]
hdr = [c.value for c in src[1]]
C = {k: hdr.index(k) for k in hdr if k}
rows = {}
for r in src.iter_rows(min_row=2, values_only=True):
    if not r[C["ID"]] or r[C["House"]] not in BUILDING: continue
    rows[(r[C["ID"]], r[C["House"]])] = r
placed = {i for _, _, ids in STAGES for i in ids}
missing = sorted({k[0] for k in rows} - placed)
if missing: sys.exit(f"lines not in any stage: {missing}")

wb = openpyxl.Workbook()
INK, GREY, BLUE = "1F2933", "F2F4F7", "1F4E9A"
thin = Side(style="thin", color="C9CED6")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor="2F3B4C")
SF = PatternFill("solid", fgColor="DCE3EC"); INPUT = PatternFill("solid", fgColor="FFF7D6")

# ---------------- How to use
ws = wb.active; ws.title = "How to use"
lines = [
    ("Lowe's quote lists: renovation material, by building and by stage", True),
    ("Two buildings, quoted separately and one stage at a time. No addresses or names appear here on purpose: name every Lowe's list or quote only 'Building 1 - Stage N' or 'Building 2 - Stage N'.", False),
    ("Building 1: two apartments. Building 2: three apartments. Both are full interior guts, all-electric.", False),
    ("", False),
    ("Stages (buy in this order)", True),
] + [(f"  Stage {n}: {name}", False) for n, name, _ in STAGES] + [
    ("", False),
    ("Columns", True),
    ("  Spec / model to look for: the item we priced. A Lowe's item that meets 'Must match' is fine (any brand).", False),
    ("  Qty: what to put on the list. Our est. $: the best price we found (any store); Our est. total = Qty x Our est. $.", False),
    ("  Yellow cells are for Lowe's: Lowe's item #, Lowe's $ (each, after any Pro / volume price), Lowe's notes. Lowe's total and Difference fill in.", False),
    ("  Quote at Lowe's?  Yes = put it on the Lowe's list.  Compare = the owner plans to buy it elsewhere; price the closest Lowe's match anyway.", False),
    ("  Not at Lowe's = specialty item (HVAC equipment, utility meter gear): leave the Lowe's cells blank; it is listed so the stage total is complete.", False),
    ("  Shared reels (10/3, 6/3, 6/2 wire): one reel covers both buildings. It is on Building 1's list; if Building 2 goes first, move it there.", False),
    ("", False),
    ("Prices in 'Our est. $' are online snapshots from December 2026. Lowe's Pro / volume quotes on large orders are often 5-15 % below shelf price.", False),
]
for i, (t, b) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = Font(bold=b, size=13 if i == 1 else 11, color=INK)
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 130

# ---------------- building sheets
COLS = ["Stage", "Line", "Item", "Spec / model to look for", "Must match", "Unit", "Qty", "Our est. $", "Our est. total",
        "Quote at Lowe's?", "Lowe's item #", "Lowe's $", "Lowe's total", "Difference (Lowe's - est.)", "Lowe's notes"]
W = [7, 7, 46, 48, 40, 10, 7, 11, 13, 14, 14, 11, 13, 14, 30]
L = {k: get_column_letter(i + 1) for i, k in enumerate(COLS)}
stage_tot = {}                                   # (building, stage) -> (est cell, lowes cell)
for house, bname in BUILDING.items():
    ws = wb.create_sheet(bname)
    for i, k in enumerate(COLS, 1):
        c = ws.cell(row=1, column=i, value=k); c.font = H; c.fill = HF; c.border = BOX
        c.alignment = Alignment(wrap_text=True, vertical="center"); ws.column_dimensions[get_column_letter(i)].width = W[i - 1]
    ws.row_dimensions[1].height = 32; ws.freeze_panes = "D2"
    R = 2
    for n, name, ids in STAGES:
        ws.cell(row=R, column=1, value=f"Stage {n}: {name}").font = Font(bold=True, color=INK, size=12)
        for i in range(1, len(COLS) + 1): ws.cell(row=R, column=i).fill = SF
        R += 1; first = R
        for iid in ids:
            r = rows.get((iid, house))
            q = r[C["Qty"]] if r else 0
            if iid in SHARED:                                    # whole reels, bought with Building 1
                q = math.ceil(sum((rows.get((iid, h)) or [0] * len(hdr))[C["Qty"]] or 0 for h in BUILDING)) if house == "441" else 0
                if q == 0 and r is None: continue
            if not r and not q: continue
            if r is None: r = rows.get((iid, "390")) or rows.get((iid, "441"))
            if not q: continue
            how = "Not at Lowe's" if iid in NOT_LOWES else "Compare" if iid in COMPARE else "Yes"
            note = NOT_LOWES.get(iid) or COMPARE.get(iid) or ("one reel covers both buildings" if iid in SHARED else "")
            vals = {"Stage": n, "Line": iid, "Item": scrub(r[C["Item"]]), "Spec / model to look for": scrub(r[C["Buy this (spec / model)"]]),
                    "Must match": scrub(r[C["What has to match"]]), "Unit": scrub(r[C["Unit"]]), "Qty": q,
                    "Our est. $": r[C["Price used"]], "Quote at Lowe's?": how, "Lowe's notes": note}
            for k, v in vals.items():
                c = ws.cell(row=R, column=COLS.index(k) + 1, value=v); c.border = BOX
                c.alignment = Alignment(wrap_text=True, vertical="top")
            ws[f"{L['Our est. total']}{R}"] = f"=IF({L['Our est. $']}{R}=\"\",0,{L['Qty']}{R}*{L['Our est. $']}{R})"
            ws[f"{L['Lowe\'s total']}{R}"] = f"=IF({L['Lowe\'s $']}{R}=\"\",\"\",{L['Qty']}{R}*{L['Lowe\'s $']}{R})"
            ws[f"{L['Difference (Lowe\'s - est.)']}{R}"] = f"=IF({L['Lowe\'s $']}{R}=\"\",\"\",{L['Lowe\'s total']}{R}-{L['Our est. total']}{R})"
            for k in ("Lowe's item #", "Lowe's $"):
                ws[f"{L[k]}{R}"].fill = INPUT; ws[f"{L[k]}{R}"].font = Font(color=BLUE)
            for k in ("Our est. total", "Lowe's total", "Difference (Lowe's - est.)"): ws[f"{L[k]}{R}"].border = BOX
            for k in ("Our est. $", "Our est. total", "Lowe's $", "Lowe's total", "Difference (Lowe's - est.)"):
                ws[f"{L[k]}{R}"].number_format = '"$"#,##0.00'
            if how == "Not at Lowe's":
                for i in range(1, len(COLS) + 1): ws.cell(row=R, column=i).font = Font(color="7A828E", italic=True)
            R += 1
        last = R - 1
        ws.cell(row=R, column=COLS.index("Item") + 1, value=f"Stage {n} total").font = Font(bold=True)
        e = f"{L['Our est. total']}{R}"; lw = f"{L['Lowe\'s total']}{R}"
        ws[e] = f"=SUM({L['Our est. total']}{first}:{L['Our est. total']}{last})"
        ws[lw] = f"=SUM({L['Lowe\'s total']}{first}:{L['Lowe\'s total']}{last})"
        ws[f"{L['Difference (Lowe\'s - est.)']}{R}"] = (f"=IF(COUNT({L['Lowe\'s $']}{first}:{L['Lowe\'s $']}{last})=0,\"\","
                                                       f"{lw}-SUMIFS({L['Our est. total']}{first}:{L['Our est. total']}{last},{L['Lowe\'s $']}{first}:{L['Lowe\'s $']}{last},\"<>\"))")
        for k in (e, lw, f"{L['Difference (Lowe\'s - est.)']}{R}"):
            ws[k].font = Font(bold=True); ws[k].number_format = '"$"#,##0'
        stage_tot[(bname, n)] = (f"'{bname}'!{e}", f"'{bname}'!{lw}", f"'{bname}'!{L['Difference (Lowe\'s - est.)']}{R}")
        R += 2

# ---------------- summary
ws = wb.create_sheet("Summary", 1)
hd = ["Stage", "Building 1 est.", "Building 1 Lowe's", "Building 1 diff. (priced lines)", "Building 2 est.", "Building 2 Lowe's", "Building 2 diff. (priced lines)"]
for i, k in enumerate(hd, 1):
    c = ws.cell(row=1, column=i, value=k); c.font = H; c.fill = HF; c.alignment = Alignment(wrap_text=True); c.border = BOX
    ws.column_dimensions[get_column_letter(i)].width = 62 if i == 1 else 16
for j, (n, name, _) in enumerate(STAGES, 2):
    ws.cell(row=j, column=1, value=f"Stage {n}: {name}").border = BOX
    for k, b in enumerate(BUILDING.values()):
        for m in range(3):
            c = ws.cell(row=j, column=2 + 3 * k + m, value=f"={stage_tot[(b, n)][m]}"); c.number_format = '"$"#,##0'; c.border = BOX
T = len(STAGES) + 2
ws.cell(row=T, column=1, value="Materials total (before tax)").font = Font(bold=True)
for col in range(2, 8):
    cl = get_column_letter(col); c = ws.cell(row=T, column=col, value=f"=SUM({cl}2:{cl}{T - 1})")
    c.font = Font(bold=True); c.number_format = '"$"#,##0'
ws.cell(row=T + 2, column=1, value="Estimates include specialty items Lowe's does not sell (grey in the building sheets). Tax and contingency are not included.").font = Font(italic=True, color="5B6470")

# no names anywhere
for s in wb.worksheets:
    for row in s.iter_rows(values_only=True):
        for v in row:
            if isinstance(v, str) and not v.startswith("=") and NAMES.search(v): sys.exit(f"name left in {s.title}: {v[:80]}")
wb.save(OUT); print("wrote", OUT)
