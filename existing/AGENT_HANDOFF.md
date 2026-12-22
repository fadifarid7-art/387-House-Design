# Handoff: building 441 Baird St and 390 Forest Ave in BIMCraft

This is a brief for an assistant on the owner's computer that helps model the two houses in BIMCraft. Read it first, then `existing/bim/README.md`
(the IFC and DXF export) and `existing/README.md` (the drawing sets).

## The two buildings (county parcel 31-13-0029-0083, Morgantown WV)
- **441 Baird St**: a 1911 duplex, full gut. Apt A = first floor + basement ("Apt A basement"), panels P-1 and SP-B. Apt B = second floor,
  panel P-2. There is no inside stair between the apartments.
- **390 Forest Ave**: three flats, full gut. Apt A = lower flat, Apt B = middle flat, Apt C = upper flat + attic. 8 bedrooms, 7 baths.
- Both were measured with Polycam phone scans dated 5 Oct 2026 plus the owner's site videos and photos. The owner has the original scans and
  videos; they are not in this project (see "Scans" below).

## What's in the project (all under `existing/`)
| Folder / file | What it is |
|---|---|
| `drawings/441-Baird_*_Draft.pdf` | 441 sets: Layout (D-101..103), Demolition, Structure, Insulation, Finishes, Mechanical (MB), Plumbing (PB), Electrical (EB) |
| `drawings/390-Forest_Builder-Set.pdf` | 390 builder set, 43 sheets: G-001, A-101..104, A-601, E, M, P (also as stand-alone Electrical_Rev3, Mechanical_Rev3, Plumbing_Rev1) |
| `drawings/png/` | every sheet as a PNG |
| `bim/` | IFC model per house + DXF floor plan per level for BIMCraft (see `bim/README.md`) |
| `review/Review-Package.zip` | the package for an architect |
| `estimate/Material_List_441_390.xlsx` | material list by house and trade with store prices; `Lowes_Quote_Lists.xlsx` (no house names in it) |
| `walk3d/` | 3D model data (`data_441.json`, `data_390.json`, `devices_*.json`) and the walk-through viewer |
| `tour/` | panorama tour (`tour.html`, `tour.json`), render notes and QC logs |
| `data/` | scan-derived plan data (`*_polycam_plan.json`, `390_registration.json`), scan slices and before images |
| `src/` | the Python that builds every sheet, the 3D data and the renders (`b441_*.py`, `b390_*.py`, `build390.py`, `export3d_*.py`) |
| `RENDER_HANDOFF.md`, `SETUP_MAC.md` | how to render the photo tour on a Mac |

Rebuild commands (from `existing/src`, Python 3.13 with matplotlib, shapely, numpy, openpyxl, ezdxf, pymupdf, pyproj, laspy):
`python3 export3d_441.py`, `python3 export3d_390.py`, `python3 export_devices.py`, `python3 b441_e.py` (and the other `b441_*.py`),
`python3 b390_e.py`, `python3 b390_m.py`, `python3 b390_p.py`, `python3 make_build390.py`. Every sheet builder prints a text-clash count; keep it at 0.

## Owner decisions in force (do not change without asking the owner)
- All-electric. Single-speed heat pumps with air handlers in all five units. Electric water heaters. All dryers ventless
  (441 Samsung DV25B6800HW; 390 LG DLHC5502W with KSTK4 stacking kit). 441 basement: Hamilton Beach HBWD270 all-in-one under the kitchen counter.
