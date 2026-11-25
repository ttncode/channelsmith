# Phase 3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** Design §9 phase 3 — code-enforced owner approval, publish items and weekly batches in the queue, YouTube upload through the yutu CLI, TikTok package and inbox modes, the publish log, OAuth commands and health checks, and the `publish` skill.

**Architecture:** Hook scripts in `hooks/` guard approvals. `scripts/publish.py` orchestrates: gate (lint + QC), queue, approval check, then a platform adapter — `scripts/youtube_publish.py` (yutu CLI via `tools.run_tool`) or `scripts/tiktok_publish.py` (package writer, Content Posting API over urllib with an injectable HTTP function) — and `scripts/published.py` logs the result. Everything external is injectable, so tests run without accounts.

**Tech Stack:** Python ≥3.11 stdlib + pyyaml; yutu v0.11.1 CLI; ffmpeg (cover frame); Claude Code plugin hooks.

**Spec:** `docs/design.md` §2 principle 3, §5.2, §5.3, §6.1, §6.2, §8.6, §9. Brief: `.kiln/work/20261125-build-phase-3-publish/brief.md`.

## Global Constraints

- Nothing goes public without the owner's approval (principle 3); `auto_approve.publish`: `after-batch` (the batch decision approves its items) or `never` (each item).
- YouTube: `videos.insert` 100 calls/day, 1 unit (own bucket, §6.1 as of 2026-06-01); `publishAt` only with `privacy: private`; `status.containsSyntheticMedia` for AI disclosure.
- yutu: `yutu video insert --file F --categoryId N --privacy P [--title] [--description] [--tags a,b] [--publishAt ISO] [--forKids=false] [--containsSyntheticMedia=B] [--thumbnail F] [--playlistId ID] --output json --yes`; env `YUTU_CREDENTIAL`, `YUTU_CACHE_TOKEN`, `YUTU_ROOT`; `yutu auth -c SECRET -t TOKEN`.
- TikTok (§6.2): privacy has no default — the owner picks; comment, Duet, Stitch start off; no watermark; show "By posting, you agree to TikTok's Music Usage Confirmation"; inbox at most 5 pending shares per 24 h; chunks 5–64 MB, last up to 128 MB, under 5 MB whole; refresh returns a new refresh token to store.
- Google Testing-status refresh tokens expire after 7 days (open question 2).
- Secrets only in the credentials dir; logs never contain tokens.

## Risk flags

- security: approval enforcement, OAuth tokens, uploads to the owner's real accounts.
- public-api: new CLI subcommands, `package.yaml`, `published/<idea-id>.yaml`, hook contracts.

## Practices applied

