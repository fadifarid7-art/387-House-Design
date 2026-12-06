"""Wall and ceiling devices for the panorama tour, read from the electrical and mechanical sets -> ../walk3d/devices_<bid>.json

    python3 export_devices.py          # 441 (b441_ed devices, b441_mr registers / returns / thermostats / bath fans)

One list per tour level: {k, p:[x,y], n:[nx,ny]} plus w/hgt (ft) for grilles. Kinds:
  R duplex receptacle, G GFCI receptacle (counters, baths), S switch (gang), T thermostat, SD smoke detector,
  DATA data jack, NET network plate, DB door chime, FAN bath fan/light grille (ceiling),
  REG supply register on a wall (top 6 in. below the ceiling), REGF floor register, REGC ceiling register,
  RETH return grille high (over the doors), RETL return grille low.
The sets' frame is the tour's frame (+x west, +y south, feet), so positions are used as drawn.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def r3(v): return [round(float(v[0]), 3), round(float(v[1]), 3)]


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
            if k in ("R", "G", "S", "T", "SD", "DATA", "NET", "DB"):
                d = dict(k=k, p=r3(x["p"]), n=r3(x["n"]), room=x.get("room", ""))
                if k == "S": d["gang"] = int(x.get("gang", 1))
                ds.append(d)
        for f in L["fans"]:
            if f["fl"] == fl: ds.append(dict(k="FAN", p=r3(f["p"]), n=[0, 0], room=f["room"]))
        for r in L["regs"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in r["g"].split("x")]
            if r["kind"] == "floor": ds.append(dict(k="REGF", p=r3(r["p"]), n=[0, 0], ax=r.get("ax", "y"), w=max(a, b), hgt=min(a, b), room=r["room"]))
            elif r["kind"] == "ceil": ds.append(dict(k="REGC", p=r3(r["p"]), n=[0, 0], ax=r.get("ax", "y"), w=max(a, b), hgt=min(a, b), room=r["room"]))
            else: ds.append(dict(k="REG", p=r3(r["p"]), n=r3(r["n"]), w=a, hgt=b, room=r["room"]))
        for r in L["rets"]:
            if r["fl"] != fl: continue
            a, b = [int(v) / 12 for v in str(r.get("size", "24x12")).split("x")]
            ds.append(dict(k="RETH" if r["kind"] == "over" else "RETL", p=r3(r["p"]), n=r3(r["n"]), w=a, hgt=b, room=r["room"]))
        out.append(ds)
    return out


def main():
    levels = export_441()
    path = os.path.join(HERE, "..", "walk3d", "devices_441.json")
    json.dump(dict(id="441", levels=levels), open(path, "w"), separators=(",", ":"))
    from collections import Counter
    for i, ds in enumerate(levels): print("441 level", i, dict(Counter(d["k"] for d in ds)))


if __name__ == "__main__":
    main()
