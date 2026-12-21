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
    dict(tag="AH-1", bid="441", lv="1", kind="furnace", ahu=True, sched="Air handler, heat pump split, 2 ton, DOWNFLOW (kit DFKE-02), heat kit HKTSD10X1 10 kW with its breaker disconnect (e.g. Goodman AMST24BU1300); owner 14 Dec 2026: all-electric, no furnace",
         W=17.5625, D=21.0, H=45.0, flow="down", coil=0, plat=0, plenum="return", src="b441_mr.FURN / FURN_Z['1'] (cabinet 0-3.75 ft, return box on top); Goodman AMST24BU1300 spec sheet SS-GAMST-R32: 45 x 17-9/16 x 21 in. (H x W x D)", verify=False),
    dict(tag="AH-2", bid="441", lv="2", kind="furnace", ahu=True, sched="Air handler, heat pump split, 1.5 ton, wall-mount, upright on a 16 in. return platform, 8 kW strips and pull-type disconnect built in (e.g. Goodman AWST18SU1308)",
         W=20.25, D=16.125, H=36.0, flow="up", coil=0, plat=16, plenum="supply", src="b441_mr.FURN / FURN_Z['2'] (platform 0-16 in., cabinet to 4.33 ft, supply plenum on top); Goodman AWST18SU1305 spec sheet SS-GAWST-R32: 36 x 20-1/4 x 16-1/8 in. (H x W x D)", verify=False),
    dict(tag="WH-1", bid="441", lv="1", kind="wh", fuel="electric", leak_builtin=True, sched="Electric water heater 55 gal tall, 4,500 W, 240 V, 22-1/4 in. dia., 26 in. pan, leak detection and shutoff built in (e.g. Rheem Gladiator XE55T12CS45U0 or equal)",
         W=26, D=26, H=57.0, tank=22.25, stand=0, top=57.0, xtank=True, src="b441_mr.WH_R / PAN_R / WH_XTANK; Rheem Gladiator XE55T12CS45U0: 22-1/4 in. dia., 57 in. high, 4,500 W, 240 V (Home Depot); standing in its 26 in. pan, no stand, no vent", verify=False),
    dict(tag="WH-2", bid="441", lv="2", kind="wh", fuel="electric", leak_valve=False, sched="Electric water heater 50 gal tall, 4,500 W, 240 V, 20-1/4 in. dia., 26 in. pan, no separate leak shutoff valve (owner, 14 Dec 2026) (e.g. Rheem Performance XE50T06ST45U1 or equal)",
         W=26, D=26, H=58.875, tank=20.25, stand=0, top=58.875, xtank=True, src="b441_mr.WH_R / PAN_R / WH_XTANK; Rheem Performance XE50T06ST45U1: 20-1/4 in. dia., 58-7/8 in. high, 4,500 W, 240 V (Home Depot); standing in its 26 in. pan, no stand, no vent", verify=False),
    dict(tag="DH-1", bid="441", lv="B", kind="dh", sched="Dehumidifier, ducted, 70 pints/day (e.g. Santa Fe Compact70, 12 W x 12 H x 21 L in., 8 in. collars, hanging kit 4036695), HUNG in a joist bay (owner, 6 Dec 2026), 8 in. discharge collar reduced to 6 in. into AH-1's trunk, exposed 3/4 in. condensate line down the wall to FD-B",
         W=12, D=21, H=12, stand=0, hung=True, collar=8, src="Santa Fe Compact70 data sheet: 12 x 12 x 21 in., 55 lb, 8 in. collars (https://www.domyown.com/msds/SF-Compact70-Data-Sheet.pdf); place: b441_mr.DH (MB-001, MB-101)", verify=False),
    dict(tag="FD-B", bid="441", lv="B", kind="fd", sched="Funnel floor drain beside DH-1 (trapped, under the slab): DH-1's condensate line ends INSIDE its funnel, below the rim (air break, IPC 802.2)",
         W=6, D=6, H=0, funnel=True, src="b441_mr.FD_B (PB-201); owner, 21 Dec 2026: the line into the drain, not spraying at it", verify=False),
    dict(tag="P-1", bid="441", lv="1", kind="panel", sched="200 A, 40-space main-breaker load center, flush", W=14.25, D=3.75, H=39.37, spaces=40,
         src="b441_eq.PANELS / b441_e (40 spaces); box: Square D HOM4080M200PC: 14.25 W x 39.37 H x 3.75 D in. (https://www.homedepot.com/p/204836375)", verify=False),
    dict(tag="P-2", bid="441", lv="2", kind="panel", sched="200 A, 40-space main-breaker load center, flush", W=14.25, D=3.75, H=39.37, spaces=40, src="as P-1", verify=False),
    dict(tag="SP-B", bid="441", lv="B", kind="panel", sched="100 A main, 20-space panel (basement shutoff)", W=14.25, D=3.75, H=20.92, spaces=20,
         src="b441_eq.PANELS / b441_e (20 spaces); box: Square D HOM2040M100PC: 14.25 W x 20.92 H x 3.75 D in. (https://www.standardelectricsupply.com/Square-D-HOM2040M100PC-Homeline-Main-Breaker-Loadcenter)", verify=False),
    # ---- 390 Forest (M-001 equipment schedule; P-001; build390 fixture boxes; b390_e PANEL)
    dict(tag="AH-A", bid="390", lv="3", kind="furnace", ahu=True, sched="Air handler, wall-mount, 1.5 ton, 600 CFM, 5 kW backup heat strips and pull-out disconnect built in (Goodman AWST18SU1305), on a sealed return box; heat pump HP-A outdoors (Goodman GLZS4BA1810)",
         W=20.25, D=16.125, H=36, flow="up", coil=0, plat=14, plenum="supply", src="M-001; Goodman AWST wall-mount air handler: 20-1/4 W x 16-1/8 D x 36 H in., upright only, supply out the top, return into its bottom (owner's data, 14 Dec 2026); sealed return box under it 14 in. (assumed)", verify=False),
    dict(tag="AH-B", bid="390", lv="4", kind="furnace", ahu=True, sched="Air handler, wall-mount, 1.5 ton, 600 CFM, 5 kW backup heat strips and pull-out disconnect built in (Goodman AWST18SU1305), on a sealed return box; heat pump HP-B outdoors (Goodman GLZS4BA1810)",
         W=20.25, D=16.125, H=36, flow="up", coil=0, plat=14, plenum="supply", src="as AH-A", verify=False),
    dict(tag="AH-C", bid="390", lv="5", kind="furnace", ahu=True, sched="Air handler, wall-mount, 2 ton, 700 CFM, 10 kW backup heat strips and pull-out disconnect built in (Goodman AWST24SU1310), on a sealed return box; heat pump HP-C outdoors (Goodman GLZS4BA2410); zone panel ZP-C and bypass damper BP-C on it",
         W=20.25, D=16.125, H=36, flow="up", coil=0, plat=14, plenum="supply", src="as AH-A", verify=False),
    dict(tag="WH-A", bid="390", lv="3", kind="wh", fuel="electric", leak_valve=False, sched="Electric water heater 50 gal tall, 4,500 W, 240 V, 20-1/4 in. dia., on a 6 in. stand in a 24 in. pan (e.g. Rheem Performance XE50T06ST45U1 or equal)",
         W=24, D=24, H=64.875, tank=20.25, stand=6, top=64.875, xtank=True, src="P-001; Rheem Performance XE50T06ST45U1: 20-1/4 in. dia., 58-7/8 in. high, 4,500 W, 240 V, 61 gal first hour (Home Depot), on the 6 in. stand; no vent, no gas", verify=False),
    dict(tag="WH-B", bid="390", lv="4", kind="wh", fuel="electric", leak_valve=False, sched="as WH-A", W=24, D=24, H=64.875, tank=20.25, stand=6, top=64.875, xtank=True, src="as WH-A", verify=False),
    dict(tag="WH-C", bid="390", lv="5", kind="wh", fuel="electric", leak_builtin=True, sched="Electric water heater 55 gal tall, 4,500 W, 240 V, 22-1/4 in. dia., on a 6 in. stand in a 26 in. pan, leak detection and shutoff built in (e.g. Rheem Gladiator XE55T12CS45U0 or equal); serves the upper flat and the attic",
         W=26, D=26, H=63.0, tank=22.25, stand=6, top=63.0, xtank=True, src="P-001; Rheem Gladiator XE55T12CS45U0: 22-1/4 in. dia., 57 in. high, 4,500 W, 240 V, 74 gal first hour (Home Depot), on the 6 in. stand; no vent, no gas", verify=False),
    # owner, 20 Dec 2026: every 390 dryer is a VENTLESS heat-pump dryer (LG DLHC5502W, 27 W x 32-1/4 D x 39 H in.): no dryer duct, no wall cap.
    # D = the washer's depth, D2 = the dryer's (fronts flush on the stacking kit, the dryer's extra 2 in. at the back: render notes 22, 46), H1 = the washer's height
    dict(tag="W/D-A", bid="390", lv="3", kind="wdstack", sched="Stacked front-load washer / ventless heat-pump dryer, 27 in. (owner: stacked is fine; 20 Dec 2026: ventless, no dryer vent) (e.g. LG WM3400CW + DLHC5502W)",
         W=27, D=30.25, D2=32.25, H1=39.0, H=78.0, src="LG WM3400CW washer 27 x 39 x 30-1/4 in. (https://www.lg.com/us/support/products/documents/WM3400CW_Spec_Sheet.pdf) + DLHC5502W ventless heat-pump dryer 27 x 39 x 32-1/4 in. (owner, 20 Dec 2026) on the stacking kit", verify=False),
    dict(tag="W/D-C", bid="390", lv="5", kind="wdstack", sched="Stacked front-load washer / ventless heat-pump dryer, 27 in., at the west end of the kitchen's north run (owner, 11 Dec 2026: pantry out, one 36 in. top; 20 Dec 2026: ventless)",
         W=27, D=30.25, D2=32.25, H1=39.0, H=78.0, src="as W/D-A", verify=False),
    dict(tag="P-A", bid="390", lv="3", kind="panel", sched="200 A, 40-space panel, 125 A main (b390_eq.MAIN), flush", W=14.25, D=3.75, H=39.37, spaces=40, src="b390_e.PANEL; box: Square D HOM4080M200PC: 14.25 W x 39.37 H x 3.75 D in. (https://www.homedepot.com/p/204836375)", verify=False),
    dict(tag="P-B", bid="390", lv="4", kind="panel", sched="200 A, 40-space panel, 125 A main (b390_eq.MAIN), flush", W=14.25, D=3.75, H=39.37, spaces=40, src="b390_e.PANEL; box: Square D HOM4080M200PC: 14.25 W x 39.37 H x 3.75 D in. (https://www.homedepot.com/p/204836375)", verify=False),
    dict(tag="P-C", bid="390", lv="5", kind="panel", sched="200 A, 40-space panel, 150 A main (b390_eq.MAIN), flush", W=14.25, D=3.75, H=39.37, spaces=40, src="b390_e.PANEL; box: Square D HOM4080M200PC: 14.25 W x 39.37 H x 3.75 D in. (https://www.homedepot.com/p/204836375)", verify=False),
]

