"""441 Baird St: the proposed (after the gut) layout as 3D walk-through data -> ../walk3d/data_441.json

Reads the same geometry model the construction sets draw from (b441_draft / b441_cg), cuts the door, bifold, entrance and window openings out of
the walls, places furniture (improvised, then checked: nothing on a wall, a door swing, a fixture or another piece), builds a walking grid and
flood-fills it from the entrance so every room is proved reachable.

Frame (as the sheets): +x west, +y south, x = 0 is the east wall.  The viewer maps  X = -x, Z = y, Y = up  (a proper, un-mirrored map: east is +X,
south is +Z).  Run from existing/src:  python3 export3d_441.py
"""
import json
import math
import os
import sys

import numpy as np
from shapely import contains_xy
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_cg as cg  # noqa: E402
import b441_draft as d  # noqa: E402
import equipment  # noqa: E402
import tub_access  # noqa: E402
import tour_checks  # noqa: E402

T = d.T
DOOR_H = 6.67           # 6'-8" door head
SILL, HEAD = 2.6, 6.5   # window sill and head (ASSUMED: the scan gives widths only)
CELL = .25              # walking grid (ft)
RAD = .7                # how close to anything the walker may come (ft)
TILE_ROOMS = ("Bath", "Mech")


def rnd(v, n=3):
    return round(float(v), n)


def rings(g):
    out = []
    for p in (g.geoms if hasattr(g, "geoms") else [g]):
        if p.is_empty or p.area < 1e-4 or p.geom_type != "Polygon": continue
        out.append([[[rnd(x), rnd(y)] for x, y in list(p.exterior.coords)[:-1]]] +
                   [[[rnd(x), rnd(y)] for x, y in list(i.coords)[:-1]] for i in p.interiors])
    return out


def opening_box(axis, w, a0, a1, half=.2):
    return box(a0, w - half, a1, w + half) if axis == "h" else box(w - half, a0, w + half, a1)


