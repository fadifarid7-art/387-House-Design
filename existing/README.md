# Existing houses: scan clean-up (390 Forest Ave and 441 Baird St)

**Current drawings (rev 19 Dec 2026):** 441 Baird St: the eight `drawings/441-Baird_*_Draft.pdf` / `Layout-Draft` sets; 390 Forest Ave: `drawings/390-Forest_Builder-Set.pdf` (plus the same sheets as stand-alone `Electrical_Rev3`, `Mechanical_Rev3`, `Plumbing_Rev1`) and `Lot-Lines`. Older revisions, proposals, samples and studies are in `drawings/superseded/`. For an architect: `review/Review-Package.zip` (`python3 review/make_review_package.py`).

Before / after sheets for the two existing buildings on county parcel 31-13-0029-0083, made from
Polycam phone scans dated 5 Oct 2026. Nothing new is designed here yet.

- `drawings/superseded/390-Forest_441-Baird_Scan-Fixes.pdf`: 11 sheets. EX-001 is the fix log; red tags (F) are
  fixes made, amber tags (U) are items that still need a look on site.
- `drawings/superseded/390-Forest_8-Bed-7-Bath_Proposed.pdf`: 6 sheets (PR-001, PR-101 to PR-105). Each level of 390 Forest as
  checked against the 3D scan (walls, stairs, chimney, doors, windows) beside the proposed layout: 8 bedrooms and 7 baths (issue 3: tubs in every bath, king beds, closets, mechanical rooms drawn): the lower and
  middle flats gain a second bath; the upper flat gains a fourth bedroom and a private bath for each attic bedroom. Layout only; structure and
  plumbing design come later.
- `drawings/390-Forest_Builder-Set.pdf`: 21 sheets at 1/4 in. = 1 ft for a full gut of 390 Forest (8 bedrooms, 7 baths): cover and
  scope (G-001), floor plans (A-101 to A-104), schedules (A-601), electrical (E), HVAC (M), plumbing and gas (P). Built by
  `src/make_build390.py` from the plan model in `src/build390.py` and the trade modules `src/b390_*.py`. It supersedes the
  earlier before/after and proposed sets.
