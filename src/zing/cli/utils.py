import asyncio
import json

import websockets
from prompt_toolkit import PromptSession


async def receive_messages(ws):
    try:
        async for message in ws:
            print(f"\r{message}\nyou> ", end="", flush=True)
    except websockets.ConnectionClosed:
        print("\r[Disconnected from server]")


async def send_messages(
    ws, role: str, session: PromptSession, user_id: str | None = None
):
    try:
        while True:
            try:
                message = await session.prompt_async("you> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not message.strip():
                continue

            if role == "support":
                if ":" not in message:
                    print("Invalid format, required: <session_id>: <message>")
                    continue

                session_id, text = message.split(":", 1)
                await ws.send(
                    json.dumps(
                        {
                            "user_id": user_id,
                            "customer_session_id": session_id.strip(),
                            "text": text.strip(),
                        }
                    )
                )
            else:
                await ws.send(
                    json.dumps(
                        {
                            "user_id": user_id,
                            "text": message.strip(),
                        }
                    )
                )
    except websockets.ConnectionClosed:
        print("\r[Disconnected from server]")


async def websockets_loop(
    uri: str, initial_callback: callable, role: str, user_id: str | None = None
):
    session = PromptSession()
    async with websockets.connect(uri) as ws:
        initial_callback()
        tasks = [
            asyncio.create_task(receive_messages(ws)),
            asyncio.create_task(send_messages(ws, role, session, user_id)),
        ]
        _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
