# Finalize RabbitMQ integration (customer <-> support messaging)

Concise record of the work that made the two worker pools talk exclusively through RabbitMQ:
a customer message reaches an operator and the operator's reply reaches the customer, with sessions
created and finished gracefully. Nothing beyond that (no LangChain, tools or orchestration).

Status: **done**, except one deferred multi-worker path (see below).

---

## Goal

Replace the old single in-process backend with two pools (`customer_worker`, `support_worker`)
behind Nginx that exchange messages only via RabbitMQ. A customer message must reach an operator,
the reply must reach the customer, and no queues/bindings must leak after disconnect.

---

## Protocol (what we implemented)

Exchange `zing.chat.messages.v1`, type `direct`, durable.

| Step | Direction | Routing key | Payload |
|---|---|---|---|
| 1. Customer's first message | customer -> exchange | `to_support` | `{user_id, customer_session_id, text}` |
| 2. Support's reply | support -> exchange | `customer.{customer_session_id}` | `{..., support_session_id}` |
| 3. Customer's later messages | customer -> exchange | `support.{customer_session_id}` | `{..., support_session_id}` |
| 4. Support's later replies | support -> exchange | `customer.{customer_session_id}` | `{..., support_session_id}` |

Queues (all durable):

- `newcomers` — shared queue bound to `to_support`; consumed by a support worker only while it has
  at least one locally connected operator.
- `customer_{worker_id}` — per-worker queue bound to `customer.{customer_session_id}` per active
  customer session.
- `support_{worker_id}` — per-worker queue bound to `support.{customer_session_id}` per session
  handled by a local operator.

The presence of `support_session_id` (no separate `subscribed` flag) is the signal that a session is
already initiated. The customer worker remembers it from the first reply and echoes it on later
messages so the operator connection can be located.

---

## What changed and why

- **Broken wiring fixed.** `pyproject.toml` entry points, `zing/__init__.py`, `README.md` and
  `.vscode/launch.json` pointed at modules that did not exist. Repointed them at the real factories
  (`zing.cli.customer_app` / `support_app`) and run commands. Reason: the entry points must resolve
  before anything can start.
- **Settings reachable from containers.** `amqp_url` hardcoded `127.0.0.1`, unusable inside
  compose. Added configurable `rabbitmq_host` (compose sets `ZING_RABBITMQ_HOST=rabbitmq`).
- **Schemas.** Added Pydantic `ChatMessage` (server wire format) and `TerminalMessage` (client
  boundary), plus a single-field `SessionState`. Dropped the `subscribed` flag in favour of the
  `support_session_id` presence signal. `Event` / `EventType` left untouched for the later agentic
  layer.
- **Broker generalized into a pure transport.** `BaseBroker` exposes `connect`, `close`,
  `declare_queue`, `bind_queue`, `unbind_queue`, `publish`, `consume`, `stop_consumption` and does
  not import `aio_pika`. Routing keys are explicit; `publish_newcomer` was removed (a newcomer is
  just `publish(routing_key="to_support")`). `RabbitMQBroker` owns the `aio_pika` detail: durable
  direct exchange, durable queues, persistent + `mandatory` publishes with `on_return_raises=True`,
  ack on return / reject (`requeue=False`) on error, and consumer-tag based `stop_consumption`.
  Reason: keep transport concerns out of the workers and make the interface testable.
- **Topology ownership moved to the workers.** Queues/bindings are declared by each worker in a
  `declare_topology()` hook run inside the FastAPI lifespan after `broker.connect()`. Reason: the
  broker stays a pure transport, and declarations happen on the serving event loop. App factories
  now only build the broker and worker.
- **`BaseWorker` refactor.** The base owns `worker_id`, its queue name, `_active_connections`, the
  broker and the lifespan (`connect` -> `declare_topology` -> `schedule_consumption`), plus shared
  helpers `_parse_message`, `publish`, `_safe_send`, `_consume`. Subclasses supply
  `declare_topology`, `consumer_queue` and `_on_message`. Reason: `CustomerWorker`/`SupportWorker`
  become small subclasses (Template Method).
- **Customer worker.** On `/ws/customer`: accept, generate `customer_session_id`, bind
  `customer.{customer_session_id}`, first message -> `to_support`, later messages ->
  `support.{customer_session_id}` with the stored `support_session_id`. On consume: deliver to the
  local WS and store `support_session_id`; if the WS is gone, drop with an English TODO and tear the
  session down.
- **Support worker.** On `/ws/support`: accept, generate `support_session_id`; start `newcomers`
  consumption on the first operator and stop on the last. Consume `support_{worker_id}`: deliver to
  the local connection, or re-publish to `newcomers` without `support_session_id` if non-local.
  Consume `newcomers`: hand the newcomer to any local operator. Operator reply
  (`<customer_session_id>: <message>`): bind `support.{customer_session_id}` and publish to
  `customer.{customer_session_id}`. Unbind on operator disconnect.
- **Unroutable publishes recovered in `BaseWorker.publish`.** Because publishes are `mandatory` with
  `on_return_raises`, a `NO_ROUTE` (312) return is caught and handled instead of crashing:
  - From the **customer worker**: clear the stale `support_session_id`, notify the customer that the
    operator is switching, and re-publish the message to `to_support` (Scenario 3).
  - From the **support worker**: log the English drop message and tell the operator the customer
    disconnected (Scenario 4).
