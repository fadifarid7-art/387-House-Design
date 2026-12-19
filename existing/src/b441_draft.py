"""441 Baird St: layout drafts (D-101 to D-103). The owner approved draft 12 (2 Dec 2026); layout QC follows, then the trades.

Owner's brief (30 Nov 2026): full gut like 390. Each flat becomes 2 bedrooms, 2 baths, each bath private to its bedroom; least
disruptive. Each flat keeps its own entrance. The "storage" room on the first floor is the old staircase (it was one house). The
basement becomes a private apartment that shares the first-floor flat's electric (its own panel, to shut it off), heating and cooling,
and water (shut-off valves). The structure in the middle of the basement is a chimney: it comes out, basement to roof.

Owner's decisions for the trade sets (2 Dec 2026): mechanical first, then electrical, then plumbing. Electric ranges, as at 390
(dryers electric too). Owner, 14 Dec 2026: ALL-ELECTRIC, no gas at all (the tenants pay every utility): two heat-pump splits, the outdoor
units in the open notch behind the kitchens, one for AH-1 (first floor + basement), one for AH-2. Electrical choices
as at 390 (recessed downlights only, combo bath fan / lights, no outdoor outlets, Cat 6 + TV, doorbells).

Geometry is the scan export (Polycam, 5 Oct 2026) in feet, walls drawn 4 in. thick. TRUE orientation (QC M3, from a Street View photo,
the scan's doors and the county outline): the drawings' +x is WEST and +y is SOUTH, the house turned 180 deg from the labels on EX-202 /
EX-203; true north points down the sheet, about 8 deg toward +x. The y = 0 wall faces north (390 and the deck), x = 0 faces east (the
first-floor doors and the outside stair), y = 29.95 faces south (Baird St, the basement door), x = 30.94 faces west.
Owner (QC M3): the north half under the first floor (y < 14.46) is solid ground, not dug. Owner (M8, 2 Dec 2026): on both floors the air handler
(was the furnace) and water heater move into today's W/D + linen spot (x 20.23 to 22.75, y 14.78 to 19.78, over the basement; doors on the hall side) and the
old mech. rooms (the old bath) become laundries (no linen closet: owner, 5 Dec); the basement storage stays one big room.
Run: python3 src/b441_draft.py  ->  drawings/441-Baird_Layout-Draft.pdf and drawings/png/D-101..D-103.png
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Arc, Circle, Ellipse, Rectangle, Polygon as MPoly  # noqa: E402
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheetx as sx  # noqa: E402
from sheetx import HERE  # noqa: E402

INK, GREY, AMB, RED = "#20242a", "#7a818a", "#b8860b", "#b3261e"
WALL, NEWW, FXE, MECH, OLD = "#2a2e33", "#a33a2c", "#1f5fa8", "#6a2c91", "#c9ced4"
T = 1 / 3                                        # drawn wall thickness (ft), as the scan sheets
D = os.path.join(HERE, "data")
SCAN = json.load(open(os.path.join(D, "441_polycam_plan.json")))
ORG = {"B": (7.68, 203.78 - (359.42 - 185.95)), "1": (453.32, 30.31), "2": (7.68, 486.78)}
SCAN_FL = {"B": "1", "1": "2", "2": "3"}

# outer faces of the shell (ft). The first floor has a recess on the west side (U9 on EX-202) that the second floor does not.
SHELL = {"1": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 29.95), (0, 29.95)],       # the west recess (U9) is closed in: owner, draft 5
         "1_today": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 16.92), (27.71, 16.92), (27.71, 23.04), (30.94, 23.04), (30.94, 29.95), (0, 29.95)],
         "2": [(0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 29.95), (0, 29.95)],
         "B": [(0, 14.46), (30.94, 14.46), (30.94, 29.95), (0, 29.95)]}
CHIMNEY = (12.4, 20.4, 15.02, 24.77)             # basement scan; it rises through the closets between the bedrooms
# Beams where bearing walls come out (owner, 4 Dec 2026). Joists ASSUMED north-south, 2 x 10 at 16 in. (verify): the bearing lines run east-west.
# The middle line (y 14.62) stands on the basement's north foundation wall on every floor; the hall opens to the kitchen through it on both
# floors (B-1, B-2). B-3 only if the engineer finds the old living-room wall (y 10.8) bearing. B-4 (a beam in the basement ceiling at y 19.945, for the old
# closet / laundry walls at y 18.4-19.3) is NOT drawn (owner, 5 Dec 2026): nothing in the basement ever held those walls, so they were probably only
# partitions; it stays a priced-if-needed contingency (CONTINGENT, S-001), decided when the basement ceiling is open. Flush with the
# joists (hangers), so ceilings stay flat. Sizes are preliminary, for pricing: the engineer sizes every beam, post and footing.
SHOW_NOTES = False                               # the layout sheets only: notes drawn on the plan itself (other sets draw the plan too)
BEAM_W = 5.25 / 12                               # 3-ply 1-3/4 in. LVL
BEAMS = [
    dict(tag="B-1", lvl="1", y=14.62, x0=12.4, x1=20.23, need=True, layer="1", posts=((12.565, 14.62), (20.065, 14.62)),
         size="3-ply 1-3/4 x 9-1/4 LVL", say="flush in the 2nd floor's floor framing; posts in the walls each side, down to the basement's north foundation wall"),
    dict(tag="B-2", lvl="2", y=14.62, x0=12.4, x1=20.23, need=True, layer="A", posts=((12.565, 14.62), (20.065, 14.62)),
         size="2-ply 1-3/4 x 9-1/4 LVL", say="flush in the 2nd floor's ceiling framing; posts over B-1's"),
    dict(tag="B-3", lvl="1", y=10.8, x0=0.165, x1=14.6, need=False, layer="1", posts=((0.165, 10.8), (14.4, 10.8)),
         size="4-ply 1-3/4 x 9-1/4 LVL (or deeper, dropped)", say="flush in the 2nd floor's floor framing over the living room; a post where the old walls met, on a new footing"),
]


CONTINGENT = [                                   # NOT drawn, not checked, not priced: only if the open framing shows the old walls at y 18.6 carried the joists
    dict(tag="B-4", lvl="B", y=19.945, x0=12.4, x1=20.23, size="3-ply 1-3/4 x 9-1/4 LVL", posts=((12.565, 19.945), (20.065, 19.945)),
         say="flush in the basement's ceiling under the new hall / bedroom 2 wall; two posts on new footings (24 x 24 x 12 in. min.)"),
]

STRC = "#7a4a12"                                 # structure (beams, posts) on the sheets
BEAM_LABEL = {"B-1": (16.3, 13.75), "B-2": (16.3, 13.75), "B-3": (7.4, 10.15)}


def beam_shape(b, grow=0.0):
    return box(b["x0"] - grow, b["y"] - BEAM_W / 2 - grow, b["x1"] + grow, b["y"] + BEAM_W / 2 + grow)


def beams_in_ceiling(fl):
    """The beams in a level's ceiling: the first floor's (B-1, B-3), the second floor's (B-2). The basement has none (B-4 is a contingency)."""
    return [b for b in BEAMS if b["lvl"] == fl]
