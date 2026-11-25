"""YouTube Analytics API v2 reads for the owner's channel (design §8.8), on the yutu sign-in.

yutu's token carries the `youtube` scope, which `reports.query` accepts. An expired access token
is refreshed in memory and never written back: yutu stays the only writer of its token file.
Standard library only, as `providers/yt_official.py`.
"""

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from youtube_publish import CLIENT_SECRET, TOKEN

from providers import ProviderError

REPORTS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TIMEOUT_SECONDS = 30
REFRESH_MARGIN = timedelta(minutes=2)
TOP_VIDEOS = 200
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
FRACTION = re.compile(r"\.(\d+)")
SIGN_IN_FIX = "run `showrunner auth youtube` in a terminal"
VIDEO_METRICS = (
    "views,engagedViews,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost"
)
RETENTION_METRICS = "audienceWatchRatio,relativeRetentionPerformance"

Http = Callable[..., tuple[int, bytes]]


def http_request(method: str, url: str, *, headers: dict, body: bytes | None) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError as error:
        raise ProviderError(f"cannot reach Google: {error}") from None


def parse_expiry(text: str) -> datetime:
    """An RFC 3339 instant as Go writes it (nanoseconds allowed), in UTC."""
    trimmed = FRACTION.sub(lambda match: "." + match.group(1)[:6], text.replace("Z", "+00:00"))
    return datetime.fromisoformat(trimmed).astimezone(UTC)


class AnalyticsClient:
    """`reports.query` for `channel==MINE`, signed in through the channel's credentials dir."""

    def __init__(
        self,
        credentials: Path,
        *,
        http: Http = http_request,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.credentials = credentials
        self.http = http
        self.now = now
        self.token: str | None = None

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
        headers = {"Authorization": f"Bearer {self.access_token()}"}
        status, body = self.http("GET", url, headers=headers, body=None)
        answer = json_answer(status, body)
        if status != 200:
            message = (answer.get("error") or {}).get("message", "")
            raise ProviderError(
                f"YouTube Analytics API error {status}: {message} — enable the YouTube Analytics "
                f"API for the OAuth client's project, or {SIGN_IN_FIX}"
            )
        names = [column["name"] for column in answer.get("columnHeaders", [])]
        return [dict(zip(names, row, strict=True)) for row in answer.get("rows", [])]

    def access_token(self) -> str:
        if self.token:
            return self.token
        token = read_json(self.credentials / TOKEN)
        expiry = token.get("expiry")
        if (
            token.get("access_token")
            and expiry
            and parse_expiry(expiry) > self.now() + REFRESH_MARGIN
        ):
            self.token = token["access_token"]
        else:
            self.token = self.refresh(token.get("refresh_token"))
        return self.token

    def refresh(self, refresh_token: str | None) -> str:
        if not refresh_token:
            raise ProviderError(f"the YouTube sign-in has no refresh token: {SIGN_IN_FIX}")
        app = read_json(self.credentials / CLIENT_SECRET)
        app = app.get("installed") or app.get("web") or {}
        if not app.get("client_id") or not app.get("client_secret"):
            raise ProviderError(
                f"{self.credentials / CLIENT_SECRET} has no client_id and client_secret: "
                "save the Desktop OAuth client there again"
            )
        form = {
            "client_id": app.get("client_id"),
            "client_secret": app.get("client_secret"),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        status, body = self.http("POST", TOKEN_URL, headers=headers, body=urlencode(form).encode())
        access = json_answer(status, body).get("access_token")
        if status != 200 or not access:
            raise ProviderError(
                f"Google refused to refresh the sign-in (HTTP {status}): {SIGN_IN_FIX}"
            )
        return access


def period(start: date, end: date) -> dict:
    return {"startDate": start.isoformat(), "endDate": end.isoformat()}


def json_answer(status: int, body: bytes) -> dict:
    try:
        answer = json.loads(body or b"{}")
    except ValueError:
        raise ProviderError(f"Google answered HTTP {status} with a non-JSON body") from None
    return answer if isinstance(answer, dict) else {}


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise ProviderError(f"{path} is missing: {SIGN_IN_FIX}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ProviderError(f"{path} is not JSON: {SIGN_IN_FIX}") from None
