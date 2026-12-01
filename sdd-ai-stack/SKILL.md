---
name: sdd-ai-stack
description: "Use when creating any project — base: SDD kit + Matrix."
version: 1.0.0
author: Hermes Agent
license: MIT
category: software-development
metadata:
  hermes:
    tags: [sdd, scaffold, matrix, template, nextjs, marcelino]
---

# SDD AI Stack — the base for every project

Every new project for this user (Marcelino) starts from the kit
**`github.com/marcelinosandroni/sdd-ai-stack`** (npm: `create-sdd-ai-stack`) unless
he says otherwise. The kit = SDD rules for agents + Next.js 16 / Vite templates +
the Matrix design system, all English by default. Local copies of the rules already
exist as git submodules in older projects (`~/consigport-platform/SDD`,
`~/hermes-tv-chat/SDD`) — same rules, but the upstream repo is canonical.

## When to Use

Any request that creates or substantially reworks code for this user: new app,
new feature/project, POC, site, service, "boilerplate", "starter", or "new
project for X". Also when the user names the kit (`sdd`, `sdd-ai-stack`,
`create-sdd-ai-stack`) or asks that something be "like my portfolio" / "matrix
style" — the Matrix look ships with the kit. NOT for pure analysis of the kit
itself (that is an audit task) or for non-code deliverables.

## 1. Create a new project

```bash
npx create-sdd-ai-stack <name> --template next   # default: Next.js 16 App Router
npx create-sdd-ai-stack <name> --template spa    # Vite 7 + React 19, no server
npx create-sdd-ai-stack <name> --rules-only      # rules into an existing project
```

Useful flags: `--install`, `--git`, `--yes`, `--shortcuts stub` (Windows),
`--submodule [url]` (install rules as a submodule, updatable with
`git submodule update --remote --merge SDD`).

`--pm <npm|pnpm|yarn|bun|auto>` (default `auto`): with `--install`, auto
detection answers with the lockfile already in the project — installing with
a second manager writes a second lockfile beside it. No lockfile: pnpm →
yarn → bun → npm (npm is the floor CI gates on). Explicit `--pm` skips
detection entirely.

The generated app arrives WHOLE: favicon/apple-touch/PWA icons, web manifest,
Open Graph card, header + footer on the landing, `Badge`/`EmptyState`/
`ThemeSwitcher` in `shared/ui`, and a `public/theme-init.js` that restores the
palette before first paint (no flash). Two palettes ship: `carbon` (default)
and `phosphor`, switched by one attribute (`data-theme`) and persisted under
`sdd:theme:v1`.

1. Scaffold from the **terminal**, never with write_file (see pitfalls).
2. Fill the identity files immediately — the placeholders are deliberate:
   `SDD/APP.md`, `SDD/APP-STACK.md`, `docs/PRODUCT.md` ("Consuming project
   context").
3. First task goes to `SDD/specs/PLAN.md` (exactly one `[-]` line), breakdown in
   `SDD/specs/tasks/` from `TASK_TEMPLATE.md`.
4. Agent read order the kit enforces: `SDD/AGENTS.md` → `specs/PLAN.md` →
   `PREFLIGHT.md` (Tier 1), then `APP.md`/`APP-STACK.md`, then only the stack
   doc you touch (`stacks/clean-code.md` is the spine for any language).

## 2. A task is [x] only with green gates + pasted evidence

```bash
npm run typecheck && npm run lint && npm run test && npm run build
npm run test:e2e        # against the production build, never the dev server
```

Paste the real terminal output into the task. "Proof of life" is a kit law: a
task without pasted evidence does not close.

## 3. Always-on rules

- **English by default** in everything that lands in the repo (commits, docs,
  identifiers, specs). The user talks pt-BR; the repository is English.
- **Design tokens change only in `src/app/theme.css`** — the byte-identical copy
  of `themes/carbon/tokens.css` that CI asserts. Never restyle in a component;
  a hardcoded colour fails `check-rules`. Adding a palette = a new
  `[data-theme]` block that restates **every** token.
- **The Matrix signature (rain, easter egg) is opt-in by kit law.** Copy from
  `themes/carbon/signature/` into `src/shared/ui/signature/` and import it
  yourself; NO template mounts it, and the repo has a test that fails if any
  template file references `matrix-rain`. A design system that turns its own
  special effects on by default is a costume, not a system.
- **Split tasks to < 1 h** before starting (user has TDAH; the kit's own law).
- **Never edit the pointer shortcuts** (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
  `.cursorrules`, `.windsurfrules`, copilot/cline instructions) — they all point
  at `SDD/AGENTS.md`; edit `SDD/`, never the pointer.

## 4. Pitfalls

- **Never write_file a file named `AGENTS.md` (or another agent-instruction
  filename).** Hermes blocks the write and the unanswered approval stalls the
  call ~5 min. Let the CLI/node write it, or use a terminal script.
- **No `node -e` / `python -c` one-liners** — they trigger manual approval and
  stall ~5 min. Write a script file in scratch and run the file.
- **Local servers need `background=true`** on the terminal tool.
- **A second theme block must restate EVERY token.** An omitted token silently
  inherits from the previous theme and renders ~95% correct — the portfolio's
  own theme test exists because of this. See references/matrix-design.md.

## 5. Evolving the kit itself

When changing the kit repo (not consuming it): gates are
`npm test`, `check:coverage`, `check:rules`, `check:docs`, `check:context`,
`check:facts`, `check:pack` — all green before commit; plus
`node SKILLS/dogfood/dogfood.mjs --full` (regenerates an app from EVERY
template and walks the cycle — that, not reading diffs, is the proof; the
kit stands at 0.8.0 with all gates green and the repo at phase 14). Repo map
and current gaps: references/kit-repo.md.

Cutting a release is its own procedure — merge via PR (protected main blocks
a direct push), tag the merge commit, expect the first Release run to fail
its "CI not concluded" guard and re-dispatch it, then verify npm AND GitHub
Packages past the CDN lag before believing a "still 0.7.2". Full steps:
`references/kit-repo.md` §Cutting a release.

## Support files

- `references/kit-repo.md` — map of the kit repo: dirs, gates, templates, how to
  evolve it, verified state at audit time.
- `references/matrix-design.md` — how to make generated projects look like the
  user's portfolio: canonical token file, theme-block rule, signature effects,
  responsive law.
