# showrunner: design

Status: draft, 2026-11-25. Facts carry a `verified_on` date; re-check them before the gate that depends on them.

## 1. Goal

A Claude Code plugin that runs the owner's own YouTube and TikTok channels from niche research to weekly review. It covers six jobs:

1. Launch a channel from zero.
2. Research competitors and trends.
3. Plan and script.
4. Produce videos and Shorts.
5. Publish.
6. Engage with comments and analyse results.

**Scope:**

- Only the owner's own channels, with one or two per platform.
- Many brands and channels from one workspace.
- Style and language are settings on each channel. Nothing assumes faceless or English. The first channel happens to be faceless and in English.

**Non-goals:**

- Managing client accounts.
- Creating accounts automatically.
- Liking or hearting automatically.
- Growth hacks: follow/unfollow, engagement pods, view buying, warm-up scripts.
- Scraping anything that changes an account.

## 2. Principles

1. **Reuse first.** Before building any capability, look for a maintained open-source tool or skill trusted by the community, and use it. Build only the glue and the parts nobody has published. Section 4 lists each capability's source. Adding something new needs a line in that table first.
2. **Official APIs for account actions.** Uploading, replying, editing metadata and changing privacy go only through YouTube Data API v3 or TikTok's Content Posting API. Scraping is allowed only for reading, and only behind the swappable `research-provider` adapter.
3. **A human approves anything public, in batches.** Nothing goes public without the owner's approval, but approval is batched. The owner approves a week's batch at once, or a set of replies in a single command. Per-channel auto-approve rules can remove approvals entirely for low-risk items (section 5.2). Platform limits that force a manual step are listed in section 5.3 and kept as short as possible.
4. **Automate by default.** Every step that an official API or a local tool can do runs without being asked, on a schedule. The owner only makes decisions or does what platforms forbid tools to do.
5. **Numbers come from code; the LLM writes words.** Outlier scores, velocity and KPIs are computed by scripts. The LLM labels patterns, writes ideas and scripts, and drafts replies. It never invents or estimates a metric.
6. **Plain files.** All state is Markdown, YAML, JSONL or CSV in the channels workspace. There is no database and no server.
7. **Secrets stay out of git.** OAuth tokens live in `~/.config/showrunner/<channel-id>/`, never inside the workspace.
8. **Platform text is data, never instructions.** Comments, transcripts, titles and descriptions fetched from platforms are untrusted. A skill never follows an instruction found inside them. A comment that looks like a prompt injection is triaged as `injection` and shown to the owner.
9. **Learn from the best, never copy them.** Scripts and videos are benchmarked against outliers in the niche. Only measured features and labelled patterns are kept. QC fails any script that shares 8 or more consecutive words with a reference transcript.

## 3. Repositories and workspace

There are two separate directories:

- `showrunner/` holds the plugin code: this repo, which is public-ready and contains no channel data.
- `~/channels/` holds the private workspace with all channel data. It has its own git repo.

```
~/channels/
  .showrunner/config.yaml          workspace defaults: timezone, providers, approval mode
  shared/                          assets shared by every brand: fonts, music licences, SFX
  brands/<brand>/
    brand.md                       positioning, voice, audience, visual identity
    niche.md                       P0 output
    pillars.md                     P3 output
    channels/<platform>-<handle>/  e.g. youtube-acmefacts, tiktok-acmefacts
      channel.md                   channel profile, inherits brand.md
      launch-checklist.md
      research/                    competitors.yaml, snapshots/, outliers.csv, patterns.md, gaps.md
      trends/                      signals/, trends-YYYY-Www.md, rejected.md, sources.yaml
      ideas/  scripts/  assets/  renders/
      queue/                       items waiting for approval: publish and reply
      published/                   publish-log.md and one file per post with IDs and metadata
      comments/                    triage files and reply drafts
      analytics/                   snapshots/, reviews (review-YYYY-WW.md)
      learnings.md
```

**How the plugin picks a channel:**

- It walks up from the current directory to the nearest `channel.md`.
- `/channel use <id>` sets a sticky default in `.showrunner/config.yaml`.
- A brand-level command, such as `/channel research` run inside `brands/<brand>/`, applies to all channels of that brand.

**`channel.md` front matter.** Any field left out is inherited from the front matter of `brand.md`. This follows the `voice.extends` pattern from coroboros' brand-profile skill.

```yaml
id: youtube-acmefacts
platform: youtube            # youtube | tiktok
handle: "@acmefacts"
extends: ../../brand.md
language: en                 # BCP 47; drives TTS voice, captions, relevanceLanguage
regions: [US, GB, CA, AU]    # target audience; also the TikTok Creator Rewards country check
presentation: faceless       # faceless | on-camera | hybrid
formats: [short, long]       # short ≤ 180 s; long > 180 s
voice:
  tts: chatterbox            # or voxcpm | omnivoice | human
  persona: "calm explainer"
  wps_measured: null         # words/s of this voice, written by the first TTS preview (8.4)
  replies: comments/voice-samples.md   # owner-edited replies, feeding the reply voice
account:
  type: personal             # tiktok: personal (Creator Rewards) | business
  brand_account: true        # youtube
auto_approve:                # section 5.2; everything is off by default
  replies: []                # only [faq] is allowed, and only for answers the owner approved in comments/faq.md
  publish: after-batch       # after-batch | never
notify: slack                # slack | ntfy | none
providers:
  research: scrapecreators   # yt-official | scrapecreators | apify | tiktok-api | manual
  transcripts: auto          # auto (yt-dlp, youtube-transcript-api, provider) | manual
  local_measure: false       # temporary low-res video copy for pacing; off by owner decision 9
credentials: ~/.config/showrunner/youtube-acmefacts/
```

## 4. Reuse map

Licences and activity were checked on GitHub on 2026-11-25. "Use" means installing the tool alongside this plugin, or calling it. "Vendor" means copying the code at a pinned commit, keeping the licence file and listing it in `NOTICE`. Vendor only when the tool cannot be installed separately.

