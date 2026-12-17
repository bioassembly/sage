#!/usr/bin/env python3
"""Pure-stdlib golden-ratio, modular, isometric, and optical SVG geometry engine.

Eliminates hand-guessed SVG coordinates, trig errors, and bone-effect corners.
Import directly in logo construction scripts or invoke via CLI.

Examples:
  python3 logo_geometry.py golden --base 104 --steps 6 --canvas 256
  python3 logo_geometry.py optical --square 160 --stroke 24 --canvas 256
  python3 logo_geometry.py squircle --size 256 --n 4.6
  python3 logo_geometry.py polygon --sides 6 --radius 96 --rotation -90
  python3 logo_geometry.py ring-arc --r-outer 104 --r-inner 64.3 --start -45 --end 225
  python3 logo_geometry.py overlay logo.svg --grid golden -o logo-grid.svg
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True

PHI = (1.0 + math.sqrt(5.0)) / 2.0
INV_PHI = 1.0 / PHI
SQRT2 = math.sqrt(2.0)
SQRT3 = math.sqrt(3.0)
KAPPA = 4.0 * (SQRT2 - 1.0) / 3.0  # Exact cubic Bezier handle ratio for a 90-deg circular arc
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def fmt(value: float, decimals: int = 2) -> str:
    """Format coordinate compactly without trailing zeros."""
    rounded = round(value, decimals)
    if abs(rounded) < 10 ** (-decimals):
        rounded = 0.0
    text = f"{rounded:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def golden_series(base: float, steps: int = 6, canvas: float = 256.0) -> dict:
    """Compute descending golden-ratio radii/lengths and app-icon golden safe bounds."""
    radii = [round(base / (PHI ** i), 2) for i in range(max(1, steps))]
    icon_size = round(canvas * INV_PHI, 2)
    icon_margin = round((canvas - icon_size) / 2.0, 2)
    fib = [1, 2]
    while fib[-1] + fib[-2] <= canvas:
        fib.append(fib[-1] + fib[-2])
    return {
        "phi": round(PHI, 6),
        "inv_phi": round(INV_PHI, 6),
        "canvas": canvas,
        "series": radii,
        "golden_icon_footprint": icon_size,
        "golden_icon_margin": icon_margin,
        "fibonacci_up_to_canvas": fib,
    }


def optical_metrics(square_side: float, vertical_stroke: float = 24.0, canvas: float = 256.0) -> dict:
    """Compute quantitative optical corrections from a reference square and stroke weight."""
    circle_equal_area_d = square_side * math.sqrt(4.0 / math.pi)
    tri_equal_area_s = square_side * math.sqrt(4.0 / SQRT3)
    tri_equal_area_h = tri_equal_area_s * SQRT3 / 2.0
    diamond_equal_area_span = square_side * SQRT2
    return {
        "reference_square": round(square_side, 2),
        "circle_overshoot_range": [round(square_side * 1.015, 2), round(square_side * 1.03, 2)],
        "apex_overshoot_range": [round(square_side * 1.03, 2), round(square_side * 1.06, 2)],
        "equal_visual_mass": {
            "circle_diameter": round(circle_equal_area_d, 2),
            "circle_optical_sweet_spot": [round(square_side * 1.10, 2), round(square_side * 1.13, 2)],
            "equilateral_triangle_height": round(tri_equal_area_h, 2),
            "triangle_optical_sweet_spot": [round(square_side * 1.14, 2), round(square_side * 1.18, 2)],
            "diamond_span": round(diamond_equal_area_span, 2),
        },
        "stroke_compensation": {
            "vertical_stroke": round(vertical_stroke, 2),
            "horizontal_stroke_range": [round(vertical_stroke * 0.90, 2), round(vertical_stroke * 0.95, 2)],
            "reversed_white_on_dark_range": [round(vertical_stroke * 0.94, 2), round(vertical_stroke * 0.98, 2)],
            "acute_junction_taper_range": [round(vertical_stroke * 0.88, 2), round(vertical_stroke * 0.95, 2)],
            "min_16px_stroke_on_canvas": round(canvas * 0.08, 2),
            "min_16px_gap_on_canvas": round(canvas * 0.08, 2),
        },
        "alignment": {
            "vertical_optical_lift_y": [round(-canvas * 0.02, 2), round(-canvas * 0.04, 2)],
            "right_pointing_triangle_shift_x": [round(square_side * 0.08, 2), round(square_side * 0.12, 2)],
        },
    }


def squircle_path(
    cx: float = 128.0,
    cy: float = 128.0,
    width: float = 256.0,
    height: float | None = None,
    n: float = 4.6,
    samples: int = 64,
) -> str:
    """Generate a smooth G2-like superellipse (squircle) SVG path eliminating circular bone effects."""
    h = width if height is None else height
    a = width / 2.0
    b = h / 2.0
    exp = 2.0 / max(2.0, n)
    pts: list[tuple[float, float]] = []
    count = max(16, samples)
    for i in range(count):
        t = 2.0 * math.pi * i / count
        ct, st = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(ct) ** exp, ct)
        y = cy + b * math.copysign(abs(st) ** exp, st)
        pts.append((x, y))
    cmds = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    for x, y in pts[1:]:
        cmds.append(f"L {fmt(x)} {fmt(y)}")
    cmds.append("Z")
    return " ".join(cmds)


def smooth_rounded_rect_path(
    x: float,
    y: float,
    w: float,
    h: float,
    r: float,
    smoothness: float = 0.6,
) -> str:
    """Build a continuous-curvature (anti-bone-effect) rounded rectangle with 8 cubic Beziers.

    When smoothness > 0, each corner starts further back along the straight edge so curvature
    ramps smoothly instead of jumping abruptly from 0 to 1/r.
    """
    r = min(r, w / 2.0, h / 2.0)
    lead = min(r * (1.0 + 0.35 * max(0.0, min(1.0, smoothness))), w / 2.0, h / 2.0)
    h1 = lead * 0.48
    h2 = r * (1.0 - KAPPA) * 0.65

    x0, y0, x1, y1 = x, y, x + w, y + h
    parts = [
        f"M {fmt(x0 + lead)} {fmt(y0)}",
        f"L {fmt(x1 - lead)} {fmt(y0)}",
        f"C {fmt(x1 - lead + h1)} {fmt(y0)} {fmt(x1 - h2)} {fmt(y0 + h2)} {fmt(x1)} {fmt(y0 + lead)}",
        f"L {fmt(x1)} {fmt(y1 - lead)}",
        f"C {fmt(x1)} {fmt(y1 - lead + h1)} {fmt(x1 - h2)} {fmt(y1 - h2)} {fmt(x1 - lead)} {fmt(y1)}",
        f"L {fmt(x0 + lead)} {fmt(y1)}",
        f"C {fmt(x0 + lead - h1)} {fmt(y1)} {fmt(x0 + h2)} {fmt(y1 - h2)} {fmt(x0)} {fmt(y1 - lead)}",
        f"L {fmt(x0)} {fmt(y0 + lead)}",
        f"C {fmt(x0)} {fmt(y0 + lead - h1)} {fmt(x0 + h2)} {fmt(y0 + h2)} {fmt(x0 + lead)} {fmt(y0)}",
        "Z",
    ]
    return " ".join(parts)


def regular_polygon_points(
    cx: float = 128.0,
    cy: float = 128.0,
    radius: float = 96.0,
    sides: int = 6,
    rotation_deg: float = -90.0,
) -> list[tuple[float, float]]:
    """Exact vertices for a regular N-gon (default apex up at -90 deg)."""
    if sides < 3:
        raise ValueError("sides must be >= 3")
    pts = []
    for i in range(sides):
        ang = math.radians(rotation_deg + (360.0 * i / sides))
        pts.append((round(cx + radius * math.cos(ang), 2), round(cy + radius * math.sin(ang), 2)))
    return pts


def polygon_path(points: list[tuple[float, float]]) -> str:
    """Convert vertex pairs into a closed SVG path string."""
    if not points:
        return ""
    cmds = [f"M {fmt(points[0][0])} {fmt(points[0][1])}"]
    cmds.extend(f"L {fmt(x)} {fmt(y)}" for x, y in points[1:])
    cmds.append("Z")
    return " ".join(cmds)


def annular_sector_path(
    cx: float = 128.0,
    cy: float = 128.0,
    r_outer: float = 104.0,
    r_inner: float = 64.3,
    start_deg: float = -45.0,
    end_deg: float = 225.0,
) -> str:
    """Build a closed filled ring-arc path (stroke-free geometry for clean logos).

    Angles follow standard SVG screen coordinates (0 deg = 3 o'clock, 90 deg = 6 o'clock).
    """
    if r_outer <= r_inner or r_inner < 0:
        raise ValueError("Require r_outer > r_inner >= 0")
    span = end_deg - start_deg
    if abs(span) >= 359.99:
        # Full ring as compound evenodd path
        return (
            f"M {fmt(cx + r_outer)} {fmt(cy)} "
            f"A {fmt(r_outer)} {fmt(r_outer)} 0 1 1 {fmt(cx - r_outer)} {fmt(cy)} "
            f"A {fmt(r_outer)} {fmt(r_outer)} 0 1 1 {fmt(cx + r_outer)} {fmt(cy)} Z "
            f"M {fmt(cx + r_inner)} {fmt(cy)} "
            f"A {fmt(r_inner)} {fmt(r_inner)} 0 1 0 {fmt(cx - r_inner)} {fmt(cy)} "
            f"A {fmt(r_inner)} {fmt(r_inner)} 0 1 0 {fmt(cx + r_inner)} {fmt(cy)} Z"
        )
    a0, a1 = math.radians(start_deg), math.radians(end_deg)
    ox0, oy0 = cx + r_outer * math.cos(a0), cy + r_outer * math.sin(a0)
    ox1, oy1 = cx + r_outer * math.cos(a1), cy + r_outer * math.sin(a1)
    ix1, iy1 = cx + r_inner * math.cos(a1), cy + r_inner * math.sin(a1)
    ix0, iy0 = cx + r_inner * math.cos(a0), cy + r_inner * math.sin(a0)
    large = 1 if abs(span) > 180.0 else 0
    sweep_out = 1 if span > 0 else 0
    sweep_in = 0 if sweep_out == 1 else 1
    if r_inner == 0:
        return (
            f"M {fmt(cx)} {fmt(cy)} "
            f"L {fmt(ox0)} {fmt(oy0)} "
            f"A {fmt(r_outer)} {fmt(r_outer)} 0 {large} {sweep_out} {fmt(ox1)} {fmt(oy1)} Z"
        )
    return (
        f"M {fmt(ox0)} {fmt(oy0)} "
        f"A {fmt(r_outer)} {fmt(r_outer)} 0 {large} {sweep_out} {fmt(ox1)} {fmt(oy1)} "
        f"L {fmt(ix1)} {fmt(iy1)} "
        f"A {fmt(r_inner)} {fmt(r_inner)} 0 {large} {sweep_in} {fmt(ix0)} {fmt(iy0)} Z"
    )


def build_grid_group(w: float, h: float, mode: str = "golden", color: str = "#0EA5E9") -> ET.Element:
    """Create an SVG <g> containing precision construction grid lines for inspection."""
    g = ET.Element(f"{{{SVG_NS}}}g", {
        "id": f"construction-grid-{mode}",
        "fill": "none",
        "stroke": color,
        "stroke-opacity": "0.35",
        "stroke-width": fmt(max(w, h) / 512.0),
    })
    cx, cy = w / 2.0, h / 2.0
    m = min(w, h)

    def line(x1: float, y1: float, x2: float, y2: float, dashed: bool = False, opacity: str | None = None) -> None:
        attrs = {"x1": fmt(x1), "y1": fmt(y1), "x2": fmt(x2), "y2": fmt(y2)}
        if dashed:
            attrs["stroke-dasharray"] = f"{fmt(m / 64.0)} {fmt(m / 64.0)}"
        if opacity:
            attrs["stroke-opacity"] = opacity
        ET.SubElement(g, f"{{{SVG_NS}}}line", attrs)

    def circle(r: float, dashed: bool = False) -> None:
        attrs = {"cx": fmt(cx), "cy": fmt(cy), "r": fmt(r)}
        if dashed:
            attrs["stroke-dasharray"] = f"{fmt(m / 64.0)} {fmt(m / 64.0)}"
        ET.SubElement(g, f"{{{SVG_NS}}}circle", attrs)

    # Axes and centerlines
    line(cx, 0, cx, h, dashed=True, opacity="0.55")
    line(0, cy, w, cy, dashed=True, opacity="0.55")

    if mode == "golden":
        # Golden section verticals and horizontals
        for frac in (1.0 - INV_PHI, INV_PHI):
            line(w * frac, 0, w * frac, h)
            line(0, h * frac, w, h * frac)
        # Golden safe-zone box (61.8% footprint)
        gs = m * INV_PHI
        ET.SubElement(g, f"{{{SVG_NS}}}rect", {
            "x": fmt(cx - gs / 2.0),
            "y": fmt(cy - gs / 2.0),
            "width": fmt(gs),
            "height": fmt(gs),
            "stroke-dasharray": f"{fmt(m / 48.0)} {fmt(m / 64.0)}",
            "stroke-opacity": "0.6",
        })
        # Golden nested circles
        r = m * 0.45
        for _ in range(4):
            circle(r)
            r /= PHI
        # 45-degree diagonals
        line(0, 0, w, h, opacity="0.22")
        line(w, 0, 0, h, opacity="0.22")
    elif mode == "modular":
        step = m / 16.0
        x = 0.0
        while x <= w + 0.01:
            line(x, 0, x, h, opacity="0.28")
            x += step
        y = 0.0
        while y <= h + 0.01:
            line(0, y, w, y, opacity="0.28")
            y += step
        line(0, 0, w, h, opacity="0.28")
        line(w, 0, 0, h, opacity="0.28")
    elif mode == "isometric":
        step = m / 12.0
        dx = m * 1.5
        dy = dx * math.tan(math.radians(30.0))
        for k in range(-12, 13):
            y0 = cy + k * step
            line(cx - dx, y0 - dy, cx + dx, y0 + dy, opacity="0.26")
            line(cx - dx, y0 + dy, cx + dx, y0 - dy, opacity="0.26")
            x0 = cx + k * step * SQRT3 / 2.0
            if 0 <= x0 <= w:
                line(x0, 0, x0, h, opacity="0.22")
    elif mode == "polar":
        for deg in range(0, 180, 15):
            rad = math.radians(deg)
            r = max(w, h)
            line(cx - r * math.cos(rad), cy - r * math.sin(rad), cx + r * math.cos(rad), cy + r * math.sin(rad), opacity="0.25")
        for frac in (0.15, 0.25, 0.35, 0.45):
            circle(m * frac)
    else:
        raise ValueError(f"Unknown grid mode: {mode}")
    return g


def overlay_svg(src_path: str, mode: str = "golden", out_path: str | None = None) -> str:
    """Attach a non-destructive construction grid overlay to an existing SVG."""
    tree = ET.parse(src_path)
    root = tree.getroot()
    vb = root.get("viewBox")
    if vb:
        parts = [float(p) for p in vb.replace(",", " ").split()]
        w, h = parts[2], parts[3]
    else:
        w = float((root.get("width") or "256").replace("px", ""))
        h = float((root.get("height") or "256").replace("px", ""))
    grid = build_grid_group(w, h, mode=mode)
    root.insert(0, grid)
    xml_text = ET.tostring(root, encoding="unicode")
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(xml_text + "\n")
    return xml_text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gold = sub.add_parser("golden", help="compute golden-ratio scale series and safe bounds")
    p_gold.add_argument("--base", type=float, default=104.0)
    p_gold.add_argument("--steps", type=int, default=6)
    p_gold.add_argument("--canvas", type=float, default=256.0)

    p_opt = sub.add_parser("optical", help="compute optical overshoot, area, and stroke compensations")
    p_opt.add_argument("--square", type=float, default=160.0)
    p_opt.add_argument("--stroke", type=float, default=24.0)
    p_opt.add_argument("--canvas", type=float, default=256.0)

    p_sq = sub.add_parser("squircle", help="generate a G2-like superellipse squircle SVG path")
    p_sq.add_argument("--cx", type=float, default=128.0)
    p_sq.add_argument("--cy", type=float, default=128.0)
    p_sq.add_argument("--size", type=float, default=256.0)
    p_sq.add_argument("--n", type=float, default=4.6)
    p_sq.add_argument("--samples", type=int, default=64)

    p_rr = sub.add_parser("smooth-rect", help="generate an anti-bone-effect rounded rect path")
    p_rr.add_argument("--x", type=float, default=16.0)
    p_rr.add_argument("--y", type=float, default=16.0)
    p_rr.add_argument("--w", type=float, default=224.0)
    p_rr.add_argument("--h", type=float, default=224.0)
    p_rr.add_argument("--r", type=float, default=48.0)
    p_rr.add_argument("--smoothness", type=float, default=0.6)

    p_poly = sub.add_parser("polygon", help="generate exact regular polygon vertices and path")
    p_poly.add_argument("--cx", type=float, default=128.0)
    p_poly.add_argument("--cy", type=float, default=128.0)
    p_poly.add_argument("--radius", type=float, default=96.0)
    p_poly.add_argument("--sides", type=int, default=6)
    p_poly.add_argument("--rotation", type=float, default=-90.0)

    p_arc = sub.add_parser("ring-arc", help="generate a closed filled ring-arc path")
    p_arc.add_argument("--cx", type=float, default=128.0)
    p_arc.add_argument("--cy", type=float, default=128.0)
    p_arc.add_argument("--r-outer", type=float, default=104.0)
    p_arc.add_argument("--r-inner", type=float, default=64.3)
    p_arc.add_argument("--start", type=float, default=-45.0)
    p_arc.add_argument("--end", type=float, default=225.0)

    p_ov = sub.add_parser("overlay", help="overlay a construction grid onto an SVG")
    p_ov.add_argument("svg")
    p_ov.add_argument("--grid", choices=["golden", "modular", "isometric", "polar"], default="golden")
    p_ov.add_argument("-o", "--out")

    args = parser.parse_args()
    if args.cmd == "golden":
        print(json.dumps(golden_series(args.base, args.steps, args.canvas), indent=2))
    elif args.cmd == "optical":
        print(json.dumps(optical_metrics(args.square, args.stroke, args.canvas), indent=2))
    elif args.cmd == "squircle":
        print(squircle_path(args.cx, args.cy, args.size, args.size, args.n, args.samples))
    elif args.cmd == "smooth-rect":
        print(smooth_rounded_rect_path(args.x, args.y, args.w, args.h, args.r, args.smoothness))
    elif args.cmd == "polygon":
        pts = regular_polygon_points(args.cx, args.cy, args.radius, args.sides, args.rotation)
        print(json.dumps({"points": pts, "path": polygon_path(pts)}, indent=2))
    elif args.cmd == "ring-arc":
        print(annular_sector_path(args.cx, args.cy, args.r_outer, args.r_inner, args.start, args.end))
    elif args.cmd == "overlay":
        text = overlay_svg(args.svg, args.grid, args.out)
        if not args.out:
            print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
