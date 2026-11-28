"""One digest per run to the owner, through ntfy or a Slack incoming webhook (design §5.1).

The ntfy topic and the webhook URL are secrets in the channel's credentials directory
(`ntfy-topic`, `slack-webhook`); errors never repeat them. A Slack webhook posts to the channel
the owner chose when creating it.
"""

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from providers import ProviderError

NTFY_ROOT = "https://ntfy.sh/"
SLACK_ROOT = "https://hooks.slack.com/"
TIMEOUT_SECONDS = 30
DESTINATION_FILES = {"ntfy": "ntfy-topic", "slack": "slack-webhook"}

Http = Callable[..., tuple[int, bytes]]


def http_request(method: str, url: str, *, headers: dict, body: bytes) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b""
    except OSError:
        raise ProviderError("cannot reach the notification service") from None


def send_digest(
    profile: dict, credentials: Path, lines: list[str], *, http: Http = http_request
) -> dict:
    """Send `lines` as one message; nothing is sent when there is nothing to say or `notify: none`."""
    via = profile.get("notify")
    if not lines or via not in DESTINATION_FILES:
        return {"sent": False, "via": None}
    destination = read_destination(credentials, DESTINATION_FILES[via])
    title = f"channel-manager {profile['id']}"
    if via == "ntfy":
        status, _ = http(
            "POST",
            NTFY_ROOT + quote(destination, safe=""),
            headers={"Title": title},
            body="\n".join(lines).encode(),
        )
    else:
        if not destination.startswith(SLACK_ROOT):
            raise ProviderError(f"slack-webhook must be a {SLACK_ROOT} URL")
        body = json.dumps({"text": "\n".join([title, *lines])}).encode()
        status, _ = http(
            "POST", destination, headers={"Content-Type": "application/json"}, body=body
        )
    if status >= 300:
        raise ProviderError(f"{via} refused the digest (HTTP {status})")
    return {"sent": True, "via": via}


def read_destination(credentials: Path, name: str) -> str:
    path = credentials / name
    if not path.is_file() or not path.read_text(encoding="utf-8").strip():
        raise ProviderError(f"save the {name} in {path} to get notifications")
    return path.read_text(encoding="utf-8").strip()