- `drawings/superseded/390-Forest_A-101_Lower-flat_Rev8.pdf`, `drawings/superseded/390-Forest_A-102_Middle-flat_Rev9.pdf`,
  `drawings/superseded/390-Forest_A-103_Upper-flat_Rev7.pdf`, `drawings/superseded/390-Forest_A-104_Attic_Rev7.pdf`: the four floor plans as they stand in the
  floor-by-floor review (newer than the A-101 to A-104 inside the builder set; the trade sheets are redrawn once the four floor plans are
  agreed). Every floor-plan sheet is checked when it is built (`clarity()` in `src/build390.py`): no label may sit on
  another label, a fixture, furniture, a door swing, a wall, the dashed outline of a removed wall or a dimension line, and nothing may run
  outside the border. The count is printed; all four sheets are at zero.
  Middle flat as found (owner's video): the furnace and water heater are in the louvered closet at the east end of the hall and the panel
  is on the hall wall; the small room beside bedroom 1's door is that bedroom's closet. Its bedroom side is drawn from wall faces measured in
  the 3D scan (`src/scan_survey.py`), because the phone-scan floor plan had that side about 1'-6" too narrow (it assumes 4 in. walls; several
  are 7 to 12 in. thick). Inside width is 26'-10" on both sides of the flat and the outside walls are straight, as the aerial photo shows.
  Lower flat checked the same way: its phone-scan plan agrees with the 3D scan to about 4 in. in every room checked, so A-101 was left as
  drawn.
  Upper flat main floor: the whole floor is drawn from the 3D scan (rev 3). Rev 4 (owner's request): the centre wall between the kitchen and
  the living room comes out for an open plan (new beam and posts, to be engineered), the panel moves to the living room wall, and the coat
  closet joins bedroom 3's closet. Found: hall 3'-4" wide, bath 5'-7" x 9'-4", Room B (bedroom 4)
  7'-1" x 13'-4", a thick wall between the bath and the stairs, a closed box in the kitchen corner that sits over the boxed-out section in
  the middle flat's bedroom 1 (most likely a drain stack or old flue), and the real stairs: the stair from the entrance arrives heading
  south, and the attic stair is 5 risers, a landing 3'-7" up, then 8 risers passing back over the stair down.
  Attic (rev 4): drawn from the 3D scan read ABOVE furniture height (5 ft and up). Below that the scan mesh smooths over whatever stood in
  front of a wall; rev 3 had drawn one such surface as an angled wall and had read furniture as a foot of extra wall thickness. Neither
  exists: every corner is square and the wall between the bedrooms is an ordinary 7 in. wall. The roof is a gable of about 11 in 12; the
  ceiling is flat at 7'-9" and slopes over the last 2 ft on the east side and 1'-6" on the west. The two private baths are mirror images,
  back to back on the wall between the bedrooms, each with a new knee wall where the ceiling is 6'-9"; the old chimney shaft
  between the two alcoves stays as the chase. Rev 5 (owner's review): vanity and mirror on the wall facing the door, under the full-height
  ceiling; toilet in the alcove under the slope, out of the sight line. Rev 6: the new knee wall moved 4 in. toward the eave (ceiling
  6'-5" at its face) so the toilet front stops 1 in. short of the vanity end; round-front toilet, 12 in. rough-in. A cross-section through the bath (the view as you walk in) is on
  the sheet. No dormer is added.
  The chimney shaft is at the same coordinates on the middle flat, the upper flat and the attic (frames agree to about 1 in.): `CHIMNEY`
  and `STACK` in `src/build390.py` hold that position, and the upper flat's chase (rev 5) was moved onto it.
  Pipe chase (owner's choices: a narrow chase, and tank water heaters because the town water is dirty): the pipes run straight up in
  the strip every floor shares, x 16.71 to 17.75, y 6.2 to 8.4 (12.5 x 26 in. clear, `CHASE_CLEAR`). On the middle flat the chase is new
  framing (`CHASE_BOX`, room 214) beside closet 208, which holds a 14 in. wide furnace with 3 in. clear at its sides and back (IMC 306.1.1)
  and an electric tank water heater (owner, 14 Dec 2026: tenants pay utilities; 50 gal in the lower and middle flats, a 55 gal with a built-in leak shutoff in a 26 in. pan in the upper flat; 22-1/4 in. max.) in its pan, both serviced from the doors (IMC 306.2 Exc.); both closet walls are
  2x3. A tankless heater was drawn and dropped: dirty water scales it. The upper flat's and the attic's chases keep their walls.
  The tub valve in bath 2 backs onto the chase, so no access panel: glued waste and overflow, valve serviced through its trim.
  Lesson for `scan_survey.py`: take wall faces from slices at 5 ft and higher; lower slices pick up furniture and mesh fill.
- `drawings/390-Forest_Electrical_Rev3.pdf`: the electrical set for the agreed floor plans and the mechanical design, drawn in the look of a
  Revit set (`src/b390_e.py`, `src/b390_eq.py`): black line work on a grey background, the US symbols of Revit's default electrical families,
  schedules ruled like Revit schedules. E-001 notes and legend, E-002 load calculations by the NEC 220 standard method only, for each flat
  and for the whole building (the more conservative of the code's methods; every value with its arithmetic): 106 / 107 / 124 A per flat
  with mains of 125 / 125 / 150 A (calculated load 90 % of the main or less), 279 A for the building (300 kcmil Cu or 500 kcmil Al service),
  E-003 the lighting calculation summary and E-301 to E-304 the calculation points of every room, laid out like an ElumTools / AGi32 report:
  point by point on a 2 ft grid (1 ft in rooms under 25 sf, points 0.5 ft clear of tall equipment; direct light by the inverse-square and cosine laws plus the room's interreflected light), each room's
  average, maximum, minimum and uniformity, the grid centred in each room and cut to its real shape (walls, bays and angled walls as
  scanned). Targets in foot-candles, average / never below: living rooms, bedrooms, halls and stairs 15 / 10; kitchens 30 / 20 on the
  counters; laundry 30 / 20; mechanical 20 / 10; baths as the owner chose (one fan / light). The light layout comes from the same
  calculation: the fewest lights in one full, even grid across the room (two rows or more across any room 8 ft or wider, cells near
  square, rows kept in line, lights falling in the missing part of an L dropped, one more light in an alcove where needed) that meets
  the targets; rooms where that search gave a crowded or uneven result (102, 105, 107, 202, 203, 208, 213, 302, 304, 307, 312, 401, 402) laid out by hand and checked the same way; kitchens get cans over the
  counters' front edge, 2 ft from the wall, one at each corner, 4.5 ft apart or less, plus an even row down the aisle; every light 1.5 ft
  from walls and closet openings (centered in stair flights and closet-size rooms), none over tall equipment (fridge, range and hood,
  stacked washer / dryer, furnace, water heater, drain stack, chase); walls block direct light in the calculation; rooms that overlap in
  the plan data give the overlap to the smaller room, and two unassigned spaces (the stair flight beside 213, the corridor by bath 305)
  are lit; no under-cabinet lights. The six big rooms (201, 301, 303, 304, 401, 402) also get at least the lumen method's count of lights
  (the point-by-point model can read high in big rooms; owner's choice, the safe side). 119 downlights in all. The build stops if a room no longer meets its target. E-004 service entrance elevation, riser, feeder route, grounding, the old service cable check and the internet entry box beside the
  meters, E-005 to E-007 one panel schedule per sheet in Revit's branch-panel layout with wire and AFCI / GFCI columns (header, circuits by
  phase, total load and amps, load classification, panel totals with the 220.82 demand), E-008 the feeder and service schedule with voltage
  drop, an available fault current study (ohmic R + jX method) (assumed 100 kVA, 1.5 % Z transformer until Mon Power gives its figure: about
  13.5 kA at the meter stack and 10.3 kA at panel A, so 22 kA meter-mains and panel A; B and C under 10 kA; the NEC 110.24 label), the
  equipment connection schedule that ties M-001 to the panels, and the internet entry; doorbells (button, chime, 16 V transformer on the
  common lighting circuit) on the power plans, E-101 to E-104 lighting and E-111 to E-114
  power plans (each circuit's devices wired together with arcs bowing into the building, a home run arrow with conductor ticks and its
  panel-circuit tag such as A-14, each arrow and tag set clear of walls, appliances, feeders and the other arrows and nearer its own
  device than any other; receptacle tags (GFCI, REF, DW, MW, W, WH, 30A, 50A) beside their own symbol; a conduit-up mark where feeders
  B and C rise inside the old chimney's footprint; hallways 10 ft or longer and the angled bay walls get receptacles; legends list only
  what is on the sheet; 3-way pairs across floors named in keynotes;
  switch legs dashed; every switch checked against every door's swing and the space behind it, and moved to the nearest clear wall where
  needed; network box beside each panel), E-201 the condenser circuits: from each flat's panel with the line sets to a junction box in the
  lower flat's ceiling, through 390's south wall to three shutoffs on the wall at the deck's west end, buried
  conduit to each unit, lengths and voltage drop.
  Circuit groups: each bedroom with its own bath has a suite lighting circuit (bedroom lights, the bath's fan / light combo and anti-fog
  mirror, dual-function breaker) apart from its receptacle circuit; bedrooms without a bath (303, 304) share one bedroom lighting
  circuit; the bath's receptacle keeps its own 20 A GFCI circuit; living room, kitchen, halls, laundry, the shared bath (its fan / light
  through a GFCI dead-front), entry lights, the doorbell transformer and every smoke / CO alarm share the flat's common lighting circuit,
  AFCI only (NFPA 72: alarms never on a GFCI). GFCI protection at the breaker; A/C on GFCI breakers. Every switch on the latch side,
  on its room's own wall face, clear of door swings, the wall behind an open door and tall equipment. Wiring is drawn
  as a tree (each device fed from its nearest wired neighbour, within the room first). Owner's simplifications: recessed downlights only,
  plain switches (no dimmers or sensors), no closet lights, combination smoke / CO alarms everywhere, one fan / light combo in the middle of
  each bath (the baths come to about 11-17 fc with the mirror, below the 20 fc target, by that choice; the exhaust ducts on the mechanical
  sheets follow the combo's position), and no outdoor receptacles, including at the condensers (agreed with Code Enforcement).
  Design basis: electric ranges, dryers and water heaters (4,500 W each, 30 A 2-pole), gas furnaces, central air 1.5 / 1.5 / 2 ton at the store
  units' nameplate (MCA 12.8 / 12.8 / 16.8 A, breakers 15 / 15 / 20 A), a 1,000 W heater in the upper flat's stair hall. Result: each flat 116 to
  126 A calculated (standard method), on 150 / 150 / 150 A feeders and mains in 200 A, 40-space panels with 2 in. feeder conduit for a later
  upgrade; building service 302 A calculated (350 kcmil Cu), so the old cable (typically 4/0 Al, 180 A) is replaced; 3-position meter stack (400 A bus) with 150 / 150 / 150 A meter-mains at the existing
  place (east wall, north end). Receptacles are placed by the NEC spacing rules from the plan model; kitchen
  counter receptacles alternate over 3 or 4 circuits. Each water heater has its own 30 A 2-pole circuit; the mech. closet receptacle serves the leak shutoff valve (A, B) and the condensate
  pump (B, C).
- `drawings/390-Forest_Mechanical_Rev3.pdf`: the HVAC set for the agreed floor plans. `src/b390_mq.py` loads (Manual J method written out room
  by room: U x A x dT per surface, glass solar gain, people, lights, infiltration and the ASHRAE 62.2 ventilation rate), equipment (Manual S) and
  room airflows, checked again at the owner's reported -15 F and 105 F. `src/b390_mr.py` finds the walls around every room from the wall geometry and
  puts each supply register HIGH ON AN INSIDE WALL (top 6 in. below the ceiling, throwing across the room toward the outside wall), each return
  filter grille in a wall with a box behind it, transfer grilles beside or over bedroom doors, and wall caps 3 ft from windows, doors and property
  lines; then routes every branch, return, exhaust duct and vent on a 3 in. grid through its joist space, square to the walls, without crossing the
  trunk, another duct, the chase, a stair opening, another flat or a panel's space. `src/b390_m.py` draws M-001 notes, equipment and per-fan exhaust
  schedules, M-002 loads (with the extremes check), M-003 the register-by-register schedule, the outdoor units, line set sizes and lengths and the chase,
  M-201 390's three condensers in the open pocket west of the deck, between 390 and 441 (key plan, 3/8 in. plan, view from the deck, the
  shutoffs on 390's south wall at the deck's west end with a gate in the rail, unit schedule and site checks): ordinary top-discharge units, AC-A and AC-B any maker matched to their coils, AC-C communicating and the
  same maker as F-C and its zone panel; each on its own level pad stepping down the slope; 390's walls from the scan, 441, the lot line and the
  ground from the county data (`src/b390_site.py`), so the lot line and the deck's west end must be found on site, and the city asked whether
  units may sit about 2'-10" from a side lot line. M-202 the line sets: a riser, the lower flat's ceiling route (`src/b390_mr.py` routes the
  three sets together from the chase to one sleeve near 390's south-west corner, about 36 ft), the wall elevation at the sleeve, and each set's
  length (about 71 to 75 ft) and size. The earlier under-deck bay studies (worst case of 32 side-discharge condensers from 16 makers in
  `src/b390_cond.py`, the bay, the deck with a wood slat panel, both entrances) are kept as SK-201 to SK-205 for 441's two units:
  `python3 src/b390_m.py studies` writes `drawings/superseded/390-Forest_Condenser-Studies.pdf`, and `python3 src/b390_m.py deck` the deck pages alone
  to `drawings/superseded/390-Forest_Deck-Over-Condenser-Bay.pdf`. M-501 construction details in plain words (numbered parts, "what you see in the room", how to read a detail),
  M-502 3D views of each flat's ducts, M-101 to M-104 plans with every duct drawn to scale and sized.
  Result: variable-speed air conditioners, 1.5 ton lower and middle, 2 ton upper; 40,000 Btu/h two-stage furnaces; 14 x 8 in. trunks; the attic
  is fed from the upper flat's main-floor trunk in the attic floor; every dryer is vented (middle flat: 30 ft equivalent to the west wall with
  long-radius elbows). Upper flat: two zones on its one furnace and one condenser (main floor
  T1 and damper MD-1 on the trunk; attic T2 and dampers MD-2, MD-3 on two ducts straight off the plenum; Daikin DOZP-6 communicating zone
  panel, 24 V power-open / power-close dampers, modulating furnace, no bypass), attic slopes R-38 and knee walls R-30. Bay airflow with all five
  worst-case units: about 12,100 CFM, 94 ft/min in at the open end, 336 ft/min out the deck grate. Line set routes are NOT final until the bay is measured.
- `drawings/390-Forest_Plumbing_Rev1.pdf` (`src/b390_p.py`): plumbing and gas for the agreed floor plans (P-001, P-101 to P-104).
  Drains, vents and water to every fixture from the current plan model; stacks S1 (the pipe chase, = stack S) to S4. Each flat's
  electric tank water heater (50 gal, or 55 gal with a built-in shutoff in the upper flat) stands in a metal pan with a leak sensor and automatic shutoff on the cold
  supply, a full-port drain valve for the yearly sediment flush, and a trapped funnel drain beside it that takes the pan drain, the T&P
  pipe, the furnace condensate and the flush hose (P-001 detail 1). Gas sized by the longest-run method (IFGC Table 402.4(2)) with the
  heaters at about 62,000 Btu/h. It replaces the plumbing sheets in the builder set, which predate the floor-plan review.
- `drawings/441-Baird_Layout-Draft.pdf` (`src/b441_draft.py`): 441 Baird St layout, draft 14 (owner-approved, 3 Dec 2026): D-101
  (basement, part of the first-floor flat), D-102 and D-103 (first- and second-floor flats, 2 bed / 2 bath each, stacked). Two units
  under the IRC (Apt A = first floor + basement, Apt B = second floor). Bath 1 is in bedroom 1's north-east corner (8'-0" x 5'-0") on
  both floors; the old bath 1 and the laundry room are out, so living, dining and kitchen are one room; a 24 in. washer and vented
  dryer stand under the kitchen's south counter on bath 2's wall. Each apartment's air handler (all-electric heat pump, owner 14 Dec 2026) and water heater stand in a closet in the
  old W/D and linen spot (doors to the hall); the basement storage is one room with one appliance, the dehumidifier DH-1. DH-1 is a 70-pint ducted dehumidifier on an automatic humidistat (50 %, adjustable 40-60 %): it breathes in from the storage through a louvered door, discharges into AH-1's supply trunk so the basement registers along the trunk deliver dry air, calls AH-1's blower on low, and drains its condensate by gravity to a floor drain, FD-B, tied into the building drain (no pump). It is on its own 20 A dual-function (AFCI + GFCI) circuit on P-1 (not SP-B), so switching the basement off leaves it running; the breaker is labelled LEAVE ON. Moisture notes on D-101: downspouts and grading first; a sealed 10-12 mil sheet over exposed earth; the slab moisture-tested, sealed and given a dimple mat or epoxy coating; foam board on the walls with no poly; exposed pipes insulated. Bath 2's east wall moves 5-1/4 in.
  west for the closet's depth (owner to approve). Today's walls from the scan are drawn grey under the new layout. A 6 in. pipe chase
  (hatched) stands behind the toilet and vanity of each bath on both floors, because the baths' north wall sits on the basement's
  foundation wall and no pipe can go down inside it (owner to approve).
  Beams (owner, 4 Dec 2026: "add the beams"): `BEAMS` in `b441_draft.py`, drawn on D-101 to D-103 with a preliminary table (the
  engineer sizes them). B-1 (2nd floor's floor framing) and B-2 (its ceiling) carry the middle bearing line where the hall opens to
  the kitchen; B-3 (living room) only if that wall bears (joist direction to be confirmed by opening a
  ceiling). No beam in the basement (owner, 5 Dec 2026): nothing there ever held the old walls above it, so B-4 is only a priced-if-needed
  contingency (`CONTINGENT` in `b441_draft.py`, S-001 and S-201), not drawn and not checked by the other sets. Each is flush with the joists, so no duct, pipe, boot or recessed light crosses it and nothing stands at a post. The other
  sets read the same list: the mechanical and plumbing plans draw the beams, the lights step off them (`off_beams` in `b441_ed.py`),
  and Apt B's two water pipes to bath 1 pass south of B-2's posts (a 3 x 4 in. box in bedroom 1's entry corner, `PBOX2`).
  `python3 src/b441_st.py` checks every beam against every trade (CLASH / NOTE / OK).
- `drawings/441-Baird_Plumbing_Draft.pdf` (`src/b441_pr.py` the ONE pipe model and its checks, `src/b441_p.py` the sheets): 441's
  plumbing, draft 1 (no gas: all-electric, owner 14 Dec 2026; Mountaineer Gas removes the meters and caps the service), in the fabrication look the owner picked (two-line pipes at their real width, one colour per system,
  a material list per sheet). One system per sheet: PB-001 notes, fixtures and sizing; PB-101 to PB-103 water (basement, first,
  second); PB-201 to PB-203 drains; PB-301 to PB-303 vents (no gas sheet: all-electric); then PB-501 to PB-503, every pipe and every duct of the
  mechanical model on one plan per space, with the model's own checks (pipes against the ducts in the same layer, the joists, the
  roof terminals' distances). No open item in the model (the soffit was widened, below). ASSUMED and marked
  on the sheets: the water service's entry, the sewer's exit and depth, the joists (north-south, 16 in. o.c.).
  `python3 src/b441_p.py` builds the set (`python3 src/b441_p.py PB-102` one sheet's PNG); `python3 src/b441_pr.py` prints the checks.
  HOOKUPS in the two mech. closets: the connection points of each air handler and water heater (all-electric since 14 Dec 2026:
  condensate outlet, cold and hot nipples, relief valve, pan outlet) are in `b441_mr.py` (`WH_COLD`, `WH_HOT`, `F_CD`, `HOOK` heights...);
  the water, condensate and pan-drain pipes that land on them are in `b441_pr.py`. `pr.hookups()` lists every connection and
  says whether a pipe lands on it and runs unbroken to its riser or stack; any NOT JOINED is a PROBLEM. The list is printed
  as a table on MB-401; the closets are drawn with every hookup on MB-401 (plans) and MB-402 (section). Power, service switches
  and thermostat cable wait for the electrical set. "joined" means the model checked it (the pipe starts on the connection and runs
  unbroken to its OWN apartment's riser, stack or kit); "drawn" means drawn on MB-401 / MB-402 but not checked.
  OWNER'S DECISIONS of 3 Dec 2026 (after the independent QC pass):
  (1) WATER. One 1-1/4 in. service from the entry (ASSUMED, `WS`, a service valve at the wall) through the basement's joists to ONE
  riser `RS`, which comes up just inside mech. closet 1's doors, in front of the heater. The MAIN VALVE OF THE HOUSE is on that
  riser, 4 ft over the first floor (in reach from the hall); Apt A's 1 in. valve is on the stub beside it; the riser goes on up as
  CW-B to Apt B's valve at the same place in closet 2. Apt A's cold (`CA`) and hot (`HA`) come back down at the closet's back. The
  line set's corner under closet 1's ceiling is cut off (`mr.LS_CLOSET`) so the riser passes beside it.
  (2) BASEMENT DISCONNECT (`BV`): the basement's own cold and hot lines (`bsmt=True`) hang off Apt A's through lines (`thru=True`,
  on to first-floor bath 1) by ONE valved feed each, on the storage room's ceiling. Checks: a main valve exists on `RS` on the first
  floor, none in the basement; every basement drop starts on a `bsmt` line; each `bsmt` line touches a `thru` line only through its
  valve (a plan crossing is not a tee).
  (3) CONDENSATE AND PAN DRAINS, oversized on purpose: 1 in. branches, ONE 2 in. stack in the chase, a 2 in. line through the
  basement's joists with a cleanout at each turn, ending open (air gap) over its OWN receptor `CR` (a trapped, vented 2 in.
  standpipe beside the basement washer box). Plumber to confirm the shared stack.
  (4) EXPANSION TANKS: a 2 gal tank is drawn as INCLUDED on each heater's cold pipe (required wherever the service has a PRV, check
  valve or backflow preventer, IRC P2903.4; plumber to confirm with the water utility).
  (5) Apt B's hall soffit is 3 in. wider across the hall's mouth (`d.SOFFIT2`), its duct 3 in. south (`mr.SOFFIT_DUCT`): 4.8 in.
  for the two water pipes, the model's flag is gone. The first-floor bath fans hang in DROPPED ceilings (`mr.BATH_DROP`, 8 in.:
  baths 7'-4", owner's OK) so their ducts run under the joists and under the 1-hr ceiling. `pr.floor_crossings()` is the ONE list of what passes the
  1-hr floor, printed on MB-003 and referred to from PB-001. New checks in `b441_pr.py`: a riser against a joist with its real
  outside diameter, 2 in. of wood between two holes in one joist, the kitchen corner cabinet by height (dryer duct against the
  sink's drain and water), the gas meters 3 ft from the egress well (removed: the basement has no window, owner). Always finish with the two full builds: a one-sheet build
  refreshes only that PNG, not the PDF.
- `drawings/options/Plumbing-Option-1.png` to `-4.png` and `Plumbing-Design-Options.pdf` (`src/b441_options.py`): four design
  styles for the plumbing drawings on a made-up bathroom (not this house), one picture each, to pick by number: 1 Revit, 2 AutoCAD,
  3 fabrication model, 4 colour with plain words.
- `drawings/superseded/441-Baird_Drawing-Looks.pdf` (`src/b441_looks.py`): the same pipes drawn in three software looks, to pick the look of 441's
  plumbing and gas set: A Revit, B AutoCAD, C a contractor's fabrication model. L-0 puts them side by side; W-A to W-C water, D-A to
  D-C drains and vents, G-A to G-C gas. Look only, not a design.
- `drawings/superseded/441-Baird_Trade-Samples.pdf` (`src/b441_samples.py`): five SAMPLE sheets to pick a drawing style for 441's plumbing
  and gas set (X-1 water, X-2 drains and vents, X-3 gas, X-4 riser diagram, X-5 all on one plan). Style only: first-pass routing on
  today's first floor, not a design.
- `drawings/441-Baird_Electrical_Draft.pdf` (`src/b441_ed.py` devices, lighting and circuits; `src/b441_eq.py` loads, service,
  feeders, fault current, panel layouts; `src/b441_e.py` the sheets, with 390's symbols and Revit-style schedules): 441's electrical
  draft 1, 21 sheets. EB-001 notes, legend and the checks (switches clear of every door swing, the 6 ft receptacle rule, every room's
  light); EB-002 loads, all-electric (owner, 14 Dec 2026), both methods: P-1 Part III 35.0 kVA, 175 A; SP-B Part III 17.7 kVA, 100 A;
  Apt B 220.82 optional 24.9 kVA (Part III 31.0), 125 A; building Part III 69.8 kVA, 291 A, 350 kcmil Cu service (220.85 / 220.84 gives
  90.7 kVA and is barred anyway: Apt A is on two feeders); EB-003 lighting by room; EB-004 one-line and the south wall (the meters where they are today, beside the
  basement door, owner 3 Dec 2026; Apt A has two service disconnects at the meter, MB-A1 for P-1 and MB-A2 for the basement panel SP-B, so nothing on P-1 can switch the basement off: owner, 5 Dec 2026; SP-B stands on the south wall just inside the entrance, behind the meters, a 10 ft feeder; its fault current is 11.1 kA there, so it is a 22 kA panel); EB-005 to 007 panels P-1, SP-B, P-2; EB-008 feeders FA, FB, FS (drop 1.1 % or less), fault study (service disconnects 22 kA), equipment,
  internet; EB-101 to 103 lighting plans, EB-111 to 113 power plans, EB-301 to 303 point-by-point. 390's owner choices carried over
  for the 441 owner to confirm (recessed lights only, no closet lights, one fan / light per bath); outdoor receptacles drawn as the
  code requires (390's waiver does not carry over); Apt A's alarms (basement and first floor) on one P-1 circuit, interconnected.
  `python3 src/b441_e.py` builds the set (`python3 src/b441_e.py EB-112` one sheet's PNG).
- `drawings/441-Baird_Mechanical_Draft.pdf` (`src/b441_mq.py` loads and equipment, `src/b441_mr.py` routes and checks,
  `src/b441_m.py` sheets, `src/b441_m3.py` the closet plans and section, `src/b441_m4.py` the 3D models, `src/r3d.py` the renderer that
  draws them: depth buffer, sun shadows, glass, finishes): 441's mechanical draft, MB-001 notes and schedules, MB-002 room-by-room
  loads, MB-003 air distribution, hood caps and what passes the 1-hr floor, MB-101 to MB-103 plans, MB-201 heat pumps in the open notch,
  MB-202 line sets, MB-401 a plan of each mech. closet as built, MB-402 the section through both closets. The 3D sheets (the 3D half
  of MB-402 and MB-501 to MB-504, rendered models) are ON HOLD until the owner asks for them (`HOLD_3D` in `b441_m.py`); their code
  stays. Drawn for layout draft 14. The apartments are Apt A
  the picture shows there, and the build reports any other label whose point is hidden. The apartments are Apt A
  (first floor + basement) and Apt B (second floor); a register's tag is its apartment and room (A1-KIT = Apt A, first floor, kitchen;
  AL- = Apt A's lower level; B- = Apt B), and each plan label also gives its CFM, kind and size, so the plans read without the
  schedule. ALL-ELECTRIC (owner, 14 Dec 2026): a heat-pump split per apartment, Goodman GLZS4B outdoors, an air handler with backup heat strips in each closet. Apt A is one zone: a downflow air handler (AMST24, 8 kW) into exposed ducts on the basement ceiling, floor registers over the basement and
  wall registers from three stacks for the rooms over solid ground; the basement has four registers with levers. Apt B: an upflow
  wall-mount air handler (AWST18, 5 kW) into the attic over the south part, with a small soffit along the hall and across its mouth for the north rooms. No appliance vents: nothing goes through the roof but the two plumbing vents. The two first- and second-floor dryers (DV-1, DV-2) go out
  the west wall where a dryer vents today (owner): the sheets FLAG the caps, 2.7 ft from the county lot line and 2.0 to 2.4 ft from
  the kitchen windows (survey and the city's OK before cutting). Every other exhaust goes out its nearest usable outside wall too
  (owner): EF-1A east, EF-1B west (cap 2.9 ft from the county lot line: flagged), Apt B's two bath fans through the attic and out the
  gable walls. The basement's caps stay in the west wall's south 6 ft and on the south wall (north of that the ground is too high for
  a cap; the east wall has the outside stair). Every floor and ceiling register sits beside a wall with its long side along it, never
  out in a room and never where a bed goes (owner; the model checks it): the first-floor bedrooms' are under the south windows, each
  fed by a run up in one joist bay of the basement ceiling (`BAY_FROM` in `b441_mr.py`). The two heat pumps (29 x 29 in.) stand in the open notch behind the kitchens (MB-201); HP-1's corner is about 9 in. from 390's HP-A (flagged). Joists are assumed north-south at 16 in. o.c. (the
  basement ceiling is covered today): push up one ceiling tile and look before ordering.
- `drawings/390-Forest_Lot-Lines.pdf` (G-002, `src/b390_lot.py`): the lot lines of parcel 29-83 (both houses are on it) from the county GIS,
  with each line's length, the distances from the two houses' roof edges to the lines and to each other, the neighbouring parcels, the
  county tax map excerpt and the owner's aerial photo of the deck. The 3D scan was taken inside and only caught the deck surface (about
  2 in. below the lower flat's floor, out to about 6 ft from the wall) and something along 390's east wall (likely the wood stair).
- `data/evidence/`: pictures used on PR-105 (aerial photo supplied by the owner, views from the scan).
- 441 Baird St CONSTRUCTION SET (interior gut: foundation, exterior walls, siding, windows, roof and floor framing stay; only the inside is
  gutted and some walls move; the west recess on the first floor is closed in; fire separation is not being changed: owner, 5 Dec 2026).
  Every set shares `src/b441_cx.py` (sheet frame, tables, clash check); the wall model is `src/b441_cg.py` (phone scan against the approved
  layout: each old wall stretch is REMOVE, each new one NEW, with what it carries):
  - `drawings/441-Baird_Demolition_Draft.pdf` (`src/b441_dm.py`): DM-001 scope, hazards (lead, asbestos, mold, insects, old wiring, gas,
    chimney), order of work, quantities; DM-101..103 plans of every wall that comes out (tagged, "shore first" where it may bear).
  - `drawings/441-Baird_Structure_Draft.pdf` (`src/b441_sr.py`; `python3 src/b441_sr.py calc` prints the numbers): S-001 assumptions and
    rules; S-101..103 plans (old walls out and what they carry, new walls and what carries them, beams B-1..B-3, posts P1..P4 (B-4, P5, P6 are a contingency note only), chimney
    floor opening); S-201 beam and post checks (preliminary: the engineer sizes); S-202 six framing details.
  - `drawings/441-Baird_Insulation_Draft.pdf` (`src/b441_in.py`): I-001 basis (2015 IECC with WV amendments, zone 5A ASSUMED, existing
    cavities filled per R503.1.1 as read: the city confirms), standard insulation (owner, 14 Dec 2026: no spray foam): W1 wall R-15 batts + air sealing, W2 the new 2x6
    recess wall R-21, W3 basement brick wall: 2 in. rigid foam + wool wall, C1 attic floor R-49, C2 low roof vented, baffles + R-30, RJ rim joists cut-and-seal foam board), quantities; I-002 air sealing,
    ducts, ventilation, testing, order of work; I-101..103 plans; I-201 six details.
  - `drawings/441-Baird_Finishes_Draft.pdf` (`src/b441_fn.py`): F-001 finish codes and rules, F-002 room-by-room schedule, F-101..103 finish
    plans, F-201 numbered sample pictures (A plank, B tile, C paint, D cabinets, E counters, F doors, G hardware) for the owner to pick from.
- `data/*_polycam_plan.json`: rooms, walls, doors and windows read from the Polycam floor-plan DXF.
- `data/390_registration.json`, `data/390_fixed.json`: how each level of 390 Forest lines up with the
  3D scan, and the ceiling heights and attic headroom measured from it.
- `src/`: `extract_plans.py` (DXF to JSON), `register.py` and `analyze_390.py` (need the 3D scan
  `.laz`, which is too large to keep in the repository), `draw_existing.py` (draws the scan-fix sheets from `data/`), `draw_proposed.py` (draws the proposed layouts).
