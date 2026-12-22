# BIM export: 441 Baird St and 390 Forest Ave

Layouts for rebuilding the two projects in BIMCraft, or opening them in Revit, ArchiCAD or FreeCAD.
The files are written by `existing/src/export_bim.py` from the same models the PDF sheets and the 3D tour are drawn from.
Nothing here is hand-edited.

**Status: preliminary.** The walls come from phone and 3D scans, good to about 2–6 in. Verify on site before anything is built to these numbers.

## Files

| File | What it is |
|---|---|
| `441/441-Baird.ifc` | IFC4 model of 441, about 0.6 MB. Three storeys, the proposed layout after the gut. |
| `441/441-Baird_demolition.ifc` | IFC4: only what comes out (existing walls to remove, the old chimney). Same storeys and coordinates. |
| `441/dxf/441_B.dxf`, `441_1.dxf`, `441_2.dxf` | One plan per level (basement, first floor, second floor), in feet, 60–90 kB each. |
| `390/390-Forest.ifc` | IFC4 model of 390, about 1.0 MB. Four storeys: lower, middle and upper flat, and the attic. |
| `390/390-Forest_demolition.ifc` | IFC4: only what comes out. |
| `390/dxf/390_lower.dxf`, `390_middle.dxf`, `390_upper.dxf`, `390_attic.dxf` | One plan per level, in feet. |
| `<house>/summary.json` | Element counts per storey, level elevations and the run's notes (written on every run). |

## Units and coordinates

- **Units are feet everywhere.**
  - IFC: the length unit is an `IfcConversionBasedUnit` named FOOT (0.3048 m); area is square feet, volume cubic feet, angles radians. BIMCraft's importer reads this unit (it follows the conversion factor down to metres).
  - DXF: `$INSUNITS` = 2 (feet), decimal, 1 drawing unit = 1 ft. If a program asks for the DXF's scale, answer feet.
- **Plan frame.** The IFC and the DXF use the same coordinates as the PDF floor plans, so the DXF lines up under the IFC and both line up with the sheets.

