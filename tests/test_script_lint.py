import pytest
from script_format import parse_script, voiceover_text
from script_lint import lint_script, reading_grade

PROFILE = {"voice": {"wps_measured": 3.0}}
REFERENCE = {
    "video_id": "ref1",
    "cues": [
        {
            "start": 0,
            "end": 5,
            "text": "the tallest tree on earth grows in a quiet california valley",
        }
    ],
}


def script_file(tmp_path, rows, *, format="short"):
    table = "\n".join(f"| {time} | {voice} | | |" for time, voice in rows)
    path = tmp_path / "script.md"
    path.write_text(
        f"---\nidea_id: 2026-11-25-trees\nformat: {format}\ntitle: Trees\n---\n\n# Trees\n\n"
        f"| time | voiceover | on-screen | visual |\n|---|---|---|---|\n{table}\n",
        encoding="utf-8",
    )
    return parse_script(path)


CLEAN = [
    ("0:00", "This tree is older than the pyramids."),
    ("0:03", "But nobody knows exactly where it stands."),
    ("0:10", "So rangers keep its location secret to protect it."),
]


def lint(script, references=(REFERENCE,), profile=PROFILE):
    return lint_script(script, profile=profile, references=list(references))


def test_parse_script_beats(tmp_path):
    script = script_file(tmp_path, CLEAN)

    assert script["idea_id"] == "2026-11-25-trees"
    assert script["format"] == "short"
    assert [beat["time"] for beat in script["beats"]] == ["0:00", "0:03", "0:10"]
    assert voiceover_text(script).startswith("This tree")


def test_parse_without_table_fails(tmp_path):
    path = tmp_path / "script.md"
    path.write_text("---\nidea_id: x\nformat: short\ntitle: X\n---\nNo table.\n", encoding="utf-8")

    with pytest.raises(ValueError, match="beat table"):
        parse_script(path)


def test_clean_short_passes(tmp_path):
    report = lint(script_file(tmp_path, CLEAN))

    assert report["status"] == "pass", report["failures"]
    assert report["wps_source"] == "measured"
    assert report["overlap_checked"] is True


def test_three_markers_rewrite(tmp_path):
    report = lint(
        script_file(
            tmp_path,
            [("0:00", "Honestly? It's not luck, it's work. No luck. No talent. Just work.")],
        )
    )

    assert report["beats"][0]["verdict"] == "rewrite"
    assert report["status"] == "fail"


