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

## Owner decisions
- Settled 9 Dec 2026: no dishwasher in the 441 basement kitchen (the 24 in. washer/dryer keeps that slot); the 390 Apt C pantry closet is removed and the kitchen gets one continuous L counter with a stacked full-size washer/dryer (11 Dec).

Still open:
1. 390 Apt B Bath 2: the wall behind the tub valve is the pipe chase, so the access panel sits in the tub's tiled end wall beside the mixer. Keep, or serve it from the chase / mechanical closet side?

## Left as is (minor)
- Bifolds render as open folded pairs (correct for a single pair; 4-panel units fold at both jambs).
- A few render points stand 1-2 ft from a door or wall behind them; every start view faces into the room.
- Closet clothes are simple shapes; reach-in closets have no light of their own.
- 390 attic stair is the existing steep stair (flagged as existing in the audit).
- 441 Apt A Bath 1 tub panel faces the living room by the entry: the P set puts that valve on the chase end.
- 390 mechanical rooms: the copper T&P relief line runs 8 in. above the floor to the funnel drain and drops into it with an air gap (code: it ends within 6 in. of the receptor). From above, at preview resolution, it read as lying on the floor.
- Gas comes down from the ceiling to each furnace and heater (drip leg, shutoff). At F-A it runs down the narrow gap beside the stacked W/D, so its source is hard to see.
- 390 Apt B mechanical closet: the open left leaf reaches about 4 in. into Panel B's 30 in. working-space width; closed, the panel is clear.
- Neighbouring roofs outside some 390 windows render nearly black; site context only.
- 390 attic stair flight has no light of its own (none on the E set).
- 390 Apt A Bedroom 1 closet: deep shadow under the corner shelf return reads dark from below (present before this QC).
- 390 Apt B living room: the TV faces the sofa at about 45 degrees.

## Open audit findings (tour_checks.py, unchanged by this QC)
- 441 level 1 living room: two wall registers behind the sofa; Bedroom 1 floor register under the desk (furniture placement; registers per the M set).
- 390 Apt B living room (201): a wall register behind the sofa.
- 390 Apt B: WH-B has no full 30 x 30 in. service space in front (the closet's pair of doors opens the full width; carry to the M set).
- 390 level 5: three R6 lights from the E set fall outside the interior and are not rendered.
- 390 existing stairs (upper flat and attic) are steeper than new-work rules; they are existing and flagged as such.
