# Owner decision records Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** Nothing posts on the owner's approval unless a decision record written by their terminal program matches the item.

**Architecture:** `approval_queue` gains `record_owner_decision`, `owner_decision` and `require_owner_approval` over `~/.config/channel-manager/decisions/<channel-id>/`. `terminal_approval.owner_decides` decides and records; every posting check calls `require_owner_approval` instead of reading `confirmed_by`.

**Tech Stack:** Python 3.11+, pytest.

**Spec:** brief `.kiln/work/20261128-posting-needs-owner-s-decision-record/brief.md`.

## Global Constraints

- The decisions directory is outside every workspace, `0700`, files `0600`.
- A record binds the item's file name, `created_at`, verdict and payload hash.
- The FAQ auto-reply rule is unchanged.

## Risk flags

- security: this is the approval boundary.
- migration: approvals made before the change no longer count.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Owner approves in the terminal | `y` on an item | item approved and a record written, mode 600, dir 700 | — |
| Owner rejects | `n` | record with status `rejected`; nothing posts | — |
| Forged item | `status: approved`, `confirmed_by: terminal`, valid hash, no record | not posted, moderated or applied | ValueError "no decision from the owner's terminal" |
| Record for another item | record copied to another item's name | refused | ValueError |
| Payload changed after the decision | record hash ≠ payload | refused | ValueError |
| Re-created item, same name | `created_at` differs | refused | ValueError |
| Batch approved | record lists each item with its hash | each item publishes | — |
| Item changed after its batch | hash ≠ the batch's | refused | ValueError |
| Old batch | `items` as plain paths | refused | ValueError "queue it again" |
| FAQ answer without a record | approved faq item, no record | not an answer: no auto-reply | — |
| FAQ auto batch | decided by the FAQ rule | posted as today | — |
| `publish run` on an item outside the queue | symlink to elsewhere | refused | ValueError |
| doctor, decisions dir writable | agent can write | `decisions-protected` fails; fix names the rule | — |
| doctor, write refused | OSError | passes | — |
| Hook | Write to `~/.config/channel-manager/decisions/…` | deny | — |

## Review Focus

- Interrupted batch publish: an item marked approved by its batch on one run is still accepted on the next.

---

### Task 1: decision records and every posting check

**Files:**
- Modify: `scripts/approval_queue.py`, `scripts/terminal_approval.py`, `scripts/engage.py`, `scripts/youtube_manage.py`, `scripts/publish.py`, `scripts/doctor.py`, `hooks/approval_guard.py`, `docs/design.md`
- Test: `tests/test_approval_queue.py`, `tests/test_terminal_approval.py`, `tests/test_engage.py`, `tests/test_youtube_manage.py`, `tests/test_publish.py`, `tests/test_cli.py`, `tests/test_doctor.py`, `tests/test_hooks.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** L

**Interfaces:**
- Produces: `approval_queue.decisions_dir(channel_id: str) -> Path`, `approval_queue.record_owner_decision(item_path: Path, decided: dict) -> Path`, `approval_queue.owner_decision(item_path: Path, item: dict) -> dict | None`, `approval_queue.require_owner_approval(item_path: Path, item: dict) -> None`, `terminal_approval.owner_decides(item_path: Path, verdict: str, *, answer: str, now: datetime, choice: int | None = None) -> dict`.

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.
