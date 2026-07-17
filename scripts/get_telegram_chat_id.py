#!/usr/bin/env python3
"""Run after messaging @Thedoodleminded_bot with /start"""

import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

token = os.environ.get("TELEGRAM_BOT_TOKEN")
if not token:
    sys.exit("TELEGRAM_BOT_TOKEN missing in .env")

resp = httpx.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
resp.raise_for_status()
data = resp.json()

if not data.get("result"):
    print("No messages yet. Open Telegram → @Thedoodleminded_bot → tap START → send /start")
    print("Then run this script again.")
    sys.exit(1)

for update in data["result"]:
    msg = update.get("message") or update.get("edited_message")
    if msg:
        chat = msg["chat"]
        print(f"Chat ID: {chat['id']}")
        print(f"Name: {chat.get('first_name', '')} {chat.get('last_name', '')}")
        print(f"\nAdd to .env:\nTELEGRAM_CHAT_ID={chat['id']}")
