# Phases 4 and 5: Apply, then keep the map current

## Apply in waves

The owner's confirmed verdicts and the canonical patterns are the work order. Each wave is its own branch and PR, reviewed before merge, and ends with a map refresh that shows its number moving.

| Wave | What changes | Number it moves | Needs a pick per item? |
|---|---|---|---|
| A1 Loading and speed | Design tokens and shared components land first. One loading component (a full-screen mark, one skeleton for content) replaces every other mechanism. Cached content first where a cache exists. Shared motion timings. | Blocking loaders, loading variants, device timings on the top flows | No, mechanical |
| A2 Shared chrome | One header, one back/close, one empty state, one sheet style, adopted screen by screen from the drift list | Variants per job, drift per job | No |
| A3 Cut and hide | Screens with a cut or hide verdict removed or moved behind one entry. Every route to a removed screen traced (deep links, notifications, onboarding, settings rows). | Screen count | Yes |
| A4 Merge and reorder | Merge verdicts and the top flows shortened toward the best-practice tap counts. Each gets a design board and a parity check first. | Taps per flow, taps from home | Yes |

A1 goes first because it is mechanical, touches every screen and is the most visible quick win. A3 and A4 change what users see.

### Per wave

1. Branch from the main branch.
2. Change only what the wave covers. A `keep` screen is moved onto the canonical components, not redesigned.
3. Build, then refresh the map for the touched screens (`diff` → `capture --changed` → capture agent → `mark` → `build`).
4. `app_map.py summary` prints today's numbers against `baseline.json`. Put that block in the PR description.
5. Speed claims come from device timings on a release build of the top flows, never from a debug simulator build.

A replaced screen is done only when every route to it is traced. `check` catches unmapped new screens; it can't catch a stale route to a removed one, so grep for the old view type.

## Upkeep

The map is only useful if it stays true. The cost per build should be a script run plus a few minutes of a cheap model.

On every release build:

```bash
python3 app_map.py diff                    # screens whose source changed since captured_head
python3 app_map.py capture --changed       # replay their launch-arg and deep-link routes
# capture agent: the tap routes in capture-todo-<tag>.json, then
python3 app_map.py mark <confirmed ids> --head <hash>
python3 app_map.py build
python3 app_map.py check                   # exit 1 on any unmapped screen or field gap
```

Rules:

- A PR that adds, removes or changes a screen updates its area entry in the same diff. Run `check` in CI so it can't drift.
- A removed screen keeps its entry with `status: "removed"` and the build. IDs are never reused.
- A recipe that no longer lands on its screen is fixed in the entry, not worked around in the capture agent's prompt.
- Regenerate boards from the JSON and shots; never hand-edit a board. A rebuild from data alone should match what is published.

### Verification

- `check` passes: every mapped screen is `captured`, `unreachable` (with reason) or `removed`; `--strict` also fails on `pending`.
- Spot check: replay 10 random recipes; each lands on the same screen.
- Refresh test: change nothing, run `diff`, expect zero screens; touch one view file on a branch, expect exactly its screens.

### Later

A UI-test target that replays the stored recipes needs no model at all. The recipes in `screens.json` are already the test steps.
