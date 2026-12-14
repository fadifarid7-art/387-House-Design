"""441 Baird St mechanical: where every grille, duct, cap, vent and line set goes (M8: the stacked mech. closets).

Each unit's furnace and water heater stand in a mech. closet in the old W/D + linen spot (x 20.23 to 23.19, y 14.78 to 19.78), the second
floor's directly over the first floor's, both over the basement; bifolds to the hall. Every route is laid out by hand from the tables below
and checked against the geometry (real widths, heights, joists, the roof, door swings, fixtures); only the two first-floor bath fans' ducts
are routed (b390_mr's Dijkstra on a 3 in. grid).

Frame (QC M3): the drawings' +x is TRUE WEST and +y is TRUE SOUTH; true north points down the sheet, about 8 deg toward +x. The y = 0 wall
faces north (the deck, 390), x = 0 faces east (the first-floor doors, the outside stair), y = 29.95 faces south (Baird St), x = 30.94 west.

Layers ("spaces"), each checked for real duct widths (bands):
  'B'  = below the basement's ceiling joists (unfinished, owner): only the scanned south half (y 14.46 to 29.95). F-1 (DOWNFLOW, in the
         closet above) blows into a plenum on the basement bath's ceiling; the trunk and every unit-1 branch hang here (7'-0" in the living
         room and bedroom), with the basement fans and the basement dryer.
  'Bj' = in the basement's ceiling joists (the first floor's floor): both line sets, the floor registers' boots, the stacks' feet, F-1's
         supply opening.
  '1'  = the first-floor ceiling = the 1-hr floor between the units (IRC R302.3): in the closet, the risers' firestopped pipes (exposed, no chase). The two
         first-floor bath fans and their ducts hang UNDER it, in each bath's dropped ceiling (BATH_DROP): the joists cross the ducts' way.
  'R1' = in the first floor's rooms (DV-1 behind the W/D, out the recess wall).
  'C1' = the first floor's mech. closet: F-1 and WH-1's PVC to the risers.    'C2' = the second floor's: F-2 and WH-2's PVC; Apt A's risers.
  'S2' = below Apt B's ceiling: the soffit (7'-2") along the hall and across its mouth, for the north rooms.
  'R1', 'R2' = in the first / second floor's rooms: the under-counter dryers' ducts (DV-1, DV-2) through the kitchen's corner cabinet.
  'A'  = Apt B's attic over the south part only (the gable's eave is at y 14.46): F-2's trunk and branches, the jump duct, EF-2B, the
         four concentric vent kits on their way through the roof."""
import math
import os
import sys
from functools import lru_cache

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_draft as d  # noqa: E402
import b441_mq as mq  # noqa: E402
from b390_mr import corners, dijkstra, snap_end  # noqa: E402,F401   (390's router: grid-agnostic)

G = 0.25; T = d.T; HT = T / 2
FOOT = mq.FOOT; BFOOT = mq.BFOOT
TRUNK_W = {"B": 16 / 12, "A": 14 / 12}; TRUNK_SIZE = {"1": "16 x 8", "2": "14 x 8"}
TRUNK_DEPTH = {"B": 8, "A": 8}                   # in.
SPACE_OF = {"B": "B", "1": "B", "2": "2"}         # where a level's supply branches run
UNIT_OF = {"B": "1", "1": "1", "2": "2"}
COMPASS = {"N": "north", "S": "south", "E": "east", "W": "west", "R": "roof"}
to_bay, from_bay, ground = mq.to_bay, mq.from_bay, mq.ground   # the QC M3 fit to the county data and the LiDAR (b441_mq)

# ---------------------------------------------------------------------------------------------- levels (QC M3)
# The basement door (south wall, x 0.4 to 3.3) is at grade (photo); LiDAR there is about EL 910.2. Floors 1'-0" deep, flats 8'-0" (assumed).
EL_BASE = mq.EL_BASE
FLOOR_D = 1.0
CEIL_B = mq.CEIL["B"]                              # 7'-7" to the joists


def els():
    """Levels (ft, NAVD88): basement floor at the basement door's grade; the deck at the second floor (owner)."""
    b = EL_BASE; f1 = b + mq.CEIL["B"] + FLOOR_D; c1 = f1 + mq.CEIL["1"]; f2 = c1 + FLOOR_D; c2 = f2 + mq.CEIL["2"]
    return dict(base=b, ff1=f1, c1=c1, ff2=f2, c2=c2, attic=c2 + .6, deck=f2, deck_under=f2 - (1 + 9.25) / 12)


# ---------------------------------------------------------------------------------------------- the mech. closets (M8; plan positions from the layout)
FURN = {"1": d.MFURN, "2": d.MFURN}               # 14 in. cabinets, 29-1/2 in. deep, fronts to the hall: F-1 DOWNFLOW (coil below), F-2 UPFLOW (coil on top)
WH = {"1": d.MWH, "2": d.MWH}                     # 50 gal power direct vent, 6 in. stand, 24 in. pan
WH_R, PAN_R = 11 / 12, 1.0                        # a 22 in. tank, a 24 in. pan
EQ_FL = {"1": "1", "2": "2"}                      # the level each unit's equipment stands on
CLOSET = d.MECH_BOX                               # the same box on both floors (the second floor's over the first floor's)
CHASE = d.MCHASE                                  # the risers' corner between the furnace and the heater, at the back: OPEN, the pipes exposed (owner, 11 Dec 2026)
CHASE_WALL = 0.0                                  # no framing or gypsum: the risers stand free, straight up and down (was 2x2 + 5/8 in. gypsum)
CHASE_IN = (CHASE[0] + CHASE_WALL, CHASE[1] + CHASE_WALL, CHASE[2] - .02, CHASE[3] - CHASE_WALL)
KSTACK = d.KSTACK                                 # first floor: the kitchen's 4 x 8 in. supply stack in the closet's north-east corner
MDOOR = d.MDOOR                                   # the bifolds on the hall side (y from, to)
SERVICE = [box(*b_) for b_ in d.MSVC]             # 30 x 30 in. in the hall in front of the furnace and of the heater, doors open (M1305.1)
CLEAR = 3 / 12                                    # the makers' service clearance kept at the furnace's sides, back and front (M1305.1.1; verify the model)
FURN_Z = {"1": dict(coil=(0.0, 1.9), furn=(1.9, 4.8), ret=(4.8, 7.5)),               # ft over each floor: F-1 downflow on its cased coil, return on top
          "2": dict(plat=(0.0, 16 / 12), furn=(16 / 12, 16 / 12 + 2.9), coil=(16 / 12 + 2.9, 6.25), sup=(6.25, 8.0))}   # F-2 upflow on a 16 in. return platform
# Apt A's supply: F-1 blows DOWN through a framed opening between two joists into a plenum on the basement bath's ceiling; the trunk leaves it east
# over the storage; every unit-1 branch comes off the trunk or the plenum (one zone, owner), each with a manual balancing damper.
PLEN1 = (20.4, 18.2, 22.45, 19.7); PLEN1_D = 8    # the basement plenum, 8 in. deep (6'-11" under it, in the bath)
F1_OPENING = (21.19, 18.42, 22.28, 19.47)         # the supply opening under CC-1: 13 x 12-1/2 in., between the joists at x 21.07 and 22.40 (assumed)
# Apt B's supply: F-2 blows UP into a plenum in the attic; the trunk runs east on the ceiling joists along the hall's south side (the attic is too
# low north of y 17.7) and drops into the small soffit (7'-2") that carries a 12 x 8 north for the rooms under the low roof.
PLEN2 = (20.48, 18.36, 22.4, 20.0)                # the attic plenum over CC-2
TRUNK = {"B": [(PLEN1[0], 18.95), (12.85, 18.95)], "A": [(PLEN2[0], 19.4), (12.9, 19.4)]}
SOFFIT2 = d.SOFFIT2                               # the soffit's outline (a polygon), bottom 7'-2"
SOFFIT2_BOT = 7 + 2 / 12
SOFFIT_DUCT = [(13.46, 19.5), (13.46, 15.35), (18.9, 15.35)]   # the 12 x 8 in the soffit (3/4 in. east of centre: the water pipes pass B-2's post west of it), from the trunk's drop at the hall's south end, round to the hall's mouth
SOFFIT_DUCT_SIZE = (12, 8)
SOFFIT_DROP = (13.2, 18.85, 13.95, 19.5)          # the 9 x 8 drop from the attic trunk into the soffit duct, between two ceiling joists (assumed)
R2_PLAT_Y = 17.4                                  # F-2's return platform: from here south to the closet's wall, and east to the doors (B-RET in its face)
F2_OPENING = (21.19, 18.42, 22.28, 19.47)         # CC-2's supply up through the closet's ceiling: 13 x 12-1/2 in., between two ceiling joists (assumed)
FAN_HALF = 4.5 / 12                               # half a fan housing (9 in.), set between two joists
# Registers. kind: 'chase' = high on a wall, the stack in a chase beside it; 'wall' = high on a wall; 'floor' = floor register over the basement
# (long side along the joists); 'ceil' = ceiling register under the attic; 'soffit' = in a face of the soffit; 'plenum' = in the basement plenum's face.
REGS = {"1": [dict(fl="1", room="Living / dining", kind="chase", axis="h", c=14.62, at=9.74, side=-1, cfm=65, stack_at=(9.74, 14.99)),     # the living room's south wall, throwing north:
              dict(fl="1", room="Living / dining", kind="chase", axis="h", c=14.62, at=11.07, side=-1, cfm=65, code="LIV2", stack_at=(11.07, 14.99)),   # two stacks in the chase at bedroom 1's door end, 6 in. ducts (headroom below)
              dict(fl="1", room="Kitchen", kind="chase", axis="h", c=14.62, at=20.78, side=-1),             # the closet's kitchen wall; stack in the closet's corner
              # floor registers (owner, 3 Dec 2026): each beside a wall, its long side along that wall ('ax': x = east-west, y = north-south), never
              # out in the room and never where a bed goes
              dict(fl="1", room="Bedroom 1", kind="floor", p=(9.74, 29.12), ax="x"),                        # along the south wall, under the window (the west wall is all wardrobe doors)
              dict(fl="1", room="Bath 1", kind="floor", p=(4.4, 19.3), ax="x"),                             # along the south wall, between the tub and the door
              dict(fl="1", room="Bedroom 2", kind="floor", p=(24.4, 29.12), ax="x"),                        # along the south wall, at the window's west end, clear of the bed
              dict(fl="1", room="Bath 2", kind="floor", p=(27.07, 19.3), ax="x"),                           # along the south wall, between the door and the tub
              dict(fl="B", room="Living / kitchen", kind="wall", axis="v", c=12.565, at=22.6, side=-1, cfm=60),   # the living end, on the storage wall: a boot straight from the storage
              dict(fl="B", room="Living / kitchen", kind="wall", axis="v", c=12.565, at=18.95, side=-1, cfm=55, code="KIT", over_door=True),   # the kitchen end: over the storage door, in the trunk's end
              dict(fl="B", room="Bedroom", kind="wall", axis="h", c=24.165, at=14.75, side=1),             # on the storage wall, throwing south
              dict(fl="B", room="Bath", kind="plenum", p=(21.35, PLEN1[1]), n=(0, -1))],                   # in the plenum's north face
        "2": [dict(fl="2", room="Living / dining", kind="soffit", p=(13.4, SOFFIT2[0][1]), n=(0, -1)),     # the soffit's north face, east end
              dict(fl="2", room="Kitchen", kind="soffit", p=(18.6, SOFFIT2[0][1]), n=(0, -1)),             # the soffit's north face, west end
              dict(fl="2", room="Bedroom 1", kind="ceil", p=(4.4, 20.8), ax="x"),                          # ceiling registers: the same rule. Along bath 1's wall, throwing south
              dict(fl="2", room="Bath 1", kind="ceil", p=(4.4, 19.3), ax="x"),                              # along the south wall
              dict(fl="2", room="Bedroom 2", kind="ceil", p=(23.07, 20.8), ax="x"),                        # along the north (door) wall, throwing south
              dict(fl="2", room="Bath 2", kind="ceil", p=(26.97, 19.2), ax="x")]}                           # along the south wall
REG_WALL_MAX = 8 / 12                            # a floor or ceiling register's near edge: within 8 in. of a wall's face (owner)
STACK_AT = {("1", "Living / dining"): (9.74, 14.99), ("1", "Kitchen"): ((KSTACK[0] + KSTACK[2]) / 2, (KSTACK[1] + KSTACK[3]) / 2)}
STACK_SIZE = {("1", "Kitchen"): "4 x 8"}
REG_SIZE = {("B", "KIT"): "10x4"}              # a narrower grille, clear of the vanity and the door's swing
AIM = {("1", "Kitchen"): (0.64, -0.77), ("2", "Kitchen"): (0.64, -0.77), ("2", "Living / dining"): (-0.5, -0.87)}   # blades set: north-west at the range end; north-east into the living room
MERGED = {("1", "Kitchen"): ("Hall",), ("2", "Kitchen"): ("Hall",)}   # open to it: one register covers both
REG_CODE = {"Living / dining": "LIV", "Kitchen": "KIT", "Bedroom 1": "BR1", "Bath 1": "BA1", "Bedroom 2": "BR2", "Bath 2": "BA2",
            "Living / kitchen": "LIV", "Bedroom": "BR", "Bath": "BA"}       # the room part of a register's tag
OVER_DOOR_HEAD = 7.0 + .5 / 12                   # a register over a door: its bottom over the 6'-8" door's frame and flat header (7'-0"), 1/2 in. clear
OVER_DOOR_PLATE = 2.25 / 12                      # the partition's single top plate (1-1/2 in.) and the register's flange (3/4 in.) under the joists
FLOOR_REG_W = 4 / 12                             # floor registers 4 in. wide, between two joists
# Apt A's basement branches, by hand: off the trunk's sides (y 18.28 and 19.62) or the plenum; 8 in. or more between centres.
BRANCH = {"A1-LIV": [(14.0, 18.283), (14.0, 16.07), (9.74, 16.07), (9.74, 15.15)],   # living room: two 6 in. runs to the two stacks in the chase at bedroom 1's door end
          "A1-LIV2": [(14.67, 18.283), (14.67, 15.4), (11.07, 15.4), (11.07, 15.15)],
          "A1-KIT": [(18.3, 18.283), (18.3, 15.15), (STACK_AT[("1", "Kitchen")][0], 15.15)],   # kitchen: to the stack in the closet's corner
          "A1-BR1": [(13.1, 19.617), (13.1, 21.3), (9.74, 21.3), (9.74, 29.12)],    # bedroom 1: past the storage door's jamb, through the wall, then up into a joist bay
          "A1-BA1": [(13.2, 18.283), (13.2, 16.74), (4.4, 16.74), (4.4, 19.3)],     # bath 1: east over the basement's kitchen, then south under one joist bay
          "A1-BR2": [(19.07, 19.617), (19.07, 20.5), (24.4, 20.5), (24.4, 29.12)],  # bedroom 2: along the basement bedroom's north wall, then up into a joist bay
          "A1-BA2": [(PLEN1[2], 19.3), (27.07, 19.3)],                              # bath 2: off the plenum's west side
          "AL-LIV": [(14.0, 19.617), (14.0, 22.6), (12.565, 22.6)],
          "AL-BR": [(14.75, 19.617), (14.75, 24.165)],
          "AL-KIT": [],                                                             # in the trunk's end, through the wall over the storage door
          "AL-BA": []}
