"""Mechanical, plumbing and electrical equipment for the panorama tour, drawn at the sizes of equipment.py (the M / P / E schedules).

Called by pano_furnish.build_fixtures for every fixture that carries an `eq` dict. Local frame (blender_scene.orient): x across the
front, y from the front (0) to the back, z up, feet. Every piece stands inside its fixture box; pipes and ducts rise to the ceiling.
"""
import math

from blender_scene import orient

PIPE = dict(pvc2=0.099, pvc3=0.146, cu=0.045, gas=0.044)      # outside radii, ft: 2 in. / 3 in. PVC, 3/4 in. copper, 1/2 in. black steel


def _side_free(C, M, x, y, z=1.0):
    """Is the local point (x, y) free floor (not a wall, inside)? M: the local-to-world matrix."""
    import numpy as np
    p = M @ np.array([x, y, z, 1.0])
    return C.inside(p[0], p[1]) and not C.is_wall(p[0], p[1], 0.04)


def valve(B, x, y, z, ax, handle):
    """A quarter-turn ball valve on a pipe running along axis ax ('x' or 'z'): brass body, lever handle."""
    if ax == "z": B.cyl("brass", x, y, z - 0.09, z + 0.09, 0.06, seg=12)
    else: B.tube("brass", [(x - 0.09, y, z), (x + 0.09, y, z)], 0.06, 12)
    B.rbox(handle, x - 0.02, y - 0.26, z + 0.05, x + 0.02, y - 0.02, z + 0.08, r=0.008)


