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
WET_ROOMS = ("Bath", "Mech")     # wet rooms (no rugs, no walking-node there); their floor is the same plank as everywhere (owner, 15 Dec 2026: one LVP floor, no tile)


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
    walls = unary_union(wl)
    door_ops = []
    for dr in L["doors"]:
        axis, w, a0, a1 = dr[0], dr[1], dr[2], dr[3]
        door_ops.append(dict(axis=axis, w=rnd(w), a0=rnd(a0), a1=rnd(a1), hinge=dr[4], swing=dr[5], kind="entry" if (w < .3 or w > 29.7) else "door"))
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
        rooms.append(dict(name=nm, rect=[rnd(v) for v in rect], floor="oak", wet=nm.startswith(WET_ROOMS), small=kind == "small"))
        for r2 in (extra or {}).get("more", []):                    # an L-shaped room's other leg (the basement bedroom): walked through, not named twice
            rooms.append(dict(name=nm, rect=[rnd(v) for v in r2], floor="oak", wet=nm.startswith(WET_ROOMS), small=True))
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
    if fl in ("1", "2"):                                            # the risers' corner between the heater and the air handler (b441_mr.CHASE): OPEN (owner,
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
    wlights = wall_lights(fl, interior)
    walls_nav = walls.difference(unary_union([opening_box(o["axis"], o["w"], o["a0"], o["a1"]) for o in door_ops]))   # windows stay solid, doors are open
    return dict(id=fl, label=label, h=h, shell=rings(shell)[0], floor=rings(interior)[0], pieces=pieces, windows=win_ops,
                doors=door_ops, rooms=rooms, fx=fx, furn=furn, entrance=entrance, base=base, cans=cans, wlights=wlights, exposed=(fl == "B"), align_uw=True,
                ground=None if fl == "B" else (-4.5 if fl == "1" else -13.5)), walls_nav, interior


KT = ("counter", "sink", "range", "dw", "uw", "ref", "tfill")


def closet_pipes(fl, h):
    """The mech. closet's exposed pipes on one floor, from the mechanical and plumbing models (b441_mr, b441_pr): the 2 in. condensate / pan drain
    stack (all-electric, owner 14 Dec 2026: no vent pipes, no gas). Level-local feet. A listed firestop collar where a pipe passes the 1-hr floor."""
    import b441_mr as mr, b441_pr as pr
    out = []; cl = box(*mr.CLOSET)
    for r in pr.RISERS:
        if r["lvl"] != fl or r["sy"] != "CD" or not cl.contains(Point(r["p"])): continue
        through = fl == "1"                                         # the stack passes the 1-hr floor above
        top = h if through else 5.5
        out.append(dict(mat="pvc", r=rnd(2.375 / 24), pts=[[*map(rnd, r["p"]), 0.0], [*map(rnd, r["p"]), rnd(top)]],
                        collar=(["top"] if through else []) + (["bot"] if fl == "2" else []), cap=not through, say=r["say"]))
    return out


