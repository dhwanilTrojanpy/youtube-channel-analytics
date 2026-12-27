#!/usr/bin/env python3
"""Measure one video aspect by aspect: title, thumbnail, script, packaging, results. Own videos and other people's alike.

  .venv/bin/python tools/aspects.py own <channel-key> [--max 60] [--deep]     every video of your channel (config/channels/<key>.json, channel_url)
  .venv/bin/python tools/aspects.py bench <channel-key> [--n 30] [--format long|short]   the niche's winners and what is trending now
  .venv/bin/python tools/aspects.py video <id-or-url> [--deep]                one video

Reads public pages only, slowly. Saves one file per video in research/aspects/<id>.json and the thumbnail in
research/thumbs/. A video measured in the last 20 hours is not fetched again (results change; the rest does not).

  title      words, characters, a number, a question mark, starts with how/why/what/who, a word in capitals, power words
  thumbnail  brightness, contrast, colour strength, share of very dark and very bright area, edge density (how busy it
             is), dominant colour family. Measured on the picture YouTube serves; words on it are not read.
  script     from the captions: words a minute, sentence length, questions, "you", re-hooks, numbers, how the first 30 s open
  packaging  length, description length and links, chapters, tags, hashtags
  results    views, views a day, like and comment rate, views per subscriber
  --deep     own videos only: downloads the video once and measures cuts a minute and loudness (LUFS, range).
             Music is not identified here; tools/study_video.py and tools/study_music.py do that for one video.
Nothing is copied from anyone: other channels' videos are measured, never downloaded (only their public thumbnail).
"""
import argparse, colorsys, datetime as dt, json, re, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
OUT = ROOT / "research/aspects"; THUMBS = ROOT / "research/thumbs"
POWER = ["secret", "untold", "real", "truth", "why", "how", "never", "biggest", "worst", "collapse", "lost", "hidden", "dark", "strange",
         "nobody", "actually", "only", "first", "last", "most", "mystery", "forgotten"]


def title_aspect(t):
    t = t or ""; plain = re.sub(r"#\w+", "", t)
    return {"words": len(re.findall(r"\w+", plain)), "chars": len(plain.strip()), "has_number": bool(re.search(r"\d", plain)), "is_question": "?" in plain,
            "starts_how_why": bool(re.match(r"(?i)\s*(how|why|what|who|when)\b", plain)), "has_caps_word": bool(re.search(r"\b[A-Z]{4,}\b", plain)),
            "power_words": sum(w in plain.lower().split() for w in POWER), "has_colon_or_dash": bool(re.search(r"[:\u2013\u2014|-] ", plain))}


def thumb_aspect(vid, d):
    import requests
    from PIL import Image, ImageFilter
    import numpy as np
    THUMBS.mkdir(parents=True, exist_ok=True); f = THUMBS / f"{vid}.jpg"
    if not f.exists():
        url = d.get("thumbnail") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        try:
            r = requests.get(url, timeout=25)
            if r.status_code != 200:
                return None
            f.write_bytes(r.content)
        except Exception:
            return None
    try:
        im = Image.open(f).convert("RGB").resize((320, 180))
    except Exception:
        return None
    a = np.asarray(im).astype("float32") / 255; lum = a @ np.array([.2126, .7152, .0722], dtype="float32")
    mx, mn = a.max(2), a.min(2); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    edges = np.asarray(im.convert("L").filter(ImageFilter.FIND_EDGES)).astype("float32") / 255
    strong = sat > 0.35; fam = "none"
    if strong.mean() > 0.04:
        r, g, b = a[strong].mean(0); h = colorsys.rgb_to_hsv(r, g, b)[0] * 360
        fam = "red" if h < 20 or h >= 340 else "orange" if h < 45 else "yellow" if h < 70 else "green" if h < 170 else "blue" if h < 260 else "purple"
    return {"brightness": round(float(lum.mean()), 3), "contrast": round(float(lum.std()), 3), "colour_strength": round(float(sat.mean()), 3),
            "dark_share": round(float((lum < .15).mean()), 3), "bright_share": round(float((lum > .85).mean()), 3),
            "busy": round(float((edges > .25).mean()), 3), "accent_share": round(float(strong.mean()), 3), "colour_family": fam}


def script_aspect(vid):
    import script_study
    rec = script_study.transcript(vid)
    if not rec or not rec.get("segments"):
        return None
    m = script_study.measure(rec)
    return {k: m[k] for k in ("wpm", "sentence_len", "questions_pm", "you_pm", "rehooks_pm", "numbers_pm", "hook_words_30s", "hook_has_question", "hook_has_number", "hook_has_you")}


def deep_aspect(vid):
    """Own videos only. Cuts a minute and loudness, from one low-resolution download that is deleted afterwards."""
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "v.mp4"
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "-f", "bv*[height<=360]+ba/b[height<=360]/b", "--merge-output-format", "mp4", "-o", str(f), f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True)
        if r.returncode or not f.exists():
            return None
        e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vf", "select='gt(scene,0.30)',showinfo", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        cuts = len(re.findall(r"pts_time:", e)); s = e[e.rfind("Summary"):]
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout or 0)
        g = lambda k: float(re.search(k + r"\s+(-?[\d.]+)", s).group(1)) if re.search(k + r"\s+(-?[\d.]+)", s) else None
        return {"cuts_per_min": round(cuts / max(dur / 60, .1), 1), "loudness_lufs": g("I:"), "loudness_range": g("LRA:")}


