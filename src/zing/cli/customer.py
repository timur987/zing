from __future__ import annotations

import argparse
import asyncio

from zing.cli.utils import websockets_loop
from zing.settings import Settings

# from zing.agent.session import ChatSession
# from zing.llm import get_chat_model


def print_initial_prompt():
    print("Welcome to Zing. Start by typing your message and press Enter.")


async def run() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", type=str, default="user123")
    args, _ = parser.parse_known_args()
    user_id = args.user_id
    settings = Settings()
    uri = f"{settings.backend_ws_base_url}{settings.backend_customer_path}"

    try:
        await websockets_loop(uri, print_initial_prompt, "customer", user_id)
    except ConnectionRefusedError as exc:
        print(f"Service is not accessible. Please try again later.\n{exc}")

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


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
