"""Ticket de un solo uso para abrir el WebSocket.

El navegador no permite enviar ``Authorization`` al abrir un WebSocket y el access token no
debe ir en la URL (queda en logs), así que se canjea por un ticket que dura segundos.
"""

import secrets
from typing import TypedDict

from django.core.cache import cache

TICKET_TTL_SECONDS = 30


class TicketData(TypedDict):
    user_id: int
    session_id: str


def _key(ticket: str) -> str:
    return f"ws-ticket:{ticket}"


def issue_ticket(*, user_id: int, session_id: str) -> str:
    ticket = secrets.token_urlsafe(32)
    data: TicketData = {"user_id": user_id, "session_id": session_id}
    cache.set(_key(ticket), data, timeout=TICKET_TTL_SECONDS)
    return ticket


def redeem_ticket(ticket: str) -> TicketData | None:
    """Devuelve los datos una única vez."""
    data: TicketData | None = cache.get(_key(ticket))
    # delete() devuelve False si otra conexión lo canjeó primero
    if data is None or not cache.delete(_key(ticket)):
        return None
    return data
