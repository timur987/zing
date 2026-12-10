import asyncio
import json
import uuid

from fastapi import WebSocket, WebSocketDisconnect

from zing.broker.base_broker import BaseBroker
from zing.settings import Settings
from zing.workers.base_worker import BaseWorker


class CustomerWorker(BaseWorker):
    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        super().__init__(broker=broker, settings=settings, worker_id=worker_id)
        self._recipients: dict[str, bool] = {}

    def _register_routes(self) -> None:
        @self.app.websocket("/ws/customer")
        async def websockets_customer_endpoint(ws: WebSocket):
            await ws.accept()
            customer_session_id = str(uuid.uuid4())[:10]
            self._active_connections[customer_session_id] = ws
            # Declare queue for receiving incoming messages for customers

            try:
                while True:
                    message = await ws.receive_text()
                    print(f"received message: {message}")  # TODO: Remove

                    if self._recipients.get(customer_session_id, False):
                        # Routing is not set yet
                        await self.broker.publish_newcomer(
                            json=json.dumps(
                                {
                                    "customer_session_id": customer_session_id,
                                    "text": message,
                                }
                            )
                        )
                    else:
                        await self.broker.publish(
                            json=json.dumps(
                                {
                                    "customer_session_id": customer_session_id,
                                    "text": message,
                                }
                            ),
                            recipient=f"support.{customer_session_id}",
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
        # Declare newcomers queue
        await self.broker.declare_queue(self.settings.newcomers_queue)
        await self.broker.bind_queue(
            queue_name=self.settings.newcomers_queue,
            routing_key="to_support",
        )
        # Declare customer's worker queue
        await self.broker.declare_queue(f"customer_{self.worker_id}")

    @property
    def consumer_queue(self) -> str:
        return f"customer_{self.worker_id}"

    def schedule_consumption(self) -> None:
        """Run consuming from customer queue"""
        self._consumer_task = asyncio.create_task(self.broker.consume(self._on_message))

    async def tear_down(self):
        if self._consumer_task:
            self._consumer_task.cancel()
        await self.broker.close()

    # TODO: implement, in particular:
    # 1. pass callback to process exact data (session_id, message, routing_key if not None)
    # 2. in the callback, check whether routing key is set, if so, pass the value to recipients
    # 3. in the same, callback, when new routing key is received, bind that key to this queue

    async def _on_message(self, message):
        async with message.process(ignore_processed=True):
            try:
                session_ids, payload = await self.parse_incoming_mq_message(message)
            except Exception:  # noqa: BLE001
                # TODO: Use a less general exception
                await message.reject(requeue=False)
                return

            tasks = []
            for customer_session_id in session_ids:
                ws = self._active_connections.get(customer_session_id)
                if ws:
                    tasks.append(self._safe_send(ws, customer_session_id, payload))

            if tasks:
                await asyncio.gather(*tasks)

    async def _safe_send(self, ws: WebSocket, session_id: str, payload: str):
        try:
            await ws.send_text(payload)
        except Exception:  # noqa: BLE001
            # TODO: Use a less general exception
            self._active_connections.pop(session_id, None)

    async def parse_incoming_mq_message(self, message) -> tuple[list[str], str]:
        """
        Extract target recipient user_ids and the serialized text payload
        from a RabbitMQ message.
        """
        print(message)  # TODO: Continue
        return (
            [],
            message,
        )
