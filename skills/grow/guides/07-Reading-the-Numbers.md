# 07 — Reading the Numbers and Diagnosing

The numbers answer one question: at which step did this video break? Fix that step, not everything at random.

## A video's funnel

```
Impressions  →  Click/view  →  Stay        →  Satisfied            →  Watch another video
                (CTR)          (retention)    (likes, surveys)        (session)
```

## YouTube Studio: where to look

| Tab | Metric | Tells you |
|---|---|---|
| Overview | Rank against your last 10 videos; first 48 hours | Whether this video beats or trails the channel's normal |
| Reach | Impressions, CTR, unique viewers, traffic sources | How many people the algorithm tested it on, and from where |
| Engagement | Watch time, average view duration, retention curve, end-screen clicks | The second viewers leave |
| Audience | Returning viewers, average views per viewer, active times | Whether the channel keeps people |

Tip: look at trends over 90 days or more, not a few days. CTR naturally falls as a video reaches wider, less familiar audiences, so always read it with impressions and retention.

For Shorts: also check "viewed vs swiped away" and whether the retention line goes over 100% (people rewatching).

In channelsmith, `channelsmith analyze pull` brings in views, durations, retention curves and traffic sources. CTR and impressions are not in the Analytics API: read them in Studio.

## TikTok: where to look

In each video's analytics: average watch time, completion rate, traffic sources (For You, search, profile, following), likes, comments, shares, saves, and new followers from that video.

## Diagnosis table

| Symptom | Most likely cause | Fix |
|---|---|---|
| Very few impressions, new channel | The system doesn't know what the channel is about yet | Guide 03: one audience, keep posting on the same topic; it takes time |
| Few impressions, older mixed-topic channel | Mixed audience | Narrow the topic; consider a new channel |
| Many impressions, **few clicks** | Unappealing topic, or title/thumbnail loses to the video beside it | Guide 04 to choose topics; compare your thumbnail with competitors' in the same search results |
| Many clicks, **leave within 10–30 seconds** | Opening doesn't confirm the promise; slow to get going | First line matches the title, first image matches the thumbnail, no greeting |
| Gradual drop mid-video | Dull stretches, off-topic, no curiosity loops | Cut; add bridges between sections; put a reward at the end |
| Sharp drop at the end | The video keeps going after the answer is given | End right after the payoff; go straight to the next video |
| Short/TikTok: many swipe away | Weak first frame and first 2 seconds | Redo the hook; try a shorter version |
| Many views, **few new followers** | Profile gives no reason to follow; video off the channel's topic | Guide 03 to clean up the profile; keep videos inside the pillars |
| One video exploded, the next ones dropped | That video drew the wrong audience, or the next ones changed format | Keep the same topic and format; avoid off-target ideas |
| Many followers, low views on new videos | Old followers are no longer the audience for current content | Normal; focus on new viewers through recommendations |

A quick test before blaming the algorithm: open a low-view video and check its **impressions**. If the system showed it to hundreds or thousands of people and few clicked or stayed, the problem is the video. The right question isn't "is my video bad" but "is my video better than the other choices sitting next to it".

## Reference points from the sources

These are individual creators' numbers, for direction, not official standards.

| Metric | Figure cited | Source |
|---|---|---|
| YouTube CTR (long-form) | 10–12% is top tier | Kallaway |
| Viewers lost in the first 30 seconds | 20% instead of 35% makes a big difference | MrBeast |
| Shorts: viewed vs swiped away | 70% minimum, over 80% very strong | Dan the creator |
| Views needed for the first 1,000 subscribers | about 25,000 | Amplify Views |
| Videos before expecting results | 50 (about 12 months at one a week) to 100 | Kallaway, MrBeast |

## Review routine

**After each video (48 hours):** compare with the last 10 videos. Write one sentence: at which funnel step did it break or win. In channelsmith: `channelsmith lessons add <idea-id> --stage 48h`.

**Every month:**

1. List the 3 best and 3 worst videos.
2. For each good one: what topic, what format, what hook? Can it be repeated?
3. For each weak one: don't conclude "drop this topic". Ask: was the approach or the hook the problem?
4. Commit to one thing to improve next month.

**Once, at about 50 videos:** open the retention curves of all of them and note what happens at each point viewers leave. Turn that into a "things we don't do anymore" list. In channelsmith, `channelsmith analyze dropoffs` labels these drops as you go.
