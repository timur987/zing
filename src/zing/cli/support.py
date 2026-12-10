"""Support-facing terminal client."""

from __future__ import annotations

import asyncio

from zing.cli.utils import websockets_loop
from zing.settings import Settings


def print_initial_prompt():
    print("Welcome to Zing. Start by typing your message and press Enter.")


async def run() -> None:
    settings = Settings()
    uri = f"{settings.backend_ws_base_url}{settings.backend_support_path}"

    try:
        await websockets_loop(uri, print_initial_prompt, "support")
    except ConnectionRefusedError as exc:
        print(
            f"Worker is not accessible. Please contact an IT dept. representative.\n{exc}"
        )


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