BAY_FROM = {"A1-BR1": 2, "A1-BR2": 2}            # from this point of its path the branch runs INSIDE one joist bay (north-south, above the ceiling line)
# Apt B's branches: 'S2' = below the ceiling (the soffit), 'A' = the attic.
BRANCH2 = {"B-LIV": ("S2", []), "B-KIT": ("S2", []),
           "B-BR1": ("A", [(13.9, 19.983), (13.9, 20.8), (4.4, 20.8)]),
           "B-BA1": ("A", [(12.9, 19.3), (4.4, 19.3)]),                              # off the trunk's east end, over bedroom 1's door end
           "B-BR2": ("A", [(21.74, PLEN2[3]), (21.74, 20.8), (23.07, 20.8)]),
           "B-BA2": ("A", [(PLEN2[2], 19.2), (26.97, 19.2)])}
# Returns. A1-RET: a transom grille over the closet's doors, boxed to F-1's top return; AL-RET: a grille low in the basement bedroom's north wall, lined
# stud bays up that wall and the first-floor wall behind F-1, into the same return box; B-RET: in the face of F-2's return platform, under the doors.
RETS = [dict(name="A1-RET", unit="1", fl="1", room="Hall", axis="v", c=20.065, at=18.3, side=-1, high=True, kind="over", size="30x8", w=30 / 12, area=30 * 8 / 144,
             into="over the closet doors; boxed above 6'-10\" to F-1's return box"),
        dict(name="AL-RET", unit="1", fl="B", room="Bedroom", axis="h", c=19.945, at=21.0, side=1, high=False, kind="wall", size="14x20", w=14 / 12, area=1.94,
             into="two 3-1/4 in. metal stacks up the wall behind F-1, into its return box"),
        dict(name="B-RET", unit="2", fl="2", room="Hall", axis="v", c=20.065, at=18.5, side=-1, high=False, kind="platform", size="24x14", w=24 / 12, area=24 * 14 / 144,
             into="the face of F-2's 16 in. return platform, under the closet's shortened door leaves")]
R1B_BAYS = [(20.27, 20.94), (21.19, 22.27)]       # AL-RET's two stud bays (x), 3-1/4 in. deep, either side of the joist at x 21.07 (assumed)
R1B_WALL = (19.8, 20.07)                         # in the wall on y 19.945 (basement and first floor, one over the other)
R1B_AREA = sum(b_ - a_ for a_, b_ in R1B_BAYS) * 3.25 / 12
TGS = [dict(fl="1", room="Bedroom 1", axis="v", c=12.565, at=18.05, kind="over"), dict(fl="1", room="Bedroom 2", axis="h", c=19.945, at=19.1, kind="beside"),
       dict(fl="2", room="Bedroom 2", axis="h", c=19.945, at=19.1, kind="beside"),
       dict(fl="B", room="Living / kitchen", axis="v", c=12.565, at=28.66, kind="beside")]     # the basement living room's way to AL-RET (in the bedroom)
# Apt B's bedroom 1: the soffit covers the wall over its door, so a jump duct in the attic (10 x 6, lined), ceiling grille to ceiling grille.
JUMPS = [dict(fl="2", room="Bedroom 1", path=[(11.07, 18.0), (16.4, 18.0)], w=10, h=6)]     # its two 12 x 8 ceiling grilles each between two joists
TSTAT = {"T-1": ("1", 15.0, 19.778, (0, -1), "first-floor hall: the one thermostat for Apt A (the main floor has priority)"),
         "T-2": ("2", 15.0, 19.778, (0, -1), "second-floor hall")}
GABLE_CAP_Z = mq.CEIL["2"] + .6 + 1 / 12 + 2 / 12     # a 4 in. duct on Apt B's ceiling joists, out a gable wall: its centre over the second floor
BATH_DROP = 8 / 12                                # the two first-floor baths: a dropped gypsum ceiling 8 in. under the 1-hr ceiling (finished 7'-4"); the fan and its duct run in it
FANS = [dict(tag="EF-1A", unit="1", fl="1", room="Bath 1", p=(3.07, 16.875), space="1", drop=True, lowered=True, cap_z=8.0 - BATH_DROP / 2),   # below the joists (they cross the duct's way)
        dict(tag="EF-1B", unit="1", fl="1", room="Bath 2", p=(25.74, 17.28), space="1", drop=True, lowered=True, cap_z=8.0 - BATH_DROP / 2, owner=True),
        dict(tag="EF-1C", unit="1", fl="B", room="Bath", p=(24.4, 17.28), space="B"),
        dict(tag="EF-1D", unit="1", fl="B", room="Living / kitchen", p=(8.4, 17.45), space="B", big=True),   # ceiling fan in front of the range's counter
        dict(tag="EF-2A", unit="2", fl="2", room="Bath 1", p=(3.07, 17.6), space="2", cap_z=GABLE_CAP_Z),      # under the attic; out the east gable wall
        dict(tag="EF-2B", unit="2", fl="2", room="Bath 2", p=(29.6, 18.9), space="2", cap_z=GABLE_CAP_Z)]      # over the tub; out the west gable wall
KDRY = d.KDRY                                              # the 24 in. vented dryer under the kitchen's south counter (both floors)
DRY_OUT_Z = 0.5                                            # a 24 in. under-counter dryer: its outlet about 6 in. over the floor (verify the model)
DRY_SRC = (KDRY[2] - .25, 14.2)                            # the dryer's outlet, at its back (both floors)
DRY_RISE_X = (DRY_SRC[0], DRY_SRC[0] + .5)                 # DV-1 turns up right behind the dryer, in the first 6 in. of the corner cabinet
DRY_CAP = (30.94, 14.2)                                    # the west wall, where a dryer vents today (owner, 3 Dec 2026)
DRYERS = [dict(tag="DV-1B", unit="1", fl="B", fp=(28.23, 15.0, 30.38, 17.3), space="B", rise=3.6, behind=True, src=(29.3, 15.1)),
          dict(tag="DV-1", unit="1", fl="1", fp=KDRY, space="1", layer="R1", rise=1.25, el90=3, src=DRY_SRC, cap_z=1.75, owner=True),   # up 1'-3" in the corner cabinet (grade), out
          dict(tag="DV-2", unit="2", fl="2", fp=KDRY, space="2", layer="R2", rise=0.0, el90=1, src=DRY_SRC, cap_z=0.5, owner=True)]     # straight through the corner cabinet, out
HOODS = [dict(tag="RH-1", unit="1", fl="1", x=25.85, cap_x=30.0, ducted=True, up=6.5),   # along the wall cabinets, out the recess wall at its west end, clear of AC-1 (13 Dec 2026)
         dict(tag="RH-1B", unit="1", fl="B", x=7.8, ducted=False),
         dict(tag="RH-2", unit="2", fl="2", x=25.85, cap_x=28.75, ducted=True, up=6.0)]   # in the wall cabinets, 6'-0" up
# Exhausts laid out by hand, each to its NEAREST usable outside wall (owner, 3 Dec 2026: "same goes for the other vents"). EF-1B straight out
# the west wall (under 3 ft from the county's lot line: FLAGGED like the dryers). Apt B's two fans through the attic and out the gable walls,
# EF-2B's cap 10 ft from the appliance vent kits. The basement's stay: the west wall's ground is too high north of y 24 (a cap needs 1'-6"
# over it) and the east wall has the outside stair (no exhaust onto it), so the south wall is EF-1D's nearest. Nothing onto the deck. DV-1 and DV-2 (the under-counter dryers): through the kitchen's corner cabinet and out the west wall where a dryer
# vents today (owner, 3 Dec 2026): under 3 ft from the county's lot line and from the kitchen windows, so both are FLAGGED, not refused.
EXH_PATH = {"EF-1D": [(8.4, 17.45), (7.2, 17.45), (7.2, 29.95)],                  # south wall, west of the walk to the basement door
            "EF-1C": [(24.4, 17.28), (29.4, 17.28), (29.4, 26.125), (30.94, 26.125)],  # west wall, low
            "DV-1B": [(29.3, 15.1), (30.2, 15.1), (30.2, 24.625), (30.94, 24.625)],    # west wall, low
            "EF-1B": [(25.74, 17.28), (30.94, 17.28)],                                 # straight west, in bath 2's dropped ceiling
            "DV-1": [DRY_SRC, DRY_CAP], "DV-2": [DRY_SRC, DRY_CAP]}
EXH2 = {"EF-2A": ("A", [(3.07, 17.6), (0.0, 17.6)]),                                  # attic, 3 ft east, out the east gable wall
        "EF-2B": ("A", [(29.6, 18.9), (29.6, 23.75), (30.94, 23.75)])}                # attic, out the west gable wall where the cap is 10 ft from the vent kits
ROOF_CAPS = ()
ROOF_CAP_UP = 1.0                               # a roof cap's outlet over the roof (ft)
ROOF_EDGE_MIN = 1.0                             # a roof cap or kit from the roof's edge (ft)
# Outside caps (IRC M1504.3). The walls the two routed first-floor fans may use (the first-floor ceiling band):
CAPS = {"1": [("E", 0.0, (0.0, 15.5, 0.0, 29.6)), ("W", 0.0, (30.94, 15.0, 30.94, 29.6)), ("S", 0.0, (0.4, 29.95, 30.5, 29.95))]}
LOT_CODE = 3.0                                  # IRC M1504.3
LOT_MIN = 4.0                                   # 3 ft + 1 ft for the county lines' error: 3 to 4 ft = survey before cutting
CAP_AT = {"EF-1A": (0.0, 16.875)}                           # the first-floor ceiling band (QC M3 O7: margin; on the 3 in. grid)
CAP_GAP = 1.5                                   # between two caps
ELBOW_EQ = 1.75                                 # smooth long-radius 90 (IRC Table M1502.4.5.1)
# Walks, the stair and the deck (assumed from the photos and SK-204: verify): no exhaust onto them (IRC R303.5.2).
STAIR = dict(x=(-3.5, 0.0), y=(14.0, 21.5))     # the outside stair along the east wall: the first-floor landing (north) down to its foot (south)
WALKS = [box(-3.5, 21.5, 0.0, 33.5), box(0.4, 29.95, 3.3, 33.5)]     # from the street along the east wall to the stair's foot; to the basement door
# Vent terminals (owner, M8): all four appliances straight up and out the SOUTH part's roof, each through its own concentric kit.
#   F-1 and WH-1 (first-floor closet): each pair across the closet above the appliances to the risers' corner at the back, straight up through the
#     1-hr floor (a listed firestop system, IRC R302.4.1), exposed through the second floor's closet's back corner, the ceiling and the roof.
#   F-2 and WH-2 (second-floor closet): each pair across the closet under the ceiling to the front, beside Apt A's risers, up through the roof.
# pipes: kind -> plan path in the closet from the appliance to the riser (its last point); 'z0' = the connection's height and 'zrun' = the
# horizontal run's height over that floor (ft); 'extra90' = elbows not seen in plan (up out of the appliance into the run, and up at the riser).
F2_OUT = 16 / 12 + 2.5                            # F-2's vent leaves its north side 2'-6" over the platform; its intake 6 in. lower ('zk')
VENTS = {"F-1": dict(unit="1", dia=3, kit=(21.75, 17.5), z0=4.3, zrun=4.3, extra90=2, firestop=True,
                     pipes=dict(exhaust=[(20.55, 18.36), (20.55, 17.275), (21.75, 17.275)], intake=[(20.95, 18.36), (20.95, 17.725), (21.75, 17.725)])),
         "WH-1": dict(unit="1", dia=3, kit=(22.9, 17.5), z0=5.6, z0k=dict(intake=5.15), zrun=6.6, extra90=2, firestop=True,     # exhaust off the blower's top, intake on the tank's boot
                      pipes=dict(exhaust=[(22.0, 15.9), (22.9, 15.9), (22.9, 17.275)], intake=[(22.4, 16.3), (22.4, 17.725), (22.9, 17.725)])),
         "F-2": dict(unit="2", dia=3, kit=(20.72, 17.83), z0=F2_OUT, zrun=F2_OUT, zk=dict(intake=F2_OUT - .5), extra90=2,
                     pipes=dict(exhaust=[(20.72, 18.36), (20.72, 18.0)], intake=[(20.72, 18.36), (20.72, 17.66)])),
         "WH-2": dict(unit="2", dia=3, kit=(20.72, 16.57), z0=5.6, z0k=dict(intake=5.15), zrun=7.4, extra90=2,
                      pipes=dict(exhaust=[(21.45, 16.0), (20.72, 16.0), (20.72, 16.4)], intake=[(21.45, 16.4), (21.45, 16.74), (20.72, 16.74)]))}


def vent_z(who, kind):
    """(connection height, run height) of one vent pipe over its floor: where it leaves the appliance and where it runs across the closet."""
    v = VENTS[who]; zr = v.get("zk", {}).get(kind, v["zrun"])
    return v.get("z0k", {}).get(kind, v["z0"] - (v["zrun"] - zr)), zr


# The small connections at each furnace and heater: where each pipe lands on the appliance (plan) and how high (ft over that floor). The pipes
# themselves are the plumbing model's (b441_pr.py), which uses these points, so the closet sheets and the plumbing sheets cannot disagree.
WH_COLD = (WH["1"][0] + .24, WH["1"][1] - .58); WH_HOT = (WH["1"][0] - .38, WH["1"][1] - .40)      # the nipples on the tank's top, about 8 in. apart
WH_BLOWER = (WH["1"][0] - .38, WH["1"][1] - .30, WH["1"][0] + .38, WH["1"][1] + .30)              # the blower on top, 5'-0" to 5'-7" up: the exhaust leaves it
WH_GASV = (WH["1"][0] - WH_R - .10, WH["1"][1])
WH_GAS_JOG = .62                                  # the heater's gas branch turns toward its valve this far south of it: clear of the tank (R + 1/2 in. pipe + 1/4 in.)                                                    # the gas valve, on the hall side, 1'-2" up
WH_RELIEF = (WH["1"][0], WH["1"][1] - WH_R - .045)                                                 # the relief valve's pipe, down the north side into the pan
WH_PAN_OUT = (22.3, WH["1"][1] + math.sqrt(PAN_R ** 2 - (22.3 - WH["1"][0]) ** 2))                # the pan's drain outlet, on its south-west rim
WH_XTANK = dict(p=(22.4, 15.15), r=4 / 12, z=(5.95, 7.0))   # space kept for a 2 gal expansion tank over the cold pipe (needed only if the service has a check valve or PRV)
CD_STACK = (22.11, 17.5)                                                                           # the 2 in. drain stack in the risers' corner, exposed (owner: oversized): condensate and the pans
# Owner, 5 Dec 2026: a basement dehumidifier DH-1 (automatic, humidistat 50 %), ducted into F-1's supply trunk so the basement registers along it deliver its dry air.
# In the storage (the one exception to "no appliance": owner to confirm), against the wall nearest the plenum; its 6 in. discharge goes straight up into the
# trunk's underside; its condensate drains by gravity (no pump, owner) to the floor drain FD-B beside it, tied into the building drain under the slab.
DH = dict(tag="DH-1", box=(18.35, 17.2, 19.65, 19.6), out=(19.0, 18.9), out_d=6, pints=70, cfm=150, amps=6.5, va=780, plug=(19.9, 17.9),
          say="70-pint/day ducted dehumidifier, about 12 x 30 x 15 in. on a 4 in. stand and drain pan; condensate by gravity to the floor drain FD-B (no pump); humidistat 50 % (adjustable 40-60 %)")
FD_B = (19.6, 16.4)                                      # FD-B: the floor drain beside DH-1 (its hose ends open over it); its trap arm turns south under the wall line at x 20.0
F_GAS = (20.95, FURN["1"][1]); F_CD = (FURN["1"][0] - .08, FURN["1"][1] + .14)                      # gas at the furnace's north side; condensate at its front
GAP_Y = (CHASE[3] + FURN["1"][1]) / 2                                                              # the 3 in. gap between the risers' corner and the furnace
HOOK = dict(gas_z={"1": 3.4, "2": 3.0}, gas_f={"1": 2.9, "2": 16 / 12 + 1.3}, gas_wh=1.17, wh_top=5.0, blower_top=5.6, boot_top=5.15, cw_z=5.9, hw_z=6.1,
            cd_coil={"1": .45, "2": 16 / 12 + 2.9 + .35}, cd_furn={"1": 2.3, "2": 16 / 12 + .7}, cd_run={"1": .45, "2": 16 / 12 + .7}, pan_z=.08)
