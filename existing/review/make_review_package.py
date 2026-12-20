"""Professional review package: one bookmarked PDF per building (cover + sheet index + the current sets) and a cover memo.

Run from anywhere:  python3 existing/review/make_review_package.py
Writes existing/review/Review-Package/ and existing/review/Review-Package.zip."""
import datetime, io, os, re, subprocess, zipfile
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
DWG = os.path.normpath(os.path.join(HERE, "..", "drawings"))
OUT = os.path.join(HERE, "Review-Package")
DATE = "19 December 2026"
SETS = {
    "441": ("441 Baird St", "Two dwelling units (Apt A: first floor + basement; Apt B: second floor)",
            ["441-Baird_Layout-Draft.pdf", "441-Baird_Demolition_Draft.pdf", "441-Baird_Structure_Draft.pdf",
             "441-Baird_Insulation_Draft.pdf", "441-Baird_Finishes_Draft.pdf", "441-Baird_Mechanical_Draft.pdf",
             "441-Baird_Plumbing_Draft.pdf", "441-Baird_Electrical_Draft.pdf"]),
    "390": ("390 Forest Ave", "Three dwelling units (lower, middle and upper + attic flats), 8 bedrooms, 7 baths",
            ["390-Forest_Builder-Set.pdf"]),
}
FIX = {"P-001": "PLUMBING NOTES, SCHEDULES, RISER DIAGRAMS", "G-001": "390 FOREST AVE: BUILDER SET, 8 BEDROOMS AND 7 BATHS IN THREE FLATS"}
DISC = {"G": "General", "A": "Architectural", "D": "Layout", "DM": "Demolition", "S": "Structure", "I": "Insulation / air sealing",
        "F": "Finishes", "M": "Mechanical", "MB": "Mechanical", "P": "Plumbing", "PB": "Plumbing", "E": "Electrical", "EB": "Electrical"}

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, spaceAfter=4, textColor=colors.HexColor("#1F2933"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=9, spaceAfter=3, textColor=colors.HexColor("#1F2933"))
B = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.2, leading=12.2, spaceAfter=3)
SM = ParagraphStyle("sm", parent=B, fontSize=8.2, leading=10.4)
BL = ParagraphStyle("bl", parent=B, leftIndent=12, bulletIndent=2)


def sheet_info(path):
    """[(page_index, sheet_no, title)] from each page's title-block corner."""
    out = []
    for i in range(len(PdfReader(path).pages)):
        t = subprocess.run(["pdftotext", "-f", str(i + 1), "-l", str(i + 1), "-x", "900", "-y", "560", "-W", "324", "-H", "232", path, "-"],
                           capture_output=True, text=True).stdout
        t = re.sub(r"\s+", " ", t)
        no = re.findall(r"\b((?:DM|MB|PB|EB|[GADSIFMPE])-\d{3})\b", t)
        m = re.search(r"SHEET TITLE (.*)", t); words = []
        for wd in (m.group(1).split() if m else []):                 # the title is upper case; the scale line starts with a lower-case word
            if re.search(r"[a-z]", wd):
                if words: break
                continue                                              # plan notes that bleed into the corner come first: skip them
            words.append(wd)
        title = " ".join(words)
        sn = no[-1] if no else f"p{i + 1}"
        out.append((i, sn, FIX.get(sn, title.strip().rstrip(":"))))
    return out


def table(rows, widths, head=True, fs=8.2):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("FONT", (0, 0), (-1, -1), "Helvetica", fs), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9CED6")), ("LEFTPADDING", (0, 0), (-1, -1), 4),
          ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2F3B4C")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", fs)]
    t.setStyle(TableStyle(st)); return t


HD = ParagraphStyle("hd", parent=SM, textColor=colors.white, fontName="Helvetica-Bold")


def P(rows, style=SM, head=True):
    return [[Paragraph(str(c), HD if head and j == 0 else style) for c in r] for j, r in enumerate(rows)]


