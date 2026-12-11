import asyncio

from zing.cli.base_terminal_client import BaseTerminalClient
from zing.schemas.messages import TerminalMessage
from zing.settings import Settings


class SupportTerminalClient(BaseTerminalClient):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.uri = f"ws://{self._settings.backend_host}:{self._port}/ws{self._settings.backend_support_path}"

    def handle_connection_refused(self, exc: ConnectionRefusedError):
        print(
            f"Worker is not accessible. Please contact an IT dept. representative.\n{exc}"
        )

    def print_initial_prompt(self):
        print("Welcome to Zing Support. Start by responding and press Enter.")

    def parse_input(self, text: str) -> TerminalMessage | None:
        if ":" not in text:
            return None
        customer_session_id, body = text.split(":", 1)
        return TerminalMessage(
            user_id=self.user_id,
            customer_session_id=customer_session_id,
            text=body.strip(),
        )

    def format_incoming(self, msg: TerminalMessage) -> str:
        return f"{msg.user_id} ({msg.customer_session_id})> {msg.text}"

    def process_received_message(self, message: TerminalMessage) -> None:
        pass

    def print_format_hint(self):
        print("Invalid format, required: <session_id>: <message>")


def main() -> None:
    settings = Settings()
    client = SupportTerminalClient(settings)

    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        pass
