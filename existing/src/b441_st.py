"""441 Baird St: the beams (layout D-101 to D-103) against every trade. Owner, 4 Dec 2026: add the beams and adjust the other sets.

A beam is flush with the joists of the ceiling it sits in, so nothing in that joist layer may cross it: no duct, pipe, boot or riser, and no
recessed light within BEAM_CLR. Its posts stand in walls, so no switch, receptacle, panel, register or pipe in the wall at a post. Cables on
the unfinished basement ceiling pass under a flush beam (fastened to its underside), which is reported, not refused.

python3 src/b441_st.py prints the checks."""
import os
import sys

from shapely.geometry import LineString, Point, box

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_draft as d  # noqa: E402
import b441_mr as mr  # noqa: E402
import b441_pr as pr  # noqa: E402
import b441_ed as ed  # noqa: E402

ZONE = {"1": "j2", "A": "at", "Bj": "bj"}                     # a beam's joist layer in the mechanical model -> the plumbing zone
POST_LVLS = {"B-1": ("1",), "B-2": ("2",), "B-3": ("1",)}


def post_box(p, half=.2):   # a nominal 4-3/4 in. post; the engineer sets the real size (a few pipes and stacks pass within an inch of a post: listed to the owner)
    return box(p[0] - half, p[1] - half, p[0] + half, p[1] + half)


def checks():
    out = []
    B = mr.bands(); M = mr.layout()
    if not any(ed.DEV.values()): ed.build()
    for b in d.BEAMS:
        sh = d.beam_shape(b); n0 = len(out)
        for x in B[b["layer"]]:                                                              # ducts, boots, risers, line sets in the same layer
            if not x["shape"].is_empty and x["shape"].intersects(sh): out.append(("CLASH", f"{b['tag']}: {x['tag']} crosses the beam"))
        for p in pr.PIPES:                                                                   # pipes in its joists
            if p["zone"] == ZONE[b["layer"]] and LineString(p["pts"]).buffer(pr.ODIN[p["size"]] / 24).intersects(sh):
                out.append(("CLASH", f"{b['tag']}: {p['sy']} {p['size']} in. ({p['lvl']}) crosses the beam"))
        for r in M["regs"] + M["rets"]:                                                      # ceiling / floor grilles in its layer
            if r.get("kind") in ("ceil", "floor") and r["fl"] == b["lvl"] and Point(r["p"]).distance(sh) < .5:
                out.append(("CLASH", f"{b['tag']}: grille {r.get('tag') or r.get('name')} within 6 in. of the beam"))
        for x in ed.DEV[b["lvl"]]:                                                           # recessed lights, fans, alarms on that ceiling
            if x["n"] == (0, 0) and Point(x["p"]).distance(sh) < ed.BEAM_CLR - .02:
                out.append(("CLASH", f"{b['tag']}: ceiling device {x['k']} at ({x['p'][0]:.1f}, {x['p'][1]:.1f}) on the beam"))
        for q in b["posts"]:                                                                 # the posts, in their walls
            pb = post_box(q)
            for fl in POST_LVLS[b["tag"]]:
                for x in ed.DEV[fl]:
                    if x["n"] != (0, 0) and Point(x["p"]).distance(pb) < .25: out.append(("CLASH", f"{b['tag']}: post at {q} meets {x['k']} at {x['p']}"))
                for r in M["regs"] + M["rets"]:
                    if r["fl"] == fl and r.get("kind") not in ("ceil", "floor") and Point(r["p"]).distance(pb) < .5:
                        out.append(("CLASH", f"{b['tag']}: post at {q} meets grille {r.get('tag') or r.get('name')}"))
                for p in pr.PIPES:
                    if p["lvl"] == fl and LineString(p["pts"]).buffer(pr.ODIN[p["size"]] / 24).intersects(pb):
                        out.append(("CLASH", f"{b['tag']}: post at {q} meets {p['sy']} {p['size']} in."))
                for r in pr.RISERS:
                    if r["lvl"] == fl and Point(r["p"]).distance(pb) < .15: out.append(("CLASH", f"{b['tag']}: post at {q} meets riser {r['say']}"))
        for q in b["posts"]:                                                                 # a post never stands in a door, bifold or window opening
            pb = post_box(q, .25)
            for fl in POST_LVLS[b["tag"]]:
                Lf = d.basement() if fl == "B" else d.flat(fl)
                for o in list(Lf["doors"]) + list(Lf["bifolds"]) + list(Lf["windows"]):
                    ax_, w, a0, a1 = o[0], o[1], o[2], o[3]
                    if o[0] in ("win",): ax_, w, a0, a1 = o[1], o[2], o[3], o[4]
                    ob = box(w - .2, a0, w + .2, a1) if ax_ == "v" else box(a0, w - .2, a1, w + .2)
                    if ob.intersects(pb): out.append(("CLASH", f"{b['tag']}: post at {q} stands in the opening {o[0]} {o[1:4]}"))
        if b["layer"] == "Bj":                                                               # the basement's cables: under the beam
            for f, pts in ed.ROUTES.get("B", []):
                if LineString(pts).intersects(sh): out.append(("NOTE", f"{b['tag']}: feeder {f} passes under the beam, fastened to its underside"))
        if len(out) == n0 or all(k == "NOTE" for k, _ in out[n0:]):
            out.append(("OK", f"{b['tag']} ({'needed' if b['need'] else 'if bearing'}): nothing crosses it; its posts are clear"))
    return out