def level(fl, h, label, entrance):
    L = d.basement() if fl == "B" else d.flat(fl)
    shell = Polygon(d.SHELL[fl])
    interior = shell.buffer(-T, join_style=2)                        # the clear floor: inside the shell walls
    wl = cg.layout_walls(fl)
    if fl == "B": L, wl = basement_approved(L, wl)
    walls = unary_union(wl)
    door_ops = []
    for dr in L["doors"]:
        axis, w, a0, a1 = dr[0], dr[1], dr[2], dr[3]
        door_ops.append(dict(axis=axis, w=rnd(w), a0=rnd(a0), a1=rnd(a1), hinge=dr[4], swing=dr[5], kind="entry" if (w < .3 or w > 29.7) else "door"))
    for o in door_ops:                                              # the storage door: the drawings swing it OUT into the kitchen, beside the fridge; the model swings it INTO the storage room (owner to confirm)
        if fl == "B" and o["axis"] == "v" and abs(o["w"] - 12.565) < .01 and abs(o["a0"] - 18.0) < .01:
            o["swing"], o["hinge"] = 1, "lo"
    for o in door_ops:                                              # owner's tour review: Bedroom 1's hall door hinged on the north jamb, so the open leaf folds into the
        if fl in ("1", "2") and o["axis"] == "v" and abs(o["w"] - 12.565) < .01 and abs(o["a0"] - 16.8) < .01:   # passage's dead corner instead of standing across the way into the room
            o["hinge"] = "lo"
    for b in L["bifolds"]:
        a1 = b[3]
        if fl in ("1", "2") and b[0] == "v" and abs(b[1] - 12.565) < .01 and abs(b[2] - 21.0) < .01: a1 = 26.0   # wardrobe: 5 ft opening, so the desk fits the corner
        door_ops.append(dict(axis=b[0], w=rnd(b[1]), a0=rnd(b[2]), a1=rnd(a1), hinge="lo", swing=0, kind="bifold"))
    win_ops = [dict(axis=w[1], w=rnd(w[2]), a0=rnd(w[3]), a1=rnd(w[4]), z0=SILL, z1=HEAD) for w in L["windows"]]
    cuts = [opening_box(o["axis"], o["w"], o["a0"], o["a1"]) for o in door_ops + win_ops]
    full = walls.difference(unary_union(cuts))
    pieces = [dict(z0=0, z1=h, r=r) for r in rings(full)]
    for o in door_ops:                                              # head over each door
        g = walls.intersection(opening_box(o["axis"], o["w"], o["a0"], o["a1"]))
        if not g.is_empty: pieces += [dict(z0=DOOR_H, z1=h, r=r) for r in rings(g)]
    for o in win_ops:                                               # sill and head at each window
        g = walls.intersection(opening_box(o["axis"], o["w"], o["a0"], o["a1"]))
        if not g.is_empty:
            pieces += [dict(z0=0, z1=SILL, r=r) for r in rings(g)] + [dict(z0=HEAD, z1=h, r=r) for r in rings(g)]
    sill_g = unary_union([walls.intersection(opening_box(o["axis"], o["w"], o["a0"], o["a1"])) for o in win_ops])
    base = rings(unary_union([full, sill_g]).buffer(.035, join_style=2))                  # baseboard footprint (0.5 ft high)
    rooms = []
    for name, rect, kind, extra in L["rooms"]:
        nm = name.replace("\n", " ").strip() or "Laundry closet"
        nm = nm.split(" (")[0]
        rooms.append(dict(name=nm, rect=[rnd(v) for v in rect], floor="tile" if nm.startswith(TILE_ROOMS) else "oak", small=kind == "small"))
    fx = []
    for f in L["fx"]:
        t = f[0]
        if t == "wc":
            x, y = f[1], f[2]; fx.append(dict(t="wc", box=[rnd(x - .75), rnd(y), rnd(x + .75), rnd(y + 2.3)]))
        elif t == "van":
            fx.append(dict(t="van", box=[rnd(v) for v in f[1:5]], sinks=[rnd(v) for v in (f[5] if len(f) > 5 else [(f[1] + f[3]) / 2])]))
        elif t == "panel":
            fx.append(dict(t="panel", box=[rnd(v) for v in f[1:5]], label=f[5], clear=[rnd(v) for v in f[6]]))
        elif t == "wh":
            fx.append(dict(t="wh", box=[rnd(f[1] - .8), rnd(f[2] - .8), rnd(f[1] + .8), rnd(f[2] + .8)]))
        elif t == "bed":
            head = "x-" if (fl != "B" and f[1] > 10) else "y+"           # bed 2: head to its x-min wall; bed 1 and the basement bed: head to the south wall
            bx = [rnd(v) for v in f[1:5]]
            if fl != "B" and head == "y+": bx = [.333, bx[1], rnd(.333 + bx[2] - bx[0]), bx[3]]                 # owner's review: bed 1 flush on the west wall (30 in. on its free side)
            if fl != "B" and head == "x-": bx = [bx[0], rnd(29.617 - (bx[3] - bx[1])), bx[2], 29.617]          # bed 2: long side flush on the south (window) wall
            fx.append(dict(t="bed", box=bx, head=head))
        else:
            fx.append(dict(t=t, box=[rnd(v) for v in f[1:5]], tag=f[5] if len(f) > 5 and isinstance(f[5], str) else ""))
    if fl in ("1", "2"):                                            # the risers' corner between the heater and the furnace (b441_mr.CHASE): OPEN (owner,
        fx.append(dict(t="risers", box=[rnd(v) for v in d.MCHASE], tag="", pipes=closet_pipes(fl, h)))   # 11 Dec 2026): the pipes stand exposed, straight up and down
    for f_ in fx:                                                   # which side of a fixture is against a wall (its back)
        b = f_["box"]; strips = {"x-": box(b[0] - .2, b[1] + .1, b[0] - .02, b[3] - .1), "x+": box(b[2] + .02, b[1] + .1, b[2] + .2, b[3] - .1),
                                 "y-": box(b[0] + .1, b[1] - .2, b[2] - .1, b[1] - .02), "y+": box(b[0] + .1, b[3] + .02, b[2] - .1, b[3] + .2)}
        sc = {k: v.intersection(walls).area / v.area for k, v in strips.items()}; k = max(sc, key=sc.get)
        f_["back"] = k if sc[k] > .5 else None
    fx = kitchen_std(fl, fx)
    fx, eqn = equipment.attach("441", fl, fx, walls.difference(unary_union([opening_box(o["axis"], o["w"], o["a0"], o["a1"]) for o in door_ops])), interior); FINDINGS.extend(f"441 {fl} EQUIP: {n}" for n in eqn)   # real sizes from the M / P / E schedules
    furn = furniture(fl)
    FINDINGS.extend(f"TUB-AP {n}" for n in tub_access.attach("441", fl, fx, furn, walls, interior, rooms))     # access panel at every tub mixer
    cans = lights(fl, interior)
    walls_nav = walls.difference(unary_union([opening_box(o["axis"], o["w"], o["a0"], o["a1"]) for o in door_ops]))   # windows stay solid, doors are open
    return dict(id=fl, label=label, h=h, shell=rings(shell)[0], floor=rings(interior)[0], pieces=pieces, windows=win_ops,
                doors=door_ops, rooms=rooms, fx=fx, furn=furn, entrance=entrance, base=base, cans=cans, exposed=(fl == "B"),
                ground=None if fl == "B" else (-4.5 if fl == "1" else -13.5)), walls_nav, interior