| | x | y | origin | true north |
|---|---|---|---|---|
| **441** (D, DM, E, M sheets) | **west** | **south** | x = 0 at the east wall's outer face; y = 0 at the north wall's outer face | down the sheet, about 8° toward +x (the IFC's `TrueNorth` = (0.139, −0.990)) |
| **390** (A, E, M sheets; build390's building frame) | **north** | **west** | the scan's origin (the walls lie between about x −0.5 and 35, y 0 and 28) | +x (`TrueNorth` = (1, 0)) |

- Both frames are proper rotations (not mirrored), so a plan drawn with y up looks like the PDF sheet.
- **The 3D tour's frame:**
  - 441: the tour (`walk3d/data_441.json`) uses exactly the plan frame.
  - 390: the tour (`walk3d/data_390.json`) is turned 90°: tour u = y and v = 31 − x. Going back, x = 31 − v and y = u. The exporter converts every tour coordinate back to the plan frame.
- **Elevations.** z = 0 is the first floor at 441 and the lower flat's floor at 390. Each `IfcBuildingStorey` is placed at its elevation. Heights inside a storey are measured from its floor.

## Levels (feet)

| House | Storey | Floor elevation | Wall height | Source |
|---|---|---|---|---|
| 441 | Basement (Apt A) | −8.50 | 7.58 | 7'-7" to the joists (scan); the first floor's framing assumed about 11 in. |
| 441 | First floor (Apt A) | 0.00 | 8.00 | 8'-0" ceilings ASSUMED |
| 441 | Second floor (Apt B) | 9.00 | 8.00 | 9'-0" floor to floor ASSUMED; the scans give no floor-to-floor |
| 390 | Lower flat (Apt A) | 0.00 | 7.50 | The highest room ceiling on the plan (101, clg 7'-6") |
| 390 | Middle flat (Apt B) | 9.35 | 8.83 | Floor to floor MEASURED; walls to the highest ceiling (204, 8'-10") |
| 390 | Upper flat (Apt C) | 19.15 | 8.25 | Floor to floor MEASURED |
| 390 | Attic (Apt C) | 28.51 | up to 7.91 | Floor to floor MEASURED; walls to the flat ceiling, knee walls lower |

- **390's measured floor-to-floor:**
  - lower → middle: 9.35 ft
  - middle → upper: 9.80 ft
  - upper → attic: 9.36 ft
- The tour's own table, `export3d_390.FLOOR_TO_FLOOR`, still says 8.76 and 9.55 for the upper two. It took the ceiling of the floor below, which is wrong. The exporter uses `ELEV_390` in `export_bim.py` and switches to the tour's values only once they agree with the measured ones. It prints a note on every run until then.
- **Room ceiling heights:**
  - 390: the "clg" labels on A-101 to A-104, on each `IfcSpace` and each ceiling (`IfcCovering`). A closet with no label takes its level's height.
  - 441: every room takes its level's height. Apt B's 7'-2" soffit along the hall is a ceiling of its own.

## What is in the IFC

Each storey holds the following. A custom property set is named in brackets.

- **Walls** (`IfcWall`). Each is one straight wall, with an Axis line and an extruded body. Door and window gaps are filled, and each opening is cut by an `IfcOpeningElement`.
  - **Status, written three ways:**
    - `Renovation.Status` = Existing / New / Demolish
    - IFC4 `Pset_WallCommon.Status` = EXISTING / NEW / DEMOLISH
    - BIMCraft's own phases: `BIMCraft_Phasing` "Phase Created" = Existing or New Construction, "Phase Demolished" = New Construction. BIMCraft reads these back as its phases, so a phase filter shows existing, new and demolished walls.
  - **Existing** = old framing that stays (grey on the sheets). **New** = new walls, including the pipe chases (red).
  - **Demolish** = the walls dashed on the plans, and the old chimneys. These are in the separate `*_demolition.ifc`, so the main model has no overlapping walls. Load or link that file into the same project to see what comes out.
  - `Pset_WallCommon.IsExternal` marks the walls on the outside.
- **Doors** (`IfcDoor` filling an opening in its wall).
  - Width, height (6'-8"), Tag (390: the door numbers of the A sheets).
  - OperationType: `SINGLE_SWING_LEFT/RIGHT`, `FOLDING_*` for bifolds, `SLIDING_*` for the attic's barn doors. Each door is placed with its local +y toward the side its leaf swings to. LEFT means the hinge is on the left looking along +y, as IFC defines it.
  - BIMCraft's importer (per its source) takes the hand from the operation type but not which side of the wall the door swings to. After import, check each swing against the DXF's arcs or `Project_Door`, and flip it where needed.
  - `Project_Door`: the hinge point and the direction the leaf swings toward, in plan coordinates. The entrance doors are Existing; every other door is New.
- **Windows** (`IfcWindow` in an opening). Width from the scans. **Sill and head heights are ASSUMED** (2'-7" and 6'-6"; a few noted ones differ): measure them.
- **Floors** (`IfcSlab` FLOOR, the shell's outline, with the stair openings at 390) and **ceilings** (`IfcCovering` CEILING, one per room at its height).
  - 390's attic ceiling is one tessellated covering: flat about 7'-10", 12-in-12 slopes down to the knee walls, the dormers. It was fitted to the 3D scan (`attic_scan.py`).
  - The attic walls are flat-topped at their tallest point, so a wall under a slope pokes through it. Trim or attach them to the ceiling or roof in BIMCraft.
  - No roof is modelled: the outside of the roof was not measured.
- **Rooms** (`IfcSpace`). Name = number (441: assigned here, B01…, 101…, 201…; 390: the A sheets' 101…404), LongName = room name, height = ceiling height, plus `Project_Room` with the area.
- **Stairs**, 390 only: two `IfcStair`, each of `IfcStairFlight`s (risers, treads, riser height), an `IfcSlab` LANDING and an `IfcRailing` handrail with an axis.
  - Stair to the upper flat: 7 + 9 risers.
  - Stair to the attic: 5 + 8 risers.
  - They were re-levelled to the measured floor-to-floor, so the riser heights changed. The attic stair's risers are now about 8.4–8.8 in. and its landing about 3'-6" (the sheet says 3'-7"). **Verify the riser counts on site.**
  - 441 has no inside stair; its outside stair is not modelled.
- **Beams and posts.**
  - 441: B-1 and B-3 (first floor's ceiling), B-2 (second floor's). Each is flush in the joists, at 9-1/4 in. deep, with its posts. B-3 is flagged "only if the wall is bearing". Sizes are preliminary: the engineer sizes them.
  - 390: the A-103 beam over the upper flat's hall, with its two posts.
- **Fixtures and equipment**, with their names, tags and the schedules' sizes (`Project_Equipment`):
  - Tubs, toilets, vanities and sinks: `IfcSanitaryTerminal`.
  - Kitchen base cabinets with their tops, and wall cabinets: `IfcFurniture`, ObjectType BASE / WALL CABINET.
  - Refrigerators, ranges, dishwashers, washers, dryers: `IfcElectricAppliance`.
  - Air handlers (AH-1, AH-2, AH-A/B/C) and the 441 dehumidifier DH-1: `IfcUnitaryEquipment`.
  - Water heaters: `IfcBoiler` WATER.
  - Panels (P-1, P-2, SP-B, P-A/B/C): `IfcElectricDistributionBoard`.
  - Floor drains: `IfcWasteTerminal`.
- **Devices.** Each is a small box at its mounting height. `Project_Device` holds the kind, room, circuit (441 e.g. `P1-22`; 390 e.g. `A-24`), panel and mounting height.
  - **Lights:** `IfcLightFixture`, with the kind (R6, R6H, R6W, R4, FL = bath fan / light, WL = stair wall light, M = mirror light, EX = entrance light) and its lumens and watts.
  - **Receptacles and data:** `IfcOutlet`, POWEROUTLET / DATAOUTLET.
  - **Switches:** `IfcSwitchingDevice`.
  - **Smoke / CO alarms:** `IfcSensor` SMOKESENSOR.
  - **Chimes:** `IfcAlarm`.
  - **Junction boxes:** `IfcJunctionBox`.
  - **Thermostats:** `IfcUnitaryControlElement`.
  - **Supply registers and return grilles:** `IfcAirTerminal`, with the tag, CFM and grille size.
  - Ducts, pipes and wires are not modelled.
- **Furniture (for scale only).** `IfcFurniture` named "… (for scale only)", `Project_Furniture.ForScaleOnly` = true, in the group **"Furniture (for scale only)"** and the presentation layer FURNITURE. Hide or delete it. The 390 attic's built-in shelves are the one piece that is real (New).
- **Presentation layers** match the DXF layers (WALL-EXIST, WALL-NEW, DOOR, WINDOW, FIXTURE, CABINET, EQUIP, FURNITURE, DEVICE-ELEC, DEVICE-HVAC, STAIR, BEAM, SLAB, CEILING, ROOM), so whole categories can be switched off.

### Counts per storey (a snapshot from 22 Dec 2026: every run rewrites `summary.json`, which has the current list)

In the walls column, Existing / New are in the main IFC and Demolish is in `*_demolition.ifc`.

| Storey | Walls Ex / New / Demo | Doors | Windows | Rooms | Fixtures + equipment, cabinets | Lights | Electrical devices | Registers / grilles | Furniture (scale) |
|---|---|---|---|---|---|---|---|---|---|
| 441 Basement | 9 / 5 / 4 | 4 | 0 | 4 | 10 + 3 | 20 | 28 | 6 | 12 |
| 441 First floor | 21 / 10 / 18 | 8 | 6 | 10 | 15 + 13 | 34 | 52 | 8 | 18 |
| 441 Second floor | 23 / 11 / 12 | 8 | 5 | 10 | 15 + 10 | 34 | 54 | 7 | 18 |
| 390 Lower flat | 36 / 19 / 4 | 8 | 3 | 10 | 15 + 2 | 35 | 45 | 8 | 18 |
| 390 Middle flat | 47 / 12 / 6 | 10 | 7 | 14 | 16 + 4 | 48 | 53 | 8 | 18 |
| 390 Upper flat | 29 / 8 / 6 | 7 | 6 | 11 | 12 + 3 | 40 | 48 | 7 | 19 |
| 390 Attic | 43 / 17 / 0 | 6 | 5 | 8 | 7 + 0 | 25 | 28 | 3 | 10 |

Each house also has one old chimney per level in its demolition file.

## What is in the DXF

The DXFs are clean plans to trace over or underlay, in the PDF plans' frame and in feet.

| Layer | Content |
|---|---|
| WALL-EXIST (grey) | Existing walls that stay, as outlines, cut open at doors and windows |
| WALL-NEW (red) | New walls and pipe chases |
| WALL-DEMO (dashed) | Walls to remove, the old chimney |
| DOOR | Leaf and swing arc, bifold zigzag, barn-door panel; the 390 door numbers |
| WINDOW | The opening and a glass line |
| FIXTURE | Tubs, toilets, vanities and sinks, floor drains |
| CABINET | Base runs; wall cabinets in hidden line |
| EQUIP | Appliances, AH, WH, DH, panels with their 30 x 36 in. working space dashed |
| FURNITURE | For scale only |
| ROOM-TEXT | Room name; number and size; "clg" height |
| DEVICE-ELEC | Lights (circle; kind other than R6 labelled), receptacles, switches (S, S2, S3), SD, T, data, chime |
| DEVICE-HVAC | Registers and grilles with tag and CFM |
| STAIR | Flights (treads, UP/DN arrow), landings |
| BEAM | Beams overhead (dashed double line) and posts |
| NOTE | One line under the plan: house, level, frame, floor elevation |

## Bringing it into BIMCraft

1. **Open the IFC** with BIMCraft's IFC open / import command: `441/441-Baird.ifc` or `390/390-Forest.ifc`.
   - Expected, per BIMCraft's importer source (not yet run on these files):
     - storeys become levels;
     - `IfcWall` become walls;
     - doors and windows become openings in those walls;
     - `IfcSpace` become rooms (number + name);
     - slabs become floors and coverings become ceilings;
     - the 390 stair flights and landings become stairs, and the handrails become railings;
     - beams and columns come in as beams and columns;
     - everything else (fixtures, appliances, devices, furniture) comes in as generic components with its IFC class;
     - the phases come in as Existing and New Construction.
   - The devices sit at their storey's origin with their geometry in place. It is not known whether BIMCraft shares one family among identical boxes or makes one each.
   - From the CLI: `bimcraft-cli info 390/390-Forest.ifc`, and `bimcraft-cli convert 390/390-Forest.ifc 390-Forest.bimc` to make a BIMCraft project.
2. **To see the demolition,** import `*_demolition.ifc` into the same project (same coordinates, same storey elevations).
3. **Or redraw.** Insert the level's DXF as an underlay on its level (units: feet), and trace walls, doors and windows with BIMCraft's own tools. This takes longer, but every wall then joins the way BIMCraft wants.
4. **Not yet tested in BIMCraft itself.**
   - The release download and a source build of `bimcraft-cli` were not allowed in the session that made these files, so the import was never run.
   - Instead the files were checked against BIMCraft's importer source (`crates/core/src/import.rs`, version 1.0.0-pre.1 from its repository, Dec 2026). An older release (e.g. 0.12) may not read the FOOT unit or the `BIMCraft_Phasing` set the same way. It reads the FOOT unit through its conversion factor, reads walls as an axis plus the body's span across it (hence one straight `IfcWall` per wall here), and takes doors and windows from `IfcRelFillsElement` / `IfcRelVoidsElement`, rooms from `IfcSpace` Name / LongName, and phases from the `BIMCraft_Phasing` set.
   - The files were also opened with IfcOpenShell: schema-valid, every product builds, every opening cuts its wall by width x thickness x height.
   - **If the feet unit gives trouble, tell the exporter** (change the unit to metres: one place, `IFC.__init__`).

## Measured, assumed, open

- **Measured** (scan, about ±2 in. at 441, ±2–6 in. at 390): wall positions and thicknesses, window widths, room sizes, 390's floor-to-floor and the attic's slopes.
- **From the approved layouts and the trade sets:** new walls, doors and swings, fixtures, cabinets, equipment sizes (their schedules), devices and circuits, registers and CFM, beams and posts.
- **Assumed:**
  - 441's floor-to-floor (9'-0") and basement depth, and 441's 8'-0" ceilings.
  - Every window's sill and head.
  - Floor thickness 10 in. (framed) and 4 in. (441 basement slab).
  - Door heights 6'-8".
  - Device mounting heights where the sets give none: receptacles 16 in., switches 48 in., thermostats 60 in.
  - Wall-cabinet heights 54–84 in.
- **Open, verify on site:**
  - 390's stair riser counts against the measured floor-to-floor.
  - The attic stair bulkhead.
  - The 390 stair-well wall-light heights (from the E set, before the floor-to-floor correction).
  - The walls the scans missed (390 "fix" walls, named "not in the phone scan: verify").
  - 441 B-3 (only if bearing).
  - Beam and post sizes (engineer).
  - Every window's height.
- **Where the tour and the D sheets differ, the model follows the tour** (the owner's later reviews). At 441 that is bedroom 1's door hinged on its north jamb, the wardrobe's 5 ft bifold, and the kitchen cabinet split.
- **A few walls are not one simple rectangle.**
  - 390 middle flat, the stepped corner at the bay (A-102 keynote 23): one wall with a diagonal face. BIMCraft would read it as a wall about 2'-3" thick. Redraw it, or split it, in BIMCraft.
  - The 3D-scanned stair walls are about 1 ft thick. They come in as they are.

## Re-running

```
cd existing/src
python3 export3d_441.py ; python3 export3d_390.py      # when the layouts changed (the tour data the walls are cut from)
python3 export_devices.py                              # optional: the tour's device file (the BIM export reads the E / M sets directly)
python3 -I export_bim.py                               # both houses; or: python3 -I export_bim.py 390
```

The run warns when a tour file is older than its layout source, and prints the counts.
