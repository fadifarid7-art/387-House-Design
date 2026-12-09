"""Access panel behind every tub mixer (owner, 6 Dec 2026: "an access panel on all tub mixers from the start").

For each tub the valve sits on the wet wall at one END of the tub (pano_furnish.tub). The mixer is reached from the far face of that wall, through a
12 x 12 in. panel (14 x 14 in. with its frame) centred on the valve, 3'-2" to 4'-3" up. This picks the end whose far side is clear room (not the
foundation or the outside, not a fixture or a bed), records it on the tub (`valve` = the world side of the valve end, `ap` = wall thickness, the room
behind, and the panel's centre height) and returns notes for tubs with no reachable side.
"""
from shapely.geometry import box as sbox, Point

SIDES = {"x-": (-1, 0), "x+": (1, 0), "y-": (0, -1), "y+": (0, 1)}


def attach(bid, lv_id, fx, furn, walls, interior, rooms):
    notes = []
    for f in fx:
        if f["t"] != "tub": continue
        x0, y0, x1, y1 = f["box"]
        longx = (x1 - x0) > (y1 - y0)
        ends = ("x-", "x+") if longx else ("y-", "y+")
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        best = None
        for sd in ends:
            vx, vy = SIDES[sd]
            ex = (x0 if vx < 0 else x1) if vx else cx
            ey = (y0 if vy < 0 else y1) if vy else cy
            if not walls.buffer(.15).contains(Point(ex + vx * .04, ey + vy * .04)): continue          # no wall at this end (the tub's own end wall is within 1.8 in.)
            off = None; inwall = False
            for k in range(1, 80):
                d = k * .02
                p = Point(ex + vx * d, ey + vy * d)
                if walls.contains(p): inwall = True; continue
                if inwall and interior.contains(p): off = d; break                              # QC: the far face, past the wall (not the gap at the tub)
            if off is None or off > 1.0: continue                                              # the wall runs into the foundation or the outside
            free = interior.difference(walls)
            part = [g for g in getattr(free, "geoms", [free]) if g.buffer(1e-6).contains(Point(ex + vx * (off + .05), ey + vy * (off + .05)))]
            if not part or part[0].area < 5.0: continue                                       # QC: a sealed void behind the wall is no room to reach from
            # a 14 x 14 in. panel at the valve, 1 ft in front of it clear of fixtures and tall furniture
            px, py = ex + vx * (off + .5), ey + vy * (off + .5)
            win = sbox(px - .65, py - .65, px + .65, py + .65)
            blocked = [o for o in fx if o is not f and o["t"] not in ("rug",) and sbox(*o["box"]).intersects(win)]
            blocked += [o for o in furn if o["t"] not in ("rug", "art", "pendant") and sbox(*o["box"]).buffer(-.02).intersects(win)]
            if not interior.buffer(.05).contains(win): blocked.append({"t": "wall"})
            room = next((r["name"] for r in rooms if r["rect"][0] <= px <= r["rect"][2] and r["rect"][1] <= py <= r["rect"][3]), "?")
            cand = (len(blocked), 0 if not room.startswith("Bath") else 1, sd, round(off, 3), room, [o["t"] for o in blocked])
            if best is None or cand[:2] < best[:2]: best = cand
        if best is None or best[0] > 0:
            # no room behind either end wall (outside, the foundation, a pipe chase or a fixture): the panel goes in the tub's own end wall, beside the mixer
            wend = [sd for sd in ends if walls.buffer(.15).contains(Point((x0 if SIDES[sd][0] < 0 else x1) + SIDES[sd][0] * .04 if SIDES[sd][0] else cx,
                                                                         (y0 if SIDES[sd][1] < 0 else y1) + SIDES[sd][1] * .04 if SIDES[sd][1] else cy))]
            notes.append(f"{bid} {lv_id}: tub {f['box']}: no clear room behind its end walls: the mixer's access panel is in the tub's own end wall, beside the valve"
                         + (f" (blocked by {best[5]} on {best[2]})" if best else ""))
            if not wend: continue
            f["valve"] = wend[-1]; f["ap"] = dict(side=wend[-1], off=0.0, z=3.78, room="tub enclosure", size=1.0, frame=14 / 12, inside=True)
            continue
        f["valve"] = best[2]; f["ap"] = dict(side=best[2], off=best[3], z=3.78, room=best[4], size=1.0, frame=14 / 12)
    return notes