KT = ("counter", "sink", "range", "dw", "uw", "ref", "tfill")


def closet_pipes(fl, h):
    """The mech. closet's exposed pipes on one floor, from the mechanical and plumbing models (b441_mr, b441_pr): each appliance's two 3 in. PVC pipes
    (up out of it, across under the run height, up at its riser), Apt A's four risers passing the second floor's closet, the gas risers and the 2 in.
    condensate / pan drain stack. Level-local feet. A listed firestop collar where a pipe passes the 1-hr floor."""
    import b441_mr as mr, b441_pr as pr
    out = []; rp = mr.OD[3] / 24
    def dd(pts):                                                    # no repeated points (a pipe with z0 == its run height)
        o = [pts[0]]
        for q in pts[1:]:
            if max(abs(a - b) for a, b in zip(q, o[-1])) > 1e-3: o.append(q)
        return o
    for who, v in mr.VENTS.items():
        for kind, path in v["pipes"].items():
            if v["unit"] == fl:
                z0, zr = mr.vent_z(who, kind)
                pts = [(*path[0], z0), (*path[0], zr)] + [(*q, zr) for q in path[1:]] + [(*path[-1], h)]
                out.append(dict(mat="pvc", r=rp, pts=[[rnd(c) for c in p] for p in dd(pts)], collar=["top"] if fl == "1" else []))
            elif v["unit"] == "1" and fl == "2":                    # Apt A's, on through Apt B's closet to the roof
                out.append(dict(mat="pvc", r=rp, pts=[[*map(rnd, path[-1]), 0.0], [*map(rnd, path[-1]), rnd(h)]], collar=["bot"]))
    cl = box(*mr.CLOSET)
    for r in pr.RISERS:
        if r["lvl"] != fl or r["sy"] not in ("G", "CD") or not cl.contains(Point(r["p"])): continue
        through = (fl == "1" and (r["say"] == "G-B" or r["sy"] == "CD"))      # passes the 1-hr floor above
        top = h if through else (mr.HOOK["gas_z"][fl] if r["sy"] == "G" else 5.5)   # a gas riser turns into its run at the run's height
        rr = (1.05 / 24) if r["sy"] == "G" else (2.375 / 24)
        out.append(dict(mat="black" if r["sy"] == "G" else "pvc", r=rnd(rr), pts=[[*map(rnd, r["p"]), 0.0], [*map(rnd, r["p"]), rnd(top)]],
                        collar=(["top"] if through else []) + (["bot"] if fl == "2" else []), cap=(r["sy"] == "CD" and not through), say=r["say"]))
    gz = mr.HOOK["gas_z"][fl]                                       # the closet's gas runs (b441_pr): riser to a tee, 1/2 in. on to the furnace and the heater
    for p in pr.PIPES:
        if p["sy"] != "G" or p["lvl"] != fl or not cl.buffer(.05).contains(Point(p["pts"][-1])): continue
        pts = [(*q, gz) for q in p["pts"]]
        if p.get("fx") == "F": pts.append((*p["pts"][-1], mr.HOOK["gas_f"][fl]))
        elif p.get("fx") == "WH": pts.append((*p["pts"][-1], mr.HOOK["gas_wh"]))
        rr = (1.05 if p["size"] == "3/4" else .84) / 24
        out.append(dict(mat="black", r=rnd(rr), pts=[[rnd(c) for c in q] for q in dd(pts)], collar=[], drip=bool(p.get("fx")), say=f"gas {p.get('fx') or 'run'}"))
    return out


