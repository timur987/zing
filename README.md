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

### Workers

Customer worker
```bash
uv run uvicorn zing.cli.customer_app:create_app --factory --host 0.0.0.0 --port 8000 --workers 1
```

Support worker
```bash
uv run uvicorn zing.cli.customer_app:create_app --factory --host 0.0.0.0 --port 8000 --workers 1
```

### Terminal clients

Customer:
```bash
uv run zing-cli-customer
```

Support:
```bash
uv run zing-cli-support
```

## Production

For production we should use conterized version.
