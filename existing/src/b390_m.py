"""390 Forest Ave builder set: mechanical (HVAC). Sheets M-001 (notes, equipment and fan schedules), M-002 (heating and cooling loads),
M-003 (air distribution schedule, outdoor units, venting) and M-101 to M-104 (duct plans). Gut renovation: all HVAC is new.

All electric (owner, 14 Dec 2026): per flat one heat pump outdoors and one wall-mount air handler with electric backup strips in the closet.
Supply trunk in the ceiling framing, round branches to a register per room, one central filter return per flat (plus an attic return for
the upper flat), jump ducts from the bedrooms, bath fans for exhaust and continuous ventilation, range-hood exhaust. Ventless heat-pump dryers
(owner, 20 Dec 2026): no dryer ducts. No flues.
Loads and airflows: b390_mq.py. Heat pumps: three top-discharge units in the open pocket west of the deck (M-201); line sets from each air handler
down the chase and across the lower flat's ceiling to one wall sleeve (M-202). The earlier under-deck bay studies are SK-201 to SK-205
(390-Forest_Condenser-Studies.pdf), kept for 441."""
import math
import os
import sys
from functools import lru_cache

import numpy as np
from matplotlib.patches import Arc as mpl_arc, Circle, FancyArrowPatch, Polygon as MPoly, Rectangle
from matplotlib.patheffects import withStroke
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build390 as b  # noqa: E402
import b390_eq as q  # noqa: E402
import b390_mq as mq  # noqa: E402
import b390_e as e  # noqa: E402
import b390_mr as mr  # noqa: E402
from common import INK, GREY, table  # noqa: E402

SUP, SUPF, RET, EXH, PVC, LS = "#6a2c91", "#eadcf3", "#2f6fa8", "#c2570c", "#0b7a75", "#b3261e"
HALO = [withStroke(linewidth=1.4, foreground="white")]
FLAT_LEV = {3: "A", 4: "B", 5: "C", 6: "C"}
SYS = {k: mq.system(k) for k in mq.SYSTEMS}
LINESETS_FINAL = True
LS_NOTE = {3: "Line sets: LS-A from AH-A to the chase spot, then with LS-B and LS-C (down the chase) in the ceiling, south and then west along the south wall, "
              "to one sealed sleeve 1'-2 1/2\" east of the south-west corner; outside to HP-A, B, C in the west pocket (M-201). Routes and lengths: M-202.",
           4: "Line set LS-B from AH-B into the chase, down to the lower flat's ceiling, then with LS-A and LS-C to the sleeve and HP-B (M-202). Firestop at the floors.",
           5: "Line set LS-C from AH-C into the chase, down two floors to the lower flat's ceiling, then to HP-C (M-202): the longest; add refrigerant past 15 ft (M-202)."}


def _scale(fig, txt):
    """Replace the title block's default scale line with what the sheet really uses."""
    from matplotlib.text import Text
    for t_ in fig.findobj(Text):
        if t_.get_text().startswith("Scale 1/4 in. = 1 ft"): t_.set_text(txt)


def room_rec(fl, no):
    for k in SYS:
        for x in SYS[k]["rooms"]:
            if x["fl"] == fl and x["r"]["no"] == no: return x, k
    return None, None


# ---------------------------------------------------------------------------------------------- drawing
def poly(ax, pts, **kw):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], **kw)


def patch(ax, shp, **kw):
    for P in (shp.geoms if hasattr(shp, "geoms") else [shp]):
        if P.is_empty: continue
        ax.add_patch(MPoly(np.array(P.exterior.coords), closed=True, **kw))


class Placer:
    """Puts labels and keynote diamonds where they touch nothing: walls, fixtures, door swings, windows, stairs, any duct or
    symbol, other text. Measures the real text with the renderer."""
    def __init__(self, fig, ax, fl, block):
        self.fig, self.ax, self.fl = fig, ax, fl
        fig.canvas.draw(); self.r = fig.canvas.get_renderer(); self.inv = ax.transData.inverted()
        obs = [o[0] for o in b.obstacles(fl) if o[2] != "tub" or True]
        self.hard = unary_union(obs + block + ([box(*b.CHASE_BOX[fl])] if fl in b.CHASE_BOX else []))   # no labels in a framed chase
        self.soft = []                                            # labels and diamonds placed so far
        for t in ax.texts:
            if t.get_text().strip(): self.soft.append(self.bbox(t))
        self.leaders = []

    def bbox(self, t, pad=1.2):
        bb = t.get_window_extent(self.r); (u0, v0), (u1, v1) = self.inv.transform((bb.x0 - pad, bb.y0 - pad)), self.inv.transform((bb.x1 + pad, bb.y1 + pad))
        return box(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))

    def ok(self, shp):
        return not shp.intersects(self.hard) and not any(shp.intersects(o) for o in self.soft) and not any(shp.intersects(l_) for l_ in self.leaders)

    def label(self, p, txt, col, r0=.6, fs=3.5, rmax=8.0, z=14, avoid=None):
        x, y = p; t = self.ax.text(x, y, txt, fontsize=fs, color=col, ha="center", va="center", fontweight="bold", zorder=z, path_effects=HALO)
        for r_ in np.arange(r0, rmax, .2):
            for ang in range(0, 360, 15):
                cx, cy = x + r_ * math.cos(math.radians(ang)), y + r_ * math.sin(math.radians(ang))
                t.set_position((cx, cy)); bb = self.bbox(t)
                if self.ok(bb) and (avoid is None or not bb.intersects(avoid)):
                    self.soft.append(bb); return (cx, cy)
        t.set_position((x, y + r0)); self.soft.append(self.bbox(t)); return None

    def room_label(self, r, txt):
        x0, y0, x1, y1 = max(r["rects"], key=lambda qq: (qq[2] - qq[0]) * (qq[3] - qq[1])); R = mr.room_shape(r)
        t = self.ax.text(0, 0, txt, fontsize=3.6, color="#7a818a", ha="center", va="center", zorder=11, fontweight="bold")
        lab = r.get("lab") or ((x0 + x1) / 2, (y0 + y1) / 2); best = None
        for qq in r["rects"]:
            for cx in np.arange(qq[0] + .3, qq[2] - .3, .25):
                for cy in np.arange(qq[1] + .3, qq[3] - .3, .25):
                    d = math.dist((cx, cy), lab)
                    if best is not None and d >= best[0]: continue
                    t.set_position((cx, cy)); bb = self.bbox(t)
                    if R.contains(bb) and self.ok(bb): best = (d, (cx, cy), bb)
        if best is None:
            t.remove(); return False
        t.set_position(best[1]); self.soft.append(best[2]); return True

    def keynote(self, n, anchor, pref=None, col=None, reach=7.0, need_leader=True):
        """Diamond at the clear spot nearest pref (or the anchor); leader to the anchor."""
        shape = anchor if hasattr(anchor, "geom_type") else None
        if shape is not None: anchor = (shape.centroid.x, shape.centroid.y)
        if pref is None and anchor is None: return None
        px, py = pref or anchor; best = None
        for r_ in np.arange(0.0 if pref else 0.9, reach, .2):
            for ang in range(0, 360, 12 if r_ else 360):
                cx, cy = px + r_ * math.cos(math.radians(ang)), py + r_ * math.sin(math.radians(ang))
                D = Polygon([(cx - .62, cy), (cx, cy + .62), (cx + .62, cy), (cx, cy - .62)])
                if not self.ok(D): continue
                if shape is not None:                            # leader to the edge of the thing, clear of its own lettering
                    bp = nearest_points(shape.exterior, Point(cx, cy))[0]; anchor = (bp.x, bp.y)
                if anchor is not None and math.dist((cx, cy), anchor) > .8:
                    dd = math.dist((cx, cy), anchor); f_ = max(0.0, (dd - .5) / dd)
                    ld = LineString([(cx, cy), (cx + (anchor[0] - cx) * f_, cy + (anchor[1] - cy) * f_)]); ldb = ld.buffer(.05)
                    if any(ldb.intersects(o) for o in self.soft): continue
                best = (cx, cy, D); break
            if best: break
        if best is None: return None
        cx, cy, D = best
        to = anchor if anchor is not None and math.dist((cx, cy), anchor) > .8 else None
        b.keynote(self.ax, n, cx, cy, col=col or SUP, to=to)
        self.soft.append(D.buffer(.05))
        if to: self.leaders.append(LineString([(cx, cy), to]).buffer(.04)); self.ax._leaders = getattr(self.ax, "_leaders", []) + [(n, (cx, cy), to)]
        return (cx, cy)


