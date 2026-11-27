# 20261127-loudnorm-true-peak-overshoots-after-aac — renders pass QC's true-peak limit

## Change
- Fixed: every `showrunner make` render hard-failed QC on loudness (true peak −1.0 dBTP after the AAC encode, limit −1.5). loudnorm now targets −2.5 dBTP; QC's limit is unchanged.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0 (checked)
- [x] The margin test failed on TP −1.5 and passes on −2.5 (checked)
- [x] The owner's first Short re-made with this tree: −14.5 LUFS, −2.2 dBTP, QC `pass` (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] Make the remaining nine batch-01 Shorts and confirm QC loudness passes (confirm)

## Known limit
- Broadband audio (a music bed, noise) can still overshoot past −1.5 after AAC; deferred in review.md.

## Rollback
- Trigger: loudness drops out of −14 ±1 LUFS on real renders.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.
