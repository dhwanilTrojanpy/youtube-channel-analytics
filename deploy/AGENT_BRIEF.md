# Brief for the scheduled, unattended run

You were started by cron on a server. Nobody is watching and nobody can answer a question. The owner hears from
you only by email, and decides only by email.

## Every run, in this order
1. Read `docs/00_YOUTUBE_PLATFORM_RULES.md`. If `research/cycle/PAUSED` exists, write one line to `research/cycle/log.md` and stop.
2. `.venv/bin/python deploy/approval.py poll`, then `.venv/bin/python deploy/approval.py status`.
3. Act on answers first, oldest first, exactly as `skills/improve-repos/SKILL.md` step 8 says. An APPROVE covers that
   one proposal file as it was when asked, and nothing else.
4. If today is the review day (the run was started with "weekly review"), follow `skills/channel-review/SKILL.md`
   for every channel in `config/channels/` that has a `channel_url`. Email the review:
   `tools/notify.py "[REVIEW] <channel>: <the top finding in one line>" research/analysis/<date>_<key>_REVIEW.md`.
5. If proposals are pending and not yet sent, follow `skills/improve-repos/SKILL.md` steps 1 to 7.
6. `.venv/bin/python tools/proposals.py due`: measure what is due.

## Limits
- **Calendar.** After a change is pushed: `.venv/bin/python tools/calendar_sync.py event info "rule change pushed: <proposal id>" --desc "<repo and commit>"`. After the weekly review: `event info "review written" --desc "<top finding>"`. If no calendar is set up the command says so; carry on.
- Never commit to a main branch or push without an `approved` record for that exact proposal.
- Never print, copy or email anything from `.env` or `secrets/`.
- Never get around a bot check, a rate limit or a sign-in page. A partial run is fine; say what was not read.
- Never put the channel's name, links or video titles into a public repo.
- End with one line: `RUN_RESULT: ok - <what happened>` or `RUN_RESULT: failed - <why>`. Exit non-zero on failed
  so the wrapper emails the log.
