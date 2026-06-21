# WhatsApp AI Appointment Bot — Setup Guide

> **Stack:** Meta Cloud API · FastAPI · Claude or Groq (free) · Google Calendar API  
> **Cost:** Practically zero — Groq is free, Meta gives 1,000 free conversations/month, Google Calendar API is free.

---

## Project structure

```
whatsapp-ai-bot/
├── main.py                  # FastAPI app + webhook handler
├── config.py                # Settings loaded from .env
├── state.py                 # In-memory conversation state per phone number
├── whatsapp.py              # Meta Cloud API helpers (send, mark-read)
├── ai_handler.py            # Claude / Groq conversation logic
├── calendar_service.py      # Google Calendar event creation
├── requirements.txt
├── .env                     # ← NEVER commit this
├── .env.example
├── .gitignore
└── google_credentials.json  # ← NEVER commit this
```

---

## Step 1 — Meta WhatsApp Cloud API

1. Go to [developers.facebook.com](https://developers.facebook.com/) and log in with a Facebook account.
2. **Create App** → Type: **Business**.
3. Add the **WhatsApp** product to your app.
4. Under **WhatsApp › API Setup**:
   - Note your **Phone Number ID** (goes into `WHATSAPP_PHONE_NUMBER_ID`).
   - Click **Generate token** (temporary) or create a permanent **System User Token** via Meta Business Suite (recommended for production).
5. **Do not set the webhook URL yet** — you need a public URL first (Step 4).

---

## Step 2 — Google Calendar API (service account)

1. Open [console.cloud.google.com](https://console.cloud.google.com/).
2. **Create a new project** (or use an existing one).
3. Enable **Google Calendar API** for that project.
4. Go to **IAM & Admin › Service Accounts** → **Create Service Account** → give it any name.
5. Click the account → **Keys** tab → **Add Key › Create new key** → JSON → Download.
6. Rename the downloaded file to `google_credentials.json` and place it in the project root.
7. Open **Google Calendar** (calendar.google.com):
   - Settings (⚙️) for the target calendar → **Share with specific people**
   - Paste the service-account email (e.g. `bot@myproject.iam.gserviceaccount.com`)
   - Permission: **Make changes to events**
8. Under **Integrate calendar**, copy the **Calendar ID** → goes into `GOOGLE_CALENDAR_ID`.

---

## Step 3 — Get an AI API key

**Option A — Groq (recommended for zero cost)**
- Sign up at [console.groq.com](https://console.groq.com/)
- Create a free API key → `GROQ_API_KEY=gsk_...`
- Set `AI_PROVIDER=groq` in `.env`

**Option B — Claude (Anthropic)**
- Sign up at [console.anthropic.com](https://console.anthropic.com/)
- Create an API key → `ANTHROPIC_API_KEY=sk-ant-...`
- Set `AI_PROVIDER=claude` in `.env`

---

## Step 4 — Local setup & test

```bash
# Clone / create the folder, then:
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Fill in all values in .env
# Place google_credentials.json in the project root

uvicorn main:app --reload --port 8000
```

**Expose to the internet with ngrok** (free, for local testing):

```bash
# https://ngrok.com/download
ngrok http 8000
# Copy the HTTPS URL, e.g. https://abc123.ngrok-free.app
```

**Register the webhook in Meta Developer Portal:**

1. WhatsApp › Configuration › Edit webhook
2. **Callback URL:** `https://abc123.ngrok-free.app/webhook`
3. **Verify Token:** same string as `WEBHOOK_VERIFY_TOKEN` in your `.env`
4. Click **Verify and save** — FastAPI will respond automatically.
5. Subscribe to the **messages** field.

Send a test message to your WhatsApp test number. You should see it logged and get a reply!

---

## Step 5 — Deploy to production (Render.com — free tier)

1. Push your code to a **GitHub repo** (`.env` and `google_credentials.json` are gitignored).
2. Sign up at [render.com](https://render.com/) → **New › Web Service**.
3. Connect your GitHub repo.
4. Settings:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. **Environment variables:** add every key from `.env` manually in Render's dashboard.
6. For `google_credentials.json`: In Render, go to **Secret Files** → add the file as `google_credentials.json` (paste the JSON content). Set `GOOGLE_CREDENTIALS_PATH=google_credentials.json`.
7. After deploy, update the webhook URL in Meta to your Render URL (e.g. `https://my-bot.onrender.com/webhook`).

> **Heads up:** Render free tier spins down after 15 min of inactivity. Use a free uptime monitor like [UptimeRobot](https://uptimerobot.com/) to ping `/health` every 5 minutes so it stays awake.

---

## How a conversation looks

```
Client: Hi
   Bot: Hello! Welcome to My Clinic 👋 How can I help you today?

Client: I need to book a dental checkup
   Bot: Of course! Could I get your full name please?

Client: Rahul Sharma
   Bot: Thanks, Rahul! Do you have a preferred date in mind?

Client: This Friday
   Bot: This Friday, 30th May — what time works for you? We're open 9 AM – 6 PM.

Client: 11am
   Bot: Just to confirm — an appointment for Rahul Sharma on Friday 30 May
        at 11:00 AM for a dental checkup. Shall I go ahead and book this? ✅

Client: Yes please
   Bot: ✅ Appointment Confirmed!
        👤 Name:   Rahul Sharma
        📋 Reason: Dental checkup
        📅 Date:   2026-05-30
        ⏰ Time:   11:00
        We've added it to our calendar and will be ready for you. See you soon! 🙌

[Google Calendar event created automatically for the business owner]
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Webhook verification fails | Ensure `WEBHOOK_VERIFY_TOKEN` in `.env` exactly matches what you entered in Meta portal |
| Messages not received | Subscribe to the `messages` field in Meta webhook config |
| "Calendar permission denied" | The service-account email must have "Make changes to events" on the calendar |
| AI not responding | Double-check `ANTHROPIC_API_KEY` or `GROQ_API_KEY`; check logs for errors |
| Same message replied to twice | Already handled by `_seen_ids` in `main.py` |
| Bot replies to its own messages | Meta only sends user-originated messages; this shouldn't happen |
| Render keeps sleeping | Add a free UptimeRobot monitor pinging `/health` every 5 min |

---

## Extending the bot

- **Reschedule / cancel:** add a `/reset` admin endpoint that calls `state.reset(phone)`.
- **Multiple services:** extend the AI prompt with a menu and add a `service_type` field to the JSON block.
- **SMS fallback:** replace `whatsapp.py` with a Twilio SMS client using the same interface.
- **Persistent state:** swap the in-memory dict in `state.py` for Redis or SQLite to survive restarts.
- **Admin dashboard:** build a simple FastAPI HTML route that reads `_store` and renders current bookings.
