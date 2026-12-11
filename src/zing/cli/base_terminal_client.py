import argparse
import asyncio
from abc import ABC, abstractmethod

import websockets
from prompt_toolkit import PromptSession

from zing.schemas.messages import TerminalMessage
from zing.settings import Settings


class BaseTerminalClient(ABC):
    def __init__(self, settings: Settings):
        self._settings = settings
        parser = argparse.ArgumentParser()
        parser.add_argument("--user-id", type=str, required=True)
        parser.add_argument("--port", type=int, default=self._settings.backend_port)
        args, _ = parser.parse_known_args()
        self.user_id = args.user_id
        self._port = args.port

    async def run(self) -> None:
        try:
            session = PromptSession()
            async with websockets.connect(self.uri) as ws:
                self.print_initial_prompt()
                tasks = [
                    asyncio.create_task(self.receive_messages(ws)),
                    asyncio.create_task(self.send_messages(ws, session)),
                ]
                _, pending = await asyncio.wait(
                    tasks,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for t in pending:
                    t.cancel()
        except ConnectionRefusedError as exc:
            self.handle_connection_refused(exc)

    async def receive_messages(self, ws):
        try:
            async for message in ws:
                parsed = TerminalMessage.model_validate_json(message)
                self.process_received_message(parsed)
                formatted = self.format_incoming(parsed)
                print(f"\r{formatted}\nyou> ", end="", flush=True)
        except websockets.ConnectionClosed:
            print("\r[Disconnected from server]")

    async def send_messages(self, ws, session: PromptSession):
        try:
            while True:
                try:
                    message = await session.prompt_async("you> ")
                except (EOFError, KeyboardInterrupt):
                    print()
                    break

                if not message.strip():
                    continue

                response = self.parse_input(message.strip())
                if response:
                    await ws.send(response.model_dump_json())
                else:
                    self.print_format_hint()
                    continue
        except websockets.ConnectionClosed:
            print("\r[Disconnected from server]")

    def handle_connection_refused(self, exc: ConnectionRefusedError):
        print(f"Service is not accessible. Please try again later.\n{exc}")

    def print_initial_prompt(self):
        print("Welcome to Zing. Start by typing your message and press Enter.")

    @abstractmethod
    def parse_input(self, text: str) -> TerminalMessage | None:
        """Parse terminal's input into a dict"""

    @abstractmethod
    def format_incoming(self, msg: TerminalMessage) -> str:
        """Render incoming message for terminal output"""

    @abstractmethod
    def process_received_message(self, message: TerminalMessage) -> None:
        """Handle the data for further internal usage"""

    @abstractmethod
    def print_format_hint(self):
        """Print the response format hint"""
