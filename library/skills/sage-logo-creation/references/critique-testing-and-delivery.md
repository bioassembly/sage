# Critique, Testing, Redesigns, and Delivery

Never judge a logo by personal taste alone. Evaluate every candidate, redesign, or client submission against Paul Rand's 7-Step Test, Sagi Haviv's 3 Rules, and concrete stress tests.

## 1. The 100-Point Rand + Haviv Logo Scorecard

Score each of the 10 dimensions from **0 to 10** with one concrete line of observed justification:

| # | Dimension | Guiding Test (Rand + Haviv) | Weight |
| --- | --- | --- | --- |
| 1 | **Simplicity** | Can anything be removed without losing meaning? Does it survive 16 px and a blur squint? | /10 |
| 2 | **Appropriateness** | Does the shape, weight, tone, and type voice fit the brand's actual audience and category? | /10 |
| 3 | **Distinctiveness** | Does it stand clearly apart from the top 5 competitors and category clichés? | /10 |
| 4 | **Memorability (Doodle Test)** | After one 3-second glance, could a stranger sketch or describe the one defining hook tomorrow? | /10 |
| 5 | **Conceptual Clarity** | Is there one clear idea expressible in one sentence (no paragraph needed, no competing concepts)? | /10 |
| 6 | **Scalability and Versatility** | Works from 16 px favicon to billboard, monochrome, reversed, embroidered, laser-etched, app squircle? | /10 |
| 7 | **Geometric and Optical Craft** | Clean angles, smooth G2 corners, overshoot, optical centering, balanced negative space, crisp junctions? | /10 |
| 8 | **Timelessness** | Built on an enduring conceptual form rather than a dated gradient, shadow, or trend font? | /10 |
| 9 | **Color Discipline and Accessibility** | Ownable palette (<= 3 colors), >= 3:1 contrast on light and dark, distinct in greyscale/colorblindness? | /10 |
| 10 | **System Extensibility** | Can patterns, iconography, UI chrome, sub-brands, or motion grow naturally out of the mark's DNA? | /10 |

**Interpretation:**
- **90 to 100:** Production flagship mark. Ready to ship.
- **75 to 89:** Strong direction; fix the lowest 2 dimensions before finalizing.
- **60 to 74:** Concept or craft needs another full iteration.
- **Below 60:** Rethink the concept; polishing weak geometry will not save it.

### Fatal Flaw Veto (Automatic Fail Regardless of Total Score)

A logo **cannot ship** if ANY of these five vetoes fires:
1. **16 px Collapse:** Turns into an unreadable smudge or loses its distinguishing hook at 16 to 24 px (and lacks a coherent 16 px micro-cut).
2. **Monochrome Failure:** Falls apart when stripped to solid pure black on white.
3. **Confusing Similarity:** Looks dangerously close to an existing famous mark or direct competitor ("familiarity test").
4. **Unintended Reading:** Mirroring, rotating 180 degrees, or squinting reveals an accidental awkward, obscene, or misleading figure, or a modified letter misreads as a different letter.
5. **Broken Production Vector:** Contains live `<text>`, embedded rasters, clipped viewBox overflow, or fake white overlay knockouts in a "final" master SVG.

## 2. The 12-Point Stress Test Protocol

Run `scripts/logo_audit.py` and `scripts/logo_lab.py sheet` and inspect every item:

1. **Size ladder:** 256 px, 128 px, 64 px, 32 px, 24 px, and crisp 16 px pixel view.
2. **Squint / Gaussian blur test:** At 2 to 4 px blur, the core silhouette must remain unmistakable.
3. **Pure black and pure white polarity:** `#000` on `#FFF` and `#FFF` on `#000` (check for irradiation bloom).
4. **Dark mode and light mode UI:** Header bar, browser tab favicon, and dark dashboard surface (`#0D1117` / `#111111`).
5. **Container crop test:** iOS squircle app icon, circular social avatar, square GitHub/org badge. Verify ~61.8% golden visual balance and zero corner crowding.
6. **Busy / photographic background test:** Check whether an outline or container visibility device is needed.
7. **Mirror and 180-degree flip:** Exposes hidden balance flaws, accidental lean, and unintended shapes.
8. **Colorblindness and greyscale luminance check:** Verify Deuteranopia, Protanopia, and Achromatopsia views keep distinct regions legible.
9. **Junction and counter zoom (400%):** Check every corner and intersection for stray notches, slivers, uneven stroke weights, or dark ink traps.
10. **Letter legibility check:** Every stylized letter must read immediately as the intended character without context.
11. **Peer shelf test:** Place the mark at equal visual size alongside 4 to 6 real competitors. Does it stand out cleanly without looking like an amateur outsider?
12. **Physical fabrication mental check:** Could it be embroidered on a cap, laser-etched on aluminum, stamped on kraft paper, or printed 1-color on a receipt?

