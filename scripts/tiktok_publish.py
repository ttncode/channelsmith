"""TikTok publishing: package mode (the owner posts) and inbox mode (design §6.2, §8.6).

Inbox uses the Content Posting API with the `video.upload` scope; the owner finishes the post
in the app. Endpoint shapes come from TikTok's docs as indexed on 2026-11-25, not a live call.
"""

import json
import os
import shutil
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from package import post_text
from tools import Runner, ffmpeg_argv, run_tool

from providers import ProviderError

API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024
MAX_CHUNK = 64 * MB
TIMEOUT_SECONDS = 120
REFRESH_MARGIN = timedelta(seconds=60)
APP_FILE = "tiktok-app.json"
TOKEN_FILE = "tiktok-token.json"
MUSIC_CONSENT = "By posting, you agree to TikTok's Music Usage Confirmation"
PENDING_SHARE_LIMIT = "spam_risk_too_many_pending_share"
Http = Callable[..., tuple[int, dict, bytes]]


def write_package(
    channel_dir: Path,
    idea_id: str,
    final: Path,
    package: dict,
    *,
    platform: str = "tiktok",
    runner: Runner | None = None,
) -> Path:
    """Write `queue/<platform>-<idea-id>/` for the owner to post: video, caption, cover, checklist."""
    folder = channel_dir / "queue" / f"{platform}-{idea_id}"
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(final, folder / "video.mp4")
    (folder / "caption.txt").write_text(f"{post_text(package)}\n", encoding="utf-8")
    cover = ffmpeg_argv(
        "-ss",
        str(package["cover_time_s"]),
        "-i",
        str(final),
        "-frames:v",
        "1",
        str(folder / "cover.jpg"),
    )
    run_tool(cover, step="cover", runner=runner)
    steps = instagram_checklist if platform == "instagram" else checklist
    (folder / "checklist.md").write_text(steps(idea_id, package), encoding="utf-8")
    return folder


def instagram_checklist(idea_id: str, package: dict) -> str:
    lines = [
        f"# Post {idea_id} as an Instagram Reel",
        "",
        "- [ ] New post → Reel → `video.mp4` (no watermark of another app).",
        "- [ ] Paste `caption.txt`; pick `cover.jpg` as the cover.",
        f"- [ ] Also share to feed: {'yes' if package['share_to_feed'] else 'no'}.",
    ]
    if package["ai_disclosure"]:
        lines.append("- [ ] Turn on the AI label.")
    lines.append(
        f"- [ ] After posting: `channelsmith publish record {idea_id} --url <reel url> --video-id <id in the url>`."
    )
    return "\n".join(lines) + "\n"


def checklist(idea_id: str, package: dict) -> str:
    def on_off(allowed: bool) -> str:
        return "on" if allowed else "off"

    lines = [
        f"# Post {idea_id} on TikTok",
        "",
        "- [ ] Upload `video.mp4` in the TikTok app (no watermark, no re-encode).",
        "- [ ] Paste `caption.txt`; pick `cover.jpg` as the cover.",
        f"- [ ] Privacy: {package['privacy_level']} (your choice in package.yaml; TikTok has no default).",
        f"- [ ] Comments {on_off(package['allow_comment'])}, Duet {on_off(package['allow_duet'])}, Stitch {on_off(package['allow_stitch'])}.",
    ]
    if package["ai_disclosure"]:
        lines.append("- [ ] Turn on the AI-generated content label.")
    lines += [
        f'- [ ] Read the notice: "{MUSIC_CONSENT}".',
        f"- [ ] After posting: `channelsmith publish record {idea_id} --url <post url> --video-id <id>`.",
    ]
    return "\n".join(lines) + "\n"


def chunk_plan(size: int) -> tuple[int, int]:
    """(chunk_size, total_chunk_count): whole up to 64 MB, else 64 MB chunks, the last one larger."""
    if size <= MAX_CHUNK:
        return size, 1
    return MAX_CHUNK, size // MAX_CHUNK


def http_request(method: str, url: str, *, headers: dict, body: bytes) -> tuple[int, dict, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers or {}), error.read()
    except OSError as error:
        raise ProviderError(f"cannot reach TikTok: {error}") from None


