#!/usr/bin/env python3
"""Telegram bot: /approve and /reject for pending videos."""

import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.youtube_upload import publish_video

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
PENDING = Path("data/pending_reviews.json")


def _load_pending() -> list:
    if not PENDING.exists():
        return []
    return json.loads(PENDING.read_text())


def _save_pending(data: list) -> None:
    PENDING.write_text(json.dumps(data, indent=2))


def _handle_command(text: str) -> str:
    parts = text.strip().split(maxsplit=2)
    if not parts:
        return "Commands: /approve VIDEO_ID | /reject VIDEO_ID reason | /status"

    cmd = parts[0].lower()
    if cmd == "/status":
        pending = _load_pending()
        if not pending:
            return "No pending reviews."
        lines = [f"• {p['video_id']}: {p['title']}" for p in pending]
        return "Pending:\n" + "\n".join(lines)

    if len(parts) < 2:
        return "Usage: /approve VIDEO_ID or /reject VIDEO_ID reason"

    video_id = parts[1]
    pending = _load_pending()
    match = next((p for p in pending if p["video_id"] == video_id), None)

    if not match:
        return f"No pending video with ID {video_id}"

    if cmd == "/approve":
        publish_video(video_id)
        pending = [p for p in pending if p["video_id"] != video_id]
        _save_pending(pending)
        return f"✅ Published: https://youtu.be/{video_id}"

    if cmd == "/reject":
        reason = parts[2] if len(parts) > 2 else "no reason"
        pending = [p for p in pending if p["video_id"] != video_id]
        _save_pending(pending)
        return f"❌ Rejected {video_id}. Reason: {reason}\nRe-run pipeline to regenerate."

    return "Unknown command."


def poll() -> None:
    offset = 0
    print("Telegram bot polling...")
    while True:
        try:
            resp = httpx.get(
                f"{API}/getUpdates",
                params={"offset": offset, "timeout": 30},
                timeout=60,
            )
            data = resp.json()
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message")
                if not msg or "text" not in msg:
                    continue
                text = msg["text"]
                if text.startswith("/"):
                    reply = _handle_command(text)
                    httpx.post(
                        f"{API}/sendMessage",
                        json={"chat_id": msg["chat"]["id"], "text": reply},
                        timeout=30,
                    )
        except Exception as e:
            print(f"Poll error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    poll()
