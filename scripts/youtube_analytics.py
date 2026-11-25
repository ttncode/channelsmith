"""YouTube Analytics API v2 reads for the owner's channel (design §8.8), on the yutu sign-in.

yutu's token carries the `youtube` scope, which `reports.query` accepts. An expired access token
is refreshed in memory and never written back: yutu stays the only writer of its token file.
Standard library only, as `providers/yt_official.py`.
"""

import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlencode

from google_signin import (
    SIGN_IN_FIX,
    GoogleSignIn,
    Http,
    error_message,
    http_request,
    json_answer,
)

from providers import ProviderError

REPORTS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
TOP_VIDEOS = 200
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
VIDEO_METRICS = (
    "views,engagedViews,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost"
)
RETENTION_METRICS = "audienceWatchRatio,relativeRetentionPerformance"


class AnalyticsClient:
    """`reports.query` for `channel==MINE`, signed in through the channel's credentials dir."""

    def __init__(
        self,
        credentials: Path,
        *,
        http: Http = http_request,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.signin = GoogleSignIn(credentials, http=http, now=now)
        self.http = http
        self.now = now

    def retention_curve(self, video_id: str) -> list[dict]:
        """The 100-point audience retention curve of one long-form video."""
        if not VIDEO_ID.fullmatch(video_id):
            raise ValueError(f"not a YouTube video id: {video_id!r}")
        return self.query(
            dimensions="elapsedVideoTimeRatio",
            metrics=RETENTION_METRICS,
            filters=f"video=={video_id};youtubeProduct==CORE",
            startDate="2005-02-14",
            endDate=self.now().date().isoformat(),
        )

    def video_stats(self, start: date, end: date) -> list[dict]:
        return self.query(
            dimensions="video,creatorContentType",
            metrics=VIDEO_METRICS,
            sort="-views",
            maxResults=TOP_VIDEOS,
            **period(start, end),
        )

    def traffic_sources(self, start: date, end: date) -> list[dict]:
        return self.query(
            dimensions="insightTrafficSourceType", metrics="views", **period(start, end)
        )

    def countries(self, start: date, end: date) -> list[dict]:
        return self.query(dimensions="country", metrics="views", **period(start, end))

    def query(self, **params) -> list[dict]:
        """Rows as dicts keyed by column name. Raises ProviderError with Google's message."""
        url = f"{REPORTS_URL}?{urlencode({'ids': 'channel==MINE', **params})}"
        status, body = self.http("GET", url, headers=self.signin.headers(), body=None)
        answer = json_answer(status, body)
        if status != 200:
            raise ProviderError(
                f"YouTube Analytics API error {status}: {error_message(answer)} — enable the YouTube Analytics "
                f"API for the OAuth client's project, or {SIGN_IN_FIX}"
            )
        names = [column["name"] for column in answer.get("columnHeaders", [])]
        return [dict(zip(names, row, strict=True)) for row in answer.get("rows", [])]


def period(start: date, end: date) -> dict:
    return {"startDate": start.isoformat(), "endDate": end.isoformat()}
