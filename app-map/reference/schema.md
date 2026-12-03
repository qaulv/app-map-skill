# App Map schema (version 1)

All files live in `map_dir` (default `design/app-map/`) inside the app repo. Screenshots, clips and accessibility dumps live in `shots_dir`, outside git.

| File | Holds | Edited by |
|---|---|---|
| `areas/<area>.json` | One slice per code area: `screens`, `features`, `flows`, `pattern_variants`, `head` | Agents and people |
| `screens.json`, `features.json`, `flows.json`, `patterns.json` | Merged by `app_map.py build` | Script only |
| `findings/<category>.json` | Every problem found, one entry each | Agents and people |
| `canonical.json` | `{job: variant}` once the design language is picked | Owner's decision |
| `baseline.json` | The frozen "before" numbers | `app_map.py baseline`, once |

## What counts as a screen

Anything that takes over the user's attention: a tab root, a pushed destination, a sheet, a full-screen cover, a popover, a custom full-screen overlay, an onboarding step. A section inside a scroll view is not a screen. State variants (populated, empty, loading, error) are shots under one ID, not separate screens.

## Screen entry

```json
{
  "id": "home-003-trip-detail",
  "name": "Trip detail",
  "area": "home",
  "kind": "tab-root | push | sheet | cover | popover | overlay | onboarding-step",
  "view": "TripDetailView",
  "source": ["Views/Trips/TripDetailView.swift"],
  "parent": "home-001-root",
  "entry": "Trails tab → trip row",
  "presented_at": "Views/Home/HomeView.swift:9",
  "route": {
    "launch_args": ["--demo-data"],
    "deep_link": null,
    "taps": [{"id": "home_trip_row_1", "label": "Ridge Loop"}]
  },
  "expect_text": ["Ridge Loop"],
  "taps_from_home": 1,
  "states": ["populated", "loading"],
  "conditions": "needs at least one trip",
  "job": "Read one trip",
  "loading_blocks": true,
  "patterns": {
    "header": "nav-title-inline",
    "back": "system-back",
    "container": "custom:photo-scroll",
    "list_row": "none",
    "empty_state": "none",
    "loading": "system-spinner",
    "error": "none",
    "transition": "push-default"
  },
  "status": "pending | captured | unreachable | removed",
  "unreachable_reason": null,
  "captured_head": null,
  "proposed_verdict": {"verdict": "keep | merge | hide | cut", "into": null, "reason": "one line", "by": "agent 2026-01-10"},
  "verdict": null,
  "notes": ""
}
```

- **`id` is permanent**: `<area>-<3 digits>-<slug>`. Never reused, never renumbered. A removed screen keeps its entry with `status: "removed"`.
- **`source`** paths are relative to `source_root`. `diff` uses them with `captured_head` to find screens that need a new capture.
- **`route`** is the replayable recipe. `taps[].id` is the accessibility identifier when the control has one, else `null` with the visible `label`. The first capture discovers the recipe; every later capture replays it. `route: null` (or absent) means no recipe yet: `capture` sends it to the capture agent to discover. A route object with no taps is replayed headlessly; one with empty `launch_args`, no `deep_link` and no `taps` means a plain launch on purpose (the screen the app opens on).
- **`expect_text`**: strings that prove the screen is on screen, read from the accessibility tree (a title, a button label). Default: `[name]`. `capture` prints them in `--dry-run` and stores them as `expect` in the todo file, for both tap routes and headless replays.
- **`taps_from_home`** counts taps from the screen the user lands on after launch. Switching tabs counts as one tap.
- **`loading_blocks: true`** when nothing else is shown until the load ends. It drives the "blocking loaders" number.
- **`same_view_as`**: set when this entry is the same view type as another entry, reached from a different place or in a different state. It names the one canonical entry. `check` fails on a view type mapped twice without it.
- **`parent`**: a screen id, or `<area>:<ViewType>` when the parent lives in another area.
- **`verdict`** is set only by the product owner, through `apply-verdicts`: `{"verdict", "into", "by", "date", "quote"}`.
- **`drift`** is written by `build` once `canonical.json` exists: the jobs where this screen is off the canonical variant.

## Pattern vocabulary

Name a variant after the shared component when one is used (`AppLoadingView`, `SkeletonBlock`, `EmptyStateCard`). When a screen rolls its own, use `custom:<short description>`. Fixed names for system ones:

- `header`: `nav-title-large`, `nav-title-inline`, `toolbar-custom`, `custom:<…>`, `none`
- `back`: `system-back`, `toolbar-close-x`, `toolbar-done`, `drag-to-dismiss-only`, `custom:<…>`, `none` (tab roots and other screens with no way back)
- `container`, `list_row`: component name, `system-list`, `system-form`, `system-row`, `custom:<…>`, `none`
- `loading`: component name, `system-spinner`, `skeleton`, `custom:<…>`, `none`
- `empty_state`, `error`: component name, `ContentUnavailableView`, `custom:<…>`, `none`
- `transition`: `push-default`, `sheet-default`, `sheet-detents`, `cover-default`, `custom:<…>`, `none`

The job list is configurable (`pattern_jobs`). Every screen needs an entry for every job, even if it is `none`; `check` fails otherwise. Variant counts (`build`, `summary`, `baseline`) are over distinct live screens: unreachable, removed and `same_view_as` entries are left out.

## Feature and flow entries

```json
{"id": "f-trip-log", "name": "Trip log", "area": "home", "what": "one line, in the user's words",
 "screens": ["home-001-root", "home-003-trip-detail"], "entry_points": ["Trails tab", "trailbook://new-trip"],
 "services": ["Services/TripStore.swift"]}
```

```json
{"id": "flow-log-a-trip", "name": "Log a trip", "job": "the user's goal in one line", "start": "App launch",
 "steps": [{"screen": "home-001-root", "action": "tap New"}, {"screen": "home-002-new-trip", "action": "tap Name field, type name, tap Done"}],
 "taps": 3, "notes": ""}
```

`taps` is the number of taps from `start` to the job being done, and every tap is named in a step's `action`: buttons, rows, tab switches and focusing a field all count; typing and scrolling do not. Anyone can check the number by counting "tap" in the actions.

## Findings

One file per category, `findings/<category>.json`, shaped `{"category": "nav", "findings": [ … ]}`. Each entry:

```json
{"id": "F-nav-001", "category": "nav", "title": "Photo viewer has its own close style",
 "detail": "What happens, in user terms, then the cause",
 "evidence": ["Views/Trips/TripDetailView.swift:27"], "screens": ["home-004-photo-viewer"],
 "goal": "easier | looks-better | faster | bug", "severity": "high | medium | low",
 "fix_wave": "bug | A1 | A2 | A3 | A4", "status": "open | fixed | wontfix",
 "by": "agent 2026-01-10", "verified": true}
```

Categories: `nav` (stacking, push vs sheet, exits, back stack), `dupe` (same job built twice, extra doors, dead code), `visual` (headers, dismiss, rows, off-token styling), `speed` (loading, blocking, errors, empty states), `copy` (labels, titles, grouping), `asks` (permissions and prompts), `bug` (behaviour bugs: wrong data, dead buttons, crashes, state that does not stick). `verified: true` means the cited lines prove the claim; `false` means a hypothesis still to confirm. `fix_wave: bug` is a defect to fix now, not a design decision.
