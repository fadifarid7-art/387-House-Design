# Set up rendering on the Mac (M1 Pro) — instructions for a Claude Code chat on that Mac

Paste everything below the line into a Claude Code chat running **on the Mac** (the Claude desktop app's Code tab, or `claude` in Terminal),
opened in the folder where you unzipped the project.

---

You are setting up this project's photoreal renderer on this Mac (Apple M1 Pro) so it renders with the Mac's GPU through Blender's Metal backend.
**Set up and test only. Do not run the full render set until I say so.** Keep me posted in one line per step.

**The project.** It's the folder you're opened in (it holds `existing/`). The renderer is Python driving Blender as a module (`bpy`):
`existing/src/render_panos.py` builds each floor from `existing/walk3d/data_441.json` / `data_390.json` and renders the 360° panoramas listed in
`existing/tour/tour.json` into `existing/tour/img/`. Run all scripts from `existing/src`.

**Rules.**
- Don't edit `b441_*.py`, `b390_*.py` or `build390.py` (the drawing sets). Don't change the renderer's code unless a step below fails, and tell me what you changed.
- Don't put names, addresses or personal details anywhere outside this Mac.
- Ask before installing anything not listed here, or anything system-wide other than `uv`.

**Steps.**
1. Confirm the hardware: `uname -m` must print `arm64`. Also run `sw_vers` and `sysctl -n machdep.cpu.brand_string`, and report the macOS version, the chip and the memory.
2. Install `uv` (a Python installer that needs no admin rights) if `uv --version` fails:
   `curl -LsSf https://astral.sh/uv/install.sh | sh`, then open a new shell or `source $HOME/.local/bin/env`.
3. Create the render environment. The project was built with **bpy 5.3.0 on Python 3.13**:
   ```
   uv venv ~/venv_bpy --python 3.13
   uv pip install --python ~/venv_bpy/bin/python "bpy==5.3.0" numpy pillow shapely
   ```
   If `bpy==5.3.0` has no macOS arm64 build, run `uv pip install --python ~/venv_bpy/bin/python bpy` without the version. If that fails too,
   look up which Python version the newest bpy on PyPI needs, recreate the venv with that version, and tell me which bpy version you used.
3b. Fetch the scanned textures and furniture models (they are not in the zip; they are free CC0 downloads from Poly Haven and ambientCG):
   ```
   cd existing/src
   ~/venv_bpy/bin/python -I fetch_assets.py
   ```
   It must end with `assets ready`. Without these files the renderer silently falls back to plainer generated materials, so do this before any render.
   Then run `~/venv_bpy/bin/python -I fetch_assets.py --check` and report its output: every texture set should say `ok`.
4. Check that Blender sees the GPU:
   ```
   cd existing/src
   ~/venv_bpy/bin/python -c "import bpy, blender_scene as bs; print(bpy.app.version_string, bs.use_gpu())"
   ```
   It must print `METAL`. If it prints `CPU`, stop and tell me the full output.
5. Test render: one panorama, small and quick, into a scratch folder, **not** `existing/tour/img`:
   ```
   cd existing/src
   time ~/venv_bpy/bin/python render_panos.py --only 441_1_07 --res 1536 --samples 16 --force --out /tmp/render_test
   ```
   The log must say `Cycles device: METAL`. Report the time and the size of `/tmp/render_test/441_1_07.jpg`, and open the image so I can look at it.
6. Time a full-size panorama: the same command with `--res 4096 --samples 64`. Report the time. From that, estimate how long the whole set would take
   (there are 124 panoramas).
7. Optional: install the Blender app too (`brew install --cask blender` if Homebrew is installed, otherwise from blender.org), and in
   Blender → Settings → System → Cycles Render Devices choose **Metal** and tick the GPU. The scripts don't need the app; it's only for looking at scenes.
8. Show the 3D walk-through locally to check it works on this Mac:
   `cd existing/walk3d && python3 -m http.server 8000`, then open http://localhost:8000/viewer.html in a browser. Stop the server when done.

**When I later say "render the tour"** (not now), run from `existing/src`, with the Mac plugged in:
```
caffeinate -i ~/venv_bpy/bin/python render_panos.py --res 4096 --samples 64 --force
```
It writes `existing/tour/img/<id>.jpg` and `<id>_s.jpg`. It renders one floor at a time, and a finished image is skipped if you run it again without `--force`.

**Finish** with a short report: what passed, the GPU check output, the test times, the time estimate for the full set, and anything that failed with its error.
