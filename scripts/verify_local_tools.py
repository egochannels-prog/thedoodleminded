#!/usr/bin/env python3
"""Verify Kokoro, faster-whisper, caption fonts, and FFmpeg subtitle/loudness filters."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "output" / "local-tools-verify"
CAPTION_FONT_NAME = "DejaVu Sans"
CAPTION_FONT_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
KOKORO_TEXT = "This is a short Kokoro CPU narration check."
KOKORO_VOICE = "af_heart"


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, text=True, capture_output=True, **kwargs)


def require_cmd(name: str) -> str:
    path = shutil.which(name)
    if not path:
        fail(f"{name} is not on PATH")
    return path


def check_espeak() -> None:
    espeak = require_cmd("espeak-ng")
    proc = run([espeak, "--version"])
    if proc.returncode != 0:
        fail(f"espeak-ng --version failed: {proc.stderr or proc.stdout}")
    print(f"espeak-ng: {(proc.stdout or proc.stderr).strip().splitlines()[0]}")


def check_caption_fonts() -> None:
    if not CAPTION_FONT_FILE.is_file():
        fail(f"caption font file missing: {CAPTION_FONT_FILE}")
    proc = run(["fc-list", ":family"])
    if proc.returncode != 0:
        fail("fc-list failed")
    families = proc.stdout.lower()
    for name in (CAPTION_FONT_NAME.lower(), "liberation sans", "noto sans"):
        if name not in families:
            fail(f"caption font family not installed: {name}")
    print(f"caption fonts: {CAPTION_FONT_NAME} at {CAPTION_FONT_FILE}")


def check_ffmpeg_filters() -> None:
    ffmpeg = require_cmd("ffmpeg")
    proc = run([ffmpeg, "-hide_banner", "-filters"])
    text = (proc.stdout or "") + (proc.stderr or "")
    for needle in (" subtitles ", " ass ", " loudnorm ", " ebur128 "):
        if needle not in text:
            fail(f"FFmpeg is missing filter:{needle.strip()}")
    print("ffmpeg filters: subtitles, ass, loudnorm, ebur128")


def check_imports() -> None:
    import torch
    from faster_whisper import WhisperModel  # noqa: F401
    from kokoro import KPipeline  # noqa: F401

    if torch.cuda.is_available():
        print(f"torch {torch.__version__} (CUDA visible; verification still uses CPU)")
    else:
        print(f"torch {torch.__version__} CPU")
    import faster_whisper
    import kokoro

    print(f"kokoro import ok ({getattr(kokoro, '__version__', 'unknown')})")
    print(f"faster-whisper import ok ({getattr(faster_whisper, '__version__', 'unknown')})")


def synthesize_kokoro(wav_path: Path) -> None:
    import numpy as np
    import soundfile as sf
    import torch
    from kokoro import KPipeline

    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", device="cpu")
    chunks = []
    phonemes = []
    for result in pipeline(KOKORO_TEXT, voice=KOKORO_VOICE):
        audio = result.audio
        if audio is None:
            continue
        if isinstance(audio, torch.Tensor):
            audio = audio.detach().cpu().numpy()
        chunks.append(np.asarray(audio, dtype=np.float32))
        if result.phonemes:
            phonemes.append(result.phonemes)
    if not chunks:
        fail("Kokoro produced no audio")
    audio = np.concatenate(chunks)
    if audio.size < 2400:
        fail(f"Kokoro audio too short: {audio.size} samples")
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(wav_path), audio, 24000)
    duration = audio.size / 24000
    print(f"kokoro synthesis: {wav_path} ({duration:.2f}s) phonemes={' '.join(phonemes)[:80]}")


def check_faster_whisper(wav_path: Path) -> None:
    from faster_whisper import WhisperModel

    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(wav_path), language="en", word_timestamps=True)
    words = []
    texts = []
    for segment in segments:
        texts.append(segment.text.strip())
        if segment.words:
            for word in segment.words:
                words.append((word.word, word.start, word.end))
    transcript = " ".join(texts).strip()
    if not transcript:
        fail("faster-whisper returned an empty transcript")
    if not words:
        fail("faster-whisper returned no word timestamps")
    print(f"faster-whisper tiny/cpu: lang={info.language} text={transcript!r}")
    print(f"faster-whisper word timestamps: {len(words)} words, first={words[0]}")


def check_ffmpeg_burn_and_loudness(wav_path: Path) -> None:
    ffmpeg = require_cmd("ffmpeg")
    srt_path = WORK / "verify.srt"
    plain_path = WORK / "plain.mp4"
    burned_path = WORK / "burned.mp4"
    frame_plain = WORK / "plain.png"
    frame_burned = WORK / "burned.png"
    srt_path.write_text(
        "1\n00:00:00,000 --> 00:00:02,000\nCaption burn-in check\n",
        encoding="utf-8",
    )

    fontsdir = str(CAPTION_FONT_FILE.parent)
    vf = (
        f"subtitles={srt_path}:fontsdir={fontsdir}:"
        f"force_style='FontName={CAPTION_FONT_NAME},FontSize=28,PrimaryColour=&H00FFFFFF&'"
    )

    plain = run(
        [
            ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=2",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(plain_path),
        ]
    )
    if plain.returncode != 0:
        fail(f"FFmpeg plain clip failed: {plain.stderr[-400:]}")

    burned = run(
        [
            ffmpeg, "-y", "-i", str(plain_path),
            "-vf", vf,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(burned_path),
        ]
    )
    if burned.returncode != 0:
        fail(f"FFmpeg subtitle burn-in or loudnorm failed: {burned.stderr[-800:]}")

    for src, dest in ((plain_path, frame_plain), (burned_path, frame_burned)):
        grab = run(
            [ffmpeg, "-y", "-i", str(src), "-frames:v", "1", str(dest)]
        )
        if grab.returncode != 0:
            fail(f"FFmpeg frame grab failed: {grab.stderr[-400:]}")

    from PIL import Image
    import numpy as np

    plain_px = np.asarray(Image.open(frame_plain).convert("L"))
    burned_px = np.asarray(Image.open(frame_burned).convert("L"))
    if int(burned_px.max()) < 200:
        fail("burned subtitle frame has no bright caption pixels")
    if int((burned_px > 40).sum()) <= int((plain_px > 40).sum()):
        fail("subtitle burn-in did not change the video frame")
    print(
        "ffmpeg subtitles: burned caption pixels "
        f"(plain max={int(plain_px.max())}, burned max={int(burned_px.max())})"
    )

    loud = run(
        [
            ffmpeg, "-i", str(wav_path),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ]
    )
    if loud.returncode != 0:
        fail(f"FFmpeg loudnorm failed: {loud.stderr[-400:]}")
    stderr = loud.stderr
    start = stderr.rfind("{")
    end = stderr.rfind("}")
    if start == -1 or end == -1:
        fail("loudnorm did not print JSON stats")
    stats = json.loads(stderr[start : end + 1])
    print(
        "ffmpeg loudnorm: "
        f"input_i={stats.get('input_i')} output_i={stats.get('output_i')} "
        f"(capability check; mix target ~-14 LUFS later)"
    )

    ebu = run(
        [ffmpeg, "-i", str(burned_path), "-af", "ebur128=peak=true", "-f", "null", "-"]
    )
    if ebu.returncode != 0:
        fail(f"FFmpeg ebur128 failed: {ebu.stderr[-400:]}")
    print("ffmpeg ebur128: ok")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    check_espeak()
    check_caption_fonts()
    check_ffmpeg_filters()
    check_imports()
    wav_path = WORK / "kokoro-check.wav"
    synthesize_kokoro(wav_path)
    check_faster_whisper(wav_path)
    check_ffmpeg_burn_and_loudness(wav_path)
    print("PASS: local tools verified")


if __name__ == "__main__":
    main()
