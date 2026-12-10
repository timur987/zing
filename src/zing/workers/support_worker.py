import asyncio
import uuid

from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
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
                    message = await ws.receive_text()
                    # TODO: Continue from here <--------
                    print(f"received message: {message}")  # TODO: Remove

                    # TODO: Make sure that we get session_id (customer's session) from the message
                    # await self.broker.publish(
                    #     json=json.dumps(
                    #         {"session_id": support_session_id, "text": message}
                    #     ),
                    #     recipient=self._recipients.get(support_session_id),
                    # )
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
        await self.broker.declare_queue(f"support_{self.worker_id}")

    @property
    def consumer_queue(self) -> str:
        return f"support_{self.worker_id}"

    def schedule_consumption(self) -> None:
        """Run consuming from customer queue"""
        self._consumer_task = asyncio.create_task(
            None  # TODO: fix me
        )
