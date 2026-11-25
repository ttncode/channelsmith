# Workspace layout + channel-profile schema and resolution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** A tested Python library that creates the §3 workspace layout, loads and validates an inherited `channel.md` profile, and resolves the active channel(s) from a directory.

**Architecture:** Two modules in `scripts/` (§5 layout). `channel_profile.py` reads front matter, merges the `extends` brand front matter, fills the design's stated defaults and validates. `workspace.py` creates directories, finds the workspace root, resolves channels and stores the sticky default. `templates/brand.md` is copied by `add_brand`.

**Tech Stack:** Python ≥3.11, pyyaml (`yaml.safe_load` / `yaml.safe_dump`), pytest with `tmp_path`, ruff.

**Spec:** `docs/design.md` §2 (principles 6, 7), §3, §5, §5.2, §10 decision 9. Brief: `.kiln/work/20261125-build-phase-1-unit-1-docs/brief.md`.

## Global Constraints

- `requires-python = ">=3.11"`; no new dependency beyond `pyyaml>=6`.
- ruff `line-length = 100`, `target-version = "py311"`; `ruff format --check` must pass.
- OAuth tokens live in `~/.config/showrunner/<channel-id>/`, never inside the workspace (principle 7).
- Plain files only: Markdown with YAML front matter, YAML config (principle 6).

## Risk flags

- security: validates that `credentials` resolves outside the workspace, so tokens never land in the workspace git repo.
- public-api: `load_channel_profile`, `resolve_channels` and `use_channel` are the entry points every later skill calls.

## Practices applied

- api-and-interface-design: one error type per failure class (`ChannelProfileError` for a bad profile, `LookupError` for a missing workspace or channel, `FileExistsError` for a refused overwrite); validation only at `load_channel_profile` / `add_channel`, the boundary where owner-edited files enter.
- documentation-and-adrs: each public function gets a docstring naming what it raises; no ADR, because the design doc already records these decisions.
- threat-model: the only trust boundary is owner-edited YAML; `yaml.safe_load` only, never `yaml.load`; the credentials check keeps tokens out of the workspace repo.
- observability: library code with no I/O beyond local files; no logging added.
- frontend-ui-engineering, accessibility-checklist: matched by `templates/**`, but `templates/brand.md` is a Markdown file template, not UI; not applicable.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|---------------|----------------------------|----------------|
| Happy load | valid channel.md `extends: ../../brand.md` | merged dict; channel value wins over brand | — |
| Nested merge | brand `voice: {tts: chatterbox, persona: x}`, channel `voice: {persona: y}` | `voice == {tts: chatterbox, persona: y}` | — |
| List replaced | brand `regions: [US, GB]`, channel `regions: [VN]` | `regions == [VN]` | — |
| Defaults | no `auto_approve.replies`, `providers.local_measure`, `providers.transcripts` | `[]`, `False`, `"auto"` | — |
| No front matter | file not starting with `---` line | — | `ChannelProfileError` naming the file |
| Front matter not a mapping | `---\n- a\n---` | — | `ChannelProfileError` |
| extends missing file | `extends: ../../nope.md` | — | `ChannelProfileError` naming the path |
| Bad enum | `platform: instagram` | — | `ChannelProfileError`, message contains `platform` |
| Missing required | no `language` anywhere | — | message contains `language` |
| All problems at once | two bad fields | — | one error listing both |
| id mismatch | dir `youtube-acme`, `id: youtube-other` | — | message contains `id` |
| TikTok account | `platform: tiktok`, no `account.type` | — | message contains `account.type` |
| replies not faq | `auto_approve.replies: [praise]` | — | message contains `auto_approve.replies` |
| Credentials inside workspace | `credentials: ./secrets` | — | message contains `credentials` |
| Resolve in channel subdir | start = `<channel>/research/` | `[<channel>/channel.md]` | — |
| Resolve in brand dir | start = `brands/acme/` with 2 channels | both channel.md, sorted | — |
| Resolve at root, default set | config `default_channel: youtube-acme` | `[that channel.md]` | — |
| Resolve at root, no default | — | `[]` | — |
| Outside workspace | no `.showrunner/config.yaml` above | — | `LookupError` |
| use unknown id | `use_channel(root, "nope")` | config unchanged | `LookupError` |
| use keeps keys | config has `timezone: UTC` | `timezone` kept, `default_channel` set | — |
| init twice | existing config.yaml | not overwritten | — |
| add_channel twice | channel.md exists | not overwritten | `FileExistsError` |
| add_channel bad input | `presentation: vlog` | nothing written | `ChannelProfileError` |