# ---------------------------------------------------------------- per-building review sets
os.makedirs(OUT, exist_ok=True)
index = {}
for key, (name, units, files) in SETS.items():
    sheets = []
    for f in files:
        sheets += [(f, *s) for s in sheet_info(os.path.join(DWG, f))]
    index[key] = sheets
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=(17 * inch, 11 * inch),
                            leftMargin=.8 * inch, rightMargin=.8 * inch, topMargin=.7 * inch, bottomMargin=.6 * inch)
    rows = [["Sheet", "Discipline", "Title"]] + [[s[2], DISC.get(s[2].split("-")[0], ""), s[3]] for s in sheets]
    half = (len(rows) + 1) // 2
    left, right = rows[:half], [rows[0]] + rows[half:]
    story = [Paragraph(f"{name}, Morgantown, WV: drawing set for professional review", ParagraphStyle("c", parent=H1, fontSize=22, spaceAfter=8)),
             Paragraph(f"{units}. County parcel 31-13-0029-0083 (both buildings on one parcel). Interior gut, all-electric.", B),
             Paragraph(f"Issued for review {DATE}. {len(sheets)} sheets, 11 x 17. Not for construction. Read with the cover memo "
                       "(00_Review-Memo.pdf). Bookmarks in this PDF jump to each sheet.", B), Spacer(1, 10),
             Table([[table(P(left), [0.9 * inch, 1.5 * inch, 4.6 * inch]), table(P(right), [0.9 * inch, 1.5 * inch, 4.6 * inch])]],
                   colWidths=[7.3 * inch, 7.3 * inch], style=[("VALIGN", (0, 0), (-1, -1), "TOP")])]
    doc.build(story)
    w = PdfWriter()
    cover = PdfReader(io.BytesIO(buf.getvalue()))
    for pg in cover.pages: w.add_page(pg)
    w.add_outline_item("Cover and sheet index", 0)
    n = len(cover.pages)
    for f in files:
        r = PdfReader(os.path.join(DWG, f))
        for pg in r.pages: w.add_page(pg)
    for k, (f, i, no, title) in enumerate(sheets):
        w.add_outline_item(f"{no}  {title}"[:90], n + k)
    w.add_metadata({"/Title": f"{name} - drawing set for professional review", "/Subject": f"Issued for review {DATE}"})
    with open(os.path.join(OUT, f"{'01' if key == '441' else '02'}_{name.replace(' ', '-')}_Review-Set.pdf"), "wb") as fh: w.write(fh)

# ---------------------------------------------------------------- cover memo
doc = SimpleDocTemplate(os.path.join(OUT, "00_Review-Memo.pdf"), pagesize=letter, leftMargin=.75 * inch, rightMargin=.75 * inch,
                        topMargin=.7 * inch, bottomMargin=.7 * inch, title="Review request - 441 Baird St and 390 Forest Ave")
s = []
s += [Paragraph("Request for professional review", H1),
      Paragraph(f"<b>441 Baird St and 390 Forest Ave, Morgantown, WV 26505</b> &nbsp;·&nbsp; county parcel 31-13-0029-0083 &nbsp;·&nbsp; {DATE}", B),
      Paragraph("Owner contact: ______________________________ &nbsp; Phone / email: ______________________________", B)]

s += [Paragraph("1. What we are asking", H2)]
for t in ["Review the two drawing sets for code compliance and constructability, and redline the PDFs; we will revise and reissue.",
          "Tell us what you need to take responsible charge and seal the work for permit, or confirm that the City of Morgantown does not "
          "require a design professional's seal for part of it (for example the two-unit building).",
          "Tell us which items need a licensed engineer instead (we expect: new beams, posts and footings; possibly the mechanical, "
          "plumbing and electrical design for the three-unit building).",
          "Quote the fee for review only, and for review plus seal."]:
    s.append(Paragraph(t, BL, bulletText="•"))

s += [Paragraph("2. The project", H2), table(P([
    ["", "441 Baird St", "390 Forest Ave"],
    ["Use", "Two dwelling units (rental)", "Three dwelling units (rental), 8 bedrooms, 7 baths"],
    ["Units", "Apt A: first floor + basement (basement has its own small kitchen); Apt B: second floor", "Lower, middle, and upper + attic flats"],
    ["Scope", "Interior gut; some interior walls moved; new beams (to be sized by an engineer)",
     "Interior gut; foundation, exterior walls, siding, windows, roof and floor framing stay"],
    ["Built", "1911", "1911 era"],
    ["Energy", "All-electric, no gas", "All-electric, no gas"]]), [1.0 * inch, 2.9 * inch, 3.1 * inch])]

s += [Paragraph("3. How the drawings were made (and their limits)", H2)]
for t in ["Existing conditions come from the owner's phone 3D scans and county GIS data. <b>There is no survey</b>; lot lines are from county GIS. "
          "Room sizes, joist sizes and directions (marked ASSUMED), and ceiling heights must be field verified.",
          "The sets are produced from one computer model, so plans, schedules and calculations agree with each other; the model checks "
          "pipes against ducts, joists and the roof, and the text on every sheet for overlaps.",
          "Every sheet is marked PRELIMINARY / DRAFT and is not stamped. Structural members are placeholders for the engineer.",
          "Editable files: the PDFs are vector at 1/4 in. = 1 ft on 11 x 17 and import into AutoCAD (PDFIMPORT) or Revit at scale. "
          "DXF plans can be exported on request."]:
    s.append(Paragraph(t, BL, bulletText="•"))

