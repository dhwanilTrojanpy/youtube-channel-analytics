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

## The lessons file
**At the start of every run, read `docs/LEARNINGS.md`** and apply what it says to the step you are about to do:
topic, script, edit plan, review, cover. It is short on purpose.

**At the end**, when the run has learned something that would change how the next video is made, add it under today's
date (newest date first), as one entry that begins `- **The lesson in one sentence.**` and then says the evidence and
how strong it is, and what it changed. Mark a guess as a guess. A lesson that turned out wrong is struck through with
the date and the reason, never silently deleted. Keep the file under about 120 lines: fold the oldest dates into a
few summary lines.

The file is public: no video title, topic, link, channel or person's name, no private path and no raw channel
numbers. Add nothing on a day without a real lesson. Do not commit it yourself.

**A craft lesson also changes the prompt.** In the same run, make the matching small change in the skill, agent or rule
file that the step reads (for example `skills/<name>/SKILL.md` or `docs/rules/<file>.md`). Mark weak evidence as
`TEST (from <date>)` with what will be checked and when. Run the tests (`for t in tests/test_*.py; do .venv/bin/python
"$t" || echo FAIL; done`); if one fails, put the file back with `git checkout -- <file>`. Then add one line to
`logs/prompt_changes.tsv`: the file, a tab, and what changed and which lesson led to it. That line becomes the
commit message. Do not commit it yourself.

A lesson may change craft: how a topic is chosen, a hook, pacing, pictures, a cover, sound. It never changes the
owner's approval, a pass mark, a fact, rights, privacy or voice rule, a sign-in or the timetable. Those change only
on the owner's own words.

## Limits
- **Calendar.** After a change is pushed: `.venv/bin/python tools/calendar_sync.py event info "rule change pushed: <proposal id>" --desc "<repo and commit>"`. After the weekly review: `event info "review written" --desc "<top finding>"`. If no calendar is set up the command says so; carry on.
- Never commit to a main branch or push without an `approved` record for that exact proposal.
- Never print, copy or email anything from `.env` or `secrets/`.
- Never get around a bot check, a rate limit or a sign-in page. A partial run is fine; say what was not read.
- Never put the channel's name, links or video titles into a public repo.
- End with one line: `RUN_RESULT: ok - <what happened>` or `RUN_RESULT: failed - <why>`. Exit non-zero on failed
  so the wrapper emails the log.
