"""
Thin wrapper around the Meta WhatsApp Cloud API.

Docs: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/messages
"""
import logging
import httpx
from config import settings

logger = logging.getLogger(__name__)

_BASE = f"https://graph.facebook.com/v19.0/{settings.WHATSAPP_PHONE_NUMBER_ID}"
_HEADERS = {
    "Authorization": f"Bearer {settings.WHATSAPP_TOKEN}",
    "Content-Type": "application/json",
}


async def send_text(to: str, body: str) -> bool:
    """
    Send a plain-text WhatsApp message.

    `to` must be the international phone number WITHOUT the leading '+',
    e.g. "919876543210" for an Indian number.
    Supports WhatsApp bold (*text*) and newlines.
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body, "preview_url": False},
    }
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{_BASE}/messages", headers=_HEADERS, json=payload)
    if r.status_code != 200:
        logger.error(f"WhatsApp send_text failed [{r.status_code}]: {r.text}")
        return False
    return True


async def mark_read(message_id: str) -> None:
    """
    Mark a message as read (shows the double-blue tick to the sender).
    Silently ignores errors — this is a best-effort feature.
    """
    payload = {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    }
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(f"{_BASE}/messages", headers=_HEADERS, json=payload)
    except Exception as e:
        logger.debug(f"mark_read failed (non-critical): {e}")
