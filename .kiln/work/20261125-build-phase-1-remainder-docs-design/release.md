# 20261125-build-phase-1-remainder-docs-design — phase 1: research, metrics and the /channel command

## Change
- Added: the `/channel` command (next, init, approve, doctor, use, launch, research, trends) and the channel-profile, channel-launch (P0–P2), research-competitors and research-trends skills, backed by one JSON CLI for snapshots, outlier metrics, data retention, trend scores, the approval queue, quota and health checks.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 219 tests passed (checked)
- [x] No migration; no new dependency (only `pyyaml`); `pyproject.toml` adds `.` to pytest's `pythonpath` and a `[tool.pyright]` block (checked)
- [x] New configuration read: the YouTube API key from `$YOUTUBE_API_KEY` or `<credentials>/youtube-api-key` (checked)
- [ ] `uv` is on the PATH of the machine that runs the plugin: every skill calls the CLI through `uv run` (confirm)

## Release steps
1. Merge the pull request.
2. Install or update the plugin in Claude Code from this repository.

## After release
- [ ] `/channel init` creates a workspace and `/channel doctor` lists its checks (confirm)

## Rollback
- Trigger: `/channel` or a skill fails to run its CLI after the merge.
- Steps: revert the merge commit with `git revert -m 1 <merge sha>`.
- Time: one revert commit; workspaces created meanwhile are plain files and stay usable by the earlier version.
