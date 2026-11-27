# 20261127-qc-gap-check-counts-mistimed-spoken — QC's gap check counts only real silence

## Change
- Fixed: QC hard-failed `gap` on Shorts where whisperX mistimed a spoken year; the voice was speaking through every "gap". Gaps are now confirmed against ffmpeg `silencedetect` over `final.mp4`; with no silence measured at all, the transcript's gaps stand.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0 (checked)
- [x] On the owner's renders: largest gap 0.761/0.821/0.841 s → confirmed 0.388/0.465/0.393 s; video #1 0.681 → 0.548 s (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] Re-run QC on batch-01 (needs `make` for the new `silence` step) and confirm no `gap` fail (confirm)

## Rollback
- Trigger: QC passes a render with audible dead air.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.
