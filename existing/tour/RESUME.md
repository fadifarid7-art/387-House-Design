# Panorama tour: how to resume

22 Dec 2026 (owner: "for 390B this wall looks different than the render ... behind the TV there looks like two corners"): the Apt B living room's
corner between the switch wall and the bay is redrawn from the photo and the 3D scan (build390 LV[4]; A-102 keynote 23): the 10 in. switch wall, then
two steps out (jogs 15 x 8 in. and 15 x 19 in.) to the bay's angled wall, which now runs about 35 deg from (32.15, 11.16) to (34.6, 9.45) with a smaller
window (about 1'-11"); TV moved onto the switch wall beside the steps; 9 in. filler base between the switch wall and the range. Devices: entry switch
on the angled wall by the door, a receptacle under the window and one on the switch wall, data on the switch wall, nothing on the stepped faces; outside
light at door 200 on the hinge side, doorbell button round the corner; S-B2 moved 6 in. (y 12.885 -> 12.385), the kitchen supply onto the switch wall. tour.json: 124 nodes
(441: 46, 390: 78): the old living-room viewpoint 390_1_15 was 4 in. from the new step and is gone, so the 390_1 ids after it moved down by one
(old _16 -> _15 ... _22 -> _21): the entrance stair is now 390_1_18 (Apt C entrance) -> 390_1_17 (foot) -> _19 (flight 1) -> _20 (landing) -> _21
(flight 2) -> 390_2_18. Images under img/ named 390_1_15 to 390_1_22 are stale (they show the old ids' views): re-render 390_1_15 to 390_1_21 and
delete img/390_1_22*.jpg. Gates: PROBLEMS 0, FINDINGS 1 (WH-B).

21 Dec 2026 (stairs, render notes 35-41, 48-52): the 390 stair walls are rebuilt flush, one plane per wall from the floor each starts on up to the attic
(owner: "since we are gutting we can make this wall as flush as we need"), in build390 (plans) and so in the render data: the south wall at x 16.85 on the
middle and upper floors and the attic (the upper-flat plan's 6 in. furring and the attic's 2-1/2 in. offset go), the entrance stair's upper flight closed by a
full wall at x 19.52 up to the attic stair (no knee wall), the attic stair's upper flight against walls on both sides (its box widened to 16.85, the attic
landing to the outside wall at y 27.39; the code official needs no guard there: STAIRWAYS guard=False), the outside wall at the stair in line with the floors
below and above, the attic wall at the head of the lower flight furred to the bulkhead's end. The bulkhead over the attic stair's lower flight is one solid
drywalled box between the flight's walls with a SLOPED soffit 6'-9" over the nosings (ASSUMED, G-001 item 12; pano_stairs.bulkhead_soffit, World.bulk_z), no lid
ring or beam. One continuous handrail per stair on the inside of the turn, carried through the landing by a rail fitting (pano_stairs.rail_links; checked in
check_stairs). Skirts stop at the riser where no wall carries on; level skirt boards on the landings; no baseboard along a stair or over a floor opening
(export3d_390 base). The opening edges are drywall to the finished floor (no LVP strip: notes 38, 50). Landing window raised (sill 2'-2" over the landing, head
at the ceiling line: verify). Bracket arms re-drawn without 1/4 in. kinks (the dark spots). Gates: PROBLEMS 0, FINDINGS 1 (WH-B). Re-render the 390 stair views.

20 Dec 2026 (stairs): the 390 stairs, from Apt C's front door to the attic, are rebuilt in the render data as a gut rebuild on the EXISTING geometry
(the code official accepted the existing rise / run; owner). One definition per stair (export3d_390.STAIRWAYS, absolute heights) now drives everything:
`src/pano_stairs.py` lays out the parts once (LVP treads, risers and landings with a flush stair nose on every tread, landing and floor edge; painted skirt
boards / closed stringers; one continuous 1-3/4 in. round handrail per flight, 36 in. over the nosings, on black wall brackets 1-1/2 in. off the wall, returned
to the wall or into a newel; 36 in. guards with 1-1/4 in. balusters under 4 in. apart and newels on open sides; a sloped painted knee wall where the side wall
stops below the rail) and blender_scene draws them, the exporter writes them into data_390.json (`stair_parts`) for the web viewer, and tour_checks.check_stairs
checks them (STAIR: sum of risers = floor to floor, flights meet floors / landings, equal risers per flight, nose 3/4-1-1/4 in., rails 34-38 in. and continuous,
rail ends on a wall or newel, brackets on a wall and under the rail, balusters on treads and under 4 in. apart, every opening edge closed or guarded, nothing
floating, nothing in a wall; existing rise / run, widths and headroom as notes). The 34 viewpoints on a stair or in sight of one render in a STACKED scene
(tour.json `stack`: levels 1-3 built at their own heights; render_panos builds one per level, about 2 to 3 min a viewpoint at 1536 / 16 on 4 CPU cores), so the
well is continuous. Also: stair-well wall lights snapped to the wall face the stair sees (WL-4's upper copy was inside a wall); Apt B laundry pair 33 in. deep.
Five new viewpoints ON the stairs (tour_nodes.stair_route): 390_1_20 flight 1 mid, 390_1_21 landing, 390_1_22 flight 2 mid (entrance stair; since 22 Dec
390_1_19, _20, _21), 390_2_20 landing, 390_2_21 flight 2 mid (attic stair); the foot-to-top shortcut links are gone, so the tour climbs entrance 390_1_19
-> 390_1_18 -> _20 -> _21 -> _22 -> 390_2_18 (since 22 Dec: 390_1_18 -> 390_1_17 -> _19 -> _20 -> _21)
-> 390_2_19 -> 390_2_20 -> 390_2_21 -> 390_3_15 -> 390_3_04. tour.json: 126 nodes (was 121; no existing id changed). The web viewer walks the stairs tread by
tread (stepped surfaces, sub-steps, the eye eases up each riser and ducks under a low header), on and off a flight only at its ends. Gates: 390 PROBLEMS 0,
FINDINGS 1 (WH-B service space; the 4 existing-stair items are now STAIR NOTES, accepted), 441 unchanged. Re-render every 390 stair-hall node with --force.
Still to measure / settle on the drawings: see QC_PRE_RENDER.md (20 Dec, stairs).

20 Dec 2026 (later): owner decisions in the render data (details: QC_PRE_RENDER.md, 20 Dec entry). Curved shower curtain rod + white curtain on every tub
(no glass); furniture off the registers (441 L1 living sofa and 390 Apt B sofa 14 in. off the wall, 441 L1 Bedroom 1 desk on the east wall, 441 Bedroom 2 rug);
390 Apt B Bath 2 tub valve panel on the chase face in the mechanical closet; 390 dryers ventless (LG DLHC5502W, 32-1/4 in. deep), no dryer vents anywhere;
wall lights (E-set WL, e.g. 390 attic stair well WL-1..3) drawn. Trim was already TR-1 and 390 thermostats already rendered (old notes below were stale).
Gates: 441 PROBLEMS 0 / SERVICES 0 / FINDINGS 0; 390 PROBLEMS 0 / FINDINGS 5 (WH-B service space + 4 existing stairs). tour.json now 121 nodes
(was 124): the floated 441 L1 sofa leaves less open floor in that living room, so the greedy cover picks 3 fewer points there (7 Living / dining
instead of 10; the 4 ft cover rule still holds); 441_1 ids after 441_1_10 and 390_1 ids after 390_1_11 are renumbered. All images stale: render the full set.

20 Dec 2026: render data regenerated from the drawing model (approved 441 basement, all-electric, LVP everywhere, tub kits, no backsplash);
vanity globe lights replaced by the owner's LED mirrors (pano_furnish), point lights hidden from mirror reflections (blender_scene). All images stale: render the full set (RENDER_HANDOFF.md).

Render the remaining viewpoints (skips finished JPEGs, safe to rerun):

    cd existing/src && /home/user/venv_bpy/bin/python render_panos.py

One level: `--level 390_1`. One node again: `--only 441_1_02 --force`.
Order: 441_1, 390_0, 390_1, 441_0, 390_2, 390_3, 441_2 (124 nodes in tour.json, 22 Dec 2026).

Status when paused: 441 first floor done; remaining levels rendering or pending.
Next steps after rendering: independent QC pass against the data (checklist: cabinets and
appliances vs fixtures, door swings, floating items, arrows vs doorways, realism tells),
fix findings and re-render only affected nodes, test tour.html at phone width, then publish
tour.html + tour.json + img/ as a separate artifact.
Open question for the user: keep the under-counter washer/dryer in the kitchens (it is in the data) or replace with cabinets.

## Review notes: progress (code only; nothing re-rendered yet)
- Batch 1 (24e3735): rule checks in `src/tour_checks.py` (run by both exporters), door hinges, open bifolds.
- Batch 2: 441 basement approved layout; 441 floor furniture (no armchairs, round dining table, beds flush);
  390 furniture moves/removals per level, upper-flat Bath 1 stub wall removed, toilet beside the vanity.
  Exporters: PROBLEMS 0. Remaining FINDINGS are questions for the owner (registers vs furniture):
  441 first floor, two living-room wall registers behind the sofa; 441 Bedroom 1 floor register under the desk;
  390 middle flat, living-room wall register behind the sofa. Fix = move the register (M set, ask first) or the furniture.
- Owner calls made along the way (tell the owner): 390 lower Bedroom 1 dresser removed (blocked a register and the door);
  390 lower Bedroom 2 desk 41 in. wide on the north wall (the 2 ft move west would block Bath 2's door);
  390 middle Bedroom 1 bed foot is short of 30 in. only beside the closet corner (accepted);
  390 upper Bedroom 4 bed is full size; 390 middle Bedroom 2 plant removed; 390 attic Bedroom 2 bed against the knee wall,
  dresser on the south wall.
- Attic barn doors: Bath A and Bath B doors are barn doors (export3d_390 BARN/barn_door, blender_scene barn_door, viewer.html), panel on the
  bedroom face sliding west over bare wall (east side has a low register and a receptacle). Interpretation of "closet too small": the
  swing leaves ate the small baths; tell the owner. Bath B's open panel stops 1/2 in. past the wall corner (2.5 ft of wall). New BARN check.
- Kitchens (R3): exporters' kitchen_std() lists every base cabinet ('cabs'); pano_furnish draws them (explicit_base), uppers line up with
  the base boxes, an over-the-range microwave under an 18 in. cabinet replaces every hood (underside of that cabinet 66 in., 30 in. over the
  cooktop), 30 in. top-freezer fridges with tall fillers <= 3 in., laundry pairs under one continuous top (41 in. over full-size machines).
  Lazy Susans: 390 middle and upper flats. 441 first/second floor: NOT possible while the washer/dryer stay in the south run (east wall needs
  dishwasher + 30 in. sink base between the corners); NE corner is a blind corner base. QUESTION for the owner: keep the kitchen W/D (open
  question above) or drop them, which frees the south run for the dishwasher and lets a lazy Susan go in the NE corner.
  Trade-set impacts (task #60, ask first): hood ducts and hood circuits become OTR microwave circuits/recirculating or ducted vents; 390 middle
  sink 1 ft south, upper sink 8 in. north and range 10 in. east; 441 floors range 3 in. east, sink 30 in. base centred on the window.
- Batch 4a (5e31aa8): level buttons read Apt A / Apt B / Apt C with a floor subtitle (441: Apt A basement + first floor, Apt B second
  floor; 390: Apt A lower, Apt B middle, Apt C upper + attic).
- Batch 4b/4c: lights come from the electrical sets (export3d_441.lights from b441_ed.DEV, export3d_390.lights from b390_e level devices):
  R6, R4 and the bath fan / light combos (FL; their light in `cans`, their grille the FAN device with a glowing lens). Previews: kitchen
  cans along the counter fronts; baths a little dimmer than the old grid (mean 156 vs 180) but lit by the combo as drawn. LIGHT rule
  in tour_checks (walls, over ref/range/tall, over tub, in closets, every room lit).
  Trade impacts (ask before editing the sets):
  * 441 E set basement lighting is still the old basement: the tour drops the W/D-closet R4 (now over the tub), the two old bedroom
    lights now in the enlarged storage, and spreads storage's four lights over 12.73-22.77 x 14.78-24.0 (B_LIGHTS_DROP / B_LIGHTS_MOVE
    in export3d_441). Fold into #60.
  * 390 E set, upper flat stair 312: its R6 at drawn (21.5, 12.6) sits over the open well of the attic stair (no ceiling there). Left out
    of the tour; the E set should move it to the stair's wall or the attic stair hall ceiling.
  * No LED mirror light in the tour yet (E sets: LED mirror, 1600 lm); the tour shows a sconce over a framed mirror.
- Batch 4d: real-size equipment. One table, `src/equipment.py` (tag, schedule wording, W x D x H in., source, verify flag); the exporters
  attach it to every furnace, water heater, stacked W/D and panel (`eq` on the fixture) and add 441's DH-1 and FD-B to the basement;
  `src/pano_equipment.py` draws them: furnaces with doors / louvres / label, cased coil with condensate trap and float switch, supply or
  return plenum to the ceiling, return platform (441 F-2 with B-RET; 390 furnaces 12 in., height assumed), 2 in. PVC vents, gas drop with
  drip leg and shutoff, service switch; 441 F-1 downflow (coil below, return on top). Water heaters: 24 in. pan, 6 in. stand, 22 in. tank to
  5 ft, power-vent blower, 3 in. PVC exhaust and intake, copper hot / cold with shutoff, leak valve, 2 gal expansion tank, T&P with its
  discharge to 6 in. over the pan, gas with drip leg. 390 lower: one stacked 27 in. W/D. Panels: trim and door sized from the spaces.
  EQUIP rule in tour_checks (walls, overlaps, height, 30 x 30 in. service space sliding along the front, panel working space).
  Previews checked: 390_0_04, 441_1_07, 390_1_07, 441_0_02.
  Owner questions / trade notes from this batch:
  * Water heaters: the review note said 40 gal ~19 in.; M-001, P-001 and MB-001 all say 50 gal (22 in. tank, 24 in. pan): the tour follows
    the schedules. Confirm 50 gal.
  * 390 middle flat WH-B: its 30 x 30 in. service space clips the closet door jamb by about 0.26 sq ft (the 29 in. furnace beside it stands
    deeper than the pan). Check on site or shift the pan ~2 in.
  * Sizes not printed on the sets (furnace heights 34.5 in., coils 24 in., 390 return platforms 12 in., panel boxes, stacked W/D
    27 x 31 x 76.75 in.) are the usual catalogue sizes for the named classes, marked verify in equipment.py.
  * 441 basement (#60): DH-1 and FD-B drawn at the approved-layout spots (DH-1 [21.2,17.2,22.5,19.6], FD-B (22.2,16.4)); the M / P sets still
    show the old spots. SP-B carries a 30 A dryer circuit, but the approved basement has a ventless all-in-one W/D: check its rating.
  * 441 P-2 was a 2 ft box in the layout data; now drawn as the 40-space panel (16 in. trim) like P-1.
  * 390 middle-flat hall (390_1_07): one leaf of the closet's double door still stands across the view of the equipment.
- Still to do: stairs/start points/pockets (R4). Full re-render must use `--force`.

## User notes to apply later (not yet done)
- Doors: every door should be OPEN except the main entrance door, including closet bifolds/closet doors
  (currently the closet bifolds render closed). Re-render the affected views after changing door states.
- Range: above EVERY range/oven in both houses, replace the overhead range hood with an over-the-range microwave
  (30 in. wide, mounted under the upper cabinet, stainless, with its door and control panel). Re-render the affected
  kitchen views. The drawing sets (mechanical hood exhaust, electrical microwave circuit) may need to be reconciled; ask the user.
- Kitchen corners / cabinet sizes: standard widths, lazy Susan at inside corners where the run allows (needs the under-counter
  washer/dryer decision first; see the open question).
- Door swing wrong (user screenshot, 441 first floor, Hall node 441_1_07, looking at the doorway to the right of the minimap dot):
  the open leaf swings the wrong way. Identify the door in data_441.json (level 1 doors, axis/w/a0/a1/swing/hinge), decide the sensible
  swing (into the room it serves, hinged on the wall side, clear of fixtures, not across the hall), fix it in the data/exporter and re-render
  every view that shows it. Screenshot: scratchpad images/9.webp. Same view also shows a blank grey framed rectangle on the wall
  (looks like an empty picture frame/panel): give it real art or remove it.
- Bedroom 2, 441 first floor (and the same layout on the second floor): bed foot (x 21.69) to desk end (x 22.4) is only ~8 in., ~19 in. to the
  desk chair. Plan: keep the bed head on the west wall, slide the desk and chair east along the south wall (~1.3 ft) to give ~2 ft+ at the bed foot
  (check the east bifold closet clearance), re-render Bedroom 2 views. Check every bedroom in both houses for 30 in. min. walkway around beds and desks.
- CORRECTION to the Bedroom 2 note above (user): do NOT rotate the bed. Move the bed (same orientation, head still on the west wall) south
  so its long side is flush against the window wall (south wall, y ~29.6): bed y ~24.6-29.6. Move the nightstand to the north side of the
  bed at the head. Keep the desk and chair east of the bed foot, sliding them east if needed to keep walking room. Before moving it,
  check the mechanical sheets: supply registers must never be at a bed (task 40), so confirm no register is on that wall behind the bed;
  also check the window sill height vs the bed. Same on the second floor. Then re-render the Bedroom 2 views.
- Desk relocation (user, screenshot of 441 first floor Bedroom 1, node 441_1_03, scratchpad images/11.webp): remove the desk (and its chair) from
  Bedroom 2 and try to fit a desk in this Bedroom 1 corner by the south window, where the white armchair now sits next to the nightstand and
  the closet door on the east wall. Interpretation to confirm in the QC pass: "the desk" = the Bedroom 2 desk; "here" = Bedroom 1 window corner.
  Check: desk fits against the window wall with a 36 in. chair pull-out, the armchair is removed or moved (not left overlapping), the closet door
  swing (all doors open) stays clear, nothing blocks the nightstand, and no supply register is under the desk. Do the same on the second floor
  if the layout repeats. With the desk gone, the Bedroom 2 bed-against-window move has more room. Re-render Bedroom 1 and Bedroom 2 views.
- Dining table (user, after screenshot of 441 first floor Living / dining b): the rectangular table + 4 chairs pinch the path to the sofa (south
  end of the table y 11.2 is 0.5 ft off the sofa front line; near chair ~1.3 ft from the sofa end). Fix: replace with a 4 ft (48 in.) ROUND table,
  4 chairs at N/S/E/W, centred under the pendant (data furn: table box [14.3,5.6,17.3,11.2] -> round, centre ~[15.8, 8.4]; chairs x 13.2-14.15 and
  17.45-18.4 re-placed around the circle; pendant [15.8,8.4] stays centred). Leave sofa/TV/rug/coffee table/north window (x 3.9-6.0) alone. Re-render
  Living/dining a and b and any Kitchen view showing the table.
  REQUIRED CHECK (user): people must be able to walk from the living room to the kitchen. Facts from the data: the fridge is at x 19.85-22.75,
  y 5.42-8.0, so the east side of the table (~1 ft to the fridge) is NOT a route; the real route runs SOUTH of the table, between the south chair
  and the south wall (y ~14.45) and then into the kitchen floor (x >= ~19.3, y >= 8.3, south counter at x 23.08-28.61, y 12.46-14.46). With the table
  centre at y 8.4 the south chair ends y ~11.4 (3.0 ft to the wall; only ~2.0 ft when that chair is pulled out). Need >= 36 in. clear
  (42 in. preferred) with chairs pulled out. If short, shift the table (and pendant) north ~0.5-1 ft (north chair/wall has room, wall y 0.33) or
  drop the south chair. Verify with the nav grid: a 36 in. wide route from the living-room centre to the kitchen centre, chairs in pulled-out
  positions, doors/swings included, and also a route sofa-to-kitchen that does not squeeze between the table and the fridge.
- Basement living sofa FLIPPED (user, screenshot of 441 basement Living / kitchen b, node 441_0_01, scratchpad images/13.webp): "why is this couch
  flipped when the tv is on the other side of it and it is super close to the coffee table". Data (data_441.json level 0 furn): TV [0.34,21.5,1.2,25.0]
  face 'x-' (on the x-low wall, its front points INTO the wall; the first floor TV on y 0.34 uses face 'y+' into the room); sofa [5.0,20.5,8.0,26.4]
  face 'x+' (front points away from the TV, its back is toward the coffee table); coffee table [3.0,22.4,4.5,25.1] ends only 0.5 ft from the sofa back
  line x 5.0. Convention used by pano_furnish.orient: face = direction the front looks (first floor sofa face 'y-' toward its TV on the north wall).
  Fix: sofa face 'x-' (toward the TV) and move it east so its front edge is ~1.3-1.5 ft from the coffee table (box ~x 5.9-8.9, keep y 20.5-26.4 so
  it stays clear of the SP-B panel clearance x 4.35-6.85, y >= 26.6); rug [2.2,20.5,8.8,26.5] widen to ~9.4 so the sofa front legs sit on it; TV face
  'x+' (screen into the room, check the render); the round dinette chair at [4.85,18.6,5.8,19.6] is ~0.9 ft from the sofa's north end, check clearance.
  Also audit EVERY sofa, armchair, TV, bed and desk facing in both houses (face vs the TV/window/wall it should face) and the sofa-to-coffee-table gap
  (14-18 in. target). Re-render the basement Living / kitchen a and b views.
- Basement kitchen (user, screenshot of 441 basement Living / kitchen a, node 441_0_00, scratchpad images/14.webp): (a) remove the dinette table and
  its 2 chairs from the basement living/kitchen (data level 0 furn: round table [2.9,18.2,4.7,20.0], chairs [1.8,18.6,2.75,19.6] and [4.85,18.6,5.8,19.6]);
  this also frees the space north of the sofa; (b) the "weird small custom cabinet" next to the oven: the run is counter [0.6..9.6] with sink
  [4.0,6.2] and range [6.6,9.0] and the fridge at [9.6,12.3], leaving odd slivers (0.4 ft between sink and range, 0.6 ft = ~7 in. between range and
  fridge, 0.27 ft at the wall). Re-lay the run in standard widths: range 30 in. flush to the fridge side, 36 in. sink base, 36/24/18 in. base cabinets,
  fillers <= 3 in. only (never a small odd cabinet), nothing but a plain filler/end panel beside the oven; same rule on every kitchen in both houses;
  (c) replace the overhead hood with an over-the-range microwave (about 30 in. wide, bottom ~66 in. above the floor, cabinet above it kept to the
  run's height). Same change for the first/second floor kitchens and 390. This affects other sheets: hood duct/make-up air on the mechanical sheets and
  a dedicated microwave circuit on the electrical sheets; ask the user before touching those drawing sets. Re-render the basement Living / kitchen a and b views.
- Clashing lights / light counts (user, screenshot of 441 basement Storage, node 441_0_02, scratchpad images/15.webp): two recessed cans overlap
  on the Storage ceiling, and "the numbers don't seem to match the layouts". Cause found: the tour's cans are NOT the electrical set's lights. They come from
  export3d_441.lights(), an illustrative even grid per room rect (its own docstring says "the real layout is the electrical set's"). Storage rect
  [12.73,14.78,19.9,24.0] overlaps Bedroom [12.73,20.11,...], so both rooms put a can at y ~22.46/22.49: pairs [14.52,22.46]+[14.96,22.49] and
  [18.11,22.46]+[19.44,22.49] (level 0 cans, 26 total). Fix: replace the grid with the real device lights from src/b441_ed.py (light_room(): per room, point-by-point
  lighting calc; fixture kinds R6/R4 downlights, FL bath fan/light combo, EX entrance, mirror, service/closet lights, kitchen cans over the counters)
  for every level of 441, and the matching 390 data (b390_e.py); positions, counts and types must equal the E-sheet light plans and calc sheets (room by
  room count check), no overlapping cans, no light inside a room it does not serve, and no can over the fridge/range or in front of a beam. Render only
  what each room's sheet shows (bath combo = fan/light, no closet lights per the owner's rules). Then re-render every node (ceilings appear in all views);
  decide with the user whether to re-render all 52 or only rooms whose lights change. Also update the hood circuit (HD, RH-1/RH-2) when the hood becomes an
  OTR microwave (separate question, not yet approved).
- FREE WALKING in the new version (user, after the Storage-room navigation problem; screenshot images/16.webp): the new photoreal tour must let the user
  walk freely (keyboard/touch, like the old live walkthrough), not only hop between arrows. The path-traced panoramas are fixed viewpoints, so this
  needs a design decision when the user says go. Candidate approaches (not decided):
  A) Baked-lighting walk: bake the Cycles lighting (diffuse GI, soft shadows, AO, emissive cans/windows) into lightmaps per room surface in Blender, export
     glTF with the PBR materials and lightmaps, and walk it in the three.js viewer with collision on the existing nav grid. Free walking and near the
     panoramas' look (loses reflections/specular accuracy; furniture fine). Probably the best match for "walk freely and look real".
  B) Hybrid: keep the panorama tour for photo quality and add the live viewer as a "walk freely" mode from any node (same coordinates and yaw), plus
     the live viewer upgraded to use baked lighting (A).
  C) Denser panorama grid (every 8-10 ft) with smooth transitions: smaller hops but still not free walking.
  Whatever is chosen: every furnishing/layout fix in these notes (doors open, microwave, standard cabinets, bed/desk moves, round dining table, sofa facing,
  lights from the electrical set) must go into the shared source data so the live walkthrough and the tour both pick them up; fix the arrow/link graph
  (Storage links only to Living / kitchen a; arrows must sit in doorways, both ways) if the arrows stay.
- APPROVED BASEMENT LAYOUT FOR THE NEW RENDERS (user: "yes this is perfect"): ref/basement_proposed_furnished.png (drawn like sheet D-101, north down; the
  script that draws it is ref/basement_plan_sketch.py, every coordinate in feet in the building frame). Use these positions in the shared source data and
  the renders (not the older basement layout): 
  * Washer/dryer: ventless all-in-one, 24 in., under the counter at the wall end of the kitchen run; the old W/D closet goes away and the bath absorbs it.
  * Kitchen run (north wall, west end at the wall, from the fridge): fridge 30 in. top-freezer (NOT a French door) x 9.898-12.398, range 30 in. x 7.398-9.898
    with an over-the-range microwave (no hood), 3-drawer base 24 in. x 5.398-7.398 (the utensil drawer), sink base 36 in. x 2.398-5.398, W/D 24 in. x 0.4-2.398;
    counter depth 2 ft (y 14.793-16.78). Dinette table and chairs removed.
  * Living: TV stand x 0.34-1.2, y 21.5-25.0 (screen into the room); coffee table [3.0,22.4,4.5,25.1]; sofa [5.9,20.5,8.9,26.4] FACING THE TV (face x-), back at x 8.9; rug [2.2,20.5,9.4,26.5];
    plant [10.4,28.2,11.8,29.5]; SP-B panel clearance [4.35,26.6,6.85,29.617] kept clear.
  * Bath shifted east by 2.868 ft: interior x 23.1-30.607 (7'-6" x 5'-0"); vanity x 23.1-25.6, WC x 26.1-27.6, tub x 28.107-30.607 (east wall); the old W/D
    closet wall (x 28.07) removed. Bath door opening x 23.2-25.6 in the bath's south wall (y 19.778-20.112), hinge on the WEST end (x 23.2), door OPEN 90 deg into the bath so the
    leaf lies flat on the bath's west wall.
  * Storage is ONE RECTANGLE: interior x 12.732-22.767, y 14.793-23.998 (10'-0" x 9'-2", ~92 sf, was 66); east wall x 22.767-23.1 from y 14.793 to 24.332; south wall
    y 23.998-24.332 from x 12.732 to 23.1. Shelving [13.0,14.9,17.6,15.8], [17.9,14.9,22.3,15.8], [13.0,23.0,22.3,23.9]; crate [13.4,21.1,15.0,22.8];
    DH-1 dehumidifier moved with the east wall to ~[21.2,17.2,22.5,19.6], FD-B at ~(22.47,16.4).
  * Bedroom (an L) is ~126 sf (was 138): bed [25.61,22.95,30.61,29.62] head south, nightstand [23.9,28.1,25.4,29.55], dresser [14.0,28.2,18.2,29.55], rug [22.5,22.3,29.0,29.0]; keep 2.5 ft west of the bed.
  * Doors: storage and bedroom doors on the x 12.565 wall are drawn open; the main entrance (x 0.4-3.3, south wall) stays closed.
  DONE 19 Dec 2026 (task #60): b441_draft.basement() is this layout and every 441 set draws it; the tour reads it directly (see QC_PRE_RENDER.md).
  LATER (the user said it comes after the tour): the trade sheets must be adjusted for this layout: layout D-101 and the 441 plumbing (bath + W/D drains, FD-B, DH-1 and its
  duct, the first-floor F-1/WH-1 closet at x 20.2-23.2 now above Storage), electrical (W/D circuit in the kitchen, microwave circuit replacing the hood circuit, switch for the
  bath door on the west side, storage lights), mechanical (no dryer vent, bath exhaust path, hood duct removed) and construction (moved walls, structure). Ask before editing those sets.
- Second-floor findings (user, 4 screenshots, scratchpad images/19-22.webp; the first and second floors share one furniture/door template in data_441.json, so a fix
  in data/exporter covers both floors unless noted):
  * 441_2_02 Kitchen (img 19): replace the overhead hood over the range with an over-the-range microwave (same rule as every kitchen); resolve the INSIDE CORNER where the
    dishwasher/sink run meets the range run with a lazy Susan base (and a corner upper that matches), standard cabinet widths, no blank counter corner.
  * 441_2_05 Bedroom 2 (img 20): the bed must sit with its long side flush against the south (window) wall, same orientation (head still on the west wall), exactly as the
    earlier Bedroom 2 note; remove the desk and chair from this room (they go to Bedroom 1's corner); nightstand to the north side at the head; check the window sill height
    and that no register is behind the bed. The art panel on the west wall stays above the bed head.
  * 441_2_07 Hall (img 21): a doorway whose leaf looks hinged/swung wrong (the user: "fix the door way for this bedroom"). In the data this is Bedroom 1's hall door:
    'v' wall x 12.565, y 16.8-19.3, hinge 'hi' (y 19.3), swing -1 (into Bedroom 1's leg). The render shows the hinge knuckles on the OTHER jamb, so the exporter/renderer may
    read hinge 'lo'/'hi' mirrored on 'v' walls. Audit hinge side and swing for EVERY door (both floors, both houses, and the basement) against that rule, fix the data or the
    renderer, and open every interior door (the entrance stays closed). Same door as the first-floor Hall finding (441_1_07).
  * 441_2_03 Bedroom 1 (img 22): remove the white armchair [9.2,26.5,11.4,28.7] and put a desk and chair there (under the south window, desk ~4 ft wide on the south
    wall at about x 8.1-11.7, chair north of it with 36 in. pull-out; the window is at x 8.1-11.1). The closet (the Wardrobe, bifold on the x 12.565 wall, y 21.0-28.0)
    is drawn closed: open it (all doors open) and ADJUST it so the desk fits: the closet is too long for the corner, so shorten the opening (about y 21.0-26.0) or
    narrow the doors, keeping bifold leaves clear of the desk chair; the user expects the same change on the first floor (same template). Re-render Bedroom 1 on both floors.
- 390 Forest, LOWER FLAT findings (user, 5 screenshots images/23-27.webp; the user moves on to the Middle flat next):
  * 390_0_00 Living room (img 23): remove the white armchair [16.0,27.4,18.2,29.6] by the dining table and plant ("does not belong").
  * Kitchen "half missing" (img 24, taken from node 390_0_00): STALE RENDER. 390_0_00.jpg was rendered 03:06 UTC, before commit 6b4b392 (04:14 UTC, "build ranges,
    dishwashers and under-counter machines that stand outside a counter box"), so the range, dishwasher and microwave place are missing in that view; the Kitchen node
    390_0_01 (04:19) does show range, dishwasher, sink, hood, fridge. The data is right (ref [16.4,10.23,19.15,12.73], range [19.15..21.65], dw [21.65..23.65], sink
    [23.65..26.65]). Nodes rendered before that commit and therefore STALE: 390_0_00 and 441_1_00..441_1_07 (03:39-04:09 UTC): re-render them all after the fixes, and make
    the QC compare each image's render time to the last generator change. Kitchen asks: microwave above the oven (no hood), standard fridge, oven + dishwasher visible.
    The round dinette [21.0,14.6,23.4,17.0] with 4 chairs is only ~1.2 ft from the counter fronts (counter y 12.31, chair y 13.5): re-place or remove it so there is >= 3 ft.
  * 390_0_02 Bedroom 1 (img 25): the desk [2.95,18.97,6.45,20.97] with its chair [3.9,21.2,5.2,22.4] clashes: it butts against the bath 1 wall and the bath door (door x 6.5-9.0
    on the y 18.8 wall) and the chair leaves only ~1.5 ft to the bed (bed [0.95,23.9,7.62,28.9]). Move or remove it so it clears the bath door, its swing and the bed (>= 30 in.),
    or drop the desk from this room if it will not fit (user wants no clashing furniture).
  * 390_0_04 Laundry / mech (img 26): equipment drawn at the wrong sizes. The washer/dryer are two slabs ~14 in. wide with their round doors facing sideways; the furnace
    is a tall panel with a black window; "I need proper sizes for the mechanical equipment ... if it needs to be a top-down (stacked) unit for the washer dryer that's fine".
    Use real equipment: ONE stacked front-load washer/dryer, 27 in. W x 31-32 in. D x about 76 in. H (fits the data's 2.4 x 2.58 ft box), doors facing the room, vent duct
    to the wall; furnace 17.5 in. W x 29 in. D (data [5.1,10.38,6.56,12.8]) with a cased cooling coil on top and the 14 x 8 supply trunk, gas/condensate/vent pipes;
    water heater (data [7.05,11.16,8.65,12.76], about 19 in. round) as a real 40-gal tank about 55 in. high with flue, T&P valve and pan; the panel and clearance as drawn.
    Every size must match the equipment schedules on the M and P sheets; check the same for 390's other flats and for 441's closets.
  * 390_0_03 Bedroom 2 (img 27): the desk [16.0,0.75,20.0,2.75] with its chair [17.2,2.9,18.8,4.1] does not fit: the chair sits ~0.6 ft from the bed's foot (bed [19.4,3.1,26.07,8.1],
    head on the east wall, where the room's only window is: east wall y 2.2-4.5, sill 4.6 ft). User question: can the bed be rotated and put against the window to free room for a
    desk? Options for the redraw: (A) keep the bed, slide the desk about 1.5 ft west (x ~14.0-18.0), remove the corner plant [13.6,0.8,14.5,1.7]; (B) rotate the bed so its long side lies along
    the east (window) wall (x 21.07-26.07, y ~0.75-7.4) which frees ~1.7 ft more; trade-off: that side of the bed is against the wall. Decide with the user, then re-render.
- DECISION for 390_0_03 Bedroom 2 (user: "I just need enough to put a desk, whichever is better"): use option A. Keep the bed as is (head on the east wall, both sides open); desk 4 x 2 ft slid west to
  [14.0,0.75,18.0,2.75] on the north wall, chair [15.0,2.9,16.6,4.1] facing it, corner plant [13.6,0.8,14.5,1.7] removed. Check: chair pulled out about 3 ft (to y ~5.75) stays >= 2 ft from the bed foot (x 19.4), clear of the west
  door leaf (hinge y 6.9, leaf along y 6.9) and the dresser [16.5,8.39,19.5,9.89]. Rotating the bed (option B) is not needed.
- 390 Forest, MIDDLE FLAT findings (user, images/28-29.webp): Living room b: remove the single armchair in the middle of the room (data level 1 furn 'chair' arm [8.2,1.3,10.4,3.5]).
  Kitchen (Living room a view): remove the round table [15.2,4.0,17.4,6.2] and its 3 chairs [15.75,6.4..], [15.75,2.8..], [14.1,4.55..]; no custom / odd cabinets (standard widths only, fillers <= 3 in.);
  OTR microwave over the range, standard fridge, lazy Susan at inside corners. The user thinks the kitchen is drawn too SMALL compared with the real one: the model kitchen is x 13.64-20.72, y -0.06-11.14
  (about 7.1 x 11.2 ft); verify against the photos and the scan. The user's Google Drive photo folders (two links) could NOT be opened from this session (they redirect to a Google sign-in); need the
  folders shared as "anyone with the link" (viewer), or the photos uploaded to the chat, or the Drive connector. Photos are inspection photos: keep them in the scratchpad, never commit them.
- 390 MIDDLE FLAT PHOTO CHECK (user sent 12 inspection photos, scratchpad images/30-41; keep out of the repo): the existing kitchen has the same layout as the model: L run on the stair-hall (east) wall
  with fridge, dishwasher, base, sink; return run on the north wall with the window over the corner counter and the range west of the window; wide open pass-through (header/soffit and a pier beside the
  TV) from the living room; W/D side by side (top-load) in the recess beside the kitchen under a sloped (stair) ceiling, matching the Laundry rect. The photos are ultra-wide, so rooms read larger than
  they are; scale cannot be confirmed from them. Kitchen size stays as surveyed (x 13.64-20.72, y -0.06-11.14) until the user gives a tape measurement (sink-wall length and room depth) or a straight-on photo.
  The tour kitchen reads small mainly because of the round table + 3 chairs, 3 ft fridge and the odd 11 in. counter between range and corner counter (x 17.7-18.64): remove table/chairs, standard run.
- 390 MIDDLE FLAT VIDEO CHECK (user's Drive video IMG_0015.mov, 2 min; kept in the scratchpad only, never committed): orientation and layout match the model (checked against tour node 390_1_02: fridge at the south
  end of the west-side run, dishwasher, base, sink, corner, window over the corner counter, range west of the window on the north wall). Using the 24 in. dishwasher as a ruler, the real run (fridge to corner) is
  roughly 8-10 ft vs 11.2 ft in the model, so the model kitchen is NOT undersized (rough, +/- 15%). The tour kitchen reads small because of the pendant + round table + chairs, the double-door fridge right at the camera and the hood.
  Real appliances seen: ~30 in. white top-freezer fridge, 24 in. dishwasher, 30 in. electric range, microwave on the counter. Real W/D (top-load) sit side by side at the end of a short hall. No kitchen size change planned.
- 390 MIDDLE FLAT, "kitchen shrunk, no oven/cabinet like the video" (user screenshot of 390_1_00 Living room a, images/42.webp): checked. The data has the range [15.2,17.7]x[-0.06,2.1] + corner counters on the north wall; from the Living room a
  camera (10.07,6.19) the range is hidden behind the pier/TV wall (x 13.6-14.75, y 0-2.7) and the round table + 3 chairs; the video from the same spot does not show the range either. Run length checks out
  (video ~10.7 ft incl. fridge vs model 11.2 ft). What makes it feel small: table/chairs/pendant in the aisle, 3 ft double-door fridge standing proud of the cabinet line, hood, narrow ~4-5 ft aisle.
  Possible follow-ups once the user says go: show the range/corner from Living room a (move the pier edge / camera, or add a kitchen node nearer the opening), remove table/chairs, standard fridge flush with cabinets.
- 390 MIDDLE FLAT Kitchen node 390_1_02 (user screenshot images/43.webp): beside the range there is a blank grey slab, no door/drawer/pull ("not even half a cabinet, not modeled"). Cause: the data 'counter' box
  [17.7,-0.06,18.64,2.02] is only 0.94 ft (11 in.) wide between the range [15.2..17.7] and the long-run corner box [18.64,-0.06..20.72,2.1]; the generator turns it into a front-less filler, and it also butts the corner
  box's west face so the corner box is unreachable (blind corner never resolved). Real kitchen (video): corner base + drawer bank + door cabinet between the sink and the range. Fix on go: standard run for the 11.2 ft wall
  (e.g. 36 in. lazy-Susan corner, 36 in. sink base, 24 in. dishwasher, 30 in. fridge, 12-15 in. drawer/pull-out base next to the range), range 30 in., fillers <= 3 in., every base with doors/drawers and pulls; check sum to 11.2 ft.
- USER: "take note of the fix" (middle flat kitchen cabinet fix above) = APPROVED to apply on go: standard run with lazy-Susan corner, no front-less fillers, every base with doors/drawers + pulls, widths summing to the wall,
  applied to the same kitchen pattern in every kitchen of both houses (390 lower flat and 441 floors 1-2 included). Not implemented yet; waiting for the user's go.
- USER RULE (screenshot 390_1_07 Hall, images/44.webp, the middle-flat mechanical closet): "make sure you have REAL SIZES for ALL mechanical equipment on BOTH houses". Today the water heater is a plain white cylinder
  (data wh [6.33,14.97,7.93,16.57] = 19 in. round) with two bare copper stubs and no flue/T&P/pan, and the furnace is a plain grey box [6.29,17.062,8.71,18.245]; the closet door leaf fills the view. Requirement: every piece of
  mechanical/plumbing/electrical equipment in the tour is drawn at the real manufacturer size AND matches the M, P and E equipment schedules (same model, same dimensions, same clearances), in 390 (all 4 flats + attic +
  basement/mech) and 441 (all floors + basement): water heaters (tank dia/height per gallon, flue, draft hood or direct vent, T&P valve + discharge pipe, expansion tank, drain pan, shut-offs, gas line + sediment trap),
  furnaces/air handlers (width x depth x height, cased coil, supply/return trunks, filter rack, condensate trap, vent/combustion air pipes), condensers/heat pumps and line sets, ERV/exhaust fans, dehumidifier DH-1, electrical
  panels (with 36 in. working clearance), meters, W/D (stacked 27 in. W or side by side), range 30 in., fridge, dishwasher 24 in., OTR microwave. Missing items on the schedules but drawn in the tour (or the reverse) are findings.
  Build a single table (equipment id, schedule model, W x D x H, tour piece) and generate the tour pieces from it; QC compares screenshot sizes to the table. Not implemented yet; waiting for the user's go.
- 390 MIDDLE FLAT Bedroom 2 node 390_1_04 (user screenshot images/45.webp): the plant [0.65,21.55,1.7,22.6] (data level 1 furn 'plant', h 3.8) stands in the Bath 2 doorway (door 'h' y 21.05, x 0.9-3.4, hinge lo,
  swing -1 into the bath): it blocks about 0.8 ft of the 2.5 ft opening. DECISION (user: "remove or find a better spot"): move it out of the entry zone to the west wall beside the window,
  about [0.65,25.6,1.7,26.65] (window y 23.09-25.17, dresser [0.54,29.45,3.54,30.95], so >= 3 ft from the doorway and the dresser); if that clutters the window keep it removed. Also audit EVERY plant/furniture piece
  in both houses for a >= 3 ft clear zone in front of each doorway and door swing (new check in the QC list).
- 390 UPPER FLAT (user screenshot images/46.webp, node 390_2_06 Hall looking at the stair): two notes.
  (1) START POINT + STAIRS: clicking "Upper flat" must start at the MIDDLE flat's entrance (the stair entry, data level 1 entrance [7.8,-1.6] / Stair hall node 390_1_09) and the visitor must be able to WALK UP the stairs
      to the upper flat (continuous, no jump): today it starts inside the flat at 390_2_00 Living room a (data order 390_0, 390_1, 390_2, 390_3). Same idea for the other flats: each flat's tab starts at its own entrance and the
      stairs connect them. Needs the free-walking version (walkable stair collision/steps) or at minimum stair arrows with intermediate nodes (landing + each flight) that animate the climb.
  (2) STAIRS ARE WRONG: the render shows a flight of treads on the right with a gap/no consistent run, a lone tread at the head of the down flight with a black seam, a handrail whose bracket and end post float in the air,
      cracked floor-board seams beside the stair, and the walls/stringers do not match the flights. Data does not line up between levels: middle flat flights [24.7,6.5,27.39,11.1] rise 3.83 and [21.63,11.48,24.7,14.15] rise 3.03
      (z0 3.83, landing [24.7,11.1,27.39,14.15] z 3.83) vs upper flat "Down to the entrance" [19.7,11.0,22.5,14.3] rise 2.76 (different position and rise; 3.83+3.03+2.76 = 9.62 ft floor-to-floor) and "Up to the attic"
      [21.0,7.25,24.0,10.0] rise 3.58, then [18.8,10.4,24.0,13.65] rise 5.97 (3.58+5.97 = 9.55 ft). Rebuild every stair from ONE staircase definition per stairwell (same footprint on every floor): uniform riser <= 7.75 in.
      (about 16 risers of ~7.2 in. for 9.6 ft), tread >= 10 in., clear width >= 36 in., landings >= stair width, headroom >= 6 ft 8 in., one continuous handrail (30-38 in.) anchored to walls with real brackets, guards at
      open edges, stringers/skirt boards, no floating parts; floor-to-floor must equal the sum of risers; add stairs to the QC (all 4 levels + 441 basement stair).
- 390 UPPER FLAT Bedroom 4 node 390_2_04 (user screenshot images/47.webp): REMOVE the dresser [19.0,5.4,22.0,6.9] (level 2 furn 'dresser', face y-): it sits on the south wall only ~0.6 ft from the foot of the bed
  [20.43,-0.2,27.1,4.8] (head on the east wall), so there is no way to walk around the bed. Also check the plant [23.2,5.8,24.2,6.8] beside it (same strip, ~1 ft from the bed foot; remove or move it) and keep >= 30 in.
  (36 in. preferred) clear along the foot and the free side of the bed; the room is x 13.75-27.1, y -0.2-6.9, so the bed fills the east end: if a dresser is wanted, put it on the west wall (x ~14-16) or use the closet.
- 390 UPPER FLAT Kitchen node 390_2_02 (user screenshot images/48.webp): "the counter top is messed up and the way the washer is facing is wrong". Data: under-counter pair 'uw' W [18.4,21.1,20.7,23.8] and D [20.7,21.1,23.0,23.8],
  back y- (against the kitchen's north wall, y 21.06), so the fronts should face south into the kitchen; kitchen rect x 13.75-27.1, y 21.06-30.95. In the render the round washer door and its dark control strip face
  sideways/into the corner (the machine reads as turned the wrong way), the strip sits under the counter edge like a top-load control panel, and the slab over the pair is a separate thick top with a visible step/seam against the
  neighbouring kitchen counters (not one continuous top at the same height/thickness, no cabinet/toe-kick support, odd overhang). Fix on go: orient both machines so the doors face the room (check the generator's 'back'/'face'
  mapping for 'uw' on a 'y-' back), draw real front-loaders (27 in. W x ~30-32 in. D x 34-36 in. H) with the controls on the front-top, make the counter over them part of the continuous kitchen top (same height and
  thickness, flush, supported by the adjacent cabinets), or move them to a proper laundry closet; match the M/P/E schedules (real-size equipment rule). Check every 'uw' pair in both houses (441 floors 1-2 too).
- 390 UPPER FLAT (user, 2 screenshots images/49-50.webp):
  (a) Kitchen 390_2_02: REMOVE the round table [19.4,25.1,21.6,27.3] and its 2 chairs [18.3,25.7,19.3,26.7], [21.7,25.7,22.7,26.7]; its pendant [20.5,26.2] goes too (nothing under it; check the electrical set
      for what light the kitchen should have instead). Same as the lower and middle flats: no tables/chairs in the kitchens.
  (b) Bath 1 node 390_2_05: the toilet should sit NEXT TO the vanity on the same wall. Today the vanity [20.3,18.85,22.3,20.6] (back y+, south wall) and the toilet [22.5,15.0,24.0,17.3] (back y-, north wall, face y+)
      are on opposite walls, so the mirror above the vanity shows the toilet's reflection, and a wall/partition stands in the middle of the view. Room x 17.8-27.1, y 15.0-20.6; tub [24.6,15.6,27.1,20.6] on the east wall;
      door 'v' x 17.45, y 15.0-17.67 (hinge lo, swing into the bath). User instruction: MOVE THE WALL and SHIFT the vanity and mirror over so the toilet sits next to the vanity. Plan to check on go: vanity (24 in.) at about
      x 19.9-21.9 on the south wall with the mirror centred over it, toilet on the same south wall at about x 22.4-23.9 (centreline >= 15 in. from the vanity and from the tub at x 24.6, >= 24 in. clear in front), identify the
      partition in the screenshot and move it only as far as needed (user asked to move the wall), keep the door swing and a 30 in. clear path, then update the electrical (GFCI, vanity light, fan) and plumbing sheets later
      (user: trades come after the tour). Check the same arrangement in the other bathrooms of both houses (toilet beside the vanity, never across from the mirror).
- 390 ATTIC Bedroom 1 node 390_3_00 (user screenshot images/51.webp): REMOVE the single armchair [18.0,20.8,20.2,23.0] (data level 3 furn 'chair', arm true, face y+) near the NE corner, beside the dresser.
  Consistent with the earlier armchair removals (441 Bedroom 1, 390 lower and middle Living rooms). Rule: no single-person armchairs anywhere in the tour; audit every 'chair' with arm:true in both houses.
- 390 ATTIC (user screenshot images/52.webp, a bedroom node looking at an open bath doorway, desk at the window, plant beside the bath door): TWO notes.
  (a) BARN DOORS for the attic bathrooms: Bath A (door 'h' y 19.715, x 8.8-11.3, into Bedroom 1) and Bath B (door 'h' y 8.785, x 8.8-11.3, into Bedroom 2) get sliding barn doors (user: "those doors make the closet too small";
      the user probably means the swing leaves eat the space of the closets/furniture beside them: CONFIRM which closet when we start, candidates: Closet [5.3,25.95,7.52,30.75] with door 'v' x 7.685 y 27.32-29.65 and
      Closet [4.9,-0.15,7.0,4.0] with door 'v' x 7.165 y 0.8-3.3, and the dresser [14.33,17.6,15.83,20.1] / [10.1,-0.1,13.1,1.4] beside the bath doors). Barn door rules: slide along the BEDROOM-side wall, needs >= 2.5 ft + of clear wall beside
      the 2.5 ft opening plus track and hanger (no furniture/plant/outlet/switch behind it), privacy latch so it can be locked (user asked earlier), floor guide, door open in the tour like every door; the bath-side swing area
      is freed; check the new plan against the electrical (switch beside the door) and plumbing sheets later.
  (b) PLANT [8.3,20.5,9.3,21.5] (level 3 furn 'plant') sits right in front of the Bath A doorway (opening x 8.8-11.3 at y 19.7): remove it or relocate it (e.g. the Bedroom 1 window corner or beside the desk), keep >= 3 ft clear
      in front of every doorway. The other attic plant [17.6,6.6,18.6,7.6] (Bedroom 2) is not at a door; leave it unless it blocks the bed side (check 30 in.).
- 390 ATTIC Bedroom 2 node 390_3_01 (user screenshot images/53.webp): the plant [17.6,6.6,18.6,7.6] (level 3 furn 'plant') stands in the walkway between the door leaf and the bed foot/nightstand [19.35,5.5,20.85,7.0]:
  REMOVE or RELOCATE it (overrides my earlier "leave it" note); keep >= 30 in. clear along the bed side and the door.
- USER RULE: fill ODD POCKETS (alcoves, niches, wall returns, dead corners, knee-wall ends, ends of halls) in every room of both houses with something that looks good so rooms do not look empty, without breaking any
  clearance rule: ideas by pocket size/type: a slim bookcase or shelf unit, a console table with a lamp and art, a bench or storage ottoman, a floor lamp + basket, a tall plant ONLY where it is not near a doorway,
  a framed art group or wall mirror on the wall, a small desk/drop-zone with hooks and a shoe tray at entries, a rug runner in halls. NOT single-person armchairs. Procedure: list every room's free floor pockets
  (from the nav grid / room polygons minus furniture and 3 ft door zones), propose one piece per pocket sized to fit (>= 30 in. walkway left), draw them, then QC checks for empty corners and clutter.
- USER QUESTION (attic ceilings): "are the attic ceilings modeled properly, with all their angles captured from the scans?" ANSWER GIVEN: walls/floor outline were drawn from the Polycam 3D scan (read above 5 ft, checked against the owner's
  video), but the CEILING is a rule-based model, not a scan surface: export3d_390.py ceil_at(): flat 7'-9" in the middle, one 11-in-12 slope on each long side (east from y 8.0; west from y 19.0 / 18.67, the plan's 6'-8" lines),
  three flat dormer bays (bedroom 1 bay, bedroom 2 bay, stair-hall wing) = 34 ceiling patches, heights 4.61-7.75 ft; no height data is stored in data/390_polycam_plan.json (2D plan only). Anything the scan shows beyond those
  rules (collar ties, soffits, dormer cheeks, ridge/hip details, the low heights at the old knee walls) is NOT captured. To verify: re-slice the original scan mesh (needs the Polycam export or the owner's video frames)
  at several heights per room, compare to ceil_at(), and refine the model per room. Open until the user shares the scan or says go.
- USER DECISION (attic ceilings): model the attic ceilings ACTUALLY FROM THE SCANS (not the rule-based flat + 11:12 slopes + dormers), because the tour is the best way to judge how the attic rooms will feel.
  APPROVED for the go list. Plan: get the original Polycam 3D scan (export .obj/.glb/.ply; the repo only has the 2D plan data/390_polycam_plan.json and slice images) or, failing that, the owner's attic video frames;
  slice the mesh at several heights/sections per room, extract the real ceiling surface (slope planes, knee-wall heights, collar ties/beams, dormer cheeks, soffits, chimney/chase), build ceiling + roof-side wall pieces from it
  (replace ceil_at()/attic_quads() in export3d_390.py, keep the 3D viewer and Blender scene in sync), verify the new ceiling heights against 5+ spot measurements per room, then re-render all 390_3 nodes (Bedroom 1, Bedroom 2,
  Bath A, Bath B, Stair hall) and re-check the barn-door, closet and furniture clearances under the real slopes (headroom >= 5 ft usable floor rules, bed/desk/dresser heights vs knee walls, recessed cans only where ceiling is flat).
  BLOCKED on: the scan file from the user (ask when we start). Same treatment should be considered for the other flats' ceilings (390 middle/upper, 441) if the scan shows beams/soffits.
- USER NAMING DECISION (units): 441 Baird: Basement stays as it is ("441 basement is fine"), FIRST FLOOR = "Apt A", SECOND FLOOR = "Apt B". 390 Forest: LOWER flat = "Apt A", MIDDLE flat = "Apt B", UPPER flat = "Apt C"
  (the attic is part of the upper flat, so "Apt C, attic"). Apply to (1) the Blender/tour model: tour.json building/level labels, the flat tabs ("Lower flat"/"Middle flat"/"Upper flat"/"Attic" -> "Apt A"/"Apt B"/"Apt C"/"Apt C attic",
  keep the old name as a subtitle if helpful), node chips/info sheet/minimap titles, the 3D viewer labels; and (2) the layout drawings and every trade sheet (titles, plan labels, schedules, keynotes, panel/meter notes).
  Current state: 441 sheets ALREADY say "Basement (Apt A)", "first-floor flat (Apt A)", "second-floor flat (Apt B)" (b441_cx/b441_m/b441_e: Apt A = basement + first floor on two disconnects MB-A1/MB-A2, alarms
  interconnected); the tour says "Basement" only. QUESTION for the user: is the basement its OWN unit (then it is "Basement" and Apt A is the first floor only, which changes the 441 electrical notes: service, alarm interconnection) or does it stay
  with Apt A as drawn today? Default until answered: keep the drawings as they are and the tour label "Basement". 390 sheets use "Lower/Middle/Upper flat" and panels A/B/C (already matching Apt A/B/C): add "(Apt A)" etc. to the
  titles A-101..A-104, E-101.., M-101.., P-101.., the section/riser labels (b390_g.py title lists, b390_e.py "LOWER FLAT/MIDDLE FLAT/UPPER FLAT" bands, b390_eq/b390_m/b390_p) and rebuild the sets. Trade-sheet edits: ask first (user said
  trades come after the tour); the tour labels go with the go list.
- USER ANSWER (basement naming): "just name it Apt A and Apt A basement": 441 first floor = "Apt A", 441 basement = "Apt A basement" (stays with Apt A as the drawings already have it: two service disconnects MB-A1/MB-A2,
  alarms interconnected), 441 second floor = "Apt B". NO change to the 441 electrical/alarm notes. Tour labels: "Apt A basement" (was "Basement"). Drawings: "Basement (Apt A)" -> "Apt A basement" where it is a label. 390: Apt A lower, Apt B middle, Apt C upper (+ attic).
  Final label set: 441 Baird: "Apt A basement", "Apt A", "Apt B"; 390 Forest: "Apt A", "Apt B", "Apt C", "Apt C attic".
- REALISM, USER DECISIONS (6 Dec 2026): user wants maximum realism, render time is not a concern; furniture/cabinets/appliances are to be BUILT BY US in one consistent style (free model libraries are thin and mismatched),
  with scanned CC0 textures on everything; only plants (and maybe lamps) may come from Poly Haven. Agreed build order (tiers): 1 surfaces/finishing, 2 simple furniture, 3 bathrooms, 4 kitchens, 5 doors/windows/trim carpentry,
  6 beds/sofas/dressers, 7 mechanical/stairs/attic ceilings, 8 assembly/re-render/QC. User said "build tier 1 first": ONLY tier 1 is released; the review notes above are still on hold until "go".
- TIER 1 STATUS (built, pushed; tour NOT re-rendered or republished):
  * Scanned materials (pano_mats.py): oak floor = Poly Haven oak_veneer_01 on the existing per-plank geometry (each plank its own slice; hsv 1.08 / 0.95, tuned so the floor band of 441_1_02 matches the published honey tone within 3%: the first try at 1.12 / 0.84 came out 7% darker and browner); counters and vanity tops = ambientCG Marble019
    (white, fine grey veining, one continuous slab); walls and ceilings = the old procedural paint (Poly Haven white_plaster_02 roughness + bump was tried and dropped: invisible on new drywall, see Timing). Textures are NOT committed:
    run `python3 fetch_assets.py` (2K JPGs into tour/assets/tex/, gitignored); without them pano_mats falls back to the old procedural materials. Network hosts needed are on the environment allowlist
    (api.polyhaven.com, dl.polyhaven.org, ambientcg.com, acg-download.struffelproductions.com). long_white_tiles / grey tiles / marble_01 were rejected (aged, chipped, or with tile joints).
  * Wall hardware (export_devices.py -> walk3d/devices_441.json, devices_390.json; pano_devices.py builds them): positions, gangs and kinds come from b441_ed/b441_mr and b390_e/b390_mr. Heights FROM THE SHEETS: 441 switches
    48 in. to the top; 390 switches 48 in. to the centre, receptacles 16 in., counter receptacles 44 in. Heights ASSUMED (not on the sheets): 441 receptacles 16 in. and GFCIs 44 in. (same as 390), thermostat 60 in.,
    door chime 6.9 ft, supply registers top 6 in. below the ceiling, low returns bottom 7.5 in. Kinds built: receptacles, GFCIs, switches (gangs as drawn), thermostats (441 only), smoke detectors, data plates, door chime,
    bath fan grilles, supply registers, floor/ceiling registers, return grilles. Where a device file exists the old generic door-side switch+outlet and smoke alarms are off.
    Clearance test in build_devices (against B.log): a plate that would sit inside furniture, a cabinet, an appliance or a mirror is left out ("hidden", printed); a plate touching a door casing slides along the wall
    0.1 to 0.6 ft; smoke detectors step off ceiling cans; the bath fan grille frames the can where there is one; floor registers under a rug or furniture are hidden. The tour's casings are wider than the schedule's, which
    is why some switches had to slide (see Trim). Skipped at build time (printed): registers on the 441 second-floor soffit and basement plenum (the tour does not model those), 441 kitchen R at (29.4, 9.15), a few 390
    plates on window/exterior spots. 390 thermostats are not in its E set (its "T" is a data/TV outlet): take them from b390_m (T1 main-floor hall, T2 attic stair hall) in a later pass. export_devices.py needs the system
    python (matplotlib), not the bpy venv; rerun it whenever the E or M sets change. 390 frame conversion (u = y, v = 31 - x) verified by a test render of 390_3_00 (attic Bedroom 1: outlet, high wall supplies, smoke detector
    all land on the right walls); the other 390 levels are checked by the clash script only, not by eye.
  * Trim (superseded: TR-1 is built since c1f01cf; 20 Dec 2026 owner confirmed it): NOT changed. Finding for the user: the 441 finish schedule TR-1 says 3-1/4 in. base and 2-1/4 in. casing, no crown; the tour draws a 6 in. stepped base and a 3-1/2 in. craftsman casing with a built-up head.
    Ask which is wanted (match the schedule, or change the schedule to the tour's look); crown is not in the set, so none was added.
  * Render settings: tested 32 samples / noise 0.03 against the default 10 / 0.06 on 441_1_02: no visible gain at 4096 px (resolution is the limit, not noise), 21 min against 9 min. Keep the defaults; if more sharpness is
    wanted, raise the panorama resolution instead (6144 px is about 2.3x the time and file size). Dust and edge wear deliberately left out (fresh gut renovation).
  * Timing (441_1_04, defaults): 523 s with the scanned plaster layer, 399 s without it, and no visible difference on the walls, so the plaster layer is OFF by default (TOUR_PLASTER=1 turns it back on). Measured in the final
    configuration: 342 to 399 s on three 441 first-floor nodes (was 4 to 5 min before tier 1), so about 6 to 6.5 min per node and an estimated 5.5 to 6 hours for all 52 (no 390 node timed with plaster off yet). Run it detached (nohup setsid ... &), one level at a time, and wait on the output files; an earlier note
    here that a detached render stalls between turns was wrong (process time matched the wall clock).
  * Tier 1 list against what was built: oak floor DONE; marble counters/vanity tops DONE; wall hardware DONE (390 thermostats missing); plaster TRIED AND DROPPED (walls/ceilings unchanged); bath floor tile and
    backsplash NOT DONE (still procedural: the scanned tile sets tried were aged or chipped; redo with tier 3/4); fabric NOT DONE (goes with the furniture tiers 2 and 6); trim NOT CHANGED (user decision pending; note 7
    plates on 441 L1 slid off their drawn spots because the tour's casings are wider than TR-1, so if the schedule wins they go back); render settings TESTED, defaults kept; dust/edge wear left out on purpose.
    The 441 kitchen receptacle at (29.4, 9.15) has no wall in the tour model: check it with task #60, not now.
  * Test renders (scratchpad t1/a..f; not committed): 441_1_02 Kitchen, 441_1_04 Bath 1, 441_1_07 Hall, 390_3_00 attic Bedroom 1. ALL 52 published nodes are now stale against the generators (materials + devices); do the full re-render once,
    after the review notes are applied, not before.
