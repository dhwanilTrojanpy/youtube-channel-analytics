#!/usr/bin/env python3
"""Approval by email: ask the owner to approve a proposed rule change, then read the answer from the mailbox.

  .venv/bin/python deploy/approval.py request --file proposals/<P00N_...>.md [--diff <patch file>] [--note "text"]
  .venv/bin/python deploy/approval.py poll              read replies (cron runs this every 5 minutes)
  .venv/bin/python deploy/approval.py status [project]  what is waiting, approved, rejected
  .venv/bin/python deploy/approval.py remind            email again about requests older than 24 hours

How it works
- `request` emails the owner the whole proposal (finding, numbers, the exact change) with the patch attached.
  The subject carries a one-time code.
- The owner replies to that email. The first word decides:
      APPROVE                       commit the change and push it
      CHANGES: <what to change>     fix it and ask again
      REJECT                        drop it
  Anything written after the first word is saved, word for word, as the owner's note.
- `poll` reads replies over IMAP (each reply once). A reply counts only when it comes from an address in APPROVERS,
  its subject holds the code of a waiting request, and the receiving mail server's own check says the sender is
  real (see sender_is_real). It never changes or pushes anything by itself: it records
  the decision in research/approvals/ and beside the proposal (proposals/APPROVAL_<id>.md); the next scheduled run acts on it.

Settings in .env (same mailbox as tools/notify.py):
  SMTP_USER, SMTP_APP_PASSWORD, NOTIFY_TO     already used for alerts
  IMAP_HOST=imap.gmail.com                    optional
  APPROVERS=you@example.com                   optional, comma separated; default NOTIFY_TO
  APPROVAL_REQUIRE_AUTH=0                     optional: accept replies whose message carries no sender check
"""
import argparse, datetime as dt, email, email.policy, imaplib, json, re, secrets, shutil, subprocess, sys
from email.utils import parseaddr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
STORE = ROOT / "research/approvals"
KINDS = ("change",)
WORDS = {"approve": "approved", "approved": "approved", "yes": "approved", "ok": "approved", "post": "approved",
         "changes": "changes_requested", "change": "changes_requested", "fix": "changes_requested",
         "reject": "rejected", "rejected": "rejected", "no": "rejected"}


def env():
    import notify
    return notify.env()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def records(status=None):
    out = []
    for f in sorted(STORE.glob("*.json")):
        r = json.loads(f.read_text())
        if status is None or r["status"] == status:
            out.append(r)
    return out


def save(r):
    STORE.mkdir(parents=True, exist_ok=True)
    (STORE / f"{r['id']}.json").write_text(json.dumps(r, indent=1))
    proj = Path(r["project"])
    if proj.is_dir():
        lines = [f"# Approval: {r['kind']} ({r['id']})", "", f"Status: **{r['status'].upper()}**",
                 f"Asked: {r['asked_at']}", f"File: {r['file']}"]
        if r.get("answered_at"):
            lines += [f"Answered: {r['answered_at']} by {r.get('answered_by', '')}", "", "Owner's note, word for word:", "",
                      "> " + (r.get("note") or "(none)").replace("\n", "\n> ")]
        (proj / f"APPROVAL_{Path(r['file']).stem.split('_')[0]}.md").write_text("\n".join(lines) + "\n")


def find_file(project, kind):
    out = Path(project) / "output"
    pats = {"long": ["LONG_*.mp4"], "trailer": ["TRAILER*.mp4", "*trailer*.mp4"]}[kind]
    hits = [p for pat in pats for p in out.glob(pat)]
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def make_preview(src, dest, max_mb=17):
    """A small copy that fits in an email. Picks the bitrate from the length; drops to 360p for long files."""
    secs = duration(src)
    if not secs:
        return None
    if src.stat().st_size <= max_mb * 1024 * 1024:
        shutil.copy(src, dest); return dest
    total_kbps = max_mb * 8 * 1024 / secs
    audio = 48
    video = int(total_kbps * 0.94 - audio)
    if video < 90:
        return None                      # too long for any watchable preview; the link or the server copy is the way
    height = 480 if video >= 220 else 360
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", f"scale=-2:{height}", "-c:v", "libx264", "-preset", "veryfast",
           "-b:v", f"{video}k", "-maxrate", f"{video}k", "-bufsize", f"{video * 2}k", "-c:a", "aac", "-b:a", f"{audio}k", "-ac", "1",
           "-movflags", "+faststart", str(dest)]
    if subprocess.run(cmd).returncode != 0 or not dest.exists() or dest.stat().st_size > 19.5 * 1024 * 1024:
        return None
    return dest


