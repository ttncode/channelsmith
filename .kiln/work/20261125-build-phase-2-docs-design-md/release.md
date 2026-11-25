# 20261125-build-phase-2-docs-design-md — phase 2: scripts, faceless production and QC

## Change
- Added: reference transcripts and script features, a script linter with tt-humanizer's lists, the TTS listen pass, `showrunner make` for faceless videos (Chatterbox voice, hyperframes render, whisperX words, loudness to −14 LUFS), pacing QC against house limits and the niche benchmark, the viewer-review claim check, chapters, the idea backlog, and the ideate-plan, script, produce, qc and package skills.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 414 tests passed, including real-ffmpeg loudness tests (checked)
- [x] No migration; no new runtime dependency in `pyproject.toml`; hyperframes 0.9.94 and chatterbox-tts 0.1.7 are pinned in `scripts/tools.py` and `scripts/produce.py` (checked)
- [ ] The machine that runs `/channel make` has Node.js 22+, ffmpeg, whisperX (`pipx install whisperx`) and uv; `/channel doctor` lists each (confirm)
- [ ] One Short and one long video rendered with `showrunner make` pass QC and the viewer review; this is the §9 phase 2 "done when", not run in development because the render tools are not installed there (confirm)

## Release steps
1. Merge the pull request.
2. Update the plugin in Claude Code from this repository.

## After release
- [ ] `/channel doctor` on a faceless channel shows the `tool-*` checks (confirm)

## Rollback
- Trigger: `/channel make` or a phase 2 skill fails to run its CLI after the merge.
- Steps: revert the merge commit with `git revert -m 1 <merge sha>`.
- Time: one revert commit; renders and scripts already made are plain files and stay.