def kitchen_std(fl, fx):
    """Owner's review (kitchens): standard cabinet widths, fillers 3 in. or less, a standard 30 in. top-freezer refrigerator, an over-the-range
    microwave (drawn by the renderer over every range), the washer/dryer pair under one continuous top. 'cabs' lists every base cabinet along
    the run (x for a run on a north/south wall, y for one on an east/west wall); appliance slots are not listed. Tour only (task #60: trade sets).
    First/second floor: a lazy Susan does not fit at either corner while the washer/dryer stay in the south run (the east wall needs the
    24 in. dishwasher and a 30 in. sink base between the corners, 54-1/2 in. of the 60-1/2 in. there; a 36 in. lazy Susan takes 12 in. more),
    so the north-east corner is a blind corner base (12 in. door, 3 in. filler) and the south-east corner is closed; if the washer/dryer leave
    the kitchen, the dishwasher moves to the south run and a lazy Susan fits at the north-east corner."""
    keep = [f for f in fx if f["t"] not in KT]
    K = lambda t, b, back, **kw: dict(t=t, box=[rnd(v) for v in b], back=back, tag=kw.pop("tag", ""), **kw)
    if fl == "B":
        new = [K("counter", (0.4, 14.793, 9.898, 16.78), "y-", cabs=[[2.398, 5.398, "sink"], [5.398, 7.398, "drawers"]]),
               K("uw", (0.4, 14.793, 2.398, 16.78), "y-", tag="W"), K("sink", (2.398, 14.793, 5.398, 16.78), "y-"),
               K("range", (7.398, 14.793, 9.898, 16.78), "y-"), K("ref", (9.898, 14.793, 12.398, 17.4), "y-", tag="topfreezer")]
    else:
        new = [K("ref", (19.85, 5.42, 22.35, 8.0), "y-", tag="topfreezer"),
               K("counter", (22.35, 5.42, 30.61, 7.42), "y-", cabs=[[22.35, 24.85, "drawers"], [27.35, 28.35, "door"], [28.35, 28.61, "filler"], [28.61, 30.61, "hidden"]]),
               K("range", (24.85, 5.42, 27.35, 7.42), "y-"),
               K("counter", (28.61, 7.42, 30.61, 14.46), "x+", cabs=[[7.42, 7.67, "filler"], [9.67, 12.17, "sink"], [12.17, 12.46, "filler"], [12.46, 14.46, "hidden"]]),
               K("dw", (28.61, 7.67, 30.61, 9.67), "x+"), K("sink", (28.61, 9.67, 30.61, 12.17), "x+"),
               K("counter", (23.11, 12.46, 28.61, 14.46), "y+", cabs=[[23.11, 24.36, "door"], [28.36, 28.61, "filler"]]),
               K("uw", (24.36, 12.46, 26.36, 14.46), "y+", tag="W"), K("uw", (26.36, 12.46, 28.36, 14.46), "y+", tag="D")]
    return keep + new


def basement_approved(L, wl):
    """The basement layout the owner approved for the tour ("yes this is perfect"): tour/ref/basement_plan_sketch.py, the same coordinates.
    Tour only: the construction model (b441_draft / b441_cg) and the trade sets still draw the old basement until task #60 adjusts them.
    Storage becomes one 10'-0" x 9'-2" rectangle (its east wall moves to x 22.767-23.1), the bath shifts east to x 23.1-30.607 and absorbs
    the old washer/dryer closet, the kitchen run is re-laid in standard widths with a 24 in. ventless washer/dryer at its wall end."""
    old = [(19.898, 14.78, 20.232, 24.33), (27.733, 14.78, 28.067, 19.78), (19.9, 19.778, 30.61, 20.112), (12.73, 23.998, 20.23, 24.332)]
    keep = [g for g in wl if not any(all(abs(u - v) < .01 for u, v in zip(g.bounds, o)) for o in old)]
    assert len(keep) == len(wl) - len(old), "basement walls changed in b441_cg: re-check the approved-layout override"
    keep += [box(22.767, 14.793, 23.1, 24.332), box(12.73, 23.998, 23.1, 24.332), box(23.1, 19.778, 30.61, 20.112)]
    L = dict(L)
    L["rooms"] = [("Living / kitchen", (0.33, 14.78, 12.4, 29.62), None, {}),
                  ("Storage", (12.73, 14.78, 22.767, 24.0), "small", {}),
                  ("Bath", (23.1, 14.78, 30.61, 19.78), None, {}),
                  ("Bedroom", (12.73, 24.332, 30.61, 29.62), None, {}),
                  ("Bedroom (2)", (23.1, 20.112, 30.61, 24.332), "small", {})]
    L["doors"] = [("h", 29.785, 0.4, 3.3, "lo", -1), ("v", 12.565, 25.3, 27.7, "lo", 1), ("v", 12.565, 18.0, 20.8, "lo", 1),
                  ("h", 19.945, 23.2, 25.6, "lo", -1)]           # bath door: hinged on its west jamb, open flat on the bath's west wall
    L["bifolds"] = []
    L["fx"] = [("counter", 0.4, 14.793, 9.898, 16.78), ("uw", 0.4, 14.793, 2.398, 16.78, "W"), ("sink", 2.798, 14.793, 4.998, 16.78),
               ("range", 7.398, 14.793, 9.898, 16.78), ("ref", 9.898, 14.793, 12.398, 17.4, "topfreezer"),
               ("tub", 28.107, 14.793, 30.607, 19.778), ("wc", 26.85, 14.793, "y+"), ("van", 23.1, 14.793, 25.6, 16.53, [24.35])]
    L["fx"] += [f for f in d.basement()["fx"] if f[0] in ("panel", "bed")]
    return L, keep