def kitchen_std(fl, fx):
    """Owner's review (kitchens): standard cabinet widths, fillers 3 in. or less, a standard 30 in. top-freezer refrigerator, an over-the-range
    microwave (drawn by the renderer over every range), the washer/dryer pair under one continuous top. 'cabs' lists every base cabinet along
    the run (x for a run on a north/south wall, y for one on an east/west wall); appliance slots are not listed. Tour only: the cabinet split; the
    basement's appliances are b441_draft.basement()'s (the approved layout).
    First/second floor: a lazy Susan does not fit at either corner while the washer/dryer stay in the south run (the east wall needs the
    24 in. dishwasher and a 30 in. sink base between the corners, 54 in. of the 58-1/2 in. there; a 36 in. lazy Susan takes 12 in. more),
    so the north-east corner is a blind corner base (12 in. door, 3 in. filler) and the south-east corner is closed; if the washer/dryer leave
    the kitchen, the dishwasher moves to the south run and a lazy Susan fits at the north-east corner.
    The south run (the W/D's) is 2 in. deeper than the others (owner, 21 Dec 2026, "deeper": b441_draft.KSOUTH_Y): its cabinet faces and the
    washer's and dryer's fronts in one line, its top 27 in.; the west run's corner filler beside it is 1-1/2 in. (was 3-1/2)."""
    keep = [f for f in fx if f["t"] not in KT]
    K = lambda t, b, back, **kw: dict(t=t, box=[rnd(v) for v in b], back=back, tag=kw.pop("tag", ""), **kw)
    if fl == "B":
        new = [K("counter", (0.4, 14.793, 9.898, 16.78), "y-", cabs=[[2.398, 5.398, "sink"], [5.398, 7.398, "drawers"]]),
               K("uw", (0.4, 14.793, 2.398, 16.78), "y-", tag="W"), K("sink", (2.398, 14.793, 5.398, 16.78), "y-"),
               K("range", (7.398, 14.793, 9.898, 16.78), "y-"), K("ref", (9.898, 14.793, 12.398, 17.4), "y-", tag="topfreezer", hinge="x+")]
        new[0]["uppers"] = [[0.4, 2.4, "pair"], [5.398, 7.398, "pair"]]                    # owner, 21 Dec 2026: no wall cabinet over the sink
    else:
        two = fl == "2"
        # owner's render review, 21 Dec 2026: the fridge hinges on the open (living-room) side, its handles toward the counter; under the 30 in. top
        # drawer one pair of doors (was two more drawers); the wall cabinets as explicit pairs, equal doors, no bar between them, none over a sink,
        # none against a window (Apt A's west window 9.76-11.97 is over its sink; Apt B's 11.71-14.47 is at the south-west corner, so its south
        # run stops 15 in. short of that wall and its west run has only the pair north of the sink). 'uppers' = [a, b, kind] along the run
        # (pair = two equal doors, single, blind = the corner box behind the other run's end, filler); the microwave and its cabinet stay over the range.
        new = [K("ref", (19.85, 5.42, 22.35, 8.0), "y-", tag="topfreezer", hinge="x-"),
               K("counter", (22.35, 5.42, 30.61, 7.42), "y-", cabs=[[22.35, 24.85, "pair1"], [27.35, 28.35, "door"], [28.35, 28.61, "filler"], [28.61, 30.61, "hidden"]],
                 uppers=[[22.35, 24.85, "pair"], [27.35, 29.6, "pair"], [29.6, 30.61, "blind"]]),
               K("range", (24.85, 5.42, 27.35, 7.42), "y-"),
               K("counter", (28.61, 7.42, 30.61, 14.46), "x+", cabs=[[7.42, 7.67, "filler"], [9.67, 12.17, "sink"], [12.17, rnd(d.KSOUTH_Y), "filler"], [rnd(d.KSOUTH_Y), 14.46, "hidden"]],
                 uppers=[[6.47, 9.47, "pair"]] if two else [[6.47, 9.47, "pair"], [12.28, 13.41, "single", "b"]]),
               K("dw", (28.61, 7.67, 30.61, 9.67), "x+"), K("sink", (28.61, 9.67, 30.61, 12.17), "x+"),
               K("counter", (23.11, d.KSOUTH_Y, 28.61, 14.46), "y+", cabs=[[23.11, 24.36, "door"], [28.36, 28.61, "filler"]],
                 uppers=[[23.11, 25.11, "pair"], [25.11, 27.36, "pair"], [27.36, 29.36, "pair"]] + ([] if two else [[29.36, 29.56, "filler"], [29.56, 30.61, "blind"]])),
               K("uw", (24.36, d.KSOUTH_Y, 26.36, 14.46), "y+", tag="W"), K("uw", (26.36, d.KSOUTH_Y, 28.36, 14.46), "y+", tag="D")]
    return keep + new