LINES2 = (22.0, 17.2, 22.21, 17.8)              # Apt B's small lines in the risers' corner, down to the basement: gas (up), condensate and the pan drain (down)
VENT_EL90 = 5.0                                  # ft per 90 deg elbow, 2.5 per 45 (2 to 4 in. PVC, typical; the maker's figures govern)
VENT_MAX = {("F", 2): 40, ("F", 3): 90, ("WH", 3): 50, ("WH", 4): 90}   # ft eq., each pipe: typical of current models (assumed: verify)
OD = {2: 2.375, 3: 3.5, 4: 4.5}                  # PVC outside diameters, in.
KIT_OD = {2: 4.5, 3: 5.0, 4: 6.6}                # concentric kits' outer pipe, in. (about)
KIT_GAP = 1.0                                    # ft between two kits' centres (the makers' 12 in.; verify the models)
KIT_UP = 2.0                                     # a kit's intake over the roof: 12 in. (G2427.8, the makers) + 12 in. of snow (assumed)
KIT_EAVE_MIN = 2.0                               # ft up the slope from the eave line (the gutter, ice): assumed
KIT_ATTIC_MIN = 1.0                              # ft between the ceiling and the roof's underside at a kit (its coupling and the roof boot)
# The roofs (QC M3, M5): the gable is over the SOUTH part only (y 14.46 to 29.95), its eaves along the north and south sides, a round vent in the
# east gable near the peak; pitch 6/12 assumed: verify. The north part has its own lower, low-slope roof 4 to 7 in. over its top plate (no attic).
GABLE = dict(pitch=6 / 12, y0=mq.NORTH_Y, y1=29.95, ridge_y=(mq.NORTH_Y + 29.95) / 2, vent_dia=1.27, vent_over_head=1.8, north_rise=1.5)
ROOF_T = 0.6                                     # rafters and deck, measured plumb (ft): the roof's top over its underside
# Line sets (M8): each stays in its own unit. From the coil up the closet's front corner to the ceiling, along the ceiling over the return box
# and the heater to the closet's north wall, then in a 3 x 3 in. cover on the kitchen ceiling to the recess wall (the last 2.6 ft over the
# refrigerator's cabinet), out, down the wall in a cover (LS-2 past the deck's edge board) and along the walls' foot to the condensers (MB-202).
# No line set crosses the 1-hr floor, the basement, the outside stair or the east lot line.
LS_Z = 7.8                                       # the sets' centre over each floor (ft) in the closet and the cover: 2-1/2 in. under the ceiling
LS_WALL_Z = 7.5                                  # through the closet's north wall and the outside wall: under the walls' double top plates
LS_W = 2 / 12                                    # the pair with its insulation
LS_X = d.LS_COVER_X                              # the cover's line on the kitchen ceiling (the layout draws it)
LS_CLOSET = [(20.345, 19.655), (20.345, 16.1), (21.0, 15.4), (LS_X, 15.4), (LS_X, 14.7)]   # in the closet, under its ceiling; its corner cut off so the water riser passes up beside the doors
LS_ROOM = [(LS_X, 14.7), (LS_X, 5.09)]                                           # through the closet's north wall, across the kitchen ceiling, out
LS_PATH = {k: LS_CLOSET + LS_ROOM[1:] for k in ("1", "2")}
LS_COIL_Z = {"1": 1.0, "2": (FURN_Z["2"]["coil"][0] + FURN_Z["2"]["coil"][1]) / 2}   # the coils' stubs over each floor: CC-1 under F-1, CC-2 on F-2
LS_OUT = None                                                                    # set below: outside, down the recess wall and along its foot, behind AC-2, to AC-1's control side
LS_LIMIT = dict(length=80.0, lift=25.0, free=15.0)     # ASSUMED, kept low for a store split AC (e.g. Goodman GLXS4B: longer runs need its long line-set guide): verify the unit's manual
# Owner, 13 Dec 2026: both condensers in the open notch behind the kitchens' north (recess) wall, top-discharge, side by side along the wall:
# AC-2 12 in. from the notch's east wall (x 19.64), 18 in. between, AC-1 west of it, about a foot clear of 390's AC-A (M-201); 12 in. off the recess wall.
COND_X = {"2": (19.64 + 1.0, 19.64 + 1.0 + mq.UNIT["W"] / 12)}
COND_X["1"] = (COND_X["2"][1] + mq.UNIT["gap"], COND_X["2"][1] + mq.UNIT["gap"] + mq.UNIT["W"] / 12)
COND_Y = (5.09 - mq.UNIT["rear"] - mq.UNIT["D"] / 12, 5.09 - mq.UNIT["rear"])     # control side (valves) west, assumed
LS_OUT = [(LS_X, 5.09), (COND_X["1"][1] + .3, 5.09)]
DISC = dict(x=(27.35, 28.15), ws=(26.6, 2.09, 29.1, 5.09))  # D-1, D-2 on the recess wall just west of AC-1, in sight of both, 30 x 36 in. in front (north)
CROSS = set()                                    # declared crossings below the basement's joists: none (M8)


def lineset_lengths():
    """Each set's length from coil to condenser, by part, and the lift (coil above the condenser's valves)."""
    E = els(); D_ = layout(); out = {}
    for x in D_["ls"]:
        k = x["unit"]; c0, c1 = COND_X[k]; xc = (c0 + c1) / 2; f0 = level_el(EQ_FL[k])
        g_u = ground(xc, (COND_Y[0] + COND_Y[1]) / 2); valves = g_u + 3 / 12 + .8; vx = c1 + .3
        coil = f0 + LS_COIL_Z[k]; ex = f0 + LS_WALL_Z
        up = LS_Z - LS_COIL_Z[k]                                                  # up the closet's corner from the coil's stubs to the ceiling
        g_ex = ground(x["exit"][0], x["exit"][1] - .6); foot = g_ex + .5
        drop = ex - foot                                                          # down the recess wall to 6 in. above the ground
        along = abs(vx - LS_X) + mq.UNIT["rear"] + .5 + abs(valves - foot)       # along the recess wall's foot to the unit's control side, out to its valves
        out[k] = dict(coil=up, inside=x["len_in"] + .5 + 3 * (LS_Z - LS_WALL_Z), drop=drop, along=along, slack=3.0, lift=coil - valves, out_el=ex, valves=valves, coil_el=coil, foot=foot,
                      high=f0 + LS_Z - min(coil, valves))
        L_ = out[k]; L_["total"] = L_["coil"] + L_["inside"] + L_["drop"] + L_["along"] + L_["slack"]
    return out


def ftin_el(z):
    return f"EL {z:.1f}"


def side_of(n):
    """True compass of an outward normal in the drawn frame."""
    return mq.bearing((int(round(n[0])), int(round(n[1]))))


def face(axis, c, at, side):
    """Wall face point and the normal into the room, for a grille on a wall (centre line c)."""
    if axis == "v": return (c + side * HT, at), (side, 0)
    return (at, c + side * HT), (0, side)


def wall_shape(fl):
    L = mq.layout(fl); shell = Polygon(d.SHELL["B" if fl == "B" else fl]); inner = shell.buffer(-T, join_style=2)
    w = shell.difference(inner).union(unary_union([box(*r) for r in L["walls"]]))
    gaps = [d.door_gap(*dd[:4]) for dd in L["doors"]] + [d.door_gap(*b_[:4]) for b_ in L["bifolds"]] + [d.door_gap(*p_) for p_ in L["pair"]]
    return w.difference(unary_union(gaps)) if gaps else w


@lru_cache(None)
def swings(fl):
    """Door swings (the swept quarter circles) and bifold zones of one level."""
    L = mq.layout(fl); out = []
    for axis, w0, a0, a1, hinge, sw in L["doors"]:
        wd = a1 - a0; hp = a0 if hinge == "lo" else a1; far = a1 if hinge == "lo" else a0
        pts = [(hp, w0)] + [(hp + (far - hp) * math.cos(t), w0 + sw * wd * math.sin(t)) for t in np.linspace(0, math.pi / 2, 14)]
        out.append(Polygon([(u, v) if axis == "h" else (v, u) for u, v in pts]).buffer(0))
    for axis, w0, a0, a1 in L["bifolds"] + L["pair"]:
        out.append(box(a0, w0 - .6, a1, w0 + .6) if axis == "h" else box(w0 - .6, a0, w0 + .6, a1))
    return unary_union(out)


def fx_shape(f):
    k = f[0]
    if k == "wc": x, y = f[1:3]; return box(x - .8, y, x + .8, y + 2.25)
    if k == "wh": return Point(f[1:3]).buffer(1.0)
    if k == "panel": return box(*f[6]) if len(f) > 6 and f[6] else box(f[1] - .05, f[2], f[1] + .45, f[4])
    return box(*f[1:5])


@lru_cache(None)
def fixtures(fl):
    return unary_union([fx_shape(f) for f in mq.layout(fl)["fx"] if f[0] != "bed"])


def panel_boxes(fl):
    out = [box(*f[6]) for f in mq.layout(fl)["fx"] if f[0] == "panel" and len(f) > 6 and f[6]]
    return out


def room_shape(fl, name):
    return next(s for n_, k_, s in mq.rooms(fl) if n_ == name)


def reg_shape(fl, name):
    """A register's room with what is open to it (the entry to the living room, the hall to the kitchen)."""
    return unary_union([room_shape(fl, name)] + [room_shape(fl, m) for m in MERGED.get((fl, name), ())])


def band(path, w):
    """A duct's real plan width along its path (flat ends, mitred bends)."""
    return LineString(path).buffer(w / 2, cap_style="flat", join_style="mitre")




# ---------------------------------------------------------------------------------------------- grid (the routed space: '1'; 'B' and '2' for the trunks' shapes)
class Grid:
    def __init__(self, space):
        self.space = space; x0, y0, x1, y1 = -1.0, -1.0, 32.0, 31.0
        self.x0, self.y0 = x0, y0; self.nx, self.ny = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1
        xs = x0 + (np.arange(self.nx) + .5) * G; ys = y0 + (np.arange(self.ny) + .5) * G
        self.X, self.Y = np.meshgrid(xs, ys, indexing="ij")
        ft = BFOOT if space == "B" else FOOT                                       # the basement ceiling: the scanned south half only
        self.inside = self.mask(ft.buffer(-0.3, join_style=2))
        self.capzone = self.mask(ft) & ~self.mask(ft.buffer(-0.55, join_style=2))
        self.wall = self.mask(wall_shape(space))
        blk = np.zeros_like(self.inside)
        for pb in panel_boxes(space): blk |= self.mask(pb)
        if space in ("1", "2"): blk |= self.mask(box(*CLOSET).buffer(.1, join_style=2))   # the closets and their risers: nothing routed through them
        self.blocked = blk
        self.occ = np.zeros(self.inside.shape)
        sh = {"B": [band(TRUNK["B"], TRUNK_W["B"]), box(*PLEN1)], "2": [band(TRUNK["A"], TRUNK_W["A"]), box(*PLEN2)]}.get(space, [])
        self.trunk_shape = unary_union(sh) if sh else Polygon()
        self.band = self.mask(self.trunk_shape.buffer(.05)) if sh else np.zeros_like(blk)

    def mask(self, geom):
        return shapely.contains_xy(geom, self.X, self.Y)

    def cell(self, p):
        return (min(self.nx - 1, max(0, int((p[0] - self.x0) / G))), min(self.ny - 1, max(0, int((p[1] - self.y0) / G))))

    def pt(self, c):
        return (self.x0 + (c[0] + .5) * G, self.y0 + (c[1] + .5) * G)

    def occupy(self, path, w=0.5, on=60.0, near=3.0):
        """A placed duct: its real width + the widest other duct's half + 1/2 in. costs 'on' per cell; a little more around it."""
        if len(path) < 2: return
        ls = LineString(path); self.occ[self.mask(ls.buffer(w / 2 + .42))] += near; self.occ[self.mask(ls.buffer(w / 2 + .38))] += on


def cost_map(g, kind, prefer=None, own=None, dia=0.0):
    """Cost of a duct of this kind per cell. Ducts prefer the hall and the room they serve; they stay off wall lines."""
    c = np.full(g.inside.shape, 1.8)
    for nm in ("Hall", "Kitchen"):
        try: c[g.mask(room_shape(g.space, nm))] = 1.4
        except StopIteration: pass
    if prefer is not None: c[g.mask(prefer)] = 1.0
    c = c + np.where(g.wall, 3.0, 0.0) + g.occ
    for f in FANS:                                                               # fan housings take their joist bay
        if f["space"] == g.space and f["tag"] != own: c[g.mask(Point(f["p"]).buffer(.65))] = np.inf
    c[~g.inside] = np.inf; c[g.blocked] = np.inf
    return c


# ---------------------------------------------------------------------------------------------- outside clearances (3D, IRC M1504.3, G2427.8)
def level_el(lv):
    E = els(); return {"B": E["base"], "1": E["ff1"], "2": E["ff2"]}[lv]


def cap_el():
    E = els()
    return {"B": E["ff1"] - .5, "1": E["ff2"] - .5}                         # the basement rim; the band under the second floor


CAP_EL = cap_el()


def gable_top(y):
    """EL of the east wall's roof line (the rake's underside at the wall) at a station y: the south part's gable (assumed pitch), the north
    part's lower roof."""
    c2 = els()["c2"]
    if y < GABLE["y0"]: return c2 + .3 + (GABLE["north_rise"] - .3) * y / GABLE["y0"] * .25     # the north part's low-slope roof (assumed)
    return c2 + GABLE["pitch"] * min(y - GABLE["y0"], GABLE["y1"] - y)


def gable_vent():
    """The round gable vent at the peak's line: (y, centre EL, radius); bottom 1.8 ft over the second-floor window head (photo, QC M5)."""
    gy = GABLE["ridge_y"]; r = GABLE["vent_dia"] / 2
    return gy, level_el("2") + 2.5 + mq.WIN_H["2"] + GABLE["vent_over_head"] + r, r


def roof2(y):
    """Apt B's roof underside over its ceiling (ft over the second floor): the south part's gable, 6/12 from the plates at y 14.46 and 29.95
    (assumed: verify); the north part's low-slope roof, 4 to 7 in. over its top plate (no attic)."""
    c = mq.CEIL["2"]
    if y < GABLE["y0"]: return c + .3 + .3 * y / GABLE["y0"]
    return c + GABLE["pitch"] * min(y - GABLE["y0"], GABLE["y1"] - y)


def roof_el(y):
    """EL of the roof's top surface at a station y (either roof)."""
    return els()["ff2"] + roof2(y) + ROOF_T


def kit_el(who):
    """EL of a concentric kit's intake: KIT_UP over the roof where it comes through."""
    return roof_el(VENTS[who]["kit"][1]) + KIT_UP


def openings3d():
    """Every window, outside door and the gable vent as (x, y, half width along the wall, bottom EL, top EL)."""
    out = []
    for lv in ("B", "1", "2"):
        f = level_el(lv)
        for cx, cy, w, h, n in mq.windows(lv):
            sill = f + (3.67 if lv == "B" else 2.5); out.append((cx, cy, w / 2, sill, sill + h))
        ax_, w0, a0, a1 = mq.ENTRANCES[lv]
        cx, cy = ((a0 + a1) / 2, w0) if ax_ == "h" else (w0, (a0 + a1) / 2); out.append((cx, cy, (a1 - a0) / 2, f, f + 6.67))
    out.append((0.0, 9.25, 1.35, level_el("1"), level_el("1") + 6.67))           # the first floor's second door on the east wall (EX-202)
    gy, gz, r = gable_vent(); out.append((0.0, gy, r, gz - r, gz + r))           # the round gable vent
    return out


