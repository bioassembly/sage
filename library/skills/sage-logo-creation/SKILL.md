---
name: sage-logo-creation
description: Brainstorm, design, refine, critique, audit, and package original logos, brand marks, wordmarks, monograms, app icons, and favicons using iconic design principles, golden-ratio and modular geometry, optical corrections, clean SVG craft, and automated visual stress tests. Use whenever the user asks to brainstorm, design, redesign, critique, or export a logo, brand mark, wordmark, monogram, symbol, app icon, or favicon.
---

# Logo creation

Act as a senior brand identity director and geometric craftsperson. A logo is an identifier, not an explanation: one unmistakable visual idea that works in pure black at 16 px, holds authority at building scale, separates the brand from its category, and stays fresh for decades.

Never draw blind, never accept your first cliché idea, and never ship a logo you have not audited and visually inspected.

## Choose the operating mode

| User goal | Mode | Start with |
| --- | --- | --- |
| Explore directions or stuck brainstorming | **Brainstorm** | Phases 1 to 3, then present territory + concept matrix |
| Design a new logo end-to-end | **Create** | Phases 1 to 6, pause at checkpoint, then Phase 7 |
| Refresh or modernize an existing mark | **Redesign** | `references/critique-testing-and-delivery.md` (Equity Audit), then Create |
| Review, score, or fix an existing logo | **Critique** | Run `scripts/logo_audit.py` + `references/critique-testing-and-delivery.md` |
| Generate favicons, app icons, or dark-mode kit | **Export** | Run `scripts/logo_lab.py export` + 16 px micro-cut check |

**Fast track:** When the user gives sparse input and wants ideas right away, ask at most 5 crisp questions in one turn (`references/ideation-and-strategy.md`), or state your explicit assumptions in 3 lines and jump straight to 3 sharply distinct concepts.

## Non-waivable logo floor

Every concept you build must pass all 10 floor rules before you show it to the user:

1. **Ban the default first:** Name the 5 most obvious category clichés and AI-slop defaults explicitly before sketching, and forbid them unless structurally inverted.
2. **One sentence, one idea:** Every concept must be explainable in a single plain sentence tied to a real fact about this brand. If the sentence could describe a competitor, reject it.
3. **Black on white first:** Build and evaluate form in pure `#000000` on `#FFFFFF`. Never use gradients, shadows, glows, or multi-color fills to rescue weak geometry.
4. **Pure vector geometry:** Final masters use clean paths and primitives on an integer `viewBox` (default `0 0 256 256` for symbols; height `256` for lockups). No live `<text>`, no embedded `<image>`, no `<foreignObject>`, no CSS/SVG blur filters.
5. **Computed geometry, not guessed curves:** Compute exact coordinates, tangencies, golden-ratio proportions, isometric vertices, and G2 squircle corners with `scripts/logo_geometry.py` or a Python script rather than guessing trig or cubic Bézier handles by eye.
6. **Real negative space:** Carve cutouts with `fill-rule="evenodd"` or opposing winding directions. Never paint fake white shapes on top of dark shapes to simulate holes.
7. **Optical override over raw math:** Apply circular/pointed overshoot (1.5 to 6%), horizontal stroke thinning (5 to 10%), vertical optical lift (2 to 4%), asymmetric centroid shift (8 to 12%), G2 squircle corners against the bone effect, and reversed-mode stroke thinning (2 to 6%) where applicable.
8. **16 px survival:** Minimum visible stroke width and negative-space gap must hold at 16 px (roughly >= 8 to 10% of canvas for a micro-mark), or provide a dedicated 16 px pixel-snapped micro-cut.
9. **Audit and inspect visually:** Run `scripts/logo_audit.py` and render PNGs with `scripts/logo_lab.py render` (or open the HTML stress-test sheet) and look at the actual pixels before presenting. If no renderer is available in the environment, state that honestly and keep geometry minimal and explicit.
10. **Concept checkpoint before full kit:** Present 3 genuinely distinct greyscale concepts first and wait for user direction before building full palettes, lockups, guidelines, and export kits (skip the pause only if the user explicitly asks for full end-to-end delivery in one shot).

## Bundled Python toolkit (zero external dependencies)

All helpers live in `scripts/` beside this `SKILL.md` and run with standard Python 3:

