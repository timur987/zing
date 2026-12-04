import json
import uuid

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from zing.settings import Settings

app = FastAPI()

support_ws: WebSocket | None = None
clients: dict[str, WebSocket] = {}

client_messages: dict[str, list[str]] = {}


def format_message(session_id: str, msg: str):
    return f"[{session_id}]: {msg}"


async def notify_support(session_id: str, msg: str):
    global support_ws
    if support_ws is not None:
        try:
            await support_ws.send_text(msg)
            return
        except (WebSocketDisconnect, RuntimeError):
            support_ws = None

    client_messages.setdefault(session_id, []).append(
        msg
    )  # Collect messages to be sent


@app.websocket("/ws/customer")
async def websocket_customer_endpoint(ws: WebSocket):
    await ws.accept()
    session_id = str(uuid.uuid4())[:4]
    clients[session_id] = ws
    client_messages[session_id] = []

    await ws.send_text(f"[Session {session_id} created]")
    await notify_support(session_id, f"[New user joined, session: {session_id}]")

    try:
        while True:
            msg = await ws.receive_text()
            await notify_support(session_id, format_message(session_id, msg))

    except WebSocketDisconnect:
        clients.pop(session_id, None)
        await notify_support(session_id, f"[{session_id} disconnected]")


@app.websocket("/ws/support")
async def websockets_support_endpoint(ws: WebSocket):
    global support_ws
    await ws.accept()

    support_ws = ws
    try:
        while True:
            # Flush messages collected while socket was sleeping
            for sid in list(client_messages.keys()):
                for message in client_messages[sid]:
                    await ws.send_text(format_message(sid, message))
                client_messages[sid].clear()
            # Receive the next message
            raw = await ws.receive_text()
            data = json.loads(raw)
            session_id = data.get("session_id")
            target_ws = clients.get(session_id)
            if target_ws:
                await target_ws.send_text(f"support> {data['text']}")
            else:
                await ws.send_text("[Invalid of closed session {session_id}]")
    except WebSocketDisconnect:
        pass
    finally:
        if support_ws is ws:
            support_ws = None


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "zing.backend.app:app",
        host=settings.backend_host,
        port=settings.backend_port,
    )