def furnace(B, lv, C, f, e):
    x0, y0, x1, y1 = f["box"]
    M, w, d = orient(f["box"], e.get("front") or "y-")
    zc = C.ceil_z((x0 + x1) / 2, (y0 + y1) / 2)
    W, D, H = min(e["W"], w), min(e["D"], d), e["H"]
    ox, oy = (w - W) / 2, (d - D) / 2
    coil, plat = e.get("coil") or 2.0, e.get("plat") or 0.0
    B.push(M)
    X0, X1, Y0, Y1 = ox, ox + W, oy, oy + D

    def cabinet(z0, louvres=True):
        B.rbox("furncab", X0, Y0, z0, X1, Y1, z0 + H, r=0.012)
        zm = z0 + H * 0.47
        B.rbox("furncab", X0 + 0.02, Y0 - 0.012, z0 + 0.04, X1 - 0.02, Y0 + 0.01, zm - 0.012, r=0.006)      # blower door
        B.rbox("furncab", X0 + 0.02, Y0 - 0.012, zm + 0.012, X1 - 0.02, Y0 + 0.01, z0 + H - 0.04, r=0.006)  # burner door
        B.rbox("black", X0 + 0.03, Y0 - 0.006, zm - 0.012, X1 - 0.03, Y0 + 0.002, zm + 0.012, r=0.002)
        if louvres:
            for k in range(6):                                  # louvres at the top and the bottom of the burner door
                zz = z0 + H - 0.16 - k * 0.045
                B.rbox("black", X0 + 0.12, Y0 - 0.016, zz, X1 - 0.12, Y0 - 0.008, zz + 0.018, r=0.003)
        B.rbox("white", X0 + W / 2 - 0.16, Y0 - 0.016, zm + 0.25, X0 + W / 2 + 0.16, Y0 - 0.01, zm + 0.45, r=0.004)   # rating label
        B.rbox("blackgloss", X0 + W / 2 - 0.03, Y0 - 0.02, z0 + 0.55, X0 + W / 2 + 0.03, Y0 - 0.01, z0 + 0.6, r=0.004)  # status light window

    def coil_case(z0):
        B.rbox("furncab", X0, Y0, z0, X1, Y1, z0 + coil, r=0.012)
        B.rbox("furncab", X0 + 0.03, Y0 - 0.01, z0 + 0.05, X1 - 0.03, Y0 + 0.01, z0 + coil - 0.05, r=0.006)        # access panel
        for sx in (X0 + 0.07, X1 - 0.07):
            for sz in (z0 + 0.1, z0 + coil - 0.1): B.cyl("steel", sx, Y0 - 0.012, sz - 0.01, sz + 0.01, 0.012, seg=8)
        # condensate: the primary drain out of the pan at the front, a trap, and down the front corner to the floor (the drain line)
        dx = X0 + 0.12; dz = z0 + 0.12
        B.tube("pvc", [(dx, Y0 + 0.02, dz), (dx, Y0 - 0.16, dz), (dx, Y0 - 0.16, dz - 0.25), (dx + 0.12, Y0 - 0.16, dz - 0.25),
                       (dx + 0.12, Y0 - 0.16, dz - 0.05)], 0.05, 10)
        B.tube("pvc", [(dx + 0.12, Y0 - 0.16, dz - 0.12), (dx + 0.12, Y0 - 0.16, 0.05)], 0.05, 10)
        B.rbox("redh", X1 - 0.18, Y0 - 0.03, z0 + 0.1, X1 - 0.08, Y0 - 0.005, z0 + 0.16, r=0.004)                  # float switch on the pan

    def plenum(z0, z1, mat="galv"):
        if z1 - z0 < 0.08: return
        B.rbox(mat, X0 + 0.02, Y0 + 0.02, z0, X1 - 0.02, Y1 - 0.02, z1, r=0.006)
        k = 1
        while z0 + k * 0.6 < z1 - 0.1:                                                      # sheet seams
            zz = z0 + k * 0.6; B.rbox(mat, X0 + 0.01, Y0 + 0.01, zz, X1 - 0.01, Y1 - 0.01, zz + 0.03, r=0.004); k += 1

    if e.get("flow") == "down":                         # 441 F-1: coil on the floor (over the opening down to the plenum), furnace on it, return on top
        coil_case(0.0)
        cabinet(coil)
        zr = coil + H
        plenum(zr, zc, "galv")
        B.rbox("steeld", X0 - 0.01, Y0 - 0.02, zr + 0.05, X1 + 0.01, Y0 + 0.02, zr + 0.14, r=0.004)             # filter slot, 1 in. media filter door
        top = zr
    else:
        if plat > 0:                                    # return platform: the return drop comes in from the wall behind
            mat = "whitesat" if e.get("bid") == "441" else "galv"
            B.rbox(mat, X0 - 0.03, Y0, 0.0, X1 + 0.03, Y1, plat, r=0.008)
            if e.get("bid") == "441":                   # B-RET: the return grille in the platform's face
                B.rbox("whitesat", X0 + 0.05, Y0 - 0.02, 0.18, X1 - 0.05, Y0 + 0.005, plat - 0.12, r=0.006)
                for k in range(int((W - 0.2) / 0.06)):
                    xx = X0 + 0.1 + k * 0.06; B.rbox("black", xx, Y0 - 0.024, 0.22, xx + 0.02, Y0 - 0.012, plat - 0.16, r=0.002)
            else:
                B.rbox("galv", X0 + 0.1, Y1 - 0.02, 0.15, X1 - 0.1, Y1 + 0.02, plat - 0.1, r=0.004)              # the collar to the drop
            B.rbox("steeld", X0 - 0.035, Y0 - 0.02, plat - 0.1, X1 + 0.035, Y0 + 0.02, plat - 0.02, r=0.004)    # filter slot
        cabinet(plat)
        coil_case(plat + H)
        top = plat + H + coil
        plenum(top, zc)
    # vents and gas on the side with floor beside it (3 in. clearance is kept there)
    side = 1 if _side_free(C, M, X1 + 0.15, Y0 + D / 2) else -1
    sx = X1 + 0.11 if side > 0 else X0 - 0.11
    zt = (plat if e.get("flow") != "down" else coil) + H * 0.72
    for yy in (Y0 + D * 0.35, Y0 + D * 0.62):           # 2 in. PVC exhaust and intake, out of the cabinet's side and up to the ceiling
        B.tube("pvc", [(sx - 0.1 * side, yy, zt), (sx, yy, zt), (sx, yy, zc)], PIPE["pvc2"], 12)
        B.cyl("pvc", sx, yy, zt + 0.3, zt + 0.42, PIPE["pvc2"] + 0.015, seg=14)
    gx = X0 - 0.09 if side > 0 else X1 + 0.09           # gas: down the other side, drip leg, shutoff, into the burner compartment
    gz = (plat if e.get("flow") != "down" else coil) + H * 0.62
    B.tube("black", [(gx, Y0 + 0.25, zc), (gx, Y0 + 0.25, gz - 0.3)], PIPE["gas"], 10)
    B.cyl("black", gx, Y0 + 0.25, gz - 0.38, gz - 0.3, PIPE["gas"] + 0.01, seg=10)
    B.tube("black", [(gx, Y0 + 0.25, gz), (gx + 0.12 * side, Y0 + 0.25, gz)], PIPE["gas"], 10)
    valve(B, gx, Y0 + 0.25, gz + 0.35, "z", "yellow")
    B.rbox("steel", (X1 if side < 0 else X0 - 0.06) + (0.0 if side < 0 else 0.0), Y0 + D * 0.2, zt + 0.55,
           (X1 + 0.06 if side < 0 else X0), Y0 + D * 0.2 + 0.25, zt + 0.9, r=0.006)        # service switch box on the cabinet
    B.pop()


