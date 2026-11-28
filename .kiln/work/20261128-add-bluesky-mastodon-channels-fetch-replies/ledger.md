# Ledger

Pre-flight: Task 2 consumes Task 1's `INSTANCE_PATTERN`; Task 3 consumes Task 2's clients, `sign_in` and `verify` — names match.

Task 1: complete (tests: .venv/bin/python -m pytest -q -p no:cacheprovider → exit 0)
Task 2: complete (tests: same → exit 0)
Task 3: complete (tests: same → exit 0)

Task 3: Ruling: doctor checks the saved sign-in is present and private, not that it signs in — `auth` already proved it at save time, and a Bluesky session per doctor run counts against createSession's own limit — cost if wrong: a revoked app password shows only at the next fetch, as a ProviderError.
Task 3: Ruling: the brake's channel-id pattern and the approval guard's token-file pattern were widened (not in the plan's file list) — the engage post path refused the new ids, and the guard did not know the new secret files — cost if wrong: none found; tests pin both.
Task 3: Ruling: the guard covers Bash and file writes on `bluesky.json` and `mastodon.json`, not the Read tool — the same as YouTube's token today; reading secrets is the gap parked as #19 — cost if wrong: the agent can read the app password or token, as it can the YouTube token.
