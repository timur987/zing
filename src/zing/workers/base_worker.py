from abc import ABC, abstractmethod
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket

from zing.broker.base_broker import BaseBroker, MessageCallback
from zing.schemas.messages import ChatMessage
from zing.settings import Settings


class BaseWorker(ABC):
    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        self.worker_id = worker_id
        self.broker = broker
        self.settings = settings
        self._active_connections: dict[str, WebSocket] = {}

        self.app = FastAPI(lifespan=self._lifespan)
        self._register_routes()

    @asynccontextmanager
    async def _lifespan(self, app: FastAPI):
        await self.broker.connect()
        await self.declare_topology()
        await self.schedule_consumption()

        yield

        await self.tear_down()

    def _parse_message(self, payload: str) -> ChatMessage:
        return ChatMessage.model_validate_json(payload)

    async def publish(self, message: ChatMessage, routing_key: str) -> None:
        await self.broker.publish(
            json=message.model_dump_json(), routing_key=routing_key
        )

    # _safe_send is used for both Customer and Support workers, that's why session_id is a generic parameter
    # For Customer Worker customer_session_id will be used and respectively support_session_id for Support Worker
    async def _safe_send(self, *, session_id: str, payload: str) -> None:
        ws = self._active_connections.get(session_id, None)
        if ws is None:
            return

        try:
            await ws.send_text(payload)
        except Exception:  # noqa: BLE001
            # TODO: Use a less general exception
            self._active_connections.pop(session_id, None)

    async def _consume(self, *, queue_name: str, callback: MessageCallback) -> None:
        await self.broker.consume(queue_name=queue_name, callback=callback)

    async def schedule_consumption(self) -> None:
        await self._consume(queue_name=self.consumer_queue, callback=self._on_message)

    async def tear_down(self) -> None:
        await self.broker.close()

    @abstractmethod
    async def declare_topology(self) -> None:
        """Declare queues and bindings before consumption"""

    @abstractmethod
    def _register_routes(self) -> None:
        """
        Register routes for establishing WebSocket connections
        """

    @property
    @abstractmethod
    def consumer_queue(self) -> str:
        """The name of queue to consume from"""

    @abstractmethod
    async def _on_message(self, payload: str) -> None:
        """Process the incoming message"""
