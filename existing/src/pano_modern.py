"""Contemporary furniture for the panorama tour: low-profile sofa, sculptural round and slab tables, slatted media console,
upholstered platform bed, slab-front chests and nightstands, black-steel desk, modern table lamps.

Every builder works in the item's own frame like pano_furnish: local x = width, local y = depth measured from the FRONT (the side that
faces the room), z up, feet. Each stays inside its (w, d) footprint and stands on the floor (legs and plinths reach z = 0), so the
layouts, door swings and the contact audit are unchanged; only the forms differ. pano_furnish calls these from furn_item / bed.
"""
import math
import numpy as np
from pano_geom import T, Rz, Rx


def _pf():
    import pano_furnish
    return pano_furnish


# ------------------------------------------------------------------------------------------------------------ small parts
def leg(B, mat, x, y, z0, z1, r0=0.028, r1=0.04, splay=(0.0, 0.0)):
    """A slim tapered round leg, thicker at the top, optionally splayed outward at the foot."""
    B.tube(mat, [(x + splay[0], y + splay[1], z0), (x, y, z1)], [r0, r1], 14)


def slot(B, x0, x1, z, y=0.0, h=0.012, mat="black"):
    """A dark reveal line on a front (the gap between two drawer or door faces)."""
    B.rbox(mat, x0, y - 0.004, z, x1, y + 0.008, z + h, r=0.002)


# ------------------------------------------------------------------------------------------------------------ seating
def sofa(B, w, d, mat="fabsand", accent=("fab3", "fab4")):
    """Low-profile track-arm sofa: 7 in. wooden tapered legs, crisp thin arms, a tight back, deep loose seat cushions, a leaning back
    cushion per seat, two throw pillows."""
    pf = _pf()
    lh = 0.5
    for (u, v, sx, sy) in ((0.34, 0.34, -0.05, -0.05), (w - 0.34, 0.34, 0.05, -0.05), (0.34, d - 0.34, -0.05, 0.05), (w - 0.34, d - 0.34, 0.05, 0.05)):
        leg(B, "woodl", u, v, 0, lh + 0.02, 0.026, 0.042, (sx, sy))
    aw = 0.36 if w < 5.2 else 0.42
    B.rbox(mat, 0.0, 0.02, lh, w, d, lh + 0.52, r=0.05, seg=2)                                  # the frame under the cushions
    B.rbox(mat, 0.0, 0.02, lh + 0.3, aw, d, 2.05, r=0.06, seg=2)                                # track arms, flat on top
    B.rbox(mat, w - aw, 0.02, lh + 0.3, w, d, 2.05, r=0.06, seg=2)
    B.rbox(mat, aw - 0.04, d - 0.52, lh + 0.3, w - aw + 0.04, d, 2.62, r=0.07, seg=2)           # the back
    n = 3 if w > 6.2 else (2 if w > 4.4 else 1); q = (w - 2 * aw) / n
    for i in range(n):
        x0 = aw + i * q + 0.012; x1 = aw + (i + 1) * q - 0.012
        B.rbox(mat, x0, 0.0, lh + 0.5, x1, d - 0.5, lh + 1.0, r=0.08, seg=3, sub=8, puff=0.05)  # the loose seat cushion, 6 in. thick
        B.push(T((x0 + x1) / 2, d - 0.52, lh + 0.98) @ Rx(-0.2))
        B.rbox(mat, -(x1 - x0) / 2 + 0.01, -0.38, 0.0, (x1 - x0) / 2 - 0.01, 0.0, 1.12, r=0.1, seg=3, sub=8, puff=0.04)   # the back cushion
        B.pop()
    # throw pillows stand on the seat cushions and lean on the back cushions (whose front face is known from the pivot and the lean above)
    z_seat = lh + 1.02; fy = d - 0.52 - 0.372; fs = 0.2
    if n >= 2:
        pf.lean_pillow(B, accent[0], 1.3, 1.3, 0.36, 0.14, aw + 0.62, z_seat, fy, fs, 1.22, 0.14)
        pf.lean_pillow(B, accent[1], 1.2, 1.2, 0.34, 0.12, w - aw - 0.6, z_seat, fy, fs, 1.2, -0.12)
        pf.lean_pillow(B, "boucle", 1.0, 1.0, 0.3, 0.1, w - aw - 1.7, z_seat, fy, fs, 1.28, 0.08)
    else:
        pf.lean_pillow(B, accent[0], 1.25, 1.0, 0.32, 0.12, w / 2, z_seat, fy, fs, 1.22, 0.0)


