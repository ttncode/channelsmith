# Brief — phase 4: analyze, weekly review, drop-offs

Follows `20261125-build-phase-3-publish` (PR #5, merged).

## What is asked

- Owner's words: "Build this plugin fully. Open new kiln works for each phase and just continue new phase when done." This work is phase 4.
- §9 phase 4 scope: `analyze`, the weekly review, `dropoffs.py`.
- §9 done when: "The first weekly review and drop-off report come from real data. Open questions 3 and 10 are resolved." Real data needs the owner's channel; this work makes it one command each and resolves both questions on paper.
- Sources: §8.8, §8.1 early KPIs, §6.1/§6.2 analytics, §5.3 W4 (TikTok Studio export), §7 retention.

## What I found

- Research pass (official sources, 2026-11-25):
  - yutu v0.11.1 asks for `youtube`, `youtube.force-ssl` and `youtube.channel-memberships.creator`; no flag changes them. Its token file is a Go oauth2 token (`access_token`, `token_type`, `refresh_token`, `expiry`).
  - Analytics API v2 `GET https://youtubeanalytics.googleapis.com/v2/reports` accepts the `youtube` scope (`ids=channel==MINE`, `startDate`/`endDate` `YYYY-MM-DD`). Unverified with a live call; the Cloud project also needs the YouTube Analytics API enabled.
  - Retention: `dimensions=elapsedVideoTimeRatio`, `filters=video==ID[;youtubeProduct==CORE]`, metrics `audienceWatchRatio,relativeRetentionPerformance`; 100 points, ratio 0.01–1.0. `youtubeProduct` has no SHORTS value. Retention data lags 1–2 days.
  - Per-video: `dimensions=video`, `sort=-views`, `maxResults` ≤ 200, metrics `views,engagedViews,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost`; `creatorContentType` splits Shorts. Traffic: `dimensions=insightTrafficSourceType`; geography: `dimensions=country`.
  - **No CTR or impressions in the Analytics API**: they live only in the bulk Reporting API (reach reports, 2026-01-15). The weekly review says so instead of showing CTR.
  - **Open question 10 resolved:** `audienceWatchRatio` can exceed 1 (rewatches/loops); "Stayed to watch" is not in the API. Drop-offs run on long videos only; Shorts are judged by `averageViewPercentage` and `engagedViews / views` (a stand-in for "stayed to watch", labelled as such).
  - **Open question 3 resolved (fallback):** TikTok's app review rules say apps "must not be for private or personal use", so the Display API is not counted on. TikTok numbers come from the Studio export the owner drops in `analytics/tiktok-export/` (W4). Read from search snippets; developers.tiktok.com timed out.

## Decisions taken (auto mode; overridable)

- Analytics reuses the channel's yutu sign-in (`client_secret.json`, `youtube.token.json`): an expired access token is refreshed in memory through Google's token endpoint and never written back, so yutu stays the token's only writer. A 401/403 names `auth youtube` and the Analytics API enablement. A separate `yt-analytics.readonly` sign-in is built only if the live call refuses the `youtube` scope.
- Standard library only (urllib), as `providers/yt_official.py` does; no google-api-python-client.
- `dropoffs.py` compares each step of a video's curve with the median curve of the channel's other long videos (at least 3); a step that falls more than the median by a set margin is a drop. Each drop gets its timestamp, the beat it falls in and any speech gap or static hold from `measure.json` within 3 s. The LLM only names the drop.
- The weekly review is numbers from code (KPIs against §8.1 targets, top and bottom 3, own outliers via `metrics.outlier_scores`, drop-off label counts, Creator Rewards country share for TikTok) with the analyze skill writing the prose; a label seen in 3+ videos is offered for `learnings.md`.
- The TikTok export is a CSV in a fixed column set the skill documents (as `providers/manual.py` does), since Studio's own export format is unverified.
- Deferred: own top videos into `features.csv` (`source: own`), CTR via the Reporting API.

## Still unknown

- Whether the yutu token's `youtube` scope is accepted by a live Analytics call.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
