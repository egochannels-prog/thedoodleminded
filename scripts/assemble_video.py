#!/usr/bin/env python3
"""Assemble images + audio into MP4 with FFmpeg."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import output_dir


def _probe_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(audio_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return float(json.loads(out)["format"]["duration"])


def assemble_video(image_paths: list[Path], audio_path: Path, run_id: str, video_type: str) -> Path:
    work = output_dir() / run_id
    work.mkdir(parents=True, exist_ok=True)
    total_dur = _probe_duration(audio_path)
    per_scene = total_dur / len(image_paths)

    # Build concat demuxer with per-image duration
    concat_list = work / "concat.txt"
    lines = []
    for img in image_paths:
        lines.append(f"file '{img.resolve()}'")
        lines.append(f"duration {per_scene:.3f}")
    lines.append(f"file '{image_paths[-1].resolve()}'")
    concat_list.write_text("\n".join(lines))

    # Scale to 1920x1080 for long, 1080x1920 for shorts
    if video_type == "short":
        vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p"
        out = work / "video.mp4"
    else:
        vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p"
        out = work / "video.mp4"

    silent_video = work / "silent.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-vf", vf, "-r", "30", "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(silent_video),
        ],
        check=True,
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(silent_video), "-i", str(audio_path),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(out),
        ],
        check=True,
    )
    print(f"Video assembled: {out}")
    return out
