# Brief — phase 3: publish

Follows `20261125-build-phase-2-docs-design-md` (PR #4, merged).

## What is asked

- Owner's words: "Build this plugin fully. Open new kiln works for each phase and just continue new phase when done." This work is phase 3.
- §9 phase 3 scope: `publish` and the approval queue, yutu MCP per channel, TikTok inbox and package modes.
- §9 done when: "Open questions 1 and 2 resolved; one approved YouTube upload; one TikTok package posted by the owner." The uploads need the owner's accounts; this work makes them one command each.
- Sources: §8.6, §6.1, §6.2, §5.2, §5.3 (W1–W3), principle 3 (a human approves anything public), and the phase 1 review's deferred item: owner approval must be code-enforced before publish items use the queue.

## What I found

- Research pass (official sources, 2026-11-25):
  - **Open question 1 resolved:** YouTube revision history, 2026-11-02 — uploads from unverified API projects are no longer restricted to private (some may default private by account settings).
  - **Open question 2 resolved:** Google OAuth docs — a Testing-status project with YouTube scopes gets refresh tokens that expire after 7 days.
  - `videos.insert` has its own bucket since 2026-06-01: 100 calls a day, 1 unit each. `status.publishAt` needs `privacyStatus: private`; the synthetic-media field is `status.containsSyntheticMedia`.
  - yutu v0.11.1: `yutu video insert --file … --categoryId … --privacy … [--publishAt] [--containsSyntheticMedia] [--thumbnail] [--playlistId] --output json --yes`; `--yes` is required without a TTY. Env `YUTU_CREDENTIAL`, `YUTU_CACHE_TOKEN`, `YUTU_ROOT` (all files are opened under `YUTU_ROOT`). Its MCP write tools need an MCP confirmation round-trip, so scripts use the CLI. A missing or unrefreshable token falls back to an interactive browser flow, which would hang an unattended run.
  - TikTok inbox: `POST /v2/post/publish/inbox/video/init/` (FILE_UPLOAD, `video_size`, `chunk_size`, `total_chunk_count`), `PUT upload_url` with `Content-Range`, chunks 5–64 MB (last up to 128 MB, under 5 MB whole), status via `/v2/post/publish/status/fetch/`; at most 5 pending shares per 24 h; token refresh returns a new refresh token that must be stored. Read from Context7's index of developers.tiktok.com (the site timed out), not live.
  - Claude Code hooks: `UserPromptSubmit` receives the typed `prompt`; `PreToolUse` gets `tool_input.command` and can deny with `permissionDecision: "deny"`. The transcript format is not documented, so the guard records prompts itself.

## Decisions taken (auto mode; overridable)

- **Owner approval in code:** a plugin `UserPromptSubmit` hook records what the owner typed per session in `${CLAUDE_PLUGIN_DATA}`; a `PreToolUse` hook lets `showrunner queue decide` run only when its `--answer` is exactly that text, and denies Bash, Write and Edit calls that touch the recorded prompts or a `queue/*.yaml` file. `decide` stores the answer on the item. This blocks the agent approving on its own after reading injected platform text; it cannot stop a determined local user, which is not the threat.
- YouTube uploads go through the yutu CLI with `YUTU_ROOT=/` and absolute paths (credentials stay in the channel's credentials dir), stdin closed so the browser fallback fails fast instead of hanging; `showrunner auth youtube` runs `yutu auth` for the owner and records the date, and doctor fails the OAuth check 7 days later while `youtube.oauth_testing` is true (default).
- TikTok default mode is `package` (open question 8 is still open); `inbox` is built behind `publish.tiktok_mode: inbox` with the Content Posting API through urllib, unverified against the live API.
- A publish item is queued only when lint passed and QC passed (or an override is recorded in `qc-report.md`), from a `renders/<id>/package.yaml` the package skill writes. Under `auto_approve.publish: after-batch` approving the week's batch decision approves its listed items; under `never` each item is approved on its own.
- Every upload, package and owner post is logged in `published/publish-log.md` and `published/<idea-id>.yaml` with the platform id, URL and go-live time.

## Still unknown

- TikTok OAuth's PKCE and redirect-URI rules for desktop apps were not confirmed; `auth tiktok` exchanges a code the owner pastes and says the rules are unverified.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
