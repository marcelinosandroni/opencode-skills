# Matrix design — make generated projects look like the portfolio

The user's design language is the portfolio (`marcelinosandroni.com`). The kit
ships it as `themes/carbon/tokens.css`; the portfolio's own law is `DESIGN.md`
(§3 colour, §4 type, §5 layout). Use the kit — do not hex-copy the portfolio.

## The palette

Canonical source: `themes/carbon/tokens.css` (in an app: `src/app/theme.css`).
Two palettes ship as `[data-theme]` blocks: **carbon** (default — obsidian-
tinted slate surfaces, never pure black, one acid accent used as *signal*) and
**phosphor** (ground `#000000`, accent `#39FF7A`). `theme.ts` +
`theme-init.js` + `ThemeSwitcher` cycle and persist under `sdd:theme:v1`
without a flash. A theme block must restate EVERY token or it silently
inherits — the completeness test fails instead.

Rule: **if lime is doing work, keep it; if it only makes the screen feel
  technical, delete it.**

## Signature effects (shipped, but opt-in by kit law)

The rain was ported: `themes/carbon/signature/matrix-rain.tsx` (component +
CSS), a byte-identical copy in every template's `src/shared/ui/signature/`, with
the `prefers-reduced-motion` gate (rain freezes, the glitch stays out). **NO
template imports it** — the repo has a test that fails if any template file
references `matrix-rain`. To mount it in a real app: copy is already there,
`import { MatrixRain } from "@/shared/ui/signature/matrix-rain"` and render it.
The rule is in the kit's `DESIGN.md` §8 (SIGNATURE) next to §7 (THEMES). The
portfolio's other signatures (decode-glitch, easter egg) remain
portfolio-side; the kit's `shared/ui/terminal/MatrixTerminal` (i18n-aware,
reduced-motion aware) is the default Matrix signature of every generated app.

## Non-negotiables from the kit's DESIGN.md

- Dark only. No generic branding. No ornament.
- Three fonts: Manrope (structural), JetBrains Mono (instrumentation),
  Playfair (editorial) — the `--font-*` token chain.
- Responsive §4b is law with a test: 390 / 768 / 1440; no horizontal scroll;
  tap targets ≥ 44×44; body text ≥ 13px; never hide content to save space.
- One focus treatment for every interactive element; `pointer: coarse` targets
  get a global 44px backstop (the portfolio has it; the kit templates did not
  at audit time).

## When the user shows a portfolio page as reference

Open `marcelinosandroni.github.io/src/app/globals.css` (tokens + theme blocks
+ component primitives) and `DESIGN.md` §1's reference matrix — the register to
borrow is named there, including what is explicitly NOT borrowed.
