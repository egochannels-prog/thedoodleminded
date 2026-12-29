#!/usr/bin/env bash
# Repeatable install for local narration, word timing, caption fonts, and FFmpeg checks.
# Does not switch the pipeline voice. Edge TTS remains the current generator.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${VENV_DIR:-$ROOT/.venv}"
TORCH_VERSION="${TORCH_VERSION:-2.8.0}"
TORCH_INDEX="${TORCH_INDEX:-https://download.pytorch.org/whl/cpu}"
CAPTION_FONT_NAME="${CAPTION_FONT_NAME:-DejaVu Sans}"
CAPTION_FONT_FILE="${CAPTION_FONT_FILE:-/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf}"

need_cmd() {
  command -v "$1" >/dev/null 2>&1
}

as_root() {
  if [[ "$(id -u)" -eq 0 ]]; then
    "$@"
  elif need_cmd sudo; then
    sudo "$@"
  else
    echo "Need root or sudo to install system packages: $*" >&2
    exit 1
  fi
}

python_mm() {
  "$PYTHON_BIN" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
}

echo "==> Checking Python (Kokoro needs 3.10–3.12)"
PY_VER="$(python_mm)"
case "$PY_VER" in
  3.10|3.11|3.12) ;;
  *)
    echo "Python $PY_VER is not supported. Use Python 3.10, 3.11, or 3.12." >&2
    exit 1
    ;;
esac

if need_cmd apt-get; then
  echo "==> Installing system packages"
  as_root apt-get update
  as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    espeak-ng \
    espeak-ng-data \
    ffmpeg \
    fontconfig \
    fonts-dejavu-core \
    fonts-liberation \
    fonts-noto-core \
    libass9 \
    libsndfile1 \
    "python${PY_VER}-venv" \
    python3-pip
  fc-cache -f >/dev/null
else
  echo "apt-get not found. Install espeak-ng, FFmpeg (libass), and caption fonts yourself, then re-run." >&2
fi

echo "==> Creating virtualenv at $VENV_DIR"
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip
echo "==> Installing pipeline requirements (keeps Edge TTS as fallback)"
python -m pip install -r "$ROOT/requirements.txt"

echo "==> Installing CPU-only PyTorch ${TORCH_VERSION}"
python -m pip install "torch==${TORCH_VERSION}" --index-url "$TORCH_INDEX"

echo "==> Installing Kokoro and faster-whisper"
python -m pip install -r "$ROOT/requirements-local.txt"

echo "==> Ensuring spaCy English model used by Kokoro G2P"
if python -c "import spacy.util, sys; sys.exit(0 if spacy.util.is_package('en_core_web_sm') else 1)"; then
  echo "en_core_web_sm already installed"
else
  python -m spacy download en_core_web_sm
fi

echo "==> Checking caption font: ${CAPTION_FONT_NAME}"
FONT_FAMILIES="$(fc-list : family)"
if ! grep -Fqi "$CAPTION_FONT_NAME" <<<"$FONT_FAMILIES"; then
  echo "Caption font '${CAPTION_FONT_NAME}' was not found after install." >&2
  exit 1
fi
if [[ ! -f "$CAPTION_FONT_FILE" ]]; then
  echo "Caption font file missing: $CAPTION_FONT_FILE" >&2
  exit 1
fi

echo "==> Local tools installed."
echo "Activate with: source ${VENV_DIR}/bin/activate"
echo "Verify with: python scripts/verify_local_tools.py"
echo "Caption font file: ${CAPTION_FONT_FILE}"
echo "Long-form voice uses Kokoro via scripts/generate_voice.py; Edge TTS remains the fallback."
