import argparse

import uvicorn
from fastapi import FastAPI

from zing.broker.broker import RabbitMQBroker
from zing.settings import Settings
from zing.workers.support_worker import SupportWorker


def create_app() -> FastAPI:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", type=str, default="BBB")
    args, _ = parser.parse_known_args()
    worker_id = args.worker_id
    settings = Settings()
    queue_name = f"support_{worker_id}"
    broker = RabbitMQBroker(settings=settings, queue_name=queue_name)
    worker = SupportWorker(
        broker=broker,
        settings=settings,
        worker_id=worker_id,
    )
    return worker.app


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "zing.cli.support_app:create_app",
        factory=True,
        host=settings.backend_host,
        port=settings.backend_port,
    )
