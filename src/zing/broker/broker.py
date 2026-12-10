import asyncio

import aio_pika

from zing.broker.base_broker import BaseBroker, MessageCallback
from zing.settings import Settings


class RabbitMQBroker(BaseBroker):
    def __init__(self, *, settings: Settings):
        self._settings = settings
        # Consumers: queue name => consumer tag
        self._consumers: dict[str, str] = {}

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self._settings.amqp_url)
        self._channel = await self._connection.channel(
            publisher_confirms=True,
            on_return_raises=True,
        )
        self._exchange = await self._channel.declare_exchange(
            self._settings.exchange_name,
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )
        # Set the number of messages than can be processed concurrently
        await self._channel.set_qos(
            prefetch_count=50
        )  # TODO: Move the number to settings.py

    async def close(self) -> None:
        # Stop queue consumption
        consumed_queues = list(self._consumers.keys())
        tasks = []
        for queue_name in consumed_queues:
            tasks.append(self.stop_consumption(queue_name))
        await asyncio.gather(*tasks)

        # Close channel
        if getattr(self, "_channel", None):
            await self._channel.close()
        # Close connection
        if getattr(self, "_connection", None):
            await self._connection.close()

    async def declare_queue(self, queue_name: str) -> None:
        await self._channel.declare_queue(queue_name, durable=True)

    async def bind_queue(self, *, queue_name: str, routing_key: str) -> None:
        queue = await self._channel.get_queue(queue_name, ensure=True)
        await queue.bind(exchange=self._exchange, routing_key=routing_key)

    async def unbind_queue(self, *, queue_name: str, routing_key: str) -> None:
        queue = await self._channel.get_queue(queue_name, ensure=True)
        await queue.unbind(exchange=self._exchange, routing_key=routing_key)

    async def publish(self, *, json: str, routing_key: str) -> None:
        message = aio_pika.Message(
            body=json.encode(),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            content_type="application/json",
        )
        await self._exchange.publish(
            message=message,
            routing_key=routing_key,
            mandatory=True,
        )

    async def consume(self, *, queue_name: str, callback: MessageCallback) -> None:
        queue = await self._channel.get_queue(queue_name, ensure=True)

        async def _handle(message: aio_pika.abc.AbstractIncomingMessage) -> None:
            async with message.process(requeue=False, ignore_processed=True):
                await callback(message.body.decode(), message.routing_key)

        # Store consumer tag
        self._consumers[queue_name] = await queue.consume(_handle)

    async def stop_consumption(self, queue_name: str) -> None:
        tag = self._consumers.pop(queue_name, None)
        if tag:
            queue = await self._channel.get_queue(queue_name, ensure=False)
            await queue.cancel(tag)
