# WhatsApp AI Appointment Bot

A WhatsApp chatbot powered by FastAPI, Meta Cloud API, Google Calendar API, and AI (Claude/Groq) to automate booking appointments.

## Features
- **Auto-booking**: Conversations are handled by AI (Claude or Groq) to extract user details (name, date, time, reason) and confirm appointments.
- **Google Calendar Integration**: Automatically creates calendar events once confirmed.
- **FastAPI Webhook**: High-performance asynchronous endpoint with deduplication to prevent duplicate replies.

## Setup & Deployment
Please refer to [SETUP.md](SETUP.md) for full instructions on setting up the Meta Cloud API, Google Calendar API, local testing with ngrok, and deployment to production.