def dh_checks():
    """DH-1 (dehumidifier in the storage, owner 5 Dec 2026; HUNG in a joist bay, owner 6 Dec 2026) and its floor drain FD-B: the room, the bay it hangs
    in, the trunk it discharges into, the pipes in the joists, the headroom and service under it, the drain, the receptacle and FD-B's vent."""
    out = []
    ok = lambda c, t_ok, t_bad: out.append(("OK", t_ok) if c else ("PROBLEM", t_bad))
    room = mr.room_shape("B", "Storage"); u = box(*mr.DH["box"]); sw = mr.swings("B")
    ok(room.contains(u), "DH-1 hangs inside the storage room", "DH-1 is not inside the storage room")
    js = [x for x in mr.joist_xs() if u.bounds[0] - .2 < x < u.bounds[2] + .2]
    gap = min(abs(x - c) - mr.JOISTS["w"] / 2 for x in js for c in (u.bounds[0], u.bounds[2])) if js else 9
    ok(not any(u.bounds[0] < x < u.bounds[2] for x in mr.joist_xs()) and gap >= .5 / 12, f"DH-1 fits its joist bay ({gap * 12:.1f} in. to the joists each side, joists assumed)",
       "DH-1 does not fit between two joists")
    bot = mr.J - mr.DH["hang"]
    ok(bot >= 6 + 4 / 12, f"DH-1 hangs to {bot * 12:.0f} in. over the floor (storage 6'-4\" min.)", f"DH-1 hangs to {bot * 12:.0f} in.: under the storage's 6'-4\"")
    ok(not any(u.intersects(pb) for pb in mr.panel_boxes("B")), "DH-1 is clear of SP-B's working space", "DH-1 is in SP-B's working space")
    trunk = next(x for x in mr.bands()["B"] if x["tag"] == "trunk 1")
    dc = next(x for x in mr.bands()["B"] if x["tag"] == "DH-1 discharge")["shape"]
    ok(dc.touches(trunk["shape"]) or dc.intersection(trunk["shape"]).area < .01 and dc.distance(trunk["shape"]) < .02,
       f"DH-1's 8 x 6 in. reducer reaches trunk 1's north face ({(dc.bounds[3] - dc.bounds[1]) * 12:.1f} in. long)", "DH-1's discharge does not reach trunk 1")
    ok(not u.intersects(trunk["shape"]), "DH-1 itself stays clear of trunk 1", "DH-1 hangs into trunk 1")
    wet = [p for p in pr.PIPES if p["lvl"] in ("B", "1") and p["zone"] in ("bj", "bu") and LineString(p["pts"]).buffer(pr.ODIN[p["size"]] / 24).intersects(u)]
    ok(not wet, "no pipe in the joists or under them crosses DH-1's bay", f"{len(wet)} pipe(s) cross DH-1's bay: {[(p['sy'], p['size']) for p in wet][:3]}")
    fb = Point(mr.FD_B)
    ok(room.contains(fb) and not fb.buffer(.5).intersects(sw), "FD-B is in the storage room, clear of the door swing", "FD-B is out of the room or in a door swing")
    dist = u.distance(fb)
    ok(dist <= 1.5, f"FD-B is {dist * 12:.0f} in. (in plan) from the unit's north end: its condensate line drops the north wall to it", f"FD-B is {dist:.1f} ft from the unit")
    pl = Point(mr.DH["plug"]); ok(pl.distance(u) <= 1.0, f"DH-1's receptacle is {pl.distance(u) * 12:.0f} in. from the unit", "DH-1's receptacle is more than 1 ft from the unit")
    ok(any(x["tag"] == "DH" for x in ed.DEV["B"]), "DH-1's receptacle is on the basement power plan", "DH-1's receptacle is missing from the power plan")
    ok(not u.intersects(sw.buffer(.1)), "DH-1 hangs clear of the storage door's swing (its filter end reached from a step stool)", "DH-1 hangs over a door swing")
    vx = pr.FDB_PIPE[0]
    for sy in ("CW", "HW", "G"):                                                                         # nothing of ours meets the drain arm / vent in the north wall
        bad = [p for p in pr.PIPES if p["lvl"] == "B" and p["sy"] == sy and p["zone"] in ("bw", "slab") and LineString(p["pts"]).distance(Point(vx, pr.FDB_PIPE[1])) < .15]
        ok(not bad, f"no {sy} pipe meets FD-B's vent riser", f"{sy} pipe meets FD-B's vent riser")
    return out


if __name__ == "__main__":
    for k, t in checks() + dh_checks(): print(f"{k:6s} {t}")
