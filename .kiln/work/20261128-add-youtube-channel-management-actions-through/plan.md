# YouTube channel management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** The owner can change their channel, their published videos and their playlists, and like a video, each through one approved queue item.

**Architecture:** `scripts/youtube_manage.py` validates an action, queues it as kind `manage` and, once the owner approved it in their terminal, runs the matching yutu command. The CLI gains `manage queue --file` and `manage apply <item>`; a `manage` skill and a `/channel manage` route drive it.

**Tech Stack:** Python 3.11+, pytest, yutu v0.11.1.

**Spec:** brief `.kiln/work/20261128-add-youtube-channel-management-actions-through/brief.md`; `docs/design.md` §8.9 is added by task 2.

## Global Constraints

- Only an item with `status: approved` and `confirmed_by: terminal` is applied (principle 3).
- Each write logs 50 units in the `data` quota bucket and is refused when fewer than 50 of the 10,000 daily units are left.
- A braked channel applies nothing.
- Commands are argv lists through `tools.run_tool`, with `yutu_env`.

## Risk flags

- security: the feature changes a public channel; the approval check and the hook are its gate.
- public-api: new CLI commands `manage queue` and `manage apply`; new queue kind `manage`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| channel-update | `channel_id`, `description`, `keywords` | argv `yutu channel update --id … --description … --keywords a,b --output json --yes` | — |
| video-update | `video_id`, `title`, `privacy: public` | argv `yutu video update --id … --title … --privacy public …` | — |
| video-like | `video_ids: [a, b]`, `rating: like` | argv `yutu video rate --ids a,b --rating like --yes` | — |
| playlist-create | `channel_id`, `title`, `privacy` | argv `yutu playlist insert …`; outcome holds the new playlist id | — |
| playlist-add | `channel_id`, `playlist_id`, `video_id` | argv `yutu playlistItem insert --kind video --kVideoId … --playlistId … --channelId … --privacy public …` | — |
| Unknown action or field | `action: video-delete`; `rating: dislike`; an extra key | — | ValueError naming it; nothing queued |
| Nothing to change | `channel-update` with only `channel_id` | — | ValueError |
| Too long | title over 100, description over 5000 (video) or 1000 (channel) | — | ValueError |
| Bad id | `video_id` with a space or leading `-` | — | ValueError |
| Not approved | pending item, or approved without `confirmed_by: terminal` | — | ValueError, yutu not run |
| Applied twice | item already `published` | — | ValueError, yutu not run |
| Braked channel | brake set | — | error, yutu not run |
| Quota spent | 9,960 units used today | — | ProviderError, yutu not run |
| yutu fails | exit 1 | item `failed` with the error | ToolError |
| TikTok channel | `platform: tiktok` | — | ValueError: YouTube only |
| Approval card | a `manage` item in the terminal | the card shows the action and every field | — |

## Review Focus

- A value starting with `-` passed to yutu as a flag: ids are checked by pattern; free text follows its own flag, so yutu reads it as that flag's value. Covered by the "Bad id" row.
- The hook must keep refusing a direct `yutu … update` from the agent: existing hook tests cover `update`, `insert`, `rate`.

---

### Task 1: validate, queue and apply a manage action

**Files:**
- Create: `scripts/youtube_manage.py`, `tests/test_youtube_manage.py`
- Modify: `scripts/approval_queue.py` (`KINDS` gains `manage`), `scripts/terminal_approval.py` (card for `manage`), `scripts/channel_manager.py` (`manage queue`, `manage apply`), `tests/test_cli.py`, `tests/test_terminal_approval.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

**Interfaces:**
- Produces: `validate_action(action: dict) -> dict`, `manage_argv(action: dict) -> list[str]`, `queue_action(channel_md: Path, action: dict) -> Path`, `apply_action(channel_md: Path, item_path: Path, *, runner: Runner | None = None, now: datetime) -> dict`.

- [ ] **Step 1: Write the tests**, one per matrix row. Expected: FAIL (module missing).
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

### Task 2: skill, command route and design

**Files:**
- Create: `skills/manage/SKILL.md`
- Modify: `commands/channel.md` (route `manage`), `docs/design.md` (§1 non-goals, §5, §5.3, §8.9), `tests/test_plugin_files.py`

**Acceptance:** `/channel manage` routes to the skill; the skill names each action's fields and says a like is never auto-approved.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_plugin_files.py` → pass.
**Depends on:** 1 · **Size:** S

- [ ] **Step 1: Write the test** (skill exists, route present). Expected: FAIL.
- [ ] **Step 2: Write the skill, route and design section.**
- [ ] **Step 3: Run the suite.** Expected: PASS.
