# Ledger — 20261125-build-phase-1-unit-1-docs

Baseline: `kiln verify --phase full` → lint exit 0, unit exit 0, green.
Spec: docs/design.md (reachable).
Pre-flight: Task 2 consumes Task 1's `load_channel_profile`, `merge_profile`, `validate_channel_profile`, `read_front_matter`, `ChannelProfileError` — names and types match Task 1 Produces. No conflict.
Practices: browser-testing-with-devtools not applicable (no browser code; templates/brand.md is a Markdown file template). source-driven: only `yaml.safe_load`/`yaml.safe_dump`, stable pyyaml API; no doc fetch.
Branch: kiln left the work on `main`; created `feat/20261125-build-phase-1-unit-1-docs` (config `branch_pattern`).
Sandbox: kiln crashed reading `.gitmodules` (a sandbox-masked path, not a real file); kiln verbs that hit it run outside the sandbox.
Task 1: complete (tests: kiln verify --phase full --task 1/2 → lint exit 0, unit exit 0). No fast phase configured; full used per kiln-implement.
Task 2: Ruling: `add_channel` takes platform, handle, language, presentation keyword-only (plan had 6 positional) — user's Python rule caps positional params at 3 — cost if wrong: callers pass by name, no behaviour change.
Task 2: complete (tests: kiln verify --phase full --task 2/2 → lint exit 0, unit exit 0).
Review: 8 readers reported; fix pass fixed #1–#9 (see review.md); suite 66/66, verify full green.
