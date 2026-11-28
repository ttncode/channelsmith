# Bare-domain link lint Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `lint_replies` flags a bare-domain link as `link`.

**Architecture:** widen `LINK` in `scripts/reply_lint.py`.

**Tech Stack:** Python `re`, pytest.

**Spec:** brief `.kiln/work/20261128-reply-lint-lets-bare-domain-links/brief.md`.

## Global Constraints

- An owner-approved FAQ answer may still hold a link.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Bare domain | `Read it at doi.org/10.1037/h0054651`, `DM me on wa.me/123`, `See Example.COM` | `link` | — |
| Not a link | `Yes, e.g. the 0:40 bit.`, `It runs on Node.js today.`, `Gilovich et al. 2000.` | no `link` | — |

## Review Focus

- A sentence that ends in a TLD-like word and a full stop (`Tell me. Then`) stays clean: a domain needs letters straight after the dot.

---

### Task 1: widen the link pattern

**Files:**
- Modify: `scripts/reply_lint.py`, `tests/test_reply_lint.py`

**Acceptance:** both matrix rows pass.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** XS

- [ ] **Step 1: Write the tests.** Expected: FAIL on the bare domains.
- [ ] **Step 2: Widen `LINK`.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

## Plan Change Log

- 2026-11-28, from review. Finding: the 16-ending list lets `discord.gg`, `linktr.ee`, `amzn.to`, `claude.ai` and `example.xyz` through; Unicode dots (`．`, `。`), full-width letters, look-alike letters and zero-width spaces get any domain past; the label pattern is quadratic on a long hyphen run (60,000 characters took 24 s). Amended: the text is NFKC-normalised with zero-width characters removed before the link check; the ending list adds `ai to gg ee so fm xyz link us uk ca de in ru cc tk shop site online`; a domain with a path (`word.letters/`) is a link whatever its ending; an IPv4 address is a link; a label starts only where no word character or hyphen precedes it. Known-bad state avoided: an injected comment's link reaching the owner's queue with a clean lint. KEEP: the approved-FAQ exemption, `Node.js`, `e.g.`, `et al.` and `Tell me. Then` clean. Accepted false alarms, written in a `shortcut:` comment: a missing space before a listed ending (`it.Be well`), `ASP.NET`, `Terminal.app`, "dot.com". Not covered: spaced or bracketed dots (`example . com`, `example[.]com`).
