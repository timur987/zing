import json
import uuid

from aio_pika.exceptions import PublishError
from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
from zing.schemas.messages import ChatMessage, TerminalMessage
from zing.schemas.sessions import SessionState
from zing.settings import Settings
from zing.workers.base_worker import BaseWorker


class CustomerWorker(BaseWorker):
    log_name: str = "customer"

    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        super().__init__(broker=broker, settings=settings, worker_id=worker_id)
        self._sessions: dict[str, SessionState] = {}

    def _register_routes(self) -> None:
        @self.app.websocket("/ws/customer")
        async def websockets_customer_endpoint(ws: WebSocket):
            await ws.accept()
            customer_session_id = str(uuid.uuid4()).replace("-", "")[:10]

            # Bind queue
            self._active_connections[customer_session_id] = ws
            await self._broker.bind_queue(
                queue_name=self.consumer_queue,
                routing_key=f"customer.{customer_session_id}",
            )

            try:
                while True:
                    received = await ws.receive_text()

                    raw = json.loads(received)
                    raw["customer_session_id"] = customer_session_id
                    message = ChatMessage.model_validate(raw)

                    session = self._sessions.get(customer_session_id)
                    if session and session.support_session_id:
                        message.support_session_id = session.support_session_id
                        # Customer has a routing key assigned
                        routing_key = f"support.{customer_session_id}"
                    else:
                        # No routing key initiated
                        routing_key = "to_support"

                    await self.publish(
                        message=message,
                        routing_key=routing_key,
                    )
            except WebSocketDisconnect as exc:
                self._logger.info(
                    "Session %s disconnected (%s)",
                    customer_session_id,
                    exc,
                )
            finally:
                await self._break_session(customer_session_id)

        @self.app.get("/health")
        async def health() -> dict[str, str]:
            return {"status": "ok"}

    async def declare_topology(self) -> None:
        # Declare customer's worker queue
        await self._broker.declare_queue(self.consumer_queue)

    @property
    def consumer_queue(self) -> str:
        return f"customer_{self._worker_id}"

    async def _on_message(self, payload: str, routing_key: str | None) -> None:
        message = self._parse_message(payload)
        customer_session_id = message.customer_session_id

        # Initiate session data
        if customer_session_id not in self._sessions:
            self._sessions[customer_session_id] = SessionState()

        if message.support_session_id:
            self._sessions[
                customer_session_id
            ].support_session_id = message.support_session_id

        is_sent = await self._safe_send(
            session_id=customer_session_id,
            payload=message.model_dump_json(),
        )

        if not is_sent:
            await self._break_session(customer_session_id)

    async def _break_session(self, customer_session_id: str) -> None:
        """
        Close a customer session, local state, and unbind its routing key.
        It is called from WebSocket disconnect handler and message consumer
        """

        had_session = self._sessions.pop(customer_session_id, None) is not None
        had_connection = (
            self._active_connections.pop(customer_session_id, None) is not None
        )
        if not had_session and not had_connection:
            return  # already torn down

        await self._broker.unbind_queue(
            queue_name=self.consumer_queue,
            routing_key=f"customer.{customer_session_id}",
        )

        self._logger.info("Session %s is wiped", customer_session_id)

    async def _drop_customer(
        self, support_session_id: str, customer_session_id: str
    ) -> None:
        """
        Drop support operator session, to let customer sessions to be
        carried on by the next operator
        """
        session = self._sessions.get(customer_session_id)
        if session is None:
            return

        session.support_session_id = None
        self._logger.warning(
            'Support route for customer session %s is gone, falling back to "to_support"',
            customer_session_id,
        )

    async def _notify_counterpart(self, message: ChatMessage, routing_key: str) -> None:
        if routing_key == "to_support":
            # Re-queue messages sent to a particular support operator only
            return

        notice = TerminalMessage(
            user_id=message.user_id,
            text="** Support operator is switched. We will get back to you shortly. Sorry for the inconvenience. **",
            customer_session_id=message.customer_session_id,
        )
        await self._safe_send(
            session_id=message.customer_session_id,
            payload=notice.model_dump_json(),
        )

    async def _maybe_requeue(self, message: ChatMessage, routing_key: str) -> None:
        """Re-queue a message from conversation with a missing support operator"""

        if routing_key == "to_support":
            # Re-queue messages sent to a particular support operator only
            return

        message.support_session_id = None
        try:
            await self._broker.publish(
                json=message.model_dump_json(),
                routing_key="to_support",
            )
        except PublishError:
            self._logger.warning(
                "Could not requeue session %s",
                message.customer_session_id,
            )
