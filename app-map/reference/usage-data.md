# Phase 2: Real usage data

The map shows what the app contains. Usage shows what people do with it. Verdicts and the design language need both.

## 1. Define "active user" first, in writing

Every count is meaningless without the definition next to it. Default:

> **Active user:** opened the app on a real device on 2 or more distinct days in the last 28 days. Simulators, internal test devices and team accounts are excluded.

Why this default: one open can be a tap from a notification or a test install; two separate days means the person came back. 28 days covers four full weeks, so weekly habits count.

How to exclude simulators: filter on the device model or OS property your analytics records (simulators usually report a model like `arm64` or `x86_64`, or a `$device_type`/`$os` value you can spot), plus a list of the team's own user IDs. Check the filter by counting what it removes.

Quote it as: "N active users on <date> (opened on a real device on 2+ days in 28)". Never quote the number without the date and the definition.

## 2. What to read

All reads are on the active-user cohort, over the same 28 days.

| Read | Question it answers | Feeds |
|---|---|---|
| Tab share | Which tabs people actually open, per active user per week | Tab bar decisions, which tab roots get the most design care |
| Key actions per user | How often each core job happens (log, start, share, comment) | The best-practice job list, flow priorities |
| Top paths from launch | The first 3 to 5 screens after open | Which flows to shorten first |
| Time to first meaningful action | Seconds from open to the first key action | Speed wave target, home screen density |
| Back-outs | Screens opened and closed within a few seconds with no action | Merge and cut candidates, confusing entry points |
| Never-visited screens | Mapped screens with zero views from active users | Hide and cut candidates |

Keep the reads small and named. One table per question, each with its query saved next to the map (`usage/<date>-<read>.sql` or the saved insight link kept privately).

## 3. SwiftUI warning: autocaptured screen names are useless

Analytics SDKs that autocapture screen views on iOS name screens after the hosting controller's type. In SwiftUI that is a generic wrapper such as `UIHostingController<ModifiedContent<AnyView, _EnvironmentKeyWritingModifier<…>>>`, the same for most screens. Paths built on it are noise.

Fix: send an explicit screen event with the map's screen ID.

```swift
extension View {
    /// Sends one screen event keyed by the App Map id. Use the same id as screens.json.
    func mapScreen(_ id: String) -> some View {
        onAppear { Analytics.screen(id) }  // your SDK's screen or capture call
    }
}

// TripDetailView body:
// .mapScreen("home-003-trip-detail")
```

Then the screen ID in analytics and the ID on the map are the same key, so usage joins straight onto `screens.json`. Add the modifier to tab roots and the top flows first; a full rollout can ride the shared-chrome wave.

Until explicit events exist, report path and back-out reads as unavailable. Do not reconstruct them from autocaptured names.

## 4. Privacy

- Read aggregates. Never copy user names, emails, device names or account IDs into the map, a board, or a commit.
- Small numbers identify people. With a small active base, report counts, not per-person timelines.
- Real-data design fixtures (phase 3) are anonymised before they reach a board and stay out of git.
