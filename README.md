# youtube-channel-analytics

A Claude Code plugin, and the toolbox it drives, that **reviews a YouTube channel every week and improves the workflow that makes its videos**. It measures every posted video aspect by aspect, measures the niche's winners and what is trending now the same way, names where the channel differs, and turns the differences that hold up into rule changes that you approve.

It closes the loop for two sister repos, and also works alone on any channel:

- [youtube-long-form-automation](https://github.com/dhwanilTrojanpy/youtube-long-form-automation) makes long videos
- [youtube-shorts-automation](https://github.com/dhwanilTrojanpy/youtube-shorts-automation) makes story Shorts

```
 your videos ──┐
               ├─ measure each aspect ─ gap report ─ look by eye ─ skeptic ─ written review ─ one test for the next video
 winners ──────┤                                                                  │
 trending now ─┘                                              gap repeats twice ──┘
                                                                     │
        measured after 5 videos ─ pushed ─ YOU APPROVE ─ branch + patch ─ proposal: one exact rule change
```

Three rules run through it:

1. **No finding stronger than its evidence.** Every number comes with how many videos it rests on. Below the minimum, the report says "too few to act on".
2. **A difference is not a cause.** Findings are things to test, one per video, not explanations of success.
3. **You decide every change.** Nothing is committed to a main branch or pushed without your APPROVE for that exact proposal.

---

## Contents

- [What it measures](#what-it-measures)
- [What a gap report looks like](#what-a-gap-report-looks-like)
- [From finding to rule change](#from-finding-to-rule-change)
- [Install](#install)
- [Run a review](#run-a-review)
- [Run one step alone](#run-one-step-alone)
- [Run it on a server](#run-it-on-a-server)
- [Skills](#skills)
- [What each tool does](#what-each-tool-does)
- [Folder map](#folder-map)
- [Honest limits](#honest-limits)
- [Licence](#licence)

---

## What it measures

| Aspect | What is read | How |
|---|---|---|
| Results | views, views a day, like and comment rate, views per subscriber | public page |
| Private results | click-through rate, impressions, average percentage viewed, traffic sources | YouTube Analytics, with your own sign-in |
| Title | words, characters, number, question, how/why opening, capitals, strong words | text |
| Thumbnail | brightness, contrast, colour strength, dark and bright share, busyness, accent colour | the served picture |
| Script | words a minute, sentence length, questions, "you", re-hooks, numbers, the first 30 seconds | captions |
| Packaging | length, description and links, chapters, tags, hashtags | public page |
| Pace and loudness | picture changes a minute, loudness and its range | your own videos, `--deep` |
| Music and picture style | instruments, mood, shot kinds | one video at a time, `/study-video` |
| Comments | what three or more viewers say about the same thing | public comments on your videos |

Compared with three groups: **winners** (most views per subscriber in the niche), **trending** (most views a day in the last 45 days) and, for Shorts, **outliers** (3 times their channel's usual views). The method is in [docs/METHOD.md](docs/METHOD.md). What the runs have found so far, and what the sample is still too small to show, is in [docs/LEARNINGS.md](docs/LEARNINGS.md).

## What a gap report looks like

This table is from made-up test data, to show the shape:

| # | What | Yours | Winners (middle half) | Trending | You are | Seen in runs | Read it as |
|---|---|---|---|---|---|---|---|
| 1 | words in the title | 12 (n=10) | 7 (6.25 to 8) (n=14) | 7.5 | higher | 2 | act |
| 2 | thumbnail brightness (0 to 1) | 0.55 (n=10) | 0.34 (0.32 to 0.355) (n=14) | 0.33 | higher | 2 | act |
| 3 | title starts with how, why, what or who | 0% (n=10) | 100% (n=14) | 100% | less often | 1 | act |

A number is a gap when your middle value lies outside the winners' middle half. A yes/no feature is a gap at 25 points of difference. The report also ranks, inside your own channel, which features go with more views a day, and ends with what it cannot tell you.

## From finding to rule change

1. The review picks **one** variable to test in the next video (`tools/growth_lab.py plan`).
2. A gap that is strong and seen in two reports in a row becomes a proposal file (`tools/proposals.py new`): the finding, its numbers, the rule file it belongs in.
3. `/improve-repos` checks it by eye, writes the exact rule text, makes the change on a branch in the target repo, runs that repo's checks, and sends you the proposal with its patch.
4. You answer APPROVE, CHANGES or REJECT. Only APPROVE gets it merged and pushed.
5. After five videos under the new rule, the gap report runs again. If the gap did not close or views fell, a revert is proposed.

The fairness rule, YouTube's platform rules, fact-check gates and owner approval can never be loosened by a finding.

## Install

You need a Mac or Linux machine, [ffmpeg](https://ffmpeg.org) and [Claude Code](https://code.claude.com/docs).

```bash
git clone https://github.com/dhwanilTrojanpy/youtube-channel-analytics.git
```

```bash
cd youtube-channel-analytics && ./setup.sh
```

`setup.sh` keeps everything in the folder: a Python 3.12 environment in `.venv`, and the skills in `.claude/`. The music study (PyTorch, about 3 GB) is optional: `WITH_MUSIC_STUDY=1 ./setup.sh`.

Then name your channel:

```bash
cp config/channels/your-channel.json config/channels/mychannel.json
```

Fill in `channel_url` (your channel's address) and `niche_key` (one of `config/niches.json`, or add your own niche there). Files you add in `config/channels/` are ignored by git, so your channel's address never leaves your machine.

For proposals to reach the other repos, clone them next to this one, or point `config/targets.json` at them.

## Run a review

Open Claude Code in the folder.

| Say | What happens |
|---|---|
| `/channel-review mychannel` | Collects the niche and your numbers, measures both, writes the gap report, looks by eye, runs the skeptic, writes the review with one test for the next video |
| `/improve-repos` | Takes pending proposals through to a branch, a patch and a question for you |
| `/kpi-brain` | Predicts and tracks numbers per production step; best posting times |
| `/study-video <address>` | A second-by-second study of one video: picture, words, sound |
| `/policy-watch` | Checks YouTube's policy pages for changes |

## Run one step alone

```bash
.venv/bin/python pipeline.py list
```

```bash
.venv/bin/python pipeline.py run own mychannel
```

```bash
.venv/bin/python pipeline.py run gaps mychannel --format long
```

## Run it on a server

`deploy/` holds the schedule: your numbers every 6 hours, a full review on Mondays, proposals by email, your reply read from the mailbox. See [deploy/README.md](deploy/README.md).

## Skills

| Skill | Job |
|---|---|
| `/channel-review` | The weekly review, end to end |
| `/improve-repos` | Proposal to approved, pushed rule change |
| `/kpi-brain`, `/channel-kpis` | Numbers per production step; public results against targets |
| `/study-video` | Deep study of one video |
| `/policy-watch` | YouTube policy changes |

One review seat, `evidence-skeptic` (`agents/`), attacks every finding before you see it.

## What each tool does

| Tool | Job |
|---|---|
| `aspects.py` | Measure one video, your channel, or the benchmark, aspect by aspect |
| `gap_report.py` | Yours against winners and trending; which gaps repeat |
| `proposals.py` | Proposal files and their status |
| `channel_kpis.py` | Your public numbers and comments over time |
| `kpi_engine.py` | The database: niche videos, snapshots, private analytics, a model of what goes with views, posting times |
| `channel_intel.py` | The best and fastest-growing channels of a niche |
| `shorts_radar.py` | Outlier Shorts |
| `script_study.py` | How the winners' scripts are built |
| `study_video.py`, `study_extra.py`, `study_music.py` | One video in depth |
| `growth_lab.py` | One experiment per video, and lessons confirmed twice |
| `policy_watch.py` | YouTube's policy pages |
| `notify.py`, `supervisor.py`, `polite_fetch.py` | Email alerts, long jobs, slow and polite fetching |

## Folder map

```
.claude-plugin/   plugin manifest
skills/           the workflows Claude Code follows
agents/           the evidence-skeptic seat
docs/             METHOD.md and YouTube's platform rules
tools/            Python tools, one job each
config/           niches, targets (which rule file owns which aspect), your channel file
deploy/           cron, alerts and approval by email
proposals/        proposed rule changes (ignored by git)
research/, data/  measurements (ignored by git)
```

## Honest limits

- **A new channel has too few videos.** Until you have about eight of one format, every gap is "too few to act on". The reports still run and say so.
- **It cannot say why a video won.** Topic, timing, an existing audience and luck are not measured.
- **The two numbers that matter most are private.** Click-through rate and retention need your own sign-in; without it the review uses public numbers.
- **Thumbnails and music are only partly read.** Faces and words on a thumbnail are not detected; music is studied one video at a time.
- **Public pages meet bot checks.** The tools stop there and never get around one, so a run can be partial.
- **Following winners makes channels alike.** A finding gives a direction ("shorter titles"), never content to copy.
- **Tested so far:** the gap report and proposals on made-up data, and every tool compiles. A full review on a live channel, real email and a real cron run have not been tested in this repo.

## Licence

Code and documents: MIT, see [LICENSE](LICENSE).
