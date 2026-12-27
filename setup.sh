#!/bin/bash
# One-time installer. Everything stays inside this folder except:
#   - uv (a small Python manager) in ~/.local/bin, if it is missing
#   - ffmpeg (Homebrew on a Mac, the system package manager on Linux), ONLY if missing and only with FFMPEG_AUTO=1
# Safe to run again: it skips what is already done.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"
say_step() { printf "\n\033[1m==> %s\033[0m\n" "$1"; }

say_step "1/5 Checking ffmpeg (video encoder)"
if ! command -v ffmpeg >/dev/null; then
  if command -v brew >/dev/null && [ "${FFMPEG_AUTO:-0}" = "1" ]; then
    brew install ffmpeg
  elif command -v brew >/dev/null; then
    echo "ffmpeg is missing. It is a system-wide install: run 'brew install ffmpeg' (or re-run with FFMPEG_AUTO=1 ./setup.sh)."; exit 2
  elif [ "$(uname -s)" = "Linux" ]; then
    if command -v apt-get >/dev/null; then HOW="sudo apt-get update && sudo apt-get install -y ffmpeg"
    elif command -v dnf >/dev/null; then HOW="sudo dnf install -y ffmpeg"
    elif command -v pacman >/dev/null; then HOW="sudo pacman -S --noconfirm ffmpeg"
    else HOW=""; fi
    if [ -n "$HOW" ] && [ "${FFMPEG_AUTO:-0}" = "1" ]; then
      bash -c "$HOW"
    elif [ -n "$HOW" ]; then
      echo "ffmpeg is missing. It is a system-wide install: run '$HOW' (or re-run with FFMPEG_AUTO=1 ./setup.sh)."; exit 2
    else
      echo "ffmpeg is missing. Install it with your system's package manager, then run ./setup.sh again."; exit 2
    fi
  else
    echo "Please install Homebrew (https://brew.sh) and then: brew install ffmpeg"; exit 1
  fi
fi
ffmpeg -version | head -1

say_step "2/5 Checking uv (Python manager, user-level)"
if ! command -v uv >/dev/null && [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"

say_step "3/5 Creating private Python 3.12 environment in .venv"
[ -x .venv/bin/python ] || "$UV" venv --python 3.12 .venv -q
"$UV" pip install --python .venv/bin/python -q -U \
  yt-dlp pillow numpy requests \
  google-api-python-client google-auth-oauthlib google-auth-httplib2 \
  faster-whisper scikit-learn scipy
.venv/bin/python -c "import yt_dlp, PIL, numpy; print('python packages ok, yt-dlp', yt_dlp.version.__version__)"

say_step "3b/5 Music study environment (optional: WITH_MUSIC_STUDY=1 ./setup.sh, about 3 GB with PyTorch)"
if [ "${WITH_MUSIC_STUDY:-0}" = "1" ]; then
  [ -x .venv-audio/bin/python ] || "$UV" venv --python 3.12 .venv-audio -q
  "$UV" pip install --python .venv-audio/bin/python -q torch torchaudio demucs transformers numpy && echo "  music study ready in .venv-audio"
else
  echo "  skipped (tools/study_music.py needs it; everything else works without)"
fi

say_step "4/5 Creating folders and private settings file"
mkdir -p research/analysis research/aspects research/cycle proposals secrets .cache data
chmod 700 secrets
[ -f .env ] || cp config/env.example .env
chmod 600 .env

say_step "5/5 Installing the skills and the swarm seats into Claude Code"
mkdir -p .claude/skills .claude/agents
for d in skills/*/; do
  name="$(basename "$d")"
  rm -rf ".claude/skills/$name"; cp -R "$d" ".claude/skills/$name"
  echo "  installed skill: /$name"
done
for f in agents/*.md; do
  cp "$f" ".claude/agents/$(basename "$f")"
done
echo "  installed $(ls .claude/agents | wc -l | tr -d ' ') review seat(s)"

.venv/bin/python pipeline.py doctor || true
echo
echo "Next: python pipeline.py list"
