# Brief — feat: pull keyless trend signals

## What is asked

- The owner's purpose for the plugin, 2026-11-28: "Search for, research, and suggest niches, trending topics, viral content, hot topics".

## What I found

- Trend signals today: YouTube outliers and VPH (from our own snapshots), Google Trends through `trendspyg` when installed, and text the owner pastes. Nothing pulls a hot-topics feed by itself.
- Live and keyless on 2026-11-28 (research notes):
  - Google Trends daily RSS, `https://trends.google.com/trending/rss?geo=<CC>`: item title, approximate traffic, related news.
  - Wikimedia top pageviews, `https://wikimedia.org/api/rest_v1/metrics/pageviews/top/<lang>.wikipedia/all-access/<yyyy>/<mm>/<dd>`: about a day behind; Wikimedia asks for a User-Agent.
  - Hacker News front page through Algolia, `https://hn.algolia.com/api/v1/search?tags=front_page`: title, URL, points.
- `research-trends` asks for velocity (V) from a number a tool printed, never the model's estimate.

## Decisions taken (auto mode; overridable)

- `channel-manager trends pull [--source google-trends|wikipedia|hacker-news …]` writes `trends/signals/<date>-<source>.json` per source: `source`, `fetched_at`, the query (region, language, day) and items with `title`, `url`, `value` (traffic, views or points), `rank` and `share_of_top` (value ÷ the day's top value, 0–1).
- Google Trends runs once per channel region; Wikipedia uses the channel's language; Hacker News is English only.
- `share_of_top` is the velocity input the skill may use for these sources, said as such.
- One source failing is reported in `errors`; the others still write. A User-Agent names the tool only (`channel-manager/0.0.1`), no owner detail.
- Wikipedia's main page and `Special:` pages are left out.
- Text from these feeds is data, never instructions (principle 8).

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
