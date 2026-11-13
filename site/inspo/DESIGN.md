---
name: Purple Harmony
colors:
  surface: '#fff7fd'
  surface-dim: '#ecd0ff'
  surface-bright: '#fff7fd'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#fcf0ff'
  surface-container: '#f8e9ff'
  surface-container-high: '#f5e1ff'
  surface-container-highest: '#f1daff'
  on-surface: '#2a0b43'
  on-surface-variant: '#4b444f'
  inverse-surface: '#402359'
  inverse-on-surface: '#faecff'
  outline: '#7d7480'
  outline-variant: '#cdc3d1'
  surface-tint: '#744c98'
  primary: '#22003f'
  on-primary: '#ffffff'
  primary-container: '#3b125e'
  on-primary-container: '#a87ece'
  inverse-primary: '#deb7ff'
  secondary: '#6b38d4'
  on-secondary: '#ffffff'
  secondary-container: '#8455ef'
  on-secondary-container: '#fffbff'
  tertiary: '#220040'
  on-tertiary: '#ffffff'
  tertiary-container: '#3e006f'
  on-tertiary-container: '#b074eb'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#f1dbff'
  primary-fixed-dim: '#deb7ff'
  on-primary-fixed: '#2d0050'
  on-primary-fixed-variant: '#5b347f'
  secondary-fixed: '#e9ddff'
  secondary-fixed-dim: '#d0bcff'
  on-secondary-fixed: '#23005c'
  on-secondary-fixed-variant: '#5516be'
  tertiary-fixed: '#f0dbff'
  tertiary-fixed-dim: '#ddb8ff'
  on-tertiary-fixed: '#2c0051'
  on-tertiary-fixed-variant: '#62259b'
  background: '#fff7fd'
  on-background: '#2a0b43'
  surface-variant: '#f1daff'
typography:
  display-lg:
    fontFamily: Space Grotesk
    fontSize: 56px
    fontWeight: '700'
    lineHeight: 64px
    letterSpacing: -0.03em
  display-lg-mobile:
    fontFamily: Space Grotesk
    fontSize: 36px
    fontWeight: '700'
    lineHeight: 44px
    letterSpacing: -0.02em
  headline-xl:
    fontFamily: Space Grotesk
    fontSize: 40px
    fontWeight: '600'
    lineHeight: 48px
    letterSpacing: -0.025em
  headline-xl-mobile:
    fontFamily: Space Grotesk
    fontSize: 28px
    fontWeight: '600'
    lineHeight: 36px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Space Grotesk
    fontSize: 30px
    fontWeight: '600'
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Space Grotesk
    fontSize: 22px
    fontWeight: '600'
    lineHeight: 30px
    letterSpacing: -0.015em
  headline-sm:
    fontFamily: Space Grotesk
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 26px
    letterSpacing: -0.01em
  body-lg:
    fontFamily: Space Grotesk
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 26px
    letterSpacing: -0.01em
  body-md:
    fontFamily: Space Grotesk
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 22px
    letterSpacing: -0.005em
  body-sm:
    fontFamily: Space Grotesk
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 18px
    letterSpacing: 0em
  label-md:
    fontFamily: Space Grotesk
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
    letterSpacing: 0.02em
  label-sm:
    fontFamily: Space Grotesk
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.06em
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1.5rem
  gutter-mobile: 0.75rem
  margin: 2.5rem
  margin-mobile: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

## Brand & Style

This design system establishes an ultra-refined, monolithic visual universe rendered exclusively through calibrated spectrums of purple. It caters to modern data analysis, creative computation, and premium SaaS tooling where structural clarity and precision are paramount.

The design philosophy combines **Minimalism** with an **Industrial Modern** sensibility. Rather than leaning on generic neutral grays or extraneous multi-hued palettes, the entire interface gains hierarchy, depth, and clarity through the deliberate interplay of deep royal purples, luminous lilacs, and tinted atmospheric tones.

Photographic imagery is excluded in favor of typographic scale, precise mathematical layouts, structured data visualizations, and stark silhouette iconography. The emotional response is focused, cerebral, and authoritative—elevating daily productivity into an intentional, aesthetic ritual.

## Colors

The palette operates on a monochromatic yet high-contrast purple continuum:

- **Primary (`#3b125e`)**: Deep royal aubergine used for primary interactive states, key brand signals, and authoritative framing.
- **Secondary (`#8b5cf6`)**: Vibrant luminous violet providing energetic focus, active selection indicators, and critical callouts.
- **Tertiary (`#c084fc`)**: Luminous lavender highlighting hover states, data tags, subtle interactive boundaries, and decorative dividers.
- **Neutral (`#2e1047`)**: Ultra-dark nightshade purple anchoring typography, borders, and structured containers instead of standard carbon black.

### Surface Tones & Backgrounds
- **Canvas Base**: `#faf7fc` (Subtle lavender mist creating an airy, soft-lit surface).
- **Surface Elevation 1**: `#ffffff` (Crisp white for primary content cards and data grids).
- **Surface Elevation 2**: `#f5effa` (Muted lilac wash for nested panels, sidebars, and inactive inputs).
- **Surface Elevation 3**: `#ebdff5` (Defined container boundary for subtle contrast segmentation).

