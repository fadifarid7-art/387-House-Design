# Render handoff — final tour render (124 panoramas)

**Updated 21 Dec 2026.** This zip renders the current design: the approved 441 basement (one storage room, bath moved east, L-shaped bedroom, 24 in. ventless washer/dryer under the kitchen counter), all-electric equipment, one LVP floor everywhere (no tile), white direct-to-stud tub walls, painted walls behind the counters (no backsplash tile), and the owner's black-frame LED mirrors over every vanity (no separate vanity light), curved shower rods with curtains, ventless dryers, and the 390 stairs rebuilt from Apt C's front door to the attic: LVP treads with a matching nose, skirt boards, oak handrails on black brackets, balusters and newels, the stairwell open through all three floors, and five viewpoints along the climb. The render data (`existing/walk3d/`, `existing/tour/tour.json`) was regenerated from the drawing model on 21 Dec 2026; test panoramas of the 441 basement kitchen and bath and of every 390 stair viewpoint were checked. **Second pass, 21 Dec 2026 (the owner's 71 render notes):** no table or floor lamps and no pendants anywhere (only the designed lighting), four high-output cans in each 441 kitchen, a wet-rated light over every tub, re-done 441 wall cabinets, larger sofas and chairs, the 390 stair walls flush with one continuous handrail and no spindles on the attic upper flight, the 390 attic ceilings levelled, and the other fixes in the notes. Node ids moved (441_1_17 is gone; 390_2_06 to 390_2_16 were renumbered), so old images do not match their ids. Every older image is out of date: render the full set.

Paste the block below the line into the Claude Code chat that runs **on the Mac** (M1 Pro, Metal), opened in the folder where you unzipped
`387-House-Design-render.zip`. `existing/SETUP_MAC.md` in the zip has the full environment setup; this file is the run sheet. `existing/tour/QC_PRE_RENDER.md` lists what the pre-render QC fixed and what is left for the owner (nothing in it needs action on the Mac).

---

You are rendering the final photoreal tour for this project on this Mac with Blender's Metal backend. Keep me posted in one line per step.

**Rules.** Run everything from `existing/src`. Don't edit `b441_*.py`, `b390_*.py`, `build390.py`, or the data in `existing/walk3d/`. Don't put names, addresses or personal details anywhere outside this Mac. Don't change renderer code unless a step fails, and tell me what you changed.

**1. Environment** (skip anything already done from SETUP_MAC.md):
- `~/venv_bpy` exists with bpy 5.3.0 (Python 3.13), numpy, pillow, shapely. If not, follow `existing/SETUP_MAC.md` steps 1–4.
- `cd existing/src && ~/venv_bpy/bin/python -I fetch_assets.py` must end with `assets ready`, and `... fetch_assets.py --check` must show every texture set `ok`.
- `~/venv_bpy/bin/python -c "import bpy, blender_scene as bs; print(bs.use_gpu())"` must print `METAL`.

**2. Rebuild the node list.** The zip already has `existing/tour/tour.json` with 124 nodes. Regenerate it to confirm, then clear the old images (they belong to the earlier 52-node set and use other ids):
```
cd existing/src
~/venv_bpy/bin/python -I tour_nodes.py        # must end with: nodes 124
rm -f ../tour/img/*.jpg
```

**3. Spot test** (three panoramas, not the full set), then show me all three:
```
time ~/venv_bpy/bin/python render_panos.py --only 441_1_09 390_1_18 390_1_20 --res 4096 --samples 64 --force
```
`441_1_09` is the 441 first-floor start and `390_1_18` is the 390 Apt C entrance, and `390_1_20` is the landing of Apt C's entrance stair (it builds three floors at once, so it takes longer). Wait for my OK before step 4.

**4. Full render, when I say go** (plugged in, lid open):
```
caffeinate -i ~/venv_bpy/bin/python render_panos.py --res 4096 --samples 64 --force
```
Writes `existing/tour/img/<id>.jpg` and `<id>_s.jpg` for all 124 nodes (441: 46, 390: 78). The 34 viewpoints that look into a stairwell build two or three floors at once and take about twice as long as the others. A finished image is skipped on re-run without `--force`, so it can resume if interrupted.

**5. Check.** `ls existing/tour/img/*_s.jpg | wc -l` must print 124, and no `.jpg` may be under 50 KB. Open the spot-test panos in the viewer and look straight behind the start view (heading 180): there should be no vertical line where the image wraps. List any node ids that failed.

**6. Publish as a separate artifact** (not over the existing one). Upload `existing/tour/tour.html`, `existing/tour/tour.json` and the whole `existing/tour/img/` folder together, keeping the relative paths, as one new artifact. If the image set is too big for a single publish, split it over several publishes to the same artifact URL (each later publish adds files). Give me the link.

**Optional A. Depth and normal maps** (for the review app; spec in `existing/tour/DEPTH_MAPS.md`). Step 4 writes them by default next to each picture: `<id>_depth.png` (16-bit) and `<id>_normal.png`, 2048 x 1024, about 10-15 s and 0.5 MB per node. `--no-depth` skips them, `--depth-res N` changes the width. A re-run without `--force` makes only the maps of nodes that have their picture already. They are not needed by `tour.html`; leave them out of the step 6 publish unless the review app is published with it.

**Optional B. Lighting check** (only if I ask for it): night pictures and light-level (foot-candle) pictures lit by the designed fixtures alone, shown in the viewer as Night / Light levels next to Photo.
```
~/venv_bpy/bin/python render_panos.py --lighting --res 4096 --samples 64 --only 441_1_02 441_0_00 390_2_05     # or no --only for every node
```
Writes `<id>_night.jpg`, `<id>_fc.jpg` (and `_s` previews) and `img/lighting.json`, never `<id>.jpg`. Publish them with the rest of `img/`. Without `lighting.json` the viewer hides the buttons.

**Finish** with: GPU check output, spot-test times, total render time, failures if any, and the artifact link.
