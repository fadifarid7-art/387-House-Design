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
POST_LVLS = {"B-1": ("1",), "B-2": ("2",), "B-3": ("1",), "B-4": ("B",)}


def post_box(p, half=.2):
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
        if b["layer"] == "Bj":                                                               # the basement's cables: under the beam
            for f, pts in ed.ROUTES.get("B", []):
                if LineString(pts).intersects(sh): out.append(("NOTE", f"{b['tag']}: feeder {f} passes under the beam, fastened to its underside"))
        if len(out) == n0 or all(k == "NOTE" for k, _ in out[n0:]):
            out.append(("OK", f"{b['tag']} ({'needed' if b['need'] else 'if bearing'}): nothing crosses it; its posts are clear"))
    return out


if __name__ == "__main__":
    for k, t in checks(): print(f"{k:6s} {t}")
