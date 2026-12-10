import argparse

import uvicorn
from fastapi import FastAPI

from zing.broker.broker import RabbitMQBroker
from zing.settings import Settings
from zing.workers.customer_worker import CustomerWorker


def create_app() -> FastAPI:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", type=str, default="AAA")
    args, _ = parser.parse_known_args()
    worker_id = args.worker_id
    settings = Settings()
    queue_name = f"customer_{worker_id}"
    broker = RabbitMQBroker(settings=settings, queue_name=queue_name)
    worker = CustomerWorker(
        broker=broker,
        settings=settings,
        worker_id=worker_id,
    )
    return worker.app


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "zing.cli.customer_app:create_app",
        factory=True,
        host=settings.backend_host,
        port=settings.backend_port,
    )
