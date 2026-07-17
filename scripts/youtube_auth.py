#!/usr/bin/env python3
"""One-time OAuth login. Saves refresh token for automated uploads."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def main() -> None:
    secrets = os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "secrets/client_secret.json")
    token_path = Path(os.getenv("YOUTUBE_TOKEN_FILE", "secrets/youtube_token.json"))
    token_path.parent.mkdir(parents=True, exist_ok=True)

    if not Path(secrets).exists():
        raise SystemExit(f"Missing {secrets}. Download from Google Cloud Console.")

    flow = InstalledAppFlow.from_client_secrets_file(secrets, SCOPES)
    creds = flow.run_local_server(port=0)
    token_path.write_text(creds.to_json())
    print(f"Saved token to {token_path}")


if __name__ == "__main__":
    main()
