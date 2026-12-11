import logging
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager, suppress
from logging import getLogger
from logging.handlers import RotatingFileHandler

from aio_pika.exceptions import PublishError
from fastapi import FastAPI, WebSocket
from pamqp.commands import Basic

from zing.broker.base_broker import BaseBroker, MessageCallback
from zing.schemas.messages import ChatMessage, TerminalMessage
from zing.settings import Settings

NO_ROUTE_CODE = 312


class BaseWorker(ABC):
    log_name: str

    def __init__(self, *, broker: BaseBroker, settings: Settings, worker_id: str):
        self.worker_id = worker_id
        self.broker = broker
        self.settings = settings
        self._active_connections: dict[str, WebSocket] = {}
        self.logger = self._configure_logger()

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
        try:
            await self.broker.publish(
                json=message.model_dump_json(), routing_key=routing_key
            )
        except PublishError as exc:
            frame = exc.frame
            if not isinstance(frame, Basic.Return):
                raise
            if frame.reply_code != NO_ROUTE_CODE:
                raise

            await self._drop_customer(
                message.support_session_id,
                message.customer_session_id,
            )
            notice = TerminalMessage(
                user_id=message.user_id,
                text=f"** Customer {message.user_id} (session: {message.customer_session_id}) disconnected **",
                customer_session_id=message.customer_session_id,
            )
            await self._safe_send(
                session_id=message.support_session_id,
                payload=notice.model_dump_json(),
            )
            self.logger.warning(
                "Incoming communication for customer %s (session %s) has no route and therefore was dropped",
                message.user_id,
                message.customer_session_id,
            )

    # _safe_send is used for both Customer and Support workers, that's why session_id is a generic parameter
    # For Customer Worker customer_session_id will be used and respectively support_session_id for Support Worker
    async def _safe_send(self, *, session_id: str, payload: str) -> bool:
        ws = self._active_connections.get(session_id, None)
        if ws is None:
            self.logger.warning(
                "No websocket for session %s found\nPayload ignored.",
                session_id,
            )
            # This undelivered message is ignored deliberately for the current state of the project.
            # TODO: Consider storing that message in PostgreSQL when it's introduced.
            return False

        # TODO: Add error handling
        with suppress(Exception):
            await ws.send_text(payload)
            return True

        return False

    async def _consume(self, *, queue_name: str, callback: MessageCallback) -> None:
        await self.broker.consume(queue_name=queue_name, callback=callback)

    async def schedule_consumption(self) -> None:
        await self._consume(queue_name=self.consumer_queue, callback=self._on_message)

    async def tear_down(self) -> None:
        await self.broker.close()

    def _configure_logger(self) -> logging.Logger:
        logger = getLogger(f"zing.worker.{self.log_name}.{self.worker_id}")
        logger.setLevel(self.settings.logger_level)
        logger.propagate = False
        if not logger.handlers:
            log_dir = self.settings.log_dir
            log_dir.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                filename=log_dir / f"{self.log_name}_{self.worker_id}.log",
                maxBytes=5 * 1024 * 1024,  # 5 MB
                backupCount=3,
                encoding="utf-8",
            )
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
            )
            logger.addHandler(handler)
        return logger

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
    async def _on_message(self, payload: str, routing_key: str | None) -> None:
        """Process the incoming message"""

    @abstractmethod
    async def _drop_customer(
        self, support_session_id: str, customer_session_id: str
    ) -> None:
        """Tidy up on attepmt of sending a message to disconnected customer by support operator"""
