# Brief — fix: posting needs the owner's decision record, outside the queue

Follows `20261128-fix-approval-guard-lets-ordinary-commands` (PR #17, merged), whose review left this open (Deferred #1 #2 #5).

## What is asked

- Make the owner's approval something the agent cannot write, so a forged "approved" item never posts, whatever gets past the text-matching hook.

## What I found

- An item counts as approved when its own file says `status: approved` and `confirmed_by: terminal`. The agent's CLI writes that same `queue/` directory (pending items, outcomes, posting locks), so the OS sandbox cannot deny it there without breaking the plugin.
- The payload hash (`payload_sha256`) has no secret: whoever writes the item can write its hash.
- Checks today: `engage.check_postable` and `moderate_item`, `youtube_manage.approved_action`, `publish.is_approved` and `owner_approved_batch`, and `engage.faq_answers_by_key` (the FAQ answers that auto-replies may quote).
- A weekly batch lists its items by path only, so an item edited after the batch's approval still posts. `publish run` has no `own_item` check (PR #16 Deferred #11).
- On Linux and WSL2 a sandbox `denyWrite` entry takes a literal path or a trailing `/**`, and a path missing at session start has no effect.

## Decisions taken (auto mode; overridable)

- The owner's terminal program also writes a **decision record** per decided item: `~/.config/channel-manager/decisions/<channel-id>/<item file stem>.json` with the item's name and `created_at`, the status, the payload hash and the time. The directory is `0700`, the file `0600`.
- Every posting check requires an approve record that matches the item's `created_at` and its current payload hash. An item without one is refused with "no decision from the owner's terminal".
- A weekly batch lists each item with its payload hash; its record covers those hashes, so an item changed after the batch's approval is refused.
- FAQ answers count only with a record. The FAQ auto-reply rule is unchanged and still checked when posting.
- `publish run` gains `own_item`.
- `channel-manager doctor` adds `decisions-protected`: it tries to create a file in the decisions directory and passes when that fails; its fix names the literal `denyWrite` and `Edit(...)` entries. Design §5.4 gives those entries.
- The hook also refuses file-tool writes and shell text that name the decisions directory.
- Items the owner already approved before this change have no record and are refused: queue them again. The owner's workspace has only launch decisions, which no posting command reads.
- Not here: protecting the brake from deletion by the agent; the FAQ auto-reply daily cap at posting time.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
