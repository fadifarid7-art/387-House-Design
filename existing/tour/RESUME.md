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