B1 = (0.33, 14.62 + T / 2, 8.33, 14.62 + T / 2 + 5.0)          # bath 1 (inside faces), both floors: 8'-0" x 5'-0" in bedroom 1's north-east corner (owner, 3 Dec)
B1S = B1[3] + T / 2                              # its south wall (centre line)
B1W = B1[2] + T / 2                              # its west wall (centre line)
BR1_Y = B1[3] + T                                # bedroom 1's north face, south of the bath
BR1_LEG = (B1[2] + T, B1[1], 12.4, BR1_Y)        # bedroom 1's door end, west of the bath
PC1 = (B1[0] + 2.5, B1[1], B1[2], B1[1] + .5)              # pipe chases, 6 in. deep, behind each bath's toilet and vanity on both floors (plumbing):
PC2 = (23.52, 14.78, 28.11, 15.28)                         # the wall itself stands on the basement's north wall, so no pipe can go down inside it
S101_CHASE = (BR1_LEG[0], B1[1], 11.74, 15.2)    # first floor, the door end's north wall: the living room's two stacks (4 in. chase), over the basement
LIVING = [(0.33, 0.33, 19.31, 8.0), (0.33, 8.0, 15.34, 14.45)]   # the open living / dining room: the old bath 1 and the laundry are part of it
# M8 (owner): the mech. closets, both floors, in the old W/D + linen spot, over the basement; doors (bifolds) on the hall side
BATH2_X = 23.355                                 # bath 2's east wall (centre line), moved 5-1/4 in. west from 22.915 for the closet's depth (owner to OK)
MECH_BOX = (20.23, 14.78, BATH2_X - T / 2, 19.78)  # 35-1/2 in. clear by 60 in. (sized for the old furnace; the air handlers are smaller)
# the air handlers at the south end, fronts to the hall (east), in place of the furnaces (owner, 14 Dec 2026: all-electric). Apt A: AMST24 downflow,
# 17-9/16 in. wide (y) x 21 in. deep (x), over its supply opening in the floor; Apt B: AWST18 wall-mount, 20-1/4 in. wide x 16-1/8 in. deep, on its return platform
MAH = {"1": (20.56, 18.15, 22.31, 19.613), "2": (20.48, 17.84, 21.824, 19.528)}
MFURN = MAH["1"]                                  # (old name, kept for readers that want one box: the larger, AH-1)
MWH = (21.75, 15.87)                             # the water heater: electric, 50 / 55 gal, in a 26 in. pan (round) on the floor, front to the hall
MCHASE = (21.95, 16.96, BATH2_X - T / 2, 18.0)   # between them (smaller now: only the 2 in. condensate / pan drain stack), at the back: the risers' corner, OPEN (owner, 11 Dec 2026: no framed chase; the pipes run exposed, straight up and down), both closets
KSTACK = (20.27, 14.8, 20.94, 15.13)             # first floor only: the kitchen's supply stack (4 x 8 in.) in the closet's north-east corner
MDOOR = (15.15, 19.62)                           # bifolds on the hall side (y), about 54 in.
MSVC = [(17.4, 17.28, 19.9, 19.78), (17.4, 14.85, 19.9, 17.35)]   # 30 x 30 in. working space in the hall in front of each, doors open (M1305.1)
PBOX2 = (12.14, 14.78, 12.4, 15.12)              # 2nd floor: a 3 x 4 in. box at the soffit's height in bedroom 1's entry corner: the water pipes pass B-2's post
SOFFIT2 = [(12.73, 14.45), (19.9, 14.45), (19.9, 16.0), (14.07, 16.0), (14.07, 19.6), (12.73, 19.6)]   # 2nd floor: the soffit (7'-2") along the hall and across its mouth
LS_COVER_X = 22.1                                # both floors: the line set's 3 x 3 in. cover on the kitchen ceiling, closet to recess wall (MB-202)
KWASH = (24.35, 12.46, 26.4, 14.46)              # 24 in. washer under the kitchen's south counter, on bath 2's wet wall (owner, 3 Dec)
KDRY = (26.45, 12.46, 28.5, 14.46)               # 24 in. vented dryer beside it; its duct through the corner cabinet, out the west wall (owner)
NORTH = "true north: down the sheet"             # the drawn +y is true south
NORTH_VEC = (0.139, -0.990)                      # true north on paper (drawn frame)


def H(y, x0, x1):
    return (x0, y - T / 2, x1, y + T / 2)


def V(x, y0, y1):
    return (x - T / 2, y0, x + T / 2, y1)


