"""441 Baird St plumbing and gas: ONE model of every pipe, read by all the plumbing sheets (b441_p.py).

Each pipe is a dict: sy (system), size (in.), lvl (the floor whose sheet shows it), zone (where it physically is), pts (plan points, ft).
Plan axes as on the layout and the mechanical set: +x = true west, +y = true south; the y = 0 wall faces north.

Systems: CW cold water, HW hot water, SAN drain, V vent, G gas, CD condensate / pan drains.
Zones:   slab  under the basement slab            bw  basement walls, furring, room
         bj    inside the first floor's joists    bu  hung under them (the basement ceiling)
         w1    first-floor chases, walls, cabinets
         j2    inside the second floor's joists (the 1-hr floor)
         w2    second-floor chases, walls, soffit at  the attic
"""
import math
import os
import sys

from shapely.geometry import LineString, Point, box

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))
import b441_draft as d  # noqa: E402
import b441_mr as mr  # noqa: E402

PC1, PC2 = d.PC1, d.PC2                                   # the two pipe chases (both floors)
YD, YV, YCW, YHW = 14.93, 15.16, 14.90, 15.10             # lines inside a chase: drain, vent header, cold, hot
JX = [mr.JOISTS["x0"] + i * mr.JOISTS["oc"] for i in range(24)]   # joists, ASSUMED north-south at 16 in. o.c.
S1, S2, S3 = (4.25, 15.03), (26.85, 15.03), (27.9, 14.95)  # stacks: bath 1 (3 in.), bath 2 (3 in.), tub 2 + kitchen sink (2 in.)
WD = (27.9, 15.5)                                          # where S2 and S3 drop together to the slab, in the basement's bath / W-D wall
KV = (30.05, 14.62)                                        # the kitchen sinks' vent, in the tub's valve wall
VS1, VS2 = (5.8, YV), (25.9, YV)                           # the vent risers of the two chases
VTR_E, VTR_W = (5.8, 17.6), (28.3, 26.6)                   # vents through the roof (3 in.), 10 ft or more from the four appliance vent kits
RA, RB, HA = (22.85, 14.95), (23.05, 14.95), (22.95, YHW)  # closet corner: Apt A's cold up, Apt B's cold up, Apt A's hot down
WS = (29.6, 19.55)                                         # water shut-off station, basement W/D closet (service entry ASSUMED here)
GM = ((17.0, 29.95), (18.0, 29.95))                        # gas meters A and B on the south wall (ASSUMED)
GA, GB = (22.09, 17.3), (22.17, 17.7)                      # gas risers in the closets' chase
EXIT = (28.4, 29.62)                                       # where the building drain leaves (ASSUMED)
FIX = {                                                    # fixture connection points, floors 1 and 2 (the same plan)
    "TUB1": (1.58, 15.45), "WC1": (4.25, 16.29), "LAV1": (6.97, 15.6), "LAV2": (24.52, 15.6), "WC2": (26.85, 16.28), "TUB2": (29.36, 15.45),
    "KS": (29.61, 11.4), "DW": (29.61, 9.15), "WB": (25.38, 14.62), "WH": mr.WH["1"]}
FIXB = {"KS": (5.1, 15.5), "LAV": (21.48, 15.5), "WC": (23.98, 15.78), "TUB": (26.48, 15.45), "WB": (29.3, 15.0)}
PIPES, RISERS, VALVES, MARKS = [], [], [], []


def P(sy, size, lvl, zone, pts, **kw):
    PIPES.append(dict(sy=sy, size=size, lvl=lvl, zone=zone, pts=[tuple(p) for p in pts], **kw))


def R(sy, size, lvl, p, up=True, say=""):
    RISERS.append(dict(sy=sy, size=size, lvl=lvl, p=tuple(p), up=up, say=say))


