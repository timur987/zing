import uuid

from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
from zing.schemas.messages import ChatMessage
from zing.settings import Settings
from zing.workers.base_worker import BaseWorker


class CustomerWorker(BaseWorker):
    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        super().__init__(broker=broker, settings=settings, worker_id=worker_id)
        self._customers_initiated: dict[str, bool] = {}

    def _register_routes(self) -> None:
        @self.app.websocket("/ws/customer")
        async def websockets_customer_endpoint(ws: WebSocket):
            await ws.accept()
            customer_session_id = str(uuid.uuid4())[:10]
            self._active_connections[customer_session_id] = ws
            # Declare queue for receiving incoming messages for customers

            try:
                while True:
                    received = await ws.receive_text()
                    print(f"received message: {received}")  # TODO: Remove
                    message = ChatMessage.model_validate_json(received)
                    routing_key = (
                        f"support.{customer_session_id}"
                        if self._customers_initiated.get(customer_session_id, False)
                        else "to_support"
                    )
                    await self.publish(
                        message=message,
                        routing_key=routing_key,
                    )
            except WebSocketDisconnect as exc:
                print(
                    f"Session {customer_session_id} disconnected ({exc})"
                )  # TODO: Remove
            finally:
                print("Disconnected")  # TODO: Remove

        @self.app.get("/health")
        async def health() -> dict[str, str]:
            return {"status": "ok"}

    async def declare_topology(self) -> None:
        # Declare customer's worker queue
        await self.broker.declare_queue(self.consumer_queue)

    @property
    def consumer_queue(self) -> str:
        return f"customer_{self.worker_id}"

    # TODO: implement, in particular:
    # 1. pass callback to process exact data (session_id, message, routing_key if not None)
    # 2. in the callback, check whether routing key is set, if so, pass the value to recipients
    # 3. in the same, callback, when new routing key is received, bind that key to this queue

    async def _on_message(self, payload: str) -> None:
        message = self._parse_message(payload)
        await self._safe_send(
            session_id=message.customer_session_id,
            payload=message.model_dump_json(),
        )