def review_link(src, rid, e):
    """Private 7-day link to the full file in Google Cloud Storage. Returns (link, problem)."""
    bucket = e.get("REVIEW_BUCKET"); signer = e.get("REVIEW_SIGNER")
    if not bucket:
        return None, None
    if not shutil.which("gcloud"):
        return None, "gcloud is not installed, so no full-quality link was made"
    obj = f"gs://{bucket}/review/{rid}/{src.name}"
    up = subprocess.run(["gcloud", "storage", "cp", str(src), obj, "--quiet"], capture_output=True, text=True)
    if up.returncode != 0:
        return None, "upload to the review bucket failed: " + up.stderr.strip()[-300:]
    cmd = ["gcloud", "storage", "sign-url", obj, "--duration=7d", "--format=value(signed_url)"]
    if signer:
        cmd.append(f"--impersonate-service-account={signer}")
    sg = subprocess.run(cmd, capture_output=True, text=True)
    link = sg.stdout.strip().splitlines()[-1] if sg.returncode == 0 and sg.stdout.strip() else None
    if not link or not link.startswith("https://"):
        return None, "making the private link failed: " + sg.stderr.strip()[-300:]
    return link, None


def read_title(project, kind):
    out = Path(project) / "output"
    for f in sorted(out.glob(f"UPLOAD_{kind.upper()}*.json")) + sorted(out.glob("UPLOAD_*.json")):
        try:
            t = json.loads(f.read_text()).get("title")
            if t:
                return t
        except Exception:
            pass
    return Path(project).name


def review_summary(project):
    for name in ("REVIEW_SWARM.md", "HUMAN_REVIEW.md"):
        f = Path(project) / name
        if f.exists():
            text = f.read_text()
            return f"From {name} (first lines):\n" + "\n".join(text.splitlines()[:25])
    return "No review file was found in the project."


def cmd_request(a):
    """Ask the owner about one proposed rule change. The proposal file is the body; the patch, if given, is attached."""
    import notify
    src = Path(a.file).resolve() if a.file else None
    if not src or not src.exists():
        sys.exit("pass --file with the proposal file (proposals/P00N_....md)")
    project = src.parent
    for r in records("pending"):
        if r["file"] == str(src) and r.get("file_mtime") == src.stat().st_mtime:
            print(f"already waiting on the owner for this proposal ({r['id']}); not asking twice"); return
    for r in records("pending"):                       # a newer version of the proposal replaces the older open request
        if r["file"] == str(src):
            r["status"] = "superseded"; save(r)
    rid = secrets.token_hex(4).upper()
    text = src.read_text(); title = " ".join(text.splitlines()[0].lstrip("# ").split())
    body = [f"A rule change is proposed: {title}", "", text, ""]
    if a.note:
        body += [a.note, ""]
    body += ["TO ANSWER, reply to this email. The first word decides:",
             "  APPROVE                     commit the change and push it",
             "  CHANGES: what to change     rewrite the proposal and ask me again",
             "  REJECT                      drop it (it is not proposed again for 90 days)",
             "Anything after the first word is kept as your note. Nothing is pushed until you answer APPROVE."]
    subject = f"[APPROVE? {rid}] change: {title}"[:180]
    attach = [str(src)] + ([a.diff] if getattr(a, "diff", None) and Path(a.diff).exists() else [])
    rec = {"id": rid, "kind": "change", "project": str(project), "file": str(src), "file_mtime": src.stat().st_mtime, "title": title,
           "status": "pending", "asked_at": now(), "link": False, "reminders": 0}
    save(rec)
    if not notify.send(subject, "\n".join(body), attach):
        rec["status"] = "send_failed"; save(rec)
        sys.exit("the approval email could not be sent (see above); the request is saved as send_failed")
    import calendar_sync
    calendar_sync.send("waiting", f"{rec['kind']}: {title}", minutes=60, desc=f"Reply to the email whose subject holds [APPROVE? {rid}], starting with APPROVE, CHANGES or REJECT.\nFile on the server: {src}")
    print(f"asked the owner: {subject}")


def first_text(msg):
    part = msg.get_body(preferencelist=("plain", "html"))
    text = part.get_content() if part else ""
    if part and part.get_content_type() == "text/html":
        text = re.sub(r"<br\s*/?>|</p>|</div>", "\n", text, flags=re.I); text = re.sub(r"<[^>]+>", "", text)
    keep = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(">") or re.match(r"^On .{5,120}wrote:\s*$", s) or re.match(r"^-{2,}\s*(Original|Forwarded)", s) or s.startswith("TO ANSWER, reply"):
            break
        keep.append(line.rstrip())
    return "\n".join(keep).strip()


def sender_is_real(msg, e):
    """The From line of an email can be typed by anyone. Trust it only when the receiving mail server's own
    check, the topmost Authentication-Results header, says dmarc=pass, or spf=pass and dkim=pass together.
    Headers further down may have been written by the sender, so they are not read."""
    heads = msg.get_all("Authentication-Results", [])
    top = str(heads[0]).lower() if heads else ""
    if "dmarc=fail" in top or "spf=fail" in top or "dkim=fail" in top:
        return False
    if "dmarc=pass" in top or ("spf=pass" in top and "dkim=pass" in top):
        return True
    return str(e.get("APPROVAL_REQUIRE_AUTH", "1")).strip() == "0"


def decide(text):
    m = re.match(r"\W*([A-Za-z]+)\W*(.*)", text, flags=re.S)
    if not m:
        return None, text
    return WORDS.get(m.group(1).lower()), m.group(2).strip()


