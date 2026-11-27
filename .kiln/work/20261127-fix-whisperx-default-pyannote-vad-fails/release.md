# 20261127-fix-whisperx-default-pyannote-vad-fails — the listen pass transcribes again

## Change
- Fixed: `showrunner voice` failed in whisperX (`torch.load` … `weights_only`) because whisperX's default pyannote VAD checkpoint is refused under torch 2.6+. whisperX now runs with `--vad_method silero`.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0 (checked)
- [x] The argv test failed before the fix and passes after (checked)
- [x] `showrunner voice` and `showrunner listen` on the owner's first script exit 0 with this tree: 134 words, WER 0.045, 3.32 words/s (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] Voice and listen the remaining nine batch-01 scripts (confirm)

## Rollback
- Trigger: whisperX misbehaves with Silero.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.
