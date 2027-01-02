# Running on a server: schedule, email alerts, email approval

For running the channel review on an always-on Linux server with no screen. You hear from it by email, and you
decide by replying to email.

| File | What it does |
|---|---|
| `run_job.sh` | Wraps every scheduled job: one copy at a time, a log per day, a time limit, and an email with the last 80 log lines if the job fails |
| `approval.py` | Emails you a proposed rule change with its patch, and reads your reply (APPROVE / CHANGES / REJECT) |
| `run_agent.sh` | Starts one unattended Claude Code run with `AGENT_BRIEF.md` If Claude's usage limit stops a run, it waits 30 minutes and tries again, up to 3 times (`RETRY_WAIT_MIN`) |
| A daily commit, if you want one | Not in this repo: a small job of your own that, once a day, commits only a fixed list of generic files (learnings, rules, docs, tests, changelog, README), after the tests pass and a scan for private words finds nothing, and makes no commit when nothing changed. On a machine without GitHub access it commits locally, and a second machine with your own sign-in fetches, scans again and pushes fast-forward only |
| `AGENT_BRIEF.md` | What the unattended run does, and where it must email you and stop |
| `health_check.sh` | Daily: disk space, Claude sign-in still working, alerts that could not be sent |
| `crontab.example`, `install_cron.sh` | The schedule, and the command that installs it |

## What you get by email

| Subject starts with | When | What to do |
|---|---|---|
| `[REVIEW] <channel>: ...` | Monday, after the weekly review | Read the attached review |
| `[APPROVE? 1A2B3C4D] change: <title>` | A rule change is proposed for the long-form or Shorts repo | Reply; first word APPROVE, CHANGES or REJECT |
| `[ALERT] <job> failed` | A job exited with an error or ran past its time limit | Read the log lines in the email |
| `Recorded: ...` | Your answer was understood | Nothing |
| `Reminder: ...` | A proposal has waited 24, 48 or 72 hours | Reply to it |

Nothing is committed to a main branch or pushed without an `approved` record for that exact proposal file.

## One-time setup

1. **A mailbox for the server to send from and read.** A Gmail account with 2-Step Verification on, then an app
   password (myaccount.google.com/apppasswords). Put these in `.env` on the server yourself, never in a chat:

   ```
   SMTP_USER=the-sending-mailbox@gmail.com
   SMTP_APP_PASSWORD=xxxxxxxxxxxxxxxx
   NOTIFY_TO=where-you-read-mail@example.com
   APPROVERS=where-you-read-mail@example.com
   ```

   Test: `.venv/bin/python tools/notify.py --test`

2. **Your channel:** copy `config/channels/your-channel.json` to a name of your own, fill in `channel_url` and
   `niche_key`. Files you add there are ignored by git, so the address stays on the server.
3. **The other repos** cloned next to this one (or edit `config/targets.json`), with push access for the server's
   git user if you want approved changes pushed from here.
4. **Server clock:** `sudo timedatectl set-timezone <Your/Timezone> && sudo systemctl restart cron`
5. **Install the schedule:** `deploy/install_cron.sh` (remove with `--remove`).

## See it all in Google Calendar (optional)

`tools/calendar_sync.py` writes to one calendar: the coming 7 days of planned runs, every run as RUNNING and then
PASSED (green) or FAILED (red, with the last log lines), WAITING FOR YOU when something needs your decision, and
POSTED or SCHEDULED entries. It works with or without the email settings. A calendar cannot take your
answer, so APPROVE is still given by email reply or in person.

1. In Google Calendar, make a new calendar for this (not your personal one: planned entries are deleted and rewritten).
2. In Google Cloud Console, enable the **Google Calendar API**, create a **service account**, and download a JSON key for it.
3. In the calendar's settings, "Share with specific people": add the service account's address with **Make changes to events**.
4. Copy the key to the server as `secrets/calendar_key.json` (`chmod 600`), and put the calendar's ID (settings, "Integrate
   calendar") in `.env` as `CALENDAR_ID=`.
   **No key file (Google Cloud servers, and the only way where key creation is switched off):** skip the download and
   step 4's key. Enable the **IAM Service Account Credentials API**, open the service account's "Principals with
   access" tab, and grant the server's own service account (`<number>-compute@developer.gserviceaccount.com`) the role
   **Service Account Token Creator**. Then put `CALENDAR_SERVICE_ACCOUNT=<the service account's address>` in `.env`.
5. Test: `.venv/bin/python tools/calendar_sync.py test`, then `.venv/bin/python tools/calendar_sync.py plan`.

`.venv/bin/python tools/calendar_sync.py show` prints the planned runs without touching the calendar. Times come from
the server clock. The keyless route was tested on a Google Cloud server against a real calendar.

## Try it by hand

```bash
deploy/run_job.sh demo -- bash -c 'echo hello; exit 3'      # should email "[ALERT] demo failed"
.venv/bin/python deploy/approval.py status
```

## Limits to know

- **Unattended runs skip permission prompts** (`--dangerously-skip-permissions` in `run_agent.sh`), because nobody
  is there to answer them. Use a server that holds nothing but this work.
- **Email approval is as safe as your mailbox.** A reply counts only from an address in `APPROVERS`, with the
  one-time code in the subject, and only when the mail provider's own check says the sender is real.
- **Reading public pages from a server** meets bot checks more often than from a home connection. The tools stop
  there; they never get around one. Expect partial runs.
- Real email and a real cron run have not been tested for this repo yet.

## Your own timetable

Copy `deploy/crontab.example` to `deploy/crontab.local` and change the times and jobs; `deploy/install_cron.sh` installs the local file when it exists. Git ignores it, and `deploy/*.local.md` too, which is the place for your own standing instructions to the scheduled runs (`deploy/run_agent.sh "read deploy/WEEK_PLAN.local.md, job <name>"`). The comment line above each job becomes its description in the calendar. Set the server clock to your own time zone first: `sudo timedatectl set-timezone <Area/City>` and `sudo systemctl restart cron`.

## Up to date before every run, and lessons after it

- `deploy/pull_first.sh` runs at the start of every job that `run_job.sh` starts. It fetches this repo from GitHub
  and fast-forwards to it, but only when no other job is running here, only after the new code has compiled and
  passed the tests in a scratch copy, and never over local work. If GitHub cannot be reached, or the new code fails
  its check, the job runs on the last good local version. One line per run goes to `logs/cron/pull_first.log`.
- `deploy/sync_skills.sh` runs next. The agent loads skills and seats from `.claude/`, which git ignores, so this
  copies `skills/` and `agents/` there whenever they differ. Without it a changed prompt is not the prompt that runs.
- `docs/LEARNINGS.md` is read by the agent at the start of each run and added to at the end, when there is a real
  lesson (`deploy/AGENT_BRIEF.md`, "The lessons file").
- `deploy/after_job.local` is your own optional script (git ignores it). `run_job.sh` runs it after each job with the
  job's name and exit code. Use it, for example, to commit the day's new lessons.
