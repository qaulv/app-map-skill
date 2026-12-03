---
name: app-map
description: Use when a mobile app feels too complicated or inconsistent and you need one source of truth for every screen, flow and UI pattern before redesigning it; when someone asks for an app audit, screen inventory, UX simplification, design-language pass or "map the whole app"; and on every release build to keep that map current.
---

# App Map

Build one source of truth for a whole app: every reachable screen, every feature and user flow, which shared pattern each screen uses, how real users move through it, and a keep / merge / hide / cut verdict per screen. Then use it to redesign the app as a whole and to measure every change against frozen "before" numbers.

The data is the source of truth. Boards, review pages and canvases are generated from it and never edited by hand.

Built for iOS (SwiftUI) first. The method is stack-agnostic; the code scan has SwiftUI defaults that other stacks override in the config.

## The five phases, in order

| Phase | Output | Changes product code? |
|---|---|---|
| 1. Assess | `screens.json`, features, flows, pattern inventory, findings, owner-confirmed verdicts, best-practice comparison | No |
| 2. Real usage | A written "active user" definition and a usage read: tabs, key actions, paths, time to first action, back-outs | Only if screen events are missing |
| 3. Design language | Whole-app directions, one picked, one canonical variant per pattern job | No |
| 4. Apply | Waves: loading and speed, shared chrome, cut and hide, merge and reorder | Yes, one wave per PR |
| 5. Upkeep | `app_map.py diff / capture / build / check` on every release build | No |

Do not skip ahead. Assess has no design decisions in it; design has no product code in it. Each phase ends with a readout the owner approves before the next one starts.

## Who does what (model routing)

| Work | Model | How it stays cheap |
|---|---|---|
| Orchestration | Main session | Reads `app_map.py summary`, `check` output and agent summaries only. Never raw screenshots, never whole source files. |
| Route checklist, pattern inventory, features, flows, verdict proposals | Strong model, one subagent per code area | Grep and targeted reads; each writes its own `areas/<area>.json` and returns a short summary |
| Simulator capture | Cheap, fast model, one area at a time (one simulator) | Jumps with launch args and deep links, confirms the screen from the accessibility tree (text), saves the screenshot without viewing it |
| Boards, review pages, coverage gate | Script, no model | `app_map.py build / review / check` |
| Refresh per build | Script first, cheap model only for recipes that broke | Replays stored recipes for changed screens only |

Prompts for each agent: [reference/agent-prompts.md](reference/agent-prompts.md).

## Phase 1: Assess

Full detail: [reference/assess.md](reference/assess.md). Schema: [reference/schema.md](reference/schema.md).

1. **Set up.** In the app repo root: `python3 <skill>/scripts/app_map.py init --area <first-area>`, then set `source_root`, `bundle_id`, `areas` and `shots_dir` in `app-map.config.json`. `areas` lists the area files the script loads; a file in `areas/` that is not listed is ignored with a warning (leave the list empty to load every file). With no Xcode project in the repo, set `bundle_id` by hand from the app's `Info.plist` (`CFBundleIdentifier`) or its App Store listing. Shots live outside git (`shots_dir`); the JSON lives in the repo so a PR that changes a screen can update its entry in the same diff.
   **Small apps** (under about 20 screens): use one area and map it in the main session; skip the strong-model fan-out.
2. **Route checklist from code.** One strong-model agent per area lists every presentation site: sheets, full-screen covers, navigation destinations, navigation links, popovers, route enums, deep-link routers, onboarding step enums. Each becomes a `pending` screen entry with a **permanent ID** (`<area>-NNN-slug`, never reused), its source files, parent, entry point and pattern variants. Debug-only and gated screens are `unreachable` with a reason.
3. **Coverage gate.** `app_map.py check` greps the code for presented view types and fails on any that are not mapped. Over-inclusive on purpose: an orphan gets triaged, a miss is never seen. Run it until it passes.
4. **Capture.** Build once, record the commit (`captured_head`). `app_map.py capture` replays every screen that launch args or a deep link can reach and saves shots headlessly. Screens that need taps go to `capture-todo-<tag>.json` for the cheap capture agent, which taps by accessibility identifier, confirms the screen from the accessibility tree, saves the shot without looking at it, and stores the recipe it used. `app_map.py mark <ids>` records the confirmed ones.
5. **Features and flows.** From the route graph: feature → screens → entry points, and one ordered strip per user flow with the action between steps and the tap count.
6. **Pattern inventory.** For each job a component does (header, back/close, container, list row, empty state, loading, error, transition), which variant each screen uses, read from code by component name. `build` writes `patterns.json` with counts. "Not quite the same everywhere" becomes a number.
7. **Findings.** Every problem seen, one entry each, with evidence (file:line), goal (easier / looks better / faster / bug) and the wave that fixes it. A finding is `verified` only when the cited lines prove it.
8. **Verdicts.** Agents propose keep / merge / hide / cut with a one-line reason; tap depth and item count come from the data. `app_map.py review` writes a review page (PASS / FAIL / SKIP / REVISE, a comment per row, COPY DECISIONS). Only the product owner decides. `app_map.py apply-verdicts` folds the pasted decisions back in.
9. **Best practice.** One row per job ("start a session", "log something", "share a result"): this app beside 4 to 8 apps users already know, tap depth and item count on the same scale, one-line pattern note. The owner supplies reference shots from their own phone; keep them private unless you have the rights.
10. **Freeze the before.** `app_map.py baseline` writes `baseline.json`: screens, distinct screens, variants per job, blocking loaders, taps from home, taps per flow. It refuses to overwrite itself.

