"""441 Baird St: the rendered 3D sheets of the mechanical set (called from b441_m.py, which passes itself in as m).

MB-502  Apt A: the basement, with every duct on its ceiling
MB-503  Apt A: the first floor, where the air comes out and goes back
MB-504  Apt B: the second floor, its attic ducts and the hall soffit

Each level is modelled from the same numbers as the plans (b441_draft.py layout, b441_mr.py routes) and rendered by r3d.py: walls cut
4 ft above the floor as in a model house, glass where something is mounted higher than the cut. Seen from the north-east and above, so
the pictures sit the same way round as the plans (north toward the bottom of the sheet, east on the left)."""
import math

import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import b441_draft as d
import b441_mq as mq
import b441_mr as mr
import r3d
from r3d import BOARDS, CONCRETE, EARTH, GRASS, METAL, PLAIN, SIDING, TILE, R3

AZ, EL = -117, 40
CUT = 4.0                                            # the walls are cut this far above each floor
WALLC, CUTC = "#f3f1ec", "#474d55"
SUPM, RETM, STEELM, DARK = "#cbbfe6", "#b7d0ec", "#d6dade", "#4a4e56"   # supply and return sheet metal (tinted so they can be told apart), equipment
GLASS = "#cfe3ee"
WOODE = "#c4a67a"
INK = "#1d2026"


def rects_of(w):
    """A shape made of right angles, as plain rectangles (cut at each of its corners' x, then joined back along x)."""
    if w.is_empty: return []
    xs = sorted({x for g in (w.geoms if hasattr(w, "geoms") else [w]) for ring in [g.exterior, *g.interiors] for x, _y in ring.coords})
    xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 1e-7]
    out = []
    for a, b in zip(xs[:-1], xs[1:]):
        piece = w.intersection(box(a, -99, b, 99))
        for g in (piece.geoms if hasattr(piece, "geoms") else [piece]):
            if g.geom_type != "Polygon" or g.area < 1e-4: continue
            r = g.bounds
            if min(r[2] - r[0], r[3] - r[1]) < .02: continue
            if abs(g.area - (r[2] - r[0]) * (r[3] - r[1])) > 1e-4: raise ValueError(f"not a rectangle: {r}")
            out.append(r)
    out.sort(key=lambda r: (round(r[1], 3), round(r[3], 3), r[0])); merged = []
    for r in out:
        if merged and abs(merged[-1][1] - r[1]) < 1e-3 and abs(merged[-1][3] - r[3]) < 1e-3 and abs(merged[-1][2] - r[0]) < 1e-3: merged[-1] = (merged[-1][0], r[1], r[2], r[3])
        else: merged.append(r)
    return merged


# ---------------------------------------------------------------------------------------------- one level of the house
def wall_piece(fl, p, n, half, thick=.5):
    """The piece of wall a grille is mounted on, as a shape: `half` either way along the wall from p (on the wall's face, facing n)."""
    cx, cy = p[0] - n[0] * mr.T / 2, p[1] - n[1] * mr.T / 2
    b = box(cx - thick, cy - half, cx + thick, cy + half) if n[0] else box(cx - half, cy - thick, cx + half, cy + thick)
    return mr.wall_shape(fl).intersection(b)


def level(sc, fl, z, glass=(), slab=1.0, fixtures=True, names=True):
    """A level as a model house: its floor, the walls cut CUT above it (doors left open), windows, doors and fixtures.
    glass = [(shape, z0, z1)]: pieces of wall drawn as glass between those heights above the floor, opaque below z0."""
    L = mq.layout(fl); shell = Polygon(d.SHELL[fl]); fo = sc.obj()
    bsm = fl == "B"
    for r in rects_of(shell): sc.box(r[0], r[1], z - slab, r[2], r[3], z, "#b9b6ae" if bsm else WOODE, obj=fo, fam=("slab", fl), top="#cfcdc7" if bsm else "#dcc7a2", top_mat=CONCRETE if bsm else BOARDS)
    tiles = {}
    for name, r, *_ in L["rooms"]:
        nm = name.split("(")[0].replace("\n", " ").strip()
        if nm.startswith(("Bath", "Laundry")) and not bsm:
            to = sc.obj(); sc.box(r[0] - .16, r[1] - .16, z, r[2] + .16, r[3] + .16, z + .012, "#e6e8e5", obj=to, mat=TILE, sides=("top",)); tiles[nm] = to
        if names and nm and not nm.startswith("Mech.") and (r[2] - r[0]) * (r[3] - r[1]) >= 14: sc.names.append((tuple(r), z + .02, nm.upper(), tiles.get(nm, fo)))
    gl = unary_union([g for g, _a, _b in glass]) if glass else None
    W = mr.wall_shape(fl)
    for a, b, c, e in rects_of(W.difference(gl) if gl is not None else W): sc.box(a, b, z, c, e, z + CUT, WALLC, fam=("wall", fl), top=CUTC)
    for g, z0, z1 in glass:
        for a, b, c, e in rects_of(g):
            if z0 > 0: sc.box(a, b, z, c, e, z + z0, WALLC, fam=("wall", fl), top=CUTC)
            sc.box(a, b, z + z0, c, e, z + z1, GLASS, alpha=.26)
            for zz in (z + z1,): sc.line([(a, b, zz), (c, b, zz), (c, e, zz), (a, e, zz), (a, b, zz)], "#7f97a6", lw=.35)
            for (x_, y_) in ((a, b), (c, b), (c, e), (a, e)): sc.line([(x_, y_, z + z0), (x_, y_, z + z1)], "#7f97a6", lw=.35)
    for _k, ax, c, a0, a1 in L["windows"]:                                  # the glass, from the sill up to the cut
        if ax == "h": sc.box(a0, c - mr.T / 2 - .012, z + 2.6, a1, c + mr.T / 2 + .012, z + CUT + .004, "#b5d6ea", top="#8fbdd8")
        else: sc.box(c - mr.T / 2 - .012, a0, z + 2.6, c + mr.T / 2 + .012, a1, z + CUT + .004, "#b5d6ea", top="#8fbdd8")
    for ax, c, a0, a1, hinge, sw in L["doors"]:                             # each door's leaf, standing open
        hp = a0 if hinge == "lo" else a1; w = a1 - a0 - .08
        if ax == "h": sc.box(hp - .07, min(c, c + sw * w), z, hp + .07, max(c, c + sw * w), z + CUT - .02, "#e2cfa9", top="#b89a68")
        else: sc.box(min(c, c + sw * w), hp - .07, z, max(c, c + sw * w), hp + .07, z + CUT - .02, "#e2cfa9", top="#b89a68")
    if fixtures:
        for f in L["fx"]: fixture(sc, f, z)
    return fo


def fixture(sc, f, z):
    k = f[0]
    if k == "tub":
        x0, y0, x1, y1 = f[1:5]; o = sc.obj(); w = .22
        sc.box(x0, y0, z, x1, y1, z + .45, "#f7f7f5", obj=o)
        for a, b, c, e in ((x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0 + w, x0 + w, y1 - w), (x1 - w, y0 + w, x1, y1 - w)): sc.box(a, b, z + .45, c, e, z + 1.4, "#f7f7f5", obj=o, fam=("tub", o))
    elif k == "wc":
        x, y = f[1:3]; o = sc.obj()
        sc.box(x - .72, y, z + 1.15, x + .72, y + .62, z + 2.45, "#f7f7f5", obj=o); sc.box(x - .3, y + .1, z, x + .3, y + 1.3, z + 1.15, "#f1f1ee", obj=o)
        sc.tube((x, y + 1.42, z + .95), (x, y + 1.42, z + 1.3), .6, "#f7f7f5", obj=o, mat=PLAIN, n=20)
    elif k == "van":
        x0, y0, x1, y1 = f[1:5]; o = sc.obj(); sc.box(x0, y0, z, x1, y1, z + 2.7, "#e9e4da", obj=o, top="#f4f2ee")
        for xs in (f[5] if len(f) > 5 else [(x0 + x1) / 2]): sc.tube((xs, (y0 + y1) / 2, z + 2.7), (xs, (y0 + y1) / 2, z + 2.72), min(.6, (y1 - y0) * .32), "#c9d4dc", mat=PLAIN, n=20)
    elif k == "counter":
        x0, y0, x1, y1 = f[1:5]; o = sc.obj(); sc.box(x0, y0, z, x1, y1, z + 2.88, "#e9e4da", obj=o, fam=("ctr", 0)); sc.box(x0, y0, z + 2.88, x1, y1, z + 3.0, "#a9a398", obj=o, fam=("ctrtop", 0))
    elif k == "sink":
        x0, y0, x1, y1 = f[1:5]; sc.box(x0 + .25, y0 + .3, z + 3.0, x1 - .25, y1 - .3, z + 3.015, "#8d979f", sides=("top",))
    elif k == "range":
        x0, y0, x1, y1 = f[1:5]; o = sc.obj(); sc.box(x0, y0, z, x1, y1, z + 3.0, "#d9dce0", obj=o, top="#2f3238")
    elif k == "ref":
        x0, y0, x1, y1 = f[1:5]; sc.box(x0, y0, z, x1, y1, z + 5.7, "#dfe2e6")
    elif k == "wd":
        x0, y0, x1, y1 = f[1:5]; sc.box(x0, y0, z, x1, y1, z + 6.2, "#f4f4f2")
    elif k == "shelf":
        x0, y0, x1, y1 = f[1:5]
        for zz in (1.4, 2.8, 4.2): sc.box(x0, y0, z + zz, x1, y1, z + zz + .08, "#e3d3b3")
    elif k == "bed":
        x0, y0, x1, y1 = f[1:5]; o = sc.obj(); headx = len(f) > 5 and f[5] == "x"
        sc.box(x0, y0, z, x1, y1, z + .95, "#b89c7c", obj=o); sc.box(x0 + .08, y0 + .08, z + .95, x1 - .08, y1 - .08, z + 1.75, "#f3f1ec", obj=o)
        if headx:                                                           # head toward +x (west)
            sc.box(x0 + .08, y0 + .08, z + 1.75, x0 + (x1 - x0) * .62, y1 - .08, z + 1.82, "#8ea6bd", obj=o)
            for a in (.12, .56): sc.box(x1 - 1.6, y0 + (y1 - y0) * a, z + 1.75, x1 - .3, y0 + (y1 - y0) * (a + .32), z + 2.0, "#fbfbfa", obj=o)
        else:                                                               # head toward +y (south)
            sc.box(x0 + .08, y0 + .08, z + 1.75, x1 - .08, y0 + (y1 - y0) * .62, z + 1.82, "#8ea6bd", obj=o)
            for a in (.12, .56): sc.box(x0 + (x1 - x0) * a, y1 - 1.6, z + 1.75, x0 + (x1 - x0) * (a + .32), y1 - .3, z + 2.0, "#fbfbfa", obj=o)


