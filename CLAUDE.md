# Working in this repo

This repo reviews a YouTube channel and proposes rule changes for the repos that make its videos. Read `docs/METHOD.md` first, then `docs/00_YOUTUBE_PLATFORM_RULES.md`.

## Rules that never bend
- **Trend first:** the other two repos start every video from what is trending now (`docs/TREND_FIRST.md`). So every review gives the trend section the most room: what is rising now on Shorts in and around the niche, with examples, and one line each on how the channel could answer it this week.
- **No finding stronger than its evidence.** Give the counts. A difference is not a cause. A score is not a forecast.
- **The owner decides every change.** Commit to a main branch or push only with an `approved` record for that exact proposal file.
- **Never loosen** the fairness rule, a platform rule, a fact-check gate or the owner-approval step, whatever a number says.
- **Never copy** a winner's title, thumbnail, wording or structure. Findings are directions, not content.
- **Never download** another channel's video. Only public pages, captions and thumbnails are read.
- **Never get around** a bot check, a rate limit or a sign-in page. A partial run is fine; say what was not read.
- **The channel's identity stays private.** Its address lives only in an ignored file in `config/channels/`. Its name, links, video titles and identifying numbers never go into a public repo, a commit message or a proposal's rule text.
- **Keys and sign-ins** live in `.env` or `secrets/`. Never ask for them in chat, print them or commit them.

## How to work
- Steps run through `python pipeline.py run <step> <arguments>`; `python pipeline.py list` shows them.
- `research/`, `data/`, `proposals/` and your own channel file are ignored by git on purpose.
- One change per proposal, one test per video.
