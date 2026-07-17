#!/usr/bin/env python3
"""Main pipeline: topic → script → images → voice → video → upload → Telegram."""

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.assemble_video import assemble_video
from scripts.config import env, output_dir
from scripts.generate_images import generate_scene_images
from scripts.generate_script import generate_script
from scripts.generate_voice import generate_voice
from scripts.telegram_notify import send_review_request
from scripts.youtube_upload import save_pending, upload_video


def _next_topic(video_type: str) -> str:
    topics_file = Path("data/topics.json")
    topics = json.loads(topics_file.read_text())
    used_file = Path("data/used_topics.json")
    used = json.loads(used_file.read_text()) if used_file.exists() else []
    for t in topics:
        if t not in used:
            used.append(t)
            used_file.write_text(json.dumps(used, indent=2))
            return t
    return topics[0]


def run(video_type: str = "short", topic: str | None = None) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    topic = topic or _next_topic(video_type)
    print(f"=== Pipeline {run_id} | {video_type} | {topic} ===")

    script_data = generate_script(video_type, topic)
    meta_path = output_dir() / run_id / "script.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(script_data, indent=2))

    images = generate_scene_images(script_data["scenes"], run_id)
    audio = generate_voice(script_data["script"], run_id)
    video = assemble_video(images, audio, run_id, video_type)

    video_id = None
    token_file = Path(env("YOUTUBE_TOKEN_FILE", "secrets/youtube_token.json"))
    if token_file.exists():
        video_id = upload_video(
            video,
            script_data["title"],
            script_data["description"],
            script_data.get("tags", []),
            video_type,
        )
        save_pending(run_id, video_id, {
            "title": script_data["title"],
            "video_type": video_type,
            "topic": topic,
        })
    else:
        print("YouTube token missing — run: python scripts/youtube_auth.py")
        print(f"Local video ready: {video}")

    thumb = images[0] if images else None
    if env("TELEGRAM_CHAT_ID") and video_id:
        send_review_request(
            video_id=video_id,
            title=script_data["title"],
            video_type=video_type,
            script_preview=script_data["script"][:500],
            thumbnail_path=str(thumb) if thumb else None,
        )
    else:
        print("TELEGRAM_CHAT_ID not set — skipping notification")

    return {"run_id": run_id, "video_id": video_id, "title": script_data["title"]}


if __name__ == "__main__":
    vtype = sys.argv[1] if len(sys.argv) > 1 else "short"
    topic = sys.argv[2] if len(sys.argv) > 2 else None
    result = run(vtype, topic)
    print(json.dumps(result, indent=2))
