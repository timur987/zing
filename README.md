## Zing

Дружелюбный агент технической поддержки с возможностью эскалации.

## Development

Install prerequisites:
```bash
uv sync
```

Install pre-commit hook:
```bash
uv run pre-commit install
```

Don't forget to create a new RabbitMQ user via management UI (http://127.0.0.1:15672) and use that username and password in `.env`. See .env.example for more details.

Cleaning linter found issues:
```bash
uv run pre-commit run --all-files
```

Production implies having workers to be launched in containers, so the default port number is `8765`.
On the other hand, locally the same port number causes a collision. The command line option `--port`
helps to solve this, but we need to keep in mind that ports to worker/CLI of the same role should be matched,
e.g. both support worker and support terminal client should use the same port number, and the same for
customer's worker/CLI. Override support's port number to `8764` to avoid the `8765` clash on one host.

### Workers

Customer worker
```bash
uv run zing-worker-customer --worker-id AAA --port 8765
```

Support worker
```bash
uv run zing-worker-support --worker-id BBB --port 8764
```

### Terminal clients

Customer:
```bash
uv run zing-cli-customer --user-id user123 --port 8765
```

Support:
```bash
uv run zing-cli-support --user-id support123 --port 8764
```

## Production

For production please use containers.

## Miscellaneous

At the commit 5712b56 the project did not have any subject domain.