# 441's basement DH-1 (hung in its joist bay) and FD-B: the M and P sets' own spots (b441_mr.DH, b441_mr.FD_B), read at attach time.

# 441 Apt A (first floor) and Apt B (second floor): the 24 in. dryer under each kitchen's south counter (b441_draft.KDRY; fixture 'uw' tag D in the tour)
# is a VENTLESS heat-pump dryer (owner, 20 Dec 2026). Not a ROWS entry: it is a cabinet-run appliance, drawn by the kitchen code at the cabinet's box,
# so attach() only labels it (model, sizes) and gives it no equipment geometry. Its box is the cabinet space: the south run is 26 in. deep (owner, 21 Dec 2026,
# b441_draft.KSOUTH_Y), so the 25.8 in. dryer's front and the washer's (aligned to it) are flush with the cabinet faces.
UW_DRYER_441 = dict(tag="D", sched="Ventless heat-pump dryer, 24 in., 240 V, 30 A receptacle, under the kitchen's south counter (owner, 20 Dec 2026) (e.g. Samsung DV25B6800HW)",
                    model="Samsung DV25B6800HW", W=23.6, D=25.8, H=33.5, src="Samsung DV25B6800HW ventless heat-pump dryer, 23.6 W x 25.8 D x 33.5 H in., 240 V (b441_draft.KDRY; E set 30 A circuit)", verify=True)


