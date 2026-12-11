# Nginx and load balancing

How Nginx fronts the two backend pools and load-balances WebSocket connections across replicas.

Status: **implemented**.

---

## 1. Goal

- Nginx is the single entry point for WebSocket traffic and load-balances upgrades across replicas.
- Two independent pools are served by the **same image** but scaled and routed separately:
  - `/ws/customer` -> `customer_worker` pool
  - `/ws/support`  -> `support_worker` pool
- Replicas can be added/removed without restarting Nginx and without changing clients.

Message delivery and broker details are out of scope for this document.

---

## 2. Architecture

```
                        ┌─ least_conn ─> customer_worker replicas (:8765) ─┐
CLIs ──WS──> Nginx ─────┤                                                  │
             :8080      └─ least_conn ─> support_worker  replicas (:8764) ─┘
```

- Nginx listens on container port `80`, published to host `8080`.
- Each pool has its own upstream, so a customer is only ever routed to a customer replica and an
  operator only to a support replica.
- Both pools run the same app and still serve both endpoints; the split is only in routing/pooling.

---

## 3. Decisions

| Topic | Decision |
|---|---|
| Nginx host port | `8080` (container listens on `80`) |
| Nginx image | `nginx:1.31.10` |
| Config location | `config/nginx/nginx.conf`, bind-mounted to `/etc/nginx/conf.d/default.conf` |
| Balancing method | `least_conn` per upstream |
| Upstreams | `customer_worker` -> `customer_worker:8765`, `support_worker` -> `support_worker:8764` |
| Dynamic discovery | `zone` + `resolve` per upstream, with `resolver 127.0.0.11 valid=5s ipv6=off;` in the http context |
| Backend bind address | `0.0.0.0` in-container via `ZING_BACKEND_HOST=0.0.0.0` (otherwise Nginx gets connection refused) |
| Startup ordering | Nginx `depends_on` both workers with `condition: service_healthy` |
| WebSocket proxying | `proxy_http_version 1.1`, `Upgrade`/`Connection` headers, `proxy_buffering off` |
| Timeouts | `proxy_read_timeout` / `proxy_send_timeout` = `3600s` for long-lived sockets |
| Health | `/health` proxied to the `customer_worker` upstream |
| Replica identity | no fixed `container_name` (required for scaling) |

---

## 4. Nginx configuration

`resolver` must sit in the **http context** (top of the included file), not inside `server`, or
`resolve` in `upstream` fails with `no resolver defined to resolve names at run time`. Dynamic
`resolve` requires open-source Nginx >= 1.27.3 and an `upstream` `zone`.

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;

map $http_upgrade $connection_upgrade { default upgrade; '' close; }

upstream customer_worker {
    zone customer_worker 64k;
    least_conn;
    server customer_worker:8765 resolve;
}
upstream support_worker {
    zone support_worker 64k;
    least_conn;
    server support_worker:8764 resolve;
}

server {
    listen 80;

    location /ws/customer {
        proxy_pass http://customer_worker;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
        proxy_buffering off;
    }
    location /ws/support {
        proxy_pass http://support_worker;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
        proxy_buffering off;
    }
    location = /health { proxy_pass http://customer_worker; }
}
```

---

## 5. Compose wiring

- `nginx` publishes `8080:80`, bind-mounts `config/nginx/nginx.conf`, and waits for both workers via
  `depends_on: { condition: service_healthy }`.
- Each worker service defines a `/health` healthcheck that Nginx waits on before starting.
- Workers bind `0.0.0.0` so Nginx can reach them over the Compose network.

---

## 6. Scaling behavior

- Nginx discovers replicas through Docker's embedded DNS (`127.0.0.11`) and re-resolves every
  `valid=5s`, so new replicas join the pool and removed ones stop receiving **new** connections
  without an Nginx reload. Existing sockets stay on their replica.
- No fixed `container_name` and no conflicting host-port publication on the backends, so replicas can
  be added/removed freely.

---

## 7. Pitfalls

- Backend must bind `0.0.0.0` in-container, else Nginx gets connection refused.
- `resolve` in `upstream server` needs Nginx >= 1.27.3 **and** an `upstream` `zone`.
- `resolver` in the http context is mandatory for `resolve`; putting it only in `server` is not enough.
- Compose volume paths are relative to the compose file's directory; a wrong path mounts a directory
  onto a file and fails. Keep `config/nginx/nginx.conf` a real file and run commands from the repo root.
