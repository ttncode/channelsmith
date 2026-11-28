# 20261128-add-youtube-channel-management-actions-through — channel changes through the approval queue

## Change
- Added: `/channel manage` and the `manage` skill. One approved queue item changes the YouTube channel's description, keywords, country or language, a published video's title, description, tags, category, privacy or playlist, creates a playlist, adds a video to one, or likes one video.
- Added: `channel-manager manage queue --file <action.yaml>` and `channel-manager manage apply`.
- Changed: every decided queue item stores a hash of the payload the owner decided on (`payload_sha256`); the approval card shows control characters in a title as escapes.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 673 tests (checked)
- [ ] One real action through yutu on the owner's channel (confirm; needs the owner's YouTube sign-in)

## Release steps
1. Merge the pull request.

## After release
- [ ] After the owner signs in (P2): queue one `channel-update`, approve it, run `manage apply`, and read the channel page (confirm)

## Rollback
- Trigger: an applied action does something other than its approval card showed.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.
