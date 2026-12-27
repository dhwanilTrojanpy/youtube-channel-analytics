#!/usr/bin/env python3
"""Turn confirmed gaps into proposals for a rule change, and keep track of each one until the owner decides.

  .venv/bin/python tools/proposals.py new <channel-key> [--format long|short]   one proposal file per confirmed gap
  .venv/bin/python tools/proposals.py list [status]
  .venv/bin/python tools/proposals.py set <id> approved|rejected|applied|measured ["note"]
  .venv/bin/python tools/proposals.py due                                          applied proposals whose effect should now be measured

A gap becomes a proposal only when the gap report marks it "act" and it was seen in as many runs in a row as
config/targets.json asks (confirm_runs). One proposal changes one thing, so its effect can be measured afterwards.
Each proposal is a file in proposals/ with: the finding and its numbers, the rule file it points at (config/targets.json),
an empty "Proposed change" for the /improve-repos skill to write, and a status line:
  pending   written, waiting for the change to be drafted and for the owner
  approved  the owner said yes (by email reply or in person); the change may be committed and pushed
  rejected  the owner said no; never proposed again for 90 days
  applied   committed and pushed, with the commit id; the videos made after it are the test
  measured  the next gap report after 5 new videos says whether the gap closed
Nothing here edits another repo or pushes anything.
"""
import datetime as dt, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "proposals"; AN = ROOT / "research/analysis"


def load():
    out = []
    for f in sorted(DIR.glob("P*.md")):
        t = f.read_text(); m = re.search(r"^status: (\w+)", t, re.M); k = re.search(r"^key: (.+)$", t, re.M); d = re.search(r"^date: (.+)$", t, re.M)
        out.append({"id": f.stem.split("_")[0], "file": f, "status": m.group(1) if m else "pending", "key": k.group(1) if k else "", "date": d.group(1) if d else ""})
    return out


def cmd_new(key, fmt):
    cfg = json.loads((ROOT / "config/targets.json").read_text()); need = cfg["evidence"]["confirm_runs"]
    reports = sorted(AN.glob(f"*_{key}_{fmt}.json"))
    if not reports:
        sys.exit(f"no gap report yet. Run: tools/gap_report.py {key} --format {fmt}")
    rep = json.loads(reports[-1].read_text()); DIR.mkdir(exist_ok=True); have = load(); made = 0
    for g in rep["gaps"]:
        gkey = f"{fmt}:{g['feature']}:{g['gap']}"
        if g["strength"] != "act" or g.get("runs_in_a_row", 1) < need:
            continue
        old = [p for p in have if p["key"] == gkey]
        if any(p["status"] in ("pending", "approved", "applied") for p in old):
            continue
        if any(p["status"] == "rejected" and p["date"] > (dt.date.today() - dt.timedelta(days=90)).isoformat() for p in old):
            continue
        n = len(load()) + 1; pid = f"P{n:03d}"; w = g["winners"]; t = g.get("trending")
        target = cfg["aspects"][fmt].get(g["aspect"], ""); repo = cfg["repos"][fmt]["path"]
        unit = "%" if g["bool"] else ""
        head = f"{g['plain']}: {g['gap']} than in the winners' videos" if g["bool"] else f"{g['plain']} is {g['gap']} than the winners'"
        text = f"""# {pid}: {head}

status: pending
key: {gkey}
date: {dt.date.today().isoformat()}
target_repo: {repo}
target_file: {target}

## Finding

| | Value | Videos |
|---|---|---|
| Yours (middle value) | {g['own']}{unit} | {g['n_own']} |
| Winners (middle value{'' if g['bool'] else ', middle half'}) | {w['mid']}{unit}{'' if g['bool'] else f" ({w['low']} to {w['high']})"} | {w['n']} |
| Trending in the last 45 days | {str(t['mid']) + unit if t else 'not measured'} | {t['n'] if t else 0} |

Seen in {g.get('runs_in_a_row', 1)} gap reports in a row. Source: `{reports[-1].relative_to(ROOT)}`.

## What it does not prove

This is a difference between your videos and the winners', not a cause. Before proposing a change, the improve step
must look at three winners and three of your videos by eye and say whether the difference is real in what a viewer sees.

## Proposed change

_(written by /improve-repos: the exact rule text to add or change in `{target}`, in one sentence a builder can follow
and a check can test. One change only.)_

## How we will know

After 5 new videos made under the changed rule, `tools/gap_report.py {key} --format {fmt}` should show
"{g['plain']}" inside the winners' middle half, and views a day should not be lower than the 5 videos before.
If it is not, the change is reverted and this file says so.

## Decision

_(the owner's answer, word for word, with the date)_
"""
        slug = re.sub(r"[^a-z0-9]+", "-", g["feature"].lower()).strip("-")
        (DIR / f"{pid}_{fmt}_{slug}.md").write_text(text); made += 1; print("wrote", f"proposals/{pid}_{fmt}_{slug}.md")
    print(f"{made} new proposal(s). Gaps need strength 'act' and {need} runs in a row to become one.")


def cmd_list(status=None):
    for p in load():
        if not status or p["status"] == status:
            print(f"{p['id']}  {p['status']:<9} {p['date']}  {p['file'].name}")


def cmd_set(pid, status, note=""):
    if status not in ("approved", "rejected", "applied", "measured", "pending"):
        sys.exit("status must be approved, rejected, applied, measured or pending")
    p = next((p for p in load() if p["id"] == pid), None)
    if not p:
        sys.exit(f"no proposal {pid}")
    t = re.sub(r"^status: \w+", f"status: {status}", p["file"].read_text(), count=1, flags=re.M)
    t += f"\n- {dt.datetime.now().isoformat(timespec='minutes')} {status}" + (f": {note}" if note else "") + "\n"
    p["file"].write_text(t); print(pid, "is now", status)


def cmd_due():
    for p in load():
        if p["status"] == "applied":
            print(f"{p['id']} was applied; measure it once 5 new videos exist: {p['file'].name}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "new" and len(a) > 1:
        cmd_new(a[1], a[a.index("--format") + 1] if "--format" in a else "long")
    elif a[0] == "list":
        cmd_list(a[1] if len(a) > 1 else None)
    elif a[0] == "set" and len(a) > 2:
        cmd_set(a[1], a[2], a[3] if len(a) > 3 else "")
    elif a[0] == "due":
        cmd_due()
    else:
        sys.exit(__doc__)
