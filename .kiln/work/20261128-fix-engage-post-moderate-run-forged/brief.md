# Brief — fix: `engage post` and `engage moderate` run a forged item

Follows `20261128-add-youtube-channel-management-actions-through` (PR #15, merged), whose review found this (finding #17).

## What is asked

- Close the gap PR #15 closed for `manage apply` in the two other commands that post on the owner's behalf.

## What I found

- `post_replies` and `apply_moderation` (`scripts/engage.py`) take any item path. They check `kind`, `status` and `confirmed_by` in the file, never that the file is in the channel's `queue/`. The hook guards only `channels/<id>/queue` paths, so an agent steered by a comment can write an "approved" YAML elsewhere and post replies or approve held comments with no owner decision.
- An item from another channel's queue runs with this channel's credentials.
- A valid edit to an approved item's payload (another reply text) posts what the owner never saw: decisions store `payload_sha256` since PR #15, but nothing reads it here.
- Status is checked before `posting_lock` is taken, so two overlapping runs can both pass.
- The hook refuses `engage post <channels/…/queue/…yaml>`, the step the `engage` and `autopilot` skills tell the agent to run.

## Decisions taken (auto mode; overridable)

- One helper in `approval_queue` for every command that acts on an approved item: `own_item(channel_dir, item_path)` refuses a path outside the channel's `queue/`; `approved_payload(item, item_path)` refuses a payload whose hash no longer matches the decision. `youtube_manage` uses them too.
- `engage post` and `engage moderate` take no item path: they act on every approved item of their kind in the channel's queue, reporting `results` and `errors`, as `manage apply` and `publish run --all` do.
- The status check moves inside the lock in both.
- A reply or moderation item decided before PR #15 has no hash and is refused with "queue it again". The owner's one workspace has no reply or moderation item.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
