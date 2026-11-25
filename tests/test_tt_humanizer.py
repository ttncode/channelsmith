import re
from pathlib import Path

from vendor import tt_humanizer

ROOT = Path(__file__).resolve().parent.parent


def test_regexes_compile():
    for pattern in [
        *tt_humanizer.STACCATO_TELLS,
        *tt_humanizer.SINCERITY_MARKERS,
        *(pattern for pattern, _ in tt_humanizer.REVEAL_BRIDGES),
    ]:
        re.compile(pattern)


def test_lists_match_known_samples():
    def hits(patterns, text):
        return any(re.search(pattern, text) for pattern in patterns)

    assert hits(tt_humanizer.STACCATO_TELLS, "Short. Punchy. Done.")
    assert hits(tt_humanizer.SINCERITY_MARKERS, "Honestly? This changed everything.")
    assert hits([pattern for pattern, _ in tt_humanizer.REVEAL_BRIDGES], "The result? Chaos.")
    assert "hey guys" in tt_humanizer.DEAD_FILLER
    assert "let that sink in." in tt_humanizer.DEAD_CLOSERS


def test_notice_names_commit():
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")

    assert tt_humanizer.SOURCE_COMMIT in notice
    assert "MIT" in notice
    assert (ROOT / "scripts" / "vendor" / "LICENSE-tiktok-skills").is_file()