def chair(B, w, d, mat="fabsand"):
    """Modern dining / desk chair: a padded seat and a curved, wide upholstered back on four slim tapered black legs."""
    for (u, v, sx, sy) in ((0.1, 0.1, -0.03, -0.03), (w - 0.1, 0.1, 0.03, -0.03), (0.1, d - 0.12, -0.03, 0.03), (w - 0.1, d - 0.12, 0.03, 0.03)):
        leg(B, "black", u, v, 0, 1.4, 0.022, 0.032, (sx, sy))
    B.rbox("black", 0.04, 0.04, 1.28, w - 0.04, d - 0.06, 1.36, r=0.02)                           # seat frame
    B.rbox(mat, 0.0, 0.0, 1.34, w, d - 0.04, 1.58, r=0.07, seg=3, sub=6, puff=0.04)               # padded seat
    B.push(T(0, d - 0.06, 1.5) @ Rx(-0.14))
    B.rbox(mat, 0.0, -0.1, 0.12, w, 0.04, 1.62, r=0.07, seg=3, sub=6, puff=0.03)                  # the back: one soft curve of upholstery
    B.rbox("black", 0.1, -0.03, -0.05, 0.16, 0.0, 0.2, r=0.01); B.rbox("black", w - 0.16, -0.03, -0.05, w - 0.1, 0.0, 0.2, r=0.01)
    B.pop()


def lounge(B, w, d, mat="boucle"):
    """Contemporary armchair (for 'arm' chairs): a deep bouclé seat with a rounded back on a black base."""
    pf = _pf()
    for (u, v) in ((0.25, 0.25), (w - 0.25, 0.25), (0.25, d - 0.25), (w - 0.25, d - 0.25)): leg(B, "black", u, v, 0, 0.45, 0.022, 0.035)
    B.rbox(mat, 0.04, 0.02, 0.42, w - 0.04, d - 0.02, 1.15, r=0.1, seg=3)          # QC: seat and back inset from the arms' outer faces
    B.rbox(mat, 0.04, d - 0.55, 0.42, w - 0.04, d, 2.5, r=0.2, seg=4)               # (coplanar faces rendered as black gaps under the arms)
    B.rbox(mat, 0.0, 0.0, 0.42, 0.34, d, 1.7, r=0.15, seg=4); B.rbox(mat, w - 0.34, 0.0, 0.42, w, d, 1.7, r=0.15, seg=4)
    B.rbox(mat, 0.34, 0.02, 1.05, w - 0.34, d - 0.5, 1.5, r=0.1, seg=3, sub=6, puff=0.06)


# ------------------------------------------------------------------------------------------------------------ tables
def round_table(B, x0, y0, x1, y1, hh, dining=True):
    """Round table: a thin white stone top on a sculptural tulip pedestal."""
    pf = _pf()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; r = min(x1 - x0, y1 - y0) / 2
    B.lathe("counter", [(0.001, hh - 0.12), (r - 0.04, hh - 0.12), (r - 0.012, hh - 0.1), (r, hh - 0.07), (r, hh - 0.03), (r - 0.02, hh), (0.001, hh)], cx, cy, 64)
    B.lathe("white", [(0.001, 0.0), (r * 0.5, 0.0), (r * 0.5, 0.03), (r * 0.42, 0.07), (r * 0.17, 0.35), (r * 0.12, hh * 0.55), (r * 0.2, hh * 0.86),
                      (r * 0.34, hh - 0.14), (0.001, hh - 0.12)], cx, cy, 48, smooth=True)
    return cx, cy