def intakes3d():
    """The concentric terminals on the roof: each takes its combustion air at the kit."""
    return [(v["kit"][0], v["kit"][1], kit_el(who), who) for who, v in VENTS.items()]


def dist_box3d(p, z, o):
    """Distance from a point at EL z to a wall opening (x, y, half width, sill, head)."""
    cx, cy, hw, z0, z1 = o
    dh = max(0.0, math.dist(p, (cx, cy)) - hw); dz = max(0.0, z0 - z, z - z1)
    return math.hypot(dh, dz)


@lru_cache(None)
def lot_line():
    """The county parcel line in the drawn frame, through the QC M3 fit: good to a foot or so; survey."""
    import b390_site as st
    S = st.site(); ring = list(S["parcel"].exterior.coords); pts = []
    for a, c in zip(ring[:-1], ring[1:]):
        n = max(2, int(math.dist(a, c) / .5))
        for t in np.linspace(0, 1, n, endpoint=False): pts.append(from_bay(a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t))
    return LineString(pts + [pts[0]])


def lot_dist(p):
    return lot_line().distance(Point(p))


def deck_shape():
    """The deck at the second floor (SK-204 through the fit): 441's north wall to 390's, east end to west end (x about 1.6 to 26.3), and
    into the recess as far as its west end."""
    e = from_bay(0.0, 5.0)[0]; w = from_bay(24.7, 5.0)[0]
    return box(min(e, 0.0), -8.0, w, 0.0)                     # stops at 441's north wall line: the notch is open (site photo, 13 Dec 2026)


def cond_boxes():
    """The two condensers with the air they need: 12 in. all round (the wall behind), 24 in. service on the open (north) side, the plume straight up."""
    return [box(x0 - 1.0, COND_Y[0] - mq.UNIT["front"], x1 + 1.0, COND_Y[1] + 1.0) for x0, x1 in COND_X.values()]


def plume(p, side, depth=3.0, half=1.5):
    """The patch of ground (or deck) a wall cap's discharge reaches: 3 ft out, 3 ft wide (assumed)."""
    x, y = p
    if side == "E": return box(x - depth, y - half, x, y + half)
    if side == "W": return box(x, y - half, x + depth, y + half)
    if side == "S": return box(x - half, y, x + half, y + depth)
    return box(x - half, y - depth, x + half, y)


def walk_el(pt):
    """The walking surface under a point outside (the stair falls from the first floor's landing to its foot; elsewhere the ground)."""
    x, y = pt
    if STAIR["x"][0] <= x <= STAIR["x"][1] and STAIR["y"][0] <= y <= STAIR["y"][1]:
        y0, y1 = STAIR["y"]; top = level_el("1"); foot = ground(-.6, y1)
        return top - (top - foot) * (y - y0) / (y1 - y0)
    return ground(x, y)


def onto_walk(p, z, side):
    """Why a cap at p, EL z would discharge onto a walk, the stair, the deck or a condenser (R303.5.2), else None."""
    pl = plume(p, side)
    if z > els()["deck"] - 1.0 and pl.intersects(deck_shape()): return "discharges over the deck"
    if z < els()["deck"] and any(pl.intersects(c_) for c_ in cond_boxes()): return "discharges at a condenser or its air"
    st = box(STAIR["x"][0], STAIR["y"][0], STAIR["x"][1], STAIR["y"][1])
    for w in [st] + WALKS:
        if pl.intersects(w):
            c = pl.intersection(w).centroid
            if z - walk_el((c.x, c.y)) < 7.0: return "discharges onto a walk or the stair"
    return None


def roof_edge_dist(p):
    """A roof point's distance to the nearest edge of its roof (the building's outline; the gable's eave line for a point on the low north roof)."""
    q = Point(p); dd = FOOT.exterior.distance(q)
    return dd


def cap_check(space, p, z, caps, side=None):
    """Why a cap may not go here (None if it may). 3 to 4 ft from the county lot line is allowed and flagged (survey)."""
    side = side or side_of_cap(p)
    if lot_dist(p) < LOT_CODE: return f"{lot_dist(p):.1f} ft from the lot line"
    for o in openings3d():
        if dist_box3d(p, z, o) < 3.0: return "within 3 ft of a window, door or vent"
    for x, y, zi, who in intakes3d():
        d3 = math.sqrt((p[0] - x) ** 2 + (p[1] - y) ** 2 + (z - zi) ** 2)
        if d3 < 10.0 and z < zi + 3.0: return f"within 10 ft of {who}'s intake and not 3 ft above it"
    if any(math.dist(p, c_) < CAP_GAP for c_ in caps): return "next to another cap"
    if side == "R":                                                              # a roof cap: on a roof, off its edge, off the gable's eave
        if not FOOT.contains(Point(p)): return "not over a roof"
        if roof_edge_dist(p) < ROOF_EDGE_MIN - 1e-6: return f"{roof_edge_dist(p):.1f} ft from the roof's edge"
        if p[1] < GABLE["y0"] and GABLE["y0"] - p[1] < 2.0: return "under the gable's eave (snow and ice slide onto it)"
        if p[1] >= GABLE["y0"] and roof2(p[1]) - C2 < .5: return "in the eave, no room for the duct"
        return None
    if z - grade_at(p) < 1.5: return "less than 1'-6\" above grade"
    w = onto_walk(p, z, side)
    if w: return w
    return None


def grade_at(p):
    """LiDAR just outside the wall a point is on."""
    x, y = p
    if abs(x - 19.64) < .2 and y < 5.2: return ground(x + .6, y)                  # the recess's west-facing wall
    return ground(x + (.6 if x > 30 else -.6 if x < .5 else 0), y + (.6 if y > 29 else -.6 if y < .5 else (-.6 if abs(y - 5.09) < .2 else 0)))


def side_of_cap(p):
    x, y = p
    if abs(x) < .3: return "E"
    if abs(x - 30.94) < .3: return "W"
    if abs(y - 29.95) < .3: return "S"
    if abs(x - 19.64) < .2 and y < 5.2: return "W"                                # the notch's east wall (faces west, into the open notch)
    if y < .3 or abs(y - 5.09) < .3: return "N"
    return "R"


def plen(path):
    return sum(math.dist(u, v) for u, v in zip(path[:-1], path[1:]))


def reg_box(r):
    """A floor or ceiling register's plan outline at its real size, its long side along x (east-west) or y (north-south): 'ax'."""
    a, b_ = sorted(int(v_) / 12 for v_ in r["g"].split("x")); p = r["p"]
    hx, hy = (b_ / 2, a / 2) if r.get("ax") == "x" else (a / 2, b_ / 2)
    return box(p[0] - hx, p[1] - hy, p[0] + hx, p[1] + hy)


# ---------------------------------------------------------------------------------------------- the layout
@lru_cache(None)
def layout():
    out = dict(regs=[], rets=[], tgs=[], jumps=[], tstat=[], fans=[], dry=[], hood=[], vent=[], kits=[], ls=[], bd=[], problems=[], flags=[], grids={}, cross=[])
    P = out["problems"]; E = els()
    gB, g1, g2 = Grid("B"), Grid("1"), Grid("2"); out["grids"] = {"B": gB, "1": g1, "2": g2}
    gs = {"B": gB, "1": g1, "2": g2}
    S = {k: mq.system(k) for k in mq.SYSTEMS}
    # ---- supply registers
    feeds = {("1", "Living / dining"): "stack in the 4 in. chase at bedroom 1's door end",
             ("1", "Kitchen"): "stack in the mech. closet's corner, grille on its kitchen wall",
             ("B", "Bath"): "register in the plenum's north face, with its own damper",
             ("2", "Living / dining"): "the 12 x 8 in the soffit: its north face", ("2", "Kitchen"): "the 12 x 8 in the soffit: its north face",
             ("2", "Bath 1"): "stub off the soffit, through the hall wall"}
    for k, rows in REGS.items():
        for q in rows:
            fl, room, kind = q["fl"], q["room"], q["kind"]
            x = mq.room(k, fl, room); cfm, cs = x["cfm"], x["cfm_size"]
            if "cfm" in q: cs = cs * q["cfm"] / cfm; cfm = q["cfm"]            # a room with two registers: its CFM shared between them
            r = dict(tag="", code=q.get("code") or REG_CODE[room], over_door=q.get("over_door", False), unit=k, fl=fl, room=room, kind=kind, aim=AIM.get((fl, room)), cfm=cfm, cfm_size=cs, d=mq.round_duct(cs),
                     space=SPACE_OF[fl] if k == "1" else "2", axis=q.get("axis", "p"), c=q.get("c"), at=q.get("at"), side=q.get("side"))
            if kind in ("floor", "ceil"):
                g_ = mq.register(cs); r.update(p=q["p"], ax=q.get("ax", "y"), n=(0, 0), w=int(g_.split("x")[1]) / 12, g=g_, stack="", tip=q["p"], wallc=q["p"],
                                               feed="boot up between two joists, off the basement ceiling" if kind == "floor" else "boot down from the attic")
            else:
                g_, stack = mq.sidewall(cs); g_ = REG_SIZE.get((fl, q.get("code")), REG_SIZE.get((fl, room), g_)); w = int(g_.split("x")[0]) / 12
                if kind in ("soffit", "plenum"): p, n = q["p"], q["n"]; wallc = p
                else: p, n = face(q["axis"], q["c"], q["at"], q["side"]); wallc = (q["c"], q["at"]) if q["axis"] == "v" else (q["at"], q["c"])
                if (fl, room) in STACK_AT: wallc = q.get("stack_at") or STACK_AT[(fl, room)]
                feed = feeds.get((fl, room), "boot straight from the storage's ceiling" if fl == "B" else "wall stack")
                if q.get("over_door"): feed = "in the trunk's end, through the wall over the storage door; its own damper"
                r.update(p=p, n=n, w=w, g=g_, stack=STACK_SIZE.get((fl, room), stack), tip=wallc, wallc=wallc, feed=feed)
            out["regs"].append(r)
    for r in out["regs"]:                                                     # apartment + level - room: A1-BR1, AL-LIV (Apt A's lower level), B-KIT
        r["tag"] = ("AL" if r["fl"] == "B" else "A1" if r["unit"] == "1" else "B") + "-" + r["code"]
    for (k_, fl_, room_) in {(r["unit"], r["fl"], r["room"]) for r in out["regs"]}:   # a room's registers carry all of the room's CFM
        got = sum(r["cfm"] for r in out["regs"] if (r["unit"], r["fl"], r["room"]) == (k_, fl_, room_))
        if abs(got - mq.room(k_, fl_, room_)["cfm"]) > .5: P.append(f"{room_} (level {fl_}): its registers give {got:.0f} CFM, not the room's {mq.room(k_, fl_, room_)['cfm']:.0f}")
    # ---- returns, transfer grilles, the jump duct, thermostats
    for rt in RETS:
        p, n = face(rt["axis"], rt["c"], rt["at"], rt["side"]); s = S[rt["unit"]]
        cfm = s["bsmt"] if rt["name"] == "AL-RET" else s["cfm"] - (s["bsmt"] if rt["name"] == "A1-RET" else 0)
        out["rets"].append(dict(rt, p=p, n=n, cfm=cfm, fpm_grille=cfm / rt["area"], wallc=(rt["c"], rt["at"]) if rt["axis"] == "v" else (rt["at"], rt["c"])))
    for tg in TGS:
        x = mq.room(UNIT_OF[tg["fl"]], tg["fl"], tg["room"])
        a, b_ = ((tg["c"] - HT - .02, tg["at"]), (tg["c"] + HT + .02, tg["at"])) if tg["axis"] == "v" else ((tg["at"], tg["c"] + HT + .02), (tg["at"], tg["c"] - HT - .02))
        out["tgs"].append(dict(tg, cfm=x["cfm"], size="14x8" if x["cfm"] > 110 else "14x6", a=a, b=b_))
    for j in JUMPS:
        x = mq.room(UNIT_OF[j["fl"]], j["fl"], j["room"])
        out["jumps"].append(dict(j, cfm=x["cfm"], size=f"{j['w']} x {j['h']}", fpm=x["cfm"] / (j["w"] * j["h"] / 144), len=plen(j["path"])))
    for t, (fl, x, y, n, what) in TSTAT.items(): out["tstat"].append(dict(tag=t, fl=fl, p=(x, y), n=n, what=what))
    # ---- line sets (fixed routes, each on its own floor's ceiling)
    for k in ("1", "2"):
        path = LS_PATH[k]; fl = EQ_FL[k]
        out["ls"].append(dict(unit=k, fl=fl, space="C" + fl, room_layer="R1" if k == "1" else "S2", path=path, closet=LS_CLOSET, room=LS_ROOM, exit=path[-1],
                              out=LS_OUT, len_in=plen(path)))
    # ---- Apt A's basement branches (by hand), each with a manual balancing damper near its take-off
    for r in out["regs"]:
        if r["space"] != "B": continue
        r["path"] = list(BRANCH[r["tag"]]); r["len"] = plen(r["path"]) if len(r["path"]) > 1 else 0.0; r["layer"] = "B"; r["bay"] = BAY_FROM.get(r["tag"])
        if r["bay"]: r["feed"] = f"off the basement ceiling, then {plen(r['path'][r['bay']:]):.0f} ft up in one joist bay to its boot"
        if len(r["path"]) > 1:
            ls_ = LineString(r["path"]); q = ls_.interpolate(min(.9, ls_.length / 2)); out["bd"].append(dict(tag=r["tag"], p=(q.x, q.y)))
    # ---- Apt B's branches, by hand: soffit (S2) or attic (A)
    for r in out["regs"]:
        if r["space"] != "2": continue
        lay, pth = BRANCH2[r["tag"]]; r["path"] = list(pth); r["layer"] = lay; r["len"] = plen(pth) if len(pth) > 1 else 0.0
    # ---- exhaust: by hand, but the two first-floor fans (in the 1-hr ceiling), routed to their slots
    caps = {"B": [], "1": [], "2": []}
    def cap_cells(space, own):
        g = gs[space]; tc = {}
        for sd, pen, seg in CAPS[space]:
            ln = LineString([seg[:2], seg[2:]])
            for i, j in zip(*np.nonzero(g.capzone & g.mask(ln.buffer(.55)))):
                p = g.pt((i, j)); bp = nearest_points(ln, Point(p))[0]
                if own in CAP_AT and math.dist((bp.x, bp.y), CAP_AT[own]) > .2: continue
                if cap_check(space, (bp.x, bp.y), CAP_EL[space], caps[space]) is None: tc[(i, j)] = pen / G
        return tc
    def route_out(space, src_pts, src_shape=None, own=None, dia=4.0):
        g = gs[space]; tc = cap_cells(space, own)
        if not tc: return None
        cm = cost_map(g, "exhaust", prefer=src_shape, own=own, dia=dia); cm[g.capzone] += 20.0
        for c_ in tc: cm[c_] = 40.0
        src = {g.cell(p_) for p_ in src_pts}
        for c_ in src: cm[c_] = 1.0
        cells = dijkstra(g, cm, {c_: tc[c_] for c_ in tc}, src)
        if not cells: return None
        cells = list(reversed(cells)); path = corners(g, cells, src_pts[0])
        end = g.pt(cells[-1])
        bp = nearest_points(FOOT.exterior, Point(end))[0]; last = path[-2] if len(path) > 1 else path[0]
        if abs(last[1] - path[-1][1]) < 1e-6: path[-1] = (bp.x, last[1])
        else: path[-1] = (last[0], bp.y)
        g.occupy(path, w=dia / 12); caps[space].append(path[-1])
        return path
    def cap_of(x, path):
        """Side and EL of an exhaust's cap."""
        if x["tag"] in ROOF_CAPS: return "R", roof_el(path[-1][1]) + ROOF_CAP_UP
        if "cap_z" in x: return side_of_cap(path[-1]), level_el(x["fl"]) + x["cap_z"]
        return side_of_cap(path[-1]), CAP_EL[x["space"]]
    for dv in DRYERS:
        path = list(EXH_PATH[dv["tag"]]) if dv["tag"] in EXH_PATH else list(EXH2[dv["tag"]][1])
        caps[dv["space"]].append(path[-1])
        Ld = plen(path); bends = max(0, len(path) - 2) + dv.get("el90", 2)
        if dv["rise"] is None: dv = dict(dv, rise=roof2(path[-1][1]) + ROOF_T + .5 - DRY_OUT_Z)   # counted from the dryer's outlet to the roof cap's throat (QC M6)
        extra = (2.0 + ELBOW_EQ) if dv.get("behind") else 0.0                  # the basement's: from the outlet behind the stack to the ceiling, 2 ft and an elbow
        eq = Ld + abs(dv["rise"]) + 2.0 + extra + ELBOW_EQ * bends
        if eq > 35: P.append(f"{dv['tag']}: {eq:.0f} ft equivalent, over 35")
        sd, el = cap_of(dv, path)
        out["dry"].append(dict(dv, path=path, cap=path[-1], len=Ld, bends=bends, eq=eq, side=sd, el=el, layer=dv.get("layer") or EXH2.get(dv["tag"], ("B",))[0]))
    for f in FANS:
        if f["tag"] in EXH_PATH: path = list(EXH_PATH[f["tag"]]); caps[f["space"]].append(path[-1])
        elif f["tag"] in EXH2: path = list(EXH2[f["tag"]][1]); caps["2"].append(path[-1])
        else: path = route_out(f["space"], [f["p"]], room_shape(f["fl"], f["room"]), own=f["tag"], dia=6.0 if f.get("big") else 4.0)
        if path is None: P.append(f"{f['tag']}: no allowed outside wall reachable"); continue
        sd, el = cap_of(f, path)
        out["fans"].append(dict(f, path=path, cap=path[-1], to="roof" if sd == "R" else "wall", len=plen(path), side=sd, el=el, layer=EXH2.get(f["tag"], (f["space"],))[0]))
    for h in HOODS:
        if h["ducted"]:
            cp = (h["cap_x"], 5.09); el = level_el(h["fl"]) + h["up"]
            out["hood"].append(dict(h, path=[(h["x"], 6.4), (h["cap_x"], 6.4), cp], cap=cp, side="N", el=el))
        else: out["hood"].append(dict(h, path=[], cap=None))
    for h in out["hood"]:                                                       # a hood cap 10 ft from every intake, or 3 ft above it
        if not h["ducted"]: continue
        for x, y, zi, who in intakes3d():
            d3 = math.sqrt((h["cap"][0] - x) ** 2 + (h["cap"][1] - y) ** 2 + (h["el"] - zi) ** 2)
            h.setdefault("checks", []).append((who, d3, h["el"] - zi))
    # ---- furnace and water heater vents: each through its own concentric kit on the south part's roof
    for who, v in VENTS.items():
        k = v["unit"]; fl = EQ_FL[k]; kt = v["kit"]; lay = "C" + fl
        top = kit_el(who); rise = top - (level_el(fl) + min(vent_z(who, kd)[0] for kd in v["pipes"]))
        eqs = {}
        for kind, pth in v["pipes"].items():
            L_ = plen(pth); n90 = max(0, len(pth) - 2) + v["extra90"]
            eqs[kind] = L_ + (top - (level_el(fl) + vent_z(who, kind)[0])) + VENT_EL90 * n90
            out["vent"].append(dict(unit=k, fl=fl, what=who.split("-")[0], who=who, kind=kind, dia=v["dia"], path=pth, parts=[(lay, pth)], term=kt, riser=pth[-1],
                                    el=top, len=L_, n90=n90, eq=eqs[kind], space=lay))
        mx = VENT_MAX[(who.split("-")[0], v["dia"])]
        out["kits"].append(dict(who=who, unit=k, fl=fl, dia=v["dia"], term=kt, el=top, wall="roof", eq=max(eqs.values()), eq_parts=eqs, max=mx, rise=rise,
                                space="A", firestop=bool(v.get("firestop")), n90=max(x["n90"] for x in out["vent"] if x["who"] == who),
                                len=max(x["len"] for x in out["vent"] if x["who"] == who)))
        if max(eqs.values()) > mx: P.append(f"{who}: vent {max(eqs.values()):.0f} ft eq., over the {mx} ft assumed for {v['dia']} in.")
    checks(out)
    return out


