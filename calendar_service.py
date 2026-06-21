"""
Google Calendar integration via a service account.

Setup (one-time):
  1. Create a GCP project → Enable Calendar API.
  2. IAM & Admin → Service Accounts → Create → download JSON key.
  3. Rename the JSON key to google_credentials.json and put it next to main.py.
  4. In Google Calendar settings, share the calendar with the service-account
     email ("Make changes to events" permission).
  5. Set GOOGLE_CALENDAR_ID in .env (use "primary" or the full calendar address).
"""
import logging
from datetime import datetime, timedelta

import pytz
from google.oauth2 import service_account
from googleapiclient.discovery import build

from config import settings

logger = logging.getLogger(__name__)

_SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_CREDENTIALS_PATH,
        scopes=_SCOPES,
    )
    return build("calendar", "v3", credentials=creds)


def create_event(
    client_name: str,
    client_phone: str,
    reason: str,
    date_str: str,   # "YYYY-MM-DD"
    time_str: str,   # "HH:MM"
) -> dict:
    """
    Create a calendar event for the business owner.
    Returns the Google Calendar event object (contains 'id' and 'htmlLink').
    """
    tz = pytz.timezone(settings.BUSINESS_TIMEZONE)
    start_naive = datetime.strptime(f"{date_str}T{time_str}:00", "%Y-%m-%dT%H:%M:%S")
    start = tz.localize(start_naive)
    end   = start + timedelta(minutes=settings.APPOINTMENT_DURATION_MINUTES)

    event_body = {
        "summary": f"Appointment – {client_name}",
        "description": (
            f"Client:  {client_name}\n"
            f"Phone:   +{client_phone}\n"
            f"Reason:  {reason}\n\n"
            f"Booked automatically via WhatsApp AI bot."
        ),
        "start": {
            "dateTime": start.isoformat(),
            "timeZone": settings.BUSINESS_TIMEZONE,
        },
        "end": {
            "dateTime": end.isoformat(),
            "timeZone": settings.BUSINESS_TIMEZONE,
        },
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "popup", "minutes": 60},
                {"method": "popup", "minutes": 15},
            ],
        },
        "colorId": "6",  # Tangerine — visually distinct in the calendar view
    }

    service = _get_service()
    event = service.events().insert(
        calendarId=settings.GOOGLE_CALENDAR_ID,
        body=event_body,
        sendUpdates="none",
    ).execute()

    logger.info(
        f"Calendar event created → {event.get('id')} | {event.get('htmlLink')}"
    )
    return event