def slab_table(B, x0, y0, x1, y1, hh):
    """Dining table: a white-oak slab with eased edges, on four slim black steel legs (small tables) or two black steel trestle ends (long ones)."""
    w, d = x1 - x0, y1 - y0
    long_x = w >= d
    B.rbox("woodl", x0, y0, hh - 0.15, x1, y1, hh, r=0.04, seg=2)
    if min(w, d) < 3.2 or max(w, d) < 4.2:
        for (u, v) in ((x0 + 0.25, y0 + 0.25), (x1 - 0.25, y0 + 0.25), (x0 + 0.25, y1 - 0.25), (x1 - 0.25, y1 - 0.25)):
            B.rbox("black", u - 0.035, v - 0.035, 0.0, u + 0.035, v + 0.035, hh - 0.15, r=0.01)
        return
    th = 0.09
    if long_x:
        for xa in (x0 + 0.45, x1 - 0.45 - th):
            B.rbox("black", xa, y0 + 0.3, 0.0, xa + th, y1 - 0.3, hh - 0.15, r=0.012)
        B.rbox("black", x0 + 0.45, (y0 + y1) / 2 - 0.04, 1.2, x1 - 0.45, (y0 + y1) / 2 + 0.04, 1.3, r=0.01)
    else:
        for ya in (y0 + 0.45, y1 - 0.45 - th):
            B.rbox("black", x0 + 0.3, ya, 0.0, x1 - 0.3, ya + th, hh - 0.15, r=0.012)
        B.rbox("black", (x0 + x1) / 2 - 0.04, y0 + 0.45, 1.2, (x0 + x1) / 2 + 0.04, y1 - 0.45, 1.3, r=0.01)


def coffee_table(B, x0, y0, x1, y1, hh, rs):
    """Coffee table: a stone top over a drum of white oak (square-ish spaces) or on four slim black steel posts (long spaces); a nesting lower tier."""
    pf = _pf()
    w, d = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if max(w, d) / min(w, d) < 1.35:
        r = min(w, d) / 2
        B.lathe("woodl", [(0.001, 0.0), (r * 0.78, 0.0), (r * 0.78, hh - 0.1), (0.001, hh - 0.1)], cx, cy, 48)
        B.lathe("counter", [(0.001, hh - 0.1), (r - 0.03, hh - 0.1), (r, hh - 0.07), (r, hh - 0.02), (r - 0.02, hh), (0.001, hh)], cx, cy, 56)
        pf.books(B, cx - 0.35, cy - 0.3, cx + 0.15, cy + 0.2, hh, 3, rs)
        pf.small_plant(B, cx + 0.3, cy + 0.2, hh, rs, 0.7)
        return
    long_x = w >= d
    B.rbox("counter", x0, y0, hh - 0.11, x1, y1, hh, r=0.04, seg=2)
    B.rbox("woodl", x0 + 0.1, y0 + 0.1, 0.5, x1 - 0.1, y1 - 0.1, 0.58, r=0.015)                  # the shelf under
    for (u, v) in ((x0 + 0.1, y0 + 0.1), (x1 - 0.1 - 0.05, y0 + 0.1), (x0 + 0.1, y1 - 0.1 - 0.05), (x1 - 0.1 - 0.05, y1 - 0.1 - 0.05)):
        B.rbox("black", u, v, 0.0, u + 0.05, v + 0.05, hh - 0.11, r=0.008)                       # four slim steel posts
    if long_x:
        zz = pf.books(B, cx - 0.9, cy - 0.28, cx - 0.2, cy + 0.25, hh, 3, rs)
        B.lathe("pot", [(0.001, hh), (0.1, hh), (0.13, hh + 0.2), (0.07, hh + 0.38), (0.05, hh + 0.5), (0.001, hh + 0.5)], cx + 0.5, cy, 24, smooth=True)
    else:
        zz = pf.books(B, cx - 0.28, cy - 0.9, cx + 0.25, cy - 0.2, hh, 3, rs)
        B.lathe("pot", [(0.001, hh), (0.1, hh), (0.13, hh + 0.2), (0.07, hh + 0.38), (0.05, hh + 0.5), (0.001, hh + 0.5)], cx, cy + 0.5, 24, smooth=True)


