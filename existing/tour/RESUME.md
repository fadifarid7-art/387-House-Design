# Panorama tour: how to resume

Render the remaining viewpoints (skips finished JPEGs, safe to rerun):

    cd existing/src && /home/user/venv_bpy/bin/python render_panos.py

One level: `--level 390_1`. One node again: `--only 441_1_02 --force`.
Order: 441_1, 390_0, 390_1, 441_0, 390_2, 390_3, 441_2 (52 nodes in tour.json).

Status when paused: 441 first floor done; remaining levels rendering or pending.
Next steps after rendering: independent QC pass against the data (checklist: cabinets and
appliances vs fixtures, door swings, floating items, arrows vs doorways, realism tells),
fix findings and re-render only affected nodes, test tour.html at phone width, then publish
tour.html + tour.json + img/ as a separate artifact.
Open question for the user: keep the under-counter washer/dryer in the kitchens (it is in the data) or replace with cabinets.

## User notes to apply later (not yet done)
- Doors: every door should be OPEN except the main entrance door, including closet bifolds/closet doors
  (currently the closet bifolds render closed). Re-render the affected views after changing door states.
- Range: above EVERY range/oven in both houses, replace the overhead range hood with an over-the-range microwave
  (30 in. wide, mounted under the upper cabinet, stainless, with its door and control panel). Re-render the affected
  kitchen views. The drawing sets (mechanical hood exhaust, electrical microwave circuit) may need to be reconciled; ask the user.
- Kitchen corners / cabinet sizes: standard widths, lazy Susan at inside corners where the run allows (needs the under-counter
  washer/dryer decision first; see the open question).
