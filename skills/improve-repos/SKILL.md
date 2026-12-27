---
name: improve-repos
description: "Turns a confirmed finding from the channel review into one exact rule change in the long-form or Shorts repo, on a branch, checked, and sent to the owner for approval; pushes only after the owner says APPROVE. Use when the owner says apply the findings, improve the workflow, update the rules from the analysis, or when proposals are pending."
---

# Improve the repos

Run from this repo's folder. The other repos are local clones named in `config/targets.json` (by default next to this one).

**The owner decides every change.** You draft, test and ask. You commit to the main branch and push only with an `approved` record for that exact proposal file.

## Steps

1. `.venv/bin/python tools/proposals.py list pending`. Take them one at a time, oldest first. One proposal changes one thing.
2. **Check the finding by eye** (the proposal's "What it does not prove"). Open three winners and three of the channel's videos for that aspect. If the difference is not real to a viewer, `.venv/bin/python tools/proposals.py set <id> rejected "not visible to a viewer"` and stop.
3. **Read the target rule file** named in the proposal, and the rule file `00_YOUTUBE_PLATFORM_RULES.md` of that repo. A change may never loosen the fairness rule, a platform rule, a fact-check gate or the owner-approval step. If the finding would need that, reject it and say why.
4. **Write the "Proposed change"** in the proposal: the exact new or changed rule text, one sentence a builder can follow and a check can test, with the number and its source ("winners' middle half is 6 to 8 words, n=30, 2 runs"). If a tool enforces the old number (a `config/*.json` value), name that line too.
5. **Make the change on a branch** in the target clone: `git -C <path> switch -c analysis/<id>-<slug>`; edit only what the proposal names; run the repo's check from `config/targets.json`. Commit on the branch with a message that names the proposal id. Do not push.
6. **Save the patch:** `git -C <path> diff main...HEAD > proposals/<id>.patch`.
7. **Ask.** `.venv/bin/python deploy/approval.py request --file proposals/<file>.md --diff proposals/<id>.patch`. Without mail settings, show the owner the proposal and patch directly. Then stop: do not wait in a loop.
8. **On the next run**, `.venv/bin/python deploy/approval.py poll` and `status`:
   - **approved:** `git -C <path> switch main && git -C <path> pull --ff-only && git -C <path> merge --ff-only analysis/<id>-<slug>`, run the check again, `git -C <path> push origin main`. Then `tools/proposals.py set <id> applied "<commit id>"`, and write the owner's reply word for word under "Decision".
   - **changes_requested:** the note is the instruction. Rewrite the proposal and the branch, ask again.
   - **rejected:** delete the branch, `tools/proposals.py set <id> rejected "<note>"`.
9. **Measure.** `.venv/bin/python tools/proposals.py due`. When 5 videos have been made under an applied change, run the gap report and write the result in the proposal (`set <id> measured "<what the report shows>"`). If the gap did not close or views a day fell, propose the revert as a new proposal.

## Never
- Never push without an approved record for that proposal file as it is now (a changed file needs a new request).
- Never bundle two changes in one proposal or one commit.
- Never put the channel's name, links, video titles or numbers that identify a video into a public repo. Rule text carries the number and the count, nothing else.
- Never force-push, and never rewrite another repo's history.
