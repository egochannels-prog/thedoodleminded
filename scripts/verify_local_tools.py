#!/usr/bin/env python3
"""Confirm local narration, caption, subtitle-burn, and loudness tools."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAPTION_FONT = "Atkinson Hyperlegible"
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.0
SMOKE_TEXT = "Nell missed the last bus, and the museum was not on the street yesterday."
WHISPER_NEEDLES = ("bus", "museum", "street")


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kwargs)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def version_line(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    text = (proc.stdout or proc.stderr).strip().splitlines()
    return text[0] if text else "unknown"


def check_system() -> dict[str, str]:
    for name in ("ffmpeg", "ffprobe", "espeak-ng", "fc-list"):
        if shutil.which(name) is None:
            fail(f"{name} is not on PATH")

    filters = run(["ffmpeg", "-hide_banner", "-filters"]).stdout
    for needed in ("subtitles", "ass", "loudnorm", "ebur128"):
        if not re.search(rf"\b{needed}\b", filters):
            fail(f"ffmpeg is missing the {needed} filter")

    fonts = run(["fc-list", CAPTION_FONT, "file"]).stdout.strip()
    if not fonts:
        fail(f"caption font not installed: {CAPTION_FONT}")

    versions = {
        "ffmpeg": version_line(["ffmpeg", "-version"]),
        "espeak_ng": version_line(["espeak-ng", "--version"]),
        "caption_font": CAPTION_FONT,
        "caption_font_files": fonts.replace("\n", "; "),
    }
    print("system tools ok")
    return versions


def check_python() -> dict[str, str]:
    try:
        import av
        import faster_whisper
        import kokoro
        import soundfile
        import torch
    except ImportError as exc:
        fail(f"python package missing: {exc}")

    if torch.cuda.is_available():
        print("note: CUDA is available, verification still uses CPU")
    if not hasattr(torch.jit, "script"):
        fail("torch.jit.script is missing; pin torch<2.16 for Kokoro")

    versions = {
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "kokoro": getattr(kokoro, "__version__", "unknown"),
        "faster_whisper": faster_whisper.__version__,
        "av": av.__version__,
        "soundfile": soundfile.__version__,
        "cuda": str(torch.cuda.is_available()),
    }
    print("python packages ok")
    return versions


def synthesize(work: Path) -> Path:
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    chunks = [np.asarray(audio) for _, _, audio in pipeline(SMOKE_TEXT, voice="af_heart")]
    if not chunks:
        fail("Kokoro produced no audio")
    audio = np.concatenate(chunks)
    wav = work / "narration.wav"
    sf.write(str(wav), audio, 24000)
    duration = len(audio) / 24000
    peak = float(np.max(np.abs(audio)))
    if duration < 1.0 or peak < 0.05:
        fail(f"Kokoro audio looks empty: duration={duration:.2f}s peak={peak:.3f}")
    print(f"kokoro ok: {duration:.2f}s peak={peak:.3f}")
    del pipeline
    return wav


def transcribe(wav: Path) -> str:
    from faster_whisper import WhisperModel

    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(wav), beam_size=5, language="en")
    text = " ".join(segment.text.strip() for segment in segments).strip()
    lowered = text.lower()
    missing = [word for word in WHISPER_NEEDLES if word not in lowered]
    if missing:
        fail(f"faster-whisper transcript missed {missing}: {text!r}")
    print(f"faster-whisper ok: lang={info.language} text={text!r}")
    del model
    return text


def parse_ebur128(log: str) -> float:
    matches = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", log)
    if not matches:
        fail("could not read integrated loudness from ebur128")
    return float(matches[-1])


def parse_loudnorm_json(log: str) -> dict[str, str]:
    match = re.search(r"\{[\s\S]*\}", log)
    if not match:
        fail("loudnorm did not print measurement JSON")
    return json.loads(match.group(0))


def check_ffmpeg(work: Path, narration: Path) -> dict[str, float | int | str]:
    bed = work / "bed.wav"
    run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=8",
            "-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=48000:duration=8:amplitude=0.05",
            "-filter_complex", "[0][1]amix=inputs=2:duration=first,volume=0.4",
            str(bed),
        ]
    )

    measured_log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(bed), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        check=True,
        text=True,
        capture_output=True,
    ).stderr
    measured = parse_loudnorm_json(measured_log)
    normalized = work / "bed_norm.wav"
    filt = (
        "loudnorm=I=-14:TP=-1.5:LRA=11:"
        f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true,"
        "aresample=48000"
    )
    run(["ffmpeg", "-y", "-i", str(bed), "-af", filt, str(normalized)])
    out_log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(normalized), "-af", "ebur128=peak=true", "-f", "null", "-"],
        check=True,
        text=True,
        capture_output=True,
    ).stderr
    out_lufs = parse_ebur128(out_log)
    if abs(out_lufs - TARGET_LUFS) > LUFS_TOLERANCE:
        fail(f"normalized loudness {out_lufs} LUFS is not near {TARGET_LUFS}")

    srt = work / "captions.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:02,500\nNell missed the last bus.\n", encoding="utf-8")
    captioned = work / "captioned.mp4"
    style = (
        f"FontName={CAPTION_FONT},FontSize=36,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2,MarginV=40"
    )
    burn = subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=1280x720:d=3:r=30",
            "-i", str(narration),
            "-vf", f"subtitles={srt}:force_style='{style}'",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(captioned),
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    if CAPTION_FONT.split()[0] not in burn.stderr and "AtkinsonHyperlegible" not in burn.stderr:
        print("note: ffmpeg subtitle log did not echo the caption font name")

    raw = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-ss", "1", "-i", str(captioned),
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        check=True,
        capture_output=True,
    ).stdout
    bright = sum(1 for i in range(0, len(raw), 3) if raw[i] + raw[i + 1] + raw[i + 2] > 80)
    if bright < 200:
        fail(f"subtitle burn produced too few bright pixels: {bright}")

    print(f"ffmpeg loudnorm ok: {out_lufs:.1f} LUFS")
    print(f"ffmpeg subtitle burn ok: {bright} bright pixels")
    return {
        "normalized_lufs": out_lufs,
        "caption_bright_pixels": bright,
        "captioned_mp4": str(captioned),
    }


def main() -> None:
    versions = {}
    versions.update(check_system())
    versions.update(check_python())
    with tempfile.TemporaryDirectory(prefix="local-tools-") as tmp:
        work = Path(tmp)
        wav = synthesize(work)
        transcript = transcribe(wav)
        ffmpeg_result = check_ffmpeg(work, wav)
    report = {"versions": versions, "transcript": transcript, "ffmpeg": ffmpeg_result}
    print(json.dumps(report, indent=2))
    print("all local tool checks passed")


if __name__ == "__main__":
    main()
