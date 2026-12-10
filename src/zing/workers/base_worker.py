from abc import ABC, abstractmethod
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket

from zing.broker.base_broker import BaseBroker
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
        self.schedule_consumption()

        yield

        await self.tear_down()

    @abstractmethod
    async def declare_topology(self) -> None:
        """Declare queues and bindings before consumption"""

    @abstractmethod
    def schedule_consumption(self) -> None:
        """Run consuming from queues"""

    @abstractmethod
    async def tear_down(self):
        """Stop working with the message broker"""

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
    async def parse_incoming_mq_message(self, message) -> tuple[list[str], str]:
        """
        Extract target recipient user_ids and the serialized text payload
        from a RabbitMQ message.
        """
