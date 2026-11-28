# Bluesky and Mastodon channels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** a Bluesky or Mastodon channel fetches its replies and mentions and posts the replies the owner approved, through the existing engage flow.

**Architecture:** two clients, `scripts/bluesky_client.py` and `scripts/mastodon_client.py`, each with `comments(since) -> list[dict]` and `reply(comment_id, text) -> str`, on `google_signin.http_request`. The profile accepts the platforms; `auth` saves their secrets from the owner's terminal; the CLI picks the client by platform.

**Tech Stack:** Python 3.11 standard library (`urllib`, `html.parser`, `getpass`), pytest.

**Spec:** brief `.kiln/work/20261128-add-bluesky-mastodon-channels-fetch-replies/brief.md`.

## Global Constraints

- Secrets only in the credentials directory, files 0600; never printed, never in the workspace.
- Posting only through `engage post`, which already requires the owner's approval record.
- Bluesky service `https://bsky.social`; Mastodon instance from the handle (`@user@instance` → `https://instance`).
- Reply cap 15 per run on both.
- The Mastodon instance is a plain domain name (letters, digits, hyphens, dots; at least one dot; no IP address, port, path or user info) and is reached over HTTPS only: the token goes to it.
- Error messages carry the platform's status and error text, never a request header or the secret.

## Risk flags

- security: stores an app password and an access token; posts replies to the public.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Profile | `platform: bluesky`, handle `@inner.bsky.social`; `platform: mastodon`, handle `@inner@mastodon.social` | valid; ids `bluesky-inner.bsky.social`, `mastodon-inner@mastodon.social` | a Mastodon handle without an instance is refused |
| Auth | owner types the secret | file saved 0600 with the handle or instance; the secret is not in the command's output | a refused sign-in saves nothing and says the platform's error |
| Bluesky fetch | notifications `reply`, `mention`, `quote`, a `like`, one by the channel itself, one older than the window | the three in the window, own one dropped, in the comments-file shape | HTTP error → ProviderError |
| Bluesky paging | two pages joined by `cursor` | both pages read; stops at the first older item | — |
| Mastodon fetch | `mention` notifications with HTML content | plain text, `@acct` author, `status.id` as `comment_id` | — |
| Bluesky reply | parent that is a top post; parent that is itself a reply | `reply.root` = parent, or the parent's own root; `reply.parent` = parent | parent gone → ProviderError |
| Mastodon reply | parent `public`, `unlisted`, `private`, `direct` | text starts with `@acct `; visibility equals the parent's; `Idempotency-Key` set | — |
| Engage wiring | `engage fetch` / `engage post` on each platform | the platform's client is used; replies posted through `post_approved` | `engage moderation` refuses |
| Video commands | publish, weekly review on a Bluesky channel | refused with a plain message | — |
| Doctor | credentials file missing, shared (mode 644), or sign-in refused | failing check with the fix | — |

## Review Focus

- A reply to a Mastodon `direct` or `private` post that would go out `public`: the visibility test covers all four values.
- A comment text or author name that tries to inject: stored as data in the comments file; the existing triage handles it.
- The secret leaking into output, logs or the queue item: the auth test checks the command's output and the saved file only.
- A Bluesky thread whose root post was deleted: the reply still names the root the parent records.
- Paging that never ends: each client stops at the window's start or the last page.

---

### Task 1: profile, workspace and video-command guards

**Files:**
- Modify: `scripts/channel_profile.py`, `scripts/workspace.py`, `scripts/select_replies.py`, `scripts/publish.py`, `scripts/weekly_review.py`
- Test: `tests/test_channel_profile.py`, `tests/test_workspace.py`, `tests/test_select_replies.py`, `tests/test_publish.py`, `tests/test_weekly_review.py`

**Acceptance:** the Profile and Video commands rows pass.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

