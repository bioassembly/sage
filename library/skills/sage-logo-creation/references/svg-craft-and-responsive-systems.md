# SVG Craft, Color, Typography, and Responsive Systems

An AI agent writing raw SVG markup by hand is prone to coordinate drift, broken winding rules, bloated decimal precision, and font dependency bugs. Combine Python-computed geometry with strict vector engineering rules so every exported SVG is production-ready for web, mobile, print, vinyl cutting, and embroidery.

## 1. Master SVG File Standards

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" role="img" aria-labelledby="title">
  <title id="title">Brand Name logo</title>
  <g id="symbol">
    <path fill="#111111" fill-rule="evenodd" d="..."/>
  </g>
</svg>
```

### Mandatory Vector Rules

- **Clean integer `viewBox`:** Use `viewBox="0 0 256 256"` for standalone symbols and app marks. For horizontal lockups, keep height `256` and set clean integer width (for example `viewBox="0 0 960 256"`). Avoid fixed `width`/`height` mismatch unless explicitly exporting a pixel-locked icon.
- **Coordinate precision:** Round coordinates to integers or at most **1 to 2 decimal places** (`128`, `64.25`). Long floats (`127.999994`) bloat files and hide near-miss misalignments.
- **Primitives first, then clean paths:** Use `<circle>`, `<rect>`, `<polygon>` during prototyping; merge overlapping same-color shapes into clean `<path>` geometry (or compound paths with `fill-rule="evenodd"`) in final masters so there are zero anti-aliasing seams or hidden overlapping edges.
- **Real cutouts, never fake white overlays:** Carve holes using `fill-rule="evenodd"` or opposite winding inside one `<path>`. Painting a `#FFFFFF` shape on top of a `#111111` shape breaks immediately on dark mode, colored banners, and photos.
- **Fewest possible anchors:** Place cubic Bézier anchors at extrema (top, bottom, left, right) with horizontal/vertical handles. Aim for **<= 25 anchors** for minimalist geometric symbols and **<= 60 anchors** for rich pictorial marks.
- **Expand strokes in masters:** Strokes (`stroke-width`) are fast for prototyping, but cutters, embroidery machines, and some web pipelines scale strokes inconsistently. Convert final geometry to closed filled paths (compute outer + inner contours with `scripts/logo_geometry.py`, or run Inkscape `object-stroke-to-path;path-union` if available, or explicitly flag remaining strokes in handover notes).
- **No `<text>` in final masters:** System and web fonts vary across machines. Construct short wordmarks/monograms directly as custom path geometry, or outline licensed font glyphs via a vector tool before shipping final masters. During concept exploration only, `<text>` may be used if clearly labeled as draft.
- **Zero forbidden tags:** Never ship `<image>`, `<foreignObject>`, `<filter>` (drop shadows, Gaussian blur, glow), editor cruft (`inkscape:*`, `sodipodi:*`, `data-name`), or external `@import` URLs in a logo master.
- **Inline fills for portability:** Put `fill="#HEX"` directly on shapes for maximum tool compatibility. Provide a dedicated `*-currentcolor.svg` (`fill="currentColor"`) variant for UI components, and reserve `<style>` blocks strictly for self-adapting `favicon.svg` media queries.

## 2. The 4-Tier Responsive Logo System

Never shrink a complex full lockup mechanically down to 16 px. Build a **progressive reduction system** across 4 responsive tiers:

| Tier | Asset | Typical Target Size | Content and Craft Rules |
| --- | --- | --- | --- |
| **Tier 1: Master Lockup** | Horizontal (and Stacked) Symbol + Wordmark (+ optional Tagline) | `>= 160 px` wide (web hero, deck cover, letterhead, signage) | Full expression; tagline dropped below `220 px` wide |
| **Tier 2: Compact Lockup** | Horizontal Symbol + Wordmark (no tagline) | `100 to 160 px` wide (navbar header, footer, email sig) | Slightly looser letter tracking (+1 to 3%) if needed for crisp rendering |
| **Tier 3: Standalone Symbol** | Near-square Symbol or Monogram (`0.8:1` to `1.25:1`) | `32 to 512 px` (app icons, social avatars, GitHub org icon, merch stamp) | Optically centered inside container at **~61.8% golden fill ratio** (60 to 70% range) |
| **Tier 4: 16 px Micro-Mark / Favicon** | Dedicated simplified optical cut (`*-micro.svg`) | `16 to 32 px` (browser tab, pinned tab, terminal badge) | Snapped to a `16x16` or `32x32` pixel grid; drop subtle notches/interior lines; minimum stroke `>= 2 px` (`>= 12.5%` of 16 px); minimum negative gap `>= 1.5 to 2 px` (`>= 10%`) |

## 3. Dark Mode and Self-Adapting Favicons

Modern developer tools, mobile OS launchers, and browser tab bars switch automatically between light and dark themes. A dark logo on a dark browser tab disappears completely.

### Dark-Mode Color Adaptation Rules

