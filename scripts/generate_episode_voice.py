#!/usr/bin/env python3
"""Beat-level Kokoro narration for The Museum of Almost, episode 1."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "story" / "museum-of-almost" / "episode-01" / "script.md"
OUT = ROOT / "output" / "museum-of-almost" / "episode-01"
SAMPLE_RATE = 24000
VOICE = "af_heart"
SPEED = 0.92
PAUSE_SECONDS = 0.35

BEAT_HEADINGS = [
    "### Beat 1 — The empty platform",
    "### Beat 2 — The museum door, and the rule",
    "### Beat 3 — The coat",
    "### Beat 4 — The sentence, filed in the future room",
    "### Beat 5 — The second return, and the price",
    "### Beat 6 — The choice, with no outcome",
]


def extract_beats(script_text: str) -> list[str]:
    beats: list[str] = []
    for index, heading in enumerate(BEAT_HEADINGS):
        start = script_text.find(heading)
        if start < 0:
            raise SystemExit(f"missing heading: {heading}")
        start = script_text.find("\n", start) + 1
        if index + 1 < len(BEAT_HEADINGS):
            end = script_text.find(BEAT_HEADINGS[index + 1])
        else:
            end = script_text.find("Hold the choice card")
        body = script_text[start:end].strip()
        if not body:
            raise SystemExit(f"empty beat: {heading}")
        beats.append(body)
    return beats


def speak(pipeline, text: str) -> np.ndarray:
    chunks = [np.asarray(audio, dtype=np.float32) for _, _, audio in pipeline(text, voice=VOICE, speed=SPEED)]
    if not chunks:
        raise RuntimeError("Kokoro produced no audio")
    return np.concatenate(chunks)


def main() -> None:
    from kokoro import KPipeline

    beats = extract_beats(SCRIPT.read_text(encoding="utf-8"))
    voice_dir = OUT / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    pause = np.zeros(int(SAMPLE_RATE * PAUSE_SECONDS), dtype=np.float32)
    timeline = []
    assembled: list[np.ndarray] = []
    cursor = 0.0

    for number, text in enumerate(beats, start=1):
        audio = speak(pipeline, text)
        path = voice_dir / f"beat-{number:02d}.wav"
        sf.write(str(path), audio, SAMPLE_RATE)
        duration = len(audio) / SAMPLE_RATE
        timeline.append(
            {
                "beat": number,
                "path": str(path.relative_to(ROOT)),
                "start": round(cursor, 3),
                "duration": round(duration, 3),
                "words": len(text.split()),
                "text": text,
            }
        )
        assembled.append(audio)
        cursor += duration
        if number != len(beats):
            assembled.append(pause)
            cursor += PAUSE_SECONDS
        print(f"beat {number}: {duration:.2f}s, {len(text.split())} words")

    narration = np.concatenate(assembled)
    narration_path = voice_dir / "narration.wav"
    sf.write(str(narration_path), narration, SAMPLE_RATE)
    manifest = {
        "voice": VOICE,
        "speed": SPEED,
        "sample_rate": SAMPLE_RATE,
        "pause_seconds": PAUSE_SECONDS,
        "narration": str(narration_path.relative_to(ROOT)),
        "duration": round(len(narration) / SAMPLE_RATE, 3),
        "beats": timeline,
    }
    (voice_dir / "beats.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"narration {manifest['duration']:.2f}s -> {narration_path}")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
