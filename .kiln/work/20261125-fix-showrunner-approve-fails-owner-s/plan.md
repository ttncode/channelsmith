# Fix owner terminal approvals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `open_terminal()` opens the owner's real terminal, so `showrunner approve`, `consent faq-replies` and `brake clear` work.

**Architecture:** Replace the text-mode `"r+"` open of `/dev/tty` with an unbuffered binary open wrapped in a UTF-8 `TextIOWrapper`; keep the "no terminal" error for shells without one.

**Tech Stack:** Python 3.12 stdlib (`io`, `pty` in the test), pytest.

**Spec:** `docs/design.md` principle 3 (owner approvals only in the owner's terminal); brief `.kiln/work/20261125-fix-showrunner-approve-fails-owner-s/brief.md`.

## Global Constraints

- Approvals stay possible only where `/dev/tty` opens; the agent's shell (no controlling terminal) still gets the existing error text.
- No new dependency.

## Risk flags

- security: the function is the owner-approval gate; the fix must not make it open without a controlling terminal.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|---------------|----------------------------|----------------|
| Real terminal | process has a controlling tty | returns a text stream that writes and reads lines | — |
| No terminal | `/dev/tty` open raises `OSError` | raises `ValueError` with the existing message | unchanged |

## Review Focus

- A terminal answer with non-ASCII text (owner types a Vietnamese reason): the stream decodes UTF-8. Covered by the pty test writing and reading a line.

---

### Task 1: Open the real terminal

**Files:**
- Modify: `scripts/terminal_approval.py` (`open_terminal`)
- Test: `tests/test_terminal_approval.py`

**Acceptance:** under a pseudo-terminal `open_terminal()` returns a stream that writes and reads a line; without one it still raises the `ValueError`.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** XS

**Interfaces:**
- Produces: `open_terminal() -> TextIO` (unchanged signature).

- [ ] **Step 1: Write the failing test** `test_open_terminal_works_in_a_real_pseudo_terminal`: in a `pty.fork` child, run `open_terminal()`, write `"ready\n"`, read one line, print `"got <line>"` to the tty; the parent sends `"héllo\n"` and asserts the output contains `got héllo`.
- [ ] **Step 2: Run it** — Expected: FAIL (child prints the `ValueError` / no `got héllo`).
- [ ] **Step 3: Implement** — `io.TextIOWrapper(open("/dev/tty", "r+b", buffering=0), encoding="utf-8", write_through=True)` inside the existing `try`.
- [ ] **Step 4: Run the suite** — Expected: PASS, including the existing no-terminal tests.
