"""
AI conversation handler.

Supports two providers (configure via AI_PROVIDER in .env):
  - "claude"  → Anthropic Claude (claude-sonnet-4-20250514)
  - "groq"    → Groq LLaMA 3.3-70B  ← completely free tier

The AI converses with the client to collect appointment details, then
outputs a structured <BOOK_APPOINTMENT> JSON block which we extract,
strip from the user-facing reply, and hand to calendar_service.
"""
import json
import re
import logging
from datetime import date
from typing import Optional

from state import ConversationState
from config import settings

logger = logging.getLogger(__name__)

# ── Appointment JSON tag ──────────────────────────────────────────────────────
_TAG_OPEN  = "<BOOK_APPOINTMENT>"
_TAG_CLOSE = "</BOOK_APPOINTMENT>"
_TAG_RE    = re.compile(r"<BOOK_APPOINTMENT>\s*(.*?)\s*</BOOK_APPOINTMENT>", re.DOTALL)


def _system_prompt() -> str:
    return f"""You are a friendly AI receptionist for {settings.BUSINESS_NAME}.
Your job is to help clients book appointments through WhatsApp.

━━ CONVERSATION FLOW ━━
1. Greet the client warmly on their first message.
2. Ask how you can help.
3. Listen to their issue / reason for visiting.
4. Collect the following — naturally, one thing at a time, never all at once:
   • Full name
   • Reason for appointment
   • Preferred date
   • Preferred time
5. Summarise and ask the client to confirm.
6. Once they confirm, output the block below (then add a warm closing sentence).

━━ OUTPUT FORMAT (when appointment confirmed) ━━
{_TAG_OPEN}
{{
  "client_name": "Full Name",
  "reason": "Brief reason",
  "date": "YYYY-MM-DD",
  "time": "HH:MM"
}}
{_TAG_CLOSE}

━━ RULES ━━
• Today is {date.today().strftime("%A, %d %B %Y")}.
• Business timezone: {settings.BUSINESS_TIMEZONE}
• Hours: {settings.BUSINESS_HOURS_START}:00–{settings.BUSINESS_HOURS_END}:00, Monday–Saturday.
• Reject slots outside these hours and suggest the nearest available time.
• Resolve relative dates ("tomorrow", "next Monday") to an exact YYYY-MM-DD.
• Keep messages SHORT — this is WhatsApp, not email.
• Be warm, professional, and never robotic.
• The JSON block is processed silently — NEVER narrate or explain it to the client.
• Only emit the block when you have all four fields AND the client has confirmed."""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_appointment(text: str) -> Optional[dict]:
    m = _TAG_RE.search(text)
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
        if {"client_name", "reason", "date", "time"}.issubset(data):
            return data
        logger.warning("Appointment JSON missing required fields")
    except (json.JSONDecodeError, TypeError) as exc:
        logger.error(f"Appointment JSON parse error: {exc}\nRaw: {m.group(1)}")
    return None


def _clean(text: str) -> str:
    """Strip the <BOOK_APPOINTMENT> block before sending to the client."""
    return _TAG_RE.sub("", text).strip()


# ── Main entry point ──────────────────────────────────────────────────────────

async def get_ai_response(
    state: ConversationState,
    user_message: str,
) -> tuple[str, Optional[dict]]:
    """
    Append the user message to the conversation, call the configured AI,
    and return (whatsapp_reply, appointment_data_or_None).
    """
    state.messages.append({"role": "user", "content": user_message})
    raw = ""

    # ── Claude ────────────────────────────────────────────────────────────
    if settings.AI_PROVIDER == "claude":
        if not settings.ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not set in .env")
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=_system_prompt(),
            messages=state.messages,
        )
        raw = response.content[0].text

    # ── Groq (free tier) ──────────────────────────────────────────────────
    elif settings.AI_PROVIDER == "groq":
        if not settings.GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not set in .env")
        from groq import Groq
        client = Groq(api_key=settings.GROQ_API_KEY)
        msgs = [{"role": "system", "content": _system_prompt()}] + state.messages
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",   # generous free-tier limits
            messages=msgs,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content

    else:
        raise ValueError(f"Unknown AI_PROVIDER: '{settings.AI_PROVIDER}'. Use 'claude' or 'groq'.")

    state.messages.append({"role": "assistant", "content": raw})

    appointment_data = _extract_appointment(raw)
    reply = _clean(raw)

    return reply, appointment_data
