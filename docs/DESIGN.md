# Design

## Direction

**Terminal-native, on paper.** Most developer-tool sites are dark neon
gradients. This one looks like a well-set printed manual for a terminal tool:
warm paper, black ink, one signal color, and monospace only where a machine is
speaking. It should feel precise and quiet, like the SDK.

## Palette

| Token | Value | Use |
| - | - | - |
| `--paper` | `#F4F1EA` | Page background (warm off-white, never pure white) |
| `--ink` | `#161513` | Text |
| `--muted` | `#6E675C` | Secondary text |
| `--rule` | `#D8D2C5` | Hairlines, borders |
| `--signal` | `#C04014` | One accent: the point/branch marker, links, the one CTA |
| `--sage` | `#5E6F5B` | Success/ready states, the "fake" note |
| `--panel` | `#161513` | Terminal panels (ink), with `#F4F1EA` text |

Contrast: ink on paper is ~15:1; muted on paper ~5.2:1; signal on paper 4.67:1 (AA);
paper on ink ~15:1. No text below 4.5:1.

## Type

- Display: `"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif` -
  an editorial serif, so the page reads like a manual, not an ad.
- Body: the same serif at 18-20px, with `ui-sans-serif` for UI labels.
- Code: `"IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`.
- Scale: 12 / 14 / 16 / 18 / 21 / 28 / 40 / 64 / 96, ratio ~1.4.
- Headings are tight (`letter-spacing: -0.02em`), code never wraps mid-token.

## Spacing

4px base: 4, 8, 12, 16, 24, 32, 48, 64, 96, 128. Sections use 96px above and
below on desktop, 48px on mobile. A single 1080px content column, prose capped
at 68ch.

## Motion

- One idea: **things arrive like a log**. Elements fade up 8px, 240ms,
  `cubic-bezier(.2,.7,.2,1)`, staggered 40ms.
- The branch line in the hero draws itself once (600ms) on load.
- Respect `prefers-reduced-motion`: no transforms, no drawing, everything
  visible.

## Signature element

**The point rail.** A horizontal hairline with small circles for captured
points; one branch curves down from a point into a second line. It is the
product's core primitive (a machine at an instant, forked), drawn once in the
hero and reused as a section divider. Pure inline SVG, no images.

## Components

- Terminal panel: ink background, a three-dot header in muted tones (no fake
  traffic lights in saturated colors), monospace 14px, a caption line under it.
- Feature rows: a number in mono, a serif title, one sentence, an API name in
  code. No icons, no cards with drop shadows.
- Tables: hairlines only, no zebra stripes.
- One CTA, signal-colored, underlined rather than a pill button.
