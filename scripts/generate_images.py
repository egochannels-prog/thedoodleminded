#!/usr/bin/env python3
"""Generate one locked Ahad pencil-sketch still per beat."""

from __future__ import annotations

import sys
import time
import urllib.parse
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, load_channel_config, output_dir

LONG_SIZE = (1920, 1080)
SHORT_SIZE = (1080, 1920)
PLACEHOLDER_MARKERS = ("stick-figure", "stick figure", "placeholder image")


def _frame_size(video_type: str) -> tuple[int, int]:
    return SHORT_SIZE if video_type == "short" else LONG_SIZE


def _locked_style(cfg: dict) -> str:
    char = cfg["content"]["character"]
    return (
        f"{char['style']}. Recurring character {char['name']}: young adult male, "
        "round face, short dark messy hair, expressive eyes, simple casual hoodie. "
        "Hand-drawn pencil sketch, soft shading, warm cream paper background, "
        "clean linework, monochrome graphite, no text, no watermark, no photorealism."
    )


def _build_prompt(scene_visual: str, cfg: dict) -> str:
    char = cfg["content"]["character"]
    visual = (scene_visual or "").strip()
    if char["name"] not in visual:
        visual = f"{char['name']} in the scene. {visual}".strip()
    if "pencil" not in visual.lower() and "sketch" not in visual.lower():
        visual = f"pencil sketch. {visual}"
    return (
        "PENCIL SKETCH DRAWING ONLY, graphite illustration on cream paper, "
        "not a photograph, not photorealistic, not 3D, not anime. "
        f"{_locked_style(cfg)} Scene: {visual}"
    )


def _gemini_image(prompt: str, out_path: Path) -> bool:
    if not env("GEMINI_API_KEY"):
        return False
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


def _pollinations_image(prompt: str, out_path: Path, size: tuple[int, int]) -> bool:
    width, height = size
    models = ["flux", "turbo", None]
    for model in models:
        for attempt in range(3):
            try:
                url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:800])
                params = {
                    "width": width,
                    "height": height,
                    "nologo": "true",
                    "seed": attempt + 1,
                }
                if model:
                    params["model"] = model
                resp = httpx.get(url, params=params, timeout=180, follow_redirects=True)
                if resp.status_code == 200 and len(resp.content) > 1000:
                    out_path.write_bytes(resp.content)
                    return True
                print(f"Pollinations {model} attempt {attempt+1}: HTTP {resp.status_code}")
                if resp.status_code == 402:
                    wait = 46
                    try:
                        payload = resp.json()
                        message = str((payload.get("error") or {}).get("message") or "")
                        if "Retry after" in message:
                            digits = "".join(ch if ch.isdigit() else " " for ch in message.split("Retry after", 1)[1])
                            wait = max(wait, int(digits.split()[0]) + 2)
                    except Exception:
                        pass
                    print(f"Pollinations free limit; waiting {wait}s")
                    time.sleep(wait)
                    continue
            except Exception as e:
                print(f"Pollinations failed: {e}")
            time.sleep(2)
    return False


def _placeholder_image(prompt: str, out_path: Path, size: tuple[int, int]) -> bool:
    """Shorts-only fallback. Long-form rejects this stick-figure plate."""
    width, height = size
    img = Image.new("RGB", size, color=(245, 240, 230))
    draw = ImageDraw.Draw(img)
    margin = 40
    draw.rectangle([(margin, margin), (width - margin, height - margin)], outline=(80, 80, 80), width=3)
    cx, cy = width // 2, height // 2
    draw.ellipse([(cx - 40, cy - 180), (cx + 40, cy - 100)], outline=(50, 50, 50), width=3)
    draw.line([(cx, cy - 100), (cx, cy + 80)], fill=(50, 50, 50), width=3)
    draw.line([(cx, cy - 40), (cx - 80, cy + 40)], fill=(50, 50, 50), width=3)
    draw.line([(cx, cy - 40), (cx + 80, cy + 40)], fill=(50, 50, 50), width=3)
    draw.line([(cx, cy + 80), (cx - 60, cy + 200)], fill=(50, 50, 50), width=3)
    draw.line([(cx, cy + 80), (cx + 60, cy + 200)], fill=(50, 50, 50), width=3)
    text = prompt[:120] + ("..." if len(prompt) > 120 else "")
    draw.text((60, height - 80), text, fill=(100, 100, 100))
    img.save(out_path)
    print(f"Placeholder image: {out_path}")
    return True


