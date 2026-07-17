#!/usr/bin/env python3
"""Upload video to YouTube as private (pending review)."""

import json
import os
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import env


SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _credentials() -> Credentials:
    token_file = env("YOUTUBE_TOKEN_FILE", "secrets/youtube_token.json")
    creds = Credentials.from_authorized_user_file(token_file, SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        Path(token_file).write_text(creds.to_json())
    return creds


def upload_video(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    video_type: str,
) -> str:
    youtube = build("youtube", "v3", credentials=_credentials())

    if video_type == "short":
        description = description + "\n\n#Shorts"

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": "27",  # Education
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Upload {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"Uploaded private video: {video_id}")
    return video_id


def publish_video(video_id: str) -> None:
    youtube = build("youtube", "v3", credentials=_credentials())
    youtube.videos().update(
        part="status",
        body={"id": video_id, "status": {"privacyStatus": "public"}},
    ).execute()
    print(f"Published: {video_id}")


def save_pending(run_id: str, video_id: str, meta: dict) -> None:
    pending = Path("data/pending_reviews.json")
    pending.parent.mkdir(exist_ok=True)
    data = []
    if pending.exists():
        data = json.loads(pending.read_text())
    data.append({"run_id": run_id, "video_id": video_id, **meta})
    pending.write_text(json.dumps(data, indent=2))
