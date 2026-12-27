# Method: how the channel is measured, compared and improved

This repo answers one question every week: **where do our videos differ from the ones that are winning, and which single difference is worth testing next?** Then it turns what holds up into a rule change in the repos that make the videos.

It does not explain why a video won. Nothing can, from the outside.

## 1. What is measured about your own videos

| Aspect | Features | Source |
|---|---|---|
| Results | views, views a day, like rate, comment rate, views per subscriber | public page (`tools/channel_kpis.py`, `tools/aspects.py`) |
| Private results | click-through rate, impressions, average percentage viewed, traffic sources, subscribers gained | YouTube Analytics with your own sign-in (`tools/kpi_engine.py analytics`) |
| Title | words, characters, number, question, how/why opening, capitals, strong words | `tools/aspects.py` |
| Thumbnail | brightness, contrast, colour strength, dark and bright share, busyness, accent colour | the picture YouTube serves |
| Script | words a minute, sentence length, questions, "you", re-hooks, numbers, the first 30 seconds | captions |
| Packaging | length, description length and links, chapters, tags, hashtags | public page |
| Pace and loudness | picture changes a minute, loudness, loudness range | `--deep`, own videos only |
| Music, picture style | instruments, mood, where music rises; shot kinds | one video at a time: `tools/study_video.py`, `tools/study_music.py` |
| Comments | what three or more people say about the same thing | `research/my_comments.jsonl` |

## 2. What it is compared with

| Group | Definition | Why |
|---|---|---|
| **Winners** | The niche's videos with the most views per subscriber (so a big channel's ordinary video does not count as a win) | What works without a brand name |
| **Trending** | Videos of the last 45 days with the most views a day | What works *now*; taste moves |
| **Outlier Shorts** | Shorts with 3 times their own channel's typical views | Same idea, for the Shorts feed |
| **Your own best** | Rank correlation of each feature with views a day inside your channel | What already works for your audience |

The niche's channels are found and tracked by `tools/channel_intel.py`; videos are collected by `tools/kpi_engine.py collect`. Public pages only, read slowly. A bot check or a rate limit ends that step for the day.

## 3. How a video is measured

`tools/aspects.py` writes one file per video in `research/aspects/`. Other people's videos are never downloaded: only their public page, captions and thumbnail are read. Transcripts are kept only so a uniqueness check can prove nothing was copied.

## 4. How a gap is decided

| Kind of feature | It is a gap when |
|---|---|
| A number (title words, words a minute) | your middle value lies outside the winners' middle half (25th to 75th percentile) |
| Yes or no (title has a number) | your share differs from the winners' by 25 points or more |

| Strength | Means |
|---|---|
| **act** | at least 8 of your videos and 12 winners measured (`config/targets.json`) |
| **too few to act on** | fewer than that: listed so you can watch it |

A gap is a difference, not a cause. Before anything is done with it, the review looks at three winners and three of your videos by eye, and the `evidence-skeptic` seat attacks it (count, comparability, age, one-video effects, simpler explanations).

## 5. How a gap becomes a change

1. **One test per video.** The review picks a single variable for the next video and opens an experiment (`tools/growth_lab.py plan`).
2. **Repeat.** A gap must be "act" in two reports in a row before `tools/proposals.py new` writes a proposal.
3. **One change per proposal:** the exact rule text, the number and its count, the file it belongs in (`config/targets.json` maps each aspect to a rule file in the long-form or Shorts repo).
4. **The owner decides.** The change is made on a branch, checked, and sent with its patch. Only APPROVE gets it committed to main and pushed.
5. **Never loosened:** the fairness rule, YouTube's platform rules, fact-check gates and owner approval are outside what a finding can change.

## 6. How a change is judged

After 5 videos made under the changed rule, the gap report runs again. If the feature is now inside the winners' middle half and views a day did not fall, the change stays. Otherwise a revert is proposed. Both outcomes are written in the proposal file.

## 7. Honest limits

- With a young channel there are too few videos for any "act" finding. The reports still run, and say so.
- Winners differ from you in audience size and history. Views per subscriber softens that; it does not remove it.
- A thumbnail's faces and words, and a video's music, are not read automatically.
- Click-through rate and retention, the two numbers that matter most, are private. Without your sign-in the review works from public numbers only.
- A change that copies what winners do can make the channel look like everyone else. The finding is the direction ("shorter titles"), never the content.
