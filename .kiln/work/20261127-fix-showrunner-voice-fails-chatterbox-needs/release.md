# 20261127-fix-showrunner-voice-fails-chatterbox-needs — `showrunner voice` writes audio again

## Change
- Fixed: `showrunner voice` failed with `TypeError: 'NoneType' object is not callable` (perth's watermarker needs `pkg_resources`), then `torchaudio.save` needed torchcodec. The chatterbox environment now pins `setuptools<81`, and beats are written as 16-bit mono WAV with the stdlib `wave` module.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0 (checked)
- [x] New tests failed before the fix and pass after (checked)
- [x] `showrunner voice` on the owner's first script writes every beat with the committed code: 9 beat WAVs and `voice.wav` in 486 s, lowest MemAvailable 2557 MB (checked). The run then stopped in whisperX (`module 'torchaudio' has no attribute 'list_audio_backends'`), the owner's separately installed tool, outside this change.

## Release steps
1. Merge the pull request.

## After release
- [ ] `showrunner voice` and `showrunner listen` run for the remaining nine scripts of batch-01 (confirm)

## Rollback
- Trigger: `showrunner voice` misbehaves.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.
