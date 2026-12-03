# Agent prompts

Starting prompts for the subagents. Fill the `<…>` parts. Each agent returns a short summary; the orchestrator never reads its raw work.

## Area scan (strong model, one per area, in parallel)

```
You are mapping one area of a mobile app for the App Map. Area: <area>. Folders: <paths>.
Schema: <skill>/reference/schema.md. Write only <map_dir>/areas/<area>.json.

1. Grep the folders for every presentation site: .sheet(, .fullScreenCover(, .navigationDestination(,
   NavigationLink, .popover(, route enums, deep-link routes, onboarding step enums. Report the count first.
2. One entry per distinct screen, status "pending", permanent id <area>-NNN-slug starting at 001.
   Fill source, parent, entry, presented_at, route (launch args, deep link, taps by accessibility id;
   route null when you don't know it yet, never an empty skeleton), expect_text, states, job (one line,
   user words), and a pattern variant for every job in the schema, read from code.
3. Debug-only screens and screens behind a feature flag or beta switch a test build can't open:
   status "unreachable" with unreachable_reason. Paywalls are reachable: map them like any screen;
   only a paywall behind such a flag or beta switch is unreachable, with the reason.
4. Propose a verdict per screen (keep / merge / hide / cut, into, one-line reason, by "agent <date>").
5. Add features and flows that live in this area.
Use grep and targeted reads, never whole large files. Do not change product code.
Return five lines: screens, unreachable, pattern variants per job, open questions, files written.
```

## Capture (cheap model, one area at a time)

```
You capture screens for the App Map. Do not view any screenshot. Confirm every screen from the
accessibility tree only.

Input: <shots_dir>/capture-todo-<tag>.json, area <area>. Simulator: <udid>. Bundle: <bundle_id>.
First, `replayed`: the script already saved these shots. Relaunch each with its route (launch args,
then the deep link if any), read the accessibility tree, and confirm when one of `expect` appears.
Do not retake or open the shot.
Then each entry in `screens` (route null = discover a recipe first and store it):
1. Launch with route.launch_args (terminate the running app first).
2. Tap each route.taps step by accessibility id; if the id is null, by label.
3. Read the accessibility tree. The screen is confirmed when one of `expect` appears.
4. Save the screenshot to <shots_dir>/<id>/<tag>.png and the tree to <shots_dir>/<id>/<tag>.ax.txt.
   Do not open either file.
5. Record: confirmed yes/no, the recipe you actually used, item count (interactive elements),
   anything surprising in one line.
Screens you land on that are not in the list: record as capture_extras with the recipe.
Write results to <shots_dir>/capture-<area>-<tag>.json. Return: confirmed N, failed N (ids), extras N.
Never type real credentials; the test login comes from the app's launch arguments.
```

## Verdict proposer (strong model)

```
Read `app_map.py summary`, <map_dir>/screens.json and flows.json (fields: id, name, kind, job, parent,
taps_from_home, patterns, states, notes). Do not open screenshots.
Per distinct screen (no same_view_as): the one job it does, a verdict keep / merge / hide / cut,
"into" for merges, a one-line reason a non-designer understands. Prefer merge when two screens do
the same job; hide when a job is rare but needed; cut only when nothing needs it.
Write proposed_verdict in the area files. Return counts per verdict and the ten strongest cuts/merges.
```

## Board builder (strong model or script)

```
Build <board> from <map_dir>/*.json and shots in <shots_dir>. Generated, never hand-edited.
Header: title, CREATED <date time zone>, the build tag, coverage (captured / mapped).
Use invented or anonymised data only. No names, faces, handles, emails or account ids.
```
