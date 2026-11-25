"""Package helpers computed from the script and the render (design §8.5 step 5).

The LLM writes titles, descriptions and tags; chapter times come from code.
"""

MIN_CHAPTERS = 3
MIN_CHAPTER_SECONDS = 10
FALLBACK_TITLE_WORDS = 6


def format_timestamp(seconds: float) -> str:
    """`m:ss`, or `h:mm:ss` from one hour, as YouTube chapter lines use."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def chapters(script: dict, durations: list[float]) -> list[str]:
    """YouTube chapter lines for a long video, one per run of beats lasting 10 s or more.

    `durations` are the beats' spoken lengths in seconds. YouTube needs the first chapter at
    0:00, at least 3 chapters and each 10 s or longer; otherwise there are none.
    """
    if len(durations) != len(script["beats"]):
        raise ValueError("chapters need one duration per beat (0 for a silent beat)")
    if script["format"] != "long":
        return []

    starts, elapsed = [], 0.0
    for beat, duration in zip(script["beats"], durations, strict=True):
        if duration > 0 and (not starts or elapsed - starts[-1][0] >= MIN_CHAPTER_SECONDS):
            starts.append((elapsed, chapter_title(beat)))
        elapsed += duration
    if starts and elapsed - starts[-1][0] < MIN_CHAPTER_SECONDS:
        starts.pop()

    if len(starts) < MIN_CHAPTERS:
        return []
    return [f"{format_timestamp(start)} {title}" for start, title in starts]


def chapter_title(beat: dict) -> str:
    if beat.get("on_screen"):
        return beat["on_screen"]
    words = beat["voiceover"].split()[:FALLBACK_TITLE_WORDS]
    title = " ".join(words).rstrip(".,!?")
    return title[:1].upper() + title[1:]
