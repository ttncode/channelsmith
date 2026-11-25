import csv

import pytest
from script_features import script_features, timed_words, write_features_csv


def reference(cues, punctuated=True, video_id="v1"):
    return {"platform": "youtube", "video_id": video_id, "punctuated": punctuated, "cues": cues}


CUES = [
    {"start": 0.0, "end": 2.0, "text": "So in 1969 NASA"},
    {"start": 2.0, "end": 4.0, "text": "went to the moon."},
    {"start": 5.0, "end": 8.0, "text": "Do you know why? You will soon."},
]


def test_timed_words_split_cue_time_evenly():
    words = timed_words([{"start": 0.0, "end": 2.0, "text": "a b"}])

    assert words == [(0.5, "a"), (1.5, "b")]


def test_features():
    features = script_features(reference(CUES))

    assert features["unit"] == "words"
    assert features["words_per_second"] == pytest.approx(15 / 8)
    assert features["wps_0_3"] == pytest.approx(6 / 3)
    assert features["mean_words_per_sentence"] == pytest.approx(5.0)
    assert features["p90_words_per_sentence"] == 8
    assert features["questions_per_minute"] == pytest.approx(1 / (8 / 60))
    assert features["you_per_100_words"] == pytest.approx(2 / 15 * 100)
    assert features["beat_boundaries"] == [4.0]
    assert features["time_to_first_number_or_entity"] == pytest.approx(1.25)


def test_unpunctuated_has_no_sentence_figures():
    features = script_features(reference(CUES, punctuated=False))

    assert features["mean_words_per_sentence"] is None
    assert features["p90_words_per_sentence"] is None


def test_no_number_or_entity():
    features = script_features(reference([{"start": 0, "end": 2, "text": "just some words"}]))

    assert features["time_to_first_number_or_entity"] is None


def test_capitalised_sentence_start_is_not_an_entity():
    cues = [{"start": 0, "end": 4, "text": "Words here. Then more and Paris"}]

    assert script_features(reference(cues))["time_to_first_number_or_entity"] == pytest.approx(
        11 / 3
    )


def test_japanese_counts_characters():
    features = script_features(reference([{"start": 0.0, "end": 2.0, "text": "今日は晴れ"}]))

    assert features["unit"] == "chars"
    assert features["words_per_second"] == pytest.approx(2.5)


def test_csv(tmp_path):
    path = tmp_path / "research" / "script-features.csv"

    write_features_csv(path, [script_features(reference(CUES))])

    with path.open(encoding="utf-8") as file:
        [row] = list(csv.DictReader(file))
    assert row["video_id"] == "v1"
    assert row["beat_boundaries"] == "4.0"


def test_pronoun_i_is_not_an_entity():
    cues = [{"start": 0, "end": 4, "text": "so I think trees are old"}]

    assert script_features(reference(cues))["time_to_first_number_or_entity"] is None
