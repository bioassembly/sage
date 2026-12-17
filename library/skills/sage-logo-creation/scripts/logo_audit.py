#!/usr/bin/env python3
"""Production, geometric, optical, and accessibility auditor for SVG logos.

Checks hard floor rules (viewBox, live <text>, embedded <image>, <foreignObject>, clipping),
craft discipline (near-miss angles, fake white knockouts, 16 px feature and stroke survival,
anchor complexity, precision bloat, editor metadata), optical balance (fill ratio vs golden
61.8% sweet spot, centering margins), and color accessibility (WCAG contrast on light/dark
and greyscale luminance separation for colorblind legibility).

Usage:
  python3 logo_audit.py logo.svg [more.svg ...]
  python3 logo_audit.py logo.svg --json
  python3 logo_audit.py logo.svg --bg "#0F172A"
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True

CLEAN_ANGLES = [0, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180]
NAMED_COLORS = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "blue": "#0000FF",
    "yellow": "#FFFF00",
    "cyan": "#00FFFF",
    "magenta": "#FF00FF",
    "gray": "#808080",
    "grey": "#808080",
    "navy": "#000080",
    "teal": "#008080",
    "orange": "#FFA500",
    "purple": "#800080",
}
PATH_TOKEN_RE = re.compile(r"[MmZzLlHhVvCcSsQqTtAa]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_style(el: ET.Element) -> dict[str, str]:
    props: dict[str, str] = {}
    style = el.get("style", "")
    for item in style.split(";"):
        if ":" in item:
            k, v = item.split(":", 1)
            props[k.strip().lower()] = v.strip()
    return props


def normalize_color(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    low = v.lower()
    if low in ("none", "transparent", "inherit", "currentcolor") or low.startswith("url("):
        return None
    if low in NAMED_COLORS:
        return NAMED_COLORS[low]
    m3 = re.fullmatch(r"#([0-9a-f]{3})", low)
    if m3:
        h = m3.group(1)
        return "#" + "".join(c * 2 for c in h).upper()
    m6 = re.fullmatch(r"#([0-9a-f]{6})", low)
    if m6:
        return "#" + m6.group(1).upper()
    m8 = re.fullmatch(r"#([0-9a-f]{8})", low)
    if m8:
        return "#" + m8.group(1)[:6].upper()
    mrgb = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*[\d.]+)?\s*\)", low)
    if mrgb:
        r, g, b = (max(0, min(255, int(mrgb.group(i)))) for i in (1, 2, 3))
        return f"#{r:02X}{g:02X}{b:02X}"
    return None


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def relative_luminance(hex_color: str) -> float:
    def lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(c1: str, c2: str) -> float:
    l1, l2 = relative_luminance(c1), relative_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def mat_mul(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, ...]:
    a1, b1, c1, d1, e1, f1 = a
    a2, b2, c2, d2, e2, f2 = b
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def apply_mat(m: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def parse_transform(spec: str | None) -> tuple[float, ...]:
    mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not spec:
        return mat
    for fn, raw_args in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", spec):
        nums = [float(n) for n in NUM_RE.findall(raw_args)]
        fn = fn.lower()
        t = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if fn == "translate" and nums:
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            t = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif fn == "scale" and nums:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            t = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif fn == "rotate" and nums:
            rad = math.radians(nums[0])
            ca, sa = math.cos(rad), math.sin(rad)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                t = mat_mul((1, 0, 0, 1, cx, cy), mat_mul((ca, sa, -sa, ca, 0, 0), (1, 0, 0, 1, -cx, -cy)))
            else:
                t = (ca, sa, -sa, ca, 0.0, 0.0)
        elif fn == "matrix" and len(nums) == 6:
            t = tuple(nums)
        mat = mat_mul(mat, t)
    return mat


def sample_cubic(p0, p1, p2, p3, steps=8):
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def sample_quad(p0, p1, p2, steps=6):
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**2 * p0[0] + 2 * mt * t * p1[0] + t**2 * p2[0]
        y = mt**2 * p0[1] + 2 * mt * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts


def sample_arc(p0, rx, ry, rot_deg, large_arc, sweep, p1, steps=12):
    """Exact SVG endpoint-to-center elliptical arc sampling."""
    x1, y1 = p0
    x2, y2 = p1
    if rx == 0 or ry == 0 or (abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9):
        return [p1]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(rot_deg % 360.0)
    cphi, sphi = math.cos(phi), math.sin(phi)
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cphi * dx2 + sphi * dy2
    y1p = -sphi * dx2 + cphi * dy2
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    num = max(0.0, rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p)
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(num / den) if den > 1e-12 else 0.0
    if bool(large_arc) == bool(sweep):
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)
    cx = cphi * cxp - sphi * cyp + (x1 + x2) / 2.0
    cy = sphi * cxp + cphi * cyp + (y1 + y2) / 2.0

    def vec_angle(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        mag = math.hypot(ux, uy) * math.hypot(vx, vy)
        ang = math.acos(max(-1.0, min(1.0, dot / mag))) if mag > 1e-12 else 0.0
        return -ang if (ux * vy - uy * vx) < 0 else ang

    vx0, vy0 = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx1, vy1 = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta1 = vec_angle(1.0, 0.0, vx0, vy0)
    dtheta = vec_angle(vx0, vy0, vx1, vy1)
    if not sweep and dtheta > 0:
        dtheta -= 2.0 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2.0 * math.pi

    pts = []
    for i in range(1, steps + 1):
        ang = theta1 + dtheta * (i / steps)
        ca, sa = math.cos(ang), math.sin(ang)
        x = cphi * (rx * ca) - sphi * (ry * sa) + cx
        y = sphi * (rx * ca) + cphi * (ry * sa) + cy
        pts.append((x, y))
    return pts


def parse_path_geometry(d: str, mat: tuple[float, ...]):
    """Parse SVG path data into anchor count, subpaths boxes, and straight segments."""
    tokens = PATH_TOKEN_RE.findall(d or "")
    idx = 0
    cmd = None
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    prev_ctrl = None
    anchors = 0
    subpath_pts: list[list[tuple[float, float]]] = []
    current_pts: list[tuple[float, float]] = []
    lines: list[tuple[float, float, tuple[float, float], tuple[float, float]]] = []

    def next_f() -> float:
        nonlocal idx
        val = float(tokens[idx])
        idx += 1
        return val

    def add_line(p_a, p_b):
        ta, tb = apply_mat(mat, p_a[0], p_a[1]), apply_mat(mat, p_b[0], p_b[1])
        dx, dy = tb[0] - ta[0], tb[1] - ta[1]
        length = math.hypot(dx, dy)
        if length > 1e-6:
            ang = math.degrees(math.atan2(dy, dx)) % 180.0
            lines.append((ang, length, ta, tb))

    while idx < len(tokens):
        if tokens[idx].isalpha():
            cmd = tokens[idx]
            idx += 1
            if cmd in ("Z", "z"):
                if current_pts:
                    add_line(cur, start)
                    cur = start
                    subpath_pts.append(current_pts)
                    current_pts = []
                prev_ctrl = None
                continue
        if cmd is None:
            break
        rel = cmd.islower()
        up = cmd.upper()
        try:
            if up == "M":
                if current_pts:
                    subpath_pts.append(current_pts)
                    current_pts = []
                x, y = next_f(), next_f()
                cur = (cur[0] + x, cur[1] + y) if rel else (x, y)
                start = cur
                anchors += 1
                current_pts.append(apply_mat(mat, cur[0], cur[1]))
                cmd = "l" if rel else "L"
                prev_ctrl = None
            elif up == "L":
                x, y = next_f(), next_f()
                nxt = (cur[0] + x, cur[1] + y) if rel else (x, y)
                add_line(cur, nxt)
                cur = nxt
                anchors += 1
                current_pts.append(apply_mat(mat, cur[0], cur[1]))
                prev_ctrl = None
            elif up == "H":
                x = next_f()
                nxt = (cur[0] + x, cur[1]) if rel else (x, cur[1])
                add_line(cur, nxt)
                cur = nxt
                anchors += 1
                current_pts.append(apply_mat(mat, cur[0], cur[1]))
                prev_ctrl = None
            elif up == "V":
                y = next_f()
                nxt = (cur[0], cur[1] + y) if rel else (cur[0], y)
                add_line(cur, nxt)
                cur = nxt
                anchors += 1
                current_pts.append(apply_mat(mat, cur[0], cur[1]))
                prev_ctrl = None
            elif up == "C":
                x1, y1, x2, y2, x, y = (next_f() for _ in range(6))
                if rel:
                    p1, p2, nxt = (cur[0] + x1, cur[1] + y1), (cur[0] + x2, cur[1] + y2), (cur[0] + x, cur[1] + y)
                else:
                    p1, p2, nxt = (x1, y1), (x2, y2), (x, y)
                for pt in sample_cubic(cur, p1, p2, nxt):
                    current_pts.append(apply_mat(mat, pt[0], pt[1]))
                prev_ctrl = p2
                cur = nxt
                anchors += 1
            elif up == "S":
                x2, y2, x, y = (next_f() for _ in range(4))
                p1 = (2 * cur[0] - prev_ctrl[0], 2 * cur[1] - prev_ctrl[1]) if prev_ctrl else cur
                if rel:
                    p2, nxt = (cur[0] + x2, cur[1] + y2), (cur[0] + x, cur[1] + y)
                else:
                    p2, nxt = (x2, y2), (x, y)
                for pt in sample_cubic(cur, p1, p2, nxt):
                    current_pts.append(apply_mat(mat, pt[0], pt[1]))
                prev_ctrl = p2
                cur = nxt
                anchors += 1
            elif up == "Q":
                x1, y1, x, y = (next_f() for _ in range(4))
                if rel:
                    p1, nxt = (cur[0] + x1, cur[1] + y1), (cur[0] + x, cur[1] + y)
                else:
                    p1, nxt = (x1, y1), (x, y)
                for pt in sample_quad(cur, p1, nxt):
                    current_pts.append(apply_mat(mat, pt[0], pt[1]))
                prev_ctrl = p1
                cur = nxt
                anchors += 1
            elif up == "T":
                x, y = next_f(), next_f()
                p1 = (2 * cur[0] - prev_ctrl[0], 2 * cur[1] - prev_ctrl[1]) if prev_ctrl else cur
                nxt = (cur[0] + x, cur[1] + y) if rel else (x, y)
                for pt in sample_quad(cur, p1, nxt):
                    current_pts.append(apply_mat(mat, pt[0], pt[1]))
                prev_ctrl = p1
                cur = nxt
                anchors += 1
            elif up == "A":
                rx, ry, rot, large, sweep, x, y = (next_f() for _ in range(7))
                nxt = (cur[0] + x, cur[1] + y) if rel else (x, y)
                for pt in sample_arc(cur, rx, ry, rot, int(large), int(sweep), nxt):
                    current_pts.append(apply_mat(mat, pt[0], pt[1]))
                cur = nxt
                anchors += 1
                prev_ctrl = None
            else:
                break
        except (IndexError, ValueError):
            break

    if current_pts:
        subpath_pts.append(current_pts)
    boxes = []
    for pts in subpath_pts:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return anchors, boxes, lines


def bbox_union(boxes: list[tuple[float, float, float, float]]):
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def audit(path: str, bg: str | None = None) -> dict:
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    root = ET.fromstring(raw)

    findings: list[dict[str, str]] = []

    def add(level: str, code: str, msg: str) -> None:
        findings.append({"level": level, "code": code, "message": msg})

    info: dict = {"file": os.path.basename(path), "bytes": os.path.getsize(path)}

    # --- Structure & viewBox ---
    vb_raw = root.get("viewBox")
    vb = None
    if not vb_raw:
        add("FAIL", "no-viewbox", 'Missing viewBox. Add an integer viewBox="0 0 W H" so the logo scales cleanly.')
    else:
        nums = [float(n) for n in NUM_RE.findall(vb_raw)]
        if len(nums) != 4 or nums[2] <= 0 or nums[3] <= 0:
            add("FAIL", "invalid-viewbox", f"Invalid viewBox={vb_raw!r}; width and height must be positive.")
        else:
            vb = nums
            info["viewBox"] = vb
            aspect = round(vb[2] / vb[3], 3)
            info["aspect"] = aspect
            info["aspect_class"] = (
                "tall" if aspect < 0.8 else
                "square" if aspect <= 1.25 else
                "wide" if aspect <= 2.5 else
                "horizontal" if aspect <= 4.5 else "extra-wide"
            )
            if any(abs(v - round(v)) > 1e-6 for v in vb):
                add("INFO", "fractional-viewbox", "viewBox uses fractional numbers; integer canvases align cleanly.")

    # Walk tree with inherited fill/stroke/transform (skip <defs>)
    counts: dict[str, int] = {}
    colors_seen: list[str] = []
    shape_boxes: list[tuple[str, tuple[float, float, float, float], str | None]] = []
    subpath_boxes: list[tuple[float, float, float, float]] = []
    all_lines: list[tuple[float, float, tuple[float, float], tuple[float, float]]] = []
    total_anchors = 0
    stroked_elements = 0
    thin_strokes: list[float] = []

    def record_color(c: str | None) -> None:
        if c and c not in colors_seen:
            colors_seen.append(c)

    def walk(el: ET.Element, mat: tuple[float, ...], inh_fill: str | None, inh_stroke: str | None, inh_sw: float) -> None:
        nonlocal total_anchors, stroked_elements
        tag = local_tag(el.tag)
        counts[tag] = counts.get(tag, 0) + 1
        if tag in ("defs", "clipPath", "mask", "title", "desc", "metadata"):
            for child in el:
                c_tag = local_tag(child.tag)
                counts[c_tag] = counts.get(c_tag, 0) + 1
            return

        el_id = el.get("id", "")
        if el_id.startswith("construction-grid-"):
            return

        props = parse_style(el)
        cur_mat = mat_mul(mat, parse_transform(el.get("transform")))
        raw_fill = props.get("fill", el.get("fill"))
        raw_stroke = props.get("stroke", el.get("stroke"))
        raw_sw = props.get("stroke-width", el.get("stroke-width"))

        fill = inh_fill if raw_fill is None else ("none" if raw_fill.strip().lower() == "none" else raw_fill.strip())
        stroke = inh_stroke if raw_stroke is None else ("none" if raw_stroke.strip().lower() == "none" else raw_stroke.strip())
        sw = inh_sw
        if raw_sw:
            m_sw = NUM_RE.search(raw_sw)
            if m_sw:
                sw = float(m_sw.group(0))

        is_shape = tag in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line")
        if is_shape:
            has_fill = fill != "none" and tag not in ("line", "polyline")
            has_stroke = stroke is not None and stroke != "none"
            fill_norm = normalize_color(fill) if has_fill else None
            stroke_norm = normalize_color(stroke) if has_stroke else None
            if has_fill:
                record_color(fill_norm)
            if has_stroke:
                stroked_elements += 1
                record_color(stroke_norm)
                scale_est = math.hypot(cur_mat[0], cur_mat[1])
                eff_sw = sw * scale_est
                if eff_sw > 0:
                    thin_strokes.append(eff_sw)

            el_boxes: list[tuple[float, float, float, float]] = []
            pad = (sw * math.hypot(cur_mat[0], cur_mat[1]) / 2.0) if has_stroke else 0.0

            if tag == "path":
                anc, sboxes, lines = parse_path_geometry(el.get("d", ""), cur_mat)
                total_anchors += anc
                el_boxes.extend(sboxes)
                all_lines.extend(lines)
            elif tag == "rect":
                x = float(el.get("x", "0"))
                y = float(el.get("y", "0"))
                w = float(el.get("width", "0"))
                h = float(el.get("height", "0"))
                if w > 0 and h > 0:
                    corners = [apply_mat(cur_mat, px, py) for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
                    xs, ys = [p[0] for p in corners], [p[1] for p in corners]
                    el_boxes.append((min(xs), min(ys), max(xs), max(ys)))
                    total_anchors += 4
            elif tag == "circle":
                cx = float(el.get("cx", "0"))
                cy = float(el.get("cy", "0"))
                r = float(el.get("r", "0"))
                if r > 0:
                    pts = [apply_mat(cur_mat, cx + r * math.cos(t), cy + r * math.sin(t)) for t in (i * math.pi / 8 for i in range(16))]
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    el_boxes.append((min(xs), min(ys), max(xs), max(ys)))
                    total_anchors += 4
            elif tag == "ellipse":
                cx = float(el.get("cx", "0"))
                cy = float(el.get("cy", "0"))
                rx = float(el.get("rx", "0"))
                ry = float(el.get("ry", "0"))
                if rx > 0 and ry > 0:
                    pts = [apply_mat(cur_mat, cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in (i * math.pi / 8 for i in range(16))]
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    el_boxes.append((min(xs), min(ys), max(xs), max(ys)))
                    total_anchors += 4
            elif tag in ("polygon", "polyline"):
                nums = [float(n) for n in NUM_RE.findall(el.get("points", ""))]
                pts = [apply_mat(cur_mat, nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
                if pts:
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    el_boxes.append((min(xs), min(ys), max(xs), max(ys)))
                    total_anchors += len(pts)
                    pairs = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if tag == "polygon" and len(pts) > 2 else [])
                    for a, b in pairs:
                        dx, dy = b[0] - a[0], b[1] - a[1]
                        ln = math.hypot(dx, dy)
                        if ln > 1e-6:
                            all_lines.append((math.degrees(math.atan2(dy, dx)) % 180.0, ln, a, b))
            elif tag == "line":
                p1 = apply_mat(cur_mat, float(el.get("x1", "0")), float(el.get("y1", "0")))
                p2 = apply_mat(cur_mat, float(el.get("x2", "0")), float(el.get("y2", "0")))
                el_boxes.append((min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])))
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                ln = math.hypot(dx, dy)
                if ln > 1e-6:
                    all_lines.append((math.degrees(math.atan2(dy, dx)) % 180.0, ln, p1, p2))
                total_anchors += 2

            padded = [(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad) for b in el_boxes]
            subpath_boxes.extend(padded)
            ub = bbox_union(padded)
            if ub and (has_fill or has_stroke):
                paint = fill_norm if has_fill else ("url" if (fill and "url(" in fill.lower()) else stroke_norm)
                shape_boxes.append((tag, ub, paint))

        for child in el:
            walk(child, cur_mat, fill, stroke, sw)

    walk(root, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), "#000000", None, 1.0)

    # --- Hard floor checks ---
    if counts.get("text", 0) or counts.get("tspan", 0):
        add("FAIL", "live-text", "Contains <text>/<tspan>: convert final logo letterforms to outlined paths.")
    if counts.get("image", 0):
        add("FAIL", "raster-image", "Contains embedded <image>: final logo masters must be pure vector.")
    if counts.get("foreignObject", 0):
        add("FAIL", "foreign-object", "Contains <foreignObject>: non-portable HTML inside SVG.")
    if counts.get("filter", 0):
        add("WARN", "filter", "Uses SVG <filter> (blur/shadow/glow): fails in print and renders inconsistently.")
    if counts.get("mask", 0) or counts.get("clipPath", 0):
        add("INFO", "mask-or-clip", "Uses <mask> or <clipPath>: bake cutouts into compound paths for production masters.")
    if not counts.get("title", 0):
        add("INFO", "no-title", "No <title> element: add <title>Brand logo</title> for accessibility.")
    if re.search(r"\d+\.\d{4,}", raw):
        add("INFO", "excess-precision", "Found coordinates with 4+ decimals: round to 0 to 2 decimals.")
    for marker in ("inkscape:", "sodipodi:", "sketch:", "data-name"):
        if marker in raw:
            add("INFO", "editor-metadata", f"Found editor metadata ({marker!r}): strip cruft before shipping.")
            break

    # --- Color & accessibility checks ---
    grads = counts.get("linearGradient", 0) + counts.get("radialGradient", 0)
    info["colors"] = colors_seen
    info["gradients"] = grads
    if len(colors_seen) == 0 and grads == 0:
        add("WARN", "no-paint", "No visible fill or stroke colors detected.")
    elif len(colors_seen) > 3:
        add("WARN", "many-colors", f"{len(colors_seen)} distinct colors ({', '.join(colors_seen)}). Target <= 3 colors for recall and print.")
    if grads:
        add("WARN", "gradient", f"{grads} gradient(s) detected. Maintain a flat-color master for print and 16 px scaling.")
    if re.search(r'(?:fill-|stroke-)?opacity\s*[:=]\s*"?\s*0?\.\d+', raw):
        add("INFO", "transparency", "Uses partial opacity: provide a solid-color fallback for print and embroidery.")

    # Fake white knockouts check
    canvas_area = (vb[2] * vb[3]) if vb else None
    fake_knockouts = 0
    for i, (_, bb_w, c_w) in enumerate(shape_boxes):
        if not c_w or relative_luminance(c_w) < 0.92:
            continue
        for _, bb_c, c_c in shape_boxes[:i]:
            if c_c and relative_luminance(c_c) < 0.85:
                if bb_w[0] >= bb_c[0] - 0.5 and bb_w[1] >= bb_c[1] - 0.5 and bb_w[2] <= bb_c[2] + 0.5 and bb_w[3] <= bb_c[3] + 0.5:
                    area_c = (bb_c[2] - bb_c[0]) * (bb_c[3] - bb_c[1])
                    if not (canvas_area and area_c >= 0.78 * canvas_area):
                        fake_knockouts += 1
                    break
    if fake_knockouts:
        add(
            "WARN",
            "fake-white-knockout",
            f"{fake_knockouts} white shape(s) painted on top of darker shapes. Replace with real fill-rule='evenodd' cutouts.",
        )

    # Contrast checks (light, dark, and optional custom bg)
    if colors_seen:
        non_white = [c for c in colors_seen if relative_luminance(c) < 0.9]
        all_light = len(non_white) == 0
        if bg:
            bgc = normalize_color(bg)
            if bgc:
                low = [f"{c} ({contrast_ratio(c, bgc):.1f}:1)" for c in colors_seen if contrast_ratio(c, bgc) < 3.0]
                if low:
                    add("WARN", "low-contrast", f"Contrast < 3:1 against {bgc}: {', '.join(low)}.")
        else:
            if not all_light:
                low_light = [f"{c} ({contrast_ratio(c, '#FFFFFF'):.1f}:1)" for c in non_white if contrast_ratio(c, "#FFFFFF") < 3.0]
                if low_light:
                    add("INFO", "low-light-contrast", f"Low contrast on white (#FFFFFF): {', '.join(low_light)}. Pair with dark ground or darken.")
            low_dark = [f"{c} ({contrast_ratio(c, '#111111'):.1f}:1)" for c in colors_seen if contrast_ratio(c, "#111111") < 3.0]
            if low_dark and len(low_dark) == len(colors_seen):
                add("INFO", "needs-dark-variant", "All colors have < 3:1 contrast on #111111; ensure a reversed or light-tinted dark-mode variant is shipped.")

        # Greyscale luminance separation (for colorblindness)
        distinct_hues = [c for c in colors_seen if c not in ("#000000", "#FFFFFF")]
        if len(distinct_hues) >= 2:
            lums = sorted((relative_luminance(c), c) for c in distinct_hues)
            close_pairs = []
            for idx_l in range(len(lums) - 1):
                if abs(lums[idx_l + 1][0] - lums[idx_l][0]) < 0.08:
                    close_pairs.append(f"{lums[idx_l][1]}/{lums[idx_l + 1][1]}")
            if close_pairs:
                add(
                    "INFO",
                    "greyscale-luminance-close",
                    f"Multi-color pair(s) have similar perceived lightness ({', '.join(close_pairs)}); verify they separate in greyscale/colorblind views.",
                )

    # --- Strokes, geometry, angles, 16 px thresholds, optical balance ---
    info["anchors"] = total_anchors
    info["stroked_elements"] = stroked_elements
    if stroked_elements:
        add("INFO", "unexpanded-strokes", f"{stroked_elements} element(s) use strokes: expand to filled paths in production masters.")

    if vb:
        x0, y0, w, h = vb
        size = max(w, h)
        min_dim = min(w, h)
        is_symbol = info["aspect_class"] in ("square", "tall")

        if is_symbol and total_anchors > 80:
            add("WARN", "high-complexity", f"{total_anchors} anchors on a symbol (target <= 25 minimalist, <= 60 rich). Simplify silhouette.")
        elif is_symbol and total_anchors > 45:
            add("INFO", "moderate-complexity", f"{total_anchors} anchors on a symbol; verify every anchor earns its place.")

        # Minimum stroke survival at 16 px
        if is_symbol and thin_strokes:
            min_sw = min(thin_strokes)
            if min_sw < min_dim * 0.06:
                add(
                    "WARN",
                    "thin-stroke-16px",
                    f"Thinnest stroke is {min_sw:.1f} units ({100 * min_sw / min_dim:.1f}% of canvas). Target >= 8% for 16 px survival.",
                )

        # Near-miss angles
        near = []
        for ang, ln, a, _ in all_lines:
            if ln < size * 0.04:
                continue
            closest = min(CLEAN_ANGLES, key=lambda c: abs(c - ang))
            dev = abs(closest - ang)
            if 0.3 < dev <= 3.0:
                near.append((round(ang, 1), closest % 180, round(ln, 1), a))
        if near:
            sample = "; ".join(f"{n[0]} deg (-> {n[1]} deg) at ({n[3][0]:.0f},{n[3][1]:.0f})" for n in near[:5])
            add("WARN", "near-miss-angle", f"{len(near)} edge(s) are 0.3 to 3 deg off a clean axis: {sample}.")

        # Tiny sub-shapes that disappear at 16 to 24 px
        ref_size = (min_dim / 32.0) if is_symbol else (h / 24.0)
        tiny = [
            bb for bb in subpath_boxes
            if max(bb[2] - bb[0], bb[3] - bb[1]) < ref_size and (bb[2] - bb[0]) * (bb[3] - bb[1]) > 0
        ]
        if tiny:
            add(
                "WARN",
                "tiny-detail-16px",
                f"{len(tiny)} sub-shape(s) smaller than {ref_size:.1f} units (~0.5 px at 16 px). Enlarge, remove, or ship a 16 px micro-cut.",
            )

        # Bounding box, clipping, golden fill ratio, optical centering
        bb = bbox_union(subpath_boxes)
        if bb:
            left, top = bb[0] - x0, bb[1] - y0
            right, bottom = x0 + w - bb[2], y0 + h - bb[3]
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            fill_linear = max(bw / w, bh / h)
            fill_area = (bw * bh) / (w * h)
            info["content_bbox"] = [round(v, 2) for v in bb]
            info["margins"] = {"left": round(left, 1), "right": round(right, 1), "top": round(top, 1), "bottom": round(bottom, 1)}
            info["linear_fill_ratio"] = round(fill_linear, 3)
            info["bbox_area_ratio"] = round(fill_area, 3)

            tol = size * 0.01
            if min(left, right, top, bottom) < -tol:
                add("FAIL", "viewbox-overflow", "Artwork extends past viewBox and will clip.")
            if is_symbol and fill_linear < 0.45:
                add("INFO", "small-in-canvas", f"Mark spans only {fill_linear*100:.0f}% of canvas (golden app-icon sweet spot ~62%, tight symbol ~80 to 90%).")
            if abs(left - right) > w * 0.04:
                add("INFO", "off-center-x", f"Horizontal margins differ (L={left:.1f}, R={right:.1f}); confirm intentional asymmetric centroid shift.")
            if abs(top - bottom) > h * 0.04:
                add("INFO", "off-center-y", f"Vertical margins differ (T={top:.1f}, B={bottom:.1f}); confirm intentional 2 to 4% optical lift.")

        if info["aspect_class"] == "tall":
            add("INFO", "tall-symbol", "Aspect < 0.8:1 fits poorly in square favicons and circular avatars.")
        elif info["aspect_class"] == "extra-wide":
            add("INFO", "extra-wide-lockup", "Aspect > 4.5:1 shrinks poorly; pair with a stacked lockup and standalone symbol.")

    score = 100
    for f in findings:
        score -= {"FAIL": 25, "WARN": 8, "INFO": 1}[f["level"]]
    info["score"] = max(0, score)
    info["findings"] = findings
    return info


def print_report(info: dict) -> None:
    print(f"\n=== {info['file']} ({info['bytes']} bytes) ===")
    vb = info.get("viewBox")
    if vb:
        print(f"viewBox: {vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g} | aspect: {info.get('aspect')} ({info.get('aspect_class')})")
    colors = ", ".join(info.get("colors", [])) or "none"
    print(f"colors ({len(info.get('colors', []))}): {colors} | gradients: {info.get('gradients', 0)} | anchors: {info.get('anchors')}")
    if info.get("margins"):
        m = info["margins"]
        print(
            f"margins: L={m['left']} R={m['right']} T={m['top']} B={m['bottom']} | "
            f"linear fill: {info.get('linear_fill_ratio', 0)*100:.1f}% | area fill: {info.get('bbox_area_ratio', 0)*100:.1f}%"
        )
    order = {"FAIL": 0, "WARN": 1, "INFO": 2}
    if not info["findings"]:
        print("OK: zero issues found")
    for f in sorted(info["findings"], key=lambda x: order[x["level"]]):
        print(f"  [{f['level']:4s}] {f['code']}: {f['message']}")
    print(f"craft score: {info['score']}/100")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--bg", help="optional custom background hex color for contrast testing")
    args = ap.parse_args()

    results = []
    rc = 0
    for path in args.files:
        try:
            res = audit(path, bg=args.bg)
            results.append(res)
            if any(f["level"] == "FAIL" for f in res["findings"]):
                rc = 1
        except Exception as exc:
            rc = 1
            results.append({"file": path, "error": str(exc)})

    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for res in results:
            if "error" in res:
                print(f"\n=== {res['file']} ===\n  [FAIL] parse-error: {res['error']}")
            else:
                print_report(res)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