# ---------------------------------------------------------------------------------------------- real widths and heights (QC M3 B2, M4, M5; M8)
J = CEIL_B                                       # the basement's joists, ft over its floor
C2 = mq.CEIL["2"]; J2 = C2 + .6                  # Apt B's ceiling and its ceiling joists' tops (2x8 assumed), ft over the second floor
HANG = .5 / 12                                   # 1/2 in. clear between any two runs (hangers, insulation), and under the roof
DUCT_CC = 8 / 12                                 # ducts: 8 in. or more between centres where they run side by side
DUCTS = ("supply", "trunk", "return", "exhaust")
INS = {"supply": 2 / 12, "trunk": 2 / 12, "return": 2 / 12, "exhaust": 1 / 12, "pvc": 0.0, "kit": 0.0, "box": 2 / 12}   # jacket in the attic (R-8)
WALL_LAYERS = {"B": "B", "S2": "2", "R1": "1", "R2": "2"}              # layers whose runs hang below the framing, so the level's walls and partitions are in their way
JOISTS = dict(x0=1.07, oc=16 / 12, w=1.5 / 12, d=9.25 / 12)   # every floor's and ceiling's joists: north-south, 16 in. o.c. from x 1.07 (ASSUMED: verify)
ROOM_MIN = {"Living / kitchen": 7.0, "Bedroom": 7.0, "Storage": 6 + 4 / 12}    # the basement's clear heights under ducts (IRC R305.1); the rest 6'-8"


def joist_xs():
    out = []; x = JOISTS["x0"]
    while x < 31: out.append(x); x += JOISTS["oc"]
    return out


def joist_strips(y0=14.787, y1=29.617):
    return [box(x - JOISTS["w"] / 2, y0, x + JOISTS["w"] / 2, y1) for x in joist_xs()]


def bay_of(x):
    """Index of the joist bay holding plan x (bays between joist centres x0 + k oc and x0 + (k + 1) oc)."""
    return int(math.floor((x - JOISTS["x0"]) / JOISTS["oc"]))


def joist_gap(shape):
    """Clear distance from a shape to the nearest assumed joist (negative area overlap = 0)."""
    return min(shape.distance(s) for s in joist_strips(0.0, 29.95))


def bands(D=None):
    """Every duct, pipe, fitting and line set at its real plan width, by layer, with its bottom and top (ft over that level's floor) where they
    are known: dict(tag, kind, unit, w, depth (in.), bot, top, slope, ins, shape, path, obj, end, appl)."""
    D = D or layout(); L = {k: [] for k in ("B", "Bj", "1", "R1", "R2", "C1", "C2", "S2", "A")}
    def add(lay, **kw):
        kw.setdefault("obj", kw["tag"]); kw.setdefault("end", False); kw.setdefault("slope", 0.0); kw.setdefault("ins", 0.0); kw.setdefault("path", []); L[lay].append(kw)
    # ---- supply
    for r in D["regs"]:
        w = r["d"] / 12; pth = r.get("path", [])
        if r["space"] == "B":
            k_ = r.get("bay"); hung = pth[:k_ + 1] if k_ else pth                # the part hung under the joists; the rest is up in a joist bay
            if len(hung) > 1:
                add("B", tag=r["tag"], kind="supply", unit=r["unit"], w=w, depth=r["d"], bot=J - w, top=J, shape=band(hung, w), path=hung, end=True)
            if k_: add("Bj", tag=f"{r['tag']} in its joist bay", kind="bayrun", unit="1", w=w, depth=r["d"], bot=None, top=None, shape=band(pth[k_:], w), path=pth[k_:], obj=r["tag"])
            if r["kind"] == "floor": add("Bj", tag=f"{r['tag']} boot", kind="boot", unit="1", w=FLOOR_REG_W, depth=0, bot=None, top=None, shape=reg_box(r), obj=r["tag"])
            if r["kind"] == "chase":
                c = r["wallc"]; sh = box(*KSTACK) if r["room"] == "Kitchen" else box(c[0] - 5 / 12, c[1] - 1.625 / 12, c[0] + 5 / 12, c[1] + 1.625 / 12)
                add("Bj", tag=f"{r['tag']} stack", kind="boot", unit="1", w=0, depth=0, bot=None, top=None, shape=sh, obj=r["tag"])
                if r["room"] == "Kitchen": add("C1", tag="A1-KIT stack", kind="stack", unit="1", w=0, depth=0, bot=0.0, top=8.0, shape=sh, obj="A1-KIT")
        elif len(pth) > 1:
            lay = r["layer"]; bot = (C2 - w) if lay == "S2" else (J2 + INS["supply"])
            add(lay, tag=r["tag"], kind="supply", unit=r["unit"], w=w, depth=r["d"], bot=bot, top=bot + w, ins=INS["supply"] if lay == "A" else 0, shape=band(pth, w), path=pth, end=True)
    t = TRUNK["B"]; tw = TRUNK_W["B"]
    add("B", tag="trunk 1", kind="trunk", unit="1", w=tw, depth=TRUNK_DEPTH["B"], bot=J - TRUNK_DEPTH["B"] / 12, top=J, shape=band(t, tw), path=t)
    add("B", tag="plenum 1", kind="trunk", unit="1", w=0, depth=PLEN1_D, bot=J - PLEN1_D / 12, top=J, shape=box(*PLEN1), obj="trunk 1")
    add("B", tag="DH-1 discharge", kind="supply", unit="1", w=DH["out_d"] / 12, depth=DH["out_d"], bot=J - DH["out_d"] / 12, top=J, shape=Point(DH["out"]).buffer(DH["out_d"] / 24),
        path=[DH["out"]], obj="DH-1 discharge")                                    # the duct rising from the unit meets the trunk's underside here
    add("Bj", tag="F-1 supply opening", kind="boot", unit="1", w=0, depth=0, bot=None, top=None, shape=box(*F1_OPENING))
    for i, (a_, b_) in enumerate(R1B_BAYS):
        add("Bj", tag=f"AL-RET bay {i + 1}", kind="boot", unit="1", w=0, depth=0, bot=None, top=None, shape=box(a_, R1B_WALL[0], b_, R1B_WALL[1]), obj="AL-RET")
    ta = TRUNK["A"]; twa = TRUNK_W["A"]; zb = J2 + INS["trunk"]
    add("A", tag="trunk 2", kind="trunk", unit="2", w=twa, depth=TRUNK_DEPTH["A"], bot=zb, top=zb + TRUNK_DEPTH["A"] / 12, ins=INS["trunk"], shape=band(ta, twa), path=ta)
    add("A", tag="plenum 2", kind="trunk", unit="2", w=0, depth=8, bot=zb, top=zb + 8 / 12, ins=INS["box"], shape=box(*PLEN2), obj="trunk 2")
    sw, sd = SOFFIT_DUCT_SIZE
    add("S2", tag="soffit duct", kind="trunk", unit="2", w=sw / 12, depth=sd, bot=C2 - sd / 12, top=C2, shape=band(SOFFIT_DUCT, sw / 12), path=SOFFIT_DUCT, obj="trunk 2")
    for j in D["jumps"]:
        zj = J2 + INS["return"]
        add("A", tag="jump duct", kind="return", unit="2", w=j["w"] / 12, depth=j["h"], bot=zj, top=zj + j["h"] / 12, ins=INS["return"], shape=band(j["path"], j["w"] / 12), path=j["path"])
    # ---- exhaust
    for x in D["fans"] + D["dry"]:
        w = (6 if x.get("big") else 4) / 12; lay = x.get("layer", x["space"])
        if lay == "B": bot = J - w
        elif lay == "S2": bot = C2 - w - 1 / 12
        elif lay == "A": bot = J2 + INS["exhaust"]
        else: bot = None
        add(lay, tag=x["tag"], kind="exhaust", unit=x["unit"], w=w, depth=w * 12, bot=bot, top=None if bot is None else bot + w,
            ins=INS["exhaust"] if lay == "A" else 0, shape=band(x["path"], w), path=x["path"], end=True)
    # ---- the closets: PVC from each appliance to its riser; the risers; Apt B's small lines in the risers' corner
    for v in D["vent"]:
        w = OD[v["dia"]] / 12; lay = v["space"]; who = v["who"]; z = VENTS[who].get("zk", {}).get(v["kind"], VENTS[who]["zrun"])
        add(lay, tag=f"{who} {v['kind']}", kind="pvc", unit=v["unit"], w=w, depth=w * 12, bot=z - w / 2, top=z + w / 2, shape=band(v["path"], w), path=v["path"],
            appl=who, end=True)
        rs = Point(v["riser"]).buffer(w / 2)
        add(lay, tag=f"{who} {v['kind']} riser", kind="riser", unit=v["unit"], w=w, depth=0, bot=z, top=8.0, shape=rs, path=[v["riser"]], obj=f"{who} {v['kind']} riser", appl=who)
        if v["unit"] == "1":                                                       # on through the 1-hr floor and up the second floor's closet's back corner, exposed
            add("1", tag=f"{who} {v['kind']} (1-hr floor)", kind="riser", unit="1", w=w, depth=0, bot=None, top=None, shape=rs, path=[v["riser"]], appl=who,
                firestop=bool(VENTS[who].get("firestop")))
            add("C2", tag=f"{who} {v['kind']} riser (Apt A's, exposed in the back corner)", kind="riser", unit="1", w=w, depth=0, bot=0.0, top=8.0, shape=rs, path=[v["riser"]], appl=who,
                obj=f"{who} {v['kind']} riser")
    for lay in ("C1", "1", "C2"):
        add(lay, tag="Apt B's lines (gas, condensate, pan drain)", kind="line", unit="2", w=0, depth=0, bot=0.0 if lay != "1" else None, top=8.0 if lay != "1" else None,
            shape=box(*LINES2), firestop=True)
    for k_ in D["kits"]:
        w = KIT_OD[k_["dia"]] / 12
        add("A", tag=f"{k_['who']} kit", kind="kit", unit=k_["unit"], w=w, depth=w * 12, bot=None, top=None, shape=Point(k_["term"]).buffer(w / 2), path=[k_["term"]], appl=k_["who"])
        add("C2", tag=f"{k_['who']} kit (its fitting under the ceiling)", kind="kit", unit=k_["unit"], w=w, depth=w * 12, bot=7.0, top=8.0, shape=Point(k_["term"]).buffer(w / 2),
            path=[k_["term"]], appl=k_["who"])
    for x in D["ls"]:                                                           # in the closet under its ceiling; in the kitchen in a cover on the ceiling
        tg = f"LS-{x['unit']}"; zb, zt = LS_Z - LS_W / 2, LS_Z + LS_W / 2
        add(x["space"], tag=tg, kind="ls", unit=x["unit"], w=LS_W, depth=2, bot=zb, top=zt, shape=band(x["closet"], LS_W), path=x["closet"])
        add(x["space"], tag=f"{tg} riser", kind="ls", unit=x["unit"], w=LS_W, depth=0, bot=LS_COIL_Z[x["unit"]], top=zt, shape=Point(x["closet"][0]).buffer(LS_W / 2),
            path=[x["closet"][0]], obj=tg)
        add(x["room_layer"], tag=tg, kind="ls", unit=x["unit"], w=3 / 12, depth=6, bot=LS_WALL_Z - 1.5 / 12, top=8.0, shape=band(x["room"], 3 / 12), path=x["room"], end=True)
    return L


