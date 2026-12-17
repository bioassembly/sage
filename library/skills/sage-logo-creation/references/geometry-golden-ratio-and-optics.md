# Geometry, Golden Ratio, and Optical Physics

Mathematical grids bring structural harmony and eliminate arbitrary measurements. Optical corrections account for how human vision actually perceives weight, alignment, and scale. Great marks follow a strict sequence: **Concept first, geometric grid second, optical override third.**

## 1. Golden Ratio ($\phi \approx 1.618034$): Truth vs. Myth

### Debunking "Golden Ratio Circle Spam"

Many viral logo diagrams overlay Fibonacci spirals and golden circles onto Apple, Twitter, Pepsi, or Toyota. Know the historical facts so you never mistake post-hoc decoration for real craft:

- **Apple (1977):** Rob Janoff drew the silhouette by eye, not with Fibonacci circles. Retrofitted overlays drift across ratios from 1.53 to 1.73.
- **Twitter (2012):** Martin Grasser used 15 overlapping circles for geometric tangency and smooth curvature, not because the circles obeyed $\phi$.
- **Pepsi (2008):** The leaked "golden ratio gravitational field" deck became an industry cautionary tale about pseudo-scientific rationalization.
- **National Geographic:** The yellow frame closely resembles a golden rectangle because standard magazine cover proportions (~1:1.45 to 1:1.5) naturally sit near 1.618.

Never slap decorative golden circles over a finished logo to make a weak concept look analytical.

### Where the Golden Ratio Actually Elevates Logo Engineering

Used deliberately during construction and lockup scaling, $\phi = \frac{1 + \sqrt{5}}{2} \approx 1.6180339887$ (and its inverse $\phi^{-1} \approx 0.6180339887$) creates natural visual rhythm across sizes and spacing:

| Application | Exact Formula | Values on a `256 x 256` Canvas |
| --- | --- | --- |
| **Golden circle series** | $r_k = r_0 / \phi^k$ | `104.0, 64.3, 39.7, 24.6, 15.2, 9.4` |
| **Fibonacci modular grid** | `1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233` | Pick `u = 8` or `u = 16` and step strokes/gaps along Fibonacci ratios |
| **App-icon golden fill ratio** | Mark footprint $= \text{canvas} / \phi \approx 61.8\%$ | `158.2 px` mark inside `256 px` squircle (`48.9 px` balanced margin per side) |
| **Stroke-to-void ratio** | Positive bar / negative counter $= \phi$ or $1$ | Bold mark: `32 px` bar with `20 px` gap (`32 / 20 = 1.60`) |
| **Horizontal lockup height** | Symbol height $= \phi \times \text{cap height}$ (or $1.0\times$ to $1.618\times$) | `128 px` symbol beside `79 px` wordmark cap height |
| **Lockup spacing & clear space** | Gap $= \text{cap height} / \phi$ (or $0.5\times$ to $1.0\times$ mark unit); Clear space $= 1x$ or $x/\phi$ | Keeps lockup tight as one unit while giving clear breathing room around it |
| **Golden rectangle aspect** | $W : H = 1.618 : 1$ | Ideal for horizontal card badges and stacked lockup bounding boxes |

Use `scripts/logo_geometry.py golden --base 104 --steps 6` to compute exact scales without hand-rounding errors.

## 2. Five Core Construction Grids

Select one grid that fits the concept rather than forcing every mark into a square box:

1. **Square Modular Grid (`16x16`, `24x24`, `32x32`, `48x48`, `256x256`):**
   - Best for monograms, wordmarks, blocky symbols, and pixel-snapped 16 px micro-cuts.
   - Pick a base unit `u` (for example `u = 8` or `u = 16` on a 256 canvas) so every stroke width, gap, and corner radius is an exact multiple or half-multiple of `u`.
2. **Golden / Fibonacci Grid ($\phi$ and $\sqrt{2} \approx 1.4142$):**
   - Best for organic-geometric hybrids, balanced nesting rings, and lockup systems where nested proportions must scale smoothly.
3. **Isometric / Triangular Grid ($30^\circ / 60^\circ / 120^\circ$):**
   - Best for folded planes, architectural marks, dimensional facets, and 3-fold/6-fold symmetry (Mitsubishi, OpenAI knot).
   - Use exact trig: $\sin 30^\circ = 0.5$, $\cos 30^\circ = \frac{\sqrt{3}}{2} \approx 0.8660254$. Never approximate `0.866` as `0.85` or `0.9`.
4. **Radial / Polar Grid (4, 6, 8, or 12-fold symmetry):**
   - Best for rotational emblems, bursts, turbines, blossoms, and modular wheels (Chase, Slack, NBC).
   - Lock every angle to clean increments: `0, 15, 30, 45, 60, 75, 90` degrees. Lines 1 to 3 degrees off a clean axis look accidental.
