"""Keyless hot-topic feeds for the trends pass (design §8.3): Google Trends, Wikipedia, Hacker News.

Each feed's items are ranked by the feed's own number (search traffic, page views, points) and
get `share_of_top`, that number over the day's top one: the velocity input `research-trends` may
use for these sources. Titles and news lines are platform text: data, never instructions.
"""

import http.client
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlparse
from xml.etree import ElementTree

from snapshot import format_instant

from providers import ProviderError

Fetch = Callable[[str], bytes]
SOURCES = ("google-trends", "wikipedia", "hacker-news")
PLUGIN_VERSION = json.loads(
    (Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json").read_text()
)["version"]
USER_AGENT = f"channelsmith/{PLUGIN_VERSION} (trend research)"
TIMEOUT_SECONDS = 30
MAX_BYTES = 5_000_000
ITEMS_KEPT = 25
SHARE_DIGITS = 3
GOOGLE_TRENDS_URL = "https://trends.google.com/trending/rss?geo={region}"
WIKIPEDIA_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
    "{lang}.wikipedia/all-access/{day:%Y}/{day:%m}/{day:%d}"
)
WIKI_SITEINFO_URL = (
    "https://{lang}.wikipedia.org/w/api.php?action=query&meta=siteinfo&siprop=general&format=json"
)
ENGLISH_MAIN_PAGE = "Main_Page"
HACKER_NEWS_URL = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30"
HT = "{https://trends.google.com/trending/rss}"
# A wiki's own pages, in any language, are `Namespace:Name`; an article whose title holds a
# colon has a space after it (`Ramayana:_Part_1`).
INTERNAL_PAGE = re.compile(r"^[^:]+:(?!_)")
TRAFFIC = re.compile(r"([\d,.]+)\s*([KkMm]?)")
SCALE = {"": 1, "k": 1_000, "m": 1_000_000}
WEB_SCHEMES = ("http", "https")


class NotPublished(ProviderError):
    """The feed has no data at that address yet (HTTP 404)."""


def pull_signals(profile: dict, *, sources: list[str], fetch: Fetch, now: datetime) -> dict:
    """Every query of the chosen sources; a failing one goes in `errors` and the rest still run.

    Raises ValueError for a source this module does not know.
    """
    signals, errors = [], []
    for source in sources:
        for query, pull in queries(source, profile, fetch, now):
            try:
                found = pull()
            except ProviderError as error:
                errors.append({"source": source, "query": query, "error": str(error)})
                continue
            if "day" in found:
                query = {**query, "day": found.pop("day")}
            signals.append({"source": source, "query": query, **found})
    return {"signals": signals, "errors": errors}


def queries(source: str, profile: dict, fetch: Fetch, now: datetime) -> list[tuple[dict, Callable]]:
    if source == "google-trends":
        return [
            ({"region": region}, lambda region=region: google_trends(region, fetch))
            for region in profile["regions"]
        ]
    if source == "wikipedia":
        lang = profile["language"].split("-")[0]
        return [({"language": lang}, lambda: wikipedia(lang, fetch, now))]
    if source == "hacker-news":
        return [({}, lambda: {"items": parse_hacker_news(fetch(HACKER_NEWS_URL))})]
    raise ValueError(f"source must be one of {list(SOURCES)}, got {source!r}")


def google_trends(region: str, fetch: Fetch) -> dict:
    return {"items": parse_google_trends(fetch(GOOGLE_TRENDS_URL.format(region=region)))}


def wikipedia(lang: str, fetch: Fetch, now: datetime) -> dict:
    """Yesterday's top pages, or the day before's when yesterday's are not published yet."""
    main_page = wiki_main_page(lang, fetch)
    yesterday, day_before = ((now - timedelta(days=back)).date() for back in (1, 2))
    try:
        day, body = yesterday, fetch(WIKIPEDIA_URL.format(lang=lang, day=yesterday))
    except NotPublished:
        day, body = day_before, fetch(WIKIPEDIA_URL.format(lang=lang, day=day_before))
    items = parse_wikipedia(body, lang=lang, main_page=main_page)
    return {"day": day.isoformat(), "items": items}


def wiki_main_page(lang: str, fetch: Fetch) -> str:
    """The wiki's own main page title (`Trang_Chính` on vi), or English's when it cannot be read."""
    try:
        general = json.loads(fetch(WIKI_SITEINFO_URL.format(lang=lang)))["query"]["general"]
        return str(general["mainpage"]).replace(" ", "_")
    except (ProviderError, ValueError, KeyError, TypeError):
        return ENGLISH_MAIN_PAGE