def lights(fl, interior):
    """The recessed downlights of the electrical set (b441_ed: lumen-method layout, E-1xx lighting plans), as drawn: [x, y, kind]
    with kind R6 (6 in.), R6H (6 in., high output: the kitchens), R6W (6 in. wet wafer: over the tubs), R4 (4 in.) or FL (bath fan / light combo: its light here, its grille drawn as the FAN device by
    export_devices.py / pano_devices.py). The mirrors and the entrance light are fixtures of their own. A light outside the tour's interior is reported, never moved."""
    import b441_ed as ed
    if not any(ed.DEV.values()): ed.build()
    out = []
    for x in ed.DEV[fl]:
        if x["k"] not in ("R6", "R4", "R6H", "R6W", "FL"): continue
        p = (float(x["p"][0]), float(x["p"][1]))
        if not interior.contains(Point(p)): FINDINGS.append(f"441 {fl} LIGHT: {x['k']} at {[rnd(v, 2) for v in p]} is outside the interior"); continue
        out.append([rnd(p[0], 2), rnd(p[1], 2), x["k"]])
    return out


WALL_LIGHT_KINDS = ("WL", "WLL", "WSC", "SCONCE")    # a wall-mounted light on the E sheets ("WP" is a weatherproof receptacle, not a light)


def wall_lights(fl, interior):
    """Wall-mounted lights of the electrical set: {k, p:[x, y] on the wall face, n:[nx, ny] into the room, z: centre height over this
    level's floor (the device's z / h, else 6'-6"), room}. Kept out of 'cans' (those are ceiling points)."""
    import b441_ed as ed
    if not any(ed.DEV.values()): ed.build()
    out = []
    for x in ed.DEV[fl]:
        if not (x["k"] in WALL_LIGHT_KINDS or (x.get("mount") == "wall" and x["k"] in ("R6", "R4", "L", "LT"))): continue
        p = (float(x["p"][0]), float(x["p"][1])); n = x.get("n", (0, 0))
        if not interior.contains(Point(p[0] + n[0] * .3, p[1] + n[1] * .3)): FINDINGS.append(f"441 {fl} LIGHT: wall light {x['k']} at {[rnd(v, 2) for v in p]} faces out of the interior"); continue
        z = float(x.get("z", x.get("h", 6.5)))
        out.append(dict(k="WL", p=[rnd(p[0], 2), rnd(p[1], 2)], n=[rnd(float(n[0]), 3), rnd(float(n[1]), 3)], z=rnd(z, 2), room=str(x.get("room", "")), tag=str(x.get("tag", ""))))
    return out


# ------------------------------------------------------------------------------------------------ furniture (improvised)
def F(t, x0, y0, x1, y1, face=None, **kw):
    """face = the way the front points: 'x+','x-','y+','y-' (drawn frame)."""
    return dict(t=t, box=[x0, y0, x1, y1], face=face, **kw)


