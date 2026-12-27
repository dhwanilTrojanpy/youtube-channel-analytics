#!/usr/bin/env python3
"""Compare your own videos with the niche's winners and with what is trending now, aspect by aspect, and name the gaps.

  .venv/bin/python tools/gap_report.py <channel-key> [--format long|short]

Reads research/aspects/*.json (made by tools/aspects.py own / bench). For every measured feature it puts side by side:
  yours      the middle value of your videos (median), and how many videos that is
  winners    the middle value and the middle half (25th to 75th percentile) of the niche's best videos by views per subscriber
  trending   the same for videos of the last 45 days with the most views a day
A feature is a GAP when your middle value lies outside the winners' middle half (numbers) or differs by 25 points or more
(yes/no features). Inside your own channel it also ranks which features go with more views a day (rank correlation),
when there are enough videos.

It also keeps the honest part: with fewer videos than config/targets.json asks for, a gap is listed as "too few to act
on". A gap is a difference, not a cause: winners may differ for reasons this tool cannot see (topic, age, luck).
Writes research/analysis/<date>_<key>_<format>.md and .json, and research/analysis/history.json (which gaps repeat).
"""
import argparse, datetime as dt, json, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASP = ROOT / "research/aspects"; OUT = ROOT / "research/analysis"
SECTIONS = [("title_aspect", "Title"), ("thumbnail", "Thumbnail"), ("script", "Script (from captions)"), ("packaging", "Length, description, tags"), ("deep", "Pace and loudness (own videos, --deep)")]
PLAIN = {"words": "words in the title", "chars": "characters in the title", "has_number": "title has a number", "is_question": "title is a question", "starts_how_why": "title starts with how, why, what or who",
         "has_caps_word": "title has a word in capitals", "power_words": "strong words in the title", "has_colon_or_dash": "title has a colon or dash",
         "brightness": "thumbnail brightness (0 to 1)", "contrast": "thumbnail contrast", "colour_strength": "thumbnail colour strength", "dark_share": "share of the thumbnail that is very dark",
         "bright_share": "share that is very bright", "busy": "how busy the thumbnail is (edges)", "accent_share": "share of strongly coloured area",
         "wpm": "words a minute", "sentence_len": "words per sentence", "questions_pm": "questions a minute", "you_pm": "'you' a minute", "rehooks_pm": "re-hooks a minute",
         "numbers_pm": "numbers a minute", "hook_words_30s": "words in the first 30 seconds", "hook_has_question": "a question in the first 30 seconds", "hook_has_number": "a number in the first 30 seconds",
         "hook_has_you": "'you' in the first 30 seconds", "seconds": "length in seconds", "desc_chars": "description length", "desc_links": "links in the description", "chapters": "chapters",
         "tags": "tags", "hashtags": "hashtags", "cuts_per_min": "picture changes a minute", "loudness_lufs": "loudness (LUFS)", "loudness_range": "loudness range"}