- One LVP floor everywhere (NuCore Cedar Point), no tile, no transition strips, no backsplash tile. 390 stairs: the same LVP with a flush stair nose.
- Sterling STORE+ direct-to-stud tub wall kits; Moen 82603 shower kit; curved shower rods with curtains; black-frame lit LED mirrors.
- Lighting: recessed only, no closet lights, no lamps, no pendants, no under-cabinet lights. 441 kitchens: four high-output cans
  (2,200 lm, selectable-lumen, 3'-6" square centred at (26.4, 9.95)). A wet-rated light over every tub. Every room meets its target
  (living/bedrooms/halls 15 fc avg, 10 min; kitchens 30 avg on the counters, 20 min; baths 20 avg).
- Window film (Gila). Wire bought on reels. Furniture kept off registers. Trim per the schedule.
- 390 stairs: walls flush through all floors, one continuous handrail per stair, skirt boards (no baseboard), spindles kept on the entrance
  stair's foot; the attic stair's upper flight is walled both sides with the rail on the wall and **no guard (code official)**.
  The entrance stair's upper flight: full wall on the inner side (owner).
- 390 Apt C bath 1: 48 in. double vanity (owner) — **sink spacing to be confirmed by the code official** (bowls 24 in. apart, 12 in. to the side wall).
- 390 attic bath B: the dormer pocket over the tub alcove is closed in; the ceiling follows the roof slope.
- 441 Apt A bedroom 1: supply register low on the window wall, under the desk (owner: the desk is only for modeling).
- 441 Apt A/B kitchens: the counter over the washer/dryer is 2 in. deeper so the fronts are flush (recessed 30 A dryer box).
- Code official (owner): 441 basement bedroom needs no escape window; 390 lower-flat windows OK; 390 WH-B clearance OK; 390 stairs keep their rise/run.

## Measured values to use
- 390 floor to floor: lower→middle **9.35 ft**, middle→upper **9.80 ft**, upper→attic **9.36 ft** (the stair to the upper flat has 16 risers of
  about 7.35 in.). The 3D data still uses 8.76 / 9.55 for the upper two (they were read from the ceiling below) until that fix lands.
- 390 ceilings (from the plan labels, which match the scan within about 1 in.): Apt B living 8'-8", bedroom 2 8'-10", stair hall 8'-9", bedroom 1
  7'-9", kitchen and passage 7'-4", bath 1 7'-4", hall 7'-0", bath 2 8'-0"; Apt C living 8'-2", bedroom 3 8'-1", bath 8'-3", kitchen and
  bedroom 4 7'-2", hall 7'-5". Many of today's low ceilings are suspended tile; the duct routes rely on rebuilding them at these heights.
- 390 joists: likely 2x10 full-size running across the house (plan y) to the centre bearing wall at plan y ≈ 13.5 — **not verified**: open one
  ceiling per floor before ordering ducts.
- Scan accuracy: within a room about 2 in.; across a whole floor up to about 6 in.

## Open items to verify on site (also on G-001 and the sheets' "verify" notes)
- 390 stair clear width 27–28 in. (31-1/2 in. for new work: code official), attic bulkhead height (assumed), headroom under the attic landing,
  the 6 in. mismatch between the plans at the furred wall.
- 390 Apt B living room: the stepped corner between the switch wall and the bay (jogs about 15 x 8 and 15 x 19 in., ±3 in.) — likely a post or an
  old chase; the bay's angled wall angle (35° drawn, the scan's outside face reads nearer 43°).
- 390 A-103 kitchen/living beam and posts: sizes assumed until the engineer designs them (drawn dropped 10 in.).
- 441 beams B-1..B-3 (9-1/4 in. LVL, flush): engineer to confirm. 441 dryer load counted at 5,500 VA until the nameplate is read.
- 441 Apt B bath 2 fan/light over the tub must be listed for tub use on GFCI. Bath 2 access panel reach: plumber to verify.
- 390 attic tub valves in 2x4 walls: plumber to confirm.
- 441 basement: the all-in-one W/D stands about 1-1/4 in. proud of the counter (owner deciding whether to deepen that counter too).

## Scans and videos
The raw Polycam scans are not in this repository (about 430 MB; keep them out of git). They are in the owner's Google Drive as one zip,
**Polycam_Revit_2025_Source_Package.zip** (the owner has the link; it needs their Google sign-in). It holds both houses:
- scan of **5 Oct 2026, 9:52 AM: three apartments = 390 Forest Ave**
- scan of **5 Oct 2026, 10:23 AM: two apartments and basement = 441 Baird St**

with the original 3D models and textures, point-cloud exports, numeric floor-plan data, DXF tracing references, a START_HERE.txt and a Word
modeling guide in 01_Instructions (written for Revit 2025; the same files serve BIMCraft). Download it, unzip it into `existing/scans/`
(add `existing/scans/` to `.gitignore`), and read START_HERE.txt. The site videos (390 Apt A, B, C walk-throughs) are separate: copy them into
`existing/scans/video/` if the owner has them. `src/scan_survey.py` explains how scan points were used
(points in each level's plan frame, feet; height above that level's floor).

## House rules for this project
- No owner names or personal details on sheets or pages. The Lowe's lists never name the houses.
- Notes on a sheet must match the drawing; no overlapping text; full gut.
- Buy at Home Depot / Lowe's / Menards by default; online only when clearly cheaper; never Amazon for big items.
- Keep photos, scans, videos and GIS imagery out of git.
