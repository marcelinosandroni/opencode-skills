# The kit repo — map and how to evolve it

Repo: `github.com/marcelinosandroni/sdd-ai-stack` (public, MIT). npm name:
`create-sdd-ai-stack`. Site: `sdd.marcelinosandroni.com` (source in `site/`).

## Layout that matters

| Path | What it is |
| --- | --- |
| `SDD/AGENTS.md` | the laws: read order, tiers, task flow |
| `themes/carbon/tokens.css` | canonical design tokens, TWO palettes (`[data-theme]` blocks: carbon default, phosphor), published at `./themes/*` |
| `themes/carbon/signature/matrix-rain.tsx` | the boot rain — byte-identical copy in both templates' `src/shared/ui/signature/`, and NO template imports it (opt-in by law) |
| `template/next/` | Next.js 16 App Router template (default) |
| `template/spa/` | Vite 7 + React 19 template — proves the kit is not Next-shaped |
| `stacks/*.md` | 25 rule files, 12 stacks; `clean-code.md` is the spine |
| `SKILLS/` | 10 automations; 5 ship to consumers, 5 verify this repo only |
| `bin/create-sdd-ai-stack.mjs` + `lib/` | the CLI (zero runtime deps); `resolvePackageManager` picks the install manager |
| `specs/` | PLAN (now), BACKLOG/ROADMAP (later), history/phases |
| `site/` | the vitrine, obeys the rules it documents (78 e2e; "what lands on disk" + live badges + a11y spec) |

Both templates carry `src/app/theme.css`, byte-identical to
`themes/carbon/tokens.css`; CI fails on any drift. A second theme block must
restate EVERY token — an omitted token silently inherits, and the completeness
test fails instead.

## Gates (all must be green before committing)

```bash
npm test                    # CLI, scaffold, docs integrity, release guards
npm run check:coverage      # floors: line 95 / branch 85 / func 90
npm run check:rules         # English law (own .md included), token agreement, no leaks
npm run check:docs          # relative links resolve
npm run check:context       # the published token budget is true
npm run check:facts         # recomputed numbers in README/PRODUCT.md
node SKILLS/dogfood/dogfood.mjs --full   # regenerate an app per template and walk it (30 checks)
npm pack --dry-run          # what will ship
```

Template and site gates live in CI (typecheck/lint/test/e2e/build inside each
template). CI runs Node 24 for coverage (the coverage flag only aggregates from
24 on).

## Evolving without breaking the kit's own law

- Every doc opens with a router ("if doing X, read §Y"); keep claims falsifiable
  — add the number to `check:facts` instead of writing prose counts.
- Phase discipline: known problems live in ROADMAP "Planned" with the reason
  they are NOT a phase yet; promoting one means finishing it, not promising it.
- After any repo change: `SKILLS/dogfood` generates apps from every template and
  walks the cycle — that, not reading diffs, is the proof.

## Verified state after phase 14 (kit 0.8.0 — verify before acting; it changes)

- The four phase-11/12 audit findings are FIXED: `public/` exists with a full
  icon set + manifest + `opengraph-image.tsx`; `metadataBase` reads
  `NEXT_PUBLIC_SITE_URL`; the landing has header + footer; `shared/ui` ships
  Badge + EmptyState + ThemeSwitcher + KpiCard next to Button + Skeleton.
- `docs/CHANGELOG.md` is English (translated in phase 14); `check-rules` now
  scans the repository's own `.md`, and `phase-11-the-audit.md` was the last
  Portuguese doc translated.
- PR-only: direct `git push origin main` is rejected by a protected-branch
  hook. Open a PR (gh). **The `v*` tag is NOT a step you may take casually** —
  the release workflow publishes to npm on tag push; ask the user first.
- Known gap, recorded in ROADMAP: backend stacks (Go, Python, Java, .NET)
  ship rules only — `--template` has no option for them. Overflow: a third
  theme, mounting the signature by default, and a real contrast engine (axe)
  in the site's a11y spec.
