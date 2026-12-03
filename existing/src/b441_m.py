"""441 Baird St mechanical (HVAC) draft, on the owner's room swap (b441_draft.py: each unit's furnace and water heater in the old W/D + linen
spot, the old mech. rooms laundries). Modelled on 390's mechanical set (b390_m.py): the same loads method, symbols and sheet order.

  MB-001  notes, equipment, fan / dryer / hood schedules      MB-101  basement (and unit 1's floor framing): HVAC plan
  MB-002  heating and cooling loads, room by room              MB-102  first-floor flat: HVAC plan
  MB-003  air distribution, venting, the closets enlarged     MB-103  second-floor flat and its attic: HVAC plan
  MB-201  condensers under the deck                            MB-202  line sets: riser, routes, the north side, lengths

Frame (QC M3): the drawings' +x is TRUE WEST and +y is TRUE SOUTH; true north points down the sheet, about 8 deg toward +x (every north arrow).

Loads and airflows: b441_mq.py. Every grille, duct, cap, vent and line set: b441_mr.py.
Run: python3 src/b441_m.py  ->  drawings/441-Baird_Mechanical_Draft.pdf and drawings/png/MB-*.png"""
import math
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Arc, Circle, Polygon as MPoly, Rectangle  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402
from shapely.geometry import LineString, Point, Polygon, box  # noqa: E402
from shapely.ops import nearest_points, unary_union  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheetx as sx  # noqa: E402
from sheetx import HERE  # noqa: E402
import b441_draft as d  # noqa: E402
import b441_mq as mq  # noqa: E402
import b441_mr as mr  # noqa: E402
from common import INK, GREY, table  # noqa: E402

SUP, SUPF, RET, EXH, PVC, LS, RATED, PANEL = "#6a2c91", "#eadcf3", "#2f6fa8", "#c2570c", "#0b7a75", "#b3261e", "#8e1b3a", "#123a6b"
WALLG, FXG, AMB, OK_ = "#b7bcc3", "#9aa1a9", "#b8860b", "#2e7d32"
HALO = [withStroke(linewidth=1.4, foreground="white")]
SYS = {k: mq.system(k) for k in mq.SYSTEMS}
D = mr.layout()
ISSUE = "MECHANICAL DRAFT · 2 DEC 2026"
UNITNAME = {"1": "unit 1 (first floor + basement)", "2": "unit 2 (second floor)"}


def setup():
    sx.KIND[:] = ["MECHANICAL · DRAFT", "2 UNITS (IRC) · FULL GUT"]
    sx.ISSUE2[:] = [ISSUE]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", "Layout from a phone scan. Loads and sizes to be\nconfirmed by the licensed HVAC trade."]


def sheet(number, title, sub, notes, scale="Scale 1/4 in. = 1 ft on 11 x 17 · true north is down the sheet"):
    sx.LEGEND[:] = [scale]
    fig, bg = sx.sheet(number, title, "441 Baird St", sub, notes)
    return fig, bg


def head(bg, title, sub=None):
    bg.text(.7, 10.3, title.upper(), fontsize=10, fontweight="bold", color=INK, va="center")
    if sub: bg.text(.7, 10.06, sub, fontsize=6.6, color=GREY, va="center")


def h2(bg, x, y, t, fs=6.6):
    bg.text(x, y, t, fontsize=fs, fontweight="bold", color=INK, va="center")


def wrap(t, n):
    import textwrap
    return textwrap.wrap(t, n) or [""]


def para(bg, x, y, t, n, fs=5.2, lh=.125, col=INK):
    for ln in wrap(t, n):
        bg.text(x, y, ln, fontsize=fs, color=col, va="center"); y -= lh
    return y


def ftin(v, den=8):
    from math import gcd
    sgn = "-" if v < 0 else ""; tot = round(abs(v) * 12 * den); f_, rem = divmod(tot, 12 * den); w_, fr = divmod(rem, den)
    s = f"{w_}" if fr == 0 else f"{w_} {fr // gcd(fr, den)}/{den // gcd(fr, den)}"
    return f"{sgn}{f_}'-{s}\""


def patch(ax, shp, **kw):
    for P_ in (shp.geoms if hasattr(shp, "geoms") else [shp]):
        if P_.is_empty or P_.geom_type != "Polygon": continue
        ax.add_patch(MPoly(np.array(P_.exterior.coords), closed=True, **kw))


def poly(ax, pts, **kw):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], **kw)


