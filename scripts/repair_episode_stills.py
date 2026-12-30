#!/usr/bin/env python3
"""Repair episode 1 stills that clearly break the locked character bible.

Starts from stills/_pre-repair, and from the regenerated father still for board 04.
Only clear breaks are touched:
- station clocks read 11:47
- Nell has one mole, on her right cheek
- unposted papers on board 10 have no lettering
- the future-room door on board 15 is warm yellow, and the clerk is left alone
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
STILLS = ROOT / "output" / "museum-of-almost" / "episode-01" / "stills"
SOURCE = STILLS / "_pre-repair"
REGEN = STILLS / "_regen" / "board-04.jpg"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def restore() -> None:
    for src in sorted(SOURCE.glob("board-*.jpg")):
        chosen = REGEN if src.name == "board-04.jpg" else src
        if not chosen.exists():
            raise SystemExit(f"missing {chosen}")
        shutil.copy2(chosen, STILLS / src.name)


def skin_median(arr: np.ndarray, x: int, y: int, radius: int = 14) -> np.ndarray:
    h, w = arr.shape[:2]
    patch = arr[max(0, y - radius) : min(h, y + radius + 1), max(0, x - radius) : min(w, x + radius + 1)]
    flat = patch.reshape(-1, 3)
    lum = flat.mean(axis=1)
    keep = (lum > 80) & (lum < 185)
    chosen = flat[keep] if keep.sum() >= 8 else flat
    return np.median(chosen, axis=0)


def cover(arr: np.ndarray, x: int, y: int, radius: int) -> None:
    """Fill a small mark from nearby cheek clay. Radius stays tight so the cheek is not smeared."""
    h, w = arr.shape[:2]
    color = skin_median(arr, x, y, radius + 10)
    rng = np.random.default_rng(x * 917 + y)
    for py in range(y - radius - 1, y + radius + 2):
        for px in range(x - radius - 1, x + radius + 2):
            if not (0 <= py < h and 0 <= px < w):
                continue
            dist = math.hypot(px - x, py - y)
            if dist > radius + 0.8:
                continue
            fill = np.clip(color + rng.normal(0.0, 1.8, size=3), 0, 255)
            alpha = 1.0 if dist <= radius - 0.4 else max(0.0, (radius + 0.8 - dist) / 1.2)
            arr[py, px] = (1.0 - alpha) * arr[py, px] + alpha * fill


def place_mole(arr: np.ndarray, x: int, y: int, radius: int = 3) -> None:
    h, w = arr.shape[:2]
    base = skin_median(arr, x, y, 10)
    mole = np.clip(base * 0.24 + np.array([14.0, 9.0, 7.0]), 0, 255)
    for py in range(y - radius - 1, y + radius + 2):
        for px in range(x - radius - 1, x + radius + 2):
            if not (0 <= py < h and 0 <= px < w):
                continue
            dist = math.hypot(px - x, py - y)
            if dist > radius + 0.4:
                continue
            alpha = 0.95 if dist <= radius - 0.2 else 0.4
            arr[py, px] = (1.0 - alpha) * arr[py, px] + alpha * mole


# Coordinates measured on the 1280x720 source stills.
# Facing the camera, her right cheek is on the viewer's left.
# Profiles that show only the left cheek lose the visible mole; the right cheek is hidden.
MOLES = {
    "board-02.jpg": {"cover": [(672, 122, 6)], "place": (624, 122)},
    "board-03.jpg": {"cover": [(764, 303, 8), (765, 294, 12)], "place": (536, 303)},
    "board-05.jpg": {"cover": [(672, 112, 6)], "place": (620, 112)},
    "board-10.jpg": {"cover": [(808, 232, 5)], "place": None},
    "board-11.jpg": {"cover": [(808, 172, 6)], "place": (746, 176)},
    "board-13.jpg": {"cover": [(748, 238, 6)], "place": (668, 238)},
    "board-14.jpg": {"cover": [(758, 248, 6)], "place": (662, 248)},
    "board-15.jpg": {"cover": [(432, 232, 6), (413, 236, 6)], "place": None},
    "board-16.jpg": {"cover": [(478, 278, 7)], "place": (302, 278)},
    "board-17.jpg": {"cover": [(862, 224, 6)], "place": (794, 224)},
    "board-18.jpg": {"cover": [(472, 216, 6)], "place": (384, 216)},
}


def repair_moles() -> None:
    for name, spec in MOLES.items():
        path = STILLS / name
        arr = np.array(Image.open(path).convert("RGB")).astype(np.float32)
        for x, y, radius in spec["cover"]:
            cover(arr, x, y, radius)
        if spec["place"]:
            place_mole(arr, spec["place"][0], spec["place"][1])
        Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, quality=93)
        print(f"mole {name}")


def blank_lettering() -> None:
    path = STILLS / "board-10.jpg"
    arr = np.array(Image.open(path).convert("RGB")).astype(np.float32)
    # Letter marks sit on the right edge of both paper stacks and are close to paper value.
    bands = [(112, 300, 180, 350), (108, 488, 180, 568)]
    rng = np.random.default_rng(10)
    lum = arr.mean(axis=2)
    for x0, y0, x1, y1 in bands:
        for y in range(y0, y1):
            paper_xs = [x for x in range(70, x0) if lum[y, x] > 112]
            if len(paper_xs) < 4:
                continue
            src = arr[y, paper_xs[-6:]]
            fill = np.median(src, axis=0)
            for x in range(x0, x1):
                if lum[y, x] < 78:
                    continue
                arr[y, x] = np.clip(fill + rng.normal(0.0, 1.4, size=3), 0, 255)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, quality=93)
    print("lettering board-10")


def paint_future_door() -> None:
    """Recolor only the wooden door on the right. The clerk stays in front of it."""
    path = STILLS / "board-15.jpg"
    arr = np.array(Image.open(path).convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    yellow = np.array([208.0, 162.0, 58.0])
    # Door panel sits to the right of the clerk. Stop above the counter line.
    for y in range(8, 500):
        for x in range(978, min(w, 1264)):
            r, g, b = arr[y, x]
            lum = (r + g + b) / 3.0
            if lum < 24 or lum > 200:
                continue
            # Wood: warm, red well above blue. Skip grey hair, cardigan, and the pale card.
            if r < g + 12 or g < b + 4 or (r - b) < 28:
                continue
            shade = float(np.clip(lum / 95.0, 0.42, 1.2))
            target = np.clip(yellow * shade, 0, 255)
            arr[y, x] = 0.22 * arr[y, x] + 0.78 * target
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, quality=93)
    print("door board-15")


def draw_clock(path: Path, cx: int, cy: int, radius: int, numbered: bool) -> None:
    im = Image.open(path).convert("RGB")
    arr = np.array(im).astype(np.float32)
    samples = []
    h, w = arr.shape[:2]
    for y in range(max(0, cy - radius), min(h, cy + radius + 1)):
        for x in range(max(0, cx - radius), min(w, cx + radius + 1)):
            dist = math.hypot(x - cx, y - cy)
            if radius * 0.25 < dist < radius * 0.62 and arr[y, x].mean() > 110:
                samples.append(arr[y, x])
    face = np.median(samples, axis=0) if samples else np.array([214.0, 196.0, 160.0])
    ink = tuple(int(v) for v in np.clip(face * 0.16 + np.array([18.0, 14.0, 10.0]), 0, 255))
    face_rgb = tuple(int(v) for v in np.clip(face, 0, 255))

    scale = 4
    big = im.resize((im.width * scale, im.height * scale), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(big)
    scx, scy, sr = cx * scale, cy * scale, radius * scale
    inset = int(sr * 0.86)
    draw.ellipse((scx - inset, scy - inset, scx + inset, scy + inset), fill=face_rgb)

    if numbered:
        font = ImageFont.truetype(FONT, max(18, int(radius * 0.22 * scale)))
        for n in range(1, 13):
            ang = math.radians(n * 30)
            tx = scx + math.sin(ang) * sr * 0.68
            ty = scy - math.cos(ang) * sr * 0.68
            label = str(n)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((tx - tw / 2, ty - th / 2 - bbox[1]), label, font=font, fill=ink)
    else:
        for n in range(12):
            ang = math.radians(n * 30)
            outer = sr * 0.78
            inner = sr * (0.62 if n % 3 == 0 else 0.68)
            draw.line(
                [
                    (scx + math.sin(ang) * inner, scy - math.cos(ang) * inner),
                    (scx + math.sin(ang) * outer, scy - math.cos(ang) * outer),
                ],
                fill=ink,
                width=max(3, int(sr * 0.035)),
            )

    def tip(deg: float, length: float) -> tuple[float, float]:
        rad = math.radians(deg)
        return scx + math.sin(rad) * length, scy - math.cos(rad) * length

    hour = 11 * 30 + 47 / 60 * 30
    minute = 47 / 60 * 360
    draw.line([(scx, scy), tip(hour, sr * 0.46)], fill=ink, width=max(5, int(sr * 0.07)))
    draw.line([(scx, scy), tip(minute, sr * 0.68)], fill=ink, width=max(4, int(sr * 0.045)))
    hub = max(4, int(sr * 0.055))
    draw.ellipse((scx - hub, scy - hub, scx + hub, scy + hub), fill=ink)
    big.resize(im.size, Image.Resampling.LANCZOS).save(path, quality=93)
    print(f"clock 11:47 {path.name}")


def main() -> None:
    if not SOURCE.exists() or not REGEN.exists():
        raise SystemExit("missing still sources")
    restore()
    repair_moles()
    blank_lettering()
    paint_future_door()
    draw_clock(STILLS / "board-01.jpg", cx=691, cy=132, radius=40, numbered=False)
    draw_clock(STILLS / "board-02.jpg", cx=905, cy=116, radius=72, numbered=True)
    draw_clock(STILLS / "board-04.jpg", cx=633, cy=128, radius=40, numbered=False)
    print("repairs written", STILLS)


if __name__ == "__main__":
    main()
