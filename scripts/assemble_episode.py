#!/usr/bin/env python3
"""Assemble episode 1: Ken Burns stills, ducked CC0 bed, burned captions, choice card.

Output stays under the gitignored output/ folder.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EP = ROOT / "output" / "museum-of-almost" / "episode-01"
STILLS = EP / "stills"
VOICE = EP / "voice" / "narration.wav"
MUSIC = EP / "music" / "john-bartmann-after-hours-master.mp3"
CAPTIONS = EP / "captions" / "captioned" / "episode-01" / "episode-01.en.srt"
WORDS = EP / "captions" / "work" / "episode-01" / "words.json"
BEATS = EP / "voice" / "beats.json"
WORK = EP / "assembly"
OUT = EP / "episode-01.mp4"
CHOICE = STILLS / "choice-card.png"
FONT_BOLD = "/usr/share/fonts/truetype/atkinson-hyperlegible/AtkinsonHyperlegible-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/atkinson-hyperlegible/AtkinsonHyperlegible-Regular.ttf"
W, H, FPS = 1920, 1080, 30
CARD_HOLD = 18.0

# Spoken cue that starts each board, from beat-sheet.md.
BOARD_CUES = [
    (1, "The last bus left without her."),
    (2, "Nell stood on the empty platform"),
    (3, "She had the sentence ready."),
    (4, "Her father had waited."),
    (5, "Nell did not run after the red lights."),
    (6, "She walked home the long way,"),
    (7, "Between the bakery and the newsagent,"),
    (8, "Nell should have kept walking."),
    (9, "You missed something, he said."),
    (10, "Nell looked along the shelves."),
    (11, "She almost laughed."),
    (12, "The coat, she said."),
    (13, "The warmth arrived all at once."),
    (14, "Then the warmth thinned."),
    (15, "I want to return the sentence, she said."),
    (16, "Why the future room?"),
    (17, "The clerk folded his hands."),
    (18, "She could return the sentence and pay with tomorrow."),
]

# Slow Ken Burns: start/end zoom and pan as fractions of leftover frame.
MOTIONS = {
    1: (1.04, 1.14, 0.50, 0.62, 0.50, 0.70),  # push toward yellow line
    2: (1.08, 1.08, 0.72, 0.28, 0.38, 0.48),  # drift clock to Nell
    3: (1.06, 1.16, 0.50, 0.50, 0.48, 0.46),  # push on closed mouth
    4: (1.08, 1.08, 0.28, 0.70, 0.52, 0.42),  # pan ticket to stairs
    5: (1.06, 1.10, 0.40, 0.70, 0.62, 0.72),  # low drift along platform
    6: (1.08, 1.08, 0.35, 0.68, 0.50, 0.52),  # follow from behind
    7: (1.04, 1.14, 0.50, 0.50, 0.46, 0.48),  # push toward sign and door
    8: (1.05, 1.12, 0.50, 0.50, 0.58, 0.50),  # walk-in toward counter
    9: (1.08, 1.14, 0.50, 0.50, 0.50, 0.52),  # two-shot slight push
    10: (1.08, 1.08, 0.22, 0.72, 0.48, 0.50),  # pan shelves to clerk
    11: (1.05, 1.14, 0.50, 0.50, 0.46, 0.48),  # push on coat in window
    12: (1.06, 1.10, 0.50, 0.50, 0.58, 0.42),  # slight rise as coat goes on
    13: (1.05, 1.13, 0.50, 0.50, 0.48, 0.46),  # slow push, warmer light
    14: (1.12, 1.04, 0.50, 0.50, 0.50, 0.52),  # hold, then small pull back
    15: (1.08, 1.08, 0.38, 0.72, 0.48, 0.42),  # pan blank card to shut door
    16: (1.10, 1.08, 0.36, 0.68, 0.46, 0.48),  # close on Nell, then clerk
    17: (1.05, 1.12, 0.42, 0.50, 0.58, 0.44),  # push toward shut door, stop
    18: (1.06, 1.06, 0.50, 0.50, 0.50, 0.50),  # hold on the two of them
}


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd[:8]), "..." if len(cmd) > 8 else "", flush=True)
    return subprocess.run(cmd, check=True, **kwargs)


def norm(token: str) -> str:
    token = unicodedata.normalize("NFKC", token).lower()
    return re.sub(r"[^\w]", "", token)


def cue_start(words: list[dict], cue: str) -> float:
    needles = [norm(t) for t in cue.split() if norm(t)]
    hay = [norm(w["w"]) for w in words]
    for i in range(len(hay) - len(needles) + 1):
        if hay[i : i + len(needles)] == needles:
            return float(words[i]["start"])
    raise SystemExit(f"cue not found in captions: {cue}")


def board_times(words: list[dict], duration: float) -> list[tuple[int, float, float]]:
    starts = [cue_start(words, cue) for _, cue in BOARD_CUES]
    starts[0] = 0.0
    times = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else duration
        if end - start < 1.2:
            raise SystemExit(f"board {i + 1} hold too short: {end - start:.2f}s")
        times.append((i + 1, start, end))
    return times


def render_choice_card() -> None:
    img = Image.new("RGB", (W, H), (18, 14, 12))
    draw = ImageDraw.Draw(img)
    # Warm museum wash, no outcome picture.
    for y in range(H):
        shade = 18 + int(10 * (y / H))
        draw.line([(0, y), (W, y)], fill=(shade, shade - 3, shade - 6))
    draw.rectangle((80, 70, W - 80, H - 70), outline=(196, 164, 92), width=3)

    title = ImageFont.truetype(FONT_BOLD, 72)
    body = ImageFont.truetype(FONT_REG, 42)
    foot = ImageFont.truetype(FONT_BOLD, 40)
    lines = [
        (title, (244, 232, 204), "What should Nell do?"),
        (body, (236, 226, 206), "A. Return the sentence, and pay with tomorrow."),
        (body, (236, 226, 206), "B. Leave the sentence in the museum, and try to say it herself."),
        (body, (236, 226, 206), "C. Ask the clerk what he once returned, and what it cost him."),
        (foot, (214, 184, 96), "Comment A, B, or C."),
    ]
    y = 180
    for font, color, text in lines:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) / 2, y), text, font=font, fill=color)
        y += 120 if font is title else 110
    CHOICE.parent.mkdir(parents=True, exist_ok=True)
    img.save(CHOICE)
    print(f"choice card {CHOICE}")


def ken_burns(board: int, duration: float, dest: Path) -> None:
    src = STILLS / f"board-{board:02d}.jpg"
    z0, z1, x0, x1, y0, y1 = MOTIONS[board]
    frames = max(2, int(round(duration * FPS)))
    # Upscale first so the moving crop stays sharp at 1920x1080.
    vf = (
        f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,"
        f"crop={W * 2}:{H * 2},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames - 1}':"
        f"x='(iw-iw/zoom)*({x0}+({x1}-{x0})*on/{frames - 1})':"
        f"y='(ih-ih/zoom)*({y0}+({y1}-{y0})*on/{frames - 1})':"
        f"d={frames}:s={W}x{H}:fps={FPS},"
        f"trim=duration={duration:.3f},setpts=PTS-STARTPTS,format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(src),
            "-vf", vf, "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", str(dest),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def card_clip(duration: float, dest: Path) -> None:
    frames = max(2, int(round(duration * FPS)))
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(CHOICE),
            "-vf", f"scale={W}:{H},format=yuv420p",
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
            "-pix_fmt", "yuv420p", "-an", str(dest),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def measure_loudness(path: Path) -> dict:
    proc = subprocess.run(
        [
            "ffmpeg", "-i", str(path),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    blob = proc.stderr[proc.stderr.rfind("{") :]
    return json.loads(blob)


def mix_audio(narration_dur: float, total: float, dest: Path) -> None:
    # Pad narration through the silent card, loop the CC0 bed, duck it under speech.
    filt = (
        f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        f"apad=pad_dur={CARD_HOLD:.3f},atrim=0:{total:.3f},asplit=2[voice][sc];"
        f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        f"aloop=loop=-1:size=2000000000,atrim=0:{total:.3f},volume=0.22[bed];"
        f"[bed][sc]sidechaincompress=threshold=0.025:ratio=7:attack=40:release=380:makeup=1[ducked];"
        f"[voice][ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mix]"
    )
    premix = WORK / "premix.wav"
    run(
        [
            "ffmpeg", "-y", "-i", str(VOICE), "-i", str(MUSIC),
            "-filter_complex", filt, "-map", "[mix]", str(premix),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    measured = measure_loudness(premix)
    print("premix loudness", {k: measured[k] for k in ("input_i", "input_tp", "input_lra")})
    loud = (
        "loudnorm=I=-14:TP=-1.5:LRA=11:"
        f"measured_I={measured['input_i']}:"
        f"measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:"
        f"measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:"
        "linear=true:print_format=summary"
    )
    run(
        ["ffmpeg", "-y", "-i", str(premix), "-af", loud, str(dest)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def main() -> None:
    if not MUSIC.exists():
        raise SystemExit("licensed ambient bed is missing; stop rather than use unlicensed music")
    if not CAPTIONS.exists() or not WORDS.exists():
        raise SystemExit("captions are missing; run proofread and captions.py first")
    WORK.mkdir(parents=True, exist_ok=True)
    render_choice_card()
    beats = json.loads(BEATS.read_text(encoding="utf-8"))
    words = json.loads(WORDS.read_text(encoding="utf-8"))["words"]
    narration_dur = float(beats["duration"])
    total = narration_dur + CARD_HOLD
    times = board_times(words, narration_dur)
    (WORK / "board-times.json").write_text(json.dumps(times, indent=2) + "\n", encoding="utf-8")

    clips = []
    for board, start, end in times:
        dest = WORK / f"board-{board:02d}.mp4"
        print(f"board {board:02d} {start:.2f}-{end:.2f}s", flush=True)
        ken_burns(board, end - start, dest)
        clips.append(dest)
    card = WORK / "choice-card.mp4"
    card_clip(CARD_HOLD, card)
    clips.append(card)

    concat_list = WORK / "concat.txt"
    concat_list.write_text("".join(f"file '{p.resolve()}'\n" for p in clips), encoding="utf-8")
    silent = WORK / "picture.mp4"
    run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy", str(silent),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    audio = WORK / "mix.wav"
    mix_audio(narration_dur, total, audio)

    srt = WORK / "burn.srt"
    shutil.copy2(CAPTIONS, srt)
    # Escape path for the subtitles filter.
    srt_filter = str(srt).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    fonts = "/usr/share/fonts/truetype/atkinson-hyperlegible"
    vf = (
        f"subtitles={srt_filter}:fontsdir={fonts}:"
        "force_style='FontName=Atkinson Hyperlegible,FontSize=28,"
        "PrimaryColour=&H00E8F0F4,OutlineColour=&H00101010,BorderStyle=1,"
        "Outline=2,Shadow=0,Alignment=2,MarginV=52'"
    )
    run(
        [
            "ffmpeg", "-y", "-i", str(silent), "-i", str(audio),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-t", f"{total:.3f}",
            str(OUT),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    final = measure_loudness(OUT)
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(OUT)],
        text=True,
    ).strip()
    report = {
        "mp4": str(OUT),
        "duration": float(probe),
        "loudness_i": final.get("input_i"),
        "choice_card_seconds": CARD_HOLD,
        "music": str(MUSIC.name),
    }
    (WORK / "assemble-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