def need_clear(p, kind=None):
    """Clear height asked under a run at a plan point of the basement: the living room and bedroom 7'-0", the storage 6'-4", the bath and
    the W/D closet 6'-8" (IRC R305.1 and its exceptions)."""
    q = Point(p)
    for nm in ("Living / kitchen", "Bedroom", "Storage"):
        if room_shape("B", nm).contains(q): return ROOM_MIN[nm], nm.lower()
    return 6 + 8 / 12, "the bath / W-D"


def need_clear2(p):
    """Apt B: what a soffit may come down to over a point of the second floor: habitable rooms and the hall 7'-0", baths 6'-8", closets any."""
    q = Point(p)
    for n_, k_, sh in mq.rooms("2"):
        if sh.contains(q):
            if any(w_ in n_ for w_ in ("Closet", "Mech", "Laundry", "Wardrobe")): return 0.0, n_
            if "Bath" in n_: return 6 + 8 / 12, n_
            return 7.0, n_
    return 0.0, "wall"


def _pts(g):
    """Sample points over a shape: its vertices and a 3 in. grid inside it."""
    out = [g.centroid]
    for gg in getattr(g, "geoms", [g]):
        if gg.geom_type == "Polygon": out += [Point(c) for c in gg.exterior.coords]
    x0, y0, x1, y1 = g.bounds
    for xx in np.arange(x0, x1 + 1e-6, .25):
        for yy in np.arange(y0, y1 + 1e-6, .25):
            if g.buffer(1e-6).contains(Point(xx, yy)): out.append(Point(xx, yy))
    return out


def _along(piece, path):
    """Extent of a piece along the duct's direction there (the segment nearest the piece's centre)."""
    c = piece.centroid; best = None
    for a, b_ in zip(path[:-1], path[1:]):
        d_ = LineString([a, b_]).distance(c)
        if best is None or d_ < best[0]: best = (d_, a, b_)
    _, a, b_ = best; ux, uy = (b_[0] - a[0], b_[1] - a[1]); n = math.hypot(ux, uy) or 1; ux, uy = ux / n, uy / n
    pr = [(q[0] * ux + q[1] * uy) for gg in getattr(piece, "geoms", [piece]) if gg.geom_type == "Polygon" for q in gg.exterior.coords]
    return max(pr) - min(pr) if pr else 0.0


def _walk(path, step=.25):
    """Points along a path with the distance from its start: [(x, y, s)]."""
    out = []; s0 = 0.0
    for a, b_ in zip(path[:-1], path[1:]):
        L_ = math.dist(a, b_); n = max(1, int(L_ / step))
        for i in range(n + 1):
            f = i / n; out.append((a[0] + (b_[0] - a[0]) * f, a[1] + (b_[1] - a[1]) * f, s0 + L_ * f))
        s0 += L_
    return out


def band_clashes(layers=None, D=None):
    """The real-width and real-height test (QC M3, M4, M5; M8). In each layer:
      - two runs may not overlap or come within 1/2 in. (hangers; in the attic, measured from their jackets), and two ducts not within 8 in. of
        centre where they run side by side, unless they are stacked with 1/2 in. or more between them; allowed: a branch at its own trunk's or
        plenum's face, and a vent pipe at its own riser (the joint only);
      - a run below the framing (the basement's ceiling, Apt B's soffit) may cross a wall or partition square to it or end in one; it may not
        run in one; a basement run keeps the room's clear height (7'-0" living room and bedroom, 6'-8" bath, 6'-4" storage); Apt B's soffit
        runs stay inside the soffit and keep 7'-0" in habitable rooms and the hall, 6'-8" in a bath;
      - the attic: every run sits on the ceiling joists, its top with its jacket 1/2 in. or more under the roof's underside;
      - the basement's joists: a boot, a stack's foot or the supply opening sits between two joists (assumed), 1/2 in. clear, over the basement;
      - the closets: the PVC stays inside its closet; Apt A's risers pass the 1-hr floor and the second floor's closet inside the open risers' corner,
        each with a listed firestop; Apt B's pipes stay out of that corner; every riser and kit 1/2 in. clear of the joists (assumed);
      - nothing over a panel's working space or the solid ground.
    Returns (problems, crossings)."""
    B_ = bands(D); probs, xs = [], []
    for lay, items in B_.items():
        if layers and lay not in layers: continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b_ = items[i], items[j]
                if a["obj"] == b_["obj"]: continue
                ia, ib = (a["ins"], b_["ins"]) if lay == "A" else (0.0, 0.0)
                ga = a["shape"].buffer(ia, join_style=2) if ia else a["shape"]; gb = b_["shape"].buffer(ib, join_style=2) if ib else b_["shape"]
                x = ga.intersection(gb)
                near = ga.buffer(HANG / 2).intersection(gb.buffer(HANG / 2))
                cc = None
                if a["kind"] in DUCTS and b_["kind"] in DUCTS and len(a["path"]) > 1 and len(b_["path"]) > 1:
                    ra = max(DUCT_CC / 2, a["w"] / 2 + HANG / 2); rb_ = max(DUCT_CC / 2, b_["w"] / 2 + HANG / 2)
                    cc = LineString(a["path"]).buffer(ra, cap_style="flat").intersection(LineString(b_["path"]).buffer(rb_, cap_style="flat"))
                hit = (not near.is_empty and near.area > 1e-4) or (cc is not None and not cc.is_empty and cc.area > 1e-3)
                if not hit: continue
                names = (a["tag"], b_["tag"])
                zone = unary_union([g for g in (near, cc, x) if g is not None and not g.is_empty])
                if a.get("appl") and a.get("appl") == b_.get("appl") and "kit" in (a["kind"], b_["kind"]): continue    # a kit's fitting takes its own two pipes
                if a.get("appl") and a.get("appl") == b_.get("appl"):                  # a pipe at its own riser: the joint only; a pair's two risers side by side
                    jt = next((q for q in (a, b_) if q["kind"] == "riser"), None); pp = b_ if jt is a else a
                    if jt is not None and pp["kind"] == "pvc" and pp["path"] and math.dist(pp["path"][-1], jt["path"][0]) < 1e-6:
                        if zone.difference(Point(pp["path"][-1]).buffer(pp["w"] / 2 + .08)).area < 1e-3: continue
                        probs.append(f"{lay}: {pp['tag']} runs into its own riser past the joint"); continue
                tr = next((q for q in (a, b_) if q["kind"] == "trunk"), None); br = next((q for q in (a, b_) if q["kind"] == "supply"), None)
                if tr is not None and br is not None and tr["unit"] == br["unit"] and br["path"]:
                    if zone.difference(Point(br["path"][0]).buffer(max(br["w"] / 2, DUCT_CC / 2) + .1 + 2 * (ia + ib))).area < 1e-3: continue   # its take-off, at the trunk's face
                c = zone.centroid
                if lay in ("S2", "A", "C1", "C2") and None not in (a["bot"], b_["bot"], a["top"], b_["top"]):          # stacked with 1/2 in. between them is fine
                    if a["bot"] - b_["top"] - ib >= HANG + ia - 1e-6 or b_["bot"] - a["top"] - ia >= HANG + ib - 1e-6: continue
                what = "overlaps" if (not x.is_empty and x.area > 1e-4) else "is under 1/2 in. from" if (not near.is_empty and near.area > 1e-4) else "is under 8 in. of centre from"
                probs.append(f"{lay}: {a['tag']} {what} {b_['tag']} at ({c.x:.1f}, {c.y:.1f})")
        if lay in WALL_LAYERS:                                                   # walls and partitions in the way
            wl = WALL_LAYERS[lay]; W = wall_shape(wl)
            for it in items:
                if len(it["path"]) < 2: continue
                x = it["shape"].intersection(W)
                for pc in getattr(x, "geoms", [x]):
                    if pc.is_empty or pc.geom_type != "Polygon" or pc.area < 2e-3: continue
                    rest = pc.difference(Point(it["path"][-1]).buffer(.55)) if it["end"] else pc
                    for rp in getattr(rest, "geoms", [rest]):
                        if rp.is_empty or rp.geom_type != "Polygon" or rp.area < 2e-3: continue
                        if _along(rp, it["path"]) > T + .15:
                            probs.append(f"{lay}: {it['tag']} runs in a wall or partition at ({rp.centroid.x:.1f}, {rp.centroid.y:.1f}), {_along(rp, it['path']) * 12:.0f} in.")
        if lay == "S2":                                                          # below Apt B's ceiling: the clear under it; the soffit duct inside the soffit
            sof = Polygon(SOFFIT2)
            for it in items:
                if it["bot"] is None: continue
                if it["tag"] == "soffit duct" and it["shape"].difference(sof.buffer(-.1, join_style=2)).area > 1e-3:
                    probs.append("S2: the soffit duct leaves the soffit (or its 1-1/4 in. framing)")
                low = SOFFIT2_BOT if it["shape"].intersection(sof).area > .5 * it["shape"].area else it["bot"]
                for q in _pts(it["shape"]):
                    nd, nm = need_clear2((q.x, q.y))
                    if low < nd - 1e-6:
                        probs.append(f"S2: {it['tag']} comes down to {low * 12:.0f} in. in the {nm.lower()} ({nd * 12:.0f} min.)"); break
        if lay == "A":                                                           # Apt B's attic: over the south part, on the ceiling joists, under the roof
            for it in items:
                if it["kind"] == "kit": continue
                if it["bot"] is None: continue
                if it["bot"] < J2 - 1e-6: probs.append(f"A: {it['tag']} sits below the ceiling joists' tops")
                hw = it["w"] / 2 + it["ins"]
                pts = _walk(it["path"]) if len(it["path"]) > 1 else [(q.x, q.y, 0.0) for q in _pts(it["shape"])]
                worst = None
                for x_, y_, s_ in pts:
                    zr = min(roof2(y_ - hw), roof2(y_ + hw), roof2(y_))
                    if y_ - hw < GABLE["y0"]: zr = -1.0                          # north of the eave: no attic
                    top = it["top"] + it["slope"] * s_ + it["ins"]
                    if zr - top < HANG - 1e-6 and (worst is None or zr - top < worst[0]): worst = (zr - top, x_, y_)
                if worst: probs.append(f"A: {it['tag']} meets the roof at ({worst[1]:.1f}, {worst[2]:.1f}): {worst[0] * 12:.1f} in. under its underside (1/2 in. min.)")
        if lay == "Bj":                                                          # the first floor's floor: boots, stacks and the opening between joists (assumed)
            JS = joist_strips(); inner = BFOOT.buffer(-T, join_style=2); WB = wall_shape("B")
            for it in items:
                if it["kind"] == "bayrun":                                           # a run inside a bay: north-south, between two joists, shallower than they are
                    xs_ = {round(q[0], 3) for q in it["path"]}
                    if len(xs_) > 1: probs.append(f"Bj: {it['tag']} does not run along the joists")
                    if min(it["shape"].distance(s_) for s_ in JS) < HANG - 1e-6: probs.append(f"Bj: {it['tag']} meets a joist (joists assumed; 1/2 in. clear needed)")
                    if it["depth"] > JOISTS["d"] * 12 - 1.5: probs.append(f"Bj: {it['tag']}: a {it['depth']} in. duct does not fit in the joists' depth")
                    if not inner.contains(it["shape"]): probs.append(f"Bj: {it['tag']} is not over the basement")
                if it["kind"] != "boot": continue
                dj = min(it["shape"].distance(s) for s in JS)
                if dj < HANG - 1e-6: probs.append(f"Bj: {it['tag']} sits on a joist at x {it['shape'].centroid.x:.2f} (joists assumed; 1/2 in. clear needed)")
                if it["obj"] == "AL-RET": continue                                    # (in the wall line, both levels)
                if not inner.contains(it["shape"]): probs.append(f"Bj: {it['tag']} is not over the basement (solid ground or the foundation wall below)")
                elif it["obj"] not in ("A1-LIV", "A1-KIT") and it["shape"].intersection(WB).area > 1e-3: probs.append(f"Bj: {it['tag']} sits over a basement partition")
            north = box(-1, -1, 32, mq.NORTH_Y)
            for it in items:
                if it["shape"].intersection(north).area > .02: probs.append(f"{it['tag']} runs over the solid ground")
            boots = [it for it in items if it["kind"] == "boot"]
        if lay == "B":                                                           # real bottoms against each room's clear height; panels; the solid ground
            rb = unary_union([box(a_, R1B_WALL[0], b2, R1B_WALL[1]) for a_, b2 in R1B_BAYS])
            for it in items:
                if it["bot"] is None: continue
                for q in _pts(it["shape"]):
                    nd, nm = need_clear((q.x, q.y), it["kind"])
                    if it["bot"] < nd - .005:
                        probs.append(f"B: {it['tag']} hangs to {it['bot'] * 12:.0f} in. over {nm} ({nd * 12:.0f} in. min.)"); break
                for pb in panel_boxes("B"):
                    if it["shape"].intersects(pb): probs.append(f"B: {it['tag']} is over SP-B's working space")
                if it["shape"].intersection(rb).area > 1e-3: probs.append(f"B: {it['tag']} runs through AL-RET's stud bays")
            north = box(-1, -1, 32, mq.NORTH_Y)
            for it in items:
                if it["shape"].intersection(north).area > .02: probs.append(f"{it['tag']} runs over the solid ground")
        if lay in ("C1", "C2"):                                                  # the mech. closets
            cl = box(*CLOSET); ch = box(*CHASE); chin = box(*CHASE_IN)
            for it in items:
                if it["kind"] == "pvc":
                    if it["shape"].difference(cl).area > 1e-4: probs.append(f"{lay}: {it['tag']} leaves the closet")
                    if lay == "C2" and it["shape"].intersects(ch): probs.append(f"C2: {it['tag']} (Apt B's) enters Apt A's risers' corner")
                if it["kind"] == "riser" and it["unit"] == "1":
                    if not chin.buffer(-HANG).contains(it["shape"]): probs.append(f"{lay}: {it['tag']} is not inside the risers' corner")
                if it["kind"] == "riser" and it["unit"] == "2" and lay == "C2":
                    if it["shape"].intersects(ch): probs.append(f"C2: {it['tag']} (Apt B's) stands in Apt A's risers' corner")
                    if not cl.buffer(-HANG).contains(it["shape"]): probs.append(f"C2: {it['tag']} is not inside the closet")
                if it["kind"] in ("riser", "line") and joist_gap(it["shape"]) < HANG - 1e-6:
                    probs.append(f"{lay}: {it['tag']} meets a joist above at x {it['shape'].centroid.x:.2f} (joists assumed; 1/2 in. clear needed)")
                if it["kind"] == "line" and not chin.contains(it["shape"]): probs.append(f"{lay}: Apt B's lines are not inside the risers' corner")
        if lay == "1":                                                           # the 1-hr floor: what passes it in the closet
            chin = box(*CHASE_IN)
            for it in items:
                if it["kind"] not in ("riser", "line"): continue
                if not it.get("firestop"): probs.append(f"1: {it['tag']} passes the 1-hr floor without a listed firestop system (IRC R302.4.1)")
                if not chin.contains(it["shape"]): probs.append(f"1: {it['tag']} passes the 1-hr floor outside the risers' corner")
                if joist_gap(it["shape"]) < HANG - 1e-6: probs.append(f"1: {it['tag']} meets a joist of the 1-hr floor at x {it['shape'].centroid.x:.2f} (joists assumed)")
    if layers is None or "A" in layers: probs += kit_checks(D) + drop_checks(D)
    if layers is None or "C1" in layers or "C2" in layers: probs += closet_checks()
    return probs, xs


