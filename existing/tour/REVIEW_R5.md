# Review notes R5 (owner QC of the walk-through and tour screenshots)

Status: noted, not yet worked. Items marked ASK need an owner decision first; trade-sheet edits (#60) wait for the go-ahead.

## Accuracy
1. Equipment, doors, cabinets, ducts, vents: confirm against real catalogue sizes (washer/dryer, dishwasher, fridge, water heater, furnace, ducts, vents, cabinets, doors). Pull manufacturer spec sheets / retailer pages. equipment.py rows with verify=True are the unconfirmed ones (panels, 390 water heaters, stacked W/D, 390 furnace height/coil).
2. Thermostats missing in the tour and walk data for every apartment: take positions from the M sets (tstat lists in b441_mr / b390_mr).
3. Tub valves: show access panels. 390's A-102 note 2 currently says "no access panel, serviced through the trim": ASK (reverses that note; where the panel goes, e.g. closet side of the wet wall).

## Viewer
4. Toggle trades (plumbing, duct, electrical, gas) so they are easy to see. Photoreal panoramas are baked, so this belongs in the real-time walk (walk3d/viewer.html); a second pano set per trade would double the render.
5. Dollhouse for each apartment again (exists in walk3d/viewer.html as Walk/Dollhouse; not in tour.html).
6. Many more render points everywhere (e.g. 441 Apt A basement: have to enter the bedroom to see the far side of the living room). Plan: a grid about every 7 ft where clear plus two per doorway, links by line of sight.
7. 390: start at Apt 3's entrance and work up; arrows continue up the stairs; the staircase down looks bad (Apt C hall).

## Basement (441 Apt A)
8. Dehumidifier hung from the ceiling to free floor for more storage shelving; drain behind the wall or exposed on the wall face. ASK (changes P/M sheets).
9. No basement ceiling: exposed joists, ducts and pipes, finished to look good. ASK: the M set draws the floor above as the 1-hr separation (IRC R302.3), CL-1 notes the Type X question; also sound between units.

## Models and layout
10. Kitchens (all apartments, both buildings): cabinet left of the OTR microwave should match the one on the right; check all.
11. Unexplained dark box beside the microwave/range (390 Apt A kitchen, above the fridge end).
12. Closets, all, both buildings: shelf + hanging rod.
13. Bed pillows read as flat bolsters: proper pillows on every bed.
14. Random vertical crease in walls (390 Apt B living room; Apt A also): find and fix in every apartment.
15. Door behaviour looks wrong at the equipment closets (390 Apt B hall, Apt C hall): hinge and swing; furnace and water heater sizes to be right.
16. Drain at the furnace / water heater closets: is it connected (441 Apt B hall closet, 390 Apt A laundry/mech, 390 Apt C hall): trace the condensate and pan drains and draw them to the stack or a drain.
17. 390 Apt A bedroom 2: dresser blocks the way to the bed; rotate the bed 90 deg against the window wall, desk gets the room, seat sat properly.
18. 441 Apt B living/dining looks empty: restage.
19. 390 Apt C bedroom 4: no desk; rearrange so a proper desk fits like 441's (student apartments). Also: what is the item at the bottom-left of the room (looks like a floor register).
