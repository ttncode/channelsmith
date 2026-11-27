# Brief — fix: `showrunner voice` fails before any audio is written

Follows `20261125-fix-showrunner-approve-fails-owner-s` (PR #8, merged).

## What is asked

- The owner's first `showrunner voice <idea>` run fails: `tts: uv exit 1: TypeError: 'NoneType' object is not callable`. No faceless script can be voiced, so nothing can be produced.

## What I found

- `tts_argv` runs `uv run --with chatterbox-tts==0.1.7 --with torchaudio python tts_chatterbox.py`. uv resolves it on Python 3.14 with current packages.
- Failure 1: chatterbox builds `perth.PerthImplicitWatermarker()`. Perth's `perth_net/__init__.py` does `from pkg_resources import resource_filename`; the resolved setuptools has no `pkg_resources`, the import fails inside perth, and the class is `None`. Reproduced; adding `--with "setuptools<81"` makes the model load and generate.
- Failure 2: then `torchaudio.save` raises `ImportError: TorchCodec is required for save_with_torchcodec`. The resolved torchaudio saves only through torchcodec.
- Writing the WAV with the stdlib `wave` module instead, on a scratch copy: 9 beats of the owner's script spoken, 38.5 s of audio in 397 s wall, lowest MemAvailable 2762 MB, exit 0.
- Tests: `tests/test_produce.py::test_tts_argv_chatterbox` checks the argv prefix only; nothing runs `tts_chatterbox.py`.

## Decisions taken (auto mode; overridable)

- Add `--with "setuptools<81"` to the chatterbox argv, keeping `pkg_resources` for perth.
- `tts_chatterbox.py` writes 16-bit mono PCM with `wave` through a stdlib `write_wav(path, samples, sample_rate)`; it no longer imports torchaudio. `--with torchaudio` stays in the argv because chatterbox itself imports it.
- No torch in the plugin's own venv: `write_wav` takes a plain sequence of floats, so its test runs with the stdlib.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
