"""441 Baird St, construction sets: what the demolition, structure, insulation and finish sheets share (sheet frame, text, tables, the plan axes,
the clash check). The frame is the mechanical set's (b441_m.sheet), so every 441 set looks alike."""
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from shapely.geometry.polygon import orient  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b441_m as m  # noqa: E402
import b441_samples as smp  # noqa: E402
import sheetx as sx  # noqa: E402
from sheetx import HERE  # noqa: E402
from common import INK, GREY  # noqa: E402

LVL = {"B": "Basement", "1": "First floor", "2": "Second floor"}
SUB = {"B": "Front building · basement (Apt A)", "1": "Front building · first-floor flat (Apt A)", "2": "Front building · second-floor flat (Apt B)"}
RED, BLUE, AMB, GRN, BRN = "#b3261e", "#1f5fa8", "#b8860b", "#2e7d32", "#7a4a12"
BAD = [0]


def setup(kind, issue, warn):
    sx.KIND[:] = [kind, "2 UNITS (IRC) · INTERIOR GUT"]
    sx.ISSUE2[:] = [issue]
    sx.WARN[:] = ["DRAFT · NOT FOR CONSTRUCTION", warn]


def sheet(number, title, sub, notes, scale="Scale 1/4 in. = 1 ft on 11 x 17 · true north is down the sheet"):
    return m.sheet(number, title, sub, notes, scale=scale)


def save(fig, number, pdf):
    BAD[0] += smp.check(fig, number); sx.save(fig, number, pdf)


def head(bg, title, sub=None):
    m.head(bg, title, sub)


def wrap(t, n):
    return textwrap.wrap(t, n) or [""]


def h2(bg, x, y, t, fs=6.6, col=INK):
    bg.text(x, y, t, fontsize=fs, fontweight="bold", color=col, va="center")
    return y - .2


def para(bg, x, y, t, n, fs=5.2, lh=.125, col=INK, gap=.05, bullet=None):
    """Wrapped text; returns the y below it. bullet: a lead-in drawn at x with the text indented."""
    lines = wrap(t, n)
    for i, ln in enumerate(lines):
        if bullet and i == 0: bg.text(x, y, bullet, fontsize=fs, color=col, va="center")
        bg.text(x + (.14 if bullet else 0), y, ln, fontsize=fs, color=col, va="center"); y -= lh
    return y - gap


def table(bg, x, y, hdr, rows, widths, chars, fs=5.0, lh=.118, pad=.045, colors=None):
    """A ruled table whose cells wrap: widths in inches, chars the wrap width of each column; returns the y under it."""
    xs = [x]
    for w in widths: xs.append(xs[-1] + w)
    bg.add_patch(Rectangle((x, y - .19), xs[-1] - x, .19, fc="#e3e6ea", ec="none"))
    for i, h in enumerate(hdr): bg.text(xs[i] + .05, y - .095, h, fontsize=fs, fontweight="bold", color=INK, va="center")
    yy = y - .19
    for r, row in enumerate(rows):
        cells = [wrap(str(c), chars[i]) for i, c in enumerate(row)]
        n = max(len(c) for c in cells); h = n * lh + 2 * pad
        if r % 2 == 1: bg.add_patch(Rectangle((x, yy - h), xs[-1] - x, h, fc="#f6f7f8", ec="none"))
        for i, c in enumerate(cells):
            col = (colors or {}).get((r, i), INK)
            for k, ln in enumerate(c): bg.text(xs[i] + .05, yy - pad - lh * (k + .5), ln, fontsize=fs, color=col, va="center", fontweight="bold" if col != INK else "normal")
        yy -= h; bg.plot([x, xs[-1]], [yy, yy], color="#c9ced4", lw=.3)
    bg.add_patch(Rectangle((x, yy), xs[-1] - x, y - yy, fill=False, ec=INK, lw=.5))
    return yy


def legend(bg, x, y, rows, fs=5.2, rh=.2, title="LEGEND"):
    """rows: (kind, text); kind = a dict(fc, ec, hatch, ls, lw) swatch."""
    bg.text(x, y, title, fontsize=6.6, fontweight="bold", color=INK, va="center"); y -= .22
    for sw, t in rows:
        bg.add_patch(Rectangle((x, y - .065), .36, .13, fc=sw.get("fc", "none"), ec=sw.get("ec", INK), lw=sw.get("lw", .6), ls=sw.get("ls", "-"), hatch=sw.get("hatch")))
        bg.text(x + .46, y, t, fontsize=fs, color=INK, va="center"); y -= rh
    return y


def plan_axes(fig, fl):
    ylim = (-1.5, 33.9) if fl == "B" else (-1.5, 31.5)
    return sx.axes(fig, .75, 1.05, (-2.0, 33.0), ylim, 4.0)


def run(sheets, out, label):
    BAD[0] = 0
    with PdfPages(out) as pdf:
        for n, fn in sheets: print(n); fn(pdf)
    print("wrote", out, "· text clashes:", BAD[0])


def fill(ax, g, **kw):
    """Fill a shapely area WITH its holes (a ring of walls round a room stays a ring)."""
    for P_ in (g.geoms if hasattr(g, "geoms") else [g]):
        if P_.is_empty or P_.geom_type != "Polygon": continue
        P_ = orient(P_, 1.0); verts, codes = [], []
        for ring in [P_.exterior] + list(P_.interiors):
            c = list(ring.coords); verts += c; codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), **kw))
