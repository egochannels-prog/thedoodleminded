#!/usr/bin/env python3
"""Re-transcribe Kokoro beats in short windows so faster-whisper does not drop passages.

Full-beat medium transcription skipped long stretches on this CPU machine.
Twelve-second windows keep word times usable for caption alignment.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parent.parent
VOICE = ROOT / "output" / "museum-of-almost" / "episode-01" / "voice"
OUT = ROOT / "output" / "museum-of-almost" / "episode-01" / "captions" / "work" / "beats-medium"
WINDOW = 12.0
HOP = 9.0


def windows(duration: float) -> list[tuple[float, float]]:
    spans = []
    start = 0.0
    while start < duration - 0.05:
        end = min(duration, start + WINDOW)
        spans.append((start, end))
        if end >= duration:
            break
        start += HOP
    return spans


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    beats = json.loads((VOICE / "beats.json").read_text(encoding="utf-8"))
    model = WhisperModel("medium", device="cpu", compute_type="int8")
    all_words: list[dict] = []
    tmp = OUT / "_chunks"
    tmp.mkdir(exist_ok=True)

    for beat in beats["beats"]:
        path = ROOT / beat["path"]
        audio, sr = sf.read(str(path), dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        duration = len(audio) / sr
        offset = float(beat["start"])
        kept: list[dict] = []
        texts = []
        for index, (w0, w1) in enumerate(windows(duration)):
            chunk = audio[int(w0 * sr) : int(w1 * sr)]
            chunk_path = tmp / f"beat-{beat['beat']:02d}-{index:02d}.wav"
            sf.write(str(chunk_path), chunk, sr)
            segments, _info = model.transcribe(
                str(chunk_path),
                language="en",
                word_timestamps=True,
                vad_filter=False,
                condition_on_previous_text=False,
                beam_size=5,
                temperature=0.0,
                initial_prompt="Nell. The Museum of Almost. Route 14. Eleven forty-seven.",
            )
            # Keep the interior of each hop so overlaps do not duplicate words.
            keep0 = 0.0 if index == 0 else 1.5
            keep1 = (w1 - w0) if w1 >= duration - 0.01 else (HOP + 1.5)
            piece = []
            for seg in segments:
                if seg.text:
                    piece.append(seg.text.strip())
                for word in seg.words or []:
                    token = word.word.strip()
                    if not token:
                        continue
                    mid = (float(word.start) + float(word.end)) / 2.0
                    if mid < keep0 or mid > keep1:
                        continue
                    kept.append(
                        {
                            "w": token,
                            "start": round(offset + w0 + float(word.start), 3),
                            "end": round(offset + w0 + float(word.end), 3),
                            "p": round(float(word.probability), 3),
                        }
                    )
            texts.append(" ".join(piece))
            print(
                f"beat {beat['beat']} chunk {index} {w0:.1f}-{w1:.1f}s kept {len(kept)}",
                flush=True,
            )
        kept.sort(key=lambda w: (w["start"], w["end"]))
        # Drop near-duplicate leftovers from overlap.
        cleaned: list[dict] = []
        for word in kept:
            if cleaned and word["w"] == cleaned[-1]["w"] and abs(word["start"] - cleaned[-1]["start"]) < 0.35:
                continue
            cleaned.append(word)
        spoken = " ".join(w["w"] for w in cleaned)
        print(f"beat {beat['beat']}: {len(cleaned)} words | {spoken[:240]}", flush=True)
        (OUT / f"beat-{beat['beat']:02d}.json").write_text(
            json.dumps({"words": cleaned, "text": spoken}, indent=2),
            encoding="utf-8",
        )
        all_words.extend(cleaned)

    (OUT / "words.json").write_text(
        json.dumps({"source": "faster-whisper medium 12s windows per beat wav", "words": all_words}, indent=2),
        encoding="utf-8",
    )
    print(f"DONE {len(all_words)}", flush=True)


if __name__ == "__main__":
    main()
