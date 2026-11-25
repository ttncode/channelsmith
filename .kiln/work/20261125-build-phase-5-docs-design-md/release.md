# 20261125-build-phase-5-docs-design-md — phase 5: engage, autopilot, notifications

## Change
- Added: comment replies (`showrunner engage fetch|select|lint|queue|post|moderation|moderate|due`), FAQ auto-approve behind the owner's terminal consent, the per-channel safety brake, ntfy and Slack digests, the cron autopilot (`showrunner autopilot on|off|check`), and the engage and autopilot skills; approvals now show exactly what will post.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 718 tests passed (checked)
- [x] No migration; no new dependency; HTTP through the standard library (checked)
- [ ] The owner's Claude Code settings allow the plugin's `showrunner.py` command for headless runs before `autopilot on` (confirm)
- [ ] One `engage fetch` on the owner's channel succeeds with the yutu sign-in (confirm)

## Release steps
1. Merge the pull request.
2. Update the plugin in Claude Code from this repository.

## After release
- [ ] A week of autopilot runs from cron with `.showrunner/autopilot.log` free of errors (confirm)

## Rollback
- Trigger: autopilot posts or queues something the owner did not expect, or cron jobs misbehave.
- Steps: `showrunner autopilot off`, then revert the merge commit with `git revert -m 1 <merge sha>` and update the plugin.
- Time: one command and one revert commit; queue items and comment files are plain files and stay.
