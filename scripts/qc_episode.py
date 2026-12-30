#!/usr/bin/env python3
"""QC episode 1. Fail the run on duration, silence, black frames, captions,
choice card, transcript match, or loudness away from -14 LUFS.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EP = ROOT / "output" / "museum-of-almost" / "episode-01"
MP4 = EP / "episode-01.mp4"
CAPTIONS = EP / "captions"
SCRIPT = ROOT / "story" / "museum-of-almost" / "episode-01" / "narration.txt"
CHOICE = ROOT / "story" / "museum-of-almost" / "episode-01" / "choice-card.md"
QC = EP / "qc"
REPORT = QC / "qc-report.json"

MIN_SECONDS = 6 * 60
MAX_SECONDS = 8 * 60
CARD_HOLD = (15.0, 20.0)
LOUDNESS_TARGET = -14.0
LOUDNESS_TOLERANCE = 1.0
SILENCE_DB = -50
SILENCE_SECONDS = 2.0
BLACK_SECONDS = 0.2

CHOICES = [
    "What should Nell do?",
    "A. Return the sentence, and pay with tomorrow.",
    "B. Leave the sentence in the museum, and try to say it herself.",
    "C. Ask the clerk what he once returned, and what it cost him.",
]
KEY_PHRASES = [
    "last bus left without her",
    "i still need you",
    "museum of almost",
    "one almost",
    "rust orange",
    "future room",
    "tomorrow",
    "what should nell do",
]
OUTCOME_MARKERS = [
    "she chose",
    "nell chose",
    "the next morning",
    "tomorrow came",
    "she returned the sentence",
    "she left the museum",
]


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def words(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("—", " ").replace("-", " ")
    text = text.replace("grey", "gray")
    text = re.sub(r"\b1140\b", "eleven forty", text)
    text = re.sub(r"\b1147\b", "eleven forty seven", text)
    text = re.sub(r"\b11 47\b", "eleven forty seven", text)
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return text.split()


def probe(path: Path) -> dict:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-print_format", "json", str(path)],
        text=True,
    )
    return json.loads(raw)


def loudness(path: Path) -> dict:
    proc = run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"])
    integrated = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", proc.stderr)
    peak = re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", proc.stderr)
    if not integrated:
        raise SystemExit("loudness measurement failed")
    return {"integrated_lufs": float(integrated[-1]), "true_peak_dbfs": float(peak[-1]) if peak else None}


def silence_events(path: Path) -> list[str]:
    proc = run(
        [
            "ffmpeg", "-nostats", "-i", str(path),
            "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_SECONDS}",
            "-f", "null", "-",
        ]
    )
    return [line.strip() for line in proc.stderr.splitlines() if "silence_start" in line]


def black_events(path: Path) -> list[str]:
    proc = run(
        [
            "ffmpeg", "-nostats", "-i", str(path),
            "-vf", f"blackdetect=d={BLACK_SECONDS}:pic_th=0.98:pix_th=0.10",
            "-an", "-f", "null", "-",
        ]
    )
    return [line.strip() for line in proc.stderr.splitlines() if "black_start" in line]


def srt_text(path: Path) -> str:
    blocks = re.findall(
        r"\d+\n\d\d:\d\d:\d\d,\d\d\d --> \d\d:\d\d:\d\d,\d\d\d\n(.*?)(?:\n\n|\Z)",
        path.read_text(encoding="utf-8"),
        re.S,
    )
    return " ".join(block.replace("\n", " ") for block in blocks)


def extract_frame(path: Path, seconds: float, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-ss", f"{seconds:.3f}", "-i", str(path), "-frames:v", "1", str(dest)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


def card_distance(frame: Path, card: Path) -> float:
    from PIL import Image

    a = Image.open(frame).convert("RGB").resize((192, 108))
    b = Image.open(card).convert("RGB").resize((192, 108))
    total = 0
    pixels = 0
    for (r1, g1, b1), (r2, g2, b2) in zip(a.get_flattened_data(), b.get_flattened_data()):
        total += abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
        pixels += 1
    return total / (pixels * 3)


def find_card_start(path: Path, duration: float, card: Path, work: Path) -> float | None:
    t = max(0.0, duration - 25.0)
    while t <= duration - 0.05:
        frame = work / f"card-{t:.2f}.png"
        extract_frame(path, t, frame)
        if card_distance(frame, card) < 8.0:
            # Walk back in smaller steps so the hold length is not short by the scan step.
            fine = t
            while fine - 0.05 >= t - 0.25:
                prev = fine - 0.05
                prev_frame = work / f"card-{prev:.2f}.png"
                extract_frame(path, prev, prev_frame)
                if card_distance(prev_frame, card) >= 8.0:
                    return fine
                fine = prev
            return fine
        t += 0.25
    return None


def phrase_coverage(heard: str) -> dict:
    hay = " ".join(words(heard))
    missing = [phrase for phrase in KEY_PHRASES if phrase not in hay]
    return {"missing_phrases": missing, "heard_words": len(words(heard))}


def main() -> None:
    fails: list[str] = []
    if not MP4.exists():
        raise SystemExit(f"missing cut: {MP4}")

    info = probe(MP4)
    duration = float(info["format"]["duration"])
    streams = {stream["codec_type"] for stream in info["streams"]}
    loud = loudness(MP4)
    silences = silence_events(MP4)
    blacks = black_events(MP4)

    srt = CAPTIONS / "episode-01.en.srt"
    vtt = CAPTIONS / "episode-01.en.vtt"
    txt = CAPTIONS / "episode-01.en.txt"
    script = SCRIPT.read_text(encoding="utf-8")
    caption_ok = srt.exists() and vtt.exists() and txt.exists() and srt.stat().st_size > 0
    caption_match = False
    if caption_ok:
        caption_match = words(srt_text(srt)) == words(script) and words(txt.read_text(encoding="utf-8")) == words(script)

    card_png = EP / "stills" / "choice-card.png"
    frames = QC / "frames"
    card_start = find_card_start(MP4, duration, card_png, frames) if card_png.exists() else None
    card_hold = None if card_start is None else duration - card_start
    end_frame = frames / "end.png"
    extract_frame(MP4, max(0.0, duration - 0.4), end_frame)
    end_is_card = card_png.exists() and card_distance(end_frame, card_png) < 8.0

    choice_copy = CHOICE.read_text(encoding="utf-8")
    choices_present = all(line in choice_copy for line in CHOICES)

    transcripts = []
    for path in sorted(QC.glob("transcript*.txt")):
        transcripts.append(path.read_text(encoding="utf-8"))
    heard = "\n".join(transcripts)
    coverage = phrase_coverage(heard) if heard.strip() else None

    checks = {
        "runtime_seconds": duration,
        "runtime_in_range": MIN_SECONDS <= duration <= MAX_SECONDS,
        "has_video": "video" in streams,
        "has_audio": "audio" in streams,
        "loudness": loud,
        "loudness_near_minus_14": abs(loud["integrated_lufs"] - LOUDNESS_TARGET) <= LOUDNESS_TOLERANCE,
        "silence_events": silences,
        "black_events": blacks,
        "caption_files": caption_ok,
        "caption_text_matches_script": caption_match,
        "choice_card_start": card_start,
        "choice_card_hold_seconds": None if card_hold is None else round(card_hold, 3),
        "choice_card_hold_in_range": card_hold is not None and CARD_HOLD[0] <= card_hold <= CARD_HOLD[1],
        "ending_is_choice_card": end_is_card,
        "choice_copy_has_three_options": choices_present,
        "transcript_coverage": coverage,
    }

    if not checks["runtime_in_range"]:
        fails.append(f"runtime {duration:.3f}s is outside 6-8 minutes")
    if not checks["has_video"] or not checks["has_audio"]:
        fails.append("cut is missing a video or audio stream")
    if silences:
        fails.append("long silence detected")
    if blacks:
        fails.append("black frames detected")
    if not caption_ok:
        fails.append("caption files are missing")
    if caption_ok and not caption_match:
        fails.append("caption text does not match the script")
    if card_start is None or not end_is_card:
        fails.append("choice card is missing")
    elif not checks["choice_card_hold_in_range"]:
        fails.append(f"choice card hold {card_hold:.3f}s is outside 15-20 seconds")
    if not choices_present:
        fails.append("choice card copy is missing one of the three choices")
    if not checks["loudness_near_minus_14"]:
        fails.append(f"loudness {loud['integrated_lufs']} LUFS is not near -14")
    if coverage is None:
        fails.append("independent transcript is missing")
    elif coverage["missing_phrases"]:
        fails.append("transcript does not match the script")

    spoken = script.lower()
    if any(marker in spoken for marker in OUTCOME_MARKERS):
        fails.append("script shows an outcome")

    report = {"pass": not fails, "fails": fails, "checks": checks, "mp4": str(MP4)}
    QC.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