- api-and-interface-design: one error envelope; ValueError / LookupError / ToolError / ProviderError as before; `PublishError` is not added — a refused publish is a ValueError naming the gate.
- documentation-and-adrs: docstrings name side effects (uploads, files written).
- threat-model: the agent reads untrusted platform text, so approval is decided only from what the owner typed (UserPromptSubmit), checked by a PreToolUse hook; queue files are written only by the CLI; tokens never printed.
- observability: every publish writes a log line with platform, id, URL and time.
- frontend/a11y: no UI.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Record prompt | UserPromptSubmit `{session_id, prompt}` | `<data>/prompts/<session>.txt` holds the prompt | no data dir → created |
| Guard allows | `queue decide P approve --answer 'y'`, recorded prompt `y` | allow (no output) | — |
| Guard denies | `--answer 'y'`, recorded prompt `publish it` / no record / no `--answer` | deny with reason | malformed command → deny |
| Guard ignores | any other Bash command | no decision | — |
| Guard protects files | Bash or Write/Edit touching `prompts/` data or `queue/*.yaml` | deny | — |
| Decide records answer | decide with answer | item `answer` saved | missing answer → ValueError |
| Publish gate | lint fail / QC fail without override / no package.yaml / no final.mp4 | ValueError naming the gate | — |
| Package validate | YouTube without category / publish_at with public / TikTok without privacy choice | ValueError naming the field | — |
| Batch | 3 pending publish items | one decision item listing their paths, origin `publish:batch` | none pending → ValueError |
| Approved? | after-batch + batch approved / never + item approved / neither | True / True / False | — |
| YouTube argv | package with publish_at | `--privacy private --publishAt …`, env with absolute paths, `--yes` | — |
| YouTube output | yutu JSON `{"id": "abc"}` | video id, URL `https://youtu.be/abc` | non-JSON → ToolError |
| YouTube quota | 100 uploads logged today | refuse before calling | ProviderError |
| TikTok package | final.mp4 + package | `queue/tiktok-<idea>/` with video, caption.txt, cover.jpg, checklist.md (privacy unchosen, music line) | — |
| TikTok chunks | sizes 3 MB, 70 MB, 200 MB | 1 chunk; chunk plan per rules | — |
| TikTok inbox | fake HTTP: init ok, PUT 206/201, status SEND_TO_USER_INBOX | publish_id recorded, status `inboxed` | `spam_risk_too_many_pending_share` → ProviderError with the 5/24 h rule |
| TikTok token | expired access token, valid refresh | refreshed, new refresh token saved | refresh expired → ProviderError "run auth tiktok" |
| Publish log | upload done | `published/<idea>.yaml` + a line in `publish-log.md` | — |
| Record owner post | `publish record IDEA --url … --video-id …` | log updated with go-live time | unknown idea → LookupError |
| Doctor OAuth | testing app authorised 8 days ago | `youtube-oauth` fails with the re-auth fix | no auth log → fails |

## Review Focus

1. A recorded prompt with surrounding spaces or a trailing newline — answers compare after stripping whitespace. Pinned in Task 1.
2. A shell command chaining `queue decide` after `;` or `&&` — the guard still finds and checks it. Pinned in Task 1.
3. Publishing an item twice — the second run is refused because the item is already `published`. Pinned in Task 6.
4. A `publish_at` in the past — ValueError, YouTube would reject it. Pinned in Task 3.
5. yutu printing a token-refresh prompt (no token) — non-zero/empty output becomes a ToolError naming `auth youtube`. Pinned in Task 4.

---

### Task 1: Approval guard hooks — `hooks/hooks.json`, `hooks/record_prompt.py`, `hooks/approval_guard.py`; `approval_queue.decide(answer=)`

