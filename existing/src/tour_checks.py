"""Layout rules from the owner's tour review, checked on the walk-through data (drawn frame: +x west, +y south, feet).

Called by export3d_441 and export3d_390 after each level is built; prints FINDINGS (separate from the exporters' PROBLEMS).
    python3 -I tour_checks.py            # check the committed walk3d/data_*.json without re-exporting

Rules (each one traces to a review note in tour/RESUME.md):
  ARM      no single-person armchairs anywhere
  BED      30 in. clear along the foot and every free long side of a bed (one long side may stand against a wall)
  DOOR3    3 ft clear of furniture in front of every doorway, both sides, and out of every swing
  HINGE    an open door leaf should lie against a wall, not stand across the way into the room
  FACE     a sofa faces the TV in its room and the TV faces the sofa; pieces with a back stand with the back to a wall
  COFFEE   sofa front to coffee table 14 to 21 in.
  BARN     a barn door slides over bare wall: no device, grille or furniture behind or in front of its panel
  REG      no supply register at a bed (within 1 ft of it, or a floor register under it); no floor register under furniture; no wall grille
           behind furniture (1 ft in front of it; tables and chairs, open underneath, are let off)
  WC       the toilet never stands across the room from the vanity (and its mirror)
  ROUTE    36 in. clear route from the living room to the kitchen, dining chairs pulled out
  KTABLE   no table or chairs in a kitchen
  LIGHT    the recessed lights are the electrical set's: none within 4 in. of a wall face, none over a refrigerator, range or tall cabinet
  EQUIP    equipment drawn at its table size (equipment.py): clear of walls and other fixtures, under the ceiling, 30 x 30 in. of service
           floor in front of every furnace and water heater (doors open), the panel's 30 in. x 36 in. working space clear
  STAIR    (check_stairs, on the stairways and the parts pano_stairs lays out for the renders and the viewer) the risers of each stair sum exactly
           to its floor-to-floor and each flight starts and ends on a floor or its landing (no gap, no lip); risers equal within a flight (3/16 in.);
           stair nose 3/4 to 1-1/4 in.; a continuous handrail on every flight, 34 to 38 in. over the nosings, returned to a wall or a newel at
           both ends; every bracket on a wall and under the rail; guards 36 in. with balusters less than 4 in. apart wherever a flight, landing or
           floor opening has an open side; no part floating; nothing inside a wall. Existing rise / run (accepted by the code official, owner
           Dec 2026), riser differences between flights, headroom under 6'-8" and clear widths are reported as notes, not findings.
"""
import json
import math
import os
import sys

import numpy as np
from shapely import contains_xy
from shapely.geometry import Point, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
VEC = {"x+": (1, 0), "x-": (-1, 0), "y+": (0, 1), "y-": (0, -1)}
OPP = {"x+": "x-", "x-": "x+", "y+": "y-", "y-": "y+"}
SOFT = ("rug", "pendant", "art")


