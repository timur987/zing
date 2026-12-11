import random
import uuid

from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
from zing.schemas.messages import ChatMessage, TerminalMessage
from zing.settings import Settings
from zing.workers.base_worker import BaseWorker


class SupportWorker(BaseWorker):
    log_name: str = "support"

    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        super().__init__(broker=broker, settings=settings, worker_id=worker_id)
        # Every support websocket can manage more than one customer
        # Dict: Support Session ID => Set of Customer Session IDs
        self._support_sessions: dict[str, set[str]] = {}
        self._newcomers_consumption = False

    def _register_routes(self) -> None:
        @self.app.websocket("/ws/support")
        async def websockets_customer_endpoint(ws: WebSocket):
            await ws.accept()
            support_session_id = str(uuid.uuid4()).replace("-", "")[:12]
            self._active_connections[support_session_id] = ws
            self._support_sessions[support_session_id] = set()

            if len(self._active_connections) > 0:
                # Turn on consumption from newcomers queue
                await self._start_consuming_newcomers_queue()

            try:
                while True:
                    received = await ws.receive_text()
                    message = ChatMessage.model_validate_json(received)
                    message.support_session_id = support_session_id

                    customer_session_id = message.customer_session_id
                    owned = self._support_sessions[support_session_id]
                    if customer_session_id not in owned:
                        owned.add(customer_session_id)
                        await self._broker.bind_queue(
                            queue_name=self.consumer_queue,
                            routing_key=f"support.{customer_session_id}",
                        )

                    await self.publish(
                        message=message,
                        routing_key=f"customer.{message.customer_session_id}",
                    )
            except WebSocketDisconnect as exc:
                self._logger.info(
                    "Session %s disconnected (%s)",
                    support_session_id,
                    exc,
                )
            finally:
                await self._break_support_session(support_session_id)

        @self.app.get("/health")
        async def health() -> dict[str, str]:
            return {"status": "ok"}

    async def declare_topology(self) -> None:
        # Declare newcomers queue
        await self._broker.declare_queue(self._settings.newcomers_queue)
        await self._broker.bind_queue(
            queue_name=self._settings.newcomers_queue,
            routing_key="to_support",
        )
        # Declare support's worker queue
        await self._broker.declare_queue(self.consumer_queue)

    @property
    def consumer_queue(self) -> str:
        return f"support_{self._worker_id}"

    async def _on_message(self, payload: str, routing_key: str | None) -> None:
        message = self._parse_message(payload)

        if routing_key == "to_support":
            await self._deliver_newcomer(message)
            return

        if message.support_session_id in self._active_connections:
            await self._safe_send(
                session_id=message.support_session_id,
                payload=message.model_dump_json(),
            )
        else:  # Requeue the message for missing operator
            message.support_session_id = None
            await self.publish(message=message, routing_key="to_support")

    async def _break_support_session(self, session_id: str) -> None:
        """Finish operator's session, unbind every routing key used."""
        for customer_session_id in self._support_sessions.pop(session_id, set()):
            await self._broker.unbind_queue(
                queue_name=self.consumer_queue,
                routing_key=f"support.{customer_session_id}",
            )
        self._active_connections.pop(session_id, None)

        if not self._active_connections:
            await self._stop_newcomers_consumption()

        self._logger.info("Session %s is wiped", session_id)

    async def _start_consuming_newcomers_queue(self) -> None:
        if self._newcomers_consumption:
            return

        self._newcomers_consumption = True
        await self._consume(
            queue_name=self._settings.newcomers_queue,
            callback=self._on_message,
        )

    async def _stop_newcomers_consumption(self) -> None:
        if not self._newcomers_consumption:
            return

        self._newcomers_consumption = False
        await self._broker.stop_consumption(self._settings.newcomers_queue)

    async def _deliver_newcomer(self, message: ChatMessage) -> None:
        if self._active_connections:
            session_id = random.choice(list(self._active_connections.keys()))
            await self._safe_send(
                session_id=session_id, payload=message.model_dump_json()
            )

    async def _drop_customer(
        self, support_session_id: str, customer_session_id: str
    ) -> None:
        self._support_sessions.get(support_session_id, set()).discard(
            customer_session_id
        )
        await self._broker.unbind_queue(
            queue_name=self.consumer_queue,
            routing_key=f"support.{customer_session_id}",
        )

    async def _notify_counterpart(self, message: ChatMessage, routing_key: str) -> None:
        notice = TerminalMessage(
            user_id=message.user_id,
            text=f"** Customer {message.user_id} (session: {message.customer_session_id}) disconnected **",
            customer_session_id=message.customer_session_id,
        )
        await self._safe_send(
            session_id=message.support_session_id,
            payload=notice.model_dump_json(),
        )
        self._logger.warning(
            "Incoming communication for customer %s (session %s) has no route and therefore was dropped",
            message.user_id,
            message.customer_session_id,
        )

    async def _maybe_requeue(self, message: ChatMessage, routing_key: str) -> None:
        pass  # Nothing to do in Support Worker class