# ------------------------------------------------------------------------------------------------------------ casegoods
def console(B, w, d, ht=1.7):
    """Media console: a low white-oak cabinet on a recessed black plinth, the doors fluted with vertical oak slats, top flush."""
    pl = 0.28
    B.rbox("black", 0.12, 0.12, 0.0, w - 0.12, d - 0.1, pl + 0.01, r=0.01)
    B.rbox("woodl", 0, 0.04, pl, w, d, ht, r=0.025, seg=2)
    n = 4 if w > 4 else 3
    pw = w / n
    for i in range(n):
        u0 = pw * i + 0.03; u1 = pw * (i + 1) - 0.03
        B.rbox("woodl", u0, -0.012, pl + 0.05, u1, 0.05, ht - 0.05, r=0.008)                   # the door panel
        k = max(3, int((u1 - u0) / 0.11))
        sw = (u1 - u0) / k
        for j in range(k):                                                                     # fluting: vertical half-round ribs
            B.rbox("woodl", u0 + j * sw + 0.012, -0.045, pl + 0.07, u0 + (j + 1) * sw - 0.012, -0.005, ht - 0.07, r=0.012, seg=2)


def chest(B, w, d, kind, rs):
    """Chest of drawers / nightstand: a slab-front oak case on a recessed black plinth, handle-less fronts with a dark finger-pull groove."""
    pf = _pf()
    ht = 3.0 if kind == "dresser" else 2.0
    pl = 0.3
    B.rbox("black", 0.1, 0.1, 0.0, w - 0.1, d - 0.08, pl + 0.01, r=0.01)
    B.rbox("woodl", 0, 0.04, pl, w, d, ht, r=0.03, seg=2)
    cols = max(1, round(w / 2.0)) if kind == "dresser" else 1; rows = 3 if kind == "dresser" else 2
    for i in range(cols):
        for j in range(rows):
            u0, u1 = 0.04 + (w - 0.08) * i / cols + 0.01, 0.04 + (w - 0.08) * (i + 1) / cols - 0.01
            v0, v1 = pl + 0.04 + (ht - pl - 0.08) * j / rows + 0.01, pl + 0.04 + (ht - pl - 0.08) * (j + 1) / rows - 0.01
            B.rbox("woodl", u0, -0.012, v0, u1, 0.05, v1, r=0.01, grain=(0, 2, 1))
            B.rbox("black", u0 + (u1 - u0) * 0.3, -0.018, v1 - 0.075, u1 - (u1 - u0) * 0.3, -0.004, v1 - 0.045, r=0.004)   # finger pull
    if kind == "dresser":
        table_lamp(B, w * 0.2, d / 2, ht, 1.0)
        zz = pf.books(B, w * 0.62, d * 0.25, w * 0.62 + 0.75, d * 0.8, ht, 3, rs)
        B.lathe("pot", [(0.001, zz), (0.09, zz), (0.13, zz + 0.25), (0.06, zz + 0.5), (0.04, zz + 0.65), (0.001, zz + 0.65)], w * 0.62 + 0.36, d * 0.52, 24, smooth=True)
    else:
        table_lamp(B, w * 0.5, d * 0.55, ht, 0.85, 6.0)


