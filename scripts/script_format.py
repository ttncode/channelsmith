"""The script file: front matter plus one beat table (design §8.4 step 5).

`scripts/<idea-id>/script.md`:

    ---
    idea_id: 2026-11-25-trees
    format: short
    title: Trees
    ---
    | time | voiceover | on-screen | visual |
    |---|---|---|---|
    | 0:00 | … | … | … |
"""

import re
from pathlib import Path

from channel_profile import read_front_matter

BEAT_COLUMNS = ("time", "voiceover", "on_screen", "visual")
FORMATS = ("short", "long")
SEPARATOR_ROW = re.compile(r"^\|?[\s:|-]+\|?$")
UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")


def parse_script(path: Path) -> dict:
    """`idea_id`, `format`, `title`, `hook` and `beats`.

    Raises ValueError without a beat table, an `idea_id`, or a `format` of short or long.
    """
    front_matter = read_front_matter(path)
    if not isinstance(front_matter.get("idea_id"), str) or not front_matter["idea_id"]:
        raise ValueError(f"{path}: front matter needs an idea_id")
    if front_matter.get("format") not in FORMATS:
        raise ValueError(
            f"{path}: format must be short or long, got {front_matter.get('format')!r}"
        )
    rows = table_rows(path.read_text(encoding="utf-8"))
    if not rows:
        raise ValueError(f"{path}: no beat table (| time | voiceover | on-screen | visual |)")

    beats = [
        {"index": number, **dict(zip(BEAT_COLUMNS, padded(cells), strict=True))}
        for number, cells in enumerate(rows, 1)
    ]
    return {
        "path": str(path),
        "idea_id": front_matter.get("idea_id"),
        "format": front_matter.get("format"),
        "title": front_matter.get("title"),
        "hook": front_matter.get("hook"),
        "beats": beats,
    }


def table_rows(text: str) -> list[list[str]]:
    """Body rows of the first Markdown table whose header starts with `time`."""
    lines = [line.strip() for line in text.splitlines()]
    for start, line in enumerate(lines):
        if line.startswith("|") and [cell.lower() for cell in cells_of(line)[:1]] == ["time"]:
            body = []
            for row in lines[start + 1 :]:
                if not row.startswith("|"):
                    break
                if not SEPARATOR_ROW.match(row):
                    body.append(cells_of(row))
            return body
    return []


def cells_of(line: str) -> list[str]:
    """Cells of a table row; `\\|` inside a cell is a literal pipe."""
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip().replace("\\|", "|") for cell in UNESCAPED_PIPE.split(inner)]


def padded(cells: list[str]) -> list[str]:
    return (cells + [""] * len(BEAT_COLUMNS))[: len(BEAT_COLUMNS)]


def voiceover_text(script: dict) -> str:
    return " ".join(beat["voiceover"] for beat in script["beats"] if beat["voiceover"])
