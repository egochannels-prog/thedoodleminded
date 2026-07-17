# TheDoodleMinded — One-Time Setup

Provide everything below **once**. After that, the pipeline runs on schedule and pings you on Telegram for human review.

---

## 1. API keys & files (required)

### A. Google Gemini (scripts + images)

1. Go to [Google AI Studio](https://aistudio.google.com/apikey)
2. Create an API key
3. Add to `.env` as `GEMINI_API_KEY`

### B. Groq (backup scripts + captions)

1. Go to [console.groq.com](https://console.groq.com)
2. Create API key
3. Add to `.env` as `GROQ_API_KEY`

### C. YouTube upload (Google Cloud OAuth)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (e.g. `thedoodleminded`)
3. Enable **YouTube Data API v3**
4. Configure **OAuth consent screen** (External → add your Gmail as test user)
5. Create **OAuth client ID** → Application type: **Desktop app**
6. Download JSON → save as `secrets/client_secret.json`
7. Run once locally: `python scripts/youtube_auth.py` (opens browser, saves refresh token)

### D. Telegram (alerts + approve/reject)

1. Message [@BotFather](https://t.me/BotFather) → `/newbot` → name e.g. `TheDoodleMinded Bot`
2. Copy the **bot token** → `TELEGRAM_BOT_TOKEN`
3. Message [@userinfobot](https://t.me/userinfobot) → copy your **chat ID** → `TELEGRAM_CHAT_ID`
4. Start a chat with your new bot (tap Start) so it can message you

---

## 2. Preferences (reply in chat or set in `.env`)

| Setting | Options | Default |
|---------|---------|---------|
| Voice | `en-US` or `en-GB` | `en-US` |
| Character name | any | `Alex` |
| Review timeout | auto-reject if no reply in X hours | 24h |

---

## 3. Optional

- **Leonardo.ai** API key for extra sketch images if Gemini caps are hit
- **GitHub repo** if you want cloud runs via GitHub Actions (no local PC)

---

## 4. What you send me (one message)

Paste or attach:

```
GEMINI_API_KEY=...
GROQ_API_KEY=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
VOICE_LOCALE=en-US
```

Plus file: `client_secret.json` (or add to `secrets/` yourself and run auth script)

**Do not post API keys in public channels.** Send here in Cursor chat only, or add to `.env` locally.

---

## 5. After setup — your daily involvement

1. Telegram sends: thumbnail + title + script summary + preview link
2. Reply **/approve** or tap Approve → video goes public at optimal time
3. Reply **/reject** + reason → pipeline regenerates
4. ~5 minutes/day unless you want zero involvement (then we auto-approve after 24h)