# The basement in b441_ed is still the old plan (W/D closet east of the bath, bedroom from y 20.1): until the trade sets are adjusted to the approved basement
# (task #60, tour/RESUME.md), the tour drops the W/D closet's R4 (now over the bath's tub) and the two old bedroom lights that fall in the enlarged storage,
# and spreads the storage's four lights evenly over its new outline (12.73-22.77 x 14.78-24.0).
B_LIGHTS_DROP = [(29.3, 18.54), (15.71, 22.49), (21.67, 22.49)]
# Exposed ceiling (owner, 11 Dec 2026): the storage lights 0.2 ft further in from the walls, clear of AL-BR and AL-LIV hung below the joists (x 14.0 to 15.0)
B_LIGHTS_MOVE = {(14.52, 17.09): (15.45, 17.08), (18.11, 17.09): (20.05, 17.08), (14.52, 21.7): (15.45, 21.7), (18.11, 21.7): (20.05, 21.7)}


def lights(fl, interior):
    """The recessed downlights of the electrical set (b441_ed: lumen-method layout, E-1xx lighting plans), as drawn: [x, y, kind]
    with kind R6 (6 in.), R4 (4 in.) or FL (bath fan / light combo: its light here, its grille drawn as the FAN device by
    export_devices.py / pano_devices.py). The mirrors and the entrance light are fixtures of their own. A light outside the tour's interior is reported, never moved."""
    import b441_ed as ed
    if not any(ed.DEV.values()): ed.build()
    out = []
    for x in ed.DEV[fl]:
        if x["k"] not in ("R6", "R4", "FL"): continue
        p = (float(x["p"][0]), float(x["p"][1]))
        if fl == "B" and any(abs(p[0] - q[0]) < .05 and abs(p[1] - q[1]) < .05 for q in B_LIGHTS_DROP): continue
        if fl == "B" and (round(p[0], 2), round(p[1], 2)) in B_LIGHTS_MOVE: p = B_LIGHTS_MOVE[(round(p[0], 2), round(p[1], 2))]
        if not interior.contains(Point(p)): FINDINGS.append(f"441 {fl} LIGHT: {x['k']} at {[rnd(v, 2) for v in p]} is outside the interior"); continue
        out.append([rnd(p[0], 2), rnd(p[1], 2), x["k"]])
    return out


# ------------------------------------------------------------------------------------------------ furniture (improvised)
def F(t, x0, y0, x1, y1, face=None, **kw):
    """face = the way the front points: 'x+','x-','y+','y-' (drawn frame)."""
    return dict(t=t, box=[x0, y0, x1, y1], face=face, **kw)