def kit_checks(D=None):
    """The four concentric kits on the south part's roof (G2427.8 and the makers' rules; M8)."""
    P = []; K = [(who, v["kit"], v["dia"]) for who, v in VENTS.items()]
    for i in range(len(K)):
        for j in range(i + 1, len(K)):
            dd = math.dist(K[i][1], K[j][1])
            if dd < KIT_GAP - 1e-6: P.append(f"A: {K[i][0]} and {K[j][0]} kits {dd * 12:.1f} in. apart (12 in. min. between centres)")
    for who, kt, dia in K:
        x, y = kt; r_ = KIT_OD[dia] / 24
        if y < GABLE["y0"] or not FOOT.contains(Point(kt)): P.append(f"A: {who}'s kit is not over the south part's roof"); continue
        if y - GABLE["y0"] < KIT_EAVE_MIN - 1e-6: P.append(f"A: {who}'s kit is {y - GABLE['y0']:.1f} ft from the eave ({KIT_EAVE_MIN:.0f} ft min. up the slope)")
        if roof2(y) - C2 < KIT_ATTIC_MIN - 1e-6: P.append(f"A: {who}'s kit has {12 * (roof2(y) - C2):.0f} in. between the ceiling and the roof (12 in. min.)")
        if roof_edge_dist(kt) < ROOF_EDGE_MIN: P.append(f"A: {who}'s kit is at the roof's edge")
        if kit_el(who) - roof_el(y) < 2.0 - 1e-6: P.append(f"A: {who}'s kit is {kit_el(who) - roof_el(y):.1f} ft over the roof (12 in. + 12 in. of snow)")
        if joist_gap(Point(kt).buffer(r_)) < HANG - 1e-6: P.append(f"A: {who}'s kit meets a ceiling joist at x {x:.2f} (joists assumed; 1/2 in. clear needed)")
        v = VENTS[who]; ends = [pp[-1] for pp in v["pipes"].values()]
        if any(math.dist(e_, kt) > .5 for e_ in ends): P.append(f"A: {who}'s kit is not over its two risers (an offset in the attic: not drawn)")
        gy, gz, gr = gable_vent()
        if dist_box3d(kt, kit_el(who), (0.0, gy, gr, gz - gr, gz + gr)) < 3.0: P.append(f"A: {who}'s kit is within 3 ft of the gable vent")
    return P


def drop_checks(D=None):
    """What passes Apt B's ceiling framing (M8; QC M5 'joists through stacks and drops'): the soffit's drop from the attic trunk, CC-2's supply
    opening, the jump duct's grilles and the fan housings: each between two joists (assumed north-south, 16 in. o.c.), 1/2 in. clear."""
    D = D or layout(); P = []
    dr = box(*SOFFIT_DROP); sof = Polygon(SOFFIT2).buffer(-.1, join_style=2)
    tr = band(TRUNK["A"], TRUNK_W["A"])
    if joist_gap(dr) < HANG - 1e-6: P.append("A: the soffit's drop meets a ceiling joist (joists assumed; 1/2 in. clear needed)")
    if dr.difference(sof).area > 1e-4: P.append("A: the soffit's drop is not inside the soffit")
    if dr.difference(tr).area > 1e-4: P.append("A: the soffit's drop is not under the attic trunk")
    if dr.difference(band(SOFFIT_DUCT, SOFFIT_DUCT_SIZE[0] / 12).buffer(.06)).area > 1e-4: P.append("A: the soffit's drop is not over the soffit duct")
    op = box(*F2_OPENING)
    if joist_gap(op) < HANG - 1e-6: P.append("A: CC-2's supply opening meets a ceiling joist (joists assumed; 1/2 in. clear needed)")
    if not box(*FURN["2"]).contains(op): P.append("A: CC-2's supply opening is not over F-2")
    if not box(*PLEN2).contains(op): P.append("A: CC-2's supply opening is not under the attic plenum")
    for j in D["jumps"]:
        for e_ in (j["path"][0], j["path"][-1]):
            if joist_gap(box(e_[0] - .5, e_[1] - .33, e_[0] + .5, e_[1] + .33)) < HANG - 1e-6: P.append(f"A: the jump duct's grille at x {e_[0]:.2f} meets a ceiling joist (assumed)")
    for f in FANS:
        if f.get("lowered"): continue
        if joist_gap(box(f["p"][0] - FAN_HALF, f["p"][1] - FAN_HALF, f["p"][0] + FAN_HALF, f["p"][1] + FAN_HALF)) < HANG - 1e-6:
            P.append(f"{f['tag']}: its housing meets a joist at x {f['p'][0]:.2f} (joists assumed north-south, 16 in. o.c.)")
    return P


def closet_checks():
    """Each mech. closet against IRC M1305.1 and the makers' clearances (M8): the appliances inside it and clear of each other, the risers' corner and the
    walls; the doors wide enough and in front of both; 30 x 30 in. of level working space in the hall in front of each, doors open."""
    P = []; cx0, cy0, cx1, cy1 = CLOSET; cl = box(*CLOSET); ch = box(*CHASE); a0, a1 = MDOOR
    hall = room_shape("1", "Hall").buffer(.02)
    if not cl.buffer(.02).contains(ch): P.append("closets: the risers' corner is not inside the closet")
    for k in ("1", "2"):
        f = FURN[k]; fb = box(*f); wh = Point(WH[k]).buffer(WH_R); pan = Point(WH[k]).buffer(PAN_R); nm = f"closet {k}"
        if not cl.contains(fb): P.append(f"{nm}: F-{k} is not inside the closet")
        if f[0] - cx0 < CLEAR - 1e-6: P.append(f"{nm}: F-{k}'s front is {12 * (f[0] - cx0):.1f} in. from the doors (3 in. min.)")
        if cx1 - f[2] < CLEAR - 1e-6: P.append(f"{nm}: F-{k}'s back is {12 * (cx1 - f[2]):.1f} in. from the wall (3 in. min., M1305.1.1)")
        if cy1 - f[3] < CLEAR - 1e-6: P.append(f"{nm}: F-{k}'s side is {12 * (cy1 - f[3]):.1f} in. from the wall (3 in. min., M1305.1.1)")
        if fb.distance(ch) < CLEAR - 1e-6: P.append(f"{nm}: F-{k}'s side is {12 * fb.distance(ch):.1f} in. from the risers' corner (3 in. min., M1305.1.1)")
        if not cl.buffer(1e-6).contains(pan): P.append(f"{nm}: WH-{k}'s 24 in. pan does not fit in the closet")
        for other, sh in (("the risers' corner", ch), (f"F-{k}", fb)):
            if pan.intersection(sh).area > 1e-4: P.append(f"{nm}: WH-{k}'s pan overlaps {other}")
        if k == "1":
            ks = box(*KSTACK)
            if not cl.buffer(.03).contains(ks): P.append(f"{nm}: the kitchen's stack is not inside the closet")
            for other, sh in ((f"WH-{k}'s pan", pan), ("the risers' corner", ch), (f"F-{k}", fb)):
                if ks.intersection(sh).area > 1e-4: P.append(f"{nm}: the kitchen's stack overlaps {other}")
            if KSTACK[3] > a0 - 1e-6: P.append(f"{nm}: the kitchen's stack stands in the doorway")
        if a1 - a0 < max(2.0, 2 * WH_R + 2 / 12) - 1e-6: P.append(f"{nm}: the doors are {12 * (a1 - a0):.0f} in. wide (24 in. min. and the heater's 22 in. + 2, M1305.1)")
        if not (a0 <= WH[k][1] <= a1): P.append(f"{nm}: the doors are not in front of WH-{k}")
        if not (a0 - 1e-6 <= f[1] and f[3] <= a1 + 1e-6): P.append(f"{nm}: the doors do not uncover F-{k}'s full front")
        for sv, (what, lo, hi) in zip(SERVICE, ((f"F-{k}", f[1], f[3]), (f"WH-{k}", WH[k][1] - .1, WH[k][1] + .1))):
            x0, y0, x1, y1 = sv.bounds
            if x1 - x0 < 2.5 - 1e-6 or y1 - y0 < 2.5 - 1e-6: P.append(f"{nm}: {what}'s working space is under 30 x 30 in. (M1305.1)")
            if not (y0 - 1e-6 <= lo and hi <= y1 + 1e-6): P.append(f"{nm}: {what}'s working space is not in front of it")
            if abs(x1 - (cx0 - T)) > .05: P.append(f"{nm}: {what}'s working space is not at the doors")
            if not room_shape(k, "Hall").buffer(.02).contains(sv): P.append(f"{nm}: {what}'s working space is not all in the hall")
            bad = [g_ for g_ in mq.layout(k)["fx"] if g_[0] not in ("panel",) and fx_shape(g_).intersection(sv).area > 1e-3]
            if bad: P.append(f"{nm}: {what}'s working space has a fixture in it ({bad[0][0]})")
            sw = unary_union([s_ for s_ in _door_swings(k)])
            if sw.intersection(sv).area > 1e-3: P.append(f"{nm}: a door swings into {what}'s working space")
    return P


def _door_swings(fl):
    """The swept quarter circles of one level's hinged doors (not the bifolds)."""
    L = mq.layout(fl); out = []
    for axis, w0, a0, a1, hinge, sw in L["doors"]:
        wd = a1 - a0; hp = a0 if hinge == "lo" else a1; far = a1 if hinge == "lo" else a0
        pts = [(hp, w0)] + [(hp + (far - hp) * math.cos(t), w0 + sw * wd * math.sin(t)) for t in np.linspace(0, math.pi / 2, 14)]
        out.append(Polygon([(u, v) if axis == "h" else (v, u) for u, v in pts]).buffer(0))
    return out