def _looks_like_placeholder(path: Path) -> bool:
    name = path.name.lower()
    if any(marker in name for marker in PLACEHOLDER_MARKERS):
        return True
    try:
        img = Image.open(path).convert("RGB")
    except Exception:
        return True
    # The shorts placeholder is a cream field with a thin stick figure and almost no shading.
    extrema = img.convert("L").getextrema()
    if extrema[1] - extrema[0] < 18:
        return True
    return False


def _pencil_lock(img: Image.Image) -> Image.Image:
    """Force a graphite-on-cream look even if the generator returns a photo."""
    gray = ImageOps.grayscale(img)
    inverted = ImageOps.invert(gray)
    blur = inverted.filter(ImageFilter.GaussianBlur(radius=7))
    g = np.asarray(gray, dtype=np.float32)
    b = np.asarray(blur, dtype=np.float32)
    dodge = np.clip(g * 255.0 / (255.0 - b + 1.0), 0, 255).astype(np.uint8)
    sketch = Image.fromarray(dodge, mode="L")
    paper = Image.new("RGB", sketch.size, (245, 240, 230))
    ink = ImageOps.colorize(sketch, black=(42, 40, 38), white=(245, 240, 230))
    return Image.blend(paper, ink, 0.92)


def _fit_frame(src: Path, dest: Path, size: tuple[int, int], pencil_lock: bool) -> None:
    img = Image.open(src).convert("RGB")
    target_w, target_h = size
    src_w, src_h = img.size
    scale = max(target_w / src_w, target_h / src_h)
    resized = img.resize(
        (max(1, int(src_w * scale)), max(1, int(src_h * scale))),
        Image.Resampling.LANCZOS,
    )
    left = max(0, (resized.width - target_w) // 2)
    top = max(0, (resized.height - target_h) // 2)
    cropped = resized.crop((left, top, left + target_w, top + target_h))
    if pencil_lock:
        cropped = _pencil_lock(cropped)
        # Drop the generator watermark that sits on the lower-right edge, then restore 1920x1080.
        cropped = cropped.crop((0, 0, target_w - 18, target_h - 48)).resize(
            (target_w, target_h), Image.Resampling.LANCZOS
        )
    cropped.save(dest)


def generate_scene_images(
    scenes: list,
    run_id: str,
    video_type: str = "long",
) -> list[Path]:
    cfg = load_channel_config()
    size = _frame_size(video_type)
    long_form = video_type != "short"
    img_dir = output_dir() / run_id / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    if not scenes:
        raise RuntimeError("No beats/scenes to illustrate")

    for scene in scenes:
        n = int(scene["n"])
        prompt = _build_prompt(scene.get("visual") or scene.get("narration") or "", cfg)
        raw = img_dir / f"scene_{n:03d}_raw"
        out = img_dir / f"scene_{n:03d}.png"

        ok = _pollinations_image(prompt, raw, size) or _gemini_image(prompt, raw)
        used_placeholder = False
        if not ok:
            if long_form:
                raise RuntimeError(
                    f"Long-form beat {n} has no generated still. "
                    "Stick-figure placeholders are rejected for long-form."
                )
            used_placeholder = _placeholder_image(prompt, raw, size)
            ok = used_placeholder

        if not ok:
            raise RuntimeError(f"Failed to generate scene {n}")

        _fit_frame(raw, out, size, pencil_lock=long_form)
        if long_form and (used_placeholder or _looks_like_placeholder(out)):
            raise RuntimeError(
                f"Long-form beat {n} resolved to a placeholder or empty plate. "
                "Regenerate the still; do not ship stick figures."
            )
        width, height = Image.open(out).size
        if (width, height) != size:
            raise RuntimeError(f"Beat {n} still is {width}x{height}, expected {size[0]}x{size[1]}")

        paths.append(out)
        print(f"Scene {n} ready: {out} ({width}x{height})")

    return paths