def furniture(fl):
    f = []
    if fl in ("1", "2"):                                            # owner's tour review: no armchairs; round 4 ft dining table; beds 30 in. clear; desk moved to bedroom 1
        one = fl == "1"
        sx = (6.2, 12.2) if one else (1.0, 7.0)                      # sofa, back to the bath wall
        tx = (7.0, 11.5) if one else (2.0, 6.5)                      # the television, on the north wall
        cx = (sx[0] + sx[1]) / 2
        tl = cx - 1.3 if one else 3.6                                # floor 2: panel P-2's working space is on the east wall
        dy = 7.4                                                     # dining centre: 1 ft north of the old one, so the way south of it to the kitchen stays 36 in. with the chairs out
        f += [F("rug", sx[0] - .5, 5.8, sx[1] + .5, 11.4, None, c="rug1") if one else F("rug", 3.5, 5.8, sx[1] + .5, 11.4, None, c="rug1"),
              F("sofa", sx[0], 11.7, sx[1], 14.35, "y-"),
              F("table", tl, 8.9, tl + 2.6, 10.4, None, h=1.4, c="wood"),   # coffee table 16 in. off the sofa front
              F("tv", tx[0], .34, tx[1], 1.2, "y+"),
              F("plant", .6, .6, 1.7, 1.7, None, h=4.2),
              F("table", 13.8, dy - 2.0, 17.8, dy + 2.0, None, h=2.45, c="wood", dining=True, round=True),
              F("chair", 12.75, dy - .55, 13.7, dy + .55, "x+"), F("chair", 17.9, dy - .55, 18.85, dy + .55, "x-"),
              F("chair", 15.25, dy - 3.1, 16.35, dy - 2.15, "y+"), F("chair", 15.25, dy + 2.15, 16.35, dy + 3.1, "y-"),
              F("pendant", 15.8, dy, 15.8, dy, None),
              F("art", cx - 1.7, 14.4, cx + 1.7, 14.5, "y-", z0=3.9, z1=6.0, c=0)]
        # R5 (owner): the living room looked empty. A bookcase on the north wall, a lounge chair facing the sofa across the coffee table, a floor lamp at the sofa's end;
        # kept 3 ft clear of the entry door (floor 1: west wall, north end; floor 2: south wall at x 9.3 to 11.7)
        if one: f += [F("bookcase", 3.4, 13.4, 6.0, 14.4, "y-"), F("chair", 4.0, 7.4, 5.3, 8.7, "x+", arm=True, accent=True), F("lamp", 12.3, 13.4, 13.0, 14.1, None)]
        else: f += [F("bookcase", 7.9, 13.4, 10.7, 14.4, "y-"), F("chair", 8.4, 7.6, 9.7, 8.9, "x-", arm=True, accent=True), F("lamp", 7.1, 13.4, 7.8, 14.1, None)]
        f += [F("rug", .5, 21.0, 7.4, 29.4, None, c="rug2"),                                       # bedroom 1: bed on the west wall; no dresser (no 30 in. at the bed foot or room
                                                                                            # beside Bath 1's door: the 5 ft wardrobe takes its place)
              F("night", 5.45, 28.1, 6.95, 29.55, "y-"), F("art", 1.33, 29.5, 4.33, 29.6, "y-", z0=4.1, z1=6.1, c=1),
              F("desk", 8.0, 27.6, 12.0, 29.55, "y-"), F("chair", 9.4, 26.3, 10.6, 27.5, "y+")]   # the desk from bedroom 2, under the south window
        f += [F("rug", 15.2, 22.5, 24.5, 29.2, None, c="rug2"),                                   # bedroom 2: bed's long side on the window wall
              F("night", 15.12, 23.0, 16.57, 24.5, "x+"), F("art", 15.03, 25.7, 15.13, 28.5, "x+", z0=4.1, z1=6.0, c=2),
              F("dresser", 20.4, 20.2, 23.2, 21.5, "y+")]
    else:                                                           # the approved basement (tour/ref/basement_plan_sketch.py); no dinette (owner)
        f += [F("rug", 2.2, 20.5, 9.4, 26.5, None, c="rug1"),
              F("sofa", 5.9, 20.5, 8.9, 26.4, "x-", long="y"),     # faces the TV (owner: it was flipped)
              F("table", 3.0, 22.4, 4.5, 25.1, None, h=1.4, c="wood"),
              F("tv", .34, 21.5, 1.2, 25.0, "x+"),                  # screen into the room
              F("plant", 10.4, 28.2, 11.8, 29.5, None, h=3.8),
              F("dresser", 14.0, 28.2, 18.2, 29.55, "y-"), F("rug", 22.5, 22.3, 29.0, 29.0, None, c="rug2"),
              F("night", 23.9, 28.1, 25.4, 29.55, "y-"), F("art", 26.2, 29.5, 29.8, 29.6, "y-", z0=4.2, z1=6.2, c=1),
              F("shelf", 13.0, 14.85, 17.45, 15.65, "y+"), F("shelf", 18.05, 14.85, 22.3, 15.65, "y+"), F("shelf", 13.0, 23.0, 22.3, 23.9, "y-"),
              F("shelf", 21.867, 16.1, 22.767, 22.9, "x-"), F("shelf", 12.73, 21.35, 13.63, 22.9, "x+")]    # DH-1 is up in the joists (owner): the floor goes to shelving
    return [x for x in f if x]


