# 20261128-remove-video-production-plugin-script-produce — the plugin no longer produces videos

## Change
- Removed: the `script`, `produce` and `qc` skills, their modules and the CLI commands `lint`, `listen`, `voice`, `make`, `qc`, `review-check`, `chapters`.
- Changed: `publish queue` takes the owner's `videos/<idea-id>/video.mp4` with `package.yaml`, records its length and refuses a link or a file with no length. `analyze` reads format and length from the publish record. Idea statuses are `proposed`, `approved`, `ready`, `dropped`. The batch line shows privacy and AI disclosure.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 594 tests (checked)

## Release steps
1. Merge the pull request.
2. In a workspace made before this change: move each `renders/<id>/final.mp4` to `videos/<id>/video.mp4` with its `package.yaml`, set `scripted`/`produced` ideas to `approved`/`ready`, queue pending publish items again.

## After release
- [ ] `showrunner doctor` and `showrunner ideas list` run clean on the owner's workspace (confirm)

## Rollback
- Trigger: the owner wants production back.
- Steps: `git revert -m 1 <merge sha>`; the last commit with production is `abf4d6a`.
- Time: one revert commit.