1. **Pure Monochrome Swap:** Provide `#111111` (or `#000000`) for light surfaces and `#FFFFFF` (or `#F8F9FA`) for dark surfaces, thinning white-on-dark strokes by 2 to 6% to counteract optical irradiation.
2. **Brand Hue Lift on Dark UI:** Saturated deep colors (navy, forest green, burgundy) lose contrast on `#0D1117` or `#111111`. Define an explicit **Dark-Mode Brand Tint** (raising lightness and slightly reducing chroma) that meets **>= 3:1** contrast on `#111111` (`>= 4.5:1` for text).
3. **Container Visibility Device:** When a multi-color or delicate symbol must sit over arbitrary photos or unpredictable UI chrome, provide a **Tile / Squircle Container** variant (G2 squircle with 22% equivalent radius and ~61.8% golden mark fill).

### Self-Adapting SVG Favicon Pattern

Modern Chromium and Firefox browsers honor `@media (prefers-color-scheme: dark)` directly inside `favicon.svg`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
  <style>
    .mark { fill: #111111; }
    @media (prefers-color-scheme: dark) {
      .mark { fill: #F5F5F5; }
    }
  </style>
  <path class="mark" d="..."/>
</svg>
```

Always pair `favicon.svg` with legacy/Safari fallbacks: `favicon.ico` (16x16 + 32x32), `apple-touch-icon.png` (180x180 on solid opaque background, because iOS turns transparency black), and `site.webmanifest` (`icon-192.png`, `icon-512.png`). `scripts/logo_lab.py export` automates this entire web-icon set.

## 4. Color Strategy, Accessibility, and Print Truth

- **Order of operations:** Lock form in pure black and white first. Present greyscale concepts first. Introduce color only after the silhouette and concept are approved.
- **Color count discipline:** Target **1 primary brand color + neutral ink/paper**, or **2 colors**. Over 3 colors degrades recall and increases print/embroidery cost unless justified by a deliberate multi-module concept (Figma, Slack, NBC).
- **Own the category gap:** In tech and finance, blue is camouflage. Differentiate by picking an uncrowded hue (vermilion, deep forest, terracotta, ochre, stark monochrome) or an unusual hue-value pairing.
- **Value separation (colorblindness test):** Roughly 8% of men have red-green color vision deficiency. Adjacent colored parts inside a logo must differ in **perceived lightness (luminance)**, not just hue, so they remain distinct in pure greyscale and deuteranopia/protanopia simulation.
- **Contrast thresholds:** Aim for **>= 3:1** contrast ratio for graphic marks against primary light and dark backgrounds, and **>= 4.5:1** for any wordmark or small tagline text.
- **RGB vs. CMYK reality:** Electric cyan, neon green, and ultra-vivid orange fall outside the CMYK print gamut and print muddy on paper. Always test CMYK approximations early and specify HEX, RGB, whole-number CMYK, and approximate Pantone/spot notes.

## 5. Typography and Lockup Engineering

- **Never ship unmodified stock type as a wordmark:** Customize at least one structural detail (optical kerning, terminal cut angle, custom `a`/`g`/`e`/`R`, shared stroke radius with the symbol, or bespoke geometric construction) so no one can replicate the logo by simply typing the name.
- **Pairing principle (complement, not competition):**
  - Complex or expressive symbol -> restrained, neutral sans or clean editorial serif wordmark.
  - Ultra-minimal single-primitive symbol -> confident, custom-crafted wordmark carrying the voice.
  - Match geometric DNA subtly (share corner radius, stem thickness ratio, or cut angle between symbol and letters).
- **Optical letter kerning:** Equalize the *area* between letters, never mathematical box spacing. Round letters (`O`, `C`, `G`) sit closer to straight stems (`H`, `I`); diagonal pairs (`AV`, `To`, `LT`, `Va`, `We`) require deliberate kerning tweaks. Never track lowercase letters wide.
- **Lockup geometry formulas:**
  - **Horizontal lockup:** Symbol height = `1.0x` to `1.618x` wordmark cap height; align symbol optically to the cap-height/x-height band (not baseline + descenders); horizontal gap = `0.5x` to `0.8x` cap height (or `cap height / 1.618`).
  - **Stacked lockup:** Center symbol optically over wordmark; vertical gap = `0.5x` to `0.8x` cap height; symbol width typically `40%` to `65%` of wordmark width.
  - **Clear space:** Define clear space `X` directly from a visible element of the logo (for example, `1x` cap height or `0.5x` symbol height) so anyone can enforce margins without guessing pixels.
- **Minimum size floor:** Specify both digital and print minimums (typical baseline: Full Lockup `>= 120 px` / `30 mm`; Standalone Symbol `>= 24 px` / `8 mm`; Micro-Mark `16 px` / `5 mm`).
- **Font licensing:** Confirm commercial and logo/trademark usage rights before using any typeface. SIL Open Font License (OFL) families are generally safe for commercial logos; free "personal use" fonts are legally hazardous.