def B(b, pad=0.0): return box(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
def ctr(b): return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def strip(b, side, d0, d1, inset=0.0):
    """A band beside side `side` of box b, from d0 to d1 ft out, shrunk by `inset` along the side."""
    x0, y0, x1, y1 = b
    if side == "x-": return box(x0 - d1, y0 + inset, x0 - d0, y1 - inset)
    if side == "x+": return box(x1 + d0, y0 + inset, x1 + d1, y1 - inset)
    if side == "y-": return box(x0 + inset, y0 - d1, x1 - inset, y0 - d0)
    return box(x0 + inset, y1 + d0, x1 - inset, y1 + d1)


def room_of(lv, p):
    best = None
    for r in lv["rooms"]:
        x0, y0, x1, y1 = r["rect"]
        if x0 - .05 <= p[0] <= x1 + .05 and y0 - .05 <= p[1] <= y1 + .05:
            a = (x1 - x0) * (y1 - y0)
            if best is None or a < best[0]: best = (a, r["name"].split(" (")[0])
    return best[1] if best else None


def leaf_box(o, hinge=None):
    """The open leaf (90 degrees) of a swing door as a thin box; hinge override 'lo'/'hi'. A barn door: its panel, slid open."""
    if o.get("panel") and hinge is None: return B(o["panel"])
    a0, a1, w, s = o["a0"], o["a1"], o["w"], o["swing"]
    hx = a0 if (hinge or o["hinge"]) == "lo" else a1
    wd = a1 - a0
    if o["axis"] == "h": return box(hx - .08, min(w, w + s * wd), hx + .08, max(w, w + s * wd))
    return box(min(w, w + s * wd), hx - .08, max(w, w + s * wd), hx + .08)


def hinge_backing(o, walls, hinge):
    """How far the open leaf stands from the wall behind it (on the side away from the opening), in ft, up to 8.
    Small = the leaf folds into a corner; large = it stands across the open floor (the way into the room)."""
    a0, a1, w, s = o["a0"], o["a1"], o["w"], o["swing"]
    wd = a1 - a0
    lo = (hinge == "lo")
    hx = a0 if lo else a1
    away = -1 if lo else 1
    r0, r1 = sorted((w + s * 0.4, w + s * (wd - 0.2)))
    d = 0.15
    while d < 8.0:
        q0, q1 = sorted((hx + away * (d - 0.1), hx + away * d))
        g = box(q0, r0, q1, r1) if o["axis"] == "h" else box(r0, q0, r1, q1)
        if g.intersection(walls).area > .25 * g.area: return d
        d += 0.1
    return 8.0


def parts(g): return [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]


def opening_strip(o, half):
    return box(o["a0"], o["w"] - half, o["a1"], o["w"] + half) if o["axis"] == "h" else box(o["w"] - half, o["a0"], o["w"] + half, o["a1"])


def check_level(bid, lv, walls, interior, devices=None):
    out = []
    lid = lv["id"]
    furn = [f for f in lv["furn"] if f["t"] not in SOFT]
    fx = [f for f in lv["fx"] if f["t"] not in ("panel",)]
    doors = [o for o in lv["doors"]]
    def add(rule, msg): out.append(f"{bid} {lid} {rule}: {msg}")

    # ARM
    for f in lv["furn"]:
        if f["t"] == "chair" and f.get("arm") and not f.get("accent"): add("ARM", f"armchair {f['box']} in {room_of(lv, ctr(f['box']))}")

    # KTABLE
    dining = [B(f["box"], 1.2) for f in lv["furn"] if f["t"] == "table" and f.get("dining")]     # a dining room table (open to the kitchen) is not a kitchen table
    for f in lv["furn"]:
        if f["t"] in ("table", "chair") and room_of(lv, ctr(f["box"])) == "Kitchen" and not f.get("dining") and not any(q.contains(B(f["box"])) for q in dining):
            add("KTABLE", f"{f['t']} {f['box']} in the kitchen")

    # DOOR3 (furniture only; rugs, art and pendants do not count)
    for o in doors:
        if o["kind"] == "open": continue                             # a cased opening (pantry): shelving just inside it is the point
        a0, a1, w = o["a0"], o["a1"], o["w"]
        dz = 2.0 if o["kind"] == "bifold" else 3.0                  # a closet bifold: its folded panels plus reach (2 ft); a door: 3 ft
        zones = [box(a0, w - dz, a1, w - .2), box(a0, w + .2, a1, w + dz)] if o["axis"] == "h" else [box(w - dz, a0, w - .2, a1), box(w + .2, a0, w + dz, a1)]
        near = opening_strip(o, .45)
        zones = [unary_union([q for q in parts(z.difference(walls.buffer(.03))) if q.intersects(near)]) for z in zones]   # stop at the first wall
        for f in furn:
            g = B(f["box"])
            if any(g.intersection(z).area > .05 for z in zones):
                add("DOOR3", f"{f['t']} {f['box']} within 3 ft of the doorway {o['axis']} {w} {a0}-{a1} ({room_of(lv, ctr(f['box']))})")

    # HINGE
    for o in doors:
        if o["kind"] in ("bifold", "entry", "open") or o.get("slide"): continue
        cur, alt = o["hinge"], ("hi" if o["hinge"] == "lo" else "lo")
        sc, sa = hinge_backing(o, walls, cur), hinge_backing(o, walls, alt)
        lf = leaf_box(o)
        hit = [f["t"] for f in furn + fx if B(f["box"]).intersection(lf).area > .02]
        mate = [p for p in doors if p is not o and p["kind"] not in ("bifold", "entry", "open") and p["axis"] == o["axis"] and abs(p["w"] - o["w"]) < .05
                and (abs(p["a1"] - o["a0"]) < .05 or abs(o["a1"] - p["a0"]) < .05)]
        if mate:                                                    # a double door: every leaf hinged on its outer jamb, both opening the same way
            want = "lo" if mate[0]["a0"] > o["a0"] else "hi"
            if cur != want or mate[0]["swing"] != o["swing"]:
                add("HINGE", f"double door {o['axis']} {o['w']} {o['a0']}-{o['a1']}: leaf hinged {cur}, swing {o['swing']} (outer jamb {want}, same swing as its mate {mate[0]['swing']})")
            if hit: add("HINGE", f"door {o['axis']} {o['w']} {o['a0']}-{o['a1']} open leaf hits {hit}")
            continue
        if sc > sa + 1.0: add("HINGE", f"door {o['axis']} {o['w']} {o['a0']}-{o['a1']} hinge {cur}: the open leaf stands {sc:.1f} ft off the wall behind it; hinged {alt} {sa:.1f} ft ({room_of(lv, ctr(lf.bounds))})")
        if hit: add("HINGE", f"door {o['axis']} {o['w']} {o['a0']}-{o['a1']} open leaf hits {hit}")

    # BED
    obst = [B(f["box"]) for f in furn] + [B(f["box"]) for f in fx if f["t"] != "bed"] + [leaf_box(o) for o in doors if o["kind"] not in ("bifold", "open")]
    for f in lv["fx"]:
        if f["t"] != "bed" or "BED" in f.get("ok", []): continue
        b = f["box"]; hd = f["head"]; foot = OPP[hd]
        long_sides = ("y-", "y+") if hd in ("x-", "x+") else ("x-", "x+")
        bad = []
        fs = strip(b, foot, 0.02, 2.5)
        for sd in long_sides:                                      # a long side on a wall: the foot walkway starts 7 in. off that wall (a pier in the corner does not block it)
            if strip(b, sd, 0.0, 0.35, 0.3).intersection(walls).area > .3 * strip(b, sd, 0.0, 0.35, 0.3).area:
                fs = fs.difference({"x-": box(b[0] - 9, -99, b[0] + .6, 99), "x+": box(b[2] - .6, -99, b[2] + 9, 99),
                                    "y-": box(-99, b[1] - 9, 99, b[1] + .6), "y+": box(-99, b[3] - .6, 99, b[3] + 9)}[sd])
        if fs.intersection(walls).area > .05 or any(fs.intersection(q).area > .05 for q in obst): bad.append("foot")
        against = 0
        for sd in long_sides:
            if strip(b, sd, 0.0, 0.35, 0.3).intersection(walls).area > .3 * strip(b, sd, 0.0, 0.35, 0.3).area: against += 1; continue
            ss = strip(b, sd, 0.02, 2.5)
            hb = B(b)                                              # leave out the nightstand zone at the head (1.6 ft)
            if hd == "x-": ss = ss.difference(box(b[0] - 1, -99, b[0] + 1.6, 99))
            if hd == "x+": ss = ss.difference(box(b[2] - 1.6, -99, b[2] + 1, 99))
            if hd == "y-": ss = ss.difference(box(-99, b[1] - 1, 99, b[1] + 1.6))
            if hd == "y+": ss = ss.difference(box(-99, b[3] - 1.6, 99, b[3] + 1))
            if ss.intersection(walls).area > .05 or any(ss.intersection(q).area > .05 for q in obst): bad.append(sd)
        if against > 1: bad.append("both long sides on walls")
        if bad: add("BED", f"bed {b} ({room_of(lv, ctr(b))}) short of 30 in. at {bad}")

    # FACE and COFFEE
    rooms_tv = {}
    for f in lv["furn"]:
        if f["t"] == "tv": rooms_tv.setdefault(room_of(lv, ctr(f["box"])), []).append(f)
    for f in lv["furn"]:
        if f["t"] == "sofa" and f.get("face"):
            rm = room_of(lv, ctr(f["box"])); c = ctr(f["box"]); v = VEC[f["face"]]
            for tv in rooms_tv.get(rm, []):
                t = ctr(tv["box"]); d = (t[0] - c[0], t[1] - c[1])
                if d[0] * v[0] + d[1] * v[1] <= 0: add("FACE", f"sofa {f['box']} faces {f['face']}, away from the TV {tv['box']}")
                tvv = VEC.get(tv.get("face") or "", (0, 0))
                if -(d[0] * tvv[0] + d[1] * tvv[1]) <= 0: add("FACE", f"TV {tv['box']} faces {tv.get('face')}, away from the sofa")
            for tb in lv["furn"]:
                if tb["t"] == "table" and tb.get("h", 9) < 2 and room_of(lv, ctr(tb["box"])) == rm:
                    fr = {"x-": f["box"][0], "x+": f["box"][2], "y-": f["box"][1], "y+": f["box"][3]}[f["face"]]
                    ne = {"x-": tb["box"][2], "x+": tb["box"][0], "y-": tb["box"][3], "y+": tb["box"][1]}[f["face"]]
                    gap = (fr - ne) if f["face"] in ("x-", "y-") else (ne - fr)
                    if not (1.15 <= gap <= 1.75): add("COFFEE", f"sofa {f['box']} to coffee table {tb['box']}: {gap * 12:.0f} in.")
        if f["t"] in ("tv", "dresser", "desk", "night", "shelf") and f.get("face"):
            bs = strip(f["box"], OPP[f["face"]], 0.0, 0.3, 0.1)
            if bs.intersection(walls).area < .4 * bs.area: add("FACE", f"{f['t']} {f['box']} faces {f['face']}: its back is not on a wall")

    # BARN: the wall a barn door slides over is bare (no switch, receptacle, grille or furniture behind or in front of the panel)
    for o in doors:
        if not o.get("panel"): continue
        pz = B(o["panel"], .12)
        for d in (devices or []):
            if d["k"] in ("S", "R", "GFCI", "REG", "RETL", "RETH", "T", "TSTAT") and pz.contains(Point(*d["p"])):
                add("BARN", f"{d['k']} at {d['p']} is behind the barn door panel {o['panel']}")
        for f in furn + fx:
            if B(f["box"]).intersection(B(o["panel"], .25)).area > .02: add("BARN", f"{f['t']} {f['box']} is in the barn door's slide path {o['panel']}")

    # REG
    for d in (devices or []):
        if d["k"] not in ("REG", "REGF", "REGL"): continue
        p = Point(*d["p"])
        for f in lv["fx"]:
            if f["t"] == "bed" and B(f["box"], 1.0 if d["k"] in ("REG", "REGL") else 0.0).contains(p):
                add("REG", f"{d['k']} at {d['p']} ({d.get('room', '')}) is at the bed {f['box']}")
            if f["t"] == "tub" and d["k"] in ("REGF", "REGL") and B(f["box"], 1.5).contains(p):     # owner, 21 Dec 2026: nothing low where you step out of a tub
                add("REG", f"{d['k']} at {d['p']} ({d.get('room', '')}) is where you step out of the tub {f['box']}")
        if d["k"] == "REGF":
            for f in furn:
                if B(f["box"]).contains(p): add("REG", f"floor register at {d['p']} ({d.get('room', '')}) is under the {f['t']} {f['box']}")
        else:                                                      # a wall grille: nothing tall stands in front of it (1 ft deep, its width)
            n, hw = d.get("n", [0, 0]), d.get("w", 1.0) / 2 + .1
            px, py = d["p"]
            face = box(*(px - hw if n[0] == 0 else min(px, px + n[0]), py - hw if n[1] == 0 else min(py, py + n[1]),
                         px + hw if n[0] == 0 else max(px, px + n[0]), py + hw if n[1] == 0 else max(py, py + n[1])))
            for f in furn:
                if f["t"] in ("rug", "art", "pendant", "plant", "table", "chair"): continue   # open underneath, or moved in use
                # 441 only (owner, 21 Dec 2026): A1-BR1's LOW grille is back under bedroom 1's window, in the knee space of the desk the owner
                # keeps at that window ("the desk isn't going to be blocking it; this is just for modeling"). Only that desk, only that grille.
                if (bid == "441" and lid == "1" and f["t"] == "desk" and d["k"] == "REGL" and d.get("room") == "Bedroom 1"): continue
                if B(f["box"]).intersection(face).area > .05: add("REG", f"wall register at {d['p']} ({d.get('room', '')}) is blocked by the {f['t']} {f['box']}")

    # WC
    for wc in [f for f in lv["fx"] if f["t"] == "wc"]:
        for vn in [f for f in lv["fx"] if f["t"] == "van"]:
            if room_of(lv, ctr(wc["box"])) != room_of(lv, ctr(vn["box"])): continue
            a, b_ = wc.get("back"), vn.get("back")
            if a and b_ and OPP[a] == b_: add("WC", f"toilet {wc['box']} across the room from the vanity {vn['box']} ({room_of(lv, ctr(wc['box']))})")

    # ROUTE
    names = [r["name"] for r in lv["rooms"]]
    liv = next((r for r in lv["rooms"] if r["name"].startswith("Living") and not r["small"]), None)
    kit = next((r for r in lv["rooms"] if r["name"] == "Kitchen"), None)
    if liv and kit:
        solid = [B(f["box"]) for f in lv["fx"] if f["t"] != "panel"]
        sol_f = []
        for f in furn:
            b = list(f["box"])
            if f["t"] == "chair" and f.get("face") and not f.get("arm"):      # pull every side chair out 1 ft, away from its table
                k = OPP[f["face"]]
                if k == "x-": b[0] -= 1.0
                if k == "x+": b[2] += 1.0
                if k == "y-": b[1] -= 1.0
                if k == "y+": b[3] += 1.0
            sol_f.append(B(b))
        block = unary_union([walls] + solid + sol_f + [leaf_box(o) for o in doors if o["kind"] not in ("bifold", "open")]).buffer(1.45)
        free = interior.difference(block)
        cell = .25
        minx, miny, maxx, maxy = interior.bounds
        nx, ny = int(math.ceil((maxx - minx) / cell)), int(math.ceil((maxy - miny) / cell))
        XX, YY = np.meshgrid(minx + (np.arange(nx) + .5) * cell, miny + (np.arange(ny) + .5) * cell)
        grid = contains_xy(free, XX, YY)
        def cells(r):
            x0, y0, x1, y1 = r["rect"]; return (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1) & grid
        src = np.argwhere(cells(liv))
        if len(src) == 0: add("ROUTE", "no 36 in. standing room in the living room")
        else:
            seen = np.zeros_like(grid); st = [tuple(src[len(src) // 2])]; seen[st[0]] = True
            for s in src: seen[tuple(s)] = True; st.append(tuple(s))
            while st:
                a, b_ = st.pop()
                for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    na, nb = a + da, b_ + db
                    if 0 <= na < ny and 0 <= nb < nx and grid[na, nb] and not seen[na, nb]: seen[na, nb] = True; st.append((na, nb))
            if not (seen & cells(kit)).any(): add("ROUTE", f"no 36 in. route from {liv['name']} to the kitchen with the dining chairs pulled out")

    # LIGHT
    tall = [B(f["box"], -.05) for f in lv["fx"] if f["t"] in ("ref", "range", "tfill", "pantry", "tall")]
    for c in lv.get("cans", []):
        p = Point(c[0], c[1])
        if walls.distance(p) < .33: add("LIGHT", f"{c[2] if len(c) > 2 else 'can'} at {c[:2]} is within 4 in. of a wall ({room_of(lv, c[:2])})")
        if any(q.contains(p) for q in tall): add("LIGHT", f"{c[2] if len(c) > 2 else 'can'} at {c[:2]} is over a refrigerator, range or tall cabinet ({room_of(lv, c[:2])})")
        if (len(c) < 3 or c[2] not in ("FL", "R6W")) and any(B(f["box"], -.05).contains(p) for f in lv["fx"] if f["t"] in ("tub", "shower")):
            add("LIGHT", f"{c[2] if len(c) > 2 else 'can'} at {c[:2]} is over the tub / shower: a wet-listed trim, or move it ({room_of(lv, c[:2])})")
        rn = room_of(lv, c[:2]) or ""
        if any(w in rn for w in ("Closet", "closet", "Pantry", "CHASE", "Chase")): add("LIGHT", f"{c[2] if len(c) > 2 else 'can'} at {c[:2]} is in {rn} (no closet lights)")
    # EQUIP
    opens = unary_union([opening_strip(o, .5) for o in doors]) if doors else None
    wl = walls.difference(opens) if opens is not None else walls
    for f in lv["fx"]:
        e = f.get("eq")
        if not e: continue
        g = B(f["box"]); tag = e["tag"]
        if e["kind"] in ("panel", "fd"): pass
        else:
            if g.buffer(-.02).intersection(walls).area > .005: add("EQUIP", f"{tag} {f['box']} runs into a wall")
            for o in lv["fx"]:
                if o is f or o["t"] in ("panel", "fd") or (o["box"][2] - o["box"][0]) < .05 or (o["box"][3] - o["box"][1]) < .05: continue
                if g.buffer(-.02).intersection(B(o["box"])).area > .005: add("EQUIP", f"{tag} {f['box']} overlaps {o['t']} {o['box']}")
            top = e["H"] + (e.get("plat") or 0) + (e.get("coil") or 0) if e["kind"] == "furnace" else e["H"] + (e.get("stand") or 0) * (e["kind"] == "dh")
            if top > lv["h"] - .25: add("EQUIP", f"{tag} is {top:.2f} ft tall: less than 3 in. under the {lv['h']} ft ceiling")
        if e["kind"] in ("furnace", "wh") and e.get("front"):
            x0, y0, x1, y1 = f["box"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; k = e["front"]
            blk = unary_union([wl] + [B(o["box"]) for o in lv["fx"] if o is not f and o["t"] not in ("panel", "fd")] + [B(o["box"]) for o in furn])
            best = 9.0
            for sh in np.arange(-1.25, 1.26, .125):                  # the 30 in. square may sit anywhere along the front, as long as it still faces the unit
                c2 = (cx + sh, cy) if k[0] == "y" else (cx, cy + sh)
                sv = {"x-": box(x0 - 2.5, c2[1] - 1.25, x0 - .02, c2[1] + 1.25), "x+": box(x1 + .02, c2[1] - 1.25, x1 + 2.5, c2[1] + 1.25),
                      "y-": box(c2[0] - 1.25, y0 - 2.5, c2[0] + 1.25, y0 - .02), "y+": box(c2[0] - 1.25, y1 + .02, c2[0] + 1.25, y1 + 2.5)}[k]
                face = (y1 - y0) if k[0] == "x" else (x1 - x0)
                if abs(sh) > max(.0, 1.25 - face / 2 + .5): continue
                best = min(best, sv.intersection(blk).area)
            if best > .1: add("EQUIP", f"{tag}: no clear 30 x 30 in. service space in front ({k}); least blocked {best:.2f} sq ft")
        if e["kind"] == "panel":
            x0, y0, x1, y1 = f["box"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ws = [box(cx - 1.25, y0 + .05, cx + 1.25, y0 + 3.0), box(cx - 1.25, y0 - 3.0, cx + 1.25, y0 - .05)] if (x1 - x0) > (y1 - y0) else \
                 [box(x0 + .05, cy - 1.25, x0 + 3.0, cy + 1.25), box(x0 - 3.0, cy - 1.25, x0 - .05, cy + 1.25)]
            room_side = max(ws, key=lambda q: q.intersection(interior).area)
            blk = unary_union([B(o["box"]) for o in lv["fx"] if o is not f and o["t"] not in ("fd",)] + [B(o["box"]) for o in furn])
            if room_side.intersection(blk).area > .05: add("EQUIP", f"{tag}: its 30 in. x 36 in. working space is blocked")

    for r in lv["rooms"]:                                           # every room you stand in has a light of the set (closets and chases: none, owner)
        nm = r["name"]
        if any(w in nm for w in ("Closet", "closet", "Pantry", "Wardrobe", "CHASE", "Chase", "Stair")): continue
        x0, y0, x1, y1 = r["rect"]
        if (x1 - x0) * (y1 - y0) < 12: continue
        pts = [c[:2] for c in lv.get("cans", [])] + [[w_["p"][0] + w_["n"][0] * .3, w_["p"][1] + w_["n"][1] * .3] for w_ in lv.get("wlights", [])]   # wall lights: the room they face
        if not any(x0 <= c[0] <= x1 and y0 <= c[1] <= y1 for c in pts) and not any(room_of(lv, c) == nm.split(" (")[0] for c in pts):
            add("LIGHT", f"no light of the electrical set in {nm} {[round(v, 2) for v in r['rect']]}")
    return out


def check_stairs(bid, data, lay=None):
    """STAIR: returns (findings, notes)."""
    if HERE not in sys.path: sys.path.insert(0, HERE)
    import pano_stairs as PS
    lay = lay or PS.layout(data)
    Wd = lay.get("_world") or PS.World(data); SP = PS.SPEC
    out, notes = [], []
    def add(m): out.append(f"{bid} STAIR: {m}")
    def note(m): notes.append(f"{bid} STAIR: {m}")
    acc = "existing, accepted by the code official (owner, Dec 2026)"
    ev = [lv.get("elev", 0.0) for lv in data["levels"]]
    def ftin(v): i = round(v * 12 * 16) / 16; return f"{int(i // 12)}'-{i % 12:g}\""
    for k, sw in enumerate(data.get("stairways", [])):
        F = [f for f in Wd.flights if f.sw == k]; nm = sw["name"]
        tot = sum(f.n for f in F); f2f = ev[sw["hi"]] - ev[sw["lo"]]
        if abs(F[0].z0 - ev[sw["lo"]]) > 0.01 or abs(F[-1].z1 - ev[sw["hi"]]) > 0.01: add(f"{nm}: starts at {F[0].z0:.2f} / ends at {F[-1].z1:.2f}, floors at {ev[sw['lo']]:.2f} / {ev[sw['hi']]:.2f}")
        rs = sum(f.r * f.n for f in F)
        if abs(rs - f2f) > 1 / 96: add(f"{nm}: {tot} risers sum to {rs * 12:.2f} in., floor to floor is {f2f * 12:.2f} in.")
        for a, b_ in zip(F, F[1:]):
            ld = [q for q in sw["landings"] if abs(q["z"] - a.z1) < 0.01]
            if abs(a.z1 - b_.z0) > 0.01 or not ld: add(f"{nm}: flight {a.k + 1} ends at {a.z1:.2f}, flight {b_.k + 1} starts at {b_.z0:.2f}, landing {[q['z'] for q in sw['landings']]}")
            for f_, s_ in ((a, a.L), (b_, 0.0)):                      # each end on the landing's edge (in plan)
                m = f_.P(s_, f_.W / 2)
                if ld and not any(q["box"][0] - 0.03 <= m[0] <= q["box"][2] + 0.03 and q["box"][1] - 0.03 <= m[1] <= q["box"][3] + 0.03 for q in ld): add(f"{nm}: flight {f_.k + 1} does not meet its landing at {m.round(2).tolist()}")
        r_in = [f.r * 12 for f in F]; t_in = [f.g * 12 for f in F]
        for f in F:
            if f.r * 12 > 7.75 + 0.01 or f.g * 12 < 10 - 0.01:
                note(f"{nm}, flight {f.k + 1} ({f.n} risers): riser {f.r * 12:.2f} in., tread {f.g * 12:.2f} in. (new work 7-3/4 in. max / 10 in. min): {acc}")
        if max(r_in) - min(r_in) > 3 / 16 + 1e-6: note(f"{nm}: risers {', '.join(f'{v:.2f}' for v in r_in)} in. differ by {max(r_in) - min(r_in):.2f} in. between flights (each flight is uniform): {acc}")
        if max(t_in) - min(t_in) > 3 / 16 + 1e-6: note(f"{nm}: treads {', '.join(f'{v:.2f}' for v in t_in)} in. differ between flights (each flight is uniform): {acc}")
        for f in F:
            clear = f.W * 12 - 2 * SP["skirt_t"] * 12 - (SP["rail_d"] + SP["rail_wall"]) * 12
            if clear < 31.5: note(f"{nm}, flight {f.k + 1}: {f.W * 12:.1f} in. wide, {clear:.1f} in. clear past the skirts and the handrail (new work 31-1/2 in. min): existing width (the code official's OK covers the stairs as they are; confirm it includes the width)")
    if not (0.75 * PS.IN - 1e-9 <= SP["nose"] <= 1.25 * PS.IN + 1e-9): add(f"stair nose projects {SP['nose'] * 12:.2f} in. (3/4 to 1-1/4 in.)")
    # rails, brackets, balusters, guards
    for fl in lay["flights"]:
        f = next(x for x in Wd.flights if x.sw == fl["sw"] and x.k == fl["k"]); tag = f"{data['stairways'][f.sw]['name']}, flight {f.k + 1}"
        if not fl.get("rail"): add(f"{tag}: no handrail"); continue
        pts = np.array(fl["rail"]["pts"])
        for i_, p in enumerate(pts):
            if i_ in (0, len(pts) - 1): continue                          # (a return's end meets the wall)
            s, c = f.sc(p[0], p[1]); top = p[2] + PS.RAIL_R - f.nose(min(max(s, 0), f.L))
            if not (34 / 12 - 1e-6 <= top <= 38 / 12 + 1e-6): add(f"{tag}: rail {top * 12:.1f} in. over the nosings at {p[:2].round(2).tolist()} (34 to 38 in.)"); break
            if Wd.wall_at(p[0], p[1], p[2]): add(f"{tag}: the rail runs into a wall at {p.round(2).tolist()}"); break
        s0 = min(f.sc(p[0], p[1])[0] for p in pts); s1 = max(f.sc(p[0], p[1])[0] for p in pts)
        if s0 > 0.05 or s1 < f.L - 0.05: add(f"{tag}: the rail runs only from {s0:.2f} to {s1:.2f} ft of {f.L:.2f}")
        def to_rail(q):                                                   # distance from a point to the rail's centre line
            q = np.array(q, float); best = 9.0
            for a_, b2 in zip(pts, pts[1:]):
                ab = b2 - a_; t = np.clip((q - a_) @ ab / max(ab @ ab, 1e-12), 0, 1); best = min(best, float(np.linalg.norm(a_ + ab * t - q)))
            return best
        for b in fl.get("brackets", []):                                  # each bracket: its plate on a wall (or the knee wall), its arm up under the rail
            w, n = np.array(b["wall"]), np.array(b["n"])
            behind = w - n * 0.04
            on_knee = any(ka <= f.sc(*w)[0] <= kb and abs(f.sc(*w)[1] - (0 if fl["rail_side"] == 0 else f.W)) < 0.05 for ka, kb, _ in fl.get("knees", []))
            if not (Wd.wall_at(behind[0], behind[1], b["p"][2]) or on_knee): add(f"{tag}: bracket at {w.round(2).tolist()} is not on a wall"); continue
            if to_rail(b["top"]) > PS.RAIL_R + 0.03: add(f"{tag}: bracket at {w.round(2).tolist()} does not reach the rail ({to_rail(b['top']) * 12:.1f} in. off)")
        for e_, q in (("bottom", pts[0]), ("top", pts[-1])):              # the rail's ends: returned into a wall, onto a newel, or on into the next flight's rail
            if any(np.linalg.norm(np.array(lk["pts"][-1 if e_ == "bottom" else 0]) - q) < 0.02 and (lk["sw"], lk["b" if e_ == "bottom" else "a"]) == (f.sw, f.k)
                   for lk in lay.get("links", [])): continue
            on_wall = any(Wd.wall_at(q[0] + dx, q[1] + dy, q[2]) for dx, dy in ((0.06, 0), (-0.06, 0), (0, 0.06), (0, -0.06)))
            sq, cq = f.sc(q[0], q[1])
            on_wall = on_wall or any(ka - 0.05 <= sq <= kb + 0.05 and abs(cq - (0 if fl["rail_side"] == 0 else f.W)) < 0.05 for ka, kb, _ in fl.get("knees", []))
            on_newel = any(abs(q[0] - nw[0]) < SP["newel"] / 2 + 0.08 and abs(q[1] - nw[1]) < SP["newel"] / 2 + 0.08 and nw[2] - 0.05 <= q[2] <= nw[3] + 0.05 for nw in fl.get("newels", []))
            if not (on_wall or on_newel): add(f"{tag}: the rail's {e_} end at {q.round(2).tolist()} stops in the air (no wall, no newel)")
        if len(fl.get("brackets", [])) + len(fl.get("balusters", [])) + len(fl.get("newels", [])) < 2: add(f"{tag}: the rail has fewer than two supports")
        for nw in fl.get("newels", []):                                   # newels stand on a floor, landing or tread
            sb = Wd.surface_below(nw[0], nw[1], nw[2] + 0.05)
            if sb is None or abs(sb - nw[2]) > 0.05: add(f"{tag}: newel at {[round(v, 2) for v in nw[:2]]} does not stand on a floor or tread")
        bal = sorted(fl.get("balusters", []), key=lambda q: f.sc(q[0], q[1])[0])
        for q in bal:                                                     # balusters: on a tread, up to the rail
            s_, c_ = f.sc(q[0], q[1])
            if not (-0.01 <= s_ <= f.L + 0.01 and -0.01 <= c_ <= f.W + 0.01) or abs(f.tread(s_) - q[2]) > 0.03: add(f"{tag}: baluster at {[round(v, 2) for v in q[:2]]} is not on a tread"); continue
            if to_rail([q[0], q[1], q[3] + PS.RAIL_R]) > PS.RAIL_R + 0.05: add(f"{tag}: baluster at {[round(v, 2) for v in q[:2]]} does not reach the rail")
        for q1, q2 in zip(bal, bal[1:]):
            gap = math.hypot(q2[0] - q1[0], q2[1] - q1[1]) - SP["bal"]
            if 4 / 12 < gap < 1.0: add(f"{tag}: {gap * 12:.1f} in. between balusters at {[round(v, 2) for v in q1[:2]]}")
        if not f.guard:                                                    # the code official's acceptance (owner, 21 Dec 2026): reported, not a finding
            op = [(a_, b_) for sd in fl["sides"] for a_, b_, k_ in sd["runs"] if k_ == "open"]
            note(f"{tag}: no guard on an open side, per the code official (owner, Dec 2026); " + (f"open along s {', '.join(f'{a_:.1f}-{b_:.1f}' for a_, b_ in op)} ft: closed stringer, no balusters"
                 if op else "both sides of this flight are walls in the drawings, so nothing is open; the handrail is on the wall"))
    for lk in lay.get("links", []):                                       # the rail carried through a landing turn: clear of walls, 34 to 38 in. over the landing at its ends
        nm = data["stairways"][lk["sw"]]["name"]
        for q in lk["pts"][1:-1]:
            if any(Wd.wall_at(q[0] + dx, q[1] + dy, q[2]) for dx, dy in ((0, 0), (PS.RAIL_R + 0.02, 0), (-PS.RAIL_R - 0.02, 0), (0, PS.RAIL_R + 0.02), (0, -PS.RAIL_R - 0.02))):
                add(f"{nm}: the rail through the landing turn runs into a wall at {[round(v, 2) for v in q]}"); break
        fa = next(x for x in Wd.flights if x.sw == lk["sw"] and x.k == lk["a"]); fb = next(x for x in Wd.flights if x.sw == lk["sw"] and x.k == lk["b"])
        for q, ff, s_ in ((lk["pts"][0], fa, fa.L), (lk["pts"][-1], fb, 0.0)):
            top = q[2] + PS.RAIL_R - ff.nose(s_)
            if not (34 / 12 - 1e-6 <= top <= 38 / 12 + 1e-6): add(f"{nm}: the rail through the landing turn is {top * 12:.1f} in. over the nosing at {[round(v, 2) for v in q[:2]]}")
    for g in lay["guards"]:
        if g["h"] < 36 / 12 - 1e-6: add(f"level {g['level']}: guard {g['h'] * 12:.0f} in. high at {g['a']}")
    for g in lay.get("guard_log", []):                                    # every floor opening's edge: closed by a wall, a stair's arrival / knee wall, or guarded
        if g["why"].get("guard") and not any(q["level"] == g["level"] for q in lay["guards"]): add(f"level {g['level']}: opening edge {g['a']}-{g['b']} is open with no guard")
    if lay.get("guard_log"):
        tot = {}
        for g in lay["guard_log"]:
            for k_, v in g["why"].items(): tot[k_] = tot.get(k_, 0) + v
        note(f"floor openings' edges (0.1 ft samples): {tot}; 'no floor beside' = the closed space under the attic stair's landing and lower flight, or a slot under 5 in. behind an attic wall")
    # nothing floating: every part touches a wall, a floor / landing / tread, or a part that does
    P = [p for p in lay["parts"]]
    lo = []; hi = []
    for p in P:
        if p["t"] == "box": b = p["b"]; lo.append(b[:3]); hi.append(b[3:])
        elif p["t"] == "tube": a = np.array(p["pts"]); lo.append(list(a.min(0) - p["r"])); hi.append(list(a.max(0) + p["r"]))
        else:
            o, u, v = np.array(p["o"]), np.array(p["u"]), np.array(p["v"]); Q = []
            for s_, z_ in p["p"]:
                for c_ in p["c"]: Q.append(list(o + u * s_ + v * c_) + [z_])
            Q = np.array(Q); lo.append(list(Q.min(0))); hi.append(list(Q.max(0)))
    lo = np.array(lo); hi = np.array(hi); n_ = len(P); tol = 0.03
    grounded = np.zeros(n_, bool)
    for i in range(n_):
        cx, cy = (lo[i][0] + hi[i][0]) / 2, (lo[i][1] + hi[i][1]) / 2
        sb = Wd.surface_below(cx, cy, lo[i][2] + 0.05)
        if sb is not None and abs(sb - lo[i][2]) < 0.08: grounded[i] = True; continue
        for (x, y) in ((lo[i][0] - tol, cy), (hi[i][0] + tol, cy), (cx, lo[i][1] - tol), (cx, hi[i][1] + tol)):
            if Wd.wall_at(x, y, (lo[i][2] + hi[i][2]) / 2, skip_stairs=False): grounded[i] = True; break
    par = list(range(n_))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i in range(n_):
        t = np.all(lo[i] - tol <= hi, axis=1) & np.all(hi[i] + tol >= lo, axis=1)
        for j in np.nonzero(t)[0]:
            if j > i: par[find(i)] = find(int(j))
    comp = {}
    for i in range(n_): comp.setdefault(find(i), []).append(i)
    for cmp in comp.values():
        if not any(grounded[i] for i in cmp):
            i = cmp[0]; add(f"floating: {P[i].get('tag')} ({len(cmp)} parts) at {np.round(lo[i], 2).tolist()}")
    # headroom, from the nosing line over the walking width (the handrail zone left out) and over each landing
    bulk = data.get("bulkheads", [])
    for F in Wd.flights:
        tag = f"{data['stairways'][F.sw]['name']}, flight {F.k + 1}"
        pr = [p for p in PS.headroom(Wd, F) if p["clear"] is not None]
        bad = [p for p in pr if p["clear"] < SP["headroom"] - 1e-6]
        if bad:
            m = min(bad, key=lambda p: p["clear"])
            cl = []
            for p in pr:                                                  # the same on the flight's centre line (where a person walks)
                q = F.P(p["s"], F.W / 2); ob = Wd.obstruction(q[0], q[1], p["zn"], own=F)
                if ob is not None: cl.append((ob - p["zn"], [round(float(v), 2) for v in q]))
            cm = min(cl) if cl else None
            note(f"{tag}: headroom {ftin(m['clear'])} at {[round(v, 2) for v in m['at']]} (6'-8\" min; {len(bad)} of {len(pr)} points along the flight, worst over its width"
                 + (f"; on the centre line {ftin(cm[0])} at {cm[1]}" if cm else "") + f"; a flight above taken up to {max(x.soffit for x in Wd.flights) * 12:.1f} in. deep under its nosing line, a landing {SP['landing_t'] * 12:.0f} in.)"
                 "; to verify on site")
        for bk in bulk:                                             # the bulkhead the tour assumes: report the drawn flat ceiling under it
            x0, y0, x1, y1 = bk["box"]
            ss = [s_ for s_ in np.arange(0.0, F.L + 1e-9, 0.1) if x0 - 1e-6 <= F.P(s_, F.W / 2)[0] <= x1 + 1e-6 and y0 - 1e-6 <= F.P(s_, F.W / 2)[1] <= y1 + 1e-6]
            if not ss: continue
            li = max(i for i, e_ in enumerate(ev) if e_ <= F.z0 + 0.01); zc = ev[li] + data["levels"][li]["h"]
            worst = min(zc - F.nose(s_) for s_ in ss)
            note(f"{tag}: under the drawn flat ceiling ({ftin(data['levels'][li]['h'])} over the floor) the headroom drops to {ftin(worst)} at the top; the drawings "
                 f"mention a stair bulkhead with shelves on it in the attic but give no height: the tour ASSUMES "
                 + (f"a sloped soffit {ftin(bk['clear'])} over the nosing line, from the hall ceiling up to {ftin(bk['z'] - F.z1)} over the landing (6'-8\" over the top nosing)"
                    if "over" in bk else f"its lid {ftin(bk['z'] - F.z1)} over the landing (6'-8\" over the top nosing)") + ": measure it")
    for q in Wd.landings:
        hm = PS.landing_headroom(Wd, q)
        if hm and hm[0] < SP["headroom"] - 1e-6: note(f"{data['stairways'][q['sw']]['name']}: landing headroom {ftin(hm[0])} at {[round(v, 2) for v in hm[1]]} (6'-8\" min); to verify on site")
    return out, notes


def run_saved():
    tot = []
    for bid in ("441", "390"):
        d = json.load(open(os.path.join(HERE, "..", "walk3d", f"data_{bid}.json")))
        dv = json.load(open(os.path.join(HERE, "..", "walk3d", f"devices_{bid}.json")))["levels"]
        for i, lv in enumerate(d["levels"]):
            from shapely.geometry import Polygon
            walls = unary_union([Polygon(p["r"][0], p["r"][1:]) for p in lv["pieces"] if p["z0"] <= 0.01 and p["z1"] >= 6.6]).buffer(0)
            interior = Polygon(lv["floor"][0], lv["floor"][1:])
            tot += check_level(bid, lv, walls, interior, dv[i] if i < len(dv) else None)
        if d.get("stairways"):
            f, n = check_stairs(bid, d); tot += f
            for x in n: print("note:", x)
    return tot


if __name__ == "__main__":
    f = run_saved()
    for x in f: print(x)
    from collections import Counter
    print("FINDINGS:", len(f), dict(Counter(x.split()[2].rstrip(":") for x in f)))
