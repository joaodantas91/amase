# UI/UX Design System (Keywords Filter Baseline)
Benchmark: Match **Keywords Filters** tab (`src/entrypoints/options/Options.svelte`) across Profile Settings, Options, Popup.

## 1. CSS Tokens Only (Zero Raw Hex)
Consume centralized CSS vars across Popup, Options, Content Scripts. NEVER hardcode raw hex (`#2b2d42`, `#888`, `#333`, `#111`) in Svelte `<style>`.
- **Bg:** `--color-bg-canvas` (`#111111`), `--color-bg-surface` (`#181818`), `--color-bg-elevated` (`#1c1c1c`), `--color-bg-input` (`#161616`)
- **Text:** `--color-text-primary` (`#eaeaea`), `--color-text-secondary` (`#888888`), `--color-text-muted` (`#666666`)
- **Border:** `--color-border-subtle` (`#282828`), `--color-border-default` (`#333333`), `--color-border-hover` (`#444444`), `--color-border-focus` (`#eaeaea`)
- **Accent/Destructive:** `--color-accent` (`#eaeaea`), `--color-destructive` (`#ff6b6b`)
- **Space:** `--space-1`..`--space-6`, `--space-8` (4, 8, 12, 16, 20, 24, 32px)
- **Type:** `--font-xs` (11px), `--font-sm` (12px), `--font-base` (13px), `--font-md` (14px), `--font-lg` (16px), `--font-xl` (20px)
- **Radius:** `--radius-sm` (4px), `--radius-md` (6px), `--radius-lg` (8px)

## 2. Component Standard (Keywords Filter Match)
- **Inputs/Selects (`.input-field`, `input`, `select`, `textarea`):** `padding: 6px 10px`, `font-size: 12px` (`--font-sm`), `background: var(--color-bg-input)`, `border: 1px solid var(--color-border-default)`, `border-radius: var(--radius-sm)`, `color: var(--color-text-primary)`, focus `border-color: var(--color-border-focus)` (no default outline).
- **Buttons (`.btn-primary`, `.btn-secondary`, `.btn-destructive`, `.btn-sm`, `.reset-btn`):**
  - Primary: `padding: 6px 12px`, `font-size: 12px`, `background: var(--color-accent); color: #111`. ZERO blue hovers; monochrome only (`opacity: 0.9`, `brightness(1.08)`, `#ffffff`).
  - Secondary/Reset: `padding: 3px 8px` or `6px 12px`, `font-size: 11px`/`12px`, `background: transparent`, `border: 1px solid var(--color-border-default)`, hover `border-color: var(--color-border-hover); background: var(--color-bg-elevated)`.
  - Destructive: hover `color: var(--color-destructive)`.
- **Tags & Cards (`.tag`, `.card`):**
  - Tags (`.keyword-tag`): `background: #1c1c1c; border: 1px solid #333; border-radius: 4px; padding: 4px 8px; font-size: 12px`.
  - Cards (`.options-container`, `.profile-wrapper`): `background: #181818; border: 1px solid #282828; border-radius: 6px; padding: 16px`.
- **Checkboxes/Radios:** `accent-color: var(--color-text-primary)`. No blue checkboxes.

## 3. Ergonomics & Accessibility
1. **Labels:** Explicit `<label for="...">` per field; >=4.5:1 contrast.
2. **Icons:** Inline SVG (Heroicons/Lucide) only; NEVER emoji icons.
3. **Feedback:** Instant save/error/loading feedback (toasts, spinners, badges).
4. **Layout:** Responsive 1- or 2-column grid with `var(--space-4)` gap; zero horizontal scroll.
