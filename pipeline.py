#!/usr/bin/env python3
"""Run the channel analysis one step at a time, or see what each step does.

  python pipeline.py list                      every step: what it is and what it leaves
  python pipeline.py show <step>               one step in full: command, rule, output
  python pipeline.py run <step> [args]         run one step alone (tool steps run here; agent steps print or start Claude Code)
  python pipeline.py swarm list                the review seat
  python pipeline.py doctor                    check that ffmpeg, the Python environment and the skills are in place

A "tool" step is a Python program in tools/ and runs by itself. An "agent" step is a skill in skills/ that Claude Code
follows (it needs judgement: reading the gap report, looking at thumbnails, writing a rule change). For an agent step,
`run` prints the exact prompt; add --agent to start Claude Code with it (`claude -p`).
"""
import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = str(ROOT / ".venv/bin/python") if (ROOT / ".venv/bin/python").exists() else sys.executable

# name, phase, kind, what it does, command (tool) or prompt (agent), rule file, gate, outputs
STEPS = [
    ("policy", "1 Collect", "tool", "Check YouTube's policy pages for changes since the last run.",
     "{py} tools/policy_watch.py", "docs/00_YOUTUBE_PLATFORM_RULES.md", "A rule change comes before any finding.", ["research/policy/"]),
    ("niche", "1 Collect", "tool", "Pull the niche's recent videos, long and Shorts, into the database. Pass the niche key.",
     "{py} tools/kpi_engine.py collect {args}", "docs/METHOD.md part 2", "Stops at a bot check; never gets around it.", ["data/kpis.db"]),
    ("channels", "1 Collect", "tool", "Find and track the best and fastest-growing channels of the niche. Pass the niche key.",
     "{py} tools/channel_intel.py scan {args}", "docs/METHOD.md part 2", "none", ["research/channels/"]),
    ("radar", "1 Collect", "tool", "Shorts with 3 times their channel's usual views. Pass the channel key.",
     "{py} tools/shorts_radar.py {args}", "docs/METHOD.md part 2", "none", ["research/reach/"]),
    ("own-numbers", "1 Collect", "tool", "Your channel's public numbers and new comments.",
     "{py} tools/channel_kpis.py --comments 30", "docs/METHOD.md part 1", "none", ["research/my_kpis.csv", "research/my_comments.jsonl"]),
    ("private-numbers", "1 Collect", "tool", "Click-through rate, retention and traffic sources from YouTube Analytics (needs your own sign-in in secrets/).",
     "{py} tools/kpi_engine.py analytics", "docs/METHOD.md part 1", "Only with the owner's sign-in.", ["data/kpis.db"]),
    ("own", "2 Measure", "tool", "Measure every video of your channel aspect by aspect. Pass the channel key (add --deep for pace and loudness).",
     "{py} tools/aspects.py own {args}", "docs/METHOD.md part 3", "none", ["research/aspects/"]),
    ("bench", "2 Measure", "tool", "Measure the niche's winners and what is trending the same way. Pass the channel key and --format long|short.",
     "{py} tools/aspects.py bench {args}", "docs/METHOD.md part 3", "Only public pages, captions and thumbnails.", ["research/aspects/"]),
    ("scripts", "2 Measure", "tool", "How the winners' scripts are built: pace, hooks, re-hooks. Pass the niche key.",
     "{py} tools/script_study.py {args}", "docs/METHOD.md part 3", "Structure only, never wording.", ["research/scripts/"]),
    ("gaps", "3 Compare", "tool", "Yours against winners and trending, feature by feature. Pass the channel key and --format long|short.",
     "{py} tools/gap_report.py {args}", "docs/METHOD.md part 4", "Below the minimum counts a gap is 'too few to act on'.", ["research/analysis/"]),
    ("model", "3 Compare", "tool", "Which title, length, time and tag features go with views a day in the niche now, and what changed lately. Pass the niche key.",
     "{py} tools/kpi_engine.py model {args}", "docs/METHOD.md part 4", "none", ["data/"]),
    ("compare", "3 Compare", "tool", "Your channel against the best and the growing channels. Pass the channel key.",
     "{py} tools/growth_lab.py compare {args}", "docs/METHOD.md part 4", "none", ["research/runs/"]),
    ("review", "4 Decide", "agent", "The whole review: collect, measure, compare, look by eye, the skeptic, the written review, one test for the next video.",
     "/channel-review {args}", "skills/channel-review/SKILL.md", "No finding stronger than its evidence.", ["research/analysis/"]),
    ("propose", "4 Decide", "tool", "One proposal file per gap that is strong and repeated. Pass the channel key and --format long|short.",
     "{py} tools/proposals.py new {args}", "docs/METHOD.md part 5", "Strength 'act' and seen in 2 runs in a row.", ["proposals/"]),
    ("improve", "5 Improve", "agent", "Write the exact rule change in the long-form or Shorts repo on a branch, check it, ask the owner; push only after APPROVE.",
     "/improve-repos", "skills/improve-repos/SKILL.md", "Nothing is pushed without the owner's APPROVE for that proposal.", ["proposals/"]),
    ("due", "5 Improve", "tool", "Applied changes whose effect should now be measured.",
     "{py} tools/proposals.py due", "docs/METHOD.md part 6", "5 new videos under the changed rule.", []),
]
BY = {s[0]: s for s in STEPS}


def fill(text, project, args):
    slug = Path(project).name if project else "<slug>"
    return (text.replace("{py}", PY).replace("{project}", f'"{project}"' if project else "projects/<slug>")
            .replace("{slug}", slug).replace("{args}", " ".join(f'"{a}"' for a in args)))