# ------------------------------------------------------------------------------------------------ walking grid and checks
def shape_of(b, pad=0):
    return box(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)


def door_leaf_polys(door_ops):
    """The open door leaf (a thin slab at the hinge, square to the wall); for a bifold the whole closed panel."""
    out = []
    for o in door_ops:
        a0, a1, w = o["a0"], o["a1"], o["w"]
        if o["kind"] == "bifold":
            out.append(opening_box(o["axis"], w, a0, a1, .12)); continue
        if o.get("panel"): out.append(shape_of(o["panel"])); continue      # barn door: the panel, slid open along the wall
        s = o["swing"]; hx = a0 if o["hinge"] == "lo" else a1; wd = a1 - a0
        if o["axis"] == "h": out.append(box(hx - .06, w if s > 0 else w - wd, hx + .06, w + wd if s > 0 else w))
        else: out.append(box(w if s > 0 else w - wd, hx - .06, w + wd if s > 0 else w, hx + .06))
    return out


def swing_zones(door_ops):
    out = []
    for o in door_ops:
        if o["kind"] == "bifold": out.append(opening_box(o["axis"], o["w"], o["a0"], o["a1"], 1.0)); continue
        if o.get("panel"):                                          # barn door: the slide path (closed and open positions) along the wall face
            p = o["panel"]; ax = o["axis"] == "h"
            out.append(box(min(p[0], o["a0"]) - .1, p[1] - .1, max(p[2], o["a1"]) + .1, p[3] + .1) if ax else box(p[0] - .1, min(p[1], o["a0"]) - .1, p[2] + .1, max(p[3], o["a1"]) + .1)); continue
        wd = o["a1"] - o["a0"]; s = o["swing"]
        lo = wd + .1 if s < 0 else .2; hi = wd + .1 if s > 0 else .2
        out.append(box(o["a0"] - .1, o["w"] - lo, o["a1"] + .1, o["w"] + hi) if o["axis"] == "h"
                   else box(o["w"] - lo, o["a0"] - .1, o["w"] + hi, o["a1"] + .1))
    return out


