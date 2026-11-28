"""`reply_lint.py`: reply drafts against `skills/engage/reply-rules.md` (design §8.7 step 5).

One or two sentences under 200 characters, no stacked exclamation marks, at most one emoji, no
links unless the owner asked, no AI tells (tt-humanizer's lists), and across the batch: no
opening used twice, most replies not starting with "Thanks" or "Great question", no phrase of
four words or more repeated.
"""

import re
import unicodedata

from vendor import tt_humanizer

MAX_CHARS = 200
MAX_EMOJI = 1
SHARED_PHRASE_WORDS = 4
OPENING_WORDS = 2
STOCK_OPENINGS = ("thanks", "thank you", "great question")
LINK_ENDINGS = (
    "com|org|net|io|me|edu|gov|co|ly|be|gl|tv|app|dev|info|ai|to|gg|ee|so|fm|xyz|link"
    "|us|uk|ca|de|in|ru|cc|tk|shop|site|online"
)
# A label starts only where no word character or hyphen precedes it, and is never re-scanned:
# that keeps a long run like `a-a-a-…` linear.
LABEL = r"(?<![\w-])(?>[\w-]+)"
# shortcut: a missing space before a listed ending (`it.Be well`), `ASP.NET`, `Terminal.app` and
# "dot.com" are flagged too, and spaced or bracketed dots (`example . com`) are not; a false
# alarm only stops a draft before the owner sees it. Widen when real drafts show either.
LINK = re.compile(
    rf"https?://|www\.|{LABEL}\.(?:{LINK_ENDINGS})\b|{LABEL}\.[^\W\d_]{{2,}}/"
    r"|\b\d{1,3}(?:\.\d{1,3}){3}\b",
    re.IGNORECASE,
)
# Full-width and ideographic dots, and zero-width characters, would hide a link from LINK.
HIDDEN_LINK_CHARACTERS = {
    0x3002: ".",
    **dict.fromkeys((0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF)),
}
# Pictographs and symbols; skin-tone modifiers are part of the emoji before them.
EMOJI = re.compile("[\U0001f000-\U0001f3fa\U0001f400-\U0001faff☀-➿⬀-⯿]")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
MAX_SENTENCES = 2
WORD = re.compile(r"[\w']+")
AI_PATTERNS = [
    *tt_humanizer.STACCATO_TELLS,
    *tt_humanizer.SINCERITY_MARKERS,
    *(pattern for pattern, _ in tt_humanizer.REVEAL_BRIDGES),
]
AI_PHRASES = [*tt_humanizer.DEAD_FILLER, *tt_humanizer.DEAD_CLOSERS]


def lint_replies(drafts: list[dict], *, faq_answers: frozenset[str] = frozenset()) -> list[dict]:
    """Findings `{comment_id, rule, detail}`; an empty list means the batch passes.

    An approved FAQ answer is posted word for word, so it is exempt from the batch rules.
    """
    findings = [
        finding
        for draft in drafts
        for finding in reply_findings(draft, approved=draft["text"].strip() in faq_answers)
    ]
    varied = [draft for draft in drafts if draft["text"].strip() not in faq_answers]
    return findings + opening_findings(varied) + stock_findings(varied) + phrase_findings(varied)


def reply_findings(draft: dict, *, approved: bool) -> list[dict]:
    """Rules for one reply; a link is allowed only inside an owner-approved FAQ answer."""
    text, comment_id = draft["text"], draft["comment_id"]
    sentences = len([part for part in SENTENCE_END.split(text.strip()) if part])
    checks = [
        ("length", len(text) > MAX_CHARS, f"{len(text)} characters, at most {MAX_CHARS}"),
        ("exclamations", "!!" in text, "stacked exclamation marks"),
        ("emoji", len(EMOJI.findall(text)) > MAX_EMOJI, f"more than {MAX_EMOJI} emoji"),
        (
            "link",
            has_link(text) and not approved,
            "a link outside an owner-approved FAQ answer",
        ),
        ("sentences", sentences > MAX_SENTENCES, f"{sentences} sentences, at most {MAX_SENTENCES}"),
        ("ai-phrase", has_ai_tell(text), "an AI tell from tt-humanizer's lists"),
    ]
    return [
        {"comment_id": comment_id, "rule": rule, "detail": detail}
        for rule, failed, detail in checks
        if failed
    ]


def has_link(text: str) -> bool:
    visible = unicodedata.normalize("NFKC", text).translate(HIDDEN_LINK_CHARACTERS)
    return bool(LINK.search(visible))


def has_ai_tell(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, text) for pattern in AI_PATTERNS) or any(
        phrase in lowered for phrase in AI_PHRASES
    )


def words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def opening_findings(drafts: list[dict]) -> list[dict]:
    seen, findings = set(), []
    for draft in drafts:
        opening = tuple(words(draft["text"])[:OPENING_WORDS])
        if opening in seen:
            findings.append(
                {
                    "comment_id": draft["comment_id"],
                    "rule": "opening",
                    "detail": f"opening {' '.join(opening)!r} used before",
                }
            )
        seen.add(opening)
    return findings


def opens_with_stock(text: str) -> bool:
    opening = words(text)
    return any(opening[: len(stock.split())] == stock.split() for stock in STOCK_OPENINGS)


def stock_findings(drafts: list[dict]) -> list[dict]:
    stock = [draft for draft in drafts if opens_with_stock(draft["text"])]
    if len(stock) * 2 <= len(drafts):
        return []
    return [
        {
            "comment_id": draft["comment_id"],
            "rule": "stock-opening",
            "detail": "most replies open with thanks or great question",
        }
        for draft in stock
    ]


def phrase_findings(drafts: list[dict]) -> list[dict]:
    seen: dict[tuple, str] = {}
    findings = []
    for draft in drafts:
        tokens = words(draft["text"])
        shingles = {
            tuple(tokens[index : index + SHARED_PHRASE_WORDS])
            for index in range(len(tokens) - SHARED_PHRASE_WORDS + 1)
        }
        repeated = sorted(
            shingle
            for shingle in shingles
            if seen.get(shingle, draft["comment_id"]) != draft["comment_id"]
        )
        if repeated:
            findings.append(
                {
                    "comment_id": draft["comment_id"],
                    "rule": "repeated-phrase",
                    "detail": f"{' '.join(repeated[0])!r} is in another reply",
                }
            )
        for shingle in shingles:
            seen.setdefault(shingle, draft["comment_id"])
    return findings