def q(xs, p):
    xs = sorted(xs); k = (len(xs) - 1) * p; f = int(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def rank_corr(xs, ys):
    def ranks(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
            for k in range(i, j + 1): r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    a, b = ranks(xs), ranks(ys); ma, mb = st.mean(a), st.mean(b)
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** .5
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / den if den else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); ap.add_argument("key"); ap.add_argument("--format", default="long", choices=["long", "short"]); a = ap.parse_args()
    need = json.loads((ROOT / "config/targets.json").read_text())["evidence"]
    recs = [json.loads(f.read_text()) for f in ASP.glob("*.json")] if ASP.exists() else []
    recs = [r for r in recs if r.get("format") == a.format]
    own = [r for r in recs if r.get("own") and r.get("channel_key") == a.key]
    groups = {"winners": [r for r in recs if "winners" in r.get("groups", [])], "trending": [r for r in recs if "trending" in r.get("groups", [])]}
    if not own:
        sys.exit(f"no measured {a.format} videos for {a.key}. Run: tools/aspects.py own {a.key}")
    enough_own, enough_bench = len(own) >= need["own_videos_min"], len(groups["winners"]) >= need["bench_videos_min"]
    gaps, rows = [], {}
    for sec, label in SECTIONS:
        feats = sorted({k for r in recs for k in (r.get(sec) or {}) if k != "colour_family"})
        for ft in feats:
            val = lambda rs: [r[sec][ft] for r in rs if r.get(sec) and r[sec].get(ft) is not None]
            mine = val(own)
            if not mine:
                continue
            is_bool = all(isinstance(v, bool) for v in mine); row = {"section": label, "aspect": sec, "feature": ft, "plain": PLAIN.get(ft, ft), "bool": is_bool, "n_own": len(mine)}
            row["own"] = round(100 * sum(mine) / len(mine)) if is_bool else round(st.median(mine), 3)
            for g, rs in groups.items():
                v = val(rs)
                if len(v) >= 4:
                    row[g] = {"n": len(v), "mid": round(100 * sum(v) / len(v)) if is_bool else round(st.median(v), 3)}
                    if not is_bool:
                        row[g].update(low=round(q(v, .25), 3), high=round(q(v, .75), 3))
            w = row.get("winners")
            if w:
                if is_bool and abs(row["own"] - w["mid"]) >= 25:
                    row["gap"] = "more often" if row["own"] > w["mid"] else "less often"
                elif not is_bool and not (w["low"] <= row["own"] <= w["high"]) and w["high"] > w["low"]:
                    row["gap"] = "higher" if row["own"] > w["high"] else "lower"
                    row["size"] = round(abs(row["own"] - w["mid"]) / (w["high"] - w["low"]), 2)
            if row.get("gap"):
                row["strength"] = "act" if enough_own and enough_bench and w["n"] >= need["bench_videos_min"] and len(mine) >= need["own_videos_min"] else "too few to act on"
                gaps.append(row)
            rows.setdefault(label, []).append(row)
    drivers = []
    if enough_own:
        for sec, _ in SECTIONS:
            for ft in sorted({k for r in own for k in (r.get(sec) or {}) if k != "colour_family"}):
                pairs = [(float(r[sec][ft]), r["results"]["views_per_day"]) for r in own if r.get(sec) and r[sec].get(ft) is not None and r.get("results")]
                if len(pairs) >= need["own_videos_min"] and len({p[0] for p in pairs}) > 2:
                    drivers.append({"feature": ft, "plain": PLAIN.get(ft, ft), "n": len(pairs), "rank_corr": round(rank_corr(*zip(*pairs)), 2)})
        drivers.sort(key=lambda d: -abs(d["rank_corr"]))
    day = dt.date.today().isoformat(); OUT.mkdir(parents=True, exist_ok=True)
    hist_f = OUT / "history.json"; hist = json.loads(hist_f.read_text()) if hist_f.exists() else []
    hist = [h for h in hist if not (h["date"] == day and h["key"] == a.key and h["format"] == a.format)]
    prev = [h for h in hist if h["key"] == a.key and h["format"] == a.format]
    for g in gaps:
        g["runs_in_a_row"] = 1
        for h in reversed(prev):
            if f"{g['feature']}:{g['gap']}" in h["gaps"]: g["runs_in_a_row"] += 1
            else: break
    hist.append({"date": day, "key": a.key, "format": a.format, "gaps": [f"{g['feature']}:{g['gap']}" for g in gaps]}); hist_f.write_text(json.dumps(hist, indent=1))
    res = own_results = [r["results"] for r in own if r.get("results")]
    summary = {"date": day, "channel": a.key, "format": a.format, "n_own": len(own), "n_winners": len(groups["winners"]), "n_trending": len(groups["trending"]),
               "own_median_views_per_day": round(st.median([r["views_per_day"] for r in res]), 1) if res else None,
               "own_median_like_rate": round(st.median([r["like_rate"] for r in res]), 2) if res else None,
               "enough_own": enough_own, "enough_bench": enough_bench}
    gaps.sort(key=lambda g: (g["strength"] != "act", -g.get("runs_in_a_row", 1), -g.get("size", 0.5)))
    (OUT / f"{day}_{a.key}_{a.format}.json").write_text(json.dumps({"summary": summary, "gaps": gaps, "drivers": drivers[:12], "table": rows}, indent=1))
    f = lambda v, b: (f"{v}%" if b else f"{v:g}") if v is not None else "-"
    md = [f"# Gap report: {a.key}, {a.format} videos", f"_{day}_ · your videos: {len(own)} · winners: {len(groups['winners'])} · trending: {len(groups['trending'])}", ""]
    if not enough_own:
        md += [f"> **Too few of your own videos ({len(own)}, need {need['own_videos_min']}) to act on anything below.** The gaps are listed so you can watch them, not as findings.", ""]
    if not enough_bench:
        md += [f"> **Too few benchmark videos ({len(groups['winners'])}, need {need['bench_videos_min']}).** Run `tools/kpi_engine.py collect <niche>` and `tools/aspects.py bench {a.key}` again.", ""]
    md += ["## Biggest gaps", "", "| # | What | Yours | Winners (middle half) | Trending | You are | Seen in runs | Read it as |", "|---|---|---|---|---|---|---|---|"]
    for i, g in enumerate(gaps[:15], 1):
        w = g["winners"]; t = g.get("trending")
        md.append(f"| {i} | {g['plain']} | {f(g['own'], g['bool'])} (n={g['n_own']}) | {f(w['mid'], g['bool'])}" + ("" if g["bool"] else f" ({w['low']:g} to {w['high']:g})") + f" (n={w['n']}) | {f(t['mid'], g['bool']) if t else '-'} | {g['gap']} | {g['runs_in_a_row']} | {g['strength']} |")
    if not gaps:
        md.append("| - | No feature of yours lies outside the winners' middle half. | | | | | | |")
    if drivers:
        md += ["", "## Inside your own channel: what goes with more views a day", "", "Rank correlation, from -1 to 1. Under about 0.4 either way, treat it as noise. It shows what moves together, not what causes what.", "", "| Feature | Correlation | Videos |", "|---|---|---|"]
        md += [f"| {d['plain']} | {d['rank_corr']:+.2f} | {d['n']} |" for d in drivers[:10]]
    for label, rs in rows.items():
        md += ["", f"## {label}", "", "| Feature | Yours | Winners | Trending |", "|---|---|---|---|"]
        md += [f"| {r['plain']} | {f(r['own'], r['bool'])} | {f(r['winners']['mid'], r['bool']) if r.get('winners') else '-'} | {f(r['trending']['mid'], r['bool']) if r.get('trending') else '-'} |" for r in rs]
    md += ["", "## What this cannot tell you", "", "- Why a winner won. Topic, timing, an existing audience and luck are not measured here.", "- Click-through rate and retention. Those are private: read them in YouTube Studio, or sign in for `tools/kpi_engine.py analytics`.",
           "- What is on a thumbnail (faces, words). Only light, colour and busyness are measured.", "- Music. Use `tools/study_video.py` on one winner and one of yours and compare the two timelines.",
           "", f"Next: `/channel-review {a.key}` reads this with the videos themselves and writes what to change; `/improve-repos` turns confirmed findings into proposed rule changes."]
    (OUT / f"{day}_{a.key}_{a.format}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:30])); print(f"\nwritten: {OUT / f'{day}_{a.key}_{a.format}.md'}")


if __name__ == "__main__":
    main()
