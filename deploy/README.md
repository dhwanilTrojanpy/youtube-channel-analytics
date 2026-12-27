# Running on a server: schedule, email alerts, email approval

For running the channel review on an always-on Linux server with no screen. You hear from it by email, and you
decide by replying to email.

| File | What it does |
|---|---|
| `run_job.sh` | Wraps every scheduled job: one copy at a time, a log per day, a time limit, and an email with the last 80 log lines if the job fails |
| `approval.py` | Emails you a proposed rule change with its patch, and reads your reply (APPROVE / CHANGES / REJECT) |
| `run_agent.sh` | Starts one unattended Claude Code run with `AGENT_BRIEF.md` |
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
