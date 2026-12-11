import asyncio

from zing.cli.base_terminal_client import BaseTerminalClient
from zing.schemas.messages import TerminalMessage
from zing.settings import Settings


class CustomerTerminalClient(BaseTerminalClient):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.uri = f"ws://{self._settings.backend_host}:{self._port}/ws{self._settings.backend_customer_path}"
        self.customer_session_id = None
        self.support_session_id = None

    def parse_input(self, text: str) -> TerminalMessage | None:
        return TerminalMessage(
            user_id=self.user_id,
            text=text,
        )

    def format_incoming(self, msg: TerminalMessage) -> str:
        return f"support ({msg.support_session_id})> {msg.text}"

    def process_received_message(self, message: TerminalMessage) -> None:
        if message.customer_session_id:
            self.customer_session_id = message.customer_session_id
        if message.support_session_id:
            self.support_session_id = message.support_session_id

    def print_format_hint(self):
        pass


def main() -> None:
    settings = Settings()
    client = CustomerTerminalClient(settings)

    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        pass


# TODO: Use the following commented code for the stage of using LangChain

# from zing.agent.session import ChatSession
# from zing.llm import get_chat_model

# Parts for chatting with LLM, comment them for now
# session = ChatSession(
# 	model=get_chat_model(settings),
# 	system_prompt="You are a concise technical support assistant.",
# )

# print(BANNER)
# while True:
# 	try:
# 		text = input("you> ").strip() # TODO: When we know the username, use it instead of "you"
# 	except (EOFError, KeyboardInterrupt):
# 		print()
# 		break;

# 	if not text:
# 		continue
# 	if text in {"/quit", "/exit"}:
# 		break
# 	if text == "/reset":
# 		session.reset()
# 		print("(history cleared)")
# 		continue

# 	try:
# 		answer = session.reply(text)
# 	except Exception as exc:
# 		print(f"Error: {exc}", file=sys.stderr)
# 		continue

# 	print(f"zing> {answer}")