def furniture(fl):
    f = []
    if fl in ("1", "2"):                                            # owner's tour review: no armchairs; round 4 ft dining table; beds 30 in. clear; desk moved to bedroom 1
        one = fl == "1"
        sx = (5.7, 12.7) if one else (0.5, 7.5)                      # sofa, back to the bath wall: a real 3-seat sofa, 84 x 36 in. (owner, 21 Dec 2026)
        tx = (7.0, 11.5) if one else (2.0, 6.5)                      # the television, on the north wall
        cx = (sx[0] + sx[1]) / 2
        tl = cx - 1.3 if one else 3.6                                # floor 2: panel P-2's working space is on the east wall
        dcx, dcy = 16.2, 3.35                                        # dining centre (owner, 21 Dec 2026): pushed into the north-west corner, so the way into the kitchen is open
        # owner, 20 Dec 2026 (registers stay where the M set puts them): on floor 1 the sofa stands 14 in. off the bath wall, so its two high
        # wall supplies (x 9.74 and 11.07) blow over its back; the coffee table, rug and lamp move with it (sy = how far north)
        sy = 1.05 if one else 0.0
        f += [F("rug", sx[0] - .5, 5.45 - sy, sx[1] + .5, 11.05 - sy, None, c="rug1") if one else F("rug", 3.5, 5.45, sx[1] + .5, 11.05, None, c="rug1"),
              F("sofa", sx[0], 11.35 - sy, sx[1], 14.35 - sy, "y-"),
              F("table", tl, 8.5 - sy, tl + 2.6, 10.0 - sy, None, h=1.4, c="wood"),   # coffee table 16 in. off the sofa front
              F("tv", tx[0], .34, tx[1], 1.2, "y+"),
              F("plant", .6, .6, 1.7, 1.7, None, h=4.2),
              F("table", dcx - 2.0, dcy - 2.0, dcx + 2.0, dcy + 2.0, None, h=2.45, c="wood", dining=True, round=True),
              F("chair", dcx - 3.05, dcy - .55, dcx - 2.1, dcy + .55, "x+"), F("chair", dcx + 2.1, dcy - .55, dcx + 3.05, dcy + .55, "x-"),
              F("chair", dcx - .55, 0.38, dcx + .55, 1.33, "y+"), F("chair", dcx - .55, dcy + 2.05, dcx + .55, dcy + 3.0, "y-"),   # (no pendant: owner, 21 Dec 2026)
              F("art", cx - 1.7, 14.4, cx + 1.7, 14.5, "y-", z0=3.9, z1=6.0, c=0)]
        # R5 (owner): the living room looked empty. A bookcase on the north wall, a lounge chair facing the sofa across the coffee table, a floor lamp at the sofa's end;
        # kept 3 ft clear of the entry door (floor 1: west wall, north end; floor 2: south wall at x 9.3 to 11.7)
        # owner, 21 Dec 2026: a real-sized armchair (32 W x 34 D in.); no floor lamps (the designed lighting only)
        if one: f += [F("bookcase", 3.4, 13.4, 6.0, 14.4, "y-"), F("chair", 4.15, 6.95, 6.98, 9.62, "x+", arm=True, accent=True)]
        else: f += [F("bookcase", 7.9, 13.4, 10.7, 14.4, "y-"), F("chair", 8.25, 7.25, 11.08, 9.92, "x-", arm=True, accent=True)]
        f += [F("rug", .5, 21.0, 7.4, 29.4, None, c="rug2"),                                       # bedroom 1: bed on the west wall; no dresser (no 30 in. at the bed foot or room
                                                                                            # beside Bath 1's door: the 5 ft wardrobe takes its place)
              F("night", 5.45, 28.1, 6.95, 29.55, "y-"), F("art", 1.33, 29.5, 4.33, 29.6, "y-", z0=4.1, z1=6.1, c=1),
              # the desk from bedroom 2. Floor 1 (owner, 20 Dec 2026): off the floor register under the south window (9.74, 29.12): a 36 in. desk on the
              # east wall, between the wardrobe's bifold (y 26; its folded leaves stand there) and the window corner, the chair in front of it (floor 2 has ceiling supplies: unchanged)
              # owner, 21 Dec 2026: the desk against the window wall and larger: 54 x 24 in. (the most there is between the bed's 30 in. and the corner).
              # A1-BR1 is back under this window as a LOW wall register (b441_mr.REGS) in the desk's knee space: the owner keeps the desk there
              # ("the desk isn't going to be blocking it"); tour_checks.py lets this one desk stand in front of that grille
              F("desk", 7.88, 27.62, 12.38, 29.62, "y-") if one else F("desk", 8.0, 27.6, 12.0, 29.55, "y-"),
              F("chair", 9.53, 26.4, 10.73, 27.6, "y+") if one else F("chair", 9.4, 26.3, 10.6, 27.5, "y+")]
        f += [F("rug", 15.2, 22.5, 23.75, 29.2, None, c="rug2"),                                  # bedroom 2: bed's long side on the window wall
                                                                                            # (20 Dec 2026: the rug stops short of the floor register at x 23.9)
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
