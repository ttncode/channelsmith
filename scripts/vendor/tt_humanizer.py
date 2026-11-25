"""tt-humanizer scrub lists, vendored verbatim (design §4).

Source: github.com/sergebulaev/tiktok-skills, skills/tt-humanizer/references/scrub-rules.md,
commit ba2f7002620e63c81e40605f066e2b65d877c3c1. MIT licence: LICENSE-tiktok-skills.
The regex lists are copied as they are. The dead-filler and dead-closer lists are that file's
two Markdown tables, turned into lowercase phrases; the actions stay in the table there.
Low adoption upstream, so these are heuristics, not rules (design §4).
"""

SOURCE_COMMIT = "ba2f7002620e63c81e40605f066e2b65d877c3c1"

# fmt: off
STACCATO_TELLS = [
    r"(?m)^\w+\.$",                                              # one-word line for drama: "Still." "Exactly."
    r"(?m)^(\w+\. ){2,}\w+\.$",                                  # "Short. Punchy. Done."
    r"(?i)\bno \w+\. no \w+\. (just|only) \w+",                  # "No X. No Y. Just Z."
    r"(?i)\ball (of )?the \w+\. none of the \w+",                # "All the X. None of the Y."
    r"(?im)^the (result|outcome|answer|lesson|catch|kicker|truth)\?",  # "The result?"
    r"(?i)\b(why|how|what happened)\? (because|simple|easy)\b",  # pseudo-Socratic Q&A
    r"(?i)\b(that's it|that's all|full stop|period)\.$",         # as a drama beat; "three takes. that's it." said naturally is register and stays
]

SINCERITY_MARKERS = [
    r"(?im)^(let me be (honest|real|direct|clear)|i'?ll be (honest|real|direct)|honestly\?|honest (caveat|version|answer)|the honest (version|answer|truth) is|to be (direct|honest|fair|transparent)|real talk|full transparency|can i be (honest|vulnerable)|not gonna lie|ngl|unpopular opinion|storytime)[:,.]?\s*",
    r"(?i)\b(i (might|may|could) be wrong,? but|i think maybe|perhaps|it seems (to me )?that|in my humble opinion)\b",  # inserted hedges: only scrub if NOT in the speaker's voice samples
]

REVEAL_BRIDGES = [
    (r"(?im)^the (result|outcome|answer|lesson|catch|kicker|truth)\?\s*", ""),          # "The result?"
    (r"(?i)\bit'?s not \w[^,.]{0,40}, it'?s \b", None),                                 # "It's not X, it's Y" (rewrite as a flat claim)
    (r"(?i)^stop \w[^,.]{0,40}\. start \b|^stop \w[^,.]{0,40}, start \b", None),         # "Stop X, start Y"
    (r"(?im)^here'?s (what|how|why|the thing)( nobody tells you| most people miss)?\b[^:.\n]{0,40}[:.]\s*", ""),  # "Here's what nobody tells you"
    (r"(?im)^(plot twist|spoiler|the twist)[:?]\s*", ""),
]
# fmt: on

DEAD_FILLER = [
    "hey guys",
    "what's up everyone",
    "in this video, i will",
    "today i want to talk about",
    "without further ado",
    "don't forget to like and subscribe",
    "thanks for watching",
    "at the end of the day",
    "game-changer",
    "deep dive",
    "dive in",
    "in today's fast-paced world",
    "in the age of ai",
]

DEAD_CLOSERS = [
    "what do you think?",
    "drop your thoughts below",
    "drop them below",
    "let me know in the comments",
    "comment below!",
    "tag someone who needs this",
    "let that sink in.",
]