class TikTokClient:
    """Content Posting API for one channel; tokens live in its credentials directory."""

    def __init__(
        self,
        credentials_dir: Path,
        *,
        http: Http = http_request,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.credentials_dir = credentials_dir
        self.http = http
        self.now = now

    def access_token(self) -> str:
        """A valid access token, refreshed (and the new refresh token stored) when expired."""
        token = read_json(self.credentials_dir / TOKEN_FILE, "run `channelsmith auth tiktok` first")
        if datetime.fromisoformat(token["expires_at"]) > self.now() + REFRESH_MARGIN:
            return token["access_token"]
        if datetime.fromisoformat(token["refresh_expires_at"]) <= self.now():
            raise ProviderError("the TikTok refresh token expired: run `channelsmith auth tiktok`")
        app = read_json(
            self.credentials_dir / APP_FILE, f"write {APP_FILE} with client_key and client_secret"
        )
        form = {
            "client_key": app["client_key"],
            "client_secret": app["client_secret"],
            "grant_type": "refresh_token",
            "refresh_token": token["refresh_token"],
        }
        answer = post_form(self.http, form)
        return store_token(self.credentials_dir, answer, self.now(), previous=token)["access_token"]

    def upload_to_inbox(self, final: Path) -> str:
        """Upload `final` to the owner's TikTok inbox; returns the publish id."""
        size = final.stat().st_size
        if size == 0:
            raise ProviderError(f"{final} is empty: export the video again before posting")
        chunk_size, count = chunk_plan(size)
        source = {
            "source": "FILE_UPLOAD",
            "video_size": size,
            "chunk_size": chunk_size,
            "total_chunk_count": count,
        }
        data = self.post_json("/post/publish/inbox/video/init/", {"source_info": source})
        with final.open("rb") as video:
            for number in range(count):
                start = number * chunk_size
                part = video.read(size - start if number == count - 1 else chunk_size)
                self.put_chunk(data["upload_url"], part, start, size)
        return data["publish_id"]

    def put_chunk(self, upload_url: str, part: bytes, start: int, size: int) -> None:
        headers = {
            "Content-Type": "video/mp4",
            "Content-Length": str(len(part)),
            "Content-Range": f"bytes {start}-{start + len(part) - 1}/{size}",
        }
        status, _, _ = self.http("PUT", upload_url, headers=headers, body=part)
        if status not in {201, 206}:
            raise ProviderError(f"TikTok upload refused a chunk: HTTP {status}")

    def status(self, publish_id: str) -> str:
        return self.post_json("/post/publish/status/fetch/", {"publish_id": publish_id})["status"]

    def post_json(self, path: str, payload: dict) -> dict:
        headers = {
            "Authorization": f"Bearer {self.access_token()}",
            "Content-Type": "application/json; charset=UTF-8",
        }
        status, _, body = self.http(
            "POST", API + path, headers=headers, body=json.dumps(payload).encode()
        )
        answer = json_answer(status, body)
        code = (answer.get("error") or {}).get("code", "")
        if code == PENDING_SHARE_LIMIT:
            raise ProviderError(
                "TikTok allows at most 5 pending shares in 24 h: post the ones in the inbox first"
            )
        if status != 200 or code != "ok":
            raise ProviderError(
                f"TikTok API error {status} {code}: {(answer.get('error') or {}).get('message', '')}"
            )
        return answer["data"]


def exchange_code(
    credentials_dir: Path, code: str, redirect_uri: str, *, http: Http = http_request, now: datetime
) -> dict:
    """Trade the authorization code the owner pasted for tokens, and store them."""
    app = read_json(
        credentials_dir / APP_FILE, f"write {APP_FILE} with client_key and client_secret"
    )
    form = {
        "client_key": app["client_key"],
        "client_secret": app["client_secret"],
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    return store_token(credentials_dir, post_form(http, form), now)


def post_form(http: Http, form: dict) -> dict:
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    status, _, body = http(
        "POST", f"{API}/oauth/token/", headers=headers, body=urlencode(form).encode()
    )
    answer = json_answer(status, body)
    if status != 200 or "access_token" not in answer:
        raise ProviderError(f"TikTok token request failed: HTTP {status} {answer.get('error', '')}")
    return answer


def json_answer(status: int, body: bytes) -> dict:
    """TikTok's JSON answer; a proxy's HTML error page becomes a ProviderError naming the status."""
    try:
        answer = json.loads(body or b"{}")
    except ValueError:
        raise ProviderError(f"TikTok answered HTTP {status} with a non-JSON body") from None
    return answer if isinstance(answer, dict) else {}


def store_token(
    credentials_dir: Path, answer: dict, now: datetime, *, previous: dict | None = None
) -> dict:
    """Keep the new tokens. A new refresh token replaces the old one; without one, the old stays."""
    previous = previous or {}
    if "refresh_token" in answer:
        refresh_token = answer["refresh_token"]
        refresh_expires_at = (now + timedelta(seconds=answer["refresh_expires_in"])).isoformat()
    else:
        refresh_token, refresh_expires_at = (
            previous["refresh_token"],
            previous["refresh_expires_at"],
        )
    token = {
        "access_token": answer["access_token"],
        "refresh_token": refresh_token,
        "expires_at": (now + timedelta(seconds=answer["expires_in"])).isoformat(),
        "refresh_expires_at": refresh_expires_at,
        "open_id": answer.get("open_id", previous.get("open_id")),
    }
    write_private(credentials_dir / TOKEN_FILE, json.dumps(token))
    return token


def write_private(path: Path, text: str) -> None:
    """Write `text` to a 0600 file created next to `path`, then swap it in, so no reader sees it half-written or shared."""
    staging = path.with_name(path.name + ".new")
    staging.unlink(missing_ok=True)
    descriptor = os.open(staging, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(text)
    os.replace(staging, path)


def read_json(path: Path, missing: str) -> dict:
    if not path.is_file():
        raise ProviderError(f"{path} is missing: {missing}")
    return json.loads(path.read_text(encoding="utf-8"))
