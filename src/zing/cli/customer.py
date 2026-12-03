"""Customer-facing terminal client."""

from __future__ import annotations
import sys
from zing.agent.session import ChatSession
from zing.llm import get_chat_model
from zing.settings import Settings

BANNER = "Welcome to Zing, friendly support assistant. /reset clears history, /quit exits."


def main() -> None:
	settings = Settings()
	session = ChatSession(
		model=get_chat_model(settings),
		system_prompt="You are a concise technical support assistant.",
	)

	print(BANNER)
	while True:
		try:
			text = input("you> ").strip() # TODO: When we know the username, use it instead of "you"
		except (EOFError, KeyboardInterrupt):
			print()
			break;

		if not text:
			continue
		if text in {"/quit", "/exit"}:
			break
		if text == "/reset":
			session.reset()
			print("(history cleared)")
			continue

		try:
			answer = session.reply(text)
		except Exception as exc:
			print(f"Error: {exc}", file=sys.stderr)
			continue

		print(f"zing> {answer}")

if __name__ == "__main__":
	main()