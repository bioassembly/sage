import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "library/skills/sage-logo-creation/scripts"


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


logo_geometry = load_module("logo_geometry")
logo_audit = load_module("logo_audit")
logo_lab = load_module("logo_lab")


class LogoCreationToolkitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write_clean_golden_logo(self, name: str = "clean.svg") -> Path:
        arc = logo_geometry.annular_sector_path(128.0, 128.0, 96.0, 59.33, -45.0, 225.0)
        dot_x = 128.0 + 77.67 * 0.7071
        dot_y = 128.0 - 77.67 * 0.7071
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" role="img" aria-labelledby="title">\n'
            '  <title id="title">Orbit brand mark</title>\n'
            '  <g id="symbol">\n'
            f'    <path fill="#0F766E" d="{arc}"/>\n'
            f'    <circle cx="{logo_geometry.fmt(dot_x)}" cy="{logo_geometry.fmt(dot_y)}" r="18" fill="#0F766E"/>\n'
            '  </g>\n'
            '</svg>\n'
        )
        dest = self.dir / name
        dest.write_text(svg, encoding="utf-8")
        return dest

    def test_golden_and_optical_geometry_math(self):
        gold = logo_geometry.golden_series(base=104.0, steps=5, canvas=256.0)
        self.assertAlmostEqual(gold["phi"], 1.618034, places=5)
        self.assertAlmostEqual(gold["series"][1], 64.28, places=1)
        self.assertAlmostEqual(gold["golden_icon_footprint"], 158.22, places=1)

        opt = logo_geometry.optical_metrics(square_side=160.0, vertical_stroke=24.0, canvas=256.0)
        self.assertLess(opt["stroke_compensation"]["horizontal_stroke_range"][0], 24.0)
        self.assertGreater(opt["equal_visual_mass"]["circle_diameter"], 160.0)

        sq = logo_geometry.squircle_path(128.0, 128.0, 256.0, n=4.6, samples=32)
        self.assertTrue(sq.startswith("M ") and sq.endswith(" Z"))

        rr = logo_geometry.smooth_rounded_rect_path(16, 16, 224, 224, 48)
        self.assertEqual(rr.count(" C "), 4)

        pts = logo_geometry.regular_polygon_points(128, 128, 96, sides=6)
        self.assertEqual(len(pts), 6)

    def test_clean_svg_passes_audit_without_fail_or_warn(self):
        clean = self.write_clean_golden_logo()
        info = logo_audit.audit(str(clean))
        levels = {f["level"] for f in info["findings"]}
        self.assertNotIn("FAIL", levels)
        self.assertNotIn("WARN", levels)
        self.assertGreaterEqual(info["score"], 95)

    def test_flawed_svg_triggers_expected_audit_rules(self):
        flawed = self.dir / "flawed.svg"
        flawed.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">\n'
            '  <rect x="20" y="20" width="216" height="216" fill="#111111"/>\n'
            '  <rect x="70" y="70" width="116" height="116" fill="#FFFFFF"/>\n'
            '  <path d="M 10 10 L 200 194" stroke="#E11D48" stroke-width="4" fill="none"/>\n'
            '  <rect x="240" y="240" width="30" height="30" fill="#2563EB"/>\n'
            '  <circle cx="128" cy="128" r="2" fill="#16A34A"/>\n'
            '  <text x="20" y="40" fill="#F59E0B">BAD</text>\n'
            '  <image href="x.png" width="10" height="10"/>\n'
            '</svg>\n',
            encoding="utf-8",
        )
        info = logo_audit.audit(str(flawed))
        codes = {f["code"] for f in info["findings"]}
        self.assertIn("live-text", codes)
        self.assertIn("raster-image", codes)
        self.assertIn("viewbox-overflow", codes)
        self.assertIn("fake-white-knockout", codes)
        self.assertIn("near-miss-angle", codes)
        self.assertIn("tiny-detail-16px", codes)
        self.assertIn("thin-stroke-16px", codes)
        self.assertIn("many-colors", codes)

    def test_overlay_stress_sheet_and_production_export(self):
        clean = self.write_clean_golden_logo("orbit.svg")

        # Construction grid overlay
        grid_out = self.dir / "orbit-grid.svg"
        logo_geometry.overlay_svg(str(clean), mode="golden", out_path=str(grid_out))
        self.assertIn("construction-grid-golden", grid_out.read_text(encoding="utf-8"))

        # Stress-test HTML sheet
        sheet_html = self.dir / "stress-test.html"
        logo_lab.build_stress_sheet([clean], ["Orbit"], "golden", "#0F766E", sheet_html)
        html_text = sheet_html.read_text(encoding="utf-8")
        self.assertIn("SAGE Logo Stress-Test Lab", html_text)
        self.assertIn("deuteranopia", html_text)
        self.assertIn("16 px (4x zoom)", html_text)

        # Full export kit (runs PNG + ICO automatically when local renderer exists)
        kit_dir = self.dir / "orbit-kit"
        summary = logo_lab.export_kit(
            master_path=clean,
            name="Orbit",
            brand_color="#0F766E",
            dark_color="#5EEAD4",
            icon_bg="#0F766E",
            dark_bg="#0D1117",
            micro_path=None,
            out_dir=kit_dir,
            no_png=False,
        )
        for required in (
            "orbit-color.svg",
            "orbit-black.svg",
            "orbit-white.svg",
            "orbit-mono.svg",
            "orbit-currentcolor.svg",
            "favicon.svg",
            "app-icon-light.svg",
            "app-icon-dark.svg",
            "avatar-circle.svg",
            "site.webmanifest",
            "head-snippet.html",
        ):
            self.assertTrue((kit_dir / required).is_file(), f"missing {required}")

        fav_text = (kit_dir / "favicon.svg").read_text(encoding="utf-8")
        self.assertIn("prefers-color-scheme: dark", fav_text)

        # Every exported standalone SVG must pass logo_audit with zero FAILs
        for svg_name in ("orbit-color.svg", "orbit-black.svg", "orbit-white.svg", "orbit-mono.svg", "app-icon-light.svg"):
            res = logo_audit.audit(str(kit_dir / svg_name))
            self.assertFalse(any(f["level"] == "FAIL" for f in res["findings"]), f"FAIL in {svg_name}: {res['findings']}")

        if logo_lab.detect_renderers():
            ico_path = kit_dir / "favicon.ico"
            self.assertTrue(ico_path.is_file())
            ico_bytes = ico_path.read_bytes()
            reserved, ico_type, count = struct.unpack("<HHH", ico_bytes[:6])
            self.assertEqual((reserved, ico_type, count), (0, 1, 2))
            self.assertTrue((kit_dir / "apple-touch-icon.png").is_file())
            self.assertTrue((kit_dir / "icon-512.png").is_file())

    def test_cli_entrypoints_run_cleanly(self):
        clean = self.write_clean_golden_logo("cli.svg")
        res_geo = subprocess.run([sys.executable, str(SCRIPTS / "logo_geometry.py"), "golden"], check=True, capture_output=True, text=True)
        self.assertIn("golden_icon_footprint", json.loads(res_geo.stdout))
        res_aud = subprocess.run([sys.executable, str(SCRIPTS / "logo_audit.py"), str(clean), "--json"], check=True, capture_output=True, text=True)
        self.assertEqual(len(json.loads(res_aud.stdout)), 1)
        res_which = subprocess.run([sys.executable, str(SCRIPTS / "logo_lab.py"), "render", "--which"], check=True, capture_output=True, text=True)
        self.assertTrue(res_which.stdout.strip())


if __name__ == "__main__":
    unittest.main()