def cmd_list():
    phase = None
    for name, ph, kind, what, *_ in STEPS:
        if ph != phase:
            phase = ph; print(f"\n{ph}")
        print(f"  {name:<16} {kind:<6} {what}")
    print("\nRun one:  python pipeline.py run <step> <arguments>      Details:  python pipeline.py show <step>")


def cmd_show(name):
    if name not in BY:
        sys.exit(f"no step called {name!r}. See: python pipeline.py list")
    n, ph, kind, what, cmd, rule, gate, outs = BY[name]
    print(f"{n}  ({ph}, {kind} step)\n\n{what}\n")
    print(("Command:  " if kind == "tool" else "Prompt for Claude Code:  ") + fill(cmd, None, ["<arguments>"] if "{args}" in cmd else []))
    print(f"Rule:     {rule}\nGate:     {gate}\nLeaves:   {', '.join(outs) or 'a printed report'}")


def cmd_run(name, rest):
    if name not in BY:
        sys.exit(f"no step called {name!r}. See: python pipeline.py list")
    n, ph, kind, what, cmd, rule, gate, outs = BY[name]
    use_agent = "--agent" in rest
    rest = [a for a in rest if a != "--agent"]
    project = None
    if "{project}" in cmd:
        if not rest:
            sys.exit(f"{n} needs a project folder: python pipeline.py run {n} projects/<slug>")
        project, rest = str(Path(rest[0]).resolve()), rest[1:]
        if not Path(project).is_dir():
            sys.exit(f"project folder not found: {project}")
    if "{args}" in cmd and not rest:
        sys.exit(f"{n} needs arguments. See: python pipeline.py show {n}")
    line = fill(cmd, project, rest) + ("" if "{args}" in cmd or not rest else " " + " ".join(rest))
    print(f"[{n}] {what}\n[{n}] gate: {gate}")
    if kind == "tool":
        print(f"[{n}] $ {line}\n")
        code = subprocess.run(line, shell=True, cwd=ROOT).returncode
        print(f"\n[{n}] {'done' if code == 0 else 'FAILED (exit ' + str(code) + ')'}. Leaves: {', '.join(outs) or 'the report above'}")
        sys.exit(code)
    if use_agent:
        if not shutil.which("claude"):
            sys.exit("the `claude` command is not installed. Open Claude Code in this folder and type the prompt below.\n\n  " + line)
        sys.exit(subprocess.run(["claude", "-p", line], cwd=ROOT).returncode)
    print(f"\nThis is an agent step. Open Claude Code in this folder and type:\n\n  {line}\n\nOr let this script start it:  python pipeline.py run {n} --agent")


def seats():
    return {f.stem: f for f in sorted((ROOT / "agents").glob("*.md"))}


def groups():
    return {"channel-review": sorted(seats())}


def cmd_swarm(rest):
    s = seats()
    if not rest or rest[0] == "list":
        for group, names in groups().items():
            print(f"\n{group}" + ("" if group == "both" else f"  (skill: /{group})"))
            for name in names:
                if name in s:
                    f = s[name]
                    desc = next((l[13:].strip('"') for l in f.read_text().split("\n") if l.startswith("description: ")), "")
                    print(f"  {name:<28} {desc.split('. ', 2)[1] if desc.count('. ') > 1 else desc}")
        print("\nRead one:  python pipeline.py swarm show <seat>     Personas: agents/")
        return
    if rest[0] == "show" and len(rest) > 1:
        if rest[1] not in s:
            sys.exit(f"no seat called {rest[1]!r}. See: python pipeline.py swarm list")
        print(s[rest[1]].read_text())
        return
    sys.exit("usage: python pipeline.py swarm list | swarm show <seat>")


def cmd_doctor():
    rows = [("ffmpeg", bool(shutil.which("ffmpeg")), "sudo apt-get install -y ffmpeg, or brew install ffmpeg"),
            ("Python environment (.venv)", (ROOT / ".venv/bin/python").exists(), "./setup.sh"),
            ("private settings file (.env)", (ROOT / ".env").exists(), "cp config/env.example .env"),
            ("a channel with its address", any(json.loads(f.read_text()).get("channel_url") for f in (ROOT / "config/channels").glob("*.json")), "copy config/channels/your-channel.json, name it for your channel, fill in channel_url"),
            ("the long-form repo beside this one", (ROOT / "../youtube-long-form-automation").exists(), "git clone it next to this folder, or edit config/targets.json"),
            ("the Shorts repo beside this one", (ROOT / "../youtube-shorts-automation").exists(), "git clone it next to this folder, or edit config/targets.json"),
            ("skills installed in .claude/skills", (ROOT / ".claude/skills/channel-review").exists(), "./setup.sh"),
            ("Claude Code CLI (for agent steps)", bool(shutil.which("claude")), "https://code.claude.com/docs")]
    for name, ok, fix in rows:
        print(f"  {'ok     ' if ok else 'MISSING'} {name}" + ("" if ok else f"   ->  {fix}"))
    sys.exit(0 if all(r[1] for r in rows[:2]) else 1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__)
    elif a[0] == "list":
        cmd_list()
    elif a[0] == "show" and len(a) > 1:
        cmd_show(a[1])
    elif a[0] == "run" and len(a) > 1:
        cmd_run(a[1], a[2:])
    elif a[0] == "swarm":
        cmd_swarm(a[1:])
    elif a[0] == "doctor":
        cmd_doctor()
    else:
        sys.exit(__doc__)
