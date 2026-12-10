from abc import ABC, abstractmethod
from collections.abc import Callable


class BaseBroker(ABC):
    @abstractmethod
    async def connect(self):
        pass

    async def close(self):
        pass  # TODO: implement graceful connection closing
        # if self.connection:
        # 		await self.connection.close()

    @abstractmethod
    async def declare_queue(self, queue_name: str):
        """Ensure the queue exists and ready to be used"""

    @abstractmethod
    async def consume(self, callback: Callable):
        """Process incoming messages"""

    @abstractmethod
    async def publish_newcomer(self, *, json: str):
        """Publish message from a new user, when routing is not set yet"""

    @abstractmethod
    async def publish(self, *, json: str, recipient: str):
        """Publish message from a user, with properly set routing"""
