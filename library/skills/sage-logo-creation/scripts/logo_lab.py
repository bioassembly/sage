#!/usr/bin/env python3
"""Offline visual stress-test lab, local PNG auto-renderer, and production logo kit exporter.

Subcommands:
  sheet   Build a self-contained HTML stress-test laboratory for 1 to 4 SVG logo concepts.
  render  Render SVGs to transparent PNGs at exact sizes using the best available local tool.
  export  Export color/mono/reversed/currentColor SVGs, adaptive dark-mode favicon.svg,
          G2 squircle app icons, PNG icons, multi-size favicon.ico, webmanifest, and HTML snippet.

Examples:
  python3 logo_lab.py sheet a.svg b.svg c.svg --names "A" "B" "C" --grid golden -o stress-test.html
  python3 logo_lab.py render a.svg --sizes 512,64,16 --out-dir renders
  python3 logo_lab.py render --which
  python3 logo_lab.py export master.svg --name "acme" --brand-color "#0F766E" --out-dir dist/acme-kit
"""
from __future__ import annotations

import argparse
import base64
import copy
import html
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import logo_audit  # noqa: E402
import logo_geometry  # noqa: E402

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def data_uri_svg(svg_text: str) -> str:
    encoded = base64.b64encode(svg_text.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def parse_viewbox(root: ET.Element) -> tuple[float, float, float, float]:
    vb = root.get("viewBox")
    if vb:
        nums = [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", vb)]
        if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
            return nums[0], nums[1], nums[2], nums[3]
    w = float((root.get("width") or "256").replace("px", ""))
    h = float((root.get("height") or "256").replace("px", ""))
    return 0.0, 0.0, w, h


def recolor_svg(svg_text: str, target_color: str, title: str | None = None) -> str:
    """Recolor all visible fills and strokes in an SVG to one solid color (or currentColor)."""
    root = ET.fromstring(svg_text)
    if title:
        for child in list(root):
            if logo_audit.local_tag(child.tag) == "title":
                root.remove(child)
        t_el = ET.Element(f"{{{SVG_NS}}}title")
        t_el.text = title
        root.insert(0, t_el)

    # Strip gradients/style blocks that override solid mono fills
    for parent in root.iter():
        for child in list(parent):
            if logo_audit.local_tag(child.tag) in ("linearGradient", "radialGradient"):
                parent.remove(child)

    shapes = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line"}
    for el in root.iter():
        tag = logo_audit.local_tag(el.tag)
        if tag in ("defs", "title", "desc", "metadata"):
            continue
        style = el.get("style", "")
        if style:
            new_rules = []
            for part in style.split(";"):
                if ":" not in part:
                    continue
                k, v = part.split(":", 1)
                kl, vl = k.strip().lower(), v.strip().lower()
                if kl == "fill" and vl not in ("none", "transparent"):
                    new_rules.append(f"fill:{target_color}")
                elif kl == "stroke" and vl not in ("none", "transparent"):
                    new_rules.append(f"stroke:{target_color}")
                else:
                    new_rules.append(f"{k.strip()}:{v.strip()}")
            el.set("style", ";".join(new_rules))

        fill = el.get("fill")
        stroke = el.get("stroke")
        if fill is not None and fill.strip().lower() not in ("none", "transparent"):
            el.set("fill", target_color)
        elif tag in shapes and fill is None and tag not in ("line", "polyline") and not stroke:
            el.set("fill", target_color)
        if stroke is not None and stroke.strip().lower() not in ("none", "transparent"):
            el.set("stroke", target_color)

    return ET.tostring(root, encoding="unicode") + "\n"


def build_adaptive_favicon_svg(svg_text: str, light_color: str, dark_color: str, title: str) -> str:
    """Create a self-adapting SVG favicon responding to prefers-color-scheme."""
    mono = recolor_svg(svg_text, "currentColor", title=title)
    root = ET.fromstring(mono)
    style = ET.Element(f"{{{SVG_NS}}}style")
    style.text = (
        f"svg {{ color: {light_color}; }} "
        f"@media (prefers-color-scheme: dark) {{ svg {{ color: {dark_color}; }} }}"
    )
    insert_idx = 1 if len(root) > 0 and logo_audit.local_tag(root[0].tag) == "title" else 0
    root.insert(insert_idx, style)
    return ET.tostring(root, encoding="unicode") + "\n"


def build_contained_icon_svg(
    svg_text: str,
    bg_color: str,
    fg_color: str | None,
    container: str = "squircle",
    fill_ratio: float = logo_geometry.INV_PHI,
    title: str = "App icon",
) -> str:
    """Place a mark inside a G2 squircle or circle container at the golden 61.8% fill scale."""
    src_text = recolor_svg(svg_text, fg_color) if fg_color else svg_text
    src_root = ET.fromstring(src_text)
    vx, vy, vw, vh = parse_viewbox(src_root)

    out = ET.Element(f"{{{SVG_NS}}}svg", {
        "viewBox": "0 0 256 256",
        "role": "img",
        "aria-labelledby": "title",
    })
    t_el = ET.SubElement(out, f"{{{SVG_NS}}}title", {"id": "title"})
    t_el.text = title

    if container == "squircle":
        ET.SubElement(out, f"{{{SVG_NS}}}path", {
            "fill": bg_color,
            "d": logo_geometry.squircle_path(128.0, 128.0, 256.0, 256.0, n=4.6, samples=64),
        })
    elif container == "circle":
        ET.SubElement(out, f"{{{SVG_NS}}}circle", {"cx": "128", "cy": "128", "r": "128", "fill": bg_color})
    else:
        ET.SubElement(out, f"{{{SVG_NS}}}rect", {"x": "0", "y": "0", "width": "256", "height": "256", "fill": bg_color})

    target = 256.0 * fill_ratio
    scale = min(target / vw, target / vh)
    scaled_w, scaled_h = vw * scale, vh * scale
    tx = (256.0 - scaled_w) / 2.0 - vx * scale
    ty = (256.0 - scaled_h) / 2.0 - vy * scale

    g = ET.SubElement(out, f"{{{SVG_NS}}}g", {
        "transform": f"translate({logo_geometry.fmt(tx)} {logo_geometry.fmt(ty)}) scale({logo_geometry.fmt(scale, 4)})",
    })
    for child in src_root:
        if logo_audit.local_tag(child.tag) in ("title", "desc", "metadata"):
            continue
        g.append(copy.deepcopy(child))
    return ET.tostring(out, encoding="unicode") + "\n"


def detect_renderers() -> list[tuple[str, str]]:
    """Return available local SVG-to-PNG renderers in priority order."""
    found: list[tuple[str, str]] = []
    for name in ("rsvg-convert", "resvg", "inkscape"):
        exe = shutil.which(name)
        if exe:
            found.append((name, exe))
    if importlib.util.find_spec("cairosvg") is not None:
        found.append(("cairosvg", "python:cairosvg"))
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        exe = shutil.which(name)
        if exe:
            found.append(("chrome", exe))
            break
    for name in ("magick", "convert"):
        exe = shutil.which(name)
        if exe:
            found.append(("imagemagick", exe))
            break
    return found


def render_svg_to_png(
    svg_path: Path,
    out_png: Path,
    size: int,
    bg: str | None = None,
    renderer: tuple[str, str] | None = None,
) -> bool:
    """Render an SVG file to a PNG of width=size (preserving aspect ratio for non-square SVGs)."""
    renderers = [renderer] if renderer else detect_renderers()
    if not renderers:
        return False

    svg_text = svg_path.read_text(encoding="utf-8")
    root = ET.fromstring(svg_text)
    _, _, vw, vh = parse_viewbox(root)
    width = size
    height = max(1, round(size * (vh / vw)))
    out_png.parent.mkdir(parents=True, exist_ok=True)

    kind, exe = renderers[0]
    if kind == "rsvg-convert":
        cmd = [exe, "-w", str(width), "-h", str(height), "-o", str(out_png)]
        if bg:
            cmd.extend(["-b", bg])
        cmd.append(str(svg_path))
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return True
    if kind == "resvg":
        cmd = [exe, "-w", str(width), "-h", str(height)]
        if bg:
            cmd.extend(["--background", bg])
        cmd.extend([str(svg_path), str(out_png)])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return True
    if kind == "inkscape":
        cmd = [exe, str(svg_path), f"--export-type=png", f"--export-filename={out_png}", f"-w", str(width), f"-h", str(height)]
        if bg:
            cmd.append(f"--export-background={bg}")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return True
    if kind == "cairosvg":
        import cairosvg  # type: ignore

        kwargs = {"url": str(svg_path), "write_to": str(out_png), "output_width": width, "output_height": height}
        if bg:
            kwargs["background_color"] = bg
        cairosvg.svg2png(**kwargs)
        return True
    if kind == "chrome":
        uri = data_uri_svg(svg_text)
        bg_css = bg if bg else "transparent"
        page = (
            "<!doctype html><html><head><meta charset='utf-8'><style>"
            f"html,body{{margin:0;padding:0;width:{width}px;height:{height}px;overflow:hidden;background:{bg_css};}}"
            f"img{{display:block;width:{width}px;height:{height}px;object-fit:contain;}}"
            f"</style></head><body><img src='{uri}' alt=''></body></html>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            html_file = Path(tmp) / "render.html"
            profile_dir = Path(tmp) / "chrome-profile"
            html_file.write_text(page, encoding="utf-8")
            cmd = [
                exe,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--disable-crash-reporter",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                f"--user-data-dir={profile_dir}",
                f"--window-size={width},{height}",
                f"--screenshot={out_png.resolve()}",
            ]
            if not bg:
                cmd.append("--default-background-color=00000000")
            cmd.append(html_file.resolve().as_uri())
            proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
            if proc.returncode != 0:
                cmd[1] = "--headless"
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
        return out_png.is_file()
    if kind == "imagemagick":
        cmd = [exe, "-background", bg or "none", "-density", "384", str(svg_path), "-resize", f"{width}x{height}!", str(out_png)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return True
    return False


def write_png_ico(png_files: list[tuple[int, Path]], out_ico: Path) -> None:
    """Pack multiple PNG files (e.g. 16x16 and 32x32) into a valid multi-resolution ICO file."""
    entries = []
    for size, path in png_files:
        data = path.read_bytes()
        entries.append((size, data))
    count = len(entries)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    directory = bytearray()
    payload = bytearray()
    for size, data in entries:
        dim = 0 if size >= 256 else size
        directory.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    out_ico.write_bytes(header + bytes(directory) + bytes(payload))


def make_grid_overlay_data_uri(w: float, h: float, mode: str) -> str:
    root = ET.Element(f"{{{SVG_NS}}}svg", {"viewBox": f"0 0 {logo_geometry.fmt(w)} {logo_geometry.fmt(h)}"})
    root.append(logo_geometry.build_grid_group(w, h, mode=mode))
    return data_uri_svg(ET.tostring(root, encoding="unicode"))


def build_stress_sheet(
    svg_paths: list[Path],
    names: list[str] | None,
    grid_mode: str,
    brand_bg: str,
    out_html: Path,
) -> None:
    """Generate a self-contained offline HTML visual stress-test laboratory."""
    cards_html = []
    for idx, svg_path in enumerate(svg_paths):
        label = names[idx] if names and idx < len(names) else svg_path.stem
        svg_text = svg_path.read_text(encoding="utf-8")
        root = ET.fromstring(svg_text)
        _, _, vw, vh = parse_viewbox(root)
        info = logo_audit.audit(str(svg_path))

        uri_color = data_uri_svg(svg_text)
        uri_black = data_uri_svg(recolor_svg(svg_text, "#000000"))
        uri_white = data_uri_svg(recolor_svg(svg_text, "#FFFFFF"))
        grids = {m: make_grid_overlay_data_uri(vw, vh, m) for m in ("golden", "modular", "isometric", "polar")}

        findings_li = []
        for f in info.get("findings", []):
            lvl = f["level"].lower()
            findings_li.append(
                f"<li class='finding finding-{lvl}'><strong>{html.escape(f['level'])}</strong> "
                f"<code>{html.escape(f['code'])}</code>: {html.escape(f['message'])}</li>"
            )
        if not findings_li:
            findings_li.append("<li class='finding finding-ok'>Zero audit issues found.</li>")

        size_cells = "".join(
            f"<div class='size-cell'><img src='{uri_color}' style='width:{s}px;height:{s}px' alt=''>"
            f"<span>{s} px</span></div>"
            for s in (128, 64, 32, 24, 16)
        )

        card = f"""
<section class="concept-card" data-grid="{html.escape(grid_mode)}">
  <header class="card-head">
    <div>
      <h2>{html.escape(label)}</h2>
      <p class="meta">File: {html.escape(svg_path.name)}, Aspect: {info.get('aspect')}, Anchors: {info.get('anchors')}, Fill: {round(info.get('linear_fill_ratio', 0)*100, 1)}%</p>
    </div>
    <div class="score-badge">Craft {info.get('score', 0)}/100</div>
  </header>

  <div class="stage-grid">
    <div class="hero-stage">
      <img class="mark-img" src="{uri_color}" alt="{html.escape(label)}">
      <img class="grid-overlay grid-golden" src="{grids['golden']}" alt="">
      <img class="grid-overlay grid-modular" src="{grids['modular']}" alt="">
      <img class="grid-overlay grid-isometric" src="{grids['isometric']}" alt="">
      <img class="grid-overlay grid-polar" src="{grids['polar']}" alt="">
    </div>

    <div class="surface-matrix">
      <div class="tile light"><img src="{uri_color}" alt=""><span>Color on white</span></div>
      <div class="tile paper"><img src="{uri_color}" alt=""><span>Color on warm paper</span></div>
      <div class="tile dark"><img src="{uri_color}" alt=""><span>Color on dark UI</span></div>
      <div class="tile mono-light"><img src="{uri_black}" alt=""><span>Pure black</span></div>
      <div class="tile mono-dark"><img src="{uri_white}" alt=""><span>Reversed white</span></div>
      <div class="tile brand" style="background:{html.escape(brand_bg)}"><img src="{uri_white}" alt=""><span>On brand ground</span></div>
    </div>
  </div>

  <h3>Size ladder and 16 px pixel survival</h3>
  <div class="size-ladder">
    {size_cells}
    <div class="size-cell">
      <div class="pixel-zoom"><img src="{uri_color}" width="16" height="16" alt=""></div>
      <span>16 px (4x zoom)</span>
    </div>
  </div>

  <h3>Perceptual, optical, and colorblindness stress tests</h3>
  <div class="stress-row">
    <div class="stress-box"><img src="{uri_color}" style="filter:blur(2.5px)" alt=""><span>Squint blur (2.5 px)</span></div>
    <div class="stress-box"><img src="{uri_color}" style="filter:blur(4.5px)" alt=""><span>Heavy blur (4.5 px)</span></div>
    <div class="stress-box"><img src="{uri_color}" style="transform:scaleX(-1)" alt=""><span>Horizontal mirror</span></div>
    <div class="stress-box"><img src="{uri_color}" style="transform:rotate(180deg)" alt=""><span>180 deg flip</span></div>
    <div class="stress-box"><img src="{uri_color}" style="filter:url(#deuteranopia)" alt=""><span>Deuteranopia</span></div>
    <div class="stress-box"><img src="{uri_color}" style="filter:url(#achromatopsia)" alt=""><span>Greyscale luminance</span></div>
  </div>

  <h3>Real-world container and UI contexts</h3>
  <div class="context-row">
    <div class="ctx-item">
      <div class="tab-bar tab-light"><img src="{uri_color}" alt=""><span>{html.escape(label)}</span></div>
      <div class="tab-bar tab-dark"><img src="{uri_white}" alt=""><span>{html.escape(label)}</span></div>
      <span class="ctx-lbl">Browser tabs (16 px)</span>
    </div>
    <div class="ctx-item">
      <div class="app-squircle" style="background:{html.escape(brand_bg)}"><img src="{uri_white}" alt=""></div>
      <span class="ctx-lbl">App icon (61.8% fill)</span>
    </div>
    <div class="ctx-item">
      <div class="avatar-circle"><img src="{uri_color}" alt=""></div>
      <span class="ctx-lbl">Circular avatar</span>
    </div>
    <div class="ctx-item">
      <div class="checker-box"><img src="{uri_color}" alt=""></div>
      <span class="ctx-lbl">Transparency check</span>
    </div>
  </div>

  <h3>Automated audit findings</h3>
  <ul class="findings">{''.join(findings_li)}</ul>
</section>
"""
        cards_html.append(card)

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SAGE Logo Stress-Test Lab</title>
<style>
  :root {{ --bg:#f5f5f4; --card:#ffffff; --ink:#171717; --muted:#525252; --line:#e5e5e5; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:24px; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--ink); }}
  .topbar {{ display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; max-width:1280px; margin:0 auto 24px; }}
  .topbar h1 {{ margin:0; font-size:20px; }}
  .controls {{ display:flex; gap:8px; flex-wrap:wrap; }}
  button {{ border:1px solid var(--line); background:#fff; padding:6px 12px; border-radius:6px; cursor:pointer; font-size:13px; }}
  button.active {{ background:#111; color:#fff; border-color:#111; }}
  .grid-wrap {{ display:grid; gap:24px; max-width:1280px; margin:0 auto; }}
  .concept-card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:20px; }}
  .card-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:16px; border-bottom:1px solid var(--line); padding-bottom:12px; margin-bottom:16px; }}
  .card-head h2 {{ margin:0 0 4px; font-size:18px; }}
  .meta {{ margin:0; font-size:13px; color:var(--muted); }}
  .score-badge {{ background:#111; color:#fff; font-weight:600; font-size:13px; padding:6px 10px; border-radius:6px; white-space:nowrap; }}
  h3 {{ margin:20px 0 10px; font-size:13px; text-transform:uppercase; letter-spacing:0.04em; color:var(--muted); }}
  .stage-grid {{ display:grid; grid-template-columns:260px 1fr; gap:16px; align-items:stretch; }}
  @media (max-width:760px) {{ .stage-grid {{ grid-template-columns:1fr; }} }}
  .hero-stage {{ position:relative; width:256px; height:256px; border:1px solid var(--line); border-radius:8px; background:#fff; display:grid; place-items:center; overflow:hidden; }}
  .hero-stage img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:contain; }}
  .grid-overlay {{ display:none; pointer-events:none; }}
  [data-grid="golden"] .grid-golden,
  [data-grid="modular"] .grid-modular,
  [data-grid="isometric"] .grid-isometric,
  [data-grid="polar"] .grid-polar {{ display:block; }}
  .surface-matrix {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; }}
  .tile {{ border:1px solid var(--line); border-radius:8px; padding:14px 10px 10px; display:flex; flex-direction:column; align-items:center; justify-content:space-between; gap:8px; min-height:118px; }}
  .tile img {{ width:64px; height:64px; object-fit:contain; }}
  .tile span {{ font-size:11px; opacity:0.78; }}
  .tile.light {{ background:#ffffff; color:#111; }}
  .tile.paper {{ background:#f6f4ef; color:#111; }}
  .tile.dark {{ background:#0d1117; color:#e5e7eb; }}
  .tile.mono-light {{ background:#ffffff; color:#111; }}
  .tile.mono-dark {{ background:#000000; color:#fff; }}
  .tile.brand {{ color:#fff; }}
  .size-ladder {{ display:flex; flex-wrap:wrap; align-items:flex-end; gap:18px; padding:14px; border:1px solid var(--line); border-radius:8px; background:#fff; }}
  .size-cell {{ display:flex; flex-direction:column; align-items:center; gap:6px; font-size:11px; color:var(--muted); }}
  .size-cell img {{ object-fit:contain; display:block; }}
  .pixel-zoom {{ width:64px; height:64px; border:1px dashed var(--line); display:grid; place-items:center; background:#fafafa; }}
  .pixel-zoom img {{ width:64px; height:64px; image-rendering:pixelated; }}
  .stress-row {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; }}
  .stress-box {{ border:1px solid var(--line); border-radius:8px; padding:14px 10px; display:flex; flex-direction:column; align-items:center; gap:8px; background:#fff; }}
  .stress-box img {{ width:68px; height:68px; object-fit:contain; }}
  .stress-box span {{ font-size:11px; color:var(--muted); }}
  .context-row {{ display:flex; flex-wrap:wrap; gap:18px; align-items:flex-end; padding:14px; border:1px solid var(--line); border-radius:8px; background:#fafafa; }}
  .ctx-item {{ display:flex; flex-direction:column; align-items:center; gap:8px; }}
  .ctx-lbl {{ font-size:11px; color:var(--muted); }}
  .tab-bar {{ display:flex; align-items:center; gap:8px; padding:6px 12px; border-radius:8px 8px 0 0; font-size:12px; min-width:150px; border:1px solid var(--line); }}
  .tab-bar img {{ width:16px; height:16px; object-fit:contain; }}
  .tab-light {{ background:#ffffff; color:#111; }}
  .tab-dark {{ background:#1f2937; color:#f3f4f6; border-color:#374151; }}
  .app-squircle {{ width:72px; height:72px; border-radius:18px; display:grid; place-items:center; box-shadow:0 4px 12px rgba(0,0,0,0.12); }}
  .app-squircle img {{ width:45px; height:45px; object-fit:contain; }}
  .avatar-circle {{ width:72px; height:72px; border-radius:999px; background:#fff; border:1px solid var(--line); display:grid; place-items:center; }}
  .avatar-circle img {{ width:46px; height:46px; object-fit:contain; }}
  .checker-box {{ width:72px; height:72px; border-radius:8px; border:1px solid var(--line); display:grid; place-items:center; background-image:linear-gradient(45deg,#d4d4d4 25%,transparent 25%),linear-gradient(-45deg,#d4d4d4 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#d4d4d4 75%),linear-gradient(-45deg,transparent 75%,#d4d4d4 75%); background-size:16px 16px; background-position:0 0,0 8px,8px -8px,-8px 0; }}
  .checker-box img {{ width:54px; height:54px; object-fit:contain; }}
  .findings {{ margin:0; padding-left:18px; font-size:13px; line-height:1.5; }}
  .finding-fail strong {{ color:#dc2626; }}
  .finding-warn strong {{ color:#d97706; }}
  .finding-info strong {{ color:#2563eb; }}
  .finding-ok {{ color:#15803d; }}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <filter id="deuteranopia"><feColorMatrix type="matrix" values="0.625 0.375 0 0 0 0.7 0.3 0 0 0 0 0.3 0.7 0 0 0 0 0 1 0"/></filter>
    <filter id="achromatopsia"><feColorMatrix type="matrix" values="0.2126 0.7152 0.0722 0 0 0.2126 0.7152 0.0722 0 0 0.2126 0.7152 0.0722 0 0 0 0 0 1 0"/></filter>
  </defs>
</svg>
<div class="topbar">
  <h1>SAGE Logo Stress-Test Lab</h1>
  <div class="controls" id="grid-controls">
    <button data-set-grid="none">Grid: Off</button>
    <button data-set-grid="golden">Golden ratio</button>
    <button data-set-grid="modular">Modular 16x16</button>
    <button data-set-grid="isometric">Isometric 30/60</button>
    <button data-set-grid="polar">Polar 15 deg</button>
  </div>
</div>
<main class="grid-wrap">{''.join(cards_html)}</main>
<script>
  const cards = document.querySelectorAll('.concept-card');
  const buttons = document.querySelectorAll('[data-set-grid]');
  function setGrid(mode) {{
    cards.forEach(c => c.setAttribute('data-grid', mode));
    buttons.forEach(b => b.classList.toggle('active', b.getAttribute('data-set-grid') === mode));
  }}
  buttons.forEach(b => b.addEventListener('click', () => setGrid(b.getAttribute('data-set-grid'))));
  setGrid({json.dumps(grid_mode)});
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")


def export_kit(
    master_path: Path,
    name: str,
    brand_color: str,
    dark_color: str,
    icon_bg: str,
    dark_bg: str,
    micro_path: Path | None,
    out_dir: Path,
    no_png: bool,
) -> dict:
    """Export complete responsive, monochrome, dark-mode, and web-icon logo production kit."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9-]+", "-", name.strip().lower()).strip("-") or "logo"
    master_svg = master_path.read_text(encoding="utf-8")
    micro_svg = micro_path.read_text(encoding="utf-8") if micro_path else master_svg

    written: list[str] = []

    def write(rel: str, content: str) -> Path:
        dest = out_dir / rel
        dest.write_text(content, encoding="utf-8")
        written.append(rel)
        return dest

    write(f"{slug}-color.svg", master_svg)
    write(f"{slug}-black.svg", recolor_svg(master_svg, "#000000", title=f"{name} logo (black)"))
    write(f"{slug}-white.svg", recolor_svg(master_svg, "#FFFFFF", title=f"{name} logo (white)"))
    write(f"{slug}-mono.svg", recolor_svg(master_svg, brand_color, title=f"{name} logo (monochrome)"))
    write(f"{slug}-currentcolor.svg", recolor_svg(master_svg, "currentColor", title=f"{name} logo"))

    fav_svg_path = write("favicon.svg", build_adaptive_favicon_svg(micro_svg, brand_color, dark_color, title=f"{name} favicon"))
    app_light_path = write(
        "app-icon-light.svg",
        build_contained_icon_svg(master_svg, icon_bg, "#FFFFFF" if logo_audit.relative_luminance(icon_bg) < 0.35 else None, "squircle", title=f"{name} app icon"),
    )
    write(
        "app-icon-dark.svg",
        build_contained_icon_svg(master_svg, dark_bg, dark_color, "squircle", title=f"{name} dark app icon"),
    )
    write(
        "avatar-circle.svg",
        build_contained_icon_svg(master_svg, "#FFFFFF", None, "circle", title=f"{name} avatar"),
    )

    renderers = [] if no_png else detect_renderers()
    png_note = "skipped (--no-png)" if no_png else ("no local PNG renderer found" if not renderers else f"rendered via {renderers[0][0]}")
    if renderers:
        # Solid square icon source for opaque Apple Touch Icon (iOS rejects transparency)
        opaque_square = out_dir / ".tmp-apple-touch.svg"
        opaque_square.write_text(
            build_contained_icon_svg(master_svg, icon_bg, "#FFFFFF" if logo_audit.relative_luminance(icon_bg) < 0.35 else None, "square", title=f"{name} Apple touch icon"),
            encoding="utf-8",
        )
        try:
            fav16 = out_dir / "favicon-16.png"
            fav32 = out_dir / "favicon-32.png"
            render_svg_to_png(fav_svg_path, fav16, 16, renderer=renderers[0])
            render_svg_to_png(fav_svg_path, fav32, 32, renderer=renderers[0])
            render_svg_to_png(opaque_square, out_dir / "apple-touch-icon.png", 180, bg=icon_bg, renderer=renderers[0])
            render_svg_to_png(app_light_path, out_dir / "icon-192.png", 192, renderer=renderers[0])
            render_svg_to_png(app_light_path, out_dir / "icon-512.png", 512, renderer=renderers[0])
            render_svg_to_png(master_path, out_dir / f"{slug}-1024.png", 1024, renderer=renderers[0])
            write_png_ico([(16, fav16), (32, fav32)], out_dir / "favicon.ico")
            written.extend(["favicon-16.png", "favicon-32.png", "favicon.ico", "apple-touch-icon.png", "icon-192.png", "icon-512.png", f"{slug}-1024.png"])
        finally:
            opaque_square.unlink(missing_ok=True)

    manifest = {
        "name": name,
        "short_name": name,
        "theme_color": icon_bg,
        "background_color": dark_bg,
        "display": "standalone",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    write("site.webmanifest", json.dumps(manifest, indent=2) + "\n")
    write(
        "head-snippet.html",
        (
            '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
            '<link rel="icon" href="/favicon.ico" sizes="32x32">\n'
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
            '<link rel="manifest" href="/site.webmanifest">\n'
            f'<meta name="theme-color" content="{icon_bg}">\n'
        ),
    )
    return {"out_dir": str(out_dir), "files": written, "png_status": png_note}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_sheet = sub.add_parser("sheet", help="generate offline HTML stress-test laboratory")
    p_sheet.add_argument("files", nargs="+", type=Path)
    p_sheet.add_argument("--names", nargs="*")
    p_sheet.add_argument("--grid", choices=["none", "golden", "modular", "isometric", "polar"], default="golden")
    p_sheet.add_argument("--bg", default="#111827", help="brand surface hex for on-brand preview tiles")
    p_sheet.add_argument("-o", "--out", type=Path, default=Path("stress-test.html"))

    p_ren = sub.add_parser("render", help="render SVG files to PNGs at exact sizes")
    p_ren.add_argument("files", nargs="*", type=Path)
    p_ren.add_argument("--sizes", default="512,64,16", help="comma-separated pixel widths")
    p_ren.add_argument("--bg", help="optional solid background hex (default transparent)")
    p_ren.add_argument("--out-dir", type=Path, default=Path("renders"))
    p_ren.add_argument("--which", action="store_true", help="list available local PNG renderers")

    p_exp = sub.add_parser("export", help="export production responsive/dark-mode logo kit")
    p_exp.add_argument("master", type=Path)
    p_exp.add_argument("--name", default="Brand")
    p_exp.add_argument("--brand-color", default="#111111")
    p_exp.add_argument("--dark-color", default="#F5F5F5")
    p_exp.add_argument("--icon-bg", default="#111111")
    p_exp.add_argument("--dark-bg", default="#0D1117")
    p_exp.add_argument("--micro", type=Path, help="optional dedicated 16 px micro-mark SVG")
    p_exp.add_argument("--out-dir", type=Path, default=Path("logo-kit"))
    p_exp.add_argument("--no-png", action="store_true")

    args = ap.parse_args()

    if args.cmd == "sheet":
        build_stress_sheet(args.files, args.names, args.grid, args.bg, args.out)
        print(f"Wrote stress-test lab: {args.out}")
        return 0

    if args.cmd == "render":
        found = detect_renderers()
        if args.which:
            if not found:
                print("No local SVG-to-PNG renderer found.")
            else:
                for kind, exe in found:
                    print(f"{kind}: {exe}")
            return 0
        if not args.files:
            ap.error("render requires at least one SVG file (or --which)")
        if not found:
            print("No local SVG-to-PNG renderer found; open the HTML stress-test sheet in a browser instead.", file=sys.stderr)
            return 2
        sizes = [int(s.strip()) for s in args.sizes.split(",") if s.strip()]
        for svg_path in args.files:
            for sz in sizes:
                dest = args.out_dir / f"{svg_path.stem}-{sz}.png"
                render_svg_to_png(svg_path, dest, sz, bg=args.bg, renderer=found[0])
                print(f"Rendered {dest} ({sz} px via {found[0][0]})")
        return 0

    if args.cmd == "export":
        summary = export_kit(
            args.master,
            args.name,
            args.brand_color,
            args.dark_color,
            args.icon_bg,
            args.dark_bg,
            args.micro,
            args.out_dir,
            args.no_png,
        )
        print(json.dumps(summary, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