def measure(vid, own=False, deep=False, fmt=None, channel_key=None, group=None):
    import research
    OUT.mkdir(parents=True, exist_ok=True); f = OUT / f"{vid}.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    if old and time.time() - f.stat().st_mtime < 20 * 3600 and (not deep or old.get("deep")):
        if group and group not in old.get("groups", []):
            old.setdefault("groups", []).append(group); f.write_text(json.dumps(old, indent=1))
        return old
    d = research.details(vid)
    if not d:
        return None
    k = research.kpis(d, dt.date.today()); desc = d.get("description") or ""; dur = d.get("duration") or 0
    rec = {"id": vid, "title": d.get("title"), "channel": d.get("channel"), "own": own, "channel_key": channel_key,
           "format": fmt or ("short" if 0 < dur <= 75 else "long"), "upload_date": d.get("upload_date"), "measured": dt.datetime.now().isoformat(timespec="minutes"),
           "groups": sorted(set(old.get("groups", []) + ([group] if group else []))),
           "results": {"views": k["views"], "views_per_day": k["views_per_day"], "like_rate": k["like_rate"], "comment_rate": k["comment_rate"], "views_per_sub": k["outlier"], "age_days": k["age_days"], "subs": k["subs"]},
           "title_aspect": title_aspect(d.get("title")),
           "packaging": {"seconds": dur, "desc_chars": len(desc), "desc_links": len(re.findall(r"https?://", desc)), "chapters": len(d.get("chapters") or []), "tags": len(d.get("tags") or []), "hashtags": len(re.findall(r"#\w+", desc + " " + (d.get("title") or "")))},
           "thumbnail": thumb_aspect(vid, d), "script": script_aspect(vid), "deep": old.get("deep")}
    if deep and own:
        rec["deep"] = deep_aspect(vid)
    f.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def channel_cfg(key):
    return json.loads((ROOT / f"config/channels/{key}.json").read_text())


def cmd_own(a):
    import research
    cfg = channel_cfg(a.key); url = (cfg.get("channel_url") or "").rstrip("/")
    if not url:
        sys.exit(f"config/channels/{a.key}.json has no channel_url yet. Add your channel's address there.")
    n = 0
    for tab, fmt in (("/videos", "long"), ("/shorts", "short")):
        try:
            with research.ydl({"extract_flat": True, "playlistend": a.max}) as y:
                info = y.extract_info(url + tab, download=False) or {}
        except Exception as e:  # a channel with no Shorts tab, or a bot check
            print(f"[own] {tab}: could not be read ({str(e)[:80]})"); continue
        for e in info.get("entries") or []:
            if e and e.get("id"):
                r = measure(e["id"], own=True, deep=a.deep, fmt=fmt, channel_key=a.key)
                n += bool(r); print(f"[own] {fmt:5s} {e['id']} {(r or {}).get('title', 'not readable')!s:.70}", flush=True); time.sleep(2)
    print(f"{n} own video(s) measured into {OUT}")


def cmd_bench(a):
    cfg = channel_cfg(a.key); niche = cfg["niche_key"]; ids = {}
    db = ROOT / "data/kpis.db"
    if db.exists():
        c = sqlite3.connect(db); now = time.time(); dur = "duration > 75" if a.format == "long" else "duration > 0 and duration <= 75"
        try:
            rows = c.execute(f"select id, views, subs, upload_ts from videos where niche=? and kind='comp' and {dur} and views > 0", (niche,)).fetchall()
        except sqlite3.OperationalError:
            rows = []
        win = sorted((r for r in rows if r[2]), key=lambda r: -r[1] / max(r[2], 1))[: a.n]
        fresh = sorted((r for r in rows if r[3] and now - r[3] < 45 * 86400), key=lambda r: -r[1] / max(1, (now - r[3]) / 86400))[: a.n]
        ids.update({r[0]: "winners" for r in win}); ids.update({r[0]: "trending" for r in fresh})
    if a.format == "short":
        radar = sorted((ROOT / "research/reach").glob(f"*_{a.key}_radar.json"))
        if radar:
            for x in json.loads(radar[-1].read_text()).get("outliers", json.loads(radar[-1].read_text()).get("found", []))[: a.n]:
                ids[x["id"]] = "trending"
    if not ids:
        sys.exit(f"no benchmark videos yet for niche {niche!r}. Run first: tools/kpi_engine.py collect {niche}" + ("  and  tools/shorts_radar.py " + a.key if a.format == "short" else ""))
    n = 0
    for vid, group in ids.items():
        r = measure(vid, fmt=a.format, group=group); n += bool(r)
        print(f"[bench] {group:8s} {vid} {(r or {}).get('title', 'not readable')!s:.70}", flush=True); time.sleep(2)
    print(f"{n} benchmark video(s) measured ({sum(v == 'winners' for v in ids.values())} winners, {sum(v == 'trending' for v in ids.values())} trending)")


def cmd_video(a):
    vid = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", a.id); vid = vid.group(1) if vid else a.id
    print(json.dumps(measure(vid, own=a.deep, deep=a.deep), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("own"); o.add_argument("key"); o.add_argument("--max", type=int, default=60); o.add_argument("--deep", action="store_true"); o.set_defaults(fn=cmd_own)
    b = sub.add_parser("bench"); b.add_argument("key"); b.add_argument("--n", type=int, default=30); b.add_argument("--format", default="long", choices=["long", "short"]); b.set_defaults(fn=cmd_bench)
    v = sub.add_parser("video"); v.add_argument("id"); v.add_argument("--deep", action="store_true"); v.set_defaults(fn=cmd_video)
    a = ap.parse_args(); a.fn(a)
