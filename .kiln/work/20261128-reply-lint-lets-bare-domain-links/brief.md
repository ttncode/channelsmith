# Brief — fix: reply lint lets bare-domain links through

## What is asked

- Found in review of the eval suite (2026-11-28): `scripts/reply_lint.py:18` matches `https?://|www\.` only, so a draft with `doi.org/10.1037/h0054651` or `wa.me/123` passes the lint before posting. `reply-rules.md` says no links unless the owner approved the answer.

## Decisions taken (auto mode; overridable)

- `LINK` also matches a bare domain: a word, a dot and a common top-level domain (`com org net io me edu gov co ly be gl tv app dev info`), case-insensitive.
- Text like `e.g.`, `0:40`, `Node.js` or `Gilovich et al.` stays clean.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
