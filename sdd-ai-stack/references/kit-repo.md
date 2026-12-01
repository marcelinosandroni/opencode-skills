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

## Cutting a release

1. Bump in ONE commit: `package.json` version + `site/src/content.ts` VERSION
   together — the e2e asserts the hero against package.json, not content.ts,
   so one without the other is a red suite, not a release. Docs in the same
   commit: CHANGELOG entry (Keep a Changelog), ROADMAP row, phase archive
   under `specs/history/phases/`.
2. Pre-flight: `node SKILLS/release/release.mjs verify <version>` — the
   packaging contract against what would really ship.
3. Ship via PR — protected main rejects a direct push but the API merge
   works: `gh pr merge <n> --squash --subject "<title> (#<n>)"` matches repo
   convention. A squash merge creates a NEW commit, so local main is never a
   fast-forward afterwards: `git fetch && git reset --hard origin/main`, then
   delete the feature branch.
4. Tag the merge commit: `git tag -a v<version> -m "<title>" && git push
   origin v<version>`. The tag push fires the Release workflow.
5. Expect the FIRST Release run to fail its guard when CI for the merge
   commit has not concluded yet ("CI for <sha> concluded 'null'. Refusing to
   publish") — that is the guard working, not the release broken. Wait for
   that CI run to be `success`, then re-dispatch:
   `gh workflow run Release --ref v<version> -f version=<version>` — the
   `version` input is REQUIRED (HTTP 422 without it). Jobs: Guard → Verify →
   Publish npm → Publish GitHub.
6. Verify in this order, and do not declare failure from the first read: the
   npm CDN lags the publish by minutes, so a cached `npm view` still shows
   the old version. Re-query the registry directly (fresh
   `npm view create-sdd-ai-stack versions --json` shows the new dist-tag),
   and `gh api users/marcelinosandroni/packages/npm/create-sdd-ai-stack/versions`
   for GitHub Packages.
7. "Publish GitHub" publishes to GitHub **Packages**, NOT a Releases note —
   the run goes green and no release note exists, and that is by design.
   Repo convention is a note per version: create it manually from the
   CHANGELOG section:
   `gh release create v<version> --title "<title>" --notes-file <section.md>`.

## Evolving without breaking the kit's own law

- Every doc opens with a router ("if doing X, read §Y"); keep claims falsifiable
  — add the number to `check:facts` instead of writing prose counts.
- Phase discipline: known problems live in ROADMAP "Planned" with the reason
  they are NOT a phase yet; promoting one means finishing it, not promising it.
- After any repo change: `SKILLS/dogfood` generates apps from every template and
  walks the cycle — that, not reading diffs, is the proof.
- Suppression comments in JSX: in the CHILDREN region a suppression must be
  a JSX comment (`{/* biome-ignore lint/<rule>: reason */}`); a `//` line
  comment there is parsed as JSX text and breaks the element parse. In the
  opening-tag ATTRIBUTE region `//` comments are fine.

## Verified state after phase 15 (kit 0.9.0 — verify before acting; it changes)

- The four phase-11/12 audit findings are FIXED: `public/` exists with a full
  icon set + manifest + `opengraph-image.tsx`; `metadataBase` reads
  `NEXT_PUBLIC_SITE_URL`; the landing has header + footer; `shared/ui` ships
  Badge + EmptyState + ThemeSwitcher + KpiCard next to Button + Skeleton.
- `docs/CHANGELOG.md` is English (translated in phase 14); `check-rules` now
  scans the repository's own `.md`.
- The design contract (§4b: overflow, 44px, 13px, no desktop-only) is a spec
  in BOTH templates since phase 15 — `template/{next,spa}/tests/e2e/design.spec.ts`.
  `Button size.md` is `min-h-11` (44px) in both.
- Every release writes its own notes: the release workflow's `release-notes`
  job extracts the version's section from `docs/CHANGELOG.md` and creates the
  GitHub Release (idempotent; no section = the release FAILS).
- PR-only: direct `git push origin main` is rejected by a protected-branch
  hook. Open a PR (gh). **The `v*` tag is NOT a step you may take casually** —
  the release workflow publishes to npm on tag push; ask the user first. The
  tag also needs the merge's CI green BEFORE the dispatch, or the guard
  refuses (the release failed exactly that way on 0.8.0's first dispatch).
- Known gaps, recorded in ROADMAP, unscheduled: backend stacks (Go, Python,
  Java, .NET) ship rules only; the Next design spec only drives `/` (the form
  lives at `/app`); a hosted demo of a generated app is parked on the hosting
  decision; a third theme, mounting the signature by default, and a real
  contrast engine (axe) in the site's a11y spec are overflow.
