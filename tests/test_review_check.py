from review_check import validate_claims

WORDS = [{"word": "Trees", "start": 12.1, "end": 12.5}, {"word": "talk"}]


def test_claim_near_a_word_is_kept():
    claim = {"timestamp": 12.3, "reason": "slow", "cut": "drop the aside"}

    assert validate_claims([claim], words=WORDS, keyframes=[])["kept"] == [claim]


def test_claim_near_a_keyframe_is_kept():
    claim = {"timestamp": 30.2, "reason": "static", "cut": "add motion"}

    assert validate_claims([claim], words=WORDS, keyframes=[30.0])["kept"] == [claim]


def test_claim_with_no_frame_or_word_is_dropped():
    claim = {"timestamp": 40.0, "reason": "boring", "cut": "cut"}

    result = validate_claims([claim], words=WORDS, keyframes=[30.0])

    assert result["kept"] == []
    assert result["dropped"] == [
        {"claim": claim, "reason": "no word or keyframe within 0.5 s of 40.0"}
    ]


def test_claim_without_timestamp_is_dropped():
    result = validate_claims([{"reason": "vague"}], words=WORDS, keyframes=[])

    assert result["dropped"][0]["reason"] == "no timestamp"


def test_boolean_timestamp_is_not_a_time():
    assert validate_claims([{"timestamp": True}], words=WORDS, keyframes=[])["dropped"]


def test_tolerance_boundary():
    words = [{"word": "a", "start": 10.0, "end": 10.0}]

    assert validate_claims([{"timestamp": 10.5}], words=words, keyframes=[])["kept"]
    assert validate_claims([{"timestamp": 10.6}], words=words, keyframes=[])["dropped"]


def test_claims_must_be_a_list():
    import pytest

    with pytest.raises(ValueError, match="list"):
        validate_claims({"timestamp": 1}, words=WORDS, keyframes=[])
