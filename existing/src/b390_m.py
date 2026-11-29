"""390 Forest Ave builder set: mechanical (HVAC). Sheets M-001 (notes, equipment and fan schedules), M-002 (heating and cooling loads),
M-003 (air distribution schedule, outdoor units, venting) and M-101 to M-104 (duct plans). Gut renovation: all HVAC is new.

One direct-vent gas furnace with a cased cooling coil and an outdoor condenser per flat. Supply trunk in the ceiling framing, round
branches to a register per room, one central filter return per flat (plus an attic return for the upper flat), jump ducts from the
bedrooms, bath fans for exhaust and continuous ventilation, dryer and range-hood exhaust, PVC venting up the old chimney chase.
Loads and airflows: b390_mq.py. Line sets to the condensers are NOT final: the condensers' place under the rear deck is pending."""
import math
import os
import sys
from functools import lru_cache

import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, Polygon as MPoly, Rectangle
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
LINESETS_FINAL = False
TBD = "LINE SETS NOT FINALIZED: the condenser bay under the rear deck is drawn on M-201; route and lengths are set once its place along the wall is confirmed."

TBD_SHORT = "Line sets NOT FINALIZED"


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
        self.hard = unary_union(obs + block)
        self.soft = []                                            # labels and diamonds placed so far
        for t in ax.texts:
            if t.get_text().strip(): self.soft.append(self.bbox(t))
        self.leaders = []

    def bbox(self, t, pad=1.2):
        bb = t.get_window_extent(self.r); (u0, v0), (u1, v1) = self.inv.transform((bb.x0 - pad, bb.y0 - pad)), self.inv.transform((bb.x1 + pad, bb.y1 + pad))
        return box(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))

    def ok(self, shp):
        return not shp.intersects(self.hard) and not any(shp.intersects(o) for o in self.soft) and not any(shp.intersects(l_) for l_ in self.leaders)

    def label(self, p, txt, col, r0=.6, fs=3.5, rmax=8.0, z=14):
        x, y = p; t = self.ax.text(x, y, txt, fontsize=fs, color=col, ha="center", va="center", fontweight="bold", zorder=z, path_effects=HALO)
        for r_ in np.arange(r0, rmax, .2):
            for ang in range(0, 360, 15):
                cx, cy = x + r_ * math.cos(math.radians(ang)), y + r_ * math.sin(math.radians(ang))
                t.set_position((cx, cy)); bb = self.bbox(t)
                if self.ok(bb):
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
    notes = [("This sheet", [f"System {k}: {q.FLATS[k]['name'].split(' (')[0].lower()}, furnace F-{k},", f"{s['tons']:g} ton cooling, {s['cfm']} CFM blower.", *where,
                             "Every register is high on a wall. Each", "has a tag and CFM; each run its round", "size. Schedule M-003, details M-501."]),
             ("Rules", ["Joist direction is not known: ducts are", "drawn square; run each in its joist bay", "or shift it a bay, keeping the sizes.",
                        "No duct crosses another flat, the chase,", "a stair opening or a panel's space.", "Outside caps: see M-001 note 6."])]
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
    for h in D["heater"]:
        (x, y), n = h["p"], h["n"]; r_ = box(x - .6 + n[0] * .1, y - .15 + n[1] * .15, x + .6 + n[0] * .1, y + .15 + n[1] * .15) if n[0] == 0 else box(x - .15 + n[0] * .15, y - .6, x + .15 + n[0] * .15, y + .6)
        patch(ax, r_, fc="#fde3c4", ec=EXH, lw=.7, zorder=9.5); block.append(r_)
    # labels
    P = Placer(fig, ax, fl, block)
    for rg in D["regs"]: P.label((rg["p"][0] + rg["n"][0] * .9, rg["p"][1] + rg["n"][1] * .9), f"{rg['tag']} · {rg['cfm']:.0f} CFM", SUP, r0=.45)
    for rg in D["regs"]:                                          # size on the run: the longest straight piece
        pth = rg.get("path", [])
        if len(pth) < 2: continue
        sg = max(zip(pth[:-1], pth[1:]), key=lambda s_: math.dist(*s_))
        if math.dist(*sg) < 1.2: sg = (pth[-2], pth[-1])
        P.label(((sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2), f"{rg['d']}\" Ø", SUP, r0=.35, fs=3.3)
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
        if f[0] == "furnace": P.label(((f[1] + f[3]) / 2, (f[2] + f[4]) / 2), f"F-{k} + coil", SUP, r0=.3)
    for x_ in D["ls"]: P.label(x_.get("drawn", x_["path"])[-1], f"LS-{k}: TBD", LS, r0=.5)
    for h in D["heater"]: P.label(h["p"], "EWH 1,000 W", EXH, r0=.5)
    for dm in D.get("dampers", []): P.label(dm["p"], f"{dm['tag']} zone {dm['zone']}", SUP, r0=.5)
    if fl != 6:
        t0 = mr.TRUNK[mr.SPACE[fl]][0]; seg = max(zip(t0[:-1], t0[1:]), key=lambda sg: math.dist(*sg))
        P.label(((seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2), f"Trunk {mr.TRUNK_SIZE} · {s['cfm']} CFM", SUP, r0=.9)
    else:
        P.label((7.0, 17.0), "Main-floor trunk below (M-103)", SUP, r0=.9)
    for r in L["rooms"]:
        if r["kind"] == "closet" or q.skip(r): continue
        if not P.room_label(r, f"{r['name'].split(' (')[0]}  {r['no']}"): print(f"   {number}: no room for the label of {r['no']}")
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
        return [("Furnace F-A with its cooling coil on top, in laundry / mechanical 105. The 14 x 8 trunk rises into the ceiling and runs along the hall.", fur, None),
                ("Furnace and water heater: 2 in. PVC exhaust and intake each, in the ceiling to the pipe wall between bath 1 and the laundry (2x6, the chase on this level), then up the chase to the roof.", chc, None),
                (TBD, lsend, None),
                ("Ceilings here are low (6'-10\" to 7'-6\"): every duct goes in the joist space while the ceilings are open; no soffits. Check the joist direction first.", None, (7.0, 20.5)),
                ("Wall caps on the east wall (north end is below grade, south has the deck, west the neighbour): verify each is 12 in. above grade, 3 ft from windows, doors and the property line, and not blowing onto the stair.", caps[0]["cap"] if caps else None, None)]
    if fl == 4:
        dry = next((box(*f[1:5]) for f in L["fx"] if f[0] in ("dryer", "wdstack")), None); rng = next((box(*f[1:5]) for f in L["fx"] if f[0] == "range"), None)
        return [("Furnace F-B with its coil, in the mechanical closet. Two trunks: west up the hall, east along the bath 2 wall into the living room.", fur, None),
                ("Stair hall 213 is the upper flat's: no duct can reach it without crossing this flat, so it gets a 1,000 W electric wall heater EWH on panel C.", D["heater"][0]["p"] if D["heater"] else None, None),
                (TBD, lsend, None),
                ("Dryer vent: 4 in. rigid to the west wall, about 19.5 ft with 5 smooth long-radius elbows = 30 ft equivalent of the 35 ft allowed. No extra elbows, no flex.", dry, None),
                ("Range hood recirculating: the only outside wall beside the range has the kitchen window within 3 ft.", rng, None),
                ("Pipes and vents from below rise at the back of this closet, where the chimney was, behind the water heater.", chc, None)]
    if fl == 5:
        r1 = next(rt for rt in D["rets"] if rt["name"] == "R-C1")
        kit = next((rg for rg in D["regs"] if rg["room"] == "302"), None)
        fan = next((x_ for x_ in D["exh"] if x_["fl"] == 5), None)
        return [("Furnace F-C with its coil. The 14 x 8 trunk rises into the attic floor framing; the same trunk feeds the attic floor registers (M-104).", fur, None),
                ("R-C1 high on the living-room wall, straight through into the furnace's return. R-C2 is in the attic stair hall (M-104).", r1["p"], None),
                (TBD, lsend, None),
                ("Bath fan: 4 in. duct to a small cap on the west wall (fine there; nothing big on that side). Dryer the same.", fan["cap"] if fan else None, None),
                ("Supply ducts stay under the attic rooms (inside the insulation). The kitchen branch passes under the eave floor: R-8 insulated duct there.", kit["p"] if kit else None, (8.0, 10.0) if not kit else None),
                ("Two zones, one furnace and one condenser: MD-1 on this floor's trunk (zone 1, T1); MD-2 and MD-3 on the two attic ducts off the plenum (zone 2, T2 upstairs; M-104). All three fail open, in this closet's ceiling.", D["dampers"][0]["p"] if D.get("dampers") else None, None)]
    tg = next((j for j in D["jumps"] if j["kind"] == "wall"), None); r2 = next((rt for rt in D["rets"] if rt["name"] == "R-C2"), None)
    fan = next((x_ for x_ in D["exh"]), None)
    t2 = mr.TSTAT2.get(6)
    return [("Zone 2: the attic has its own thermostat T2. Its two ducts come straight off the furnace's plenum below (motorized dampers MD-2, MD-3 on M-103), run in the attic floor framing, then up an inside wall stack to each register.", Point(t2[0], t2[1] + .35).buffer(.34) if t2 else (12.0, 17.0), None),
            ("R-C2 high on the stair-hall wall at the top of the stair; stack down to the floor framing, duct to F-C.", r2["p"] if r2 else None, None),
            ("Bath fans (circle): 4 in. insulated duct straight up through the roof slope to a roof cap with a damper.", fan["a"] if fan else None, None),
            ("TG: transfer grilles beside each bedroom door, high on the bedroom side, low on the hall side, in a lined stud bay (return path).", tg["a"] if tg else None, None)]


LEG = [("trunk", SUPF, "Supply trunk 14 x 8 in., to scale, in the joist space"), ("br", SUP, "Supply branch, round, to scale; size on the run"),
       ("reg", SUP, "Supply register HIGH ON THE WALL, top 6 in. below the\nceiling; arrow = throw. Tag and CFM: schedule M-003"),
       ("ret", RET, "Return filter grille in the wall, box behind; duct dashed"),
       ("tg", RET, "TG: transfer grilles through the wall (bedroom high,\nhall low); J: jump duct between two wall grilles"),
       ("exh", EXH, "Exhaust: bath fan EF (ceiling), dryer DV, range hood RH"),
       ("vent", PVC, "PVC vent and intake, furnace and water heater"), ("ls", LS, "Refrigerant line set: NOT FINALIZED"), ("md", SUP, "MD: motorized zone damper (upper flat)"),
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
       "One system per flat: direct-vent (sealed combustion) condensing gas furnace, cased cooling coil on top, outdoor condenser. Two-stage or modulating "
       "furnaces and variable-speed condensers: the loads are small, so the equipment must turn down to run long, quiet cycles and dry the air.",
       "Ducts: galvanised steel trunk 14 x 8 in. (one joist bay at 16 in. o.c.), rigid round branches (flex only for the last 5 ft, stretched tight), "
       "every joint sealed with mastic, balancing damper at every take-off. Every run is drawn to scale with its size. All ducts inside the heated space of the flat "
       "they serve; none cross another flat, the chase, a stair opening or a panel's dedicated space. The attic is fed from the upper flat's main-floor trunk.",
       "Supply registers: HIGH ON INSIDE WALLS, top 6 in. below the ceiling, blades set to throw across the room toward the outside wall (detail 1, M-501). "
       "Fed by a boot down through the top plate; attic: a wall stack up from the floor framing (detail 2). None in ceilings, floors, outside walls, "
       "walls between flats or chase walls. Tags, sizes and CFM: schedule M-003.",
       "Returns: filter grilles in walls (14 in. wide, one stud bay) with a sealed box behind in a closet, the mechanical room or a thick wall (detail 3). "
       "Upper flat: R-C1 in the living-room wall straight into the furnace; R-C2 high in the attic stair hall. Bedrooms: transfer grilles beside or over the "
       "door (detail 4); lower flat: jump ducts between two wall grilles. Attic baths: no supply, air from the bedroom under a 3/4 in. door undercut.",
       "Ventilation (IRC M1505.4 / ASHRAE 62.2): the bath fans (in the ceiling) run continuously at low speed to meet the whole-house rate on M-003, "
       "boosting to 80 CFM on the humidity sensor or timer. Each fan ducted in 4 in. smooth duct to its own cap with a back-draft damper.",
       "Outside caps (IRC M1504.3, M1502.3): 3 ft or more from property lines and from windows and doors; 10 ft from the furnace and water heater intakes "
       "unless 3 ft above them; 12 in. above grade; not blowing onto the east stair or a walkway. West wall: small caps are fine; nothing large goes on that "
       "side. The lower flat's north end is below grade. Caps are drawn where these rules allow: verify on site before cutting (detail 5).",
       "Dryers (all three vented, normal dryers): 4 in. rigid smooth metal duct, no screws through it, no flex except the 8 ft transition, to a wall cap with a "
       "damper; 35 ft equivalent maximum. Elbows: smooth long-radius 90s, 6 in. centerline radius or more, 1'-9\" each (IRC Table M1502.4.5.1; a standard mitered "
       "elbow counts 5 ft). Middle flat: 30 ft equivalent to the west wall: no added elbows; if the route changes, add a listed dryer booster fan. Range hoods: "
       "ducted in 6 in. metal in the upper flat; recirculating in the lower (inside wall) and middle (window within 3 ft) flats; 300 CFM or less.",
       "Venting: each furnace and water heater has 2 in. or 3 in. PVC exhaust and intake (sizes per the instructions) up the old chimney chase to a roof "
       "termination (lower level: the 2x6 pipe wall between bath 1 and the laundry); condensate to an indirect drain with a neutraliser, or a pump (plumbing).",
       "Insulation the loads depend on (build at least this): outside walls R-15, attic slopes R-38 closed-cell foam (fur the rafters if they are under 6 in.), "
       "knee walls R-30, ceilings under the eaves R-49, all air-sealed. Upper flat: TWO ZONES on its one furnace and one condenser: zone 1 main floor "
       "(thermostat T1), zone 2 attic (T2); the maker's communicating zoning with a modulating furnace, so no bypass damper. Dampers MD-1 to MD-3 fail open "
       "(a dead actuator leaves both floors heated and cooled) and sit at the plenum in the mechanical closet ceiling, reachable for service.",
       "Refrigerant line sets: insulated copper, sizes on M-003, down the chase. " + TBD,
       "Thermostats: one per flat, programmable, 5 ft up on an inside wall as drawn, 2 ft or more from any grille, away from sun, the kitchen and door swings. "
       "Start-up: set each register to its CFM on M-003 (balancing report), check the refrigerant charge, gas pressure and temperature rise."]


def exhaust_rows():
    """One row per fan, dryer and hood, from the plan layout."""
    rows = []; vent = {k: SYS[k]["vent"] / q.FLATS[k]["baths"] for k in SYS}
    side = lambda fl, p: mr.side(np.array(p) - np.array(nearest_points(q.outline(fl).buffer(-1.0).exterior, Point(p))[0].coords[0]))
    for sp in (3, 4, 5):
        D = mr.layout(sp)
        for i, x_ in enumerate(sorted(D["exh"], key=lambda x_: (x_["fl"], x_["room"]))):
            k = FLAT_LEV[x_["fl"]]; Ld = sum(math.dist(a, c) for a, c in zip(x_["path"][:-1], x_["path"][1:]))
            cap = {"wall": f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap", "eave": "roof cap via the eave space", "roof": "roof cap above"}[x_["to"]]
            rows.append([f"EF-{k}{i + 1}", f"{k}: bath {x_['room']}", "Ceiling fan, 0.3 sone, DC motor", f"80 boost / {vent[k]:.0f} continuous",
                         f"4 in. smooth, about {Ld:.0f} ft" if x_["to"] == "wall" else "4 in. insulated, straight up", cap, "humidity sensor + timer"])
        for x_ in D["dry"]:
            k = FLAT_LEV[x_["fl"]]
            if x_.get("ventless"):
                rows.append([f"DRY-{k}", f"{k}: laundry", "Heat-pump dryer, ventless (condensate to the drain)", "-", "none", "-", "-"])
            else:
                rows.append([f"DV-{k}", f"{k}: laundry", "Dryer exhaust (dryer per owner)", "per dryer", f"4 in. rigid, {x_['len']:.0f} ft run, {x_['eq']:.0f} ft eq.",
                             f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap", "-"])
        for x_ in D["hood"]:
            k = FLAT_LEV[x_["fl"]]
            rows.append([f"RH-{k}", f"{k}: kitchen", "Microwave-hood, 300 CFM max (E: circuit MW)", "300 max", "6 in. metal, short" if x_["ducted"] else "recirculating, charcoal filter",
                         (f"{ {'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west'}.get(side(x_['fl'], x_['cap']), '?') } wall cap") if x_["ducted"] else "-", "on the unit"])
    return rows


def notes_sheet(pdf):
    notes = [("Read with", ["M-002 heating and cooling loads, M-003 air", "distribution and outdoor units, M-101 to", "M-104 plans. Electrical: E sheets;", "gas and condensate: P sheets."]),
             ("Pending", ["Condenser place under the rear deck and", "the line sets (M-003). The equipment", "sizes here are final unless the windows or", "insulation assumptions change (M-002)."])]
    fig, bg, _ = b.bsheet("M-001", "Mechanical notes and schedules", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "MECHANICAL GENERAL NOTES, EQUIPMENT AND FAN SCHEDULES", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.95
    for i, t in enumerate(GEN):
        bg.text(.55, y, f"{i + 1}.", fontsize=5.8, color=INK, va="center", fontweight="bold")
        for j, ln in enumerate(b.wrap(t, 190)): bg.text(.8, y - j * .13, ln, fontsize=5.6, color=INK, va="center")
        y -= .13 * len(b.wrap(t, 190)) + .06
    y -= .1
    bg.text(.5, y, "EQUIPMENT SCHEDULE", fontsize=7, fontweight="bold", color=INK, va="center"); y -= .2
    rows = [["Tag", "Serves", "Equipment", "Capacity", "Airflow", "Electrical (verify nameplate)", "Location"]]
    for k, s in SYS.items():
        mca, mocp = mq.AC_ELEC[s["tons"]]; liq, suc = mq.LINESET[s["tons"]]; loc = {"A": "laundry / mech. 105", "B": "mech. closet 208", "C": "mech. closet 307"}[k]
        rows += [[f"F-{k}", q.FLATS[k]["name"].split(" (")[0], "Gas furnace, condensing 96 % AFUE, direct vent, " + ("modulating" if k in mq.ZONES else "2-stage or modulating") + ", upflow",
                  f"{s['furn'] / 1000:.0f}k Btu/h in, {s['furn'] * .96 / 1000:.1f}k out", f"{s['cfm']} CFM cool", "120 V, 15 A circuit, about 7 A", loc],
                 [f"CC-{k}", "", "Cased cooling coil on top of F-" + k + ", R-454B or R-32 per the condenser", f"{s['tons']:g} ton", "", "", "on F-" + k],
                 [f"AC-{k}", "", "Air conditioner, side-discharge (front fan) inverter, 15.2 SEER2 or better", f"{s['tons']:g} ton", "", f"240 V, MCA {mca:g} A, MOCP {mocp} A", "rear deck bay, M-201"]]
    rows += [["EWH-1", "Upper flat stair hall 213", "Electric wall heater with built-in thermostat", "1,000 W", "", "240 V, 4.2 A, panel C", "stair hall 213 wall"],
             ["ZP-C", "Upper flat", "Zone panel, 2 zones, communicating with F-C and AC-C (same maker); F-C modulating", "2 zones", "300 CFM min.", "24 V from F-C", "on F-C"],
             ["MD-1..3", "Upper flat", "Motorized dampers, NORMALLY OPEN (fail open): MD-1 14 x 8 trunk (zone 1); MD-2, MD-3 8 in. round (zone 2)", "", "", "24 V from ZP-C", "mech. 307 ceiling"],
             ["T-C1, C2", "Upper flat", "Thermostats: T1 main-floor hall, T2 attic stair hall", "", "", "thermostat cable", "M-103, M-104"]]
    y = table(bg, .5, y, [.6, 1.25, 3.9, 1.2, .85, 1.6, 1.1], rows, fs=4.8, rh=.138) - .18
    bg.text(.5, y, "FAN, DRYER AND HOOD SCHEDULE (from the plans)", fontsize=7, fontweight="bold", color=INK, va="center"); y -= .2
    rows = [["Tag", "Flat: room", "Type", "Airflow CFM", "Duct", "Outside", "Control"]] + exhaust_rows()
    table(bg, .5, y, [.6, 1.25, 2.85, 1.25, 2.1, 1.65, 1.3], rows, fs=4.8, rh=.138)
    bad = b.clarity(fig, None, None, bg); print("M-001 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "M-001", pdf)


# ---------------------------------------------------------------------------------------------- M-002: loads
def loads_sheet(pdf):
    notes = [("Method", ["ACCA Manual J method, simplified and", "written out room by room:", "Heat loss = U x A x (70 - 9 F) per surface", "  + infiltration + ventilation.",
                         "Heat gain = U x A x CLTD per surface", "  + glass A x SHGC x solar factor", "  + people, lights, appliances", "  + infiltration + ventilation.",
                         "Infiltration and ventilation shared by", "the rooms' outside wall area."]),
             ("Confirm", ["Design temperatures from NOAA data for", "Morgantown: check Manual J Table 1A.", "Window count from the scan; heights", "assumed. Insulation: as assumed below.",
                          "If the windows are replaced or the", "insulation differs, rebuild: the sheets", "follow automatically."])]
    fig, bg, _ = b.bsheet("M-002", "Heating and cooling loads", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "HEATING AND COOLING LOADS · room by room · Manual J method", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.98
    cond = [["Design conditions", "Value"], ["Location, climate zone", f"{mq.DES['place']}, zone {mq.DES['zone']}"], ["Winter: outdoor / indoor", f"{mq.DES['t_out_h']} F / {mq.DES['t_in_h']} F (dT {mq.DTH} F)"],
            ["Summer: outdoor / indoor", f"{mq.DES['t_out_c']} F / {mq.DES['t_in_c']} F at 50 % RH (dT {mq.DTC} F)"], ["Moisture difference", f"{mq.DES['gr']} grains per lb"],
            ["Infiltration (after air sealing)", f"{mq.ACH_H} ACH winter, {mq.ACH_C} ACH summer"], ["People", "1 per bedroom + 1; 230 Btu/h sensible, 200 latent"]]
    table(bg, .5, y, [1.6, 2.4], cond, fs=5.0, rh=.15)
    env = [["Assumed after the gut", "U", "CLTD"], ["2x4 walls, R-15 insulation", f"{mq.U['wall']}", f"{mq.CLTD['wall']}"], ["Lower flat stone walls + 2x4 R-15", f"{mq.U['stone']}", f"{mq.CLTD['stone']}"],
           [f"Windows kept, double pane (SHGC {mq.SHGC})", f"{mq.U['window']}", "dT + sun"], ["Attic sloped ceilings, R-38 foam", f"{mq.U['roof']}", f"{mq.CLTD['roof']}"],
           ["Attic knee walls, R-30", f"{mq.U['knee']}", f"{mq.CLTD['knee']}"], ["Ceilings under eaves, R-49", f"{mq.U['ceil']}", f"{mq.CLTD['ceil']}"], ["Lower flat floor on earth, per ft", f"F {mq.F_SLAB}", "-"]]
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
            if x["H"] < 1 and x["C"] < 60: continue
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
        lines = [f"System {k}: heat loss {s['H']:,.0f} Btu/h; furnace {s['furn'] / 1000:.0f}k in x 96 % = {s['furn'] * .96 / 1000:.1f}k out.",
                 f"  {s['furn'] * .96 / s['H']:.1f} x the load: smallest furnace made; 2-stage or modulating.",
                 f"Cooling {s['Cs']:,.0f} sensible + {s['lat']:,.0f} latent = {s['Ct']:,.0f} Btu/h ({s['Ct'] / 12000:.2f} ton).",
                 (f"  {s['tons']:g} ton variable speed: the design load is {s['Ct'] / (s['tons'] * 12000) * 100:.0f} % of it; sized up for 105 F (below)." if s['tons'] > s['tons_min'] else
                  f"  {s['tons']:g} ton {'(smallest ducted size; variable speed turns down)' if s['tons'] > s['tons_calc'] else ''}".rstrip()),
                 f"Blower {s['cfm']} CFM = {s['cfm'] / s['tons']:.0f} CFM per ton{' (the most the 14 x 8 trunk takes)' if s['cfm'] < 400 * s['tons'] else ''}; rooms get it",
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
    rows = [["System", f"Heat loss at {E['t_out_h']} F", "Furnace out", f"Cool load at {E['t_out_c']} F", f"AC at {E['t_out_c']} F (est.)", "Result"]]
    for k, s in SYS.items():
        X = s["ext"]; cap = mq.CAP_105 * s["tons"] * 12000
        rows.append([k, f"{X['H']:,.0f}", f"{s['furn'] * .96:,.0f}", f"{X['Ct']:,.0f}", f"{cap:,.0f}", "holds 75 F" if cap >= X["Ct"] else f"{cap / X['Ct'] * 100:.0f} %: +2 F at peak"])
    yy = table(bg, x0, yy, [.4, .78, .6, .78, .72, .86], rows, fs=4.8, rh=.14) - .1
    for t in ["Same model with the outdoor temperatures moved: walls and roof +18 F, moisture 40 grains. Manual J sizes to the 1 % values",
              "(9 F / 87 F, exceeded a few days a year); sizing to the record would make units that short-cycle and leave the air damp.",
              f"So: variable-speed condensers, checked to give at least 90 % at {E['t_out_c']} F at full speed ({mq.CAP_105:.0%} of rating assumed)."]:
        bg.text(x0, yy, t, fontsize=4.9, color=INK, va="center"); yy -= .125
    yy -= .15
    bg.text(x0, yy, "UPPER FLAT: WHY TWO ZONES (main floor and attic, one furnace and one condenser)", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .13
    rows = [["Outdoor", "One thermostat downstairs: attic", "Two zones: attic"]]
    for dout, nm in ((-7, "80 F, sunny"), (0, "87 F (design)"), (18, "105 F")):
        rows.append([nm, f"{mq.top_floor('C', None, dout):.1f} F with the main floor at 75 F", "held at its own setting"])
    yy = table(bg, x0, yy, [.9, 2.0, 1.3], rows, fs=4.8, rh=.14) - .1
    for t in ["Attic slopes R-38 foam and knee walls R-30 (up from R-30 / R-20) take about 1 F off the attic. The attic is under the roof",
              "and its loads move differently from the main floor's; with its own thermostat T2 and dampers it gets air when it needs it.",
              "Zone 2 alone must take the equipment's lowest airflow (about 300 CFM): its two registers and ducts are sized for 150 each."]:
        bg.text(x0, yy, t, fontsize=4.9, color=INK, va="center"); yy -= .125
    bad = b.clarity(fig, None, None, bg); print("M-002 text clashes:", len(bad)); [print("   ", m) for m in bad[:8]]
    b.save(fig, "M-002", pdf)


# ---------------------------------------------------------------------------------------------- M-003: air distribution, outdoor units, venting
def dist_sheet(pdf):
    notes = [("Air distribution", ["Room CFM from M-002. Registers sized", "for about 500 fpm; branches at about", "0.08 in. per 100 ft. Jump ducts at", "400 fpm or less. Filter returns at",
                                   "300 fpm or less through the filter."]),
             ("Outdoor units", ["Side-discharge condensers in the bay under", "the rear deck: sheet M-201. Line sets", "wait for the bay's place along the wall:", "NOT FINALIZED."])]
    fig, bg, _ = b.bsheet("M-003", "Air distribution, outdoor units and venting", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "AIR DISTRIBUTION SCHEDULE, OUTDOOR UNITS AND VENTING", fontsize=9.5, fontweight="bold", color=INK, va="center")
    y = 9.98; wid = [.42, 1.25, .36, .45, .78, .48, .92, .4]
    xx = .5
    for k, s in SYS.items():
        D = mr.layout(mr.SPACE[{"A": 3, "B": 4, "C": 5}[k]])
        rows = [["Tag", "Room", "CFM", "Zone", "Register", "Duct", "Fed by", "Throw"]]
        for rg in sorted(D["regs"], key=lambda rg: int(rg["tag"].split(k)[1])):
            r = mr.room_of(rg["fl"], rg["room"]); nm = f"{r['no']} {r['name'].split(' (')[0]}"[:20] + (f" (from {rg['host']})" if rg.get("host") else "")
            rows.append([rg["tag"], nm, f"{rg['cfm']:.0f}", {1: "1", 2: "2 (MD)"}.get(rg.get("zone"), ""), f"{rg['g']} high wall", f"{rg['d']} in. Ø",
                         ("stack " if rg["fl"] == 6 else "boot ") + rg["stack"].replace(" ", ""), f"{rg['throw']:.0f} ft"])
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
    bg.text(.5, y, "WHOLE-HOUSE VENTILATION (IRC M1505.4.3: 0.03 x floor area + 7.5 x (bedrooms + 1))", fontsize=6.0, fontweight="bold", color=INK, va="center"); y -= .12
    rows = [["Flat", "Floor sf", "Bedrooms", "Required CFM", "Provided by"]] + [[k, f"{q.AREA[k]:,}", f"{q.FLATS[k]['beds']}", f"{0.03 * q.AREA[k]:.0f} + {7.5 * (q.FLATS[k]['beds'] + 1):.1f} = {SYS[k]['vent']:.0f}",
                                                                              f"{q.FLATS[k]['baths']} bath fans on continuous low, {SYS[k]['vent'] / q.FLATS[k]['baths']:.0f} CFM each"] for k in SYS]
    table(bg, .5, y, [.35, .55, .55, 1.3, 2.4], rows, fs=4.8, rh=.14)
    # outdoor units: see M-201
    x0 = 6.0; yy = 9.98
    bg.text(x0, yy, "OUTDOOR UNITS", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= .16
    for t in ["Side-discharge (front fan) inverter condensers in a bay dug out under the rebuilt rear deck: positions, spacing,",
              "clear height 6'-6\", the 5'-0\" keep-clear zone and the airflow check are on M-201. 441 Dallas's two units: same spacing."]:
        bg.text(x0, yy, t, fontsize=5.0, color=INK, va="center"); yy -= .13
    yy -= .08
    bg.text(x0, yy, TBD, fontsize=5.0, color=LS, va="center", fontweight="bold"); yy -= .22
    rows = [["Line set", "Liquid", "Suction (insulated)", "Route", "Length"]] + [[f"LS-{k}", mq.LINESET[SYS[k]['tons']][0], mq.LINESET[SYS[k]['tons']][1], "coil, chase, lower flat ceiling, out to the deck", "TBD"] for k in SYS]
    yy = table(bg, x0, yy, [.6, .45, .9, 2.4, .5], rows, fs=4.8, rh=.14) - .25
    # venting riser in the chase
    bg.text(x0, yy, "OLD CHIMNEY CHASE: WHAT RUNS IN IT (schematic)", fontsize=6.2, fontweight="bold", color=INK, va="center"); yy -= .2
    items = [("Drain and vent stack S, 3 in. (plumbing)", PVC), ("F-A, F-B, F-C: 2 in. PVC exhaust + 2 in. intake each, to the roof", PVC),
             ("Water heaters A, B, C: PVC vents to the roof (size per the units)", PVC),
             ("Feeders B and C (electrical, E-004)", INK), ("Line sets LS-A, B, C: pending", LS)]
    for t, col in items:
        bg.add_patch(Rectangle((x0, yy - .05), .14, .1, fc=col, ec=col)); bg.text(x0 + .22, yy, t, fontsize=5.0, color=INK, va="center"); yy -= .14
    bg.text(x0, yy - .05, "Chase inside about 2'-0\" x 2'-4\": check the fit when the brick is out; firestop at every floor. Lower level: the", fontsize=5.0, color=GREY, va="center")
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


def details_sheet(pdf):
    notes = [("Details", ["How each grille and duct is built, drawn", "as a cut through the wall. Scale 3/8 in.", "= 1 ft. The plans (M-101 to M-104)", "show where; the schedule M-003 sizes."]),
             ("3D views", ["Each flat's duct system seen from above", "at an angle, for walking the owner and", "trades through it. Not to scale for", "measuring: use the plans."])]
    fig, bg, _ = b.bsheet("M-501", "Mechanical details and 3D views", 0, notes, sub="Rear building · all flats")
    bg.text(.5, 10.25, "MECHANICAL DETAILS AND 3D VIEWS OF THE DUCTS", fontsize=9.5, fontweight="bold", color=INK, va="center")
    sc = .375; top = 9.95
    titles = ["1  HIGH WALL SUPPLY, FED FROM THE CEILING (lower, middle, upper main floor)", "2  HIGH WALL SUPPLY, FED FROM THE FLOOR (attic)",
              "3  WALL RETURN GRILLE WITH FILTER", "4  TRANSFER GRILLES BESIDE A BEDROOM DOOR", "5  EXHAUST TO AN OUTSIDE WALL CAP"]
    xs = [.5, 3.1, 5.7, 8.2, 10.7]
    for i, t in enumerate(titles):
        for j_, ln in enumerate(b.wrap(t, 44)): bg.text(xs[i], top - j_ * .13, ln, fontsize=5.4, fontweight="bold", color=INK, va="center")
    # 1: ceiling-fed high wall supply
    T, rect, line, note, arrow = _det(bg, xs[0] + 1.15, 5.85, sc)
    _wall(rect, line, 0, 8.0); _joists(rect, line, -3.0, 3.6, 8.0)
    rect(-3.0, 8.15, .05, 8.62, fc="white", ec=SUP, lw=.7)                    # 6 in. branch in the joist bay
    rect(.05, 7.0, .33, 8.62, fc="white", ec=SUP, lw=.7)                      # boot down through the plates
    rect(0, 7.75, .38, 8.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4)                # double top plate (cut for the boot)
    rect(.38, 7.0, .46, 7.5, fc="white", ec=SUP, lw=.8)                       # register face
    arrow((.6, 7.25), (2.6, 7.6), SUP); line([(-3.0, 0), (3.6, 0)], color=INK, lw=.9)
    note(-2.9, 9.35, "Branch, size per plan, in the joist bay;\nbalancing damper at the trunk", to=(-1.5, 8.62))
    note(.9, 6.2, "Boot 3-1/4 x 10 (or x 14) down\nthrough the top plate; strap\nthe plate if the wall bears", to=(.33, 7.6))
    note(.9, 4.6, "Register 6 in. tall, top 6 in.\nbelow the ceiling; blades\nset to throw across the room", to=(.46, 7.1))
    note(.9, 3.0, "Seal boot to drywall; mastic\nall joints, no tape alone", to=(.2, 7.2))
    note(-2.9, .45, "Inside wall only (never an\noutside or flat-to-flat wall)", fs=4.4)
    # 2: floor-fed (attic) high wall supply with a wall stack
    T, rect, line, note, arrow = _det(bg, xs[1] + 1.15, 5.85, sc)
    _wall(rect, line, 0, 7.67); _joists(rect, line, -3.0, 3.6, -.77)
    line([(-3.0, 7.67), (3.6, 7.67)], color=INK, lw=.9)
    rect(-3.0, -.62, .05, -.15, fc="white", ec=SUP, lw=.7)
    rect(.05, -.62, .33, 6.67, fc="white", ec=SUP, lw=.7)
    rect(0, 0, .38, .17, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    rect(.38, 6.67, .46, 7.17, fc="white", ec=SUP, lw=.8)
    arrow((.6, 6.92), (2.6, 7.3), SUP)
    note(-2.9, -1.55, "Branch in the attic floor framing,\noff the main-floor trunk (M-103)", to=(-1.5, -.62))
    note(.9, 5.6, "Wall stack 3-1/4 x 10 (or x 14)\nup one stud bay, through the\nbottom plate", to=(.33, 4.0))
    note(.9, 3.6, "Register top 6 in. below\nthe ceiling", to=(.46, 6.8))
    note(.9, 1.8, "Not in the slope or knee\nwalls: inside walls only", fs=4.4)
    # 3: wall return
    T, rect, line, note, arrow = _det(bg, xs[2] + 1.35, 5.85, sc)
    _wall(rect, line, 0, 8.0); _joists(rect, line, -3.2, 3.2, 8.0); line([(-3.2, 0), (3.2, 0)], color=INK, lw=.9)
    rect(-1.0, 6.1, 0, 8.6, fc="white", ec=RET, lw=.8)                         # sealed box behind (closet / mech room / thick wall)
    rect(-3.2, 8.12, -1.0, 8.6, fc="white", ec=RET, lw=.7, ls=(0, (3, 1.5)))
    rect(.38, 6.2, .46, 7.87, fc="white", ec=RET, lw=.9)
    arrow((2.4, 7.0), (.6, 7.0), RET)
    note(-3.1, 9.4, "Return duct 14 x 8 in the joist bay\nto the drop beside the furnace", to=(-2.0, 8.6))
    note(.9, 5.6, "Filter grille 14 x 20, hinged,\n1 in. MERV 8 filter; 14 in.\nwide fits one stud bay", to=(.46, 7.3))
    note(-3.1, 4.4, "Sealed sheet-metal box behind,\nin the closet or mechanical room\nnext door (or a thick wall);\nnever the room itself as a duct", to=(-.5, 6.3))
    # 4: transfer grilles
    T, rect, line, note, arrow = _det(bg, xs[3] + 1.15, 5.85, sc)
    _wall(rect, line, 0, 8.0); line([(-2.6, 0), (3.0, 0)], color=INK, lw=.9); line([(-2.6, 8.0), (3.0, 8.0)], color=INK, lw=.9)
    rect(.04, .9, .34, 7.1, fc="#f6f0fb", ec=RET, lw=.5, ls=(0, (2, 1.2)))     # lined stud bay
    rect(.38, 6.6, .46, 7.1, fc="white", ec=RET, lw=.8); rect(-.08, .9, 0, 1.4, fc="white", ec=RET, lw=.8)
    arrow((2.2, 6.85), (.6, 6.85), RET); arrow((-.2, 1.15), (-2.2, 1.15), RET)
    note(.9, 5.6, "Bedroom side: grille 14 x 6\n(14 x 8 over 110 CFM) high", to=(.46, 6.85))
    note(-2.5, 3.6, "Hall side: grille low,\noffset so light and\nsound do not pass", to=(-.04, 1.3))
    note(.9, 3.6, "Stud bay lined with 1 in.\nacoustic duct liner", to=(.25, 4.0))
    note(-2.5, 7.4, "Hall", fs=5.0); note(1.2, 7.6, "Bedroom", fs=5.0)
    note(-2.5, -.6, "No room beside the door: over the door\n(ceiling 7'-8\" and up), or a jump duct\nbetween two wall grilles (lower flat)", fs=4.4)
    # 5: exhaust to a wall cap
    T, rect, line, note, arrow = _det(bg, xs[4] + .55, 5.85, sc)
    _wall(rect, line, 0, 8.0, u0=2.2, t=.5); _joists(rect, line, -1.6, 2.2, 8.0); line([(-1.6, 0), (2.2, 0)], color=INK, lw=.9)
    rect(-1.3, 8.2, 2.7, 8.53, fc="white", ec=EXH, lw=.7)
    rect(2.7, 8.05, 3.0, 8.7, fc=EXH, ec=EXH, lw=.5)
    rect(-1.35, 7.85, -.75, 8.0, fc="white", ec=EXH, lw=.8)
    note(-1.4, 9.4, "4 in. smooth duct, sloped\n1/4 in. per ft to the outside", to=(.5, 8.53))
    note(-1.4, 6.6, "Bath fan in the ceiling\n(dryer: 4 in. rigid, 35 ft eq.)", to=(-1.0, 7.9))
    note(-1.4, 5.3, "Wall cap with a back-draft\ndamper, outside face", to=(2.85, 8.05))
    note(-1.4, 3.2, "Cap: 3 ft from windows, doors\nand the property line; 10 ft from\nfurnace intakes unless 3 ft above;\n12 in. above grade; not onto\nthe east stair", fs=4.4)
    note(2.75, 3.0, "Outside", fs=5.0)
    # 3D views
    bg.text(.5, 4.75, "3D VIEWS OF THE DUCTS (not to scale for measuring)", fontsize=6.6, fontweight="bold", color=INK, va="center")
    for i, (k, fls, cx) in enumerate((("A", (3,), 2.5), ("B", (4,), 6.75), ("C", (5, 6), 10.95))):
        iso(bg, k, fls, cx, .75 if k != "C" else .7)
    bad = b.clarity(fig, None, None, bg); print("M-501 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:10]]
    b.save(fig, "M-501", pdf)


def iso(bg, k, fls, cx, y0):
    """Axonometric of one flat's ducts: outline on the floor, trunk and branches at the ceiling, drops to each wall register."""
    sc = .07 if k != "C" else .058; c30, s30 = math.cos(math.radians(30)), .5
    ZC = {3: 7.2, 4: 8.0, 5: 8.1, 6: 9.0 + 7.67}; FLZ = {3: 0, 4: 0, 5: 0, 6: 9.0}
    P0 = q.outline(fls[0]).centroid
    def T(x, y, z):
        u, v = x - P0.x, y - P0.y
        return (cx + (u - v) * c30 * sc, y0 + 1.25 + (u + v) * s30 * sc + z * sc)
    for fl in fls:
        o = q.outline(fl).simplify(.3); co = list(o.exterior.coords); pts = [T(x, y, FLZ[fl]) for x, y in co]
        bg.add_patch(MPoly(pts, closed=True, fc="#f3f4f6" if fl != 6 else "#f7f3fb", ec="#9aa1a9", lw=.4, zorder=1))
        zt = ZC[fl] if fl != 6 else FLZ[6] + 7.67                      # the walls as a light box
        bg.plot([T(x, y, zt)[0] for x, y in co], [T(x, y, zt)[1] for x, y in co], color="#c3c8ce", lw=.4, zorder=1.5)
        for x, y in co[:-1]:
            bg.plot([T(x, y, FLZ[fl])[0], T(x, y, zt)[0]], [T(x, y, FLZ[fl])[1], T(x, y, zt)[1]], color="#d5d9de", lw=.35, zorder=1.4)
        for r in b.LV[fl]["rooms"]:
            if r["kind"] in ("bed", "living", "kitchen"):
                c_ = mr.room_shape(r).centroid; x_, y_ = T(c_.x, c_.y, FLZ[fl]); bg.text(x_, y_, r["name"].split(" (")[0].split()[0], fontsize=3.4, color=GREY, ha="center", va="center", zorder=2)
    sp = mr.SPACE[fls[0]]; D = mr.layout(sp); g = mr.grid(sp); zc = ZC[fls[0]] - .4
    for t in mr.TRUNK[sp]:
        bg.plot([T(x, y, zc)[0] for x, y in t], [T(x, y, zc)[1] for x, y in t], color=SUP, lw=3.2, solid_capstyle="butt", zorder=4, alpha=.45)
    for rg in D["regs"]:
        pth = rg.get("path", [])
        if len(pth) < 2: continue
        bg.plot([T(x, y, zc)[0] for x, y in pth], [T(x, y, zc)[1] for x, y in pth], color=SUP, lw=.9, zorder=5)
        e_ = pth[-1]; zr = (FLZ[rg["fl"]] + (7.17 if rg["fl"] == 6 else ZC[rg["fl"]] - .75))
        bg.plot([T(*e_, zc)[0], T(*e_, zr)[0]], [T(*e_, zc)[1], T(*e_, zr)[1]], color=SUP, lw=.9, zorder=5)
        x_, y_ = T(*e_, zr); bg.add_patch(Rectangle((x_ - .035, y_ - .025), .07, .05, fc="white", ec=SUP, lw=.6, zorder=6))
    for rt in D["rets"]:
        zr = FLZ[rt["fl"]] + (7.0 if rt["fl"] == 6 else ZC[rt["fl"]] - 1.0)
        pth = rt["path"]
        bg.plot([T(x, y, zc)[0] for x, y in pth], [T(x, y, zc)[1] for x, y in pth], color=RET, lw=1.0, ls=(0, (3, 1.5)), zorder=5)
        x_, y_ = T(*rt["p"], zr); bg.add_patch(Rectangle((x_ - .05, y_ - .035), .1, .07, fc="white", ec=RET, lw=.7, zorder=6))
        d_ = pth[-1]; bg.plot([T(*d_, zc)[0], T(*d_, 1.0)[0]], [T(*d_, zc)[1], T(*d_, 1.0)[1]], color=RET, lw=1.0, ls=(0, (3, 1.5)), zorder=5)
    f = next(f for f in b.LV[fls[0]]["fx"] if f[0] == "furnace")
    for zz in (0, 3.5):
        pts = [T(f[1], f[2], zz), T(f[3], f[2], zz), T(f[3], f[4], zz), T(f[1], f[4], zz)]
        bg.add_patch(MPoly(pts, closed=True, fc="#eadcf3", ec=SUP, lw=.5, zorder=3 + zz / 10))
    x_, y_ = T((f[1] + f[3]) / 2, (f[2] + f[4]) / 2, 0); bg.text(x_, y_ - .12, f"F-{k}", fontsize=4.2, color=SUP, ha="center", va="center", fontweight="bold", zorder=7)
    s = SYS[k]
    bg.text(cx, y0 - .02, f"{q.FLATS[k]['name'].split(' (')[0]} (system {k}): {s['tons']:g} ton, {s['cfm']} CFM" + (" · attic above" if k == "C" else ""), fontsize=5.4, color=INK, ha="center", va="center", fontweight="bold")
    bg.text(cx, y0 - .17, "thick purple: trunk · thin purple: branch down to a wall register (box) · blue dashed: return", fontsize=4.4, color=GREY, ha="center", va="center")


# ---------------------------------------------------------------------------------------------- M-201: the condenser bay under the rear deck
BAY = dict(W=3.5, H=40 / 12, D=1.5, pad=.25, rear=1.0, gap=2.0, end=1.5, disc=3.0, front=5.0, clear=6.5)   # ft: unit envelope, clearances
UNIT_FAN = {1.5: 1800, 2.0: 2100, 2.5: 2400}                       # side-discharge inverter units: fan CFM, typical (check the unit bought)
UNIT_HEAT = {1.5: 23000, 2.0: 30000, 2.5: 37000}                    # heat thrown out at full load, Btu/h (cooling + compressor)


def bay_units():
    return [(f"AC-{k}", k, SYS[k]["tons"]) for k in SYS]


def cond_sheet(pdf):
    B = BAY; U = bay_units(); n = len(U)
    L = B["end"] + n * B["W"] + (n - 1) * B["gap"] + B["disc"]; Dp = B["rear"] + B["D"] + B["front"]
    notes = [("This sheet", ["Where the three condensers go under the", "rebuilt rear deck, how far apart, and how", "they breathe. Sizes are the minimum: a", "bigger bay is fine, a smaller one is not."]),
             ("Units", ["Side-discharge (front fan) inverter", "condensers only: they blow out the", "front, so the deck over them is fine.", "Top-discharge units need 5 ft clear", "above and do not fit here."]),
             ("Confirm", ["Where the bay sits along the wall, clear", "of the lower flat's entrance and its", "landing; the deck's new framing height."])]
    fig, bg, _ = b.bsheet("M-201", "Condenser bay under the rear deck", 0, notes, sub="Rear building · outside, south wall")
    bg.text(.5, 10.25, "CONDENSER BAY UNDER THE REAR DECK: POSITIONS, SPACING AND AIRFLOW", fontsize=9.5, fontweight="bold", color=INK, va="center")
    sc = .33
    # ---------------- plan
    x0, y0 = 1.6, 5.85; T = lambda u, v: (x0 + u * sc, y0 + v * sc)
    bg.text(.5, 9.95, "1  PLAN", fontsize=6.4, fontweight="bold", color=INK, va="center")
    def R(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = T(u0, v0), T(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    R(-1.0, -1.0, L + 1.0, 0, fc="#c9ced4", ec="#4a4f57", lw=.5)                                   # house wall (lower flat, south)
    x_, y_ = T(L / 2, -.5); bg.text(x_, y_, "HOUSE WALL (lower flat, south side)", fontsize=4.8, color=INK, ha="center", va="center", fontweight="bold")
    R(-1.0, 0, 0, Dp, fc="#e1e4e8", ec="#4a4f57", lw=.5); R(L, 0, L + 1.0, Dp, fc="#e1e4e8", ec="#4a4f57", lw=.5)   # side walls of the dug-out U
    R(0, B["rear"] + B["D"], L, Dp, fc="#eef7ee", ec="#5b8c5b", lw=.5, ls=(0, (3, 2)))            # keep-clear zone in front of the fans
    x_, y_ = T(L / 2, Dp - .7); bg.text(x_, y_, f"KEEP CLEAR {B['front']:.0f}'-0\": hot air out. No lattice, posts, bikes or storage.", fontsize=4.6, color="#2e6b2e", ha="center", va="center")
    x_, y_ = T(L / 2, Dp + .55); bg.text(x_, y_, "OPEN SIDE: stays fully open to the yard", fontsize=5.0, color=INK, ha="center", va="center", fontweight="bold")
    xs = []
    u = B["end"]
    for tag, k, t in U:
        R(u, B["rear"], u + B["W"], B["rear"] + B["D"], fc="white", ec=SUP, lw=.9)
        fx, fy = T(u + B["W"] * .55, B["rear"] + B["D"]); bg.add_patch(Circle((fx, fy), .45 * sc * 1.0, fc="white", ec=SUP, lw=.6))
        cx, cy = T(u + B["W"] / 2, B["rear"] + B["D"] / 2); bg.text(cx, cy, f"{tag}  {t:g} ton", fontsize=4.8, color=SUP, ha="center", va="center", fontweight="bold")
        for k_ in (.3, .55, .8):                                                                   # hot air out the front
            a_ = T(u + B["W"] * k_, B["rear"] + B["D"] + .15); b_ = T(u + B["W"] * k_, B["rear"] + B["D"] + 2.6)
            bg.annotate("", xy=b_, xytext=a_, arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color="#c2570c", lw=.7))
        a_ = T(u - .7, B["rear"] + B["D"] + 1.6); b_ = T(u - .7, B["rear"] - .4)                  # fresh air in round the end, to the coil at the back
        bg.annotate("", xy=b_, xytext=a_, arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=RET, lw=.7))
        R(u + B["W"] - .5, 0, u + B["W"] - .2, B["rear"] * .9, fc="#fbe3e1", ec=LS, lw=.5)          # line set cover up the wall
        xs.append(u); u += B["W"] + B["gap"]
    du = L - B["disc"]
    R(du, 0, L, 3.0, fc="none", ec=INK, lw=.5, ls=(0, (2, 1.5)))                                # working space at the disconnects
    for i in range(n):
        R(du + .5 + i * .75, 0, du + .5 + i * .75 + .45, .25, fc="#3a3f47", ec=INK, lw=.4)
    R(du + 2.55, 0, du + 2.85, .2, fc="white", ec=INK, lw=.5)
    x_, y_ = T(du + B["disc"] / 2, 1.75); bg.text(x_, y_, "Disconnects D-A, D-B, D-C\nGFCI receptacle, light\nworking space 3'-0\" x 3'-0\"", fontsize=4.2, color=INK, ha="center", va="center", linespacing=1.15)
    # dimension strings
    def dimh(u0, u1, v, txt):
        (a_, yy), (c_, _) = T(u0, v), T(u1, v); bg.plot([a_, c_], [yy, yy], color=INK, lw=.4)
        for xx in (a_, c_): bg.plot([xx, xx], [yy - .04, yy + .04], color=INK, lw=.4)
        bg.text((a_ + c_) / 2, yy + .07, txt, fontsize=4.4, color=INK, ha="center", va="center")
    def dimv(v0, v1, u, txt):
        (xx, a_), (_, c_) = T(u, v0), T(u, v1); bg.plot([xx, xx], [a_, c_], color=INK, lw=.4)
        for yy in (a_, c_): bg.plot([xx - .04, xx + .04], [yy, yy], color=INK, lw=.4)
        bg.text(xx - .06, (a_ + c_) / 2, txt, fontsize=4.4, color=INK, ha="right", va="center")
    ft = lambda v: f"{int(v)}'-{round((v - int(v)) * 12)}\""
    vv = Dp + 1.25; parts = [(0, B["end"])] + sum([[(x, x + B["W"])] + ([(x + B["W"], x + B["W"] + B["gap"])] if i < n - 1 else []) for i, x in enumerate(xs)], []) + [(du, L)]
    for a_, c_ in parts: dimh(a_, c_, vv, ft(c_ - a_))
    dimh(0, L, vv + .85, ft(L) + " minimum inside length")
    dimv(0, B["rear"], -1.4, ft(B["rear"])); dimv(B["rear"], B["rear"] + B["D"], -1.4, ft(B["D"])); dimv(B["rear"] + B["D"], Dp, -1.4, ft(B["front"]))
    (xx_, a_), (_, c_) = T(L + 1.6, 0), T(L + 1.6, Dp); bg.plot([xx_, xx_], [a_, c_], color=INK, lw=.4)
    for yy_ in (a_, c_): bg.plot([xx_ - .04, xx_ + .04], [yy_, yy_], color=INK, lw=.4)
    bg.text(xx_ + .06, (a_ + c_) / 2, ft(Dp) + "\nminimum\ndepth", fontsize=4.4, color=INK, ha="left", va="center")
    # ---------------- front elevation
    x0, y0 = 1.6, 1.0; T2 = lambda u, z: (x0 + u * sc, y0 + z * sc)
    bg.text(.5, 4.2, "2  ELEVATION, LOOKING AT THE HOUSE WALL FROM THE OPEN SIDE", fontsize=6.4, fontweight="bold", color=INK, va="center")
    def R2(u0, z0, u1, z1, **kw):
        (a_, b_), (c_, d_) = T2(u0, z0), T2(u1, z1); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, **kw))
    R2(-1, 0, L + 1, 7.5, fc="#f1f2f4", ec="#9aa1a9", lw=.4)                                        # house wall behind
    R2(-1, -.35, L + 1, 0, fc="#d8d2c4", ec="#8a7f68", lw=.4)                                        # gravel
    R2(-1, B["clear"], L + 1, B["clear"] + .8, fc="#f1e7d6", ec="#8a6a3a", lw=.5)                    # deck framing
    R2(-1, B["clear"] + .8, L + 1, B["clear"] + 1.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    x_, y_ = T2(L / 2, B["clear"] + .4); bg.text(x_, y_, "NEW DECK FRAMING: underside at least 6'-6\" above the gravel over the whole bay", fontsize=4.6, color=INK, ha="center", va="center")
    for tag, k, t in U:
        pass
    for x_u, (tag, k, t) in zip(xs, U):
        R2(x_u - .1, 0, x_u + B["W"] + .1, B["pad"], fc="#bfc4ca", ec="#6b7480", lw=.4)
        R2(x_u, B["pad"], x_u + B["W"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.9)
        fx, fz = T2(x_u + B["W"] * .55, B["pad"] + B["H"] * .52); bg.add_patch(Circle((fx, fz), 1.15 * sc, fc="white", ec=SUP, lw=.6))
        for ang in range(0, 180, 30):
            r_ = 1.15 * sc; bg.plot([fx - r_ * math.cos(math.radians(ang)), fx + r_ * math.cos(math.radians(ang))], [fz - r_ * math.sin(math.radians(ang)), fz + r_ * math.sin(math.radians(ang))], color=SUP, lw=.25)
        cx, cz = T2(x_u + B["W"] * .5, B["pad"] + B["H"] + .3); bg.text(cx, cz, tag, fontsize=4.8, color=SUP, ha="center", va="center", fontweight="bold")
        R2(x_u + B["W"] - .45, B["pad"] + B["H"], x_u + B["W"] - .15, B["clear"] - .2, fc="#fbe3e1", ec=LS, lw=.5)
    for i in range(n): R2(du + .5 + i * .75, 4.0, du + .5 + i * .75 + .45, 5.0, fc="#3a3f47", ec=INK, lw=.4)
    R2(du + 2.55, 2.0, du + 2.85, 2.45, fc="white", ec=INK, lw=.5)
    def dimz(z0, z1, u, txt, ha="right"):
        (xx, a_), (_, c_) = T2(u, z0), T2(u, z1); bg.plot([xx, xx], [a_, c_], color=INK, lw=.4)
        for yy in (a_, c_): bg.plot([xx - .04, xx + .04], [yy, yy], color=INK, lw=.4)
        bg.text(xx + (-.06 if ha == "right" else .06), (a_ + c_) / 2, txt, fontsize=4.4, color=INK, ha=ha, va="center")
    dimz(0, B["clear"], -1.5, "6'-6\" min.\nclear height")
    dimz(B["pad"] + B["H"], B["clear"], xs[0] + 1.0, "2'-10\" over\nthe units", ha="left")
    dimz(0, B["pad"] + B["H"], xs[0] - .5, "3'-7\"")
    x_, y_ = T2(du + B["disc"] / 2, 5.5); bg.text(x_, y_, "D-A  D-B  D-C", fontsize=4.2, color=INK, ha="center", va="center")
    x_, y_ = T2(xs[1] + B["W"] - .1, B["clear"] - .65); bg.text(x_ + .06, y_, "line set cover up the wall\nto its sleeve", fontsize=4.2, color=LS, ha="left", va="center", linespacing=1.1)
    # ---------------- section
    x0, y0 = 9.75, 6.1; T3 = lambda v, z: (x0 + v * .3, y0 + z * .3)
    bg.text(9.3, 9.95, "3  SECTION THROUGH ONE UNIT: HOW IT BREATHES", fontsize=6.4, fontweight="bold", color=INK, va="center")
    def R3(v0, z0, v1, z1, **kw):
        (a_, b_), (c_, d_) = T3(v0, z0), T3(v1, z1); bg.add_patch(Rectangle((a_, b_), c_ - a_, d_ - b_, **kw))
    R3(-1.0, -.35, 0, 9.0, fc="#c9ced4", ec="#4a4f57", lw=.5)
    R3(0, -.35, Dp + 1.5, 0, fc="#d8d2c4", ec="#8a7f68", lw=.4)
    R3(0, B["clear"], Dp + .6, B["clear"] + .8, fc="#f1e7d6", ec="#8a6a3a", lw=.5); R3(0, B["clear"] + .8, Dp + .6, B["clear"] + 1.0, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    R3(B["rear"] - .05, 0, B["rear"] + B["D"] + .05, B["pad"], fc="#bfc4ca", ec="#6b7480", lw=.4)
    R3(B["rear"], B["pad"], B["rear"] + B["D"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.9)
    R3(B["rear"], B["pad"] + .3, B["rear"] + .15, B["pad"] + B["H"] - .3, fc="#d7e6f5", ec=RET, lw=.4)     # coil at the back
    def arr(p, q_, col, lw=.8):
        bg.annotate("", xy=T3(*q_), xytext=T3(*p), arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", color=col, lw=lw))
    arr((Dp + 1.2, 5.3), (B["rear"] + B["D"] + .3, 5.3), RET); arr((B["rear"] + B["D"] + .1, 5.3), (B["rear"] * .5, 5.0), RET); arr((B["rear"] * .5, 4.6), (B["rear"] * .5, 2.4), RET)
    arr((B["rear"] + B["D"] + .1, 2.0), (Dp + 1.3, 2.0), "#c2570c", 1.1)
    def lab(v, z, t, col=INK, ha="left"):
        x_, y_ = T3(v, z); bg.text(x_, y_, t, fontsize=4.5, color=col, ha=ha, va="center", linespacing=1.15)
    lab(Dp - .9, 5.75, "fresh air in, over the units", RET); lab(Dp - .9, 1.55, f"hot air out the front (+12 F)", "#c2570c")
    lab(.15, 7.05, "deck: solid boards fine over side-discharge units")
    lab(B["rear"] + B["D"] + .2, B["pad"] + B["H"] + .25, "2'-10\" min.")
    lab(-.95, -.9, "gravel 4 in. on fabric, sloped 1/4 in. per ft away\nfrom the house to a drain at the open side", GREY)
    lab(.05, B["pad"] + B["H"] / 2, "coil", RET)
    lab(Dp + .7, 8.2, "OPEN SIDE", INK)
    (xa, za), (_, zb) = T3(Dp + .9, 0), T3(Dp + .9, B["clear"]); bg.plot([xa, xa], [za, zb], color=INK, lw=.4); bg.text(xa + .05, (za + zb) / 2, "6'-6\"\nmin.", fontsize=4.4, color=INK, va="center")
    # ---------------- airflow check and rules
    xx = 9.0; yy = 5.0
    bg.text(xx, yy, "4  AIRFLOW CHECK: MORE THAN ENOUGH BREATHING AIR", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .16
    rows = [["Unit", "Flat", "Ton", "Fan CFM (typ.)", "Heat out Btu/h", "Air out at"]]
    tc = th = 0
    for tag, k, t in U:
        cfm = UNIT_FAN[t]; ht = UNIT_HEAT[t]; tc += cfm; th += ht
        rows.append([tag, q.FLATS[k]["name"].split(" (")[0], f"{t:g}", f"{cfm:,}", f"{ht:,}", f"+{ht / (1.08 * cfm):.0f} F"])
    rows.append(["Total", "", f"{sum(t for _a, _b, t in U):g}", f"{tc:,}", f"{th:,}", ""])
    yy = table(bg, xx, yy, [.55, .95, .35, .6, .85, .6], rows, fs=4.8, rh=.14) - .12
    area = L * B["clear"]
    for t in [f"Open side {ft(L)} x 6'-6\" = {area:.0f} sf. Air goes out and comes back in through it,",
              f"half each way: {tc:,} CFM / {area / 2:.0f} sf = {tc / (area / 2):.0f} fpm, a light breeze. Needed at 300 fpm:",
              f"{tc * 2 / 300:.0f} sf; the bay has {area / (tc * 2 / 300):.1f} x that. If a fifth of the hot air came back in, the coils",
              f"would see about +{.2 * th / (1.08 * tc):.1f} F: under 3 % capacity. Units 2'-0\" apart are fed from the ends and top."]:
        bg.text(xx, yy, t, fontsize=4.9, color=INK, va="center"); yy -= .13
    yy -= .12
    bg.text(xx, yy, "5  RULES FOR THE BAY", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .16
    rules = ["Side-discharge (front fan) inverter units, up to 42 x 40 x 18 in. each; 3 in. pads on the gravel; strap for wind if the maker says.",
             "Clear height 6'-6\" from gravel to the deck framing over the whole bay (working space at the disconnects); posts at the corners only.",
             "12 in. from the house wall, 2'-0\" between units, 5'-0\" kept clear in front of every fan; the open side never closed in.",
             "Disconnects within sight of each unit, 3'-0\" x 3'-0\" clear in front; GFCI weatherproof receptacle and a light in the bay (E sheets).",
             "No dryer, bath or hood caps and no furnace vents into the bay; drain the pit so the pads never stand in water.",
             "Line sets in a cover up the wall to one sealed sleeve per unit, then through the lower flat ceiling to the chase: NOT FINALIZED.",
             "441 Dallas's two units: in the same bay as two rows facing a middle aisle with a grate over it: sheet M-202."]
    for i, t in enumerate(rules):
        for j_, ln in enumerate(b.wrap(t, 86)): bg.text(xx + (.15 if j_ else 0), yy - j_ * .12, (f"{i + 1}  " if not j_ else "") + ln, fontsize=4.9, color=INK, va="center")
        yy -= .12 * len(b.wrap(t, 86)) + .03
    bad = b.clarity(fig, None, None, bg); print("M-201 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:10]]
    b.save(fig, "M-201", pdf)


# ---------------------------------------------------------------------------------------------- M-202: the bay between 390 and 441, in 3D
SITE = dict(Lb=20.0, Wb=10.0, clear=6.5, deck=7.5, grate=(2.0, 17.0, 3.75, 6.25))     # bay length, width between the house walls, heights; grate x0,x1,y0,y1
UNITS_441 = [("441-1", 2.0), ("441-2", 2.0)]                                          # not designed yet: 2 ton each assumed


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


def site_sheet(pdf):
    S_ = SITE; Lb, Wb = S_["Lb"], S_["Wb"]; B = BAY
    u390 = bay_units(); u441 = UNITS_441
    notes = [("This sheet", ["The space under the rear deck between", "390 and 441, cut open so you can see", "in: what has to be dug, built and kept", "clear for five condensers to breathe."]),
             ("As understood", ["A U: 390's back wall, 441's back wall", "and a dirt wall at the back, the deck", "over it, one end open to the yard.", "Distances are what the bay needs;", "measure the real ones before digging."]),
             ("Units", ["Side-discharge (front fan) inverter", "condensers only (panel 4)."])]
    fig, bg, _ = b.bsheet("M-202", "Condenser bay between 390 and 441", 0, notes, sub="Rear yard · 390 Forest Ave and 441 Dallas St")
    bg.text(.5, 10.25, "CONDENSER BAY UNDER THE REAR DECK, BETWEEN 390 AND 441: WHAT IT NEEDS", fontsize=9.5, fontweight="bold", color=INK, va="center")
    bg.text(.5, 9.95, "1  CUT-AWAY 3D VIEW FROM THE OPEN END (441 drawn see-through)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    sc = Scene(bg, 0, 0, 1.0, az=38, el=33)
    dk, cl = S_["deck"], S_["clear"]
    # earth behind the dirt wall, the yard beyond the open end
    sc.box(-7, -2, 0, 0, Wb + 2, dk, {"x1": "#c8a97e", "top": "#9fbf87", "y0": "#b9976a", "y1": "#b9976a"}, ec="#7a5c36")
    sc.face([(Lb, -2, 0), (Lb + 6, -2, 0), (Lb + 6, Wb + 2, 0), (Lb, Wb + 2, 0)], "#cfe3bf", ec="#8aa374", cull=False, z=-40)
    sc.face([(0, 0, 0), (Lb, 0, 0), (Lb, Wb, 0), (0, Wb, 0)], "#ddd6c6", ec="#8a7f68", cull=False, z=-30)            # gravel floor
    # 390: solid, its back wall forms one side of the bay
    sc.box(-4, -7, 0, Lb + 6, 0, 12.5, {"y1": "#e7e2d3", "top": "#cfc8b4", "x1": "#d9d3c1"}, ec="#6b6555")
    sc.face([(-4, 0, 0), (Lb + 6, 0, 0), (Lb + 6, 0, dk), (-4, 0, dk)], "#c9c2b0", ec="#6b6555", z=.05)              # stone foundation band
    sc.face([(Lb + .8, 0, 0), (Lb + 3.4, 0, 0), (Lb + 3.4, 0, 6.8), (Lb + .8, 0, 6.8)], "#8d6e4f", ec="#4a3a2a", z=.1)   # lower flat door (verify)
    # units against 390
    xs390 = [B["end"] + i * (B["W"] + B["gap"]) for i in range(len(u390))]
    for x0 in xs390:
        sc.box(x0 - .1, B["rear"] - .1, 0, x0 + B["W"] + .1, B["rear"] + B["D"] + .1, B["pad"], "#bfc4ca", ec="#6b7480", lw=.3)
        sc.box(x0, B["rear"], B["pad"], x0 + B["W"], B["rear"] + B["D"], B["pad"] + B["H"], {"y1": "white", "top": "#eef0f2", "x1": "#e3e6ea", "x0": "#e3e6ea"}, ec=SUP, lw=.7)
    # 441's units against 441's wall, staggered so no fan blows at another
    xs441 = [B["end"] + B["W"] + B["gap"] / 2 - B["W"] / 2 + i * (B["W"] + B["gap"]) for i in range(len(u441))]
    for x0 in xs441:
        sc.box(x0 - .1, Wb - B["rear"] - B["D"] - .1, 0, x0 + B["W"] + .1, Wb - B["rear"] + .1, B["pad"], "#bfc4ca", ec="#6b7480", lw=.3)
        sc.box(x0, Wb - B["rear"] - B["D"], B["pad"], x0 + B["W"], Wb - B["rear"], B["pad"] + B["H"], {"y1": "#e3e6ea", "top": "#eef0f2", "x1": "#e3e6ea", "x0": "#e3e6ea", "y0": "white"}, ec=SUP, lw=.7)
    # disconnects at the open end
    for yy_, sgn in ((0.02, 1), (Wb - .02, -1)):
        for i in range(3 if sgn > 0 else 2):
            x_ = Lb - 2.6 + i * .8; sc.face([(x_, yy_, 4.0), (x_ + .5, yy_, 4.0), (x_ + .5, yy_, 5.0), (x_, yy_, 5.0)], "#3a3f47", ec=INK, cull=False, z=.2)
    # the deck over it: framing at the open end, boards see-through, grate strip over the middle
    sc.box(-.2, -.2, cl, Lb + .3, Wb + .2, cl + .8, {"x1": "#e7d7b8", "top": "#e7d7b8", "y1": "#e7d7b8"}, ec="#8a6a3a", lw=.5, alpha=.22, sides=("x1",))
    g0, g1, gy0, gy1 = S_["grate"]
    sc.face([(-.2, -.2, dk), (Lb + .3, -.2, dk), (Lb + .3, Wb + .2, dk), (-.2, Wb + .2, dk)], "#d9c7a7", ec="#8a6a3a", lw=.6, alpha=.28, cull=False, z=30)
    sc.face([(g0, gy0, dk + .02), (g1, gy0, dk + .02), (g1, gy1, dk + .02), (g0, gy1, dk + .02)], "#6b7480", ec=INK, lw=.6, alpha=.55, cull=False, z=31)
    for xg in np.arange(g0 + .5, g1, .5): sc.line([(xg, gy0, dk + .03), (xg, gy1, dk + .03)], color="white", lw=.35, alpha=.9)
    for pp in ((Lb + .1, 0, 0), (Lb + .1, Wb, 0)):
        sc.box(pp[0] - .25, pp[1] - .25 + (.25 if pp[1] == 0 else -.25), 0, pp[0] + .25, pp[1] + .25 + (.25 if pp[1] == 0 else -.25), cl, "#b08d5a", ec="#6b5235", lw=.4)
    # 441: see-through
    for e_ in ([(-2, Wb, 0), (Lb + 4, Wb, 0), (Lb + 4, Wb, 13), (-2, Wb, 13), (-2, Wb, 0)], [(Lb + 4, Wb, 0), (Lb + 4, Wb + 9, 0), (Lb + 4, Wb + 9, 13), (Lb + 4, Wb, 13)],
               [(-2, Wb, 13), (-2, Wb + 9, 13), (Lb + 4, Wb + 9, 13)]):
        sc.line(e_, color="#6b7480", lw=.6, ls=(0, (4, 2)))
    sc.fit(2.45, 6.05, 6.25, 9.75); sc.draw()
    # air: cool in at the open end along the walls, hot out of the fans into the middle and up through the grate
    for yy_ in (.45, Wb - .45):
        sc.arrow((Lb + 5.5, yy_, 1.2), (Lb - 3.0, yy_, 1.2), RET, 1.1)
    for x0 in xs390:
        sc.arrow((x0 + B["W"] / 2, B["rear"] + B["D"] + .1, 2.0), (x0 + B["W"] / 2, 4.6, 2.6), "#c2570c", 1.1)
    for x0 in xs441:
        sc.arrow((x0 + B["W"] / 2, Wb - B["rear"] - B["D"] - .1, 2.0), (x0 + B["W"] / 2, 5.4, 2.6), "#c2570c", 1.1)
    for xa in (4.5, 9.0, 13.5):
        sc.arrow((xa, 5.0, 3.6), (xa, 5.0, dk + 3.2), "#c2570c", 1.2)
    # labels in the margins, each with a leader to what it names
    sc.margin_notes([
        ((Lb / 2, -3.5, 12.5), "L", "390 FOREST AVE (rear building)\nits lower flat's south wall is\none side of the bay", INK, True),
        ((xs390[0] + B["W"] / 2, B["rear"], B["pad"] + B["H"] * .6), "L", "390's three units AC-A, B, C\non pads, 12 in. off its wall", INK, False),
        ((-.1, Wb * .45, dk * .55), "L", "DIRT WALL at the back:\nretaining wall, drained\nbehind (engineer)", INK, False),
        ((Lb - 1.5, 0, 4.5), "L", "Disconnects at the open end,\nboth walls, 3'-0\" clear in front;\nGFCI outlet and a light", INK, False),
        ((Lb + 3, Wb * .4, .1), "L", "OPEN END to the yard: cool air\ncomes in here. Never closed in,\nno lattice, nothing stored", INK, False),
        ((Lb / 2, Wb + 4.5, 13), "R", "441 DALLAS ST (see-through)\nits back wall is the\nother side of the bay", INK, True),
        (((g0 + g1) / 2, gy1, dk), "R", "GRATE STRIP in the deck over\nthe middle, 2'-6\" x 15'-0\":\nhot air goes out the top", "#8a3d0a", False),
        ((Lb, Wb, cl + .4), "R", "New deck framing 6'-6\" min.\nabove the gravel; posts at\nthe corners only", INK, False),
        ((xs441[1] + B["W"] / 2, Wb - 1.7, B["pad"] + B["H"]), "R", "441's two units on 441's wall,\nstaggered between 390's three", INK, False)],
        2.3, 6.4, 9.75, 6.05)
    bg.annotate("", xy=(6.85, 5.98), xytext=(6.45, 5.98), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color=RET, lw=1)); bg.text(6.92, 5.98, "cool air in", fontsize=5.0, color=INK, va="center")
    bg.annotate("", xy=(7.75, 5.98), xytext=(7.35, 5.98), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.15", color="#c2570c", lw=1)); bg.text(7.82, 5.98, "hot air out (+13 F)", fontsize=5.0, color=INK, va="center")
    # ---------------- plan to scale
    x0p, y0p, scp = 9.1, 6.3, .18
    bg.text(8.6, 9.95, "2  PLAN OF THE BAY (scale about 1/5 in. = 1 ft)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    T = lambda u, v: (x0p + u * scp, y0p + v * scp)
    def Rp(u0, v0, u1, v1, **kw):
        (a_, b_), (c_, d_) = T(u0, v0), T(u1, v1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    Rp(-1.2, -1.0, Lb + 1.5, 0, fc="#e7e2d3", ec="#6b6555", lw=.5); Rp(-1.2, Wb, Lb + 1.5, Wb + 1.0, fc="#f3f4f6", ec="#6b7480", lw=.5, ls=(0, (3, 2)))
    Rp(-1.2, 0, 0, Wb, fc="#c8a97e", ec="#7a5c36", lw=.5)
    Rp(0, 0, Lb, Wb, fc="#f4f1ea", ec="none")
    Rp(g0, gy0, g1, gy1, fc="#d5d9de", ec=INK, lw=.4, hatch="////")
    for x0 in xs390: Rp(x0, B["rear"], x0 + B["W"], B["rear"] + B["D"], fc="white", ec=SUP, lw=.8)
    for x0 in xs441: Rp(x0, Wb - B["rear"] - B["D"], x0 + B["W"], Wb - B["rear"], fc="white", ec=SUP, lw=.8)
    for (tag, k, t), x0 in zip(u390, xs390):
        cx, cy = T(x0 + B["W"] / 2, B["rear"] + B["D"] / 2); bg.text(cx, cy, tag, fontsize=3.9, color=SUP, ha="center", va="center", fontweight="bold")
        bg.annotate("", xy=T(x0 + B["W"] / 2, gy0 - .1), xytext=T(x0 + B["W"] / 2, B["rear"] + B["D"] + .1), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color="#c2570c", lw=.6))
    for (tag, t), x0 in zip(u441, xs441):
        cx, cy = T(x0 + B["W"] / 2, Wb - B["rear"] - B["D"] / 2); bg.text(cx, cy, tag, fontsize=3.9, color=SUP, ha="center", va="center", fontweight="bold")
        bg.annotate("", xy=T(x0 + B["W"] / 2, gy1 + .1), xytext=T(x0 + B["W"] / 2, Wb - B["rear"] - B["D"] - .1), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color="#c2570c", lw=.6))
    for v_ in (.45, Wb - .45):
        bg.annotate("", xy=T(Lb - 4, v_), xytext=T(Lb + 1.4, v_), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color=RET, lw=.6))
    for v_ in (0, Wb):
        for i in range(3 if v_ == 0 else 2):
            Rp(Lb - 2.6 + i * .8, v_ + (0 if v_ == 0 else -.25), Lb - 2.1 + i * .8, v_ + (.25 if v_ == 0 else 0), fc="#3a3f47", ec=INK, lw=.3)
    def dh(u0, u1, v, t):
        (a_, yy), (c_, _) = T(u0, v), T(u1, v); bg.plot([a_, c_], [yy, yy], color=INK, lw=.35)
        for xx in (a_, c_): bg.plot([xx, xx], [yy - .03, yy + .03], color=INK, lw=.35)
        bg.text((a_ + c_) / 2, yy - .07, t, fontsize=4.2, color=INK, ha="center", va="center")
    def dv(v0, v1, u, t):
        (xx, a_), (_, c_) = T(u, v0), T(u, v1); bg.plot([xx, xx], [a_, c_], color=INK, lw=.35)
        for yy in (a_, c_): bg.plot([xx - .03, xx + .03], [yy, yy], color=INK, lw=.35)
        bg.text(xx + .05, (a_ + c_) / 2, t, fontsize=4.2, color=INK, ha="left", va="center")
    dh(0, Lb, -2.0, f"{Lb:.0f}'-0\" long (19'-0\" minimum)")
    dv(0, Wb, Lb + 2.0, "10'-0\"")
    dv(0, B["rear"] + B["D"], -2.6, "") ; dv(gy0, gy1, Lb + .7, "")
    lbl = lambda u, v, t, ha="center", col=INK, fs=4.2: bg.text(*T(u, v), t, fontsize=fs, color=col, ha=ha, va="center")
    lbl(Lb / 2, -.5, "390: lower flat south wall"); lbl(Lb / 2, Wb + .5, "441: north wall")
    lbl(-.6, Wb / 2, "DIRT WALL", fs=3.8); lbl((g0 + g1) / 2, (gy0 + gy1) / 2, "grate 2'-6\" x 15'-0\" over the hot aisle", fs=3.9)
    lbl(Lb + .6, Wb + 1.6, "open end", ha="left")
    # ---------------- cross-section through the bay
    x0s, y0s, scs = 9.6, 1.25, .2
    bg.text(8.6, 4.85, "3  SECTION ACROSS THE BAY (390 left, 441 right)", fontsize=6.4, fontweight="bold", color=INK, va="center")
    T3 = lambda v, z: (x0s + v * scs, y0s + z * scs)
    def Rs(v0, z0, v1, z1, **kw):
        (a_, b_), (c_, d_) = T3(v0, z0), T3(v1, z1); bg.add_patch(Rectangle((min(a_, c_), min(b_, d_)), abs(c_ - a_), abs(d_ - b_), **kw))
    Rs(-2.0, -.4, 0, 14, fc="#e7e2d3", ec="#6b6555", lw=.5); Rs(Wb, -.4, Wb + 2.0, 12, fc="#f3f4f6", ec="#6b7480", lw=.5)
    Rs(0, -.4, Wb, 0, fc="#ddd6c6", ec="#8a7f68", lw=.4)
    Rs(0, cl, Wb, cl + .8, fc="#f1e7d6", ec="#8a6a3a", lw=.5); Rs(0, cl + .8, gy0, dk, fc="#d9c7a7", ec="#8a6a3a", lw=.4); Rs(gy1, cl + .8, Wb, dk, fc="#d9c7a7", ec="#8a6a3a", lw=.4)
    Rs(gy0, cl + .8, gy1, dk, fc="#d5d9de", ec=INK, lw=.4, hatch="||||")
    Rs(B["rear"], B["pad"], B["rear"] + B["D"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.8); Rs(Wb - B["rear"] - B["D"], B["pad"], Wb - B["rear"], B["pad"] + B["H"], fc="white", ec=SUP, lw=.8)
    def ar(p, q_, col, lw=.8): bg.annotate("", xy=T3(*q_), xytext=T3(*p), arrowprops=dict(arrowstyle="-|>,head_length=0.3,head_width=0.14", color=col, lw=lw))
    ar((B["rear"] + B["D"] + .1, 2.0), (4.6, 2.6), "#c2570c"); ar((Wb - B["rear"] - B["D"] - .1, 2.0), (5.4, 2.6), "#c2570c"); ar((5.0, 3.2), (5.0, dk + 2.5), "#c2570c", 1.1)
    ar((.5, 4.2), (.5, 3.0), RET); ar((Wb - .5, 4.2), (Wb - .5, 3.0), RET)
    def dz(z0, z1, v, t, ha="left"):
        (xx, a_), (_, c_) = T3(v, z0), T3(v, z1); bg.plot([xx, xx], [a_, c_], color=INK, lw=.35)
        for yy in (a_, c_): bg.plot([xx - .03, xx + .03], [yy, yy], color=INK, lw=.35)
        bg.text(xx + (.05 if ha == "left" else -.05), (a_ + c_) / 2, t, fontsize=4.2, color=INK, ha=ha, va="center")
    dz(0, cl, Wb + 2.4, "6'-6\" min.\nclear")
    lb3 = lambda v, z, t, ha="center", col=INK: bg.text(*T3(v, z), t, fontsize=4.2, color=col, ha=ha, va="center", linespacing=1.1)
    lb3(-1.0, 10, "390", "center"); lb3(Wb + 1.0, 10, "441"); lb3(5.0, dk + 3.1, "hot air out", col="#8a3d0a")
    lb3(5.0, -1.1, "gravel 4 in., sloped to a drain at the open end"); lb3(2.0, 4.6, "1'-0\"", col=INK); lb3(5.0, 1.3, "hot aisle 5'-0\"", col="#8a3d0a")
    # ---------------- condenser types
    xt, yt = .55, 5.35
    bg.text(xt, yt, "4  TYPES OF CONDENSER: WHICH ONE GOES UNDER A DECK", fontsize=6.4, fontweight="bold", color=INK, va="center")
    def unit_icon(x, y, kind):
        bg.add_patch(Rectangle((x, y), .55, .55 if kind == "top" else .5, fc="white", ec=SUP, lw=.8))
        bg.plot([x - .15, x + .75], [y + 1.05, y + 1.05], color="#8a6a3a", lw=2.0)                     # deck above
        if kind == "top":
            bg.add_patch(Circle((x + .275, y + .55), .17, fc="white", ec=SUP, lw=.5))
            bg.annotate("", xy=(x + .275, y + 1.0), xytext=(x + .275, y + .6), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color="#c2570c", lw=.9))
            bg.annotate("", xy=(x + .08, y + .62), xytext=(x + .22, y + .98), arrowprops=dict(arrowstyle="-|>,head_length=0.2,head_width=0.1", color="#c2570c", lw=.6, ls=(0, (2, 1))))
        else:
            bg.add_patch(Circle((x + .55, y + .25), .17, fc="white", ec=SUP, lw=.5))
            bg.annotate("", xy=(x + 1.15, y + .25), xytext=(x + .6, y + .25), arrowprops=dict(arrowstyle="-|>,head_length=0.25,head_width=0.12", color="#c2570c", lw=.9))
        bg.annotate("", xy=(x - .02, y + .25), xytext=(x - .35, y + .25), arrowprops=dict(arrowstyle="-|>,head_length=0.2,head_width=0.1", color=RET, lw=.7))
    unit_icon(xt + .45, yt - 1.45, "top"); unit_icon(xt + 4.35, yt - 1.4, "side")
    t1 = ["TOP-DISCHARGE (the usual round or square unit, fan on top)", "Hot air blows straight up. Under a deck it hits the boards and", "comes back into the coil: the unit overheats, loses capacity and", "shuts off on hot days. Needs about 5 ft open above it.", "NOT FOR THIS BAY."]
    t2 = ["SIDE-DISCHARGE (low, wide unit, fan on the front)", "Hot air blows out the front, so a roof or deck over it is fine.", "Made for tight spots. Inverter (variable speed) models pair with", "a gas furnace and coil. USE THESE. For the upper flat, furnace,", "condenser and zone board from one maker (communicating)."]
    for j_, t in enumerate(t1): bg.text(xt + 1.4, yt - .3 - j_ * .13, t, fontsize=4.8 if j_ else 5.0, color="#b3261e" if j_ == 4 else INK, va="center", fontweight="bold" if j_ in (0, 4) else "normal")
    for j_, t in enumerate(t2): bg.text(xt + 5.3, yt - .3 - j_ * .13, t, fontsize=4.8 if j_ else 5.0, color="#2e6b2e" if j_ == 3 else INK, va="center", fontweight="bold" if j_ == 0 else "normal")
    bg.text(xt, yt - 1.75, "Typical side-discharge size for 1.5 to 2 ton: about 37-42 in. wide, 34-40 in. tall, 13-18 in. deep, 140-200 lb. The bay is drawn for 42 x 40 x 18 in.", fontsize=4.8, color=GREY, va="center")
    # ---------------- needs and airflow
    yy = 3.35; xx = .55
    bg.text(xx, yy, "5  WHAT THE BAY NEEDS (minimums; bigger is fine)", fontsize=6.4, fontweight="bold", color=INK, va="center"); yy -= .16
    fans = [UNIT_FAN[t] for _a, _b, t in u390] + [UNIT_FAN[t] for _a, t in u441]; heat = [UNIT_HEAT[t] for _a, _b, t in u390] + [UNIT_HEAT[t] for _a, t in u441]
    tc, th = sum(fans), sum(heat); free = (g1 - g0) * (gy1 - gy0) * .7; inlet = Wb * cl
    needs = [f"Size: {Lb:.0f}'-0\" x 10'-0\" (19'-0\" x 9'-0\" minimum) between 390's wall, 441's wall and the dirt wall; 6'-6\" clear under the deck framing.",
             "Units: side-discharge inverter only; 12 in. off each house wall, 2'-0\" apart, 441's staggered so no fan blows straight at another.",
             f"Hot aisle 5'-0\" down the middle; grate strip 2'-6\" x 15'-0\" over it (bar grating about 70 % open, safe to walk on).",
             f"Airflow: {tc:,} CFM, {th:,} Btu/h. Hot air out the grate: {tc:,} / {free:.0f} sf free = {tc / free:.0f} fpm (under 400). Cool air in at the open",
             f"end: {tc:,} / {inlet:.0f} sf = {tc / inlet:.0f} fpm, a light breeze. Fans throw the air about +{th / (1.08 * tc):.0f} F; with the grate it leaves, it does not loop back.",
             "Open end: fully open to the yard, no lattice or door; disconnects and a GFCI receptacle there, 3'-0\" clear; a light in the bay.",
             "Dirt wall: a real retaining wall (block or concrete, drained behind) designed for the cut; deck posts at the corners only.",
             "Floor: 4 in. gravel on fabric, sloped to a drain or daylight at the open end; pads 3 in. above it. No dryer or bath caps into the bay.",
             "If the gap between the houses is under 9'-0\": only 390's three units here (one row, 7'-6\" minimum); 441's go in its own yard."]
    for i, t in enumerate(needs):
        for j_, ln in enumerate(b.wrap(t, 150)): bg.text(xx + (.15 if j_ else 0), yy - j_ * .12, (f"{i + 1}  " if not j_ else "") + ln, fontsize=4.8, color=INK, va="center")
        yy -= .12 * len(b.wrap(t, 150)) + .02
    bad = b.clarity(fig, None, None, bg); print("M-202 text clashes:", len(bad)); [print("   ", m_) for m_ in bad[:12]]
    b.save(fig, "M-202", pdf)


SHEETS = [("M-001", "Mechanical notes and schedules", notes_sheet), ("M-002", "Heating and cooling loads", loads_sheet),
          ("M-003", "Air distribution, outdoor units and venting", dist_sheet), ("M-201", "Condenser bay under the rear deck", cond_sheet), ("M-202", "Condenser bay between 390 and 441", site_sheet), ("M-501", "Mechanical details and 3D views", details_sheet)] + [
          (n, t, (lambda fl_, n_: (lambda pdf: plan_sheet(pdf, n_, fl_)))(fl, n)) for n, t, fl in
          (("M-101", "Lower flat: HVAC plan", 3), ("M-102", "Middle flat: HVAC plan", 4), ("M-103", "Upper flat main floor: HVAC plan", 5), ("M-104", "Attic: HVAC plan", 6))]

if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages
    only = sys.argv[1:]
    out = os.path.join(b.HERE, "drawings", "390-Forest_Mechanical_Rev2.pdf" if not only else "_test_m.pdf")
    with PdfPages(out) as pdf:
        for n, _t, fn in SHEETS:
            if not only or n in only: fn(pdf)
    print("wrote", out)
