# Phase 1: Assess, in detail

No product code and no design decisions in this phase. The one exception: debug-only launch arguments or a debug screen launcher that make capture cheap (see "Make capture cheap" below), behind a debug build flag.

## 1. Route checklist from code

Split the code into 5 to 10 areas that match how the app is organised (by tab, or by feature folder). One strong-model agent per area, in parallel. Each agent:

1. Greps its folders for every presentation site. SwiftUI: `.sheet(`, `.fullScreenCover(`, `.navigationDestination(`, `NavigationLink`, `.popover(`, plus route enums (`enum Route`, deep-link routers, onboarding step enums, coordinator switch statements). UIKit: `present(`, `pushViewController(`, `performSegue(`, storyboard segues. Count them first; the count is the work list.
2. Writes one `pending` entry per distinct screen into `areas/<area>.json`, with source files, parent, entry point, `presented_at`, and how to reach it (launch argument, deep link, taps).
3. Records the pattern variant for every job by reading the code (component names), not by guessing from screenshots. When the code is ambiguous (header style set by a modifier deep in a shared wrapper, a title that may collapse), mark the variant `UNVERIFIED:` in `notes` and settle it later from the captured shot, checked by a person or a strong model on a contact sheet. The capture agent still never views screenshots.
4. Lists debug-only views and screens behind a feature flag or beta switch that a test build can't open as `unreachable` with the reason. Paywalls are reachable: map and capture them like any screen. Only a paywall gated behind such a flag or beta switch is `unreachable`, with the reason.
5. Returns a five-line summary: screens found, unreachable, open questions. Nothing else.

Then run `app_map.py check`. It scans the code for screen-like types constructed right after a presentation opener and lists every one that is not mapped. Triage each orphan: map it, or add it to `not_screens` in the config if it is a helper view, never a screen. Repeat until `CHECK PASS`.

Expect the first count to be larger than anyone thinks. A mid-size app with four tabs commonly has 150 to 400 reachable screens.

## 2. Make capture cheap

Before the capture pass, check what the app already has. Then add the cheapest missing piece, behind a debug flag:

- **Launch arguments** that log in a test account, load demo data, pick a tab, or start a fresh onboarding.
- **Deep links** for the main destinations.
- **Accessibility identifiers** on the controls a route taps.
- **A debug screen launcher** (best): a launch argument like `--map-screen=<screen-id>` that renders that screen directly with fixture data. It turns every capture into one headless `simctl launch` with no taps and no model at all, and it covers screens that taps can't reach (error states, rare conditions).

Never put a real password in a launch argument or a file. Read test credentials from the environment or the system keychain at run time.

## 3. Capture

1. Build once from a clean commit, record the short hash as `captured_head` and the shot tag.
2. Boot one simulator. Fix the status bar (`xcrun simctl status_bar <udid> override --time 9:41 --batteryLevel 100`) so shots diff cleanly.
3. `app_map.py capture --tag <hash>` replays every screen whose route needs no taps (launch args, a deep link, or a plain launch) and saves `shots_dir/<id>/<tag>.png`. `--dry-run` prints the commands first, each followed by `# expect: <text>`. The todo file lists those shots under `replayed` with their `expect` text, so the capture agent can confirm them from the accessibility tree.
4. The cheap capture agent takes `capture-todo-<tag>.json`, one area at a time:
   - launch with the stored launch args, tap each step by accessibility identifier (fall back to label),
   - **confirm the screen from the accessibility tree** (a title or a known string), never by viewing the screenshot,
   - save the screenshot and the accessibility dump to disk without opening them,
   - write back the recipe it actually used, the item count (interactive elements in the tree), and anything surprising,
   - list screens it found that are not on the map as `capture_extras`.
5. `app_map.py mark <ids> --head <hash>` for the confirmed screens.
6. Pass 2: empty, error and onboarding states. Pass 3: short screen recordings (`xcrun simctl io <udid> recordVideo`) of a cold launch per tab and one push and one sheet per transition variant, because a still can't show loading or motion.
7. Light and dark: if the app picks its colour scheme from a launch flag rather than the simulator setting, pass the flag, or every "dark" shot is a light render. Check one pair by mean luminance before trusting the batch.

Machine checks before any visual pass: blank screens (low pixel variance), near-duplicate shots (a route that silently landed on its parent), crash reports created during the run.

## 4. Features and flows

From the route graph plus existing specs: `features` (feature → screens → entry points → services) and `flows` (ordered screen IDs, the action between each, total taps). Pick flows from the jobs users actually do (phase 2 data when you have it), not from the org chart.

## 5. Pattern inventory and drift

`app_map.py build` writes `patterns.json`: every variant per job with its screen count. `summary` prints variants per job and how many are custom-made. Typical first read: dozens of header and back variants, four or more loading mechanisms side by side, empty states on a minority of screens. Do not pick canonicals here; that is phase 3.

Generate a consistency board from `patterns.json`: one row per job, every variant side by side as a cropped shot, the screen count under each. Before shots exist, build the same board from the JSON alone: one row per job, each variant with its count and its screen ids and names. Counts are over distinct live screens (no unreachable, removed or `same_view_as` entries), the same basis `summary` and `baseline` use.

## 6. Verdicts

1. A strong-model agent proposes, per distinct screen: the one job it does, a verdict (keep / merge / hide / cut), `into` for merges, and a one-line reason. Tap depth and item count come from the data, not from the agent's impression.
2. `app_map.py review --tag <hash> --out <dir>/verdicts.html` builds the page: cuts and hides first, then merges, then the proposed keeps in their own collapsed section with a PASS ALL UNDECIDED KEEPS button. Every row has PASS / FAIL / SKIP / REVISE and a comment field; the page has a general comment box, COPY DECISIONS and a CREATED timestamp, even when there are no rows.
3. The owner pastes the copied JSON back; save it and run `app_map.py apply-verdicts <file> --by "<owner>"`. Every PASS row gets an owner verdict, keeps included. FAIL and REVISE rows go into `review_log`; SKIP and undecided rows stay open and are listed. Revise those rows in place and ask again. From round 2 on, show only revised and new rows (screens with a verdict are left off the page).

Structural decisions that cut across screens (tab bar layout, where settings live, one photo viewer instead of three) get their own numbered decision list with today / after / why / options / risk, reviewed the same way.

## 7. Best practice

1. Agree the job list from the verdict pass: 6 to 12 jobs users come for.
2. For each job, the owner captures the same job in 4 to 8 apps their users already know, on their own phone.
3. One row per job: this app beside the others, tap depth and item count on the same scale, and a one-line pattern note ("start is one tap from any tab", "the photo is never cropped").
4. Competitor screenshots are for internal decisions. Publishing them needs a rights check.

## 8. Freeze the before

`app_map.py baseline` once, after verdicts and before any design work. Every later wave reports against it.
