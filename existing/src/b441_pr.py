"""441 Baird St plumbing: ONE model of every pipe, read by all the plumbing sheets (b441_p.py). No gas (owner, 14 Dec 2026: all-electric).

Each pipe is a dict: sy (system), size (in.), lvl (the floor whose sheet shows it), zone (where it physically is), pts (plan points, ft).
Plan axes as on the layout and the mechanical set: +x = true west, +y = true south; the y = 0 wall faces north.

Systems: CW cold water, HW hot water, SAN drain, V vent, CD condensate / pan drains. (G gas: none, the code still reads it.)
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
S1, S2, S3 = (4.25, 15.03), (26.85, 15.03), (28.02, 14.95)  # stacks: bath 1 (3 in.), bath 2 (3 in.), tub 2 + kitchen sink (2 in.)
WD = (22.93, 15.5)                                         # where S2 and S3 drop together to the slab: hung across the basement bath's ceiling, down in the storage / bath wall
KV = (30.05, 14.62)                                        # the kitchen sinks' vent, in the tub's valve wall
VS1, VS2 = (5.8, YV), (25.9, YV)                           # the vent risers of the two chases
VTR_E, VTR_W = (5.8, 17.6), (28.3, 26.6)                   # vents through the roof (3 in.); no appliance vents on the roof (all-electric)
RS = (20.45, 15.55)                                        # the ONE service riser: up from the basement just inside closet 1's doors, at their north jamb, in FRONT of the heater (the MAIN VALVE on it, owner: in reach), on up as CW-B to closet 2
RA = RB = RS                                               # each apartment's valve is on the stub from this riser to its own header
CA, HA = (22.7, 15.32), (22.95, YHW)                       # Apt A's cold and hot back DOWN to the basement ceiling: bath 1 (first floor) and the basement
SX = 21.12                                                 # the stub turns north here, between the kitchen stack and the heater's hot pipe
YA, YB, YH, YH2 = 15.62, 15.89, 15.49, 15.76              # lanes through the basement joists, all north of DH-1's bay (y 16.08 on): the basement's cold; Apt A's cold to
#                                                            bath 1; Apt A's hot to bath 1; the basement's hot. Cold bored low, hot high (ZB): a cold and a hot lane side by side are
#                                                            3.3 in. apart in height; two of one system 3-1/4 in. apart in plan (2 in. of wood between the holes, IRC R502.8.1)
YM = 16.2                                                  # the 1-1/4 in. service main, west of the riser RS only (DH-1's bay is east of it)
ZB = {"CW": 2.9, "HW": 6.2}                                # bored holes' centres over the joists' bottom, in.: cold low, hot high (services_441 draws the same);
#                                                            every other hole (fixture arms, condensate) is taken at mid-depth, so only plan distance counts for it
BV = ((19.0, (YA + YB) / 2), (19.3, (YH + YH2) / 2))       # the BASEMENT DISCONNECT (owner): one valve on the basement's cold, one on its hot, on the storage's ceiling by its north wall
CR = (22.55, 15.05)                                        # the condensate receptor: a trapped 2 in. standpipe in the storage's north-west corner, open to view (the storage's ceiling is open)
KS_Z = dict(drain=15.0, water=10.5)                       # in the kitchens' corner cabinet (in. over the floor, centre lines): the sink's drain and its cold and hot, where they pass the dryer duct
WS = (30.25, 20.5)                                         # where the water service comes in, the basement bedroom's north-west corner beside the bath (ASSUMED): one service valve
#                                                            there, under the open ceiling; the main valve is on the first floor
GM = ()                                                    # no gas meters: no gas service (owner, 14 Dec 2026); the gas company removes the meters and caps the service
EXIT = (28.4, 29.62)                                       # where the building drain leaves (ASSUMED)
FIX = {                                                    # fixture connection points, floors 1 and 2 (the same plan)
    "TUB1": (1.58, 15.45), "WC1": (4.25, 16.29), "LAV1": (6.97, 15.6), "LAV2": (24.52, 15.6), "WC2": (26.85, 16.28), "TUB2": (29.36, 15.45),
    "KS": (29.61, 11.4), "DW": (29.61, 9.15), "WB": (25.38, 14.62), "WH": mr.WH["1"]}
FIXB = {"KS": (3.9, 15.5), "LAV": (24.35, 15.5), "WC": (26.85, 15.79), "TUB": (29.36, 15.45), "WB": (1.4, 15.0)}   # the approved basement (b441_draft)
FDB_PIPE = (17.4, 15.03)                                   # FD-B's trap arm turns at the north wall, where its vent rises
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
        P("SAN", "1-1/2", f, under, [FIX["TUB2"], (28.06, 15.45), (28.06, 15.2), (S3[0] + .06, S3[1] + .11)], apt=f, fx="TUB")
        P("SAN", "2", f, w, [(29.61, 11.75), (30.25, 11.75), (30.25, 14.3), (30.05, 14.5), (30.05, 15.0)], apt=f, fx="KS", zc=KS_Z["drain"])
        P("SAN", "2", f, under, [(30.05, 15.0), (S3[0] + .12, S3[1])], apt=f, fx="KS")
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
            yw = 14.62 + off / 3                                                                  # inside the tub's valve wall
            P(sy, "3/4", f, w, [(28.0, y), (28.3, yw), (29.0, yw)], apt=f)
            P(sy, "1/2", f, w, [(29.0, yw), (29.36 + off, yw)], apt=f, fx="TUB")
            P(sy, "1/2", f, w, [(29.0, yw), (29.1 + off, 14.3 - off), (30.4 + off, 14.3 - off), (30.4 + off, 11.4 - off * 1.5), (29.95, 11.4 - off * 1.5)], apt=f, fx="KS", zc=KS_Z["water"])
            P(sy, "3/4", f, w, [(8.2, y), (2.9, y)] if f == "2" else [(5.5 + (0 if sy == "CW" else .25), y), (2.9, y)], apt=f)   # bath 1's chase
            if f == "1": P(sy, "1/2", f, w, [(5.5 + (0 if sy == "CW" else .25), y), (7.2, y)], apt=f)
            P(sy, "1/2", f, w, [(2.9, y), (2.6, 14.62 + off / 3), (1.58 - off, 14.62 + off / 3)], apt=f, fx="TUB")
        # the closet: cold in, the heater, hot out
        P("CW", "3/4", f, w, [(23.35, YCW), (mr.WH_COLD[0], YCW), mr.WH_COLD], apt=f, fx="WH")           # down onto the heater's cold nipple (shutoff on the wall run)
        P("HW", "3/4", f, w, [mr.WH_HOT, (mr.WH_HOT[0], YHW), (23.35, YHW)], apt=f, fx="WH")
        P("CW", "1", f, w, [RS, (SX, RS[1]), (SX, YCW)] + ([(mr.WH_COLD[0], YCW)] if f == "1" else []), apt=f, fx="MAIN")   # the riser's stub to the header, over the tank's front edge: this apartment's 1 in. ball valve on it, ahead of the first tee
        VALVES.append(dict(lvl=f, p=((RS[0] + SX) / 2 + .03, RS[1]), vert=False, k=.7, main="apt"))
        if f == "1":
            VALVES.append(dict(lvl=f, p=RS, vert=False, k=.7, main="house"))                               # THE MAIN VALVE of the house: on the service riser, 4 ft up, below the tee to Apt A's stub
            P("CW", "3/4", f, w, [(CA[0], YCW), CA], apt=f, fx="DOWN")                                     # after Apt A's valve: cold back down to the basement ceiling
        # ------------------------------------------------------------ the air handler's coil condensate and the heater's pan drain, to the exposed stack (no neutralizer: no furnace)
        cd = mr.CD_STACK; fc = mr.F_CD[f]
        P("CD", "1", f, w, [fc, (fc[0], cd[1]), cd], apt=f, fx="F")                                   # oversized on purpose (owner: never a clog): 1 in. branches, a 2 in. stack
        P("CD", "1", f, w, [mr.WH_PAN_OUT, (22.3, cd[1]), cd], apt=f, fx="PAN")
        R("CD", "2", f, cd, up=False, say="CD")
    R("CW", "1-1/4", "1", RS, say="CW main"); R("CW", "1", "2", RB, say="CW-B"); R("HW", "3/4", "1", HA, up=False, say="HW-A"); R("CW", "3/4", "1", CA, up=False, say="CW-A")
    R("CW", "3/4", "1", (5.5, YCW), say="CW"); R("HW", "3/4", "1", (5.75, YHW), say="HW")
    # ---------------------------------------------------------------- second floor: across the hall to bath 1 (soffit, then the leg's wall)
    # at the top of the soffit, along its north face, over the two registers' boots. B-2's posts stand in the hall's two side walls at the
    # old wall line, so the pipes pass south of each: into the soffit past the closet's post; at the west end down and through the hall wall
    # south of the post, then back north in a 3 x 4 in. box in bedroom 1's entry corner (d.PBOX2) into that wall. Each turn keeps CW north of HW.
    for sy, y, xe, xw0, xw1, yj in (("CW", 14.5, 19.65, 12.805, 12.30, 14.9), ("HW", 14.58, 19.55, 12.89, 12.22, 15.0)):
        yc = YCW if sy == "CW" else YHW
        P(sy, "3/4", "2", "w2", [(22.3, yc), (xe, yc), (xe, y), (xw0, y), (xw0, yj), (xw1, yj), (xw1, y), (8.6, y), (8.2, yc)], apt="2", soffit=True)
    # ---------------------------------------------------------------- second floor: vents in the attic to the two roof terminals
    P("V", "2", "2", "at", [VS1, VTR_E]); P("V", "2", "2", "at", [VS2, (25.9, 18.4), (28.3, 18.4), VTR_W]); P("V", "2", "2", "at", [KV, (30.05, 16.0), (28.75, 17.3), (28.3, 18.4)])
    MARKS.append(dict(lvl="2", kind="vtr", p=VTR_E, say="VTR-E")); MARKS.append(dict(lvl="2", kind="vtr", p=VTR_W, say="VTR-W"))
    # ---------------------------------------------------------------- the basement's ceiling (first floor's joists): Apt A's and Apt B's water
    P("CW", "1-1/4", "B", "bj", [WS, (WS[0], YM), (RS[0], YM), RS], apt="12", main=True, tf=.3)      # the service, to the riser: the main valve is upstairs in closet 1
    P("CW", "3/4", "B", "bj", [CA, (19.5, CA[1]), (19.5, YB), (5.5, YB), (5.5, 15.0)], apt="1", thru=True)                  # Apt A cold on to bath 1 (first floor): NOT behind the basement's valves
    P("HW", "3/4", "B", "bj", [HA, (HA[0], YH), (5.75, YH), (5.75, 15.0)], apt="1", thru=True, ts=-1)   # Apt A hot, the same
    P("CW", "3/4", "B", "bj", [(BV[0][0], YB), (BV[0][0], YA)], apt="1", fx="BV", notag=True)               # the basement disconnect: a tee off each, a valve, then the basement's own lines
    P("HW", "3/4", "B", "bj", [(BV[1][0], YH), (BV[1][0], YH2)], apt="1", fx="BV", notag=True)
    P("CW", "3/4", "B", "bj", [(28.9, YA), (2.6, YA)], apt="1", bsmt=True, tf=.72)                             # the basement's cold, the north wall: it stops one bay short of the two
    #                                                                                                          first-floor tub arms (joists x 2.40, 29.07); its tub and washer drops turn sideways in the furring
    P("HW", "3/4", "B", "bj", [(29.54, YH2), (1.6, YH2)], apt="1", bsmt=True, tf=.72)                         # the basement's hot
    for sy, y, xs in (("CW", YA, ((2.6, 15.05), (3.3, 15.2), (24.15, 15.2), (26.2, 15.2), (28.9, 15.05))),             # washer box, kitchen sink, lavatory, WC, tub
                      ("HW", YH2, ((1.6, 15.05), (3.55, 15.2), (24.55, 15.2), (29.54, 15.05)))):
        for x, y1 in xs: P(sy, "1/2", "B", "bj", [(x, y), (x, y1)], apt="1", drop=True)
    P("CW", "1/2", "B", "bj", [(3.95, YA), (3.95, 29.45)], apt="1", fx="HB", drop=True, hb=True)
    MARKS.append(dict(lvl="B", kind="hb", p=(3.95, 29.62), say="HB-1"))
    MARKS.append(dict(lvl="B", kind="ws", p=WS, say="WS"))
    MARKS.append(dict(lvl="B", kind="wb", p=FIXB["WB"], say="WB")); MARKS.append(dict(lvl="1", kind="wb", p=FIX["WB"], say="WB")); MARKS.append(dict(lvl="2", kind="wb", p=FIX["WB"], say="WB"))
    VALVES.extend([dict(lvl="B", p=(WS[0], 20.9), vert=True), dict(lvl="B", p=BV[0], vert=True, bv=True), dict(lvl="B", p=BV[1], vert=True, bv=True), dict(lvl="1", p=(mr.WH_COLD[0], (YCW + mr.WH_COLD[1]) / 2), vert=True, k=.55), dict(lvl="2", p=(mr.WH_COLD[0], (YCW + mr.WH_COLD[1]) / 2), vert=True, k=.55)])   # on the cold drop, over each heater
    # ---------------------------------------------------------------- the basement: drains under the slab
    P("SAN", "2", "B", "bw", [FIXB["KS"], (3.9, 15.03), (4.08, 15.03)], apt="1", fx="KS")                      # the kitchen sink into S-1 at the foot of its drop
    P("SAN", "3", "B", "slab", [S1, (4.25, 17.6), (WD[0], 17.6)], main=True)                                   # 3 in. as far as S-2+3's foot (S-1 + FD-B), then 4 in.
    P("SAN", "4", "B", "slab", [(WD[0], 17.6), (28.4, 17.6)], main=True)
    P("SAN", "2", "B", "slab", [(1.4, 15.03), (1.4, 16.6), (4.25, 16.6)], fx="WB")                             # the washer box's 2 in. standpipe and trap (in the recessed box) into S-1's line
    P("SAN", "3", "B", "slab", [WD, (WD[0], 17.6)])                                                            # S-2+3's foot: straight south into the building drain (4 in. from there)
    P("SAN", "2", "B", "slab", [(24.35, 15.03), (24.35, 16.5)], fx="LAV"); P("SAN", "3", "B", "slab", [(24.35, 16.5), (28.4, 16.5), (28.4, 17.6)], wet=True)   # the bath's own branch (wet-vented): nothing else on it
    P("SAN", "3", "B", "slab", [FIXB["WC"], (26.85, 16.5)], fx="WC"); P("SAN", "2", "B", "slab", [FIXB["TUB"], (29.36, 16.5), (28.4, 16.5)], fx="TUB")
    P("SAN", "2", "B", "slab", [CR, (CR[0], 16.5), (WD[0], 16.5)], fx="CR")                                     # the condensate receptor's own trapped drain, into S-2+3's foot
    P("SAN", "4", "B", "slab", [(28.4, 17.6), EXIT], main=True)
    FB = mr.FD_B                                                                                              # FD-B: DH-1's (and the closets' condensate) floor drain, by gravity (owner, 5 Dec: no pump)
    P("SAN", "2", "B", "slab", [FB, (FB[0], FDB_PIPE[1]), FDB_PIPE, (FDB_PIPE[0], 17.6)], apt="1", fx="FDB")   # its trap arm to the north wall (the vent's tee), then south into the 3 in. building drain
    P("SAN", "3", "B", "bu", [S2, (26.6, WD[1]), WD], offset=True); P("SAN", "2", "B", "bu", [S3, (27.0, 15.03)], offset=True)   # hung on the bath's ceiling: the two stacks meet, then drop
    R("SAN", "3", "B", S1, up=True, say="S-1"); R("SAN", "3", "B", WD, up=True, say="S-2+3")
    for p, s in (((4.25, 16.2), "CO"), ((28.4, 16.95), "CO"), ((22.93, 16.9), "CO"), ((28.4, 29.0), "CO-2")): MARKS.append(dict(lvl="B", kind="co", p=p, say=s))
    MARKS.append(dict(lvl="B", kind="exit", p=EXIT, say="to the sewer"))
    # ---------------------------------------------------------------- the basement: vents up into the first floor's chases
    P("V", "1-1/2", "B", "bw", [(24.35, 15.03), (24.35, 15.1), (23.95, 15.1), (23.95, YV)], fx="LAV")        # the lavatory's (the wet-vented bath's dry vent): in the wall furring, 42 in. up, into the chase above
    P("V", "1-1/2", "B", "bw", [(1.4, 15.03), (1.4, 15.35), (4.87, 15.35), (4.87, YV)], fx="WB")             # the washer box's, in the furring behind the counter, round S-1, up with the sink's
    P("V", "1-1/2", "B", "bw", [(3.9, 15.03), (3.9, 15.35)], fx="KS")                                         # the kitchen sink's, into it
    P("V", "1-1/2", "B", "bw", [CR, (CR[0], 15.1), (23.95, 15.1)], fx="CR")                                     # the receptor's own vent, into the lavatory's in the furring
    P("V", "1-1/2", "B", "bw", [FDB_PIPE, (FDB_PIPE[0], 15.1), (23.95, 15.1)], apt="1", fx="FDB")             # FD-B's vent: up the north wall from its arm, 42 in. up, then along the north furring to the lavatory's vent
    R("V", "1-1/2", "B", (4.87, YV), say="vent"); R("V", "1-1/2", "B", (23.95, YV), say="vent")
    R("V", "1-1/2", "1", (4.87, YV), say="from KS-B"); R("V", "1-1/2", "1", (23.95, YV), say="from bsmt")
    # ---------------------------------------------------------------- condensate and the heaters' pan drains: down from the closets to the receptor behind the bath's vanity
    P("CD", "2", "B", "bu", [mr.CD_STACK, (CR[0], mr.CD_STACK[1]), (CR[0], 15.25)], apt="12", airgap=True)   # 2 in. (owner: oversized), hung under the storage's joists sloped 1/8 in. per ft,
    #                                                                                                          then down the corner; it ends open 4 in. over its OWN receptor (air gap)
    MARKS.append(dict(lvl="B", kind="cr", p=CR, say="CR")); MARKS.append(dict(lvl="B", kind="fdb", p=mr.FD_B, say="FD-B"))
    for q in ((mr.CD_STACK[0], mr.CD_STACK[1]), (CR[0], mr.CD_STACK[1])): MARKS.append(dict(lvl="B", kind="cdco", p=q, say="CO"))   # a cleanout at each turn of the condensate drain
    R("CD", "2", "B", mr.CD_STACK, up=True, say="CD")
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
ODIN = {"4": 4.5, "3": 3.5, "2": 2.375, "1-1/2": 1.9, "1-1/4": 1.375, "1": 1.125, "3/4": .875, "1/2": .625}   # outside diameters, in.


def joists_crossed(p):
    ln = LineString(p["pts"]); return [x for x in JX if ln.crosses(LineString([(x, 0), (x, 31)]))]


def checks():
    """Everything that can be checked from the model: joists, the ducts in the same layer, rules of thumb for holes and trap arms."""
    out = []
    B = mr.bands()
    for r in RISERS:                                                          # the small pipes in the risers' corner stay inside the footprint the mechanical sheets show and firestop
        if r["sy"] in ("G", "CD") and box(*mr.CHASE).contains(Point(r["p"])) and not box(*mr.LINES2).buffer(.01).contains(Point(r["p"])):
            out.append(("PROBLEM", f"{r['sy']} riser at {r['p']} is outside the small-pipe footprint in the risers' corner (mr.LINES2)"))
    lay_of = {"bu": ("B",), "bj": ("Bj",), "j2": ("1",), "at": ("A",), "w2": ("S2",)}
    for p in PIPES:
        ln = LineString(p["pts"]); od = ODIN[p["size"]]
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
    for r in RISERS:                                                          # a riser must miss the joists too: its own half width and 1/4 in. more
        for x in JX:
            if r["say"] == "S-2+3": continue                                  # the two stacks' drop in the basement's wall, below the joists
            if abs(r["p"][0] - x) < mr.JOISTS["w"] / 2 + ODIN[r["size"]] / 24 + .25 / 12:
                out.append(("PROBLEM", f"riser {r['say']} {r['sy']} ({r['lvl']}) at x {r['p'][0]:.2f} sits on the joist at {x:.2f}"))
    for zone in ("bj", "j2"):                                                 # two holes in one joist: 2 in. of wood between them (IRC R502.8.1)
        for x in JX:
            holes = []
            for p in PIPES:
                if p["zone"] != zone: continue
                for a, b in zip(p["pts"][:-1], p["pts"][1:]):
                    if (a[0] - x) * (b[0] - x) < 0: holes.append((a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]), ODIN[p["size"]] + .25, p))
            for i, (y1, d1, p1) in enumerate(holes):
                for y2, d2, p2 in holes[i + 1:]:
                    dz = ZB[p1["sy"]] - ZB[p2["sy"]] if p1["sy"] != p2["sy"] and p1["sy"] in ZB and p2["sy"] in ZB else 0.0   # a cold and a hot: bored at their own heights
                    wood = math.hypot(abs(y1 - y2) * 12, dz) - (d1 + d2) / 2
                    if (abs(y1 - y2) > .01 or dz) and wood < 2.0:
                        out.append(("PROBLEM", f"joist at x {x:.2f} ({zone}): {wood:.1f} in. of wood between the holes for {p1['sy']} {p1['size']} and {p2['sy']} {p2['size']} (2 in. min.)"))
    for f in ("1", "2"):                                                      # the kitchen's corner cabinet: the dryer's duct, the sink's drain and its water share it, by height
        dv = next((q for q in mr.DRYERS if q["tag"] == f"DV-{f}"), None)
        if dv is None: continue                                               # ventless dryers (owner, 20 Dec 2026): no duct in the cabinet
        path = mr.EXH_PATH[dv["tag"]]; r = 2 / 12
        zlo, zhi = dv["cap_z"] * 12 - 2, dv["cap_z"] * 12 + 2                  # the duct after its rise (in. over the floor)
        zlo0 = mr.DRY_OUT_Z * 12 - 2                                          # ... and where it rises, just behind the dryer
        worst = None
        for p in PIPES:
            if p["lvl"] != f or p["zone"] not in ("w1", "w2"): continue
            hit = LineString(p["pts"]).buffer(ODIN[p["size"]] / 24).intersection(LineString(path).buffer(r))
            if hit.is_empty or hit.area < .002: continue
            if "zc" not in p: out.append(("PROBLEM", f"{p['sy']} {p['size']} in. (floor {f}) passes the dryer duct DV-{f} with no height given")); continue
            lo = zlo0 if hit.bounds[0] < mr.DRY_RISE_X[1] and dv["rise"] else zlo
            gap = max(lo - (p["zc"] + ODIN[p["size"]] / 2), (p["zc"] - ODIN[p["size"]] / 2) - zhi)
            worst = gap if worst is None else min(worst, gap)
            if gap < 1.0: out.append(("CLASH", f"{p['sy']} {p['size']} in. at {p['zc']:.0f} in. over the floor meets the dryer duct DV-{f} ({zlo:.0f} to {zhi:.0f} in.) in the corner cabinet"))
        if worst is not None and worst >= 1.0:
            out.append(("OK", f"floor {f}, kitchen corner cabinet: the sink's drain (centre {KS_Z['drain']:.0f} in. over the floor) and its water ({KS_Z['water']:.1f} in.) pass "
                        f"{'under' if zlo > KS_Z['drain'] else 'over'} the dryer duct DV-{f} ({zlo:.0f} to {zhi:.0f} in.): {worst:.1f} in. clear at the least"))
    sd = mr.band(mr.SOFFIT_DUCT, mr.SOFFIT_DUCT_SIZE[0] / 12).bounds; gap = (sd[1] - min(p_[1] for p_ in mr.SOFFIT2)) * 12
    out.append(("FLAG" if gap < 3.5 else "OK", f"second-floor soffit: {gap:.1f} in. between the 12 x 8 duct and the soffit's north face for the two 3/4 in. water pipes "
                "(3-1/2 in. needed)"))
    # the owner's water rules: the house's main valve on the first floor; every basement fixture behind the basement's two valves; bath 1's lines not behind them
    if not any(v["lvl"] == "1" and v.get("main") == "house" and v["p"] == RS for v in VALVES): out.append(("PROBLEM", "no main valve on the service riser in closet 1"))
    if any(v["lvl"] == "B" and v.get("main") for v in VALVES): out.append(("PROBLEM", "a main valve is drawn in the basement (owner: on the first floor)"))
    bs = [p for p in PIPES if p["lvl"] == "B" and p.get("bsmt")]
    for p in PIPES:
        if p["lvl"] == "B" and p.get("drop") and not any(q["sy"] == p["sy"] and any(_on(p["pts"][0], a, b) for a, b in zip(q["pts"][:-1], q["pts"][1:])) for q in bs):
            out.append(("PROBLEM", f"basement {p['sy']} drop at x {p['pts'][0][0]:.2f} is not behind the basement disconnect"))
    for sy, v in zip(("CW", "HW"), BV):
        feed = [p for p in PIPES if p["lvl"] == "B" and p["sy"] == sy and p.get("fx") == "BV"]
        thru = [p for p in PIPES if p["lvl"] == "B" and p["sy"] == sy and p.get("thru")]; own = [p for p in bs if p["sy"] == sy]
        ok = (len(feed) == 1 and _on(v, *feed[0]["pts"]) and any(_on(feed[0]["pts"][0], a, b) for q in thru for a, b in zip(q["pts"][:-1], q["pts"][1:]))
              and any(_on(feed[0]["pts"][-1], a, b) for q in own for a, b in zip(q["pts"][:-1], q["pts"][1:]))
              and not any(_on(e, a, b) for q in own for t in thru for u, w_ in ((q, t), (t, q)) for e in (u["pts"][0], u["pts"][-1]) for a, b in zip(w_["pts"][:-1], w_["pts"][1:])))   # a crossing is not a tee
        out.append(("OK" if ok else "PROBLEM", f"basement disconnect, {sy}: one valved feed from Apt A's line to the basement's own line{'' if ok else ' IS NOT THE ONLY LINK'}"))
    for g, c, w, stt, sh in hookups():
        for f in ("1", "2"):
            if stt[f] == "NOT JOINED": out.append(("PROBLEM", f"closet {f}: {g or 'appliance'} {c.lower()} is not joined"))
    out.append(("OK", "VTR-E, VTR-W: no appliance vent or air intake on the roof (all-electric), so no 10 ft rule to keep (IPC 903.5)"))
    if any(p["sy"] == "G" for p in PIPES): out.append(("PROBLEM", "a gas pipe is in the model: the building has no gas service (owner, 14 Dec 2026)"))
    return out


def floor_crossings():
    """ONE list of everything that passes the 1-hr floor between the apartments: [item, where, protection, sheet]. Printed on MB-003 and PB-001."""
    col = "listed intumescent collar (R302.4.1)"
    n_v = sum(1 for r in RISERS if r["sy"] == "V" and r["lvl"] == "1" and r["say"] in ("VS-1", "VS-2", "KV"))
    assert n_v == 3 and any(r["sy"] == "CW" and r["lvl"] == "2" and r["p"] == RB for r in RISERS)
    return [("Drain stack, 2 in. PVC: Apt B's condensate, pan drain (down)", "closets' back corner (exposed)", col, "MB-401"),
            ("Apt B's cold water riser CW-B, 1 in. PEX (up)", "mech. closet, just inside its doors", "listed firestop system for PEX", "PB-102"),
            ("Stacks S-1, S-2 (3 in.) and S-3 (2 in.), PVC", "the two bath pipe chases", col, "PB-203"),
            ("Vent risers VS-1, VS-2 (2 in.), PVC", "the two bath pipe chases", col, "PB-302"),
            ("Kitchen sinks' vent KV (1-1/2 in.), PVC", "tub 2's valve wall", col, "PB-302"),
            ("Apt B's toilet and tub arms", "inside the floor's joists", "above the rated ceiling: they do not pass it", "PB-203"),
            ("Recessed downlights (electrical)", "first-floor ceilings", "rated fixtures or listed covers", "elec."),
            ("No duct, fan or line set crosses it", "bath fans: dropped ceilings", "the rated ceiling runs unbroken above them", "MB-102")]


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
    """Every connection each air handler and water heater needs, and whether the two models join it: [(group, connection, what, {apt: state}, sheets)].
    State: 'joined' = IN PLAN a pipe lands on the appliance's connection and runs unbroken to its own apartment's riser, stack or kit; 'NOT JOINED' = it does not;
    'drawn' = drawn on the closet sheets but not in the model, so not checked; 'elec. set' = left to the electrical set. Heights are not compared here (MB-402 draws them)."""
    fb = box(*mr.FURN["1"]); wh = mr.WH["1"]; out = []
    def reach(sy, f, start, to):                                              # a pipe at 'start' joined through to a riser of that system (or to the point 'to')
        net = joined(sy, f, start)
        if not net: return False
        tg = [to[f]] if isinstance(to, dict) else [to]
        return any(_on(t, a, b) for t in tg for n in net for a, b in zip(n["pts"][:-1], n["pts"][1:]))
    st = lambda fn: {f: ("joined" if fn(f) else "NOT JOINED") for f in ("1", "2")}
    drawn = {"1": "drawn", "2": "drawn"}                                      # drawn on MB-401 / MB-402, with nothing in the model to check it against
    cw_r, cd_r = {"1": RA, "2": RB}, {"1": mr.CD_STACK, "2": mr.CD_STACK}
    def ls_ok(f):                                                             # the line set: starts at the coil, runs unbroken out of the closet and the house, and its length to the condenser is within the limit
        pth = mr.LS_PATH[f]
        return (box(*mr.FURN[f]).distance(Point(pth[0])) < .25 and math.dist(pth[-1], mr.LS_OUT[0]) < .02 and abs(mr.LS_OUT[-1][1] - 5.09) < .02
                and mr.lineset_lengths()[f]["total"] <= mr.LS_LIMIT["length"])
    def hot_ok(f):                                                            # hot: from the heater's nipple, unbroken, as far as a tub and the kitchen sink
        return {"TUB", "KS"} <= {q.get("fx") for q in joined("HW", f, mr.WH_HOT)}
    who = lambda f, a: f"{a}-{f}"
    op = {"1": mr.F1_OPENING, "2": mr.F2_OPENING}
    plen = {"1": box(*mr.FURN["1"]), "2": box(*mr.AH2_PLEN)}
    out.append(("Air handler", "Supply air", "AH-1 down through the floor to the basement plenum; AH-2 up to the attic plenum",
                st(lambda f: plen[f].buffer(.01).contains(box(*op[f]))), "MB-101, 103, 402"))
    out.append(("", "Return air", "AH-1: the box on top (A1-RET and AL-RET's two stacks); AH-2: the 16 in. platform under it (B-RET)", drawn, "MB-401, 402"))
    out.append(("", "Condensate", "1 in. PVC from the coil's drain: trap, cleanout, to the 2 in. stack at the back (no neutralizer: no furnace)",
                st(lambda f: reach("CD", f, mr.F_CD[f], cd_r)), "MB-401, 402; PB-201 to 203"))
    out.append(("", "Refrigerant line set", "3/8 + 3/4 in. from the coil's stubs to its heat pump in the open notch",
                st(ls_ok), "MB-202, 401, 402"))
    out.append(("", "Power and controls", "240 V circuit (EB-008), disconnect at the unit; thermostat cable; float switch", {"1": "elec. set", "2": "elec. set"}, "EB-008, 112, 113"))
    out.append(("Water heater", "Cold water in", "3/4 in. with a shutoff valve, from the riser and the apartment's 1 in. valve just inside the closet's doors", st(lambda f: reach("CW", f, mr.WH_COLD, cw_r)), "MB-401, 402; PB-102, 103"))
    out.append(("", "Hot water out", "3/4 in. to bath 2's pipe chase and on to every fixture", st(hot_ok), "MB-401, 402; PB-102, 103"))
    out.append(("", "Relief valve", "3/4 in. pipe down the tank's north side, ending 6 in. over the pan",
                drawn, "MB-401, 402"))
    out.append(("", "Pan and its drain", f"{mr.PAN_R * 24:.0f} in. pan; 1 in. drain to the 2 in. drain stack at the back", st(lambda f: reach("CD", f, mr.WH_PAN_OUT, cd_r)), "MB-401, 402; PB-201 to 203"))
    out.append(("", "Power", "240 V, 4,500 W, own 30 A 2-pole breaker; WH-1's leak shutoff built in (WH-2: none)", {"1": "elec. set", "2": "elec. set"}, "EB-008, 112, 113"))
    out.append(("", "Flushing", "the tank's hose-thread drain valve: a hose to bath 2's tub (10 ft); the pan's drain is for leaks", drawn, "MB-401, 402"))   # owner, 21 Dec 2026
    return out


if __name__ == "__main__":
    for k, t in checks(): print(k, t)
    for g, c, w, stt, sh in hookups(): print("HOOKUP", (g or "").ljust(16), c.ljust(22), stt["1"].ljust(10), stt["2"])
    print(len(PIPES), "pipes;", ", ".join(f"{k[0]} {k[1]}: {v:.0f} ft" for k, v in sorted(takeoff("B", ("CW", "HW", "SAN", "V", "G", "CD")).items())))