s += [Paragraph("4. Code basis as drawn, and the questions it raises", H2)]
for t in ["Sheets cite the <b>IRC 2018 / IMC as adopted in West Virginia</b> and <b>NEC 2020</b>, each marked to confirm the editions Morgantown enforces.",
          "<b>390 Forest Ave has three units.</b> We expect the IBC (Group R-2) and the existing-building code (IEBC) to govern rather than the IRC. "
          "Please confirm the occupancy, the alteration level for a full interior gut, and what that triggers: dwelling-unit fire separations, "
          "means of egress, and whether automatic sprinklers (NFPA 13R) are required. This is our biggest open question.",
          "441 Baird St is drawn as a two-family dwelling under the IRC, with a 1-hour floor between the units and listed firestops at every penetration.",
          "Both buildings are from about 1911: the sets call for lead and asbestos testing before demolition."]:
    s.append(Paragraph(t, BL, bulletText="•"))

s += [Paragraph("5. Key design data", H2), table(P([
    ["System", "441 Baird St", "390 Forest Ave"],
    ["Heating / cooling", "Apt A: 2-ton heat pump + downflow air handler, 10 kW backup, 700 CFM. Apt B: 1.5-ton + wall air handler, 8 kW, 600 CFM.",
     "Lower and middle: 1.5-ton + 5 kW, 600 CFM each. Upper: 2-ton + 10 kW, 700 CFM, two zones with bypass."],
    ["Design basis", "Manual J (simplified, written out on the sheets): 9 F heating, 87 F cooling. Backup strips alone carry the loss at -15 F. "
     "Heat-control window film is part of the cooling design.", "Same"],
    ["Ducts", "Trunks 16 x 8 (basement) and 14 x 8 (attic, R-8, leakage test); round branches sized per room.",
     "14 x 8 trunk per flat in a joist bay; round branches sized per room."],
    ["Electrical", "Meter socket with disconnects: Apt A 175 A panel + 100 A basement panel; Apt B 175 A. Service calc 287 A (standard method).",
     "Three-position meter stack, 400 A bus; 150 / 150 / 200 A meter-mains. Service calc 376 A (standard method)."],
    ["Water heating", "Electric tanks in each unit's closet (55 gal with leak shutoff in Apt A; 50 gal in Apt B).", "Electric tanks, 50 / 50 / 55 gal."],
    ["Finishes", "One waterproof LVP floor throughout; direct-to-stud tub wall kits; no tile.", "Same"]]), [1.0 * inch, 3.0 * inch, 3.0 * inch])]

s += [Paragraph("6. Known open items (we want your direction on these)", H2), table(P([
    ["#", "Building", "Item"],
    ["1", "441", "No basement wall stands under Apt A's first-floor mechanical closet any more: the engineer checks the joists under the water heater (about 650 lb full) and post P6 of contingency beam B-4 (S-001, S-101)."],
    ["2", "441", "The basement has its own small kitchen within Apt A: please confirm zoning treats it as part of Apt A, not a third unit."],
    ["3", "441", "Beams B-1 to B-3, their posts and footings: engineer to size (soil bearing assumed 1,500 psf)."],
    ["4", "390", "Existing stairs: guard height at the open well (36 in. minimum) and handrails to be checked."],
    ["5", "Both", "Outdoor heat pumps near the lot line (390's pocket west of the deck; 441's notch): confirm the city's setback rule for equipment."],
    ["6", "Both", "New meter equipment needs Mon Power's approval before purchase."]]), [0.3 * inch, 0.7 * inch, 6.0 * inch]),
      Paragraph("<b>Settled with the code official (owner, Dec 2026):</b> the 441 basement bedroom needs no emergency escape opening; the 390 lower-flat "
                "bedroom window is acceptable as is; the 390 Apt B water heater's front clearance is acceptable as drawn. "
                "441's two apartment dryers are now ventless heat-pump units, so the dryer vent caps that sat close to the lot line are gone.", B)]

s += [PageBreak(), Paragraph("7. What is in this package", H2)]
for t in ["00_Review-Memo.pdf: this memo.",
          f"01_441-Baird-St_Review-Set.pdf: cover, sheet index and {len(index['441'])} sheets (layout, demolition, structure, insulation, finishes, mechanical, plumbing, electrical).",
          f"02_390-Forest-Ave_Review-Set.pdf: cover, sheet index and {len(index['390'])} sheets (general, architectural, electrical, mechanical, plumbing)."]:
    s.append(Paragraph(t, BL, bulletText="•"))
for key in ("441", "390"):
    name = SETS[key][0]
    rows = [["Sheet", "Title"]] + [[x[2], x[3]] for x in index[key]]
    s += [Spacer(1, 6), Paragraph(f"Sheet index: {name}", ParagraphStyle("h3", parent=H2, fontSize=10)), table(P(rows), [0.8 * inch, 6.2 * inch])]
doc.build(s)

# ---------------------------------------------------------------- zip
zp = os.path.join(HERE, "Review-Package.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(OUT)): z.write(os.path.join(OUT, f), os.path.join("Review-Package", f))
print("wrote", OUT, "and", zp, {k: len(v) for k, v in index.items()})
