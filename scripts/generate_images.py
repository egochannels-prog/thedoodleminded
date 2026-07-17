#!/usr/bin/env python3
"""Generate pencil-style scene images."""

import sys
import time
import urllib.parse
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, load_channel_config, output_dir


def _build_prompt(scene_visual: str, cfg: dict) -> str:
    char = cfg["content"]["character"]
    return (
        f"pencil sketch drawing, {char['style']}. "
        f"Scene: {scene_visual}. monochrome graphite on cream paper"
    )


def _gemini_image(prompt: str, out_path: Path) -> bool:
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=env("GEMINI_API_KEY"))
        for model in [
            "gemini-2.0-flash-preview-image-generation",
            "imagen-3.0-generate-002",
        ]:
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]),
                )
                for part in response.candidates[0].content.parts:
                    if part.inline_data and part.inline_data.data:
                        out_path.write_bytes(part.inline_data.data)
                        return True
            except Exception as inner:
                print(f"Gemini {model} failed: {inner}")
    except Exception as e:
        print(f"Gemini image failed: {e}")
    return False


def _pollinations_image(prompt: str, out_path: Path) -> bool:
    models = ["flux", "turbo", None]
    for model in models:
        for attempt in range(3):
            try:
                url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:800])
                params = {"width": 1280, "height": 720, "nologo": "true", "seed": attempt + 1}
                if model:
                    params["model"] = model
                resp = httpx.get(url, params=params, timeout=180, follow_redirects=True)
                if resp.status_code == 200 and len(resp.content) > 1000:
                    out_path.write_bytes(resp.content)
                    return True
                print(f"Pollinations {model} attempt {attempt+1}: HTTP {resp.status_code}")
            except Exception as e:
                print(f"Pollinations failed: {e}")
            time.sleep(2)
    return False


def _placeholder_image(prompt: str, out_path: Path) -> bool:
    """Sketch-style fallback so pipeline never hard-fails."""
    img = Image.new("RGB", (1280, 720), color=(245, 240, 230))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(40, 40), (1240, 680)], outline=(80, 80, 80), width=3)
    # Simple stick-figure doodle
    draw.ellipse([(600, 120), (680, 200)], outline=(50, 50, 50), width=3)
    draw.line([(640, 200), (640, 400)], fill=(50, 50, 50), width=3)
    draw.line([(640, 260), (560, 340)], fill=(50, 50, 50), width=3)
    draw.line([(640, 260), (720, 340)], fill=(50, 50, 50), width=3)
    draw.line([(640, 400), (580, 520)], fill=(50, 50, 50), width=3)
    draw.line([(640, 400), (700, 520)], fill=(50, 50, 50), width=3)
    text = prompt[:120] + ("..." if len(prompt) > 120 else "")
    draw.text((60, 600), text, fill=(100, 100, 100))
    img.save(out_path)
    print(f"Placeholder image: {out_path}")
    return True


def generate_scene_images(scenes: list, run_id: str) -> list[Path]:
    cfg = load_channel_config()
    img_dir = output_dir() / run_id / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    for scene in scenes:
        n = scene["n"]
        prompt = _build_prompt(scene["visual"], cfg)
        out = img_dir / f"scene_{n:02d}.png"

        ok = _pollinations_image(prompt, out) or _gemini_image(prompt, out) or _placeholder_image(prompt, out)

        if not ok:
            raise RuntimeError(f"Failed to generate scene {n}")

        img = Image.open(out).convert("RGB")
        img = img.resize((1280, 720), Image.Resampling.LANCZOS)
        img.save(out)
        paths.append(out)
        print(f"Scene {n} ready: {out}")

    return paths
