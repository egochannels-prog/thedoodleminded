#!/usr/bin/env python3
"""Align faster-whisper beat words to the locked narration and write caption-skill files.

The transcript text follows narration.txt. Word times come from the per-beat
medium transcription. Captions keep spoken numbers as words ("eleven forty-seven").
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
EP = ROOT / "output" / "museum-of-almost" / "episode-01"
NARRATION = ROOT / "story" / "museum-of-almost" / "episode-01" / "narration.txt"
WHISPER = EP / "captions" / "work" / "beats-medium" / "words.json"
BEATS = EP / "voice" / "beats.json"
JOB_DIR = EP / "captions"
WORK = JOB_DIR / "work" / "episode-01"
VIDEO = EP / "voice" / "narration-clean.mp4"
NARRATION_WAV = EP / "voice" / "narration.wav"

SKILL = ROOT / ".agents" / "skills" / "auto-captions-skill" / "scripts"
sys.path.insert(0, str(SKILL))
from transcribe import write_outputs  # noqa: E402


def norm(token: str) -> str:
    token = unicodedata.normalize("NFKC", token).lower()
    return re.sub(r"[^\w]", "", token)


def script_tokens(text: str) -> list[str]:
    return [tok for tok in re.findall(r"\S+", text) if norm(tok)]


def interpolate(tokens: list[str], timed: list[dict], t0: float, t1: float) -> list[dict]:
    """Give script tokens times from aligned whisper words; fill gaps by interpolation."""
    n = len(tokens)
    starts = [None] * n
    ends = [None] * n
    conf = [0.5] * n
    script_n = [norm(t) for t in tokens]
    whisper_n = [norm(w["w"]) for w in timed]
    matcher = SequenceMatcher(None, script_n, whisper_n, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                word = timed[j1 + k]
                starts[i1 + k] = float(word["start"])
                ends[i1 + k] = float(word["end"])
                conf[i1 + k] = float(word.get("p", 0.9))
        elif tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                word = timed[j1 + k]
                starts[i1 + k] = float(word["start"])
                ends[i1 + k] = float(word["end"])
                conf[i1 + k] = 0.55
        elif tag == "replace" and (i2 - i1) <= 2 and (j2 - j1) <= 2 and j2 > j1:
            span0 = float(timed[j1]["start"])
            span1 = float(timed[j2 - 1]["end"])
            count = max(1, i2 - i1)
            step = max(0.04, (span1 - span0) / count)
            for k in range(i2 - i1):
                starts[i1 + k] = span0 + k * step
                ends[i1 + k] = min(span1, starts[i1 + k] + step)
        # Longer replacements stay untimed so the gap fill can use neighboring anchors.
                conf[i1 + k] = 0.45

    # Fill any remaining holes from neighboring known times.
    known = [i for i in range(n) if starts[i] is not None]
    if not known:
        step = max(0.08, (t1 - t0) / max(1, n))
        for i in range(n):
            starts[i] = t0 + i * step
            ends[i] = min(t1, starts[i] + step)
    else:
        if known[0] > 0:
            first = known[0]
            span0, span1 = t0, starts[first]
            step = max(0.04, (span1 - span0) / first) if first else 0.08
            for i in range(first):
                starts[i] = span0 + i * step
                ends[i] = min(span1, starts[i] + step)
        if known[-1] < n - 1:
            last = known[-1]
            span0, span1 = ends[last], t1
            gap = n - 1 - last
            step = max(0.04, (span1 - span0) / gap)
            for k, i in enumerate(range(last + 1, n), start=1):
                starts[i] = span0 + (k - 1) * step
                ends[i] = min(span1, starts[i] + step)
        for a, b in zip(known, known[1:]):
            if b == a + 1:
                continue
            span0, span1 = ends[a], starts[b]
            gap = b - a - 1
            step = max(0.03, (span1 - span0) / gap) if span1 > span0 else 0.05
            for k, i in enumerate(range(a + 1, b), start=1):
                starts[i] = span0 + (k - 1) * step
                ends[i] = min(max(span1, starts[i] + 0.04), starts[i] + step)

    words = []
    prev_end = t0
    for i, tok in enumerate(tokens):
        start = max(t0, float(starts[i]))
        end = min(t1, max(start + 0.04, float(ends[i])))
        if start < prev_end:
            start = prev_end
            end = max(end, start + 0.04)
        words.append({"w": tok, "start": round(start, 3), "end": round(end, 3), "p": round(conf[i], 3)})
        prev_end = words[-1]["end"]
    return words


def voiced_spans(audio: np.ndarray, sr: int, t0: float, t1: float, thr: float = 0.018) -> list[tuple[float, float]]:
    """Speech islands inside a caption gap, so dropped words are not laid over silence."""
    hop = max(1, int(0.02 * sr))
    start = max(0, int(t0 * sr))
    end = min(len(audio), int(t1 * sr))
    spans: list[tuple[float, float]] = []
    opened = None
    for i in range(start, max(start, end - hop), hop):
        rms = float(np.sqrt(np.mean(audio[i : i + hop] ** 2)))
        t = i / sr
        if rms >= thr:
            if opened is None:
                opened = t
        elif opened is not None:
            spans.append((opened, t))
            opened = None
    if opened is not None:
        spans.append((opened, end / sr))
    # Drop clicks shorter than 60 ms.
    return [(a, b) for a, b in spans if b - a >= 0.06]


def place_on_voice(tokens_idx: list[int], words: list[dict], audio: np.ndarray, sr: int, t0: float, t1: float) -> None:
    spans = voiced_spans(audio, sr, t0, t1)
    if not spans:
        spans = [(t0, t1)]
    voiced = sum(b - a for a, b in spans)
    n = len(tokens_idx)
    if n == 0 or voiced <= 0:
        return
    # Walk voiced time and give each word an equal share.
    cursor = 0.0
    share = voiced / n
    span_i = 0
    span_pos = spans[0][0]
    for idx in tokens_idx:
        need = share
        start = span_pos
        while need > 1e-4 and span_i < len(spans):
            a, b = spans[span_i]
            if span_pos < a:
                span_pos = a
            avail = b - span_pos
            if avail <= need + 1e-4:
                need -= max(0.0, avail)
                span_i += 1
                span_pos = spans[span_i][0] if span_i < len(spans) else b
            else:
                span_pos += need
                need = 0.0
        end = span_pos if need <= 1e-4 else t1
        if end <= start:
            end = min(t1, start + 0.08)
        words[idx]["start"] = round(start, 3)
        words[idx]["end"] = round(max(start + 0.06, end), 3)
        words[idx]["p"] = min(words[idx].get("p", 0.5), 0.55)


def retime_dropped(words: list[dict]) -> list[dict]:
    audio, sr = sf.read(str(NARRATION_WAV), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    i = 0
    n = len(words)
    while i < n:
        if words[i].get("p", 1) > 0.5:
            i += 1
            continue
        j = i
        while j < n and words[j].get("p", 1) <= 0.5:
            j += 1
        run = list(range(i, j))
        # A crushed run stole time from the next long anchor, usually one stretched word.
        crushed = (words[run[-1]]["end"] - words[run[0]]["start"]) / max(1, len(run)) < 0.12
        if crushed and j < n and words[j]["end"] - words[j]["start"] > 0.9:
            run.append(j)
            j += 1
        if len(run) >= 4 or crushed:
            t0 = words[run[0] - 1]["end"] if run[0] else words[run[0]]["start"]
            t1 = words[run[-1] + 1]["start"] if run[-1] + 1 < n else words[run[-1]]["end"]
            t0 = min(t0, words[run[0]]["start"])
            t1 = max(t1, words[run[-1]]["end"])
            if t1 - t0 > 0.2:
                place_on_voice(run, words, audio, sr, t0, t1)
        i = max(j, i + 1)
    # Keep times monotonic after retiming.
    for k in range(1, n):
        if words[k]["start"] < words[k - 1]["end"]:
            words[k]["start"] = words[k - 1]["end"]
        if words[k]["end"] < words[k]["start"] + 0.04:
            words[k]["end"] = round(words[k]["start"] + 0.04, 3)
    return words


def compress_stretched(words: list[dict]) -> list[dict]:
    """Whisper sometimes holds one word across a dropped phrase. Respread that span."""
    audio, sr = sf.read(str(NARRATION_WAV), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    i = 0
    n = len(words)
    while i < n:
        dur = words[i]["end"] - words[i]["start"]
        if dur <= 1.4:
            i += 1
            continue
        t0 = words[i]["start"]
        t1 = words[i]["end"]
        j = i + 1
        # Include the words that should have occupied the held span.
        while j < n and words[j]["start"] <= t1 + 0.05 and (j - i) < 8:
            t1 = max(t1, words[j]["end"])
            j += 1
        if j < n:
            t1 = max(t1, min(words[j]["start"], t1 + 0.8))
        place_on_voice(list(range(i, j)), words, audio, sr, t0, t1)
        i = j
    for k in range(1, n):
        if words[k]["start"] < words[k - 1]["end"]:
            words[k]["start"] = words[k - 1]["end"]
        if words[k]["end"] < words[k]["start"] + 0.04:
            words[k]["end"] = round(words[k]["start"] + 0.04, 3)
    return words


def main() -> None:
    narration = NARRATION.read_text(encoding="utf-8")
    beats = json.loads(BEATS.read_text(encoding="utf-8"))
    whisper = json.loads(WHISPER.read_text(encoding="utf-8"))["words"]
    aligned: list[dict] = []
    for beat in beats["beats"]:
        t0 = float(beat["start"])
        t1 = t0 + float(beat["duration"])
        tokens = script_tokens(beat["text"])
        timed = [w for w in whisper if t0 - 0.05 <= float(w["start"]) < t1 + 0.05]
        aligned.extend(interpolate(tokens, timed, t0, t1))
    aligned = compress_stretched(retime_dropped(aligned))

    if not VIDEO.exists():
        raise SystemExit(f"missing {VIDEO}")
    WORK.mkdir(parents=True, exist_ok=True)
    data = {
        "video": str(VIDEO.resolve()),
        "video_bytes": VIDEO.stat().st_size,
        "source": "faster-whisper medium windows per beat, proofread to narration.txt",
        "language": "en",
        "duration": float(beats["duration"]),
        "width": 1280,
        "height": 720,
        "words": aligned,
    }
    write_outputs(str(WORK), data)
    fixes = {
        "emphasis": ["Nell", "eleven forty-seven", "I still need you", "Museum of Almost", "tomorrow"],
        "fillers": "keep",
        "profanity": "keep",
    }
    (WORK / "fixes.json").write_text(json.dumps(fixes, indent=2) + "\n", encoding="utf-8")
    spoken = " ".join(w["w"] for w in aligned)
    expected = " ".join(script_tokens(narration))
    if spoken != expected:
        raise SystemExit("aligned caption text does not match narration.txt")
    print(f"wrote {len(aligned)} proofread words -> {WORK}")


if __name__ == "__main__":
    main()