# ------------------------------------------------------------------------------------------------ the flats (x, y in ft)
def flat(fl):
    """Partitions, rooms, doors and fixtures of one flat. fl '1' = first floor, '2' = second floor. Owner, 3 Dec 2026: bath 1 in bedroom 1's
    north-east corner, the old bath 1 and the laundry room taken out (one open living / dining / kitchen), washer and dryer under the counter."""
    one = fl == "1"
    walls = [
        H(14.62, 0.33, 12.73),                                 # bath 1 and bedroom 1's door end / living room: its wet wall
        H(B1S, 0.33, B1W + T / 2),                             # bath 1 / bedroom 1
        V(B1W, B1[1], BR1_Y),                                  # bath 1 / bedroom 1's door end
        H(14.62, 19.9, 30.61),                                 # kitchen / mech. closet, bath 2 (between them the hall is open to the kitchen)
        V(12.565, 14.62, 29.62),                               # bedroom 1 / hall, wardrobe
        H(19.945, 12.73, 30.61),                               # hall, bath 2 / bedroom 2, wardrobe
        V(14.855, 20.11, 29.62),                               # wardrobe / bedroom 2
        V(BATH2_X, 14.78, 19.78),                              # mech. closet / bath 2 (bath 2 against the west wall: owner); 5-1/4 in. west (M8)
        V(27.545, 23.2, 29.62), H(23.2, 27.71, 30.61),         # bedroom 2's closet, 6'-3"
        V(20.065, 14.78, 19.78),                               # mech. closet / hall: bifolds (M8); its kitchen side (y 14.62) is closed
        V(19.48, 5.09, 8.0),                                   # the short wall beside the fridge (the old bath's west wall, the rest of it gone)
    ]
    if one: walls += [S101_CHASE]                                 # Apt A's living-room stack, in a chase over the basement
    liv = round(sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in LIVING))
    br1 = round((12.4 - 0.33) * (29.62 - BR1_Y) + (BR1_LEG[2] - BR1_LEG[0]) * (BR1_LEG[3] - BR1_LEG[1]))
    br2 = round(12.36 * 9.51 + 2.9 * 3.09)                                    # plus the corner beside the 6'-3" closet
    rooms = [  # (name, inside faces, kind, label: at = position, size = text instead of W x L, rot = along y)
        ("Living / dining", (0.33, 0.33, 15.34, 14.45), None, dict(at=(8.4, 6.3), size=f"{liv} sf, open to the kitchen")),
        ("Kitchen", (15.34, 5.42, 30.61, 14.46), "L", dict(at=(25.2, 10.4), size="open to the hall and living")),
        ("Bedroom 1", (0.33, BR1_Y, 12.4, 29.62), None, dict(at=(9.2, 24.6), size=f"{br1} sf")),   # with its door end beside bath 1
        ("Bath 1", B1, None, dict(at=(4.25, 18.55), size="40 sf")),
        ("Bedroom 2", (15.02, 20.11, 27.38, 29.62), None, dict(at=(23.9, 26.3), size=f"{br2} sf")),
        ("Bath 2", (BATH2_X + T / 2, 14.78, 30.61, 19.78), None, dict(at=(26.7, 18.3))),
        ("Mech.\nAH-%s,\nWH-%s" % ((1, 1) if one else (2, 2)), MECH_BOX, "small", dict(at=(20.78, 17.3), size="")),   # in front of the risers
        ("Hall", (12.73, 14.62, 19.9, 19.78), "hall", dict(at=(16.0, 19.0) if one else (16.4, 16.6), size="")),
        ("Wardrobe", (12.73, 20.11, 14.69, 29.62), "small", dict(at=(13.8, 26.6), rot=True)),
        ("Closet", (27.71, 23.36, 30.61, 29.62), "small", {}),
    ]
    dims = [(0.33, 2.2, 19.31, 2.2, .4), (13.2, 0.33, 13.2, 14.45, .28),      # the open living / dining room (inside faces)
            (27.85, 7.42, 27.85, 12.46, .5),                                   # the kitchen's aisle, counter to counter
            (12.73, 18.05, 19.9, 18.05, .62),                                  # the hall to the bedrooms
            (0.33, 21.4, 12.4, 21.4, .62), (10.9, BR1_Y, 10.9, 29.62, .55),   # bedroom 1
            (BR1_LEG[0], 15.6, BR1_LEG[2], 15.6, .5),                          # its door end
            (B1[0], 17.25, B1[2], 17.25, .72), (5.32, B1[1], 5.32, B1[3], .82),  # bath 1
            (15.02, 22.8, 30.61, 22.8, .55), (25.5, 20.11, 25.5, 29.62, .5),  # bedroom 2, into the corner beside its closet
            (BATH2_X + T / 2, 17.4, 30.61, 17.4, .45), (27.79, 14.78, 27.79, 19.78, .3)]  # bath 2
    odims = [(0, 30.9, 30.94, 30.9, .5, 29.95), (-1.0, 0, -1.0, 29.95, .5, 0)]   # outside faces, with extension lines from the wall
    doors = [  # (wall axis 'h'/'v', wall coordinate, from, to, hinge 'lo'/'hi', swing +1/-1 toward +x / +y)
        ("v", 12.565, 16.8, 19.3, "hi", -1),                   # bedroom 1 from the hall
        ("h", 19.945, 15.6, 18.1, "lo", 1),                    # bedroom 2 from the hall
        ("h", B1S, 5.6, 8.1, "hi", -1),                        # bath 1 from bedroom 1, opening against its west wall
        ("h", 19.945, 23.78, 26.08, "lo", -1),                 # bath 2 from bedroom 2: 3 in. off the closet wall for its jamb and casing
    ]
    bifolds = [("v", 12.565, 21.0, 28.0), ("v", 27.545, 23.8, 28.6),                          # wardrobe; closet
               ("v", 20.065, MDOOR[0], MDOOR[1])]                                              # the mech. closet, from the hall (M8)
    if one:
        doors += [("v", 0.165, 11.34, 13.82, "lo", 1)]          # the flat's entrance (existing opening, east wall: the outside stair)
    else:
        doors += [("h", 0.165, 9.3, 11.7, "lo", 1)]             # the flat's entrance (existing opening, north wall: onto the deck, owner)
    fx = [("tub", B1[0], B1[1], B1[0] + 2.5, B1[3]), ("chase", *PC1), ("wc", 4.25, PC1[3], "y+"), ("van", 5.6, PC1[3], B1[2], PC1[3] + 1.75),   # bath 1: all on its north (wet) wall
          ("chase", *PC2), ("van", 23.52, PC2[3], 25.52, PC2[3] + 1.75, [24.52]), ("wc", 26.85, PC2[3], "y+"), ("tub", 28.11, 14.78, 30.61, 19.78),   # bath 2: a 24 in. vanity (M8), 16 in. to the WC's centre
          ("ref", 19.85, 5.42, 22.75, 8.0), ("counter", 22.75, 5.42, 30.61, 7.42),
          ("counter", 28.61, 7.42, 30.61, 14.46), ("counter", 23.08, 12.46, 28.61, 14.46), ("range", 24.6, 5.42, 27.1, 7.42),   # U-shaped: no island
          ("sink", 28.61, 10.2, 30.61, 12.6), ("dw", 28.61, 8.15, 30.61, 10.15),         # sink and dishwasher stack on both floors (QC)
          ("uw", *KWASH, "W"), ("uw", *KDRY, "D"),                                     # 24 in. washer and dryer under the south counter
          ("bed", 1.2, 22.95, 6.2, 29.62), ("bed", 15.02, 23.3, 21.69, 28.3, "x"),   # bed 2: headboard on the west wall, clear of the closet
          ("furn", *MAH[fl]), ("wh", *MWH)]                                            # M8: the mech. closet (air handler south, heater north)
    if not one:
        fx += [("panel", 0.35, 7.5, 0.35, 9.5, "P-2", (0.33, 7.25, 3.33, 9.75))]
    else:
        fx += [("panel", 12.75, 15.05, 12.75, 16.35, "P-1", (12.73, 14.8, 15.73, 17.3))]   # panel P-1 on the hall's east wall, beside bedroom 1's door
    windows = [w for w in openings_of(fl) if w[0] == "win" and not (one and w[1] == "h" and 16.4 < w[2] < 17.1)]   # 1st: the old window in the closed-in recess goes
    return dict(walls=walls, rooms=rooms, doors=doors, bifolds=bifolds, pair=[], fx=fx, windows=windows, dims=dims, odims=odims)