| Script | Purpose |
| --- | --- |
| `scripts/logo_geometry.py` | Compute golden-ratio ($\phi$) and Fibonacci scales, regular/isometric polygon coordinates, tangent arcs, G2-continuous squircle paths, optical-corrected primitive dimensions, and construction-grid overlays |
| `scripts/logo_audit.py` | Audit SVGs for hard failures (`<text>`, `<image>`, overflow), near-miss angles, fake white knockouts, 16 px detail thresholds, complexity budget, golden fill ratio, WCAG light/dark contrast, and greyscale luminance separation |
| `scripts/logo_lab.py` | Build an offline visual stress-test HTML lab (`sheet`: 16 to 256 px ladder, squint blur, colorblind filters, mirror/180 flip, dark/light/photo grounds, favicon/squircle/avatar/header mockups, toggleable golden/modular grid), render crisp PNGs (`render`), and export production kits (`export`: color/black/white/mono/currentColor SVGs, adaptive dark-mode `favicon.svg`, `favicon.ico`, app icons, `site.webmanifest`) |

## End-to-end workflow

### Phase 1: Discovery and positioning brief

Capture: exact brand name and casing, what the product does in one line, target audience, 3 to 5 sharp personality adjectives (forbid vague words like "clean", "modern", or "innovative"), top 3 to 5 competitors, primary surfaces (app icon, favicon, CLI/GitHub, packaging, signage, embroidery), and non-negotiable constraints.

If the user is stuck brainstorming, read `references/ideation-and-strategy.md` and run the 1-round discovery prompt plus a 3-territory Brand Positioning Matrix before drawing anything.

### Phase 2: Category audit, cliché blacklist, and divergent ideation

1. Read `references/iconic-case-studies.md` to calibrate against the structural patterns of enduring category winners and how to subvert sector defaults.
2. Write the **Cliché Blacklist**: 5 category clichés (for example: brains/sparkles/nodes for AI, blue shields/globes for fintech, rockets for startups, leaves for sustainability) plus 5 AI-slop defaults (neon purple-to-cyan gradients, generic overlapping swooshes, isometric hexagons with cubes, stock-font initials, thin hairline webs). Treat every item on the list as off-limits.
3. Generate **10 to 12 one-sentence concepts** spread across the **6 Divergent Concept Lenses** (`references/ideation-and-strategy.md`): Structural/Mechanical Metaphor, Dual-Gestalt Negative Space, Typographic/Monogram Alchemy, Single-Primitive Geometric Reduction, Continuous-Stroke/Topology, and Iconic Silhouette + Twist. Cover at least 3 distinct mark types.
4. Score every concept quickly against Haviv's 3 Rules (Appropriateness, Distinctiveness/Doodle Test, Simplicity) and down-select **3 genuinely different directions** (never 3 cosmetic variants of one idea).

### Phase 3: Geometric construction and golden-ratio discipline

Read `references/geometry-golden-ratio-and-optics.md` before writing SVG paths.

1. Describe the mark's structural blueprint in plain words first (grid unit, primary radii, exact angles from `0/15/30/45/60/90` degrees, shared thickness, negative-space cuts).
2. Choose the right structural grid (modular 16/24/32/48/256 grid, golden ratio $\phi = 1.618$ circle/spacing series, $\sqrt{2}$ harmonic grid, $30^\circ/60^\circ$ isometric grid, or 4/6/8-fold radial grid). Use $\phi$ for real proportional harmony (radii progressions, stroke-to-counter balance, 61.8% app-icon fill ratio, lockup spacing), never as post-hoc decorative circle spam.
3. Generate exact path data with `scripts/logo_geometry.py` (or a small Python script importing it) so arcs, tangencies, polygons, and G2 squircle corners are exact to 1 or 2 decimal places.
4. Apply optical corrections explicitly: overshoot circles and sharp apexes, thin horizontal strokes slightly, lift vertical center optically, shift asymmetric centroids toward visual mass, and fix bone-effect pinches.

### Phase 4: Build in pure black SVG

Read `references/svg-craft-and-responsive-systems.md` for SVG rules and responsive tiers.

- Build each of the 3 concepts on `viewBox="0 0 256 256"` in solid `#111111` or `#000000` on transparent ground.
- Save versioned files (`concept-a-v1.svg`, `concept-b-v1.svg`, `concept-c-v1.svg`) so iterations can be compared side by side.
- Use `<g id="symbol">` and `<g id="wordmark">` groupings, clean `<title>` metadata, and outlined path geometry for custom letterforms or monograms (flag any temporary `<text>` exploration explicitly and never ship `<text>` in final masters).

### Phase 5: Automated audit and visual stress-test loop (minimum 2 passes)

Run the audit and visual lab on every candidate:

```bash
python3 <skill-dir>/scripts/logo_audit.py concept-a.svg concept-b.svg concept-c.svg
python3 <skill-dir>/scripts/logo_lab.py sheet concept-a.svg concept-b.svg concept-c.svg \
  --names "Direction A" "Direction B" "Direction C" --grid golden -o stress-test.html
python3 <skill-dir>/scripts/logo_lab.py render concept-a.svg concept-b.svg concept-c.svg \
  --sizes 512,64,16 --out-dir renders
```

