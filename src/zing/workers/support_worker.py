import uuid

from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
from zing.schemas.messages import ChatMessage
from zing.settings import Settings
from zing.workers.base_worker import BaseWorker


class SupportWorker(BaseWorker):
    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        super().__init__(broker=broker, settings=settings, worker_id=worker_id)

    def _register_routes(self) -> None:
        @self.app.websocket("/ws/support")
        async def websockets_customer_endpoint(ws: WebSocket):
            await ws.accept()
            support_session_id = str(uuid.uuid4())[:12]
            self._active_connections[support_session_id] = ws

            try:
                while True:
                    received = await ws.receive_text()
                    message = ChatMessage.model_validate_json(received)
                    # TODO: Continue from here <--------
                    print(f"received message: {message}")  # TODO: Remove

                    # TODO: Make sure that we get session_id (customer's session) from the message
                    await self.publish(
                        message=message,
                        routing_key=f"customer.{message.customer_session_id}",
                    )
            except WebSocketDisconnect as exc:
                print(
                    f"Session {support_session_id} disconnected ({exc})"
                )  # TODO: Remove
            finally:
                print("Disconnected")  # TODO: Remove

        @self.app.get("/health")
        async def health() -> dict[str, str]:
            return {"status": "ok"}

    async def declare_topology(self) -> None:
        # Declare newcomers queue
        await self.broker.declare_queue(self.settings.newcomers_queue)
        await self.broker.bind_queue(
            queue_name=self.settings.newcomers_queue,
            routing_key="to_support",
        )
        # Declare support's worker queue
        await self.broker.declare_queue(self.consumer_queue)

    @property
    def consumer_queue(self) -> str:
        return f"support_{self.worker_id}"

    async def _on_message(self, payload: str) -> None:
        message = self._parse_message(payload)
        await self._safe_send(
            session_id=message.support_session_id,
            payload=message.model_dump_json(),
        )