def build():
    PIPES.clear(); RISERS.clear(); VALVES.clear(); MARKS.clear()
    for f in ("1", "2"):
        under, w = ("bj", "w1") if f == "1" else ("j2", "w2")
        # ------------------------------------------------------------ drains, bath 1
        P("SAN", "3", f, under, [FIX["WC1"], (4.25, 15.2)], apt=f, fx="WC")
        P("SAN", "2", f, w, [(6.97, YD), (4.42, YD)], apt=f, fx="LAV", say="lav")
        P("SAN", "1-1/2", f, under, [FIX["TUB1"], (2.98, 15.45), (2.98, YV), (4.08, YV)], apt=f, fx="TUB")
        R("SAN", "3", f, S1, up=False, say="S-1")
        # ------------------------------------------------------------ drains, bath 2, washer, kitchen sink
        P("SAN", "3", f, under, [FIX["WC2"], (26.85, 15.2)], apt=f, fx="WC")
        P("SAN", "2", f, w, [(24.52, YD), (26.68, YD)], apt=f, fx="LAV+W")
        P("SAN", "1-1/2", f, under, [FIX["TUB2"], (28.06, 15.45), (28.06, 15.2), (27.96, 15.06)], apt=f, fx="TUB")
        P("SAN", "2", f, w, [(29.61, 11.75), (30.25, 11.75), (30.25, 14.3), (30.05, 14.5), (30.05, 15.0)], apt=f, fx="KS")
        P("SAN", "2", f, under, [(30.05, 15.0), (28.02, 14.95)], apt=f, fx="KS")
        R("SAN", "3", f, S2, up=False, say="S-2"); R("SAN", "2", f, S3, up=False, say="S-3")
        # ------------------------------------------------------------ vents: one per trap, a header in each chase 3'-6" up, a riser
        P("V", "2", f, w, [(2.98, YV), (6.97, YV)], head=True)
        for p, s in (((2.98, YV), "1-1/2"), ((4.6, YV), "2"), ((6.97, YV), "1-1/2")): R("V", s, f, p, say="vent")
        P("V", "2", f, w, [(24.52, YV), (28.06, YV)] if f == "2" else [(23.95, YV), (28.06, YV)], head=True)
        for p, s in (((24.52, YV), "1-1/2"), ((25.38, YV), "1-1/2"), ((26.6, YV), "2"), ((28.06, 15.2), "1-1/2")): R("V", s, f, p, say="vent")
        R("V", "2", f, VS1, say="VS-1"); R("V", "2", f, VS2, say="VS-2"); R("V", "1-1/2" if f == "1" else "2", f, KV, say="KV")
        # ------------------------------------------------------------ water in the chases and to the kitchen
        for sy, y, off in (("CW", YCW, 0.0), ("HW", YHW, -.18)):
            P(sy, "3/4", f, w, [(23.35, y), (28.0, y)], apt=f)                                   # from the closet into bath 2's chase
            P(sy, "1/2", f, w, [(28.0, y), (28.3, 14.62 + off / 3), (29.36 + off, 14.62 + off / 3)], apt=f, fx="TUB")
            P(sy, "1/2", f, w, [(28.3, 14.62 + off / 3), (28.4 + off, 14.3 - off), (30.4 + off, 14.3 - off), (30.4 + off, 11.4 - off * 1.5), (29.95, 11.4 - off * 1.5)], apt=f, fx="KS")
            P(sy, "3/4", f, w, [(8.2, y), (2.9, y)] if f == "2" else [(5.5 + (0 if sy == "CW" else .25), y), (2.9, y)], apt=f)   # bath 1's chase
            if f == "1": P(sy, "1/2", f, w, [(5.5 + (0 if sy == "CW" else .25), y), (7.2, y)], apt=f)
            P(sy, "1/2", f, w, [(2.9, y), (2.6, 14.62 + off / 3), (1.58 - off, 14.62 + off / 3)], apt=f, fx="TUB")
        # the closet: cold in, the heater, hot out
        P("CW", "3/4", f, w, [(23.35, YCW), (mr.WH_COLD[0], YCW), mr.WH_COLD], apt=f, fx="WH")           # down onto the heater's cold nipple (shutoff on the wall run)
        P("HW", "3/4", f, w, [mr.WH_HOT, (mr.WH_HOT[0], YHW), (23.35, YHW)], apt=f, fx="WH")
        P("CW", "1", f, w, [RA if f == "1" else RB, ((RA if f == "1" else RB)[0], YCW)], apt=f)
        # ------------------------------------------------------------ gas inside the closet
        # Apt A's leaves the chase by its front; Apt B's by its south side into the 3 in. gap at the furnace (Apt A's four vent pipes fill the chase's front there)
        g = GA if f == "1" else GB; gx = mr.F_GAS[0]; gy = mr.GAP_Y + .06; tee = (gx, g[1]) if f == "1" else (gx, gy); gv = mr.WH_GASV
        P("G", "3/4", f, w, [g, tee] if f == "1" else [g, (g[0], gy), tee], apt=f)
        P("G", "1/2", f, w, [tee, mr.F_GAS], apt=f, fx="F")
        P("G", "1/2", f, w, [tee, (gx, gv[1] + .39), (gv[0], gv[1] + .39), (gv[0], gv[1] + .16)], apt=f, fx="WH")
        # ------------------------------------------------------------ condensate (coil and furnace) and the heater's pan drain, to the stack in the chase
        cd = mr.CD_STACK; fc = mr.F_CD
        P("CD", "3/4", f, w, [fc, (fc[0], mr.GAP_Y - .06), (22.3, mr.GAP_Y - .06), (22.3, cd[1]), cd], apt=f, fx="F")
        P("CD", "3/4", f, w, [mr.WH_PAN_OUT, (22.3, cd[1])], apt=f, fx="PAN")
        R("CD", "3/4", f, cd, up=False, say="CD")
    R("CW", "1", "1", RA, say="CW-A"); R("CW", "1", "1", RB, say="CW-B"); R("CW", "1", "2", RB, say="CW-B"); R("HW", "3/4", "1", HA, up=False, say="HW-A")
    R("CW", "3/4", "1", (5.5, YCW), say="CW"); R("HW", "3/4", "1", (5.75, YHW), say="HW")
    R("G", "3/4", "1", GA, say="G-A"); R("G", "3/4", "1", GB, say="G-B"); R("G", "3/4", "2", GB, say="G-B")
    # ---------------------------------------------------------------- second floor: across the hall to bath 1 (soffit, then the leg's wall)
    for sy, y in (("CW", 14.5), ("HW", 14.58)):                              # at the top of the soffit, along its north face, over the two registers' boots
        yc = YCW if sy == "CW" else YHW
        P(sy, "3/4", "2", "w2", [(22.3, yc), (20.4, yc), (20.0, y), (8.6, y), (8.2, yc)], apt="2", soffit=True)
    # ---------------------------------------------------------------- second floor: vents in the attic to the two roof terminals
    P("V", "2", "2", "at", [VS1, VTR_E]); P("V", "2", "2", "at", [VS2, (25.9, 16.6), (28.3, 18.4), VTR_W]); P("V", "2", "2", "at", [KV, (30.05, 16.0), (28.75, 17.3), (28.3, 18.4)])
    MARKS.append(dict(lvl="2", kind="vtr", p=VTR_E, say="VTR-E")); MARKS.append(dict(lvl="2", kind="vtr", p=VTR_W, say="VTR-W"))
    # ---------------------------------------------------------------- the basement's ceiling (first floor's joists): Apt A's and Apt B's water
    P("CW", "1", "B", "bj", [(29.5, 19.3), (29.5, 15.75), (RA[0], 15.75), RA], apt="1", main=True)           # Apt A main
    P("CW", "1", "B", "bj", [(29.8, 19.3), (29.8, 15.95), (RB[0], 15.95), RB], apt="2", main=True)           # Apt B main, on to the second floor
    P("CW", "3/4", "B", "bj", [(RA[0], 15.75), (4.9, 15.75)], apt="1")                                        # Apt A cold, east
    P("HW", "3/4", "B", "bj", [HA, (22.95, 16.15), (5.75, 16.15)], apt="1")                                   # Apt A hot, east
    P("HW", "3/4", "B", "bj", [(22.95, 16.15), (29.25, 16.15)], apt="1")                                       # Apt A hot, west
    for sy, y, xs in (("CW", 15.75, ((5.5, 15.0), (4.9, 15.2), (21.3, 15.2), (23.55, 15.2), (26.3, 15.0), (29.45, 15.05))),
                      ("HW", 16.15, ((5.75, 15.0), (5.3, 15.2), (21.66, 15.2), (26.66, 15.0), (29.25, 15.05)))):
        for x, y1 in xs: P(sy, "3/4" if abs(x - 5.5) < .3 else "1/2", "B", "bj", [(x, y), (x, y1)], apt="1", drop=True)
    P("CW", "1/2", "B", "bj", [(5.9, 15.75), (5.9, 29.45)], apt="1", fx="HB")
    MARKS.append(dict(lvl="B", kind="hb", p=(5.9, 29.62), say="HB-1"))
    MARKS.append(dict(lvl="B", kind="ws", p=WS, say="WS"))
    VALVES.extend([dict(lvl="B", p=(29.5, 18.9), vert=True), dict(lvl="B", p=(29.8, 18.9), vert=True), dict(lvl="1", p=(mr.WH_COLD[0], (YCW + mr.WH_COLD[1]) / 2), vert=True, k=.55), dict(lvl="2", p=(mr.WH_COLD[0], (YCW + mr.WH_COLD[1]) / 2), vert=True, k=.55)])   # on the cold drop, over each heater
    # ---------------------------------------------------------------- the basement: drains under the slab
    P("SAN", "2", "B", "bw", [FIXB["KS"], (5.1, 15.03), (4.42, 15.03)], apt="1", fx="KS")
    P("SAN", "3", "B", "slab", [S1, (4.25, 17.6), (28.4, 17.6)], main=True)
    P("SAN", "2", "B", "slab", [(21.48, 15.03), (21.48, 16.5)], fx="LAV"); P("SAN", "3", "B", "slab", [(21.48, 16.5), (28.4, 16.5)], wet=True)
    P("SAN", "3", "B", "slab", [FIXB["WC"], (23.98, 16.5)], fx="WC"); P("SAN", "2", "B", "slab", [FIXB["TUB"], (26.48, 16.5)], fx="TUB")
    P("SAN", "3", "B", "slab", [WD, (28.4, 16.0), (28.4, 17.6)]); P("SAN", "2", "B", "slab", [(29.3, 15.03), (29.3, 16.3), (28.4, 17.2)], fx="WB")
    P("SAN", "4", "B", "slab", [(28.4, 17.6), EXIT], main=True)
    P("SAN", "3", "B", "bu", [S2, (27.45, 15.03), WD], offset=True); P("SAN", "2", "B", "bu", [S3, WD], offset=True)   # on the basement ceiling: the two stacks meet
    R("SAN", "3", "B", S1, up=True, say="S-1"); R("SAN", "3", "B", WD, up=True, say="S-2+3")
    for p, s in (((4.25, 16.2), "CO"), ((28.4, 16.25), "CO"), ((21.48, 16.9), "CO"), ((28.4, 29.0), "CO-2")): MARKS.append(dict(lvl="B", kind="co", p=p, say=s))
    MARKS.append(dict(lvl="B", kind="exit", p=EXIT, say="to the sewer"))
    # ---------------------------------------------------------------- the basement: vents up into the first floor's chases
    P("V", "1-1/2", "B", "bj", [(21.48, 15.03), (21.48, 15.3), (23.95, 15.3), (23.95, YV)], fx="LAV")
    P("V", "1-1/2", "B", "bj", [(29.3, 15.03), (29.3, 15.3), (27.45, 15.3), (27.45, YV)], fx="WB")
    R("V", "1-1/2", "B", (4.87, YV), say="vent"); R("V", "1-1/2", "B", (23.95, YV), say="vent"); R("V", "1-1/2", "B", (27.45, YV), say="vent")
    R("V", "1-1/2", "1", (4.87, YV), say="from KS-B"); R("V", "1-1/2", "1", (23.95, YV), say="from bsmt"); R("V", "1-1/2", "1", (27.45, YV), say="from bsmt")
    # ---------------------------------------------------------------- gas: meters to the closets' chase
    P("G", "3/4", "B", "bj", [(18.8, 29.62), (18.8, 17.3), GA], apt="1"); P("G", "3/4", "B", "bj", [(19.3, 29.62), (19.3, 17.7), GB], apt="2")
    R("G", "3/4", "B", GA, say="G-A"); R("G", "3/4", "B", GB, say="G-B")
    MARKS.append(dict(lvl="B", kind="gm", p=(18.8, 29.95), say="GM-A")); MARKS.append(dict(lvl="B", kind="gm", p=(19.3, 29.95), say="GM-B"))
    # ---------------------------------------------------------------- condensate and the heaters' pan drains: chase to the basement washer box
    P("CD", "3/4", "B", "bj", [mr.CD_STACK, (28.75, 17.5), (28.75, 15.05)], apt="12")
    R("CD", "3/4", "B", mr.CD_STACK, up=True, say="CD")
    return PIPES