5. **Circular Tangency Grid:**
   - Best for sleek animals, birds, waves, and fluid letter curves (Twitter 2012, George Bokhua's coin-like geometric silhouettes).
   - Construct curves exclusively from tangent arcs of 2 to 4 repeating circle radii so curvature transitions look deliberate and repeatable.

## 3. Eliminating the "Bone Effect" with G2 Squircle Corners

Where a straight line meets a standard circular SVG arc (`<rect rx="..."/>` or `A r r ...`), curvature jumps instantaneously from $0$ (straight) to $1/r$ (circle). Human eyes perceive an inward pinch along the straight edge called the **bone effect**.

**Fix:** For prominent rounded squares, app-icon containers, capsules, and rounded geometric symbols, replace plain circular arcs with **G2-continuous superellipse / squircle corners** where curvature ramps smoothly from zero to peak:

- Start the corner transition further back along each straight edge: lead-in distance $d \approx 1.28 r$ to $1.40 r$ from the sharp vertex (instead of $1.0 r$).
- Use cubic Bézier segments whose handles accelerate curvature smoothly, or generate exact superellipse paths ($|x/a|^n + |y/b|^n = 1$, typically $n = 4.2$ to $5.0$ for iOS-grade squircles) via `scripts/logo_geometry.py squircle`.
- For standard quarter-circle approximations with cubic Béziers, use the exact kappa constant:
  $$\kappa = \frac{4}{3}(\sqrt{2} - 1) \approx 0.55228475 \times r$$

## 4. Quantitative Optical Correction Table

Raw mathematical alignment often looks broken to the human eye. Apply these calibrated overrides in Phase 3 and Phase 5:

| Optical Illusion | Visual Symptom | Exact Mathematical Override |
| --- | --- | --- |
| **Circular overshoot** | A circle with the exact same height as a square looks smaller because it touches the top/bottom bounds at a single point | Extend circular top/bottom/sides past flat boundaries by **+1.5% to +3.0%** of cap height |
| **Pointed apex overshoot** | Sharp triangles, stars, or pointed `A/V/M/W` vertices look noticeably shorter than flat stems | Extend sharp vertices past boundaries by **+3.0% to +6.0%** (more for sharper acute angles) |
| **Equal visual area scaling** | Mixed shapes in the same bounding box have mismatched visual mass (circle has 78.5% area of square; equilateral triangle has 43.3%) | To look visually equal to a square of side $a$: circle diameter $d \approx 1.10a\text{ to }1.13a$; equilateral triangle height $h \approx 1.14a\text{ to }1.18a$; 45-degree diamond span $D \approx 1.18a\text{ to }1.25a$ |
| **Horizontal stroke heaviness** | Horizontal bars of identical numeric thickness look thicker than vertical bars | Thin horizontal strokes by **5% to 10%** ($t_h = 0.90\text{ to }0.95 \times t_v$) |
| **Vertical optical center (gravity)** | A mark placed at exact mathematical `y = H/2` feels like it is sinking toward the bottom | Shift the mark upward by **+2.0% to +4.0%** of container height |
| **Asymmetric centroid (play button / arrow)** | An equilateral triangle centered by bounding box looks pushed far left because its mass sits at $1/3$ from its base | Shift right-pointing triangles/arrows toward the apex by **+8% to +12%** of the shape's width (align closer to area centroid than bounding-box center) |
| **Irradiation (white on dark)** | A pure white mark on a dark background appears bolder and tighter in its counters than the identical black mark on white | For reversed white-on-dark masters, thin strokes by **2% to 6%** (inward path offset) or open tight interior counters slightly |
| **Acute junction ink traps** | Where strokes meet at acute angles ($<45^\circ$ in `M`, `N`, `W`, `K`, `X`, `A`), visual density piles into a dark blob | Taper stroke thickness by **5% to 12%** near the interior vertex or cut a crisp subtle ink trap |

## 5. Gestalt Principles and Shape Psychology

Use Gestalt grouping intentionally so the viewer's brain completes the mark effortlessly:

- **Figure-Ground:** Positive shape and negative void share one contour (FedEx arrow, NBC peacock). Always construct the **negative silhouette first**, then build the positive shapes around it so the hidden form is crisp and intentional.
- **Closure:** Omit redundant connecting lines when the eye naturally bridges the gap (WWF panda, IBM horizontal bars, open rings). Closure reduces anchor count and increases memorability.
- **Proximity and Similarity:** Elements sharing stroke width, corner radius, and angle read as one unified brand mark even without an enclosing box.
- **Continuity:** Align implied sightlines across separate shapes (for example, extending the diagonal cut of one bar cleanly along the edge of another).

### Shape Dynamics Cheat Sheet

- **Sharp angles (0/30/45/60/90 degrees):** Assertive, precise, technical, authoritative, fast.
- **Subtle small radii (4 to 8% of width):** Precision + warmth; reads more engineered and premium than heavy pill rounding.
- **Full circles and soft curves:** Approachable, human, inclusive, continuous, protective.
- **Pure mirror symmetry:** Institutional stability and authority (seals, banks, automotive); risks feeling static or forgettable if uninflected.
- **Controlled asymmetry:** Energy, momentum, and personality (Spotify 15-degree tilt, Apple right-side bite, Nike rightward sweep). Often the strongest move is a symmetrical silhouette broken by one disciplined asymmetric detail.
- **Near-square symbol footprint:** Keep standalone symbols between **0.8:1 and 1.25:1** aspect ratio so they fill circular avatars, square favicons, and squircle app icons cleanly without tiny wasted margins.
