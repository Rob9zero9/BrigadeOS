# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.6: BrigadeOS app icon from Derrek's tall toque design.

His source (a JPG with white margins and compression artifacts) is not scaled or
cropped. This script rebuilds the same shape as a clean vector:

  * medium-blue rounded square (#2A4F81, sampled from his art; slightly lighter rim)
  * a tall straight white toque with a thick black outline
  * a shallow peak at the top center; the body widens slightly toward the top
  * 7 interior pleat lines (9 black lines counting the sides) that fan outward
  * a plain white band at the bottom with a gently arched top

The canonical SVG is written to brigadeos/assets/icon/brigadeos-toque.svg.
PNGs at 16-512 px and a Windows .ico are rasterized from that shape. At 16 and
32 px the outline is thickened and only 1 or 3 pleats are drawn, so the hat
stays readable.

Run: python3 tools/make_icon.py
"""
import math
import os
import subprocess
import tempfile

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "brigadeos", "assets", "icon")
SVG_PATH = os.path.join(OUT, "brigadeos-toque.svg")
SIZES = [16, 24, 32, 48, 64, 128, 256, 512]

# Geometry is in a 679 x 679 viewBox, measured from Derrek's rounded square.
VB = 679.0
FILL = "#2A4F81"       # sampled from his blue (JPEG-safe; ~#2F5A8F as described)
RIM = "#345A8B"        # slightly lighter rim
BLACK = "#000000"
WHITE = "#FFFFFF"
RX = 120               # corner radius of the rounded square
RIM_INSET = 8
STROKE_FULL = 10.0     # outline and pleat thickness at full size

# Outer pentagon (outer edge of the black outline at full size).
OUTER = [
    (339.5, 89.0),     # peak
    (516.0, 154.0),    # right shoulder
    (474.0, 592.0),    # bottom right
    (203.0, 592.0),    # bottom left
    (161.0, 154.0),    # left shoulder
]
# Interior pleat positions as a fraction of the span between the two side
# outlines (tighter at the edges, wider in the middle, slightly fanned).
PLEAT_FRACS = (0.088, 0.200, 0.332, 0.500, 0.668, 0.800, 0.912)
# Band: top of the white band (bottom of the black curve) as a circular arc.
BAND_L, BAND_C, BAND_R = (210.0, 502.0), (339.5, 489.0), (470.0, 502.0)


def _inset_polygon(pts, d):
    """Inset a closed polygon by d (positive = inward) using edge normals."""
    n = len(pts)
    area = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    sign = 1 if area > 0 else -1
    edges = []
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        nx, ny = -dy / length * sign, dx / length * sign
        edges.append((x1 + nx * d, y1 + ny * d, x2 + nx * d, y2 + ny * d))
    out = []
    for i in range(n):
        x1, y1, x2, y2 = edges[i - 1]
        x3, y3, x4, y4 = edges[i]
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        out.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
    return out


def _circle_from_3(p1, p2, p3):
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    a = x1 * (y2 - y3) - y1 * (x2 - x3) + x2 * y3 - x3 * y2
    b = ((x1 * x1 + y1 * y1) * (y3 - y2) + (x2 * x2 + y2 * y2) * (y1 - y3)
         + (x3 * x3 + y3 * y3) * (y2 - y1))
    c = ((x1 * x1 + y1 * y1) * (x2 - x3) + (x2 * x2 + y2 * y2) * (x3 - x1)
         + (x3 * x3 + y3 * y3) * (x1 - x2))
    cx, cy = -b / (2 * a), -c / (2 * a)
    return cx, cy, math.hypot(x1 - cx, y1 - cy)


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _line_intersect(p1, p2, p3, p4):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


def _line_circle(p1, p2, center, radius):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    fx, fy = x1 - center[0], y1 - center[1]
    a = dx * dx + dy * dy
    b = 2 * (fx * dx + fy * dy)
    c = fx * fx + fy * fy - radius * radius
    disc = b * b - 4 * a * c
    if disc < 0:
        return []
    ts = [(-b + math.sqrt(disc)) / (2 * a), (-b - math.sqrt(disc)) / (2 * a)]
    return [(x1 + t * dx, y1 + t * dy, t) for t in ts]


def _band_hit(p1, p2, center, radius):
    """The intersection of a side (or pleat) with the band arc, not the far
    side of the large circle (its centre sits well below the hat)."""
    hits = _line_circle(p1, p2, center, radius)
    ok = [h for h in hits if 0 <= h[2] <= 1 and 400 < h[1] < 620]
    if not ok:
        ok = [h for h in hits if 400 < h[1] < 620]
    if not ok:
        raise RuntimeError("no band intersection")
    return min(ok, key=lambda h: abs(h[1] - BAND_C[1]))


def pleat_fracs_for_size(size):
    """Fewer pleats at 16 and 32 px so the lines stay distinct."""
    if size <= 20:
        return ()  # silhouette only: a 1 px center line would fill the hat
    if size <= 36:
        return (0.200, 0.500, 0.800)
    return PLEAT_FRACS


def stroke_for_size(size):
    """Outline thickness in viewBox units.

    About 1.25 px at 16, 1.5 px at 24-64, and the designed 10 units from 128 up.
    """
    if size < 128:
        target_px = 1.25 if size <= 20 else 1.5
        return target_px * VB / size
    return STROKE_FULL


def toque_svg(stroke=STROKE_FULL, fracs=PLEAT_FRACS, rim=True):
    """SVG markup for the icon at one level of detail.

    The hat is a single pentagon path along the centerline of the outline,
    filled white and stroked black. Thickening the stroke for small sizes then
    grows a little both inward and outward, so the white interior does not
    collapse.
    """
    mid = _inset_polygon(OUTER, STROKE_FULL / 2)
    bcx, bcy, br = _circle_from_3(BAND_L, BAND_C, BAND_R)
    center = (bcx, bcy)
    hat = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in mid) + " Z"
    br_cl = br + STROKE_FULL / 2
    lcl1, lcl2 = mid[4], mid[3]
    rcl1, rcl2 = mid[1], mid[2]
    lb = _band_hit(lcl1, lcl2, center, br_cl)
    rb = _band_hit(rcl1, rcl2, center, br_cl)
    band_stroke = (f"M {lb[0]:.2f},{lb[1]:.2f} "
                   f"A {br_cl:.2f} {br_cl:.2f} 0 0 1 {rb[0]:.2f},{rb[1]:.2f}")

    roof_l = (mid[0], mid[4])
    roof_r = (mid[0], mid[1])
    peak = mid[0]
    lines = []
    for f in fracs:
        top_pt = _lerp(lcl1, rcl1, f)
        bot_pt = _lerp(lcl2, rcl2, f)
        if abs(f - 0.5) < 1e-6:
            top = peak
        elif f < 0.5:
            top = _line_intersect(top_pt, bot_pt, *roof_l)
        else:
            top = _line_intersect(top_pt, bot_pt, *roof_r)
        try:
            bot = _band_hit(top_pt, bot_pt, center, br_cl + min(stroke, STROKE_FULL) / 2.0)
        except RuntimeError:
            bot = _band_hit(top_pt, bot_pt, center, br_cl)
        lines.append(
            f'    <line x1="{top[0]:.2f}" y1="{top[1]:.2f}" '
            f'x2="{bot[0]:.2f}" y2="{bot[1]:.2f}"/>'
        )
    pleat_svg = "\n".join(lines)

    if rim:
        inner_rx = max(4, RX - RIM_INSET * 0.55)
        rim_rect = (
            f'  <rect x="0" y="0" width="{VB:.0f}" height="{VB:.0f}" '
            f'rx="{RX}" ry="{RX}" fill="{RIM}"/>\n'
            f'  <rect x="{RIM_INSET}" y="{RIM_INSET}" '
            f'width="{VB - 2 * RIM_INSET:.0f}" height="{VB - 2 * RIM_INSET:.0f}" '
            f'rx="{inner_rx:.1f}" ry="{inner_rx:.1f}" fill="{FILL}"/>'
        )
    else:
        rim_rect = (
            f'  <rect x="0" y="0" width="{VB:.0f}" height="{VB:.0f}" '
            f'rx="{RX}" ry="{RX}" fill="{FILL}"/>'
        )

    # Pleats are a little thinner than the outline so they stay distinct at
    # 24 and 32 px, where a full-width stroke would merge into one black block.
    pleat_w = stroke * (0.7 if fracs else 1.0)

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VB:.0f} {VB:.0f}" width="{VB:.0f}" height="{VB:.0f}">
  <!-- BrigadeOS app icon. Clean vector from Derrek Brown's tall toque
       (not a crop of the source JPG). Medium-blue rounded square, thick black
       outline, shallow peak, fanned pleats, arched white band. -->
{rim_rect}
  <path d="{hat}" fill="{WHITE}" stroke="{BLACK}" stroke-width="{stroke:.2f}"
        stroke-linejoin="miter" stroke-miterlimit="4" stroke-linecap="butt"/>
  <path d="{band_stroke}" fill="none" stroke="{BLACK}" stroke-width="{stroke:.2f}" stroke-linecap="butt"/>
  <g stroke="{BLACK}" stroke-width="{pleat_w:.2f}" stroke-linecap="butt">
{pleat_svg}
  </g>
</svg>
'''


def render_svg(svg, size, dest):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as fh:
        fh.write(svg)
        tmp = fh.name
    try:
        subprocess.check_call(
            ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", dest, tmp]
        )
    finally:
        os.remove(tmp)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(SVG_PATH, "w", encoding="utf-8") as fh:
        fh.write(toque_svg())
    for size in SIZES:
        svg = toque_svg(
            stroke=stroke_for_size(size),
            fracs=pleat_fracs_for_size(size),
            rim=(size >= 48),
        )
        render_svg(svg, size, os.path.join(OUT, f"brigadeos-{size}.png"))
    # Use the size-specific 16 and 32 (thicker, fewer pleats) in the .ico so
    # the taskbar icon stays readable.
    images = [Image.open(os.path.join(OUT, f"brigadeos-{s}.png")).convert("RGBA")
              for s in (16, 24, 32, 48, 64, 128, 256)]
    images[-1].save(
        os.path.join(OUT, "brigadeos.ico"),
        format="ICO",
        append_images=images[:-1],
        sizes=[(im.width, im.height) for im in images],
    )
    print("wrote", OUT)


if __name__ == "__main__":
    main()