def basement():
    """The basement the owner approved ("yes this is perfect", tour/ref/basement_plan_sketch.py, the same coordinates): storage one 10'-0" x 9'-2"
    room (its west wall moves to x 22.767-23.1), the bath shifted west to x 23.1-30.607 taking in the old W/D closet (tub at the west wall), the
    bedroom an L round the bath, the kitchen run re-laid in standard widths with ONE 24 in. ventless washer / dryer under its east end. No dinette.
    Frame: +x is true WEST, +y true SOUTH (north down the sheet)."""
    walls = [V(12.565, 14.78, 29.62),                            # living / the rest
             (22.767, 14.793, 23.1, 24.332),                     # storage / bath, bedroom: the storage's west wall (moved 2'-10" west of the old x 20.065)
             (12.73, 23.998, 23.1, 24.332),                      # storage / bedroom (y 24.165)
             (23.1, 19.778, 30.61, 20.112)]                             # bath / bedroom: the row is 5'-0" deep (owner: 60 in. bath); the old W/D closet wall (x 27.9) is gone
    bed = round(17.88 * 5.288 + 7.51 * 4.22)                     # the L: 12.73-30.61 x 24.332-29.62 and 23.1-30.61 x 20.112-24.332 (about 126 sf, was 138)
    rooms = [("Living / kitchen", (0.33, 14.78, 12.4, 29.62), None, {}),
             ("Storage (door from the living room)", (12.73, 14.78, 22.767, 24.0), "small",
              dict(at=(18.6, 20.9), size=f"{ftin(10.037)} x {ftin(9.205)} · {round(10.037 * 9.205)} sf, one room (owner)")),   # old hall, hall closet, chimney, nook, the old bath's east end
             ("Bath", (23.1, 14.78, 30.61, 19.78), None, dict(at=(26.85, 18.45))),            # 7'-6" x 5'-0": vanity east, toilet, tub at the west wall (owner)
             ("Bedroom", (12.73, 24.332, 30.61, 29.62), None, dict(at=(19.0, 26.9), size=f"{bed} sf", more=[(23.1, 20.112, 30.61, 24.332)]))]
    dims = [(0.33, 21.5, 12.4, 21.5, .5), (3.8, 14.78, 3.8, 29.62, .6),        # living / kitchen
            (23.1, 17.3, 30.61, 17.3, .25), (25.83, 14.78, 25.83, 19.78, .72),  # bath: 7'-6" x 5'-0", the tub fits wall to wall
            (12.73, 23.6, 22.767, 23.6, .62), (21.9, 14.793, 21.9, 23.998, .45),   # storage: 10'-0" x 9'-2"
            (23.1, 21.0, 30.61, 21.0, .3), (24.3, 20.112, 24.3, 29.62, .5), (12.73, 25.0, 30.61, 25.0, .3)]    # bedroom (L)
    odims = [(-1.0, 14.46, -1.0, 29.95, .5, 0)]
    doors = [("h", 29.785, 0.4, 3.3, "lo", -1),                 # the apartment's entrance (existing, south wall, at grade)
             ("v", 12.565, 25.3, 27.7, "lo", 1),                # bedroom, straight from the living room
             ("v", 12.565, 18.0, 20.8, "lo", 1),                # storage, from the living room (owner): hinged at its north jamb, opening into the storage
             ("h", 19.945, 23.2, 25.6, "lo", -1)]               # bath from the bedroom: hinged on its east jamb, open flat on the bath's east wall
    bifolds = []                                                 # (the W/D closet and its bifolds are gone)
    fx = [("counter", 0.4, 14.793, 9.898, 16.78), ("uw", 0.4, 14.793, 2.398, 16.78, "W/D"), ("sink", 2.798, 14.793, 4.998, 16.78),
          ("range", 7.398, 14.793, 9.898, 16.78), ("ref", 9.898, 14.793, 12.398, 17.4, "topfreezer"),
          ("tub", 28.107, 14.793, 30.607, 19.778), ("wc", 26.85, 14.793, "y+"), ("van", 23.1, 14.793, 25.6, 16.53, [24.35]),
          ("panel", 4.95, 29.5, 6.25, 29.5, "SP-B", (4.35, 26.6, 6.85, 29.62)),   # SP-B on the south wall just inside the entrance, behind the meters (owner, 5 Dec)
          ("bed", 25.61, 22.95, 30.61, 29.62, "x")]                                  # in the south-west corner, head to the south wall (owner)
    # "uw" W/D: ONE 24 in. ventless washer / dryer combo (owner, 15 Dec 2026; e.g. Hamilton Beach HBWD270: 23.4 W x 25.2 D x 33.5 H in.), 120 V 10 A on the 20 A
    # laundry circuit, under the kitchen counter's east end (x 0.4-2.398): hoses and drain in a RECESSED washer box in the wall behind it, so it stands about
    # 1 in. off the finished wall and 26-1/4 in. deep in all: about 1-1/4 in. proud of the 25 in. top's edge (the top is not deepened). No dryer vent.
    return dict(walls=walls, rooms=rooms, doors=doors, bifolds=bifolds, pair=[], fx=fx,
                windows=[w for w in openings_of("B") if w[0] == "win"],   # no new window (owner, 5 Dec: the city OK'd a basement with none)
                egress=[], openings=[], dims=dims, odims=odims)


def room_rects(r):
    """All the rectangles of a layout room (name, rect, kind, label): its rect plus any 'more' in its label dict (the basement bedroom's L)."""
    return [r[1]] + list((r[3] or {}).get("more", []))


def openings_of(fl):
    """Windows from the scan, in ft: ('win', axis, wall coordinate, from, to)."""
    F = SCAN[SCAN_FL[fl]]; ox, oy = ORG[fl]; out = []
    for w in F["windows"]:
        xs = [(p[0] - ox) / 12 for p in w["pts"]]; ys = [(p[1] - oy) / 12 for p in w["pts"]]
        if max(xs) - min(xs) < 0.05 or max(ys) - min(ys) < 0.05: continue      # the scan's centre-lines; keep the boxes
        if max(xs) - min(xs) > max(ys) - min(ys): out.append(("win", "h", (min(ys) + max(ys)) / 2, min(xs), max(xs)))
        else: out.append(("win", "v", (min(xs) + max(xs)) / 2, min(ys), max(ys)))
    return out


# ------------------------------------------------------------------------------------------------ drawing
def ftin(v):
    i = round(v * 12); return f"{i // 12}'-{i % 12}\""


def door_gap(axis, w, a0, a1):
    return box(a0, w - .3, a1, w + .3) if axis == "h" else box(w - .3, a0, w + .3, a1)