## Review Focus

1. `handle` given without `@` to `add_channel` — expect it normalised to `@handle`, id `<platform>-handle`. Pinned in Task 2.
2. A sticky default pointing at a channel that was deleted — expect `LookupError`, not a crash or `[]`. Pinned in Task 2.
3. Symlinked or `~` credentials path — `~` expands to home, so the template default is valid. Pinned in Task 1.
4. `channel.md` body containing a second `---` line — only the first block is front matter. Pinned in Task 1.
5. Start path is a file, not a directory — walk starts from its parent. Pinned in Task 2.

---

### Task 1: Channel profile load, inheritance, validation

**Files:**
- Create: `scripts/channel_profile.py`
- Modify: `pyproject.toml` (`[tool.pytest.ini_options]` add `pythonpath = ["scripts"]`)
- Test: `tests/test_channel_profile.py`

**Acceptance:**
- `load_channel_profile` returns the merged, defaulted profile for a valid channel.
- Every matrix row from "No front matter" to "Credentials inside workspace" raises `ChannelProfileError` with the named field in its message, all problems listed in one error.

**Verification:** `uv run --group dev pytest -q tests/test_channel_profile.py` → all pass.
**Depends on:** none · **Size:** S

**Interfaces:**
- Produces:
  - `class ChannelProfileError(ValueError)`
  - `read_front_matter(path: Path) -> dict`
  - `merge_profile(brand: dict, channel: dict) -> dict` — deep merge of mappings, channel wins, lists replaced; then the three defaults filled where absent.
  - `validate_channel_profile(profile: dict, channel_dir: Path) -> list[str]` — empty list when valid.
  - `load_channel_profile(channel_md: Path) -> dict` — raises `ChannelProfileError` joining all problems.
  - Workspace root used by the credentials check: `channel_dir.parents[3]` (layout `root/brands/<brand>/channels/<id>/`).

Schema (after merge):

| Field | Rule |
|---|---|
| `id` | str, equals `channel_dir.name` and `f"{platform}-{handle[1:]}"` |
| `platform` | `youtube` \| `tiktok` |
| `handle` | str starting `@` |
| `language` | matches `^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$` |
| `regions` | non-empty list, each matches `^[A-Z]{2}$` |
| `presentation` | `faceless` \| `on-camera` \| `hybrid` |
| `formats` | non-empty list ⊆ `short`, `long` |
| `voice.tts` | `chatterbox` \| `voxcpm` \| `omnivoice` \| `human` |
| `voice.persona` | str |
| `voice.wps_measured` | optional; null or number > 0 |
| `account.type` | required when tiktok: `personal` \| `business` |
| `auto_approve.replies` | list ⊆ `faq` (default `[]`) |
| `auto_approve.publish` | `after-batch` \| `never` |
| `notify` | `slack` \| `ntfy` \| `none` |
| `providers.research` | `yt-official` \| `scrapecreators` \| `apify` \| `tiktok-api` \| `manual` |
| `providers.transcripts` | `auto` \| `manual` (default `auto`) |
| `providers.local_measure` | bool (default `False`) |
| `credentials` | str; `Path(expanduser).resolve()` not inside workspace root |

Unknown keys are allowed (brand prose fields).

- [ ] **Step 1: Write failing tests** — a `write_channel(tmp_path, brand: dict, channel: dict) -> Path` fixture helper builds `root/.showrunner/config.yaml`, `root/brands/acme/brand.md`, `root/brands/acme/channels/youtube-acme/channel.md` from dicts. Tests: `test_loads_merged_profile`, `test_nested_mapping_merges_and_channel_wins`, `test_lists_are_replaced`, `test_defaults_filled`, `test_missing_front_matter`, `test_front_matter_not_mapping`, `test_extends_missing_file`, `test_second_dashes_line_in_body_ignored`, `test_tilde_credentials_valid`, and a parametrised `test_invalid_profile_names_field` over (override, field) pairs for each matrix error row, plus `test_all_problems_reported_together` asserting both `platform` and `language` in one message.
- [ ] **Step 2: Run, expect fail** — `uv run --group dev pytest -q tests/test_channel_profile.py` → `ModuleNotFoundError: No module named 'channel_profile'`.
- [ ] **Step 3: Implement** the Interfaces above in `scripts/channel_profile.py`; add `pythonpath` to pyproject.
- [ ] **Step 4: Run, expect pass** — same command → all pass.

