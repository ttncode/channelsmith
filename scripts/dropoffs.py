"""`dropoffs.py`: where a video's retention curve falls faster than the channel's (design §8.8).

Each step of the 100-point curve (`audienceWatchRatio` by `elapsedVideoTimeRatio`) is compared
with the same step of the median curve of the channel's other long videos. A step that falls
more than the median's by `EXCESS_DROP` is a drop. Each drop gets its timestamp; the analyze
skill names it after asking the owner what happens at that moment.

Long videos only: Shorts loop, which inflates the curve (open question 10).
"""

from statistics import median

MIN_BASELINE = 3
# House default, re-tuned after 20 videos: 2 % of the audience lost in one 1 % step beyond the norm.
EXCESS_DROP = 0.02
RATIO_DIGITS = 2


def median_curve(curves: list[list[dict]]) -> dict[float, float] | None:
    """The median `audienceWatchRatio` at each ratio; None with fewer than 3 non-empty curves."""
    curves = [rows for rows in curves if rows]
    if len(curves) < MIN_BASELINE:
        return None
    by_ratio: dict[float, list[float]] = {}
    for rows in curves:
        for ratio, watch in points(rows):
            by_ratio.setdefault(ratio, []).append(watch)
    return {ratio: median(values) for ratio, values in sorted(by_ratio.items())}


def find_dropoffs(
    curve: list[dict], baseline: dict[float, float] | None, *, duration_s: float
) -> dict:
    """`{"baseline": "ok"|"insufficient", "drops": [...]}` for one video's curve."""
    if baseline is None:
        return {"baseline": "insufficient", "drops": []}

    steps = zip(points(curve), points(curve)[1:], strict=False)
    drops = [
        drop(previous, current, baseline, duration_s)
        for previous, current in steps
        if is_drop(previous, current, baseline)
    ]
    return {"baseline": "ok", "drops": drops}


def points(rows: list[dict]) -> list[tuple[float, float]]:
    return sorted(
        (round(float(row["elapsedVideoTimeRatio"]), RATIO_DIGITS), float(row["audienceWatchRatio"]))
        for row in rows
    )


def is_drop(previous: tuple, current: tuple, baseline: dict[float, float]) -> bool:
    if previous[0] not in baseline or current[0] not in baseline:
        return False
    return fall(previous, current) - baseline_fall(previous, current, baseline) >= EXCESS_DROP


def fall(previous: tuple, current: tuple) -> float:
    return previous[1] - current[1]


def baseline_fall(previous: tuple, current: tuple, baseline: dict[float, float]) -> float:
    return baseline[previous[0]] - baseline[current[0]]


def drop(previous: tuple, current: tuple, baseline: dict[float, float], duration_s: float) -> dict:
    return {
        "ratio": current[0],
        "at_s": round(current[0] * duration_s, 1),
        "fall": round(fall(previous, current), 4),
        "median_fall": round(baseline_fall(previous, current, baseline), 4),
    }
