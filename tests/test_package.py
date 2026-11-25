from package import chapters, format_timestamp


def script(format, *labels):
    beats = [
        {"index": n, "voiceover": f"line {n}", "on_screen": label, "visual": ""}
        for n, label in enumerate(labels, 1)
    ]
    return {"format": format, "beats": beats}


def test_format_timestamp():
    assert format_timestamp(0) == "0:00"
    assert format_timestamp(65.9) == "1:05"
    assert format_timestamp(3725) == "1:02:05"


def test_chapters_from_beats():
    lines = chapters(
        script("long", "Intro", "The seed", "The fire", "The answer"), [15, 25, 30, 40]
    )

    assert lines == ["0:00 Intro", "0:15 The seed", "0:40 The fire", "1:10 The answer"]


def test_short_beats_merge_into_ten_second_chapters():
    lines = chapters(script("long", "A", "B", "C", "D", "E"), [4, 8, 12, 12, 12])

    assert lines == ["0:00 A", "0:12 C", "0:24 D", "0:36 E"]


def test_too_few_chapters_gives_none():
    assert chapters(script("long", "A", "B"), [30, 30]) == []


def test_shorts_get_no_chapters():
    assert chapters(script("short", "A", "B", "C"), [20, 20, 20]) == []


def test_title_falls_back_to_voiceover():
    beats = [
        {"index": n, "voiceover": "first words of the line here and more", "on_screen": ""}
        for n in range(3)
    ]

    assert (
        chapters({"format": "long", "beats": beats}, [20, 20, 20])[0]
        == "0:00 First words of the line here"
    )


def test_silent_beat_gets_zero_duration_and_no_shift():
    labels = ("A", "Title card", "C", "D", "E")
    beats = script("long", *labels)["beats"]
    beats[1]["voiceover"] = ""

    lines = chapters({"format": "long", "beats": beats}, [20, 0, 20, 20, 20])

    assert lines == ["0:00 A", "0:20 C", "0:40 D", "1:00 E"]


def test_durations_must_match_beats():
    import pytest

    with pytest.raises(ValueError, match="one duration per beat"):
        chapters(script("long", "A", "B", "C"), [20, 20])


def test_trailing_short_chapter_is_merged():
    assert chapters(script("long", "A", "B", "C", "D"), [20, 20, 20, 5]) == [
        "0:00 A",
        "0:20 B",
        "0:40 C",
    ]
