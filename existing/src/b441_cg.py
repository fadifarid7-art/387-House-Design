"""441 Baird St, construction sets (demolition, structure, insulation and air sealing, finishes): the ONE geometry model they all draw from.

What is known: today's walls (the phone scan, 4 in. thick, good to about 2 in.) and the owner-approved layout (b441_draft.py). From those two
this module works out, level by level and wall by wall:
  REMOVE  a stretch of today's wall that is not on a wall of the approved layout (so it comes out; the old chimney too),
  KEEP    a stretch of today's wall that is on one (it stays as bare framing, then is re-lined),
  NEW     a stretch of the approved layout's wall with no old wall under it.
Each stretch is a straight run with an id (R1.., N1..), its ends, its length, and, for the structure sheets, what it probably carries.

Everything about the framing is ASSUMED until a ceiling is opened (b441_draft.py): joists north-south, 2 x 10 at 16 in.; the east-west walls are
the ones that can be bearing. The 1911 inspection report (wood siding, brick foundation, cracked joists, insect damage) is in the notes, not here.
Frame: +x west, +y south (true north is down the sheet).
"""
import math
import os
import sys

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_draft as d  # noqa: E402

T = d.T
XTOL = .12                                        # ft: where a wall CROSSES or butts another (not alongside it) only its own footprint counts, so no stub is left at a junction
SHIFT = .17                                       # ft (2 in.): a kept old wall farther than this from its layout line is listed as "stays, verify the offset"
TOL = .45                                         # ft: a scanned wall within this of a layout wall is "the same wall" (the scan is good to about 2 in.)
CHIM = {"B": d.CHIMNEY, "1": (12.56, 19.17, 14.86, 24.6), "2": (12.56, 19.17, 14.86, 24.6)}   # the old chimney, each level (D-101..D-103)
LV = {"B": "Basement", "1": "First floor", "2": "Second floor"}
BELOW = {"1": "B", "2": "1"}


def scan_pieces(fl):
    """Each old wall piece of a level as a thin polygon (feet, the drawn frame)."""
    sc = d.SCAN[d.SCAN_FL[fl]]; ox, oy = d.ORG[fl]; out = []
    for w in sc["walls"]:
        pts = [((p[0] - ox) / 12, (p[1] - oy) / 12) for p in w["pts"]]
        if len(pts) < 4: continue
        g = Polygon(pts).buffer(0)
        if not g.is_empty and g.area > .05 and g.area / (g.length / 2) < .55: out.append(g)      # thin pieces only: the scan also holds filled outlines
    return out


def today(fl):
    return unary_union(scan_pieces(fl))


def layout_walls(fl):
    """The approved layout's walls as boxes, door gaps NOT cut: the shell's four (or more) sides, then the partitions."""
    key = fl
    shell = d.SHELL[key]
    boxes = []
    n = len(shell)
    for i in range(n):                           # each side of the shell: a wall T thick inside the outer face
        (x0, y0), (x1, y1) = shell[i], shell[(i + 1) % n]
        if y0 == y1: boxes.append(box(min(x0, x1), y0 - (0 if _inside(shell, (x0 + x1) / 2, y0 + .1) else T), max(x0, x1), y0 + (T if _inside(shell, (x0 + x1) / 2, y0 + .1) else 0)))
        else: boxes.append(box(x0 - (0 if _inside(shell, x0 + .1, (y0 + y1) / 2) else T), min(y0, y1), x0 + (T if _inside(shell, x0 + .1, (y0 + y1) / 2) else 0), max(y0, y1)))
    L = d.basement() if fl == "B" else d.flat(fl)
    boxes += [box(*w) for w in L["walls"]]
    return boxes


def _inside(poly, x, y):
    return Polygon(poly).contains(Point(x, y))


def runs(center, keep_fn, step=.2):
    """Walk a centre line; return [(a, b)] stretches where keep_fn(point) is False (a stretch = (x0, y0, x1, y1))."""
    (x0, y0), (x1, y1) = center
    L = math.dist((x0, y0), (x1, y1)); n = max(int(L / step), 1); out = []; cur = None
    for i in range(n + 1):
        t = i / n; p = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
        if not keep_fn(p):
            if cur is None: cur = [p, p]
            else: cur[1] = p
        elif cur is not None: out.append(tuple(cur)); cur = None
    if cur is not None: out.append(tuple(cur))
    return out