build()
BELOW = {"B": {"slab"}, "1": {"bj", "bu"}, "2": {"j2", "at"}}
ZONE_SAY = {"slab": "under the slab", "bw": "in the wall furring", "bj": "through / between the joists", "bu": "hung under the joists", "w1": "in the chase or wall",
            "j2": "inside the 1-hr floor's joists", "w2": "in the chase, wall or soffit", "at": "in the attic"}


def length(p):
    return sum(math.dist(a, b) for a, b in zip(p["pts"][:-1], p["pts"][1:]))


def takeoff(lvl, systems):
    """Feet of pipe by system and size on one sheet (plan length only: risers and drops are counted apart)."""
    out = {}
    for p in PIPES:
        if p["lvl"] == lvl and p["sy"] in systems: out[(p["sy"], p["size"])] = out.get((p["sy"], p["size"]), 0) + length(p)
    return out


# ------------------------------------------------------------------------------------------------ checks
def joists_crossed(p):
    ln = LineString(p["pts"]); return [x for x in JX if ln.crosses(LineString([(x, 0), (x, 31)]))]


def checks():
    """Everything that can be checked from the model: joists, the ducts in the same layer, rules of thumb for holes and trap arms."""
    out = []
    B = mr.bands()
    for r in RISERS:                                                          # the small pipes in the vent chase stay inside the footprint the mechanical sheets show and firestop
        if r["sy"] in ("G", "CD") and box(*mr.CHASE).contains(Point(r["p"])) and not box(*mr.LINES2).buffer(.01).contains(Point(r["p"])):
            out.append(("PROBLEM", f"{r['sy']} riser at {r['p']} is outside the small-pipe footprint in the vent chase (mr.LINES2)"))
    lay_of = {"bu": ("B",), "bj": ("Bj",), "j2": ("1",), "at": ("A",), "w2": ("S2",)}
    for p in PIPES:
        ln = LineString(p["pts"]); od = {"4": 4.5, "3": 3.5, "2": 2.375, "1-1/2": 1.9, "1": 1.125, "3/4": .875, "1/2": .625}[p["size"]]
        if p["zone"] in ("bj", "j2"):
            jc = joists_crossed(p)
            if jc and od + .25 > mr.JOISTS["d"] * 12 / 3:
                out.append(("PROBLEM", f"{p['sy']} {p['size']} in. ({p['lvl']}) crosses {len(jc)} joist(s): the hole would pass a third of the joist's depth"))
            for x in JX:                                                      # a pipe running along a joist must sit in the bay, not on the joist
                for a, b in zip(p["pts"][:-1], p["pts"][1:]):
                    if abs(a[0] - b[0]) < 1e-6 and abs(a[0] - x) < mr.JOISTS["w"] / 2 + od / 24 and abs(a[1] - b[1]) > .5:
                        out.append(("PROBLEM", f"{p['sy']} {p['size']} in. ({p['lvl']}) runs on the joist at x {x:.2f}"))
        for lay in lay_of.get(p["zone"], ()):
            if p["zone"] == "w2" and not p.get("soffit"): continue
            for b in B[lay]:
                if b["shape"].is_empty: continue
                hit = ln.buffer(od / 24).intersection(b["shape"])
                if hit.area > .004:
                    out.append(("CLASH", f"{p['sy']} {p['size']} in. ({ZONE_SAY[p['zone']]}) meets {b['tag']} near x {hit.centroid.x:.1f}, y {hit.centroid.y:.1f}"))
    for r in RISERS:                                                          # a riser must miss the joists too
        for x in JX:
            if abs(r["p"][0] - x) < mr.JOISTS["w"] / 2 + .09: out.append(("PROBLEM", f"riser {r['say']} {r['sy']} ({r['lvl']}) at x {r['p'][0]:.2f} sits on the joist at {x:.2f}"))
    sd = mr.band(mr.SOFFIT_DUCT, mr.SOFFIT_DUCT_SIZE[0] / 12).bounds; gap = (sd[1] - min(p_[1] for p_ in mr.SOFFIT2)) * 12
    out.append(("FLAG" if gap < 3.5 else "OK", f"second-floor soffit: {gap:.1f} in. between the 12 x 8 duct and the soffit's north face for the two 3/4 in. water pipes "
                "(3-1/2 in. needed): move the duct 3 in. south in the soffit, or make the soffit 3 in. deeper"))
    for p in PIPES:                                                           # Apt A's four vent pipes fill the chase on the second floor: nothing of Apt B's may cross one
        if p["lvl"] != "2" or p["zone"] != "w2": continue
        od = {"1": 1.125, "3/4": 1.05, "1/2": .84}.get(p["size"], 2.0)
        for who, v in mr.VENTS.items():
            if v["unit"] != "1": continue
            for kind, pth in v["pipes"].items():
                gap = LineString(p["pts"]).distance(Point(pth[-1])) - mr.OD[v["dia"]] / 24 - od / 24
                if gap < 0: out.append(("CLASH", f"{p['sy']} {p['size']} in. (second-floor closet) runs through {who}'s {kind} pipe in the chase"))
    for g, c, w, stt, sh in hookups():
        for f in ("1", "2"):
            if stt[f] == "NOT JOINED": out.append(("PROBLEM", f"closet {f}: {g or 'appliance'} {c.lower()} is not joined"))
    kits = [v["kit"] if isinstance(v, dict) and "kit" in v else None for v in mr.VENTS.values()]
    for nm, t in (("VTR-E", VTR_E), ("VTR-W", VTR_W)):
        dmin = min(math.dist(t, k[:2]) for k in kits if k)
        out.append(("OK" if dmin >= 10 else "PROBLEM", f"{nm} is {dmin:.1f} ft from the nearest appliance vent kit (10 ft min., IPC 903.5)"))
    return out