def draw(ax, fl, L):
    shell = Polygon(SHELL[fl]); inner = shell.buffer(-T, join_style=2)
    walls = shell.difference(inner).union(unary_union([box(*r) for r in L["walls"]]))
    gaps = [door_gap(*d[:4]) for d in L["doors"]] + [door_gap(*b[:4]) for b in L["bifolds"]] + [door_gap(*p_) for p_ in L["pair"]] + \
        [door_gap(*o_) for o_ in L.get("openings", [])] + \
        [door_gap(w[1], w[2], w[3], w[4]) for w in L["windows"]]
    walls = walls.difference(unary_union(gaps))
    sc = SCAN[SCAN_FL[fl]]; ox, oy = ORG[fl]                       # today's walls, faint, for comparison
    for w in sc["walls"]:
        ax.plot([(p[0] - ox) / 12 for p in w["pts"]], [(p[1] - oy) / 12 for p in w["pts"]], color="#aab1b9", lw=.45, zorder=1)
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=0.5))
    for g in getattr(walls, "geoms", [walls]):
        if g.geom_type != "Polygon": continue
        ax.add_patch(MPoly(list(g.exterior.coords), closed=True, fc=WALL, ec="none", zorder=4))
        for h_ in g.interiors: ax.add_patch(MPoly(list(h_.coords), closed=True, fc="#fbfbf9", ec="none", zorder=4.1))
    for _k, axis, w, a0, a1 in L["windows"]:
        r_ = (a0, w - T / 2, a1 - a0, T) if axis == "h" else (w - T / 2, a0, T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#cfe3f7", ec=FXE, lw=.5, zorder=4.5))
    for axis, w, a0, a1, hinge, sw in L["doors"]:
        r = a1 - a0; hp = a0 if hinge == "lo" else a1; d_ = 1 if hinge == "lo" else -1
        if axis == "h":
            c_ = (hp, w); ax.plot([hp, hp], [w, w + sw * r], color=INK, lw=.7, zorder=5)
            th0, th1 = sorted([90 * sw, 90 * sw + (-90 * d_ * sw if True else 0)])
            ang = [0, 90] if (d_ == 1 and sw == 1) else [90, 180] if (d_ == -1 and sw == 1) else [270, 360] if (d_ == 1 and sw == -1) else [180, 270]
        else:
            c_ = (w, hp); ax.plot([w, w + sw * r], [hp, hp], color=INK, lw=.7, zorder=5)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [270, 360] if (d_ == -1 and sw == 1) else [90, 180] if (d_ == 1 and sw == -1) else [180, 270]
        ax.add_patch(Arc(c_, 2 * r, 2 * r, theta1=ang[0], theta2=ang[1], color=GREY, lw=.45, zorder=5))
    for axis, w, a0, a1 in L["bifolds"] + L["pair"]:
        n = 4; pts = [(a0 + (a1 - a0) * i / n, w + (.35 if i % 2 else 0)) for i in range(n + 1)] if axis == "h" else \
            [(w + (.35 if i % 2 else 0), a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=INK, lw=.55, zorder=5)
    for f in L["fx"]: fixture(ax, f)
    for name, (x0, y0, x1, y1), kind, o in L["rooms"]:
        cx, cy = o.get("at", ((x0 + x1) / 2, (y0 + y1) / 2))
        if kind not in ("small", "hall"):                          # main rooms: name and area; the dimension lines give the sizes
            ax.text(cx, cy + .32, name.upper(), fontsize=6.2, color=INK, ha="center", va="center", fontweight="bold", zorder=7)
            ax.text(cx, cy - .22, o.get("size", f"{round((x1 - x0) * (y1 - y0))} sf"), fontsize=5.2, color="#3d434a", ha="center", va="center", zorder=7)
        else:                                                      # closets and halls: name, then width x depth
            sz = o.get("size", f"{ftin(x1 - x0)} x {ftin(y1 - y0)}")
            ax.text(cx, cy, (name + (" · " if o.get("rot") else "\n") + sz).strip("\n") if name and sz else (name or sz), fontsize=4.4, color=INK,
                    ha="center", va="center", zorder=7, linespacing=1.15, rotation=90 if o.get("rot") else 0,
                    bbox=dict(fc="white", ec="none", pad=0.6) if o.get("box") else None)
    for x0, y0, x1, y1, at in L.get("dims", []): dim(ax, x0, y0, x1, y1, at)
    for x0, y0, x1, y1, at, face in L.get("odims", []):           # overall, outside the walls
        dim(ax, x0, y0, x1, y1, at)
        for a, b_ in ((x0, y0), (x1, y1)):
            if y0 == y1: ax.plot([a, a], [face + (.15 if b_ > face else -.15), b_ + (.3 if b_ > face else -.3)], color="#555", lw=.3, zorder=10.9)
            else: ax.plot([face + (.15 if a > face else -.15), a + (.3 if a > face else -.3)], [b_, b_], color="#555", lw=.3, zorder=10.9)
    if fl in ("1", "2"):                                           # M8: the mech. closet's open riser corner (dashed: exposed pipes, no chase), its working space in the hall
        c_ = MCHASE; ax.add_patch(Rectangle(c_[:2], c_[2] - c_[0], c_[3] - c_[1], fill=False, ec=MECH, lw=.45, ls=(0, (1, 1)), zorder=5.6))
        if fl == "1": k_ = KSTACK; ax.add_patch(Rectangle(k_[:2], k_[2] - k_[0], k_[3] - k_[1], fc=WALL, ec="none", zorder=5.6))
        for b_ in MSVC: ax.add_patch(Rectangle(b_[:2], b_[2] - b_[0], b_[3] - b_[1], fill=False, ec=MECH, lw=.5, ls=(0, (2, 1.5)), zorder=5.7))
        ax.text(18.65, 16.1, "working\nspace,\ndoors\nopen", fontsize=3.6, color=MECH, ha="center", va="center", zorder=7, linespacing=1.1)
        ax.plot([KDRY[2] - .25, 30.94], [14.2, 14.2], color=MECH, lw=.6, ls=(0, (4, 2)), zorder=6.6)   # the dryer's duct, in the corner cabinet
        ax.text(31.55, 12.6, "dryer vent cap (existing place)", fontsize=3.8, color=MECH, rotation=90, ha="center", va="center", zorder=7)
        ax.plot([LS_COVER_X, LS_COVER_X], [14.46, 5.42], color=MECH, lw=.6, ls=(0, (4, 2)), zorder=6.6)      # the line set's cover on the kitchen ceiling
        ax.text(LS_COVER_X + .3, 9.9, "line-set cover on the ceiling", fontsize=3.6, color=MECH, ha="center", va="center", rotation=90, zorder=7)
    if fl == "2":                                                  # Apt B's small soffit for the north rooms; bath 1's lowered ceiling (its fan)
        ax.add_patch(MPoly(SOFFIT2, closed=True, fill=False, ec=MECH, lw=.6, ls=(0, (4, 2)), zorder=6.6))
        ax.text(15.75, 15.55, "soffit bottom 7'-2\" AFF", fontsize=4.2, color=MECH, ha="center", va="center", zorder=7)
        ax.add_patch(Rectangle(PBOX2[:2], PBOX2[2] - PBOX2[0], PBOX2[3] - PBOX2[1], fill=False, ec=MECH, lw=.6, ls=(0, (4, 2)), zorder=6.6))
    if fl == "1":
        ax.text(31.55, 19.98, "new outside wall: the recess is closed in", fontsize=3.8, color=RED, rotation=90, ha="center", va="center", zorder=7)
    for b in beams_in_ceiling(fl):                                   # beams overhead (flush in the ceiling's joists): dash-dot double line, posts solid
        for yy in (b["y"] - BEAM_W / 2, b["y"] + BEAM_W / 2):
            ax.plot([b["x0"], b["x1"]], [yy, yy], color=STRC, lw=.8, ls=(0, (6, 1.5, 1, 1.5)), zorder=6.8)
        for px, py in b["posts"]: ax.add_patch(Rectangle((px - .2, py - .2), .4, .4, fc=STRC, ec="none", zorder=6.9))
        lx, ly = BEAM_LABEL[b["tag"]]
        ax.text(lx, ly, f"{b['tag']} beam{'' if b['need'] else ' (if bearing)'}", fontsize=4.0, color=STRC, ha="center", va="center", zorder=7.2,
                fontweight="bold", bbox=dict(fc="white", ec="none", pad=0.6))
    if fl != "B":
        c = CHIMNEY; ax.add_patch(Rectangle((12.56, 19.17), 14.86 - 12.56, 24.6 - 19.17, fill=False, ec=RED, lw=.6, ls=(0, (2, 1.6)), zorder=6))
        ax.text(13.7, 20.3, "old chimney\n(removed)", fontsize=3.4, color=RED, ha="center", va="bottom", zorder=7)
    else:
        c = CHIMNEY; ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec=RED, lw=.7, ls=(0, (2, 1.6)), hatch="//", alpha=.6, zorder=6))
        ax.text(13.71, 22.6, "chimney:\nremove", fontsize=4.0, color=RED, ha="center", va="center", zorder=7, linespacing=1.1,
                bbox=dict(fc="white", ec="none", pad=0.8))
        ng = [(0, 14.4), (0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 14.4)]
        ax.add_patch(MPoly(ng, closed=True, fc="#f3efe5", ec="#d9ccab", lw=0, hatch="..", zorder=1.9))
        ax.add_patch(MPoly(ng, closed=True, fill=False, ec=AMB, lw=.7, ls=(0, (3, 2)), zorder=2))
        ax.text(15.5, 7.3, "SOLID GROUND, NOT DUG (owner)\nno basement under the first floor's north half;\nthe wall at the scan's edge holds earth.\nNo ducts, pipes or line sets here.",
                fontsize=5.4, color=AMB, ha="center", va="center", zorder=7, bbox=dict(fc="#f3efe5", ec="none", pad=1.0))
        for x0, y, x1 in L.get("egress", []):
            ax.add_patch(Rectangle((x0, y), x1 - x0, 3.0, fill=False, ec=FXE, lw=.6, ls=(0, (2, 1.5)), zorder=5))
            ax.text((x0 + x1) / 2, y + 1.5, "egress window;\nwell only if\nneeded (verify\ngrade)", fontsize=3.6, color=FXE, ha="center", va="center", zorder=7, linespacing=1.1)