def desk(B, w, d, rs):
    """Desk: a white-oak top on two black-steel side frames with a rear modesty rail."""
    pf = _pf()
    B.rbox("woodl", 0, 0, 2.3, w, d, 2.42, r=0.03, seg=2)
    for xa in (0.25, w - 0.25 - 0.05):
        B.rbox("black", xa, 0.2, 0.0, xa + 0.05, d - 0.2, 0.05, r=0.01)                         # the foot rail
        B.rbox("black", xa, 0.2, 0.0, xa + 0.05, 0.26, 2.3, r=0.01); B.rbox("black", xa, d - 0.26, 0.0, xa + 0.05, d - 0.2, 2.3, r=0.01)
        B.rbox("black", xa, 0.2, 2.24, xa + 0.05, d - 0.2, 2.3, r=0.01)
    B.rbox("black", 0.25, d - 0.2, 1.8, w - 0.25, d - 0.15, 2.3, r=0.008)
    B.rbox("nickel", w / 2 - 0.52, 0.35, 2.42, w / 2 + 0.52, 1.08, 2.445, r=0.01)               # laptop
    B.push(T(w / 2, 1.08, 2.44) @ Rx(-0.3))
    B.rbox("nickel", -0.52, 0.0, 0.0, 0.52, 0.02, 0.72, r=0.01); B.rbox("screen", -0.49, -0.004, 0.03, 0.49, 0.0, 0.69, r=0.002)
    B.pop()
    table_lamp(B, w - 0.45, d - 0.4, 2.42, 0.8, 5.0)
    pf.books(B, 0.2, d - 0.75, 0.95, d - 0.2, 2.42, 3, rs)


# ------------------------------------------------------------------------------------------------------------ lamp
LAMPS = False          # owner, 21 Dec 2026 (render review, both houses): no table or floor lamps, so the renders show only the designed lighting


def table_lamp(B, x, y, z, s=1.0, watts=7.0):
    """Ceramic gourd base with a linen drum shade (not drawn while LAMPS is False)."""
    if not LAMPS: return
    B.ball("white", x, y, z + 0.36 * s, 0.22 * s, 0.22 * s, 0.3 * s, 24)
    B.cyl("white", x, y, z, z + 0.08 * s, 0.1 * s)
    B.cyl("brass", x, y, z + 0.64 * s, z + 0.98 * s, 0.018 * s)
    B.lathe("lamp", [(0.4 * s, z + 0.82 * s), (0.4 * s, z + 1.5 * s)], x, y, 40)
    p = B.M @ np.array([x, y, z + 1.15 * s, 1.0])
    B.lamps.append((p[0], p[1], p[2], watts, 0.1))


# ------------------------------------------------------------------------------------------------------------ bed
def bed_base(B, w, d):
    """Upholstered platform bed: a low wrapped frame on a recessed plinth and a tall channelled headboard the width of the bed."""
    B.rbox("black", 0.15, 0.2, 0.0, w - 0.15, d - 0.3, 0.3, r=0.01)                              # the recessed plinth (a shadow gap under the frame)
    B.rbox("fabstone", 0.0, 0.0, 0.28, w, d - 0.3, 1.02, r=0.06, seg=3)                          # the frame
    B.rbox("fabstone", -0.04, d - 0.34, 0.28, w + 0.04, d, 1.15, r=0.06, seg=3)                  # the headboard foot
    k = 4
    hb0, hb1 = 1.1, 4.0
    for i in range(k):                                                                           # horizontal channels, each a soft roll
        z0 = hb0 + (hb1 - hb0) * i / k + 0.012; z1 = hb0 + (hb1 - hb0) * (i + 1) / k - 0.012
        B.rbox("fabstone", -0.04, d - 0.34, z0, w + 0.04, d, z1, r=0.1, seg=3, sub=8, puff=0.03, grain=(0, 2, 1))