**Interfaces:**
- Produces: `channel_profile.SOCIAL_PLATFORMS = ("bluesky", "mastodon")`, `channel_profile.VIDEO_PLATFORMS = ("youtube", "tiktok")`, `channel_profile.mastodon_instance(handle: str) -> str`.

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

### Task 2: the two clients

**Files:**
- Create: `scripts/bluesky_client.py`, `scripts/mastodon_client.py`, `tests/test_bluesky_client.py`, `tests/test_mastodon_client.py`

**Acceptance:** the Bluesky fetch, paging, reply and Mastodon fetch, reply rows pass against recorded answers.
**Verification:** as Task 1.
**Depends on:** 1 · **Size:** M

**Interfaces:**
- Produces: `BlueskyClient(credentials: Path, *, http: Http = http_request)`, `MastodonClient(credentials: Path, *, http: Http = http_request)`, each with `comments(*, since: datetime) -> list[dict]` (keys `comment_id`, `video_id`, `author`, `text`, `published_at`, `like_count`) and `reply(comment_id: str, text: str) -> str`; module functions `sign_in(handle: str, password: str, *, http) -> dict` (Bluesky) and `verify(instance: str, token: str, *, http) -> dict` (Mastodon).

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

### Task 3: auth, doctor, engage wiring, skill and design

**Files:**
- Modify: `scripts/channel_manager.py`, `scripts/doctor.py`, `skills/engage/SKILL.md`, `skills/channel-launch/SKILL.md`, `docs/design.md`
- Test: `tests/test_cli.py`, `tests/test_doctor.py`, `tests/test_plugin_files.py`

**Acceptance:** the Auth, Engage wiring and Doctor rows pass.
**Verification:** as Task 1.
**Depends on:** 2 · **Size:** M

**Interfaces:**
- Consumes: Task 2's clients, `sign_in`, `verify`.

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

## Plan Change Log

- 2026-11-28, from review. Findings: the approval guard did not list the two new client modules, so `python3 -c "from mastodon_client import …; ….reply(…)"` posted without the owner; urllib resends the bearer token on a redirect, to any host and over http; the reply target comes from the agent-written comments file, so a forged entry could send an approved reply under any post on the network; a stray `@handle` widens a Mastodon private or direct reply; a lost Bluesky `createRecord` answer posts twice on retry; an empty Bluesky page with a cursor loops; the Doctor row promised a live sign-in the code does not do. Amended:
  - Guard: `bluesky_client`, `mastodon_client` and `channel_manager` join the modules a shell command may not import; the token-file pattern names `bluesky.json` and `mastodon.json` exactly.
  - Requests that carry a token never follow a redirect (a 3xx is a ProviderError).
  - `post_each` passes each reply's approved `quote`; both social clients refuse to post when the live post's text is not that quote. YouTube's client takes the argument and does not check it yet (pre-existing; noted).
  - Mastodon: reply text holding an `@handle` is refused; the parent's content warning is kept on the reply and shown in the fetched text; direct messages are not fetched.
  - Bluesky: before posting, the parent's thread is read and an existing reply by the account with the same text counts as posted; an expired session signs in again once; paging stops on an empty page; a quote's `video_id` is the quoted post.
  - `auth mastodon` shows the instance and has the owner type it back before the token is sent; the no-terminal error names `auth bluesky|mastodon`.
  - Doctor row: checks the saved sign-in is present, private and readable JSON with its keys (no live sign-in: `auth` proved it, and a session per doctor run spends Bluesky's sign-in limit); the yt-dlp check is skipped on these channels.
  - FAQ auto-approve stays off on Bluesky and Mastodon: the consent text the owner signs names YouTube.
  - `save_secret` writes a temporary file and renames it, so a planted link is replaced, not followed, and a crash leaves the old file.
  - `analyze pull|dropoffs` refuse these platforms with the plain message.
  Known-bad state avoided: a reply posted without approval, to a post the owner never saw, or a token sent to another host. KEEP: every row of the matrix above, the approval path, 0600 secrets, the visibility rule.
