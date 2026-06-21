"""
WhatsApp AI Appointment Bot — FastAPI entry point.

Two endpoints:
  GET  /webhook  → WhatsApp webhook verification (Meta one-time handshake)
  POST /webhook  → Incoming message handler
  GET  /health   → Health check for uptime monitors
"""
import logging

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from ai_handler import get_ai_response
from calendar_service import create_event
from config import settings
from state import cleanup, get_or_create, touch
from whatsapp import mark_read, send_text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="WhatsApp AI Appointment Bot", version="1.0.0")

# ── Deduplication ─────────────────────────────────────────────────────────────
# WhatsApp may deliver the same webhook event more than once.
# We keep a rolling set of seen message IDs to discard duplicates.
_seen_ids: set[str] = set()
_MAX_SEEN = 5_000   # prevent unbounded growth


# ══════════════════════════════════════════════════════════════════════════════
# Webhook verification  (GET /webhook)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/webhook")
async def verify_webhook(
    hub_mode:          str = Query(None, alias="hub.mode"),
    hub_verify_token:  str = Query(None, alias="hub.verify_token"),
    hub_challenge:     str = Query(None, alias="hub.challenge"),
):
    """
    Meta calls this endpoint once when you save the webhook URL in the
    developer portal. We echo back hub.challenge to confirm ownership.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WEBHOOK_VERIFY_TOKEN:
        logger.info("Webhook verified successfully.")
        return PlainTextResponse(hub_challenge)
    logger.warning(f"Webhook verification failed — token mismatch or bad mode.")
    raise HTTPException(status_code=403, detail="Forbidden")


# ══════════════════════════════════════════════════════════════════════════════
# Incoming message handler  (POST /webhook)
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/webhook")
async def handle_webhook(request: Request):
    data = await request.json()

    try:
        # ── Unpack the WhatsApp event payload ─────────────────────────────
        entry   = data.get("entry",   [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value   = changes.get("value",  {})
        msgs    = value.get("messages", [])

        if not msgs:
            return {"status": "no-op"}          # status update, not a message

        msg = msgs[0]

        # ── Only process plain text ───────────────────────────────────────
        if msg.get("type") != "text":
            logger.info(f"Ignored non-text message type: {msg.get('type')!r}")
            return {"status": "ignored"}

        msg_id  = msg["id"]
        phone   = msg["from"]
        text    = msg["text"]["body"].strip()

        # ── Dedup ─────────────────────────────────────────────────────────
        if msg_id in _seen_ids:
            return {"status": "duplicate"}
        _seen_ids.add(msg_id)
        if len(_seen_ids) > _MAX_SEEN:
            _seen_ids.clear()

        # Show double-blue tick to client immediately
        await mark_read(msg_id)
        logger.info(f"[{phone}] ← {text!r}")

        # ── Conversation state ────────────────────────────────────────────
        state = get_or_create(phone)
        touch(phone)
        cleanup()

        if state.appointment_booked:
            await send_text(
                phone,
                "Your appointment is already booked! 📅\n"
                "Contact us directly if you need to make any changes.",
            )
            return {"status": "ok"}

        # ── AI response ───────────────────────────────────────────────────
        reply, appt = await get_ai_response(state, text)
        logger.info(f"[{phone}] → {reply[:80]!r}{'…' if len(reply) > 80 else ''}")

        if reply:
            await send_text(phone, reply)

        # ── Book the appointment ──────────────────────────────────────────
        if appt:
            try:
                create_event(
                    client_name  = appt["client_name"],
                    client_phone = phone,
                    reason       = appt["reason"],
                    date_str     = appt["date"],
                    time_str     = appt["time"],
                )
                state.appointment_booked = True

                confirmation = (
                    f"✅ *Appointment Confirmed!*\n\n"
                    f"👤 *Name:*   {appt['client_name']}\n"
                    f"📋 *Reason:* {appt['reason']}\n"
                    f"📅 *Date:*   {appt['date']}\n"
                    f"⏰ *Time:*   {appt['time']}\n\n"
                    f"We've added it to our calendar and will be ready for you. "
                    f"See you soon! 🙌"
                )
                await send_text(phone, confirmation)
                logger.info(
                    f"Appointment booked — {appt['client_name']} | "
                    f"{appt['date']} {appt['time']}"
                )

            except Exception as cal_err:
                logger.error(f"Calendar error for {phone}: {cal_err}", exc_info=True)
                await send_text(
                    phone,
                    "Your appointment details are noted! "
                    "We'll follow up shortly to confirm everything. 👍",
                )

    except Exception as err:
        logger.error(f"Unhandled webhook error: {err}", exc_info=True)

    # Always return 200 so Meta doesn't keep retrying
    return {"status": "ok"}


# ══════════════════════════════════════════════════════════════════════════════
# Health check
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/health")
async def health():
    return {"status": "healthy", "version": "1.0.0"}
