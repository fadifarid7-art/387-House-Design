"""Wall and ceiling devices for the panorama tour, read from the electrical and mechanical sets -> ../walk3d/devices_<bid>.json

    python3 export_devices.py          # 441 (b441_ed, b441_mr) and 390 (b390_e, b390_mr)

One list per tour level: {k, p:[x,y], n:[nx,ny]} plus w/hgt (ft) for grilles. Kinds:
  R duplex receptacle, G GFCI receptacle (counters, baths), S switch (gang), T thermostat, SD smoke detector,
  DATA data jack, NET network plate, DB door chime, FAN bath fan/light grille (ceiling),
  REG supply register on a wall (top 6 in. below the ceiling), REGL low wall register (6 in. up), REGF floor register, REGC ceiling register,
  RETH return grille high (over the doors), RETL return grille low.
The sets' frame is the tour's frame (+x west, +y south, feet), so positions are used as drawn.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def r3(v): return [round(float(v[0]), 3), round(float(v[1]), 3)]


# Tour QC: switches on the latch side of their doors (the E sets still show the old spots on the flats; the basement's are the E set's own)
SW_441 = {("1", (12.4, 16.4)): [12.4, 19.65], ("2", (12.4, 16.4)): [12.4, 19.65]}      # Bedroom 1: the door is now hinged on its north jamb (19.65: the plate clears the 2-1/4 in. casing at the 19.3 jamb)


def export_441():
    import b441_ed as ed
    import b441_mr as mr
    if not any(ed.DEV.values()): ed.build()
    L = mr.layout()
    out = []
    for fl in ("B", "1", "2"):
        ds = []
        for x in ed.DEV[fl]:
            k = x["k"]
            if x.get("tag") == "DH": continue                                    # DH-1's receptacle: on the joist beside the hung unit, drawn with it (not a wall device)
            if k in ("R", "G", "S", "T", "SD", "DATA", "NET", "DB"):
                d = dict(k=k, p=r3(x["p"]), n=r3(x["n"]), room=x.get("room", ""))
                if x.get("z"): d["z"] = round(float(x["z"]), 3)                          # a device at its own height (baths' over the vanity top, the closet's)
                if k == "R" and x.get("tag") == "GFCI" and x.get("z"): d["k"] = "G"     # the baths': GFCI receptacles over the vanity top
                if k == "S": d["gang"] = int(x.get("gang", 1))
                d["p"] = SW_441.get((fl, tuple(d["p"])), d["p"]) if k == "S" else d["p"]
                ds.append(d)
        for f in L["fans"]:
            if f["fl"] == fl: ds.append(dict(k="FAN", p=r3(f["p"]), n=[0, 0], room=f["room"]))
        for r in L["regs"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in r["g"].split("x")]
            if r.get("low"): ds.append(dict(k="REGL", p=r3(r["wface"]), n=r3(r["wn"]), w=max(a, b), hgt=min(a, b), room=r["room"]))     # a low wall register over its floor boot
            elif r["kind"] == "floor": ds.append(dict(k="REGF", p=r3(r["p"]), n=[0, 0], ax=r.get("ax", "y"), w=max(a, b), hgt=min(a, b), room=r["room"]))
            elif r["kind"] == "ceil": ds.append(dict(k="REGC", p=r3(r["p"]), n=[0, 0], ax=r.get("ax", "y"), w=max(a, b), hgt=min(a, b), room=r["room"]))
            else: ds.append(dict(k="REG", p=r3(r["p"]), n=r3(r["n"]), w=a, hgt=b, room=r["room"]))
        for r in L["rets"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in str(r.get("size", "24x12")).split("x")]
            ds.append(dict(k="RETH" if r["kind"] == "over" or r.get("high") else "RETL", p=r3(r["p"]), n=r3(r["n"]), w=a, hgt=b, room=r["room"]))
        out.append(ds)
    return out


# owner, 11 Dec 2026: the Apt C pantry closet goes. The E and M sets now carry it (20 Dec 2026): the kitchen's ceiling register (b390_mr.CEIL_REG,
# exported as REGC below) and the north-run counter's GFCI receptacles (b390_e, 2 ft rule), so the tour's own overrides are gone.
MOVE_390 = {}
DROP_390 = set()
ADD_390 = {}


def export_390():
    """build390's frame is x north, y west; the tour's is u = y (west), v = 31 - x (south): a pure rotation, as export3d_390."""
    import b390_e as E
    import b390_mr as mr
    P = lambda x, y: [round(float(y), 3), round(31.0 - float(x), 3)]
    N = lambda n: [round(float(n[1]), 3), round(-float(n[0]), 3)]
    out = []
    for fl in (3, 4, 5, 6):
        D = E.level_devices(fl); D = D if isinstance(D, list) else D[0]
        ds = []
        for x in D:
            k = {"R": "R", "G": "G", "S": "S", "T": "DATA", "SC": "SD"}.get(x["k"])          # 390: T is a data / TV outlet; its thermostats are not in the E set
            if not k: continue
            d = dict(k=k, p=P(x["x"], x["y"]), n=[0, 0] if k == "SD" else N(x["n"]), room=str(x.get("room", "")))
            if k == "S": d["gang"] = len(x["gang"]) if isinstance(x.get("gang"), (list, tuple)) else int(x.get("gang", 1))
            ds.append(d)
        for tab in (mr.TSTAT, mr.TSTAT2):                                                 # the M set's thermostats (owner, 6 Dec 2026: every apartment shows its own)
            if fl in tab:
                tx, ty, tn = tab[fl]; ds.append(dict(k="T", p=P(tx, ty), n=N(tn), room="thermostat"))
        L = mr.layout(5 if fl == 6 else fl)
        for r in L["regs"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in r["g"].split("x")]
            if r.get("floor") or r["kind"] == "floor":
                u = N(r.get("u", (0, 1)))
                ds.append(dict(k="REGF", p=P(*r["p"]), n=[0, 0], ax="x" if abs(u[0]) > abs(u[1]) else "y", w=max(a, b), hgt=min(a, b), room=str(r["room"])))
            elif r["kind"] == "ceil":                                                     # ceiling register (b390_mr.CEIL_REG): long side along u
                u = N(r.get("u", (0, 1)))
                ds.append(dict(k="REGC", p=P(*r["p"]), n=[0, 0], ax="x" if abs(u[0]) > abs(u[1]) else "y", w=max(a, b), hgt=min(a, b), room=str(r["room"])))
            else: ds.append(dict(k="REG", p=P(*r["p"]), n=N(r["n"]), w=a, hgt=b, room=str(r["room"])))
        for r in L["rets"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in str(r.get("size", "14x20")).split("x")]
            ds.append(dict(k="RETH" if r.get("high") else "RETL", p=P(*r["p"]), n=N(r["n"]), w=a, hgt=b, room=str(r["room"])))
        for r in L["exh"]:
            if r["fl"] == fl: ds.append(dict(k="FAN", p=P(*r["a"]), n=[0, 0], room=str(r["room"])))
        for d in ds:                                                                      # tour moves (the M / E sets follow in the next 390 round)
            mv = MOVE_390.get((fl, d["k"], tuple(d["p"])))
            if mv: d["p"], d["n"] = mv
        ds = [d for d in ds if (fl, d["k"], tuple(d["p"])) not in DROP_390] + [dict(d) for d in ADD_390.get(fl, [])]
        out.append(ds)
    return out


def main(only=None):
    from collections import Counter
    for bid, fn in (("441", export_441), ("390", export_390)):
        if only and bid != only: continue
        levels = fn()
        path = os.path.join(HERE, "..", "walk3d", "devices_%s.json" % bid)
        json.dump(dict(id=bid, levels=levels), open(path, "w"), separators=(",", ":"))
        for i, ds in enumerate(levels): print(bid, "level", i, dict(Counter(d["k"] for d in ds)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)          # python3 export_devices.py 441: that building only
