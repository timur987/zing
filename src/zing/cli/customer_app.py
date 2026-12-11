import argparse

import uvicorn
from fastapi import FastAPI

from zing.broker.broker import RabbitMQBroker
from zing.settings import Settings
from zing.workers.customer_worker import CustomerWorker


def create_app() -> FastAPI:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", type=str, required=True)
    args, _ = parser.parse_known_args()
    return _build_app(worker_id=args.worker_id)


def _build_app(*, worker_id: str) -> FastAPI:
    settings = Settings()
    broker = RabbitMQBroker(settings=settings)
    worker = CustomerWorker(
        broker=broker,
        settings=settings,
        worker_id=worker_id,
    )
    return worker.app


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", type=str, required=True)
    parser.add_argument("--port", type=int, default=settings.backend_port)
    args, _ = parser.parse_known_args()

    uvicorn.run(
        _build_app(worker_id=args.worker_id),
        host=settings.backend_host,
        port=args.port,
    )
