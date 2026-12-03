"""Un único WebSocket por usuario: recibe sus eventos y, si es repartidor, envía posición."""

import time
from typing import Any
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings

from apps.accounts.models import CourierProfile, Role, User
from apps.accounts.sessions import is_revoked
from apps.common.exceptions import DomainError
from apps.delivery.services import update_location
from apps.realtime.events import user_group
from apps.realtime.tickets import redeem_ticket

UNAUTHORIZED = 4401


class EventsConsumer(AsyncJsonWebsocketConsumer):  # type: ignore[misc]
    user_id = 0  # 0 = conexión no autenticada
    session_id = ""
    last_location_at = 0.0

    async def connect(self) -> None:
        query = parse_qs(self.scope["query_string"].decode())
        data = await database_sync_to_async(redeem_ticket)(query.get("ticket", [""])[0])
        if data is None or not await self._session_alive(data["user_id"], data["session_id"]):
            await self.close(code=UNAUTHORIZED)
            return
        self.user_id, self.session_id = data["user_id"], data["session_id"]
        await self.channel_layer.group_add(user_group(self.user_id), self.channel_name)
        await self.accept()

    async def disconnect(self, code: int) -> None:
        if self.user_id:
            await self.channel_layer.group_discard(user_group(self.user_id), self.channel_name)

    @database_sync_to_async  # type: ignore[untyped-decorator]
    def _session_alive(self, user_id: int, session_id: str) -> bool:
        return not is_revoked(session_id) and bool(
            User.objects.filter(pk=user_id, is_active=True).exists()
        )

    async def push_event(self, message: dict[str, Any]) -> None:
        # Se revisa en cada envío: tras un logout no sale ni un evento más
        if not await self._session_alive(self.user_id, self.session_id):
            await self.close(code=UNAUTHORIZED)
            return
        await self.send_json(message["event"])

    async def receive(self, text_data: str | None = None, bytes_data: bytes | None = None) -> None:
        try:
            await super().receive(text_data=text_data, bytes_data=bytes_data)
        except ValueError:  # JSON mal formado
            await self.send_json({"type": "error", "detail": "Mensaje no válido."})

    async def receive_json(self, content: Any, **kwargs: Any) -> None:
        if not isinstance(content, dict) or content.get("type") != "location.update":
            await self.send_json({"type": "error", "detail": "Mensaje no admitido."})
            return
        now = time.monotonic()
        if now - self.last_location_at < settings.WS_LOCATION_MIN_INTERVAL_SECONDS:
            return  # demasiado seguido: se descarta
        self.last_location_at = now
        error = await self._save_location(content.get("latitude"), content.get("longitude"))
        if error:
            await self.send_json({"type": "error", "detail": error})

    @database_sync_to_async  # type: ignore[untyped-decorator]
    def _save_location(self, latitude: Any, longitude: Any) -> str:
        if is_revoked(self.session_id):
            return "La sesión ya no es válida."
        courier = CourierProfile.objects.filter(
            user_id=self.user_id, user__role=Role.COURIER, user__is_active=True
        ).first()
        if courier is None:
            return "Solo los repartidores envían su ubicación."
        try:
            update_location(courier=courier, latitude=latitude, longitude=longitude)
        except DomainError as exc:
            return exc.message
        return ""