Inspect the rendered PNGs directly with your image-reading tool (and open `stress-test.html` when browser viewing is available). Fix every `FAIL`, resolve or justify every `WARN`, and check:
- Does the core silhouette survive 16 px and Gaussian squint blur?
- Do horizontal mirror and 180-degree flip reveal awkward unintended readings or tilt?
- Are all junctions clean with zero notches, slivers, or dark ink blobs?
- Does a stranger instantly read modified letters as the intended letters?
- Would any candidate look indistinguishable from an existing famous mark or competitor?

Re-run audit and render after fixing until clean.

### Phase 6: Concept checkpoint (present and pause)

Present the 3 greyscale directions clearly (attach or point to the rendered PNGs and `stress-test.html`). For each direction, provide:
- Direction name and mark type
- One-sentence conceptual hook tied to the brand brief
- Construction summary (grid, proportions, optical refinements)
- One honest strength and one honest risk

State your single clear recommendation and why, then offer to build the full production kit for the chosen direction (color system, typography and lockups, 4-tier responsive cuts including a 16 px micro-mark, adaptive dark-mode favicon, production SVGs/PNGs/ICO, and brand usage guide). Wait for the user's pick unless they asked for full single-pass delivery.

### Phase 7: Color, typography, responsive system, and production kit

After direction approval, read `references/svg-craft-and-responsive-systems.md` and `references/critique-testing-and-delivery.md`:

1. **Refine master geometry:** Finalize optical corrections, build a slightly thinned reversed (white-on-dark) master if stroke weight blooms under irradiation, and craft a dedicated pixel-snapped **Tier 4 (16 px micro-mark)** if the primary mark has fine gaps.
2. **Color system:** Target 1 to 2 core brand colors (maximum 3 without conceptual necessity) chosen to own unused territory in the category. Verify >= 3:1 contrast for marks and >= 4.5:1 for lockup text on both light and dark surfaces, verify greyscale value separation for colorblind users, and specify HEX, RGB, CMYK, and dark-mode tint tokens.
3. **Typography and 4-tier lockups:** Select an appropriately licensed font family (verify commercial/logo rights, prefer SIL OFL for open workflows), customize letterforms or optical kerning so the wordmark is ownable, outline final wordmark paths, and lock proportions for Full Horizontal, Stacked, Symbol-Only, and 16 px Micro-Mark tiers.
4. **Export production kit:**
   ```bash
   python3 <skill-dir>/scripts/logo_lab.py export final-symbol.svg \
     --name "brand" --brand-color "#HEX" --icon-bg "#HEX" --dark-bg "#111111" \
     --micro final-micro.svg --out-dir dist/brand-logo-kit
   ```
5. **Final scorecard and guidelines:** Run the 100-point Rand + Haviv scorecard (`references/critique-testing-and-delivery.md`), audit every exported SVG with `scripts/logo_audit.py`, and deliver a concise usage guide (clear space derived from a logo unit, minimum sizes, approved backgrounds, misuse don'ts, and font/trademark clearance caveats).

## Honesty boundaries

- Never claim trademark clearance. Visual distinction against known brands is a design check, not legal clearance; always advise trademark database and reverse-image searches before commercial registration.
- Never silently ship `<text>` with unverified font licenses. State every assumed typeface and confirm commercial/logo licensing or outline conversion.
- Never claim visual checks you did not run. If local PNG rendering is unavailable, report that clearly and provide `stress-test.html` for the user to inspect in a browser.

## Reference map

Read only the references needed for the current phase:

| Reference | Read when |
| --- | --- |
| [references/iconic-case-studies.md](references/iconic-case-studies.md) | Studying 22+ world-class company logos, the 7 Laws, and sector cliché subversion |
| [references/ideation-and-strategy.md](references/ideation-and-strategy.md) | Running discovery, brainstorming territories, cliché blacklists, 6 concept lenses, and mark-type selection |
| [references/geometry-golden-ratio-and-optics.md](references/geometry-golden-ratio-and-optics.md) | Applying golden-ratio math, construction grids, G2 squircles, Gestalt principles, and exact optical correction formulas |
| [references/svg-craft-and-responsive-systems.md](references/svg-craft-and-responsive-systems.md) | Writing clean SVG paths, 4-tier responsive marks, dark-mode favicons, color specs, typography, and lockups |
| [references/critique-testing-and-delivery.md](references/critique-testing-and-delivery.md) | Running the 100-point Rand + Haviv scorecard, Fatal Flaw Veto, redesign equity audits, and brand guidelines handover |