### Task 2: Workspace layout and channel resolution

**Files:**
- Create: `scripts/workspace.py`
- Create: `templates/brand.md`
- Test: `tests/test_workspace.py`

**Acceptance:**
- `init_workspace` + `add_brand` + `add_channel` produce a tree whose channel loads with `load_channel_profile`.
- `resolve_channels` follows: nearest `channel.md` walking up → brand dir's channels → `default_channel` → `[]`; `LookupError` outside a workspace.
- `use_channel` writes `default_channel` keeping other keys, refuses unknown ids.

**Verification:** `uv run --group dev pytest -q` → all pass (manifest test included).
**Depends on:** Task 1 · **Size:** S

**Interfaces:**
- Consumes: `load_channel_profile`, `merge_profile`, `validate_channel_profile`, `read_front_matter`, `ChannelProfileError`.
- Produces:
  - `CHANNEL_DIRS = ("research", "trends", "ideas", "scripts", "assets", "renders", "queue", "published", "comments", "analytics")`
  - `init_workspace(root: Path) -> Path` — creates `.showrunner/config.yaml` (only if absent, content `default_channel: null`), `shared/`, `brands/`; returns root.
  - `add_brand(root: Path, brand: str) -> Path` — copies `templates/brand.md` to `brands/<brand>/brand.md` if absent; returns that path.
  - `add_channel(root: Path, brand: str, platform: str, handle: str, language: str, presentation: str) -> Path` — handle normalised to start with `@`; id `f"{platform}-{handle[1:]}"`; front matter: `id, platform, handle, extends: ../../brand.md, language, presentation, account` (`{brand_account: true}` for youtube, `{type: personal}` for tiktok), `credentials: ~/.config/showrunner/<id>/`. Validates merged with brand **before** writing (`ChannelProfileError`, nothing written); `FileExistsError` if channel.md exists; creates `CHANNEL_DIRS`; returns channel.md path.
  - `find_workspace(start: Path) -> Path` — nearest ancestor (inclusive; file → its parent) holding `.showrunner/config.yaml`; `LookupError` otherwise.
  - `find_channel(root: Path, channel_id: str) -> Path` — `root/brands/*/channels/<id>/channel.md`; `LookupError` if absent.
  - `resolve_channels(start: Path) -> list[Path]`
  - `use_channel(root: Path, channel_id: str) -> None`

`templates/brand.md` front matter carries the brand-wide defaults from the §3 example: `regions: [US]` (comment: edit to your audience), `formats: [short, long]`, `voice: {tts: chatterbox, persona: "calm explainer"}`, `auto_approve: {replies: [], publish: after-batch}`, `notify: none`, `providers: {research: yt-official, transcripts: auto, local_measure: false}`; body headings Positioning, Voice, Audience, Visual identity (§3 `brand.md` line).

- [ ] **Step 1: Write failing tests** — `test_layout_created` (dirs + channel loads, `profile["id"] == "youtube-acme"`), `test_handle_without_at_normalised`, `test_tiktok_channel_gets_personal_account`, `test_init_does_not_overwrite_config`, `test_add_channel_twice_raises`, `test_add_channel_invalid_writes_nothing`, `test_resolve_from_channel_subdir`, `test_resolve_from_file_path`, `test_resolve_brand_dir_returns_sorted_channels`, `test_resolve_root_uses_default`, `test_resolve_root_without_default_is_empty`, `test_resolve_outside_workspace_raises`, `test_stale_default_raises`, `test_use_channel_keeps_other_keys`, `test_use_unknown_channel_raises`.
- [ ] **Step 2: Run, expect fail** — `uv run --group dev pytest -q tests/test_workspace.py` → `ModuleNotFoundError: No module named 'workspace'`.
- [ ] **Step 3: Implement** the Interfaces above in `scripts/workspace.py` and write `templates/brand.md`.
- [ ] **Step 4: Run, expect pass** — `uv run --group dev pytest -q` → all pass; `uv run --group dev ruff check . && uv run --group dev ruff format --check` → clean.