def dim(ax, x0, y0, x1, y1, at=0.5, fs=4.8):
    """Dimension line with slash ticks; the figure sits at 'at' along it, on a white ground."""
    t = ftin(abs(x1 - x0) + abs(y1 - y0))
    ax.plot([x0, x1], [y0, y1], color="#333", lw=0.4, zorder=11)
    for a, b_ in ((x0, y0), (x1, y1)):
        ax.plot([a - 0.17, a + 0.17], [b_ - 0.17, b_ + 0.17], color="#333", lw=0.6, zorder=11)
    ax.text(x0 + (x1 - x0) * at, y0 + (y1 - y0) * at, t, fontsize=fs, color="#111", ha="center", va="center", rotation=0 if abs(x1 - x0) > abs(y1 - y0) else 90,
            zorder=11.1, bbox=dict(fc="white", ec="none", pad=0.3))


def fixture(ax, f):
    k = f[0]
    if k in ("tub", "shower"):
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=FXE, lw=.6, zorder=6))
        ax.add_patch(Rectangle((x0 + .2, y0 + .2), x1 - x0 - .4, y1 - y0 - .4, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
        ax.text((x0 + x1) / 2, y0 + (y1 - y0) * (.3 if y1 - y0 > x1 - x0 else .5), f"tub {ftin(max(x1 - x0, y1 - y0))}" if k == "tub" else "shower", fontsize=3.6, color=FXE, ha="center", va="center", rotation=90 if y1 - y0 > x1 - x0 else 0, zorder=6.2)
    elif k == "wc":
        x, y, face = f[1:4]; ax.add_patch(Rectangle((x - .8, y), 1.6, .65, fc="white", ec=FXE, lw=.5, zorder=6))
        ax.add_patch(Ellipse((x, y + .65 + .8), 1.25, 1.6, fc="white", ec=FXE, lw=.5, zorder=6))
    elif k == "van":
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=FXE, lw=.5, zorder=6))
        if len(f) > 5:                                         # long vanity: a sink at each given x
            for xs in f[5]: ax.add_patch(Ellipse((xs, (y0 + y1) / 2), 1.4, (y1 - y0) * .5, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
        else:
            ax.add_patch(Ellipse(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) * .55, (y1 - y0) * .5, fc="#eef4fb", ec=FXE, lw=.4, zorder=6.1))
    elif k == "chase":                                          # a pipe chase (plumbing set)
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#e9edf2", ec=FXE, lw=.4, hatch="//////", zorder=5.9))
    elif k == "shelf":
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f4f1ea", ec=FXE, lw=.4, hatch="////", zorder=5.8))
    elif k == "uw":                                             # under the counter: dashed
        x0, y0, x1, y1 = f[1:5]; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f3f6fb", ec=FXE, lw=.6, ls=(0, (2.5, 1.5)), zorder=6.05))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, f[5], fontsize=5.0, color=FXE, fontweight="bold", ha="center", va="center", zorder=6.2)
        if f[5] == "W" and SHOW_NOTES: ax.text(x1 + .05, y0 - .4, "countertop over the\nwasher and dryer (owner)", fontsize=3.4, color=FXE, ha="center", va="center", zorder=6.2, linespacing=1.1)
        if f[5] == "W/D" and SHOW_NOTES:                        # the basement's all-in-one under the kitchen counter (owner, 15 Dec 2026)
            ax.plot([x0 + .3, x0 + .3], [y0 + .3, 13.75], color=FXE, lw=.35, zorder=6.2)
            ax.text(x0 - .1, 12.35, "W/D: ONE 24 in. ventless washer / dryer combo under the counter (owner; Hamilton Beach\n"
                    "HBWD270 or equal, 23.4 W x 25.2 D x 33.5 H in.), 120 V 10 A on the 20 A laundry circuit. Hoses and\n"
                    "drain in a RECESSED washer box in the wall behind it, so it stands about 1 in. off the wall: 26-1/4 in.\n"
                    "deep in all, about 1-1/4 in. proud of the 25 in. top (the top is not deepened). No dryer vent.",
                    fontsize=3.6, color=FXE, ha="left", va="center", zorder=7, linespacing=1.15, bbox=dict(fc="white", ec="none", pad=0.8))
    elif k in ("counter", "sink", "range", "ref", "wd", "furn", "bed", "island", "dw"):
        x0, y0, x1, y1 = f[1:5]
        lab = {"counter": "", "sink": "sink", "range": "range", "ref": "REF", "wd": "W/D\ncombo", "furn": "AH", "bed": "queen", "island": "island", "dw": "DW"}[k]
        ec = {"furn": MECH, "bed": "#b9a77f"}.get(k, FXE); fc = {"furn": "#f3e9f7", "bed": "#fbf5ea"}.get(k, "white")
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fc, ec=ec, lw=.5, zorder=5.8 if k in ("counter", "bed") else 6))
        if lab: ax.text((x0 + x1) / 2, (y0 + y1) / 2, lab, fontsize=3.6, color=ec, ha="center", va="center", zorder=6.2,
                        rotation=90 if (y1 - y0) > 1.6 * (x1 - x0) and k != "furn" else 0)
        if k == "range":
            for dx in (-.5, .5):
                for dy in (-.4, .4): ax.add_patch(Circle(((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy), .3, fill=False, ec=FXE, lw=.4, zorder=6.1))
    elif k == "wh":
        x, y = f[1:3]; ax.add_patch(Circle((x, y), 13 / 12, fill=False, ec=MECH, lw=.5, ls=(0, (2, 1.5)), zorder=5.9))   # 26 in. pan
        ax.add_patch(Circle((x, y), 22.25 / 24, fc="#f3e9f7", ec=MECH, lw=.6, zorder=6)); ax.text(x, y, "WH\nelectric", fontsize=3.4, color=MECH, ha="center", va="center", zorder=6.2)
    elif k == "panel":
        x0, y0, x1, y1 = f[1:5]; ax.plot([x0, x1], [y0, y1], color="#123a6b", lw=3.2, solid_capstyle="butt", zorder=6.5)
        if len(f) > 5:                                         # its tag and its 30 x 36 in. working space (NEC 110.26)
            tag, ws = f[5], f[6]
            if ws: ax.add_patch(Rectangle(ws[:2], ws[2] - ws[0], ws[3] - ws[1], fill=False, ec="#123a6b", lw=.5, ls=(0, (2, 1.5)), zorder=6.6))
            if abs(x1 - x0) > abs(y1 - y0): ax.text((x0 + x1) / 2, y0 - 1.6, tag + ": keep clear", fontsize=3.8, color="#123a6b", fontweight="bold", ha="center", va="center", zorder=7)
            else: ax.text(x0 + (.42 if x0 < 15 else .42), (y0 + y1) / 2, tag, fontsize=4.0, color="#123a6b", fontweight="bold", ha="left", va="center",
                          rotation=90, zorder=7)


SHEETS = [("D-101", "B", "Basement (part of the first-floor flat): layout", "Front building · basement"),
          ("D-102", "1", "First-floor flat: layout", "Front building · first-floor flat"),
          ("D-103", "2", "Second-floor flat: layout", "Front building · second-floor flat")]

HEAD = ("Layout", ["Owner-approved (draft 14, 3 Dec 2026):", "bath 1 moved, the laundry room out.", "Not for building yet. North is down."])
NOTES = {
    "B": [HEAD,
          ("This level", ["Part of the first-floor flat (2 units):", "the city accepts it with its own outside",
                          "door (south wall, at grade), no inside stair", "and no window (owner, 2 and 5 Dec 2026): get", "that in writing, the bedroom's escape too.",
                          "1 bedroom (an L round the bath), 1 bath (7'-6\" x", "5'-0\", the tub wall to wall), living and kitchen.",
                          "Storage: one room, 10'-0\" x 9'-2\" (92 sf), door", "from the living room; DH-1 hung in the joists.",
                          "Washer / dryer: one 24 in. ventless combo under", "the kitchen counter's east end (no W/D closet).",
                          "Apt A's air handler and heater: the first floor's", "mech. closet over the storage; ducts on this ceiling.",
                          "SP-B: south wall by the entrance, behind the", "meters; 30 x 36 in. clear. Water main valve: upstairs; the",
                          "basement's disconnect: storage ceiling.", "Smoke / CO alarms linked. Chimney removed."]),
          ("Verify", ["Ceiling 7 ft min. (IRC R305): the scan", "says 7'-7\" to the joists; tape it. Joists:",
                      "push up one ceiling tile in the middle and", "look. No basement window (owner; the city",
                      "has OK'd it); the bedroom's escape: ask in writing.",
                      "Dry walls and floor; radon test. Sewer", "depth (an ejector?). The north half is",
                      "solid ground, not dug (owner). No beam in", "the basement (contingency: S-001)."])],
    "1": [HEAD,
          ("This level", ["Full gut. 2 bedrooms, 2 baths, each bath", "private to its bedroom; 5 ft tubs.",
                          "Bath 1 (8'-0\" x 5'-0\") is in bedroom 1's", "north-east corner, its tub, toilet and sink",
                          "on one wall, over the dug basement.",
                          "The old bath 1 and the laundry room are", "out: living, dining and kitchen are one",
                          "open room; the front door opens into it.",
                          "Washer and dryer (24 in. each) under the", "kitchen's south counter, on bath 2's wall;",
                          "the dryer's duct through the corner cabinet", "to the west wall (the existing vent place).",
                          "Bath 2: 24 in. vanity. The west recess is", "closed in. Kitchen: U-shaped, no island.",
                          "Pipe chases (hatched), 6 in., behind each", "bath's toilet and sink (plumbing: PB set).",
                          "Mech. closet: AH-1, WH-1; the drain pipes", "rise exposed at the back (dashed), no chase.",
                          "P-1: hall wall. 1-hr floor: owner to confirm."]),
          ("Verify", ["Entrance door 2'-6\" (existing, east wall):", "the city to accept it (R311.2 asks 32 in.).",
                      "Dryer cap, west wall: under 3 ft to the", "county's lot line and by the kitchen window",
                      "(owner: existing vent place). Survey; city.",
                      "North half over solid ground: a floor over", "earth or a sealed void.",
                      "Beams B-1, B-3: the engineer sizes them."])],
    "2": [HEAD,
          ("This level", ["Full gut. Same plan as the first floor:", "the baths, kitchen sink, washer and",
                          "mech. closet sit over the first floor's.",
                          "Bath 1 (8'-0\" x 5'-0\") in bedroom 1's north-", "east corner, 9 in. short of its window.",
                          "The old bath 1 and the laundry room are", "out: one open living / dining / kitchen.",
                          "Washer and dryer (24 in. each) under the", "kitchen's south counter; the dryer's duct",
                          "to the west wall (the existing vent place).",
                          "Pipe chases (hatched), 6 in., behind each", "bath's toilet and sink (plumbing: PB set).",
                          "Entrance in the north wall, onto the deck.", "1-hr floor below: owner to confirm.",
                          "Mech. closet: AH-2, WH-2 (electric). No", "gas, no vents: all-electric (owner).",
                          "No attic north: a soffit (dashed, 7'-2\")", "along the hall and across its mouth."]),
          ("Verify", ["Entrance door 2'-5\" (existing): the city", "to accept it (IRC R311.2 asks 32 in.).",
                      "Dryer cap, west wall: under 3 ft to the lot", "line, under the kitchen window (owner: the",
                      "existing vent place). Survey; the city.",
                      "Ceiling 8'-0\" assumed (the 7'-2\" soffit", "depends on it). No attic north (verify).",
                      "Beam B-2: the engineer sizes it."])],
}

BEAM_FRAMING = {"B": ["Chimney out: fill its hole in the slab level with the floor.",
                        "B-1's posts land on the north foundation wall (D-102)."],
                  "1": ["Chimney's hole in the floor: new joists on hangers off the",
                        "old headers. The bearing walls on the middle line stay on it."],
                  "2": ["Chimney's holes in the floor, ceiling and roof framed in;",
                        "the roof patched. Posts stack over B-1's posts."]}


def beam_table(bg, fl):
    """The beams overhead on this level, with their preliminary sizes (owner, 4 Dec 2026): beside the plan."""
    x, y = 10.05, 3.95
    if not beams_in_ceiling(fl):
        bg.text(x, y, "NO BEAM IN THIS CEILING", fontsize=5.6, fontweight="bold", color=STRC, va="center"); y -= .2
        bg.text(x, y, "Nothing stands under the old walls above today. A beam B-4 is only a contingency", fontsize=4.8, color=INK, va="center"); y -= .15
        bg.text(x, y, "if the open framing shows otherwise (S-001, S-201): not drawn, not priced.", fontsize=4.8, color=INK, va="center"); y -= .15
    else:
        bg.text(x, y, "BEAMS OVERHEAD (PRELIMINARY: THE ENGINEER SIZES)", fontsize=5.6, fontweight="bold", color=STRC, va="center")
        y -= .2
    for b in beams_in_ceiling(fl):
        bg.text(x, y, f"{b['tag']}{'' if b['need'] else ' (if bearing)'}: {b['size']}, about {b['x1'] - b['x0']:.0f} ft", fontsize=5.0, fontweight="bold", color=INK, va="center")
        y -= .16
        for ln in wrap_(b["say"], 62): bg.text(x + .1, y, ln, fontsize=4.8, color=INK, va="center"); y -= .15
        y -= .05
    for ln in BEAM_FRAMING[fl]: bg.text(x, y, ln, fontsize=4.8, color=INK, va="center"); y -= .15
    bg.text(x, y, "Joists assumed north-south, 2 x 10 at 16 in.: open a ceiling to confirm.", fontsize=4.8, color=GREY, va="center")
    if fl in ("1", "2"):                                      # the owner's decisions, 5 Dec 2026
        y -= .3
        bg.text(x, y, "OWNER'S DECISIONS (5 DEC 2026)", fontsize=5.6, fontweight="bold", color=INK, va="center"); y -= .2
        for ln in ["Both baths are private, each off its own bedroom: no shared or guest bath.", "No linen closet.",
                   "A countertop over the washer and dryer, one with the kitchen's south counter.", "Solid-core doors on the bedrooms and baths (sound)."]:
            bg.text(x, y, ln, fontsize=4.8, color=INK, va="center"); y -= .15
    if fl == "B":                                             # damp-proofing and dry air, 5 Dec 2026
        y -= .3
        bg.text(x, y, "DRY BASEMENT (MOISTURE CONTROL)", fontsize=5.6, fontweight="bold", color=INK, va="center"); y -= .2
        for ln in ["First: downspouts and grading carry rain away from the house; fix any leak.",
                   "Dehumidifier DH-1 (storage room), humidistat 50 % (40-60 %): ducted into the",
                   "supply trunk; on P-1, breaker labelled LEAVE ON (MB-101, EB-111).",
                   "Its drain: gravity to a floor drain, FD-B, tied into the building drain; no pump",
                   "(PB-201). A trap-seal device keeps the floor drain's trap from drying.",
                   "Open the floor to see: where earth shows, a sealed 10-12 mil sheet over it,",
                   "seams lapped and taped, edges up the walls. The north wall holds earth:",
                   "foam board, no poly, a drainage path (engineer and owner to choose).",
                   "Slab: moisture test, seal cracks, then a dimple mat or epoxy moisture coating.",
                   "Walls: foam board against the concrete, the framed wall in front of it.",
                   "No poly sheet on the walls (it traps moisture). Insulate the exposed pipes."]:
            bg.text(x, y, ln, fontsize=4.8, color=INK, va="center"); y -= .15


def wrap_(t, n):
    out, ln = [], ""
    for w in t.split():
        if len(ln) + len(w) + 1 > n: out.append(ln); ln = w
        else: ln = f"{ln} {w}".strip()
    return out + [ln] if ln else out


def main():
    global SHOW_NOTES
    SHOW_NOTES = True
    sx.KIND[:] = ["LAYOUT · OWNER-APPROVED", "FULL GUT · 2 UNITS"]
    sx.ISSUE2[:] = ["LAYOUT · REV 19 DEC 2026 · DRAFT 14 + BEAMS"]
    sx.LEGEND[:] = ["Scale 1/4 in. = 1 ft on 11 x 17 · grey = today's walls · north down"]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", "Layout from a phone scan.\nSizes approximate; beams preliminary."]
    out = os.path.join(HERE, "drawings", "441-Baird_Layout-Draft.pdf")
    with PdfPages(out) as pdf:
        for number, fl, title, sub in SHEETS:
            fig, bg = sx.sheet(number, title, "441 Baird St", sub, NOTES[fl])
            ax = sx.axes(fig, 1.2, 1.25 if fl == "B" else 1.6, (-2.0, 33.0), (-0.8, 33.7) if fl == "B" else (-1.5, 31.5), 4.0)   # basement
            draw(ax, fl, basement() if fl == "B" else flat(fl))
            sx.north(ax, 31.9, 30.6 if fl == "B" else 28.6, NORTH_VEC, r=.75)
            beam_table(bg, fl)
            bg.text(0.7, 10.3, title.upper(), fontsize=10, fontweight="bold", color=INK, va="center")
            bg.text(0.7, 10.05, "Owner-approved layout (draft 14). Sizes are clear, between finished inside faces, from the phone scan (about \u00b1 2 in.). "
                    "Grey = today's walls; dark = proposed. True north is down the sheet (arrow).", fontsize=6.6, color=GREY, va="center")
            sx.save(fig, number, pdf)
    print("wrote", out)


if __name__ == "__main__":
    main()
