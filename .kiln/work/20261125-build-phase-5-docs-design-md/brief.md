# Brief — phase 5: engage, autopilot, notifications

Follows `20261125-build-phase-4-docs-design-md` (PR #6, merged).

## What is asked

- Owner's words: "Build this plugin fully. Open new kiln works for each phase and just continue new phase when done." This work is phase 5, the last.
- §9 phase 5 scope: `engage` with `select_replies.py` and `reply-rules.md`, early comment passes, `/channel autopilot`, auto-approve rules, notifications.
- §9 done when: "A full week runs from cron. The owner's time stays within the 5.3 targets … Replies go out only when approved or matched by an auto-approve rule." A week from cron needs the owner's machine and channel; this work makes it installable and testable.
- Sources: §8.7, §5.1 autopilot schedule, §5.2 auto-approve rules and safety brake, §5.3 D1–D3, principle 3, open question 11.

## What I found

- Existing pieces: the approval queue with terminal approval (`showrunner approve`, `confirmed_by: terminal`), the PreToolUse guard (queue files, yutu writes, tokens), the yutu sign-in reused by `youtube_analytics.py` (in-memory refresh), the quota log (`data` bucket), `channel.md` fields `auto_approve.replies` (only `[faq]` allowed) and `notify` (`slack | ntfy | none`), the vendored tt-humanizer lists used by `script_lint.py`.
- YouTube Data API (reference, not called live): `commentThreads.list` (1 unit; `videoId` or `allThreadsRelatedToChannelId`, `order=relevance`, `moderationStatus=heldForReview|likelySpam` needs the owner's OAuth), `comments.insert` with `snippet.parentId` (50 units), `comments.setModerationStatus` (50 units). yutu's token carries `youtube.force-ssl`, which covers all three.
- TikTok has no comment API for replies (§6.2): the owner pastes comments in and replies out.
- `crontab` and `claude` exist on this machine; cron jobs run `claude -p` headless, which has no terminal, so autopilot can never approve anything.

## Decisions taken (auto mode; overridable)

- Comments go through the Data API over urllib with the shared Google sign-in (the token code moves out of `youtube_analytics.py` into `google_signin.py`); no yutu CLI flags to verify, and the agent's Bash stays barred from yutu writes.
- `select_replies.py` applies §8.7 step 4 in code to the comments the skill triaged (category and action per comment): priority order, 15/day YouTube and 10/day TikTok caps, leads to the owner, near-duplicates of an answered question get a heart.
- `reply_lint.py` checks each draft against `reply-rules.md` in code: length, repeated openings in a batch, stacked exclamation marks, more than one emoji, links, the tt-humanizer phrase lists, repeated phrases across the batch.
- A reply batch is one queue item; the owner approves it in their terminal. `engage post` posts only approved replies, spaced out, and writes a paste sheet for TikTok. Moderation suggestions (held or spam) are a second item and run `setModerationStatus` only after approval.
- FAQ auto-approve needs three things the agent cannot write: `auto_approve.replies: [faq]` in `channel.md`, the owner's consent typed in their terminal (`showrunner consent faq-replies`, stored with its date in the credentials directory), and a reply that quotes word for word an FAQ answer approved in the terminal (a `faq` queue item). At most 5 a day. The hook also denies edits to the consent and brake files.
- The safety brake is a per-channel file under `.showrunner/`, set by code on a QC failure, quota error or token error during an autopilot job; every autopilot job checks it first; only the owner clears it in their terminal.
- Notifications: one digest per run, through ntfy (topic from the credentials dir) or a Slack incoming webhook (URL from the credentials dir). A webhook posts to a channel the owner picks, not a DM; the design says DM.
- `showrunner autopilot on|off` writes or removes a marked block in the user's crontab: daily 08:00, every 12 h, every 15 min (early passes run only when `engage due` says a video is at +45 min or +4 h), Sunday, monthly. Each line runs `claude -p "/channel <job>"` in the workspace after checking the brake.
- Open question 11 stays open: the consent record is the express-consent evidence; replies stay `[]` by default.

## Still unknown

- Whether headless `claude -p` runs the plugin's Bash commands without prompts depends on the owner's permission settings; the autopilot skill says what to allow.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
