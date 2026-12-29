# TheDoodleMinded — YouTube Automation

Automated pipeline for **@TheDoodleMinded**: psychology scripts → pencil visuals → voice → video → YouTube (private) → Telegram review.

## Quick start (one-time)

```bash
cd "/Users/waqas/youtube automation"
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # already configured if you set up with the director
```

### Local tools for long-form (Kokoro, captions, loudness)

A fresh machine can install the CPU narration and caption stack used by long-form voice, captions, and assembly:

```bash
bash scripts/setup_local_tools.sh
source .venv/bin/activate
python scripts/verify_local_tools.py
```

Details: [docs/local-tools.md](docs/local-tools.md). Long-form narration uses Kokoro, one clip per beat. Edge TTS in `requirements.txt` stays available as a fallback.


### 1. Telegram chat ID
Open Telegram → **@Thedoodleminded_bot** → tap **Start** → send `/start`

```bash
python scripts/get_telegram_chat_id.py
# Add TELEGRAM_CHAT_ID=... to .env
python scripts/telegram_notify.py   # test message
```

### 2. YouTube OAuth (required once)
```bash
python scripts/youtube_auth.py
```
Sign in with the Google account that owns TheDoodleMinded.

### 3. Test pipeline
```bash
python scripts/run_pipeline.py short
```

### 4. Telegram approve bot (keep running or use GitHub Actions)
```bash
python scripts/telegram_bot.py
```
Reply: `/approve VIDEO_ID` or `/reject VIDEO_ID reason`

## Schedule
- **Short:** daily 17:00 UTC (GitHub Actions)
- **Long-form:** every 3 days 18:00 UTC

## GitHub Actions secrets
Add these at https://github.com/egochannels-prog/thedoodleminded/settings/secrets/actions

| Secret | Value |
|--------|-------|
| `GEMINI_API_KEY` | From AI Studio (use `AIzaSy...` key) |
| `GROQ_API_KEY` | Groq console |
| `TELEGRAM_BOT_TOKEN` | BotFather |
| `TELEGRAM_CHAT_ID` | From get_telegram_chat_id.py |
| `YOUTUBE_CLIENT_SECRET_JSON` | Full contents of client_secret.json |
| `YOUTUBE_TOKEN_JSON` | Full contents of youtube_token.json after auth |

## Fix Gemini quota
Your current Gemini key shows **limit: 0**. Create a new key at https://aistudio.google.com/apikey (starts with `AIzaSy...`) and update `.env`.