def nav_and_checks(lv, walls, interior):
    problems = []
    solid = [shape_of(f["box"]) for f in lv["fx"] if f["t"] != "panel" and not f.get("hung")]   # a hung unit (DH-1) leaves the floor free
    furn = [x for x in lv["furn"] if x["t"] not in ("rug", "pendant", "art")]
    furn_solid = [shape_of(x["box"]) for x in furn]
    leaves = door_leaf_polys(lv["doors"])
    swing = swing_zones(lv["doors"])
    clear = [shape_of(f["clear"]) for f in lv["fx"] if f["t"] == "panel"]
    for i, x in enumerate(furn):
        g = shape_of(x["box"]).buffer(-.02)                          # 1/4 in. of slack: a piece may touch a wall
        if not interior.buffer(.02).contains(g): problems.append(f"{lv['id']}: {x['t']} {x['box']} is off the floor / inside a wall")
        elif g.intersection(walls).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps a wall")
        for s_ in solid:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps a fixture")
        for s_ in swing:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} is in a door's swing")
        for s_ in clear:
            if g.intersection(s_).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} is in a panel's working space")
        for y in furn[:i]:
            if shape_of(y["box"]).intersection(g).area > .01: problems.append(f"{lv['id']}: {x['t']} {x['box']} overlaps {y['t']} {y['box']}")
    minx, miny, maxx, maxy = interior.bounds
    nx, ny = int(math.ceil((maxx - minx) / CELL)), int(math.ceil((maxy - miny) / CELL))
    xs = minx + (np.arange(nx) + .5) * CELL; ys = miny + (np.arange(ny) + .5) * CELL
    XX, YY = np.meshgrid(xs, ys)
    block = unary_union([walls] + solid + furn_solid).buffer(RAD)
    block = unary_union([block] + [l.buffer(.3) for l in leaves])        # an open leaf is only kept 1 ft clear: the walker passes its swing, not through it
    grid = contains_xy(interior.difference(block), XX, YY)         # [iy, ix]
    ex, ey = lv["entrance"]
    ix, iy = int((ex - minx) / CELL), int((ey - miny) / CELL)
    seen = np.zeros_like(grid); stack = []
    if grid[iy, ix]: stack.append((iy, ix)); seen[iy, ix] = True
    else: problems.append(f"{lv['id']}: the entrance point {lv['entrance']} is not walkable")
    while stack:
        a, b = stack.pop()
        for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            na, nb = a + da, b + db
            if 0 <= na < ny and 0 <= nb < nx and grid[na, nb] and not seen[na, nb]:
                seen[na, nb] = True; stack.append((na, nb))
    grid &= seen                                                   # only what can be reached from the door
    for r in lv["rooms"]:
        if r["small"] and r["name"] != "Hall": continue            # closets and the wardrobe are not walked into
        x0, y0, x1, y1 = r["rect"]
        ii = (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
        n = int((grid & ii).sum())
        r["cells"] = n
        if n < 4: problems.append(f"{lv['id']}: room '{r['name']}' is not reachable from the entrance (only {n} walkable cells)")
    rows = ["".join("1" if v else "0" for v in grid[j]) for j in range(ny)]
    return dict(x0=rnd(minx), y0=rnd(miny), cell=CELL, nx=nx, ny=ny, rows=rows), problems


def build():
    out = dict(id="441", name="441 Baird St", short="441 Baird", start=1, levels=[]); problems = []
    specs = [("B", 7.58, "Apt A basement", (1.9, 28.2), "Basement"), ("1", 8.0, "Apt A", (2.0, 12.6), "First floor"), ("2", 8.0, "Apt B", (10.5, 2.0), "Second floor")]   # owner's unit names
    for fl, h, lab, ent, sub in specs:
        lv, walls, interior = level(fl, h, lab, ent)
        lv["sub"] = sub
        if lv.get("exposed") and DEVICES:                           # the open basement ceiling's ducts, pipes and cables, baked for the renderer (services_441)
            import services_441
            lv["svc"] = services_441.build(lv, DEVICES[0])
            SERVICES.extend(lv["svc"]["notes"] + services_441.clashes(lv, lv["svc"]))
        lv["nav"], pr = nav_and_checks(lv, walls, interior)
        problems += pr
        out["levels"].append(lv)
        FINDINGS.extend(tour_checks.check_level("441", lv, walls, interior, DEVICES[len(out["levels"]) - 1] if len(DEVICES) >= len(out["levels"]) else None))
    for lv, z in zip(out["levels"], ELEV): lv["elev"] = z
    # each flat's own front door (no inside stair: the basement has its door at grade, Apt B its outside stair)
    out["flats"] = [dict(name="Apt A", level=1, at=out["levels"][1]["entrance"]), dict(name="Apt A basement", level=0, at=out["levels"][0]["entrance"]),
                    dict(name="Apt B", level=2, at=out["levels"][2]["entrance"])]
    out["stairways"] = []
    return out, problems


ELEV = [-8.5, 0.0, 9.0]          # floor elevations, ft: first floor 0; second floor 9'-0" up (grade 4'-6" and 13'-6" below them); basement floor
                                 # 7'-7" ceiling plus about 11 in. of first-floor framing below the first floor (assumed: the 3D walk stacks the floors)


FINDINGS = []
SERVICES = []                    # the basement services' clashes (printed; none expected)
try: DEVICES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "walk3d", "devices_441.json")))["levels"]
except OSError: DEVICES = []


if __name__ == "__main__":
    data, problems = build()
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "walk3d"); os.makedirs(dst, exist_ok=True)
    with open(os.path.join(dst, "data_441.json"), "w") as fh: json.dump(data, fh, separators=(",", ":"))
    for lv in data["levels"]:
        print(lv["label"], "pieces", len(lv["pieces"]), "furn", len(lv["furn"]), "nav", lv["nav"]["nx"], "x", lv["nav"]["ny"],
              "rooms", [(r["name"], r.get("cells")) for r in lv["rooms"] if not r["small"]])
    print("PROBLEMS:", len(problems))
    for p in problems: print("  ", p)
    print("SERVICES (basement ducts / pipes / cables, services_441.py):", len(SERVICES))
    for p in SERVICES: print("  ", p)
    print("FINDINGS (owner's review rules, tour_checks.py):", len(FINDINGS))
    for p in FINDINGS: print("  ", p)