def plan_sheet(pdf, number, fl):
    L = b.LV[fl]; D = mr.level(fl); k = FLAT_LEV[fl]; s = SYS[k]; g = mr.grid(mr.SPACE[fl])
    title = {3: "Lower flat: HVAC plan", 4: "Middle flat: HVAC plan", 5: "Upper flat main floor: HVAC plan", 6: "Attic: HVAC plan"}[fl]
    where = {3: ["Ducts in the lower flat's ceiling framing", "(the middle flat's floor)."], 4: ["Ducts in the middle flat's ceiling framing", "(the upper flat's floor)."],
             5: ["Ducts in the attic floor framing, above", "this ceiling. The same framing feeds the", "attic floor registers (M-104)."],
             6: ["Wall registers fed by branches in the", "attic floor framing off the main-floor", "trunk (dashed), up an inside wall stack."]}[fl]
    notes = [("This sheet", [f"System {k}: {q.FLATS[k]['name'].split(' (')[0].lower()}, air handler AH-{k},", f"{s['tons']:g} ton heat pump, {s['cfm']} CFM blower.", *where,
                             "Every register is high on a wall. Each", "has a tag and CFM; each run its round", "size. Schedule M-003, details M-501."]),
             ("Rules", ["Joist direction is not known: ducts are", "drawn square; run each in its joist bay", "or shift it a bay, keeping the sizes.",
                        "No duct crosses another flat, the chase,", "a stair opening or a panel's space.", "Outside caps: see M-001 note 7."])]
    fig, bg, ax = b.bsheet(number, title, fl, notes, sub=f"Rear building · {L['name'].lower()}", view=e.VIEW[fl])
    b.draw_base(ax, fl, "trade", labels=False)
    dims, L["dims"] = L["dims"], []                               # not drawn on trade sheets: nothing to keep clear of
    ch = mr.CHASE[fl]; ax.add_patch(Rectangle((ch[0], ch[1]), ch[2] - ch[0], ch[3] - ch[1], fill=False, ec=PVC, lw=.6, ls=(0, (1.5, 1.5)), zorder=9))
    block = [box(*ch).exterior.buffer(.05)]
    # trunk, to scale (14 x 8 in.)
    if fl != 6:
        patch(ax, g.trunk_shape, fc=SUPF, ec=SUP, lw=.5, zorder=8.5, alpha=.6); block.append(g.trunk_shape)
    else:
        patch(ax, g.trunk_shape, fc="none", ec=SUP, lw=.5, ls=(0, (3, 2)), zorder=8.5, alpha=.7); block.append(g.trunk_shape.exterior.buffer(.05))
    branch_shapes = {}
    for rg in D["regs"]:                                          # branches drawn to scale, double line, cut back at the trunk
        if len(rg.get("path", [])) > 1:
            sh = LineString(rg["path"]).buffer(rg["d"] / 24, cap_style="flat", join_style="mitre").difference(g.trunk_shape)
            patch(ax, sh, fc="white", ec=SUP, lw=.55, zorder=8.7 if fl != 6 else 8.7); block.append(sh.buffer(.04)); branch_shapes[id(rg)] = sh
    for rg in D["regs"]:                                          # high sidewall register: on the wall face, arrow = throw
        patch(ax, rg["shape"], fc="white", ec=SUP, lw=.85, zorder=9.5)
        if rg.get("kind") == "ceil":                              # ceiling register: a box with an X, no throw arrow
            x0_, y0_, x1_, y1_ = rg["shape"].bounds
            for a0_, a1_ in (((x0_, y0_), (x1_, y1_)), ((x0_, y1_), (x1_, y0_))): ax.plot([a0_[0], a1_[0]], [a0_[1], a1_[1]], color=SUP, lw=.45, zorder=9.6)
            block.append(rg["shape"].buffer(.04)); continue
        p, n, u, w = rg["p"], rg["n"], rg["u"], rg["w"]
        for k_ in (-.25, 0, .25):
            q0 = (p[0] + u[0] * w * k_, p[1] + u[1] * w * k_); ax.plot([q0[0], q0[0] + n[0] * .28], [q0[1], q0[1] + n[1] * .28], color=SUP, lw=.4, zorder=9.6)
        tip = (p[0] + n[0] * 1.45, p[1] + n[1] * 1.45); tail = (p[0] + n[0] * .4, p[1] + n[1] * .4)
        ax.annotate("", xy=tip, xytext=tail, arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", color=SUP, lw=.7), zorder=9.6)
        block += [rg["shape"].buffer(.04), LineString([tail, tip]).buffer(.16)]
    for rt in D["rets"]:
        if len(rt["path"]) > 1 and LineString(rt["path"]).length > .1:
            sh = LineString(rt["path"]).buffer(7 / 12, cap_style="flat", join_style="mitre").difference(g.trunk_shape)
            patch(ax, sh, fc="none", ec=RET, lw=.6, ls=(0, (3, 1.5)), zorder=8.8); block.append(sh.buffer(.04))
            ax.add_patch(Circle(rt["path"][-1], .14, fc=RET, ec=RET, zorder=9.0))
        patch(ax, rt["shape"], fc="white", ec=RET, lw=.9, zorder=9.5)
        p, n, u, w = rt["p"], rt["n"], rt["u"], rt["w"]
        for k_ in np.linspace(-.38, .38, 5):
            q0 = (p[0] + u[0] * w * k_, p[1] + u[1] * w * k_); ax.plot([q0[0], q0[0] + n[0] * .28], [q0[1], q0[1] + n[1] * .28], color=RET, lw=.45, zorder=9.6)
        tail = (p[0] + n[0] * 1.35, p[1] + n[1] * 1.35); tip = (p[0] + n[0] * .38, p[1] + n[1] * .38)
        ax.annotate("", xy=tip, xytext=tail, arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", color=RET, lw=.7), zorder=9.6)
        block += [rt["shape"].buffer(.04), LineString([tail, tip]).buffer(.16)]
    for j in D["jumps"]:
        if j["kind"] == "jump":
            for c in (j["ca"], j["cb"]):
                s_ = mr.wall_symbol(c, 14 / 12); patch(ax, s_, fc="white", ec=RET, lw=.7, zorder=9.5); block.append(s_.buffer(.04))
            poly(ax, j["path"], color=RET, lw=.8, ls=(0, (2, 1.2)), zorder=9.4); block.append(LineString(j["path"]).buffer(.08))
        else:
            for p in (j["a"], j["b"]):
                w_, h_ = (.12, 1.17) if j["axis"] == "v" else (1.17, .12)
                ax.add_patch(Rectangle((p[0] - w_ / 2, p[1] - h_ / 2), w_, h_, fc="white", ec=RET, lw=.7, zorder=9.5)); block.append(box(p[0] - w_ / 2, p[1] - h_ / 2, p[0] + w_ / 2, p[1] + h_ / 2).buffer(.05))
    for x_ in D["exh"]:
        if x_["to"] == "wall":
            poly(ax, x_["path"], color=EXH, lw=.9, ls=(0, (3, 1.5)), zorder=9.2); block.append(LineString(x_["path"]).buffer(.08))
            ax.add_patch(Circle(x_["cap"], .16, fc=EXH, ec=EXH, lw=.8, zorder=9.3)); block.append(Point(x_["cap"]).buffer(.2))
        else:                                                     # straight up to a roof cap: fan symbol only
            x_["cap"] = x_["a"]; ax.add_patch(Circle(x_["a"], .2, fc="white", ec=EXH, lw=.9, zorder=9.3))
            ax.plot([x_["a"][0] - .14, x_["a"][0] + .14], [x_["a"][1] - .14, x_["a"][1] + .14], color=EXH, lw=.6, zorder=9.31)
            ax.plot([x_["a"][0] - .14, x_["a"][0] + .14], [x_["a"][1] + .14, x_["a"][1] - .14], color=EXH, lw=.6, zorder=9.31); block.append(Point(x_["a"]).buffer(.25))
    for x_ in D["dry"]:
        if x_.get("ventless"):
            continue
        poly(ax, x_["path"], color=EXH, lw=1.2, zorder=9.2); ax.add_patch(Circle(x_["cap"], .16, fc=EXH, ec=EXH, zorder=9.3))
        block += [LineString(x_["path"]).buffer(.08), Point(x_["cap"]).buffer(.2)]
    for x_ in D["hood"]:
        if x_["ducted"]:
            poly(ax, x_["path"], color=EXH, lw=1.2, zorder=9.2); ax.add_patch(Circle(x_["cap"], .16, fc=EXH, ec=EXH, zorder=9.3)); block.append(Point(x_["cap"]).buffer(.2))
    for x_ in D["vent"]:
        poly(ax, x_["path"], color=PVC, lw=1.1, ls=(0, (5, 1.2, 1, 1.2)), zorder=9.1); block.append(LineString(x_["path"]).buffer(.08))
    for x_ in D["ls"]:                                            # drawn beside the vents it runs with
        ln = LineString(x_["path"]); off = ln.offset_curve(.22) if ln.length > 0 else ln
        x_["drawn"] = list(off.coords) if off.geom_type == "LineString" and not off.is_empty else x_["path"]
        poly(ax, x_["drawn"], color=LS, lw=1.0, ls=(0, (1, 1.5)), zorder=9.0); block.append(LineString(x_["drawn"]).buffer(.08))
    if "ls_main" in D:                                            # the three sets together, lower flat's ceiling to the wall sleeve
        pm = D["ls_main"]["path"]; poly(ax, pm, color=LS, lw=1.8, ls=(0, (1, 1.2)), zorder=9.0); block.append(LineString(pm).buffer(.1))
        ax.add_patch(Circle(pm[-1], .2, fc="white", ec=LS, lw=1.0, zorder=9.4)); block.append(Point(pm[-1]).buffer(.25))
    zoned = k in mq.ZONES
    for TS, lab in ((mr.TSTAT, "T1" if zoned else "T"), (mr.TSTAT2, "T2")):
        if fl in TS:
            x, y, n = TS[fl]; cx, cy = x + n[0] * .35, y + n[1] * .35
            ax.add_patch(Circle((cx, cy), .3, fc="white", ec=INK, lw=.7, zorder=9.6)); ax.text(cx, cy, lab, fontsize=3.3, ha="center", va="center", color=INK, fontweight="bold", zorder=9.7, gid="own")
            block.append(Point(cx, cy).buffer(.32))
    for dm in D.get("dampers", []):                               # motorized zone damper: circle with a blade
        x, y = dm["p"]; ax.add_patch(Circle((x, y), .26, fc="white", ec=SUP, lw=.8, zorder=9.8))
        ax.plot([x - .2, x + .2], [y - .2, y + .2], color=SUP, lw=.9, zorder=9.9); ax.add_patch(Circle((x, y), .05, fc=SUP, ec=SUP, zorder=9.9))
        block.append(Point(x, y).buffer(.3))
    byp = None
    if fl == 5 and zoned:                                         # bypass damper BP-C: supply plenum to the return, in the closet over the air handler
        fb = next(box(*f[1:5]) for f in L["fx"] if f[0] == "furnace"); byp = (fb.centroid.x, fb.bounds[1] + .38)
        ax.add_patch(Circle(byp, .24, fc="white", ec=SUP, lw=.8, zorder=9.8)); ax.text(byp[0], byp[1], "BP", fontsize=3.0, ha="center", va="center", color=SUP, fontweight="bold", zorder=9.9, gid="own")
        block.append(Point(byp).buffer(.28))
    for h in D["heater"]:
        (x, y), n = h["p"], h["n"]; r_ = box(x - .6 + n[0] * .1, y - .15 + n[1] * .15, x + .6 + n[0] * .1, y + .15 + n[1] * .15) if n[0] == 0 else box(x - .15 + n[0] * .15, y - .6, x + .15 + n[0] * .15, y + .6)
        patch(ax, r_, fc="#fde3c4", ec=EXH, lw=.7, zorder=9.5); block.append(r_)
    # labels
    P = Placer(fig, ax, fl, block)
    def lead_back(at_, a_, far, shape=None):
        """A label pushed away from what it names (a point, or a drawn shape: duct, air handler): a thin leader from its edge back, with a dot."""
        if not at_: return
        if shape is not None:
            if shape.distance(Point(at_)) <= far: return
            a_ = nearest_points(shape.buffer(-.06) if shape.area > .1 else shape, Point(at_))[0].coords[0]
        elif math.dist(at_, a_) <= far: return
        bb_ = P.bbox(ax.texts[-1]); e0 = LineString([at_, a_]).intersection(bb_.boundary); e0 = e0 if e0.geom_type == "Point" else Point(at_)
        ln_ = LineString([(e0.x, e0.y), a_])
        if any(ln_.intersects(o_) for o_ in P.soft if not o_.equals(bb_)): return       # never through other text
        ax.plot([e0.x, a_[0]], [e0.y, a_[1]], color=SUP, lw=.35, zorder=13.5); ax.add_patch(Circle(a_, .05, fc=SUP, ec="none", zorder=13.6))
        P.leaders.append(LineString([(e0.x, e0.y), a_]).buffer(.03))
    for rg in D["regs"]:
        a_ = (rg["p"][0] + rg["n"][0] * .9, rg["p"][1] + rg["n"][1] * .9)
        lead_back(P.label(a_, f"{rg['tag']} · {rg['cfm']:.0f} CFM", SUP, r0=.45), tuple(rg["p"]), 2.4)
    for rg in D["regs"]:                                          # size on the run: the longest straight piece
        pth = rg.get("path", [])
        if len(pth) < 2: continue
        sg = max(zip(pth[:-1], pth[1:]), key=lambda s_: math.dist(*s_))
        if math.dist(*sg) < 1.2: sg = (pth[-2], pth[-1])
        a_ = ((sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2)
        mech_ = unary_union([mr.room_shape(r_) for r_ in L["rooms"] if r_["kind"] == "mech" and not mr.room_shape(r_).contains(Point(a_))] or [Point(-99, -99)])
        lead_back(P.label(a_, f"{rg['d']}\" Ø", SUP, r0=.35, fs=3.3, avoid=mech_), a_, .6, shape=LineString(sg).buffer(rg["d"] / 24))      # pushed off its duct: a leader
    for rt in D["rets"]:
        P.label((rt["p"][0] + rt["n"][0] * 1.0, rt["p"][1] + rt["n"][1] * 1.0), f"{rt['name']} {rt['size']} wall · {rt['cfm']:.0f} CFM", RET, r0=.5)
        if len(rt["path"]) > 1 and LineString(rt["path"]).length > 1.5:
            sg = max(zip(rt["path"][:-1], rt["path"][1:]), key=lambda s_: math.dist(*s_))
            P.label(((sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2), "14 x 8 return", RET, r0=.7, fs=3.3)
    for j in D["jumps"]:
        if j["kind"] == "jump": P.label(j["path"][len(j["path"]) // 2], f"J {j['d']}\" Ø, wall grilles", RET, r0=.5)
        else: P.label(j["b"], f"TG {j['size']}" + (" over door" if j.get("over_door") else ""), RET, r0=.7)
    for x_ in D["exh"]:
        P.label(x_["cap"], {"wall": "EF 4\" wall cap", "eave": "EF 4\" up to roof cap", "roof": "EF 4\" roof cap"}[x_["to"]], EXH, r0=.45)
    for x_ in D["dry"]:
        if not x_.get("ventless"): P.label(x_["cap"], f"DV 4\" rigid, {x_['eq']:.0f} ft eq.", EXH, r0=.45)
    for x_ in D["hood"]: P.label(x_["cap"] if x_["ducted"] else x_["a"], "RH 6\" wall cap" if x_["ducted"] else "RH recirculating", EXH, r0=.45)
    for f in L["fx"]:
        if f[0] == "furnace":
            c_ = ((f[1] + f[3]) / 2, (f[2] + f[4]) / 2); lead_back(P.label(c_, f"AH-{k}", SUP, r0=.3), c_, .6, shape=box(*f[1:5]))
    for x_ in D["ls"]: P.label(x_.get("drawn", x_["path"])[-1], f"LS-{k}", LS, r0=.5)
    if "ls_main" in D: P.label(D["ls_main"]["path"][-1], "sleeve: LS-A, B, C out to the west pocket", LS, r0=.5)
    for h in D["heater"]: P.label(h["p"], "EWH 1,000 W", EXH, r0=.5)
    for dm in D.get("dampers", []): P.label(dm["p"], f"{dm['tag']} zone {dm['zone']}", SUP, r0=.5)
    if byp: P.label(byp, f"BP-C bypass {mq.bypass('C')['d']} in.", SUP, r0=.5)
    if fl != 6:
        t0 = mr.TRUNK[mr.SPACE[fl]][0]; seg = max(zip(t0[:-1], t0[1:]), key=lambda sg: math.dist(*sg))
        P.label(((seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2), f"Trunk {mr.TRUNK_SIZE} · {s['cfm']} CFM", SUP, r0=.9)
    else:
        P.label((7.0, 17.0), "Main-floor trunk below (M-103)", SUP, r0=.9)
    for r in L["rooms"]:
        if r["kind"] == "closet" or q.skip(r): continue
        t_ = f"{r['name'].split(' (')[0]}  {r['no']}"
        if not P.room_label(r, t_) and not (t_.startswith("Mechanical") and P.room_label(r, t_.replace("Mechanical", "Mech."))):
            print(f"   {number}: no room for the label of {r['no']}")
    # keynotes
    KN = keynotes(fl, D); placed = []
    for i, (txt, anchor, pref) in enumerate(KN):
        c = P.keynote(i + 1, anchor, pref) or P.keynote(i + 1, anchor, pref, reach=14.0)
        if c is None: print(f"   {number}: keynote {i + 1} found no clear spot")
    y = legend(bg, 10.6, 9.95) - .1
    bg.text(10.6, y, "KEYNOTES", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .2
    for i, kn in enumerate(KN):
        bg.text(10.68, y, str(i + 1), fontsize=5.4, color=SUP, fontweight="bold", va="center", ha="center")
        for j_, ln in enumerate(b.wrap(kn[0], 56)): bg.text(10.85, y - j_ * .12, ln, fontsize=5.2, color=INK, va="center")
        y -= .12 * len(b.wrap(kn[0], 56)) + .07
    bad = b.clarity(fig, ax, fl, bg); print(number, "text clashes:", len(bad)); [print("   ", m) for m in bad[:12]]
    L["dims"] = dims
    for pr in mr.layout(mr.SPACE[fl])["problems"]:
        if fl != 6: print("   layout:", pr)
    b.save(fig, number, pdf)


def keynotes(fl, D):
    """[(text, anchor point or None, preferred diamond spot or None)] for one level."""
    L = b.LV[fl]; k = FLAT_LEV[fl]
    fur = next((box(*f[1:5]) for f in L["fx"] if f[0] == "furnace"), None)
    ch = mr.CHASE[fl]; chc = ((ch[0] + ch[2]) / 2, (ch[1] + ch[3]) / 2)
    lsend = D["ls"][0].get("drawn", D["ls"][0]["path"])[-1] if D["ls"] else chc
    caps = [x_ for x_ in D["exh"] + D["dry"] if x_.get("to") == "wall"]
    if fl == 3:
        return [("Air handler AH-A (wall-mount, coil and 5 kW backup strips inside) in laundry / mechanical 105, on its sealed return box. The 14 x 8 trunk rises off its top into the ceiling and runs along the hall.", fur, None),
                ("All electric: no flues and no gas. The pipe wall between bath 1 and the laundry (2x6, the chase on this level) carries stack S, the feeders and the line sets only. The water heater is electric: no vent.", chc, None),
                (LS_NOTE[3], D["ls_main"]["path"][2] if "ls_main" in D else lsend, None),
                ("Ceilings here are low (6'-10\" to 7'-6\"): every duct goes in the joist space while the ceilings are open; no soffits. Check the joist direction first.", None, (7.0, 20.5)),
                ("Wall caps on the east wall (north end is below grade, south has the deck, west the neighbour): verify each is 12 in. above grade, 3 ft from windows, doors and the property line, and not blowing onto the stair.", caps[0]["cap"] if caps else None, None)]
    if fl == 4:
        dry = next((box(*f[1:5]) for f in L["fx"] if f[0] in ("dryer", "wdstack")), None); rng = next((box(*f[1:5]) for f in L["fx"] if f[0] == "range"), None)
        return [("Air handler AH-B against the closet's west wall, its front in line with the old cabinet's (30 in. service space out the doors). Two trunks: west up the hall; north along the bath 2 wall, then west into the living room.", fur, None),
                ("Stair hall 213 is the upper flat's: no duct can reach it without crossing this flat, so it gets a 1,000 W electric wall heater EWH on panel C.", D["heater"][0]["p"] if D["heater"] else None, None),
                (LS_NOTE[4], lsend, None),
                ("Dryer: ventless heat-pump dryer (owner, 20 Dec 2026): no dryer duct or wall cap. Its condensate hose drains to the washer's standpipe (P-102).", dry, None),
                ("Range hood recirculating: the only outside wall beside the range has the kitchen window within 3 ft.", rng, None),
                ("Pipes and vents from below rise in the new framed chase beside this closet (A-102 note 5).", chc, None)]
    if fl == 5:
        r1 = next(rt for rt in D["rets"] if rt["name"] == "R-C1")
        kit = next((rg for rg in D["regs"] if rg["room"] == "302"), None)
        fan = next((x_ for x_ in D["exh"] if x_["fl"] == 5), None)
        return [("Air handler AH-C (8 kW backup strips inside). The 14 x 8 trunk rises off its top into the attic floor framing; the same trunk feeds the attic floor registers (M-104).", fur, None),
                ("R-C1 high on the living-room wall, straight through into the return box under AH-C. R-C2 is in the attic stair hall (M-104).", r1["p"], None),
                (LS_NOTE[5], lsend, None),
                ("Bath fan: 4 in. duct to a small cap on the west wall (fine there; nothing big on that side). The dryer is ventless: no duct.", fan["cap"] if fan else None, None),
                ("Supply ducts stay under the attic rooms (inside the insulation). The kitchen's supply is a ceiling register (the pantry wall it was on is gone, owner 11 Dec 2026); its branch passes under the eave floor: R-8 insulated duct there.", kit["p"] if kit else None, (8.0, 10.0) if not kit else None),
                (f"Two zones, one air handler and one heat pump: MD-1 on this floor's trunk (zone 1, T1); MD-2 and MD-3 on the two attic ducts off the plenum (zone 2, T2 upstairs; M-104). All three 24 V, in this closet's ceiling. Bypass BP-C ({mq.bypass('C')['d']} in. barometric, about {mq.bypass('C')['cfm']} CFM) from the plenum to the return, in this closet: it takes the air the attic cannot when only T2 calls.", D["dampers"][0]["p"] if D.get("dampers") else None, None)]
    tg = next((j for j in D["jumps"] if j["kind"] == "wall"), None); r2 = next((rt for rt in D["rets"] if rt["name"] == "R-C2"), None)
    fan = next((x_ for x_ in D["exh"]), None)
    t2 = mr.TSTAT2.get(6)
    return [("Zone 2: the attic has its own thermostat T2. Its two ducts come straight off the air handler's plenum below (motorized dampers MD-2, MD-3 on M-103), run in the attic floor framing, then up an inside wall stack to each register.", Point(t2[0], t2[1] + .35).buffer(.34) if t2 else (12.0, 17.0), None),
            ("R-C2 high on the stair-hall wall at the top of the stair; stack down to the floor framing, duct to AH-C.", r2["p"] if r2 else None, None),
            ("Bath fans (circle): 4 in. insulated duct straight up through the roof slope to a roof cap with a damper.", fan["a"] if fan else None, None),
            ("TG: transfer grilles beside each bedroom door, high on the bedroom side, low on the hall side, in a lined stud bay (return path).", tg["a"] if tg else None, None)]


LEG = [("trunk", SUPF, "Supply trunk 14 x 8 in., to scale, in the joist space"), ("br", SUP, "Supply branch, round, to scale; size on the run"),
       ("reg", SUP, "Supply register HIGH ON THE WALL, top 6 in. below the\nceiling; arrow = throw (box with an X: ceiling register). M-003"),
       ("ret", RET, "Return filter grille in the wall, box behind; duct dashed"),
       ("tg", RET, "TG: transfer grilles through the wall (bedroom high,\nhall low); J: jump duct between two wall grilles"),
       ("exh", EXH, "Exhaust: bath fan EF (ceiling), range hood RH"),
       ("ls", LS, "Refrigerant line set, to the west pocket: M-202"), ("md", SUP, "MD: motorized zone damper (upper flat)"),
       ("T", INK, "Thermostat, 5 ft, inside wall; T1 / T2 upper flat zones")]


def legend(bg, x, y, fs=5.4, rh=.21):
    bg.text(x, y, "LEGEND", fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .22
    for k, col, t in LEG:
        if k == "trunk": bg.add_patch(Rectangle((x, y - .045), .34, .09, fc=SUPF, ec=SUP, lw=.4))
        elif k == "br": bg.add_patch(Rectangle((x, y - .025), .34, .05, fc="white", ec=SUP, lw=.5))
        elif k == "reg":
            bg.add_patch(Rectangle((x + .05, y + .03), .24, .05, fc="white", ec=SUP, lw=.6)); bg.plot([x + .05, x + .29], [y + .08, y + .08], color=INK, lw=1.2)
            bg.annotate("", xy=(x + .17, y - .1), xytext=(x + .17, y + .02), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=SUP, lw=.6))
        elif k == "ret":
            bg.add_patch(Rectangle((x + .05, y + .03), .24, .05, fc="white", ec=RET, lw=.7)); bg.plot([x + .05, x + .29], [y + .08, y + .08], color=INK, lw=1.2)
            bg.plot([x + .3, x + .5], [y, y], color=RET, lw=.6, ls=(0, (3, 1)))
        elif k == "tg": bg.add_patch(Rectangle((x + .06, y - .02), .22, .04, fc="white", ec=RET, lw=.6)); bg.add_patch(Rectangle((x + .06, y - .1), .22, .04, fc="white", ec=RET, lw=.6))
        elif k == "exh": bg.plot([x, x + .34], [y, y], color=EXH, lw=.9, ls=(0, (3, 1.5))); bg.add_patch(Circle((x + .34, y), .03, fc=EXH, ec=EXH))
        elif k == "vent": bg.plot([x, x + .34], [y, y], color=PVC, lw=1.1, ls=(0, (5, 1.2, 1, 1.2)))
        elif k == "ls": bg.plot([x, x + .34], [y, y], color=LS, lw=1.0, ls=(0, (1, 1.5)))
        elif k == "T": bg.add_patch(Circle((x + .17, y), .06, fc="white", ec=INK, lw=.6)); bg.text(x + .17, y, "T", fontsize=3.2, ha="center", va="center")
        elif k == "md": bg.add_patch(Circle((x + .17, y), .05, fc="white", ec=SUP, lw=.6)); bg.plot([x + .13, x + .21], [y - .04, y + .04], color=SUP, lw=.7)
        for i, ln in enumerate(t.split("\n")): bg.text(x + .55, y - i * .12, ln, fontsize=fs, color=INK, va="center")
        y -= rh + .12 * t.count("\n")
    return y


# ---------------------------------------------------------------------------------------------- M-001: notes and schedules
GEN = ["Scope: full gut; all heating, cooling, ductwork, exhaust and venting are new. Design intent to the IRC 2018 / IMC as adopted in West Virginia "
       "(confirm the edition Morgantown enforces), ACCA Manual J / S / D methods (simplified, written out on M-002 and M-003) and the equipment instructions.",
       "All electric, no gas (owner, 14 Dec 2026; tenants pay all utilities). One system per flat: a single-stage heat pump outdoors (R-32, Goodman GLZS4B) and a "
       "wall-mount air handler in the closet (Goodman AWST: coil, blower, backup heat strips and disconnect in one cabinet), on a sealed return box, supply out the top.",
       "Ducts: galvanised steel trunk 14 x 8 in. (one joist bay at 16 in. o.c.), rigid round branches (flex only for the last 5 ft, stretched tight), "
       "every joint sealed with mastic, balancing damper at every take-off. Every run is drawn to scale with its size. All ducts inside the heated space of the flat "
       "they serve; none cross another flat, the chase, a stair opening or a panel's dedicated space. The attic is fed from the upper flat's main-floor trunk.",
       "Supply registers: HIGH ON INSIDE WALLS, top 6 in. below the ceiling, blades set to throw across the room toward the outside wall (detail 1, M-501). "
       "Fed by a boot down through the top plate; attic: a wall stack up from the floor framing (detail 2). None in ceilings, floors, outside walls, "
       "walls between flats or chase walls. Tags, sizes and CFM: schedule M-003.",
       "Returns: filter grilles in walls (14 in. wide, one stud bay) with a sealed box behind in a closet, the mechanical room or a thick wall (detail 3). "
       "Upper flat: R-C1 in the living-room wall straight into AH-C's return box; R-C2 high in the attic stair hall. Bedrooms: transfer grilles beside or over the "
       "door (detail 4); lower flat: jump ducts between two wall grilles. Attic baths: no supply, air from the bedroom under a 3/4 in. door undercut.",
       "Ventilation (IRC M1505.4 / ASHRAE 62.2): the bath fans (in the ceiling) run continuously at low speed to meet the whole-house rate on M-003, "
       "boosting to 80 CFM on the humidity sensor or timer. Each fan ducted in 4 in. smooth duct to its own cap with a back-draft damper.",
       "Outside caps (IRC M1504.3, M1502.3): 3 ft or more from property lines and from windows and doors; 12 in. above grade; not blowing onto the east stair or a walkway. West wall: small caps are fine; nothing large goes on that "
       "side. The lower flat's north end is below grade. Caps are drawn where these rules allow: verify on site before cutting (detail 5).",
       "Dryers (owner, 20 Dec 2026): all three are VENTLESS heat-pump dryers (LG DLHC5502W, 27 in., 240 V; stacked on the washer with kit KSTK4 where the "
       "laundry is stacked): no dryer duct, wall cap or booster fan anywhere. Each dryer's condensate drains by its hose to the washer's standpipe in the "
       "same washer box (P sheets); clean its lint filters as the maker says. Range hoods: "
       "ducted in 6 in. metal in the upper flat; recirculating in the lower (inside wall) and middle (window within 3 ft) flats; 300 CFM or less.",
       "No flues or roof terminations: nothing burns fuel. Coil condensate to the funnel drain FD (lower flat by gravity, middle and upper by a pump; overflow "
       "switch in the coil pan; P sheets). Below the balance point (M-002) the strips add heat as the second stage; in a defrost (a few minutes) they come on so "
       "no cold air blows; EMERGENCY HEAT on the thermostat runs the strips alone if the outdoor unit fails.",
       "Insulation (standard, owner 14 Dec 2026): 2x4 walls R-15 batts, air-sealed; attic flat ceiling and eave floors R-49 blown or batts; attic slopes vented: "
       "1 in. baffle under the deck, R-30 high-density batts (R-30C, 8-1/4 in.; rafters furred to 9-1/4 in. where shallower), soffit and ridge vents; knee walls R-15 batts, taped "
       "sheathing on the eave side as the air barrier. Upper flat: TWO ZONES on its one air handler and one heat pump: zone 1 main floor "
       "(thermostat T1), zone 2 attic (thermostat T2); a 2-zone panel for a heat pump with backup heat (e.g. Honeywell HZ322) runs the heat pump, and the strips "
       "when a zone needs them, when either zone calls. The blower moves its full air, "
       "so when only the attic calls, what its ducts cannot take returns through BYPASS damper BP-C (barometric, set to open at the attic-only pressure, "
       "supply plenum to the return in closet 307); the panel's leaving-air sensor stops the compressor before the coil freezes (cooling) or the supply air gets too hot (heating). Dampers MD-1 to MD-3: "
       "24 V, the type the panel's maker lists, at the plenum in the closet ceiling, reachable for service and checked at each yearly service.",
       "Heat pumps: three top-discharge units, each on an 18 in. snow stand on its level pad (long cold snaps: snow and defrost ice stay off the coil), in the open pocket west of the deck (M-201), HP-A, HP-B, HP-C, each the AHRI-matched pair "
       "of its air handler. Line sets: insulated copper from each air handler, down the chase, across the lower flat's "
       "ceiling to one sealed sleeve in 390's south wall, then in a UV-rated cover to the units; sizes and lengths on M-202. Firestop at every floor.",
       "Thermostats: heat pump type (auxiliary and emergency heat), programmable, one per flat (two upstairs, on the zone panel), 5 ft up on an inside wall, 2 ft "
       "from grilles, away from sun, the kitchen and door swings. Start-up: registers to M-003 CFM (balancing report); check the charge, strip amps, temperature rise.",
       "Window film (owner): Gila Heat Control Light or equal (57 % solar rejection) inside the upper flat's east and south windows; its cooling sizing counts on it."]


def exhaust_rows():
    """One row per fan, dryer and hood, from the plan layout."""
    rows = []; vent = {k: math.ceil(SYS[k]["vent"] / q.FLATS[k]["baths"]) for k in SYS}
    side = lambda fl, p: mr.side(np.array(p) - np.array(nearest_points(q.outline(fl).buffer(-1.0).exterior, Point(p))[0].coords[0]))
    for sp in (3, 4, 5):
        D = mr.layout(sp)
        for i, x_ in enumerate(sorted(D["exh"], key=lambda x_: (x_["fl"], x_["room"]))):
            k = FLAT_LEV[x_["fl"]]; Ld = sum(math.dist(a, c) for a, c in zip(x_["path"][:-1], x_["path"][1:]))
            cap = {"wall": f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap", "eave": "roof cap via the eave space", "roof": "roof cap above"}[x_["to"]]
            rows.append([f"EF-{k}{i + 1}", f"{k}: bath {x_['room']}", "Fan / LED light combo, DC, mid-ceiling", f"80 boost / {vent[k]:.0f} continuous",
                         f"4 in. smooth, about {Ld:.0f} ft" if x_["to"] == "wall" else "4 in. insulated, straight up", cap, "humidity sensor + timer"])
        for x_ in D["dry"]:
            k = FLAT_LEV[x_["fl"]]
            if x_.get("ventless"): continue                                  # owner, 20 Dec 2026: ventless heat-pump dryers, no exhaust (M-001 note)
            else:
                rows.append([f"DV-{k}", f"{k}: laundry", "Dryer exhaust (dryer per owner)", "per dryer", (f"4 in. rigid, {x_['len']:.0f} ft run, {x_['eq']:.0f} ft eq." if x_['len'] >= .5 else f"4 in. rigid, side-vent dryer straight out the wall, {x_['eq']:.0f} ft eq."),
                             f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap", "-"])
        for x_ in D["hood"]:
            k = FLAT_LEV[x_["fl"]]
            rows.append([f"RH-{k}", f"{k}: kitchen", "Microwave-hood, 300 CFM max (E: circuit MW)", "300 max", "6 in. metal, short" if x_["ducted"] else "recirculating, charcoal filter",
                         (f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap") if x_["ducted"] else "-", "on the unit"])
    return rows


def notes_sheet(pdf):
    notes = [("Read with", ["M-002 heating and cooling loads, M-003 air", "distribution and outdoor units, M-101 to", "M-104 plans. Electrical: E sheets;", "condensate: P sheets."]),
             ("Check on site", ["Before the heat pump pads: the lot line,", "the city's rule for units near a side", "lot line, and the deck's west end", "(M-201). Sizes final unless M-002 changes."])]
    fig, bg, _ = b.bsheet("M-001", "Mechanical notes and schedules", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "MECHANICAL GENERAL NOTES, EQUIPMENT AND FAN SCHEDULES", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.95
    for i, t in enumerate(GEN):
        bg.text(.55, y, f"{i + 1}.", fontsize=5.8, color=INK, va="center", fontweight="bold")
        for j, ln in enumerate(b.wrap(t, 190)): bg.text(.8, y - j * .13, ln, fontsize=5.6, color=INK, va="center")
        y -= .13 * len(b.wrap(t, 190)) + .045
    y -= .1
    bg.text(.5, y, "EQUIPMENT SCHEDULE", fontsize=7, fontweight="bold", color=INK, va="center"); y -= .2
    rows = [["Tag", "Serves", "Equipment", "Capacity", "Airflow", "Electrical (verify nameplate)", "Location"]]; BYP = mq.bypass("C")
    for k, s in SYS.items():
        mca, mocp = mq.AC_ELEC[s["tons"]]; ah = s["ah"]; loc = {"A": "laundry / mech. 105", "B": "mech. closet 208", "C": "mech. closet 307"}[k]
        rows += [[f"AH-{k}", q.FLATS[k]["name"].split(" (")[0], f"Air handler, wall-mount, coil + {ah['kw']} kW backup strips + disconnect, 20-1/4 W x 16-1/8 D x 36 H in. (Goodman {ah['model']})",
                  f"{s['tons']:g} ton; strips {ah['kw']} kW = {ah['kw'] * 3412:,} Btu/h", f"{s['cfm']} CFM", f"240 V, MCA {ah['mca']:g} A, max. {ah['mop']} A breaker", loc],
                 [f"HP-{k}", "", f"Heat pump, single stage, R-32, top discharge, 29 x 29 x 32-1/2 in. (Goodman {s['hp']['model']}); defrost: strips on", f"{s['tons']:g} ton", "", f"240 V, MCA {mca:g} A, max. {mocp} A breaker", "west pocket, M-201"]]
    rows += [["EWH-1", "Upper flat stair hall 213", "Electric wall heater with built-in thermostat", "1,000 W", "", "240 V, 4.2 A, panel C", "stair hall 213 wall"],
             ["ZP-C, BP-C", "Upper flat", f"Zone panel for a heat pump + backup heat, leaving-air sensor (e.g. Honeywell HZ322); bypass {BYP['d']} in. barometric to return", "2 zones",
              f"bypass {BYP['cfm']} CFM", "24 V from AH-C", "on AH-C, mech. 307"],
             ["MD-1..3", "Upper flat", "Motorized dampers, 24 V, the type ZP-C's maker lists: MD-1 14 x 8 trunk (zone 1); MD-2, MD-3 8 in. round (zone 2)", "", "", "24 V from ZP-C", "mech. 307 ceiling"],
             ["T", "Each flat", "Heat pump thermostats (heat pump + auxiliary heat, emergency heat): T-A hall, T-B; upper flat T1 main-floor hall, T2 attic stair hall", "", "", "thermostat cable", "M-101 to M-104"]]
    y = table(bg, .5, y, [.6, 1.1, 4.75, 1.45, .7, 1.75, 1.05], rows, fs=4.8, rh=.138) - .18
    bg.text(.5, y, "FAN AND HOOD SCHEDULE (from the plans; dryers ventless: none)", fontsize=7, fontweight="bold", color=INK, va="center"); y -= .2
    rows = [["Tag", "Flat: room", "Type", "Airflow CFM", "Duct", "Outside", "Control"]] + exhaust_rows()
    table(bg, .5, y, [.6, 1.25, 2.85, 1.25, 2.1, 1.65, 1.3], rows, fs=4.8, rh=.138)
    bad = b.clarity(fig, None, None, bg); print("M-001 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "M-001", pdf)


# ---------------------------------------------------------------------------------------------- M-002: loads
def loads_sheet(pdf):
    notes = [("Method", ["ACCA Manual J method, simplified and", "written out room by room:", "Heat loss = U x A x (70 - 9 F) per surface", "  + infiltration + ventilation.",
                         "Heat gain = U x A x CLTD per surface", "  + glass A x SHGC x solar factor", "  + people, lights, appliances", "  + infiltration + ventilation.",
                         "Infiltration and ventilation shared by", "the rooms' outside wall area."]),
             ("Confirm", ["Design temperatures from NOAA data for", "Morgantown: check Manual J Table 1A.", "Window count from the scan; heights", "assumed. Insulation: standard, below.",
                          "If the windows are replaced or the", "insulation differs, rebuild: the sheets", "follow automatically."])]
    fig, bg, _ = b.bsheet("M-002", "Heating and cooling loads", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "HEATING AND COOLING LOADS · room by room · Manual J method", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.98
    cond = [["Design conditions", "Value"], ["Location, climate zone", f"{mq.DES['place']}, zone {mq.DES['zone']}"], ["Winter: outdoor / indoor", f"{mq.DES['t_out_h']} F / {mq.DES['t_in_h']} F (dT {mq.DTH} F)"],
            ["Summer: outdoor / indoor", f"{mq.DES['t_out_c']} F / {mq.DES['t_in_c']} F at 50 % RH (dT {mq.DTC} F)"], ["Moisture difference", f"{mq.DES['gr']} grains per lb"],
            ["Infiltration (after air sealing)", f"{mq.ACH_H} ACH winter, {mq.ACH_C} ACH summer"], ["People", "1 per bedroom + 1; 230 Btu/h sensible, 200 latent"]]
    table(bg, .5, y, [1.6, 2.4], cond, fs=5.0, rh=.15)
    env = [["Standard insulation after the gut", "U", "CLTD"], ["2x4 walls, R-15 batts, air-sealed", f"{mq.U['wall']}", f"{mq.CLTD['wall']}"], ["Lower flat stone walls + 2x4 R-15", f"{mq.U['stone']}", f"{mq.CLTD['stone']}"],
           [f"Windows kept, double pane (SHGC {mq.SHGC})", f"{mq.U['window']}", "dT + sun"], ["Attic slopes, vented, R-30C batts", f"{mq.U['roof']}", f"{mq.CLTD['roof']}"],
           ["Attic knee walls, R-15 batts", f"{mq.U['knee']}", f"{mq.CLTD['knee']}"], ["Ceilings under eaves, R-49", f"{mq.U['ceil']}", f"{mq.CLTD['ceil']}"], ["Lower flat floor on earth, per ft", f"F {mq.F_SLAB}", "-"]]
    table(bg, 4.7, y, [1.9, .45, .55], env, fs=5.0, rh=.15)
    sol = [["Sun", "N", "NE", "E", "SE", "S", "SW", "W", "NW"], ["Btu/h sf"] + [f"{mq.SOLAR[k_]}" for k_ in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")]]
    table(bg, 7.85, y, [.55] + [.32] * 8, sol, fs=5.0, rh=.15)
    y = 8.7
    hdr = ["Room", "Area", "Walls sf", "Glass sf", "Roof/ceil sf", "Heat: surfaces", "+ air", "= Heat Btu/h", "Cool: surfaces", "+ inside", "+ air", "= Cool Btu/h", "CFM"]
    wid = [1.75, .38, .5, .5, .58, .72, .5, .72, .72, .55, .45, .72, .4]
    for k, s in SYS.items():
        rows = [hdr]
        for x in s["rooms"]:
            r = x["r"]; wa = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith(("Wall", "Knee"))); ga = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith("Window"))
            ca = sum(float(rw[1].split()[0]) for rw in x["rows"] if rw[0].startswith(("Ceiling",)))
            hs = sum(rw[3] for rw in x["rows"]); cs = sum(rw[4] for rw in x["rows"])
            if x["H"] < 1 and x["C"] < 60 and "cfm" not in x: continue          # (a room the system serves is always listed)
            rows.append([f"{r['no']} {r['name'].split(' (')[0]}", f"{x['A']:.0f}", f"{wa:.0f}", f"{ga:.0f}", f"{ca:.0f}", f"{hs:,.0f}", f"{x['inf_h'] + x['vent_h']:,.0f}", f"{x['H']:,.0f}",
                         f"{cs:,.0f}", f"{x['int']:,.0f}", f"{x['inf_c'] + x['vent_c']:,.0f}", f"{x['C']:,.0f}",
                         "heater" if (x['fl'], r['no']) == mq.STAIR_HEATER else (f"via {x['via']}" if "via" in x else f"{x.get('cfm', '-')}")])
        rows.append(["Latent (moisture)", "", "", "", "", "", "", "", "", f"{mq.PEOPLE_L * s['npeople']:,}", f"{s['lat'] - mq.PEOPLE_L * s['npeople']:,.0f}", f"{s['lat']:,.0f}", ""])
        rows.append([f"TOTAL SYSTEM {k}", "", "", "", "", "", "", f"{s['H']:,.0f}", "", "", "", f"{s['Ct']:,.0f}", f"{s['cfm']}"])
        bg.text(.5, y, f"SYSTEM {k} · {q.FLATS[k]['name'].upper()} · infiltration {s['inf_h']:.0f} / {s['inf_c']:.0f} CFM, ventilation {s['vent']:.0f} CFM", fontsize=6.0, fontweight="bold", color=INK, va="center")
        y = table(bg, .5, y - .1, wid, rows, fs=4.7, rh=.132) - .22
    # sizing results, right column
    x0 = 9.1; yy = 8.7
    bg.text(x0, yy, "EQUIPMENT SIZING (Manual S)", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .2
    for k, s in SYS.items():
        lines = [f"System {k}: heat loss {s['H']:,.0f} Btu/h; backup strips {s['kw']} kW = {s['kw'] * 3412:,} Btu/h ({s['ah']['model']}).",
                 f"  Strips alone carry the design loss ({s['kw'] * 3412 / s['H'] * 100:.0f} %); heat pump balance point about {mq.balance(s):.0f} F.",
                 f"Cooling {s['Cs']:,.0f} sensible + {s['lat']:,.0f} latent = {s['Ct']:,.0f} Btu/h ({s['Ct'] / 12000:.2f} ton).",
                 (f"  {s['tons']:g} ton: the design load is {s['Ct'] / (s['tons'] * 12000) * 100:.0f} % of it; sized up for 105 F (below)." if s['tons'] > s['tons_min'] else
                  f"  {s['tons']:g} ton {'(smallest ducted size made)' if s['tons'] > s['tons_calc'] else ''}".rstrip()),
                 f"Blower {s['cfm']} CFM = {s['cfm'] / s['tons']:.0f} CFM per ton{' (the most the 14 x 8 trunk takes)' if s['cfm'] < 400 * s['tons'] else ''} (AWST {mq.AH_CFM[0]}-{mq.AH_CFM[1]}); rooms get it",
                 "  in proportion to the larger of their heat and cool shares (Manual D)."]
        for ln in lines: bg.text(x0, yy, ln, fontsize=5.0, color=INK, va="center"); yy -= .13
        yy -= .1
    yy -= .05
    bg.text(x0, yy, "WORKED EXAMPLE", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .2
    x, _k = room_rec(5, "303")
    bg.text(x0, yy, f"303 Bedroom 3 (upper flat), {x['A']:.0f} sf, ceiling {x['hgt']:.1f} ft", fontsize=5.0, color=INK, va="center"); yy -= .14
    for rw in x["rows"]:
        bg.text(x0, yy, f"{rw[0]}: {rw[1]} x U {rw[2]} -> heat {rw[3]:,.0f}, cool {rw[4]:,.0f}", fontsize=4.9, color=INK, va="center"); yy -= .125
    bg.text(x0, yy, f"Air (infiltration + ventilation share): heat {x['inf_h'] + x['vent_h']:,.0f}, cool {x['inf_c'] + x['vent_c']:,.0f}", fontsize=4.9, color=INK, va="center"); yy -= .125
    bg.text(x0, yy, f"Inside: person 230 + lights + computer = {x['int']:,.0f}", fontsize=4.9, color=INK, va="center"); yy -= .125
    bg.text(x0, yy, f"Totals: heat {x['H']:,.0f} Btu/h, cool {x['C']:,.0f} Btu/h -> {x['cfm']} CFM", fontsize=5.0, color=INK, va="center", fontweight="bold"); yy -= .3
    E = mq.EXTREME
    bg.text(x0, yy, f"CHECK AT LAST YEAR'S EXTREMES ({E['t_out_h']} F AND {E['t_out_c']} F)", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .13
    rows = [["System", f"Loss at {E['t_out_h']} F", "Strips", "+ HP (est.)", "Strips alone", f"Cool at {E['t_out_c']} F", "HP (est.)", "Cool"]]
    for k, s in SYS.items():
        X = s["ext"]; cap = mq.CAP_105 * s["tons"] * 12000; st_ = s["kw"] * 3412; hp_ = mq.hp_cap(s["tons"], E["t_out_h"])
        rows.append([k, f"{X['H']:,.0f}", f"{st_:,.0f}", f"{hp_:,.0f}", "holds 70 F" if st_ >= X["H"] else f"{st_ / X['H'] * 100:.0f} %",
                     f"{X['Ct']:,.0f}", f"{cap:,.0f}", "holds 75 F" if cap >= X["Ct"] else f"{cap / X['Ct'] * 100:.0f} %: +2 F"])
    yy = table(bg, x0, yy, [.38, .56, .5, .52, .52, .6, .52, .6], rows, fs=4.6, rh=.14) - .1
    wk = [k for k in SYS if SYS[k]["kw"] * 3412 < SYS[k]["ext"]["H"]]
    alone = "; ".join(f"{k}: strips alone {SYS[k]['kw'] * 3412 / SYS[k]['ext']['H'] * 100:.0f} %, the rest only if the heat pump still runs (10 kW strips would hold it)" for k in wk) or "the strips alone hold it in every flat"
    for t in ["Same model with the outdoor temperatures moved: walls and roof +18 F, moisture 40 grains. Manual J sizes to the 1 % values",
              "(9 F / 87 F); sizing to the record would make units that short-cycle and leave the air damp. Heat pumps checked",
              f"to give 90 % at {E['t_out_c']} F ({mq.CAP_105:.0%} of rating assumed). The heat pump at {E['t_out_h']} F is a straight-line guess",
              f"(it may stop): {alone}."]:
        bg.text(x0, yy, t, fontsize=4.9, color=INK, va="center"); yy -= .125
    yy -= .15
    bg.text(x0, yy, "UPPER FLAT: WHY TWO ZONES (main floor and attic, one air handler and one heat pump)", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .13
    rows = [["Outdoor", "One thermostat downstairs: attic", "Two zones: attic"]]
    for dout, nm in ((-7, "80 F, sunny"), (0, "87 F (design)"), (18, "105 F")):
        rows.append([nm, f"{mq.top_floor('C', None, dout):.1f} F with the main floor at 75 F", "held at its own setting"])
    yy = table(bg, x0, yy, [.9, 2.0, 1.3], rows, fs=4.8, rh=.14) - .1
    for t in ["Standard insulation (owner): vented slopes R-30C batts, knee walls R-15. The attic is under the roof",
              "and its loads move differently from the main floor's; with its own thermostat T2 and dampers it gets air when it needs it.",
              "Zone 2 alone must take the equipment's lowest airflow (about 300 CFM): its two registers and ducts are sized for 150 each."]:
        bg.text(x0, yy, t, fontsize=4.9, color=INK, va="center"); yy -= .125
    bad = b.clarity(fig, None, None, bg); print("M-002 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "M-002", pdf)


# ---------------------------------------------------------------------------------------------- M-003: air distribution, outdoor units, venting
def dist_sheet(pdf):
    notes = [("Air distribution", ["Room CFM from M-002. Registers sized", "for about 500 fpm; branches at about", "0.08 in. per 100 ft. Jump ducts at", "400 fpm or less. Filter returns at",
                                   "300 fpm or less through the filter."]),
             ("Outdoor units", ["Three top-discharge heat pumps in the", "open pocket west of the deck: M-201.", "Line set routes and lengths: M-202."])]
    fig, bg, _ = b.bsheet("M-003", "Air distribution, outdoor units and venting", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "AIR DISTRIBUTION SCHEDULE, OUTDOOR UNITS AND VENTING", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.98; wid = [.42, 1.25, .36, .45, .78, .48, .92, .4]
    xx = .5
    for k, s in SYS.items():
        D = mr.layout(mr.SPACE[{"A": 3, "B": 4, "C": 5}[k]])
        rows = [["Tag", "Room", "CFM", "Zone", "Register", "Duct", "Fed by", "Throw"]]
        for rg in sorted(D["regs"], key=lambda rg: int(rg["tag"].split(k)[1])):
            r = mr.room_of(rg["fl"], rg["room"]); nm = f"{r['no']} {r['name'].split(' (')[0]}"[:20] + (f" (from {rg['host']})" if rg.get("host") else "")
            cl_ = rg.get("kind") == "ceil"
            rows.append([rg["tag"], nm, f"{rg['cfm']:.0f}", {1: "1", 2: "2 (MD)"}.get(rg.get("zone"), ""), f"{rg['g']} " + ("ceiling" if cl_ else "high wall"), f"{rg['d']} in. Ø",
                         "ceiling boot" if cl_ else ("stack " if rg["fl"] == 6 else "boot ") + rg["stack"].replace(" ", ""), "4-way" if cl_ else f"{rg['throw']:.0f} ft"])
        for x in s["rooms"]:
            if "via" in x and x["r"]["kind"] == "bath":
                rows.append(["-", f"{x['r']['no']} {x['r']['name'].split(' (')[0]}", "-", "", "none: door undercut", "", "air from bedroom", ""])
        for rt in D["rets"]:
            rows.append([rt["name"], f"{rt['room']} return, wall", f"{rt['cfm']:.0f}", "", f"{rt['size']} filter", "14 x 8", "box in wall / closet", ""])
        for j in D["jumps"]:
            rows.append(["TG" if j["kind"] == "wall" else "J", f"{j['room']} to hall", f"{j['cfm']:.0f}", "", f"{j.get('size', '14x6')} x 2" if j["kind"] == "wall" else "14x6 x 2",
                         f"{j['d']} in. Ø" if j["kind"] == "jump" else "", "over door" if j.get("over_door") else ("lined stud bay" if j["kind"] == "wall" else "ceiling duct"), ""])
        vel = s["cfm"] / (14 * 8 / 144)
        bg.text(xx, y, f"SYSTEM {k} · {s['cfm']} CFM · trunk {mr.TRUNK_SIZE} in. ({vel:.0f} fpm)", fontsize=6.0, fontweight="bold", color=INK, va="center")
        y = table(bg, xx, y - .1, wid, rows, fs=4.6, rh=.128) - .2
    bg.text(xx, y, "Registers: high on an inside wall, top 6 in. below the ceiling, face blades set to throw across the room. Tags as on the plans.", fontsize=4.9, color=GREY, va="center"); y -= .14
    bg.text(xx, y, "Upper flat zones: 1 main floor (T1, MD-1 on the trunk), 2 attic (T2, MD-2 and MD-3 on its own ducts from the plenum).", fontsize=4.9, color=GREY, va="center"); y -= .22
    # ventilation
    bg.text(.5, y, "WHOLE-HOUSE VENTILATION (ASHRAE 62.2: 0.03 x floor area + 7.5 x (bedrooms + 1); more than IRC M1505.4.3 asks)", fontsize=6.0, fontweight="bold", color=INK, va="center"); y -= .12
    rows = [["Flat", "Floor sf", "Bedrooms", "Required CFM", "Provided by"]] + [[k, f"{q.AREA[k]:,}", f"{q.FLATS[k]['beds']}", f"{0.03 * q.AREA[k]:.1f} + {7.5 * (q.FLATS[k]['beds'] + 1):.1f} = {SYS[k]['vent']:.1f}",
                                                                              f"{q.FLATS[k]['baths']} bath fans on continuous low, {math.ceil(SYS[k]['vent'] / q.FLATS[k]['baths'])} CFM each (rounded up)"] for k in SYS]
    table(bg, .5, y, [.35, .55, .55, 1.3, 2.4], rows, fs=4.8, rh=.14)
    # outdoor units: M-201, line sets M-202
    x0 = 6.0; yy = 9.98; Ls = lineset_lengths()
    bg.text(x0, yy, "OUTDOOR UNITS", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= .16
    for t in ["Three top-discharge heat pumps (R-32, Goodman GLZS4B, 29 x 29 x 32-1/2 in.), 1.5-2 ton, on level pads in the open pocket west of",
              "the deck, between 390 and 441: positions, pads, clearances and shutoffs on M-201. Each the AHRI-matched pair of its air handler.",
              f"Line sets: from each air handler into the chase, down to the lower flat's ceiling, to one sleeve in 390's south wall: M-202. Factory charge: {mq.HP_CHARGE_FT} ft."]:
        bg.text(x0, yy, t, fontsize=5.0, color=INK, va="center"); yy -= .13
    yy -= .1
    route = {"A": "AH-A, lower flat ceiling, sleeve, pocket", "B": "AH-B, chase down 1 floor, lower flat ceiling, sleeve", "C": "AH-C, chase down 2 floors, lower flat ceiling, sleeve"}
    rows = [["Line set", "Liquid", "Suction (insulated)", "Route", "Length"]] + [[f"LS-{k}", mq.LINESET[SYS[k]['tons']][0], mq.LINESET[SYS[k]['tons']][1], route[k], f"about {Ls[k]['total']:.0f} ft"] for k in SYS]
    yy = table(bg, x0, yy, [.6, .45, .9, 2.4, .5], rows, fs=4.8, rh=.14) - .25
    # venting riser in the chase
    bg.text(x0, yy, "OLD CHIMNEY CHASE: WHAT RUNS IN IT (schematic)", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= .2
    items = [("Drain and vent stack S, 3 in. (plumbing)", PVC), ("Feeders B and C (electrical, E-004)", INK),
             ("Line sets LS-B and LS-C, down to the lower flat (M-202)", LS), ("No flues: all electric, nothing to the roof but stack S", GREY)]
    for t, col in items:
        bg.add_patch(Rectangle((x0, yy - .05), .14, .1, fc=col, ec=col)); bg.text(x0 + .22, yy, t, fontsize=5.0, color=INK, va="center"); yy -= .14
    bg.text(x0, yy - .05, "Chase 12 x 26 in. clear in line: the stack, feeders and line sets, 2 to 3 across; one listed firestop per floor. Lower level: the", fontsize=5.0, color=GREY, va="center")
    bg.text(x0, yy - .19, "2x6 pipe wall between bath 1 and the laundry. The attic is fed in its floor framing: no ducts in the chase.", fontsize=5.0, color=GREY, va="center")
    bad = b.clarity(fig, None, None, bg); print("M-003 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "M-003", pdf)


# ---------------------------------------------------------------------------------------------- M-501: details and 3D views
def _det(bg, x0, y0, sc):
    """Local drawing helpers for a section detail: u, v in feet from the detail origin, sc inches per foot."""
    T = lambda u, v: (x0 + u * sc, y0 + v * sc)
    def rect(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = T(u0, v0), T(u1, v1); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, **kw))
    def line(pts, **kw):
        bg.plot([T(*p)[0] for p in pts], [T(*p)[1] for p in pts], **kw)
    def note(u, v, txt, to=None, ha="left", fs=4.6):
        x, y = T(u, v); bg.text(x, y, txt, fontsize=fs, color=INK, ha=ha, va="center", linespacing=1.15)
        if to: tx, ty = T(*to); bg.plot([x - .02 if ha == "right" else x + (-.03), tx], [y, ty], color=GREY, lw=.35)
    def arrow(p, q_, col):
        bg.annotate("", xy=T(*q_), xytext=T(*p), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=col, lw=.7))
    return T, rect, line, note, arrow


def _joists(rect, line, u0, u1, v0, dep=.77):
    rect(u0, v0, u1, v0 + dep, fc="#f1e7d6", ec="#8a6a3a", lw=.4)
    line([(u0, v0), (u1, v0)], color=INK, lw=.9)


def _wall(rect, line, v0, v1, u0=0.0, t=.38):
    rect(u0, v0, u0 + t, v1, fc="#eef0f2", ec="#4a4f57", lw=.5)
    for u in (u0 + .04, u0 + t - .04): line([(u, v0), (u, v1)], color="#9aa1a9", lw=.3)


def _callout(bg, T, u, v, n, to):
    """Numbered circle at (u, v) with a leader to the part it names; the number matches the notes beside the detail."""
    x, y = T(u, v); tx, ty = T(*to); d = math.hypot(tx - x, ty - y)
    if d > .08: bg.plot([x + (tx - x) * .07 / d, tx], [y + (ty - y) * .07 / d, ty], color=GREY, lw=.4, zorder=4)
    bg.add_patch(Circle((tx, ty), .018, fc=GREY, ec="none", zorder=4))
    bg.add_patch(Circle((x, y), .065, fc="white", ec=INK, lw=.6, zorder=5))
    bg.text(x, y, str(n), fontsize=4.6, fontweight="bold", color=INK, ha="center", va="center", zorder=6)


def _numnotes(bg, x, y, items, w=44, fs=4.5):
    for n, t in items:
        lines = b.wrap(t, w)
        if n:
            bg.add_patch(Circle((x + .06, y), .055, fc="white", ec=INK, lw=.5)); bg.text(x + .06, y, str(n), fontsize=4.0, fontweight="bold", ha="center", va="center", color=INK)
        for j, ln in enumerate(lines): bg.text(x + .17, y - j * .115, ln, fontsize=fs, color=INK, va="center", fontweight="normal" if n else "bold")
        y -= .115 * len(lines) + .06
    return y


def _inset(bg, x, yt, title, w=8.5, h=8.0, s=.15, door=None, ceil=True):
    """'What you see in the room': the finished wall, face on. Returns E(u, z) -> inches."""
    bg.text(x, yt, title, fontsize=4.8, fontweight="bold", color=INK, va="center")
    y0 = yt - .14 - h * s; E = lambda u, z: (x + u * s, y0 + z * s)
    bg.add_patch(Rectangle(E(0, 0), w * s, h * s, fc="#f7f5f0", ec="none"))
    bg.plot([E(0, h)[0], E(w, h)[0]], [E(0, h)[1]] * 2, color=INK, lw=.9 if ceil else .4)
    bg.plot([E(0, 0)[0], E(w, 0)[0]], [E(0, 0)[1]] * 2, color=INK, lw=.9)
    bg.add_patch(Rectangle(E(0, 0), w * s, .3 * s, fc="#e3ddd0", ec="none"))
    if door is not None:
        u0, dw = door; bg.add_patch(Rectangle(E(u0, 0), dw * s, 6.67 * s, fc="#efe4d4", ec="#8a6a3a", lw=.5))
        bg.add_patch(Circle(E(u0 + dw - .35, 3.0), .02, fc="#8a6a3a", ec="none"))
    return E


def _grille(bg, E, u0, z0, w, h, col, n=4):
    (a_, b_), (c_, d_) = E(u0, z0), E(u0 + w, z0 + h)
    bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, fc="white", ec=col, lw=.7, zorder=3))
    for k_ in range(1, n): bg.plot([a_ + .01, c_ - .01], [b_ + (d_ - b_) * k_ / n] * 2, color=col, lw=.3, zorder=3)


def details_sheet(pdf):
    notes = [("This sheet", ["How each kind of grille and duct is", "built. Each detail is a slice cut down", "through a wall and the ceiling (see", "panel 6), at 3/8 in. = 1 ft."]),
             ("Where", ["The plans M-101 to M-104 show where", "every grille goes, with its tag and", "size. M-003 lists them. 3D views of", "the ducts: M-502."])]
    fig, bg, _ = b.bsheet("M-501", "Mechanical details", 0, notes, sub="Rear building · all flats")
    _scale(fig, "Details 3/8 in. = 1 ft · on 11 x 17")
    bg.text(.5, 10.25, "MECHANICAL DETAILS: HOW THE GRILLES AND DUCTS ARE BUILT", fontsize=9.5, fontweight="bold", color=INK, va="center")
    sc = .375; PX = [.5, 4.75, 9.0]; TOP = [9.95, 5.15]
    def panel(px, top, title, caption):
        bg.text(px, top, title, fontsize=6.0, fontweight="bold", color=INK, va="center")
        for j_, ln in enumerate(b.wrap(caption, 108)): bg.text(px, top - .16 - j_ * .115, ln, fontsize=4.6, color=INK, va="center")
    def zone(T, u, v, t, fs=7.5, col="#b3b9c1", rot=0, bold=True, ha="center"):
        bg.text(*T(u, v), t, fontsize=fs, color=col, ha=ha, va="center", fontweight="bold" if bold else "normal", rotation=rot, linespacing=1.05, zorder=2)
    def part(T, u, v, t, fs=4.3, col=INK, ha="center", rot=0):
        bg.text(*T(u, v), t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot, linespacing=1.05, zorder=6, path_effects=HALO)

    # ---- 1: high wall supply fed from the ceiling
    px, top = PX[0], TOP[0]
    panel(px, top, "1  SUPPLY GRILLE HIGH ON A WALL, DUCT IN THE CEILING", "Lower, middle and upper flats. Air comes along a round duct between the ceiling joists, turns down into the top of an inside wall and blows out of a grille just under the ceiling.")
    T, rect, line, note, arrow = _det(bg, px + 1.2, 6.15, sc)
    _wall(rect, line, 0, 8.0); _joists(rect, line, -3.0, 3.6, 8.0); line([(-3.0, 0), (3.6, 0)], color=INK, lw=.9)
    rect(-3.0, 8.15, .05, 8.62, fc="white", ec=SUP, lw=.7); rect(.05, 7.0, .33, 8.62, fc="white", ec=SUP, lw=.7)
    rect(0, 7.75, .38, 8.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4); rect(.38, 7.0, .46, 7.5, fc="white", ec=SUP, lw=.8)
    arrow((.6, 7.25), (2.7, 7.4), SUP)
    zone(T, 2.0, 4.2, "ROOM"); zone(T, -1.55, 4.2, "ROOM\nNEXT DOOR", fs=5.5)
    part(T, 2.0, 8.385, "CEILING JOISTS", col="#6b5235"); part(T, -1.55, 8.385, "round duct", col=SUP); part(T, 2.4, 7.8, "drywall ceiling", fs=3.9)
    part(T, 2.0, -.3, "FLOOR"); part(T, .19, 3.0, "INSIDE WALL (cut)", fs=4.0, rot=90); part(T, 1.65, 7.0, "air out", fs=3.9, col=SUP)
    _callout(bg, T, -2.4, 6.9, 1, (-2.2, 8.2)); _callout(bg, T, -.7, 6.4, 2, (.12, 7.3)); _callout(bg, T, 1.1, 6.25, 3, (.46, 7.15)); _callout(bg, T, -.7, 5.3, 4, (.06, 7.05))
    E = _inset(bg, px + 2.75, top - .62, "WHAT YOU SEE IN THE ROOM", door=(.5, 2.67))
    _grille(bg, E, 5.0, 7.0, .83, .5, SUP)
    bg.text(*E(5.42, 6.55), "grille", fontsize=3.8, color=SUP, ha="center", va="center")
    y_ = _numnotes(bg, px + 2.7, top - 2.05, [
        (1, "Round duct, size on the plans (5, 6 or 7 in.), between two ceiling joists. Balancing damper where it leaves the trunk."),
        (2, "Boot: the metal box that turns the duct down into the wall, 3 1/4 x 10 in. (or x 14), through the top plates. Strap the plates if the wall holds up the floor."),
        (3, "Grille 6 in. tall, its top 6 in. below the ceiling; blades aimed across the room."),
        (4, "Seal the boot to the drywall; mastic on every joint (tape alone is not enough)."),
        (None, "Inside walls only: never an outside wall or a wall between two flats.")])

    # ---- 2: high wall supply fed from the floor (attic)
    px, top = PX[1], TOP[0]
    panel(px, top, "2  SUPPLY GRILLE HIGH ON A WALL, DUCT IN THE FLOOR (attic)", "Upper flat's attic rooms. The duct runs in the attic floor (the main floor's ceiling), turns up inside a wall and blows out of a grille just under the attic ceiling.")
    T, rect, line, note, arrow = _det(bg, px + 1.2, 6.55, sc)
    _wall(rect, line, 0, 7.67); _joists(rect, line, -3.0, 3.6, -.77); line([(-3.0, 7.67), (3.6, 7.67)], color=INK, lw=.9)
    rect(-3.0, -.62, .05, -.15, fc="white", ec=SUP, lw=.7); rect(.05, -.62, .33, 6.67, fc="white", ec=SUP, lw=.7)
    rect(0, 0, .38, .17, fc="#d9c7a7", ec="#8a6a3a", lw=.4); rect(.38, 6.67, .46, 7.17, fc="white", ec=SUP, lw=.8)
    arrow((.6, 6.92), (2.7, 7.05), SUP)
    zone(T, 2.0, 3.8, "ATTIC\nROOM"); zone(T, -1.55, 3.8, "ROOM\nNEXT DOOR", fs=5.5)
    part(T, 2.0, -.385, "ATTIC FLOOR JOISTS", col="#6b5235"); part(T, -1.55, -.385, "round duct", col=SUP); part(T, 2.2, 7.95, "attic ceiling", fs=3.9)
    part(T, .19, 3.0, "INSIDE WALL (cut)", fs=4.0, rot=90); part(T, 2.0, -1.05, "main floor's ceiling below", fs=3.9, col=GREY); part(T, 1.65, 6.65, "air out", fs=3.9, col=SUP)
    _callout(bg, T, -2.4, -1.25, 1, (-2.2, -.5)); _callout(bg, T, -.7, 4.2, 2, (.19, 3.6)); _callout(bg, T, 1.1, 5.9, 3, (.46, 6.85))
    E = _inset(bg, px + 2.75, top - .62, "WHAT YOU SEE IN THE ROOM", h=7.67, door=(.5, 2.67))
    _grille(bg, E, 5.0, 6.67, .83, .5, SUP); bg.text(*E(5.42, 6.2), "grille", fontsize=3.8, color=SUP, ha="center", va="center")
    _numnotes(bg, px + 2.7, top - 2.0, [
        (1, "Round duct in the attic floor framing, fed from the main floor's trunk (M-103)."),
        (2, "Wall stack, 3 1/4 x 10 in. (or x 14), up one stud space through the bottom plate."),
        (3, "Grille 6 in. tall, its top 6 in. below the ceiling."),
        (None, "In inside walls only: never in the sloped ceiling or the short knee walls.")])

    # ---- 3: wall return
    px, top = PX[2], TOP[0]
    panel(px, top, "3  RETURN GRILLE WITH FILTER (one per flat)", "Room air goes back to the air handler through one big filter grille high on a wall. Behind it is a sealed metal box in the closet or mechanical room next door, and a duct in the ceiling to the air handler's return box.")
    T, rect, line, note, arrow = _det(bg, px + 1.35, 6.15, sc)
    _wall(rect, line, 0, 8.0); _joists(rect, line, -3.2, 3.2, 8.0); line([(-3.2, 0), (3.2, 0)], color=INK, lw=.9)
    rect(-1.0, 6.1, 0, 8.6, fc="white", ec=RET, lw=.8); rect(-3.2, 8.12, -1.0, 8.6, fc="white", ec=RET, lw=.7)
    rect(.38, 6.2, .46, 7.87, fc="white", ec=RET, lw=.9)
    arrow((2.4, 7.0), (.6, 7.0), RET); arrow((-.5, 8.36), (-2.6, 8.36), RET)
    zone(T, 1.9, 4.2, "ROOM"); zone(T, -1.7, 3.6, "CLOSET OR\nMECH. ROOM", fs=5.0)
    part(T, 1.9, 8.385, "CEILING JOISTS", col="#6b5235"); part(T, -2.1, 9.05, "duct to the air handler", fs=3.9, col=RET)
    part(T, 1.9, -.3, "FLOOR"); part(T, .19, 3.0, "INSIDE WALL (cut)", fs=4.0, rot=90); part(T, 1.5, 6.6, "air in", fs=3.9, col=RET)
    _callout(bg, T, 1.1, 5.6, 1, (.46, 6.6)); _callout(bg, T, -1.5, 5.4, 2, (-.6, 6.2)); _callout(bg, T, -2.6, 7.2, 3, (-2.6, 8.15))
    E = _inset(bg, px + 2.75, top - .62, "WHAT YOU SEE IN THE ROOM", door=(.5, 2.67))
    _grille(bg, E, 4.8, 6.2, 1.17, 1.67, RET, n=7); bg.text(*E(5.38, 5.75), "filter grille", fontsize=3.8, color=RET, ha="center", va="center")
    _numnotes(bg, px + 2.7, top - 2.05, [
        (1, "Return grille 14 x 20 in., hinged, holding a 1 in. MERV 8 filter (change it every 3 months). 14 in. wide fits one stud space."),
        (2, "Sealed sheet-metal box behind the grille, in the closet or mechanical room next door, or in a thick wall. A room is never used as the duct."),
        (3, "Return duct 14 x 8 in. in the joist space, down into the sealed return box under the air handler.")])

    # ---- 4: transfer grilles
    px, top = PX[0], TOP[1]
    panel(px, top, "4  TRANSFER GRILLES BESIDE A BEDROOM DOOR", "When a bedroom door is shut, air still has to get back to the hall and the return. A pair of grilles in the wall beside the door lets it through: one high on the bedroom side, one low on the hall side, so light and sound do not.")
    T, rect, line, note, arrow = _det(bg, px + 1.15, 1.55, sc)
    _wall(rect, line, 0, 8.0); line([(-2.6, 0), (3.0, 0)], color=INK, lw=.9); line([(-2.6, 8.0), (3.0, 8.0)], color=INK, lw=.9)
    rect(.04, .9, .34, 7.1, fc="#f6f0fb", ec=RET, lw=.5, ls=(0, (2, 1.2)))
    rect(.38, 6.6, .46, 7.1, fc="white", ec=RET, lw=.8); rect(-.08, .9, 0, 1.4, fc="white", ec=RET, lw=.8)
    arrow((2.2, 6.85), (.6, 6.85), RET); arrow((-.2, 1.15), (-2.2, 1.15), RET)
    zone(T, 1.75, 4.2, "BEDROOM", fs=6.5); zone(T, -1.4, 4.2, "HALL", fs=6.5)
    part(T, 1.75, 8.25, "ceiling", fs=3.9); part(T, 1.75, -.3, "FLOOR"); part(T, .19, 4.0, "WALL BESIDE THE DOOR (cut)", fs=4.0, rot=90)
    _callout(bg, T, 1.2, 5.8, 1, (.46, 6.7)); _callout(bg, T, -1.3, 2.3, 2, (-.08, 1.2)); _callout(bg, T, 1.2, 3.0, 3, (.3, 3.4))
    E = _inset(bg, px + 2.75, top - .7, "WHAT YOU SEE: BEDROOM SIDE (left), HALL SIDE (right)", w=4.0, s=.15, door=(.4, 2.5))
    _grille(bg, E, 3.0, 6.6, .9, .5, RET, n=3)
    E2 = lambda u, z: (E(u, z)[0] + 4.6 * .15, E(u, z)[1])
    bg.add_patch(Rectangle(E2(0, 0), 4.0 * .15, 8.0 * .15, fc="#f7f5f0", ec="none")); bg.plot([E2(0, 8)[0], E2(4, 8)[0]], [E2(0, 8)[1]] * 2, color=INK, lw=.9); bg.plot([E2(0, 0)[0], E2(4, 0)[0]], [E2(0, 0)[1]] * 2, color=INK, lw=.9)
    bg.add_patch(Rectangle(E2(1.1, 0), 2.5 * .15, 6.67 * .15, fc="#efe4d4", ec="#8a6a3a", lw=.5)); _grille(bg, E2, .1, .9, .9, .5, RET, n=3)
    _numnotes(bg, px + 2.7, top - 2.15, [
        (1, "Bedroom side: grille 14 x 6 in., high (14 x 8 if the room gets over 110 CFM)."),
        (2, "Hall side: the same size, low, near the floor."),
        (3, "The stud space between them lined with 1 in. sound-absorbing duct liner."),
        (None, "No room beside the door: a grille over the door (ceilings 7'-8\" and up), or a jump duct between two wall grilles (lower flat).")])

    # ---- 5: exhaust to an outside wall cap
    px, top = PX[1], TOP[1]
    panel(px, top, "5  BATH FAN TO A CAP ON AN OUTSIDE WALL", "Bath fans push air out of the house: a duct in the ceiling runs to a cap on an outside wall. West-wall caps are small (4 in.) only. Dryers are ventless.")
    T, rect, line, note, arrow = _det(bg, px + .75, 1.3, sc)
    _wall(rect, line, 0, 8.0, u0=2.2, t=.5); _joists(rect, line, -1.6, 2.2, 8.0); line([(-1.6, 0), (2.2, 0)], color=INK, lw=.9)
    rect(-1.3, 8.2, 2.7, 8.53, fc="white", ec=EXH, lw=.7); rect(2.7, 8.05, 3.0, 8.7, fc=EXH, ec=EXH, lw=.5); rect(-1.35, 7.85, -.75, 8.0, fc="white", ec=EXH, lw=.8)
    arrow((2.95, 8.37), (4.2, 8.37), EXH)
    zone(T, .3, 4.2, "BATH", fs=6.0); zone(T, 3.6, 4.2, "OUT-\nSIDE", fs=6.0)
    part(T, .3, 9.0, "CEILING JOISTS", col="#6b5235", fs=4.0); part(T, .3, -.3, "FLOOR"); part(T, 2.45, 3.0, "OUTSIDE WALL (cut)", fs=4.0, rot=90)
    _callout(bg, T, -1.0, 6.6, 1, (-1.05, 7.85)); _callout(bg, T, .9, 7.1, 2, (.9, 8.22)); _callout(bg, T, 3.7, 7.0, 3, (2.85, 8.1))
    E = _inset(bg, px + 2.75, top - .62, "WHAT YOU SEE OUTSIDE", w=9.0, ceil=False)
    (a_, b_), (c_, d_) = E(1.0, 3.0), E(4.0, 7.0); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, fc="#dfe9f3", ec="#6b7480", lw=.5))
    bg.add_patch(Rectangle(E(7.0, 6.9), .5 * .15, .5 * .15, fc=EXH, ec=EXH, lw=.4))
    _dimline(bg, E(4.0, 7.6), E(7.0, 7.6), "3 ft min.", 1, fs=3.8)
    bg.text(*E(2.5, 2.4), "window", fontsize=3.8, color=INK, ha="center", va="center"); bg.text(*E(7.25, 6.3), "cap", fontsize=3.8, color=EXH, ha="center", va="center")
    _numnotes(bg, px + 2.7, top - 2.0, [
        (1, "Bath fan in the ceiling."),
        (2, "4 in. smooth metal duct, sloped 1/4 in. per ft down toward the outside."),
        (3, "Wall cap with a back-draft flap."),
        (None, "Caps 3 ft from windows, doors and the property line; 12 in. above the ground; not onto the east stair.")])

    # ---- 6: how to read
    px, top = PX[2], TOP[1]
    panel(px, top, "6  HOW TO READ THESE DETAILS", "Each detail is a slice: imagine cutting straight down through the wall and the ceiling at the red plane below and looking at the cut from the side, like a slice of cake. You see what is hidden inside: the framing and the duct.")
    sc3 = Scene(bg, 0, 0, 1.0, az=-35, el=25)
    sc3.face([(0, 0, 0), (7, 0, 0), (7, 6, 0), (0, 6, 0)], "#ece8df", ec="#9aa1a9", cull=False, z=-30)
    sc3.box(0, 2.7, 0, 7, 3.05, 8.0, {"y0": "#eef0f2", "y1": "#e3e6ea", "top": "#d5d9de", "x0": "#c9ced4", "x1": "#c9ced4"}, ec="#7a8088", lw=.4)
    sc3.box(0, 0, 8.0, 7, 6, 8.8, {"y0": "#efe2c9", "x1": "#e7d7b8", "top": "#f1e7d6", "x0": "#e7d7b8"}, ec="#8a6a3a", lw=.4, alpha=.55)
    sc3.box(3.2, 3.05, 8.1, 3.8, 6, 8.6, "#efe6f6", ec=SUP, lw=.6); sc3.box(3.2, 2.75, 7.0, 3.8, 3.05, 8.6, "#efe6f6", ec=SUP, lw=.6)
    sc3.face([(3.0, 2.69, 7.0), (4.0, 2.69, 7.0), (4.0, 2.69, 7.5), (3.0, 2.69, 7.5)], "white", ec=SUP, lw=.8, cull=False, z=5)
    sc3.face([(3.5, -.5, -.3), (3.5, 6.5, -.3), (3.5, 6.5, 9.3), (3.5, -.5, 9.3)], "#d64545", ec="#b3261e", lw=.6, alpha=.13, cull=False, z=20)
    sc3.fit(px + .15, top - 3.15, px + 2.35, top - .55); sc3.draw()
    sc3.note((3.5, 1.0, -.3), .35, -.2, "the cut (red plane)", fs=4.2)
    sc3.note((3.5, 2.69, 7.25), -.25, -.35, "grille", ha="right", fs=4.2, col=SUP)
    sc3.note((3.5, 5.0, 8.35), .2, .45, "duct in the ceiling", fs=4.2, col=SUP)
    sc3.note((1.0, 3.0, 4.0), -.15, -.35, "wall", ha="right", fs=4.2)
    yk = top - .62; xk = px + 2.65
    bg.text(xk, yk, "COLOURS", fontsize=4.8, fontweight="bold", color=INK, va="center"); yk -= .17
    for col, fc, t in ((SUP, "white", "Supply: air to the rooms"), (RET, "white", "Return: air back to the air handler"), (EXH, "white", "Exhaust: air out of the house"),
                       ("#8a6a3a", "#f1e7d6", "Wood framing: joists, plates"), ("#4a4f57", "#eef0f2", "Wall (drywall and studs)")):
        bg.add_patch(Rectangle((xk, yk - .045), .22, .09, fc=fc, ec=col, lw=.9)); bg.text(xk + .3, yk, t, fontsize=4.4, color=INK, va="center"); yk -= .16
    yk -= .06
    for t in ["The round numbers point to parts;", "the notes beside each detail say", "what that part is and its size.", "", "Grey capital words name the space:", "ROOM, HALL, CLOSET, OUTSIDE.", "", "WHAT YOU SEE: the same wall when", "it is finished, from inside the room."]:
        bg.text(xk, yk, t, fontsize=4.4, color=INK, va="center"); yk -= .12
    bad = b.clarity(fig, None, None, bg); print("M-501 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "M-501", pdf)


def iso_sheet(pdf):
    notes = [("This sheet", ["Each flat's ducts in 3D, seen from", "above the south-east corner (rear", "deck and east stair side). Walls are", "drawn as glass. For understanding,", "not for measuring: use the plans."]),
             ("How to read", ["Thick purple: the main supply duct", "(trunk) in the ceiling. Thin purple:", "a branch to one room; it turns down", "to a grille (small box) high on a", "wall. Blue dashed: return to the", "air handler through the filter grille."])]
    fig, bg, _ = b.bsheet("M-502", "Duct systems in 3D", 0, notes, sub="Rear building · all flats")
    _scale(fig, "Not to scale (3D views) · north as shown")
    bg.text(.5, 10.25, "THE DUCTS OF EACH FLAT IN 3D (not to scale for measuring)", fontsize=9.5, fontweight="bold", color=INK, va="center")
    iso(bg, "A", (3,), (.5, 5.55, 6.6, 9.75), "1"); iso(bg, "B", (4,), (6.95, 5.55, 13.1, 9.75), "2"); iso(bg, "C", (5, 6), (.5, .95, 8.6, 5.15), "3")
    # legend
    xl, yl = 9.0, 4.9
    bg.text(xl, yl, "LEGEND", fontsize=6.4, fontweight="bold", color=INK, va="center"); yl -= .22
    items = [("trunk", "Main supply duct (trunk) in the ceiling, 14 x 8 in."), ("br", "Branch duct to one room (round), in the ceiling"),
             ("reg", "Supply grille high on a wall, with its tag (S-A1 ...)"), ("ret", "Return filter grille (R-A ...)"), ("rd", "Return duct back to the air handler"),
             ("furn", "Air handler (AH-A, AH-B, AH-C)"), ("room", "Room on the floor, outline and name")]
    for kind, t in items:
        if kind == "trunk": bg.plot([xl, xl + .35], [yl, yl], color=SUP, lw=3.2, alpha=.45, solid_capstyle="butt")
        elif kind == "br": bg.plot([xl, xl + .35], [yl, yl], color=SUP, lw=.9)
        elif kind == "reg": bg.add_patch(Rectangle((xl + .1, yl - .035), .12, .07, fc="white", ec=SUP, lw=.7))
        elif kind == "ret": bg.add_patch(Rectangle((xl + .08, yl - .045), .16, .09, fc="white", ec=RET, lw=.8))
        elif kind == "rd": bg.plot([xl, xl + .35], [yl, yl], color=RET, lw=1.0, ls=(0, (3, 1.5)))
        elif kind == "furn": bg.add_patch(Rectangle((xl + .08, yl - .06), .2, .12, fc="#eadcf3", ec=SUP, lw=.6))
        else: bg.add_patch(Rectangle((xl + .05, yl - .05), .25, .1, fc="#f3f4f6", ec="#9aa1a9", lw=.5))
        bg.text(xl + .45, yl, t, fontsize=5.0, color=INK, va="center"); yl -= .2
    yl -= .1
    for t in ["The upper flat has two zones on one air handler: the main floor (T1)", "and the attic (T2). Its attic ducts run in the attic floor and come", "up inside the walls (detail 2, M-501).", "",
              "Bath fan and range hood ducts are on the plans", "(M-101 to M-104), not in these views."]:
        bg.text(xl, yl, t, fontsize=4.8, color=INK, va="center"); yl -= .135
    bad = b.clarity(fig, None, None, bg); print("M-502 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "M-502", pdf)


def iso(bg, k, fls, box_, num):
    """Axonometric of one flat's ducts, fitted into box_ (x0, y0, x1, y1 inches): floor with its rooms, glass walls, trunk and branches at the
    ceiling, drops to each wall grille, return, air handler, with labels."""
    c30, s30 = math.cos(math.radians(30)), .5
    ZC = {3: 7.2, 4: 8.0, 5: 8.1, 6: 9.0 + 7.67}; FLZ = {3: 0, 4: 0, 5: 0, 6: 9.0}
    P0 = q.outline(fls[0]).centroid; S_ = dict(sc=1.0, ox=0.0, oy=0.0)
    def T(x, y, z):
        u, v = x - P0.x, y - P0.y
        return (S_["ox"] + (u - v) * c30 * S_["sc"], S_["oy"] + ((u + v) * s30 + z) * S_["sc"])
    pts = []
    for fl in fls:
        for x, y in q.outline(fl).exterior.coords: pts += [T(x, y, FLZ[fl]), T(x, y, ZC[fl] if fl != 6 else FLZ[6] + 7.67)]
    pts = np.array(pts); x0, y0, x1, y1 = box_; y0b = y0 + .45; y1b = y1 - .3
    w, h = np.ptp(pts[:, 0]), np.ptp(pts[:, 1]); s = min((x1 - x0 - 1.6) / w, (y1b - y0b) / h)
    S_["sc"] = s; S_["ox"] = x0 + .8 - pts[:, 0].min() * s + ((x1 - x0 - 1.6) - w * s) / 2; S_["oy"] = y0b - pts[:, 1].min() * s
    s_ = SYS[k]; name = q.FLATS[k]["name"].split(" (")[0]
    bg.text(x0, y1, f"{num}  {name.upper()} (system {k}): {s_['tons']:g} ton, {s_['cfm']} CFM" + (" · two zones, attic above" if k == "C" else ""), fontsize=6.4, fontweight="bold", color=INK, va="center")
    for fl in fls:
        o = q.outline(fl).simplify(.3); co = list(o.exterior.coords)
        bg.add_patch(MPoly([T(x, y, FLZ[fl]) for x, y in co], closed=True, fc="#f3f4f6" if fl != 6 else "#f7f3fb", ec="#9aa1a9", lw=.5, zorder=1))
        for r in b.LV[fl]["rooms"]:
            sh = mr.room_shape(r)
            for P in (sh.geoms if hasattr(sh, "geoms") else [sh]):
                bg.plot([T(x, y, FLZ[fl])[0] for x, y in P.exterior.coords], [T(x, y, FLZ[fl])[1] for x, y in P.exterior.coords], color="#cdd1d6", lw=.35, zorder=1.2)
            if sh.area > 45:
                c_ = sh.representative_point(); x_, y_ = T(c_.x, c_.y, FLZ[fl])
                bg.text(x_, y_, r["name"].split(" (")[0], fontsize=4.3, color="#6b7480", ha="center", va="center", zorder=2)
        zt = ZC[fl] if fl != 6 else FLZ[6] + 7.67
        bg.plot([T(x, y, zt)[0] for x, y in co], [T(x, y, zt)[1] for x, y in co], color="#c3c8ce", lw=.4, zorder=1.5)
        for x, y in co[:-1]:
            bg.plot([T(x, y, FLZ[fl])[0], T(x, y, zt)[0]], [T(x, y, FLZ[fl])[1], T(x, y, zt)[1]], color="#d5d9de", lw=.35, zorder=1.4)
    sp = mr.SPACE[fls[0]]; D = mr.layout(sp); zc = ZC[fls[0]] - .4; labels = []
    for t in mr.TRUNK[sp]:
        bg.plot([T(x, y, zc)[0] for x, y in t], [T(x, y, zc)[1] for x, y in t], color=SUP, lw=3.2, solid_capstyle="butt", zorder=4, alpha=.45)
    t0 = mr.TRUNK[sp][0]; mid = (t0[0][0] * .85 + t0[1][0] * .15, t0[0][1] * .85 + t0[1][1] * .15)        # near the air handler end: clear of the return grille
    labels.append((T(*mid, zc), f"SUPPLY TRUNK {mr.TRUNK_SIZE} in.", SUP, True))
    for rg in D["regs"]:
        pth = rg.get("path", [])
        if len(pth) < 2: continue
        bg.plot([T(x, y, zc)[0] for x, y in pth], [T(x, y, zc)[1] for x, y in pth], color=SUP, lw=.9, zorder=5)
        e_ = pth[-1]; zr = (FLZ[rg["fl"]] + (7.17 if rg["fl"] == 6 else ZC[rg["fl"]] - (.45 if rg.get("kind") == "ceil" else .75)))
        bg.plot([T(*e_, zc)[0], T(*e_, zr)[0]], [T(*e_, zc)[1], T(*e_, zr)[1]], color=SUP, lw=.9, zorder=5)
        x_, y_ = T(*e_, zr); bg.add_patch(Rectangle((x_ - .035, y_ - .025), .07, .05, fc="white", ec=SUP, lw=.6, zorder=6))
        bg.text(x_ + .06, y_ - .07, rg["tag"], fontsize=3.7, color=SUP, ha="left", va="center", zorder=7, path_effects=HALO)
    for rt in D["rets"]:
        zr = FLZ[rt["fl"]] + (7.0 if rt["fl"] == 6 else ZC[rt["fl"]] - 1.0); pth = rt["path"]
        bg.plot([T(x, y, zc)[0] for x, y in pth], [T(x, y, zc)[1] for x, y in pth], color=RET, lw=1.0, ls=(0, (3, 1.5)), zorder=5)
        x_, y_ = T(*rt["p"], zr); bg.add_patch(Rectangle((x_ - .05, y_ - .035), .1, .07, fc="white", ec=RET, lw=.7, zorder=6))
        d_ = pth[-1]; bg.plot([T(*d_, zc)[0], T(*d_, 1.0)[0]], [T(*d_, zc)[1], T(*d_, 1.0)[1]], color=RET, lw=1.0, ls=(0, (3, 1.5)), zorder=5)
        labels.append(((x_, y_), f"RETURN {rt['name']}: filter grille", RET, False))
    f = next(f for f in b.LV[fls[0]]["fx"] if f[0] == "furnace")
    for zz in (0, 4.17):
        pp = [T(f[1], f[2], zz), T(f[3], f[2], zz), T(f[3], f[4], zz), T(f[1], f[4], zz)]
        bg.add_patch(MPoly(pp, closed=True, fc="#eadcf3", ec=SUP, lw=.5, zorder=3 + zz / 10))
    labels.append((T((f[1] + f[3]) / 2, (f[2] + f[4]) / 2, 2.0), f"AIR HANDLER AH-{k}", SUP, True))
    if k == "C":
        labels.append((T(*q.outline(6).centroid.coords[0], FLZ[6] + 7.67), "ATTIC (zone 2, T2)", INK, True))
        labels.append((T(P0.x - 6, P0.y + 6, 0), "MAIN FLOOR (zone 1, T1)", INK, True))
    # labels in the side margins of the box, leaders to their points
    xl_, xr_ = x0 + .75, x1 - .75; last = {"L": 99.0, "R": 99.0}
    for i, (p_, t, col, bold) in enumerate(sorted(labels, key=lambda l_: -l_[0][1])):
        sd = "L" if p_[0] < (x0 + x1) / 2 else "R"; x_ = xl_ if sd == "L" else xr_
        y_ = min(p_[1] + .2, last[sd] - .17); last[sd] = y_
        bg.text(x_, y_, t, fontsize=4.8, color=col, ha="right" if sd == "L" else "left", va="center", fontweight="bold" if bold else "normal", zorder=8)
        bg.plot([x_ + (.04 if sd == "L" else -.04), p_[0]], [y_, p_[1]], color=GREY, lw=.35, zorder=8)
        bg.add_patch(Circle(p_, .02, fc=GREY, ec="none", zorder=8))
    # compass: north and west directions on the paper
    cxn, cyn = x0 + .35, y0b + .1; nx, ny = c30, s30; wx, wy = -c30, s30
    bg.annotate("", xy=(cxn + nx * .25, cyn + ny * .25), xytext=(cxn, cyn), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color=INK, lw=.7))
    bg.text(cxn + nx * .34, cyn + ny * .34, "N", fontsize=5.0, fontweight="bold", color=INK, ha="center", va="center")


# ---------------------------------------------------------------------------------------------- SK-201: the condenser bay, every dimension
# The bay is designed to the WORST CASE of many side-discharge condensers that pair with a gas furnace and coil (b390_cond.py, SK-203):
# the biggest cabinet, the largest clearances, the least efficient (most heat), the most and the least fan air, the largest breaker.
# Any unit that fits inside that envelope, and whose manual allows a deck over it, can go in without changing the drawings.
import b390_cond as cd  # noqa: E402
WC = cd.worst()
ENV = {k: v for k, (v, _who) in WC.items()}
FIT = dict(name="Daikin Fit side-discharge inverter, R-32 (DC6VS)", W=36.625, D=13.75, H=27.375, models={1.5: "DC6VSS1810A", 2.0: "DC6VSS2410A"},
           wt="about 112-130 lb", eer2=12.0, mca={1.5: (12.8, 15), 2.0: (16.8, 20)})        # the example unit; the design is the envelope
_in = lambda x, n=8: math.ceil(x * n - 1e-9) / n / 12                                   # inches up to the next 1/8 in., in feet
BAY = dict(W=_in(ENV["W"]), H=_in(ENV["H"]), D=_in(ENV["D"]), pad=3 / 12, padW=math.ceil(ENV["W"] + 4) / 12, padD=math.ceil(ENV["D"] + 4) / 12,
           rear=max(12, math.ceil(ENV["rear"])) / 12, gap=math.ceil(max(ENV["between"], ENV["service"])) / 12, end=math.ceil(ENV["side"]) / 12,
           front=_in(ENV["facing"]), front1=_in(ENV["front"]), above=_in(ENV["above"]), frame=.8, sleeve=6.0, dbot=4.0, gfci=1.5, disc=2.5)
BAY["clear"] = math.ceil((BAY["pad"] + BAY["H"] + BAY["above"]) * 12 - 1e-9) / 12          # deck framing above the gravel, to the next inch
DT_COND = 15.0                                                               # typical rise through a condenser coil at full load (for reference)
UNITS_441 = [("441-1", 2.0), ("441-2", 2.0)]                                 # not designed yet: 2 ton each assumed
SERVES = {"A": "lower flat", "B": "middle flat", "C": "upper flat"}
NUSE = sum(1 for u_ in cd.UNITS if u_["status"] == "use")
GRATE_OPEN = .6                                                              # heel-proof bar grating (people walk on it): about 60 % open


def bay_units():
    return [(f"AC-{k}", k, SYS[k]["tons"]) for k in SYS]


def cond_heat(t):
    """Heat a condenser throws out at full load: the cooling it does plus the power its compressor and fan use (cooling / EER2),
    at the worst (lowest) EER2 of the units compared."""
    cap = t * 12000; w = cap / ENV["eer2"]; return cap, w, cap + w * 3.412


def cfm_hi(t):
    return ENV["cfm_ton_hi"] * t                                             # the most fan air per ton found: sizes the grate and open end


def cfm_lo(t):
    return ENV["cfm_ton_lo"] * t                                             # the least: the hottest air out of the fan


def cond_cfm(t):
    return cfm_hi(t)


def ftin(v, den=8):
    """Feet (float) to 5'-3 1/2" style, to the nearest 1/8 in."""
    from math import gcd
    sgn = "-" if v < 0 else ""; tot = round(abs(v) * 12 * den); ft_, rem = divmod(tot, 12 * den); whole, fr = divmod(rem, den)
    s = f"{whole}" if fr == 0 else f"{whole} {fr // gcd(fr, den)}/{den // gcd(fr, den)}"
    return f"{sgn}{ft_}'-{s}\""


def inch(v):
    """Inches (float) to 39 5/16 in. style."""
    from math import gcd
    n = round(v * 16); w_, f_ = divmod(n, 16)
    return f"{w_} in." if f_ == 0 else f"{w_} {f_ // gcd(f_, 16)}/{16 // gcd(f_, 16)} in."


@lru_cache(None)
def bay_layout():
    """Everything in the bay, in ft. u: along 390's south wall from its south-east corner (the line of its east wall), toward the west.
    v: out from the face of 390's south wall (the living-room part; the bedroom part is set back), toward 441."""
    B = BAY; o = q.outline(3); xs, ye = o.bounds[0], o.bounds[1]
    d = next(d_ for d_ in b.LV[3]["doors"] if d_[0] == "100"); door = (d[3] - ye, d[4] - ye)
    coords = list(o.simplify(.05).exterior.coords)
    back = max(cx for cx, cy in coords if cy < ye + 5 and cx < 3) - xs            # the bedroom part of the wall sits this far back
    jog = max(cy for cx, cy in coords if abs(cx - xs - back) < .02 and cy < ye + 15) - ye   # where the wall steps out to the living-room face
    jog1 = min(cy for cx, cy in coords if abs(cx - xs) < .02) - ye
    u390 = bay_units(); xs390 = [B["end"] + i * (B["W"] + B["gap"]) for i in range(len(u390))]
    xs441 = [x + B["W"] + B["gap"] / 2 - B["W"] / 2 for x in xs390[:-1]]
    Lb = door[0]; row_end = xs390[-1] + B["W"]; need = row_end + B["disc"]
    assert need <= Lb + 1e-6, f"the worst-case row needs {need:.2f} ft but the door is at {Lb:.2f} ft"
    Wb = B["rear"] + B["D"] + B["front"] + B["D"] + B["rear"]
    gy = B["rear"] + B["D"] + B["front"] / 2; g0 = B["end"]; gw = 4.0
    dx = [row_end + .4 + i * .75 for i in range(3)]
    return dict(Lb=Lb, need=need, row_end=row_end, Wb=Wb, door=door, back=back, jog=jog, jog1=jog1, xs390=xs390, xs441=xs441, u390=u390,
                grate=(g0, g0 + 15.0, gy - gw / 2, gy + gw / 2), disc390=dx, disc441=dx[:2], gfci=dx[1] + .1, sleeves=[x + B["W"] - .4 for x in xs390],
                light=((xs390[0] + xs390[1] + B["W"]) / 2, gy + 2.6), xs=xs, ye=ye, only390=B["rear"] + B["D"] + B["front1"])


def _dimline(bg, P1, P2, txt, side=1, fs=4.3, gap=.07, col=INK, ext=None):
    """Dimension line P1-P2 (inches) with slash ticks; text beside it (side +1: left/up of the line direction). ext: extension lines from points."""
    (x1, y1), (x2, y2) = P1, P2; bg.plot([x1, x2], [y1, y2], color=col, lw=.35)
    for x_, y_ in (P1, P2): bg.plot([x_ - .03, x_ + .03], [y_ - .03, y_ + .03], color=col, lw=.6)
    vert = abs(x1 - x2) < 1e-6
    if ext:
        for (a_, c_) in ext: bg.plot([a_[0], c_[0]], [a_[1], c_[1]], color=GREY, lw=.25)
    if not txt: return
    if vert: bg.text(x1 - side * gap, (y1 + y2) / 2, txt, fontsize=fs, color=col, ha="center", va="center", rotation=90, linespacing=1.05)
    else: bg.text((x1 + x2) / 2, y1 + side * gap, txt, fontsize=fs, color=col, ha="center", va="center", linespacing=1.05)


def _chain(bg, P, pts, along, at, side, fs=4.2, labels=None, alt=False):
    """A chain of dimensions. P(u, v) -> inches; along 'u' or 'v'; at = the other coordinate."""
    for i, (a_, c_) in enumerate(zip(pts[:-1], pts[1:])):
        t = labels[i] if labels else ftin(c_ - a_)
        p1, p2 = (P(a_, at), P(c_, at)) if along == "u" else (P(at, a_), P(at, c_))
        sd = side if not (alt and i % 2) else side
        _dimline(bg, p1, p2, t, sd, fs)


def cond_sheet(pdf):
    B = BAY; LY = bay_layout(); Lb, Wb, door = LY["Lb"], LY["Wb"], LY["door"]; xs390, xs441 = LY["xs390"], LY["xs441"]; g0, g1, gy0, gy1 = LY["grate"]
    u390 = LY["u390"]; u441 = UNITS_441; back, jog = LY["back"], LY["jog"]; HOT, COOL = "#c2570c", RET; cl, fr = B["clear"], B["frame"]
    notes = [("This sheet", ["Where every condenser goes under the", "rear deck, with all dimensions to set", "them out: plan, a wall elevation, a", "section and two tables."]),
             ("Measure from", ["Along the wall: 390's south-east", "corner (outside face of its east wall).", "Out from the wall: the face of 390's", "south wall at the living room.", "Up: the top of the gravel."]),
             ("Worst case", ["Each unit's space is the largest of", f"{NUSE} usable models ({len(cd.UNITS)} compared,", "SK-203), with the largest clearances. Any", "unit that fits it, and whose manual", "allows a deck over it, can go in."])]
    fig, bg, _ = b.bsheet("SK-201", "Condenser bay: dimensions and positions", 0, notes, sub="Rear yard · under the rear deck, south of the lower flat")
    _scale(fig, "3/16 in. = 1 ft; key plan 1/16 in. = 1 ft · on 11 x 17")
    bg.text(.5, 10.25, "CONDENSER BAY UNDER THE REAR DECK: DIMENSIONS AND POSITIONS (designed for the worst-case unit, SK-203)", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")

    def arrow(p, q_, col, lw=.7, hl=.28, hw=.13):
        bg.annotate("", xy=q_, xytext=p, arrowprops=dict(arrowstyle=f"-|>,head_length={hl},head_width={hw}", color=col, lw=lw))

    def north(x, y):
        arrow((x - .14, y), (x + .14, y), INK, .9); bg.text(x + .27, y, "N", fontsize=5.4, fontweight="bold", color=INK, ha="center", va="center")

    # ============ 1 KEY PLAN (1/16 in. = 1 ft): building frame x north (paper right), y west (paper up)
    sk = 1 / 16; xk0, yk0 = 1.65, 7.95; K = lambda x, y: (xk0 + x * sk, yk0 + y * sk)
    head(.5, 9.95, "1  KEY PLAN: WHERE THE BAY IS (1/16 in. = 1 ft)")
    o3 = q.outline(3); xs, ye = LY["xs"], LY["ye"]
    bg.add_patch(MPoly([K(*c) for c in o3.exterior.coords], closed=True, fc="#e7e2d3", ec="#6b6555", lw=.6))
    for r in b.LV[3]["rooms"]:
        if r["no"] in ("101", "103"):
            (x0r, y0r, x1r, y1r) = r["rects"][0]; bg.text(*K((x0r + x1r) / 2, (y0r + y1r) / 2), r["name"].lower(), fontsize=3.8, color=GREY, ha="center", va="center")
    bx0 = xs - Wb
    bg.add_patch(Rectangle(K(bx0, ye), Wb * sk, Lb * sk, fc="#f4f1ea", ec=INK, lw=.6))
    bg.add_patch(Rectangle(K(bx0, ye - .9), Wb * sk, .9 * sk, fc="#c8a97e", ec="#7a5c36", lw=.3))
    for x_ in xs390: bg.add_patch(Rectangle(K(xs - B["rear"] - B["D"], ye + x_), B["D"] * sk, B["W"] * sk, fc="white", ec=SUP, lw=.4))
    for x_ in xs441: bg.add_patch(Rectangle(K(bx0 + B["rear"], ye + x_), B["D"] * sk, B["W"] * sk, fc="white", ec=SUP, lw=.4))
    bg.plot([K(bx0, 0)[0]] * 2, [K(0, ye - 1.5)[1], K(0, ye + Lb + 2.0)[1]], color="#6b7480", lw=.6, ls=(0, (3, 2)))
    bg.plot([K(xs, ye + door[0])[0]] * 2, [K(0, ye + door[0])[1], K(0, ye + door[1])[1]], color="white", lw=1.6)
    bg.text(*K(15.5, 14.0), "390 FOREST AVE\nrear building, lower flat", fontsize=4.6, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.1)
    bg.text(*K(bx0 - 1.0, ye + 9.0), "441 DALLAS ST north wall (measure)", fontsize=3.9, color=INK, ha="center", va="center", rotation=90)
    bg.text(*K(bx0 + Wb / 2, ye + Lb - 1.5), "BAY", fontsize=4.6, fontweight="bold", color=INK, ha="center", va="center")
    dm = ye + (door[0] + door[1]) / 2; bg.text(*K(xs - 2.0, dm + 5.0), "flat entrance door (scan)", fontsize=3.9, color=INK, ha="right", va="center")
    bg.plot([K(xs - 1.8, 0)[0], K(xs, 0)[0]], [K(0, dm + 5.0)[1], K(0, dm)[1]], color=GREY, lw=.3)
    bg.text(*K(bx0 - .6, ye - .45), "dirt wall", fontsize=3.8, color=INK, ha="right", va="center")
    bg.text(*K(-4.0, -2.6), "south-east corner of 390 = the 0 point", fontsize=3.9, color=INK, ha="left", va="center")
    bg.add_patch(Circle(K(xs + back, ye), .03, fc=LS, ec="none"))
    north(4.35, 9.45)

    # ============ 2 PLAN (3/16 in. = 1 ft), turned like the floor plans: north to the right, west up
    sc = .1875; xp0, yp0 = 4.05, 2.55; P = lambda u, v: (xp0 - v * sc, yp0 + u * sc)
    head(.5, 7.45, "2  PLAN (3/16 in. = 1 ft), turned like the floor plans")

    def R(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = P(u0, v0), P(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    top = door[1] + 1.2
    bg.add_patch(MPoly([P(0, -back), P(jog, -back), P(LY["jog1"], 0), P(top, 0), P(top, -3.2), P(0, -3.2)], closed=True, fc="#e7e2d3", ec="#6b6555", lw=.6))
    R(-1.0, -back, 0, Wb, fc="#c8a97e", ec="#7a5c36", lw=.5, hatch="..")
    R(0, -back, LY["jog"], 0, fc="#f4f1ea", ec="none"); R(0, 0, Lb, Wb, fc="#f4f1ea", ec="none")
    R(0, Wb, top, Wb + 1.0, fc="#eef0f2", ec="#6b7480", lw=.5, ls=(0, (3, 2)))
    bg.plot([P(Lb, 0)[0], P(Lb, Wb)[0]], [P(Lb, 0)[1]] * 2, color=INK, lw=.6, ls=(0, (4, 2)))
    R(g0, gy0, g1, gy1, fc="#e3e6ea", ec="#a7aeb6", lw=.5, hatch="//"); R(g0, gy0, g1, gy1, fc="none", ec=INK, lw=.5)
    lab = lambda u, v, t, fs=4.3, col=INK, ha="center", bold=False, rot=0, halo=False: bg.text(*P(u, v), t, fontsize=fs, color=col, ha=ha, va="center", fontweight="bold" if bold else "normal", rotation=rot, linespacing=1.1, path_effects=HALO if halo else None)
    lab(6.0, -2.0, "390 FOREST AVE: lower flat, bedroom 1", bold=True, rot=90, fs=4.1); lab(15.6, -1.75, "living room", rot=90, fs=4.0)
    lab(door[1] - 2.0, Wb + .5, "441 DALLAS ST: north wall", bold=True, rot=90, fs=4.0)
    lab(-.5, Wb / 2, "DIRT WALL (face on the line of 390's east wall)", fs=4.0, halo=True)
    lab((g0 + g1) / 2, (gy0 + gy1) / 2, f"GRATE in the deck above, {ftin(gy1 - gy0)} x {ftin(g1 - g0)}", fs=4.1, rot=90, halo=True)
    R(door[0], -.45, door[1], 0, fc="white", ec="none")
    dl = door[1] - door[0]; hx, hy = P(door[1], 0); ang = np.linspace(0, math.pi / 2, 30)
    bg.plot([hx + dl * sc * math.sin(a_) for a_ in ang], [hy - dl * sc * math.cos(a_) for a_ in ang], color=INK, lw=.35)
    bg.plot([hx, hx + dl * sc], [hy, hy], color=INK, lw=.8)
    R(door[0], 0, door[1], 3.0, fc="none", ec=INK, lw=.45, ls=(0, (2, 1.5)))
    lab((door[0] + door[1]) / 2, 1.5, "door\nlanding:\nkeep clear", fs=3.7)
    lab(Lb + .55, Wb / 2 + 2.6, "OPEN END: keep open", fs=4.1, bold=True)

    def unit_plan(x, yb, face, tag, t):
        yf = yb + face * B["D"]; pm = (B["padD"] - B["D"]) / 2
        R(x - (B["padW"] - B["W"]) / 2, min(yb, yf) - pm, x + B["W"] + (B["padW"] - B["W"]) / 2, max(yb, yf) + pm, fc="#d3d7dc", ec="#6b7480", lw=.4)
        R(x, min(yb, yf), x + B["W"], max(yb, yf), fc="white", ec=SUP, lw=.9)
        lab(x + B["W"] / 2, (yb + yf) / 2, f"{tag}\n{t:g} ton", fs=3.8, col=SUP, bold=True, rot=90)
        for k_ in (.3, .7): arrow(P(x + B["W"] * k_, yf + face * (pm + .1)), P(x + B["W"] * k_, yf + face * 1.6), HOT, .7)
    for (tag, k, t), x in zip(u390, xs390): unit_plan(x, B["rear"], 1, tag, t)
    for (tag, t), x in zip(u441, xs441): unit_plan(x, Wb - B["rear"], -1, tag, t)
    for s_ in LY["sleeves"]:
        vv = -back if s_ < jog else 0.0; bg.add_patch(Circle(P(s_, vv - .3), .035, fc="#fbe3e1", ec=LS, lw=.6))
    for v_ in (gy0 - .8, gy1 + .8): arrow(P(door[1] + .9, v_), P(g1 + .4, v_), COOL, .8)
    for (dl_, vw, sg) in ((LY["disc390"], 0, 1), (LY["disc441"], Wb, -1)):
        for d_ in dl_: R(d_, vw, d_ + .5, vw + sg * .25, fc="#3a3f47", ec=INK, lw=.3)
        R(LY["row_end"], vw, Lb, vw + sg * 3.0, fc="none", ec=INK, lw=.4, ls=(0, (1.5, 1.5)))
    lab((LY["row_end"] + Lb) / 2, 1.7, "D-A B C\n3'-0\"\nclear", fs=3.6); lab((LY["row_end"] + Lb) / 2, Wb - 1.7, "441's\ndisc.", fs=3.6)
    R(LY["gfci"], 0, LY["gfci"] + .3, .2, fc="white", ec=INK, lw=.5)
    lx, ly = P(*LY["light"]); bg.add_patch(Circle((lx, ly), .05, fc="white", ec=INK, lw=.5))
    for s1 in (1, -1): bg.plot([lx - .035, lx + .035], [ly - .035 * s1, ly + .035 * s1], color=INK, lw=.5)
    lab(LY["light"][0] + .9, LY["light"][1], "light", fs=3.7)
    north(4.35, 7.2)
    p390 = [0] + sum([[x, x + B["W"]] for x in xs390], []) + [Lb, door[1]]
    _chain(bg, P, p390, "u", -3.75, -1, labels=[ftin(c_ - a_) for a_, c_ in zip(p390[:-1], p390[1:])], fs=3.9)
    _dimline(bg, P(0, -4.6), P(Lb, -4.6), f"{ftin(Lb)}: corner to the door (open end)", -1, fs=4.0)
    _dimline(bg, P(Lb, -4.6), P(door[1], -4.6), "door", -1, fs=3.7)
    p441 = [0] + sum([[x, x + B["W"]] for x in xs441], []) + [Lb]
    _chain(bg, P, p441, "u", Wb + 1.5, 1, fs=3.9)
    _chain(bg, P, [0, g0, g1], "u", Wb + 2.4, 1, labels=[ftin(g0), ftin(g1 - g0) + " grate"], fs=3.9)
    pv = [0, B["rear"], B["rear"] + B["D"], B["rear"] + B["D"] + B["front"], Wb - B["rear"], Wb]
    _chain(bg, P, pv, "v", top + .7, 1, fs=3.8)
    _dimline(bg, P(top + 1.7, 0), P(top + 1.7, Wb), f"{ftin(Wb)} between the house walls", 1, fs=4.0)
    _chain(bg, P, [0, gy0, gy1, Wb], "v", .5, -1, labels=[ftin(gy0), ftin(gy1 - gy0) + " grate", ftin(Wb - gy1)], fs=3.8)
    for u_ in (top + .7, top + 1.7):
        for v_ in (0, Wb): bg.plot([P(u_ - .3, v_)[0]] * 2, [P(door[1], v_)[1], P(u_ + .2, v_)[1]], color=GREY, lw=.25)

    # ============ 3 ELEVATION of 390's wall from the bay, looking north (west on the left, dirt wall on the right)
    se = .1875; xe0, ye0 = 5.45 + (door[1] + 3.0) * se, 7.72; E = lambda u, z: (xe0 - u * se, ye0 + z * se)
    head(5.4, 9.95, "3  ELEVATION OF 390's SOUTH WALL FROM THE BAY, LOOKING NORTH (3/16 in. = 1 ft)")

    def Re(u0, z0, u1, z1, **kw):
        (a_, b_), (c_, d_) = E(u0, z0), E(u1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    zt = cl + fr + .6
    Re(0, 0, door[1] + 1.2, zt, fc="#f1f2f4", ec="#9aa1a9", lw=.4); Re(-1.0, -.35, door[1] + 1.2, 0, fc="#d8d2c4", ec="#8a7f68", lw=.4)
    Re(-1.0, cl, Lb + .3, cl + fr, fc="#f1e7d6", ec="#8a6a3a", lw=.5); Re(-1.0, 0, 0, zt, fc="#c8a97e", ec="#7a5c36", lw=.5, hatch="..")
    Re(door[0], 0, door[1], 6.67, fc="#efe4d4", ec="#6b5235", lw=.5, ls=(0, (3, 1.5)))
    bg.text(*E((door[0] + door[1]) / 2, 3.6), "flat\nentrance\n(scan:\nverify\nheights)", fontsize=3.6, color=INK, ha="center", va="center", linespacing=1.05)
    for (tag, k, t), x in zip(u390, xs390):
        Re(x - (B["padW"] - B["W"]) / 2, 0, x + B["W"] + (B["padW"] - B["W"]) / 2, B["pad"], fc="#d3d7dc", ec="#6b7480", lw=.4)
        Re(x, B["pad"], x + B["W"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.9)
        fx, fz = E(x + B["W"] * .55, B["pad"] + B["H"] / 2); r_ = 1.1 * se; bg.add_patch(Circle((fx, fz), r_, fc="white", ec=SUP, lw=.5))
        for ang_ in range(0, 180, 30):
            ca, sa = math.cos(math.radians(ang_)) * r_, math.sin(math.radians(ang_)) * r_; bg.plot([fx - ca, fx + ca], [fz - sa, fz + sa], color=SUP, lw=.25)
        bg.text(*E(x + B["W"] / 2, B["pad"] + B["H"] + .45), f"{tag}  {t:g} ton", fontsize=3.9, color=SUP, ha="center", va="center", fontweight="bold")
    for s_ in LY["sleeves"]:
        Re(s_ - .17, B["pad"] + B["H"], s_ + .17, B["sleeve"], fc="#fbe3e1", ec=LS, lw=.5)
        bg.add_patch(Circle(E(s_, B["sleeve"]), .04, fc="white", ec=LS, lw=.6))
    for d_ in LY["disc390"]: Re(d_, B["dbot"], d_ + .5, B["dbot"] + .75, fc="#3a3f47", ec=INK, lw=.4)
    Re(LY["gfci"], B["gfci"], LY["gfci"] + .3, B["gfci"] + .4, fc="white", ec=INK, lw=.5)
    bg.text(*E(LY["disc390"][1] + .25, B["dbot"] + 1.2), "D-A D-B D-C", fontsize=3.7, ha="center", va="center", color=INK)
    bg.text(*E(LY["gfci"] + .15, B["gfci"] - .5), "GFCI", fontsize=3.7, ha="center", va="center", color=INK)
    bg.text(*E(xs390[1] + B["W"] / 2, cl + fr / 2), "new deck framing over the bay", fontsize=3.8, ha="center", va="center", color="#6b5235")
    bg.text(*E(LY["sleeves"][0] + .45, B["sleeve"] - .55), "line set cover to its sleeve", fontsize=3.7, ha="right", va="center", color=LS)
    _chain(bg, E, p390, "u", -1.0, -1, labels=[ftin(c_ - a_) for a_, c_ in zip(p390[:-1], p390[1:])], fs=3.6)
    _chain(bg, E, [0] + LY["sleeves"], "u", zt + .55, 1, labels=["sleeve A " + ftin(LY["sleeves"][0]), ftin(LY["sleeves"][1] - LY["sleeves"][0]), ftin(LY["sleeves"][2] - LY["sleeves"][1])], fs=3.7)
    for s_ in [0] + LY["sleeves"]: bg.plot([E(s_, 0)[0]] * 2, [E(0, B["sleeve"] + .1)[1], E(0, zt + .65)[1]], color=GREY, lw=.25)
    zx = [0, B["pad"], B["pad"] + B["H"], cl]
    _chain(bg, E, zx, "v", -1.6, -1, labels=["", ftin(B["H"]), ftin(cl - B["pad"] - B["H"])], fs=3.7)
    _dimline(bg, E(-2.5, 0), E(-2.5, cl), f"{ftin(cl)} min. clear", -1, fs=3.7)
    _dimline(bg, E(door[1] + 1.6, 0), E(door[1] + 1.6, B["sleeve"]), "6'-0\" sleeves", 1, fs=3.7)
    _dimline(bg, E(door[1] + 2.5, 0), E(door[1] + 2.5, B["dbot"]), "4'-0\" disc.", 1, fs=3.7)
    bg.text(*E(-1.75, -.75), "3\" pad", fontsize=3.6, ha="left", va="center", color=INK)

    # ============ 4 SECTION across the bay through AC-C, looking west (390 on the right, as in the plan)
    ss = .1875; xs0, ys0 = 8.55, 4.55; S = lambda v, z: (xs0 - v * ss, ys0 + z * ss)
    head(5.4, 7.3, "4  SECTION ACROSS THE BAY AT AC-C, LOOKING WEST (3/16 in. = 1 ft)")

    def Rs(v0, z0, v1, z1, **kw):
        (a_, b_), (c_, d_) = S(v0, z0), S(v1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    zw = cl + fr + 1.4
    Rs(-1.3, -.4, 0, zw, fc="#e7e2d3", ec="#6b6555", lw=.5); Rs(Wb, -.4, Wb + 1.0, zw, fc="#eef0f2", ec="#6b7480", lw=.5, ls=(0, (3, 2)))
    Rs(0, -.4, Wb, 0, fc="#ddd6c6", ec="#8a7f68", lw=.4)
    Rs(0, cl, Wb, cl + fr, fc="#f1e7d6", ec="#8a6a3a", lw=.5); Rs(0, cl + fr, gy0, cl + fr + .15, fc="#d9c7a7", ec="#8a6a3a", lw=.4); Rs(gy1, cl + fr, Wb, cl + fr + .15, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    Rs(gy0, cl, gy1, cl + fr + .15, fc="#e3e6ea", ec=INK, lw=.4, hatch="||||")
    pm = (B["padD"] - B["D"]) / 2
    Rs(B["rear"] - pm, 0, B["rear"] + B["D"] + pm, B["pad"], fc="#d3d7dc", ec="#6b7480", lw=.4)
    Rs(B["rear"], B["pad"], B["rear"] + B["D"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.9)
    Rs(Wb - B["rear"] - B["D"], B["pad"], Wb - B["rear"], B["pad"] + B["H"], fc="none", ec=SUP, lw=.5, ls=(0, (2, 1.5)))
    arrow(S(B["rear"] + B["D"] + .1, 1.6), S(B["rear"] + B["D"] + 2.6, 1.9), HOT, .9); arrow(S(Wb - B["rear"] - B["D"] - .1, 1.6), S(Wb - B["rear"] - B["D"] - 2.6, 1.9), HOT, .9)
    arrow(S((gy0 + gy1) / 2, 2.8), S((gy0 + gy1) / 2, cl + fr + 1.4), HOT, 1.1)
    arrow(S(.45, 6.0), S(.45, 4.0), COOL, .7)
    bg.add_patch(Circle(S(-.3, B["sleeve"]), .04, fc="#fbe3e1", ec=LS, lw=.6))
    lv = LY["light"][1]; Rs(lv - .2, cl - .06, lv + .2, cl, fc="white", ec=INK, lw=.4)
    lb = lambda v, z, t, ha="center", col=INK, fs=3.9: bg.text(*S(v, z), t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.08)
    lb(-.65, zw - .6, "390", fs=4.5); lb(Wb + .5, zw - .6, "441", fs=4.5); lb((gy0 + gy1) / 2, cl + fr + 1.75, "hot air out the grate", col=HOT)
    lb(B["rear"] + B["D"] / 2, B["pad"] + B["H"] + .5, "AC-C", col=SUP); lb(Wb - B["rear"] - B["D"] / 2, B["pad"] + B["H"] + .7, "441-2\nbeyond", col=SUP)
    lb(Wb / 2, -2.35, "gravel 4 in. on fabric, sloped 1/4 in. per ft to a drain at the open end", col=GREY, fs=3.6)
    lb(lv, cl - .45, "light", fs=3.6)
    _chain(bg, S, pv, "u", -1.0, -1, fs=3.6)
    zz = [0, B["pad"], B["pad"] + B["H"], cl]
    for (a_, c_), t in zip(zip(zz[:-1], zz[1:]), ["", ftin(B["H"]) + " unit", ftin(cl - B["pad"] - B["H"]) + " above"]):
        _dimline(bg, S(-1.8, a_), S(-1.8, c_), t, -1, fs=3.6)
    _dimline(bg, S(-2.7, 0), S(-2.7, cl), f"{ftin(cl)} min. clear", -1, fs=3.6)
    _dimline(bg, S(-3.6, 0), S(-3.6, B["sleeve"]), "6'-0\" to the sleeve", -1, fs=3.6)
    _dimline(bg, S(Wb + 1.5, cl), S(Wb + 1.5, cl + fr), "framing", 1, fs=3.4)

    # ============ the rules, beside the section
    xt, yt = 9.75, 7.05
    rules = ["WHAT THE LAYOUT KEEPS (the worst case in brackets, SK-203)",
             f"Space for each unit {inch(ENV['W'])} wide, {inch(ENV['D'])} deep, {inch(ENV['H'])} high.",
             f"Behind each unit 1'-0\" [12 in.]; AC-A and AC-B get {ftin(B['rear'] + back)}.",
             f"Between units 2'-0\" [24 in., service side]; dirt wall to AC-A {ftin(B['end'])} [12 in.].",
             f"Fan fronts of facing units {ftin(B['front'])} apart [{inch(ENV['facing'])}].",
             f"Above the units {ftin(cl - B['pad'] - B['H'])} [{inch(ENV['above'])}]: deck framing {ftin(cl)} over the gravel.",
             "Control-box (service) side of every unit toward the open end.",
             f"Disconnects in a 3'-0\" deep, {ftin(Lb - LY['row_end'])} wide clear space by the door.",
             "441's units sit opposite 390's gaps.",
             "",
             "IF THE GAP OR THE DECK IS SMALLER",
             f"Both rows need {ftin(Wb)} between the house walls. If 441 is",
             f"closer, only 390's three go here: {ftin(LY['only390'])} clear from 390's",
             f"wall (1'-0\" + unit + {inch(ENV['front'])} to a wall in front).",
             f"The deck must give {ftin(cl)} clear. A smaller unit with smaller",
             "clearances (e.g. the Daikin Fit, SK-203) needs less: re-check it.",
             "",
             "MEASURE BEFORE DIGGING",
             "The gap to 441's wall; the deck height; the door's sill height",
             "and swing; where the dirt wall face is (on the line of 390's",
             "east wall or further east). Units are measured from 390."]
    for i, t in enumerate(rules):
        bg.text(xt, yt - i * .128, t, fontsize=4.5, color=INK, va="center", fontweight="bold" if t and t == t.upper() else "normal")

    # ============ 5 + 6 tables
    head(5.4, 3.55, "5  UNIT POSITIONS (outside of each unit's space)")
    rows = [["Unit", "Serves", "Size", "Along the wall *", "Out from its house wall"]]
    for (tag, k, t), x in zip(u390, xs390):
        bk = B["rear"] + (back if x + B["W"] < jog else 0)
        rows.append([tag, SERVES[k], f"{t:g} ton", f"{ftin(x)} to {ftin(x + B['W'])}", f"back {ftin(bk)}, front {ftin(bk + B['D'])} (390)"])
    for (tag, t), x in zip(u441, xs441):
        rows.append([tag, "441 (assumed)", f"{t:g} ton", f"{ftin(x)} to {ftin(x + B['W'])}", f"back {ftin(B['rear'])}, front {ftin(B['rear'] + B['D'])} (441)"])
    yy = table(bg, 5.4, 3.42, [.45, .75, .45, 1.05, 1.6], rows, fs=4.4, rh=.13) - .1
    for t in ["* From the line of 390's east wall (its south-east corner), toward the west.",
              f"Pads {B['padW'] * 12:.0f} x {B['padD'] * 12:.0f} x 3 in., unit centered on its pad. A smaller unit sits centered in its space.",
              f"441's units: {ftin(Wb - B['rear'] - B['D'])} to {ftin(Wb - B['rear'])} out from 390's wall if 441 is {ftin(Wb)} away."]:
        bg.text(5.4, yy, t, fontsize=4.3, color=INK, va="center"); yy -= .12
    head(10.15, 3.55, "6  ELECTRICAL AND SLEEVES")
    rows2 = [["Item", "Wall", "Along *", "Up", "Note"]]
    for k, d_ in zip("ABC", LY["disc390"]):
        tn = SYS[k]["tons"]; rows2.append([f"D-{k}", "390", ftin(d_), "4'-0\"", f"{cd.breaker(ENV[f'mocp{tn:g}'])} A max. (worst case)"])
    for i, d_ in enumerate(LY["disc441"]): rows2.append([f"D-441-{i + 1}", "441", ftin(d_), "4'-0\"", "by 441"])
    rows2.append(["GFCI", "390", ftin(LY["gfci"]), "1'-6\"", "WR, in-use cover"])
    rows2.append(["Light", "deck", ftin(LY["light"][0]), "framing", f"{ftin(LY['light'][1])} out from 390"])
    for k, s_ in zip("ABC", LY["sleeves"]): rows2.append([f"Sleeve {k}", "390", ftin(s_), "6'-0\"", "line set, sealed"])
    table(bg, 10.15, 3.42, [.55, .35, .55, .45, 1.1], rows2, fs=4.3, rh=.118)
    bad = b.clarity(fig, None, None, bg); print("SK-201 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "SK-201", pdf)


# ---------------------------------------------------------------------------------------------- SK-202: the bay between 390 and 441, in 3D


def _proj(az=32, el=30):
    a, e = math.radians(az), math.radians(el)
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    r = np.array([-math.sin(a), math.cos(a), 0.0]); up = np.cross(d, r)
    return d, r, up


class Scene:
    """A small painter's-algorithm drawing in true axonometric: faces sorted back to front."""
    def __init__(self, bg, ox, oy, sc, az=32, el=30):
        self.bg, self.ox, self.oy, self.sc = bg, ox, oy, sc; self.d, self.r, self.up = _proj(az, el); self.faces = []; self.lines = []
    def P(self, p):
        p = np.array(p, float); return (self.ox + p @ self.r * self.sc, self.oy + p @ self.up * self.sc)
    def face(self, pts, fc, ec="#4a4f57", lw=.4, alpha=1.0, cull=True, z=0.0):
        pts = np.array(pts, float); n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        if cull and n @ self.d < 0: return
        self.faces.append((float(pts.mean(0) @ self.d) + z, pts, fc, ec, lw, alpha))
    def box(self, x0, y0, z0, x1, y1, z1, fc, ec="#4a4f57", lw=.4, alpha=1.0, sides=None):
        F = {"bottom": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], "top": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
             "y0": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "y1": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
             "x0": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], "x1": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]}
        for k, f in F.items():
            if sides is None or k in sides:
                self.face(f, fc if not isinstance(fc, dict) else fc.get(k, "white"), ec, lw, alpha)
    def line(self, pts, **kw): self.lines.append((pts, kw))
    def fit(self, x0, y0, x1, y1):
        """Scale and place the scene so all its faces fill the box (inches)."""
        self.ox = self.oy = 0.0; self.sc = 1.0
        pts = np.array([self.P(p) for _d, ps, *_r in self.faces for p in ps])
        w, h = np.ptp(pts[:, 0]), np.ptp(pts[:, 1]); s = min((x1 - x0) / w, (y1 - y0) / h)
        self.sc = s; self.ox = x0 - pts[:, 0].min() * s + ((x1 - x0) - w * s) / 2; self.oy = y0 - pts[:, 1].min() * s + ((y1 - y0) - h * s) / 2
    def note(self, anchor, dx, dy, t, ha="left", fs=5.0, col=INK, bold=False):
        ax_, ay_ = self.P(anchor); x, y = ax_ + dx, ay_ + dy
        self.bg.text(x, y, t, fontsize=fs, color=col, ha=ha, va="center", fontweight="bold" if bold else "normal", linespacing=1.15)
        self.bg.plot([x + (.04 if ha == "right" else -.04), ax_], [y, ay_], color=GREY, lw=.35); self.bg.add_patch(Circle((ax_, ay_), .025, fc=GREY, ec="none"))
    def margin_notes(self, notes, xl, xr, ytop, ybot, fs=4.9):
        """Labels stacked in the left and right margins, each with a leader to its point: notes = [(anchor, side, text, colour, bold)]."""
        for sd in ("L", "R"):
            items = sorted([n_ for n_ in notes if n_[1] == sd], key=lambda n_: -self.P(n_[0])[1])
            y = ytop
            for anchor, _s, t, col, bold in items:
                nl = t.count("\n") + 1; h = nl * .12; ax_, ay_ = self.P(anchor)
                yc = min(y - h / 2, max(ay_, ybot + h / 2)); y = yc - h / 2 - .1
                x = xl if sd == "L" else xr
                self.bg.text(x, yc, t, fontsize=fs, color=col, ha="right" if sd == "L" else "left", va="center", fontweight="bold" if bold else "normal", linespacing=1.15)
                self.bg.plot([x + (.05 if sd == "L" else -.05), ax_], [yc, ay_], color=GREY, lw=.35)
                self.bg.add_patch(Circle((ax_, ay_), .025, fc=GREY, ec="none"))
    def draw(self):
        for _dp, pts, fc, ec, lw, al in sorted(self.faces, key=lambda t: t[0]):
            self.bg.add_patch(MPoly([self.P(p) for p in pts], closed=True, fc=fc, ec=ec, lw=lw, alpha=al))
        for pts, kw in self.lines:
            q_ = [self.P(p) for p in pts]; self.bg.plot([a_[0] for a_ in q_], [a_[1] for a_ in q_], **kw)
    def arrow(self, p, q_, col, lw=.9):
        self.bg.annotate("", xy=self.P(q_), xytext=self.P(p), arrowprops=dict(arrowstyle="-|>,head_length=0.4,head_width=0.2", color=col, lw=lw))
    def text(self, p, t, to=None, ha="left", fs=5.0, col=INK, bold=False):
        x, y = self.P(p)
        self.bg.text(x, y, t, fontsize=fs, color=col, ha=ha, va="center", fontweight="bold" if bold else "normal", linespacing=1.15)
        if to is not None:
            tx, ty = self.P(to); self.bg.plot([x + (.05 if ha == "right" else -.05), tx], [y, ty], color=GREY, lw=.35)


def bay_air():
    """The airflow calculation for the bay with the worst-case unit (SK-202)."""
    LY = bay_layout(); B = BAY; rows = []
    for tag, k, t in LY["u390"]: rows.append((tag, SERVES[k], t) + cond_heat(t) + (cfm_hi(t), cfm_lo(t)))
    for tag, t in UNITS_441: rows.append((tag, "441 (assumed)", t) + cond_heat(t) + (cfm_hi(t), cfm_lo(t)))
    n390 = len(LY["u390"]); s390 = [sum(r[i] for r in rows[:n390]) for i in (3, 4, 5, 6, 7)]; sall = [sum(r[i] for r in rows) for i in (3, 4, 5, 6, 7)]
    g0, g1, gy0, gy1 = LY["grate"]; inlet = LY["Wb"] * B["clear"]; grate = (g1 - g0) * (gy1 - gy0); free = grate * GRATE_OPEN
    inlet390 = (LY["only390"]) * B["clear"]; alt = .964                                          # Morgantown about 1,000 ft: air 3.6 % thinner
    rise = max(r[5] / (1.08 * r[7]) for r in rows)
    # warm air that a single opening lets out by itself (two-way flow, Cd 0.6): Q = Cd/3 x W x sqrt(g dT H^3 / T)
    Wm, Hm = LY["Wb"] * .3048, B["clear"] * .3048; exch = .6 / 3 * Wm * math.sqrt(9.81 * rise / 1.8 * Hm ** 3 / 313) * 2118.9
    return dict(rows=rows, s390=s390, sall=sall, inlet=inlet, grate=grate, free=free, inlet390=inlet390, alt=alt, rise=rise, exch=exch,
                v_in=sall[3] / inlet, v_gr=sall[3] / free, v_in390=s390[3] / inlet390, v_gr390=s390[3] / free, vp=(sall[3] / free / 4005) ** 2)


def site_sheet(pdf):
    LY = bay_layout(); B = BAY; Lb, Wb, door = LY["Lb"], LY["Wb"], LY["door"]; xs390, xs441 = LY["xs390"], LY["xs441"]; g0, g1, gy0, gy1 = LY["grate"]
    u390 = LY["u390"]; u441 = UNITS_441; A = bay_air(); HOT = "#c2570c"
    cl = B["clear"]; dk = cl + B["frame"] + .15
    notes = [("This sheet", ["The bay under the rear deck between", "390 and 441 in 3D, the unit picked", "for it, and the airflow (CFM)", "calculation done with that unit."]),
             ("Dimensions", ["Every position and height is on", "SK-201. Measure the real gap to", "441 and the deck height before", "digging."]),
             ("Unit", [f"Designed for the worst case of {NUSE}", f"usable units ({len(cd.UNITS)} compared, SK-203); any", "unit inside it whose manual allows", "a deck over it can go in."])]
    fig, bg, _ = b.bsheet("SK-202", "Condenser bay: 3D, unit and airflow", 0, notes, sub="Rear yard · 390 Forest Ave and 441 Dallas St")
    _scale(fig, "3D not to scale; unit 1/2 in. = 1 ft · on 11 x 17")
    bg.text(.5, 10.25, "CONDENSER BAY BETWEEN 390 AND 441: 3D VIEW, THE UNIT AND THE AIRFLOW (CFM) CALCULATION", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")
    head(.5, 9.95, "1  CUT-AWAY 3D VIEW FROM THE OPEN END (441 drawn see-through)")
    sc = Scene(bg, 0, 0, 1.0, az=38, el=33)
    sc.box(-7, -2, 0, 0, Wb + 2, dk, {"x1": "#c8a97e", "top": "#9fbf87", "y0": "#b9976a", "y1": "#b9976a"}, ec="#7a5c36")
    sc.face([(Lb, -2, 0), (Lb + 6, -2, 0), (Lb + 6, Wb + 2, 0), (Lb, Wb + 2, 0)], "#cfe3bf", ec="#8aa374", cull=False, z=-40)
    sc.face([(0, 0, 0), (Lb, 0, 0), (Lb, Wb, 0), (0, Wb, 0)], "#ddd6c6", ec="#8a7f68", cull=False, z=-30)
    sc.box(0, -7, 0, Lb + 6, 0, 12.5, {"y1": "#e7e2d3", "top": "#cfc8b4", "x1": "#d9d3c1"}, ec="#6b6555")
    sc.face([(0, 0, 0), (Lb + 6, 0, 0), (Lb + 6, 0, 2.0), (0, 0, 2.0)], "#c9c2b0", ec="#6b6555", z=.05)
    sc.face([(door[0], 0, 0), (door[1], 0, 0), (door[1], 0, 6.67), (door[0], 0, 6.67)], "#8d6e4f", ec="#4a3a2a", z=.1)
    for x0 in xs390:
        pm = (B["padD"] - B["D"]) / 2; pw = (B["padW"] - B["W"]) / 2
        sc.box(x0 - pw, B["rear"] - pm, 0, x0 + B["W"] + pw, B["rear"] + B["D"] + pm, B["pad"], "#bfc4ca", ec="#6b7480", lw=.3)
        sc.box(x0, B["rear"], B["pad"], x0 + B["W"], B["rear"] + B["D"], B["pad"] + B["H"], {"y1": "white", "top": "#eef0f2", "x1": "#e3e6ea", "x0": "#e3e6ea"}, ec=SUP, lw=.7)
    for x0 in xs441:
        pm = (B["padD"] - B["D"]) / 2; pw = (B["padW"] - B["W"]) / 2
        sc.box(x0 - pw, Wb - B["rear"] - B["D"] - pm, 0, x0 + B["W"] + pw, Wb - B["rear"] + pm, B["pad"], "#bfc4ca", ec="#6b7480", lw=.3)
        sc.box(x0, Wb - B["rear"] - B["D"], B["pad"], x0 + B["W"], Wb - B["rear"], B["pad"] + B["H"], {"y1": "#e3e6ea", "top": "#eef0f2", "x1": "#e3e6ea", "x0": "#e3e6ea", "y0": "white"}, ec=SUP, lw=.7)
    for yy_, dl_ in ((0.02, LY["disc390"]), (Wb - .02, LY["disc441"])):
        for x_ in dl_: sc.face([(x_, yy_, B["dbot"]), (x_ + .5, yy_, B["dbot"]), (x_ + .5, yy_, B["dbot"] + .75), (x_, yy_, B["dbot"] + .75)], "#3a3f47", ec=INK, cull=False, z=.2)
    sc.box(-.2, -.2, cl, Lb + .3, Wb + .2, cl + B["frame"], {"x1": "#e7d7b8", "top": "#e7d7b8", "y1": "#e7d7b8"}, ec="#8a6a3a", lw=.5, alpha=.22, sides=("x1",))
    sc.face([(-.2, -.2, dk), (Lb + .3, -.2, dk), (Lb + .3, Wb + .2, dk), (-.2, Wb + .2, dk)], "#d9c7a7", ec="#8a6a3a", lw=.6, alpha=.28, cull=False, z=30)
    sc.face([(g0, gy0, dk + .02), (g1, gy0, dk + .02), (g1, gy1, dk + .02), (g0, gy1, dk + .02)], "#6b7480", ec=INK, lw=.6, alpha=.55, cull=False, z=31)
    for xg in np.arange(g0 + .5, g1, .5): sc.line([(xg, gy0, dk + .03), (xg, gy1, dk + .03)], color="white", lw=.35, alpha=.9)
    for pp in ((Lb + .1, .25), (Lb + .1, Wb - .25)): sc.box(pp[0] - .25, pp[1] - .25, 0, pp[0] + .25, pp[1] + .25, cl, "#b08d5a", ec="#6b5235", lw=.4)
    for e_ in ([(-2, Wb, 0), (Lb + 4, Wb, 0), (Lb + 4, Wb, 13), (-2, Wb, 13), (-2, Wb, 0)], [(Lb + 4, Wb, 0), (Lb + 4, Wb + 9, 0), (Lb + 4, Wb + 9, 13), (Lb + 4, Wb, 13)],
               [(-2, Wb, 13), (-2, Wb + 9, 13), (Lb + 4, Wb + 9, 13)]):
        sc.line(e_, color="#6b7480", lw=.6, ls=(0, (4, 2)))
    sc.fit(2.45, 6.05, 6.25, 9.75); sc.draw()
    for yy_ in (3.4, Wb - 3.4): sc.arrow((Lb + 5.5, yy_, 1.2), (Lb - 2.0, yy_, 1.2), RET, 1.1)
    for x0 in xs390: sc.arrow((x0 + B["W"] / 2, B["rear"] + B["D"] + .1, 1.6), (x0 + B["W"] / 2, gy0 + .4, 2.2), HOT, 1.1)
    for x0 in xs441: sc.arrow((x0 + B["W"] / 2, Wb - B["rear"] - B["D"] - .1, 1.6), (x0 + B["W"] / 2, gy1 - .4, 2.2), HOT, 1.1)
    for xa in (4.0, 8.5, 13.0): sc.arrow((xa, (gy0 + gy1) / 2, 3.4), (xa, (gy0 + gy1) / 2, dk + 3.0), HOT, 1.2)
    sc.margin_notes([
        ((Lb / 2, -3.5, 12.5), "L", "390 FOREST AVE (rear building)\nits lower flat's south wall is\none side of the bay", INK, True),
        ((xs390[0] + B["W"] / 2, B["rear"], B["pad"] + B["H"] * .6), "L", "AC-A, AC-B, AC-C (worst-case\nsize) on pads, 1'-0\" off 390's wall", INK, False),
        ((-.1, Wb * .45, dk * .55), "L", "DIRT WALL at the back:\nretaining wall, drained\nbehind (engineer)", INK, False),
        ((LY["disc390"][1], 0, B["dbot"] + .4), "L", "Disconnects at the open end,\nboth walls, 3'-0\" clear in front", INK, False),
        (((door[0] + door[1]) / 2, 0, 3.0), "L", "Lower flat's entrance door,\njust past the open end", INK, False),
        ((Lb + 3, Wb * .55, .1), "L", "OPEN END: cool air comes in.\nNever closed in, no lattice,\nnothing stored", INK, False),
        ((Lb / 2, Wb + 4.5, 13), "R", "441 DALLAS ST (see-through)\nits north wall is the\nother side of the bay", INK, True),
        (((g0 + g1) / 2, gy1, dk), "R", f"GRATE in the deck over the\nmiddle, {ftin(gy1 - gy0)} x {ftin(g1 - g0)}:\nhot air goes out the top", "#8a3d0a", False),
        ((Lb, Wb, cl + .4), "R", f"New deck framing {ftin(cl)} min.\nabove the gravel; posts at\nthe open-end corners", INK, False),
        ((xs441[1] + B["W"] / 2, Wb - 1.7, B["pad"] + B["H"]), "R", "441's two units on 441's wall,\nopposite the gaps in 390's row", INK, False)],
        2.3, 6.4, 9.75, 6.05)
    bg.annotate("", xy=(6.85, 5.93), xytext=(6.45, 5.93), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=RET, lw=1)); bg.text(6.92, 5.93, "cool air in", fontsize=5.0, color=INK, va="center")
    bg.annotate("", xy=(7.75, 5.93), xytext=(7.35, 5.93), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=HOT, lw=1)); bg.text(7.82, 5.93, f"hot air out (+{DT_COND:.0f} F)", fontsize=5.0, color=INK, va="center")

    # ---------------- 2 the airflow calculation
    xc, yc = 8.6, 9.95
    head(xc, yc, "2  AIRFLOW (CFM) CALCULATION FOR THE WORST-CASE UNIT (SK-203)")
    yy = yc - .2
    bg.text(xc, yy, f"A. Heat each unit throws out (full load, hottest day) and the air its fan moves: worst EER2 {ENV['eer2']:g}, most and least fan air found", fontsize=4.9, fontweight="bold", color=INK, va="center"); yy -= .1
    rows = [["Unit", "Serves", "Size", "Cooling", "Power", "Heat out", "Fan air, most", "Fan air, least", "Rise F"],
            ["", "", "", "Btu/h", "W = cool / EER2", "Btu/h = cool + W x 3.412", f"CFM ({ENV['cfm_ton_hi']:,.0f} / ton)", f"CFM ({ENV['cfm_ton_lo']:,.0f} / ton)", "least air"]]
    for tag, sv, t, cap, w, h, hi, lo in A["rows"]:
        rows.append([tag, sv, f"{t:g} t", f"{cap:,.0f}", f"{w:,.0f}", f"{h:,.0f}", f"{hi:,.0f}", f"{lo:,.0f}", f"{h / (1.08 * lo):.1f}"])
        if tag == u390[-1][0]: rows.append(["390", "three flats", "", f"{A['s390'][0]:,.0f}", f"{A['s390'][1]:,.0f}", f"{A['s390'][2]:,.0f}", f"{A['s390'][3]:,.0f}", f"{A['s390'][4]:,.0f}", ""])
    rows.append(["BAY", "all five", "", f"{A['sall'][0]:,.0f}", f"{A['sall'][1]:,.0f}", f"{A['sall'][2]:,.0f}", f"{A['sall'][3]:,.0f}", f"{A['sall'][4]:,.0f}", ""])
    yy = table(bg, xc, yy - .02, [.34, .52, .3, .42, .55, .8, .62, .62, .38], rows, fs=4.3, rh=.128) - .14
    steps = [("B. Fresh air in at the open end (most air)", [
                 f"Opening = width x clear height = {ftin(Wb)} x {ftin(cl)} = {A['inlet']:.1f} sf.",
                 f"Speed = {A['sall'][3]:,.0f} CFM / {A['inlet']:.1f} sf = {A['v_in']:.0f} ft/min (about {A['v_in'] * 60 / 5280:.1f} mph). Target under 300: OK."]),
             ("C. Hot air out through the grate (most air)", [
                 f"Grate = {ftin(gy1 - gy0)} x {ftin(g1 - g0)} = {A['grate']:.1f} sf; heel-proof bar grating about {GRATE_OPEN:.0%} open = {A['free']:.1f} sf free.",
                 f"Speed = {A['sall'][3]:,.0f} / {A['free']:.1f} = {A['v_gr']:.0f} ft/min. Target under 400: OK. Pressure lost = ({A['v_gr']:.0f} / 4005)²",
                 f"= {A['vp']:.3f} in. of water: tiny, the fans push it easily."]),
             ("D. If some hot air loops back to the coils (least air: the hottest)", [
                 f"Air leaves the fans {A['rise']:.0f} F above outdoors. Say 20 % loops back: coils take in air {.2 * A['rise']:.1f} F hotter; output drops about 1 % per F.",
                 f"Upper flat (AC-C) on a 105 F day: {mq.CAP_105 * 24000:,.0f} Btu/h x {1 - .01 * .2 * A['rise']:.3f} = {mq.CAP_105 * 24000 * (1 - .01 * .2 * A['rise']):,.0f} against {SYS['C']['ext']['Ct']:,.0f} needed (M-002)",
                 f"= {mq.CAP_105 * 24000 * (1 - .01 * .2 * A['rise']) / SYS['C']['ext']['Ct']:.0%}: still above the 90 % the sizing allows on a record day. Coils see {105 + .2 * A['rise']:.0f} F: under the {ENV['tmax']:.0f} F limit."]),
             ("E. Checks", [
                 f"Morgantown is about 1,000 ft up: air 3.6 % thinner, so about {A['sall'][3] / A['alt']:,.0f} CFM; speeds {A['v_in'] / A['alt']:.0f} and {A['v_gr'] / A['alt']:.0f} ft/min, still OK.",
                 f"Only 390's three units here: {A['s390'][3]:,.0f} CFM; open end {ftin(LY['only390'])} x {ftin(cl)} = {A['inlet390']:.1f} sf, {A['v_in390']:.0f} ft/min; grate {A['v_gr390']:.0f} ft/min.",
                 f"Without the grate the open end alone lets out only about {A['exch']:,.0f} CFM of warm air (natural flow): the rest would loop back.",
                 "The unit bought: use its AHRI EER2 and listed fan CFM; anything better than these worst cases only adds margin."])]
    for hd, lines in steps:
        bg.text(xc, yy, hd, fontsize=5.0, fontweight="bold", color=INK, va="center"); yy -= .125
        for ln in lines: bg.text(xc + .1, yy, ln, fontsize=4.5, color=INK, va="center"); yy -= .113
        yy -= .04

    # ---------------- 3 the worst-case unit space
    xu, yu = 8.6, 4.85
    head(xu, yu, "3  THE WORST-CASE UNIT SPACE AND ITS CLEARANCES (Daikin Fit dashed inside, for scale)")
    su = .32; fx0, fy0 = 8.95, 3.15; W_, H_, D_ = B["W"], B["H"], B["D"]
    bg.add_patch(Rectangle((fx0, fy0), W_ * su, H_ * su, fc="white", ec=SUP, lw=.9))
    fw, fh = FIT["W"] / 12 * su, FIT["H"] / 12 * su
    bg.add_patch(Rectangle((fx0 + (W_ * su - fw) / 2, fy0), fw, fh, fc="none", ec=GREY, lw=.6, ls=(0, (2, 1.5))))
    bg.text(fx0 + W_ * su / 2, fy0 + fh + .07, "Daikin Fit", fontsize=3.8, color=GREY, ha="center", va="center")
    bg.text(fx0 + W_ * su / 2, fy0 + H_ * su + .1, "FRONT: the fan side", fontsize=4.2, color=SUP, ha="center", va="center")
    _dimline(bg, (fx0, fy0 - .12), (fx0 + W_ * su, fy0 - .12), inch(ENV["W"]) + " wide", -1, fs=4.1)
    _dimline(bg, (fx0 - .12, fy0), (fx0 - .12, fy0 + H_ * su), inch(ENV["H"]) + " high", 1, fs=4.1)
    sx0 = fx0 + W_ * su + .45
    bg.add_patch(Rectangle((sx0, fy0), D_ * su, H_ * su, fc="#eef0f2", ec=SUP, lw=.9))
    bg.text(sx0 + D_ * su / 2, fy0 + H_ * su + .1, "SIDE", fontsize=4.2, color=SUP, ha="center", va="center")
    _dimline(bg, (sx0, fy0 - .12), (sx0 + D_ * su, fy0 - .12), inch(ENV["D"]), -1, fs=4.1)
    bg.annotate("", xy=(sx0 + D_ * su + .2, fy0 + H_ * su + .32), xytext=(sx0 + D_ * su + .2, fy0 + H_ * su), arrowprops=dict(arrowstyle="-|>,head_length=0.2,head_width=0.1", color=INK, lw=.5))
    bg.text(sx0 + D_ * su + .28, fy0 + H_ * su + .16, f"{inch(ENV['above'])} clear\nabove (deck)", fontsize=3.8, color=INK, ha="left", va="center", linespacing=1.05)
    sp = .14; px0, py0 = 11.5, 2.4; Q = lambda u, v: (px0 + u * sp, py0 + v * sp); nx = W_ + B["gap"]; ue = nx + 1.0
    rr = B["rear"]
    bg.add_patch(Rectangle(Q(-.3, -.6), (ue + .3) * sp, .6 * sp, fc="#e7e2d3", ec="#6b6555", lw=.4))
    bg.add_patch(Rectangle(Q(0, rr), W_ * sp, D_ * sp, fc="white", ec=SUP, lw=.8))
    bg.plot([Q(ue, 0)[0], Q(nx, 0)[0], Q(nx, 0)[0], Q(ue, 0)[0]], [Q(0, rr)[1], Q(0, rr)[1], Q(0, rr + D_)[1], Q(0, rr + D_)[1]], color=SUP, lw=.6, ls=(0, (2, 1.5)))
    yf = rr + D_
    for k_ in (.3, .7): bg.annotate("", xy=Q(W_ * k_, yf + 2.4), xytext=Q(W_ * k_, yf + .1), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color=HOT, lw=.6))
    for yl_, t_ in ((yf + B["front1"], f"a wall: {inch(ENV['front'])}"), (yf + B["front"], f"facing units: {inch(ENV['facing'])}")):
        bg.plot([Q(-.3, 0)[0], Q(ue, 0)[0]], [Q(0, yl_)[1]] * 2, color=INK, lw=.5, ls=(0, (3, 2)))
        bg.text(*Q(ue + .2, yl_), t_, fontsize=3.8, color=INK, ha="left", va="center")
    _dimline(bg, Q(W_, rr + D_ / 2), Q(nx, rr + D_ / 2), "24 in.", 1, fs=3.7)
    bg.text(*Q(-.5, rr / 2), "12 in. behind", fontsize=3.7, color=INK, ha="right", va="center")
    bg.plot([Q(-.45, 0)[0], Q(0, 0)[0]], [Q(0, rr / 2)[1]] * 2, color=GREY, lw=.3)
    bg.text(*Q(ue / 2, -1.6), "house wall (plan, 1/7 in. = 1 ft)", fontsize=3.8, color=INK, ha="center", va="center")
    bg.text(*Q(W_ / 2, rr + D_ / 2), "unit", fontsize=3.7, color=SUP, ha="center", va="center")
    bg.text(*Q(-.5, yf + B["front"] / 2), "in front\nof the fan", fontsize=3.7, color=INK, ha="right", va="center", linespacing=1.05)
    spec = [f"The space each unit gets: the largest width (Rheem), depth (Rheem) and height (Samsung) of the",
            f"{NUSE} usable R-454B / R-32 side-discharge units ({len(cd.UNITS)} compared), with the largest clearances (Samsung, Midea, Rheem).",
            f"Electrical worst case: 1.5 ton {ENV['mca1.5']:g} A MCA, {cd.breaker(ENV['mocp1.5'])} A breaker; 2 ton {ENV['mca2']:g} A MCA, {cd.breaker(ENV['mocp2'])} A breaker.",
            f"Pads {B['padW'] * 12:.0f} x {B['padD'] * 12:.0f} x 3 in. for up to {ENV['wt']:.0f} lb. Example that fits: Daikin Fit DC6VSS1810A / 2410A (R-32)."]
    for i, t_ in enumerate(spec): bg.text(xu, 2.0 - i * .115, t_, fontsize=4.4, color=INK, va="center")

    # ---------------- 4 condenser types
    xt, yt = .55, 5.35
    head(xt, yt, "4  TYPES OF CONDENSER: WHICH ONE GOES UNDER A DECK")
    def unit_icon(x, y, kind):
        bg.add_patch(Rectangle((x, y), .55, .55 if kind == "top" else .5, fc="white", ec=SUP, lw=.8))
        bg.plot([x - .15, x + .75], [y + 1.05, y + 1.05], color="#8a6a3a", lw=2.0)
        if kind == "top":
            bg.add_patch(Circle((x + .275, y + .55), .17, fc="white", ec=SUP, lw=.5))
            bg.annotate("", xy=(x + .275, y + 1.0), xytext=(x + .275, y + .6), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color=HOT, lw=.9))
            bg.annotate("", xy=(x + .08, y + .62), xytext=(x + .22, y + .98), arrowprops=dict(arrowstyle="-|>,head_length=0.2,head_width=0.1", color=HOT, lw=.6, ls=(0, (2, 1))))
        else:
            bg.add_patch(Circle((x + .55, y + .25), .17, fc="white", ec=SUP, lw=.5))
            bg.annotate("", xy=(x + 1.15, y + .25), xytext=(x + .6, y + .25), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color=HOT, lw=.9))
        bg.annotate("", xy=(x - .02, y + .25), xytext=(x - .35, y + .25), arrowprops=dict(arrowstyle="-|>,head_length=0.2,head_width=0.1", color=RET, lw=.7))
    unit_icon(xt + .45, yt - 1.45, "top"); unit_icon(xt + 4.35, yt - 1.4, "side")
    t1 = ["TOP-DISCHARGE (the usual round or square unit, fan on top)", "Hot air blows straight up. Under a deck it hits the boards and", "comes back into the coil: the unit overheats, loses capacity and", "shuts off on hot days. Needs about 5 ft open above it.", "NOT FOR THIS BAY."]
    t2 = ["SIDE-DISCHARGE (low, wide unit, fan on the front)", "Hot air blows out the front, so a deck over it is fine. Made", "for tight spots. USE ONE whose manual allows a deck over", "it (Daikin Fit, Samsung Hylex: SK-203). Mitsubishi, LG and", "Lennox limit what may hang over them: not under this deck."]
    for j_, t in enumerate(t1): bg.text(xt + 1.4, yt - .3 - j_ * .13, t, fontsize=4.8 if j_ else 5.0, color="#b3261e" if j_ == 4 else INK, va="center", fontweight="bold" if j_ in (0, 4) else "normal")
    for j_, t in enumerate(t2): bg.text(xt + 5.3, yt - .3 - j_ * .13, t, fontsize=4.8 if j_ else 5.0, color=INK, va="center", fontweight="bold" if j_ == 0 else "normal")

    # ---------------- 5 needs
    yy = 3.35; xx = .55
    head(xx, yy, "5  WHAT THE BAY NEEDS (minimums; bigger is fine)"); yy -= .16
    needs = [f"Size: {ftin(Wb)} between 390's and 441's walls, {ftin(Lb)} from the dirt wall to the lower flat's door, {ftin(B['clear'])} clear under the deck framing.",
             f"Units: side-discharge, R-454B or R-32, inside the worst case of SK-203 and allowed under a deck; 1'-0\" off each wall, 2'-0\" apart, fronts {ftin(B['front'])} apart.",
             f"Grate {ftin(gy1 - gy0)} x {ftin(g1 - g0)} over the middle aisle: heel-proof bar grating about 60 % open, safe to walk on. Keep it clear of rugs, planters and furniture.",
             f"Airflow (section 2): {A['sall'][3]:,.0f} CFM (most) and {A['sall'][2]:,.0f} Btu/h with all five worst-case units; {A['v_in']:.0f} ft/min in at the open end, {A['v_gr']:.0f} ft/min out the grate.",
             "Open end: fully open to the yard, no lattice or door; disconnects there with 3'-0\" clear in front; GFCI receptacle and a light in the bay.",
             "Dirt wall: a real retaining wall (block or concrete, drained behind) designed for the cut; deck posts at the open-end corners only.",
             "Floor: 4 in. gravel on fabric, sloped to a drain or daylight at the open end; pads 3 in. above it. No dryer or bath caps into the bay.",
             f"If the gap between the houses is under {ftin(Wb)}: only 390's three units here ({ftin(LY['only390'])} clear from 390's wall); 441's go in its own yard."]
    for i, t in enumerate(needs):
        for j_, ln in enumerate(b.wrap(t, 150)): bg.text(xx + (.15 if j_ else 0), yy - j_ * .12, (f"{i + 1}  " if not j_ else "") + ln, fontsize=4.8, color=INK, va="center")
        yy -= .12 * len(b.wrap(t, 150)) + .02
    bad = b.clarity(fig, None, None, bg); print("SK-202 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "SK-202", pdf)


# ---------------------------------------------------------------------------------------------- SK-204: the deck over the bay, with the wood slat panel
DECK = dict(board=1 / 12, joist=9.25 / 12, slat_w=.75, slat_d=3.5, gap=.5, jsp=16.0, fit_above=20.0)    # 5/4 boards, 2x10 joists at 16 in.; slats 1x4 on edge


def deck_geom():
    """The deck and the checks, on the measured site (county footprints and LiDAR, b390_site)."""
    import b390_site as st
    LY = bay_layout(); D_ = DECK; door = LY["door"]
    zdk = st.ground((door[0] + door[1]) / 2, .5)                                 # deck at the lower flat's door sill, taken at the ground by the door
    under = zdk - D_["board"] - D_["joist"]
    fitH = FIT["H"] / 12; fit_clear = (3 + FIT["H"] + D_["fit_above"]) / 12
    floor_fit = under - fit_clear; floor_wc = under - BAY["clear"]
    pan = dict(u0=1.0, u1=1.0 + 10 * D_["jsp"] / 12)                            # 10 joist bays
    open_ = D_["gap"] / (D_["slat_w"] + D_["gap"]) * (D_["jsp"] - 1.5) / D_["jsp"]
    units = []; x = 1.0
    for i in range(3):
        f = st.face441(x + FIT["W"] / 24); vb = f - 1.0; units.append((x, vb - FIT["D"] / 12, vb)); x += FIT["W"] / 12 + 2.0
    vfront = max(u_[1] for u_ in units); vedge = vfront - 70 / 12
    pan["v0"], pan["v1"] = (vedge + vfront) / 2 - 2.0, (vedge + vfront) / 2 + 2.0
    area = (pan["u1"] - pan["u0"]) * 4.0; free = area * open_
    A = bay_air()
    return dict(st=st, zdk=zdk, under=under, fit_clear=fit_clear, floor_fit=floor_fit, floor_wc=floor_wc, pan=pan, open_=open_, area=area, free=free,
                units=units, vedge=vedge, vfront=vfront, cfm3=A["s390"][3], v3=A["s390"][3] / free, door=door)


def deck_sheet(pdf):
    G = deck_geom(); st = G["st"]; S = st.site(); D_ = DECK; LY = bay_layout(); door = G["door"]; pan = G["pan"]; HOT, COOL = "#c2570c", RET
    face = st.face441; zdk = G["zdk"]
    notes = [("This sheet", ["The deck over the condenser bay: how", "it looks from the top with a wood slat", "panel instead of a metal grate, how the", "panel is built, and whether the units fit", "the real gap between the houses."]),
             ("Measured from", ["County building outlines (roof edges", "from aerial photos) and the state 1 m", "LiDAR ground model. Good to about a", "foot: survey before building."]),
             ("Levels", [f"Deck taken at the lower flat's door", f"sill, at the ground by the door (LiDAR", f"EL {zdk:.1f} ft). Depths are below the", "deck surface. Verify on site."])]
    fig, bg, _ = b.bsheet("SK-204", "Deck over the bay: top view and slat panel", 0, notes, sub="Rear yard · 390 Forest Ave and 441 Baird St")
    _scale(fig, "As noted · on 11 x 17")
    bg.text(.5, 10.25, "THE DECK OVER THE CONDENSER BAY: TOP VIEW, WOOD SLAT PANEL, AND WHETHER IT FITS THE REAL GAP", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.2, fontweight="bold", color=INK, va="center")
    def arrow(p, q_, col, lw=.7):
        bg.annotate("", xy=q_, xytext=p, arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=col, lw=lw))
    from shapely.geometry import box as sbox
    def north(x, y):
        d_ = np.array([-S["s"][1], S["w"][1]]); d_ = d_ / np.linalg.norm(d_)
        arrow((x - d_[0] * .14, y - d_[1] * .14), (x + d_[0] * .14, y + d_[1] * .14), INK, .9)
        bg.text(x + d_[0] * .27, y + d_[1] * .27, "N", fontsize=5.2, fontweight="bold", color=INK, ha="center", va="center")
    def poly_(T, g, **kw):
        for P_ in (g.geoms if hasattr(g, "geoms") else [g]): bg.add_patch(MPoly([T(x, y) for x, y in P_.exterior.coords], closed=True, **kw))

    # ============ 1 SITE PLAN (1 in. = 20 ft), turned like the floor plans
    s1 = .05; X1, Y1 = 2.75, 7.85; P1 = lambda u, v: (X1 - v * s1, Y1 + u * s1)
    head(.5, 9.95, "1  THE TWO HOUSES AS MAPPED (county outlines, 1 in. = 20 ft)")
    for g in S["others"]:
        gc = g.intersection(sbox(-8, -40, 32, 45))
        if not gc.is_empty and gc.area > 1: poly_(P1, gc, fc="#f3f4f6", ec="#c3c8ce", lw=.3)
    poly_(P1, S["parcel"], fc="none", ec="#b3261e", lw=.6, ls=(0, (5, 2, 1, 2)))
    poly_(P1, S["b390"], fc="#e7e2d3", ec="#6b6555", lw=.6); poly_(P1, S["b441"], fc="#eef0f2", ec="#6b7480", lw=.6)
    deckg = Polygon([(0, 0), (24.7, 0), (24.7, face(24.0)), (18.7, face(19.0)), (18.7, face(18.0)), (0, face(0.0))])
    poly_(P1, deckg, fc="#d9c7a7", ec="#8a6a3a", lw=.5)
    bg.text(*P1(14, -18), "390 FOREST AVE\nrear building", fontsize=4.3, fontweight="bold", color=INK, ha="center", va="center", linespacing=1.05)
    bg.text(*P1(13, 28), "441 BAIRD ST", fontsize=4.3, fontweight="bold", color=INK, ha="center", va="center")
    bg.text(*P1(9, 6.0), "deck", fontsize=4.0, color="#6b5235", ha="center", va="center", rotation=90)
    bg.text(*P1(-6.5, 30), "parcel line (county)", fontsize=3.8, color="#b3261e", ha="center", va="center")
    for u_ in (0.0, 18.0):
        _dimline(bg, P1(u_ - .4 if u_ == 0 else u_ + .4, 0), P1(u_ - .4 if u_ == 0 else u_ + .4, face(u_)), "", 1)
    bg.text(*P1(-2.0, face(0) / 2), f"{ftin(face(0))}", fontsize=3.9, color=INK, ha="center", va="center")
    bg.text(*P1(20.2, face(18) / 2), f"{ftin(face(18))}", fontsize=3.9, color=INK, ha="center", va="center")
    bg.text(*P1(27.4, 7.8), f"{ftin(face(22))} where 441 steps back", fontsize=3.7, color=INK, ha="center", va="center")
    north(.85, 9.45)
    bg.text(.5, 7.25, "Roof edge to roof edge; the walls are a little further apart (eaves). Both houses are on parcel 29-83.", fontsize=4.2, color=GREY, va="center")

    # ============ 2 SECTION ACROSS THE GAP at AC-C's line (3/16 in. = 1 ft)
    u_s = 13.0; fs_ = face(u_s); s2 = .1875; X2, Y2 = 8.35, 7.2
    zr = lambda z: (z - (zdk - 10.5))
    P2 = lambda v, z: (X2 - v * s2, Y2 + zr(z) * s2)
    head(4.95, 9.95, "2  SECTION ACROSS THE GAP AT AC-C (3/16 in. = 1 ft), LOOKING WEST")
    vs = np.linspace(0, fs_, 30); gz = [st.ground(u_s, max(v, .3)) for v in vs]
    zbot = zdk - 10.5
    bg.add_patch(MPoly([P2(0, zbot)] + [P2(v, z) for v, z in zip(vs, gz)] + [P2(fs_, zbot)], closed=True, fc="#e4dccb", ec="none"))
    bg.plot([P2(v, 0)[0] for v in vs], [P2(0, z)[1] for z in gz], color="#7a5c36", lw=.8)
    def Rz(v0, z0, v1, z1, **kw):
        (a_, b_), (c_, d_) = P2(v0, z0), P2(v1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    Rz(-1.6, zbot, 0, zdk + 3.0, fc="#e7e2d3", ec="#6b6555", lw=.5); Rz(fs_, zbot, fs_ + 1.6, zdk + 3.0, fc="#eef0f2", ec="#6b7480", lw=.5)
    Rz(0, G["under"], fs_, zdk - D_["board"], fc="#f1e7d6", ec="#8a6a3a", lw=.5); Rz(0, zdk - D_["board"], fs_, zdk, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    Rz(pan["v0"], G["under"] + (D_["joist"] - D_["slat_d"] / 12) , pan["v1"], zdk, fc="#efe6d6", ec=INK, lw=.4, hatch="||||")
    ff = G["floor_fit"]; ve = G["vedge"]
    gedge = st.ground(u_s, ve)
    bg.add_patch(MPoly([P2(ve, ff), P2(fs_, ff), P2(fs_, st.ground(u_s, fs_ - .3)), P2(ve, gedge)], closed=True, fc="white", ec="none"))
    bg.plot([P2(ve, 0)[0], P2(fs_, 0)[0]], [P2(0, ff)[1]] * 2, color=INK, lw=.8)
    Rz(ve - .35, ff, ve, gedge + .15, fc="#c9c2b0", ec="#6b6555", lw=.5)
    for x0_, v0_, v1_ in G["units"][2:3]:
        Rz(v0_ - .18, ff, v1_ + .18, ff + .25, fc="#d3d7dc", ec="#6b7480", lw=.4); Rz(v0_, ff + .25, v1_, ff + .25 + FIT["H"] / 12, fc="white", ec=SUP, lw=.9)
        arrow(P2(v0_ - .05, ff + 1.4), P2(v0_ - 2.4, ff + 1.7), HOT, .9)
    arrow(P2((pan["v0"] + pan["v1"]) / 2, ff + 2.9), P2((pan["v0"] + pan["v1"]) / 2, zdk + 1.6), HOT, 1.1)
    fw = G["floor_wc"]; bg.plot([P2(0, 0)[0], P2(fs_, 0)[0]], [P2(0, fw)[1]] * 2, color="#b3261e", lw=.8, ls=(0, (4, 2)))
    lbz = lambda v, z, t, ha="center", col=INK, fs=3.9: bg.text(*P2(v, z), t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.08)
    lbz(-.8, zdk + 2.4, "390", fs=4.5); lbz(fs_ + .8, zdk + 2.4, "441", fs=4.5)
    lbz((pan["v0"] + pan["v1"]) / 2, zdk + 2.0, "wood slat panel", col="#6b5235")
    lbz(1.6, zdk + .55, "deck (entrance)", col="#6b5235", fs=3.7)
    lbz(fs_ / 2, fw - .45, f"worst-case unit (SK-203) would need the floor here: {ftin(st.ground(u_s, .5) - fw)} below the ground at 390", col="#b3261e", fs=3.7)
    lbz((ve + fs_) / 2 - .6, ff - .45, "low unit (e.g. Daikin Fit), 1'-0\" off 441", col=SUP, fs=3.7)
    lbz(ve - .3, gedge + .55, "existing ground (LiDAR)", col="#7a5c36", fs=3.6, ha="right")
    lbz(ve + .2, ff + (gedge - ff) / 2, f"low edge\n{ftin(gedge - ff)}", fs=3.5, ha="left")
    for z0_, z1_, t_, v_ in ((ff, zdk, f"{ftin(zdk - ff)} deck to floor (low unit)", -2.3), (fw, zdk, f"{ftin(zdk - fw)} (worst case)", -3.2)):
        _dimline(bg, P2(v_, z0_), P2(v_, z1_), t_, -1, fs=3.6)
    _dimline(bg, P2(0, zbot - .9), P2(fs_, zbot - .9), f"{ftin(fs_)} between the roof edges (county outline)", -1, fs=3.7)

    # ============ 3 DECK TOP VIEW (3/16 in. = 1 ft)
    s3 = .1875; X3, Y3 = 3.95, 1.55; P3 = lambda u, v: (X3 - v * s3, Y3 + u * s3)
    head(.5, 6.95, "3  THE DECK FROM ABOVE (3/16 in. = 1 ft), turned like the floor plans")
    def R3(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = P3(u0, v0), P3(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    bg.add_patch(MPoly([P3(-1.5, -3.0), P3(26.0, -3.0), P3(26.0, 0), P3(-1.5, 0)], closed=True, fc="#e7e2d3", ec="#6b6555", lw=.6))
    g4 = S["b441"]
    from shapely.geometry import box as sbox
    poly_(P3, g4.intersection(sbox(-1.5, 0, 26.0, 19.0)), fc="#eef0f2", ec="#6b7480", lw=.6)
    poly_(P3, deckg, fc="#e3d3b3", ec="#8a6a3a", lw=.7)
    for v_ in np.arange(.5, 16.0, 5.75 / 12 + .25 / 12):
        seg = LineString([(0, v_), (24.7, v_)]).intersection(deckg)
        for L_ in (seg.geoms if hasattr(seg, "geoms") else [seg]):
            if L_.is_empty or L_.length < .1: continue
            (a_, c_) = list(L_.coords)[0], list(L_.coords)[-1]; bg.plot([P3(*a_)[0], P3(*c_)[0]], [P3(*a_)[1], P3(*c_)[1]], color="#b39a6e", lw=.25)
    R3(pan["u0"], pan["v0"], pan["u1"], pan["v1"], fc="#cdb48a", ec="#5b4426", lw=.8)
    for v_ in np.arange(pan["v0"] + .06, pan["v1"], (D_["slat_w"] + D_["gap"]) / 12):
        bg.plot([P3(pan["u0"], v_)[0]] * 2, [P3(pan["u0"], v_)[1], P3(pan["u1"], v_)[1]], color="#5b4426", lw=.15)
    for k_ in range(1, 10): uj = pan["u0"] + k_ * D_["jsp"] / 12; bg.plot([P3(uj, pan["v0"])[0], P3(uj, pan["v1"])[0]], [P3(uj, 0)[1]] * 2, color="#5b4426", lw=.35)
    bg.plot([P3(pan["u0"], (pan["v0"] + pan["v1"]) / 2)[0], P3(pan["u1"], (pan["v0"] + pan["v1"]) / 2)[0]], [P3(0, 0)[1]] * 2, color="none")
    for x0_, v0_, v1_ in G["units"]: R3(x0_, v0_, x0_ + FIT["W"] / 12, v1_, fc="none", ec=SUP, lw=.6, ls=(0, (2, 1.5)))
    bg.plot([P3(0, G["vedge"])[0]] * 2, [P3(0, 0)[1], P3(18.0, 0)[1]], color=GREY, lw=.5, ls=(0, (1.5, 1.5)))
    R3(door[0], -.35, door[1], 0, fc="white", ec="none"); R3(door[0], 0, door[1], 3.0, fc="#ece2cd", ec="#8a6a3a", lw=.4)
    d4 = st.scan441()["entry"]; f4 = face(sum(d4) / 2); R3(d4[0], f4, d4[1], f4 + .35, fc="white", ec="none"); R3(d4[0], f4 - 3.0, d4[1], f4, fc="#ece2cd", ec="#8a6a3a", lw=.4, ls=(0, (2, 1.5)))
    lab3 = lambda u, v, t, fs=4.0, col=INK, rot=0, bold=False: bg.text(*P3(u, v), t, fontsize=fs, color=col, ha="center", va="center", rotation=rot, fontweight="bold" if bold else "normal", linespacing=1.08, path_effects=HALO)
    lab3(8.0, -1.6, "390 FOREST AVE: lower flat", rot=90, bold=True); lab3(8.5, face(8.5) + 1.6, "441 BAIRD ST", rot=90, bold=True)
    lab3((door[0] + door[1]) / 2, 1.5, "390 lower flat\nentrance\n(landing)", fs=3.6); lab3(sum(d4) / 2, f4 - 1.5, "441 entrance\n(scan)", fs=3.6)
    lab3((pan["u0"] + pan["u1"]) / 2, (pan["v0"] + pan["v1"]) / 2, f"WOOD SLAT PANEL {ftin(4.0)} x {ftin(pan['u1'] - pan['u0'])}", fs=4.0, rot=90, bold=True)
    lab3(9.0, 1.2, "solid decking", fs=3.7, rot=90); lab3(9.0, face(9.0) - 1.0, "solid decking over the units", fs=3.7, rot=90)
    lab3(-.8, face(0) / 2, "east end", fs=3.7); lab3(25.4, 8.5, "west end", fs=3.7)
    lab3(16.3, G["units"][2][1] - .4, "units below (dashed)", fs=3.5, col=SUP)
    lab3(16.6, G["vedge"] - .45, "low edge below", fs=3.4, col=GREY, rot=90)
    pv_ = [0, pan["v0"], pan["v1"], face(pan["u1"] + .5)]
    _chain(bg, P3, pv_, "v", pan["u1"] + 1.0, 1, labels=[ftin(pan["v0"]), ftin(4.0), ftin(face(pan["u1"] + .5) - pan["v1"])], fs=3.7)
    _chain(bg, P3, [0, pan["u0"], pan["u1"], door[0], door[1]], "u", -3.5, -1, labels=[ftin(pan["u0"]), ftin(pan["u1"] - pan["u0"]), ftin(door[0] - pan["u1"]), "door"], fs=3.7)
    north(.85, 6.65)
    yy = .98
    bg.text(.5, yy, "Deck boards 5/4 x 6 run east-west on 2x10 joists at 16 in. running between the houses (ledger on 390; beam or ledger at 441: engineer).", fontsize=4.1, color=GREY, va="center")

    # ============ 4 THE SLAT PANEL, HOW IT IS BUILT
    xd, yd = 4.95, 6.45
    head(xd, yd, "4  THE WOOD SLAT PANEL: HOW IT IS BUILT")
    # (a) section across the slats at 3 in. = 1 ft
    sa = .16; Xa, Ya = xd + .55, yd - .95; Pa = lambda x, z: (Xa + x * sa, Ya + z * sa)      # inches
    def Ra(x0, z0, x1, z1, **kw):
        (a_, b_), (c_, d_) = Pa(x0, z0), Pa(x1, z1); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, **kw))
    Ra(-3.0, 0, 0, 1.0, fc="#d9c7a7", ec="#8a6a3a", lw=.5)
    x_ = .25
    for i in range(6):
        Ra(x_, 1.0 - 3.5, x_ + .75, 1.0, fc="#e3cfa6", ec="#6b5235", lw=.5); x_ += .75 + .5
    for i in range(5): Ra(1.0 + i * 1.25, -1.6, 1.0 + i * 1.25 + .5, -.6, fc="#cdb48a", ec="#6b5235", lw=.35)
    bg.plot([Pa(.25, -1.1)[0], Pa(x_ - .5, -1.1)[0]], [Pa(0, -1.1)[1]] * 2, color=INK, lw=.9)
    Ra(.25, -2.5 - 1.5, x_ - .5, -2.5, fc="#c8b27f", ec="#6b5235", lw=.4)
    for i in range(3): arrow(Pa(1.6 + i * 2.5, -4.4), Pa(1.6 + i * 2.5, 1.9), HOT, .6)
    bg.text(*Pa(3.6, 2.5), "(a) ACROSS THE SLATS, 3 in. = 1 ft", fontsize=4.2, fontweight="bold", color=INK, ha="center", va="center")
    for p_, t_, dx_ in (((.6, -.6), "1x4 slats on edge, 3/4 x 3 1/2 in.", 1.0), ((1.25, -1.6), "1/2 in. gaps (spacer blocks)", 1.0), ((4.0, -1.1), "3/8 in. stainless rod through all", 1.0),
                        ((3.0, -3.3), "2x2 ledger on the joist", 1.0), ((-1.5, .5), "5/4 deck board, flush", 1.0)):
        tx, ty = Pa(9.2, p_[1] + (.0 if t_[0] != "5" else 1.6)); bg.text(tx, ty, t_, fontsize=3.8, color=INK, ha="left", va="center")
        bg.plot([tx - .03, Pa(*p_)[0]], [ty, Pa(*p_)[1]], color=GREY, lw=.3)
    # (b) along the slats: one module between two joists
    sb = .075; Xb, Yb = xd + .45, yd - 2.15; Pb = lambda x, z: (Xb + x * sb, Yb + z * sb)
    def Rb(x0, z0, x1, z1, **kw):
        (a_, b_), (c_, d_) = Pb(x0, z0), Pb(x1, z1); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, **kw))
    for xj in (0, 16): Rb(xj - .75, -9.25, xj + .75, 0, fc="#f1e7d6", ec="#8a6a3a", lw=.5); Rb(xj + (.75 if xj == 0 else -2.25), -4.0, xj + (2.25 if xj == 0 else -.75), -2.5, fc="#c8b27f", ec="#6b5235", lw=.4)
    Rb(-3.0, 0, -.75, 1.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4); Rb(16.75, 0, 19.0, 1.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    Rb(.875, -2.5, 15.125, 1.0, fc="#e3cfa6", ec="#6b5235", lw=.5)
    bg.text(*Pb(8.0, 2.6), "(b) ALONG THE SLATS, 1 1/2 in. = 1 ft", fontsize=4.2, fontweight="bold", color=INK, ha="center", va="center")
    _dimline(bg, Pb(.875, -6.2), Pb(15.125, -6.2), "14 1/4 in. module, lifts out", -1, fs=3.7)
    bg.text(*Pb(8.0, -10.6), "2x10 joists at 16 in. stay whole", fontsize=3.7, color=INK, ha="center", va="center")
    bg.text(*Pb(21.0, -1.0), "slat top flush\nwith the decking", fontsize=3.7, color=INK, ha="left", va="center", linespacing=1.05)
    # notes
    xn, yn = 9.3, 6.3
    for t_ in ["MODULES: 19 slats (2'-0\") by 14 1/4 in., one per joist", "space, resting on 2x2 ledgers screwed to the joists.",
               f"{2 * 10} modules for the {ftin(4.0)} x {ftin(pan['u1'] - pan['u0'])} panel. Lift out to clear leaves.",
               "WOOD: pressure-treated pine (above-ground) or cedar;", "stainless or hot-dip galvanized rods, nuts, screws.",
               "Stain to match the deck. Edges eased.",
               f"OPEN: {D_['gap'] / (D_['slat_w'] + D_['gap']):.0%} between slats, {G['open_']:.0%} with the joists:",
               f"{G['area']:.1f} sf x {G['open_']:.2f} = {G['free']:.1f} sf free.",
               "SAFE TO WALK ON: 1/2 in. gaps. No rock salt", "(it falls on the units): use sand in winter."]:
        bg.text(xn, yn, t_, fontsize=4.2, color=INK, va="center", fontweight="bold" if t_.split(":")[0].isupper() and ":" in t_[:14] else "normal"); yn -= .118

    # ============ 5 3D: the deck from the west end, above
    sc = Scene(bg, 0, 0, 1.0, az=24, el=32)
    f0, f18 = face(0), face(18.7)
    sc.face([(-1.0, 0, -.9), (26.0, 0, -.9), (26.0, 0, 9.0), (-1.0, 0, 9.0)], "#e7e2d3", ec="#6b6555", lw=.6, cull=False, z=-20)
    sc.face([(door[0], 0, 0), (door[1], 0, 0), (door[1], 0, 6.67), (door[0], 0, 6.67)], "#8d6e4f", ec="#4a3a2a", cull=False, z=-19)
    sc.face([(-1.0, f0, -.9), (18.7, f18, -.9), (18.7, f18, 9.0), (-1.0, f0, 9.0)], "#eef0f2", ec="#6b7480", lw=.6, alpha=.55, cull=False, z=10)
    sc.face([(18.7, face(22), -.9), (26.0, face(25), -.9), (26.0, face(25), 9.0), (18.7, face(22), 9.0)], "#eef0f2", ec="#6b7480", lw=.6, alpha=.55, cull=False, z=10)
    sc.face([(d4[0], f4, 0), (d4[1], f4, 0), (d4[1], f4, 6.67), (d4[0], f4, 6.67)], "#9c8063", ec="#4a3a2a", cull=False, z=.1)
    pts = [(0, 0, 0), (24.7, 0, 0), (24.7, face(24), 0), (18.7, face(19), 0), (18.7, f18, 0), (0, f0, 0)]
    sc.face(pts, "#e3d3b3", ec="#8a6a3a", lw=.6, cull=False, z=-5)
    sc.face([(pan["u0"], pan["v0"], .02), (pan["u1"], pan["v0"], .02), (pan["u1"], pan["v1"], .02), (pan["u0"], pan["v1"], .02)], "#b99a68", ec="#5b4426", lw=.6, cull=False, z=-4)
    for v_ in np.arange(.5, 15.5, .5):
        if v_ < face(0) - .1: sc.line([(0, v_, .01), (24.7, v_, .01)], color="#b39a6e", lw=.25)
        elif v_ < face(24) - .1: sc.line([(18.8, v_, .01), (24.7, v_, .01)], color="#b39a6e", lw=.25)
    for v_ in np.arange(pan["v0"] + .1, pan["v1"], .2): sc.line([(pan["u0"], v_, .03), (pan["u1"], v_, .03)], color="#4a3820", lw=.2)
    sc.fit(9.55, 6.75, 12.95, 9.6); sc.draw()
    head(9.3, 9.95, "5  THE DECK IN 3D, FROM THE WEST END (441 see-through)")
    for anc, t_, dx_, dy_, ha_ in (((pan["u1"] - 2, (pan["v0"] + pan["v1"]) / 2, 0), "wood slat panel", .35, .35, "left"), ((door[1] - .5, 0, 5.0), "390 lower flat door", -.3, .3, "right"),
                                    ((d4[0] + 1.0, f4, 5.0), "441 door (scan)", .25, .35, "left")):
        sc.note(anc, dx_, dy_, t_, ha=ha_, fs=4.0)

    # ============ 6 DOES IT FIT?
    yt = 3.2; xt = 4.95
    head(xt, yt + .15, "6  DOES IT FIT THE REAL GAP? (needs vs. measured, county data)")
    g0_, g18 = face(0), face(18.0)
    dk_g390 = zdk - st.ground(1, .5), zdk - st.ground(17, .5); dk_g441 = zdk - st.ground(1, face(1) - .5), zdk - st.ground(17, face(17) - .5)
    rows = [["Check", "Needs", "Measured or available", "Result"],
            ["Gap, two rows of worst-case units", ftin(LY["Wb"]), f"{ftin(g0_)} to {ftin(g18)} (roof edges)", "DOES NOT FIT"],
            ["Gap, one row (390's three), worst case", ftin(LY["only390"]), "same", f"fits, {ftin(g0_ - LY['only390'])} to spare"],
            ["Gap, two rows of Daikin Fit size", ftin(1 + FIT["D"] / 12 + 70 / 12 + FIT["D"] / 12 + 1), "same", f"fits, {ftin(g0_ - (2 + FIT['D'] / 6 + 70 / 12))} to spare"],
            ["Length along the walls", ftin(LY["need"]), f"{ftin(18.6)} before 441 steps back", "fits"],
            ["Height, worst-case unit (deck at the door)", f"{ftin(zdk - G['floor_wc'])} below the deck", f"ground {ftin(min(dk_g390))}-{ftin(max(dk_g390))} below at 390, {ftin(min(dk_g441))}-{ftin(max(dk_g441))} at 441", "dig 5-9 ft: NO"],
            ["Height, low unit (Fit, 20 in. above) on 441's side", f"{ftin(zdk - G['floor_fit'])} below the deck", "same", "dig 0-1'-6\" at 441: YES"],
            ["Slat panel open area, 390's three units", f"{G['cfm3'] / 400:.1f} sf (400 ft/min)", f"{G['free']:.1f} sf", f"OK, {G['v3']:.0f} ft/min"]]
    table(bg, xt, yt, [2.2, 1.15, 2.75, 1.4], rows, fs=4.3, rh=.135)
    yy = yt - 9 * .135 - .12
    for t_ in ["So: the deck and slat panel work. A row of LOW side-discharge units (about 28 in. tall, a deck allowed over them, e.g. Daikin Fit) fits on 441's side,",
               "where the ground is already lowest. The worst-case unit does not: it would need digging 5 to 9 ft below the deck, beside and below both houses' footings.",
               "Confirm on site: the gap, the deck height and both doors' sills, where the stair and the 'dirt wall' are, and how deep 441's footing is."]:
        bg.text(xt, yy, t_, fontsize=4.4, color=INK, va="center"); yy -= .122
    bad = b.clarity(fig, None, None, bg); print("SK-204 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:25]]
    b.save(fig, "SK-204", pdf)


def deck_detail_sheet(pdf):
    """SK-205: the deck over the bay in detail: plan at 1/4 in., both doors, landings, guards, the slat panel, the units under it; a 3D view
    from the open (east) end; the two walls as seen from the deck."""
    G = deck_geom(); st = G["st"]; S = st.site(); D_ = DECK; door = G["door"]; pan = G["pan"]; face = st.face441; zdk = G["zdk"]; LY = bay_layout()
    sc4 = st.scan441(); d4 = sc4["entry"]; HOT = "#c2570c"
    zf = G["floor_fit"] - zdk                                                   # bay floor, relative to the deck surface
    notes = [("This sheet", ["The deck over the condenser bay in", "detail: both entrance doors, landings,", "guards, the wood slat panel, the units", "under it, and both walls seen from it."]),
             ("Doors", ["390: lower flat entrance, 3'-0\" (scan).", "441: first-floor flat, the opening", "between its bedrooms (441 scan, U5:", "confirm it is a door), 2'-8\" drawn."]),
             ("Levels", ["Deck at the lower flat's door sill.", "Ground from the state LiDAR; walls", "from the county outline and the scans.", "Verify everything on site."])]
    fig, bg, _ = b.bsheet("SK-205", "Deck over the bay: doors, plan and 3D", 0, notes, sub="Rear yard · 390 Forest Ave and 441 Baird St")
    _scale(fig, "Plan 1/4 in. = 1 ft; elevations 1/8 in. = 1 ft · on 11 x 17")
    bg.text(.5, 10.25, "THE DECK OVER THE CONDENSER BAY IN DETAIL: BOTH ENTRANCES, THE SLAT PANEL AND THE UNITS UNDER IT", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.2, fontweight="bold", color=INK, va="center")
    from shapely.geometry import box as sbox
    def arrow(p, q_, col, lw=.7):
        bg.annotate("", xy=q_, xytext=p, arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=col, lw=lw))
    def poly_(T, g, **kw):
        for P_ in (g.geoms if hasattr(g, "geoms") else [g]): bg.add_patch(MPoly([T(x, y) for x, y in P_.exterior.coords], closed=True, **kw))
    drop = lambda u, v: zdk - st.ground(u, max(v, .3))
    deckg = Polygon([(0, 0), (24.7, 0), (24.7, face(24.0)), (18.7, face(19.0)), (18.7, face(18.0)), (0, face(0.0))])
    f0 = face(0)

    # ============ 1 PLAN at 1/4 in.
    sc = .25; X, Y = 4.95, 2.2; P = lambda u, v: (X - v * sc, Y + u * sc)
    head(.5, 9.95, "1  DECK PLAN (1/4 in. = 1 ft), turned like the floor plans")
    def R(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = P(u0, v0), P(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    bg.add_patch(MPoly([P(-1.5, -3.0), P(26.0, -3.0), P(26.0, 0), P(-1.5, 0)], closed=True, fc="#e7e2d3", ec="#6b6555", lw=.7))
    poly_(P, S["b441"].intersection(sbox(-1.5, 0, 26.0, 16.6)), fc="#eef0f2", ec="#6b7480", lw=.7)
    poly_(P, deckg, fc="#e6d7b8", ec="#8a6a3a", lw=.8)
    for v_ in np.arange(.25, 16.0, 6.0 / 12):                                    # 5/4 x 6 boards, 1/4 in. gaps, east-west
        seg = LineString([(0, v_), (24.7, v_)]).intersection(deckg)
        for L_ in (seg.geoms if hasattr(seg, "geoms") else [seg]):
            if L_.is_empty or L_.length < .1: continue
            a_, c_ = list(L_.coords)[0], list(L_.coords)[-1]; bg.plot([P(*a_)[0], P(*c_)[0]], [P(*a_)[1], P(*c_)[1]], color="#b39a6e", lw=.25)
    for k_ in range(0, 19):                                                      # joists dashed, 16 in. o.c.
        uj = .75 + k_ * 16 / 12
        if uj > 24.5: break
        vt = face(uj) if uj < 18.7 else face(22)
        bg.plot([P(uj, .1)[0], P(uj, vt - .1)[0]], [P(uj, 0)[1]] * 2, color="#8a6a3a", lw=.25, ls=(0, (3, 3)), alpha=.6)
    R(pan["u0"], pan["v0"], pan["u1"], pan["v1"], fc="#cdb48a", ec="#5b4426", lw=.9)
    for v_ in np.arange(pan["v0"] + .06, pan["v1"], (D_["slat_w"] + D_["gap"]) / 12):
        bg.plot([P(pan["u0"], v_)[0]] * 2, [P(pan["u0"], v_)[1], P(pan["u1"], v_)[1]], color="#5b4426", lw=.15)
    for k_ in range(1, 10): uj = pan["u0"] + k_ * D_["jsp"] / 12; bg.plot([P(uj, pan["v0"])[0], P(uj, pan["v1"])[0]], [P(uj, 0)[1]] * 2, color="#3d2d17", lw=.45)
    bg.plot([P(pan["u0"], (pan["v0"] + pan["v1"]) / 2)[0]] * 2, [P(pan["u0"], 0)[1], P(pan["u1"], 0)[1]], color="#3d2d17", lw=.45)
    # doors with swings, landings
    def door_(u0, u1, vw, sgn, col):
        R(u0, vw, u1, vw - sgn * .4, fc="white", ec="none")
        L_ = u1 - u0; hx, hy = P(u1, vw); a_ = np.linspace(0, math.pi / 2, 24)
        bg.plot([hx + sgn * L_ * sc * math.sin(t) for t in a_], [hy - L_ * sc * math.cos(t) for t in a_], color=INK, lw=.35)
        bg.plot([hx, hx + sgn * L_ * sc], [hy, hy], color=col, lw=1.1)
    door_(door[0], door[1], 0, 1, "#6b4a2b")
    dw = 32 / 12; dc = sum(d4) / 2; e4 = (dc - dw / 2, dc + dw / 2); fv = face(dc)
    door_(e4[0], e4[1], fv, -1, "#6b4a2b")
    R(door[0] - .5, 0, door[1] + .5, 3.0, fc="none", ec="#5b4426", lw=.6, ls=(0, (2, 1.2)))
    R(e4[0] - .5, fv - 3.0, e4[1] + .5, fv, fc="none", ec="#5b4426", lw=.6, ls=(0, (2, 1.2)))
    for (u0_, u1_), vw in ((sc4["windows"][0], fv), (sc4["windows"][1], face(21.3))):
        R(u0_, vw, u1_, vw + .3, fc="#dfe9f3", ec="#6b7480", lw=.6)
    # guards where the deck is 30 in. or more above the ground (or over the bay)
    gv0 = next(v for v in np.arange(0, f0, .25) if drop(0, v) >= 2.5 or v >= G["vedge"] - .1)
    gw0 = next((v for v in np.arange(0, face(24), .25) if drop(24.7, v) >= 2.5), face(24))
    for (ua, va, ub, vb) in ((0, gv0, 0, f0), (24.7, gw0, 24.7, face(24))):
        bg.plot([P(ua, va)[0], P(ub, vb)[0]], [P(ua, va)[1], P(ub, vb)[1]], color=INK, lw=2.2, solid_capstyle="butt")
        for t in np.linspace(0, 1, max(2, int(abs(vb - va) / 4) + 1)): bg.add_patch(Rectangle((P(ua, va + t * (vb - va))[0] - .03, P(ua, 0)[1] - .03), .06, .06, fc=INK, ec="none"))
    # units under the deck, the low edge
    for x0_, v0_, v1_ in G["units"]: R(x0_, v0_, x0_ + FIT["W"] / 12, v1_, fc="none", ec=SUP, lw=.7, ls=(0, (2, 1.5)))
    bg.plot([P(0, G["vedge"])[0]] * 2, [P(0, 0)[1], P(18.0, 0)[1]], color=GREY, lw=.5, ls=(0, (1.5, 1.5)))
    lab = lambda u, v, t, fs=4.2, col=INK, rot=0, bold=False: bg.text(*P(u, v), t, fontsize=fs, color=col, ha="center", va="center", rotation=rot, fontweight="bold" if bold else "normal", linespacing=1.08, path_effects=HALO)
    lab(8.0, -1.6, "390 FOREST AVE: lower flat", rot=90, bold=True); lab(7.0, f0 + 1.9, "441 BAIRD ST: first-floor flat", rot=90, bold=True)
    lab((door[0] + door[1]) / 2, 1.55, "390 LOWER FLAT\nENTRANCE\nlanding 3'-0\"", fs=3.8, bold=True); lab(dc, fv - 1.55, "441 FIRST-FLOOR\nENTRANCE\nlanding 3'-0\"", fs=3.8, bold=True)
    lab((pan["u0"] + pan["u1"]) / 2, (pan["v0"] + pan["v1"]) / 2, f"WOOD SLAT PANEL {ftin(4.0)} x {ftin(pan['u1'] - pan['u0'])}: 20 lift-out modules", fs=4.0, rot=90, bold=True)
    lab(9.0, 1.3, "solid decking", fs=3.8, rot=90); lab(9.0, f0 - 1.0, "solid decking (units below)", fs=3.8, rot=90)
    lab(-1.0, (gv0 + f0) / 2, "GUARD 36 in.: east end, open below (cool air in)", fs=3.8)
    lab(25.4, (gw0 + face(24)) / 2, "guard", fs=3.8); lab(25.4, 3.0, "deck meets the ground (west end)", fs=3.7)
    lab(-1.0, gv0 / 2, "way on?", fs=3.7, col=GREY)
    lab(9.3, sc4["windows"][0][0] and fv + .75, "441 bedroom window", fs=3.5, col="#4a5866")
    lab(21.3, face(21.3) + .75, "441 bedroom window", fs=3.5, col="#4a5866")
    lab(15.6, G["units"][2][1] - .35, "low units under the deck (dashed)", fs=3.5, col=SUP)
    # dimensions
    _chain(bg, P, [0, pan["u0"], pan["u1"], door[0], door[1], 24.7], "u", -3.7, -1, labels=[ftin(pan["u0"]), ftin(pan["u1"] - pan["u0"]), ftin(door[0] - pan["u1"]), "3'-0\" door", ftin(24.7 - door[1])], fs=3.9)
    _chain(bg, P, [0, e4[0], e4[1]], "u", face(18.7) + 4.3, 1, labels=[ftin(e4[0]) + " to 441's door", "2'-8\""], fs=3.9)
    pv_ = [0, 3.0, pan["v0"], pan["v1"], f0]
    _chain(bg, P, pv_, "v", -2.1, -1, labels=[ftin(3.0), ftin(pan["v0"] - 3.0), ftin(4.0), ftin(f0 - pan["v1"])], fs=3.8)
    _dimline(bg, P(-2.9, 0), P(-2.9, f0), f"{ftin(f0)} at the east end (county outline, roof edges)", -1, fs=3.9)
    _dimline(bg, P(26.4, 0), P(26.4, face(24)), f"{ftin(face(24))} at the west end", 1, fs=3.9)
    d_ = np.array([-S["s"][1], S["w"][1]]); d_ /= np.linalg.norm(d_)
    arrow((5.6 - d_[0] * .14, 9.4 - d_[1] * .14), (5.6 + d_[0] * .14, 9.4 + d_[1] * .14), INK, .9); bg.text(5.6 + d_[0] * .28, 9.4 + d_[1] * .28, "N", fontsize=5.2, fontweight="bold", color=INK, ha="center", va="center")
    for i, t_ in enumerate([f"Decking 5/4 x 6 on 2x10 joists at 16 in. (dashed); ledger on 390, beam or ledger at 441 (engineer). Landings: solid decking, 3'-0\" deep.",
                            "Guards 36 in. high, balusters 4 in. clear, where the deck is 30 in. or more above the ground, and across the east end over the bay."]):
        bg.text(.5, 1.15 - i * .12, t_, fontsize=4.1, color=GREY, va="center")

    # ============ 2 3D from the open (east) end, above
    s3 = Scene(bg, 0, 0, 1.0, az=158, el=27)
    s3.face([(-1, G["vedge"], zf), (24.7, G["vedge"], zf), (24.7, f0, zf), (-1, f0, zf)], "#ddd6c6", ec="#8a7f68", lw=.4, cull=False, z=-60)
    s3.face([(-1, 0, st.ground(0, .5) - zdk), (24.7, 0, st.ground(24, .5) - zdk), (24.7, G["vedge"], st.ground(24, G["vedge"]) - zdk), (-1, G["vedge"], st.ground(0, G["vedge"]) - zdk)], "#d8c9a8", ec="#7a5c36", lw=.4, cull=False, z=-59)
    s3.face([(-1.0, 0, zf), (26.0, 0, zf), (26.0, 0, 9.5), (-1.0, 0, 9.5)], "#e7e2d3", ec="#6b6555", lw=.7, cull=False, z=-40)
    s3.face([(door[0] - .3, -.01, 0), (door[1] + .3, -.01, 0), (door[1] + .3, -.01, 7.0), (door[0] - .3, -.01, 7.0)], "#f4f1ea", ec="#6b6555", lw=.4, cull=False, z=40)
    s3.face([(door[0], -.02, 0), (door[1], -.02, 0), (door[1], -.02, 6.67), (door[0], -.02, 6.67)], "#8d6e4f", ec="#4a3a2a", lw=.6, cull=False, z=41)
    s3.face([(door[0] + .6, -.03, 3.8), (door[1] - .6, -.03, 3.8), (door[1] - .6, -.03, 6.0), (door[0] + .6, -.03, 6.0)], "#cfe0ee", ec="#4a3a2a", lw=.3, cull=False, z=42)
    s3.face([(-1.0, f0, zf), (18.7, face(18.7), zf), (18.7, face(18.7), 9.5), (-1.0, f0, 9.5)], "#eef0f2", ec="#6b7480", lw=.7, alpha=.5, cull=False, z=30)
    s3.face([(18.7, face(22), zf), (26.0, face(25), zf), (26.0, face(25), 9.5), (18.7, face(22), 9.5)], "#eef0f2", ec="#6b7480", lw=.7, alpha=.5, cull=False, z=30)
    s3.face([(e4[0], fv - .02, 0), (e4[1], fv - .02, 0), (e4[1], fv - .02, 6.67), (e4[0], fv - .02, 6.67)], "#9c8063", ec="#4a3a2a", lw=.6, cull=False, z=31)
    for (u0_, u1_) in sc4["windows"]:
        vw = face((u0_ + u1_) / 2); s3.face([(u0_, vw - .02, 3.0), (u1_, vw - .02, 3.0), (u1_, vw - .02, 6.7), (u0_, vw - .02, 6.7)], "#cfe0ee", ec="#4a5866", lw=.5, alpha=.8, cull=False, z=31)
    pts = [(0, 0, 0), (24.7, 0, 0), (24.7, face(24), 0), (18.7, face(19), 0), (18.7, face(18.7), 0), (0, f0, 0)]
    s3.face(pts, "#e3d3b3", ec="#8a6a3a", lw=.7, cull=False, z=-5)
    s3.face([(0, 0, 0), (0, f0, 0), (0, f0, -.85), (0, 0, -.85)], "#cdb48a", ec="#8a6a3a", lw=.5, cull=False, z=-4)
    s3.face([(pan["u0"], pan["v0"], .01), (pan["u1"], pan["v0"], .01), (pan["u1"], pan["v1"], .01), (pan["u0"], pan["v1"], .01)], "#b99a68", ec="#5b4426", lw=.7, cull=False, z=-3)
    for v_ in np.arange(.5, 15.5, .5):
        if v_ < f0 - .1: s3.line([(0, v_, .005), (24.7, v_, .005)], color="#b39a6e", lw=.25)
        elif v_ < face(24) - .1: s3.line([(18.8, v_, .005), (24.7, v_, .005)], color="#b39a6e", lw=.25)
    for v_ in np.arange(pan["v0"] + .1, pan["v1"], .2): s3.line([(pan["u0"], v_, .02), (pan["u1"], v_, .02)], color="#4a3820", lw=.22)
    for (ua, va, vb) in ((0, gv0, f0), (24.7, gw0, face(24))):
        s3.line([(ua, va, 3.0), (ua, vb, 3.0)], color=INK, lw=1.0)
        for v_ in np.arange(va, vb + .01, .5): s3.line([(ua, v_, 0), (ua, v_, 3.0)], color=INK, lw=.35)
    for x0_, v0_, v1_ in G["units"]:
        x1_ = x0_ + FIT["W"] / 12; h_ = FIT["H"] / 12; z0_ = zf + .25
        for e_ in ([(x0_, v0_, z0_), (x1_, v0_, z0_), (x1_, v0_, z0_ + h_), (x0_, v0_, z0_ + h_), (x0_, v0_, z0_)], [(x0_, v0_, z0_ + h_), (x0_, v1_, z0_ + h_), (x1_, v1_, z0_ + h_), (x1_, v0_, z0_ + h_)]):
            s3.line(e_, color=SUP, lw=.7, ls=(0, (2, 1.4)))
    s3.fit(7.3, 4.55, 12.3, 9.55); s3.draw()
    head(6.45, 9.95, "2  THE DECK IN 3D FROM THE EAST END (the open end), 441 drawn see-through")
    s3.margin_notes([
        (((door[0] + door[1]) / 2, 0, 6.0), "R", "390 lower flat entrance\n(glass in the door shown)", INK, True),
        ((dc, fv, 5.5), "L", "441 first-floor entrance\n(opening in the 441 scan)", INK, True),
        (((pan["u0"] + pan["u1"]) / 2, pan["v1"], 0), "L", "wood slat panel: warm air\nrises through it in summer", "#6b4a2b", False),
        ((0, (gv0 + f0) / 2, 3.0), "L", "guard 36 in. at the east end;\nopen below for cool air in", INK, False),
        ((G["units"][0][0] + 1.5, G["units"][0][1], zf + 1.0), "L", "low units under the deck,\nagainst 441's wall (dashed)", SUP, False),
        ((sum(sc4["windows"][0]) / 2, face(9), 5.0), "L", "441 bedroom window", "#4a5866", False),
        ((5.0, 0, 7.5), "R", "390 FOREST AVE, south wall", INK, True),
        ((24.7, face(24) - .5, 3.0), "R", "guard at the west end", INK, False),
        ((9.0, 1.5, 0), "R", "solid decking by 390", INK, False)],
        7.25, 12.35, 9.6, 4.6, fs=4.4)

    # ============ 3, 4 elevations of both walls seen from the deck (1/8 in. = 1 ft)
    se = .125
    def elev(x0, y0, title, west_left, wall, items):
        head(x0 - .05, 4.2, title)
        E = (lambda u, z: (x0 + (26.0 - u) * se, y0 + (z - zf + .6) * se)) if west_left else (lambda u, z: (x0 + (u + 1.0) * se, y0 + (z - zf + .6) * se))
        def Re(u0, z0, u1, z1, **kw):
            (a_, b_), (c_, d_) = E(u0, z0), E(u1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
        Re(-1.0, zf - .6, 26.0, 16.5, fc="#f1f2f4" if wall == "441" else "#efeadf", ec="#9aa1a9", lw=.4)
        gl = [(u, st.ground(u, .5 if wall == "390" else face(u) - .5) - zdk) for u in np.linspace(-1, 26, 28)]
        bg.add_patch(MPoly([E(-1.0, zf - .6)] + [E(u, z) for u, z in gl] + [E(26.0, zf - .6)], closed=True, fc="#e4dccb", ec="#7a5c36", lw=.6))
        Re(0, -D_["board"] - D_["joist"], 24.7, 0, fc="#d9c7a7", ec="#8a6a3a", lw=.5)
        for it in items: it(E, Re)
        bg.text(*E(25.6 if west_left else -.6, 15.8), "W" if west_left else "E", fontsize=4.3, ha="center", va="center", color=GREY)
        bg.text(*E(-.6 if west_left else 25.6, 15.8), "E" if west_left else "W", fontsize=4.3, ha="center", va="center", color=GREY)
        return E
    def it390(E, Re):
        Re(door[0] - .3, 0, door[1] + .3, 7.0, fc="#f4f1ea", ec="#6b6555", lw=.4); Re(door[0], 0, door[1], 6.67, fc="#8d6e4f", ec="#4a3a2a", lw=.6)
        Re(door[0] + .6, 3.8, door[1] - .6, 6.0, fc="#cfe0ee", ec="#4a3a2a", lw=.3)
        w4 = [w for w in mq.windows(4) if abs(w[0] - q.outline(4).bounds[0]) < 1.5]
        for w in w4: uc = w[1] - LY["ye"]; Re(uc - w[2] / 2, 8.3 + 2.6, uc + w[2] / 2, 8.3 + 2.6 + w[3], fc="#dfe9f3", ec="#6b7480", lw=.5)
        bg.plot([E(-1, 8.3)[0], E(26, 8.3)[0]], [E(0, 8.3)[1]] * 2, color=GREY, lw=.3, ls=(0, (3, 2)))
        bg.text(*E(3.0, 8.75), "middle flat floor (about)", fontsize=3.6, color=GREY, ha="center", va="center")
        bg.text(*E((door[0] + door[1]) / 2, 7.6), "lower flat door", fontsize=3.8, color=INK, ha="center", va="center")
        bg.text(*E(6.0, -2.6), "ground along 390's wall (LiDAR)", fontsize=3.6, color="#7a5c36", ha="center", va="center")
    def it441(E, Re):
        Re(e4[0] - .3, 0, e4[1] + .3, 7.0, fc="#f4f1ea", ec="#6b7480", lw=.4); Re(e4[0], 0, e4[1], 6.67, fc="#9c8063", ec="#4a3a2a", lw=.6)
        for (u0_, u1_) in sc4["windows"]: Re(u0_, 3.0, u1_, 6.7, fc="#dfe9f3", ec="#6b7480", lw=.5)
        bg.text(*E(dc, 7.6), "441 entrance", fontsize=3.8, color=INK, ha="center", va="center")
        bg.text(*E(9.3, 7.3), "bedroom window", fontsize=3.6, color="#4a5866", ha="center", va="center")
        Re(-1.0, zf, 18.0, -D_["board"] - D_["joist"], fc="white", ec="none")
        for x0_, v0_, v1_ in G["units"]:
            Re(x0_ - .15, zf, x0_ + FIT["W"] / 12 + .15, zf + .25, fc="#d3d7dc", ec="#6b7480", lw=.4)
            Re(x0_, zf + .25, x0_ + FIT["W"] / 12, zf + .25 + FIT["H"] / 12, fc="white", ec=SUP, lw=.8)
        bg.plot([E(-1.0, zf)[0], E(18.0, zf)[0]], [E(0, zf)[1]] * 2, color=INK, lw=.6)
        bg.text(*E(8.0, zf - .45), "bay floor: low units against 441's wall, under the deck", fontsize=3.6, color=SUP, ha="center", va="center")
        bg.text(*E(21.5, -3.1), "ground along 441's wall", fontsize=3.6, color="#7a5c36", ha="center", va="center")
    E3 = elev(6.55, 1.0, "3  390's WALL SEEN FROM THE DECK (1/8 in. = 1 ft)", True, "390", [it390])
    E4 = elev(9.95, 1.0, "4  441's WALL SEEN FROM THE DECK (1/8 in. = 1 ft)", False, "441", [it441])
    for E_, ul in ((E3, -.6), (E4, 15.7)):
        _dimline(bg, E_(ul, zf), E_(ul, 0), f"{ftin(-zf)}", 1 if E_ is E3 else -1, fs=3.6)
    bg.text(*E4(1.2, 12.5), "second floor above: not scanned on this wall", fontsize=3.5, color=GREY, ha="left", va="center")
    bg.text(*E3(26.3, -.4), "deck", fontsize=3.6, color="#6b5235", ha="right", va="center")
    bad = b.clarity(fig, None, None, bg); print("SK-205 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:25]]
    b.save(fig, "SK-205", pdf)


def compare_sheet(pdf):
    notes = [("This sheet", ["Side-discharge condensers that pair", "with a gas furnace and coil, from 16", "makers' published data, and the worst", "case the bay is designed to."]),
             ("Buying a unit", ["Any R-454B or R-32 side-discharge", "unit inside the worst case below,", "whose manual allows a deck over it,", "fits the bay as drawn (SK-201)."]),
             ("Data", ["Read Nov 2026 from submittals,", "manuals and distributor listings;", "blank = not published where seen.", "Check the unit bought against its", "own manual and nameplate."])]
    fig, bg, _ = b.bsheet("SK-203", "Condensers compared: the worst case", 0, notes, sub="Rear yard · condenser bay")
    _scale(fig, "Not to scale · on 11 x 17")
    bg.text(.5, 10.25, "SIDE-DISCHARGE CONDENSERS COMPARED, AND THE WORST CASE THE BAY IS DESIGNED TO", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")
    f_ = lambda v, d=0: "" if v is None else (f"{v:.{d}f}" if isinstance(v, float) and d else (f"{v:g}" if isinstance(v, (int, float)) else str(v)))
    dims = lambda u: "" if u["W"] is None and u["H"] is None else " x ".join(("?" if u[k] is None else inch(u[k]).replace(" in.", "")) for k in ("W", "H", "D"))
    def clr(u):
        p_ = [f"{f_(u['rear'])}" if u["rear"] is not None else "-", f"{f_(u['front'])}" if u["front"] is not None else "-",
              f"{f_(u['facing'])}" if u["facing"] is not None else "-", f"{f_(u['between'])}" if u["between"] is not None else "-", f"{f_(u['above'])}" if u["above"] is not None else "-"]
        return " / ".join(p_)
    head(.5, 9.95, "1  THE UNITS (1.5 and 2 ton; sizes in inches)")
    rows = [["#", "Maker and model", "Refrig.", "Tons", "W x H x D", "lb", "Deck over it", "Behind / front / facing / between / above", "EER2", "Fan CFM", "MCA / max. A", "Max F", "In the worst case?"]]
    for i, u in enumerate(cd.UNITS):
        mca = ", ".join(f"{u['mca'][t]:g}" for t in sorted(u["mca"])) if u["mca"] else ""; mo = ", ".join(f"{u['mocp'][t]:g}" for t in sorted(u["mocp"])) if u["mocp"] else ""
        rows.append([str(i + 1), f"{u['brand']} {u['model']}", u["ref"], ", ".join(f"{t:g}" for t in u["tons"]), dims(u), f_(u["wt"]) if u["wt"] else "",
                     {"yes": "allowed", "no": "NOT allowed", "?": "not found"}[u["deck"]], clr(u), f_(u["eer2"]) if u["eer2"] else "", f"{u['cfm']:,}" if u["cfm"] else "",
                     (mca + " / " + mo) if (mca or mo) else "", f_(u["tmax"]) if u["tmax"] else "", "yes" if u["status"] == "use" else "no: " + u["status"]])
    yy = table(bg, .5, 9.82, [.22, 2.25, .45, .4, 1.25, .38, .7, 1.85, .38, .5, .9, .38, 2.75], rows, fs=4.1, rh=.116) - .1
    bg.text(.5, yy, "Behind / front / facing / between / above: the maker's minimum clearances in inches behind the unit, in front of the fan (to a wall), between the fronts of facing units, "
            "between units side by side, and above it under a deck or roof; - = not published.", fontsize=4.3, color=GREY, va="center"); yy -= .12
    notes_ = [f"{i + 1}: {u['note']}" for i, u in enumerate(cd.UNITS) if u["note"]]
    line_, lines_ = "", []
    for n_ in notes_:
        if len(line_) + len(n_) > 235: lines_.append(line_); line_ = ""
        line_ += ("" if not line_ else ";  ") + n_
    lines_.append(line_)
    for ln in lines_: bg.text(.5, yy, ln, fontsize=4.1, color=INK, va="center"); yy -= .115
    yy -= .12
    # worst case table
    head(.5, yy, "2  THE WORST CASE THE BAY IS DESIGNED TO (over the units marked yes)"); yy -= .14
    W = cd.worst(); who = lambda k: ", ".join(W[k][1])[:70]
    rows = [["Item", "Worst case", "Set by", "What it sizes on SK-201 / SK-202"],
            ["Width", inch(W["W"][0]), who("W"), "bay length: 3 units + 2 gaps fit before the door"],
            ["Depth", inch(W["D"][0]), who("D"), "bay width"],
            ["Height", inch(W["H"][0]), who("H"), "clear height under the deck"],
            ["Weight", f"{W['wt'][0]:.0f} lb", who("wt") + " (retail figure)", f"pads {BAY['padW'] * 12:.0f} x {BAY['padD'] * 12:.0f} x 3 in."],
            ["Behind the unit", inch(W["rear"][0]), who("rear"), "units 1'-0\" off the house walls"],
            ["Between units / service side", f"{inch(W['between'][0])} / {inch(W['service'][0])}", who("between") + "; " + who("service"), "2'-0\" gaps, control box toward the open end"],
            ["Front, facing units", inch(W["facing"][0]), who("facing"), f"aisle {ftin(BAY['front'])}: {ftin(bay_layout()['Wb'])} between the walls"],
            ["Front, a wall in front", inch(W["front"][0]), who("front"), f"390's units only: {ftin(bay_layout()['only390'])} from 390's wall"],
            ["Above, under a deck", inch(W["above"][0]), who("above"), f"deck framing {ftin(BAY['clear'])} above the gravel"],
            ["Lowest EER2 (most heat)", f"{W['eer2'][0]:g}", who("eer2"), "heat out of each unit, SK-202"],
            ["Most fan air", f"{W['cfm_ton_hi'][0]:,.0f} CFM / ton", who("cfm_ton_hi"), f"grate {ftin(bay_layout()['grate'][3] - bay_layout()['grate'][2])} x 15'-0\", open-end speed"],
            ["Least fan air (hottest)", f"{W['cfm_ton_lo'][0]:,.0f} CFM / ton", who("cfm_ton_lo"), "air temperature out of the fans, loop-back check"],
            ["Electrical, 1.5 ton", f"MCA {W['mca1.5'][0]:g} A, max. {W['mocp1.5'][0]:g} A", who("mca1.5"), f"{cd.breaker(W['mocp1.5'][0])} A breaker and wire for AC-A, AC-B"],
            ["Electrical, 2 ton", f"MCA {W['mca2'][0]:g} A, max. {W['mocp2'][0]:g} A", who("mca2") + "; " + who("mocp2"), f"{cd.breaker(W['mocp2'][0])} A breaker and wire for AC-C (441: same)"],
            ["Hottest day it runs to", f"{W['tmax'][0]:.0f} F", who("tmax"), "check at 105 F plus loop-back"]]
    table(bg, .5, yy, [1.55, 1.25, 3.6, 3.5], rows, fs=4.4, rh=.125)
    # left out
    xl = 10.65; yl = yy
    bg.text(xl, yl, "LEFT OUT OF THE WORST CASE, AND WHY", fontsize=5.6, fontweight="bold", color=INK, va="center"); yl -= .16
    for t_ in ["R-410A units: as I read the EPA refrigerant rule, new R-410A", "split systems cannot be installed after 1 Jan 2026. Listed", "for reference; confirm with the supplier.", "",
               "Mitsubishi, LG and Lennox: their manuals allow only a short", "overhang above the unit (12 to 36 in. deep), not a deck over", "the whole bay. Do not use them here.", "",
               "Trane 5HCL9024: only a search extract (52.7 in. tall, two", "fans) was found; check it before use.", "",
               "'Not found' for a deck: the maker's rule was not published", "where seen. Usable only once its manual is checked against", "the worst case on the left."]:
        bg.text(xl, yl, t_, fontsize=4.5, color=INK, va="center"); yl -= .122
    yl -= .05
    for ln in b.wrap("Sources: " + cd.SOURCES, 62):
        bg.text(xl, yl, ln, fontsize=3.8, color=GREY, va="center"); yl -= .1
    bad = b.clarity(fig, None, None, bg); print("SK-203 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:20]]
    b.save(fig, "SK-203", pdf)


# ---------------------------------------------------------------------------------------------- M-201: 390's three heat pumps in the west pocket
# Open ground west of the deck, between 390 and 441, inside the lot: open sky over it, so ordinary top-discharge units are used.
# Goodman GLZS4B heat pumps (29 x 29 x 32-1/2 in.), each the AHRI-matched pair of its AWST air handler: they sit inside the TD envelope.
# Frame: the bay frame (u west along 390's south wall from its south-east corner, v south toward 441), feet. 390's walls come from the
# 3D scan; 441, the lot line and the ground from the county data (b390_site). The deck's west end is assumed: measure it on site.
TD = dict(W=32 / 12, H=40 / 12, side=1.0, between=2.0, above=5.0, pad=4 / 12, padW=36 / 12, service=2.0)   # top-discharge 1.5-2 ton envelope (the GLZS4B, 29 x 29 x 32-1/2 in., fits inside it)
POCKET = dict(u_deck=24.7, sleeve_h=7.5, deck_el=924.6, gate=(8.6, 11.1))          # deck's west end (assumed); sleeve height over the floor
# Shutoffs on 390's south wall at the deck's west end, facing the deck (u ranges on the wall; heights over the deck): the circuits come
# straight through the wall from a junction box in the lower flat's ceiling (E-201). Working space 36 in. deep on the deck.
SHUT = dict(gfci=(21.9, 22.2, 3.0, 3.45), d={"C": (22.45, 22.95), "B": (23.1, 23.6), "A": (23.75, 24.25)}, h=(3.833, 4.833), way=(22.3, 24.4, 6.833, 7.333),
            work=(21.85, 24.45, 3.0), conduit_u=28.7, conduit_v=.55)


@lru_cache(None)
def pocket():
    import b390_site as st
    from shapely.affinity import affine_transform
    S = st.site(); P_ = POCKET; T_ = TD; L3 = bay_layout()
    w390 = affine_transform(q.outline(3), [0, 1, -1, 0, -L3["ye"], L3["xs"]])      # the lower flat's walls (scan) in the bay frame
    u_sw = max(x for x, y in w390.exterior.coords if y > -1.0)                         # 390's south-west corner
    sleeve_u = mr.SLEEVE_LS[1] - L3["ye"]
    def lot_u(v):
        i = LineString([(0, v), (60, v)]).intersection(S["parcel"].exterior)
        pts = [i] if i.geom_type == "Point" else list(getattr(i, "geoms", []))
        return max(p.x for p in pts)
    u0 = P_["u_deck"] + T_["side"]; u1 = u0 + T_["W"]
    units = []; v = 1.0
    for tag, k in (("HP-C", "C"), ("HP-B", "B"), ("HP-A", "A")):                       # north to south: C next to 390, A toward 441
        zc = st.ground((u0 + u1) / 2, v + T_["W"] / 2); pad = round(zc * 4) / 4
        units.append(dict(tag=tag, k=k, u0=u0, u1=u1, v0=v, v1=v + T_["W"], vc=v + T_["W"] / 2, pad=pad, ground=zc, tons=SYS[k]["tons"]))
        v += T_["W"] + T_["between"]
    uc = (u0 + u1) / 2; f441 = st.face441(uc); lot = min(lot_u(x["v0"]) for x in units)
    floor3 = P_["deck_el"] + 2 / 12                                                    # the deck is about 2 in. below the lower flat's floor (scan)
    return dict(units=units, u0=u0, u1=u1, uc=uc, f441=f441, lot=lot, to_lot=lot - u1, floor3=floor3, sleeve_z=floor3 + P_["sleeve_h"],
                sleeve_u=sleeve_u, u_sw=u_sw, w390=w390, cover_u=u1 + .55, gap_last=f441 - units[-1]["v1"], st=st, S=S, lot_u=lot_u)


def lineset_lengths():
    """Run of each line set, ft: coil up to the ceiling, to the chase on its own floor, down the chase, across the lower flat's ceiling
    to the sleeve, then outside: down 390's wall, along it and the units' west side to the unit's valves."""
    PK = pocket(); D3 = mr.layout(3); Lm = D3["ls_main"]["path"]
    plen = lambda p: sum(math.dist(a, c) for a, c in zip(p[:-1], p[1:]))
    main = plen(Lm); drop = {"A": 0.0, "B": 8.5, "C": 17.5}; own = {}
    for sp, k in ((3, "A"), (4, "B"), (5, "C")): own[k] = plen(mr.layout(sp)["ls"][0]["path"])
    out = {}
    for x in PK["units"]:
        k = x["k"]; down = PK["sleeve_z"] - (x["pad"] + .5)
        along = (PK["cover_u"] - PK["sleeve_u"]) + (x["vc"] - .4) + (PK["cover_u"] - x["u1"])
        L_ = dict(coil=4.0, own=own[k], chase=drop[k], ceiling=main, outside=max(down, 0) + along, slack=3.0)
        L_["total"] = sum(L_.values()); out[k] = L_
    return out


def _poly(bg, T, g, **kw):
    for G_ in (g.geoms if hasattr(g, "geoms") else [g]):
        if not G_.is_empty and G_.geom_type == "Polygon": bg.add_patch(MPoly([T(x, y) for x, y in G_.exterior.coords], closed=True, **kw))


def _north(bg, x, y, S):
    d_ = np.array([-S["s"][1], S["w"][1]]); d_ /= np.linalg.norm(d_)
    bg.annotate("", xy=(x + d_[0] * .14, y + d_[1] * .14), xytext=(x - d_[0] * .14, y - d_[1] * .14),
                arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=INK, lw=.9))
    bg.text(x + d_[0] * .27, y + d_[1] * .27, "N", fontsize=5.2, fontweight="bold", ha="center", va="center", color=INK)


def shutoff_elev(bg, Xe, Ye, se_, labels=True, u_end=21.3, dims_west=False):
    """390's south wall at the deck's west end, looking north from the deck: the wireway, the three shutoffs (no outdoor receptacle), the
    conduits down and out to the pocket. u to the left (west), heights over the deck surface. Labels on the right (east)."""
    import b390_site as st
    P_ = POCKET; SH = SHUT; PK = pocket(); uc_ = PK["u_sw"]
    Pe = lambda u, h: (Xe + (uc_ + .1 - u) * se_, Ye + h * se_)
    def Re(u0, h0, u1, h1, **kw):
        (a_, b_), (c_, d_) = Pe(u0, h0), Pe(u1, h1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    top = 7.7
    Re(u_end, -.5, uc_, top, fc="#f1ede3", ec="#6b6555", lw=.6)
    uu = np.linspace(P_["u_deck"], uc_ + .1, 12); gz = [st.ground(u, .3) - P_["deck_el"] for u in uu]; bot = min(gz) - 2.0
    bg.add_patch(MPoly([Pe(uu[0], bot)] + [Pe(u, z) for u, z in zip(uu, gz)] + [Pe(uu[-1], bot)], closed=True, fc="#e9e2d2", ec="#7a5c36", lw=.4))
    Re(u_end, -.45, P_["u_deck"], 0, fc="#d9c7a7", ec="#8a6a3a", lw=.5)
    Re(P_["u_deck"] - .29, 0, P_["u_deck"], 3.0, fc="#c8ab7c", ec="#6b5235", lw=.5, zorder=6)          # the post stands in front of the conduits
    w0, w1, h0, h1 = SH["way"]; Re(w0, h0, w1, h1, fc="#b9bec4", ec="#4a5059", lw=.6)
    bg.add_patch(Circle(Pe(23.9, (h0 + h1) / 2), .05, fc="white", ec=INK, lw=.6))
    cov = min(gz) - 1.5 - .05                                     # top conduit: 18 in. under the pocket's lowest ground (Table 300.5)
    for i, (k, (a_, c_)) in enumerate(SH["d"].items()):          # C, B, A: nested, none crossing; the lowest on the wall turns down first and runs deepest
        m_ = (a_ + c_) / 2; Re(a_, SH["h"][0], c_, SH["h"][1], fc="#4a5059", ec=INK, lw=.5)
        bg.text(*Pe(m_, (SH["h"][0] + SH["h"][1]) / 2), f"D-{k}", fontsize=3.9, color="white", ha="center", va="center", fontweight="bold")
        bg.plot([Pe(m_, 0)[0]] * 2, [Pe(0, h0)[1], Pe(0, SH["h"][1])[1]], color="#4a5059", lw=.8)
        hz = .35 + i * .14; ut = P_["u_deck"] - .45 + i * .14; dz = cov - (2 - i) * .14      # down at the deck's end, behind the post, before the pocket's soil
        pts = [(m_, SH["h"][0]), (m_, hz), (ut, hz), (ut, 0)]
        bg.plot([Pe(*p)[0] for p in pts], [Pe(*p)[1] for p in pts], color="#4a5059", lw=.8)
        pts = [(ut, 0), (ut, dz), (uc_ + .1, dz)]                                       # below the deck and the ground: hidden (dashed)
        bg.plot([Pe(*p)[0] for p in pts], [Pe(*p)[1] for p in pts], color="#4a5059", lw=.8, ls=(0, (3, 1.5)), zorder=1.6)
    ud = P_["u_deck"] + .75; gc = float(np.interp(ud, uu, gz))
    _dimline(bg, Pe(ud, gc), Pe(ud, cov + .05), "18 in. min.", 1, fs=3.4)
    dl = lambda u, a_, b_, t_, s=1: _dimline(bg, Pe(u, a_), Pe(u, b_), t_, s, fs=3.8)
    if dims_west: dl(uc_ + .55, 0, SH["h"][1], ftin(SH["h"][1]), 1); dl(uc_ + 1.15, 0, h0, ftin(h0), 1)     # dimensions clear of the leaders
    else: dl(u_end - .45, 0, SH["h"][1], ftin(SH["h"][1]), -1); dl(u_end - 1.05, 0, h0, ftin(h0), -1)
    if not labels: return Pe
    xl = Pe(u_end, 0)[0] + .2 if dims_west else Pe(u_end - 1.05, 0)[0] + .2
    def le(h, t_, u_to, h_to):
        bg.text(xl, Pe(0, h)[1], t_, fontsize=3.9, color=INK, ha="left", va="center", linespacing=1.1)
        bg.plot([xl - .03, Pe(u_to, h_to)[0]], [Pe(0, h)[1], Pe(u_to, h_to)[1]], color=GREY, lw=.3)
    le(7.3, "wireway 6 x 6 in., rain-tight: the circuits come through\nthe wall into it from a box in the lower flat's ceiling", w0, (h0 + h1) / 2)
    near_ = min(SH["d"].values(), key=lambda ac_: ac_[0])
    le(4.9, "3 shutoffs, 30 A non-fused, rain-tight;\nhandles under 6'-7\"; 3'-0\" clear in front", near_[0], 4.33)
    def le2(h, t_, pts):                                          # a leader that runs under the conduits (no crossings)
        bg.text(xl, Pe(0, h)[1], t_, fontsize=3.9, color=INK, ha="left", va="center", linespacing=1.1)
        q_ = [(xl - .03, Pe(0, h)[1])] + [Pe(*p) for p in pts]; bg.plot([p[0] for p in q_], [p[1] for p in q_], color=GREY, lw=.3)
    le2(.17, "rail's end post (in front); gate beyond (south)", [(P_["u_deck"] - .15, .17)])
    le2(-.75, "conduits along the wall, down behind the post at the deck's\nend, 18 in. of cover in the pocket, up at each unit (dashed: buried)", [(P_["u_deck"] - .45, -.75)])
    bg.text(*Pe(uc_ - .1, top + .25), "390's SW corner", fontsize=3.8, color=INK, ha="left", va="center")
    bg.text(*Pe(u_end + 1.6, -1.05), "deck surface", fontsize=3.8, color="#6b5235", ha="center", va="center")
    bg.text(*Pe((P_["u_deck"] + uc_) / 2, max(gz) + .35), "pocket\nground", fontsize=3.5, color=GREY, ha="center", va="center", linespacing=1.0)
    return Pe


def pocket_sheet(pdf):
    PK = pocket(); st = PK["st"]; S = PK["S"]; T_ = TD; P_ = POCKET; HOT = "#c2570c"; U = PK["units"]; face = st.face441
    from shapely.geometry import box as sbox
    notes = [("This sheet", ["390's three heat pumps in the open", "pocket west of the deck, between 390", "and 441: where each one sits, the", "pads, clearances, shutoffs, sleeve."]),
             ("Units", ["Heat pumps, top discharge (fan on", "top), single stage, R-32: Goodman", "GLZS4B, 29 x 29 x 32-1/2 in., each", "matched to its air handler."]),
             ("Measure from", ["390's south-west corner: its south", "wall face and its west wall face.", "Find the lot line and the deck's west", "end on site before setting the pads."])]
    fig, bg, _ = b.bsheet("M-201", "Heat pumps: west pocket", 0, notes, sub="Rear yard · west of the deck, between 390 and 441")
    _scale(fig, "Plan 3/8 in. = 1 ft; as noted · on 11 x 17")
    bg.text(.5, 10.25, "390's THREE HEAT PUMPS IN THE OPEN POCKET WEST OF THE DECK", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")
    deck_v = lambda u: (face(u) or face(min(u, 29.0)))
    deckg = Polygon([(-1.0, 0), (P_["u_deck"], 0), (P_["u_deck"], deck_v(P_["u_deck"])), (-1.0, deck_v(0.0))]).difference(S["b441"])

    # ============ 1 KEY PLAN (1/32 in. = 1 ft), turned like the floor plans
    sk = 1 / 32; Xk, Yk = 2.8, 8.45; K = lambda u, v: (Xk - v * sk, Yk + u * sk)
    head(.5, 9.95, "1  KEY PLAN (1/32 in. = 1 ft), turned like the floor plans")
    view = sbox(-9, -44, 36, 50)
    for gg in S["parcels"]: _poly(bg, K, gg.intersection(view), fc="none", ec="#d6b3b3", lw=.35)
    for gg in S["others"]: _poly(bg, K, gg.intersection(view), fc="#f3f3f3", ec="#b9bec4", lw=.3)
    _poly(bg, K, S["b390"], fc="#e7e2d3", ec="#6b6555", lw=.5); _poly(bg, K, S["b441"], fc="#eef0f2", ec="#6b7480", lw=.5)
    _poly(bg, K, deckg, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    xs_, ys_ = zip(*[K(x, y) for x, y in S["parcel"].exterior.coords]); bg.plot(xs_, ys_, color="#b3261e", lw=.8, ls=(0, (5, 2, 1, 2)))
    for x in U: bg.add_patch(Rectangle(K(x["u0"], x["v1"]), T_["W"] * sk, T_["W"] * sk, fc=SUP, ec=SUP, lw=.3))
    bg.text(*K(14, -18), "390 FOREST AVE", fontsize=4.2, fontweight="bold", ha="center", va="center", color=INK)
    bg.text(*K(13, 27.5), "441 BAIRD ST", fontsize=4.2, fontweight="bold", ha="center", va="center", color=INK)
    bg.text(*K(10, 6.5), "deck", fontsize=3.8, ha="center", va="center", color="#6b5235")
    kx, ky = K(27.5, 7); bg.plot([1.42, kx - .04], [9.68, ky + .05], color=GREY, lw=.3)
    bg.text(.6, 9.68, "west pocket: HP-A, B, C", fontsize=3.8, ha="left", va="center", color=SUP)
    bg.text(*K(-6, -44), "Forest Ave", fontsize=3.8, ha="center", va="center", color=GREY, rotation=90)
    bg.text(*K(-6, 49), "Baird St", fontsize=3.8, ha="center", va="center", color=GREY, rotation=90)
    bg.text(4.3, 8.05, "red: the lot line (county map)", fontsize=3.8, ha="right", va="center", color="#b3261e")
    _north(bg, 4.6, 9.55, S)

    # ============ 2 PLAN at 3/8 in.
    sc = .375; Xp, Yp = 12.07, 5.25; ua, ub, va, vb = 21.0, 32.5, -3.0, 18.0
    Pp = lambda u, v: (Xp - v * sc, Yp + (u - ua) * sc)
    head(5.4, 9.95, "2  PLAN OF THE POCKET (3/8 in. = 1 ft), turned like the floor plans")
    def R(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = Pp(u0, v0), Pp(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    win = sbox(ua, va, ub, vb)
    nb = [g for g in S["parcels"] if g.intersection(win).area > 1 and not g.equals(S["parcel"])]
    for g in nb: _poly(bg, Pp, g.intersection(win), fc="#f4f6f1", ec="none")
    _poly(bg, Pp, PK["w390"].intersection(win), fc="#e7e2d3", ec="#6b6555", lw=.8)
    _poly(bg, Pp, S["b441"].intersection(win), fc="#eef0f2", ec="#6b7480", lw=.7)
    _poly(bg, Pp, deckg.intersection(win), fc="#e3d3b3", ec="none")
    for v_ in np.arange(.3, 16.5, .5):
        fv = deck_v(ua)
        if v_ < fv - .1: bg.plot([Pp(ua, v_)[0]] * 2, [Pp(ua, v_)[1], Pp(P_["u_deck"], v_)[1]], color="#b39a6e", lw=.25)
    w441 = st.scan441()["windows"]
    for a_, c_ in w441:
        if c_ > ua: R(max(a_, ua), face(max(a_, ua)) - .05, min(c_, ub), face(max(a_, ua)) + .35, fc="#cfe3f5", ec=RET, lw=.5)
    vv = np.linspace(va, vb, 40); bg.plot([Pp(PK["lot_u"](v), v)[0] for v in vv], [Pp(PK["lot_u"](v), v)[1] for v in vv], color="#b3261e", lw=1.1, ls=(0, (6, 2, 1.5, 2)))
    bg.plot([Pp(P_["u_deck"], 0)[0], Pp(P_["u_deck"], deck_v(P_["u_deck"]))[0]], [Pp(P_["u_deck"], 0)[1]] * 2, color=INK, lw=1.8)
    for x in U:
        R(x["u0"] - .17, x["v0"] - .17, x["u1"] + .17, x["v1"] + .17, fc="#d3d7dc", ec="#6b7480", lw=.5)
        R(x["u0"], x["v0"], x["u1"], x["v1"], fc="white", ec=SUP, lw=1.0)
        cx_, cy_ = Pp((x["u0"] + x["u1"]) / 2, x["vc"]); bg.add_patch(Circle((cx_, cy_), .36, fc="none", ec=SUP, lw=.5))
        bg.text(cx_, cy_ + .1, x["tag"], fontsize=5.0, fontweight="bold", color=SUP, ha="center", va="center")
        bg.text(cx_, cy_ - .05, f"{x['tons']:g} ton", fontsize=3.9, color=SUP, ha="center", va="center")
        bg.text(cx_, cy_ - .16, f"pad EL {x['pad']:.2f}", fontsize=3.7, color=SUP, ha="center", va="center")
        R(x["u1"] - .22, x["v0"] + .35, x["u1"], x["v1"] - .35, fc="#fbe3e1", ec=LS, lw=.4)          # control box / valves: the west side
    # line set cover: sleeve on 390's south wall, down, west along the wall's foot, then south along the units' west side
    cu = PK["cover_u"]; su = PK["sleeve_u"]
    bg.add_patch(Circle(Pp(su, -.2), .065, fc="#fbe3e1", ec=LS, lw=.8))
    pts = [(su, 0), (su, .4), (cu, .4), (cu, U[-1]["vc"])]
    bg.plot([Pp(*p)[0] for p in pts], [Pp(*p)[1] for p in pts], color=LS, lw=2.2, alpha=.55, solid_capstyle="butt")
    for x in U: bg.plot([Pp(cu, x["vc"])[0], Pp(x["u1"], x["vc"])[0]], [Pp(cu, x["vc"])[1]] * 2, color=LS, lw=1.2, alpha=.7)
    # shutoffs on 390's south wall at the deck's west end; working space on the deck; conduit on grade to the units; gate in the rail
    SH = SHUT
    for k, (a_, c_) in SH["d"].items(): R(a_, .02, c_, .3, fc="#3a3f47", ec=INK, lw=.3)
    R(SH["work"][0], .3, SH["work"][1], SH["work"][2], fc="none", ec=INK, lw=.45, ls=(0, (1.5, 1.5)))
    for i, k in enumerate("ABC"):                                # three conduits, nested: A nearest the wall turns farthest out (E-201 view 2)
        x = next(x_ for x_ in U if x_["k"] == k); m_ = sum(SH["d"][k]) / 2; v_ = SH["conduit_v"] + .12 * i; u_ = SH["conduit_u"] + .12 - .1 * i
        pc = [(m_, .3), (m_, v_), (u_, v_), (u_, x["vc"] + .3), (x["u1"], x["vc"] + .3)]
        bg.plot([Pp(*p)[0] for p in pc], [Pp(*p)[1] for p in pc], color="#3a3f47", lw=.7)
    R(P_["u_deck"] - .29, .85, P_["u_deck"], 1.14, fc="#c8ab7c", ec="#6b5235", lw=.5, zorder=6)          # the rail's end post, set off the wall
    g0, g1 = P_["gate"]
    bg.plot([Pp(P_["u_deck"], g0)[0], Pp(P_["u_deck"], g1)[0]], [Pp(P_["u_deck"], 0)[1]] * 2, color="#e3d3b3", lw=2.4, solid_capstyle="butt")
    bg.add_patch(mpl_arc(Pp(P_["u_deck"], g1), 2 * (g1 - g0) * sc, 2 * (g1 - g0) * sc, theta1=270, theta2=360, color=INK, lw=.4))   # swings onto the deck
    bg.plot([Pp(P_["u_deck"], g1)[0]] * 2, [Pp(P_["u_deck"], g1)[1], Pp(P_["u_deck"], g1)[1] - (g1 - g0) * sc], color=INK, lw=.6)
    lab = lambda u, v, t, fs=4.3, col=INK, rot=0, bold=False, ha="center": bg.text(*Pp(u, v), t, fontsize=fs, color=col, ha=ha, va="center", rotation=rot,
                                                                                   fontweight="bold" if bold else "normal", linespacing=1.1, path_effects=HALO)
    lab(23.0, -1.6, "390 FOREST AVE\nlower flat (scan)", bold=True, fs=4.2)
    lab(22.0, 17.1, "441 BAIRD ST", bold=True, fs=4.2)
    lab(29.0, 17.15, "roof edge (county)", fs=3.6, col=GREY)
    lab(22.25, 2.2, "DECK (entrance)", col="#6b5235", fs=4.3, bold=True)
    lab(23.0, 13.8, "441 bedroom\nwindow", fs=3.6, col=RET)
    lab(22.8, 1.85, "work here: 3'-0\"\nclear on the deck", fs=3.6)
    lab(24.2, 6.4, "deck's west end and rail (measure)", fs=3.6, ha="left")
    lab(PK["lot"] + .32, 8.1, "LOT LINE (county map: find the pins)", col="#b3261e", fs=3.9)
    lab(PK["lot"] + .85, 2.0, "386 Forest Ave (yard)", fs=3.8, col=GREY); lab(PK["lot"] + .85, 15.2, "387 Baird St", fs=3.8, col=GREY)
    lab(cu + .3, 12.6, "line set cover", col=LS, fs=3.7, ha="left")
    lab(su - .55, -.55, "sleeve", col=LS, fs=3.7)
    lab(PK["u_sw"] + .75, -.9, "390's SW\ncorner", fs=3.7)
    lab(PK["u1"] + 1.15, 5.6, "control boxes and valves on the west side: 24 in. clear", fs=3.6, col=LS)
    lab(23.4, 4.45, "shutoffs on 390's wall:\nD-A, D-B, D-C (E-201)", fs=3.6)
    bg.plot([Pp(23.4, 3.1)[0], Pp(23.35, .38)[0]], [Pp(23.4, 3.1)[1], Pp(23.35, .38)[1]], color=GREY, lw=.3)      # leader to the middle shutoff
    lab(P_["u_deck"] - 1.9, (g0 + g1) / 2 + .2, "gate, swings onto\nthe deck; 2 steps\ndown to the pads", fs=3.6)
    lab(SH["conduit_u"] + .2, 12.6, "3 conduits (buried)", fs=3.4, col="#3a3f47", ha="right")
    # dimensions
    _chain(bg, Pp, [0] + sum([[x["v0"], x["v1"]] for x in U], []) + [PK["f441"]], "v", 30.55, 1, fs=3.9)
    for vv_ in (0.0, PK["f441"]): bg.plot([Pp(30.35, vv_)[0]] * 2, [Pp(30.35, vv_)[1], Pp(30.75, vv_)[1]], color=GREY, lw=.25)
    _chain(bg, Pp, [P_["u_deck"], PK["u0"], PK["u1"], PK["lot"]], "u", 14.55, 1, labels=[ftin(PK["u0"] - P_["u_deck"]), ftin(T_["W"]), ftin(PK["to_lot"]) + " *"], fs=3.9)
    _chain(bg, Pp, [P_["u_deck"], su, PK["u_sw"]], "u", -2.35, -1, fs=3.7)
    _north(bg, 12.9, 4.95, S)

    # ============ 3 VIEW FROM THE DECK, LOOKING WEST (1/4 in. = 1 ft): 441 on the left, 390 on the right
    ss = .25; zb = 920.0; vR = PK["f441"] + 1.4; Xs, Ys = 5.65, .75
    Ps = lambda v, z: (Xs + (vR - v) * ss, Ys + (z - zb) * ss)
    head(5.4, 4.55, "3  VIEW FROM THE DECK, LOOKING WEST (1/4 in. = 1 ft)")
    uc = PK["uc"]; vs = np.linspace(-1.4, vR, 40); gz = [st.ground(uc, v) for v in vs]
    bg.add_patch(MPoly([Ps(vs[0], zb)] + [Ps(v, z) for v, z in zip(vs, gz)] + [Ps(vs[-1], zb)], closed=True, fc="#e9e2d2", ec="none"))
    bg.plot([Ps(v, z)[0] for v, z in zip(vs, gz)], [Ps(v, z)[1] for v, z in zip(vs, gz)], color="#7a5c36", lw=.6, ls=(0, (3, 2)))
    def Rs(v0, z0, v1, z1, **kw):
        (a_, b_), (c_, d_) = Ps(v0, z0), Ps(v1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    top = PK["sleeve_z"] + 1.0
    Rs(-1.4, zb, 0, top, fc="#e7e2d3", ec="#6b6555", lw=.5); Rs(PK["f441"], zb, vR, top, fc="#eef0f2", ec="#6b7480", lw=.5)
    bg.plot([Ps(-1.4, PK["floor3"])[0], Ps(0, PK["floor3"])[0]], [Ps(0, PK["floor3"])[1]] * 2, color="#6b6555", lw=.5, ls=(0, (2, 1.5)))
    prev = None
    for x in U:
        Rs(x["v0"] - .17, x["pad"] - T_["pad"] - .5, x["v1"] + .17, x["pad"], fc="#d3d7dc", ec="#6b7480", lw=.4)
        Rs(x["v0"], x["pad"], x["v1"], x["pad"] + T_["H"], fc="white", ec=SUP, lw=.9)
        bg.annotate("", xy=Ps(x["vc"], x["pad"] + T_["H"] + 2.2), xytext=Ps(x["vc"], x["pad"] + T_["H"] + .15),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=HOT, lw=.9))
        bg.text(*Ps(x["vc"], x["pad"] + T_["H"] / 2), f"{x['tag']}\npad\nEL {x['pad']:.2f}", fontsize=3.8, color=SUP, ha="center", va="center", linespacing=1.05)
        if prev is not None:
            vm = (prev["v1"] + x["v0"]) / 2; Rs(vm - .33, x["pad"] - .5, vm + .33, prev["pad"] - .05, fc="#c9c2b0", ec="#6b6555", lw=.4)
        prev = x
    Rs(0, U[0]["pad"] + .3, .35, PK["sleeve_z"], fc="#fbe3e1", ec=LS, lw=.4)                    # the cover, seen edge-on down 390's wall
    bg.plot([Ps(-1.4, P_["deck_el"])[0], Ps(PK["f441"], P_["deck_el"])[0]], [Ps(0, P_["deck_el"])[1]] * 2, color="#8a6a3a", lw=.6, ls=(0, (4, 2)))
    lb = lambda v, z, t, ha="center", col=INK, fs=3.8: bg.text(*Ps(v, z), t, fontsize=fs, color=col, ha=ha, va="center", linespacing=1.08, path_effects=HALO)
    lb(-.7, top - .6, "390", fs=4.6); lb(PK["f441"] + .7, top - .6, "441", fs=4.6)
    lb(-.7, PK["floor3"] + .45, "lower\nflat\nfloor", fs=3.4)
    lb(9.0, top - .3, "open sky: 5 ft clear above every unit", col=HOT)
    lb(.55, PK["sleeve_z"] - .1, f"sleeve EL {PK['sleeve_z']:.1f}; cover down 390's wall", ha="right", col=LS)
    lb(PK["f441"] - .3, P_["deck_el"] + .3, f"deck EL {P_['deck_el']:.1f} (in front)", ha="right", col="#6b5235")
    lb(U[1]["vc"] + 1.5, zb + .45, "ground (state LiDAR, dashed); level pads on gravel; low block steps hold the soil between them", col=GREY, fs=3.5)

    # ============ 4 schedule and rules (left column)
    xt, yt = .5, 7.75
    head(xt, yt, "4  THE UNITS AND WHAT EACH NEEDS")
    rows = [["Tag", "Serves", "Type", "Size", "Pad EL", "Shutoff", "Breaker", "Line set"]]
    for x in sorted(U, key=lambda x_: x_["k"]):
        typ = f"{SYS[x['k']]['hp']['model']}, with AH-" + x["k"]
        rows.append([x["tag"], SERVES[x["k"]], typ, f"{x['tons']:g} ton", f"{x['pad']:.2f}", f"D-{x['k']}, 30 A", f"{SYS[x['k']]['hp']['mop']} A, GFCI", f"LS-{x['k']}, M-202"])
    yy = table(bg, xt, yt - .13, [.38, .55, 1.2, .38, .42, .5, .5, .6], rows, fs=4.3, rh=.128) - .12
    for t_ in ["Drawn at a 32 x 32 x 40 in. envelope. The GLZS4B heat pump is 29 x 29 x 32-1/2 in.:",
               "it sits centered on the same pad, 1-1/2 in. inside the envelope each side; every clearance holds.",
               "Clear: 12 in. on every side to walls, the deck and the lot line; 24 in. between",
               "units and on the control-box side (west); 5 ft open above. Out of the drip lines.",
               "Pads: 36 x 36 x 4 in., level, on 4 in. of compacted gravel, each at its own level.",
               "Shutoffs: on 390's south wall at the deck's west end (5); gate in the rail for service.",
               "Sleeve: one sealed 4 in. sleeve in 390's south wall, at the lower flat's ceiling;",
               "UV-rated line-set cover down the wall and along the units' west side.",
               f"* {ftin(PK['to_lot'])} to the lot line on the county map. If the city needs 5 ft for air",
               f"conditioners, move the units {ftin(5.0 - PK['to_lot'])} east and pull the deck's west end back the same."]:
        bg.text(xt, yy, t_, fontsize=4.35, color=INK, va="center"); yy -= .118

    # ============ 5 SHUTOFFS ON 390's SOUTH WALL, from the deck (shared with E-201)
    head(.5, 5.55, "5  SHUTOFFS ON 390's SOUTH WALL AT THE DECK'S WEST END, FROM THE DECK (3/8 in. = 1 ft)")
    shutoff_elev(bg, 1.15, 1.75, .375, dims_west=True)

    # ============ 6 check on site
    xc, yc = 10.65, 4.55
    head(xc, yc, "6  CHECK ON SITE BEFORE THE PADS")
    yy = yc - .2
    for t_ in ["1  Lot line: find the corner pins or have it surveyed. The",
               "   units need 12 in. to it (5 ft if the city says so).",
               "2  Morgantown Planning: are air conditioners allowed",
               "   this close to a side lot line? Ask first.",
               "3  The deck's west end and rail: where they really are.",
               "   The units start 1 ft west of the rail.",
               "4  390's south-west corner: the sleeve goes 1'-2 1/2\"",
               "   east of it, between the ceiling joists.",
               "5  The tree in the pocket comes out, roots and all.",
               "6  Gutters on both roofs over the pocket: no water or",
               "   ice dropping onto the units.",
               "7  Ground: it falls about 1 ft in 4 toward 441. Cut",
               "   each pad level; block steps between them."]:
        bg.text(xc, yy, t_, fontsize=4.3, color=INK, va="center"); yy -= .118
    bad = b.clarity(fig, None, None, bg); print("M-201 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:30]]
    b.save(fig, "M-201", pdf)


def lineset_sheet(pdf):
    """M-202: the three line sets, from each air handler to its heat pump in the west pocket: routes, lengths, sizes."""
    PK = pocket(); Ls = lineset_lengths(); D3 = mr.layout(3); st = PK["st"]; P_ = POCKET
    notes = [("This sheet", ["How each refrigerant line set runs from", "its air handler to its heat pump in", "the west pocket, with the lengths and", "sizes, and the rules for running them."]),
             ("Routes", ["B and C come down the old chimney", "chase; all three cross the lower flat's", "ceiling together to one sleeve near", "390's south-west corner."])]
    fig, bg, _ = b.bsheet("M-202", "Line sets: routes and lengths", 0, notes, sub="Rear building · all flats")
    _scale(fig, "Plan 3/16 in. = 1 ft; elevation 1/4 in. = 1 ft; riser not to scale · on 11 x 17")
    bg.text(.5, 10.25, "REFRIGERANT LINE SETS: FROM EACH AIR HANDLER TO ITS HEAT PUMP IN THE WEST POCKET", fontsize=9.5, fontweight="bold", color=INK, va="center")
    head = lambda x, y, t: bg.text(x, y, t, fontsize=6.4, fontweight="bold", color=INK, va="center")

    # ---- 1 riser (schematic)
    head(.5, 9.95, "1  RISER (not to scale)")
    x0 = .9; fy = {"A": 5.75, "B": 7.1, "C": 8.45}; fh = 1.05; chx = 2.75; wx = 5.35; cy0 = fy["A"] + fh - .12
    names = {"A": "Lower flat", "B": "Middle flat", "C": "Upper flat"}
    for k, y_ in fy.items():
        bg.plot([x0 - .3, wx], [y_, y_], color=GREY, lw=.6); bg.plot([x0 - .3, wx], [y_ + fh, y_ + fh], color="#c3c8ce", lw=.4, ls=(0, (3, 2)))
        bg.text(x0 - .3, y_ - .1, names[k], fontsize=4.4, color=INK, ha="left", va="center")
    bg.add_patch(Rectangle((chx - .13, cy0 - .1), .26, fy["C"] + fh - cy0 + .1, fc="#f4f1ea", ec="#8a7f68", lw=.5))
    bg.text(chx, fy["C"] + fh + .15, "old chimney chase", fontsize=4.0, ha="center", va="center", color=INK)
    bg.add_patch(Rectangle((wx, 5.1), .16, fy["C"] + fh - 5.1 + .2, fc="#e7e2d3", ec="#6b6555", lw=.5))
    bg.text(wx + .08, fy["C"] + fh + .38, "390's south\nwall", fontsize=4.0, ha="center", va="center", linespacing=1.05)
    off = {"A": .1, "B": 0, "C": -.1}
    for k, y_ in fy.items():
        fx = x0 + .35; bg.add_patch(Rectangle((fx - .22, y_), .44, .72, fc="#eadcf3", ec=SUP, lw=.6))
        bg.text(fx, y_ + .36, f"AH-{k}", fontsize=3.9, ha="center", va="center", color=SUP, linespacing=1.05)
        o_ = off[k]; xa = chx + o_; ya = cy0 + o_
        if k == "A": path = [(fx + .22, y_ + .55), (fx + .5, y_ + .55), (fx + .5, ya), (wx + .25, ya)]
        else: path = [(fx + .22, y_ + .55), (xa, y_ + .55), (xa, ya), (wx + .25, ya)]
        path += [(wx + .25 + .1 + o_, ya), (wx + .35 + o_, 5.3)]
        bg.plot(*zip(*path), color=LS, lw=1.0)
        bg.text(fx + .5 if k == "A" else xa + .06, y_ + .64, f"LS-{k}", fontsize=3.8, color=LS, ha="left", va="center")
    bg.text((chx + wx) / 2 + .2, cy0 + .27, "all three in the lower flat's ceiling", fontsize=3.9, ha="center", va="center", color=LS)
    gy = 5.25
    bg.plot([wx + .16, 6.95], [gy + .1, gy - .25], color="#7a5c36", lw=.6)
    for i, k in enumerate("CBA"):
        ux = wx + .55 + i * .45; uy = gy - .05 - i * .12
        bg.add_patch(Rectangle((ux - .17, uy - .02), .34, .3, fc="white", ec=SUP, lw=.6)); bg.text(ux, uy + .13, k, fontsize=4.0, ha="center", va="center", color=SUP, fontweight="bold")
    bg.text(wx + 1.0, gy - .55, "HP-C, B, A in the west pocket (M-201)", fontsize=3.9, ha="center", va="center", color=INK)
    bg.text(wx + .55, cy0 + .05, "sleeve", fontsize=3.8, ha="left", va="center", color=LS)

    # ---- 2 lower flat plan with the route
    head(7.3, 9.95, "2  LOWER FLAT: THE ROUTE IN THE CEILING (3/16 in. = 1 ft)")
    s2 = .1875; o3 = q.outline(3); X2, Y2 = 7.35 - o3.bounds[0] * s2, 4.75 - o3.bounds[1] * s2; P2 = lambda x, y: (X2 + x * s2, Y2 + y * s2)
    bg.add_patch(MPoly([P2(x, y) for x, y in o3.exterior.coords], closed=True, fc="#f6f4ef", ec="#6b6555", lw=.7))
    for r in b.LV[3]["rooms"]:
        sh = mr.room_shape(r)
        for G_ in (sh.geoms if hasattr(sh, "geoms") else [sh]): bg.add_patch(MPoly([P2(x, y) for x, y in G_.exterior.coords], closed=True, fc="none", ec="#c3c8ce", lw=.35))
        if sh.area > 45: c_ = sh.representative_point(); bg.text(*P2(c_.x, c_.y), r["name"].split(" (")[0], fontsize=3.8, color=GREY, ha="center", va="center")
    for t_ in mr.TRUNK[3]: bg.plot([P2(*p)[0] for p in t_], [P2(*p)[1] for p in t_], color=SUPF, lw=3.0, alpha=.9, solid_capstyle="butt")
    ch = mr.CHASE[3]; bg.add_patch(Rectangle(P2(ch[0], ch[1]), (ch[2] - ch[0]) * s2, (ch[3] - ch[1]) * s2, fc="#e3e6ea", ec=INK, lw=.5))
    pth = D3["ls_main"]["path"]; bg.plot([P2(*p)[0] for p in pth], [P2(*p)[1] for p in pth], color=LS, lw=2.2, alpha=.75)
    pa = D3["ls"][0]["path"]; bg.plot([P2(*p)[0] for p in pa], [P2(*p)[1] for p in pa], color=LS, lw=1.0)
    fa = pa[0]; bg.add_patch(Rectangle(P2(fa[0], fa[1] - .9), .3 * 0 + 1.5 * s2, 1.8 * s2, fc="#eadcf3", ec=SUP, lw=.6))
    bg.text(P2(fa[0] + 1.6, fa[1])[0], P2(fa[0] + 1.6, fa[1])[1], "AH-A", fontsize=3.9, color=SUP, ha="left", va="center", fontweight="bold", path_effects=HALO)
    sx, sy = P2(*mr.SLEEVE_LS); bg.add_patch(Circle((sx, sy), .06, fc="#fbe3e1", ec=LS, lw=.8))
    bg.text(sx + .15, sy - .2, "sleeve to the west pocket", fontsize=3.9, color=LS, ha="left", va="center", path_effects=HALO)
    bg.text(*P2(ch[2] + .6, ch[3] + .9), "chase: LS-B and LS-C come down", fontsize=3.9, color=INK, ha="left", va="center", path_effects=HALO)
    mid = ((pth[2][0] + pth[3][0]) / 2, (pth[2][1] + pth[3][1]) / 2)
    bg.text(*P2(pth[3][0] + .6, pth[3][1] - 3.84), f"LS-A, B, C together, {sum(math.dist(a, c) for a, c in zip(pth[:-1], pth[1:])):.0f} ft:\nin the joist bays, under the floor above",
            fontsize=3.9, color=LS, ha="left", va="center", linespacing=1.1, path_effects=HALO)
    _north(bg, 12.85, 4.45, PK["S"]) if False else None
    bg.annotate("", xy=(13.05, 4.45), xytext=(12.75, 4.45), arrowprops=dict(arrowstyle="-|>,head_length=0.28,head_width=0.13", color=INK, lw=.9))
    bg.text(12.62, 4.45, "N", fontsize=5.0, fontweight="bold", color=INK, va="center", ha="center")
    bg.text(7.35, 4.45, "Lavender: the supply trunk (M-101). Red: the line sets. North to the right.", fontsize=4.1, color=GREY, va="center")

    # ---- 3 lengths
    head(.5, 4.45, "3  LENGTHS (ft) AND SIZES")
    rows = [["Line set", "Coil up", "To chase", "Down chase", "Ceiling", "Outside", "Slack", "TOTAL", "Liquid", "Suction"]]
    for k in "ABC":
        L_ = Ls[k]; liq, suc = mq.LINESET[SYS[k]["tons"]]
        rows.append([f"LS-{k} to HP-{k}", f"{L_['coil']:.0f}", f"{L_['own']:.0f}", f"{L_['chase']:.0f}", f"{L_['ceiling']:.0f}", f"{L_['outside']:.0f}", f"{L_['slack']:.0f}", f"about {L_['total']:.0f}", liq, suc + " ins."])
    yy = table(bg, .5, 4.3, [.78, .45, .52, .62, .5, .52, .42, .62, .45, .7], rows, fs=4.4, rh=.13) - .14
    for t_ in ["Sizes are the usual ones for 1.5-2 ton; the maker's tables govern, and a long run",
               f"can need a larger suction line. LS-C is the longest, about {max(L_['total'] for L_ in Ls.values()):.0f} ft: check each unit's",
               "maximum length and lift. The coils for B and C sit up to about 20 ft above their units.",
               "Insulate the suction line (1/2 in. elastomeric pipe insulation), UV-protected outside. Support every",
               "4-6 ft. Firestop where the sets enter and leave the chase and at each floor; seal the",
               "sleeve. Holes through joists: mid-depth, no larger than 1/3 of the depth, 2 in. from the edges.",
               f"Pressure-test, evacuate and charge per the maker. Factory charge covers {mq.HP_CHARGE_FT} ft: add R-32 for every",
               "foot beyond, as the unit's chart says (all three are longer). Label each set at both ends (LS-A, B, C)."]:
        bg.text(.5, yy, t_, fontsize=4.4, color=INK, va="center"); yy -= .122

    # ---- 4 the sleeve and cover on 390's south wall, seen from the pocket looking north
    se_ = .25; zb = 923.5; X4, Y4 = 7.6, .75; ua, ub = 17.0, 31.6
    Pe = lambda u, z: (X4 + (ub - u) * se_, Y4 + (z - zb) * se_)
    head(7.3, 3.95, "4  WHERE THEY LEAVE 390: ITS SOUTH WALL FROM THE POCKET, LOOKING NORTH (1/4 in. = 1 ft)")
    def Rw(u0, z0, u1, z1, **kw):
        (a_, b_), (c_, d_) = Pe(u0, z0), Pe(u1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    ztop = PK["sleeve_z"] + 2.0
    Rw(ua, zb, PK["u_sw"], ztop, fc="#f1ede3", ec="#6b6555", lw=.6)
    L3 = bay_layout(); d0, d1 = L3["door"]; Rw(d0, PK["floor3"], d1, PK["floor3"] + 6.67, fc="white", ec="#6b6555", lw=.5)
    uu = np.linspace(P_["u_deck"], ub, 30); gz = [st.ground(u, .3) for u in uu]
    bg.add_patch(MPoly([Pe(uu[0], zb)] + [Pe(u, z) for u, z in zip(uu, gz)] + [Pe(ub, zb)], closed=True, fc="#e9e2d2", ec="none"))
    bg.plot([Pe(u, z)[0] for u, z in zip(uu, gz)], [Pe(u, z)[1] for u, z in zip(uu, gz)], color="#7a5c36", lw=.6, ls=(0, (3, 2)))
    bg.plot([Pe(ua, PK["floor3"])[0], Pe(PK["u_sw"], PK["floor3"])[0]], [Pe(0, PK["floor3"])[1]] * 2, color="#6b6555", lw=.5, ls=(0, (2, 1.5)))
    bg.plot([Pe(ua, PK["sleeve_z"] + .5)[0], Pe(PK["u_sw"], PK["sleeve_z"] + .5)[0]], [Pe(0, PK["sleeve_z"] + .5)[1]] * 2, color="#6b6555", lw=.5, ls=(0, (2, 1.5)))
    Rw(ua, P_["deck_el"] - .15, P_["u_deck"], P_["deck_el"], fc="#c8ab7c", ec="#6b5235", lw=.4)
    Rw(P_["u_deck"] - .29, P_["deck_el"], P_["u_deck"], P_["deck_el"] + 3.0, fc="#c8ab7c", ec="#6b5235", lw=.4)       # the west-end rail, end-on
    w0, w1, h0, h1 = SHUT["way"]; Rw(w0, P_["deck_el"] + h0, w1, P_["deck_el"] + h1, fc="#b9bec4", ec="#4a5059", lw=.4)
    for a_, c_ in SHUT["d"].values(): Rw(a_, P_["deck_el"] + SHUT["h"][0], c_, P_["deck_el"] + SHUT["h"][1], fc="#4a5059", ec=INK, lw=.3)
    su = PK["sleeve_u"]; cu = PK["cover_u"]; zg = st.ground(su, .3)
    Rw(su - .2, zg + .35, su + .2, PK["sleeve_z"], fc="#fbe3e1", ec=LS, lw=.5)
    Rw(su - .2, zg + .35, cu + .2, zg + .7, fc="#fbe3e1", ec=LS, lw=.5)
    bg.add_patch(Circle(Pe(su, PK["sleeve_z"]), .065, fc="white", ec=LS, lw=.9))
    x_ = U0 = PK["units"][0]; Rw(x_["u0"], x_["pad"], x_["u1"], x_["pad"] + TD["H"], fc="none", ec=SUP, lw=.7, ls=(0, (3, 2)))
    bg.text(*Pe((x_["u0"] + x_["u1"]) / 2, x_["pad"] + TD["H"] / 2), "HP-C\n(1 ft in\nfront)", fontsize=3.8, color=SUP, ha="center", va="center", linespacing=1.05)
    lw_ = lambda u, z, t, ha="left", col=INK: bg.text(*Pe(u, z), t, fontsize=3.9, color=col, ha=ha, va="center", linespacing=1.08, path_effects=HALO)
    lw_(23.35, P_["deck_el"] + 5.6, "shutoffs\n(M-201, E-201)", ha="center")
    lw_(su + .35, PK["sleeve_z"] + .05, f"sleeve EL {PK['sleeve_z']:.1f}", col=LS)
    lw_(su + .35, PK["sleeve_z"] - 1.2, "cover down the wall", col=LS)
    lw_(21.5, PK["sleeve_z"] + 1.1, "390's south wall (lower flat)", ha="center")
    lw_(21.5, PK["sleeve_z"] + .25, "its ceiling (inside)", ha="center", col=GREY)
    lw_((d0 + d1) / 2, PK["floor3"] + 5.0, "lower\nflat's\ndoor", ha="center", col=GREY)
    lw_(22.6, PK["floor3"] + .3, "floor (inside)", ha="center", col=GREY)
    lw_(22.6, P_["deck_el"] - .7, "deck (in front)", ha="center", col="#6b5235")
    lw_(PK["u_sw"] + .2, ztop - .4, "390's SW corner", ha="left")
    lw_(29.6, zg - .45, "ground (LiDAR)", ha="center", col=GREY)
    _dimline(bg, Pe(su - .9, PK["floor3"]), Pe(su - .9, PK["sleeve_z"]), ftin(P_["sleeve_h"]), 1, fs=3.9)
    _dimline(bg, Pe(su, ztop + .45), Pe(PK["u_sw"], ztop + .45), ftin(PK["u_sw"] - su), 1, fs=3.9)
    bad = b.clarity(fig, None, None, bg); print("M-202 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:30]]
    b.save(fig, "M-202", pdf)


SHEETS = [("M-001", "Mechanical notes and schedules", notes_sheet), ("M-002", "Heating and cooling loads", loads_sheet),
          ("M-003", "Air distribution, outdoor units and venting", dist_sheet), ("M-201", "Heat pumps: west pocket", pocket_sheet), ("M-202", "Line sets: routes and lengths", lineset_sheet),
          ("M-501", "Mechanical details", details_sheet), ("M-502", "Duct systems in 3D", iso_sheet)] + [
          (n, t, (lambda fl_, n_: (lambda pdf: plan_sheet(pdf, n_, fl_)))(fl, n)) for n, t, fl in
          (("M-101", "Lower flat: HVAC plan", 3), ("M-102", "Middle flat: HVAC plan", 4), ("M-103", "Upper flat main floor: HVAC plan", 5), ("M-104", "Attic: HVAC plan", 6))]

STUDIES = [("SK-201", "Condenser bay under the deck: dimensions", cond_sheet), ("SK-202", "Condenser bay: 3D, unit and airflow", site_sheet),
           ("SK-203", "Condensers compared: the worst case", compare_sheet), ("SK-204", "Deck over the bay: top view and slat panel", deck_sheet),
           ("SK-205", "Deck over the bay: doors, plan and 3D", deck_detail_sheet)]

if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages
    only = sys.argv[1:]
    if only in (["deck"], ["studies"]):
        out = os.path.join(b.HERE, "drawings", "390-Forest_Deck-Over-Condenser-Bay.pdf" if only == ["deck"] else "390-Forest_Condenser-Studies.pdf")
        with PdfPages(out) as pdf:
            for n, _t, fn in STUDIES:
                if only == ["studies"] or n in ("SK-204", "SK-205"): fn(pdf)
        print("wrote", out); sys.exit()
    else:
        out = os.path.join(b.HERE, "drawings", "390-Forest_Mechanical_Rev3.pdf" if not only else "_test_m.pdf")
    with PdfPages(out) as pdf:
        for n, _t, fn in SHEETS:
            if not only or n in only: fn(pdf)
    print("wrote", out)