def _on(q, a, b, tol=.02):
    return LineString([a, b]).distance(Point(q)) < tol


def joined(sy, lvl, start):
    """The pipes of one system on one level that are joined, end to end or by a tee, to the pipe that starts at this point."""
    ps = [p for p in PIPES if p["sy"] == sy and p["lvl"] == lvl]
    net = [p for p in ps if any(math.dist(q, start) < .02 for q in (p["pts"][0], p["pts"][-1]))]
    grew = True
    while grew:
        grew = False
        for p in ps:
            if p in net: continue
            for n in net:
                ends = (p["pts"][0], p["pts"][-1]); nends = (n["pts"][0], n["pts"][-1])
                if any(_on(e, a, b) for e in ends for a, b in zip(n["pts"][:-1], n["pts"][1:])) or any(_on(e, a, b) for e in nends for a, b in zip(p["pts"][:-1], p["pts"][1:])):
                    net.append(p); grew = True; break
    return net


def hookups():
    """Every connection each furnace, coil and water heater needs, and whether the two models join it: [(group, connection, what, {apt: state}, sheets)].
    State: 'joined' = a pipe lands on the appliance's connection and runs unbroken to its riser, stack or kit; 'NOT JOINED' = it does not."""
    fb = box(*mr.FURN["1"]); wh = mr.WH["1"]; out = []
    def reach(sy, f, start, to):                                              # a pipe at 'start' joined through to a riser of that system (or to the point 'to')
        net = joined(sy, f, start)
        if not net: return False
        tg = [r["p"] for r in RISERS if r["sy"] == sy and r["lvl"] == f] if to is None else [to]
        return any(_on(t, a, b) for t in tg for n in net for a, b in zip(n["pts"][:-1], n["pts"][1:]))
    st = lambda fn: {f: ("joined" if fn(f) else "NOT JOINED") for f in ("1", "2")}
    who = lambda f, a: f"{a}-{f}"
    def vent_ok(f, a):
        v = mr.VENTS[who(f, a)]; ex, it = v["pipes"]["exhaust"], v["pipes"]["intake"]
        if a == "F": on = all(abs(q[0][1] - mr.FURN["1"][1]) < .02 and mr.FURN["1"][0] <= q[0][0] <= mr.FURN["1"][2] for q in (ex, it))
        else: on = box(*mr.WH_BLOWER).buffer(.02).contains(Point(ex[0])) and math.dist(it[0], wh) < mr.WH_R and not box(*mr.WH_BLOWER).contains(Point(it[0]))
        return on and all(math.dist(q[-1], v["kit"]) < .35 for q in (ex, it))
    op = {"1": mr.F1_OPENING, "2": mr.F2_OPENING}
    out.append(("Furnace and coil", "Supply air", "F-1 down through the floor to the basement plenum; F-2 up between two joists to the attic plenum",
                st(lambda f: fb.buffer(.01).contains(box(*op[f]))), "MB-101, 103, 402"))
    out.append(("", "Return air", "F-1: the box on top (A1-RET and AL-RET's two stacks); F-2: the 16 in. platform under it (B-RET)", {"1": "joined", "2": "joined"}, "MB-401, 402"))
    out.append(("", "Vent and air intake", "3 in. PVC pair from the furnace's north side to its own kit on the roof", st(lambda f: vent_ok(f, "F")), "MB-401, 402"))
    out.append(("", "Gas", "1/2 in. from the riser in the chase: shutoff valve, union and sediment trap at the furnace", st(lambda f: reach("G", f, mr.F_GAS, None)), "MB-401, 402; PB-401"))
    out.append(("", "Condensate", "3/4 in. PVC from the coil's pan and the furnace: trap, neutralizer, to the drain stack in the chase",
                st(lambda f: reach("CD", f, mr.F_CD, None)), "MB-401, 402; PB-201 to 203"))
    out.append(("", "Refrigerant line set", "3/8 + 3/4 in. from the coil's stubs to its condenser under the deck",
                st(lambda f: fb.distance(Point(mr.LS_CLOSET[0])) < .25), "MB-202, 401, 402"))
    out.append(("", "Power and controls", "120 V, 15 A circuit with a service switch at the furnace; thermostat cable; float switch on the coil's pan", {"1": "elec. set", "2": "elec. set"}, "electrical set (to come)"))
    out.append(("Water heater", "Cold water in", "3/4 in. with a shutoff valve, from the apartment's riser in the closet's corner", st(lambda f: reach("CW", f, mr.WH_COLD, None)), "MB-401, 402; PB-102, 103"))
    out.append(("", "Hot water out", "3/4 in. to bath 2's pipe chase and on to every fixture", st(lambda f: len(joined("HW", f, mr.WH_HOT)) >= 3), "MB-401, 402; PB-102, 103"))
    gv = (mr.WH_GASV[0], mr.WH_GASV[1] + .16)
    out.append(("", "Gas", "1/2 in.: shutoff valve, union and sediment trap, into the valve on the hall side", st(lambda f: reach("G", f, gv, None)), "MB-401, 402; PB-401"))
    out.append(("", "Vent and air intake", "3 in. PVC pair: exhaust off the blower on top, intake onto the tank's boot, to its own kit on the roof", st(lambda f: vent_ok(f, "WH")), "MB-401, 402"))
    out.append(("", "Relief valve", "3/4 in. pipe down the tank's north side, ending 6 in. over the pan",
                st(lambda f: abs(math.dist(mr.WH_RELIEF, wh) - mr.WH_R) < .1 and math.dist(mr.WH_RELIEF, wh) < mr.PAN_R), "MB-401, 402"))
    out.append(("", "Pan and its drain", "24 in. pan; 3/4 in. drain to the drain stack in the chase", st(lambda f: reach("CD", f, mr.WH_PAN_OUT, None)), "MB-401, 402; PB-201 to 203"))
    out.append(("", "Power", "120 V receptacle for the blower; a leak shutoff valve", {"1": "elec. set", "2": "elec. set"}, "electrical set (to come)"))
    return out


if __name__ == "__main__":
    for k, t in checks(): print(k, t)
    for g, c, w, stt, sh in hookups(): print("HOOKUP", (g or "").ljust(16), c.ljust(22), stt["1"].ljust(10), stt["2"])
    print(len(PIPES), "pipes;", ", ".join(f"{k[0]} {k[1]}: {v:.0f} ft" for k, v in sorted(takeoff("B", ("CW", "HW", "SAN", "V", "G", "CD")).items())))
