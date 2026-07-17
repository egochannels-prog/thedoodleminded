#!/usr/bin/env python3
"""Send review notifications to Telegram."""

import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


def send_message(text: str, parse_mode: str = "HTML") -> dict:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    url = TELEGRAM_API.format(token=token, method="sendMessage")
    resp = httpx.post(
        url,
        json={"chat_id": chat_id, "text": text, "parse_mode": parse_mode},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def send_review_request(
    *,
    video_id: str,
    title: str,
    video_type: str,
    script_preview: str,
    thumbnail_path: Optional[str] = None,
) -> None:
    text = (
        f"<b>🎬 TheDoodleMinded — Review needed</b>\n\n"
        f"<b>Type:</b> {video_type}\n"
        f"<b>Title:</b> {title}\n"
        f"<b>Video ID:</b> <code>{video_id}</code>\n"
        f"<b>Studio:</b> https://studio.youtube.com/video/{video_id}/edit\n\n"
        f"<b>Script preview:</b>\n{script_preview[:500]}...\n\n"
        f"Reply <code>/approve {video_id}</code> to publish\n"
        f"Reply <code>/reject {video_id} reason</code> to regenerate"
    )
    send_message(text)
    if thumbnail_path and os.path.exists(thumbnail_path):
        send_photo(thumbnail_path, caption=f"Thumbnail: {title}")


def send_photo(path: str, caption: str = "") -> dict:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    url = TELEGRAM_API.format(token=token, method="sendPhoto")
    with open(path, "rb") as f:
        resp = httpx.post(
            url,
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": f},
            timeout=60,
        )
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    send_message("✅ TheDoodleMinded automation connected. You'll get review alerts here.")
