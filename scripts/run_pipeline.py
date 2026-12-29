#!/usr/bin/env python3
"""Main pipeline: topic → script → images → voice → video → upload → Telegram.

Long-form now scouts and researches first. A failed script gate stops the run
before voice or images.
"""

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env, load_channel_config, output_dir
from scripts.generate_script import generate_script
from scripts.script_gate import ScriptGateError, demo_unresolved_gate
from scripts.topic_scout import write_scout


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


def run(video_type: str = "short", topic: str | None = None, script_only: bool = False) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    run_dir = output_dir() / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    if video_type == "long" and not topic:
        scout = write_scout(run_dir)
        topic = scout["recommended"]["question"]
    else:
        topic = topic or _next_topic(video_type)
    print(f"=== Pipeline {run_id} | {video_type} | {topic} ===")

    try:
        script_data = generate_script(
            video_type,
            topic,
            run_dir=run_dir,
            raise_on_fail=(video_type == "long"),
        )
    except ScriptGateError as exc:
        print(str(exc))
        print("Voice and images were not started.")
        (run_dir / "gate.json").write_text(json.dumps(exc.result, indent=2))
        raise

    meta_path = run_dir / "script.json"
    meta_path.write_text(json.dumps(script_data, indent=2))

    if script_only or video_type == "long" and script_data.get("gate", {}).get("passed") is False:
        print(f"Script stage only. Artifacts: {run_dir}")
        return {
            "run_id": run_id,
            "video_id": None,
            "title": script_data.get("title"),
            "gate": script_data.get("gate"),
            "run_dir": str(run_dir),
        }

    if script_only:
        print(f"Script stage only. Artifacts: {run_dir}")
        return {"run_id": run_id, "title": script_data.get("title"), "run_dir": str(run_dir)}

    from scripts.assemble_video import assemble_video
    from scripts.generate_images import generate_scene_images
    from scripts.generate_voice import generate_voice
    from scripts.telegram_notify import send_review_request
    from scripts.youtube_upload import save_pending, upload_video

    beats = script_data.get("beats") or script_data.get("scenes") or []
    images = generate_scene_images(beats, run_id, video_type=video_type)
    audio = generate_voice(script_data["script"], run_id, beats=beats)
    video = assemble_video(images, audio, run_id, video_type, script_data=script_data)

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
    argv = sys.argv[1:]
    if "--demo-gate-fail" in argv:
        cfg = load_channel_config()
        result = demo_unresolved_gate(cfg)
        print(json.dumps(result, indent=2))
        sys.exit(0 if not result["passed"] else 1)

    script_only = "--script-only" in argv or "--dry-run" in argv
    argv = [a for a in argv if a not in {"--script-only", "--dry-run", "--demo-gate-fail"}]
    vtype = argv[0] if argv else "short"
    topic = argv[1] if len(argv) > 1 else None
    try:
        result = run(vtype, topic, script_only=script_only)
    except ScriptGateError:
        sys.exit(2)
    print(json.dumps(result, indent=2))