def test_single_reveal_bridge_replace(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", "The result? A tree taller than a cathedral.")]))

    assert report["beats"][0]["verdict"] in {"replace", "flag"}
    assert report["beats"][0]["markers"]


def test_dead_closer_rewrite(tmp_path):
    report = lint(script_file(tmp_path, [*CLEAN, ("0:20", "Let me know in the comments")]))

    assert report["beats"][3]["verdict"] == "rewrite"


def test_greeting_fails(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", "Hey guys, welcome back."), *CLEAN[1:]]))

    assert report["greeting_before_payoff"] is True
    assert report["status"] == "fail"


def test_eight_word_overlap_fails(tmp_path):
    copied = "Did you know the tallest tree on earth grows in a quiet valley?"
    report = lint(script_file(tmp_path, [("0:00", copied)]))

    assert report["overlaps"] == [
        {"video_id": "ref1", "phrase": "the tallest tree on earth grows in a quiet"}
    ]
    assert report["status"] == "fail"


def test_seven_word_overlap_passes(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", "Yes the tallest tree on earth grows there.")]))

    assert report["overlaps"] == []


def test_long_sentence_fails(tmp_path):
    long_line = " ".join(["word"] * 30) + "."
    report = lint(script_file(tmp_path, [("0:00", long_line)]))

    assert report["long_sentences"][0]["words"] == 30
    assert report["status"] == "fail"


def test_sentence_cap_from_profile(tmp_path):
    long_line = " ".join(["word"] * 30) + "."
    profile = {**PROFILE, "script": {"max_sentence_words": 40}}

    assert (
        lint(script_file(tmp_path, [("0:00", long_line)]), profile=profile)["long_sentences"] == []
    )


def test_estimated_length_uses_measured_wps(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", " ".join(["go."] * 30))]))

    assert report["estimated_seconds"] == pytest.approx(10.0)


def test_short_over_180_seconds_fails(tmp_path):
    many = [(f"0:{n:02d}", "Trees grow slowly in dry places.") for n in range(100)]

    report = lint(script_file(tmp_path, many))

    assert report["estimated_seconds"] > 180
    assert any("180" in failure for failure in report["failures"])


def test_default_wps_flagged(tmp_path):
    report = lint(script_file(tmp_path, CLEAN), profile={"voice": {"wps_measured": None}})

    assert report["wps_source"] == "default"


def test_no_references_says_unchecked(tmp_path):
    report = lint(script_file(tmp_path, CLEAN), references=())

    assert report["overlap_checked"] is False


def test_reading_grade_advisory_only(tmp_path):
    report = lint(script_file(tmp_path, CLEAN))

    assert isinstance(report["reading_grade"], float)
    assert not any("grade" in failure for failure in report["failures"])
    assert reading_grade("The cat sat.") < reading_grade(
        "Institutional considerations necessitate comprehensive reevaluation."
    )


def raw_script(tmp_path, body, front="idea_id: 2026-11-25-trees\nformat: short\ntitle: Trees"):
    path = tmp_path / "script.md"
    path.write_text(f"---\n{front}\n---\n{body}", encoding="utf-8")
    return path


def test_table_without_separator_keeps_first_beat(tmp_path):
    path = raw_script(
        tmp_path,
        "| Time | Voiceover | On-screen | Visual |\n| 0:00 | first | | |\n| 0:02 | second | | |\n",
    )

    assert [beat["voiceover"] for beat in parse_script(path)["beats"]] == ["first", "second"]


def test_escaped_pipe_stays_in_cell(tmp_path):
    path = raw_script(
        tmp_path,
        "| time | voiceover | on-screen | visual |\n|---|---|---|---|\n| 0:00 | a \\| b | x | y |\n",
    )

    beat = parse_script(path)["beats"][0]
    assert (beat["voiceover"], beat["on_screen"]) == ("a | b", "x")


@pytest.mark.parametrize(
    ("front", "field"),
    [("format: short\ntitle: T", "idea_id"), ("idea_id: x\nformat: reel\ntitle: T", "format")],
)
def test_front_matter_validated(tmp_path, front, field):
    path = raw_script(
        tmp_path,
        "| time | voiceover | on-screen | visual |\n|---|---|---|---|\n| 0:00 | a | | |\n",
        front,
    )

    with pytest.raises(ValueError, match=field):
        parse_script(path)


def test_single_reveal_bridge_is_exactly_replace(tmp_path):
    report = lint(
        script_file(tmp_path, [*CLEAN, ("0:20", "The result? A tree taller than a cathedral.")])
    )

    assert report["beats"][3]["verdict"] == "replace"
    assert report["status"] == "fail"


def test_one_phrase_counts_once(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", "The result? Taller trees.")]))

    assert len(report["beats"][0]["markers"]) == 1


def test_repeated_tell_counts_each_time(tmp_path):
    line = "Without further ado, trees. Without further ado, roots. Without further ado, fungi."

    assert lint(script_file(tmp_path, [("0:00", line)]))["beats"][0]["verdict"] == "rewrite"


@pytest.mark.parametrize(
    "line",
    [
        "What do you think happens when a seed burns?",
        "We dive inside the hollow trunk.",
        "Perhaps the oldest tree on Earth stands here.",
        "Welcome to the deepest forest on Earth.",
    ],
)
def test_legitimate_lines_pass(tmp_path, line):
    report = lint(script_file(tmp_path, [("0:00", line), *CLEAN[1:]]))

    assert report["status"] == "pass", report["failures"]


def test_dead_closer_only_counts_in_last_beat(tmp_path):
    report = lint(script_file(tmp_path, [("0:00", "Let me know in the comments"), *CLEAN[1:]]))

    assert report["beats"][0]["verdict"] == "ok"


def test_overlap_boundary_is_exactly_eight_words(tmp_path):
    eight = "the tallest tree on earth grows in a"
    seven = "the tallest tree on earth grows in"
    reference = {"video_id": "r", "cues": [{"start": 0, "end": 1, "text": f"x {eight} y"}]}

    assert lint(script_file(tmp_path, [("0:00", f"Oh {eight} z.")]), references=[reference])[
        "overlaps"
    ]
    assert not lint(script_file(tmp_path, [("0:00", f"Oh {seven} z.")]), references=[reference])[
        "overlaps"
    ]


def test_accented_words_overlap(tmp_path):
    phrase = "über die ältesten bäume der welt wissen wir wenig"
    reference = {"video_id": "r", "cues": [{"start": 0, "end": 1, "text": phrase}]}

    assert lint(script_file(tmp_path, [("0:00", phrase + ".")]), references=[reference])["overlaps"]


def test_japanese_length_counts_characters(tmp_path):
    report = lint(
        script_file(tmp_path, [("0:00", "今日は晴れです")]),
        profile={"voice": {"wps_measured": 7.0}},
    )

    assert report["estimated_seconds"] == pytest.approx(1.0)
