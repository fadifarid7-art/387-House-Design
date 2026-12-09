"""Real equipment sizes for the panorama tour: ONE table for both houses, read from (or checked against) the M, P and E schedules.

    python3 -I equipment.py            # print the table (tag, schedule, W x D x H in., where the size comes from)

The exporters (export3d_441, export3d_390) call attach() on each level's fixtures: every furnace, water heater, stacked washer / dryer
and panel gets an `eq` dict (its table row, in feet, plus the side it faces), the water heater's footprint becomes its 24 in. pan, and
441's basement gets DH-1 and FD-B (on MB-001 and the P set, missing from the tour before). pano_furnish draws each piece from `eq`;
tour_checks' EQUIP rule checks footprint, service space and height.

Where a size is printed on the sets it is used as is (src: the module and name). Where the sets name a model "e.g." without its size,
the size is that model class's usual catalogue size and the row says verify=True: confirm on the maker's spec sheet before ordering.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

IN = 1 / 12

# tag, house, level, kind, schedule wording, W, D, H (in.), extra, source, verify
# kind: furnace (W = cabinet width across the front, D = front to back), wh (W = D = pan), wdstack, panel (W x H on the wall, D = depth)
ROWS = [
    # ---- 441 Baird (MB-001 equipment schedule; b441_mr FURN / FURN_Z / WH / HOOK / DH; b441_eq PANELS; b441_e panel notes)
    dict(tag="F-1", bid="441", lv="1", kind="furnace", sched="Gas furnace 96 % AFUE, direct vent, 2-stage, 14 in. cabinet, DOWNFLOW on CC-1",
         W=14, D=29.5, H=34.8, flow="down", coil=22.8, plat=0, plenum="return", src="b441_mr.FURN, FURN_Z['1'] (coil 0-1.9 ft, furnace 1.9-4.8, return 4.8 up)", verify=False),
    dict(tag="F-2", bid="441", lv="2", kind="furnace", sched="Gas furnace 96 % AFUE, direct vent, 2-stage, 14 in. cabinet, UPFLOW on a 16 in. return platform",
         W=14, D=29.5, H=34.8, flow="up", coil=24.3, plat=16, plenum="supply", src="b441_mr.FURN, FURN_Z['2'] (platform 0-16 in., furnace to 4.23 ft, coil to 6.25)", verify=False),
    dict(tag="WH-1", bid="441", lv="1", kind="wh", sched="Gas water heater 50 gal, power direct vent, high input, 24 in. pan, leak shutoff",
         W=24, D=24, H=67.2, tank=22, stand=6, top=60, blower=(9.1, 7.2, 7.2), xtank=True, src="b441_mr.WH_R / PAN_R / HOOK wh_top 5.0, blower_top 5.6 / WH_BLOWER / WH_XTANK", verify=False),
    dict(tag="WH-2", bid="441", lv="2", kind="wh", sched="Gas water heater 50 gal, power direct vent, high input, 24 in. pan, leak shutoff",
         W=24, D=24, H=67.2, tank=22, stand=6, top=60, blower=(9.1, 7.2, 7.2), xtank=True, src="as WH-1", verify=False),
    dict(tag="DH-1", bid="441", lv="B", kind="dh", sched="Dehumidifier, ducted, 12 x 30 x 15 in., 70 pints/day, HUNG in a joist bay (owner, 6 Dec 2026), 6 in. discharge into F-1's trunk, exposed 3/4 in. condensate line down the wall to FD-B",
         W=12, D=30, H=15, stand=0, hung=True, src="MB-001 / b441_mr.DH (moved with the approved basement's east wall, tour/RESUME.md)", verify=False),
    dict(tag="FD-B", bid="441", lv="B", kind="fd", sched="Floor drain beside DH-1 (trapped, under the slab)", W=6, D=6, H=0, src="b441_mr.FD_B (moved with DH-1)", verify=False),
    dict(tag="P-1", bid="441", lv="1", kind="panel", sched="200 A, 40-space main-breaker load center, flush", W=14.25, D=3.75, H=34, spaces=40,
         src="b441_eq.PANELS / b441_e (40 spaces); box size: usual 40-space 200 A load center", verify=True),
    dict(tag="P-2", bid="441", lv="2", kind="panel", sched="200 A, 40-space main-breaker load center, flush", W=14.25, D=3.75, H=34, spaces=40, src="as P-1", verify=True),
    dict(tag="SP-B", bid="441", lv="B", kind="panel", sched="100 A main, 20-space panel (basement shutoff)", W=14.25, D=3.75, H=24, spaces=20,
         src="b441_eq.PANELS / b441_e (20 spaces); box size: usual 20-space 100 A load center", verify=True),
    # ---- 390 Forest (M-001 equipment schedule; P-001; build390 fixture boxes; b390_e PANEL)
    dict(tag="F-A", bid="390", lv="3", kind="furnace", sched="Gas furnace, Daikin One+ 96 % AFUE, direct vent, upflow (e.g. DM96VC), 17.5 in. cabinet",
         W=17.5, D=29.0, H=34.5, flow="up", coil=24, plat=12, plenum="supply", src="M-001; build390 furnace box 17.5 x 29 in.; b390_mr return platform (height assumed); H and coil: usual for the class", verify=True),
    dict(tag="F-B", bid="390", lv="4", kind="furnace", sched="Gas furnace 96 % AFUE, direct vent, upflow, 2-stage, 14 in. cabinet (e.g. Goodman GR9T960403AN)",
         W=14.2, D=29.0, H=34.5, flow="up", coil=24, plat=12, plenum="supply", src="M-001; build390 furnace box 14 x 29 in.; b390_mr return platform (height assumed); H and coil: usual for the class", verify=True),
    dict(tag="F-C", bid="390", lv="5", kind="furnace", sched="Gas furnace, Daikin One+ 96 % AFUE, modulating (e.g. DM97MC), upflow, 17.5 in. cabinet; zone panel ZP-C on it",
         W=17.5, D=29.0, H=34.5, flow="up", coil=24, plat=12, plenum="supply", src="M-001; build390 furnace box 17.5 x 29 in.; b390_mr return platform (height assumed); H and coil: usual for the class", verify=True),
    dict(tag="WH-A", bid="390", lv="3", kind="wh", sched="Gas water heater 50 gal, high input (about 62k Btu/h), power direct vent, on a stand in a 24 in. pan, leak shutoff",
         W=24, D=24, H=67.2, tank=22, stand=6, top=60, blower=(9.1, 7.2, 7.2), xtank=True, src="P-001 / M-001 (50 gal); tank and pan as 441's WH (b441_mr), the same heater", verify=True),
    dict(tag="WH-B", bid="390", lv="4", kind="wh", sched="as WH-A", W=24, D=24, H=67.2, tank=22, stand=6, top=60, blower=(9.1, 7.2, 7.2), xtank=True, src="as WH-A", verify=True),
    dict(tag="WH-C", bid="390", lv="5", kind="wh", sched="as WH-A (serves the upper flat and the attic)", W=24, D=24, H=67.2, tank=22, stand=6, top=60, blower=(9.1, 7.2, 7.2), xtank=True,
         src="as WH-A", verify=True),
    dict(tag="W/D-A", bid="390", lv="3", kind="wdstack", sched="Stacked front-load washer / dryer, 27 in. (owner: stacked is fine), dryer vented to the wall",
         W=27, D=31, H=76.75, src="build390 wdstack box 2.4 x 2.58 ft; size: usual 27 in. stacked pair", verify=True),
    dict(tag="P-A", bid="390", lv="3", kind="panel", sched="200 A, 40-space panel, 125 A main, flush", W=14.25, D=3.75, H=34, spaces=40, src="b390_e.PANEL; box: usual 40-space", verify=True),
    dict(tag="P-B", bid="390", lv="4", kind="panel", sched="200 A, 40-space panel, 125 A main, flush", W=14.25, D=3.75, H=34, spaces=40, src="b390_e.PANEL; box: usual 40-space", verify=True),
    dict(tag="P-C", bid="390", lv="5", kind="panel", sched="200 A, 40-space panel, 125 A main, flush", W=14.25, D=3.75, H=34, spaces=40, src="b390_e.PANEL; box: usual 40-space", verify=True),
]

# 441's basement DH-1 and FD-B, moved with the approved basement's east wall (tour/RESUME.md: DH-1 ~[21.2,17.2,22.5,19.6], FD-B ~(22.47,16.4));
# the M and P sets still show the old spots (b441_mr.DH box (18.35, 17.2, 19.65, 19.6), FD_B (19.6, 16.4)): task #60.
DH_TOUR = (17.25, 15.7, 18.25, 18.2)      # hung in the joist bay centred on x 17.75 (joists north-south at 16 in.), its south end 1 in. off the trunk's north face
FD_TOUR = (17.75, 15.3)         # in the gap between the north shelves, under the condensate line that drops the north wall


def rows(bid, lv): return [r for r in ROWS if r["bid"] == bid and r["lv"] == str(lv)]


def ft(r):
    """The row in feet (W, D, H and the other inch sizes)."""
    o = dict(r)
    for k in ("W", "D", "H", "coil", "plat", "tank", "stand", "top"):
        if k in o and isinstance(o[k], (int, float)): o[k] = round(o[k] * IN, 4)
    if "blower" in o: o["blower"] = [round(v * IN, 4) for v in o["blower"]]
    return o


def front_of(b, W, free):
    """The side of box b that is W wide (within 3 in.) and has the most free floor in front of it (free: a shapely geometry)."""
    from shapely.geometry import box as sbox
    x0, y0, x1, y1 = b; best = None
    for k in ("x-", "x+", "y-", "y+"):
        ln = (y1 - y0) if k[0] == "x" else (x1 - x0)
        if abs(ln - W) > .25 and abs((x1 - x0) - (y1 - y0)) > .05: continue
        z = {"x-": sbox(x0 - 2.0, y0, x0 - .05, y1), "x+": sbox(x1 + .05, y0, x1 + 2.0, y1),
             "y-": sbox(x0, y0 - 2.0, x1, y0 - .05), "y+": sbox(x0, y1 + .05, x1, y1 + 2.0)}[k]
        st = {"x-": sbox(x0 - .2, y0 + .05, x0 - .03, y1 - .05), "x+": sbox(x1 + .03, y0 + .05, x1 + .2, y1 - .05),
              "y-": sbox(x0 + .05, y0 - .2, x1 - .05, y0 - .03), "y+": sbox(x0 + .05, y1 + .03, x1 - .05, y1 + .2)}[k]
        g = z.intersection(free)
        ps = [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]
        a = sum(q.area for q in ps if q.intersects(st)) / z.area          # only the floor reached from this face (not the room behind a wall)
        if best is None or a > best[0]: best = (a, k)
    return best[1] if best else None


def attach(bid, lv, fx, walls, interior):
    """Give each piece of equipment its table row (eq, feet) and its front; set the heater's footprint to its pan; add 441's DH-1 and FD-B.
    Returns (fx, notes): notes are mismatches between the tour and the table (a missing piece, an unexpected one)."""
    from shapely.geometry import box as sbox
    from shapely.ops import unary_union
    R = rows(bid, lv); notes = []; used = set()
    kinds = {"furn": "furnace", "wh": "wh", "wd": "wdstack", "panel": "panel"}
    out = list(fx)
    if bid == "441" and str(lv) == "B":
        out.append(dict(t="dh", box=list(DH_TOUR), back=None, tag="DH-1", hung=True))
        out.append(dict(t="fd", box=[FD_TOUR[0] - .25, FD_TOUR[1] - .25, FD_TOUR[0] + .25, FD_TOUR[1] + .25], back=None, tag="FD-B"))
        kinds.update(dh="dh", fd="fd")
    for f in out:
        k = kinds.get(f["t"])
        if not k: continue
        r = next((r for r in R if r["kind"] == k and r["tag"] not in used), None)
        if r is None: notes.append(f"{bid} {lv}: {f['t']} {f['box']} is in the tour but not in the equipment table"); continue
        used.add(r["tag"]); e = ft(r)
        if k == "wh":                                            # the footprint is the pan, round the tank's centre
            cx, cy = (f["box"][0] + f["box"][2]) / 2, (f["box"][1] + f["box"][3]) / 2; h = e["W"] / 2
            f["box"] = [round(cx - h, 3), round(cy - h, 3), round(cx + h, 3), round(cy + h, 3)]
        f["eq"] = e
    for f in out:                                                # fronts, with every other fixture as an obstacle
        e = f.get("eq")
        if not e or e["kind"] not in ("furnace", "wh", "wdstack", "dh"): continue
        others = unary_union([sbox(*g["box"]) for g in out if g is not f and g["t"] not in ("panel", "fd") and g["box"][2] - g["box"][0] > .05 and g["box"][3] - g["box"][1] > .05])
        free = interior.difference(walls).difference(others)
        e["front"] = "y-" if e.get("hung") else front_of(f["box"], e["W"] if e["kind"] != "wh" else e["W"], free)
    if bid == "390":                                             # P sheets: a trapped funnel floor drain beside every heater (FD-A, FD-B, FD-C) takes its pan, T&P and the furnace condensate
        for f in list(out):
            e = f.get("eq")
            if not e or e["kind"] != "wh" or not e.get("front"): continue
            x0, y0, x1, y1 = f["box"]; k = e["front"]
            nx, ny = {"x-": (-1, 0), "x+": (1, 0), "y-": (0, -1), "y+": (0, 1)}[k]
            hit = None
            for dist in (0.75, 0.95, 0.6):
                for lat in (0.0, 0.5, -0.5):
                    px = (x0 + x1) / 2 + nx * ((x1 - x0) / 2 + dist) + (lat if ny else 0)
                    py = (y0 + y1) / 2 + ny * ((y1 - y0) / 2 + dist) + (lat if nx else 0)
                    bx = sbox(px - .3, py - .3, px + .3, py + .3)
                    if interior.buffer(-.05).contains(bx) and not bx.intersects(walls) and not any(bx.intersects(sbox(*g["box"])) for g in out if g["t"] not in ("fd", "panel") and g["box"][2] - g["box"][0] > .05 and g["box"][3] - g["box"][1] > .05):
                        hit = (px, py); break
                if hit: break
            if hit:
                tag = "FD-" + e["tag"][-1]
                out.append(dict(t="fd", box=[round(hit[0] - .25, 3), round(hit[1] - .25, 3), round(hit[0] + .25, 3), round(hit[1] + .25, 3)], back=None, tag=tag,
                                eq=dict(kind="fd", tag=tag, bid=bid, lv=str(lv), W=0.5, D=0.5, H=0.0, sched="2 in. funnel floor drain beside the heater: pan, T&P and condensate drain to it (air gap)", verify=False, src="P-001 detail 1", funnel=True)))
            else: notes.append(f"{bid} {lv}: no clear floor beside {e['tag']} for its funnel drain")
    for r in R:
        if r["tag"] not in used: notes.append(f"{bid} {lv}: {r['tag']} ({r['kind']}) is on the schedules but not in the tour")
    return out, notes


if __name__ == "__main__":
    for r in ROWS:
        print(f"{r['bid']} {r['lv']:>2} {r['tag']:6} {r['kind']:8} {r['W']:>5} x {r['D']:>5} x {r['H']:>5} in.  {'VERIFY ' if r['verify'] else ''}{r['src']}")