def cmd_poll(a):
    import notify
    e = env()
    pending = {r["id"]: r for r in records("pending")}
    if not pending:
        print("nothing is waiting for an answer"); return
    if not e.get("SMTP_APP_PASSWORD"):
        sys.exit("no SMTP_APP_PASSWORD in .env: cannot read the mailbox")
    allowed = {x.strip().lower() for x in (e.get("APPROVERS") or e.get("NOTIFY_TO") or e["SMTP_USER"]).split(",") if x.strip()}
    box = imaplib.IMAP4_SSL(e.get("IMAP_HOST", "imap.gmail.com"), int(e.get("IMAP_PORT", 993)), timeout=60)
    box.login(e["SMTP_USER"], e["SMTP_APP_PASSWORD"])
    box.select("INBOX")
    done = 0
    for rid, rec in pending.items():
        since = dt.datetime.fromisoformat(rec["asked_at"]).strftime("%d-%b-%Y")
        seen = set(rec.get("seen_ids", []))
        typ, data = box.search(None, "SINCE", since, "SUBJECT", f'"{rid}"')
        for num in (data[0].split() if typ == "OK" and data and data[0] else []):
            typ, raw = box.fetch(num, "(BODY.PEEK[])")
            if typ != "OK":
                continue
            msg = email.message_from_bytes(raw[0][1], policy=email.policy.default)
            subject = str(msg.get("Subject", ""))
            mid = str(msg.get("Message-ID", "")) or f"n{num.decode()}"
            if mid in seen:
                continue
            seen.add(mid); rec["seen_ids"] = sorted(seen); save(rec)
            if msg.get("X-Channel-Automation") or not re.match(r"\s*(re|aw|sv)\s*:", subject, flags=re.I):
                continue                                    # our own request sitting in the inbox, not a reply
            sender = parseaddr(str(msg.get("From", "")))[1].lower()
            if sender not in allowed or not sender_is_real(msg, e):
                notify.send(f"[ALERT] ignored a reply about {rid}", f"A reply to the approval request {rid} came from {sender!r}, "
                            "which is not an approved address (or failed the sender check). It was ignored.")
                continue
            status, note = decide(first_text(msg))
            if not status:
                notify.send(f"Answer not understood (request {rid})",
                            "Please reply again to the original email and start with one word: APPROVE, CHANGES or REJECT.")
                continue
            rec.update(status=status, note=note, answered_at=now(), answered_by=sender); save(rec); done += 1
            import calendar_sync
            calendar_sync.send('approved' if status == 'approved' else 'rejected' if status == 'rejected' else 'info', f"{status.replace('_', ' ')}: {rec['kind']}: {rec['title']}", minutes=15, desc='Your note:\n' + (note or '(none)'))
            nxt = {"approved": "The change will be committed and pushed by the next scheduled run.", "changes_requested": "The next run fixes it and asks you again.",
                   "rejected": "It will not be applied, and not proposed again for 90 days."}[status]
            notify.send(f"Recorded: {status.replace('_', ' ').upper()} for {rec['title']}"[:180],
                        f"Your answer for {Path(rec['file']).name} is recorded as {status.replace('_', ' ')}.\n{nxt}\n\nYour note:\n{note or '(none)'}")
            print(f"{rid}: {status}")
            break
    box.logout()
    print(f"{done} answer(s) recorded, {len(pending) - done} still waiting")


def cmd_status(a):
    rows = records()
    if a.project:
        rows = [r for r in rows if Path(r["project"]).name == Path(a.project).name]
    if not rows:
        print("no approval requests yet"); return
    for r in rows:
        print(f"{r['id']}  {r['status']:<18} {r['kind']:<8} {Path(r['project']).name}  asked {r['asked_at'][:16]}"
              + (f"  note: {r['note'][:60]!r}" if r.get("note") else ""))


def cmd_remind(a):
    import notify
    n = 0
    for r in records("pending"):
        age_h = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(r["asked_at"])).total_seconds() / 3600
        if age_h >= 24 * (r.get("reminders", 0) + 1) and r.get("reminders", 0) < 3:
            notify.send(f"Reminder: [APPROVE? {r['id']}] {r['kind']}: {r['title']}"[:180],
                        f"Still waiting for your answer on the {r['kind']} of {Path(r['project']).name} (asked {r['asked_at'][:16]} UTC).\n"
                        f"Reply to the ORIGINAL email whose subject holds [APPROVE? {r['id']}], starting with APPROVE, CHANGES or REJECT.")
            r["reminders"] = r.get("reminders", 0) + 1; save(r); n += 1
    print(f"{n} reminder(s) sent")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("request"); r.add_argument("--kind", choices=KINDS, default="change"); r.add_argument("--diff")
    r.add_argument("--file"); r.add_argument("--note"); r.set_defaults(fn=cmd_request)
    sub.add_parser("poll").set_defaults(fn=cmd_poll)
    s = sub.add_parser("status"); s.add_argument("project", nargs="?"); s.set_defaults(fn=cmd_status)
    sub.add_parser("remind").set_defaults(fn=cmd_remind)
    a = p.parse_args(); a.fn(a)
