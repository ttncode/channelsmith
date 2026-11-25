"""Check the viewer review's claims against the real render (design §8.5 step 4).

LLM watch tests can make things up, so a claim survives only when its timestamp lands on a
real spoken word or a keyframe the reviewer was shown.
"""

TOLERANCE_SECONDS = 0.5


def validate_claims(claims: list[dict], *, words: list[dict], keyframes: list[float]) -> dict:
    """Split claims into `kept` and `dropped` (each dropped one with its reason).

    The anchor test only catches claims in silence or past the end; it cannot prove a claim
    is right. Raises ValueError when `claims` is not a list.
    """
    if isinstance(claims, list):
        return split_claims(claims, words, keyframes)
    raise ValueError("the claims file must hold a list of {timestamp, reason, cut}")


def split_claims(claims: list, words: list[dict], keyframes: list[float]) -> dict:
    anchors = [
        time for word in words for time in (word.get("start"), word.get("end")) if time is not None
    ]
    anchors += keyframes
    kept, dropped = [], []
    for claim in claims:
        timestamp = claim.get("timestamp") if isinstance(claim, dict) else None
        if isinstance(timestamp, bool) or not isinstance(timestamp, int | float):
            dropped.append({"claim": claim, "reason": "no timestamp"})
        elif any(abs(timestamp - anchor) <= TOLERANCE_SECONDS for anchor in anchors):
            kept.append(claim)
        else:
            reason = f"no word or keyframe within {TOLERANCE_SECONDS} s of {timestamp}"
            dropped.append({"claim": claim, "reason": reason})
    return {"kept": kept, "dropped": dropped}