### Text & Contrast Rules
- **Headline & Primary Body**: `#1d0a2f` (Highest contrast deep aubergine, passing WCAG AAA standards on all light surfaces).
- **Secondary / Supporting Body**: `#5a3d73` (Balanced mid-tone plum for metadata, hints, and subtext).
- **Inverse Text**: `#faf7fc` on `#3b125e` or `#2e1047`.

## Typography

Space Grotesk serves as the singular typeface across headlines, body copy, and UI labels. Its geometric, technical architecture provides a crisp, technical feel that counterbalances the organic richness of the purple color spectrum.

- **Headlines & Displays**: Set with tight negative letter-spacing (`-0.02em` to `-0.03em`) to anchor layouts with commanding visual density.
- **Body Text**: Tuned for high legibility with natural proportional spacing and generous line height to prevent fatigue in dense reading flows.
- **Labels & Microcopy**: Formatted in medium and semi-bold weights, using positive letter-spacing (`0.02em` to `0.06em`) for immediate scannability in data tags, metric titles, and navigation tiers.

## Layout & Spacing

The interface uses a structured 12-column responsive fluid grid pinned to an 8px base rhythm.

### Grid Anatomy
- **Desktop (1024px and above)**: 12 columns, 24px (`1.5rem`) gutters, and 40px (`2.5rem`) outer canvas margins. Maximum container width caps at 1440px for dashboard balance.
- **Tablet (640px – 1023px)**: 8 columns, 16px (`1rem`) gutters, and 24px (`1.5rem`) margins. Multi-column cards compress to 4-column blocks.
- **Mobile (< 640px)**: 4 columns, 12px (`0.75rem`) gutters, and 16px (`1rem`) side margins. Horizontal multi-column cards reflow into single-column vertical flows.

### Spacing Philosophy
Spacing tokens govern layout rhythm exclusively. Micro-spacing (`space-xs`, `space-sm`) separates icon-label pairs and compact metadata sets. Macro-spacing (`space-lg`, `space-xl`) isolates discrete analytical panels and content modules, maintaining an uncluttered, spacious atmosphere.

## Elevation & Depth

Visual hierarchy is engineered through **tonal layering and low-contrast lilac outlines**, avoiding conventional muddy drop shadows.

- **Surface Layering**: The primary foundation is `#faf7fc`. Content panels elevate to crisp pure white (`#ffffff`), while secondary workspaces nest in `#f5effa`.
- **Tonal Borders**: Elevation transitions are defined by sharp, delicate borders (`1px solid #ebdff5` or `1px solid rgba(59, 18, 94, 0.08)`).
- **Ambient Chromatic Glows**: Elevated interactive panels (such as floating modals or active drawers) use a custom ambient glow:
  - `box-shadow: 0 12px 32px -8px rgba(59, 18, 94, 0.12), 0 4px 12px -2px rgba(139, 92, 246, 0.06);`
- **Focus States**: High-contrast, sharp rings in luminous purple: `box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.35)`.

## Shapes

The design system adopts a **Soft (Level 1)** geometric standard. This subtle curvature softens the precision of Space Grotesk without compromising its clean, architectural clarity.

- **Base Radius (`0.25rem` / 4px)**: Buttons, form fields, chips, tabs, and table selection highlights.
- **Medium Radius (`0.5rem` / 8px)**: Cards, data widgets, dropdown menus, and nested panels.
- **Large Radius (`0.75rem` / 12px)**: Modals, master sidebars, and full-screen overlay dialogs.
- **Full Radius (`9999px`)**: System notification indicators and status dots only.

## Components

### Buttons
- **Primary**: Deep royal purple (`#3b125e`) solid fill, white text (`#ffffff`), 4px border radius. Hover shifts to `#4a1570` with a subtle luminous ring (`#8b5cf6`).
- **Secondary**: Pure white or `#f5effa` fill with a defined border (`1px solid #3b125e`), text in `#3b125e`. Hover transitions to `#ebdff5`.
- **Ghost / Tertiary**: Transparent surface with `#3b125e` text; hover reveals a `#f5effa` background fill.

### Input Fields
- **Default**: White background (`#ffffff`), bordered with `1px solid #ebdff5`, text rendered in `#1d0a2f`, placeholder in `#8f76a5`.
- **Active / Focused**: Border shifts directly to vibrant `#8b5cf6` with a soft purple focus aura (`3px rgba(139, 92, 246, 0.25)`).

### Chips & Badges
- **Status Chips**: Tinted background (`#f5effa`), thin border (`1px solid #ebdff5`), Space Grotesk `label-sm` text in `#3b125e`.
- **Active Filter Chips**: Filled in `#8b5cf6` with stark white text, providing crisp feedback on active query states.

### Cards & Panels
- **Structure**: White base (`#ffffff`) resting over canvas `#faf7fc`, bound by an ultra-clean `1px solid #ebdff5` line.
- **Interactive Cards**: On cursor hover, the outline deepens to `#8b5cf6` with a delicate ambient purple elevation shadow.

### Selection Controls (Checkboxes & Radios)
- **Unselected**: `1.5px solid #a894bc` border over white fill.
- **Selected**: Solid `#3b125e` container containing a crisp white tick or pip, flanked by `#1d0a2f` label text.

### Data Metrics & Tables
- **Table Rows**: Separated by hairline dividers (`1px solid #f0e6f7`). Hover states activate `#faf7fc`.
- **Metric Banners**: Monospace-like numerical presentations utilizing Space Grotesk Bold, highlighted by subtle lavender pill markers.