# ---------------------------------------------------------------------------------------------- quiet base plan
def base(ax, fl):
    """The approved layout in grey (walls, windows, doors, fixtures); returns the obstacles labels must avoid."""
    L = mq.layout(fl); key = "B" if fl == "B" else fl
    shell = Polygon(d.SHELL[key]); inner = shell.buffer(-d.T, join_style=2)
    walls = mr.wall_shape(fl)
    gaps = [d.door_gap(w[1], w[2], w[3], w[4]) for w in L["windows"]]
    walls = walls.difference(unary_union(gaps)) if gaps else walls
    ax.add_patch(MPoly(list(inner.exterior.coords), closed=True, fc="#fbfbf9", ec="none", zorder=0.5))
    patch(ax, walls, fc=WALLG, ec="none", zorder=4)
    for _k, axis, w, a0, a1 in L["windows"]:
        r_ = (a0, w - d.T / 2, a1 - a0, d.T) if axis == "h" else (w - d.T / 2, a0, d.T, a1 - a0)
        ax.add_patch(Rectangle(r_[:2], r_[2], r_[3], fc="#e1ecf7", ec="#8fa9c4", lw=.4, zorder=4.5))
    for axis, w, a0, a1, hinge, sw in L["doors"]:
        r = a1 - a0; hp = a0 if hinge == "lo" else a1; d_ = 1 if hinge == "lo" else -1
        if axis == "h":
            c_ = (hp, w); ax.plot([hp, hp], [w, w + sw * r], color="#8d949c", lw=.5, zorder=4.6)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [90, 180] if (d_ == -1 and sw == 1) else [270, 360] if (d_ == 1 and sw == -1) else [180, 270]
        else:
            c_ = (w, hp); ax.plot([w, w + sw * r], [hp, hp], color="#8d949c", lw=.5, zorder=4.6)
            ang = [0, 90] if (d_ == 1 and sw == 1) else [270, 360] if (d_ == -1 and sw == 1) else [90, 180] if (d_ == 1 and sw == -1) else [180, 270]
        ax.add_patch(Arc(c_, 2 * r, 2 * r, theta1=ang[0], theta2=ang[1], color="#aab1b9", lw=.35, zorder=4.6))
    for axis, w, a0, a1 in L["bifolds"] + L["pair"]:
        n = 4; pts = [(a0 + (a1 - a0) * i / n, w + (.35 if i % 2 else 0)) for i in range(n + 1)] if axis == "h" else \
            [(w + (.35 if i % 2 else 0), a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        poly(ax, pts, color="#8d949c", lw=.45, zorder=4.6)
    save = (d.FXE, d.MECH)
    d.FXE, d.MECH = FXG, SUP
    try:
        for f in L["fx"]: d.fixture(ax, f)
    finally:
        d.FXE, d.MECH = save
    for t in ax.texts: t.set_zorder(6.2)
    if fl == "B":
        ax.add_patch(Rectangle((20.23, 21.4), 3.0, 2.5, fill=False, ec=PANEL, lw=.5, ls=(0, (2, 1.5)), zorder=6.6))
        for x0, y, x1 in L.get("egress", []):
            ax.add_patch(Rectangle((x0, y), x1 - x0, 3.0, fill=False, ec="#8fa9c4", lw=.6, ls=(0, (2, 1.5)), zorder=5))
    hard = [walls, mr.fixtures(fl), mr.swings(fl).buffer(.08)] + [box(*(r_ if False else (a0, w - .2, a1, w + .2) if axis == "h" else (w - .2, a0, w + .2, a1))) for _k, axis, w, a0, a1 in L["windows"]]
    hard += [mr.fx_shape(f) for f in L["fx"] if f[0] == "bed"] + mr.panel_boxes(fl)
    return hard


# ---------------------------------------------------------------------------------------------- labels that touch nothing
class Placer:
    """Puts labels and keynote diamonds where they touch nothing (walls, fixtures, swings, ducts, symbols, other text), measuring the
    real text with the renderer, as at 390."""
    def __init__(self, fig, ax, hard, sym=None):
        self.fig, self.ax = fig, ax; self.sym = unary_union(sym) if sym else None
        fig.canvas.draw(); self.r = fig.canvas.get_renderer(); self.inv = ax.transData.inverted()
        self.hard = unary_union([h for h in hard if h is not None and not h.is_empty])
        self.soft = [self.bbox(t) for t in ax.texts if t.get_text().strip()]
        self.leaders = []; self.n = 0
        x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim(); self.frame = box(x0 + .3, y0 + .3, x1 - .3, y1 - .3)

    def bbox(self, t, pad=1.2):
        bb = t.get_window_extent(self.r); (u0, v0), (u1, v1) = self.inv.transform((bb.x0 - pad, bb.y0 - pad)), self.inv.transform((bb.x1 + pad, bb.y1 + pad))
        return box(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))

    def ok(self, shp):
        return self.frame.contains(shp) and not shp.intersects(self.hard) and not any(shp.intersects(o) for o in self.soft) and not any(shp.intersects(l_) for l_ in self.leaders)

    def label(self, p, txt, col, r0=.5, fs=3.6, rmax=5.5, z=14, avoid=None, bold=True, lead=None, region=None, fallback=True):
        """Text at the clear spot nearest p (inside 'region' if one is given and it can be); if it lands farther than 'lead' (ft) from
        what it names, a leader back to it."""
        if region is not None:
            got = self._label(p, txt, col, r0, fs, rmax, z, avoid, bold, lead, region, False)
            if got is not None or not fallback: return got
        return self._label(p, txt, col, r0, fs, rmax, z, avoid, bold, lead, None, True)

    def _label(self, p, txt, col, r0, fs, rmax, z, avoid, bold, lead, region, last):
        x, y = p; self.n += 1; gid = f"L{self.n}"
        t = self.ax.text(x, y, txt, fontsize=fs, color=col, ha="center", va="center", fontweight="bold" if bold else "normal", zorder=z,
                         path_effects=HALO, linespacing=1.1, gid=gid)
        for r_ in np.arange(r0, rmax, .2):
            for ang in range(0, 360, 15):
                cx, cy = x + r_ * math.cos(math.radians(ang)), y + r_ * math.sin(math.radians(ang))
                t.set_position((cx, cy)); bb = self.bbox(t)
                if self.ok(bb) and (avoid is None or not bb.intersects(avoid)) and (region is None or region.contains(bb)):
                    self.soft.append(bb)
                    if lead is not None: self.leader(t, bb, p, lead, col, gid)
                    return (cx, cy)
        if not last: t.remove(); return None
        t.set_position((x, y + r0)); self.soft.append(self.bbox(t)); print(f"   no clear spot for '{txt}'")
        return None

    def leader(self, t, bb, a, far, col, gid):
        if bb.distance(Point(a)) <= far: return
        c = bb.centroid; e0 = LineString([(c.x, c.y), a]).intersection(bb.exterior)
        e0 = e0 if e0.geom_type == "Point" else (list(e0.geoms)[0] if hasattr(e0, "geoms") else Point(c.x, c.y))
        ln = LineString([(e0.x, e0.y), a])
        if any(ln.intersects(o) for o in self.soft[:-1]): return
        self.ax.plot([e0.x, a[0]], [e0.y, a[1]], color=col, lw=.35, zorder=13.5, gid=gid)
        self.ax.add_patch(Circle(a, .05, fc=col, ec="none", zorder=13.6, gid=gid))
        self.leaders.append(ln.buffer(.03))

    def keynote(self, n, anchor, pref=None, col=SUP, reach=9.0, strict=True):
        """Diamond at the clear spot nearest pref (or the anchor), leader to the anchor."""
        shape = anchor if hasattr(anchor, "geom_type") else None
        if shape is not None: anchor = (shape.centroid.x, shape.centroid.y)
        px, py = pref or anchor
        for r_ in np.arange(0.0 if pref else 1.0, reach, .2):
            for ang in range(0, 360, 12 if r_ else 360):
                cx, cy = px + r_ * math.cos(math.radians(ang)), py + r_ * math.sin(math.radians(ang))
                Dm = Polygon([(cx - .6, cy), (cx, cy + .6), (cx + .6, cy), (cx, cy - .6)])
                if not self.ok(Dm.buffer(.05)): continue
                a = anchor
                if shape is not None: bp = nearest_points(shape.exterior if shape.geom_type == "Polygon" else shape, Point(cx, cy))[0]; a = (bp.x, bp.y)
                ld = None
                if a is not None and math.dist((cx, cy), a) > .8:
                    dd = math.dist((cx, cy), a); f_ = (dd - .55) / dd
                    ld = LineString([(cx + (a[0] - cx) * (.55 / dd), cy + (a[1] - cy) * (.55 / dd)), a])
                    if any(ld.buffer(.04).intersects(o) for o in self.soft if not o.contains(Point(a))): continue   # but the zone its anchor is in
                    if strict and self.sym is not None:                       # a leader crosses no duct or symbol but its own
                        own = shape.buffer(.35) if shape is not None else Point(a).buffer(.45)
                        if ld.difference(own).intersects(self.sym): continue
                self.n += 1; gid = f"K{self.n}"
                self.ax.add_patch(MPoly(np.array(Dm.exterior.coords), closed=True, fc="white", ec=col, lw=.7, zorder=19, gid=gid))
                self.ax.text(cx, cy, str(n), fontsize=4.6, color=col, ha="center", va="center", fontweight="bold", zorder=20, gid=gid)
                if ld is not None:
                    self.ax.plot(*zip(*ld.coords), color=col, lw=.4, zorder=18.5, gid=gid); self.ax.add_patch(Circle(a, .06, fc=col, ec="none", zorder=18.6, gid=gid))
                    self.leaders.append(ld.buffer(.04))
                self.soft.append(Dm.buffer(.05)); return (cx, cy)
        if not strict: print(f"   keynote {n}: no clear spot")
        return None

    def room(self, name, shape, fs=3.6):
        """Room name in grey, inside the room, clear of everything."""
        c = shape.representative_point(); t = self.ax.text(0, 0, name, fontsize=fs, color="#7a818a", ha="center", va="center", zorder=11, fontweight="bold")
        best = None; x0, y0, x1, y1 = shape.bounds
        for cx in np.arange(x0 + .3, x1 - .3, .25):
            for cy in np.arange(y0 + .3, y1 - .3, .25):
                dd = math.dist((cx, cy), (c.x, c.y))
                if best is not None and dd >= best[0]: continue
                t.set_position((cx, cy)); bb = self.bbox(t)
                if shape.contains(bb) and self.ok(bb): best = (dd, (cx, cy), bb)
        if best is None: t.remove(); return False
        t.set_position(best[1]); self.soft.append(best[2]); return True


# ---------------------------------------------------------------------------------------------- symbols
def wall_grille(ax, p, n, w, col, ticks=3, arrow="out", lw=.85, aim=None):
    """A grille on a wall face: rectangle w wide, blades, and an arrow (out = supply throw, in = return; 'aim' = blades set at an angle)."""
    u = (abs(n[1]), abs(n[0]))
    a = (p[0] - u[0] * w / 2, p[1] - u[1] * w / 2); b_ = (p[0] + u[0] * w / 2, p[1] + u[1] * w / 2)
    pts = [a, b_, (b_[0] + n[0] * .28, b_[1] + n[1] * .28), (a[0] + n[0] * .28, a[1] + n[1] * .28)]
    ax.add_patch(MPoly(pts, closed=True, fc="white", ec=col, lw=lw, zorder=9.5))
    for k_ in np.linspace(-.3, .3, ticks):
        q0 = (p[0] + u[0] * w * k_, p[1] + u[1] * w * k_); ax.plot([q0[0], q0[0] + n[0] * .28], [q0[1], q0[1] + n[1] * .28], color=col, lw=.4, zorder=9.6)
    if arrow == "out":
        a_ = aim or n
        tip = (p[0] + n[0] * .4 + a_[0] * 1.1, p[1] + n[1] * .4 + a_[1] * 1.1); tail = (p[0] + n[0] * .4, p[1] + n[1] * .4)
    else:
        tail = (p[0] + n[0] * 1.35, p[1] + n[1] * 1.35); tip = (p[0] + n[0] * .38, p[1] + n[1] * .38)
    ax.annotate("", xy=tip, xytext=tail, arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", color=col, lw=.7), zorder=9.6)
    return [Polygon(pts).buffer(.04), LineString([tail, tip]).buffer(.16)]


def stack_shape(r):
    """A first-floor stack's plan outline where it passes the floor (to scale): S-102's 4 x 8 in the closet's corner, S-101's 3-1/4 x 10."""
    if r["room"] == "Kitchen" and r["fl"] == "1": return box(*mr.KSTACK)
    c = r["wallc"]
    if r["kind"] == "chase": return box(c[0] - 5 / 12, c[1] - 1.625 / 12, c[0] + 5 / 12, c[1] + 1.625 / 12)
    w, h = (.27, .83) if r["axis"] == "v" else (.83, .27)
    return box(c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2)


def stack_mark(ax, r, col=SUP):
    """A wall stack or boot in the stud bay or chase, drawn to scale."""
    sh = stack_shape(r); patch(ax, sh, fc=col, ec=col, lw=.3, zorder=9.4, alpha=.85)
    return sh.buffer(.03)


def point_reg(ax, r, col=SUP, below=False):
    """A floor register (slats) or a ceiling register (cross), to scale; 'below' = seen from the level under it (dashed)."""
    if r["kind"] == "floor": sh = mr.floor_reg_box(r["p"])
    else:
        gw, gl = (int(v_) / 12 for v_ in r["g"].split("x")); sh = box(r["p"][0] - gw / 2, r["p"][1] - gl / 2, r["p"][0] + gw / 2, r["p"][1] + gl / 2)
    x0, y0, x1, y1 = sh.bounds
    patch(ax, sh, fc="white" if not below else SUPF, ec=col, lw=.8, ls=(0, (2, 1.2)) if below else "-", zorder=9.6)
    if r["kind"] == "floor" and not below:
        for yy in np.linspace(y0, y1, 6)[1:-1]: ax.plot([x0, x1], [yy, yy], color=col, lw=.35, zorder=9.61)
    if r["kind"] == "ceil":
        ax.plot([x0, x1], [y0, y1], color=col, lw=.4, zorder=9.61); ax.plot([x0, x1], [y1, y0], color=col, lw=.4, zorder=9.61)
    return sh.buffer(.06)


def branch_shape(r, trunk):
    return LineString(r["path"]).buffer(r["d"] / 24, cap_style="flat", join_style="mitre").difference(trunk)


def fan_sym(ax, p, col=EXH, crd=False):
    ax.add_patch(Rectangle((p[0] - .42, p[1] - .42), .84, .84, fc="white", ec=col, lw=.8, zorder=9.5))
    ax.add_patch(Circle(p, .26, fill=False, ec=col, lw=.6, zorder=9.6))
    if crd: ax.add_patch(Rectangle((p[0] - .55, p[1] - .55), 1.1, 1.1, fill=False, ec=RATED, lw=.9, ls=(0, (1.5, 1)), zorder=9.55))
    return box(p[0] - .6, p[1] - .6, p[0] + .6, p[1] + .6)


def cap_sym(ax, p, col=EXH, r=.17, roof=False):
    """A wall cap (dot) or a roof cap (ring with a dot)."""
    if roof:
        ax.add_patch(Circle(p, .3, fc="white", ec=col, lw=.9, zorder=9.3)); ax.add_patch(Circle(p, .1, fc=col, ec=col, zorder=9.31)); return Point(p).buffer(.38)
    ax.add_patch(Circle(p, r, fc=col, ec=col, lw=.6, zorder=9.3)); return Point(p).buffer(r + .08)


def tstat_sym(ax, t):
    x, y = t["p"]; n = t["n"]; cx, cy = x + n[0] * .35, y + n[1] * .35
    ax.add_patch(Circle((cx, cy), .3, fc="white", ec=INK, lw=.7, zorder=9.6))
    ax.text(cx, cy, "T", fontsize=3.4, ha="center", va="center", color=INK, fontweight="bold", zorder=9.7, gid="own")
    return Point(cx, cy).buffer(.34), (cx, cy)


def chase_marks(ax, fl):
    """The closets' vent chase (hatched), the working spaces in the hall (dashed) and unit 2's small lines in the chase."""
    out = []
    c_ = mr.CHASE; ax.add_patch(Rectangle(c_[:2], c_[2] - c_[0], c_[3] - c_[1], fc="#eef1f1", ec="#7d8a8a", lw=.5, hatch="////", zorder=5.6))
    out.append(box(*c_).exterior.buffer(.03))
    for sv in mr.SERVICE: patch(ax, sv, fc="none", ec=SUP, lw=.45, ls=(0, (2, 1.5)), zorder=5.5)
    l_ = mr.LINES2; ax.add_patch(Rectangle(l_[:2], l_[2] - l_[0], l_[3] - l_[1], fc="#3f7fbf", ec="#3f7fbf", lw=.3, zorder=9.13)); out.append(box(*l_).buffer(.03))
    return out


def vent_lines(ax, fl):
    """Each closet's PVC to scale (intake pale, exhaust tinted) to its risers (dots); on the second floor also unit 1's four risers inside the
    chase and the four concentric kits on the roof (ring = intake, dot = exhaust)."""
    out = []
    for v in D["vent"]:
        if v["fl"] == fl:
            sh = mr.band(v["path"], mr.OD[v["dia"]] / 12)
            patch(ax, sh, fc="white" if v["kind"] == "intake" else "#cfe9e4", ec=PVC, lw=.45, zorder=9.1); out.append(sh.buffer(.04))
        if v["fl"] == fl or (fl == "2" and v["unit"] == "1"):
            ax.add_patch(Circle(v["riser"], mr.OD[v["dia"]] / 24, fc=PVC if v["kind"] == "exhaust" else "white", ec=PVC, lw=.5, zorder=9.12)); out.append(Point(v["riser"]).buffer(.18))
    if fl == "2":
        for k_ in D["kits"]:
            ax.add_patch(Circle(k_["term"], mr.KIT_OD[k_["dia"]] / 24 + .06, fill=False, ec=PVC, lw=.9, zorder=9.2)); out.append(Point(k_["term"]).buffer(.3))
    return out


def north_arrow(ax, x, y, L=1.9):
    """True north, down the sheet and about 8 deg toward +x (QC M3): the arrow centred on (x, y)."""
    dx, dy = d.NORTH_VEC
    ax.annotate("", xy=(x + dx * L / 2, y + dy * L / 2), xytext=(x - dx * L / 2, y - dy * L / 2),
                arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.25", color=INK, lw=1.0), zorder=20)
    ax.text(x + dx * (L / 2 + .55), y + dy * (L / 2 + .55), "N", fontsize=6.5, fontweight="bold", ha="center", va="center", color=INK, zorder=20)


def scale_bar(bg, x, y, fpi=4.0, total=10):
    s = 1 / fpi
    for i in range(0, total, 2):
        bg.add_patch(Rectangle((x + i * s, y), 2 * s, .06, fc=INK if (i // 2) % 2 == 0 else "white", ec=INK, lw=.5))
    for i in range(0, total + 1, 2): bg.text(x + i * s, y - .1, f"{i}" + (" ft" if i == total else ""), fontsize=5, ha="center", va="center", color=INK)
    bg.text(x - .1, y + .03, "SCALE 1/4 in. = 1 ft", fontsize=6, fontweight="bold", ha="right", va="center", color=INK)


LEG = [("trunk", "Supply trunk and plenum, to scale; size on the run"), ("br", "Supply duct, round, to scale; size on the run"),
       ("reg", "Supply register HIGH on a wall or soffit face, top 6 in.\nbelow the ceiling; arrow = throw. Tag, CFM: MB-003"),
       ("freg", "Floor register, between two joists (assumed)"), ("creg", "Ceiling register, between two ceiling joists"),
       ("stack", "Stack up from the basement ceiling, to scale"),
       ("ret", "Return grille; arrow = air in"),
       ("tg", "TG transfer grilles through the wall"), ("jump", "Jump duct in the attic, a ceiling grille each end"),
       ("bd", "BD manual balancing damper (every basement branch)"),
       ("exh", "Fan (ceiling) and its duct, to scale, to a wall cap (dot)"), ("roofcap", "Roof cap (fan or dryer)"),
       ("dry", "Dryer vent DV, range hood RH: 4 in. / 6 in. rigid"),
       ("crd", "Fan in the 1-hr ceiling: listed radiation damper"),
       ("vent", "PVC vent (tinted) and intake, 3 in., to scale; dot = riser"), ("kit", "Concentric vent kit on the roof, 2 ft above it"),
       ("chase", "Vent chase (framed, gypsum-lined), in both closets;\nblue = unit 2's gas, condensate, pan drain"),
       ("ls", "Refrigerant line set in a cover on the ceiling,\nand outside at the walls' foot (MB-202)"),
       ("ground", "Solid ground, not dug (owner): nothing runs here"),
       ("keep", "Working space 30 x 30 in. in front of F and WH"),
       ("T", "Thermostat, 5 ft, on an inside wall"),
       ("panel", "Panel's 30 x 36 in. working space: keep clear")]


def legend(bg, x, y, keys=None, fs=5.2, rh=.2):
    bg.text(x, y, "LEGEND", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .22
    for k, t in LEG:
        if keys and k not in keys: continue
        if k == "trunk": bg.add_patch(Rectangle((x, y - .045), .34, .09, fc=SUPF, ec=SUP, lw=.4))
        elif k == "br": bg.add_patch(Rectangle((x, y - .025), .34, .05, fc="white", ec=SUP, lw=.5))
        elif k == "reg":
            bg.add_patch(Rectangle((x + .05, y + .03), .24, .05, fc="white", ec=SUP, lw=.6)); bg.plot([x + .05, x + .29], [y + .08, y + .08], color=WALLG, lw=1.6)
            bg.annotate("", xy=(x + .17, y - .1), xytext=(x + .17, y + .02), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=SUP, lw=.6))
        elif k == "freg":
            bg.add_patch(Rectangle((x + .12, y - .07), .08, .14, fc="white", ec=SUP, lw=.7))
            for yy in (y - .035, y, y + .035): bg.plot([x + .12, x + .2], [yy, yy], color=SUP, lw=.3)
        elif k == "creg":
            bg.add_patch(Rectangle((x + .1, y - .07), .12, .14, fc="white", ec=SUP, lw=.7)); bg.plot([x + .1, x + .22], [y - .07, y + .07], color=SUP, lw=.35)
            bg.plot([x + .1, x + .22], [y + .07, y - .07], color=SUP, lw=.35)
        elif k == "stack": bg.add_patch(Rectangle((x + .12, y - .03), .1, .06, fc=SUP, ec=SUP, lw=.3)); bg.plot([x, x + .34], [y, y], color=WALLG, lw=2.2, zorder=0)
        elif k == "ret":
            bg.add_patch(Rectangle((x + .05, y + .03), .24, .05, fc="white", ec=RET, lw=.7)); bg.plot([x + .05, x + .29], [y + .08, y + .08], color=WALLG, lw=1.6)
            bg.annotate("", xy=(x + .17, y + .02), xytext=(x + .17, y - .1), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=RET, lw=.6))
        elif k == "tg": bg.add_patch(Rectangle((x + .06, y - .02), .22, .04, fc="white", ec=RET, lw=.6)); bg.add_patch(Rectangle((x + .06, y - .1), .22, .04, fc="white", ec=RET, lw=.6))
        elif k == "jump":
            bg.add_patch(Rectangle((x + .02, y - .03), .3, .06, fc="none", ec=RET, lw=.6, ls=(0, (3, 1.5))))
            bg.add_patch(Rectangle((x, y - .05), .07, .1, fc="white", ec=RET, lw=.6)); bg.add_patch(Rectangle((x + .27, y - .05), .07, .1, fc="white", ec=RET, lw=.6))
        elif k == "bd": bg.plot([x, x + .34], [y, y], color=SUP, lw=.5); bg.add_patch(Circle((x + .17, y), .045, fc="white", ec=SUP, lw=.6)); bg.plot([x + .14, x + .2], [y - .035, y + .035], color=SUP, lw=.6)
        elif k == "exh":
            bg.add_patch(Rectangle((x, y - .05), .1, .1, fc="white", ec=EXH, lw=.6)); bg.add_patch(Rectangle((x + .1, y - .02), .24, .04, fc="white", ec=EXH, lw=.5))
            bg.add_patch(Circle((x + .36, y), .03, fc=EXH, ec=EXH))
        elif k == "roofcap": bg.add_patch(Circle((x + .17, y), .06, fc="white", ec=EXH, lw=.8)); bg.add_patch(Circle((x + .17, y), .02, fc=EXH, ec=EXH))
        elif k == "dry": bg.plot([x, x + .34], [y, y], color=EXH, lw=1.2); bg.add_patch(Circle((x + .36, y), .03, fc=EXH, ec=EXH))
        elif k == "crd": bg.add_patch(Rectangle((x + .08, y - .07), .14, .14, fill=False, ec=RATED, lw=.8, ls=(0, (1.5, 1)))); bg.add_patch(Rectangle((x + .11, y - .04), .08, .08, fc="white", ec=EXH, lw=.5))
        elif k == "vent":
            bg.add_patch(Rectangle((x, y - .02), .26, .04, fc="#cfe9e4", ec=PVC, lw=.5)); bg.add_patch(Circle((x + .3, y), .03, fc=PVC, ec=PVC))
        elif k == "kit": bg.add_patch(Circle((x + .17, y), .06, fill=False, ec=PVC, lw=.9)); bg.add_patch(Circle((x + .17, y), .02, fc=PVC, ec=PVC))
        elif k == "chase":
            bg.add_patch(Rectangle((x + .04, y - .06), .26, .12, fc="#eef1f1", ec="#7d8a8a", lw=.5, hatch="////")); bg.add_patch(Rectangle((x + .15, y - .03), .03, .06, fc="#3f7fbf", ec="#3f7fbf"))
        elif k == "keep": bg.add_patch(Rectangle((x + .04, y - .06), .26, .12, fill=False, ec=SUP, lw=.5, ls=(0, (2, 1.5))))
        elif k == "ls": bg.plot([x, x + .34], [y, y], color=LS, lw=1.2, ls=(0, (1, 1.3)))
        elif k == "T": bg.add_patch(Circle((x + .17, y), .06, fc="white", ec=INK, lw=.6)); bg.text(x + .17, y, "T", fontsize=3.2, ha="center", va="center")
        elif k == "panel": bg.add_patch(Rectangle((x + .04, y - .06), .26, .12, fill=False, ec=PANEL, lw=.5, ls=(0, (2, 1.5))))
        elif k == "ground": bg.add_patch(Rectangle((x + .04, y - .06), .26, .12, fc="#efe9dc", ec=AMB, lw=.5, ls=(0, (3, 2)), hatch=".."))
        for i, ln in enumerate(t.split("\n")): bg.text(x + .48, y - i * .112, ln, fontsize=fs, color=INK, va="center")
        y -= rh + .112 * t.count("\n")
    return y


def keynote_list(bg, x, y, KN, n=86):
    bg.text(x, y, "KEYNOTES", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .2
    for i, kn in enumerate(KN):
        bg.text(x + .06, y, str(i + 1), fontsize=5.4, color=kn[3] if len(kn) > 3 else SUP, fontweight="bold", va="center", ha="center")
        ls_ = wrap(kn[0], n)
        for j, ln in enumerate(ls_): bg.text(x + .22, y - j * .108, ln, fontsize=4.8, color=INK, va="center")
        y -= .108 * len(ls_) + .055
    if y < .95: print(f"   keynotes run off the sheet (y {y:.2f})")
    return y


def bd_sym(ax, p):
    x, y = p; ax.add_patch(Circle((x, y), .2, fc="white", ec=SUP, lw=.7, zorder=10.2)); ax.plot([x - .13, x + .13], [y - .13, y + .13], color=SUP, lw=.7, zorder=10.3)
    return Point(p).buffer(.25)


# ---------------------------------------------------------------------------------------------- plan sheets
TITLE = {"B": "Basement and unit 1's floor framing: HVAC plan", "1": "First-floor flat: HVAC plan", "2": "Second-floor flat and its attic: HVAC plan"}
NUMBER = {"B": "MB-101", "1": "MB-102", "2": "MB-103"}


def plan_notes(fl):
    s1, s2 = SYS["1"], SYS["2"]
    if fl == "B":
        return [("This sheet", ["The basement ceiling (open, owner): the", "scanned south half only; the north half", "is solid ground. F-1 stands in the first-",
                                "floor closet and blows DOWN into a plenum", "here; every unit-1 duct runs on this", "ceiling: up to floor registers and two",
                                f"stacks, across to the basement. F-1: {s1['tons']:g} ton,", f"{s1['cfm']} CFM, one zone; basement {s1['bsmt']} by BDs."]),
                ("Rules", ["Everything to scale. Ducts 8 in. or more", "between centres, every run 1/2 in. clear,", "no crossings. Living room and bedroom:",
                           "nothing deeper than 7 in. below the", "joists (7'-0\"); the trunk, plenum and", "8 in. branches over the storage and",
                           "bath only (6'-11\"). SP-B and the solid", "ground stay clear. Storage: no appliance."]),
                ("Verify", ["The joists: ASSUMED north-south, 16 in.", "o.c. Push up one ceiling tile and look.", "7'-7\" to the joists; grade at the west-",
                            "wall caps (1'-6\" above it); lot lines."])]
    if fl == "1":
        return [("This sheet", ["Unit 1 (one zone, T-1 here). F-1 and", "WH-1 in the mech. closet (the old W/D", "and linen spot), doors to the hall. Rooms",
                                "over the basement: FLOOR registers from", "its ceiling. Living room and kitchen", "(over solid ground): wall registers from",
                                "two stacks standing over the basement's", "edge. The old bath: laundry."]),
                ("1-hr ceiling", ["The floor above is the 1-hr separation", "(IRC R302.3). It is crossed only in the", "closet's chase (unit 1's four PVC pipes,",
                                  "unit 2's small lines: each in a listed", "firestop system, R302.4.1) and by two", "fan housings with listed radiation", "dampers. No duct crosses it."]),
                ("Verify", ["Ceiling 8'-0\" (TG over the bedroom 1", "door; R-1 over the closet doors); the", "joists (assumed north-south, 16 in. o.c.);",
                            "the furnace and heater models' clearances."])]
    return [("This sheet", ["Unit 2 (T-2). F-2 (upflow) and WH-2 in", "the closet over unit 1's. Supply goes UP", "into the attic over the south part:",
                            "ceiling registers for the south rooms; a", f"soffit ({ftin(mr.SOFFIT2_BOT)}) along the hall for the", "north rooms, which have no attic.",
                            "Nothing is cut into the floor (the 1-hr", "separation, IRC R302.3)."]),
            ("Roof", ["All four appliances vent through the", "south part's roof, each in its own", "concentric kit; the fans and DV-2 by",
                      "roof caps. Roof boots and flashings:", "coordinate with the reroof. Attic runs", "on the ceiling joists, R-8, 1/2 in. or", "more under the roof; leakage-tested."]),
            ("Verify", ["The attic's height and the pitch (6/12", "assumed) before ordering; the ceiling", "joists (2x8, north-south assumed); the",
                        "ceiling height (8'-0\" assumed: the 7'-2\"", "soffit depends on it)."])]


def plan_sheet(pdf, fl):
    number = NUMBER[fl]; title = TITLE[fl]
    sub = {"B": "Front building · basement (unit 1)", "1": "Front building · first-floor flat (unit 1)", "2": "Front building · second-floor flat (unit 2)"}[fl]
    fig, bg = sheet(number, title, sub, plan_notes(fl))
    head(bg, title, "Ducts, pipes, stacks and grilles to scale in the layer they run in (line sets not to scale). "
         "Sizes from the phone scan (about ± 2 in.). True north is down the sheet.")
    ylim = (-1.5, 33.9) if fl == "B" else (-1.5, 31.5)
    ax = sx.axes(fig, .75, 1.05, (-2.0, 33.0), ylim, 4.0)
    hard = base(ax, fl); L = mr.level(fl); block = []
    g = D["grids"]["B" if fl in ("B", "1") else "2"]
    if fl == "B":                                                         # the north half: solid ground, not dug (owner)
        sh_ = [(0, 14.46), (0, 0), (19.64, 0), (19.64, 5.09), (30.94, 5.09), (30.94, 14.46)]
        ax.add_patch(MPoly(sh_, closed=True, fc="#f3efe5", ec="#d9ccab", lw=0, hatch="..", zorder=1.7))
        ax.add_patch(MPoly(sh_, closed=True, fill=False, ec=AMB, lw=.7, ls=(0, (4, 2)), zorder=1.8))
        block += [LineString(sh_ + [sh_[0]]).buffer(.08)]
        cl = box(*mr.CLOSET); patch(ax, cl, fc="none", ec=SUP, lw=.5, ls=(0, (4, 2)), zorder=5.4); block.append(cl.exterior.buffer(.04))   # the closets above
        op = box(*mr.F1_OPENING); patch(ax, op, fc="none", ec=SUP, lw=.7, zorder=8.9)
        ax.plot([op.bounds[0], op.bounds[2]], [op.bounds[1], op.bounds[3]], color=SUP, lw=.4, zorder=8.9); ax.plot([op.bounds[0], op.bounds[2]], [op.bounds[3], op.bounds[1]], color=SUP, lw=.4, zorder=8.9)
        l_ = mr.LINES2; ax.add_patch(Rectangle(l_[:2], l_[2] - l_[0], l_[3] - l_[1], fc="#3f7fbf", ec="#3f7fbf", lw=.3, zorder=9.13)); block.append(box(*l_).buffer(.05))
    else:
        block += chase_marks(ax, fl)
    if fl in ("B", "2"):
        patch(ax, g.trunk_shape, fc=SUPF, ec=SUP, lw=.5, zorder=8.5, alpha=.7); block.append(g.trunk_shape)
    if fl == "1":                                                         # the plenum and trunk below, for reference
        tb = D["grids"]["B"].trunk_shape
        patch(ax, tb, fc="none", ec=SUP, lw=.45, ls=(0, (3, 2.5)), zorder=3.0, alpha=.6); block.append(tb.boundary.buffer(.06))
    if fl == "2":                                                         # the soffit under the ceiling (dashed), its duct and the drop from the attic
        sf = Polygon(mr.SOFFIT2); patch(ax, sf, fc="none", ec=SUP, lw=.6, ls=(0, (4, 2)), zorder=9.0); block.append(sf.exterior.buffer(.06))
        sd = mr.band(mr.SOFFIT_DUCT, mr.SOFFIT_DUCT_SIZE[0] / 12); patch(ax, sd, fc="#f4ecf9", ec=SUP, lw=.55, zorder=8.6); block.append(sd)
        dr = box(*mr.SOFFIT_DROP); patch(ax, dr, fc="none", ec=SUP, lw=.7, zorder=8.95); b0 = dr.bounds
        ax.plot([b0[0], b0[2]], [b0[1], b0[3]], color=SUP, lw=.4, zorder=8.95); ax.plot([b0[0], b0[2]], [b0[3], b0[1]], color=SUP, lw=.4, zorder=8.95)
        op = box(*mr.F2_OPENING); patch(ax, op, fc="none", ec=SUP, lw=.6, ls=(0, (2, 1.2)), zorder=8.9)
    for r in L["branches"]:
        if len(r.get("path", [])) > 1:
            sh = branch_shape(r, g.trunk_shape)
            patch(ax, sh, fc="white", ec=SUP, lw=.55, ls=(0, (3.5, 1.2)) if r.get("layer") == "A" else "-", zorder=8.7); block.append(sh.buffer(.04))
    for r in L["regs"]:
        if r["kind"] in ("floor", "ceil"): block.append(point_reg(ax, r)); continue
        block += wall_grille(ax, r["p"], r["n"], r["w"], SUP, aim=r.get("aim"))
        if r["kind"] in ("chase", "wall"): block.append(stack_mark(ax, r))
    if fl == "B":                                                         # where each first-floor boot or stack rises from its branch
        for r in L["stacks"]: block.append(point_reg(ax, r, below=True) if r["kind"] == "floor" else stack_mark(ax, r))
        for b_ in L["bd"]: block.append(bd_sym(ax, b_["p"]))
    for rt in L["rets"]:
        block += wall_grille(ax, rt["p"], rt["n"], rt["w"], RET, ticks=5, arrow="in", lw=.9)
    if fl in ("B", "1"):                                                  # R-1B's two stacks in the wall behind F-1
        for a_, b_ in mr.R1B_BAYS:
            sh = box(a_, mr.R1B_WALL[0], b_, mr.R1B_WALL[1]); patch(ax, sh, fc=RET, ec=RET, lw=.3, zorder=9.4, alpha=.85); block.append(sh.buffer(.03))
    for tg in L["tgs"]:
        for p in (tg["a"], tg["b"]):
            w_, h_ = (.14, 1.17) if tg["axis"] == "v" else (1.17, .14)
            ax.add_patch(Rectangle((p[0] - w_ / 2, p[1] - h_ / 2), w_, h_, fc="white", ec=RET, lw=.7, zorder=9.5)); block.append(box(p[0] - w_ / 2, p[1] - h_ / 2, p[0] + w_ / 2, p[1] + h_ / 2).buffer(.05))
    for j in L["jumps"]:                                                  # the jump duct in the attic and its two ceiling grilles
        sh = mr.band(j["path"], j["w"] / 12); patch(ax, sh, fc="none", ec=RET, lw=.6, ls=(0, (3, 1.5)), zorder=8.8); block.append(sh.buffer(.04))
        for e_ in (j["path"][0], j["path"][-1]):
            gb = box(e_[0] - .5, e_[1] - .33, e_[0] + .5, e_[1] + .33); patch(ax, gb, fc="white", ec=RET, lw=.8, zorder=9.5)
            ax.plot([gb.bounds[0], gb.bounds[2]], [gb.bounds[1], gb.bounds[3]], color=RET, lw=.4, zorder=9.51); block.append(gb.buffer(.05))
    for f in L["fan_ducts"]:
        sh = mr.band(f["path"], (6 if f.get("big") else 4) / 12)
        patch(ax, sh, fc="#fff8f2", ec=EXH, lw=.5, zorder=9.15); block.append(sh.buffer(.04)); block.append(cap_sym(ax, f["cap"], roof=f["side"] == "R"))
    for f in L["fans"]: block.append(fan_sym(ax, f["p"], crd=f.get("crd", False)))
    for x_ in L["dry"]:
        if x_["fl"] != fl: continue
        sh = mr.band(x_["path"], 4 / 12); patch(ax, sh, fc="#fbe3cf", ec=EXH, lw=.7, zorder=9.2); block += [sh.buffer(.04), cap_sym(ax, x_["cap"], roof=x_["side"] == "R")]
    for h in L["hood"]:
        if h["ducted"]: poly(ax, h["path"], color=EXH, lw=1.4, zorder=9.2); block += [LineString(h["path"]).buffer(.12), cap_sym(ax, h["cap"])]
    if fl != "B": block += vent_lines(ax, fl)
    if fl == "2":                                                         # the south part's eave and ridge, outside the walls
        for yy, tx in ((mr.GABLE["y0"], "eave"), (mr.GABLE["ridge_y"], "ridge")):
            for xa, xb in ((-1.9, -.25), (31.2, 32.9)): ax.plot([xa, xb], [yy, yy], color="#7d8a8a", lw=.5, ls=(0, (6, 2, 1, 2)), zorder=3)
            ax.text(-1.1, yy - .28, tx, fontsize=3.4, color="#7d8a8a", ha="center", va="center", zorder=7)
    for x_ in L["ls"]:
        poly(ax, x_["path"], color=LS, lw=1.2, ls=(0, (1, 1.3)), zorder=9.25); block.append(LineString(x_["path"]).buffer(.1))
        ax.add_patch(Circle(x_["exit"], .2, fc="white", ec=LS, lw=.9, zorder=9.4)); block.append(Point(x_["exit"]).buffer(.26))
    if fl == "1" and L["ls"]:                                             # outside, at the foot of the recess wall and the north wall, to the condensers
        ex = L["ls"][0]["exit"]; out_ = [(ex[0], ex[1] - .35), (20.25, ex[1] - .35), (20.25, -.45), (mr.COND_X["1"][1] + .3, -.45)]
        poly(ax, out_, color=LS, lw=1.0, ls=(0, (1, 2.2)), zorder=9.05); block.append(LineString(out_).buffer(.1))
        t_ = ax.text(14.6, -.95, "LS-1 and LS-2 outside, at the walls' foot, to AC-1 and AC-2 under the deck (MB-201)", fontsize=3.4, color=LS, ha="center", va="center", zorder=14,
                     fontweight="bold", path_effects=HALO); ls_txt = t_
    tpos = {}
    for t in L["tstat"]: sh, c_ = tstat_sym(ax, t); block.append(sh); tpos[t["tag"]] = c_
    # ---- labels: the base plan's fixture words that a duct or symbol now covers are dropped (the fixture still shows)
    fig.canvas.draw(); rr = fig.canvas.get_renderer(); inv = ax.transData.inverted(); cover = unary_union(block)
    for t in list(ax.texts):
        if abs(t.get_zorder() - 6.2) > .01 or t.get_text().startswith(("P-", "SP-")): continue
        bb = t.get_window_extent(rr); (u0, v0), (u1, v1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1))
        if box(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)).intersects(cover): t.remove()
    P = Placer(fig, ax, hard + block, sym=block)
    if fl == "1" and L["ls"]: P.soft.append(P.bbox(ls_txt))
    if fl != "B": P.soft += [sv.exterior.buffer(.05) for sv in mr.SERVICE]
    if fl == "B":                                                         # the solid ground's words first: the labels keep clear of them
        t_ = ax.text(9.6, 9.3, "SOLID GROUND, NOT DUG (owner)", fontsize=5.0, color=AMB, ha="center", va="center", fontweight="bold", zorder=7,
                     bbox=dict(fc="#f3efe5", ec="none", pad=1.0))
        P.soft.append(P.bbox(t_))
        t_ = ax.text(9.6, 8.1, "No basement under the first floor's north half: no ducts, pipes or\nline sets here. The rooms above (living room, kitchen) are fed from\n"
                     "two stacks standing over the basement's edge (MB-102).", fontsize=3.9, color=AMB, ha="center", va="center", zorder=7, linespacing=1.15,
                     bbox=dict(fc="#f3efe5", ec="none", pad=1.0))
        P.soft.append(P.bbox(t_))
    for r in L["regs"]:
        a_ = (r["p"][0] + r["n"][0] * .9, r["p"][1] + r["n"][1] * .9); ld = 1.1 if r["kind"] in ("floor", "ceil") else 2.2
        R_ = mr.reg_shape(fl, r["room"]).buffer(.15)
        if P.label(a_, f"{r['tag']} · {r['cfm']:.0f} CFM", SUP, r0=.45, lead=ld, region=R_, fallback=False) is None and \
                P.label(a_, f"{r['tag']}\n{r['cfm']:.0f} CFM", SUP, r0=.4, lead=ld, region=R_, fallback=False) is None:
            P.label(a_, f"{r['tag']} · {r['cfm']:.0f} CFM", SUP, r0=.45, lead=ld)
    if fl == "B":
        for r in L["stacks"]: P.label(r["p"] if r["kind"] == "floor" else r["wallc"], f"up to {r['tag']}", SUP, r0=.5, fs=3.4, bold=False, lead=1.6)
        for b_ in L["bd"]: P.label(b_["p"], "BD", SUP, r0=.4, fs=3.4, lead=.5)
    for r in L["branches"]:
        pth = r.get("path", [])
        if len(pth) < 2: continue
        sg = max(zip(pth[:-1], pth[1:]), key=lambda s_: math.dist(*s_))
        a_ = ((sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2)
        P.label(a_, f"{r['d']}\" Ø", SUP, r0=.35, fs=3.4, lead=1.0)
    for rt in L["rets"]:
        how = {"over": "over the doors", "platform": "low, in F-2's platform", "wall": "low"}[rt["kind"]]
        P.label((rt["p"][0] + rt["n"][0] * 1.0, rt["p"][1] + rt["n"][1] * 1.0), f"{rt['name']} {rt['size']} {how}\n{rt['cfm']:.0f} CFM", RET, r0=.5, lead=2.0,
                region=mr.room_shape(fl, rt["room"]).buffer(.15), fallback=True)
    for tg in L["tgs"]:
        P.label(tg["b"] if fl != "B" else tg["a"], f"TG {tg['size']}" + (" over door" if tg["kind"] == "over" else "") + (" to the bedroom" if fl == "B" else ""), RET, r0=.6, lead=1.8)
    for j in L["jumps"]:
        P.label(((j["path"][0][0] + j["path"][-1][0]) / 2, j["path"][0][1]), f"jump duct {j['size']} in the attic", RET, r0=.6, fs=3.4, lead=1.6)
    for f in L["fans"]:
        P.label(f["p"], f"{f['tag']}" + (" + CRD" if f.get("crd") else ""), EXH, r0=.6, lead=1.8)
    yl0, yl1 = ax.get_ylim()
    def outside(c):
        if abs(c[0]) < .3: return box(-1.95, c[1] - 4.5, -.1, c[1] + 4.5)
        if abs(c[0] - 30.94) < .3: return box(31.05, c[1] - 4.5, 32.95, c[1] + 4.5)
        if abs(c[1] - 29.95) < .3: return box(c[0] - 4.5, 30.05, c[0] + 4.5, yl1 - .1)
        if abs(c[1]) < .3: return box(c[0] - 4.5, yl0 + .1, c[0] + 4.5, -.1)
        if abs(c[1] - 5.09) < .3 or (abs(c[0] - 19.64) < .3 and c[1] < 5.2): return box(19.75, .1, 31.0, 5.0)
        return None
    for x_ in L["dry"]:
        if x_["fl"] != fl: continue
        P.label(x_["cap"], f"{x_['tag']} 4\" rigid\n{x_['eq']:.0f} ft eq." + ("\nroof cap" if x_["side"] == "R" else ""), EXH, r0=.5, lead=1.8, region=outside(x_["cap"]))
    for f in L["fan_ducts"]:
        P.label(f["cap"], f"{f['tag']}\n" + ("4\"" if not f.get("big") else "6\"") + (" roof cap" if f["side"] == "R" else " cap"), EXH, r0=.5, fs=3.4, lead=1.5, region=outside(f["cap"]))
    for h in L["hood"]:
        if h["ducted"]: P.label(h["cap"], f"{h['tag']} 6\" wall cap", EXH, r0=.5, lead=1.8, region=box(19.75, .1, 31.0, 5.0))
        else: P.label((h["x"], 18.0), f"{h['tag']} recirculating", EXH, r0=.4, lead=1.8)
    cx_, cy_ = (mr.CLOSET[0] + mr.CLOSET[2]) / 2, (mr.CLOSET[1] + mr.CLOSET[3]) / 2
    for x_ in L["ls"]:
        P.label(x_["exit"], f"LS-{x_['unit']} out, {ftin(mr.LS_WALL_Z)} up,\ndown the wall (MB-202)", LS, r0=.6, fs=3.4, lead=2.2, region=box(20.6, .2, 30.9, 4.6))
    for t in L["tstat"]: P.label(tpos[t["tag"]], t["tag"], INK, r0=.45, fs=3.4, lead=1.2)
    if fl in ("B", "2"):
        t0 = mr.TRUNK["B" if fl == "B" else "A"]; seg = max(zip(t0[:-1], t0[1:]), key=lambda sg: math.dist(*sg)); k_ = mr.UNIT_OF[fl]
        P.label(((seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2), f"Trunk {mr.TRUNK_SIZE[k_]}" + (" in the attic" if fl == "2" else ""), SUP, r0=.9, lead=2.0)
    if fl == "B":
        P.label(((mr.PLEN1[0] + mr.PLEN1[2]) / 2, mr.PLEN1[3]), "plenum under F-1\n(F-1's supply opening: X)", SUP, r0=.7, fs=3.4, lead=1.2)
        P.label((cx_, mr.CLOSET[1]), "mech. closets above (dashed)", SUP, r0=.6, fs=3.3, bold=False, lead=.3)
        P.label((mr.R1B_BAYS[1][1], mr.R1B_WALL[1]), "R-1B up in the wall", RET, r0=.6, fs=3.3, bold=False, lead=1.0)
    if fl == "1":
        t0 = mr.TRUNK["B"]
        P.label(((t0[0][0] + t0[1][0]) / 2, t0[0][1]), "trunk below (MB-101)", SUP, r0=.8, fs=3.4, bold=False, lead=1.6)
        P.label((mr.FURN["1"][2], mr.FURN["1"][3]), "F-1 on CC-1\n(downflow)", SUP, r0=.8, fs=3.4, lead=.6)
        P.label((mr.WH["1"][0] + .7, mr.WH["1"][1] - .6), "WH-1", SUP, r0=.8, fs=3.4, lead=.6)
        P.label((mr.R1B_BAYS[1][1], mr.R1B_WALL[1]), "R-1B from below, into F-1's return", RET, r0=.6, fs=3.3, bold=False, lead=1.0)
    if fl == "2":
        P.label((mr.FURN["2"][2], mr.FURN["2"][3]), "F-2 + CC-2\n(upflow)", SUP, r0=.8, fs=3.4, lead=.6)
        P.label((mr.WH["2"][0] + .7, mr.WH["2"][1] - .6), "WH-2", SUP, r0=.8, fs=3.4, lead=.6)
        sdp = mr.SOFFIT_DUCT
        P.label((sdp[0][0], (sdp[0][1] + sdp[1][1]) / 2), f"soffit: 12 x 8 duct,\nbottom {ftin(mr.SOFFIT2_BOT)}", SUP, r0=.9, fs=3.4, lead=1.2)
        P.label((mr.SOFFIT_DROP[0], mr.SOFFIT_DROP[1]), "drop 9 x 8", SUP, r0=.6, fs=3.3, bold=False, lead=.8)
    names = {"B": ["Living / kitchen", "Bedroom", "Bath", "Storage"],
             "1": ["Living / dining", "Kitchen", "Bedroom 1", "Bath 1", "Bedroom 2", "Bath 2", "Hall", "Laundry"],
             "2": ["Living / dining", "Kitchen", "Bedroom 1", "Bath 1", "Bedroom 2", "Bath 2", "Hall", "Laundry"]}[fl]
    for nm in names:
        if not P.room(nm, mr.room_shape(fl, nm)) and not P.room(nm, mr.room_shape(fl, nm), fs=3.0): print(f"   {number}: no room for the label of {nm}")
    north_arrow(ax, 32.0, 11.0 if fl == "B" else 3.0)
    KN = keynotes(fl, L)
    for i, kn in enumerate(KN):
        col_ = kn[3] if len(kn) > 3 else SUP
        if P.keynote(i + 1, kn[1], kn[2], col=col_) is None and P.keynote(i + 1, kn[1], kn[2], col=col_, reach=16) is None:
            P.keynote(i + 1, kn[1], kn[2], col=col_, reach=16, strict=False)
    keys = {"B": {"trunk", "br", "reg", "freg", "stack", "ret", "tg", "bd", "exh", "dry", "panel", "ground"},
            "1": {"trunk", "br", "reg", "freg", "stack", "ret", "tg", "exh", "dry", "crd", "vent", "chase", "ls", "keep", "T", "panel"},
            "2": {"trunk", "br", "reg", "creg", "ret", "tg", "jump", "exh", "roofcap", "dry", "vent", "kit", "chase", "ls", "keep", "T", "panel"}}[fl]
    y = legend(bg, 9.85, 9.85, keys) - .08
    keynote_list(bg, 9.85, y, KN)
    scale_bar(bg, 2.0, .7)
    sx.save(fig, number, pdf)


def keynotes(fl, L):
    """[(text, anchor, preferred spot, colour)] for one level."""
    s1, s2 = SYS["1"], SYS["2"]; E = mr.els(); K = {v["who"]: v for v in D["kits"]}; LL = mr.lineset_lengths(); BLUE = "#3f7fbf"
    if fl == "B":
        ed = next(f for f in D["fans"] if f["tag"] == "EF-1D")
        return [(f"F-1 stands in the first-floor closet above (MB-102) and blows DOWN through a 13 x 12-1/2 in. opening between two joists "
                 f"({D['fpm'][chr(70) + '-1' + chr(39) + 's supply opening']:.0f} fpm) into a plenum 8 in. deep on the bath's ceiling; the {mr.TRUNK_SIZE['1']} trunk "
                 f"runs east over the storage ({D['fpm']['trunk 1']:.0f} fpm). Line the plenum and the trunk's first 6 ft. If the joists are not where assumed: "
                 "shift the opening or head it off (structural).", box(*mr.PLEN1), None),
                ("First floor from below (owner): round branches on this ceiling to FLOOR registers S-103 to S-106 (a boot up between two joists) and to two "
                 "stacks, S-101 and S-102, standing over the basement's north edge. Basement: S-B1 and S-B2 through the storage's walls, S-B3 on the plenum's "
                 f"face. A manual balancing damper (BD) on every branch: the basement's {s1['bsmt']} CFM and the main floor's are set by them (one zone, T-1 "
                 "upstairs).", None, (6.5, 24.5)),
                ("Living room and bedroom: nothing deeper than 7 in. below the joists (7'-0\", R305.1). The trunk, the plenum and the 8 in. branches run "
                 "over the storage and the bath only (6'-11\"). Ducts 8 in. apart (centres), every run 1/2 in. clear; no crossings. The storage stays one "
                 "full room with no appliance in it (owner).", Point(16.5, 18.95), None),
                (f"R-1B (bedroom, {s1['bsmt']} CFM, 10 ft or more from the range): a 14 x 20 filter grille LOW in the bedroom's north wall into a lined "
                 f"cavity; two 3-1/4 in. sheet-metal stacks (8 and 13 in. wide, {D['ret_fpm']['R1B_bays']:.0f} fpm) rise either side of the joist at x 21.1 "
                 "(assumed) in this wall and the first-floor wall behind F-1, into F-1's return box. No return duct on this ceiling.",
                 box(mr.R1B_BAYS[0][0], mr.R1B_WALL[0], mr.R1B_BAYS[1][1], mr.R1B_WALL[1]), None, RET),
                (f"No windows: EF-1D runs all the time, 100 CFM boost as the kitchen exhaust (R303.1 ex.); 6 in. duct (7'-1\") to the SOUTH wall, "
                 f"{ed['open']:.1f} ft from the door, off the walk (R303.5.2).", Point(*ed["p"]), None, EXH),
                ("Down the chase from the two closets (firestopped at each floor): the coils' and furnaces' condensate and the two heaters' pan drains "
                 "(3/4 in.), to an indirect receptor here with an air gap (plumbing set: the bath or the W/D standpipe); gas up to all four appliances. "
                 "Keep the float switches (M1411.3).", box(*mr.LINES2), None, BLUE),
                ("Caps: EF-1D on the south wall; EF-1C, DV-1B on the west wall south of y 24 (1'-6\" over grade); 3 to 4 ft from the lot lines: survey. "
                 "No vent terminal at this level: all four appliances go out the roof (MB-103). No line set in the basement: each runs on its own floor's "
                 "ceiling (MB-102, MB-103).", Point(30.94, 25.4), None, EXH),
                ("Egress sill about 1'-6\" over grade: a well only if needed (verify grade); one would end 0.3 ft from the lot line. 3 ft from every cap.",
                 box(*mr.EGRESS_WELL), None, "#4a5866"),
                ("Joists: not seen (the ceiling is covered today). ASSUMED north-south at 16 in. o.c.; every boot, stack and the supply opening is set "
                 "between two assumed joists. Push up one ceiling tile and look before ordering.", None, (4.0, 20.0), AMB)]
    if fl == "1":
        e1 = next(f for f in D["fans"] if f["tag"] == "EF-1A"); dv = next(x for x in D["dry"] if x["tag"] == "DV-1")
        r1 = next(r for r in D["rets"] if r["name"] == "R-1")
        return [(f"Mech. closet 1 (the old W/D and linen; 35-1/2 x 60 in. clear; doors to the hall, the kitchen side closed): F-1 ({s1['furn'] // 1000}k, "
                 "2-stage, DOWNFLOW, 14 in.) on cased coil CC-1 (secondary pan + float switch, M1411.3) at the south end; WH-1 at the north end on a 24 in. pan "
                 "with a leak shutoff. 3 in. clear all round F-1 (M1305.1.1; verify the model). Both are sealed-combustion: solid doors. 30 x 30 in. of "
                 "working space in the hall in front of each (dashed).", box(*mr.CLOSET), None),
                (f"F-1 and WH-1: 3 in. PVC pairs across the closet into the chase (open to the closet at its east end), up through the 1-hr floor, each "
                 f"pipe in a listed firestop system (R302.4.1), on up inside unit 2's chase and out the roof (MB-103): {K['F-1']['eq']:.0f} and "
                 f"{K['WH-1']['eq']:.0f} ft eq. Unit 2's gas, condensate and pan drain pass in the same chase.", box(*mr.CHASE), (24.6, 18.6), PVC),
                ("Rooms over the basement: FLOOR registers S-103 to S-106, each between two joists, clear of doors, beds and fixtures (owner). Living "
                 "room and kitchen (over solid ground): registers high on the wall. S-101 from a stack in a 4 in. chase in bedroom 1's corner; S-102 from a "
                 "4 x 8 in. stack in the closet's corner, its grille on the closet's kitchen wall, blades set to throw north-west. No kitchen soffit. "
                 "One zone: T-1 here.", None, (8.0, 3.2)),
                (f"R-1: a {r1['size']} grille over the closet's doors ({D['ret_fpm']['R1']:.0f} fpm), boxed above 6'-10\" to F-1's return box on top; filter "
                 "in the rack at F-1; more than 10 ft from the range (M1602.2). R-1B's two stacks come up in the wall behind F-1 (MB-101).", Point(*r1["p"]), (16.3, 16.0), RET),
                ("1-hr ceiling (IRC R302.3): crossed only in the chase (firestopped) and by the fan housings EF-1A, EF-1B: combo fan / lights listed "
                 "with a ceiling radiation damper for the floor's UL design; their ducts stay inside the floor framing to the east and west walls (a duct "
                 "that must cross a joist: a rated soffit). Downlights: rated fixtures or covers.",
                 LineString(e1["path"]), (5.0, 21.0), RATED),
                ("TG over the bedroom 1 door: 8'-0\" ceiling (assumed: verify) and a non-bearing wall or a shallow header; TG beside the bedroom 2 door.",
                 Point(12.565, 18.05), None, RET),
                ("P-1's working space (dashed): nothing here.", box(12.23, 12.3, 15.23, 14.8), None, PANEL),
                ("RH-1: 6 in. along the wall cabinets and out the recess wall just past the deck's west end, 6'-6\" up; 390's AC-A (pocket) is about "
                 f"{5.09 - max(u['y1'] for u in bay()['u390']):.0f} ft north of it: grease and heat at its coil (owner to accept, or RH-1 recirculating with a "
                 "kitchen fan).", Point(27.0, 5.09), None, EXH),
                (f"Laundry (the old bath, owner): a 27 in. stacked W/D and linen shelves. DV-1: 4 in. rigid up 1 ft behind the dryer and out the recess "
                 f"wall ({dv['eq']:.0f} ft eq.), its cap {dv['above']:.1f} ft over the ground, {dv['cond']:.1f} ft from AC-2 and off its air. Washer drain: the "
                 "old bath's drain (plumbing set; verify).", Point(*dv["cap"]), None, EXH),
                (f"LS-1 (CC-1 to AC-1): up the closet's front corner to the ceiling, over the return box and the heater, then in a 3 x 3 in. cover on "
                 f"the kitchen ceiling to the recess wall; out {ftin(mr.LS_WALL_Z)} up (under the wall's top plates and the deck), down the wall in a cover, along the walls' foot: about "
                 f"{LL['1']['total']:.0f} ft, the coil {-LL['1']['lift']:.1f} ft below AC-1's valves (MB-202). It stays in unit 1. Owner: the cover shows on the "
                 "kitchen ceiling.", Point(mr.LS_X, 12.6), (24.6, 11.2), LS)]
    r2 = next(r for r in D["rets"] if r["name"] == "R-2"); j = D["jumps"][0]; dv2 = next(x for x in D["dry"] if x["tag"] == "DV-2")
    e2b = next(f for f in D["fans"] if f["tag"] == "EF-2B")
    return [(f"Mech. closet 2, over closet 1: F-2 ({s2['furn'] // 1000}k, 2-stage, UPFLOW, 14 in.) on a 16 in. return platform, CC-2 on top (secondary "
             "pan + float switch that stops F-2, M1411.3); WH-2 on a 24 in. pan with a leak shutoff, its drain down the chase. R-2: a "
             f"{r2['size']} filter grille in the platform's face under the shortened doors ({D['ret_fpm']['R2']:.0f} fpm).", box(*mr.CLOSET), (17.4, 17.3)),
            ("The chase (closed, gypsum-lined) carries unit 1's four pipes up through this closet; F-2's and WH-2's pairs rise east of it. All four "
             f"leave by the SOUTH part's north slope, each in its own concentric kit 2 ft over the roof (12 in. + snow), {min(v['eave'] for v in K.values()):.1f} "
             f"ft or more up from the eave, {min(v['near'] for v in K.values()) * 12:.0f} in. or more apart (the makers' spacing governs), "
             f"{min(v['open'] for v in K.values()):.0f} ft or more from every window. Equivalent lengths: F-1 {K['F-1']['eq']:.0f}, WH-1 {K['WH-1']['eq']:.0f}, "
             f"F-2 {K['F-2']['eq']:.0f}, WH-2 {K['WH-2']['eq']:.0f} ft (MB-003). Roof boots: coordinate with the reroof.", box(*mr.CHASE), (24.6, 18.6), PVC),
            (f"CC-2's supply rises between two ceiling joists into an insulated plenum in the attic; the {mr.TRUNK_SIZE['2']} trunk runs east on the "
             "ceiling joists. South rooms: ceiling registers S-203, S-205, S-206. North rooms (no attic over them): a 9 x 8 drop between two joists "
             f"into a 12 x 8 duct in a soffit ({ftin(mr.SOFFIT2_BOT)} bottom, 16 in. wide, 22 in. at its north end) along the hall's east side: S-201 "
             "on its end, S-202 on its west face, S-204 by a stub to bath 1.", Polygon(mr.SOFFIT2), None),
            (f"Bedroom 1's return path: the soffit takes the wall over its door, so a {j['size']} lined jump duct in the attic with a 12 x 8 ceiling "
             f"grille each end ({j['fpm']:.0f} fpm). Bedroom 2: TG beside its door.", Point(*j["path"][0]), None, RET),
            ("Nothing is cut into this floor (the 1-hr separation) but the chase's pipes, each in a listed firestop system (R302.4.1). Fireblock "
             "the soffit at the attic and at every wall (R302.11).", None, (6.0, 25.5), RATED),
            ("Roof caps (owner: allowed): EF-2A north in bath 1's lowered ceiling (7'-6\") and up through the low roof; DV-2 up behind the dryer, "
             f"a 2 ft jog and up through the low roof ({dv2['eq']:.0f} ft eq.; a dryer roof cap with no screen: clean it yearly); EF-2B in the attic to the "
             f"south slope, {e2b['intake']:.1f} ft from the nearest vent kit (10 ft min.). RH-2 in the wall cabinets to the recess wall. Nothing "
             "discharges onto the deck.", Point(*dv2["cap"]), None, EXH),
            (f"LS-2 (CC-2, on F-2, to AC-2): up the closet's front corner to the ceiling, over the heater, through the closet's north wall, then in a "
             f"3 x 3 in. cover on the kitchen ceiling (the last 2.6 ft over the refrigerator's cabinet) to the recess wall. Out {ftin(mr.LS_WALL_Z)} up (under the wall's top plates), down "
             f"the wall in a UV-rated cover, past the deck through a notch in a deck board (not in the ledger or a joist) and on down beside LS-1: about "
             f"{LL['2']['total']:.0f} ft, {LL['2']['lift']:.1f} ft of lift (MB-202). It stays in unit 2: no line set crosses the 1-hr floor. Owner: the "
             "cover shows on the kitchen ceiling and on the wall by the deck.", Point(mr.LS_X, 12.6), (24.6, 11.2), LS),
            ("The attic is low: every run sits on the ceiling joists with its R-8 jacket 1/2 in. or more under the roof; the jump duct is the tightest. "
             "Measure the attic's height before ordering.", None, (24.5, 24.5), AMB)]


# ---------------------------------------------------------------------------------------------- MB-001
def gen():
    E = mr.els(); K = {v["who"]: v for v in D["kits"]}; LL = mr.lineset_lengths(); s1 = SYS["1"]
    return [
        "Scope: full gut; all heating, cooling, ductwork, exhaust and venting are new. Two dwelling units under the IRC: unit 1 = the first-floor flat plus the "
        "basement (its own outside door in the south wall, accepted by the city); unit 2 = the second-floor flat. Compass is TRUE: the drawings' y = 0 wall faces "
        "north (the deck, 390) and x = 0 faces east; true north is down the sheet (EX-202 / EX-203 have it turned 180 deg). The basement is only the scanned south "
        "half: the north half is solid ground, not dug (owner). Design intent to the IRC 2018 / IMC as adopted in West Virginia (confirm the edition Morgantown "
        "enforces), ACCA Manual J / S / D methods (simplified, written out on MB-002 and MB-003) and the equipment instructions.",
        "One system per unit: direct-vent condensing gas furnace (96 % AFUE, 2-stage, 14 in. cabinet), cased cooling coil, outdoor condenser (inverter, low "
        "side-discharge, under the deck). ROOM SWAP (owner): each unit's furnace and water heater stand in a mech. closet where the W/D and linen were, one closet "
        "over the other and both over the basement, doors to the hall, the kitchen side closed. The old mech. rooms (the old baths) are laundries: a 27 in. stacked "
        "W/D and linen shelves. The pantry is gone; the basement storage is one full room with no appliance in it. F-1 is DOWNFLOW on its coil into a plenum on "
        "the basement ceiling; F-2 is UPFLOW on a return platform, its coil on top, into the attic. Unit 1 is ONE zone (owner): thermostat T-1 on the first floor, "
        "the branches set by manual balancing dampers. 50-gal power direct-vent gas water heaters (plumbing sheets to come). Electric ranges and dryers.",
        "Mech. closets (IRC M1305.1, M1305.1.1): 35-1/2 x 60 in. clear. 3 in. at each furnace's sides, back and front (verify the model's closet clearances); the "
        "heater's 24 in. pan clear of the chase and the furnace; doors 4'-5\" wide in front of both, so either appliance comes out without moving the other; 30 x 30 "
        "in. of level working space in the hall in front of each; a light and a receptacle (electrical set). Both appliances are sealed-combustion: solid doors, no "
        "combustion-air louvres. Nothing is stored in the closets.",
        "Fire separation (IRC R302.3): the floor between the units is 1-hr. It is crossed in ONE place, the closets' chase: unit 1's four 3 in. PVC pipes going up, "
        "unit 2's gas (up), condensate and pan drain (down), each through a listed firestop system for that pipe and that floor (R302.4.1; PVC: an "
        "intumescent collar or wrap). In the second-floor closet unit 1's pipes stay inside a framed, gypsum-lined chase: nothing of unit 1 is open to unit 2. No "
        "duct crosses the floor. The two first-floor bath fans' housings (EF-1A, EF-1B, combo fan / lights) pass the rated ceiling, each listed with a ceiling "
        "radiation damper (UL 555C) for the floor's UL design; their ducts stay inside the floor framing to an east- or west-wall cap. Recessed downlights are "
        "membrane penetrations too: rated fixtures or listed covers (electrical set). Fireblock every chase, stack, drop and soffit at each floor, ceiling and "
        "top plate (R302.11).",
        f"Ducts: galvanized steel trunks ({mr.TRUNK_SIZE['1']} on the basement ceiling, {mr.TRUNK_SIZE['2']} in the attic), rigid round branches (flex only the last "
        "5 ft, stretched tight), every joint sealed with mastic, a balancing damper on each branch; everything drawn to scale. Ducts 8 in. or more between centres "
        "where they run side by side, every run 1/2 in. or more clear of the next; no crossings. The basement ceiling stays open (owner): over its living room and "
        "bedroom nothing deeper than 7 in. hangs below the joists (7'-0\" clear under 7'-7\", IRC R305.1); the trunk, the plenum and the 8 in. branches run over "
        "the storage and the bath only (6'-11\"). Nothing runs over the solid ground. JOISTS: not seen (the basement ceiling is covered today); ASSUMED "
        "north-south at 16 in. o.c. on every level. Push up one ceiling tile and look. Every boot, stack, riser, drop and opening is set between two assumed "
        "joists; where they turn out elsewhere, shift it into the bay or head the joist off (structural).",
        "Supply. Unit 1 from below (owner): FLOOR registers in every first-floor room over the basement (the bedrooms and baths), clear of door swings, beds, tubs, "
        "toilets and cabinets, fed from the exposed ducts on the basement ceiling; the living room, entry and kitchen (over solid ground) by registers high on "
        "the wall from two stacks standing over the basement's edge: S-101 in a 4 in. chase in bedroom 1's corner, S-102 in the closet's corner. No kitchen "
        "soffit. Basement: registers from its own ceiling. Unit 2 from above: ceiling registers for the south rooms from the attic; the north rooms (no attic "
        f"over them) from a 12 x 8 duct in a soffit along the hall, {ftin(mr.SOFFIT2_BOT)} bottom under an 8'-0\" ceiling (assumed: verify the ceiling height). "
        "Tags, sizes and CFM: MB-003.",
        f"Returns: R-1, a 30 x 8 grille over closet 1's doors, boxed to F-1's return box (filter in the rack at F-1); R-1B, a filter grille low in the basement "
        "bedroom's north wall, two sheet-metal stacks up the wall behind F-1 into the same box (ducted: not a bare stud cavity, N1103.3.5); R-2, a filter grille in "
        "F-2's platform under the doors. All 10 ft or more from a range (IRC M1602.2); 300 fpm or less at the grilles. Transfers: a grille over the bedroom 1 door "
        "(8'-0\" ceiling assumed; a non-bearing wall or a shallow header) and beside the bedroom 2 door on the first floor; a jump duct in the attic (bedroom 1) "
        "and a grille beside the bedroom 2 door on the second; a grille beside the basement bedroom door. No return from a kitchen, bath, closet, laundry or the "
        "storage.",
        "Ventilation (IRC M1505.4 / ASHRAE 62.2): every bath fan is a combo fan / light that runs all the time at low speed and boosts on a timer and humidity sensor. The "
        "basement living room has no windows: its fan EF-1D runs all the time too (IRC R303.1 exceptions 1 and 2; 6 fc of light per the electrical set) and boosts to "
        "100 CFM as the basement kitchen's exhaust. Rates on MB-003. Each fan to its own cap with a back-draft damper.",
        "Outside caps (IRC M1504.3): 3 ft from lot lines, windows, doors and the gable vent; 10 ft from the furnace and heater intakes unless 3 ft above them; wall "
        "caps 1'-6\" or more above grade; none onto a walk, the stair, the deck or a condenser (R303.5.2). Unit 1: the basement rim on the west wall (south of y 24) "
        "and the south wall (EF-1D); the first-floor ceiling band on the east wall (10 ft over the stair) and the west wall; DV-1 out the recess wall under the "
        "deck, off AC-1's and AC-2's air. Unit 2 by ROOF CAPS (owner: allowed): EF-2A and DV-2 through the north part's low roof, EF-2B through the south slope, "
        "1 ft or more from the roof's edge; RH-2 out the recess wall west of the deck. The west and south walls are 3 to 4 ft from the county lot lines: survey "
        "before cutting.",
        "Dryers (electric, all vented): 4 in. rigid smooth metal duct, no screws through it, 8 ft max. transition, to a dryer cap with a damper; 35 ft equivalent max. "
        "with smooth long-radius elbows, 1'-9\" each (IRC Table M1502.4.5.1), every rise counted from the dryer's outlet. DV-1 (first-floor laundry): up 1 ft behind "
        "the dryer and out the recess wall. DV-2 (second-floor laundry): up behind the dryer and out the low roof by a dryer roof cap (damper, no screen; clean it "
        "yearly). DV-1B (basement) as before, to the west wall. Washer drains: the old baths' drains (plumbing set; verify they are there and sized). Range hoods "
        "300 CFM max.: RH-1, RH-2 ducted 6 in. out the recess's north wall; RH-1B recirculating (EF-1D is that kitchen's exhaust).",
        "Venting (owner): all four appliances go straight up through the stacked closets and out the SOUTH part's roof (unit 1's four pipes in ONE chase, unit 2's "
        "beside it in its own closet), each through its own concentric kit "
        "(3 in. PVC vent + intake). Terminals 12 in. above the roof plus 12 in. for snow (2 ft drawn); 12 in. or more apart or the makers' spacing; 2 ft or more "
        "up the slope from the eave; 10 ft from every exhaust cap; IRC G2427.8 distances from windows and the gable vent. Pipes sloped back 1/4 in. per ft and "
        f"supported per the makers. Equivalent lengths: F-1 {K['F-1']['eq']:.0f} ft and F-2 {K['F-2']['eq']:.0f} ft of {K['F-1']['max']} assumed; WH-1 "
        f"{K['WH-1']['eq']:.0f} ft and WH-2 {K['WH-2']['eq']:.0f} ft of {K['WH-1']['max']} assumed (MB-003; the makers' tables govern). ROOF BOOTS: COORDINATE "
        "WITH THE REROOF. Every earlier route is dropped: no kits in the south wall or the gable, no vent in a joist bay or along the attic. Condensate (with a "
        "neutralizer) and the heaters' pan drains (3/4 in., P2801.6.2) go down the chase to an indirect receptor in the basement (plumbing set), or by a pump; "
        "CC-1 and CC-2 have secondary pans with a float switch that stops the furnace (IRC M1411.3); a leak shutoff on each heater.",
        "Refrigerant R-32 (A2L, UL 60335-2-40): coils with the maker's factory leak detector; on a leak the furnace runs its blower to mix the air (unit 1 has no zone "
        "dampers, so the whole unit gets it). Indoor joints brazed; no flare joints indoors; the maker's A2L rules for charge, room size and labels.",
        "Ducts and leakage (IRC N1103.3): unit 1's ducts are all inside the envelope (the basement and the closet), so no leakage test is required (do one at "
        "start-up anyway). Unit 2's soffit duct is inside the envelope; its attic runs (the plenum, the trunk, S-203, S-205, S-206, the jump duct, EF-2B) are "
        "outside it: R-8 insulation, sealed, and a total leakage test at rough-in or final (N1103.3.3).",
        "Condensers: two low side-discharge inverter units under the deck on the north side, between 441 and 390, east of 390's three units in the open pocket; "
        "30 x 30 in. of service space on each control side (IRC M1305.1). Shutoffs D-1, D-2 on the recess wall in the open pocket, in sight of both. Line sets: "
        "each stays in its own unit. From the coil up to the closet's ceiling, in a 3 x 3 in. cover on the kitchen ceiling to the recess wall, out, down the wall "
        "in a UV-rated cover (LS-2 past the deck) and along the walls' foot to its condenser: "
        f"about {LL['1']['total']:.0f} ft (LS-1) and {LL['2']['total']:.0f} ft (LS-2), LS-2 with {LL['2']['lift']:.0f} ft of lift, inside the "
        f"{mr.LS_LIMIT['length']:.0f} ft and {mr.LS_LIMIT['lift']:.0f} ft assumed for the Fit (verify its manual; charge is added per ft over "
        f"{mr.LS_LIMIT['free']:.0f}). MB-201, MB-202.",
        "Thermostats: T-1 first-floor hall (one zone for unit 1), T-2 second-floor hall; 5 ft up on an inside wall, 2 ft or more from any grille. Start-up: set each "
        "register to its CFM on MB-003 with its damper (balancing report), check the charge, gas pressure and temperature rise.",
        "Other trades (owner): the electrical and plumbing sets follow the same routing. Unit 1 from below, through the open basement ceiling and up into the "
        "first floor's floor and walls; unit 2 whichever is easier, up the chase or down from the attic. They cross the 1-hr floor only in the chase or with "
        "their own listed firestop systems."]


def exhaust_rows():
    rows = []
    fr = {k: mq.fans(k) for k in ("1", "2")}
    order = {"EF-1A": 0, "EF-1B": 1, "EF-1C": 2, "EF-1D": 3, "EF-2A": 0, "EF-2B": 1}
    def where(x):
        c = x["cap"]
        if x.get("side") == "R": return f"roof cap, {mr.ftin_el(x['el'])}"
        nm = "recess's north wall" if abs(c[1] - 5.09) < .3 else "recess wall (faces west)" if abs(c[0] - 19.64) < .3 and c[1] < 5.2 else f"{mr.COMPASS.get(x.get('side'), '?')} wall"
        return nm + f" cap, {mr.ftin_el(x['el'])}" + (" (survey)" if x.get("lot", 9) < mr.LOT_MIN else "")
    for f in D["fans"]:
        k = f["unit"]; cont = fr[k]["rates"][order[f["tag"]]]
        typ = "Fan / LED light combo, DC, mid-ceiling" + (", listed with a CRD (1-hr ceiling)" if f.get("crd") else "") if not f.get("big") else "Ceiling exhaust fan, DC (kitchen + living)"
        flow = f"{100 if f.get('big') else 80} boost / {cont} continuous"
        duct = ("6 in." if f.get("big") else "4 in.") + (" insulated" if f["space"] == "2" else "") + f" smooth, about {f['len']:.0f} ft"
        rows.append([f["tag"], f"{k}: {mq.LEVEL_NAME[f['fl']]} {f['room'].lower()}", typ, flow, duct, where(f), "timer + humidity" if not f.get("big") else "timer (cooking)"])
    for x in sorted(D["dry"], key=lambda x: x["tag"]):
        run = f"4 in. rigid, {x['len']:.0f} ft + {abs(x['rise']):.0f} ft up, {x['eq']:.0f} ft eq."
        rows.append([x["tag"], f"{x['unit']}: {mq.LEVEL_NAME[x['fl']]} " + ("W/D" if x["fl"] == "B" else "laundry"), "Dryer exhaust (electric dryer)", "per dryer", run, where(x), "-"])
    for h in D["hood"]:
        rows.append([h["tag"], f"{h['unit']}: {mq.LEVEL_NAME[h['fl']]} kitchen", "Range hood, 300 CFM max.", "300 max" if h["ducted"] else "-",
                     "6 in. metal, along the cabinets and out" if h["ducted"] else "recirculating, charcoal filter", where(h) if h["ducted"] else "- (EF-1D exhausts)", "on the hood"])
    return rows


def notes_sheet(pdf):
    notes = [("Read with", ["MB-002 loads, MB-003 air distribution", "and venting, MB-101 to MB-103 plans,", "MB-201 condensers, MB-202 line sets.",
                            "Layout: D-101 to D-103 (the room swap)."]),
             ("Owner's decisions", ["2 units (IRC), unit 1 = first floor +", "basement, one zone. True compass. The", "north half is solid ground. Furnace and",
                                    "heater of each unit in the old W/D +", "linen spot; the old mech. rooms are", "laundries; no pantry. Vents through",
                                    "the roof. Floor registers over the", "basement. Condensers under the deck", "(north). Electric ranges and dryers."]),
             ("Owner to approve", ["Bath 2's east wall moves 5-1/4 in.", "west on both floors (the closet's", "depth): its vanity is 24 in. The 7'-2\"",
                                   "soffit along unit 2's hall. Roof caps", "for DV-2, EF-2A, EF-2B. The line sets'", "covers on both kitchen ceilings."]),
             ("Open questions", ["The joists (push up a ceiling tile);", "ceiling heights (8'-0\" assumed on the", "second floor); the attic's height and",
                                 "the pitch; the furnace and heater", "models' closet clearances and vent", "tables; the Fit's line-set limits;",
                                 "the washer drains; survey (lot lines", "3 to 4 ft off); grade at DV-1B and", "DV-1; RH-1 by 390's AC-A."])]
    fig, bg = sheet("MB-001", "Mechanical notes and schedules", "Front building · both units", notes, scale="Not to scale · on 11 x 17")
    head(bg, "Mechanical general notes, equipment and fan schedules")
    y = 9.87
    for i, t in enumerate(gen()):
        bg.text(.72, y, f"{i + 1}.", fontsize=5.4, color=INK, va="center", fontweight="bold")
        ls_ = wrap(t, 262)
        for j, ln in enumerate(ls_): bg.text(.95, y - j * .104, ln, fontsize=4.8, color=INK, va="center")
        y -= .104 * len(ls_) + .03
    y -= .04
    h2(bg, .7, y, "EQUIPMENT SCHEDULE", 6.4); y -= .14
    s1, s2 = SYS["1"], SYS["2"]; U = mq.UNIT
    rows = [["Tag", "Serves", "Equipment", "Capacity", "Airflow", "Electrical (verify nameplate)", "Location"]]
    for k, s in (("1", s1), ("2", s2)):
        mca, br = U["mca"][s["tons"]]
        loc = "first-floor mech. closet" if k == "1" else "second-floor mech. closet"
        rows += [[f"F-{k}", UNITNAME[k], "Gas furnace, 96 % AFUE, direct vent, 2-stage, ECM blower, 14 in. cabinet, " + ("DOWNFLOW on CC-1 (a model listed for downflow)"
                  if k == "1" else "UPFLOW on a 16 in. return platform"), f"{s['furn'] // 1000}k Btu/h in, {s['furn'] * .96 / 1000:.1f}k out",
                  f"{s['cfm']} CFM cool", "120 V, 15 A circuit, about 7 A", loc],
                 [f"CC-{k}", "", "Cased cooling coil " + ("under F-1 (downflow)" if k == "1" else "on top of F-2") + ", secondary pan + float switch"
                  + (" (over unit 1)" if k == "2" else "") + f", AHRI match for AC-{k}, factory A2L leak detector", f"{s['tons']:g} ton", "", "", f"{'under' if k == '1' else 'on'} F-{k}"],
                 [f"AC-{k}", "", f"Condenser, inverter, LOW side-discharge, R-32, a deck over it allowed by its maker (e.g. {U['name'].split(' (')[0]} {U['models'][s['tons']]})",
                  f"{s['tons']:g} ton", "", f"240 V, MCA {mca} A, {br} A breaker (that unit)", "under the deck, MB-201"]]
        if k == "1":
            rows += [["T-1", UNITNAME[k], "Thermostat, first-floor hall: one zone for all of unit 1 (owner: the main floor has priority)", "", "", "thermostat cable", "MB-102"],
                     ["BD", "", "Manual balancing dampers with locking quadrants on every basement-ceiling branch (S-101 to S-106, S-B1, S-B2); S-B3 at its register", "",
                      f"basement {s1['bsmt']} CFM", "", "basement ceiling"]]
        else:
            rows += [["T-2", UNITNAME[k], "Thermostat, second-floor hall", "", "", "thermostat cable", "MB-103"]]
        rows += [[f"WH-{k}", UNITNAME[k], "Gas water heater, 50 gal, power direct vent, high input (about 62k Btu/h, as 390): 24 in. pan with 3/4 in. drain, leak shutoff", "50 gal", "",
                  "120 V receptacle", loc]]
    y = table(bg, .7, y, [.55, 1.75, 5.05, 1.25, .95, 1.75, 1.25], rows, fs=4.5, rh=.112) - .11
    h2(bg, .7, y, "FAN, DRYER AND HOOD SCHEDULE (from the plans)", 6.4); y -= .14
    rows = [["Tag", "Unit: room", "Type", "Airflow CFM", "Duct", "Outside (cap EL)", "Control"]] + exhaust_rows()
    y = table(bg, .7, y, [.6, 2.1, 3.25, 1.15, 2.45, 1.75, .85], rows, fs=4.5, rh=.112)
    if y < .95: print(f"   MB-001 runs off the sheet (y {y:.2f})")
    sx.save(fig, "MB-001", pdf)


# ---------------------------------------------------------------------------------------------- MB-002
def loads_sheet(pdf):
    notes = [("Method", ["ACCA Manual J method, simplified and", "written out room by room, as at 390:", "heat loss = U x A x (70 - 9 F) per surface",
                         "  + infiltration + ventilation;", "heat gain = U x A x CLTD + glass x SHGC", "  x sun + people, lights, appliances", "  + infiltration + ventilation."]),
             ("Assumed (verify)", ["Flats' ceilings 8'-0\", basement 7'-7\";", "window heights 5 ft (4 ft basement);", "the gut insulates as listed below;",
                                   "the north half is solid ground (owner):", "the basement's north wall holds earth,", "the first floor's north half sits on it."])]
    fig, bg = sheet("MB-002", "Heating and cooling loads", "Front building · both units", notes, scale="Not to scale · on 11 x 17")
    head(bg, "Heating and cooling loads · room by room · Manual J method (390's conditions)")
    C = mq.conditions(); y = 9.85
    cond = [["Design conditions", "Value"], ["Location, climate zone", f"{mq.DES['place']}, zone {mq.DES['zone']}"], ["Winter: outdoor / indoor", f"{mq.DES['t_out_h']} F / {mq.DES['t_in_h']} F (dT {C['dth']} F)"],
            ["Summer: outdoor / indoor", f"{mq.DES['t_out_c']} F / {mq.DES['t_in_c']} F at 50 % RH (dT {C['dtc']} F)"], ["Moisture difference", f"{mq.DES['gr']} grains per lb"],
            ["Infiltration (after air sealing)", f"{mq.ACH_H} ACH winter, {mq.ACH_C} ACH summer"], ["People", "1 per bedroom + 1 (living room); 230 S / 200 L Btu/h"]]
    table(bg, .7, y, [1.55, 2.35], cond, fs=4.9, rh=.145)
    env = [["Assumed after the gut", "U", "CLTD"], ["2x4 walls R-15; basement walls above grade", f"{mq.U['wall']}", f"{mq.CLTD['wall']}"],
           ["Basement walls below grade (LiDAR), R-15 in", f"{mq.U['stone']}", f"{mq.CLTD['stone']}"], [f"Windows, double pane (SHGC {mq.SHGC})", f"{mq.U['window']}", "dT + sun"],
           ["Entrance doors", f"{mq.U['door']}", f"{mq.CLTD['door']}"], ["Second-floor ceiling, R-49 blown", f"{mq.U['ceil']}", f"{mq.CLTD['ceil']}"],
           ["Basement floor on earth, per ft", f"F {mq.F_SLAB}", "-"]]
    table(bg, 4.85, y, [1.95, .45, .55], env, fs=4.9, rh=.145)
    sol = [["Sun", "N", "E", "S", "W"], ["Btu/h sf"] + [f"{mq.SOLAR[k_]}" for k_ in ("N", "E", "S", "W")]]
    table(bg, 8.0, y, [.55, .32, .32, .32, .32], sol, fs=4.9, rh=.145)
    bg.text(8.0, y - .4, "True north is down the sheet (drawn -y), about", fontsize=4.7, color=GREY, va="center")
    bg.text(8.0, y - .53, "8° toward +x: taken as exact (QC M3).", fontsize=4.7, color=GREY, va="center")
    y = 8.6
    hdr = ["Level · room", "Area", "Walls sf", "Glass sf", "Ceil. sf", "Heat: surf.", "+ air", "= Heat Btu/h", "Cool: surf.", "+ inside", "+ air", "= Cool Btu/h", "CFM"]
    wid = [1.62, .36, .45, .45, .42, .6, .42, .66, .6, .5, .4, .66, .55]
    for k, s in SYS.items():
        rows = [hdr]
        for x in s["rooms"]:
            wa = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith(("Wall", "Foundation"))); ga = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith("Window"))
            ca = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith("Ceiling"))
            hs = sum(rw[3] for rw in x["rows"]); cs = sum(rw[4] for rw in x["rows"])
            cfm = f"via {x['via'].split(' /')[0].lower()}" if "via" in x else (f"{x['cfm']}" if "cfm" in x else "-")
            rows.append([f"{ {'B': 'Bsmt', '1': '1st', '2': '2nd'}[x['fl']] } {x['name']}", f"{x['A']:.0f}", f"{wa:.0f}", f"{ga:.0f}", f"{ca:.0f}", f"{hs:,.0f}",
                         f"{x['inf_h'] + x['vent_h']:,.0f}", f"{x['H']:,.0f}", f"{cs:,.0f}", f"{x['int']:,.0f}", f"{x['inf_c'] + x['vent_c']:,.0f}", f"{x['C']:,.0f}", cfm])
        rows.append(["Latent (moisture)", "", "", "", "", "", "", "", "", f"{mq.PEOPLE_L * s['npeople']:,}", f"{s['lat'] - mq.PEOPLE_L * s['npeople']:,.0f}", f"{s['lat']:,.0f}", ""])
        rows.append([f"TOTAL UNIT {k}", "", "", "", "", "", "", f"{s['H']:,.0f}", "", "", "", f"{s['Ct']:,.0f}", f"{s['cfm']}"])
        bg.text(.7, y, f"UNIT {k} · {mq.SYSTEMS[k]['name'].split(': ')[1].upper()} · infiltration {s['inf_h']:.0f} / {s['inf_c']:.0f} CFM, ventilation {s['vent']:.0f} CFM",
                fontsize=6.0, fontweight="bold", color=INK, va="center")
        y = table(bg, .7, y - .1, wid, rows, fs=4.6, rh=.126) - .2
    bg.text(.7, y + .02, "Unit 1 is one zone (owner); the basement's rooms are set by balancing dampers. 'via' = open to that room: its register covers both. Closets, the storage, the laundries and the "
            "mech. closets: counted in the totals, no register.", fontsize=4.6, color=GREY, va="center")
    x0 = 8.85; yy = 8.6
    h2(bg, x0, yy, "EQUIPMENT SIZING (Manual S, as 390)", 6.4); yy -= .19
    for k, s in SYS.items():
        X = s["ext"]
        lines = [f"Unit {k}: heat loss {s['H']:,.0f} Btu/h (at -15 F: {X['H']:,.0f}); furnace {s['furn'] // 1000}k in x 96 % = {s['furn'] * .96 / 1000:.1f}k out:",
                 f"  the smallest made: {s['furn'] * .96 / s['H'] * 100:.0f} % of the design loss. 2-stage, so it runs long, quiet low-fire cycles.",
                 f"Cooling {s['Cs']:,.0f} sensible + {s['lat']:,.0f} latent = {s['Ct']:,.0f} Btu/h ({s['Ct'] / 12000:.2f} ton).",
                 (f"  {s['tons']:g} ton inverter = {s['tons'] * 12000 / s['Ct'] * 100:.0f} % of the load: sized up for the owner's 105 F (below)." if s['tons'] > s['tons_min'] else
                  f"  {s['tons']:g} ton inverter = {s['tons'] * 12000 / s['Ct'] * 100:.0f} % of the load: the smallest ducted size made; it turns down."),
                 f"Blower {s['cfm']} CFM = {s['cfm'] / s['tons']:.0f} CFM per ton{' (the most the ' + mr.TRUNK_SIZE[k] + ' trunk takes)' if s['cfm'] < 400 * s['tons'] else ''}; rooms get it in",
                 "  proportion to the larger of their heat and cool shares (Manual D)."]
        for ln in lines: bg.text(x0, yy, ln, fontsize=4.9, color=INK, va="center"); yy -= .125
        yy -= .06
    why = [f"unit {k}'s {s['tons']:g} ton is set by the owner's 105 F rule ({s['tons_min']:g} ton gives under 90 % then)" if s["tons"] > s["tons_min"] else
           f"unit {k}'s {s['tons']:g} ton is the smallest ducted size made" for k, s in SYS.items()]
    for t in wrap("MANUAL S DEVIATION (IRC M1401.3), a deliberate choice: " + ("both condensers are" if all(s["tons"] * 12000 / s["Ct"] > 1.15 for s in SYS.values()) else "a condenser is") +
                  " above Manual S's 115 % of the total load and both furnaces well above the heat loss. Reasons: " + "; ".join(why) +
                  "; both 40k furnaces are the smallest made. Inverter compressors and 2-stage burners turn down to the load; confirm with the HVAC designer of record.", 132):
        bg.text(x0, yy, t, fontsize=4.7, color=RATED, va="center"); yy -= .118
    yy -= .08
    x = mq.room("2", "2", "Bedroom 1")
    h2(bg, x0, yy, "WORKED EXAMPLE: SECOND-FLOOR BEDROOM 1", 6.4); yy -= .17
    bg.text(x0, yy, f"{x['A']:.0f} sf, ceiling {x['hgt']:.1f} ft, walls {' and '.join(mr.COMPASS[br] for L_, n_, br in x['edges'])}, attic above", fontsize=4.9, color=INK, va="center"); yy -= .13
    for rw in x["rows"]:
        bg.text(x0, yy, f"{rw[0]}: {rw[1]} x U {rw[2]} -> heat {rw[3]:,.0f}, cool {rw[4]:,.0f}", fontsize=4.8, color=INK, va="center"); yy -= .12
    bg.text(x0, yy, f"Air (infiltration + ventilation share): heat {x['inf_h'] + x['vent_h']:,.0f}, cool {x['inf_c'] + x['vent_c']:,.0f}", fontsize=4.8, color=INK, va="center"); yy -= .12
    bg.text(x0, yy, f"Inside: person 230 + lights + computer 150 = {x['int']:,.0f}", fontsize=4.8, color=INK, va="center"); yy -= .12
    bg.text(x0, yy, f"Totals: heat {x['H']:,.0f} Btu/h, cool {x['C']:,.0f} Btu/h -> {x['cfm']} CFM", fontsize=4.9, color=INK, va="center", fontweight="bold"); yy -= .26
    E = mq.EXTREME
    h2(bg, x0, yy, f"CHECK AT THE OWNER'S EXTREMES ({E['t_out_h']} F AND {E['t_out_c']} F)", 6.4); yy -= .12
    rows = [["Unit", f"Heat loss {E['t_out_h']} F", "Furnace out", f"Cool load {E['t_out_c']} F", f"AC at {E['t_out_c']} F", "Result"]]
    for k, s in SYS.items():
        X = s["ext"]; cap = mq.CAP_105 * s["tons"] * 12000
        rows.append([k, f"{X['H']:,.0f}", f"{s['furn'] * .96:,.0f}", f"{X['Ct']:,.0f}", f"{cap:,.0f}", "holds 75 F" if cap >= X["Ct"] else f"{cap / X['Ct'] * 100:.0f} %: +1-2 F at peak"])
    yy = table(bg, x0, yy, [.38, .72, .62, .72, .62, .95], rows, fs=4.7, rh=.135) - .1
    for t in ["Same model with the outdoor temperatures moved: walls and roof +18 F, moisture 40 grains. Manual J sizes to the 1 % values (9 F / 87 F);",
              f"sizing to a record makes units short-cycle and leave the air damp. So inverter condensers, checked to give 90 % at {E['t_out_c']} F",
              f"at full speed ({mq.CAP_105:.0%} of rating assumed); both furnaces carry the {E['t_out_h']} F loss."]:
        bg.text(x0, yy, t, fontsize=4.7, color=INK, va="center"); yy -= .118
    yy -= .14
    bv = mq.basement_vent()
    h2(bg, x0, yy, "THE NORTH HALF: SOLID GROUND, NOT DUG (owner)", 6.4); yy -= .16
    fe = sum(rw[3] for x_ in SYS["1"]["rooms"] for rw in x_["rows"] if rw[0].startswith("Floor over earth"))
    nw = sum(rw[3] for x_ in SYS["1"]["rooms"] if x_["fl"] == "B" for rw in x_["rows"] if rw[0] == "Foundation wall N")
    for t in [f"No basement under the first floor's north half: its edge is counted as a floor over earth (F {mq.F_SLAB} x the outside perimeter, {fe:,.0f} Btu/h), and the",
              f"basement's north wall, which holds the earth, as a foundation wall ({nw:,.0f} Btu/h). Unit 1's 62.2 floor area is the first floor + the scanned",
              f"basement: {mq.floor_area('1'):,.0f} sf, {SYS['1']['vent']:.0f} CFM. If the north half turns out to be a void, seal and insulate it; rerun."]:
        bg.text(x0, yy, t, fontsize=4.7, color=INK, va="center"); yy -= .118
    sx.save(fig, "MB-002", pdf)


# ---------------------------------------------------------------------------------------------- MB-003
def dist_sheet(pdf):
    notes = [("Air distribution", ["Room CFM from MB-002. Registers for", "about 500 fpm; branches at about 0.08", "in. per 100 ft; filter returns 300 fpm",
                                   "or less through the filter (as 390)."]),
             ("Through the 1-hr floor", ["Only the items in the list on this sheet;", "each with its listed protection."]),
             ("Vent terminals", ["ELs from the basement door's grade", f"(EL {mr.EL_BASE:.0f}, LiDAR), assumed floors and", "an assumed 6/12 roof: check on site."]),
             ("Joists", ["Drawn dashed in the closet plans:", "ASSUMED north-south, 16 in. o.c., on", "every level. Push up one ceiling tile", "and look."])]
    fig, bg = sheet("MB-003", "Air distribution, ventilation and venting", "Front building · both units", notes, scale="As noted · on 11 x 17")
    head(bg, "Air distribution schedule, ventilation, venting and what passes the 1-hr floor")
    y = 9.85; wid = [.5, 1.4, .36, 1.15, .45, 2.35, .42]; xx = .7
    lvn = {"B": "Bsmt", "1": "1st", "2": "2nd"}; how = {"wall": "high wall", "chase": "high wall", "soffit": "soffit face", "plenum": "on the plenum", "floor": "floor", "ceil": "ceiling"}
    for k, s in SYS.items():
        rows = [["Tag", "Level · room", "CFM", "Register", "Duct", "Fed by", "Throw"]]
        for r in [r for r in D["regs"] if r["unit"] == k]:
            fed = r["feed"] + (f", {r['stack'].replace(' ', '')}" if r["kind"] == "chase" and r["tag"] != "S-102" else "")
            if r["unit"] == "1" and len(r.get("path", [])) > 1: fed += "; BD"
            th = throw(r)
            rows.append([r["tag"], f"{lvn[r['fl']]} {r['room']}", f"{r['cfm']:.0f}", f"{r['g']} {how[r['kind']]}", f"{r['d']} in. Ø" if len(r.get("path", [])) > 1 else "-", fed,
                         f"{th:.0f} ft" if th > 0 else "-"])
        for rt in [rt for rt in D["rets"] if rt["unit"] == k]:
            rows.append([rt["name"], f"{lvn[rt['fl']]} {rt['room']}", f"{rt['cfm']:.0f}", f"{rt['size']}" + (" filter" if rt["name"] != "R-1" else "") + f", {'high' if rt['high'] else 'low'}",
                         "2 stacks" if rt["name"] == "R-1B" else "box", rt["into"], ""])
        for tg in [t for t in D["tgs"] if mr.UNIT_OF[t["fl"]] == k]:
            to = "to the bedroom" if tg["fl"] == "B" else "to the hall"
            rows.append(["TG", f"{lvn[tg['fl']]} {tg['room']} {to}", f"{tg['cfm']:.0f}", f"{tg['size']} x 2", "",
                         "over the door (8'-0\" ceiling, non-bearing wall or shallow header)" if tg["kind"] == "over" else "beside the door, lined stud bay", ""])
        for j in [j for j in D["jumps"] if mr.UNIT_OF[j["fl"]] == k]:
            rows.append(["JD", f"{lvn[j['fl']]} {j['room']} to the hall", f"{j['cfm']:.0f}", "12x8 ceiling x 2", j["size"], f"lined jump duct in the attic, {j['len']:.0f} ft ({j['fpm']:.0f} fpm)", ""])
        bg.text(xx, y, f"UNIT {k} · F-{k} ({'downflow' if k == '1' else 'upflow'}) · {s['cfm']} CFM · trunk {mr.TRUNK_SIZE[k]} in. ({D['fpm']['trunk ' + k]:.0f} fpm)"
                + (f" · one zone; basement {s['bsmt']} CFM by BDs" if k == "1" else " in the attic · soffit duct 12 x 8"),
                fontsize=5.9, fontweight="bold", color=INK, va="center")
        y = table(bg, xx, y - .1, wid, rows, fs=4.5, rh=.122) - .17
    for t in ["Wall and soffit registers: top 6 in. below the ceiling, blades set to throw across the room. Floor and ceiling registers: between two joists (assumed),",
              "clear of doors, beds and fixtures. Ducts sized for a little more than the balanced CFM; set each to its CFM at start-up. BD = manual balancing",
              f"damper, locking quadrant. Room CFMs sum to each blower: unit 1 {sum(r['cfm'] for r in D['regs'] if r['unit'] == '1'):.0f}, unit 2 "
              f"{sum(r['cfm'] for r in D['regs'] if r['unit'] == '2'):.0f} CFM."]:
        bg.text(xx, y + .04, t, fontsize=4.6, color=GREY, va="center"); y -= .115
    y -= .08
    h2(bg, xx, y, "WHOLE-HOUSE VENTILATION (ASHRAE 62.2: 0.03 x floor area + 7.5 x (bedrooms + 1); IRC M1505.4)", 5.9); y -= .12
    rows = [["Unit", "Floor sf", "Bedrooms", "Required CFM", "Provided by (continuous low speed)"]]
    for k in SYS:
        f = mq.fans(k); a = mq.floor_area(k); bd = mq.SYSTEMS[k]["beds"]
        tags = ["EF-1A", "EF-1B", "EF-1C", "EF-1D"] if k == "1" else ["EF-2A", "EF-2B"]
        rows.append([k, f"{a:,.0f}", f"{bd}", f"{0.03 * a:.1f} + {7.5 * (bd + 1):.1f} = {f['need']:.1f}", " + ".join(f"{t} {r}" for t, r in zip(tags, f["rates"])) + f" = {f['total']} CFM"])
    bv = mq.basement_vent()
    rows.append(["1: bsmt", f"{bv['area']:,.0f}", "1", f"{0.03 * bv['area']:.1f} + 15.0 = {bv['need']:.1f}", f"EF-1C + EF-1D (living, no windows) = {bv['have']} CFM: meets 62.2 on its own"])
    y = table(bg, xx, y, [.5, .55, .55, 1.3, 3.88], rows, fs=4.6, rh=.13) - .2
    h2(bg, xx, y, "WHAT PASSES THE 1-HR FLOOR BETWEEN THE UNITS (IRC R302.3, R302.4)", 5.9); y -= .12
    rows = [["Item", "Where", "Protection"],
            ["F-1's and WH-1's four 3 in. PVC pipes (up)", "the closets' chase", "listed firestop system each (R302.4.1); gypsum-lined chase above"],
            ["Unit 2's gas (up), condensate, pan drain (down)", "the closets' chase", "listed firestop system each (R302.4.1)"],
            ["EF-1A, EF-1B fan housings", "first-floor bath ceilings", "listed with a ceiling radiation damper for the UL design"],
            ["their 4 in. ducts", "inside the floor framing, to wall caps", "inside the assembly; rated soffit where one crosses a joist"],
            ["Recessed downlights (electrical)", "first-floor ceilings", "rated fixtures or listed covers"],
            ["No duct and no line set crosses between the units", "-", "(unit 1 fed from below, unit 2 from above)"]]
    y = table(bg, xx, y, [2.3, 1.85, 2.63], rows, fs=4.5, rh=.12) - .2
    h2(bg, xx, y, "OUTDOOR UNITS AND LINE SETS (MB-201, MB-202)", 5.9); y -= .13
    B = bay(); Ls = mr.lineset_lengths(); lim = mr.LS_LIMIT
    for t in wrap(f"Two low side-discharge inverter condensers (R-32) under the deck on the north side, east of 390's units in the open pocket; the deck at the "
                  f"second floor leaves {B['clear_min']:.1f} to {B['clear_max']:.1f} ft over the ground there, so no dig. No unit taller or deeper than "
                  f"{mq.UNIT['H']:g} x {mq.UNIT['D']:g} in. fits. Line-set limits ASSUMED for the Fit: {lim['length']:.0f} ft long, {lim['lift']:.0f} ft of lift, "
                  f"charge added per ft over {lim['free']:.0f} ft: verify its manual before buying.", 168):
        bg.text(xx, y, t, fontsize=4.55, color=INK, va="center"); y -= .112
    y -= .04
    rows = [["Line set", "Liquid", "Suction (insulated)", "Route", "Length", "Lift", "Of the limits"]]
    for k in ("1", "2"):
        liq, suc = mq.LINESET[SYS[k]["tons"]]
        rows.append([f"LS-{k} to AC-{k}", liq, suc, f"CC-{k} up to the ceiling, the kitchen ceiling (cover), out the recess wall, down, the walls' foot",
                     f"about {Ls[k]['total']:.0f} ft", f"{Ls[k]['lift']:+.0f} ft", f"{Ls[k]['total'] / lim['length'] * 100:.0f} % / {max(0, Ls[k]['lift']) / lim['lift'] * 100:.0f} %"])
    y = table(bg, xx, y, [.8, .42, .8, 3.0, .6, .66, .5], rows, fs=4.4, rh=.12) - .1
    for t in wrap(f"Each set first rises to its ceiling ({Ls['1']['coil']:.1f} ft at CC-1, {Ls['2']['coil']:.1f} ft at CC-2), so each has a high point "
                  f"{Ls['1']['high']:.0f} and {Ls['2']['high']:.0f} ft over its low end: oil traps and the suction line's size per the maker. Not chosen: both sets "
                  "through the basement's joists and out the east wall (about 59 and 80 ft, LS-2 through the 1-hr floor, a sleeve under the outside stair "
                  "and the stoop, 1.2 to 1.5 ft from the east lot line).", 168):
        bg.text(xx, y, t, fontsize=4.5, color=GREY, va="center"); y -= .11
    if y < .95: print(f"   MB-003 left column runs off the sheet (y {y:.2f})")
    # right column: venting, then the closets
    x0 = 7.5; yy = 9.85; E = mr.els()
    h2(bg, x0, yy, "VENT TERMINALS (concentric kits on the south part's roof) AND HOOD CAPS", 5.9); yy -= .12
    rows = [["Terminal", "Pipes", "Where", "From the east wall", "EL", "Above", "Up from the eave", "Nearest opening", "Nearest kit"]]
    for v in sorted(D["kits"], key=lambda v: (v["unit"], v["who"])):
        rows.append([f"{v['who']} kit", f"{v['dia']} in. PVC", "roof, north slope", ftin(v["term"][0]), f"{v['el']:.1f}", f"{v['above']:.0f} ft (roof)", f"{v['eave']:.1f} ft",
                     f"{v['open']:.1f} ft", f"{v['near'] * 12:.0f} in."])
    for h in [h for h in D["hood"] if h["ducted"]]:
        rows.append([f"{h['tag']} hood", "6 in. metal", f"recess, north ({mq.LEVEL_NAME[h['fl']]})", ftin(h["cap"][0]), f"{h['el']:.1f}",
                     f"{h['above']:.0f} ft (grade)", "-", f"{h['open']:.1f} ft", "-"])
    yy = table(bg, x0, yy, [.72, .55, 1.12, .72, .38, .68, .62, .62, .42], rows, fs=4.4, rh=.115) - .16
    h2(bg, x0, yy, "VENT EQUIVALENT LENGTHS (each pipe; the longer of the two shown)", 5.9); yy -= .12
    rows = [["Appliance", "Pipe", "Run in plan", "Up", "90s", "Equivalent", "Assumed max.", "Used"]]
    for v in sorted(D["kits"], key=lambda v: (v["unit"], v["who"])):
        rows.append([v["who"], f"{v['dia']} in. PVC", f"{v['len']:.1f} ft", f"{v['rise']:.1f} ft", f"{v['n90']} x {mr.VENT_EL90:.0f} ft", f"{v['eq']:.0f} ft",
                     f"{v['max']} ft", f"{v['eq'] / v['max'] * 100:.0f} %"])
    yy = table(bg, x0, yy, [.75, .62, .65, .55, .8, .65, .7, .45], rows, fs=4.4, rh=.115) - .1
    caps = D["fans"] + D["dry"]; c3 = min(caps, key=lambda x: x["intake"]); K = D["kits"]
    near = [f"{h['tag']} {min(c[1] for c in h['checks']):.0f} ft" for h in D["hood"] if h["ducted"]]
    for t in wrap(f"Elbows {mr.VENT_EL90:.0f} ft per 90, the kit not counted; rise counted from each appliance's connection to the kit's top. ASSUMED maxima, "
                  f"typical of current models: 40k furnace on 3 in., {mr.VENT_MAX[('F', 3)]} ft; power direct-vent heater on 3 in., {mr.VENT_MAX[('WH', 3)]} ft. "
                  "The chosen models' manuals govern lengths, kits and spacing: verify before buying. WHY THE ROOF (owner): one chase in the stacked closets "
                  "takes all four straight up; no terminal on a wall near the lot lines, the deck, the stair or a window, and nothing in a joist bay. Kits on "
                  f"the north slope, {min(v['eave'] for v in K):.1f} to {max(v['eave'] for v in K):.1f} ft up from the eave, 2 ft above the roof (12 in. + 12 in. of "
                  f"snow), {min(v['near'] for v in K) * 12:.0f} in. or more apart, {min(v['open'] for v in K):.1f} ft or more from every window and the gable "
                  f"vent, {min(v['lot'] for v in K):.0f} ft or more from the lot lines. Exhaust caps 10 ft from every intake or 3 ft above it (M1504.3): the "
                  f"nearest is {c3['tag']}, {c3['intake']:.1f} ft; hoods: " + ", ".join(near) + ". ROOF BOOTS: COORDINATE WITH THE REROOF.", 150):
        bg.text(x0, yy, t, fontsize=4.5, color=INK, va="center"); yy -= .11
    yy -= .14
    closet_section(bg, x0, yy)
    closet_plans(bg, x0 + 2.0, yy)
    sx.save(fig, "MB-003", pdf)


def elev_box(bg, S, x0_, z0_, x1_, z1_, **kw):
    (a, b_), (c, d_) = S(x0_, z0_), S(x1_, z1_); bg.add_patch(Rectangle((min(a, c), min(b_, d_)), abs(c - a), abs(d_ - b_), **kw))


def closet_section(bg, x0, ytop):
    """Section through both mech. closets and the roof over them, looking west (3/16 in. = 1 ft): F-1 downflow on its coil over the plenum,
    F-2 upflow on its platform into the attic, the chase, the 1-hr floor's firestops and the four kits."""
    h2(bg, x0, ytop, "SECTION, LOOKING WEST", 5.9)
    bg.text(x0, ytop - .13, "3/16 in. = 1 ft · roof 6/12 assumed", fontsize=4.4, color=GREY, va="center")
    s = .1875; zb = -1.9; ztop = 22.0; Y1 = 23.3; bx = x0 + .12; by = ytop - .28 - (ztop - zb) * s
    S = lambda y, z: (bx + (Y1 - y) * s, by + (z - zb) * s)
    R = lambda y0_, z0_, y1_, z1_, **kw: elev_box(bg, S, y0_, z0_, y1_, z1_, **kw)
    lab = lambda y, z, t, col=INK, ha="center", rot=0, fs=3.6: bg.text(*S(y, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=HALO, rotation=rot, linespacing=1.05, zorder=9)
    F2 = 9.0; C1 = 8.0; C2 = F2 + mr.C2; c = mr.CLOSET; ch = mr.CHASE; YN = 13.9
    rf = lambda y: F2 + mr.roof2(y)
    ys = list(np.linspace(mr.GABLE["y0"], Y1, 40))
    bg.add_patch(MPoly([S(y, rf(y)) for y in ys] + [S(y, rf(y) + mr.ROOF_T) for y in ys[::-1]], closed=True, fc="#d9c7a7", ec="#8a6a3a", lw=.4, zorder=3))   # the south part's roof
    yn = [YN, mr.GABLE["y0"]]
    bg.add_patch(MPoly([S(y, rf(y - 1e-6)) for y in yn] + [S(y, rf(y - 1e-6) + .4) for y in yn[::-1]], closed=True, fc="#e6dcc6", ec="#8a6a3a", lw=.4, zorder=3))  # the north part's low roof
    R(YN, -1.0, Y1, 0, fc="#f4ead6", ec="#8a6a3a", lw=.4)                                                # the first floor's framing
    R(YN, C1, Y1, F2, fc="#f6dde3", ec=RATED, lw=.6, hatch="xxx")                                        # the 1-hr floor
    R(YN, C2, Y1, C2 + .6, fc="#f4ead6", ec="#8a6a3a", lw=.4)                                            # unit 2's ceiling joists
    for z0_, z1_ in ((0, C1), (F2, C2)):                                                                 # the closets' north and south walls
        R(c[1] - mr.T, z0_, c[1], z1_, fc=WALLG, ec="none"); R(c[3], z0_, c[3] + mr.T, z1_, fc=WALLG, ec="none")
        R(ch[1], z0_, ch[3], z1_, fc="#eef1f1", ec="#7d8a8a", lw=.4, hatch="////", zorder=2)             # the chase, at the back
    f = mr.FURN["1"]; Z1 = mr.FURN_Z["1"]; Z2 = mr.FURN_Z["2"]; wh = mr.WH["1"]
    R(mr.PLEN1[1], -1.0 - mr.PLEN1_D / 12, mr.PLEN1[3], -1.0, fc=SUPF, ec=SUP, lw=.6, zorder=4)           # the plenum on the basement ceiling
    R(mr.F1_OPENING[1], -1.0, mr.F1_OPENING[3], 0, fc=SUPF, ec=SUP, lw=.5, zorder=4)
    R(f[1], Z1["coil"][0], f[3], Z1["coil"][1], fc="#e9f3fb", ec=SUP, lw=.6, zorder=4); R(f[1], Z1["furn"][0], f[3], Z1["furn"][1], fc="#f3e9f7", ec=SUP, lw=.7, zorder=4)
    R(f[1], Z1["ret"][0], f[3], Z1["ret"][1], fc="#e3eef8", ec=RET, lw=.6, zorder=4)
    R(wh[1] - mr.WH_R, 0, wh[1] + mr.WH_R, 5.0, fc="#f3e9f7", ec=SUP, lw=.7, zorder=4); R(wh[1] - mr.PAN_R, 0, wh[1] + mr.PAN_R, .12, fc="none", ec="#3f7fbf", lw=.6, zorder=4.1)
    R(mr.R2_PLAT_Y, F2, f[3], F2 + Z2["plat"][1], fc="#e3eef8", ec=RET, lw=.6, zorder=4)                 # F-2's return platform
    R(f[1], F2 + Z2["furn"][0], f[3], F2 + Z2["furn"][1], fc="#f3e9f7", ec=SUP, lw=.7, zorder=4); R(f[1], F2 + Z2["coil"][0], f[3], F2 + Z2["coil"][1], fc="#e9f3fb", ec=SUP, lw=.6, zorder=4)
    R(mr.F2_OPENING[1], F2 + Z2["sup"][0], mr.F2_OPENING[3], C2 + .6 + mr.INS["trunk"], fc=SUPF, ec=SUP, lw=.5, zorder=4)
    zt = C2 + .6 + mr.INS["trunk"]; R(mr.PLEN2[1], zt, mr.PLEN2[3], zt + 8 / 12, fc=SUPF, ec=SUP, lw=.6, zorder=4.2)   # the attic plenum and the trunk (cut)
    R(wh[1] - mr.WH_R, F2, wh[1] + mr.WH_R, F2 + 5.0, fc="#f3e9f7", ec=SUP, lw=.7, zorder=4); R(wh[1] - mr.PAN_R, F2, wh[1] + mr.PAN_R, F2 + .12, fc="none", ec="#3f7fbf", lw=.6, zorder=4.1)
    def pipe(pts, lw=1.5):
        q = [S(*p_) for p_ in pts]; bg.plot([p_[0] for p_ in q], [p_[1] for p_ in q], color=PVC, lw=lw, solid_capstyle="butt", zorder=6)
    for who, v in mr.VENTS.items():
        f0 = 0 if v["unit"] == "1" else F2; top = mr.kit_el(who) - E_FF1()
        for kind, pth in v["pipes"].items():
            zr = v.get("zk", {}).get(kind, v["zrun"]); z0_ = v["z0"] - (v["zrun"] - zr)
            pipe([(pth[0][1], f0 + z0_), (pth[0][1], f0 + zr), (pth[-1][1], f0 + zr), (pth[-1][1], rf(pth[-1][1]))], lw=1.1)
            if v["unit"] == "1": bg.add_patch(Rectangle((S(pth[-1][1], C1 + .5)[0] - .028, S(0, C1 + .3)[1]), .056, .4 * s, fc=RATED, ec=RATED, zorder=7))   # firestop collar
        ky = v["kit"][1]; r_ = mr.KIT_OD[v["dia"]] / 24
        R(ky - r_, rf(ky) - .4, ky + r_, top, fc="#e6f3f1", ec=PVC, lw=.6, zorder=6.5)
    def dim(y, z0_, z1_, t, dx=.09):
        (a, b_), (c_, d_) = S(y, z0_), S(y, z1_); bg.plot([a, c_], [b_, d_], color="#333", lw=.4, zorder=8)
        for e_ in (b_, d_): bg.plot([a - .03, a + .03], [e_ - .03, e_ + .03], color="#333", lw=.6, zorder=8)
        bg.text(a + dx, (b_ + d_) / 2, t, fontsize=3.5, rotation=90, ha="center", va="center", color=INK, path_effects=HALO, zorder=9)
    for k_, f0 in (("1", 0), ("2", F2)):                                                                  # the line sets, at the closets' front (nearest)
        lc = mr.LS_CLOSET; q = [S(*p_) for p_ in ((lc[0][1], f0 + mr.LS_COIL_Z[k_]), (lc[0][1], f0 + mr.LS_Z), (lc[1][1] - .2, f0 + mr.LS_Z), (c[1], f0 + mr.LS_WALL_Z), (YN, f0 + mr.LS_WALL_Z))]
        bg.plot([p_[0] for p_ in q], [p_[1] for p_ in q], color=LS, lw=.9, ls=(0, (1, 1.2)), zorder=7.5)
        lab(14.2, f0 + 6.6, f"LS-{k_}", col=LS, fs=3.3, rot=90)
    kw = mr.VENTS["WH-2"]["kit"][1]; dim(kw - .6, rf(kw) + mr.ROOF_T, mr.kit_el("WH-2") - E_FF1(), "2'-0\"", dx=.08)
    lab(22.2, rf(22.2) + mr.ROOF_T + .45, "ridge", col="#6b5235"); lab(mr.GABLE["y0"] - .35, rf(mr.GABLE["y0"]) + 1.25, "eave", col="#6b5235", ha="left")
    lab(18.0, 21.6, "4 kits, 2 ft over the roof", col=PVC)
    lab(21.6, zt + .35, "trunk 14 x 8\n(attic)", col=SUP, fs=3.4); lab(21.9, C2 - 1.0, "ceiling", col=GREY, fs=3.4)
    lab(22.0, 8.5, "1-hr floor", col=RATED, fs=3.6); lab(15.3, 8.5, "firestops", col=RATED, fs=3.4)
    lab((f[1] + f[3]) / 2, (Z1["furn"][0] + Z1["furn"][1]) / 2, "F-1", col=SUP); lab((f[1] + f[3]) / 2, .95, "CC-1", col=SUP, fs=3.3)
    lab((f[1] + f[3]) / 2, 6.3, "return\nbox", col=RET, fs=3.2); lab(wh[1], 2.6, "WH-1", col=SUP); lab(wh[1], F2 + 2.6, "WH-2", col=SUP)
    lab((f[1] + f[3]) / 2, F2 + (Z2["furn"][0] + Z2["furn"][1]) / 2, "F-2", col=SUP); lab((f[1] + f[3]) / 2, F2 + (Z2["coil"][0] + Z2["coil"][1]) / 2, "CC-2", col=SUP, fs=3.3)
    lab((ch[3] + f[3]) / 2 + .05, F2 + .65, "R-2\nplatform", col=RET, fs=3.0)
    lab(18.0, -1.35, "plenum; the trunk\nruns east", col=SUP, fs=3.4, ha="left"); lab(21.9, 4.0, "bed-\nroom 2", col=GREY, fs=3.3); lab(21.9, F2 + 4.0, "bed-\nroom 2", col=GREY, fs=3.3)
    lab(14.2, 4.0, "kitchen", col=GREY, fs=3.3, rot=90); lab(14.2, F2 + 4.0, "kitchen", col=GREY, fs=3.3, rot=90)
    lab((ch[1] + ch[3]) / 2, 2.2, "chase", col="#55606a", fs=3.3, rot=90); lab((ch[1] + ch[3]) / 2, F2 + 6.6, "chase", col="#55606a", fs=3.3, rot=90)
    lab(Y1 - .4, -1.55, "S", col=GREY); lab(YN + .3, -1.55, "N", col=GREY)


def E_FF1():
    return mr.els()["ff1"]


def closet_plans(bg, x0, ytop):
    """The two closets enlarged (3/8 in. = 1 ft), with the assumed joists, the clearances, the pipes and what passes each floor."""
    from shapely import affinity
    s = .375; xa, xb, ya, yb = 18.95, 23.55, 13.95, 20.35; w = (xb - xa) * s; hgt = (yb - ya) * s
    h2(bg, x0, ytop, "THE MECH. CLOSETS ENLARGED (3/8 in. = 1 ft; north is down)", 5.9)
    win = box(xa, ya, xb, yb)
    for i, fl in enumerate(("1", "2")):
        px = x0 + i * (w + .15); py = ytop - .3 - hgt; k = fl
        tr = lambda g_: affinity.affine_transform(g_, [s, 0, 0, s, px - xa * s, py - ya * s])
        Pt = lambda x, y: (px + (x - xa) * s, py + (y - ya) * s)
        def pa(g_, **kw):
            g_ = g_.intersection(win)
            if not g_.is_empty: patch(bg, tr(g_), **kw)
        lab = lambda x, y, t, col=INK, fs=3.5, rot=0, ha="center": bg.text(*Pt(x, y), t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot, path_effects=HALO, linespacing=1.05, zorder=9)
        bg.add_patch(Rectangle((px, py), w, hgt, fc="#fbfbf9", ec="#c8ccd2", lw=.4, zorder=1))
        bg.text(px, py + hgt + .07, f"CLOSET {k}: {'FIRST' if k == '1' else 'SECOND'} FLOOR", fontsize=4.6, fontweight="bold", color=INK, va="center")
        L = mq.layout(fl); walls = mr.wall_shape(fl)
        gaps = [box(w0 - .2, a0, w0 + .2, a1) if ax_ == "v" else box(a0, w0 - .2, a1, w0 + .2) for ax_, w0, a0, a1 in L["bifolds"] + L["pair"]]
        gaps += [box(w0 - .2, a0, w0 + .2, a1) if ax_ == "v" else box(a0, w0 - .2, a1, w0 + .2) for ax_, w0, a0, a1, *_ in L["doors"]]
        pa(walls.difference(unary_union(gaps)), fc=WALLG, ec="none", zorder=2)
        for jx in mr.joist_xs():                                                  # the assumed joists
            if xa < jx < xb: bg.plot([Pt(jx, ya)[0]] * 2, [py, py + hgt], color="#b08d57", lw=.5, ls=(0, (4, 2)), zorder=2.5)
        for sv in mr.SERVICE: pa(sv, fc="none", ec=SUP, lw=.5, ls=(0, (2, 1.5)), zorder=3)
        pa(box(*mr.CHASE), fc="#eef1f1", ec="#7d8a8a", lw=.5, hatch="////", zorder=3)
        pa(box(*mr.FURN[k]), fc="#f3e9f7", ec=SUP, lw=.8, zorder=4)
        pa(Point(mr.WH[k]).buffer(mr.PAN_R), fc="none", ec="#3f7fbf", lw=.5, ls=(0, (2, 1)), zorder=4); pa(Point(mr.WH[k]).buffer(mr.WH_R), fc="#f3e9f7", ec=SUP, lw=.8, zorder=4.1)
        op = box(*(mr.F1_OPENING if k == "1" else mr.F2_OPENING)); pa(op, fc="none", ec=SUP, lw=.5, ls=(0, (2, 1.2)), zorder=4.5)
        if k == "1":
            pa(box(*mr.KSTACK), fc=SUP, ec=SUP, lw=.3, zorder=5)
            for a_, b_ in mr.R1B_BAYS: pa(box(a_, mr.R1B_WALL[0], b_, mr.R1B_WALL[1]), fc=RET, ec=RET, lw=.3, zorder=5)
        else:
            pa(box(mr.FURN["2"][0] - .25, mr.R2_PLAT_Y, mr.FURN["2"][0], mr.FURN["2"][3]), fc="#e3eef8", ec=RET, lw=.5, zorder=3.5)    # the platform's front, to the doors
        for v in D["vent"]:
            wv = mr.OD[v["dia"]] / 12
            if v["fl"] == fl: pa(mr.band(v["path"], wv), fc="white" if v["kind"] == "intake" else "#cfe9e4", ec=PVC, lw=.5, zorder=6)
            if v["fl"] == fl or v["unit"] == "1": pa(Point(v["riser"]).buffer(wv / 2), fc=PVC if v["kind"] == "exhaust" else "white", ec=PVC, lw=.7, zorder=6.2)
        pa(box(*mr.LINES2), fc="#3f7fbf", ec="#3f7fbf", lw=.3, zorder=6)
        if k == "2":
            for kt in D["kits"]: pa(Point(kt["term"]).buffer(mr.KIT_OD[kt["dia"]] / 24), fc="none", ec=PVC, lw=.6, ls=(0, (2, 1)), zorder=6.4)
        a0, a1 = mr.MDOOR; n = 6; dw = mr.CLOSET[0] - mr.T / 2
        zz = [Pt(dw - (.3 if j % 2 else 0), a0 + (a1 - a0) * j / n) for j in range(n + 1)]; bg.plot([q[0] for q in zz], [q[1] for q in zz], color="#8d949c", lw=.6, zorder=5)
        rt = next(r for r in D["rets"] if r["fl"] == fl); p0 = Pt(rt["p"][0] - .16, rt["at"] - rt["w"] / 2)
        bg.add_patch(Rectangle(p0, .16 * s, rt["w"] * s, fc="white", ec=RET, lw=.8, zorder=5.5))
        f = mr.FURN[k]; c = mr.CLOSET
        lab((op.bounds[0] + op.bounds[2]) / 2, (f[1] + f[3]) / 2, f"F-{k}" + ("\non CC-1" if k == "1" else "\n+ CC-2"), col=SUP, fs=3.3)
        lc = [Pt(*q_) for q_ in mr.LS_CLOSET]; bg.plot([q_[0] for q_ in lc], [q_[1] for q_ in lc], color=LS, lw=.9, ls=(0, (1, 1.2)), zorder=6.6)
        bg.add_patch(Circle(lc[0], .03, fc="white", ec=LS, lw=.7, zorder=6.7)); lab(21.55, 15.2, f"LS-{k}", col=LS, fs=3.1)
        lab(mr.WH[k][0], mr.WH[k][1] - .25, f"WH-{k}", col=SUP, fs=3.6)
        lab(19.45, mr.SERVICE[0].centroid.y, "working\nspace\n30 x 30", col=SUP, fs=3.1); lab(19.45, mr.SERVICE[1].centroid.y, "working\nspace\n30 x 30", col=SUP, fs=3.1)
        lab(c[2] + .2, 15.6, "bath 2", col=GREY, fs=3.1, rot=90); lab(21.6, 14.17, "kitchen", col=GREY, fs=3.1); lab(21.75, 20.24, "bedroom 2", col=GREY, fs=3.1)
        lab(19.5, 14.17, "hall", col=GREY, fs=3.1)
        if k == "1": lab(20.42, 14.17, "S-102 stack", col=SUP, fs=3.0)
        lab(rt["p"][0] - .55, rt["at"] + rt["w"] / 2 - .12, rt["name"], col=RET, fs=3.4)
    yb_ = ytop - .3 - hgt - .2; xt = x0
    txt = ["Dashed tan lines: the joists as ASSUMED. Each riser, the supply opening (dashed square) and S-102's stack (4 x 8) sit",
           "in a bay; if the joists are elsewhere, shift them or head off (structural). Hatched: the vent chase. Blue: unit 2's gas,",
           "condensate, pan drain. Red dots: the line set, up the front corner and under the ceiling to the kitchen (MB-202).",
           "CLOSET 1: F-1 blows down through the floor into the basement plenum; its return box on top takes R-1 (over the",
           "doors) and R-1B's two stacks (blue-grey, in the south wall). The pairs enter the chase at its open east end.",
           "CLOSET 2: the chase is closed and gypsum-lined; unit 1's four pipes pass inside it. F-2 sits on a platform that",
           "reaches the doors (R-2 in its face); its supply rises between two ceiling joists. Dashed rings: the kits on the roof.",
           "Each furnace 3 in. clear all round. Doors 4'-5\" wide: either appliance comes out without moving the other. Heater",
           "pan 24 in. (dashed blue)."]
    for i_, t in enumerate(txt): bg.text(xt, yb_ - i_ * .108, t, fontsize=4.3, color=GREY if i_ < 3 else INK, va="center")


def throw(r):
    """Throw: from the register across its room (and what is open to it) to the first wall (ft)."""
    if r["kind"] in ("floor", "ceil"): return 0.0
    p, n = r["p"], r.get("aim") or r["n"]; R = mr.reg_shape(r["fl"], r["room"])
    seg = LineString([p, (p[0] + n[0] * 40, p[1] + n[1] * 40)]).intersection(R.buffer(.3))
    if seg.is_empty: return 0.0
    return max(g_.length for g_ in seg.geoms) if hasattr(seg, "geoms") else seg.length


# ---------------------------------------------------------------------------------------------- the bay under the deck (MB-201)
_BAY = {}


def bay():
    """The bay under the deck on 441's north side, in the drawn frame (x west, y south; 441's north wall at y 0, its recess wall at y 5.09),
    from 390's studies (b390_m.deck_geom, pocket) through the QC M3 fit."""
    if _BAY: return _BAY
    import b390_m as m3
    import b390_site as st
    G = m3.deck_geom(); PK = m3.pocket(); U = mq.UNIT; E = mr.els()
    under = E["deck_under"]; zdk = E["deck"]
    y390 = lambda x: mr.from_bay(mr.to_bay(x, 0.0)[0], -1.0)[1]                 # 390's wall: 1 ft behind its roof edge (v = 0)
    yroof = lambda x: mr.from_bay(mr.to_bay(x, 0.0)[0], 0.0)[1]
    east = mr.from_bay(0.0, 5.0)[0]; west = mr.from_bay(24.7, 5.0)[0]            # the deck's ends (u 0, u 24.7)
    gnd = mr.ground
    y0u, y1u = mr.COND_Y; front = y0u - U["front"]
    need = 3 / 12 + U["H"] / 12 + U["above"]
    units = {}
    for k, (x0, x1) in mr.COND_X.items():
        xc = (x0 + x1) / 2; gw = gnd(xc, (y0u + y1u) / 2); gf = gnd(xc, front)
        units[k] = dict(x0=x0, x1=x1, y0=y0u, y1=y1u, ground=gw, ground_front=gf, clear=under - gw, spare=under - gw - need,
                        dig390=max(0.0, gw + need - G["under"]), dig390_front=max(0.0, gf + need - G["under"]))
    pan = G["pan"]; (sx0, sy0), (sx1, sy1) = mr.from_bay(pan["u0"], pan["v0"]), mr.from_bay(pan["u1"], pan["v1"])
    slat = (min(sx0, sx1), min(sy0, sy1), max(sx0, sx1), max(sy0, sy1))
    u390 = []
    for u in PK["units"]:
        c = [mr.from_bay(a, b_) for a, b_ in ((u["u0"], u["v0"]), (u["u1"], u["v0"]), (u["u1"], u["v1"]), (u["u0"], u["v1"]))]
        u390.append(dict(tag=u["tag"], poly=c, x0=min(p[0] for p in c), x1=max(p[0] for p in c), y0=min(p[1] for p in c), y1=max(p[1] for p in c), pad=u["pad"]))
    gl = [(x, gnd(x, -.6)) for x in np.arange(-1.0, 31.5, .5)]
    ys = np.linspace(y390(east + .3), 0.0, 40)
    wopen = float(np.trapezoid([max(0.0, under - gnd(east + .3, yv)) for yv in ys], ys) * -1) if ys[0] > ys[-1] else \
        float(np.trapezoid([max(0.0, under - gnd(east + .3, yv)) for yv in ys], ys))
    ce = [under - gnd(x, -1.6) for x in (mr.COND_X["1"][0], mr.COND_X["2"][1])]
    _BAY.update(G=G, PK=PK, y390=y390, yroof=yroof, gnd=gnd, under=under, zdk=zdk, units=units, ground=gl, slat=slat, west=west, east=east, st=st,
                front=front, need=need, u390=u390, wopen=abs(wopen), clear_min=min(u["clear"] for u in units.values()), clear_max=max(u["clear"] for u in units.values()),
                disc=mr.DISC, deck390=G["zdk"], under390=G["under"])
    return _BAY


def mb201(pdf):
    B = bay(); U = mq.UNIT; E = mr.els(); u1, u2 = B["units"]["1"], B["units"]["2"]; front = B["front"]
    notes = [("This sheet", ["Where 441's two condensers go under", "the deck on 441's north side, between", "441 and 390: plan, schedule, checks", "and a section."]),
             ("Measure from", ["441's north wall (outside face) and its", "north-east corner. The deck, 390's wall,", "the lot line and the ground come from",
                               "county data and LiDAR through the QC M3", "fit: a foot or so. Survey first."]),
             ("Owner to settle", ["The deck's height (at this second floor,", f"EL {E['deck']:.1f}, or 390's EL {B['deck390']:.1f}) and its", "slat panel. The units' control side.",
                                  "390's pocket and RH-1's cap (MB-102)."])]
    fig, bg = sheet("MB-201", "Condensers under the deck", "North yard · under the deck, between 441 and 390", notes,
                    scale="Plan 1/4 in. = 1 ft; section 3/16 in. = 1 ft · on 11 x 17 · north down")
    head(bg, "441's two condensers under the deck on its north side, east of 390's units in the open pocket",
         "Low side-discharge inverter units: the deck is over them (SK-204). Plan in 441's frame: true north is DOWN the sheet; 441 is at the top, 390 at the bottom.")
    # ---- 1 plan, 1/4 in. = 1 ft
    fpi = 4.0; X0, X1, Y0, Y1 = -2.0, 34.0, -13.4, 6.4
    bg.text(.7, 9.82, "1  PLAN OF THE BAY (1/4 in. = 1 ft)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    ax = sx.axes(fig, .7, 9.72 - (Y1 - Y0) / fpi, (X0, X1), (Y0, Y1), fpi)
    xs = np.arange(X0, X1 + .01, .25)
    ax.add_patch(MPoly([(x, B["y390"](x)) for x in xs] + [(X1, Y0), (X0, Y0)], closed=True, fc="#e7e2d3", ec="#6b6555", lw=.7, zorder=2))
    poly(ax, [(x, B["yroof"](x)) for x in xs], color="#6b6555", lw=.4, ls=(0, (3, 2)), zorder=2.1)
    ax.add_patch(MPoly([(0.0, Y1), (0.0, 0.0), (19.64, 0.0), (19.64, 5.09), (30.94, 5.09), (30.94, Y1)], closed=True, fc="#eef0f2", ec="#6b7480", lw=.7, zorder=2))
    w_, e_ = B["west"], B["east"]
    deck = Polygon([(e_, 0.0), (19.64, 0.0), (19.64, 5.09), (w_, 5.09), (w_, B["y390"](w_)), (e_, B["y390"](e_))])
    patch(ax, deck, fc="#efe3c9", ec="#8a6a3a", lw=.7, zorder=2.5, alpha=.55)
    lot = mr.lot_line().intersection(box(X0, Y0, X1, Y1))
    for g_ in (lot.geoms if hasattr(lot, "geoms") else [lot]):
        if g_.length > .5: poly(ax, list(g_.coords), color=RATED, lw=.8, ls=(0, (6, 2, 1, 2)), zorder=7.6)
    sl = B["slat"]; ax.add_patch(Rectangle(sl[:2], sl[2] - sl[0], sl[3] - sl[1], fc="none", ec="#5b4426", lw=.8, ls=(0, (3, 1.5)), zorder=3.4))
    ax.add_patch(Rectangle((3.875, -.17), 2.09, .34, fc="#cfe0ee", ec="#4a5866", lw=.5, zorder=4.1))           # the first floor's north window (at grade)
    ax.add_patch(Rectangle((9.3, -.17), 2.4, .34, fc="#9c8063", ec="#4a3a2a", lw=.5, zorder=4.1))               # the second floor's door (onto the deck)
    for u in B["u390"]: ax.add_patch(MPoly(u["poly"], closed=True, fc="none", ec=SUP, lw=.7, ls=(0, (2, 1.5)), zorder=4.2))
    for k, u in B["units"].items():
        ax.add_patch(Rectangle((u["x0"] - 2 / 12, u["y0"] - 2 / 12), (u["x1"] - u["x0"]) + 4 / 12, (u["y1"] - u["y0"]) + 4 / 12, fc="#d3d7dc", ec="#6b7480", lw=.4, zorder=5))
        ax.add_patch(Rectangle((u["x0"], u["y0"]), u["x1"] - u["x0"], u["y1"] - u["y0"], fc="white", ec=SUP, lw=1.0, zorder=6))
        ax.add_patch(Rectangle((u["x0"], front), u["x1"] - u["x0"], u["y0"] - 2 / 12 - front, fc="none", ec=SUP, lw=.4, ls=(0, (2, 2)), zorder=5.5, alpha=.6))
        ym = (u["y0"] + u["y1"]) / 2; ax.add_patch(Rectangle((u["x1"] + 2 / 12, ym - 1.25), 2.5, 2.5, fc="none", ec=GREY, lw=.5, ls=(0, (1, 1.5)), zorder=5.5))
        for t_ in np.linspace(.25, .75, 3): ax.annotate("", xy=(u["x0"] + (u["x1"] - u["x0"]) * t_, u["y0"] - 1.6), xytext=(u["x0"] + (u["x1"] - u["x0"]) * t_, u["y0"] - .3),
                                                       arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.16", color=EXH, lw=.7), zorder=6.5)
        ax.text((u["x0"] + u["x1"]) / 2, ym, f"AC-{k}", fontsize=4.4, color=SUP, ha="center", va="center", fontweight="bold", zorder=7)
    ds = B["disc"]; ax.add_patch(Rectangle((ds["x"][0], 5.09 - .3), ds["x"][1] - ds["x"][0], .3, fc="#3a3f45", ec="none", zorder=6.6))
    ws = ds["ws"]; ax.add_patch(Rectangle(ws[:2], ws[2] - ws[0], ws[3] - ws[1], fill=False, ec=PANEL, lw=.6, ls=(0, (2, 1.5)), zorder=6.6))
    v1 = (u1["x1"] + .15, (u1["y0"] + u1["y1"]) / 2); v2 = (u2["x1"] + .15, (u2["y0"] + u2["y1"]) / 2)
    lx = mr.LS_ROOM[-1]                                                     # both sets leave the recess wall here (LS-1 under the deck, LS-2 above it)
    l1 = [lx, (lx[0], lx[1] - .35), (19.99, lx[1] - .35), (19.99, -.4), (u1["x1"] + .15, -.4), v1]
    poly(ax, l1, color=LS, lw=1.3, ls=(0, (1, 1.2)), zorder=6.8)
    poly(ax, [lx, (lx[0], lx[1] - .7), (20.34, lx[1] - .7), (20.34, -.75), (v2[0], -.75), v2], color=LS, lw=1.3, ls=(0, (1, 1.2)), zorder=6.8)
    ax.add_patch(Circle(lx, .2, fc="white", ec=LS, lw=.9, zorder=6.9))
    dv1 = next(x for x in D["dry"] if x["tag"] == "DV-1")
    ax.add_patch(Circle(dv1["cap"], .17, fc=EXH, ec=EXH, zorder=6.9))
    ax.annotate("", xy=(dv1["cap"][0] + 2.2, dv1["cap"][1]), xytext=(dv1["cap"][0] + .3, dv1["cap"][1]), arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.16", color=EXH, lw=.7), zorder=6.9)
    def T(x, y, t, fs=4.2, col=INK, rot=0, bold=False, ha="center"):
        ax.text(x, y, t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot, fontweight="bold" if bold else "normal", zorder=8, path_effects=HALO, linespacing=1.1)
    T(2.0, 3.2, "441 BAIRD ST: north wall (the first floor half below this grade; the second floor's door onto the deck)", fs=4.6, bold=True, ha="left")
    T(14.0, B["y390"](14.0) - .9, "390 FOREST AVE: south wall (county outline, 1 ft eave)", fs=4.6, bold=True)
    T(27.0, 5.75, "recess (set back 5'-1\")", fs=3.8, col=GREY)
    T(28.85, -5.4, "390's AC-A to AC-C\n(M-201), open pocket", fs=3.6, col=SUP)
    T(4.0, -7.0, "slat panel\n(SK-204):\nhot air out", fs=3.7, col="#5b4426")
    T(w_ - .8, -8.6, "deck's\nwest end", fs=3.9); T(e_ + 1.7, -9.9, "deck's\neast end", fs=3.9)
    T((ws[0] + ws[2]) / 2, 3.6, "D-1, D-2", fs=3.8, col="#3a3f45", bold=True)
    T(10.5, .55, "2nd-floor door (on the deck)", fs=3.5, col="#4a3a2a"); T(4.9, .55, "1st-floor window", fs=3.5, col="#4a5866")
    T(-1.45, -6.0, "lot line (county)", fs=3.6, col=RATED, rot=90)
    T(lx[0] + .45, lx[1] - 1.5, "LS-1, LS-2: out of the recess wall,\ndown it, along the walls' foot", fs=3.7, col=LS, bold=True, ha="left")
    T(dv1["cap"][0] + 2.4, dv1["cap"][1] + .5, "DV-1 (dryer), 1.7 ft\nover the line sets", fs=3.6, col=EXH)
    def dimh(x0_, x1_, y_, txt, fs=3.8, at=.5):
        ax.plot([x0_, x1_], [y_, y_], color="#333", lw=.4, zorder=8)
        for a in (x0_, x1_): ax.plot([a - .15, a + .15], [y_ - .15, y_ + .15], color="#333", lw=.6, zorder=8)
        ax.text(x0_ + (x1_ - x0_) * at, y_ - .32, txt, fontsize=fs, ha="center", va="center", color=INK, zorder=8.1, path_effects=HALO)
    pts = [0.0, u1["x0"], u1["x1"], u2["x0"], u2["x1"]]
    for a, c in zip(pts[:-1], pts[1:]): dimh(a, c, -11.0 if False else front - .9, ftin(c - a))
    T(8.0, front - 1.75, "along 441's north wall, from its north-east corner (left)", fs=3.6, col=GREY)
    def dimv(x_, y0_, y1_, txt, dx=-.35):
        ax.plot([x_, x_], [y0_, y1_], color="#333", lw=.4, zorder=8)
        for b_ in (y0_, y1_): ax.plot([x_ - .15, x_ + .15], [b_ - .15, b_ + .15], color="#333", lw=.6, zorder=8)
        ax.text(x_ + dx, (y0_ + y1_) / 2, txt, fontsize=3.8, ha="center", va="center", rotation=90, color=INK, zorder=8.1, path_effects=HALO)
    dimv(10.75, 0.0, front, ftin(-front) + " (unit + 70 in.)")
    north_arrow(ax, 23.6, -7.6)
    # plan key, right of the plan
    kx = 10.15; ky = 9.6
    h2(bg, kx, ky, "IN THE PLAN", 6.2); ky -= .19
    for col, ls_, t in ((SUP, "-", "AC-1, AC-2 on 41 x 18 x 3 in. pads"), (SUP, (0, (2, 2)), "70 in. clear in front (fan air, north)"),
                        (GREY, (0, (1, 1.5)), "30 x 30 in. service, control side (M1305.1)"), (LS, (0, (1, 1.2)), "Line sets, in a cover at the wall's foot"),
                        (PANEL, (0, (2, 1.5)), "Shutoffs' 30 x 36 in. working space"), ("#5b4426", (0, (3, 1.5)), "Slat panel in the deck: hot air out"),
                        (SUP, (0, (2, 1.5)), "390's units (M-201), dashed"), (RATED, (0, (6, 2, 1, 2)), "Lot line (county GIS): survey")):
        bg.plot([kx, kx + .3], [ky, ky], color=col, lw=1.1, ls=ls_); bg.text(kx + .4, ky, t, fontsize=4.7, color=INK, va="center"); ky -= .158
    ky -= .08
    h2(bg, kx, ky, "WHY HERE", 6.2); ky -= .17
    for t in ["The north side is the only yard: 441's west and", "east walls are 1.5 to 7 ft from the lot lines and", "the south faces Baird St. Under the deck at the",
              "second floor the ground is lowest by 441's wall", "(the units need no dig). Both line sets come", "down the recess wall and along the walls' foot:",
              "AC-2 first, AC-1 next to it. Both clear of", "390's pocket units by 12 ft."]:
        bg.text(kx, ky, t, fontsize=4.8, color=INK, va="center"); ky -= .125
    # ---- 2 schedule
    y = 4.55
    h2(bg, .7, y, "2  THE UNITS AND WHERE EACH GOES", 6.4); y -= .14
    rows = [["Tag", "Serves", "Unit (its maker allows a deck over it)", "Size", "From 441's NE corner", "Pad", "Ground", "Clear to the deck", "Spare over 20 in.",
             "Line set", "Electrical (electrical set)"]]
    for k in ("1", "2"):
        u = B["units"][k]; s = SYS[k]; mca, br = U["mca"][s["tons"]]
        rows.append([f"AC-{k}", f"F-{k}, {UNITNAME[k]}", f"{U['name'].split(' (')[0]} {U['models'][s['tons']]}, R-32, {U['W']:g} x {U['H']:g} x {U['D']:g} in.",
                     f"{s['tons']:g} ton", f"{ftin(u['x0'])} to {ftin(u['x1'])}", "41 x 18 x 3 in.", f"EL {u['ground']:.1f}", f"{u['clear']:.1f} ft",
                     f"{u['spare'] * 12:.0f} in.", f"LS-{k}, MB-202", f"MCA {mca} A, {br} A breaker, D-{k}"])
    y = table(bg, .7, y, [.4, 1.45, 2.6, .45, 1.1, .75, .6, .8, .8, .75, 1.35], rows, fs=4.5, rh=.13) - .13
    h2(bg, .7, y, "3  CHECKS", 6.4); y -= .15
    cfm = sum(1342 * SYS[k]["tons"] for k in ("1", "2"))
    free = (sl[2] - sl[0]) * (sl[3] - sl[1]) * B["G"]["open_"]
    dd = [math.dist(((ws[0] + ws[2]) / 2, ws[3]), ((u["x0"] + u["x1"]) / 2, u["y0"])) for u in (u1, u2)]
    a_ = min(u["y1"] for u in B["u390"]) if False else max(u["y1"] for u in B["u390"])
    chk = [f"Height: the deck at the second floor (owner), EL {E['deck']:.1f}, framing at EL {B['under']:.1f}; the ground by 441's wall is EL {u1['ground']:.1f} (AC-1) "
           f"and {u2['ground']:.1f} (AC-2): {u1['clear']:.1f} / {u2['clear']:.1f} ft clear. Each unit needs a 3 in. pad + {U['H']:g} in. + {U['above'] * 12:.0f} in. above it (its "
           f"maker's minimum under a deck) = {B['need']:.1f} ft: no dig. If the deck is built at 390's EL {B['deck390']:.1f} instead (SK-204), dig {u1['dig390']:.1f} / "
           f"{u2['dig390']:.1f} ft at the units and {u1['dig390_front']:.1f} / {u2['dig390_front']:.1f} ft at the far side of the clear zone, with a retaining wall (engineer).",
           f"Water: the ground falls toward 441 (EL {B['gnd'](8.0, -8.0):.1f} near 390 to {u1['ground']:.1f} at the wall) and 441's first floor (EL {E['ff1']:.1f}) is below it: "
           "pads on 4 in. of compacted gravel, 2 in. above grade; a swale or a drain along the wall's foot to daylight east of the corner; check the wall's waterproofing.",
           f"Air: both units at the most fan air found (1,342 CFM per ton, SK-203) = {cfm:,.0f} CFM; out the slat panel ({free:.0f} sf free) {cfm / free:.0f} ft/min, and the "
           f"open ends. The panel's hot air (up to about 120 F on a hot day) rises in front of the second-floor door: owner to accept, or move the panel north.",
           f"Service and shutoffs: 30 x 30 in. on each control side (IRC M1305.1; west assumed, verify, mirror if east). D-1, D-2 on 441's recess wall in the open pocket, in "
           f"sight of both units (NEC 440.14: about {dd[0]:.0f} and {dd[1]:.0f} ft; keep the deck's west end open, no lattice), 30 x 36 in. of working space open to the sky "
           f"(110.26), {ws[1] - a_:.1f} ft clear of 390's AC-A. NEC 210.63 asks a receptacle within 25 ft: the owner's 'no outdoor outlets' needs Code Enforcement's OK, as at 390.",
           f"390's units: AC-A to AC-C stay in the pocket west of the deck (M-201), {min(u['x0'] for u in B['u390']) - u2['x1']:.0f} ft from AC-2; their top discharge does "
           "not reach 441's units. RH-1's cap is about 4 ft south of AC-A (MB-102): owner. 441's basement door and its steps are on the south side: no conflict.",
           f"The second-floor door opens onto the deck over the units (nothing of theirs above the deck). The outside stair is on the east wall south of this bay: nothing of this "
           f"work is near it. The line sets come down the recess wall and run in a cover at the walls' foot, behind AC-2 to AC-1 (MB-202). DV-1, the first-floor laundry's "
           f"dryer, blows west from the recess wall, {dv1['above']:.1f} ft over the ground (1.7 ft over the line sets' cover) and {dv1['cond']:.1f} ft from AC-2, away from both "
           "units' air (their fans blow north): clean its cap yearly; owner to accept a dryer cap under the deck.",
           f"Lot line: the east lot line is about 1.2 to 1.5 ft east of 441's east wall here (county): the units are {u1['x0'] + 1.3:.0f} ft or more inside it, the line sets "
           f"{u1['x1'] + 1.3:.0f} ft or more: nothing of this work is near it. No dig, so no 1:1 footing limit; deck footings clear of the pads, clear zones and service spaces."]
    for t in chk: y = para(bg, .78, y, "• " + t, 140, fs=4.55, lh=.107) - .025
    # ---- 4 section across the bay at AC-1, looking east (north on the left)
    bg.text(8.95, 3.0, "4  SECTION AT AC-1, LOOKING EAST (3/16 in. = 1 ft)", fontsize=6.2, fontweight="bold", color=INK, va="center")
    xc = (u1["x0"] + u1["x1"]) / 2; Y3 = B["y390"](xc)
    ox, oy = 9.1, .62; zb = min(u1["ground"], E["ff1"]) - 1.0; zt = E["deck"] + 1.4; sc = .1875
    S = lambda yv, z: (ox + (yv - (Y3 - 1.2)) * sc, oy + (z - zb) * sc)
    def R(y0_, z0_, y1_, z1_, **kw):
        (a, b_), (c, d_) = S(y0_, z0_), S(y1_, z1_); bg.add_patch(Rectangle((min(a, c), min(b_, d_)), abs(c - a), abs(d_ - b_), **kw))
    R(0.0, zb, 1.0, zt, fc="#eef0f2", ec="#6b7480", lw=.6)
    R(Y3 - 1.0, zb, Y3, zt, fc="#e7e2d3", ec="#6b6555", lw=.6)
    R(Y3, B["under"], 0.0, B["zdk"], fc="#d9c7a7", ec="#8a6a3a", lw=.5)
    R(sl[1], B["under"], sl[3], B["zdk"], fc="#b99a68", ec="#5b4426", lw=.6)
    gy = lambda yv: B["gnd"](xc, yv)
    nat = [(yv, gy(yv)) for yv in np.arange(Y3, 0.01, .5)]
    bg.add_patch(MPoly([S(Y3, zb)] + [S(yv, z) for yv, z in nat] + [S(0.0, zb)], closed=True, fc="#e4dccb", ec="#7a5c36", lw=.5))
    for z_, t_ in ((E["ff1"], "441 first floor"), (E["ff2"], "441 second floor = deck")):
        bg.plot([S(0.0, z_)[0], S(1.0, z_)[0]], [S(0, z_)[1]] * 2, color=INK, lw=.6)
    pz = u1["ground"]
    R(u1["y0"] - 2 / 12, pz, u1["y1"] + 2 / 12, pz + .25, fc="#d3d7dc", ec="#6b7480", lw=.4)
    R(u1["y0"], pz + .25, u1["y1"], pz + .25 + U["H"] / 12, fc="white", ec=SUP, lw=.9)
    bg.annotate("", xy=S(u1["y0"] - 3.4, pz + 1.3), xytext=S(u1["y0"] - .9, pz + 1.3), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.14", color=EXH, lw=.8))
    bg.annotate("", xy=S((sl[1] + sl[3]) / 2, B["zdk"] + 1.2), xytext=S((sl[1] + sl[3]) / 2, pz + 2.6), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.14", color=EXH, lw=.8))
    def st_(yv, z, t, fs=3.9, col=INK, ha="center"): bg.text(*S(yv, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=HALO, linespacing=1.1)
    st_(.5, zt - .45, "441", fs=4.4); st_(Y3 - .5, zt - .45, "390", fs=4.4)
    st_(Y3 + 2.2, B["zdk"] + .5, f"deck EL {B['zdk']:.1f} (owner)", fs=3.8)
    st_((sl[1] + sl[3]) / 2 - 2.0, B["zdk"] + 1.1, "hot air out", fs=3.8, col=EXH)
    st_((u1["y0"] + u1["y1"]) / 2, pz + 1.15, "AC-1", fs=3.8, col=SUP)
    st_(Y3 + 2.5, gy(Y3 + 2.5) - .55, "ground (LiDAR)", fs=3.7, col="#7a5c36")
    st_(1.05, E["ff1"] + .35, "1st fl.", fs=3.4, col=INK, ha="left"); st_(1.05, E["ff2"] - .35, "2nd fl. = deck", fs=3.4, col=INK, ha="left")
    def vd(yv, z0_, z1_, t, dx=.1):
        (a, b_), (c, d_) = S(yv, z0_), S(yv, z1_); bg.plot([a, c], [b_, d_], color="#333", lw=.4)
        for e_ in (b_, d_): bg.plot([a - .03, a + .03], [e_ - .03, e_ + .03], color="#333", lw=.6)
        bg.text(a + dx, (b_ + d_) / 2, t, fontsize=3.6, rotation=90, ha="center", va="center", color=INK, path_effects=HALO)
    vd(u1["y0"] - .5, pz + .25 + U["H"] / 12, B["under"], f"{(B['under'] - pz - .25 - U['H'] / 12) * 12:.0f} in.")
    vd(u1["y1"] + .45, pz, B["under"], f"{u1['clear']:.1f} ft", dx=-.1)
    sx.save(fig, "MB-201", pdf)


# ---------------------------------------------------------------------------------------------- MB-202 line sets
def mb202(pdf):
    B = bay(); E = mr.els(); Ls = mr.lineset_lengths(); U = mq.UNIT; lim = mr.LS_LIMIT; C2_ = "#e07a5f"
    notes = [("This sheet", ["How each refrigerant line set runs from", "its coil in the stacked closets to its", "condenser under the deck, with the",
                             "lengths, lifts and sizes."]),
             ("Routes", ["Each set stays in its own unit: up to", "the closet's ceiling, across the kitchen", "ceiling in a cover, out the recess wall,",
                         "down it and along the walls' foot. None", "crosses the 1-hr floor, the basement or", "the solid ground."]),
             ("Levels (assumed)", [f"Basement EL {E['base']:.1f} (its door at grade),", f"first floor {E['ff1']:.1f}, second floor and deck", f"{E['ff2']:.1f}; ceilings 8'-0\". Verify."]),
             ("Limits (assumed)", [f"The Fit: {lim['length']:.0f} ft of line, {lim['lift']:.0f} ft of lift,", f"charge added over {lim['free']:.0f} ft. Its manual", "governs: verify before buying."]),
             ("Owner to approve", ["A 3 x 3 in. cover about 9 ft long on each", "kitchen's ceiling (paintable), and one", "down the recess wall by the deck."])]
    fig, bg = sheet("MB-202", "Line sets: routes and lengths", "Front building · both units", notes, scale="Plan and elevation 1/8 in. = 1 ft; riser not to scale · on 11 x 17")
    head(bg, "Refrigerant line sets: from each coil to its condenser under the deck")
    # ---- 1 riser
    bg.text(.7, 9.82, "1  RISER (not to scale; looking east)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    y1, y2, ya = 6.35, 7.75, 9.15; x0, wx = .8, 3.3; gz = y1 + .32
    for nm, yv in (("First floor (unit 1)", y1), ("Second floor (unit 2) = deck", y2), ("Unit 2's ceiling", ya)):
        bg.plot([x0, wx], [yv, yv], color=GREY, lw=.6); bg.text(x0, yv - .1, nm, fontsize=4.6, color=GREY, va="center")
    bg.add_patch(Rectangle((x0 + 1.75, y2 - .06), wx - x0 - 1.75, .12, fc="#f4d6db", ec=RATED, lw=.5, hatch="////"))
    bg.text(x0 + 1.3, y2 + .16, "1-hr floor: no line set crosses it", fontsize=4.2, color=RATED, va="center")
    bg.add_patch(Rectangle((wx, y1 - .1), .12, ya - y1 + .3, fc="#e6e8eb", ec="#6b7480", lw=.5))
    bg.text(wx + .06, ya + .34, "441's recess wall\n(faces north)", fontsize=4.2, ha="center", va="center", color=INK, linespacing=1.1)
    bg.plot([wx + .12, 4.9], [gz, gz], color="#7a5c36", lw=.8); bg.text(4.9, gz - .13, "ground (above the first floor)", fontsize=3.9, color="#7a5c36", va="center", ha="right")
    bg.plot([wx + .12, 4.9], [y2 - .03, y2 - .03], color="#8a6a3a", lw=2.0); bg.text(4.9, y2 + .1, "deck", fontsize=4.3, color="#6b5235", va="center", ha="right")
    bg.add_patch(Rectangle((1.2, y1 + .05), .55, .26, fc="white", ec=SUP, lw=.6)); bg.add_patch(Rectangle((1.2, y1 + .31), .55, .45, fc=SUPF, ec=SUP, lw=.6))
    bg.text(1.475, y1 + .18, "CC-1", fontsize=4.2, ha="center", va="center", color=SUP); bg.text(1.475, y1 + .53, "F-1", fontsize=4.4, ha="center", va="center", color=SUP)
    bg.add_patch(Rectangle((1.2, y2 + .11), .55, .45, fc=SUPF, ec=SUP, lw=.6)); bg.add_patch(Rectangle((1.2, y2 + .56), .55, .26, fc="white", ec=SUP, lw=.6))
    bg.text(1.475, y2 + .33, "F-2", fontsize=4.4, ha="center", va="center", color=SUP); bg.text(1.475, y2 + .69, "CC-2", fontsize=4.2, ha="center", va="center", color=SUP)
    bg.text(.95, y1 + .45, "closet 1", fontsize=4.0, color=GREY, ha="center", va="center", rotation=90); bg.text(.95, y2 + .5, "closet 2", fontsize=4.0, color=GREY, ha="center", va="center", rotation=90)
    ux = {"2": 4.05, "1": 4.6}
    for k in ("1", "2"):
        bg.add_patch(Rectangle((ux[k] - .17, gz + .02), .34, .28, fc="white", ec=SUP, lw=.7)); bg.text(ux[k], gz + .16, f"AC-{k}", fontsize=3.7, ha="center", va="center", color=SUP)
    c1z, c2z = y2 - .2, ya - .14
    p1 = [(1.75, y1 + .18), (1.97, y1 + .18), (1.97, c1z), (wx + .28, c1z), (wx + .28, gz + .4), (ux["1"], gz + .4), (ux["1"], gz + .3)]
    p2 = [(1.75, y2 + .69), (1.97, y2 + .69), (1.97, c2z), (wx + .42, c2z), (wx + .42, gz + .5), (ux["2"] + .1, gz + .5), (ux["2"] + .1, gz + .3)]
    for p_, c_ in ((p1, LS), (p2, C2_)): bg.plot([q[0] for q in p_], [q[1] for q in p_], color=c_, lw=1.2, ls=(0, (1, 1.2)))
    bg.text(2.62, c1z - .1, "LS-1: cover on the kitchen ceiling", fontsize=4.0, color=LS, ha="center", va="center")
    bg.text(2.62, c2z - .1, "LS-2: cover on the kitchen ceiling", fontsize=4.0, color=C2_, ha="center", va="center")
    bg.text(wx + .5, (c2z + y2) / 2 + .1, "LS-2 down the wall in a cover,\npast the deck (a notched deck\nboard; not the ledger or a joist)", fontsize=3.9, color=C2_, va="center", linespacing=1.1)
    bg.text(wx + .5, y2 - .32, "LS-1 out under the deck;\nboth down to the walls' foot", fontsize=3.9, color=LS, va="center", linespacing=1.1)
    bg.text(2.05, y1 + .62, f"up {Ls['1']['coil']:.1f} ft", fontsize=3.9, color=LS, va="center"); bg.text(2.05, y2 + 1.0, f"up {Ls['2']['coil']:.1f} ft", fontsize=3.9, color=C2_, va="center")
    # ---- 2 plan of both routes (1/8 in.)
    bg.text(5.0, 9.82, "2  THE ROUTES IN PLAN (1/8 in. = 1 ft; true north down)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    ax = sx.axes(fig, 5.0, 9.7 - 36.0 / 8, (-2.0, 33.0), (-4.5, 31.5), 8.0)
    w_, e_ = B["west"], B["east"]
    deck = Polygon([(e_, 0.0), (19.64, 0.0), (19.64, 5.09), (w_, 5.09), (w_, -4.5), (e_, -4.5)])
    patch(ax, deck, fc="#efe3c9", ec="#8a6a3a", lw=.5, zorder=.8, alpha=.6)
    ax.add_patch(MPoly(d.SHELL["1"], closed=True, fc="#f6f6f4", ec="#6b7480", lw=.7, zorder=1))
    for nm, kd, sh in mq.rooms("1"):
        patch(ax, sh, fc="none", ec="#c9ced4", lw=.35, zorder=1.5)
    c = mr.CLOSET; ax.add_patch(Rectangle(c[:2], c[2] - c[0], c[3] - c[1], fc=SUPF, ec=SUP, lw=.6, zorder=3))
    rf = next(f for f in d.flat("1")["fx"] if f[0] == "ref"); ax.add_patch(Rectangle(rf[1:3], rf[3] - rf[1], rf[4] - rf[2], fc="white", ec="#9aa3ad", lw=.4, zorder=2))
    l_ = D["ls"][0]; lx = l_["exit"]
    poly(ax, l_["path"], color=LS, lw=1.3, ls=(0, (1, 1.1)), zorder=4); ax.add_patch(Circle(lx, .3, fc="white", ec=LS, lw=.9, zorder=5))
    u1, u2 = B["units"]["1"], B["units"]["2"]
    poly(ax, [(lx[0], lx[1] - .3), (lx[0], lx[1] - .45), (19.99, lx[1] - .45), (19.99, -.4), (u1["x1"] + .15, -.4), (u1["x1"] + .15, -1.5)], color=LS, lw=1.3, ls=(0, (1, 2.0)), zorder=4)
    poly(ax, [(lx[0] + .35, lx[1] - .3), (lx[0] + .35, lx[1] - .8), (20.34, lx[1] - .8), (20.34, -.75), (u2["x1"] + .15, -.75), (u2["x1"] + .15, -1.5)], color=C2_, lw=1.3, ls=(0, (1, 2.0)), zorder=4)
    for k, u in B["units"].items():
        ax.add_patch(Rectangle((u["x0"], u["y0"]), u["x1"] - u["x0"], u["y1"] - u["y0"], fc="white", ec=SUP, lw=.8, zorder=5))
        ax.text((u["x0"] + u["x1"]) / 2, u["y0"] - 1.0, f"AC-{k}", fontsize=4.2, color=SUP, ha="center", va="center", zorder=6)
    dv1 = next(x for x in D["dry"] if x["tag"] == "DV-1"); ax.add_patch(Circle(dv1["cap"], .22, fc=EXH, ec=EXH, zorder=5))
    ax.text(dv1["cap"][0] - .5, dv1["cap"][1] + .1, "DV-1", fontsize=3.8, color=EXH, ha="right", va="center", zorder=6, path_effects=HALO)
    ax.text(c[2] + .5, 17.3, "the stacked closets:\nCC-1 (first floor),\nCC-2 (second floor)", fontsize=4.0, color=SUP, ha="left", va="center", zorder=6, path_effects=HALO, linespacing=1.1)
    ax.text(lx[0] + .6, 11.2, "LS-1 on the first floor's ceiling,\nLS-2 on the second floor's:\nthe same route, one over\nthe other (3 x 3 in. covers)", fontsize=4.0, color=LS, ha="left", va="center",
            fontweight="bold", zorder=6, path_effects=HALO, linespacing=1.1)
    ax.text((rf[1] + rf[3]) / 2 - .75, (rf[2] + rf[4]) / 2, "ref.", fontsize=3.6, color=GREY, ha="center", va="center", zorder=6)
    ax.text(lx[0] + 1.1, lx[1] - 2.2, "out of the recess wall and down it,\nthen at the walls' foot (LS-1 red, LS-2 orange)", fontsize=4.0, color=LS, ha="left", va="center", zorder=6, path_effects=HALO, linespacing=1.1)
    ax.text(9.8, 6.0, "first floor (the second floor\nis the same here)", fontsize=4.0, color=GREY, ha="center", va="center", zorder=6, linespacing=1.1)
    ax.text(4.0, -3.4, "deck over (second floor)", fontsize=4.0, color="#6b5235", ha="center", va="center", zorder=6)
    ax.text(15.5, 30.6, "441 (south, Baird St, at the top); the deck and 390 below", fontsize=4.2, color=GREY, ha="center", va="center", zorder=6)
    north_arrow(ax, 31.5, 23.0)
    # ---- route notes, right of the plan
    rx = 9.75; ry = 9.82
    h2(bg, rx, ry, "HOW EACH RUNS", 6.4); ry -= .2
    steps = [("LS-1 (unit 1)", LS, ["From CC-1 under F-1 (first-floor closet) up", f"the closet's front corner {Ls['1']['coil']:.1f} ft to the ceiling;", "along it over F-1's return box and WH-1;",
                                    f"under the top plate ({ftin(mr.LS_WALL_Z)}) through the", "closet's north wall; in a 3 x 3 in. cover on", "the kitchen ceiling to the recess wall, the last",
                                    "2.6 ft over the refrigerator's cabinet; out", "under the top plates, just below the deck;", "down the wall in a UV-rated cover; at the",
                                    "walls' foot round the recess corner, behind", "AC-2, to AC-1's valves (control side)."]),
             ("LS-2 (unit 2)", C2_, ["From CC-2 on top of F-2 (second-floor", f"closet) up {Ls['2']['coil']:.1f} ft to the ceiling, then the same", "route one floor up. Out above the deck;",
                                     "down the wall in the cover; past the deck", "through a notch in one deck board beside", "the wall (not in the ledger or a joist); on",
                                     "down beside LS-1 and along the walls' foot", "to AC-2's valves."]),
             ("Not chosen", GREY, ["Both sets through the basement's joists and", "out the east wall: about 59 and 80 ft, LS-2", "through the 1-hr floor, a sleeve under the",
                                   "outside stair, 1.2 to 1.5 ft from the east", "lot line."])]
    for nm, col, ls_ in steps:
        bg.text(rx, ry, nm, fontsize=5.4, color=col, va="center", fontweight="bold"); ry -= .15
        for t in ls_: bg.text(rx + .05, ry, t, fontsize=4.9, color=INK, va="center"); ry -= .125
        ry -= .1
    # ---- 3 the north side, looking south (1/8 in.): east on the left
    bg.text(.7, 4.3, "3  441's NORTH SIDE, LOOKING SOUTH (1/8 in. = 1 ft)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    gN = lambda xv: mr.ground(xv, -.6); gR = lambda xv: mr.ground(xv, 4.5)
    zb = E["ff1"] - .9; ztop = E["c2"] + 1.0; Lx, By = .8, 1.25
    Ee = lambda xv, z: (Lx + (xv + 1.0) / 8, By + (z - zb) / 8)
    def Re(x0_, z0_, x1_, z1_, **kw):
        (a, b_), (c_, d_) = Ee(x0_, z0_), Ee(x1_, z1_); bg.add_patch(Rectangle((min(a, c_), min(b_, d_)), abs(c_ - a), abs(d_ - b_), **kw))
    Re(0.0, zb, 19.64, ztop, fc="#eef0f2", ec="#6b7480", lw=.6, zorder=2); Re(19.64, zb, 30.94, ztop, fc="#dfe3e8", ec="#6b7480", lw=.6, zorder=2)
    for z_, t_ in ((E["ff1"], "first floor"), (E["ff2"], "second floor")):
        bg.plot([Ee(0.0, z_)[0], Ee(30.94, z_)[0]], [Ee(0, z_)[1]] * 2, color=GREY, lw=.3, ls=(0, (3, 2)), zorder=2.5)
        bg.text(Ee(30.6, z_)[0], Ee(0, z_ + .45)[1], f"{t_} EL {z_:.1f}", fontsize=3.6, color=GREY, va="center", ha="right", zorder=7, path_effects=HALO)
    Re(9.3, E["ff2"], 11.7, E["ff2"] + 6.67, fc="#d8dde3", ec="#6b7480", lw=.5, zorder=2.6)
    Re(3.88, E["ff1"] + 2.6, 5.97, E["ff1"] + 6.9, fc="#dfe9f3", ec="#6b7480", lw=.5, zorder=2.6)
    gp = [Ee(xv, gN(xv)) for xv in np.arange(-1.0, 19.65, .5)] + [Ee(19.64, gN(19.64))] + [Ee(19.64, gR(19.64))] + [Ee(xv, gR(xv)) for xv in np.arange(20.0, 31.6, .5)]
    bg.add_patch(MPoly([Ee(-1.0, zb)] + gp + [Ee(31.5, zb)], closed=True, fc="#e4dccb", ec="#7a5c36", lw=.5, zorder=3, alpha=.85))
    Re(e_, B["under"], w_, B["zdk"], fc="#d9c7a7", ec="#8a6a3a", lw=.5, zorder=3.2)
    for k, u in B["units"].items():
        Re(u["x0"], u["ground"] + .25, u["x1"], u["ground"] + .25 + U["H"] / 12, fc="white", ec=SUP, lw=.8, zorder=4)
        bg.text(*Ee((u["x0"] + u["x1"]) / 2, u["ground"] + 1.4), f"AC-{k}", fontsize=3.8, color=SUP, ha="center", va="center", zorder=5)
    xo = {"1": lx[0] - .2, "2": lx[0] + .2}; vx = {k: mr.COND_X[k][1] + .3 for k in ("1", "2")}; dz = {"1": .5, "2": .85}
    for k, c_ in (("2", C2_), ("1", LS)):
        oz = Ls[k]["out_el"]
        run = [(xo[k], oz), (xo[k], gR(xo[k]) + dz[k])] + [(xv, gR(xv) + dz[k]) for xv in np.arange(xo[k] - .4, 19.64, -.4)] + [(19.64, gR(19.64) + dz[k]), (19.64, gN(19.64) + dz[k])] \
            + [(xv, gN(xv) + dz[k]) for xv in np.arange(19.2, vx[k], -.4)] + [(vx[k], gN(vx[k]) + dz[k]), (vx[k], Ls[k]["valves"])]
        q = [Ee(*p_) for p_ in run]; bg.plot([p_[0] for p_ in q], [p_[1] for p_ in q], color=c_, lw=1.1, ls=(0, (1, 1.2)), zorder=5)
        bg.add_patch(Circle(Ee(xo[k], oz), .035, fc="white", ec=c_, lw=.8, zorder=6))
    bg.add_patch(Circle(Ee(19.64, dv1["el"]), .03, fc=EXH, ec=EXH, zorder=6))
    lab = lambda xv, z, t, fs=3.8, col=INK, ha="center": bg.text(*Ee(xv, z), t, fontsize=fs, color=col, ha=ha, va="center", path_effects=HALO, linespacing=1.1, zorder=7)
    lab(xo["2"] + .5, Ls["2"]["out_el"] - .1, f"LS-2 out, EL {Ls['2']['out_el']:.1f}", col=C2_, ha="left")
    lab(xo["2"] + .5, Ls["1"]["out_el"] - .9, f"LS-1 out, EL {Ls['1']['out_el']:.1f},\nunder the deck", col=LS, ha="left")
    lab(xo["2"] + .5, (Ls["2"]["out_el"] + E["ff2"]) / 2 - .6, "cover down the wall", col=C2_, ha="left")
    lab(17.3, dv1["el"] + .2, "DV-1", col=EXH); lab(14.0, B["zdk"] + .75, "deck", col="#6b5235")
    lab(10.5, E["ff2"] + 3.3, "2nd-floor\ndoor", fs=3.4, col=GREY); lab(4.92, E["ff1"] + 4.7, "window", fs=3.4, col=GREY)
    lab(25.0, E["ff1"] + .45, "ground (LiDAR)", fs=3.6, col="#7a5c36"); lab(9.5, E["ff1"] + .7, "both sets in a cover 6 in. over the ground, behind AC-2, to the valves", col=LS)
    lab(9.8, ztop + .7, "north wall", fs=4.0, col=GREY); lab(25.3, ztop + .7, "recess wall (5'-1\" back)", fs=4.0, col=GREY)
    lab(-.2, ztop + .7, "E", fs=4.2, col=GREY); lab(30.3, ztop + .7, "W", fs=4.2, col=GREY)
    # ---- 4 lengths
    tx = 5.0; ty = 4.3
    h2(bg, tx, ty, "4  LENGTHS (ft) AND SIZES", 6.4)
    rows = [["Set", "Up to the ceiling", "Inside (ceilings)", "Down the wall", "Along the foot", "Slack", "TOTAL", "Lift (coil above)", "Liquid", "Suction"]]
    for k in ("1", "2"):
        L_ = Ls[k]; liq, suc = mq.LINESET[SYS[k]["tons"]]
        rows.append([f"LS-{k} to AC-{k}", f"{L_['coil']:.0f}", f"{L_['inside']:.0f}", f"{L_['drop']:.0f}", f"{L_['along']:.0f}", f"{L_['slack']:.0f}",
                     f"about {L_['total']:.0f}", f"{L_['lift']:+.0f}", liq, suc + " insulated"])
    yy = table(bg, tx, ty - .14, [.85, .85, .8, .7, .7, .45, .7, .85, .45, .9], rows, fs=4.6, rh=.14) - .16
    for t in wrap("Sizes are the usual ones for 1.5 to 2 ton; the maker's tables govern. MAKER'S LIMITS: the total length and the lift allowed (coil above or below the "
                  f"unit) are in the unit's installation manual (Daikin Fit DC6VSS): ASSUMED here as {lim['length']:.0f} ft and {lim['lift']:.0f} ft, with charge added "
                  f"per ft over {lim['free']:.0f} ft; verify before ordering. LS-1 is about {Ls['1']['total']:.0f} ft with the coil about {-Ls['1']['lift']:.0f} ft "
                  f"BELOW AC-1's valves ({Ls['1']['total'] / lim['length'] * 100:.0f} % of the assumed length); LS-2 about {Ls['2']['total']:.0f} ft with the coil about "
                  f"{Ls['2']['lift']:.0f} ft above AC-2's ({Ls['2']['total'] / lim['length'] * 100:.0f} % and {Ls['2']['lift'] / lim['lift'] * 100:.0f} %). Both need "
                  f"refrigerant past the factory charge, as the maker's chart says. Each set rises to its ceiling before it leaves (high points {Ls['1']['high']:.0f} and "
                  f"{Ls['2']['high']:.0f} ft over the low ends): oil traps and line sizes per the maker. Suction line insulated (1/2 in. closed-cell), UV-protected "
                  "outside. Support every 4 to 6 ft. In the closets: strapped under the ceiling, 1/2 in. or more clear of the PVC, the return box and the heater. In "
                  "the kitchens: a 3 x 3 in. paintable cover screwed to the ceiling, 6 in. deep at each wall where the set dips under the top plates; in unit 1 "
                  "it is on the face of the 1-hr ceiling: screws only, no opening. Sleeve and seal each hole in the outside wall, sloped out. Outside: a UV-rated "
                  "cover; 1.7 ft under DV-1's cap. Pressure-test, evacuate and charge per the maker. Label each set at both ends (LS-1, LS-2).", 140):
        bg.text(tx, yy, t, fontsize=4.8, color=INK, va="center"); yy -= .122
    if yy < .7: print(f"   MB-202 text runs off the sheet (y {yy:.2f})")
    sx.save(fig, "MB-202", pdf)


SHEETS = [("MB-001", notes_sheet), ("MB-002", loads_sheet), ("MB-003", dist_sheet), ("MB-101", lambda pdf: plan_sheet(pdf, "B")),
          ("MB-102", lambda pdf: plan_sheet(pdf, "1")), ("MB-103", lambda pdf: plan_sheet(pdf, "2")), ("MB-201", mb201), ("MB-202", mb202)]


def main(only=None):
    setup()
    if D["problems"]:
        print("layout problems:"); [print("   ", p) for p in D["problems"]]
    if only:                                                               # a few sheets: their PNGs only, no PDF
        class NoPdf:
            def savefig(self, *a, **k): pass
        for n, fn in SHEETS:
            if n in only: print(n); fn(NoPdf())
        return
    out = os.path.join(HERE, "drawings", "441-Baird_Mechanical_Draft.pdf")
    with PdfPages(out) as pdf:
        for n, fn in SHEETS:
            print(n); fn(pdf)
    print("wrote", out)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.startswith("MB-")] or None)
