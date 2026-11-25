# Brief — phase 1 unit 1: workspace layout + channel-profile schema and resolution

## What is asked

- Source: `docs/design.md` §3 (workspace, `channel.md` front matter, channel picking), §4 "Built here" (channel profile schema, active-channel logic), §9 phase 1 ("workspace layout, `channel-profile`").
- For: every later skill and command. §5 says each skill reads `channel.md` first and must honour `language`, `presentation`, `formats`, `regions`. They need one loader that returns a validated, inherited profile.
- Why now: first build unit; nothing else in phase 1 can run without a resolved channel.
- Success: a tested Python library that
  1. creates the §3 workspace layout (workspace, brand, channel directories);
  2. loads `channel.md` front matter, merges the `extends` brand front matter, validates the result against the §3 schema;
  3. resolves the active channel(s) from a directory: nearest `channel.md` walking up; inside `brands/<brand>/` all that brand's channels; else the sticky default in `.showrunner/config.yaml`;
  4. sets the sticky default (`/channel use <id>`).
- Constraints: Python ≥3.11, only dependency `pyyaml` (pyproject). Plain files (principle 6). Credentials must stay outside the workspace (principle 7).

## What I found

- Repo holds only `docs/design.md`, `.claude-plugin/plugin.json`, `tests/test_plugin_manifest.py`, `pyproject.toml`. No code yet.
- §5 layout puts Python in `scripts/` and file templates in `templates/`. No package; tests will need `pythonpath = ["scripts"]` in pytest config.
- Verify steps: `ruff check`, `ruff format --check`, `pytest -q`.
- `kiln blast`: only `docs/design.md` mentions the terms outside `.venv`.
- No DNA store; no `.kiln/learnings/`.

## Decisions taken under --auto (my judgment; overridable)

- "Phase 1 unit 1" is not defined in the design. The unit is what the request names: layout + schema + resolution. Out of scope: `/channel` commands, `skills/channel-profile/SKILL.md`, a CLI, the `/channel init` wizard, OAuth.
- Inheritance follows the explicit `extends` path, one level, deep-merging mappings; the channel wins; lists are replaced, not merged.
- Defaults filled only where the design states them: `auto_approve.replies: []` (§5.2 "stays the default"), `providers.local_measure: false` (decision 9), `providers.transcripts: auto` (decision 9). Every other §3 field is required after merge.
- `id` must equal the channel directory name `<platform>-<handle>` (§3 layout).
- `account.type` is required for TikTok only; `account.brand_account` is YouTube-only and optional.
- Brand template ships `regions: [US]` as an editable placeholder, because `/channel init` asks only platform, handle, language and presentation.

## Still unknown

- Nothing blocking. Rewriting `config.yaml` on `/channel use` drops YAML comments in that file (pyyaml cannot round-trip them).

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
