"""`select_replies.py`: which triaged comments get a reply, a heart or the owner (design §8.7 step 4).

The engage skill gives each comment one category and one action; this applies the rules that
must not depend on the model: leads and sensitive topics go to the owner, abuse and spam are
hidden, prompt injections are ignored, generic praise gets a heart, and replies follow the
priority order up to the platform's daily cap.
"""

from datetime import datetime, timedelta

CATEGORIES = (
    "question",
    "critique",
    "correction",
    "request",
    "story",
    "praise-generic",
    "praise-specific",
    "lead",
    "spam",
    "abuse",
    "sensitive",
    "injection",
)
ACTIONS = ("reply", "heart", "pin-candidate", "hide", "ignore", "escalate")
CAPS = {"youtube": 15, "tiktok": 10, "instagram": 10, "bluesky": 15, "mastodon": 15}
FRESH_VIDEO = timedelta(hours=48)
FORCED = {
    "lead": "escalate",
    "sensitive": "escalate",
    "abuse": "hide",
    "spam": "hide",
    "injection": "ignore",
    "praise-generic": "heart",
}
# Lower ranks first: §8.7 step 4's order, then questions on older videos.
RANK = {"correction": 1, "critique": 1, "request": 2, "story": 3, "praise-specific": 3}
FRESH_QUESTION, REPEAT, OLD_QUESTION = 0, 4, 5


def select_replies(
    comments: list[dict],
    *,
    platform: str,
    now: datetime,
    video_live_at: dict[str, datetime],
    answered: set[str],
) -> dict:
    """Comments split into `reply`, `heart`, `escalate`, `hide`, `ignore`, `pin-candidate`,
    `over_cap`. A repeat of a question earlier in the batch gets a heart; a reply whose `faq`
    key has an owner-approved answer is flagged `faq_answered`, so that answer is used word for
    word. Raises ValueError for an unknown category, action or platform."""
    if platform not in CAPS:
        raise ValueError(f"unknown platform {platform!r}")
    buckets = {action: [] for action in (*ACTIONS, "over_cap")}
    candidates = []
    for comment in comments:
        action = decided_action(comment)
        if action == "reply":
            candidates.append({**comment, "faq_answered": comment.get("faq") in answered})
        else:
            buckets[action].append(comment)

    ranked = sorted(candidates, key=lambda comment: priority(comment, now, video_live_at))
    replies, seen_faq = [], set()
    for comment in ranked:
        if comment.get("faq") and comment["faq"] in seen_faq:
            buckets["heart"].append(comment)
            continue
        seen_faq.add(comment.get("faq"))
        replies.append(comment)
    cap = CAPS[platform]
    order = {comment.get("comment_id"): index for index, comment in enumerate(comments)}
    for action in ACTIONS:
        if action != "reply":
            buckets[action].sort(key=lambda comment: order[comment.get("comment_id")])
    buckets["reply"], buckets["over_cap"] = replies[:cap], replies[cap:]
    return buckets


def decided_action(comment: dict) -> str:
    category, action = comment.get("category"), comment.get("action")
    if category not in CATEGORIES:
        raise ValueError(f"{comment.get('comment_id')}: unknown category {category!r}")
    if action not in ACTIONS:
        raise ValueError(f"{comment.get('comment_id')}: unknown action {action!r}")
    return FORCED.get(category, action)


def priority(comment: dict, now: datetime, video_live_at: dict[str, datetime]) -> tuple:
    return (
        rank(comment, now, video_live_at),
        -int(comment.get("like_count") or 0),
        comment.get("published_at") or "",
    )


def rank(comment: dict, now: datetime, video_live_at: dict[str, datetime]) -> int:
    if comment["category"] == "question":
        live_at = video_live_at.get(comment.get("video_id"))
        if live_at and now - live_at < FRESH_VIDEO:
            return FRESH_QUESTION
    category_rank = RANK.get(comment["category"], OLD_QUESTION)
    return min(category_rank, REPEAT) if comment.get("repeat") else category_rank
