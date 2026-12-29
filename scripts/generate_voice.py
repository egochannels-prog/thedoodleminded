#!/usr/bin/env python3
"""Beat-level narration with Kokoro CPU voice. Edge TTS is the fallback."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, output_dir

VOICE_MAP = {
    "en-US": "en-US-GuyNeural",
    "en-GB": "en-GB-RyanNeural",
}

KOKORO_SAMPLE_RATE = 24000
DEFAULT_PAUSE_SEC = 0.28
DEFAULT_KOKORO_VOICE = "am_michael"

_KOKORO_PIPELINE = None


def _probe_duration(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return float(json.loads(out)["format"]["duration"])


def _pause_sec() -> float:
    try:
        return float(env("VOICE_PAUSE_SEC", str(DEFAULT_PAUSE_SEC)))
    except ValueError:
        return DEFAULT_PAUSE_SEC


def _normalize_beats(script_text: str, beats: list | None) -> list[dict]:
    if beats:
        normalized = []
        for i, beat in enumerate(beats, start=1):
            narration = (beat.get("narration") or "").strip()
            if not narration:
                continue
            row = dict(beat)
            row["n"] = int(beat.get("n") or i)
            row["narration"] = narration
            normalized.append(row)
        if normalized:
            return normalized
    text = (script_text or "").strip()
    if not text:
        raise RuntimeError("No narration text for voice generation")
    return [{"n": 1, "narration": text}]


def _write_silence(path: Path, duration: float, sample_rate: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r={sample_rate}:cl=mono",
            "-t",
            f"{duration:.3f}",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def _to_wav(src: Path, dest: Path, sample_rate: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-c:a",
            "pcm_s16le",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


def _concat_wavs(parts: list[Path], dest: Path) -> None:
    listing = dest.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c:a",
            "pcm_s16le",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


def _kokoro_pipeline():
    global _KOKORO_PIPELINE
    if _KOKORO_PIPELINE is None:
        from kokoro import KPipeline

        _KOKORO_PIPELINE = KPipeline(
            lang_code="a",
            repo_id="hexgrad/Kokoro-82M",
            device="cpu",
        )
    return _KOKORO_PIPELINE


def _speak_kokoro(text: str, out_wav: Path) -> None:
    import numpy as np
    import soundfile as sf
    import torch

    pipeline = _kokoro_pipeline()
    voice = env("KOKORO_VOICE", DEFAULT_KOKORO_VOICE)
    chunks = []
    for result in pipeline(text, voice=voice):
        audio = result.audio
        if audio is None:
            continue
        if isinstance(audio, torch.Tensor):
            audio = audio.detach().cpu().numpy()
        chunks.append(np.asarray(audio, dtype=np.float32))
    if not chunks:
        raise RuntimeError("Kokoro produced no audio")
    audio = np.concatenate(chunks)
    if audio.size < 2400:
        raise RuntimeError(f"Kokoro audio too short: {audio.size} samples")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), audio, KOKORO_SAMPLE_RATE)


async def _speak_edge(text: str, out_path: Path, voice: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(out_path))


def _speak_edge_wav(text: str, out_wav: Path) -> None:
    locale = env("VOICE_LOCALE", "en-US")
    voice = VOICE_MAP.get(locale, "en-US-GuyNeural")
    mp3 = out_wav.with_suffix(".mp3")
    asyncio.run(_speak_edge(text, mp3, voice))
    _to_wav(mp3, out_wav, KOKORO_SAMPLE_RATE)


def _speak_beat(text: str, out_wav: Path, prefer_kokoro: bool) -> str:
    if prefer_kokoro:
        try:
            _speak_kokoro(text, out_wav)
            return "kokoro"
        except Exception as exc:
            print(f"Kokoro failed, falling back to Edge TTS: {exc}")
    _speak_edge_wav(text, out_wav)
    return "edge-tts"


def generate_voice(
    script_text: str,
    run_id: str,
    beats: list | None = None,
) -> Path:
    """Speak one clip per beat, insert a short pause, and record durations."""
    work = output_dir() / run_id
    voice_dir = work / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)

    beat_rows = _normalize_beats(script_text, beats)
    pause = _pause_sec()
    prefer_kokoro = env("VOICE_ENGINE", "kokoro").lower() != "edge"

    spoken = []
    engines = set()
    cursor = 0.0
    concat_parts: list[Path] = []

    for i, beat in enumerate(beat_rows):
        n = int(beat["n"])
        wav = voice_dir / f"beat_{n:03d}.wav"
        engine = _speak_beat(beat["narration"], wav, prefer_kokoro)
        engines.add(engine)
        speech = _probe_duration(wav)
        is_last = i == len(beat_rows) - 1
        gap = 0.0 if is_last else pause
        duration = speech + gap
        row = {
            "n": n,
            "narration": beat["narration"],
            "visual": beat.get("visual"),
            "chapter": beat.get("chapter"),
            "wav": str(wav),
            "engine": engine,
            "speech_sec": round(speech, 3),
            "pause_after_sec": round(gap, 3),
            "duration_sec": round(duration, 3),
            "start_sec": round(cursor, 3),
            "end_sec": round(cursor + duration, 3),
        }
        spoken.append(row)
        concat_parts.append(wav)
        if gap > 0:
            silence = voice_dir / f"pause_{n:03d}.wav"
            _write_silence(silence, gap, KOKORO_SAMPLE_RATE)
            concat_parts.append(silence)
        cursor += duration
        print(
            f"Beat {n}: {speech:.2f}s speech"
            + (f" + {gap:.2f}s pause" if gap else "")
            + f" ({engine})"
        )

    narration = work / "narration.wav"
    _concat_wavs(concat_parts, narration)
    total = _probe_duration(narration)
    payload = {
        "engine": "kokoro" if engines == {"kokoro"} else (
            "edge-tts" if engines == {"edge-tts"} else "mixed"
        ),
        "pause_sec": pause,
        "sample_rate": KOKORO_SAMPLE_RATE,
        "narration": str(narration),
        "total_sec": round(total, 3),
        "beats": spoken,
    }
    beats_path = work / "beats.json"
    beats_path.write_text(json.dumps(payload, indent=2))
    print(f"Voice saved: {narration} ({total:.2f}s, {payload['engine']})")
    print(f"Beat timings: {beats_path}")
    return narration


if __name__ == "__main__":
    args = sys.argv[1:]
    run_id = args[0] if args else "voice_dry_run"
    script = args[1] if len(args) > 1 else (
        "You notice the quiet second before anyone fills it. "
        "That pause is the whole question."
    )
    generate_voice(script, run_id)
