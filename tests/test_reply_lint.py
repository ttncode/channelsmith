import time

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


def link_flags(texts, **options):
    findings = lint_replies(
        [draft(str(index), text) for index, text in enumerate(texts)], **options
    )
    return ["link" in rules(findings, str(index)) for index in range(len(texts))]


def test_a_bare_domain_is_a_link():
    texts = ["Read it at doi.org/10.1037/h0054651", "DM me on wa.me/123", "See Example.COM"]

    assert link_flags(texts) == [True] * len(texts)


def test_short_link_and_creator_hosts_are_links():
    texts = [
        "youtu.be/abc123",
        "bit.ly/xyz",
        "t.co/x",
        "amzn.to/x",
        "Join discord.gg/abc",
        "linktr.ee/me",
        "Try claude.ai",
        "example.xyz",
        "bbc.co.uk",
        "Mail me@site.com",
    ]

    assert link_flags(texts) == [True] * len(texts)


def test_a_domain_with_a_path_is_a_link_whatever_its_ending():
    assert link_flags(["See site.travel/deals", "Go to 1.2.3.4 now"]) == [True, True]


def test_unicode_tricks_do_not_hide_a_link():
    texts = [
        "example\uff0ecom",
        "example\u3002com",
        "\u0435xample.com",
        "\uff45\uff58\uff41\uff4d\uff50\uff4c\uff45.\uff43\uff4f\uff4d",
        "example.c\u200bom",
    ]

    assert link_flags(texts) == [True] * len(texts)


def test_an_approved_answer_may_hold_a_bare_domain():
    answer = "See doi.org/10.1037/h0054651"

    assert lint_replies([draft("a", answer)], faq_answers=frozenset({answer})) == []


def test_dotted_words_that_are_not_links_stay_clean():
    texts = [
        "Yes, e.g. the 0:40 bit.",
        "It runs on Node.js today.",
        "Gilovich et al. 2000.",
        "Tell me. Then we talk.",
        "U.S. gov data, v1.5 of it.",
    ]

    assert link_flags(texts) == [False] * len(texts)


def test_a_long_hyphen_run_is_checked_quickly():
    started = time.perf_counter()

    lint_replies([draft("a", "a-" * 30_000)])

    assert time.perf_counter() - started < 1
