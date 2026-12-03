from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.sessions import SESSION_CLAIM
from apps.common.requests import current_user
from apps.realtime.tickets import TICKET_TTL_SECONDS, issue_ticket


class TicketSerializer(serializers.Serializer):
    ticket = serializers.CharField()
    expires_in = serializers.IntegerField()


class TicketView(APIView):
    """Entrega un ticket de un solo uso para ``/ws/events/?ticket=...``."""

    @extend_schema(request=None, responses=TicketSerializer)
    def post(self, request: Request) -> Response:
        token = cast(Any, request.auth)
        session_id = str(token.get(SESSION_CLAIM, "")) if token else ""
        ticket = issue_ticket(user_id=current_user(request).pk, session_id=session_id)
        return Response({"ticket": ticket, "expires_in": TICKET_TTL_SECONDS})