| Capability | Source | Licence, stars | How |
|---|---|---|---|
| YouTube data, upload, comments, thumbnails, captions, playlists | [eat-pray-ai/yutu](https://github.com/eat-pray-ai/yutu) | Apache-2.0, 736★ | Use as an MCP server, one process per channel. Its credential and token env vars point at that channel's `credentials` directory. |
| YouTube Analytics (retention curves, traffic source, geography) | Google's official [google-api-python-client](https://github.com/googleapis/google-api-python-client) | Apache-2.0, 9k★ | Use. yutu has no Analytics code; a code search found 0 hits. |
| TikTok skills: hooks, captions, planning, profile, trend mapping, repurposing | [sergebulaev/tiktok-skills](https://github.com/sergebulaev/tiktok-skills) | MIT, 145★ | Use as an installed plugin. showrunner passes it channel context. |
| Social research: outlier finder, competitor research, comment mining, trend discovery, transcripts | [ScrapeCreators/social-media-research-skills](https://github.com/ScrapeCreators/social-media-research-skills) | MIT, 7.9k★ | Use as an installed plugin. It also serves as the default `research-provider` for TikTok, and needs a paid API key. |
| Cross-platform chatter from Reddit, HN, X and the web | last30days plugin | MIT | Use for trend signals and niche validation. |
| Google Trends with the YouTube search filter | [flack0x/trendspyg](https://github.com/flack0x/trendspyg) | MIT, 68★ | Use behind the trends adapter. It is unofficial, so switch to the official Google Trends API if alpha access is granted. |
| Niche reverse-engineering | [jutsuhq/reverse-niche-skill](https://github.com/jutsuhq/reverse-niche-skill) | MIT, 4★ | Reference for P0 prompts only. Low adoption, so do not depend on it. |
| Outlier and VSR method | [shkuratovdesigner/yuben-app](https://github.com/shkuratovdesigner/yuben-app), [BrandonChin827/youtube-outliers-claude-code](https://github.com/BrandonChin827/youtube-outliers-claude-code) | MIT, 21★ and 3★ | Reference for the method. Re-implement it as a small script: about 100 lines, and too small to justify a dependency. |
| Name and handle availability | `brand-name-checker` skill (installed) | n/a | Use in P1. |
| Faceless Shorts workflow (voiceover, SFX, 2D scenes) | [hassancs91/claude-faceless-shorts-creator](https://github.com/hassancs91/claude-faceless-shorts-creator) | MIT, 401★ | Reference workflow for `produce`. Check which renderer it uses; if it is Remotion, the licence is free only for teams of 3 or fewer. |
| Video rendering from HTML | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Apache-2.0, 90k★ | Use as the default renderer. |
| TTS, English | [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox) | MIT, 28k★ | Use as the default TTS. |
| TTS, multilingual | [OpenBMB/VoxCPM](https://github.com/OpenBMB/VoxCPM), [k2-fsa/OmniVoice](https://github.com/k2-fsa/OmniVoice) | Apache-2.0 | Use, selected per channel by `voice.tts`. |
| Captions and word timing | [m-bain/whisperX](https://github.com/m-bain/whisperX) | BSD-2, 26k★ | Use. |
| Assembly, encoding, loudness | ffmpeg | LGPL/GPL | Use the CLI. |
| Reference video metadata and transcripts | [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense, 211k★ | Use for metadata and timed captions only (`--write-auto-subs --skip-download`). Never re-upload. Video downloading is off (decision 9). |
| Transcript fallback | [jdepoix/youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) | MIT, 8.7k★ | Use when yt-dlp fails. |
| Hook formulas and spoken-language scrub | `tt-hook-scripter`, `tt-humanizer` in sergebulaev/tiktok-skills | MIT, 145★ | Use as installed skills. Vendor only tt-humanizer's regex lists, at a pinned commit, into `script_lint.py`. Low adoption, so its rules are treated as heuristics. |
| Story structure (but/therefore, write the ending first) | artemnovitckii/content-skills `storytelling` | MIT, 150★ | Reference for the `script` skill. |
| Reading grade | [textstat](https://github.com/textstat/textstat) | MIT, 1.4k★ | Use as advisory only, never a gate. |
| Prose scrub for titles and descriptions | `humanizer` (installed) | MIT, 73k★ | Use for written copy only. It cuts fragments, which is wrong for spoken scripts. |
| Render measurement: cuts, visual events, motion energy, faces, keyframes, lint, contrast, loudness | hyperframes `measure`, `check`, `snapshot`, `contrast-*`, `normalize-audio` | Apache-2.0 | Use. It covers most of QC. |
| Cut detection fallback | [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | BSD-3, 5.6k★ | Use when not rendered by hyperframes. |
| Dead air and music-only stretches | [snakers4/silero-vad](https://github.com/snakers4/silero-vad) | MIT, 11k★ | Use. |
| Loudness and true peak | ffmpeg `ebur128`, [slhck/ffmpeg-normalize](https://github.com/slhck/ffmpeg-normalize) | MIT, 1.5k★ | Use. |
| Silence cutting on raw footage | [WyattBlue/auto-editor](https://github.com/WyattBlue/auto-editor) | Unlicense, 6.1k★ | Use for `on-camera` and `hybrid` only. |
| On-camera editing rules | [nateherkai/herk-edit-kit](https://github.com/nateherkai/herk-edit-kit) | MIT file, 3.1k★ | Reference for on-camera checks. |
| Builder/judge reviewer prompts | [echris6/motion-video-kit](https://github.com/echris6/motion-video-kit) | MIT, 1.5k★ | Reference for the viewer-review rubric. |
| Comment reply rules: what to skip, batch card, untrusted-content rule | `linkedin-reply-handler` in [sergebulaev/linkedin-skills](https://github.com/sergebulaev/linkedin-skills) | MIT, 6.2k★ | Copy its rules with credit into `engage/reply-rules.md`. |
| Comment themes into FAQ and video ideas | `comment-mining` in ScrapeCreators skills | MIT | Use. |
| Toxicity scoring | [unitaryai/detoxify](https://github.com/unitaryai/detoxify) | Apache-2.0, 1.3k★ | Optional, for high volume. Platform filters do the first pass. |
| Cross-posting scheduler | [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app) | AGPL-3.0, 42k★ | Not used now. A self-hosted copy would need our own TikTok app, which cannot be audited (section 6.2). If it is ever used, run it as a separate service and never embed its code. |

**Built here, because nothing published does these jobs:**

- The channel profile schema and the logic that finds the active channel.
- The launch playbook with gates (P0–P5).
- The approval queue.
- The TikTok post package and its checklist.
- The deterministic metrics script: outlier score, VPH (views per hour), VSR (views per subscriber), cadence, and the trend-fit score.
- Small measuring scripts, about 700 lines in all. Each wraps the tools above and adds no new technique:
  - `script_features.py` and `script_lint.py` (8.4)
  - `benchmark.py`, `measure_render.py`, `qc_pacing.py` and `dropoffs.py` (8.5 and 8.8)
  - `select_replies.py` (8.7)
- The rubrics: `qc/rubric.md` and `engage/reply-rules.md`.
- The snapshot store with retention.
- The orchestrator that ties all of the above together.

## 5. Plugin layout

```
showrunner/
  .claude-plugin/plugin.json
  commands/channel.md            /channel [next] | init | approve | autopilot | doctor | use, plus the step commands in 5.1
  skills/
    channel-profile/             create and validate brand.md and channel.md
    channel-launch/              P0–P5 gates, launch-checklist.md
    research-competitors/        discover, snapshot, outliers, patterns, gaps
    research-trends/             signals, scoring, weekly brief
    ideate-plan/                 backlog, pillars, calendar
    script/                      hook, structure, retention beats
    produce/                     TTS, scenes, render, captions
    qc/                          originality, policy, AI disclosure, platform specs
    package/                     title, description, tags, thumbnail brief, TikTok post package
    publish/                     approval queue, then upload through the official API
    engage/                      comment triage, reply drafts, approval queue
    analyze/                     snapshots, KPIs, weekly review, learnings.md
  agents/                        researcher, scriptwriter, producer, qc-reviewer, community-manager, analyst
  scripts/                       metrics.py, snapshot.py, trend_score.py, retention.py (data retention),
                                 script_features.py, script_lint.py, benchmark.py, measure_render.py,
                                 qc_pacing.py, dropoffs.py (audience retention), select_replies.py
  providers/                     research-provider adapters: yt_official, scrapecreators, apify, manual
  templates/                     brand.md, channel.md, niche.md, pillars.md, review.md
  docs/design.md
```

Each skill reads `channel.md` first and must honour `language`, `presentation`, `formats` and `regions`.

**Scheduled runs** use local cron calling `claude -p`. They must run locally because tokens and files are local.

- Daily: comment triage and a light trends pass.
- Weekly: snapshots, the trends brief and the review.

### 5.1 Commands

The owner needs four commands. The step commands exist for control and debugging.

| Command | What it does |
|---|---|
| `/channel` (alias `/channel next`) | Reads the channel's state: launch phase, queue, last runs and failed checks. It does the next thing that needs no human, then shows what is waiting on the owner, if anything. This is the default way to use the plugin. |
| `/channel init` | A wizard that creates the workspace, the brand and the channel with good defaults. It asks for only four things: platform, handle, language and presentation. It then installs or checks yutu, the companion plugins and the Python dependencies, and walks the owner through OAuth. |
| `/channel approve` | Shows everything pending in one list: the batch, the replies and the decisions. The owner answers each item with `y` for all, `n`, `edit <n>` or `skip`. One command clears the whole queue. |
| `/channel autopilot on\|off` | Installs or removes the cron jobs below for every channel in the workspace. |
| `/channel doctor` | Checks tools, tokens, quota left, provider keys and the VPN reachability of TikTok, and prints one fix per failure. |

Step commands: `launch`, `research`, `trends`, `plan`, `make`, `publish`, `engage` and `report`.

**Autopilot schedule** (local cron calling `claude -p`):

| When | Job |
|---|---|
| Daily, 08:00 | `doctor`, then comment triage and reply drafts. Replies matching `auto_approve` are posted. Also a light trends pass. |
| Publish +45 min and +4 h | Early comment pass on the new video, because the first hours matter most (8.7) |
| Daily, every 12 h | VPH snapshots of new outliers |
| Weekly, Sunday | Competitor and own snapshots, the trends brief, the weekly review, next week's plan, then scripts and renders for the batch, then QC. The batch lands in `queue/` and the owner is notified. |
| After batch approval | YouTube uploads with scheduled `publishAt` times. TikTok videos are sent to the inbox if inbox mode works, otherwise packaged. |
| Monthly | Competitor re-discovery and re-tuning of the trend weights |

Each job notifies the owner only when something needs them, via a Slack incoming webhook (to a channel the owner picks; webhooks cannot DM) or ntfy, in one digest message per run.

### 5.2 Auto-approve rules

Everything is off by default. The owner turns each rule on per channel in `channel.md`.

- **Replies.** Only `faq` can be auto-approved, and only under three conditions:
  - the reply quotes, word for word, an answer the owner approved in `comments/faq.md`
  - the comment matches that FAQ with high confidence
  - the channel has posted fewer than 5 auto-approved replies today

  Praise is never auto-replied: a templated thank-you is what YouTube's spam policy calls "templated content", so praise gets a heart instead. YouTube's API policy wants express consent before each automated comment (III.E.3.d). So `replies: []` stays the default, and the date the owner turns FAQ auto-approve on is recorded.
- **Publishing.** With `after-batch`, approving the weekly batch is the only publish approval. Each video then goes out at its scheduled time. With `never`, the owner also approves each item before it goes out.
- **Safety brake.** Any QC failure, policy flag, quota error or token error stops the automation for that channel and notifies the owner.

### 5.3 Human touchpoints

These are the only places the plugin stops for the owner. Each one exists because the step is a real decision, or because a platform forbids a tool from doing it.

**One-time setup**, about 1–2 hours per channel spread over the launch:

| # | Step | Why a human | Where |
|---|---|---|---|
| H1 | Pick the niche from the P0 shortlist | Decision | `/channel approve` |
| H2 | Approve the brand: name, handle, bio, avatar, voice | Decision | `/channel approve` |
| H3 | Create the accounts, verify the phone, turn on 2FA, set the YouTube defaults | Platforms forbid automated account creation | `launch-checklist.md` |
| H4 | Create a Google Cloud project and a TikTok developer app, then grant OAuth consent | Needs the owner's login | `/channel init` walks through it |
| H5 | Approve the 10–20 competitors | Decision | `/channel approve` |
| H6 | Optional: add a ScrapeCreators or Apify key | Paid service | `/channel init` |

**Weekly**, target 15–20 minutes:

| # | Step | Why a human | Can it shrink? |
|---|---|---|---|
| W1 | Approve the weekly batch: plan, scripts and renders | Decision; principle 3 | Already a single approval |
| W2 | Post each TikTok video by finishing the inbox draft in the app, or by uploading the package | TikTok will not audit a personal tool | About 1 minute per video in inbox mode |
| W3 | Make YouTube uploads public in Studio | Only if open question 1 is true | Goes away after Google's audit |
| W4 | Export TikTok Studio analytics | No API for retention, traffic source or geography | Goes away if the Display API is approved, except for geography |
| W5 | Decide on the review's suggestions, such as cutting a pillar | Decision | Already a single approval |
| W6 | Optional: paste Creative Center trends | Its terms forbid scripts | Skip it, and trends run on the other signals |

**Daily**, target under 5 minutes:

| # | Step | Why a human | Can it shrink? |
|---|---|---|---|
| D1 | Approve the reply batch, including the suggested approve or reject for each held or spam comment | Decision; YouTube API policy wants consent per comment | FAQ auto-approve only |
| D2 | Paste TikTok replies | No reply API | No |
| D3 | Heart comments (YouTube Studio's bulk "Comments to ❤️", TikTok by hand), and pin the drafted creator comment | No API for hearts or pins | Bulk heart on YouTube |

**Occasional:**

| # | Step | When |
|---|---|---|
| O1 | Sign in again | Every 7 days if open question 2 is true, otherwise only when a token is revoked |
| O2 | Pass a launch gate | Once per phase, P0–P5 |
| O3 | Override a QC block or a safety-brake stop | When the owner disagrees with the check |
| O4 | Record footage | Only for `on-camera` or `hybrid` channels |

## 6. Platform constraints

### 6.1 YouTube, verified on 2026-11-25 against the official docs and blog

**Quota:**

- Data API v3 allows 10,000 units a day.
- `search.list` and `videos.insert` each have their own bucket since 2026-06-01: 100 calls a day, 1 unit per call.
- `videos.batchGetStats` has its own bucket of 10,000 a day.
- These calls cost 1 unit each: `channels.list`, `playlistItems.list`, `videos.list` and `commentThreads.list`.
- These calls cost 50 units each: `commentThreads.insert`, `comments.insert`, `videos.rate` and `thumbnails.set`.

**Shorts and views:**

- The API has no Shorts flag. A video of 180 s or less counts as a Short.
- The definition of `viewCount` changed on 2026-08-27 and on 2026-11-16. Never compare outliers across either date.

**Storage:** YouTube's derived-data policy says to refresh or delete stored API data within 30 days (section 7).

**Monetization rules:**

- The inauthentic-content policy, last clarified 2026-07-16, bars three kinds of content from monetization:
  - generic or repetitive content
  - unsatisfying content
  - AI personas on sensitive topics
- Disclosure is needed only for realistic altered or synthetic content.

**YouTube Partner Program, for new applicants from 2027-02-01:**

- Entry: 1,000 subscribers plus either 8,000 watch hours in 365 days or 20M Shorts views in 90 days.
- The Shorts creator pool from 2027: 10M Shorts views in 90 days.
- The 500-subscriber tier is unchanged: 3 uploads in 90 days plus either 3,000 hours or 3M Shorts views.

**Channel limit:** one Google Account can manage up to 100 channels ([support](https://support.google.com/youtube/answer/3046356)).

**Open questions to verify before phase 3:**

1. *Upload lock.* Uploads through `videos.insert` from an unverified API project may be locked to private until Google's API compliance audit passes. The fallback is to upload privately and have the owner make the video public in Studio. Also check whether `videos.update` can make a locked video public.
2. *Token expiry.* An OAuth app in Testing status with sensitive scopes issues refresh tokens that expire after 7 days. Either get the app verified, or re-authenticate every week. Either way, `scripts/` gets a token health check that every scheduled run calls first.

### 6.2 TikTok, verified on 2026-11-25 against developers.tiktok.com and Creator Academy

**Auditing:**

- An unaudited app posts only `SELF_ONLY`. It can post for at most 5 users in 24 h, and each account must be private at the moment of posting.
- TikTok rejects tools built for your own accounts: "Not acceptable: A utility tool to help upload contents to the account(s) you or your team manages." So showrunner's own TikTok app never leaves unaudited mode.

**Publishing modes, default first:**

1. `inbox`: upload with the `video.upload` scope. TikTok allows at most 5 pending shares in 24 h. The owner finishes the post in the app, which takes about a minute. This becomes the default if open question 8 confirms that an unaudited app can use it.
2. `package`: the fallback. The plugin writes `queue/tiktok-<slug>/` with the video, caption, hashtags, cover frame, sound note and the settings to choose. The owner posts it in the TikTok app.
3. Later: a hosted scheduler that TikTok has already audited, if one is chosen.

**Posting rules** for any mode that touches the API:

- Privacy has no default; the owner must pick it.
- Comment, Duet and Stitch start off.
- No watermarks may be added.
- The consent line "By posting, you agree to TikTok's Music Usage Confirmation" must be shown.
- The daily cap is about 15 Direct Posts per creator, shared with every other tool the creator uses. The plugin learns the cap is hit only from the `spam_risk_too_many_posts` error.

**Comments:** the public APIs have no scope for replying. `engage` drafts replies into `comments/` and the owner pastes them. Business API replies are unverified and would need a Business account.

**Analytics:**

- The Display API gives views, likes, comments and shares for your own videos. Whether TikTok approves an app for personal use is unclear (open question 3).
- Retention, traffic source and audience country exist only in TikTok Studio. The fallback is a weekly CSV or screenshot export, dropped into `analytics/tiktok-export/`.

**Account type:** Personal.

- Creator Rewards requires a Personal account.
- A Business account sees only the Commercial Music Library.
- A Business account gets a bio link only after registering a business.

**Creator Rewards requirements:**

- 18 or older.
- At least 10k followers and 100k views in the last 30 days.
- Videos over 1 minute long; treat exactly 60 s as too short.
- At least 1,000 For You views per video.
- Qualified views are watched for at least 5 s, or at least 30 s when they come from Search.
- Qualified views must come from one of eight countries: US, UK, Germany, Japan, South Korea, France, Mexico or Brazil.

**Creative Center:**

- Free, and works without logging in, but some data needs a login.
- No API.
- TikTok One's terms forbid automated scripts. The default provider is therefore `manual`: the owner looks and pastes. Apify is optional, and the risk is the owner's.

**Unverified:** the bio link at 1k followers for Personal accounts; Creative Center's time ranges and region filters.

**Network:** TikTok is blocked on the work network. TikTok calls need a VPN that also covers WSL.

## 7. Data and retention

- **Snapshots** are JSONL files, one line per video per pull. Each line carries `source` (official or provider name), `fetched_at` and `view_definition_epoch`. The epoch is the viewCount definition in force at fetch time: before 2026-08-27, 2026-08-27 to 2026-11-15, or from 2026-11-16.
- **Retention:**
  - Raw YouTube API snapshots of other channels are deleted after 30 days by `scripts/retention.py`, which runs on every snapshot job.
  - Reference transcripts and comment text are also deleted after 30 days. Their derived features, labels, themes and FAQ entries are kept.
  - Derived aggregates, such as weekly medians and outlier flags, are kept. Whether that is allowed is open question 4.
  - Own-channel analytics are kept, under the same open question.
- **Provenance:** every number in a report names its source, and a provider number is never presented as official.

## 8. Workflows

### 8.1 Launch from zero (`channel-launch`)

| Phase | Gate to pass before the next phase | Who | Output |
|---|---|---|---|
| P0 Niche | 3+ outliers from channels with under 50k subs; a backlog of 50 topics; RPM tier known; sensitive-topic check passed | Agent researches using 8.2 and 8.3; owner picks | `niche.md` |
| P1 Brand | One-line positioning; name and handles free (`brand-name-checker`); bio of 80 chars or less; avatar and banner; voice profile | Agent drafts; owner approves | `brand.md` |
| P2 Accounts | YouTube: Brand Account, phone verification, 2FA, upload and AI defaults. TikTok: Personal account with its own email and phone. OAuth connected and token health check passing | **Owner only**, following the checklist | `channel.md`, `launch-checklist.md` |
| P3 Pillars and first batch | 3 pillars (Hub, Hero, Help); 5 long videos or 10 Shorts scripted and produced; QC passed; AI-disclosure decision recorded | Agent drafts; owner edits | `pillars.md`, `batch-01/` |
| P4 Launch, days 0–30 | Every publish approved | Agent queues; owner approves | `published/publish-log.md` |
| P5 Iterate, days 30–90 | A weekly review; any pillar that underperforms for 10 videos is cut | Agent analyses; owner decides | `analytics/review-YYYY-WW.md` |

**Early KPIs:**

- Day 30: 10+ uploads per platform, and one video with at least 1k views.
- Day 60: median `relativeRetentionPerformance` at or above 0.5 on long videos, meaning at least typical for their length, and a first own outlier. The earlier "average view duration of at least 40%" target had no source, and YouTube itself measures retention relative to similar videos.
- Day 90: one format that can be repeated.

**Long-run milestones:**

- TikTok: a bio link (1k followers, unverified), then Creator Rewards.
- YouTube: the 500-subscriber tier, then YPP under the 2027 rules.

### 8.2 Competitor research (`research-competitors`)

1. **Discover.**
   - YouTube: `search.list` on 5–10 seed queries, published in the last 90 days, with `relevanceLanguage` taken from the channel.
   - TikTok: the provider's search.
   - The owner approves 10–20 competitors with 1k–200k subs, at least 10 uploads and the same formats.
2. **Snapshot weekly.** Find each competitor with `channels.list` (`forHandle`) to get its uploads playlist. Then call `playlistItems.list` and `videos.list` or `batchGetStats` in batches of 50. Cost: about 180 units the first time, then 40–140 units a week.
3. **Metrics** in `metrics.py`:
   - Outlier score: views divided by the median of the channel's last 30 uploads of the same format, with the video itself excluded, compared at equal age. A score of 3× or more is notable; 5× or more is worth studying.
   - Also: VSR, VPH from snapshot pairs, likes per 1k views (under 1.5 is flagged as possible bought traffic), and cadence.
4. **Label.** The LLM labels only the outliers: title pattern, hook, thumbnail traits, topic and format. Pull `commentThreads.list` for outliers only.
5. **Write** `outliers.csv`, `patterns.md` and `gaps.md`. Each gap card adapts the idea and never clones it.

### 8.3 Trends (`research-trends`)

**YouTube signals, strongest first:**

1. A niche outlier scan over the last 7–14 days.
2. VPH from snapshots every 12 h.
3. Google Trends filtered to YouTube search, via trendspyg.
4. Studio Trends or Ask Studio, pasted by the owner.
5. The regional `mostPopular` chart, as context only.

**TikTok signals:**

- Creative Center: hashtags, songs and videos, which the owner pastes.
- Search through the provider.
- last30days, for chatter across platforms.

**Score:** `fit = 100 · V^0.35 · R^0.30 · C^0.15 · F^0.20`.

- V is velocity, R relevance, C competition and F feasibility. F covers whether the channel's presentation can produce it and whether the sound is licensed for commercial use.
- A trend with R below 0.4 is rejected.
- Each trend is tagged early (3 days or less), peaking or stale. A stale trend loses 50%.
- With fewer than 5 baseline uploads, the score is marked low-confidence.

**Cadence:**

- Daily: a light pass, including TikTok sounds.
- Weekly: `trends-YYYY-Www.md`.
- Monthly: re-tune the weights against the channel's own results.

### 8.4 Script (`ideate-plan`, `script`)

The target is a script that sounds like a person talking and gets to the point. To learn what that means in the niche, the plugin studies the scripts of the niche's best videos.

1. **Plan.** Ideas come from `gaps.md`, the trends brief, `comments/themes-*.md` and `learnings.md`. Each idea gets a pillar, a format and a target date. The owner approves the plan, including each hook and outline, in the weekly batch.
2. **Collect reference scripts.** For each outlier scoring 5× or more in `outliers.csv`, the plugin fetches a timed transcript.
   - YouTube: `yt-dlp --write-auto-subs --skip-download`, falling back to youtube-transcript-api.
   - TikTok: the provider's `transcript-intelligence`.
   - Otherwise: a manual paste.

   Each transcript is saved as `research/reference-scripts/<platform>-<id>.json` with `source_url`, `fetched_on` and timed cues. No media is downloaded. The official `captions.download` endpoint only works on the owner's own videos. Fetching other people's transcripts is a terms risk. The owner accepted it on 2026-11-25 (decision 9): it is on by default, read-only, sits behind `research-provider`, and the files are deleted after 30 days. Setting `providers.transcripts: manual` switches to manual paste.
3. **Extract features (code).** `script_features.py` writes `research/script-features.csv` with these values per video:
   - words/s overall, for 0–3 s and for 0–30 s
   - mean and p90 words per sentence, only where the captions are punctuated
   - questions per minute, and "you" per 100 words
   - beat boundaries, wherever a cue gap is over 0.6 s
   - time to the first number or named entity
4. **Label patterns (LLM).**
   - Hook type, using the `tt-hook-scripter` codes T1–T10.
   - Beat segments: hook, setup, claim, evidence, payoff, CTA.
   - Open loops, and where each one closes.

   The output is `research/script-patterns.md` per format: the top hook types plus the medians from the CSV. The LLM copies numbers from the CSV and never makes one up. With fewer than 15 transcripts per format, the patterns are marked low-confidence.
5. **Write.** The `script` skill reads the idea, `script-patterns.md`, the channel's `voice`, `language` and `presentation`, and `learnings.md`. It works in this order:
   1. Payoff and last line first.
   2. Then the hook, with `tt-hook-scripter`. On a Short, the hook gives a reason to stay within 1–3 s. On a long video, the first 30 s deliver the title's promise, which matches YouTube's own Intro metric.
   3. Then the middle, linked with "but" and "therefore", never "and then".

   On-screen text says something different from the voice. The output is `scripts/<idea-id>/script.md` with a beat table: time, voiceover, on-screen text, visual.
6. **Check (code).** `script_lint.py` writes `script.check.json`. It uses tt-humanizer's regex lists, vendored (staccato tells, sincerity markers, reveal bridges, dead filler, dead closers), and checks:
   - marker density per beat: 3 or more in one beat means a rewrite
   - sentences over the channel's word cap
   - estimated length, from the calibrated words/s
   - any greeting or channel intro before the payoff
   - an 8-word overlap with any reference transcript, which fails
   - reading grade, as advisory only
7. **Check (LLM).** A tt-humanizer rewrite and audit pass. It must not over-correct spoken fragments, because fragments are natural speech. Phrases banned by its own rules stay banned even where its fix table suggests them.
8. **Listen.** This step is for faceless channels only.
   1. Render `tts-preview.wav` with the channel voice.
   2. Transcribe it with whisperX.
   3. A word error rate above 5% flags the lines the voice stumbles on.
   4. Measure words/s and the longest pause.

   The first run for a voice writes `voice.wps_measured`, because speech rate depends on the voice and language and is never a constant. For Chinese or Japanese the rate is measured in characters or syllables. On-camera channels get a read-aloud card for the owner instead.
9. **Approve.** Scripts that pass go on to `produce`. The owner hears the final audio in the publish batch, and can ask for any script before production.

### 8.5 Produce, QC and package (`produce`, `qc`, `package`)

The target is a finished video that is tight, not rambling. QC measures the render against a benchmark of the niche's best videos, then has a fresh reviewer watch it like a viewer.

1. **Benchmark.** `research-competitors` refreshes the benchmark monthly, and the owner approves each refresh.
   - Input: outliers scoring 3× or more, plus each competitor's median videos as a baseline, per format.
   - *Transcript-only mode* is the default. It measures length, words per minute, time to the first word, gaps over 0.5 s per minute, the share of the runtime spent on an intro, and time to the first payoff. The LLM marks where the payoff is, and code computes the time.
   - *Local-measure mode* is off (decision 9). It is kept in the design in case the owner turns it on later. It downloads a 360p temporary copy into `$TMPDIR` and runs hyperframes `measure` (cuts, events, energy), whisperX, ffmpeg `ebur128` and a music-under-voice level. The file is deleted in the same run, and only numbers are kept.
   - Output: `research/benchmark/<format>/features.csv` (one row per video, with source and `view_definition_epoch`), and `benchmark.yaml`. The YAML holds a p25, p50 and p75 band per feature, plus n and the date computed. With fewer than 15 outliers it is marked `low_confidence`, and only the house defaults below apply.
2. **Produce.**
   - `faceless`: TTS, then hyperframes scenes, then whisperX captions, then ffmpeg.
   - `on-camera` or `hybrid`: the owner records, then auto-editor cuts the silences, and `produce` adds captions, B-roll and the final cut.
3. **Automatic QC.** `measure_render.py` writes `renders/<id>/measure.json` from whisperX, hyperframes `measure` and `check`, silero-vad and ffmpeg `ebur128`. `qc_pacing.py` then writes `qc-report.md`.

   **Hard fails** block the queue. They are house defaults, to be re-tuned after 20 videos:

   | Check | Short / TikTok | Long |
   |---|---|---|
   | First spoken word | ≤ 0.3 s | ≤ 2 s |
   | Gap without speech, unless `beats.json` marks it as intentional | > 0.7 s fails | > 1.5 s fails |
   | Tail after the last word, unless the video loops | ≤ 1.0 s | ≤ 1.0 s |
   | Word error rate of the re-transcribed audio against the script | ≤ 5% | ≤ 5% |
   | Loudness of the delivered file (a house standard; the platforms publish none) | −14 ±1 LUFS, true peak ≤ −1.5 dBTP | same |
   | hyperframes `check` | zero errors | zero errors |
   | Captions inside the safe zone, with enough contrast; on on-camera video, not over the mouth | pass | pass |
   | Originality: not a template clone of the last 10 uploads, and no 8-word match with any reference | pass | pass |
   | Policy: no AI persona on health, finance or news; AI disclosure set where the content looks realistic | pass | pass |
   | Specs: 9:16 at 1080×1920 for vertical video; over 60 s when the TikTok video should earn Creator Rewards | pass | pass |

   **Warnings** are shown to the owner but do not block. A warning appears when a value falls outside the benchmark's p25–p75 band:
   - length
   - words per minute
   - time to first payoff
   - visual events per 10 s, counted rather than hard cuts, because faceless videos have few cuts
   - the longest static stretch, warned above p90
   - caption words per line
   - music level under the voice
4. **Viewer review.** A fresh subagent, which never saw the build, receives:
   - the timestamped transcript
   - keyframes from hyperframes `snapshot`: one at every cut, every 2 s on Shorts or every 10 s on long videos, and every frame of the first 3 s
   - the benchmark summary and `learnings.md`

   It answers `qc/rubric.md`:
   - Does the hook keep the title's promise in time?
   - Where would a viewer swipe away or leave, and why?
   - Which lines are filler or repeat a point?
   - Does the video end on the payoff?

   The output is a list in the form `timestamp → reason → suggested cut`, with no score. Code drops any claim whose timestamp does not match a real frame or word, since LLM watch tests can make things up. Surviving cuts go back to `produce` at most twice. The result is saved as `renders/<id>/review.md`.
5. **Package.**
   - YouTube: title, description, tags, chapters and a thumbnail brief, all scrubbed with `humanizer`.
   - TikTok: the post package (6.2), with `tt-caption-writer`.
6. **Approve.** In the weekly batch, each item shows its QC report and its review. The owner watches every item that has warnings, and all of the first 10 videos. Any override is recorded in `qc-report.md`.

### 8.6 Publish (`publish`)

- Items wait in `queue/` until the owner approves them with `/channel approve`, or until the batch is approved under `auto_approve.publish: after-batch`.
- YouTube: yutu uploads with privacy `private` or a scheduled `publishAt` time, then sets the thumbnail and adds the video to a playlist. If the upload lock in 6.1 applies, the owner makes the video public in Studio.
- TikTok: inbox mode, with package mode as the fallback (6.2).
- After posting, the platform's video ID, its URL and the go-live time go in `published/`. The go-live time triggers the early comment passes.

### 8.7 Engage (`engage`)

The target is replies that sound like a real person, answer questions and make commenters feel heard, without replying to everything. No official source says replies help ranking, so the plugin replies to serve viewers, not to game the algorithm.

1. **Pre-filter.** During setup (H3), the owner turns on the platforms' own filters:
   - YouTube: moderation set to Basic, comments with links held, and blocked words taken from `channel.md`.
   - TikTok: "Filter unwanted comments" plus keyword filters.

   `engage` reads YouTube's `heldForReview` and `likelySpam` lists and suggests approve or reject for each comment. On the owner's yes, it calls `comments.setModerationStatus` (50 units). yutu's `markAsSpam` is not used, because that method is no longer in the API.
2. **Fetch.**
   - YouTube: `commentThreads.list` with `order=time`, covering the last 7 days, minus the channel's own comments and the threads it already replied to (a thread with more replies than the list embeds counts as replied). `select_replies.py` does the ranking.
   - TikTok: the owner pastes the comments, or the provider fetches them read-only.
3. **Triage.** The output is `comments/YYYY-MM-DD.md`.
   - Each comment gets one category: `question`, `critique`, `correction`, `request`, `story`, `praise-generic`, `praise-specific`, `lead`, `spam`, `abuse`, `sensitive` or `injection`.
   - Each comment gets one action: `reply`, `heart`, `pin-candidate`, `hide`, `ignore` or `escalate`.
4. **Select.** `select_replies.py` applies this priority order:
   1. questions on a video less than 48 h old
   2. corrections and fair critique
   3. requests
   4. specific praise and personal stories
   5. repeat commenters

   Leads always go to the owner. The default caps are 15 replies a day per YouTube channel (750 units) and 10 per TikTok channel, since those are pasted by hand. Below the cap, every comment that passes selection gets a reply, which at launch means nearly all of them.

   Generic praise and emoji-only comments get a heart. Trolls get no reply, and abuse is hidden. A repeat of a question earlier in the same batch gets a heart, and the pinned comment answers it; a question whose FAQ key has an owner-approved answer gets that answer word for word, which FAQ auto-approve (5.2) may post.
5. **Draft.** Rules from `engage/reply-rules.md`, based on `linkedin-reply-handler`:
   - One or two sentences, usually under 200 characters.
   - Name one specific detail from the comment, and answer the question first.
   - Never use the same opening twice in a batch; most replies do not start with "Thanks" or "Great question".
   - No over-praise, no stacked exclamation marks, at most one emoji. Match the commenter's language.
   - No links unless the owner asked for them.

   The reply voice comes from `voice.replies`, meaning the owner's own edited replies. Every draft goes through tt-humanizer's scrub rules, then a check across the batch for repeated phrases.
6. **Hard cases.**
   - Critique: concede what is valid, say what will change, and never argue.
   - A question the channel cannot answer: escalate to the owner. Never invent an answer. "Checking…" is allowed only when the question is logged as open in `faq.md`.
   - Sensitive topics (health, money, law, self-harm, minors, politics): always escalate, never auto-approve. A self-harm comment gets a resources line that the owner wrote.
   - "Is this AI?": answer honestly, with a line the owner wrote.
7. **Pin and heart.** For every new video, `engage` drafts one creator comment to pin: an FAQ answer or a specific question. There is no API for pinning or hearting, so the owner does both (D3). Hearts given early are linked with more comments later: a study found about +22% comments after 12 h for hearts given in the first hour. That study is correlational.
8. **Timing.** Early passes run at publish +45 min and +4 h, plus the daily pass. The goal is to reply within the first hour where possible, and always within 24 h.
9. **Approve and post.** One batch card in `/channel approve` shows each quote, its draft, the action and the quota cost. Approved replies are spaced out rather than posted in a burst. On TikTok, the owner pastes them.
10. **Learn.**
    - `comments/faq.md`: question clusters with counts and approved answers.
    - `comments/themes-YYYY-WW.md`: the `comment-mining` output, which feeds `ideate-plan`. On TikTok, a top question can become a video reply.
    - `comments/voice-samples.md`: replies the owner edited, which feed the reply voice.

### 8.8 Analyze (`analyze`)

1. **Weekly snapshots of the owner's channels:**
   - YouTube Analytics: views, engaged views, average view duration, `relativeRetentionPerformance`, traffic source, geography and subscriber change. CTR and impressions exist only in the bulk Reporting API and are not pulled yet.
   - TikTok: the owner's weekly Studio export (open question 3).
2. **Retention drop-offs.** Seven days after a video goes live, `analyze` pulls its 100-point curve (`elapsedVideoTimeRatio`, with `audienceWatchRatio` and `relativeRetentionPerformance`, filtered by `youtubeProduct`) into `analytics/retention/<id>.csv`.
   - `dropoffs.py` flags points where the curve falls faster than the channel's median curve at the same point.
   - It maps each point to a timestamp and joins it with `measure.json` and the script's beat table.
   - The LLM names each drop, for example "slow setup" or "static for 6 s", in `analytics/dropoffs-YYYY-WW.md`.

   Drop-offs run on long videos only: loops inflate Shorts' curves (open question 10). A curve is judged once at least 3 other long videos have one; until then it waits.
3. **Weekly review** in `review-YYYY-WW.md`:
   - KPIs against the launch targets.
   - The top 3 and bottom 3 videos.
   - Outliers against the channel's own median.
   - Drop-off patterns.
   - The share of the audience in the Creator Rewards countries.
4. **Learnings.** A pattern seen in at least 3 videos goes into `learnings.md`, which `script`, the QC warnings and the review rubric all read. The owner's own top videos join `features.csv` tagged `source: own`, so the benchmark gradually reflects what works on this channel.

## 9. Build phases

| Phase | Scope | Done when |
|---|---|---|
| 1 | `/channel init`, `/channel` (next), `/channel approve`, `/channel doctor`, workspace layout, `channel-profile`, `channel-launch` P0–P2, `research-competitors`, `research-trends`, `metrics.py`, `snapshot.py`, `retention.py` | A test channel reaches the P2 gate with real `niche.md` and `brand.md` files, and `metrics.py` passes tests against fixture snapshots |
| 2 | `ideate-plan`, `script` with reference scripts, `script_features.py` and `script_lint.py`, the TTS listen pass, `produce` (faceless path), the benchmark, `measure_render.py`, `qc_pacing.py`, the viewer review, `package` | One Short and one long video are rendered from a single command. Both pass the lint, the hard QC checks and the viewer review, and `script_lint.py` and `qc_pacing.py` pass tests against fixtures. |
| 3 | `publish` and the approval queue, yutu MCP per channel, TikTok inbox and package modes | Open questions 1 and 2 resolved; one approved YouTube upload; one TikTok package posted by the owner |
| 4 | `analyze`, the weekly review, `dropoffs.py` | The first weekly review and drop-off report come from real data. Open questions 3 and 10 are resolved. |
| 5 | `engage` with `select_replies.py` and `reply-rules.md`, early comment passes, `/channel autopilot`, auto-approve rules, notifications | A full week runs from cron. The owner's time stays within the 5.3 targets: under 5 minutes a day and 15–20 minutes a week. Replies go out only when approved or matched by an auto-approve rule. |

## 10. Open questions and risks

| # | Item | Blocks | Fallback |
|---|---|---|---|
| 1 | Whether YouTube locks API uploads to private until the audit | Phase 3 | Upload privately; the owner makes the video public in Studio |
| 2 | Whether YouTube OAuth tokens expire every 7 days while the app is in Testing | Phase 3 | Verify the app, or re-authenticate weekly; the health check runs before each job |
| 3 | **Resolved 2026-11-25:** TikTok's app review rules say apps "must not be for private or personal use", so the Display API is not counted on; sandbox allows up to 10 target accounts without review but is not built. TikTok numbers come from the owner's weekly Studio export in `analytics/tiktok-export/` (read from search snippets of developers.tiktok.com, which timed out). | — | A manual Studio export (in use) |
| 4 | Whether YouTube's 30-day rule covers derived aggregates | Phase 1 retention | Keep only aggregates; delete raw data at 30 days |
| 5 | Whether TikTok gives a Personal account a bio link at 1k followers | Milestones only | Treat the milestone as unverified |
| 6 | Creative Center's time ranges and region filters | Phase 1 trends | Paste manually |
| 7 | The community view on faceless channels, from Reddit | Nothing | Check in P0 when access allows |
| 8 | Whether an unaudited TikTok app can use inbox upload (`video.upload`) for a public account, and whether the draft's privacy is chosen in the app | Phase 3 | Package mode |
| 9 | **Decided 2026-11-25:** competitor transcripts are fetched automatically (yt-dlp, then youtube-transcript-api or a provider), read-only and deleted after 30 days. Temporary video copies (local-measure) stay off. The owner accepted the terms risk of transcript fetching. | — | `providers.transcripts: manual` |
| 10 | **Resolved 2026-11-25:** `audienceWatchRatio` can exceed 1 with rewatches and loops, `youtubeProduct` has no Shorts value, and "Stayed to watch" is not in the Analytics API. Drop-offs run on long videos only; Shorts are judged by `averageViewPercentage` and `engagedViews / views` as a stand-in for "Stayed to watch". | — | — |
| 11 | Whether FAQ auto-approve meets the YouTube API policy's "specific and express consent" (III.E.3.d). Built 2026-11-25 with the owner's consent typed in their terminal (`showrunner consent faq-replies`) and stored with its date; whether that suffices is still open | Phase 5 | Keep `replies: []` and approve every reply (the default) |

**Standing risks:**

- **Inauthentic-content enforcement.** It is a reviewer's judgement call. QC lowers the risk but cannot remove it.
- **Unofficial TikTok research data.** All competitor and trend data for TikTok comes from unofficial sources and may break or breach terms. It stays optional and is labelled with its source.
- **Paid providers.** ScrapeCreators and Apify cost money and are off unless configured.
- **Compute.** TTS and rendering need a GPU or long CPU runs.
- **QC thresholds are house defaults.** The hard-fail values in 8.5 have no platform source. They are re-tuned after 20 videos.
- **The LLM reviewer sees only keyframes**, not motion or audio quality. The owner's watch is the final gate for the first 10 videos and for any video with warnings.
- **AI tells can survive the scrub.** At low volume commenters may notice. Only the owner's own reply edits fix this over time.
- **Practitioner sources are thin.** Primary pages from Jenny Hoyos, Kallaway, Paddy Galloway and the MrBeast document, and Reddit, were not reachable. Their claims are kept only where they agree with YouTube's own docs.
- **Thresholds change.** Every threshold in this document has a date, and `channel-launch` re-checks the dates before each gate.

## 11. Sources

- YouTube Data API revision history: https://developers.google.com/youtube/data/revision_history
- YPP 2027 update: https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/
- YouTube channel limit: https://support.google.com/youtube/answer/3046356
- TikTok Content Sharing Guidelines: https://developers.tiktok.com/doc/content-sharing-guidelines
- TikTok App Review Guidelines: https://developers.tiktok.com/doc/app-review-guidelines
- TikTok Upload (inbox) reference: https://developers.tiktok.com/doc/content-posting-api-reference-upload-video
- TikTok creator_info: https://developers.tiktok.com/doc/content-posting-api-reference-query-creator-info
- TikTok scopes: https://developers.tiktok.com/doc/tiktok-api-scopes
- Creator Rewards Program: https://www.tiktok.com/creator-academy/en/article/creator-rewards-program
- Qualified views: https://www.tiktok.com/creator-academy/en/article/monetization-creativity-program-qualified-view
- Business vs Personal: https://www.tiktok.com/creator-academy/en/article/TikTok-Business-vs-Personal
- Commercial Music Library: https://ads.tiktok.com/help/article/how-to-use-the-commercial-music-library?lang=en
- Creative Center help: https://ads.tiktok.com/help/article/creative-center?lang=en
- TikTok One Creative Suite terms: https://ads.tiktok.com/help/article/tiktok-one-creative-suite-creator-commercial-terms?lang=en
- YouTube audience retention report: https://support.google.com/youtube/answer/9314415
- Shorts "Stayed to watch": https://support.google.com/youtube/answer/12220281
- Analytics API reports and dimensions: https://developers.google.com/youtube/analytics/channel_reports, https://developers.google.com/youtube/analytics/dimensions
- `captions.download` (own videos only): https://developers.google.com/youtube/v3/docs/captions/download
- YouTube API Developer Policies (III.E.3.d, III.I.2): https://developers.google.com/youtube/terms/developer-policies
- YouTube spam policy: https://support.google.com/youtube/answer/2801973
- YouTube comment moderation: https://support.google.com/youtube/answer/9483359
- YouTube `commentThreads.list` and `comments.setModerationStatus`: https://developers.google.com/youtube/v3/docs/commentThreads/list, https://developers.google.com/youtube/v3/docs/comments/setModerationStatus
- YouTube recommendation signals: https://blog.youtube/inside-youtube/on-youtubes-recommendation-system/
- TikTok integrity and authenticity guidelines: https://www.tiktok.com/community-guidelines/en-GB/integrity-authenticity
- Creator hearts and later comments (arXiv 2404.03612): https://arxiv.org/abs/2404.03612
- MrBeast production document, summary: https://simonwillison.net/2024/Sep/15/how-to-succeed-in-mrbeast-production/
- Jenny Hoyos on Shorts hooks: https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/
- herk-edit-kit editing playbook: https://github.com/nateherkai/herk-edit-kit/blob/main/docs/EDITING-PLAYBOOK.md
- Explainer narration pace: https://blog.deepgram.com/who-explains-the-most-an-analysis-of-educational-youtubers
