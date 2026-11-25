"""Synthesize WAVs with Chatterbox, loading the model once for every job (design §4).

Run in its own environment so the plugin needs no torch:
    uv run --with chatterbox-tts==0.1.7 --with torchaudio python tts_chatterbox.py --jobs jobs.json
`jobs.json` is a list of {"text_file", "out"}. Chatterbox watermarks its output (Perth); the
sample rate is the model's (24 kHz).
"""

import argparse
import json
import sys
from pathlib import Path


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="tts_chatterbox")
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--voice-prompt", type=Path, help="a reference WAV of the channel voice")
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda", "mps"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    arguments = parse_args(argv)
    import torchaudio
    from chatterbox.tts import ChatterboxTTS

    model = ChatterboxTTS.from_pretrained(device=arguments.device)
    prompt = str(arguments.voice_prompt) if arguments.voice_prompt else None
    for job in json.loads(arguments.jobs.read_text(encoding="utf-8")):
        text = Path(job["text_file"]).read_text(encoding="utf-8").strip()
        wav = model.generate(text, audio_prompt_path=prompt)
        torchaudio.save(job["out"], wav, model.sr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
