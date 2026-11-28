"""The owner's Google sign-in, read from yutu's files (design §6.1).

yutu (`auth youtube`) writes `client_secret.json` and `youtube.token.json`; its scopes
(`youtube`, `youtube.force-ssl`) cover Analytics reads and comment replies. An expired access
token is refreshed in memory and never written back, so yutu stays the token file's only writer.
"""

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlparse

from youtube_publish import CLIENT_SECRET, TOKEN

from providers import ProviderError

TOKEN_URL = "https://oauth2.googleapis.com/token"
TIMEOUT_SECONDS = 30
REFRESH_MARGIN = timedelta(minutes=2)
FRACTION = re.compile(r"\.(\d+)")
SIGN_IN_FIX = "run `channel-manager auth youtube` in a terminal"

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


class RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


# urllib would resend every header, the bearer token too, to wherever a redirect points.
NO_REDIRECT = urllib.request.build_opener(RefuseRedirect)


def token_request(method: str, url: str, *, headers: dict, body: bytes | None) -> tuple[int, bytes]:
    """`http_request` for a request that carries a token: a redirect comes back as its 3xx."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with NO_REDIRECT.open(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError as error:
        raise ProviderError(f"cannot reach {urlparse(url).hostname}: {error}") from None


def parse_expiry(text: str) -> datetime:
    """An RFC 3339 instant as Go writes it (nanoseconds allowed), in UTC."""
    trimmed = FRACTION.sub(lambda match: "." + match.group(1)[:6], text.replace("Z", "+00:00"))
    return datetime.fromisoformat(trimmed).astimezone(UTC)


class GoogleSignIn:
    """A bearer token for the channel's Google account, refreshed in memory when it expired."""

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
            "client_id": app["client_id"],
            "client_secret": app["client_secret"],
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

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.access_token()}"}


def json_answer(status: int, body: bytes) -> dict:
    try:
        answer = json.loads(body or b"{}")
    except ValueError:
        raise ProviderError(f"Google answered HTTP {status} with a non-JSON body") from None
    return answer if isinstance(answer, dict) else {}


def error_message(answer: dict) -> str:
    error = answer.get("error")
    return error.get("message", "") if isinstance(error, dict) else str(error or "")


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise ProviderError(f"{path} is missing: {SIGN_IN_FIX}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ProviderError(f"{path} is not JSON: {SIGN_IN_FIX}") from None
