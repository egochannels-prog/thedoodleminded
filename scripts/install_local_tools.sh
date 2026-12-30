#!/usr/bin/env bash
# Install CPU narration, caption, and loudness tools for this repo.
# Does not download music. Models cache under ~/.cache/huggingface.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "missing command: $1" >&2
    exit 1
  }
}

if command -v apt-get >/dev/null 2>&1; then
  SUDO=""
  if [[ "$(id -u)" -ne 0 ]]; then
    SUDO="sudo"
  fi
  $SUDO apt-get update -qq
  $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y \
    espeak-ng \
    espeak-ng-data \
    ffmpeg \
    fontconfig \
    python3-venv \
    python3-pip \
    libsndfile1 \
    fonts-atkinson-hyperlegible-ttf \
    fonts-roboto \
    fonts-liberation2 \
    fonts-dejavu \
    fonts-noto-core
  $SUDO fc-cache -f
else
  echo "This installer expects apt-get (Debian/Ubuntu)." >&2
  exit 1
fi

need_cmd python3
need_cmd ffmpeg
need_cmd espeak-ng
need_cmd fc-list

python3 -m venv "$ROOT/.venv"
# shellcheck disable=SC1091
source "$ROOT/.venv/bin/activate"
python -m pip install -U pip wheel
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
python -m pip install -r "$ROOT/requirements-local.txt"

python - <<'PY'
from faster_whisper import WhisperModel
from kokoro import KPipeline

print("prefetch Kokoro pipeline")
KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
print("prefetch faster-whisper small (CPU int8)")
WhisperModel("small", device="cpu", compute_type="int8")
print("model prefetch done")
PY

echo "Install complete. Verify with: $ROOT/.venv/bin/python $ROOT/scripts/verify_local_tools.py"