- **CLIs.** Split `ChatMessage` (server) from `TerminalMessage` (client). Added required `--user-id`
  to both clients (fail fast with argparse instead of mid-session). Support keeps the
  `<customer_session_id>: <message>` input. Replaced `utils.py` with a `BaseTerminalClient` ABC and
  `CustomerTerminalClient` / `SupportTerminalClient`. Added a dev-only `--port` so one host can run
  the customer pool on 8765 and the support pool on 8764; renamed the entry point
  `zing-worker-client` -> `zing-worker-customer`.
- **App factories & compose.** Factories take `--worker-id` (no hardcoded `"AAA"`/`"BBB"`); `main()`
  parses `--worker-id`/`--port` and calls `uvicorn.run` directly (the `factory=True` string form
  forwarded the flag to uvicorn, which rejected it). Compose passes `--worker-id` per service, sets
  `ZING_RABBITMQ_HOST=rabbitmq` and worker credentials, and adds `/health` healthchecks that nginx
  waits on.
- **Final cleanup (Phase 9).** Removed the deferred debug output (the worker/broker debug `print`
  calls had already become `self._logger` calls with a rotating-file logger). Remaining `print`
  calls are legitimate CLI terminal I/O. Applied a consistent naming rule: injected dependencies and
  internal runtime state are single-underscore private (`BaseWorker._broker`, `._settings`,
  `._worker_id`, `._logger`, `._active_connections`), matching `RabbitMQBroker._settings` and
  `BaseTerminalClient._settings`. `BaseWorker.app` stays public (external surface for the factories),
  as do the template-method hooks.

---

## Verification

- All four end-to-end scenarios were exercised against the compose stack (broker + both workers +
  nginx) and passed:
  1. newcomer -> operator -> reply -> back to customer;
  2. second customer message routed via `support.{customer_session_id}` (not `newcomers`);
  3. operator gone -> message re-queued to `newcomers` via the customer worker's `NO_ROUTE` recovery;
  4. customer gone -> reply dropped with the English drop path.
- Topology checked against the live broker: exchange type/durability, durable queues, per-session
  bindings appear on connect and disappear on disconnect, no stray bindings after shutdown,
  `newcomers` consumed only while an operator is connected.
- `ruff check` / `ruff format --check` clean.

---

## Decisions and reasons

1. **`user_id` from the CLI** (`--user-id`), passed through by the worker — the worker has no other
   source for it.
2. **Worker code lives in `src/zing/workers/`; the docs name only where it is *executed*
   (`src/zing/cli/*_app.py`).** App factories stay in `cli/`.
3. **Newcomers auto-delivered** to any locally connected operator; the human types the reply.
4. **Each worker binds its own queue's routing keys** — keeps ownership local.
5. **`worker_id` is a CLI argument only** — no hidden defaults.
6. **`newcomers` consumed only while >= 1 operator is connected** — no operator means no consumer.
7. **No operator busy/idle tracking** for now; any local operator can take a newcomer.
8. **Binding lifecycle:** bind before routing back, unbind on disconnect. The exact binding moment is
   not prescribed.
9. **Queues durable** (crash recovery).
10. **`Event`/`EventType` kept** for the later agentic (LangChain) layer.
11. **Broker is a pure transport; topology declared by the worker** via `declare_topology()`.
12. **Naming:** injected deps / internal state underscore-private; public surface (`app`, template
    hooks, CLI state) unprefixed.

---

## Deferred / open

- **Multi-operator re-publish not proven.** `SupportWorker._on_message` re-publishing a non-local
  `support_session_id` to `newcomers` only fires when a message reaches `support_{worker_id}` with
  no local connection — i.e. with >= 2 support workers. With one worker the binding is gone on
  disconnect, so the broker returns `NO_ROUTE` and the **customer worker** recovers instead. Needs
  >= 2 support workers to prove.
- **Multi-operator stickiness.** With two operators and no reply yet, a customer's messages are
  spread across operators (`random.choice` in `_deliver_newcomer`) until one replies once, which
  binds `support.{customer_session_id}` and pins the conversation.
- **Optional pytest** for schema parsing and routing-key construction is not started.
- **`Settings` reads the shared `.env`.** Compose-only keys such as `RABBITMQ_ADMIN_USERNAME` /
  `RABBITMQ_ADMIN_PASSWORD` are not `Settings` fields, so pydantic-settings raises
  `extra_forbidden` when running locally from the repo root. The intended fix is to keep admin creds
  out of `settings.py` and set `extra="ignore"` on `SettingsConfigDict`. Not yet applied.

---

## Caveats

- **"worker" overload.** A *worker* is a backend replica/process (owns a queue); an *operator* is a
  connected support technician (`support_session_id`); `--worker-id` is the process identity.
- **Customer routing key is server-generated.** The worker creates `customer_session_id` on connect;
  the operator learns it from the newcomer and addresses it via `<customer_session_id>: <message>`.
- **`support_session_id` round-trip.** The customer worker must remember it from the first reply to
  include it on later messages; otherwise the operator connection cannot be located.
- **Out of scope** until the messaging path is solid: LangChain, tool calling, orchestration, web
  search, evaluation.
