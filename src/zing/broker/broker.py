from collections.abc import Callable

import aio_pika

from zing.broker.base_broker import BaseBroker
from zing.settings import Settings


class RabbitMQBroker(BaseBroker):
    def __init__(self, settings: Settings, queue_name: str):
        self._settings = settings
        self._queue_name = queue_name

    async def connect(self):
        self._connection = await aio_pika.connect_robust(self._settings.amqp_url)
        self._channel = await self._connection.channel()
        self._exchange = await self._channel.declare_exchange(
            self._settings.exchange_name,
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )

        # Declare newcomers queue
        await self.declare_queue(self._settings.newcomers_queue)
        await self.bind_queue(self._settings.newcomers_queue, routing_key="to_support")

        # Set the number of messages than can be processed concurrently
        self._channel.set_qos(prefetch_count=50)

        # Declare customer's queue
        self._queue = await self.declare_queue(self._queue_name)

    async def consume(self, callback: Callable):
        """Process incoming messages"""
        await self._queue.consume(callback)

    def get_routing_key(self, session_id: str):
        return f"session.{session_id}"

    async def declare_queue(self, queue_name: str):
        return await self._channel.declare_queue(queue_name, durable=True)

    async def bind_queue(self, queue_name: str, routing_key: str):
        """Find queue by name, bind session_id to that queue"""
        queue = await self._channel.get_queue(queue_name, ensure=True)
        await queue.bind(exchange=self._exchange, routing_key=routing_key)

    async def unbind_queue(self, session_id: str):
        await self._channel.queue_unbind(
            queue=self._queue_name,
            exchange=self._settings.exchange_name,
            routing_key=self.get_routing_key(session_id),
        )

    async def publish_newcomer(self, *, json: str):
        """Publish message from a new user, when routing is not set yet"""

    async def publish(self, *, json: str, recipient: str):
        """Publish message from a user, with properly set routing"""
        # TODO: Consider the case when routing is failed, it should raise a custom exception
        # as a result, try again but with newcomers queue instead. A possible cause might be
        # failed worker that is acting up.
