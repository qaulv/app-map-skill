# Phase 3: Design language

The existing brand spec usually says how the app looks (colour, type, logo). The assessment shows what it is missing: how every screen is built and how it behaves, so two screens can't differ by accident. This phase writes that, as a spec. No product code.

## 1. Directions are whole-app

A direction is a language for the whole app, not a restyle of one feature. Each one answers, for every screen:

- **The unit.** What everything is made of (a card, a tile, a type block, a list row).
- **Movement.** How a person gets from one screen to the next: push, sheet, cover, zoom, scroll. One model, named.
- **Loading.** The one way content appears (skeleton, blur-up, cached first).
- **Density.** How many items a screen may hold, how many taps the top jobs may take.
- **What it drops.** Patterns that go away for good (a carousel, a second close style, tabs inside screens).
- **Best at / costs.** Stated plainly, so the pick is a trade, not a beauty contest.

Make 3 directions. Treat the current brand rules as optional inputs, not constraints; keep only what the product itself requires (its promise, its core idea). A direction that only makes sense on one screen is not a direction.

## 2. One test surface, then the core screens

1. Pick one **test surface**: a screen that exercises the hard cases (mixed media, many numbers, a social layer, a detail view behind it). Show every direction on it first, with today's version beside it.
2. Then show each direction across the **core screens**: every tab root plus the most-used detail screen. This is where a direction either holds or falls apart.
3. Go one level deeper on the finalists: the screens behind the core screens, and a hybrid if the owner's comments praise parts of two directions. Give the hybrid one testable rule ("tab roots are walls; tapping opens a page").

## 3. Build with real, anonymised data

Invented data is too kind. Pull one real account's data into a fixture, anonymise it (names, faces, places, handles, IDs), and feed every direction the same fixture. Real data exposes stress cases:

- duplicates (the same session imported twice),
- long names that wrap or truncate,
- dense periods (ten items in one day) and empty periods,
- missing photos, portrait vs landscape photos,
- units and numbers that don't fit the slot.

Mark each phone on the board: green where the direction holds with real data, red where it bends or breaks, with one line on why. Keep the fixture out of git and out of anything published.

## 4. UX movement, not just UI

For each direction draw the top five jobs as thumbnail strips: the screens passed and what the thumb does between them (tap, swipe, pinch, pull). Count taps from launch. Often the tap counts come out equal across directions; what differs is what the thumb has to learn.

Rules of thumb:

- Prefer gestures people already know from apps they use daily (a card grows into a page, edge-swipe back, pull down to dismiss).
- An invented gesture is a shortcut, never the only way. Every page keeps a visible back and the system back gesture.
- Animations carry meaning (where did this come from, where will it go) and use shared timing tokens.

## 5. Behaviour rules worth checking

Common iOS behaviour rules to assess and decide on, each as one row with a do and a don't from the app's own screens:

| Rule | Check in code |
|---|---|
| Skeleton loaders show the page's shape while content loads | Count skeleton vs spinner vs custom loaders |
| Continuous (squircle) corners match the system | Explicit corner styles, custom shapes |
| Tabular (fixed-width) digits on changing numbers | Timers, paces, counters, stat blocks |
| One-time-code autofill on every code field | Text content type on code inputs |
| Shared-element transitions: the tapped item grows into the next screen | Matched-geometry or zoom transitions |
| Optimistic UI: update on tap, save in the background, roll back on failure | Writes that wait on the network before the screen changes |
| Undo instead of "are you sure" | Confirmation dialogs and alerts |
| Balanced line breaks on titles | Single words alone on a title's last line |
| Blurred placeholders until a photo loads | Remote images without a placeholder |

Counts from `grep` are rough signals, not audits; say so.

## 6. Decide and record

1. Review page: one row per direction (then one row per pattern job), PASS / FAIL / SKIP / REVISE, comment, COPY DECISIONS, the agent's pick marked.
2. The owner picks a direction. Then, per pattern job, the canonical variant: an existing component when one is good enough, otherwise three options on a board first.
3. Write `canonical.json` (`{"header": "…", "back": "…", "loading": "…"}`) and the spec (screen anatomy, components, loading and motion, density limits, what carries over unchanged).
4. `app_map.py build` now sets `drift` on every screen off the canonical; `summary` prints drift per job. That list is the work order for phase 4.

**Gate:** phase 4 starts only when the owner has approved the language as a whole.
