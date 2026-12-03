# App Map

I'm Paul. I build [Complete](https://ccomplete.app), a free fitness app for iOS.

My friends told me the app was too complicated. They were right.
Close to 400 screens, and dozens of one-off ways to close one.

So before redesigning anything, I mapped all of it.
Every screen, where the code opens it, a screenshot, which header, back button and loading state it uses.
Then a verdict per screen: keep, merge, hide or cut.
Then one design for the whole app, rolled out in waves, each one checked against the numbers from before.

This repo is that process as a Claude Code skill, plus the script that does the counting.
Claude does the reading and the clicking through the simulator. The decisions stay with you.

![Every screen of Complete before the redesign, at once](docs/before-wall.jpg)

## What it's not

It won't design your app. It tells you what's there and keeps you honest while you change it.

It has been used on one real app (SwiftUI). Other stacks need the code-scan patterns changed in the config.

Pattern counts are only as good as the labels. If agents describe the same back button in two ways, it counts twice. Keep variant names short and from a fixed list.

## The phases

1. **Assess.** Route checklist from code, simulator capture, features and flows, pattern inventory, findings, owner verdicts, best-practice comparison, frozen baseline.
2. **Real usage.** Define "active user" (default: opened on a real device on 2+ days in 28, simulators excluded), then read tabs, key actions, paths, time to first action and back-outs. On SwiftUI, add explicit screen events first, because autocaptured screen names come out as `UIHostingController<…>`.
3. **Design language.** Three whole-app directions, a pick, one canonical variant per pattern job.
4. **Apply.** Loading and speed, shared chrome, cut and hide, merge and reorder.
5. **Upkeep.** `diff → capture → mark → build → check` on every release.

Model routing is built in. The orchestrator reads only summaries and JSON. Strong-model agents scan code per area. A cheap model drives the simulator: it confirms each screen from the accessibility tree and saves screenshots without viewing them.

## Install

```bash
git clone https://github.com/qaulv/app-map-skill.git
```

```bash
cp -R app-map-skill/app-map ~/.claude/skills/app-map
```

Claude Code picks the skill up in new sessions. Ask for "an app map of this app" or "audit every screen" in your app's repo. The script needs only Python 3.9+ (stdlib) and, for capture, Xcode's `xcrun simctl`.

## Quickstart

In your app repo root:

```bash
python3 ~/.claude/skills/app-map/scripts/app_map.py init --area home
```

Edit `app-map.config.json` (`source_root`, `bundle_id`, `areas`, `shots_dir`), then ask Claude Code to run phase 1 with the `app-map` skill. Or try the script on the bundled demo first:

```bash
cd examples/demo-app && python3 ../../app-map/scripts/app_map.py check
```

## Example outputs

From `examples/demo-app/`, an invented hiking-log app with seven screens. Copied from real runs of the script.

`check` with every screen mapped:

```text
screens 7 (7 distinct, 0 same_view_as) · status {'captured': 2, 'pending': 4, 'unreachable': 1} · presented view types in code 7 · mapped 7 · not mapped 0

CHECK PASS
```

`check` after someone adds a sheet without mapping it (exit 1):

```text
screens 7 (7 distinct, 0 same_view_as) · status {'captured': 2, 'pending': 4, 'unreachable': 1} · presented view types in code 8 · mapped 7 · not mapped 1

presented in code but not mapped (1):
  AboutView  <- Views/Settings/AboutView.swift:3

CHECK FAIL
```

`summary` (excerpt):

```text
variants per pattern job over 6 distinct live screens (top 5 each):
  header        3 variants,   0 custom-made · nav-title-inline 3, nav-title-large 2, none 1
  back          4 variants,   1 custom-made · none 2, system-back 2, toolbar-done 1, custom:text-close-top-right 1
  loading       2 variants,   0 custom-made · none 5, system-spinner 1
```

After a design language is picked (`canonical.json`) and a baseline is frozen (excerpt):

```text
  loading       2 variants,   0 custom-made · drift 1 · none 5, system-spinner 1

against baseline (2026-11-21 18:29 CET):
  screens                    6 ->     6
  variants_total            21 ->    21
  blocking_loaders           1 ->     1
```

`capture --dry-run` (headless replay for screens a launch, launch args or a deep link can reach; a capture agent then confirms each shot from the accessibility tree, and screens that need taps go to it directly):

```text
xcrun simctl launch --terminate-running-process booted com.example.trailbook --demo-data
xcrun simctl openurl booted trailbook://new-trip
xcrun simctl io booted screenshot ~/app-map-shots/trailbook/home-002-new-trip/a1b2c3d.png
# expect: New trip

would replay 3 screens headlessly; 3 need taps or a recipe -> ~/app-map-shots/trailbook/capture-todo-a1b2c3d.json
```

In the demo, `captured_head` is a placeholder (`demo0001`), so `diff` reports that it can't diff from it. In a real repo it is a commit hash.

`review` writes a verdict page (PASS / FAIL / SKIP / REVISE, a comment per row, COPY DECISIONS), and `apply-verdicts` folds the pasted decisions back into the map. See `examples/demo-app/review/verdicts.html`.

## Layout

```text
app-map/                    the skill (copy this folder into ~/.claude/skills/)
  SKILL.md                  phases, model routing, rules
  reference/                schema, assess, usage data, design language, apply and upkeep, agent prompts
  scripts/app_map.py        init, build, check, summary, baseline, diff, capture, mark, review, apply-verdicts
  templates/                starter config
examples/demo-app/          invented SwiftUI app with a complete map
```

## Privacy

The map stores code paths and UI structure, never user data. Screenshots and real-data design fixtures live outside git (`shots_dir`). Boards built from real accounts must be anonymised before anyone outside the team sees them.

## License

MIT. See [LICENSE](LICENSE).