**Files:** Create the three hook files; Modify `scripts/approval_queue.py`, `scripts/showrunner.py` (`queue decide --answer`), `commands/channel.md` (approve passes the owner's words); Test `tests/test_hooks.py`, extend `tests/test_approval_queue.py`, `tests/test_cli.py`.
**Produces:** `record_prompt.main(stdin, data_dir) -> None`; `approval_guard.decision(event: dict, data_dir: Path) -> dict | None` (None = no decision; else `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": …}}`); `decide(…, answer: str, …)` required, stored as `answer`. Data dir from `$CLAUDE_PLUGIN_DATA`, fallback `~/.local/share/showrunner`.
- [ ] Tests per Matrix rows "Record prompt", "Guard …", "Decide records answer" and Review Focus 1–2. Fail → implement → pass.

### Task 2: Queue support for publish — payload, outcome status, batch

**Files:** Modify `scripts/approval_queue.py`; Test extend `tests/test_approval_queue.py`.
**Produces:** `add_item(…, payload: dict | None = None)`; `set_outcome(item_path, status, *, details: dict, now)` (status `published` | `packaged` | `inboxed` | `failed`, only from `approved`); `items(channel_dir, *, kind=None, status=None) -> list[dict]`.

### Task 3: Package file — `scripts/package.py` `read_package`

**Files:** Modify `scripts/package.py`, `skills/package/SKILL.md`; Test extend `tests/test_package.py`.
**Produces:** `read_package(path: Path, *, platform: str, now: datetime) -> dict` — YouTube: `title`, `description`, `tags[]`, `category_id` (int), `privacy` (private|unlisted|public, default private), `publish_at` (ISO, future, forces private), `made_for_kids` (bool, default False), `ai_disclosure` (bool, required), `thumbnail` (path, optional), `playlist_id` (optional); TikTok: `caption`, `hashtags[]`, `privacy_level` (required, one of `PUBLIC_TO_EVERYONE`, `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR`, `SELF_ONLY`), `allow_comment`/`allow_duet`/`allow_stitch` (default False), `cover_time_s` (default 0), `ai_disclosure` (bool, required).

### Task 4: YouTube upload — `scripts/youtube_publish.py`

**Files:** Create; Modify `scripts/tools.py` (`default_runner` stdin `DEVNULL`); Test `tests/test_youtube_publish.py`.
**Produces:** `UPLOADS_PER_DAY = 100`; `yutu_env(credentials_dir) -> dict` (`YUTU_ROOT="/"`, absolute `YUTU_CREDENTIAL=<creds>/client_secret.json`, `YUTU_CACHE_TOKEN=<creds>/youtube.token.json`); `video_insert_argv(final: Path, package: dict) -> list[str]`; `upload_video(final, package, *, credentials_dir, workspace, runner=None, now) -> dict` (`video_id`, `url`; quota bucket `upload` refuses at 100; ToolError mentioning `auth youtube` on failure or non-JSON).

### Task 5: TikTok — `scripts/tiktok_publish.py`

**Files:** Create; Test `tests/test_tiktok_publish.py`.
**Produces:** `MUSIC_CONSENT = "By posting, you agree to TikTok's Music Usage Confirmation"`; `write_package(channel_dir, idea_id, final, package, *, runner=None) -> Path` (copies the video, writes `caption.txt`, `cover.jpg` via ffmpeg `-ss` frame, `checklist.md`); `chunk_plan(size: int) -> tuple[int, int]` (chunk_size, total_chunk_count); `TikTokClient(credentials_dir, *, http=urlopen_json, now)` with `access_token()` (refresh when expired, store the new refresh token), `upload_to_inbox(final) -> str` (publish_id), `status(publish_id) -> str`; `exchange_code(credentials_dir, code, redirect_uri, *, http, now)`.

### Task 6: Publish flow and log — `scripts/publish.py`, `scripts/published.py`

**Files:** Create both; Test `tests/test_publish.py`.
**Produces:** `published.py`: `record_publication(channel_dir, idea_id, *, platform, status, details, now) -> Path` (`published/<idea>.yaml` + a `publish-log.md` line); `record_owner_post(channel_dir, idea_id, *, url, video_id, now)`. `publish.py`: `queue_publish(channel_md, idea_id, *, now) -> Path` (gates: script.check.json pass, qc-report.json pass or overrides recorded, final.mp4, package.yaml valid); `queue_batch(channel_md, *, week: str) -> Path`; `is_approved(item, *, mode, batches) -> bool`; `run_publish(channel_md, item_path, *, runner=None, http=None, now) -> dict` (refuses unapproved and already-published items; YouTube upload, TikTok package or inbox; outcome + log).

### Task 7: Auth, doctor, MCP config

**Files:** Create `scripts/auth.py`; Modify `scripts/doctor.py`; Test `tests/test_auth.py`, extend `tests/test_doctor.py`.
**Produces:** `auth.py`: `youtube_auth_argv(credentials_dir) -> list[str]`; `record_auth(credentials_dir, platform, now)` (`<creds>/auth-log.json`); `mcp_config(workspace) -> dict` (one `yutu-<channel-id>` stdio server per YouTube channel, env from `yutu_env`); doctor: `youtube-oauth` (secret and token files, authorised within 7 days while `youtube.oauth_testing` is not false), `tool-yutu`, `tiktok-token` (inbox mode: refresh token not expired).

### Task 8: CLI and skills

**Files:** Modify `scripts/showrunner.py` (`publish queue IDEA`, `publish batch --week`, `publish run [IDEA|--all]`, `publish record IDEA --url --video-id`, `auth youtube`, `auth tiktok --code --redirect-uri`, `mcp-config`); Create `skills/publish/SKILL.md`; Modify `commands/channel.md` (`publish`, `approve --answer`), `tests/test_plugin_files.py` (hooks.json shape, publish skill); Test extend `tests/test_cli.py`.