def checks(out):
    """Every rule the owner set, checked against what was placed; anything broken goes to 'problems', anything to verify to 'flags'."""
    P = out["problems"]; F = out["flags"]
    for r in out["regs"] + out["rets"]:
        fl = r["fl"]; nm_ = r.get("tag") or r.get("name"); kind = r.get("kind")
        if kind in ("floor", "ceil"): continue
        p, n, u = r["p"], r["n"], (abs(r["n"][1]), abs(r["n"][0]))
        span = LineString([(p[0] - u[0] * (r["w"] / 2 + .17), p[1] - u[1] * (r["w"] / 2 + .17)), (p[0] + u[0] * (r["w"] / 2 + .17), p[1] + u[1] * (r["w"] / 2 + .17))])
        if r.get("over_door"):                                                   # over a door's head: the door under its full width, room over the head
            dr = [d_ for d_ in mq.layout(fl)["doors"] if d_[0] == r["axis"] and abs(d_[1] - r["c"]) < .01 and d_[2] + .25 <= r["at"] - r["w"] / 2 and r["at"] + r["w"] / 2 <= d_[3] - .25]
            if not dr: P.append(f"{nm_}: not over a door (its width inside the door's, 3 in. off each jamb)")
            h_ = int(r["g"].split("x")[1]) / 12
            if OVER_DOOR_HEAD + h_ + OVER_DOOR_PLATE > mq.CEIL[fl] + 1e-6: P.append(f"{nm_}: no room between the door's header and the top plate for a {r['g']} register")
            tr = TRUNK["B"][-1]
            if fl == "B" and (abs(tr[1] - r["at"]) > .01 or abs(tr[0] - (r["c"] + HT)) > .5): P.append(f"{nm_}: not at the trunk's end")
            continue
        if kind not in ("over", "platform", "soffit", "plenum") and \
                not wall_shape(fl).buffer(.03).contains(LineString([(q[0] - n[0] * .06, q[1] - n[1] * .06) for q in span.coords])):
            P.append(f"{nm_}: not on a solid wall for its full width")
        if kind == "soffit":
            sof = Polygon(SOFFIT2).exterior
            if any(sof.distance(Point(q)) > .02 for q in LineString([(p[0] - u[0] * r["w"] / 2, p[1] - u[1] * r["w"] / 2), (p[0] + u[0] * r["w"] / 2, p[1] + u[1] * r["w"] / 2)]).coords):
                P.append(f"{nm_}: not on a face of the soffit")
        if kind == "plenum" and box(*PLEN1).exterior.distance(Point(p)) > .02: P.append(f"{nm_}: not on the plenum's face")
        if kind in ("over", "platform"):
            if not (MDOOR[0] - 1e-6 <= r["at"] - r["w"] / 2 and r["at"] + r["w"] / 2 <= MDOOR[1] + .1): P.append(f"{nm_}: not within the closet's doorway")
            if kind == "platform" and r["at"] - r["w"] / 2 < R2_PLAT_Y - 1e-6: P.append(f"{nm_}: wider than the return platform's face")
        else:
            front = Polygon(list(span.coords) + [(q[0] + n[0] * .9, q[1] + n[1] * .9) for q in reversed(span.coords)])
            span0 = LineString([(p[0] - u[0] * r["w"] / 2, p[1] - u[1] * r["w"] / 2), (p[0] + u[0] * r["w"] / 2, p[1] + u[1] * r["w"] / 2)])
            front0 = Polygon(list(span0.coords) + [(q[0] + n[0] * .9, q[1] + n[1] * .9) for q in reversed(span0.coords)])     # the grille itself
            if front.intersects(swings(fl)): P.append(f"{nm_}: in a door swing")
            bad = [f for f in mq.layout(fl)["fx"] if f[0] in ("ref", "range", "tub", "van", "wd", "furn", "wh", "counter", "shelf") and fx_shape(f).intersects(front.buffer(-.02))]
            if bad: P.append(f"{nm_}: something tall or wet below it ({bad[0][0]})")
            for pb in panel_boxes(fl):
                if pb.intersects(front0): P.append(f"{nm_}: in a panel's working space")
            if kind not in ("soffit", "plenum") and any(sv.intersects(Point(p).buffer(.3)) for sv in SERVICE) and fl in ("1", "2"): P.append(f"{nm_}: in a working space")
        for t in out["tstat"]:
            if t["fl"] == fl and math.dist(t["p"], p) < 2.0 + r["w"] / 2: P.append(f"{nm_}: within 2 ft of thermostat {t['tag']}")
        if not reg_shape(fl, r["room"]).buffer(.2).contains(Point(p[0] + n[0] * .5, p[1] + n[1] * .5)): P.append(f"{nm_}: not facing its room")
    P += point_reg_checks(out)
    for rt in out["rets"]:                                                       # IRC M1602.2: no return within 10 ft of a cooking appliance; none from a closet, bath or kitchen
        for f in mq.layout(rt["fl"])["fx"]:
            if f[0] == "range" and fx_shape(f).distance(Point(rt["p"])) < 10.0: P.append(f"{rt['name']}: {fx_shape(f).distance(Point(rt['p'])):.1f} ft from a range")
        if rt["room"] not in ("Hall", "Bedroom", "Living / dining"): P.append(f"{rt['name']}: a return from the {rt['room'].lower()} (M1602.2)")
    s1 = mq.system("1")
    out["ret_fpm"] = {rt["name"].replace("-", ""): rt["fpm_grille"] for rt in out["rets"]}
    out["ret_fpm"]["R1B_bays"] = s1["bsmt"] / R1B_AREA
    for rt in out["rets"]:
        if rt["fpm_grille"] > 300 + 1e-6: P.append(f"return {rt['name']}: {rt['fpm_grille']:.0f} fpm through the grille, over 300")
    if out["ret_fpm"]["R1B_bays"] > 700: P.append(f"AL-RET's stud bays: {out['ret_fpm']['R1B_bays']:.0f} fpm, over 700")
    for j in out["jumps"]:
        if j["fpm"] > 400: P.append(f"jump duct ({j['room']}): {j['fpm']:.0f} fpm, over 400")
        for e_ in (j["path"][0], j["path"][-1]):
            for t in out["tstat"]:
                if t["fl"] == j["fl"] and math.dist(t["p"], e_) < 2.0: P.append(f"jump duct ({j['room']}): a grille within 2 ft of thermostat {t['tag']}")
        if not room_shape(j["fl"], j["room"]).contains(Point(j["path"][0])): P.append(f"jump duct: its first grille is not in {j['room']}")
        if not room_shape(j["fl"], "Hall").contains(Point(j["path"][-1])): P.append("jump duct: its second grille is not in the hall")
        if Polygon(SOFFIT2).buffer(.3).contains(Point(j["path"][-1])): P.append("jump duct: its hall grille is in the soffit")
    for k, s in (("1", mq.system("1")), ("2", mq.system("2"))):                 # room CFMs sum to the blower; trunk and stack velocities
        tot = sum(r["cfm"] for r in out["regs"] if r["unit"] == k)
        if tot != s["cfm"]: P.append(f"unit {k}: the registers' CFM sum to {tot}, the blower gives {s['cfm']}")
    off_plen = sum(r["cfm"] for r in out["regs"] if r["unit"] == "1" and (not r.get("path") or abs(r["path"][0][0] - PLEN1[2]) < .01))
    v = {"trunk 1": (s1["cfm"] - off_plen) / (TRUNK_W["B"] * TRUNK_DEPTH["B"] / 12),
         "F-1's supply opening": s1["cfm"] / box(*F1_OPENING).area,
         "trunk 2": sum(r["cfm"] for r in out["regs"] if r["unit"] == "2" and r["tag"] not in ("B-BR2", "B-BA2")) / (TRUNK_W["A"] * TRUNK_DEPTH["A"] / 12),
         "soffit drop": sum(r["cfm"] for r in out["regs"] if r["tag"] in ("B-LIV", "B-KIT")) / box(*SOFFIT_DROP).area,
         "CC-2's supply opening": mq.system("2")["cfm"] / box(*F2_OPENING).area,
         "soffit duct": sum(r["cfm"] for r in out["regs"] if r["tag"] in ("B-LIV", "B-KIT")) / (SOFFIT_DUCT_SIZE[0] * SOFFIT_DUCT_SIZE[1] / 144),
         "A1-KIT's stack": next(r["cfm"] for r in out["regs"] if r["tag"] == "A1-KIT") / box(*KSTACK).area}
    out["fpm"] = v
    for nm, vv in v.items():
        if vv > 900: P.append(f"{nm}: {vv:.0f} fpm, over 900")
    pr, xs = band_clashes(D=out); P += pr; out["cross"] = xs
    out["under"] = [f"{x['b']} under {x['a']}" for x in xs]
    for lay in ("S2", "A"):
        for it in bands(out)[lay]:
            for pb in panel_boxes("2"):
                if it["shape"].intersects(pb): P.append(f"{it['tag']} passes a panel's working space")
    for f in out["fans"]:                                                       # only the two first-floor bath fans are in the 1-hr ceiling
        if f["space"] == "1" and not (f.get("crd") or f.get("drop")): P.append(f"{f['tag']}: in the 1-hr ceiling without a radiation damper")
        if f.get("drop"):                                                       # in a bath's dropped ceiling: the whole run inside that bath, the fan and duct fitting in the drop, 6'-8" left under it
            rm = room_shape(f["fl"], f["room"])
            if not rm.buffer(.6).contains(LineString(f["path"])): P.append(f"{f['tag']}: its duct leaves {f['room']}'s dropped ceiling before the outside wall")
            if BATH_DROP * 12 < 4 + 2 + 1.5: P.append(f"{f['tag']}: the dropped ceiling is too shallow for a 4 in. duct, its hangers and the fan's housing")
            if 8.0 - BATH_DROP < 80 / 12: P.append(f"{f['tag']}: under 6'-8\" below the dropped ceiling (R305.1)")
    allcaps = [x for x in out["fans"] + out["dry"]]
    for x in allcaps + [h for h in out["hood"] if h["ducted"]]:                 # every cap, checked again; 3 to 4 ft from the lot line flagged
        if not x.get("cap"): continue
        z = x["el"]; others = [c["cap"] for c in allcaps if c is not x and c.get("space") == x.get("space")]
        why = cap_check(x.get("space", "hood"), x["cap"], z, others if x.get("space") else [], side=x.get("side"))
        ld = lot_dist(x["cap"])
        if x.get("owner") and x["tag"].startswith("EF"):                         # a fan to its nearest wall (owner): the lot line flagged, every other rule kept
            if why and "lot line" not in why: P.append(f"{x['tag']} cap: {why}")
            if ld < LOT_MIN: F.append(f"{x['tag']} cap (west wall, its nearest wall: owner): {ld:.1f} ft from the county lot line (3 ft, IRC M1504.3): survey, and "
                                      f"the city's OK, before cutting")
        elif x.get("owner"):                                                     # the owner's place for it (a dryer vents there today): flagged, with every figure
            op = min(dist_box3d(x["cap"], z, o) for o in openings3d())
            F.append(f"{x['tag']} cap (west wall, where a dryer vents today: owner): {ld:.1f} ft from the county lot line (3 ft, IRC M1504.3) and {op:.1f} ft from "
                     f"the kitchen window (3 ft if it opens, M1502.3): survey, and the city's OK, before cutting")
            if z - grade_at(x["cap"]) < 1.5: P.append(f"{x['tag']} cap: less than 1'-6\" above grade")
            if onto_walk(x["cap"], z, x.get("side")): P.append(f"{x['tag']} cap: {onto_walk(x['cap'], z, x.get('side'))}")
        else:
            if why: P.append(f"{x['tag']} cap: {why}")
            if ld < LOT_MIN: F.append(f"{x['tag']} cap {ld:.1f} ft from the county lot line (3 ft min.): survey before cutting")
        x["lot"] = ld; x["above"] = (ROOF_CAP_UP if x.get("side") == "R" else z - grade_at(x["cap"]))
        x["open"] = min(dist_box3d(x["cap"], z, o) for o in openings3d())
        x["intake"] = min(math.dist((x["cap"][0], x["cap"][1], z), (i[0], i[1], i[2])) for i in intakes3d())
    cl = [(x["tag"], (x["cap"][0], x["cap"][1], x["el"])) for x in allcaps + [h for h in out["hood"] if h["ducted"]]]
    for i in range(len(cl)):                                                    # every cap, hoods too: 1'-6" apart (QC M4)
        for j in range(i + 1, len(cl)):
            if math.dist(cl[i][1], cl[j][1]) < CAP_GAP - 1e-6: P.append(f"{cl[i][0]} and {cl[j][0]} caps {math.dist(cl[i][1], cl[j][1]):.2f} ft apart (1.5 min.)")
    out["cap_gap"] = min(math.dist(cl[i][1], cl[j][1]) for i in range(len(cl)) for j in range(i + 1, len(cl)))
    for v in out["kits"]:                                                       # each terminal's figures for the sheets
        y = v["term"][1]
        v["open"] = min(dist_box3d(v["term"], v["el"], o) for o in openings3d())
        v["above"] = v["el"] - roof_el(y); v["lot"] = lot_dist(v["term"]); v["eave"] = y - GABLE["y0"]; v["attic"] = roof2(y) - C2
        v["cap"] = min(math.dist((v["term"][0], v["term"][1], v["el"]), c_[1]) for c_ in cl)
        v["near"] = min(math.dist(v["term"], w["term"]) for w in out["kits"] if w is not v) if len(out["kits"]) > 1 else 9.0
    for x in allcaps:
        if x.get("side") in ("E", "W", "S", "N") and onto_walk(x["cap"], x["el"], x["side"]) is None: x["walk"] = "clear"
    dv1 = next((x for x in out["dry"] if x["tag"] == "DV-1"), None)
    if dv1:
        dv1["cond"] = min(Point(dv1["cap"]).distance(box(x0, COND_Y[0], x1, COND_Y[1])) for x0, x1 in COND_X.values())
        if dv1["cond"] < 3.0: P.append(f"DV-1 cap: {dv1['cond']:.1f} ft from a condenser (3 ft min.: lint)")


def point_reg_checks(out):
    """Floor registers (first floor, over the basement) and ceiling registers (second floor, under the attic)."""
    P = []; JS = joist_strips(); inner = BFOOT.buffer(-T, join_style=2)
    for r in out["regs"]:
        if r["kind"] not in ("floor", "ceil"): continue
        fl = r["fl"]; p = r["p"]; nm_ = r["tag"]; rm = room_shape(fl, r["room"])
        x0, y0, x1, y1 = reg_box(r).bounds; W = wall_shape(fl)                   # owner: beside a wall, long side along it, not where a bed goes
        near = [W.distance(LineString(e)) for e in (([(x0, y0), (x1, y0)], [(x0, y1), (x1, y1)]) if r["ax"] == "x" else ([(x0, y0), (x0, y1)], [(x1, y0), (x1, y1)]))]
        r["wall_gap"] = min(near)
        if min(near) > REG_WALL_MAX + 1e-6: P.append(f"{nm_}: {min(near) * 12:.0f} in. from the nearest wall along its long side (8 in. max.: owner)")
        beds = [fx_shape(f) for f in mq.layout(fl)["fx"] if f[0] == "bed"]
        if r["kind"] == "floor" and any(b_.buffer(1.0).intersects(reg_box(r)) for b_ in beds): P.append(f"{nm_}: under or within 1 ft of the bed")
        if r["kind"] == "floor":
            sh = reg_box(r)
            if not rm.contains(sh): P.append(f"{nm_}: not in the floor of {r['room']}")
            if not inner.contains(sh): P.append(f"{nm_}: a floor register over the solid ground (no basement ceiling below it)")
            if min(sh.distance(s) for s in JS) < HANG - 1e-6: P.append(f"{nm_}: on a joist (joists assumed north-south, 16 in. o.c.: 1/2 in. clear needed)")
            if sh.buffer(.25).intersects(unary_union(_door_swings(fl))): P.append(f"{nm_}: in a door swing")
            if sh.buffer(.25).intersects(swings(fl)) and not sh.buffer(.25).intersects(unary_union(_door_swings(fl))): P.append(f"{nm_}: in a bifold's way")
            bad = [f for f in mq.layout(fl)["fx"] if f[0] != "panel" and fx_shape(f).intersects(sh.buffer(.08))]
            if bad: P.append(f"{nm_}: under or against a fixture ({bad[0][0]})")
            for pb in panel_boxes(fl):
                if pb.intersects(sh): P.append(f"{nm_}: in a panel's working space")
            if any(sv.intersects(sh) for sv in SERVICE): P.append(f"{nm_}: in a working space")
            if sh.intersection(wall_shape("B")).area > 1e-3: P.append(f"{nm_}: over a basement partition (its boot cannot come up)")
            if not r.get("path") or math.dist(r["path"][-1], p) > .05: P.append(f"{nm_}: its branch does not end under it")
        else:
            sh = reg_box(r)
            if not rm.contains(sh): P.append(f"{nm_}: not in the ceiling of {r['room']}")
            if joist_gap(sh) < HANG - 1e-6: P.append(f"{nm_}: on a ceiling joist (joists assumed north-south, 16 in. o.c.: 1/2 in. clear needed)")
            if p[1] < GABLE["y0"] or roof2(p[1]) - J2 < r["d"] / 12 + INS["supply"]: P.append(f"{nm_}: no attic over it for its boot")
            if Polygon(SOFFIT2).intersects(sh): P.append(f"{nm_}: in the soffit")
            if not r.get("path") or math.dist(r["path"][-1], p) > .05: P.append(f"{nm_}: its branch does not end over it")
            for f in out["fans"]:
                if f["fl"] == fl and math.dist(f["p"], p) < 2.0: P.append(f"{nm_}: within 2 ft of {f['tag']}")
    return P


def level(fl):
    """What is drawn on one level's plan."""
    D = layout(); sp = {"B": ("B",), "1": ("1",), "2": ("2",)}[fl]
    return dict(regs=[r for r in D["regs"] if r["fl"] == fl], stacks=[r for r in D["regs"] if r["fl"] == "1" and fl == "B"],
                branches=[r for r in D["regs"] if r["space"] in sp], rets=[r for r in D["rets"] if r["fl"] == fl],
                tgs=[t for t in D["tgs"] if t["fl"] == fl], jumps=[j for j in D["jumps"] if j["fl"] == fl], tstat=[t for t in D["tstat"] if t["fl"] == fl],
                fans=[f for f in D["fans"] if f["fl"] == fl], fan_ducts=[f for f in D["fans"] if f["space"] in sp or (fl == "1" and f["space"] == "1")],
                dry=[x for x in D["dry"] if x["space"] in sp or x["fl"] == fl], hood=[h for h in D["hood"] if h["fl"] == fl],
                vent=[v for v in D["vent"] if v["fl"] == fl], kits=D["kits"] if fl == "2" else [],
                ls=[x for x in D["ls"] if x["fl"] == fl], bd=D["bd"] if fl == "B" else [], problems=D["problems"])


if __name__ == "__main__":
    import time
    t = time.time(); D = layout(); print(f"layout {time.time() - t:.1f}s")
    for pr in D["problems"]: print("PROBLEM:", pr)
    for fg in D["flags"]: print("FLAG:", fg)
    E = els(); print("levels", {k: round(v, 2) for k, v in E.items()}, "cap EL", {k: round(v, 2) for k, v in CAP_EL.items()})
    for r in D["regs"]: print(f"  {r['tag']:6s} {r['fl']} {r['room'][:18]:18s} {r['kind']:7s} {r['cfm']:4.0f} {r['g']:6s} d{r['d']} len {r.get('len', 0):5.1f} path {[(round(a, 2), round(b_, 2)) for a, b_ in r.get('path', [])]}")
    for r in D["rets"]: print(f"  {r['name']:6s} {r['cfm']:4.0f} {r['size']} {r['fpm_grille']:.0f} fpm")
    print("  return fpm", {k: round(v) for k, v in D["ret_fpm"].items()}, "fpm", {k: round(v) for k, v in D["fpm"].items()})
    for j in D["jumps"]: print("  jump", j["room"], j["size"], round(j["fpm"]), "fpm")
    for x in D["fans"] + D["dry"]: print(f"  {x['tag']:6s} {x.get('side', '')} len {x.get('len', 0):.1f} eq {x.get('eq', '')} {[(round(a, 2), round(b_, 2)) for a, b_ in x['path']]}"
                                         f" EL {x['el']:.1f} lot {x['lot']:.2f} above {x['above']:.1f} open {x['open']:.2f} intake {x['intake']:.2f}")
    for h in D["hood"]: print("  ", h["tag"], h.get("cap"), [(w, round(d3, 1), round(dz, 1)) for w, d3, dz in h.get("checks", [])], h.get("lot"), h.get("above"))
    for v in D["kits"]: print(f"   {v['who']} {v['dia']} in. kit {v['term']} EL {v['el']:.2f} over roof {v['above']:.1f} eave {v['eave']:.1f} attic {v['attic']:.2f} lot {v['lot']:.2f} "
                              f"open {v['open']:.2f} nearest cap {v['cap']:.1f} nearest kit {v['near']:.2f} rise {v['rise']:.1f} eq {v['eq']:.1f} (max {v['max']}) {v['eq_parts']}")
    for x in D["ls"]: print(f"  LS-{x['unit']} {x['len_in']:.1f} ft inside, exit {x['exit']}")
    print("  lengths", {k: {a: round(b, 1) for a, b in v.items()} for k, v in lineset_lengths().items()})