def rows(bid, lv): return [r for r in ROWS if r["bid"] == bid and r["lv"] == str(lv)]


def ft(r):
    """The row in feet (W, D, H and the other inch sizes)."""
    o = dict(r)
    for k in ("W", "D", "H", "coil", "plat", "tank", "stand", "top", "collar", "D2", "H1"):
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
    if bid == "441" and str(lv) in ("1", "2"):                   # the under-counter dryer: labelled, sizes in inches (UW_DRYER_441)
        for f in out:
            if f["t"] == "uw" and f.get("tag") == "D":
                f["model"] = UW_DRYER_441["model"] + " ventless heat-pump dryer"; f["size_in"] = [UW_DRYER_441[k] for k in ("W", "D", "H")]
    if bid == "441" and str(lv) == "B":
        import b441_mr as mr
        fd = mr.FD_B
        out.append(dict(t="dh", box=list(mr.DH["box"]), back=None, tag="DH-1", hung=True))
        out.append(dict(t="fd", box=[fd[0] - .25, fd[1] - .25, fd[0] + .25, fd[1] + .25], back=None, tag="FD-B"))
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
    if bid == "390":                                             # P sheets: a trapped funnel floor drain beside every heater (FD-A, FD-B, FD-C) takes its pan, T&P and the air handler's condensate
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
    for r in ROWS + [dict(UW_DRYER_441, bid="441", lv="1/2", kind="uw")]:
        print(f"{r['bid']} {r['lv']:>2} {r['tag']:6} {r['kind']:8} {r['W']:>5} x {r['D']:>5} x {r['H']:>5} in.  {'VERIFY ' if r['verify'] else ''}{r['src']}")