def water_heater(B, lv, C, f, e):
    x0, y0, x1, y1 = f["box"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    M, w, d = orient(f["box"], e.get("front") or "y-")
    zc = C.ceil_z(cx, cy)
    R, PR, st, top = e["tank"] / 2, e["W"] / 2, e["stand"], e["top"]
    bl = e["blower"]
    B.push(M)
    c = (w / 2, d / 2)
    # pan (24 in.), drain stub to the back; leak sensor puck
    B.lathe("whitesat", [(0.0, 0.0), (PR, 0.0), (PR, 0.2), (PR - 0.03, 0.2), (PR - 0.03, 0.025), (0.0, 0.025)], c[0], c[1], 40)
    B.tube("pvc", [(c[0] + PR * 0.7, c[1] + PR * 0.7, 0.08), (c[0] + PR * 0.82, c[1] + PR * 0.82, 0.08)], 0.06, 10)
    B.cyl("blackgloss", c[0] - PR * 0.55, c[1] - PR * 0.3, 0.025, 0.06, 0.07, seg=12)
    # stand: a steel platform on four legs
    B.rbox("metal", c[0] - R * 0.78, c[1] - R * 0.78, st - 0.06, c[0] + R * 0.78, c[1] + R * 0.78, st, r=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1): B.rbox("metal", c[0] + sx * R * 0.7 - 0.05, c[1] + sy * R * 0.7 - 0.05, 0.025, c[0] + sx * R * 0.7 + 0.05, c[1] + sy * R * 0.7 + 0.05, st - 0.06, r=0.006)
    # tank: jacket, top cap
    B.lathe("whitesat", [(0.0, st), (R - 0.04, st), (R, st + 0.06), (R, top - 0.12), (R - 0.05, top - 0.02), (R * 0.8, top), (0.0, top)], c[0], c[1], 48, smooth=True)
    B.lathe("metal", [(R + 0.004, st + 0.02), (R + 0.004, st + 0.16)], c[0], c[1], 48)                               # base trim band
    # gas control valve and burner cover at the front, labels
    B.rbox("blackgloss", c[0] - 0.17, c[1] - R - 0.15, 0.9, c[0] + 0.17, c[1] - R + 0.08, 1.32, r=0.02)
    B.rbox("redh", c[0] - 0.04, c[1] - R - 0.16, 1.18, c[0] + 0.04, c[1] - R - 0.145, 1.24, r=0.006)
    B.rbox("metal", c[0] - 0.24, c[1] - R - 0.02, st + 0.08, c[0] + 0.24, c[1] - R + 0.06, st + 0.36, r=0.01)
    B.rbox("white", c[0] - 0.22, c[1] - R - 0.012, 2.6, c[0] + 0.22, c[1] - R + 0.03, 3.25, r=0.004)
    # power-vent blower on top, 3 in. PVC exhaust and intake to the ceiling
    bx, by, bz = bl
    B.rbox("steeld", c[0] - bx / 2, c[1] - by / 2, top, c[0] + bx / 2, c[1] + by / 2, top + bz, r=0.02)
    B.rbox("black", c[0] - bx / 2 - 0.004, c[1] - by / 2 + 0.05, top + 0.12, c[0] - bx / 2 + 0.01, c[1] + by / 2 - 0.05, top + bz - 0.1, r=0.004)
    ex = (c[0] + bx / 2 + 0.12, c[1])
    B.tube("pvc", [(c[0] + bx / 2 - 0.05, c[1], top + bz * 0.55), (ex[0], ex[1], top + bz * 0.55), (ex[0], ex[1], zc)], PIPE["pvc3"], 14)
    ix = (c[0] - R * 0.55, c[1] - R * 0.1)
    B.tube("pvc", [(ix[0], ix[1], top - 0.05), (ix[0], ix[1], zc)], PIPE["pvc3"], 14)
    # cold (with its shutoff, the leak shutoff valve and the expansion tank) and hot, copper, up to the ceiling
    cw, hw = (c[0] + R * 0.45, c[1] - R * 0.35), (c[0] - R * 0.45, c[1] - R * 0.35)
    for p in (cw, hw):
        B.cyl("brass", p[0], p[1], top - 0.02, top + 0.12, 0.06, seg=12)
        B.tube("copper", [(p[0], p[1], top + 0.1), (p[0], p[1], zc)], PIPE["cu"], 10)
    zv = min(top + 0.95, zc - 0.5)
    valve(B, cw[0], cw[1], zv, "z", "redh")
    B.rbox("black", cw[0] - 0.07, cw[1] - 0.07, zv - 0.45, cw[0] + 0.07, cw[1] + 0.07, zv - 0.25, r=0.01)              # the leak shutoff's motor valve
    ez1 = zc - 0.12; ez0 = max(zv + 0.15, ez1 - 1.05)                                                                       # 2 gal expansion tank, beside the cold
    et = (c[0], c[1] + R * 0.6)                                                                                             # over the tank's back, clear of the vents
    B.tube("copper", [(cw[0], cw[1], ez0 + 0.2), (et[0], et[1], ez0 + 0.2)], PIPE["cu"] * 0.8, 10)
    if ez1 - ez0 > 0.5:
        B.lathe("expblue", [(0.0, ez0 + 0.1), (0.25, ez0 + 0.18), (0.33, ez0 + 0.35), (0.33, ez1 - 0.2), (0.25, ez1 - 0.05), (0.0, ez1)], et[0], et[1], 28, smooth=True)
    # T&P relief valve on the side near the top, its discharge pipe down to 6 in. over the pan
    tp = (c[0] + R + 0.02, c[1] - 0.1)
    B.tube("brass", [(c[0] + R - 0.05, tp[1], top - 0.55), (tp[0] + 0.12, tp[1], top - 0.55)], 0.055, 10)
    B.rbox("brass", tp[0] + 0.05, tp[1] - 0.05, top - 0.5, tp[0] + 0.15, tp[1] + 0.05, top - 0.35, r=0.01)
    B.tube("copper", [(tp[0] + 0.16, tp[1], top - 0.55), (tp[0] + 0.22, tp[1], top - 0.6), (tp[0] + 0.22, tp[1], 0.7)], PIPE["cu"], 10)
    # gas: down the front-left corner, drip leg, shutoff, flex to the control
    gx, gy = c[0] - R - 0.12, c[1] - R * 0.35
    B.tube("black", [(gx, gy, zc), (gx, gy, 1.2)], PIPE["gas"], 10)
    B.cyl("black", gx, gy, 0.85, 1.2, PIPE["gas"] + 0.01, seg=10)
    valve(B, gx, gy, 1.75, "z", "yellow")
    B.tube("steel", [(gx, gy, 1.3), (gx + 0.12, gy - 0.12, 1.15), (c[0] - 0.17, c[1] - R - 0.05, 1.1)], 0.03, 8)
    B.pop()


def stacked_wd(B, lv, C, f, e, laundry_machine):
    from pano_geom import T
    M, w, d = orient(f["box"], e.get("front") or "y-")
    W, D = min(e["W"], w), min(e["D"], d); hh = e["H"] / 2
    ox, oy = (w - W) / 2, (d - D) / 2
    B.push(M)
    B.push(T(ox, oy, 0)); laundry_machine(B, W, D, hh - 0.01); B.pop()                 # washer below
    B.push(T(ox, oy, hh)); laundry_machine(B, W, D, hh - 0.01); B.pop()                # dryer above, on the stacking kit
    B.rbox("metal", ox + 0.02, oy + 0.1, hh - 0.012, ox + W - 0.02, oy + D - 0.05, hh + 0.012, r=0.004)
    B.pop()


def dehumidifier(B, lv, C, f, e):
    """DH-1 hung in a joist bay (owner, 6 Dec 2026): the 12 in. width between the joists, its top 1/2 in. under the subfloor, so it hangs only 4 in. below
    the joists. Intake grille and filter door on the north end, a 6 in. discharge collar on the south end into the side of the trunk, an exposed
    3/4 in. PVC condensate line from the north end down the north wall to an air gap over FD-B."""
    import pano_exposed as PX
    x0, y0, x1, y1 = f["box"]; cx = (x0 + x1) / 2
    W, D, H = e["W"], e["D"], e["H"]; h = lv["h"]
    ztop = h + PX.JOIST_D - 0.04; zb = ztop - H
    yn, ys = y0, y0 + D
    B.rbox("whitesat", cx - W / 2, yn, zb, cx + W / 2, ys, ztop, r=0.03, seg=2)
    for k in range(7):                                                                                          # intake grille on the north end
        zz = zb + 0.18 + k * 0.12
        B.rbox("black", cx - W / 2 + 0.14, yn - 0.006, zz, cx + W / 2 - 0.14, yn + 0.004, zz + 0.035, r=0.004)
    B.rbox("blackgloss", cx + 0.2, yn - 0.004, zb + 0.04, cx + 0.4, yn + 0.006, zb + 0.14, r=0.006)             # control panel
    B.rbox("redh", cx - 0.38, yn - 0.01, zb + 0.05, cx - 0.30, yn + 0.004, zb + 0.10, r=0.004)                  # float switch
    for yy in (yn + 0.55, ys - 0.55):                                                                           # galvanized straps under the unit, up the joists' faces
        B.rbox("galv", cx - 0.62, yy, zb - 0.02, cx + 0.62, yy + 0.1, zb + 0.004, r=0.003)
        for sx in (-1, 1): B.rbox("galv", cx + sx * 0.603 - (0.012 if sx > 0 else 0.0), yy, zb - 0.02, cx + sx * 0.603 + (0.0 if sx > 0 else 0.012), yy + 0.1, ztop - 0.1, r=0.002)
    zc = zb + 0.38                                                                                              # discharge: a 6 in. collar into the trunk's north face
    yt = PX.TRUNK_Y - PX.TRUNK_W / 2
    B.tube("galv", [(cx, ys - 0.02, zc), (cx, yt + 0.03, zc)], 0.25, 24)
    B.tube("galv", [(cx, ys + 0.0, zc), (cx, ys + 0.02, zc)], 0.285, 24)
    dr = 0.045                                                                                                  # condensate: 3/4 in. PVC, sloped to the wall, down it, ending over FD-B
    wall = 14.84
    pts = [(cx, yn - 0.01, zb + 0.12), (cx, yn - 0.2, zb + 0.10), (cx, wall + 0.2, zb + 0.04), (cx, wall + 0.02, zb + 0.0), (cx, wall, zb - 0.06),
           (cx, wall, 0.75), (cx, wall + 0.03, 0.62), (cx, wall + 0.16, 0.52), (cx, wall + 0.3, 0.46)]
    B.tube("pvc", pts, dr, 10)
    for zz in (2.2, 4.4, 6.3): B.rbox("metal", cx - 0.07, wall - 0.07, zz, cx + 0.07, wall - 0.02, zz + 0.05, r=0.004)   # pipe clips


def floor_drain(B, lv, C, f, e):
    x0, y0, x1, y1 = f["box"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    B.lathe("steel", [(0.0, 0.004), (0.25, 0.004), (0.26, 0.0)], cx, cy, 28)
    for k in range(-3, 4): B.rbox("black", cx - 0.17, cy + k * 0.05 - 0.012, 0.0, cx + 0.17, cy + k * 0.05 + 0.012, 0.006, r=0.002)


def panel(B, lv, C, f, e, OPP):
    """A flush load center: trim and door 2 in. bigger than the box, top 6 ft up; latch and directory."""
    x0, y0, x1, y1 = f["box"]; bk = f.get("back")
    vx = (x1 - x0) < (y1 - y0)
    nrm = OPP.get(bk or ("x-" if vx else "y-"))
    tw, th = e["W"] + 2 / 12, e["H"] + 2 / 12
    zt = 6.0; zb = zt - th
    if vx:
        s = 1 if nrm == "x+" else -1; c = (y0 + y1) / 2
        B.rbox("panel", x0 - (0.02 if s > 0 else 0.06), c - tw / 2, zb, x0 + (0.06 if s > 0 else 0.02), c + tw / 2, zt, r=0.012)
        B.rbox("panel", x0 + s * 0.06 - 0.006, c - tw / 2 + 0.06, zb + 0.06, x0 + s * 0.06 + 0.006, c + tw / 2 - 0.06, zt - 0.06, r=0.004)
        B.rbox("black", x0 + s * 0.075 - 0.01, c + tw / 2 - 0.14, zb + th / 2 - 0.08, x0 + s * 0.075 + 0.01, c + tw / 2 - 0.1, zb + th / 2 + 0.08, r=0.004)
        B.rbox("white", x0 + s * 0.068 - 0.004, c - 0.25, zt - 0.5, x0 + s * 0.068 + 0.004, c + 0.15, zt - 0.2, r=0.002)
    else:
        s = 1 if nrm == "y+" else -1; c = (x0 + x1) / 2
        B.rbox("panel", c - tw / 2, y0 - (0.02 if s > 0 else 0.06), zb, c + tw / 2, y0 + (0.06 if s > 0 else 0.02), zt, r=0.012)
        B.rbox("panel", c - tw / 2 + 0.06, y0 + s * 0.06 - 0.006, zb + 0.06, c + tw / 2 - 0.06, y0 + s * 0.06 + 0.006, zt - 0.06, r=0.004)
        B.rbox("black", c + tw / 2 - 0.14, y0 + s * 0.075 - 0.01, zb + th / 2 - 0.08, c + tw / 2 - 0.1, y0 + s * 0.075 + 0.01, zb + th / 2 + 0.08, r=0.004)
        B.rbox("white", c - 0.25, y0 + s * 0.068 - 0.004, zt - 0.5, c + 0.15, y0 + s * 0.068 + 0.004, zt - 0.2, r=0.002)


def build(B, lv, C, f, laundry_machine, OPP):
    """Draw one piece of equipment from its eq row; returns False when the kind is not handled here."""
    e = dict(f["eq"]); e.setdefault("bid", lv.get("bid"))
    k = e["kind"]
    if k == "furnace": furnace(B, lv, C, f, e)
    elif k == "wh": water_heater(B, lv, C, f, e)
    elif k == "wdstack": stacked_wd(B, lv, C, f, e, laundry_machine)
    elif k == "dh": dehumidifier(B, lv, C, f, e)
    elif k == "fd": floor_drain(B, lv, C, f, e)
    elif k == "panel": panel(B, lv, C, f, e, OPP)
    else: return False
    return True