# ---------------------------------------------------------------------------------------------- the parts of the system
def wall_grille(sc, p, n, zc, w, h, col="#fbfbf9", blades=3):
    """A grille on a wall's face at p (centre zc above the datum), w wide and h high, facing n."""
    o = sc.obj(key=True); t = (-n[1], n[0]); e = .05
    def bx(a, b, z0, z1, out0, out1, c):
        xs = sorted((p[0] + t[0] * a + n[0] * out0, p[0] + t[0] * b + n[0] * out1)); ys = sorted((p[1] + t[1] * a + n[1] * out0, p[1] + t[1] * b + n[1] * out1))
        sc.box(xs[0], ys[0], z0, xs[1], ys[1], z1, c, obj=o, mat=PLAIN)
    bx(-w / 2 - e, w / 2 + e, zc - h / 2 - e, zc + h / 2 + e, 0, .04, col)                     # the frame
    bx(-w / 2, w / 2, zc - h / 2, zc + h / 2, .04, .05, "#3a3e45")                          # the dark opening
    for i in range(blades):
        zz = zc - h / 2 + h * (i + .5) / blades; bx(-w / 2, w / 2, zz - h / blades * .22, zz + h / blades * .22, .05, .075, col)
    return o


def flat_grille(sc, p, z, wx, wy, up=True, col="#fbfbf9"):
    """A register lying in a floor (up) or a ceiling (down): its frame and the dark slots."""
    o = sc.obj(key=True); e = .06; t = .035 if up else -.035
    z0, z1 = sorted((z, z + t)); sc.box(p[0] - wx / 2 - e, p[1] - wy / 2 - e, z0, p[0] + wx / 2 + e, p[1] + wy / 2 + e, z1, col, obj=o, mat=PLAIN)
    zt = z1 if up else z0; n = 4
    for i in range(n):
        if wy >= wx: a, b, c, e_ = p[0] - wx / 2 + .03, p[1] - wy / 2 + wy * (i + .2) / n, p[0] + wx / 2 - .03, p[1] - wy / 2 + wy * (i + .8) / n
        else: a, b, c, e_ = p[0] - wx / 2 + wx * (i + .2) / n, p[1] - wy / 2 + .03, p[0] - wx / 2 + wx * (i + .8) / n, p[1] + wy / 2 - .03
        sc.box(a, b, zt - (.004 if not up else 0), c, e_, zt + (.004 if up else 0), "#3a3e45", obj=o, mat=PLAIN)
    return o


def furnace(sc, unit, z, glass=False):
    """The furnace's stack of cabinets in its closet. Returns the key objects' ids by part."""
    f = mr.FURN[unit]; Z = mr.FURN_Z[unit]; out = {}; a = .3 if glass else 1.0
    def cab(z0, z1, col, key):
        o = sc.obj(key=not glass); sc.box(f[0], f[1], z + z0, f[2], f[3], z + z1, col, obj=o, alpha=a, mat=METAL); out[key] = o
        if not glass:                                                       # the front (east) panel's reveal
            sc.box(f[0] - .012, f[1] + .08, z + z0 + .08, f[0], f[3] - .08, z + z1 - .08, col, obj=o, mat=METAL)
    cab(*Z["furn"], STEELM, "furn"); cab(*Z["coil"], "#dbe6f1", "coil")
    if "ret" in Z: cab(*Z["ret"], RETM, "ret")
    if "sup" in Z: cab(*Z["sup"], SUPM, "sup")
    if "plat" in Z:
        c = mr.CLOSET; o = sc.obj(key=True); sc.box(c[0], mr.R2_PLAT_Y, z, f[2], c[3], z + Z["plat"][1], RETM, obj=o, mat=METAL); out["plat"] = o
    return out


def heater(sc, unit, z):
    x, y = mr.WH[unit]; o = sc.obj(key=True); r = mr.WH_R
    sc.tube((x, y, z), (x, y, z + .2), mr.PAN_R, "#b9c2ca", obj=o, n=32)
    sc.tube((x, y, z + .22), (x, y, z + 4.75), r, "#f1f1ee", obj=o, n=36, mat=PLAIN); sc.tube((x, y, z + 4.75), (x, y, z + 5.0), r, "#e6e6e2", obj=o, n=36, mat=PLAIN, r1=r * .72)
    sc.box(x - .3, y - .3, z + 5.0, x + .3, y + .3, z + 5.5, "#c9cdd3", obj=o, mat=METAL)        # the blower
    return o


def damper(sc, pth, p, zc, rad):
    """A balancing damper: a dark collar on the branch with its handle."""
    best = None
    for a, b in zip(pth[:-1], pth[1:]):
        ab = np.array(b) - np.array(a); t = max(0, min(1, (np.array(p) - np.array(a)) @ ab / max(ab @ ab, 1e-9))); dd = np.linalg.norm(np.array(a) + ab * t - np.array(p))
        if best is None or dd < best[0]: best = (dd, ab / max(np.linalg.norm(ab), 1e-9))
    u = best[1]; c = np.array((p[0], p[1], zc)); u3 = np.array((u[0], u[1], 0.0)); o = sc.obj(key=True)
    sc.tube(c - u3 * .1, c + u3 * .1, rad * 1.14, DARK, obj=o, n=24)
    sc.box(c[0] - .03, c[1] - .03, zc - rad * 1.14 - .28, c[0] + .03, c[1] + .03, zc - rad * 1.14, "#c9372c", obj=o)   # the handle, hanging where a hand reaches it
    return o


