#!/usr/bin/env python3
"""Generate video script + scene list via Gemini or Groq."""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, load_channel_config


def _prompt(video_type: str, topic: str, cfg: dict) -> str:
    char = cfg["content"]["character"]
    if video_type == "short":
        duration = "30-45 seconds"
        scenes = "3-4"
    else:
        duration = "8-12 minutes"
        scenes = "10-14"

    return f"""You are a YouTube scriptwriter for TheDoodleMinded, a psychology channel.
Character: {char['name']} — {char['style']}
Topic: {topic}
Video type: {video_type} ({duration})

Write an engaging, original script. No copyrighted material. Facts must be plausible.

Return ONLY valid JSON:
{{
  "title": "YouTube title under 70 chars, high CTR",
  "description": "2-paragraph SEO description with keywords",
  "tags": ["tag1", "tag2", ... up to 10],
  "hook": "first 15 seconds narration",
  "script": "full narration text",
  "scenes": [
    {{"n": 1, "narration": "text for this scene", "visual": "pencil sketch scene description featuring {char['name']}"}}
  ]
}}

Use exactly {scenes} scenes. Visual descriptions must include the character style.
"""


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    # Remove invalid control chars inside JSON strings
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return json.loads(text)


def _gemini(prompt: str) -> str:
    from google import genai

    client = genai.Client(api_key=env("GEMINI_API_KEY"))
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )
    return response.text


def _groq(prompt: str) -> str:
    from groq import Groq

    client = Groq(api_key=env("GROQ_API_KEY"))
    r = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        response_format={"type": "json_object"},
    )
    return r.choices[0].message.content


def generate_script(video_type: str, topic: str) -> dict:
    cfg = load_channel_config()
    prompt = _prompt(video_type, topic, cfg)

    for name, fn in [("groq", _groq), ("gemini", _gemini)]:
        try:
            raw = fn(prompt)
            return _parse_json(raw)
        except Exception as e:
            print(f"{name} failed: {e}")

    raise RuntimeError("All script providers failed")


if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "Why silence feels awkward in conversations"
    vtype = sys.argv[2] if len(sys.argv) > 2 else "short"
    result = generate_script(vtype, topic)
    print(json.dumps(result, indent=2))
