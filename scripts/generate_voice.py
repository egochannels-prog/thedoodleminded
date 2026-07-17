#!/usr/bin/env python3
"""Text-to-speech via Edge TTS (free)."""

import asyncio
import sys
from pathlib import Path

import edge_tts

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, output_dir

VOICE_MAP = {
    "en-US": "en-US-GuyNeural",
    "en-GB": "en-GB-RyanNeural",
}


async def _speak(text: str, out_path: Path, voice: str) -> None:
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(out_path))


def generate_voice(script_text: str, run_id: str) -> Path:
    locale = env("VOICE_LOCALE", "en-US")
    voice = VOICE_MAP.get(locale, "en-US-GuyNeural")
    out = output_dir() / run_id / "narration.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_speak(script_text, out, voice))
    print(f"Voice saved: {out}")
    return out