def compass(sc, bg, cx, cy):
    nv = np.array((0.139, -0.990, 0.0)); v = np.array((nv @ sc.r, nv @ sc.up)); v = v / np.linalg.norm(v) * .42
    bg.annotate("", xy=(cx + v[0], cy + v[1]), xytext=(cx, cy), arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.22", color=INK, lw=.9), zorder=40)
    bg.text(cx + v[0] * 1.35, cy + v[1] * 1.35, "N", fontsize=6.2, fontweight="bold", color=INK, ha="center", va="center", zorder=40)


def say(r, m):
    return f"{r['tag']} · {r['cfm']:.0f} CFM"


# ---------------------------------------------------------------------------------------------- MB-502: the basement and its ceiling ducts
def basement(bg, m, x0, y0, x1, y1):
    D = m.D; SUP, RET = m.SUP, m.RET; sc = R3(bg, AZ, EL); tags = []
    ZB = -(1.0 + mq.CEIL["B"]); ZC = -1.0; NY = mq.NORTH_Y; regs = [r for r in D["regs"] if r["unit"] == "1"]
    hi = lambda r: (wall_piece("B", r["p"], r["n"], int(r["g"].split("x")[0]) / 24 + .55), CUT, mq.CEIL["B"])
    rt = next(r for r in D["rets"] if r["fl"] == "B")
    glass = [hi(r) for r in regs if r["fl"] == "B" and r["kind"] == "wall"] + [(wall_piece("B", rt["p"], rt["n"], rt["w"] / 2 + .9), 0.0, mq.CEIL["B"])]
    level(sc, "B", ZB, glass=glass)
    # the solid ground under the north half: a block of earth cut at the same height as the walls
    eo = sc.obj(); sc.box(0, NY - 3.6, ZB - 1.0, 30.94, NY, ZB + CUT, "#a98a5d", obj=eo, mat=EARTH, top="#8a6f47", top_mat=EARTH)
    tags.append(((9.0, NY - 1.8, ZB + CUT), "SOLID GROUND, not dug (cut off here): there is no basement\nunder the north half of the house. Nothing runs in it:\nevery duct stays this side of the wall", "#6b5330", True))
    # the first floor's joists over the basement, as glass (assumed north-south at 16 in.)
    for jx in mr.joist_xs():
        if .4 < jx < 30.6: sc.box(jx - .0625, NY + .33, ZC, jx + .0625, 29.62, ZC + mr.JOISTS["d"], "#d9b77f", alpha=.10)
    tags.append(((mr.joist_xs()[4], 27.5, ZC + .4), "First-floor joists, shown as glass\n(ASSUMED north-south: look first)", "#8a6a3a", False))
    # the trunk and the plenum, hung tight under the joists
    t = mr.TRUNK["B"]; tw = mr.TRUNK_W["B"]; th = mr.TRUNK_DEPTH["B"] / 12; zt0 = ZC - th
    to = sc.obj(key=True); sc.duct([(t[0][0], t[0][1], zt0), (t[1][0], t[1][1], zt0)], tw, th, SUPM, obj=to, seams=4.0, seam_col="#a99bd0")
    p = mr.PLEN1; po = sc.obj(key=True); sc.box(p[0], p[1], zt0, p[2], p[3], ZC, SUPM, obj=po, mat=METAL)
    for xs in np.arange(t[1][0] + 1.0, t[0][0], 3.0):                        # hanger straps up to the joists
        for sy in (-1, 1): sc.line([(xs, t[0][1] + sy * tw / 2, zt0), (xs, t[0][1] + sy * tw / 2, ZC + .5)], "#6f7680", lw=.45)
    tags.append((((t[0][0] + t[1][0]) / 2 - 1.0, t[0][1], ZC), f"SUPPLY TRUNK {mr.TRUNK_SIZE['1']} in.\nhung under the joists", SUP, True))
    fo = furnace(sc, "1", 0.0, glass=True)
    o = mr.F1_OPENING; sc.box(o[0], o[1], ZC, o[2], o[3], 0.0, SUPM, obj=sc.obj(key=True), mat=METAL)
    tags.append(((mr.FURN["1"][0], mr.FURN["1"][1], 3.2), "FURNACE F-1 stands above, in the first-floor\ncloset (shown as glass). It blows DOWN\ninto the plenum under it", SUP, True))
    tags.append(((p[0] + .3, p[1], zt0 + th / 2), "Plenum under the furnace", SUP, False))
    for r in regs:
        own = r["fl"] == "B"; rad = r["d"] / 24; zb_ = ZC - rad - .04; pth = r.get("path") or []; size = r["g"].replace("x", " x ")
        if len(pth) > 1:
            ro = sc.obj(key=True); sc.pipe([(q[0], q[1], zb_) for q in pth], rad, SUPM, obj=ro, seams=3.0, seam_col="#a99bd0")
            sc.tube((pth[0][0], pth[0][1], zb_), tuple(np.array((pth[0][0], pth[0][1], zb_)) + np.array((*(np.array(pth[1]) - np.array(pth[0])) / np.linalg.norm(np.array(pth[1]) - np.array(pth[0])), 0)) * .18),
                    rad * 1.12, "#a99bd0", obj=ro, n=24)
            for xs in ([pth[len(pth) // 2]] if len(pth) > 2 else []):
                sc.line([(xs[0], xs[1], zb_ + rad), (xs[0], xs[1], ZC + .5)], "#6f7680", lw=.45)
        bd = next((b_ for b_ in D["bd"] if b_["tag"] == r["tag"]), None)
        if bd and len(pth) > 1: damper(sc, pth, bd["p"], zb_, rad)
        rm = m.ROOM_SAY.get(r["room"], r["room"].lower())
        if r["kind"] == "floor":
            e = pth[-1]; bo = sc.obj(key=True); sc.box(e[0] - .25, e[1] - .42, zb_ - rad, e[0] + .25, e[1] + .42, 0.0, SUPM, obj=bo, mat=METAL)
            b_ = mr.floor_reg_box(r["p"]).bounds; flat_grille(sc, r["p"], 0.0, b_[2] - b_[0], b_[3] - b_[1])
            tags.append(((r["p"][0], r["p"][1], 0.04), f"{say(r, m)}\nboot up between two joists to a\nfloor register {size}, {rm}", SUP, True))
        elif r["fl"] == "1":
            st = mr.STACK_AT[("1", r["room"])]; sw = (.33, .17) if r["room"] != "Kitchen" else ((mr.KSTACK[2] - mr.KSTACK[0]) / 2, (mr.KSTACK[3] - mr.KSTACK[1]) / 2)
            so = sc.obj(key=True); sc.box(st[0] - sw[0], st[1] - sw[1], zb_ - rad, st[0] + sw[0], st[1] + sw[1], 2.2, SUPM, obj=so, mat=METAL)
            sc.line([(st[0], st[1], 2.2), (st[0], st[1], 3.6)], SUP, lw=.9, dash=(2.0, 1.6), test=False)
            tags.append(((st[0], st[1], 1.2), f"{say(r, m)}\nstack up inside the first-floor wall\nto a register high in {rm}", SUP, True))
        else:
            zr = ZC - .55 if r["kind"] != "plenum" else zt0 + th / 2; w_ = int(r["g"].split("x")[0]) / 12
            wall_grille(sc, r["p"], r["n"], zr, w_, 4 / 12)
            if r["kind"] == "wall" and len(pth) > 1: sc.box(pth[-1][0] - .22, pth[-1][1] - .22, zr - .2, pth[-1][0] + .22, pth[-1][1] + .22, zb_ + rad, SUPM, obj=sc.obj(key=True), mat=METAL)
            how = "in the plenum's north face" if r["kind"] == "plenum" else "over the storage door,\noff the trunk's end" if r.get("over_door") else "high on the wall"
            where = {"LIV": "basement living room", "KIT": "basement living room, kitchen end", "BR": "basement bedroom", "BA": "basement bath"}[r["code"]]
            tags.append(((r["p"][0] + r["n"][0] * .06, r["p"][1] + r["n"][1] * .06, zr), f"{say(r, m)}\nregister {size} {how}\n{where}; lever to open and close", SUP, True))
    # the basement's return: a filter grille low in the bedroom wall, two stacks up the wall to F-1's return box
    wall_grille(sc, rt["p"], rt["n"], ZB + 1.35, rt["w"], 20 / 12, blades=6)
    for a, b in mr.R1B_BAYS: sc.box(a, mr.R1B_WALL[0] + .03, ZB + .5, b, mr.R1B_WALL[1] - .03, 4.8, RETM, obj=sc.obj(key=True), mat=METAL)
    tags.append(((rt["p"][0], rt["p"][1], ZB + 1.35), f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\nfilter grille {rt['size'].replace('x', ' x ')} low in the bedroom wall,\nfacing the bedroom (behind these walls here:\ndashed leader; see MB-101)", RET, True, True))
    a, b = mr.R1B_BAYS[1]; tags.append((((a + b) / 2, sum(mr.R1B_WALL) / 2, 2.6), "Two metal stacks up inside the wall\nto F-1's return box", RET, False))
    for tg in [t_ for t_ in D["tgs"] if t_["fl"] == "B"]:
        for q, zz in ((tg["a"], 6.3), (tg["b"], .5)):
            n = (float(np.sign(q[0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(q[1] - tg["c"])))
            wall_grille(sc, q, n, ZB + zz + .33, 14 / 12, 8 / 12, blades=3)
        glass_q = wall_piece("B", tg["a"], (float(np.sign(tg["a"][0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(tg["a"][1] - tg["c"]))), 1.2)
        for a_, b_, c_, e_ in rects_of(glass_q): sc.box(a_, b_, ZB + CUT, c_, e_, ZB + mq.CEIL["B"], GLASS, alpha=.26)
        tags.append(((tg["a"][0], tg["a"][1], ZB + 6.6), "Transfer grilles (high one side, low\nthe other): the living room's air gets\nback to the return in the bedroom", RET, False))
    bd0 = next(b_ for b_ in D["bd"] if b_["tag"] == "A1-BA1"); r0 = next(r for r in regs if r["tag"] == "A1-BA1")
    tags.append(((bd0["p"][0], bd0["p"][1], ZC - r0["d"] / 24 - .04), "Balancing damper on every branch\n(dark collar, red handle)", INK, False))
    sc.fit(x0, y0, x1, y1); sc.render(); sc.draw()
    sc.place_tags(tags, fs=4.5, bounds=(x0, y0, x1, y1)); sc.place_names()
    compass(sc, bg, x1 - .55, y0 + .5)
    return sc


# ---------------------------------------------------------------------------------------------- MB-503: the first floor
def first_floor(bg, m, x0, y0, x1, y1):
    D = m.D; SUP, RET = m.SUP, m.RET; sc = R3(bg, AZ, EL); tags = []; H = mq.CEIL["1"]
    regs = [r for r in D["regs"] if r["unit"] == "1" and r["fl"] == "1"]; c = mr.CLOSET
    glass = [(wall_piece("1", r["p"], r["n"], int(r["g"].split("x")[0]) / 24 + .7), CUT, H) for r in regs if r["kind"] == "chase"]
    tgs = [t_ for t_ in D["tgs"] if t_["fl"] == "1"]
    for tg in tgs:
        if tg["kind"] == "beside":
            n = (float(np.sign(tg["a"][0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(tg["a"][1] - tg["c"])))
            glass.append((wall_piece("1", tg["a"], n, 1.1), CUT, H))
    ts = mr.TSTAT["T-1"]; glass.append((wall_piece("1", (ts[1], ts[2]), ts[3], .9), CUT, H))
    level(sc, "1", 0.0, glass=glass)
    # the mech. closet: the furnace's stack and the water heater stand taller than the cut
    furnace(sc, "1", 0.0); heater(sc, "1", 0.0); f = mr.FURN["1"]; Z = mr.FURN_Z["1"]
    tags.append(((f[0], f[1], Z["furn"][0] + 1.6), "FURNACE F-1 (downflow): air in at the top,\nDOWN through the floor into the ducts\non the basement ceiling (MB-502)", SUP, True))
    tags.append(((f[0], f[1] + .2, Z["coil"][0] + .9), "Cooling coil CC-1, under the furnace", "#2b5c8f", False))
    tags.append(((mr.WH["1"][0], mr.WH["1"][1] - mr.WH_R, 4.2), "Water heater WH-1", INK, False))
    for r in regs:
        size = r["g"].replace("x", " x "); rm = m.ROOM_SAY.get(r["room"], r["room"].lower())
        if r["kind"] == "floor":
            b_ = mr.floor_reg_box(r["p"]).bounds; flat_grille(sc, r["p"], 0.012, b_[2] - b_[0], b_[3] - b_[1])
            tags.append(((r["p"][0], r["p"][1], .05), f"{say(r, m)}\nfloor register {size}, {rm}", SUP, True))
        else:
            st = mr.STACK_AT[("1", r["room"])]; sw = (.33, .15) if r["room"] != "Kitchen" else ((mr.KSTACK[2] - mr.KSTACK[0]) / 2, (mr.KSTACK[3] - mr.KSTACK[1]) / 2)
            sc.box(st[0] - sw[0], st[1] - sw[1], 0.0, st[0] + sw[0], st[1] + sw[1], 7.5, SUPM, obj=sc.obj(key=True), mat=METAL)
            wall_grille(sc, r["p"], r["n"], 7.25, int(r["g"].split("x")[0]) / 12, 6 / 12)
            tags.append(((r["p"][0] + r["n"][0] * .06, r["p"][1] + r["n"][1] * .06, 7.25), f"{say(r, m)}\nregister {size} high on the wall,\nblowing into {rm}; fed by a\nstack up from the basement", SUP, True))
    # the return over the closet's doors, boxed into the furnace's return box
    rt = next(r for r in D["rets"] if r["fl"] == "1")
    wall_grille(sc, rt["p"], rt["n"], 7.22, rt["w"], 8 / 12, blades=3)
    sc.box(rt["p"][0], rt["at"] - rt["w"] / 2, 6.86, f[0], rt["at"] + rt["w"] / 2, 7.5, RETM, obj=sc.obj(key=True), mat=METAL)
    hd = wall_piece("1", rt["p"], rt["n"], 2.6)
    sc.box(rt["p"][0], mr.MDOOR[0], 6.83, rt["p"][0] + mr.T, mr.MDOOR[1], H, GLASS, alpha=.26)
    tags.append(((rt["p"][0] - .05, rt["p"][1], 7.22), f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\ngrille {rt['size'].replace('x', ' x ')} over the closet doors,\nboxed into the return box on top of F-1", RET, True))
    for a, b in mr.R1B_BAYS: sc.box(a, mr.R1B_WALL[0] + .03, CUT, b, mr.R1B_WALL[1] - .03, 6.0, RETM, obj=sc.obj(key=True), mat=METAL)
    a, b = mr.R1B_BAYS[1]; tags.append((((a + b) / 2, mr.R1B_WALL[1], 5.2), "AL-RET's two stacks come up inside the wall\nbehind F-1, into its return box (hidden here:\ndashed leader)", RET, False, True))
    for tg in tgs:
        nA = (float(np.sign(tg["a"][0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(tg["a"][1] - tg["c"])))
        nB = (-nA[0], -nA[1])
        if tg["kind"] == "over":
            wall_grille(sc, tg["a"], nA, 7.3, 14 / 12, 6 / 12); wall_grille(sc, tg["b"], nB, 7.3, 14 / 12, 6 / 12)
            g = box(tg["c"] - mr.T / 2, tg["at"] - 1.3, tg["c"] + mr.T / 2, tg["at"] + 1.3) if tg["axis"] == "v" else box(tg["at"] - 1.3, tg["c"] - mr.T / 2, tg["at"] + 1.3, tg["c"] + mr.T / 2)
            sc.box(*g.bounds[:2], 6.75, *g.bounds[2:], H, GLASS, alpha=.26)
            tags.append(((tg["a"][0], tg["a"][1], 7.3), f"Transfer grille {tg['size'].replace('x', ' x ')} over the door:\n{tg['room'].lower()}'s air gets back to the hall\nwith the door shut", RET, False))
        else:
            wall_grille(sc, tg["a"], nA, 6.55, 14 / 12, 6 / 12); wall_grille(sc, tg["b"], nB, .65, 14 / 12, 6 / 12)
            tags.append(((tg["a"][0], tg["a"][1], 6.55), f"Transfer grille {tg['size'].replace('x', ' x ')} beside the door\n(high this side, low the other): {tg['room'].lower()}", RET, False))
    to = sc.obj(key=True); sc.box(ts[1] + ts[3][0] * .0, ts[2] - .17 + ts[3][1] * .0, 4.85, ts[1] + ts[3][0] * .08 + (.0 if ts[3][0] else .34), ts[2] + .17 if ts[3][0] else ts[2] + ts[3][1] * .08, 5.2, "#fbfbf9", obj=to)
    tags.append(((ts[1], ts[2], 5.0), "Thermostat T-1, 5 ft up:\nthe one thermostat for Apt A", INK, False))
    sc.fit(x0, y0, x1, y1); sc.render(); sc.draw()
    sc.place_tags(tags, fs=4.5, bounds=(x0, y0, x1, y1)); sc.place_names()
    compass(sc, bg, x1 - .55, y0 + .5)
    return sc


# ---------------------------------------------------------------------------------------------- MB-504: the second floor and its attic
def second_floor(bg, m, x0, y0, x1, y1):
    D = m.D; SUP, RET = m.SUP, m.RET; sc = R3(bg, AZ, EL); tags = []; H = mr.C2; NY = mq.NORTH_Y
    regs = [r for r in D["regs"] if r["unit"] == "2"]; c = mr.CLOSET; f = mr.FURN["2"]; Z = mr.FURN_Z["2"]
    glass = []
    for tg in [t_ for t_ in D["tgs"] if t_["fl"] == "2"]:
        n = (float(np.sign(tg["a"][0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(tg["a"][1] - tg["c"])))
        glass.append((wall_piece("2", tg["a"], n, 1.1), CUT, H))
    r1 = next(r for r in regs if r["kind"] == "wall"); glass.append((wall_piece("2", r1["p"], r1["n"], 1.0), CUT, H))
    ts = mr.TSTAT["T-2"]; glass.append((wall_piece("2", (ts[1], ts[2]), ts[3], .9), CUT, H))
    level(sc, "2", 0.0, glass=glass)
    furnace(sc, "2", 0.0); heater(sc, "2", 0.0)
    tags.append(((f[0], f[1], Z["furn"][0] + 1.5), "FURNACE F-2 (upflow) on a 16 in. platform:\nair in at the bottom, UP into the attic", SUP, True))
    tags.append(((f[0], f[1] + .2, Z["coil"][0] + 1.0), "Cooling coil CC-2, on top of the furnace", "#2b5c8f", False))
    tags.append(((mr.WH["2"][0], mr.WH["2"][1] - mr.WH_R, 4.2), "Water heater WH-2", INK, False))
    # the ceiling joists over the south part, as glass: the attic's floor
    for jx in mr.joist_xs():
        if .4 < jx < 30.6: sc.box(jx - .0625, NY + .2, H, jx + .0625, 29.75, H + .6, "#d9b77f", alpha=.10)
    sc.line([(0, NY, H), (30.94, NY, H), (30.94, 29.95, H), (0, 29.95, H), (0, NY, H)], "#8a6a3a", lw=.5, dash=(4, 2))
    tags.append(((29.5, 27.0, H + .6), "The attic over the south half: ceiling joists\nshown as glass (ASSUMED north-south).\nThe ducts lie on them, wrapped in R-8", "#8a6a3a", False))
    tags.append(((26.0, 11.0, 0.02), "North half: no attic over it. Its rooms\nare fed from the soffit along the hall", "#5b6168", False))
    zt0 = H + .6 + mr.INS["trunk"]; t = mr.TRUNK["A"]; tw = mr.TRUNK_W["A"]; INSC = "#d8d3c2"
    to = sc.obj(key=True); sc.duct([(t[0][0], t[0][1], zt0), (t[1][0], t[1][1], zt0)], tw, 8 / 12, SUPM, obj=to, seams=4.0, seam_col="#a99bd0")
    p = mr.PLEN2; sc.box(p[0], p[1], zt0, p[2], p[3], zt0 + 8 / 12, SUPM, obj=sc.obj(key=True), mat=METAL)
    o = mr.F2_OPENING; sc.box(o[0], o[1], Z["sup"][1], o[2], o[3], zt0, SUPM, obj=sc.obj(key=True), mat=METAL)
    tags.append((((t[0][0] + t[1][0]) / 2 + 1.0, t[0][1], zt0 + 8 / 12), f"SUPPLY TRUNK {mr.TRUNK_SIZE['2']} in. in the attic", SUP, True))
    # the soffit along the hall: a duct inside it, fed by a drop from the trunk
    sd = mr.SOFFIT_DUCT; w2 = mr.SOFFIT_DUCT_SIZE[0] / 12; h2 = mr.SOFFIT_DUCT_SIZE[1] / 12; zs0 = mr.SOFFIT2_BOT + 1 / 12
    so = sc.obj(key=True); sc.duct([(sd[0][0], sd[0][1], zs0), (sd[1][0], sd[1][1], zs0)], w2, h2, SUPM, obj=so, seams=4.0, seam_col="#a99bd0")
    dr = mr.SOFFIT_DROP; sc.box(dr[0], dr[1], zs0 + h2, dr[2], dr[3], zt0, SUPM, obj=sc.obj(key=True), mat=METAL)
    for a, b, c_, e in rects_of(Polygon(mr.SOFFIT2)): sc.box(a, b, mr.SOFFIT2_BOT, c_, e, H, GLASS, alpha=.22)
    sp = list(Polygon(mr.SOFFIT2).exterior.coords)
    for zz in (mr.SOFFIT2_BOT, H): sc.line([(x, y, zz) for x, y in sp], "#7f97a6", lw=.4)
    tags.append(((sd[0][0], (sd[0][1] + sd[1][1]) / 2 + 2.0, zs0 + h2), f"SOFFIT along the hall ceiling\n(shown as glass), 7'-2\" under it,\nwith a {mr.SOFFIT_DUCT_SIZE[0]} x {mr.SOFFIT_DUCT_SIZE[1]} in. duct inside", SUP, True))
    tags.append((((dr[0] + dr[2]) / 2, dr[3], (zs0 + h2 + zt0) / 2), "Drop from the attic trunk\ninto the soffit duct", SUP, False))
    for r in regs:
        rad = r["d"] / 24; pth = r.get("path") or []; size = r["g"].replace("x", " x "); rm = m.ROOM_SAY.get(r["room"], r["room"].lower())
        if r["kind"] == "ceil":
            ro = sc.obj(key=True); zb_ = zt0 + rad + mr.INS["supply"]
            sc.pipe([(q[0], q[1], zb_) for q in pth], rad + mr.INS["supply"], INSC, obj=ro, mat=PLAIN, seams=2.0, seam_col="#b9b29c")
            e = pth[-1]; sc.box(e[0] - .32, e[1] - .5, H, e[0] + .32, e[1] + .5, zb_, INSC, obj=sc.obj(key=True))
            b_ = mr.floor_reg_box(r["p"]).bounds; flat_grille(sc, r["p"], H, (b_[2] - b_[0]) + .35, (b_[3] - b_[1]) + .25, up=False)
            sc.line([(r["p"][0], r["p"][1], H - .05), (r["p"][0], r["p"][1], 6.3)], SUP, lw=.9, dash=(2.0, 1.6))
            tags.append(((e[0], e[1], zb_), f"{say(r, m)}\nceiling register {size}, {rm}:\nan insulated branch and boot", SUP, True))
        elif r["kind"] == "soffit":
            wall_grille(sc, r["p"], r["n"], zs0 + .35, int(r["g"].split("x")[0]) / 12, 6 / 12)
            tags.append(((r["p"][0] + r["n"][0] * .06, r["p"][1] + r["n"][1] * .06, zs0 + .35), f"{say(r, m)}\nregister {size} in the soffit's\n{'north end' if r['n'][1] else 'west side'}, blowing into {rm}", SUP, True))
        else:
            if len(pth) > 1: sc.pipe([(q[0], q[1], zs0 + .33) for q in pth], rad, SUPM, obj=sc.obj(key=True))
            wall_grille(sc, r["p"], r["n"], zs0 + .3, int(r["g"].split("x")[0]) / 12, 4 / 12)
            tags.append(((r["p"][0] + r["n"][0] * .06, r["p"][1] + r["n"][1] * .06, zs0 + .3), f"{say(r, m)}\nregister {size} high on the wall in {rm}:\na short stub off the soffit duct", SUP, True))
    rt = next(r for r in D["rets"] if r["unit"] == "2")
    wall_grille(sc, (c[0] - .0, rt["at"]), (-1, 0), Z["plat"][1] / 2, rt["w"], 14 / 12 - .15, blades=5)
    tags.append(((c[0] - .06, rt["at"], Z["plat"][1] / 2), f"RETURN {rt['name']} · {rt['cfm']:.0f} CFM\nfilter grille {rt['size'].replace('x', ' x ')} in the face of\nthe platform F-2 stands on,\nunder the closet doors", RET, True))
    for j in D["jumps"]:
        a, b = j["path"]; zj = zt0 - mr.INS["trunk"] + .05
        jo = sc.obj(key=True); sc.duct([(a[0], a[1], zj), (b[0], b[1], zj)], j["w"] / 12, j["h"] / 12, RETM, obj=jo, seams=None)
        for q in (a, b):
            sc.box(q[0] - .42, q[1] - .36, H, q[0] + .42, q[1] + .36, zj, RETM, obj=jo, mat=METAL); flat_grille(sc, q, H, 1.0 + .2, .67 + .2, up=False)
        tags.append((((a[0] + b[0]) / 2, a[1], zj + j["h"] / 12), f"Jump duct {j['size']} in. in the attic,\na ceiling grille at each end: bedroom 1's\nair gets back to the hall", RET, True))
    for tg in [t_ for t_ in D["tgs"] if t_["fl"] == "2"]:
        nA = (float(np.sign(tg["a"][0] - tg["c"])), 0) if tg["axis"] == "v" else (0, float(np.sign(tg["a"][1] - tg["c"])))
        wall_grille(sc, tg["a"], nA, 6.55, 14 / 12, 6 / 12); wall_grille(sc, tg["b"], (-nA[0], -nA[1]), .65, 14 / 12, 6 / 12)
        tags.append(((tg["a"][0], tg["a"][1], 6.55), f"Transfer grille {tg['size'].replace('x', ' x ')} beside the door\n(high this side, low the other): {tg['room'].lower()}", RET, False))
    sc.box(ts[1] - .17, ts[2] + ts[3][1] * .08 if ts[3][1] < 0 else ts[2], 4.85, ts[1] + .17, ts[2] if ts[3][1] < 0 else ts[2] + .08, 5.2, "#fbfbf9", obj=sc.obj(key=True))
    tags.append(((ts[1], ts[2], 5.0), "Thermostat T-2, 5 ft up on the hall wall\n(behind the soffit duct here: dashed leader)", INK, False, True))
    sc.fit(x0, y0, x1, y1); sc.render(); sc.draw()
    sc.place_tags(tags, fs=4.5, bounds=(x0, y0, x1, y1)); sc.place_names()
    compass(sc, bg, x1 - .55, y0 + .5)
    return sc


# ---------------------------------------------------------------------------------------------- the sheets
# ---------------------------------------------------------------------------------------------- MB-501: the condensers under the deck
def condenser(sc, u, zg):
    """One side-discharge condenser on its pad: the fan behind its round guard on the north face, the coil round the back, the valves."""
    U = mq.UNIT; xa, xb, ya, yb = u["x0"], u["x1"], u["y0"], u["y1"]; zp = zg + .25; zt = zp + U["H"] / 12
    sc.box(xa - 2 / 12, ya - 2 / 12, zg - .4, xb + 2 / 12, yb + 2 / 12, zp, "#c9ccd0", mat=CONCRETE)                 # the pad
    o = sc.obj(key=True)
    sc.box(xa, ya, zp + .04, xb, yb, zt, "#eef0f2", obj=o, mat=METAL)
    sc.box(xa - .02, ya - .02, zt - .07, xb + .02, yb + .02, zt + .02, "#e2e5e9", obj=o, mat=METAL)                 # the top's rim
    sc.box(xa + .03, ya + .03, zp, xb - .03, yb - .03, zp + .04, "#6d737b", obj=o, mat=METAL)                       # the base rail
    cx = xa + (xb - xa) * .40; cz = (zp + zt) / 2 + .02; R = min(zt - zp, xb - xa) * .41
    ring = lambda r_, n=40: [(cx + math.cos(t) * r_, ya - .012, cz + math.sin(t) * r_) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    sc.poly(ring(R * 1.06)[::-1], "#d5d9de", obj=o, mat=METAL); og = sc.obj()
    sc.poly([(p[0], ya - .02, p[2]) for p in ring(R)][::-1], "#31363d", obj=og)                                      # the fan's opening
    for k in range(5):                                                                                              # the blades
        t0 = 2 * math.pi * k / 5 + .3; pts = [(cx, ya - .026, cz)] + [(cx + math.cos(t0 + dt) * R * .9, ya - .026, cz + math.sin(t0 + dt) * R * .9) for dt in np.linspace(0, .75, 6)]
        sc.poly(pts[::-1], "#565c65", obj=og, fam=("blade", og, k))
    sc.poly([(cx + math.cos(t) * R * .2, ya - .03, cz + math.sin(t) * R * .2) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)][::-1], "#aab0b8", obj=og, fam=("hub", og))
    for rr in np.linspace(R * .3, R, 6):                                                                             # the guard's rings and spokes
        sc.line([(p[0], ya - .04, p[2]) for p in ring(rr, 48)] + [(cx + rr, ya - .04, cz)], "#e8ebee", lw=.45, bias=.03)
    for t in np.linspace(0, math.pi, 4, endpoint=False):
        sc.line([(cx - math.cos(t) * R, ya - .04, cz - math.sin(t) * R), (cx + math.cos(t) * R, ya - .04, cz + math.sin(t) * R)], "#e8ebee", lw=.45, bias=.03)
    for zz in np.arange(zp + .14, zt - .1, .07):                                                                     # the coil's fins, round the control side
        sc.line([(xb + .006, ya + .08, zz), (xb + .006, yb - .08, zz)], "#8f969e", lw=.3, bias=.02)
    sc.box(xb - (xb - xa) * .17, ya - .012, zp + .1, xb - .04, ya, zt - .12, "#e6e9ec", obj=o, mat=METAL)             # the service panel
    sc.box(xb, ya + .22, zp + .22, xb + .13, ya + .62, zp + .62, "#aeb4bc", obj=o, mat=METAL)                         # the service valves
    return o


def bay(bg, m, x0, y0, x1, y1):
    """The bay under the deck from the north-west and above: 441's wall behind, the ground from LiDAR, the deck as glass."""
    B = m.bay(); ff = mr.els()["ff1"]; SUP, LS, EXH = m.SUP, m.LS, m.EXH; F2Z = 9.0
    g = lambda x, y: B["gnd"](x, y) - ff
    sc = R3(bg, az=-62, el=30); tags = []
    e_, w_ = B["east"], B["west"]; y3 = B["y390"]; XW = 30.94; RY = 5.09; RX = 19.64; XE = -1.0
    YN = min(y3(e_), y3(w_)) + .6                                           # the ground drawn as far as 390's wall line
    ZT = 17.3; zb = None; DEEP = 1.5
    # ---- the ground: three patches round the building's corner, with their cut edges
    og = sc.obj(); GR = "#a3a57c"; SOIL = "#9a7d55"
    for (xa, xb, ya, yb) in ((XE, RX, YN, 0.0), (RX, XW + .5, YN, 0.0), (RX, XW + .5, 0.0, RY)): sc.surface(xa, xb, ya, yb, g, GR, step=.8, obj=og, mat=GRASS)
    xs = np.linspace(XE, XW + .5, 40); ysn = np.linspace(YN, 0.0, 14)
    sc.skirt([(x, YN, g(x, YN)) for x in xs], zb, SOIL, obj=og, mat=EARTH, deep=DEEP)
    sc.skirt([(XE, y, g(XE, y)) for y in ysn[::-1]], zb, SOIL, obj=og, mat=EARTH, deep=DEEP)
    sc.skirt([(XW + .5, y, g(XW + .5, y)) for y in np.linspace(YN, RY, 18)], zb, SOIL, obj=og, mat=EARTH, deep=DEEP)
    # ---- 441's north wall and its recess: lap siding, cut off at Apt B's ceiling
    ow = sc.obj(); SID = "#e9e6dd"
    def wall(xa, ya, xb, yb, face):
        zf = min(g(x, y) for x in np.linspace(xa, xb, 6) for y in np.linspace(ya, yb, 6)) - .4
        sc.box(xa, ya, zf, xb, yb, ZT, SID, obj=ow, mat=SIDING, sides=("top", face, "x0", "x1", "y0", "y1"), top=CUTC, fam=("w441", face))
    wall(XE + 1.0, 0.0, RX, .5, "y0"); wall(RX - .5, 0.0, RX, RY + .5, "x1"); wall(RX, RY, XW, RY + .5, "y0")
    sc.box(XE + .9, -.06, g(0.0, -.3) - .3, XE + 1.24, .5, ZT, "#f6f5f1", obj=ow)                                           # the east corner board
    sc.box(RX - .12, -.06, g(RX, -.3) - .3, RX + .06, .12, ZT, "#f6f5f1", obj=ow)                                      # the recess's corner board
    def opening(xa, xb, za, zb_, col, frame="#f6f5f1", door=False):
        o = sc.obj()
        sc.box(xa - .22, -.05, za - .22, xb + .22, 0.0, zb_ + .22, frame, obj=o)                                      # the casing
        sc.box(xa, -.07, za, xb, 0.0, zb_, col, obj=o, fam=("leaf", o))
        if door:
            sc.box(xa + .35, -.085, za + 3.4, xb - .35, -.07, zb_ - .5, "#a9c6d8", obj=o)                              # its light
            sc.box(xb - .32, -.14, za + 2.95, xb - .2, -.07, za + 3.15, "#8d8f92", obj=o, mat=METAL)                  # the handle
        else:
            xm = (xa + xb) / 2; sc.box(xm - .04, -.085, za, xm + .04, -.07, zb_, frame, obj=o); sc.box(xa, -.085, (za + zb_) / 2 - .04, xb, -.07, (za + zb_) / 2 + .04, frame, obj=o)
    opening(3.875, 5.965, 3.4, 6.6, "#a9c6d8"); opening(9.3, 11.7, F2Z, F2Z + 6.67, "#7b5a3c", door=True)
    # ---- the deck: boards and rim as glass, so what is under it shows
    zu = B["under"] - ff; zd = B["zdk"] - ff; od = sc.obj(); DK = "#c9a871"
    def strip(xa, xb, yf, n):
        xs_ = np.linspace(xa, xb, n + 1)
        for a, b in zip(xs_[:-1], xs_[1:]):
            sc.poly([(a, y3(a), zd), (b, y3(b), zd), (b, yf, zd), (a, yf, zd)], DK, alpha=.20, obj=od, fam=("deck", 1))
    strip(e_, RX, 0.0, 7); strip(RX, w_, RY, 3)
    for xa, xb in ((e_, RX), (RX, w_)): sc.poly([(xa, y3(xa), zu), (xb, y3(xb), zu), (xb, y3(xb), zd), (xa, y3(xa), zd)], DK, alpha=.42, obj=od, fam=("rim", 1))
    sc.poly([(e_, y3(e_), zu), (e_, 0.0, zu), (e_, 0.0, zd), (e_, y3(e_), zd)], DK, alpha=.42, obj=od, fam=("rim", 2))
    sc.poly([(w_, y3(w_), zu), (w_, RY, zu), (w_, RY, zd), (w_, y3(w_), zd)], DK, alpha=.42, obj=od, fam=("rim", 3))
    for x in np.arange(e_ + 1.33, w_, 1.33):                                                                          # its joists, 16 in. apart, as glass too
        yf = 0.0 if x < RX else RY
        sc.poly([(x, y3(x), zu), (x, yf, zu), (x, yf, zd - .08), (x, y3(x), zd - .08)], DK, alpha=.13, obj=od, fam=("dj", round(x, 2)))
    for y in np.arange(-.46, YN, -.46):                                                                               # the boards' gaps
        xa = e_ ; xb = w_
        pts = [(x, y, zd + .01) for x in np.linspace(xa, xb, 12) if y3(x) < y]
        if len(pts) > 1: sc.line(pts, "#a48a5e", lw=.25, alpha=.55, test=False)
    for xa, xb, yf in ((e_, RX, 0.0), (RX, w_, RY)):
        sc.line([(xa, y3(xa), zd), (xb, y3(xb), zd)], "#7d6436", lw=.7, test=False)
    sc.line([(e_, y3(e_), zd), (e_, 0.0, zd)], "#7d6436", lw=.7, test=False); sc.line([(w_, y3(w_), zd), (w_, RY, zd)], "#7d6436", lw=.7, test=False)
    # ---- the two condensers
    u1, u2 = B["units"]["1"], B["units"]["2"]
    for k, u in B["units"].items(): condenser(sc, u, u["ground"] - ff)
    # ---- the line sets: out of the recess wall under each ceiling, down it, along the walls' foot to each unit
    lx = mr.LS_ROOM[-1]
    for k, off, u, zo in (("1", .35, u1, mr.LS_WALL_Z), ("2", .7, u2, F2Z + mr.LS_WALL_Z)):
        xa = RX + off; yf = -.4 - (off - .35); zf = lambda x, y: g(x, y) + .35; xl = lx[0] + (off - .5) * .5
        pts = [(xl, RY + .05, zo), (xl, RY - .14, zo), (xl, RY - .14, zf(lx[0], RY - 1)), (xa, RY - .14, zf(xa, RY - 1)), (xa, yf, zf(xa, yf)),
               (u["x1"] + .2, yf, zf(u["x1"], yf)), (u["x1"] + .2, u["y0"] + .42, zf(u["x1"], yf)), (u["x1"] + .13, u["y0"] + .42, zf(u["x1"], yf))]
        sc.pipe(pts, .085, "#e9e9e6", n=14, obj=sc.obj(key=True), mat=PLAIN, bend=1.6, gores=3)
    ds = B["disc"]; ods = sc.obj(key=True)
    for i in range(2):                                                                                                # the shutoffs, in the open pocket
        xa = ds["x"][0] + i * .55; zg = g(xa, RY - .5)
        sc.box(xa, RY - .28, zg + 4.0, xa + .45, RY, zg + 4.9, "#8b9199", obj=ods, mat=METAL, fam=("ds", i)); sc.box(xa + .16, RY - .34, zg + 4.3, xa + .29, RY - .28, zg + 4.62, "#33373d", obj=ods, fam=("dsh", i))
    dv = next(x for x in m.D["dry"] if x["tag"] == "DV-1"); zc = g(RX + .3, dv["cap"][1]) + dv["above"]; odv = sc.obj(key=True)
    sc.box(RX, dv["cap"][1] - .25, zc - .25, RX + .08, dv["cap"][1] + .25, zc + .25, "#f4f4f1", obj=odv)
    sc.box(RX + .08, dv["cap"][1] - .2, zc - .2, RX + .3, dv["cap"][1] + .2, zc + .16, "#e3e3df", obj=odv, fam=("hood", 1))
    # ---- 390's side: its wall's line on the ground, and its three units' pads as outlines
    xs = np.linspace(e_ - 1.5, XW + .5, 30)
    sc.line([(x, max(y3(x), YN), g(x, max(y3(x), YN) + .3) + .08) for x in xs], "#4f4a3c", lw=1.0, dash=(5, 2.5), test=False)
    for u in B["u390"]:
        pp = u["poly"] + [u["poly"][0]]
        if max(p[1] for p in pp) < YN: continue
        sc.line([(p[0], max(p[1], YN), g(p[0], max(p[1], YN)) + .08) for p in pp], SUP, lw=.8, dash=(2.5, 1.8), test=False)
    sc.fit(x0, y0, x1, y1); sc.render(); sc.draw()
    # ---- the air: out of each fan to the north, then out the two open ends
    for k, u in B["units"].items():
        zc_ = u["ground"] - ff + 1.4
        for t in (.25, .55):
            xa = u["x0"] + (u["x1"] - u["x0"]) * t; sc.arrow((xa, u["y0"] - .5, zc_), (xa, u["y0"] - 3.3, zc_ + .3), EXH, lw=1.1)
    ym = y3(e_) * .55
    sc.arrow((e_ + 2.6, ym, g(e_ + 2.6, ym) + 3.0), (e_ - 1.4, ym, g(e_ - 1.0, ym) + 3.0), EXH, lw=1.4, head=.5)
    sc.arrow((w_ - 4.6, ym, g(w_ - 4.6, ym) + 3.2), (w_ + 1.0, ym, g(w_ - .2, ym) + 3.2), EXH, lw=1.4, head=.5)
    tags = [
        ((e_ + 4.0, y3(e_ + 4.0) * .5, zd), f"DECK at the second floor (drawn as glass):\nits framing is {u1['clear']:.1f} ft over the ground at AC-1", "#6b4f22", True),
        ((4.9, -.06, 5.6), "Apt A's window, at grade", INK, False),
        ((10.5, -.07, F2Z + 2.0), "Apt B's door onto the deck", INK, False),
        ((RX + .3, dv["cap"][1], zc), "DV-1: Apt A's dryer cap", EXH, False),
        ((lx[0] + .1, RY - .14, F2Z + mr.LS_WALL_Z - 1.5), "LS-2 out of Apt B's kitchen wall,\nthen down the wall", LS, True),
        ((lx[0] - .08, RY - .14, mr.LS_WALL_Z - .6), "LS-1 out of Apt A's kitchen wall,\nunder the deck", LS, True),
        ((ds["x"][0] + .5, RY - .3, g(29.0, RY - .5) + 4.5), "Shutoffs D-1, D-2 on the recess wall,\nin sight of both units", INK, True),
        ((e_ - 1.2, ym, g(e_ - 1.0, ym) + 3.0), "WARM AIR OUT the open east end:\nno skirting, no lattice", EXH, True),
        ((u1["x0"] + .5, u1["y0"], u1["ground"] - ff + 2.3), "AC-1 (Apt A, 2 ton): low side-discharge\nunit on a 3 in. pad, 12 in. off the wall", SUP, True),
        ((u1["x0"] + 1.4, u1["y0"] - 2.6, u1["ground"] - ff + 1.65), "Fans blow north, toward 390:\nkeep 70 in. clear in front", EXH, False),
        ((u2["x0"] + 1.9, u2["y0"], u2["ground"] - ff + 2.3), "AC-2 (Apt B, 1.5 ton):\nthe same cabinet", SUP, True),
        ((16.6, -.4, g(16.6, -.4) + .4), "Both line sets in one cover along the foot\nof the walls, behind AC-2 to AC-1", LS, False),
        ((w_ + .7, ym, g(w_ - .2, ym) + 3.2), "WARM AIR OUT the open west end,\ninto the pocket", EXH, True),
        ((28.6, max(YN, -4.0), g(28.6, max(YN, -4.0)) + .1), "390's three units are in the\nopen pocket (390's M-201)", SUP, False),
        ((6.0, max(y3(6.0), YN), g(6.0, max(y3(6.0), YN) + .3) + .08), "390's south wall stands on this\ndashed line (390 is not drawn)", "#4f4a3c", False),
    ]
    sc.place_tags(tags, fs=4.9, reach=(.3, 3.2), bounds=(x0, y0, x1, y1))
    return sc


# ---------------------------------------------------------------------------------------------- MB-402: the two stacked closets, cut open
def closets(bg, m, x0, y0, x1, y1):
    """Everything in and through the two stacked closets, from the basement plenum to the kits over the roof, seen from the hall."""
    SUP, RET, PVC, LS, RATED = m.SUP, m.RET, m.PVC, m.LS, m.RATED; F2Z = 9.0; rf = lambda y: F2Z + mr.roof2(y)
    c = mr.CLOSET; T = mr.T; f = mr.FURN["1"]; Z1, Z2 = mr.FURN_Z["1"], mr.FURN_Z["2"]; ch = mr.CHASE
    X0, X1, Y0, Y1 = 19.35, c[2] + T, c[1] - T, c[3] + T; XD = c[0] - T                # the slabs' outline; the door wall's hall face
    RP = mr.OD[3] / 24; GYP = "#f3f1ec"; WOOD = "#e2c58f"
    sc = R3(bg, az=198, el=17)
    # ---- the basement: plenum, the trunk leaving east, AL-RET's two stacks coming up
    p = mr.PLEN1; zp = -1.0 - mr.PLEN1_D / 12; ty = mr.TRUNK["B"][0][1]; tw = mr.TRUNK_W["B"] / 2; osu = sc.obj()
    sc.box(p[0], p[1], zp, p[2], p[3], -1.0, SUPM, obj=osu, mat=METAL); sc.box(X0 - .9, ty - tw, zp, p[0], ty + tw, -1.0, SUPM, obj=osu, mat=METAL, fam=("trunkB", 1))
    r_ba = next(r for r in m.D["regs"] if r["tag"] == "AL-BA"); wall_grille(sc, (r_ba["p"][0], p[1]), (0, -1), (zp - 1.0) / 2 - .02, .84, .34)
    ks = mr.KSTACK; sc.box(ks[0], ks[1], -1.9, ks[2], ks[3], -1.0, SUPM, mat=METAL)
    for a, b in mr.R1B_BAYS: sc.box(a, mr.R1B_WALL[0], -2.3, b, mr.R1B_WALL[1], -1.0, RETM, mat=METAL)
    # ---- the floors (cut slabs), each with its joists showing on the north cut
    def slab(z0, z1, col, joists=True, top=None):
        o = sc.obj(); sc.box(X0, Y0, z0, X1, Y1, z1, col, obj=o, top=top, top_mat=BOARDS if top else None)
        if joists:
            for jx in mr.joist_xs():
                if X0 + .05 < jx < X1 - .05:
                    sc.poly([(jx - .0625, Y0 - .004, z0 + .02), (jx + .0625, Y0 - .004, z0 + .02), (jx + .0625, Y0 - .004, z1 - .07), (jx - .0625, Y0 - .004, z1 - .07)], "#c9a871", obj=sc.obj())
    slab(-1.0, 0.0, WOOD, top="#e9cf9c"); slab(8.0, F2Z, "#f0c4cf", top="#e9cf9c"); slab(F2Z + mr.C2, F2Z + mr.C2 + .6, WOOD)
    # ---- the walls of both closets: back (west) and south solid, north and the door wall glass
    for z0 in (0.0, F2Z):
        z1 = z0 + 8.0; ow = sc.obj()
        sc.box(c[2], Y0, z0, X1, Y1, z1, GYP, obj=ow); sc.box(XD, c[3], z0, c[2], Y1, z1, GYP, obj=ow)
        sc.box(XD, Y0, z0, c[2], c[1], z1, GLASS, alpha=.20)
        a0, a1 = mr.MDOOR; zh = z0 + 6.67
        for ya, yb in ((c[1], a0), (a1, c[3])): sc.box(XD, ya, z0, c[0], yb, z1, GLASS, alpha=.30)                    # the jambs' wall
        sc.box(XD, a0, zh, c[0], a1, z1, GLASS, alpha=.30)                                                            # over the doors
        for ya, sg in ((a0, 1), (a1, -1)):                                                                            # the bifolds, folded open
            for i in (0, 1):
                ya_, yb_ = sorted((ya + sg * (.03 + i * .13), ya + sg * (.13 + i * .13)))
                sc.box(XD - 1.1, ya_, z0 + (1.33 if z0 else .05), XD, yb_, zh, "#e6d3ac", alpha=.42)
        sc.box(ch[0], ch[1], z0, ch[2], ch[3], z0 + 8.0, "#d6e4e2", alpha=.22)                                         # the vent chase, glass
    # ---- Apt A's equipment (first floor)
    furnace(sc, "1", 0.0)
    rt = next(r for r in m.D["rets"] if r["name"] == "A1-RET"); a0, a1 = rt["at"] - rt["w"] / 2, rt["at"] + rt["w"] / 2
    sc.box(XD, a0, 6.9, f[0], a1, 7.5, RETM, mat=METAL)                                                               # the boxed return over the doors
    wall_grille(sc, (XD, rt["at"]), (-1, 0), 7.2, a1 - a0, .66, blades=5)
    for a, b in mr.R1B_BAYS: sc.box(a, c[3] - .04, 0.0, b, c[3], 6.6, RETM, mat=METAL)                                 # AL-RET's stacks, on the south wall
    sc.box(ks[0], ks[1], 0.0, ks[2], ks[3], 7.5, SUPM, mat=METAL)
    rk = next(r for r in m.D["regs"] if r["tag"] == "A1-KIT"); wall_grille(sc, (rk["p"][0], Y0), (0, -1), 7.25, 1.0, .5)
    heater(sc, "1", 0.0)
    # ---- Apt B's equipment (second floor)
    furnace(sc, "2", F2Z)
    rb = next(r for r in m.D["rets"] if r["name"] == "B-RET"); zpl = F2Z + Z2["plat"][1]
    wall_grille(sc, (c[0], rb["at"]), (-1, 0), (F2Z + zpl) / 2, rb["w"], zpl - F2Z - .16, blades=6)
    o = mr.F2_OPENING; zc = F2Z + mr.C2; zt = zc + .6 + mr.INS["trunk"]; os2 = sc.obj()
    sc.box(o[0], o[1], F2Z + Z2["sup"][1] - .01, o[2], o[3], zt, SUPM, obj=os2, mat=METAL)
    p2 = mr.PLEN2; sc.box(p2[0], p2[1], zt, p2[2], p2[3], zt + 8 / 12, SUPM, obj=os2, mat=METAL, fam=("plen2", 1))
    ty2 = mr.TRUNK["A"][0][1]; tw2 = mr.TRUNK_W["A"] / 2; sc.box(X0 - .9, ty2 - tw2, zt, p2[0], ty2 + tw2, zt + 8 / 12, SUPM, obj=os2, mat=METAL, fam=("trunkA", 1))
    heater(sc, "2", F2Z)
    for k_, z0 in (("1", 0.0), ("2", F2Z)):                                                                           # gas valve, relief pipe, water stubs (plumbing set)
        x, y = mr.WH[k_]
        sc.box(x - mr.WH_R - .22, y - .16, z0 + .95, x - mr.WH_R, y + .16, z0 + 1.4, "#aeb4bc", mat=METAL)
        sc.pipe([(x - .55, y + mr.WH_R + .05, z0 + 4.6), (x - .55, y + mr.WH_R + .05, z0 + .35)], .035, "#c98a4b", n=10)
        for dx, col in ((-.3, "#c0392b"), (.3, "#2f6fa8")): sc.tube((x + dx, y - .45, z0 + 5.0), (x + dx, y - .45, z0 + 5.45), .045, col, n=10, mat=PLAIN)
    # ---- the vent pipes
    for who, v in mr.VENTS.items():
        f0 = 0.0 if v["unit"] == "1" else F2Z
        for kind, pth in v["pipes"].items():
            col = "#8fcfc5" if kind == "exhaust" else "#eef5f3"
            zr = v.get("zk", {}).get(kind, v["zrun"]); z0_ = v["z0"] - (v["zrun"] - zr)
            pts = [(pth[0][0], pth[0][1], f0 + z0_)] + [(q[0], q[1], f0 + zr) for q in pth]
            x, y = pth[-1]; pts.append((x, y, rf(y) - .05))
            pts = [q for i, q in enumerate(pts) if i == 0 or math.dist(q, pts[i - 1]) > 1e-6]
            sc.pipe(pts, RP, col, n=16, mat=PLAIN, bend=1.3, gores=3)
            if v["unit"] == "1":
                for zz in (7.84, F2Z): sc.tube((x, y, zz), (x, y, zz + .16), RP * 1.6, "#b3261e", n=16, mat=PLAIN)             # firestop collars, under and over the 1-hr floor
        kx, ky = v["kit"]; top = mr.kit_el(who) - mr.els()["ff1"]; rk_ = mr.KIT_OD[v["dia"]] / 24
        sc.tube((kx, ky, rf(ky) - .45), (kx, ky, top), rk_, "#eef5f3", n=20, mat=PLAIN)
        sc.tube((kx, ky, top), (kx, ky, top + .12), rk_ * 1.5, "#8fcfc5", n=20, mat=PLAIN)                                       # the kit's cap
        sc.tube((kx, ky, rf(ky) + mr.ROOF_T - .1), (kx, ky, rf(ky) + mr.ROOF_T + .28), rk_ * 1.9, "#4a4f57", n=20, mat=PLAIN, r1=rk_ * 1.15)   # the roof boot
    lx = mr.LINES2; sc.pipe([((lx[0] + lx[2]) / 2, (lx[1] + lx[3]) / 2, -1.6), ((lx[0] + lx[2]) / 2, (lx[1] + lx[3]) / 2, F2Z + .5)], .05, "#3f7fbf", n=10, mat=PLAIN)
    # ---- the line sets: up the closets' front corner, under the ceiling, out through the north wall
    for k_, f0 in (("1", 0.0), ("2", F2Z)):
        lc = mr.LS_CLOSET; pts = [(lc[0][0], lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][0], lc[0][1], f0 + mr.LS_Z)] + [(q[0], q[1], f0 + mr.LS_Z) for q in lc[1:-1]]
        pts += [(lc[-1][0], c[1], f0 + mr.LS_WALL_Z), (lc[-1][0], Y0 - .7, f0 + mr.LS_WALL_Z)]
        pts = [q for i, q in enumerate(pts) if i == 0 or math.dist(q, pts[i - 1]) > 1e-6]
        sc.pipe(pts, .07, "#e58f86", n=10, mat=PLAIN, bend=1.4, gores=3)
    # ---- the roof over the closets: glass, 6/12 (assumed), eave on the north
    ya, yb = Y0 - .9, Y1 + .15; orf = sc.obj()
    sc.poly([(X0, ya, rf(ya) + mr.ROOF_T), (X1, ya, rf(ya) + mr.ROOF_T), (X1, yb, rf(yb) + mr.ROOF_T), (X0, yb, rf(yb) + mr.ROOF_T)], "#8b7a63", alpha=.30, obj=orf)
    sc.poly([(X0, ya, rf(ya)), (X0, yb, rf(yb)), (X0, yb, rf(yb) + mr.ROOF_T), (X0, ya, rf(ya) + mr.ROOF_T)], "#cdb38a", alpha=.75, obj=orf)
    G = dict(X0=X0, X1=X1, Y0=Y0, Y1=Y1, XD=XD, zp=zp, zt=zt, zpl=zpl)
    s = sc.fit(x0 + 1.75, y0 + .1, x1 - 1.75, y1 - .1); sc.render(); sc.draw()
    fm = ((f[0]), (f[1] + f[3]) / 2); wh = mr.WH["1"]; V = mr.VENTS; top = lambda who: mr.kit_el(who) - mr.els()["ff1"]
    notes = [
        ((V["F-2"]["kit"][0], V["F-2"]["kit"][1], top("F-2")), "L", "Four vent kits, 2 ft over the roof:\nF-1, WH-1, F-2, WH-2", PVC, True),
        ((G["X0"], G["Y1"], rf(G["Y1"]) + .3), "L", "Roof (6/12 assumed): one boot\nper kit, with the reroof", INK, False),
        ((G["X0"] - .9, mr.TRUNK["A"][0][1], G["zt"] + .33), "L", "Apt B's supply trunk 14 x 8 in.\nin the attic, to the rooms", SUP, True),
        ((f[0], fm[1], F2Z + sum(Z2["coil"]) / 2), "L", "Cooling coil CC-2\non top of the furnace", INK, False),
        ((f[0], fm[1], F2Z + sum(Z2["furn"]) / 2), "L", "FURNACE F-2 (upflow):\nair in at the bottom, out the top", SUP, True),
        ((c[0], 18.9, F2Z + .7), "L", "Return B-RET: 24 x 14 in. filter grille\nin the 16 in. platform F-2 stands on", RET, True),
        ((G["X0"], G["Y1"], 8.5), "L", "1-HOUR FLOOR between the\napartments: every pipe through it\ngets a listed firestop (red collars)", RATED, True),
        ((G["XD"], 18.3, 7.2), "L", "Return A1-RET: 30 x 8 in. grille\nover the doors, into the box on F-1", RET, True),
        ((f[0], fm[1], sum(Z1["ret"]) / 2), "L", "Return box on top of F-1", RET, False),
        ((f[0], fm[1], sum(Z1["furn"]) / 2), "L", "FURNACE F-1 (downflow):\nair in at the top, out the bottom", SUP, True),
        ((f[0], fm[1], sum(Z1["coil"]) / 2), "L", "Cooling coil CC-1\nunder the furnace", INK, False),
        ((G["X0"], G["Y1"] - .8, -.5), "L", "First floor (joists assumed\nnorth-south: look before cutting)", "#6b4f22", False),
        ((G["X0"], G["Y1"] - .8, F2Z + mr.C2 + .3), "L", "Apt B's ceiling; the attic is above", "#6b4f22", False),
        ((G["X0"] - .9, mr.TRUNK["B"][0][1], G["zp"] + .3), "L", "Plenum and Apt A's supply trunk 16 x 8 in.\non the basement ceiling, to the east", SUP, True),
        ((V["WH-2"]["kit"][0], V["WH-2"]["kit"][1] - .2, rf(V["WH-2"]["kit"][1]) + mr.ROOF_T + .12), "R", "Roof boot at each kit", INK, False),
        ((ch[0], ch[1], F2Z + 7.0), "R", "VENT CHASE (shown as glass):\nclosed and gypsum-lined up here;\nApt A's four pipes pass inside", INK, True),
        ((20.72, 16.0, F2Z + 7.4), "R", "WH-2's two pipes (3 in. PVC)", PVC, False),
        ((mr.LS_X, G["Y0"] - .5, F2Z + mr.LS_WALL_Z), "R", "Line set LS-2 to the kitchen ceiling,\nthen outside to AC-2", LS, True),
        ((wh[0] - mr.WH_R, wh[1], F2Z + 3.0), "R", "WATER HEATER WH-2\n50 gal, in a pan with a drain", INK, True),
        ((20.72, 17.66, F2Z + 6.0), "R", "F-2's two pipes (3 in. PVC):\nexhaust and air intake", PVC, False),
        ((mr.LS_X, G["Y0"] - .5, mr.LS_WALL_Z), "R", "Line set LS-1 to the kitchen ceiling,\nthen outside to AC-1", LS, True),
        ((rk["p"][0], G["Y0"], 7.25), "R", "A1-KIT: kitchen register,\nfed by a 4 x 8 stack in the corner", SUP, True),
        ((22.65, 15.9, 6.6), "R", "WH-1's two pipes into the chase", PVC, False),
        ((wh[0] - mr.WH_R, wh[1], 3.0), "R", "WATER HEATER WH-1\n50 gal, in a pan with a drain", INK, True),
        ((wh[0] - mr.WH_R - .2, wh[1], 1.2), "R", "Gas valve, on the hall side", INK, False),
        ((G["XD"] - .8, mr.MDOOR[0] + .1, 3.0), "R", "Bifold doors, 4'-5\" wide (open;\nshown as glass)", INK, False),
    ]
    sc.margin_notes(notes, x0 + 1.68, x1 - 1.68, y1 - .15, y0 + .1, fs=4.5, gap=.07)
    return sc, s


HOW = ("How to read it", ["A model of the level, seen from the", "north-east and above: the same way", "round as the plans (north toward the", "bottom of the sheet). Walls are cut 4 ft",
                          "above the floor; glass stands in where", "something is mounted higher. Purple", "metal: supply. Blue metal: return.", "Measure from the plans, not from here."])


def sheet_a_bsmt(pdf, m):
    s = m.SYS["1"]
    notes = [("This sheet", ["Apt A's lower level and every duct on", "its ceiling. The first floor is taken off."]), HOW,
             ("How it works", ["Furnace F-1 stands in the first-floor", "closet and blows DOWN into a plenum.", "One trunk runs east under the joists.", "Round branches leave it: some end at",
                               "a basement register, the rest turn up", "between two joists to a first-floor", "floor register, or into a stack inside", "a first-floor wall."]),
             ("Basement registers", ["Four, each with a lever. Close them to", "save heat when the basement is empty,", "but not more than two fully at once;", "installer to confirm at start-up."]),
             ("Not shown", ["Bath fans, dryer and hood ducts, vent", "pipes: MB-101, MB-401, MB-402."])]
    fig, bg = m.sheet("MB-502", "3D: Apt A's basement ducts", "Front building · Apt A (basement)", notes, scale="3D view: not to scale · measure from MB-101")
    m.head(bg, "Apt A: the basement and every duct on its ceiling", f"Furnace F-1, {s['cfm']} CFM, {s['tons']:g} ton. Each label gives the register's tag, its air (CFM), what it is and its size. The first floor is taken off.")
    basement(bg, m, .7, .72, 13.2, 9.9)
    m.sx.save(fig, "MB-502", pdf, dpi=r3d.DPI)


def sheet_a_first(pdf, m):
    s = m.SYS["1"]
    notes = [("This sheet", ["Apt A's first floor: where the air comes", "out and where it goes back."]), HOW,
             ("How it works", ["Rooms over the basement get a FLOOR", "register, fed from the basement ceiling", "(MB-502). The living room and kitchen", "stand on solid ground, so each gets a",
                               "register high on the wall, fed by a", "stack inside that wall. All the air", "returns through the grille over the", "closet doors; bedrooms have transfer",
                               "grilles so it gets there with the", "doors shut."]),
             ("Not shown", ["Bath fans, dryer and hood ducts, vent", "pipes: MB-102, MB-401, MB-402."])]
    fig, bg = m.sheet("MB-503", "3D: Apt A's first floor", "Front building · Apt A (first floor)", notes, scale="3D view: not to scale · measure from MB-102")
    m.head(bg, "Apt A: the first floor's registers and returns", f"Furnace F-1, {s['cfm']} CFM, {s['tons']:g} ton. Each label gives the register's tag, its air (CFM), what it is and its size.")
    first_floor(bg, m, .7, .72, 13.2, 9.9)
    m.sx.save(fig, "MB-503", pdf, dpi=r3d.DPI)


def sheet_b(pdf, m):
    s = m.SYS["2"]
    notes = [("This sheet", ["Apt B's second floor, the ducts in its", "attic and the soffit along its hall.", "The roof and the ceiling are taken off."]), HOW,
             ("How it works", ["Furnace F-2 blows UP into a trunk that", "lies on the ceiling joists of the south", "half. Insulated branches run from it to", "boots over the bedrooms and bath 2.",
                               "The north half has no attic: a duct in", "a soffit along the hall ceiling carries", "air north to the living room, kitchen", "and bath 1."]),
             ("Not shown", ["Bath fans, dryer and hood ducts, vent", "pipes, the attic's insulation: MB-103,", "MB-401, MB-402."])]
    fig, bg = m.sheet("MB-504", "3D: Apt B's ducts", "Front building · Apt B (second floor)", notes, scale="3D view: not to scale · measure from MB-103")
    m.head(bg, "Apt B: the second floor, its attic ducts and the hall soffit", f"Furnace F-2, {s['cfm']} CFM, {s['tons']:g} ton. Each label gives the register's tag, its air (CFM), what it is and its size.")
    second_floor(bg, m, .7, .72, 13.2, 9.9)
    m.sx.save(fig, "MB-504", pdf, dpi=r3d.DPI)
