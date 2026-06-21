"""
In-memory conversation state.

Each incoming phone number gets its own ConversationState that holds the
full message history (sent straight to the AI) plus booking metadata.
Conversations idle for more than 24 hours are automatically cleaned up.
"""
from dataclasses import dataclass, field
from typing import List
import time


@dataclass
class ConversationState:
    phone_number: str
    messages: List[dict] = field(default_factory=list)   # OpenAI-style message history
    appointment_booked: bool = False
    last_activity: float = field(default_factory=time.time)


_store: dict[str, ConversationState] = {}


def get_or_create(phone_number: str) -> ConversationState:
    if phone_number not in _store:
        _store[phone_number] = ConversationState(phone_number=phone_number)
    return _store[phone_number]


def touch(phone_number: str) -> None:
    """Update the last-activity timestamp."""
    if phone_number in _store:
        _store[phone_number].last_activity = time.time()


def cleanup() -> None:
    """Remove conversations that have been idle for more than 24 hours."""
    cutoff = time.time() - 86_400
    stale = [k for k, v in _store.items() if v.last_activity < cutoff]
    for k in stale:
        del _store[k]


def reset(phone_number: str) -> None:
    """Manually reset a conversation (useful for testing)."""
    _store.pop(phone_number, None)
