from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable

# Consumer callback receives a decoded payload from a message
MessageCallback = Callable[[str, str | None], Awaitable[None]]


class BaseBroker(ABC):
    @abstractmethod
    async def connect(self) -> None:
        """Connect to a message Broker"""

    @abstractmethod
    async def close(self) -> None:
        """Gracefully close a message Broken connection"""

    @abstractmethod
    async def declare_queue(self, queue_name: str) -> None:
        """Ensure the queue exists and ready to be used"""

    @abstractmethod
    async def bind_queue(self, *, queue_name: str, routing_key: str) -> None:
        """Bind a queue to a specific routing"""

    @abstractmethod
    async def unbind_queue(self, *, queue_name: str, routing_key: str) -> None:
        """Unbind a queue from a specific routing"""

    @abstractmethod
    async def publish(self, *, json: str, routing_key: str) -> None:
        """Publish message from a user, with properly set routing"""

    @abstractmethod
    async def consume(self, *, queue_name: str, callback: MessageCallback) -> None:
        """Process incoming messages"""

    @abstractmethod
    async def stop_consumption(self, queue_name: str) -> None:
        """Stop processing of incoming messages"""