**Phase 1 readout:** the numbers, the worst flows against best practice, the drift per job. That readout is the brief for the design language.

## Phase 2: Real usage data

Full detail: [reference/usage-data.md](reference/usage-data.md).

- **Define "active user" in writing before any count.** Default: opened the app on a real device on 2 or more distinct days in the last 28 days, simulators and internal test devices excluded. State the count with the date and the definition every time it is quoted.
- Then read: tab share, key actions per active user, the top paths from launch, time to first meaningful action, and back-outs (screens opened and closed within a few seconds with no action).
- **SwiftUI warning:** autocaptured screen names are useless (`UIHostingController<ModifiedContent<…>>`). Add explicit screen events keyed by the map's screen IDs before reading paths. Until then, say the path read is unavailable rather than guessing.
- Usage is evidence for verdicts and for the design language, not a replacement for the owner's call.

## Phase 3: Design language

Full detail: [reference/design-language.md](reference/design-language.md).

- **Directions are whole-app, never per-feature tweaks.** Each direction says how every screen is built and how a person moves, not how one card looks. A per-screen polish is not a direction.
- Show each direction first on **one test surface** (a screen that exercises the hard cases), then across the core screens (every tab root plus the most-used detail screen).
- **Build the boards with real data, anonymised.** A real account exposes what invented data hides: duplicates, long names, dense weeks, empty weeks, missing photos, units that don't fit. Mark each phone on the board where real data bends or breaks the direction.
- **Design the movement, not just the look:** draw how a thumb gets through the top five jobs in each direction (screens passed, gesture between them). Prefer gestures people already know; an invented gesture is a shortcut, never the only way.
- The owner picks. The pick becomes one canonical variant per pattern job in `canonical.json`; from then `build` sets `drift` on every screen that is off it and `summary` prints drift per job.

## Phase 4: Apply

Full detail: [reference/apply-and-upkeep.md](reference/apply-and-upkeep.md).

| Wave | Changes | Moves |
|---|---|---|
| A1 Loading and speed | Tokens and shared components first, then one loading pattern, cache-first content, no blocking spinners | Blocking loaders, loading variants |
| A2 Shared chrome | One header, one back/close, one empty state, one sheet style, screen by screen from the drift list | Variants per job, drift |
| A3 Cut and hide | Screens with a cut or hide verdict removed or moved behind one entry; every route to them traced | Screen count |
| A4 Merge and reorder | Merge verdicts and the top flows shortened toward best-practice tap counts; each gets a board first | Taps per flow, taps from home |

Each wave is its own branch and PR, ends with a map refresh, and reports its number against the frozen baseline (`summary` prints the deltas). Speed claims come from device timings on a release build, never from a debug simulator build.

## Phase 5: Upkeep

- On every release build: `diff` (screens whose source changed since `captured_head`) → `capture --changed` → capture agent for the tap routes → `mark` → `build` → `check`.
- A PR that adds, removes or changes a screen updates its area entry in the same diff; `check` in CI keeps that honest.
- A removed screen keeps its entry with `status: "removed"` and the build. IDs are never reused.

## Rules that keep it trustworthy

- Never claim a count, status or root cause without the command that produced it. Mark guesses `UNVERIFIED:` and name the check.
- Agent output is evidence to check, not truth to repeat. Spot-check 10 random screens by replaying their recipe.
- The capture agent never views screenshots; it confirms from the accessibility tree. Visual review happens on generated contact sheets and boards, by a person or a strong model, in batches.
- Real data on boards is anonymised: no names, faces, handles, emails, locations or account IDs. Keep fixtures out of git.
- Review pages carry a CREATED timestamp, ask only what the owner must decide, and round-trip through COPY DECISIONS.

## Script

`scripts/app_map.py` (stdlib Python 3.9+): `init`, `build`, `check [--strict]`, `summary`, `baseline`, `diff`, `capture [--changed] [--dry-run]`, `mark`, `review`, `apply-verdicts`. Run `app_map.py -h`. A worked example (an invented SwiftUI app with a full map) lives in the GitHub repo, https://github.com/qaulv/app-map-skill, under `examples/demo-app/`; it is not part of this skill folder.
