# 20261125-build-phase-3-publish — phase 3: publish, approval queue, yutu, TikTok modes

## Change
- Added: `showrunner publish` (YouTube upload through yutu, TikTok package and inbox modes, publish log), `showrunner approve` in the owner's own terminal, `auth`, `mcp-config`, publish doctor checks, a hook that denies queue, yutu-write and token side doors, and the publish skill.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 556 tests passed (checked)
- [x] No migration; no new Python dependency; yutu install hint pinned to `@eat-pray-ai/yutu@0.11.1` (checked)
- [ ] The owner can run `showrunner approve` in a terminal outside Claude Code (confirm)
- [ ] A real private YouTube upload with `publish run` after `auth youtube`, using the owner's OAuth client (confirm)

## Release steps
1. Merge the pull request.
2. Update the plugin in Claude Code from this repository, so `hooks/hooks.json` loads.

## After release
- [ ] `/channel doctor` on a YouTube channel shows `tool-yutu`, `youtube-oauth` and `oauth-files-private` (confirm)
- [ ] A Bash call to `yutu video insert` in a session is denied by the showrunner hook (confirm)

## Rollback
- Trigger: the hook blocks ordinary work, or `publish run` posts something it should not.
- Steps: revert the merge commit with `git revert -m 1 <merge sha>`, then update the plugin.
- Time: one revert commit; queue items and published records are plain files and stay.
