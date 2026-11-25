import pytest
from dropoffs import beat_starts, find_dropoffs, median_curve

DURATION = 100.0


def curve(falls=None, *, points=100, start=1.0, step=0.004):
    """A gently falling curve; `falls` maps a ratio to an extra drop at that point."""
    falls = falls or {}
    rows, watch = [], start
    for index in range(1, points + 1):
        ratio = round(index / points, 2)
        watch -= step + falls.get(ratio, 0.0)
        rows.append({"elapsedVideoTimeRatio": ratio, "audienceWatchRatio": round(watch, 4)})
    return rows


BEATS = [
    {"index": 1, "time": "0:00", "voiceover": "Hook line"},
    {"index": 2, "time": "0:20", "voiceover": "Setup that drags on"},
    {"index": 3, "time": "0:45", "voiceover": "Payoff"},
]


def test_steep_step_is_a_drop_joined_to_its_beat_and_gap():
    baseline = median_curve([curve(), curve(), curve()])
    measure = {"gaps": [{"start": 29.0, "end": 31.5, "seconds": 2.5}, {"start": 80.0, "end": 81.0}]}

    report = find_dropoffs(
        curve({0.3: 0.05}), baseline, duration_s=DURATION, beats=BEATS, measure=measure
    )

    assert report["baseline"] == "ok"
    [drop] = report["drops"]
    assert drop["ratio"] == 0.3
    assert drop["at_s"] == 30.0
    assert drop["fall"] == pytest.approx(0.054)
    assert drop["median_fall"] == pytest.approx(0.004)
    assert drop["beat"] == {"index": 2, "time": "0:20", "voiceover": "Setup that drags on"}
    assert drop["events"] == [{"kind": "speech gap", "start": 29.0, "end": 31.5}]


def test_small_extra_fall_is_not_a_drop():
    baseline = median_curve([curve(), curve(), curve()])

    report = find_dropoffs(
        curve({0.5: 0.01}), baseline, duration_s=DURATION, beats=BEATS, measure=None
    )

    assert report["drops"] == []


def test_unsorted_and_short_curve_with_rewatch_start():
    rows = curve({0.4: 0.08}, points=50, start=1.6)
    baseline = median_curve([curve(points=50, start=1.6)] * 3)

    report = find_dropoffs(
        list(reversed(rows)), baseline, duration_s=DURATION, beats=BEATS, measure={}
    )

    assert [drop["ratio"] for drop in report["drops"]] == [0.4]


def test_too_few_baselines():
    assert median_curve([curve(), curve()]) is None

    report = find_dropoffs(curve({0.3: 0.05}), None, duration_s=DURATION, beats=BEATS, measure=None)

    assert report == {"baseline": "insufficient", "drops": []}


def test_median_of_odd_curves():
    baseline = median_curve([curve(step=0.002), curve(step=0.004), curve(step=0.010)])

    assert baseline[0.01] == pytest.approx(1.0 - 0.004)


def test_beat_starts():
    assert beat_starts(BEATS) == [0.0, 20.0, 45.0]
    assert beat_starts([{"time": "1:02:03"}, {"time": ""}]) == [3723.0, None]


def test_median_ignores_empty_curves():
    assert median_curve([curve(), curve(), []]) is None


def test_beat_time_ranges_and_rendered_starts():
    assert beat_starts([{"time": "0:00–0:05"}, {"time": "0:05-0:20"}]) == [0.0, 5.0]
    assert beat_starts([{"time": "0:00", "start_s": 1.5}]) == [1.5]
