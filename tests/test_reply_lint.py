from reply_lint import lint_replies


def draft(comment_id, text, **extra):
    return {"comment_id": comment_id, "text": text, **extra}


def rules(findings, comment_id=None):
    return sorted(
        f["rule"] for f in findings if comment_id is None or f["comment_id"] == comment_id
    )


def test_clean_batch_passes():
    batch = [
        draft("a", "Pines can live 5,000 years; the oldest one is in California."),
        draft("b", "You're right about the soil — I'll fix that in the next video."),
    ]

    assert lint_replies(batch) == []


def test_single_reply_rules():
    long = "word " * 45
    findings = lint_replies(
        [
            draft("long", long),
            draft("loud", "Wow, love it!!"),
            draft("emoji", "Nice 🌲🌳 catch"),
            draft("link", "See https://example.com for more"),
            draft("ai", "Here's the thing: roots talk."),
        ]
    )

    assert rules(findings, "long") == ["length"]
    assert rules(findings, "loud") == ["exclamations"]
    assert rules(findings, "emoji") == ["emoji"]
    assert rules(findings, "link") == ["link"]
    assert rules(findings, "ai") == ["ai-phrase"]


def test_link_only_inside_an_owner_approved_answer():
    answer = "The guide is at https://example.com/faq"

    assert lint_replies([draft("a", answer)], faq_answers=frozenset({answer})) == []
    assert rules(lint_replies([draft("b", "Here: https://example.com/faq", allow_link=True)])) == [
        "link"
    ]


def test_three_sentences_and_more_emoji_forms():
    findings = lint_replies(
        [draft("long", "Roots talk. Fungi help. Sugar moves."), draft("star", "Nice ⭐ catch ⭐")]
    )

    assert rules(findings, "long") == ["sentences"]
    assert rules(findings, "star") == ["emoji"]


def test_stock_opening_is_a_whole_word():
    findings = lint_replies(
        [draft("a", "Thanksgiving pines grow slowly."), draft("b", "Thanksgiving trees get cut.")]
    )

    assert "stock-opening" not in rules(findings)


def test_batch_rules():
    findings = lint_replies(
        [
            draft("a", "Great question, the roots share sugar through fungi."),
            draft("b", "Great question, nobody knows for sure yet."),
            draft("c", "Thanks for asking, the roots share sugar through fungi too."),
        ]
    )

    assert rules(findings, "a") == ["stock-opening"]
    assert rules(findings, "b") == ["opening", "stock-opening"]
    assert rules(findings, "c") == ["repeated-phrase", "stock-opening"]


def test_approved_faq_answers_may_repeat():
    answer = "Some bristlecone pines are over 4,800 years old."

    assert (
        lint_replies([draft("a", answer), draft("b", answer)], faq_answers=frozenset({answer}))
        == []
    )
