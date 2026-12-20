# Pre-render QC of the tour (independent review, 9 Dec 2026)

All 124 render points were rendered at 1536 px / 8 samples (scratch only) and reviewed by three independent reviewers (441; 390 Apt A + B; 390 Apt C + attic). Each fix below was re-rendered at the reviewers' view angles and checked. Because the door-trim, kitchen, stair-shaft and attic-ceiling fixes apply to every room, 14 other render points were also re-rendered and checked: a kitchen and a bath or hall per unit, plus the stairs. That check caught one regression (a black band at the head of the 390 stair openings), which is fixed and re-checked. A data diff against the pre-QC model shows no other moved fixture, door or switch. Exporter audits: PROBLEMS 0 for both buildings; 124 nodes.

## Fixed
| Where | Finding | Fix |
|---|---|---|
| 441 hall closets (both floors) | Condensate, pan and T&P lines ended in mid-air | The vent/drain chase between heater and furnace (b441_mr.CHASE) is now built; the lines end at its face |
| 441 basement | Bright line where the joists meet the north/south foundation walls; black squares at the joist ends | Solid cap over the wall tops; sill blocking into the wall; joists butt the blocking |
| 441 living rooms | Black gaps under the accent armchair's arms | Seat and back inset from the arms (coplanar faces) |
| 441 Bedroom 1 (both floors), basement storage, basement bath | Switch behind the door swing / no switch in the bath | Switches on the latch side (E sets still show the old spots: next 441 trade round); storage shelf starts 2 in. further along |
| 441 Apt B kitchen, 390 Apt B kitchen | Corner upper cabinets stood in front of a window in the end wall; backsplash tile ran across the glass | Uppers stop short of an end-wall window; tile stops at the casing |
| 390 Apt A Bath 1 | No tub access panel visible (it was built inside the wall) | Panel on the Bedroom 1 face of the wall |
| 390 Apt C Bath 1 | Panel in a sealed void; pantry had no door | Valve 8 in. toward the apron and panel inside the pantry, as on the P set; later (owner, 11 Dec 2026) the pantry closet was removed: the kitchen's north run is one 36 in. top from a stacked full-size washer/dryer (W/D-C) to the boxed chase, joining the sink run as an L. The tub valve sits at the usual 28 in. tub/shower height and its access panel is in the back of the base cabinet by the chase; the pantry wall's register became a ceiling register and the new top has a GFCI receptacle (the A, P, M and E sets follow in the next 390 round) |
| 390 Apt B Bedroom 1 | Room door hit the open closet bifold | Bifold pair stacks at the east jamb |
| 390 Apt C stair hall (level 1) and Apt B closet under the stair | Open slit / light leak at the ceiling | Ceiling opening stops over the walls (the slab's own edge closes the joint; the shaft walls start above it) |
| 390 attic | Slits at the ceiling panel steps; bright wedge over Bath B's toilet | Every ceiling panel edge closed up to the roof line |
| 390 doors | Black slit between casing and jamb | Casing set on the jamb edge with a 3/16 in. reveal |
| Every pano | Faint vertical crease behind the start view (heading 180), where the panorama's two edges meet: the denoiser does not wrap | render_panos.py blends the two edges over 32 px at 4096 (tested on three previews: edge step 3-4 grey levels down to about 1) |

## 441 basement: open ceiling with its services (owner, 11 Dec 2026)
The owner confirmed on site that the basement's joists are exposed: the ducts, plumbing and wiring hang from them, in view.
- **Now drawn:** every basement duct from the M model (`b441_mr`):
  - nine supply branches, hung 1/4 in. under the joists on hanger straps every 4 ft, with take-off collars;
  - the two that run up a joist bay to their first-floor boots;
  - boots and stacks up through the subfloor;
  - the two basement exhausts, from their fans' housings.
- **Also drawn:** the pipes from the P model (`b441_pr`, in and under the joists), and the NM-B wiring from SP-B to every basement light, switch, alarm and receptacle:
  - white 14 AWG, yellow 12 AWG, black 6 AWG for the range;
  - along the joists' sides and across through bored holes;
  - each circuit at its own height, clear of the gas below and the water above;
  - **holes through the joists (owner, 11 Dec 2026: "it doesn't need to be drilled if it ruins the structure"):** every hole meets IRC R502.8.1 on the assumed 2x10 (9-1/4 in.):
    - 2 in. or more from the top, the bottom and any other hole, and no bigger than 1/3 of the depth (3-1/16 in.);
    - gas and cold water cross 2.9 in. up, the cables' bundles 4.3 to 5.3 in. up, hot water 6.2 in. up; runs along a bay need no holes;
    - the 2 in. condensate no longer goes through the joists: it hangs under them on hangers, sloped 1/8 in. per ft;
    - `services_441.holes()` measures all 201 crossings (pipes one hole each, cables one hole per bundle) and `touches()` checks every duct, pipe and cable for solid
      clashes with each other, DH-1 and its duct, the fans' housings and the joists. Both report into `SERVICES`;
  - 2x blocking for each light and alarm out in a bay.
- **How it reaches the renderer:** everything is computed at export (`src/services_441.py`) and stored on the level as `svc`; `pano_exposed` only draws it.
  - Before this, the basement pipes came from a live import of `b441_pr`, which needs matplotlib. The Mac's render venv does not have it, so those pipes would have silently dropped out of the final render.
  - The exporter prints `SERVICES: 0` (duct clashes and unroutable cables); it must stay 0.
- **441 mech. closets, no vent chase (owner, 11 Dec 2026: "that can be exposed and just go straight up or down"):**
  - the framed, gypsum-lined chase between the furnace and the heater is gone on both floors; the pipes stand exposed in the same spots;
  - the exporter writes a `risers` fixture per closet (`export3d_441.closet_pipes`, from `b441_mr.VENTS` and `b441_pr.RISERS`):
    each appliance's two 3 in. PVC pipes, Apt A's four passing Apt B's closet, gas G-A / G-B and the 2 in. condensate stack, with red firestop collars at the 1-hr floor;
  - `pano_furnish` draws them; `pano_equipment` no longer draws 441's generic vent stubs, and the drains end in a tee on the exposed stack;
  - the closets' gas is drawn as built: each riser to its tee, 1/2 in. on to the furnace and the heater with a sediment trap and shutoff (generic gas drops off for 441);
  - the heater's gas branch now turns 0.62 ft south of its valve (`b441_mr.WH_GAS_JOG`, was 0.39): the old jog clipped the tank by about an inch;
  - every turn of these pipes is a rounded elbow (`pano_furnish._elbows`); the web viewer draws them too;
  - previewed from 441_1_07 and 441_2_07 (scratch only).
- **#60 DONE (basement trade round, 19 Dec 2026):** the construction model (b441_draft.basement) now IS the approved basement, so every set and the tour
  draw it from one source; export3d_441's basement_approved() / B_LIGHTS_* and services_441's ROUTE_441B / WATER_Y / CD_441B are gone (the M and P models carry
  those routes now: water lanes y 15.49 to 15.89 north of DH-1's bay, A1-KIT at x 18.75, A1-LIV / A1-BA1 jogs, the 2 in. condensate hung to a new receptor CR
  in the storage's north-west corner). DH-1 and FD-B: b441_mr.DH / FD_B (hung, x 17.25-18.25; FD-B (17.75, 15.3)). The items below are history.
- **Tour moves of the trade routes (coordination items for #60, the basement trade round):**
  - **A1-BA1:** the east-west leg moves from y 16.74 to y 16.1 west of x 9.5 (it sat on the kitchen light row, over the wall cabinets' fronts), and stays at y 16.75 east of it.
  - **A1-LIV:** its last leg jogs to x 10.15 and back, so it no longer runs inside A1-BA1 (they shared y 16.1 for 3 ft).
  - **Water mains:** two lanes at y 15.55 and 15.85, hot over cold, between the north-wall register boots and DH-1's bay; the 1-1/4 in. main at y 16.2 (was four lanes at y 15.85 to 16.75: three of them ran through DH-1).
  - **Gas:** across at y 18.9 and 19.25, south of DH-1's duct (was y 17.3 / 17.7: through DH-1 and EF-1D's housing); the first line's riser moves 3-1/2 in. west, to x 21.8.
  - **2 in. condensate:** hung, along y 16.85 north of EF-1C's run.
  - **A1-KIT:** the north-south leg moves from x 18.3 to x 18.75. It ran through DH-1 and its discharge duct.
  - **Storage lights:** x 15.45 and 20.05 (were 15.24 / 20.26), clear of AL-BR.
  - **Dropped (approved layout):**
    - DV-1B: the ventless W/D has no dryer vent.
    - The M model's old DH-1 discharge spot: DH-1 draws its own duct.
    - Two old W/D-closet receptacles, now behind the tub.
  - **Storage shelving:** 5 shelves to 5'-4" (was 6 to 7'-1"), so it stays under the 8 in. duct and the plenum (6'-11").
  - **Still old-layout in the P model:** the bath fixture drops (vanity, WC, tub) and the washer-box drops; the 2 in. condensate drain still ends at the old laundry standpipe (now hung, see above). They look plausible from below. The P set must re-point them (#60), e.g. condensate to FD-B or the new W/D standpipe.
- **Trade sets updated (text only):**
  - Finishes: new code CL-3, "basement open joists, sprayed white". IRC R302.13 exception 4: no gypsum membrane under 2x10 or deeper sawn joists; measure them and confirm with the city. The basement rooms use CL-3, and the open question is closed.
  - Electrical general note 6: NM-B in the open ceiling, stapling (334.30), bored holes near mid-depth with R502.8.1's three limits (edges, other holes, 1/3 of the depth), boxes on blocking.
  - Mechanical: the joists are exposed and run north-south (owner, 11 Dec 2026), as modelled; size and spacing still to measure (was "covered; push up a tile").
- **The 1-hr floor is not affected:** the basement is part of Apt A (D-101), and the rated floor is between the first and second floors.

## Owner decisions
- Settled 9 Dec 2026: no dishwasher in the 441 basement kitchen (the 24 in. washer/dryer keeps that slot); the 390 Apt C pantry closet is removed and the kitchen gets one continuous L counter with a stacked full-size washer/dryer (11 Dec).

- Settled 20 Dec 2026 (owner): 390 Apt B Bath 2's tub valve is served from the chase / mechanical closet side, not through the tub's wall kit (see the 20 Dec entry below).

## Left as is (minor)
- Bifolds render as open folded pairs (correct for a single pair; 4-panel units fold at both jambs).
- A few render points stand 1-2 ft from a door or wall behind them; every start view faces into the room.
- Closet clothes are simple shapes; reach-in closets have no light of their own.
- 390 attic stair is the existing steep stair (flagged as existing in the audit).
- 441 Apt A Bath 1 tub panel faces the living room by the entry: the P set puts that valve on the chase end.
- 390 mechanical rooms: the copper T&P relief line runs 8 in. above the floor to the funnel drain and drops into it with an air gap (code: it ends within 6 in. of the receptor). From above, at preview resolution, it read as lying on the floor.
- (Obsolete since 14 Dec 2026: all-electric, so no gas piping or furnaces are drawn; the closets hold air handlers and electric water heaters.)
- 390 Apt B mechanical closet: the open left leaf reaches about 4 in. into Panel B's 30 in. working-space width; closed, the panel is clear.
- Neighbouring roofs outside some 390 windows render nearly black; site context only.
- ~~390 attic stair flight has no light of its own (none on the E set).~~ 20 Dec 2026: the E set adds WL-1 to WL-3 in the well; the tour draws them.
- 390 Apt A Bedroom 1 closet: deep shadow under the corner shelf return reads dark from below (present before this QC).
- 390 Apt B living room: the TV faces the sofa at about 45 degrees.

## Open audit findings (tour_checks.py)
- ~~441 level 1 living room: two wall registers behind the sofa; Bedroom 1 floor register under the desk~~ closed 20 Dec 2026 (furniture moved, registers as the M set).
- ~~390 Apt B living room (201): a wall register behind the sofa~~ closed 20 Dec 2026.
- 390 Apt B: WH-B has no full 30 x 30 in. service space in front (the closet's pair of doors opens the full width; carry to the M set).
- ~~390 level 5: three R6 lights from the E set fall outside the interior and are not rendered~~ closed 20 Dec 2026 by the E set (downlights back inside the rooms; the attic stair well gets three wall lights WL-1 to WL-3, which the tour now draws).
- 390 existing stairs (upper flat and attic) are steeper than new-work rules; they are existing and flagged as such.

## 20 Dec 2026: owner decisions applied to the render data (test renders at 1536 px / 16 samples, scratch only)
- **Tubs:** no glass screen on any tub (both buildings). A curved chrome rod, wall to wall over the apron face, bowing 5-1/2 in. out at the middle, 6'-7" up
  (lower under a low or sloped ceiling), with a plain white fabric curtain on rings drawn back to the shower-head end (`pano_furnish.shower_curtain`; the web viewer
  draws a segmented bowed rod). Checked: 441_1_04, 390_1_06, 390_2_05, 390_3_02 (attic slope).
- **Trim:** already the finish schedule's TR-1 (3-1/4 in. base, 2-1/4 in. flat casing, no crown) since c1f01cf. With it, five E-set plates still touch a door's
  casing or open leaf and slide 0.1 to 0.3 ft (pano_devices prints them): 441 L0 S (3.6, 29.62), 0.30 ft from the entry jamb; L0 S (25.85, 19.78), 0.25 ft from the bath
  door jamb; L1 S (0.33, 14.15), a 3-gang 0.33 ft from the entry jamb; L2 S (11.95, 0.33), 0.25 ft from the entry jamb. The E set should set them about 6 in. off
  the jamb. The fifth was the tour's own Bedroom 1 switch override (export_devices.SW_441), now at y 19.65, clear of the casing.
- **Registers clear:** 441 L1 living: the sofa stands 14 in. off the bath wall (high wall supplies blow over its back; it clears the rule's 1 ft zone by 2 in.),
  coffee table / rug / lamp moved with it. This costs three viewpoints: tour_nodes' cover now picks 7 Living / dining points instead of 10 (121 nodes, was 124),
  and the 441_1 ids after 441_1_10 and the 390_1 ids after 390_1_11 are renumbered, so old img/ files do not match their ids.
  441 L1 Bedroom 1: 36 in. desk on the east wall between the wardrobe bifold and the window corner (the floor register under the window shows). 441 L1 Bedroom 2:
  rug pulled off the window's floor register. 390 Apt B living: sofa 15 in. off the south wall (4 in. clear of the 1 ft zone), coffee table and rug moved. The 390 Apt B TV still faces the sofa at about 45 degrees.
- **390 thermostats:** already rendered from the M model (b390_mr TSTAT / TSTAT2) since f358c20; the old note that they were missing was stale.
- **390 Apt B Bath 2:** the tub's end wall (wall kit) is not cut; a removable 22 x 22 in. screwed panel on the boxed chase's face in closet 208's 9-1/2 in. recess
  (x 8.733, y 12.48 to 14.32, centre 3'-9" up), as the drawings now show (A-102 note 2); about 2'-8" from the valve, plumber to verify reach.
- **Dryers ventless (both buildings):** the tour never drew a dryer duct or wall cap (DV-1 / DV-2 or 390). 390's stacked dryers and Apt B's side-by-side dryer are now
  the LG DLHC5502W heat-pump dryer, 32-1/4 in. deep; it stands 2 in. proud of the washer below (stacks) or of the laundry top's face (Apt B). The data boxes
  (30.5 to 31 in. deep) and the walking grid are unchanged, so the dryer is drawn 1.5 to 2 in. past its box: the layout (drawings) should give it 33 in.
- **Wall lights:** the exporters read wall lights (E-set kind WL) into `wlights`; the renderer draws a small lit LED wall fixture at the device's height. The 390 attic
  stair well's WL-1 to WL-3 (Apt C level, 10.6 to 14.0 ft over its floor) are drawn on the well's walls there and again on the attic level (z less the 9.55 ft
  floor-to-floor), where they stand on the opening's walls. In the Apt C model the well's end wall is drawn at x 27.1 (the ceiling opening), in the attic at 27.45.