## 3. Redesign and Brand Refresh Protocol (Equity Audit)

When refreshing an existing logo instead of starting from scratch, apply Raymond Loewy's **MAYA rule ("Most Advanced, Yet Acceptable")**:

1. **Inventory existing equity first:** List what customers actually recognize today (color, outer silhouette, specific letter, mascot, or layout). Never discard high-recognition equity without a strategic reason (for example, Shell kept its scallop outline; Mastercard kept the red+yellow intersecting circles; Slack kept its 4-color octothorpe concept while fixing the broken 11-color geometry).
2. **Diagnose real failure modes:** Distinguish genuine engineering flaws (breaks at 16 px, fails on dark mode, dated bevels/gradients, sloppy kerning, inconsistent angles) from mere boredom.
3. **Choose the intervention level:**
   - **Craft Redraw (Evolution):** Keep the exact concept and silhouette; snap angles, clean Béziers, apply optical corrections, open counters for 16 px, simplify palette.
   - **Structural Modernization (Refresh):** Simplify primitive count (like Target 1962 to 1968 or Slack 2019), upgrade typography, introduce a responsive 4-tier system.
   - **Full Rebrand:** Justified only when the business strategy, audience, merger, or legal trademark conflict makes the old mark untenable.

## 4. Critique Output Format

When reviewing an existing logo for a user, keep critique sharp, respectful, and immediately actionable:

```markdown
## Logo critique: <Brand Name>

**2-second first impression:** <What a stranger sees, feels, and recalls immediately.>
**What works:**
- <Concrete strength 1>
- <Concrete strength 2>

**Audit and scorecard:** <Summary of logo_audit.py findings + 100-point scorecard table + any Fatal Flaw Vetoes>

**Top 3 highest-impact fixes (in priority order):**
1. <Specific fix>: why it hurts now, and exact geometric/typographic adjustment to make.
2. <Specific fix>: ...
3. <Specific fix>: ...

**Next step:** <Offer to construct the revised SVG or explore alternative directions.>
```

## 5. Production Delivery Checklist and Guidelines Template

Before handing off an approved logo kit (Phase 7), confirm every item:

- [ ] Master SVGs pass `scripts/logo_audit.py` with zero `FAIL` findings and zero unexplained `WARN` findings.
- [ ] Visual PNG renders inspected at 512 px, 64 px, and 16 px (or honest limitation stated if headless rendering is unavailable).
- [ ] Responsive 4-tier assets exported: Horizontal Lockup, Stacked Lockup (if applicable), Standalone Symbol, and 16 px Micro-Mark (`favicon.svg` with dark-mode media query + `favicon.ico`).
- [ ] Polarity variants included: Full Color, Pure Black, Reversed White (optically thinned if needed), Single-Color Brand Mono, and `currentColor` UI SVG.
- [ ] App/social exports included: Squircle app icon (light and dark), circular avatar, Apple Touch 180 px PNG, 192 px and 512 px PNGs, `site.webmanifest`, and `<head>` snippet.
- [ ] Compact Brand Guidelines markdown delivered alongside assets.

### Compact Brand Guidelines Template

```markdown
# <Brand Name> Logo Usage Guidelines

## 1. Logo System and Responsive Tiers
- **Horizontal Lockup:** Primary web headers, documents, slide covers (min width: 120 px digital / 30 mm print).
- **Stacked Lockup:** Square banners, packaging, print badges (min width: 80 px / 22 mm).
- **Standalone Symbol:** App icons, avatars, badges (min size: 24 px / 8 mm).
- **16 px Micro-Mark:** Browser favicons and micro UI chrome (16 to 24 px).

## 2. Clear Space
Maintain a minimum clear space equal to `X` (defined as <specific logo unit, e.g., cap height or 0.5x symbol height>) on all four sides. No text, borders, or other marks may enter this zone.

## 3. Color Palette
| Role | Name | HEX | RGB | CMYK (approx.) | Dark-Mode Equivalent |
| --- | --- | --- | --- | --- | --- |
| Primary | ... | #... | ... | ... | #... |
| Ink | ... | #... | ... | ... | #... |
| Paper | ... | #... | ... | ... | #... |

## 4. Approved Backgrounds and Misuse Don'ts
- Approved: Light neutral (full color or dark mono), dark neutral (reversed white or dark-mode tint), brand primary (reversed white).
- Never: stretch or distort aspect ratio, rotate arbitrarily, add drop shadows/glows/unapproved gradients, place low-contrast versions on busy photos without a visibility container, alter relative lockup spacing, or retype the wordmark in another font.

## 5. Typography and Clearance Notes
- Brand typography: <Primary face + fallback + license status>. Final logo SVGs use outlined paths (no live font dependency).
- Trademark note: Visual originality was checked against category peers only; conduct a formal trademark database search and reverse-image check before commercial registration.
```