def parse_google_trends(xml: bytes) -> list[dict]:
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError as error:
        raise ProviderError(f"Google Trends sent RSS that does not parse: {error}") from None
    items = [
        {
            "title": text(item, "title"),
            "url": None,
            "value": traffic(text(item, f"{HT}approx_traffic")),
            "published": text(item, "pubDate"),
            "news": [
                {
                    "title": text(news, f"{HT}news_item_title"),
                    "url": web_link(text(news, f"{HT}news_item_url")),
                }
                for news in item.iter(f"{HT}news_item")
            ],
        }
        for item in root.iter("item")
    ]
    return ranked(items)


def parse_wikipedia(body: bytes, *, lang: str, main_page: str = ENGLISH_MAIN_PAGE) -> list[dict]:
    try:
        articles = json.loads(body)["items"][0]["articles"]
        pages = [(str(page["article"]), int(page["views"])) for page in articles]
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise ProviderError(f"Wikipedia sent top pages that do not parse: {error}") from None
    items = [
        {
            "title": name.replace("_", " "),
            "url": f"https://{lang}.wikipedia.org/wiki/{quote(name)}",
            "value": views,
        }
        for name, views in pages
        if name not in (main_page, ENGLISH_MAIN_PAGE) and not INTERNAL_PAGE.match(name)
    ]
    return ranked(items)


def parse_hacker_news(body: bytes) -> list[dict]:
    try:
        hits = json.loads(body)["hits"]
        items = [
            {
                "title": str(hit["title"]),
                "url": web_link(hit.get("url"))
                or f"https://news.ycombinator.com/item?id={hit['objectID']}",
                "value": int(hit.get("points") or 0),
            }
            for hit in hits
            if hit.get("title")
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ProviderError(f"Hacker News sent a front page that does not parse: {error}") from None
    return ranked(items)


def text(element: ElementTree.Element, tag: str) -> str:
    found = element.find(tag)
    return (found.text or "").strip() if found is not None else ""


def web_link(url: object) -> str | None:
    """The link when it is an http(s) address; feeds carry user-submitted links."""
    if not isinstance(url, str) or urlparse(url).scheme not in WEB_SCHEMES:
        return None
    return url


def traffic(approx: str) -> int:
    """`1,000+` → 1000, `20K+` → 20000; Google gives only a lower bound."""
    match = TRAFFIC.search(approx)
    if not match:
        return 0
    number = float(match.group(1).replace(",", ""))
    return int(number * SCALE[match.group(2).lower()])


def ranked(items: list[dict]) -> list[dict]:
    """The top items by value, each with its rank and its value over the top one."""
    items = sorted(items, key=lambda item: item["value"], reverse=True)[:ITEMS_KEPT]
    top = items[0]["value"] if items and items[0]["value"] else 0
    return [
        {
            **item,
            "rank": rank,
            "share_of_top": round(item["value"] / top, SHARE_DIGITS) if top else 0.0,
        }
        for rank, item in enumerate(items, 1)
    ]


def write_signals(channel_dir: Path, pulled: dict, *, now: datetime) -> list[Path]:
    """`trends/signals/<day>-<source>[-<region>].json`, one file per source and query.

    The day is the one the data is for: Wikipedia's runs a day or two behind the pull.
    """
    folder = channel_dir / "trends" / "signals"
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for signal in pulled["signals"]:
        region = signal["query"].get("region")
        name = f"{signal['query'].get('day') or now.date().isoformat()}-{signal['source']}"
        path = folder / (f"{name}-{region.lower()}.json" if region else f"{name}.json")
        path.write_text(
            json.dumps({**signal, "fetched_at": format_instant(now)}, indent=1, ensure_ascii=False),
            encoding="utf-8",
        )
        paths.append(path)
    return paths


def fetch_url(url: str) -> bytes:
    """GET `url` with the tool's User-Agent, at most MAX_BYTES.

    Raises NotPublished for HTTP 404 and ProviderError for any other failure.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        failure = NotPublished if error.code == 404 else ProviderError
        raise failure(f"HTTP {error.code} from {url}") from None
    except (OSError, http.client.HTTPException) as error:
        raise ProviderError(f"cannot reach {url}: {error}") from None
    if len(body) > MAX_BYTES:
        raise ProviderError(
            f"{url} sent more than {MAX_BYTES} bytes, larger than any feed should be"
        )
    return body