def centerline(g):
    """The long centre line of a thin polygon."""
    r = g.minimum_rotated_rectangle
    c = list(r.exterior.coords)[:4]
    e = [(math.dist(c[i], c[(i + 1) % 4]), i) for i in range(4)]
    (l0, i0) = max(e)
    a, b = c[i0], c[(i0 + 1) % 4]; a2, b2 = c[(i0 + 3) % 4], c[(i0 + 2) % 4]
    return ((a[0] + a2[0]) / 2, (a[1] + a2[1]) / 2), ((b[0] + b2[0]) / 2, (b[1] + b2[1]) / 2), l0


def _merge(segs, tol=.35, gap=.7):
    """Join collinear stretches that touch (same line, ends within `gap`)."""
    segs = [list(s) for s in segs]; changed = True
    while changed:
        changed = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a, b = segs[i], segs[j]
                ha = abs(a[2] - a[0]) >= abs(a[3] - a[1]); hb = abs(b[2] - b[0]) >= abs(b[3] - b[1])
                if ha != hb: continue
                if ha and abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) < tol and max(min(a[0], a[2]), min(b[0], b[2])) - min(max(a[0], a[2]), max(b[0], b[2])) < gap:
                    y = (a[1] + a[3] + b[1] + b[3]) / 4; xs = [a[0], a[2], b[0], b[2]]; segs[i] = [min(xs), y, max(xs), y]; del segs[j]; changed = True; break
                if (not ha) and abs((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2) < tol and max(min(a[1], a[3]), min(b[1], b[3])) - min(max(a[1], a[3]), max(b[1], b[3])) < gap:
                    x = (a[0] + a[2] + b[0] + b[2]) / 4; ys = [a[1], a[3], b[1], b[3]]; segs[i] = [x, min(ys), x, max(ys)]; del segs[j]; changed = True; break
            if changed: break
    return [tuple(s) for s in segs]


def _orient(box_or_pts):
    """'h' / 'v' for a layout box or a centre line given as ((x0, y0), (x1, y1)); 'd' for a diagonal."""
    if hasattr(box_or_pts, "bounds"):
        x0, y0, x1, y1 = box_or_pts.bounds; return "h" if (x1 - x0) >= (y1 - y0) else "v"
    (x0, y0), (x1, y1) = box_or_pts; dx, dy = abs(x1 - x0), abs(y1 - y0)
    if dy <= .3 * max(dx, .01) or dy < .25: return "h"
    if dx <= .3 * max(dy, .01) or dx < .25: return "v"
    return "d"


def _near_fn(boxes, orient):
    """A point test: 'is this point on one of `boxes`'? A box alongside the wall (same direction) counts within TOL (the scan's error);
    a box that crosses it counts only within its own footprint (XTOL), so a wall ends where the other begins."""
    par = unary_union([b for b in boxes if _orient(b) == orient]).buffer(TOL) if any(_orient(b) == orient for b in boxes) else None
    perp = unary_union([b for b in boxes if _orient(b) != orient]).buffer(XTOL) if any(_orient(b) != orient for b in boxes) else None
    def f(p):
        pt = Point(p)
        return (par is not None and par.contains(pt)) or (perp is not None and perp.contains(pt))
    return f


_CACHE = {}


def model(fl):
    """{'rem': [seg], 'new': [seg], 'today': polygon, 'layout': polygon} with seg = dict(id, a, b, len, axis, at)."""
    if fl in _CACHE: return _CACHE[fl]
    td = today(fl); lw = unary_union(layout_walls(fl)); ch = box(*CHIM[fl]).buffer(.25)
    lbx = layout_walls(fl)
    rem = []
    for g in scan_pieces(fl):
        a, b, L = centerline(g)
        if L < .8: continue
        near_l = _near_fn(lbx, _orient((a, b)))
        for s in runs((a, b), lambda p: near_l(p) and not ch.contains(Point(p))):
            if math.dist(s[0], s[1]) >= .5: rem.append((s[0][0], s[0][1], s[1][0], s[1][1]))
    new = []
    for bx in layout_walls(fl):
        x0, y0, x1, y1 = bx.bounds; hz = (x1 - x0) >= (y1 - y0)
        c = ((x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)) if hz else (((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1))
        near_t = _near_fn(scan_pieces(fl), _orient(bx))
        for s in runs(c, lambda p: near_t(p) and not ch.contains(Point(p))):
            if math.dist(s[0], s[1]) >= 1.2: new.append((s[0][0], s[0][1], s[1][0], s[1][1]))      # shorter bits are the scan's door gaps

    # KEEP, BUT OFF THE LINE: an old wall that counts as "the same wall" yet sits more than SHIFT from the layout's centre line (the two levels' scans
    # do not register to 2 in. everywhere). It stays (the layout line governs the new finish) but must be checked on site.
    shifted = []
    for g in scan_pieces(fl):
        a, b, L = centerline(g)
        if L < .8: continue
        o = _orient((a, b))
        if o == "d": continue
        pars = [bx for bx in lbx if _orient(bx) == o]
        def off_of(p, o=o, pars=pars):
            best = None
            for bx in pars:
                x0, y0, x1, y1 = bx.bounds
                if o == "h":
                    if not (x0 - .1 <= p[0] <= x1 + .1): continue
                    v = abs(p[1] - (y0 + y1) / 2)
                else:
                    if not (y0 - .1 <= p[1] <= y1 + .1): continue
                    v = abs(p[0] - (x0 + x1) / 2)
                if best is None or v < best: best = v
            return best
        def not_shifted(p, off_of=off_of):
            v = off_of(p)
            return v is None or v <= SHIFT or v > TOL + T / 2 or ch.contains(Point(p))
        for s_ in runs((a, b), not_shifted):
            if math.dist(s_[0], s_[1]) >= .8:
                mid = ((s_[0][0] + s_[1][0]) / 2, (s_[0][1] + s_[1][1]) / 2)
                shifted.append((s_[0][0], s_[0][1], s_[1][0], s_[1][1], off_of(mid)))

    def fin(segs, tag):
        out = []
        for x0, y0, x1, y1 in _merge(segs):
            hz = abs(x1 - x0) >= abs(y1 - y0)
            if hz and abs(y1 - y0) > .3: ax = "D"                       # a diagonal
            elif (not hz) and abs(x1 - x0) > .3: ax = "D"
            else: ax = "H" if hz else "V"
            out.append(dict(a=(x0, y0), b=(x1, y1), len=math.dist((x0, y0), (x1, y1)), axis=ax, at=(y0 + y1) / 2 if ax == "H" else (x0 + x1) / 2))
        if tag == "R":                                          # a run that is part chimney, part ordinary wall: split it where the chimney footprint ends
            zone = box(*CHIM[fl]).buffer(.7); split = []
            for s_ in out:
                ln_ = LineString([s_["a"], s_["b"]]); inz = ln_.intersection(zone)
                if s_["axis"] in ("H", "V") and not inz.is_empty and .8 < inz.length < s_["len"] - .8:
                    k = 0 if s_["axis"] == "H" else 1
                    lo, hi = min(s_["a"][k], s_["b"][k]), max(s_["a"][k], s_["b"][k]); zlo, zhi = inz.bounds[k], inz.bounds[k + 2]
                    cuts = sorted({round(max(lo, min(hi, v_)), 3) for v_ in (zlo, zhi)} - {lo, hi})
                    pts = [lo] + cuts + [hi]
                    for a_, b_ in zip(pts, pts[1:]):
                        A = (a_, s_["at"]) if k == 0 else (s_["at"], a_); B = (b_, s_["at"]) if k == 0 else (s_["at"], b_)
                        split.append(dict(a=A, b=B, len=b_ - a_, axis=s_["axis"], at=s_["at"]))
                else: split.append(s_)
            out = split
        out = [s for s in out if s["len"] >= .8]
        out.sort(key=lambda s: (round(min(s["a"][1], s["b"][1]) / 1.5), min(s["a"][0], s["b"][0])))
        for i, s in enumerate(out): s["id"] = f"{tag}{i + 1}"
        return out
    vs = []
    for x0, y0, x1, y1, off in shifted:
        hz = abs(x1 - x0) >= abs(y1 - y0)
        vs.append(dict(a=(x0, y0), b=(x1, y1), len=math.dist((x0, y0), (x1, y1)), axis="H" if hz else "V", at=(y0 + y1) / 2 if hz else (x0 + x1) / 2, off=off))
    vs.sort(key=lambda s_: (s_["axis"], round(s_["at"], 1), min(s_["a"][0], s_["b"][0], s_["a"][1], s_["b"][1])))
    out_v = []
    for s_ in vs:                                       # join collinear pieces (same line, 1 ft apart or less)
        if out_v and out_v[-1]["axis"] == s_["axis"] and abs(out_v[-1]["at"] - s_["at"]) < .15:
            p_ = out_v[-1]; k = 0 if s_["axis"] == "H" else 1
            lo = min(p_["a"][k], p_["b"][k]); hi = max(p_["a"][k], p_["b"][k]); lo2 = min(s_["a"][k], s_["b"][k]); hi2 = max(s_["a"][k], s_["b"][k])
            if lo2 - hi < 1.0:
                if s_["axis"] == "H": p_["a"] = (min(lo, lo2), p_["at"]); p_["b"] = (max(hi, hi2), p_["at"])
                else: p_["a"] = (p_["at"], min(lo, lo2)); p_["b"] = (p_["at"], max(hi, hi2))
                p_["len"] = math.dist(p_["a"], p_["b"]); p_["off"] = max(p_["off"], s_["off"]); continue
        out_v.append(dict(s_))
    for i, s_ in enumerate(out_v): s_["id"] = f"V{i + 1}"
    m = dict(rem=fin(rem, "R"), new=fin(new, "N"), shift=out_v, today=td, layout=lw, chimney=CHIM[fl])
    _CACHE[fl] = m
    return m


def windows(fl):
    """The windows that stay: the layout's own list (the old window in the closed-in recess is gone)."""
    return [w for w in (d.basement() if fl == "B" else d.flat(fl))["windows"] if w[0] == "win"]


def seg_shape(s, w=T + .12):
    return LineString([s["a"], s["b"]]).buffer(w / 2, cap_style=2)


def ft_in(v):
    i = round(v * 12); return f"{i // 12}'-{i % 12}\""


def fmt(s):
    """A stretch as words: 'east-west, y 14.6, x 15.4 to 19.9 (4'-6")'."""
    (x0, y0), (x1, y1) = s["a"], s["b"]
    if s["axis"] == "H": return f"E-W at y {s['at']:.1f}, x {min(x0, x1):.1f} to {max(x0, x1):.1f}"
    if s["axis"] == "V": return f"N-S at x {s['at']:.1f}, y {min(y0, y1):.1f} to {max(y0, y1):.1f}"
    return f"diagonal, ({x0:.1f}, {y0:.1f}) to ({x1:.1f}, {y1:.1f})"


# ------------------------------------------------------------------------------------------------ what a removed wall probably carries
def beam_for(fl, s):
    """The beam (b441_draft.BEAMS) whose line this removed wall lies on, or None."""
    for b in d.BEAMS:
        if b["lvl"] != fl and not (fl == "B" and b["lvl"] == "B"): continue
        if s["axis"] == "H" and abs(s["at"] - b["y"]) < .6 and min(s["a"][0], s["b"][0]) < b["x1"] and max(s["a"][0], s["b"][0]) > b["x0"]: return b
    return None


def carries(fl, s):
    """(status, words, beam tag or None) for a removed stretch: ASSUMES joists north-south, so east-west walls may bear, north-south walls do not."""
    mid = Point((s["a"][0] + s["b"][0]) / 2, (s["a"][1] + s["b"][1]) / 2)
    if box(*CHIM[fl]).buffer(.7).contains(mid) or s["axis"] == "D": return ("CHIMNEY", "the old chimney's walls and breast: brick, taken down with it (chimney notes)", None)
    # B-1 and B-2 belong to the middle line on the first and second floors; B-3 to the living room's wall (B-4, in the basement, is only a contingency)
    for tag, lvls in (("B-1", ("1",)), ("B-2", ("2",)), ("B-3", ("1", "2"))):
        b = next(x for x in d.BEAMS if x["tag"] == tag)
        if fl in lvls and s["axis"] == "H" and abs(s["at"] - b["y"]) < .8 and min(s["a"][0], s["b"][0]) < b["x1"] + .5 and max(s["a"][0], s["b"][0]) > b["x0"] - .5:
            return ("BEARING" if b["need"] else "MAYBE BEARING", f"on the {tag} line: {b['size']}" + ("" if b["need"] else ", only if the engineer finds it bearing"), tag)
    if s["axis"] == "H" and 17.9 < s["at"] < 19.6 and fl in ("1", "2", "B"):
        return ("CHECK", "old closet / laundry wall, about 4 ft (a quarter of the joist span) south of the basement's north foundation wall, nothing under it in the basement: probably only a partition. Open the ceiling above: if the joists lap or splice over it, shore it and ask the engineer (S-001)", None)
    if s["axis"] == "H": return ("CHECK", "east-west, across the joists, so it could bear: the engineer checks it when a ceiling is open", None)
    return ("NON-BEARING", "north-south, along the joists, so assumed non-bearing: check for a post or a point load above", None)


def supported_below(fl, s):
    """For a NEW stretch: does a wall of the level below stand under it (so its load goes straight down)? (ok, words)"""
    if fl == "B": return (True, "on the slab")
    below = BELOW[fl]
    lw = unary_union(layout_walls(below)).buffer(.2)                 # a wall's centre line within 2-1/2 in. of the face below: stacked (a 3 in. offset is not)
    beams = [d.beam_shape(b, .3) for b in d.BEAMS if b["lvl"] == fl or b["lvl"] == below]
    ln = LineString([s["a"], s["b"]])
    over = ln.intersection(lw).length + ln.intersection(unary_union(beams)).length if beams else ln.intersection(lw).length
    f = min(over / max(ln.length, .01), 1.0)
    if fl == "1" and max(s["a"][1], s["b"][1]) < 14.4: return (True, "over the solid-ground half: on the floor framing (verify)")
    extra = ""
    if abs(s["a"][0] - 12.565) < .4 and abs(s["b"][0] - 12.565) < .4 and fl in ("1", "2") and max(s["a"][1], s["b"][1]) > 18.0 and min(s["a"][1], s["b"][1]) < 20.8:
        extra = "; the basement storage door (y 18.0 to 20.8) is below: header or doubled joists over it"
    if fl == "2":
        for v in model("1")["shift"]:
            if LineString([v["a"], v["b"]]).buffer(.7).intersection(ln).length > .5:
                extra += f"; rests on the old wall {v['id']} on S-102, which is off the line (DM-102): only if it is confirmed or rebuilt on the line"
    if f > .8 and fl == "2":                                          # the wall below may itself be new and unsupported: the two floors' load lands on one doubled joist
        for ns in model("1")["new"]:
            if LineString([ns["a"], ns["b"]]).buffer(.35).intersection(ln).length > .5 * ln.length and not supported_below("1", ns)[0]:
                return (False, f"the wall below ({ns['id']} on S-102) is itself new, on a doubled joist: both floors load it. Blocking or a doubled joist for the two")
    if f > .8: return (True, "wall or beam below" + extra)
    if s["axis"] == "H": return (True, "across the joists: rides on them if it is only a partition; a wall or beam below if it must bear")
    if f > .3: return (False, f"{round(f * 100)} % over a wall or beam below; the rest needs a doubled joist or blocking")
    return (False, "no wall below: double the joist (or solid blocking at 24 in.) under it")


if __name__ == "__main__":
    for fl in ("B", "1", "2"):
        m = model(fl)
        print(LV[fl], "remove", len(m["rem"]), round(sum(s["len"] for s in m["rem"]), 1), "ft · new", len(m["new"]), round(sum(s["len"] for s in m["new"]), 1), "ft")
        for s in m["rem"]: print("  ", s["id"], fmt(s), f"{s['len']:.1f} ft", carries(fl, s)[0])
        for s in m["new"]: print("  ", s["id"], fmt(s), f"{s['len']:.1f} ft", supported_below(fl, s))
