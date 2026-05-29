# SignalOps

A tiny, beginner-friendly backend that ingests **service events** and **incidents** over a REST API, stores them in **PostgreSQL**, exposes **Prometheus metrics**, and emits **structured JSON logs**. Runs locally on **Rancher Desktop** (dockerd backend) with one command.

Think of it as a miniature PagerDuty/Datadog backend you can build in a day.

---

## Stack

- **Python 3.12** + **FastAPI** (auto-generated `/docs` page)
- **PostgreSQL 16** for storage
- **SQLAlchemy 2.0** ORM
- **Pydantic v2** for input validation
- **structlog** for JSON logs
- **prometheus-fastapi-instrumentator** for `/metrics`
- **Rancher Desktop** (dockerd) + `docker compose` for local infra

---

## Project layout

```
signalops/
  app/
    __init__.py
    main.py            # FastAPI app + startup
    config.py          # env-driven settings
    db.py              # SQLAlchemy engine + session
    models.py          # Event, Incident tables
    schemas.py         # Pydantic request/response models
    auth.py            # X-API-Key check (constant-time)
    logging_setup.py   # JSON logging config
    migration.py       # observability migration conversion logic
    migration_samples.py
    routes/
      events.py
      incidents.py
      migrations.py
  Dockerfile
  docker-compose.yml
  requirements.txt
  .env.example
  .dockerignore
  .gitignore
  README.md
```

---

## Run it (Rancher Desktop)

Open Rancher Desktop once, make sure **Container Engine = dockerd (moby)** in Preferences, and wait for the status icon to go green.

```bash
# 1. Clone or create the project, then in the project root:
cp .env.example .env

# 2. Edit .env -- set a real POSTGRES_PASSWORD and API_KEY.
#    Generate a strong API_KEY:
python -c "import secrets; print(secrets.token_urlsafe(32))"

# 3. Boot the whole stack
docker compose up --build
```

When you see `Application startup complete`, open:

- Interactive API docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/healthz>
- Metrics: <http://localhost:8000/metrics>

Stop the stack with `Ctrl+C`, then `docker compose down` to remove containers. Data persists in the `postgres_data` Docker volume.

---

## Try the API with curl

Replace `YOUR_API_KEY` with the value from your `.env`.

### Create an event

```bash
curl -X POST http://localhost:8000/api/v1/events \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "service": "billing-api",
    "type": "crash",
    "severity": "error",
    "message": "OOMKilled in pod billing-api-7df"
  }'
```

### List recent events

```bash
curl "http://localhost:8000/api/v1/events?service=billing-api&limit=10"
```

### Open an incident

```bash
curl -X POST http://localhost:8000/api/v1/incidents \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "service": "billing-api",
    "title": "High error rate on /charge",
    "severity": "high"
  }'
```

### List incidents

```bash
curl "http://localhost:8000/api/v1/incidents?status=open"
```

If you POST without `X-API-Key`, you'll get `401 Unauthorized` (which is exactly what should happen).

---

## Running just the API locally (without compose)

Handy if you want hot-reload on the FastAPI code. Postgres still runs in compose.

```bash
docker compose up -d postgres

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# In .env, uncomment the localhost-based DATABASE_URL line.
export $(grep -v '^#' .env | xargs)

uvicorn app.main:app --reload
```

---

## What each endpoint does

| Method | Path                    | Auth        | What it does                          |
| ------ | ----------------------- | ----------- | ------------------------------------- |
| GET    | `/healthz`              | none        | Liveness probe                        |
| GET    | `/metrics`              | none        | Prometheus metrics                    |
| GET    | `/docs`                 | none        | Interactive Swagger UI                |
| POST   | `/api/v1/events`        | `X-API-Key` | Create an event                       |
| GET    | `/api/v1/events`        | none        | List events, newest first, paginated  |
| POST   | `/api/v1/incidents`     | `X-API-Key` | Open an incident                      |
| GET    | `/api/v1/incidents`     | none        | List incidents, newest first          |
| GET    | `/api/v1/migration-copilot` | none   | Open the Migration Copilot dashboard  |
| GET    | `/api/v1/migrations/demo` | none     | Convert built-in Datadog/Grafana/Splunk samples |
| POST   | `/api/v1/migrations/convert` | `X-API-Key` | Convert one uploaded observability artifact |

---

## Migration Copilot demo

SignalOps now includes a portfolio demo for observability migration work:

> Convert Datadog, Grafana, and Splunk monitoring artifacts into Coralogix-style configs with confidence scores, review notes, generated documentation, and cost/noise recommendations.

After `docker compose up --build`, open:

- Migration Copilot dashboard: <http://localhost:8000/api/v1/migration-copilot>
- Demo conversion JSON: <http://localhost:8000/api/v1/migrations/demo>

Try converting your own artifact:

```bash
curl -X POST http://localhost:8000/api/v1/migrations/convert \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "platform": "datadog",
    "payload": {
      "name": "Billing API high error rate",
      "type": "query alert",
      "query": "sum(last_5m):sum:trace.fastapi.request.errors{service:billing-api,env:prod}.as_count() / sum:trace.fastapi.request.hits{service:billing-api,env:prod}.as_count() > 0.05",
      "tags": ["service:billing-api", "env:prod"],
      "priority": 2
    }
  }'
```

This feature is intentionally deterministic first: the converter explains its decisions, assigns confidence, and flags human review instead of pretending every migration is perfect. A future LLM layer can improve the generated documentation and validation notes.

---

## How each piece works (beginner explanations)

- **FastAPI** turns Python functions into HTTP endpoints. The `@router.post(...)` decorator says "when someone POSTs to this URL, call this function".
- **Pydantic** classes (`EventCreate`, `IncidentCreate`) validate incoming JSON. If a required field is missing or the type is wrong, FastAPI auto-returns a `422 Unprocessable Entity` with a helpful error.
- **SQLAlchemy** maps Python classes to DB tables. `db.add(event)` + `db.commit()` is all it takes to save a row.
- **`X-API-Key` auth** uses `hmac.compare_digest` to compare the provided key to the configured one in constant time. This stops timing-based key-guessing attacks.
- **structlog** prints every log line as JSON like `{"timestamp": "...", "level": "info", "event": "event_created", "id": 1, ...}` so log aggregators can search them easily.
- **Prometheus metrics** are exposed at `/metrics`. One library auto-tracks request counts, latencies, and errors. A Prometheus server would scrape this endpoint every few seconds to graph it.
- **Docker / Rancher Desktop** packages Python + your code + libraries into a container so the app runs identically on any machine. **docker compose** runs the API container and the Postgres container together with one command.

---

## Future work (what to add next)

These are intentionally **out of scope for the 1-day build** but would naturally extend the project:

- **Redis-backed background workers** (`arq` or Celery) to do slow work asynchronously (e.g., correlate incidents with recent deployments).
- **OpenTelemetry tracing** exported to **Jaeger** for end-to-end request traces.
- **Grafana** dashboards reading from a Prometheus server scraping `/metrics`, plus SLO-style alerting rules.
- **Alembic** migrations to replace the `create_all()` bootstrap (needed once you have more than one developer).
- **Kubernetes manifests** for Rancher Desktop's built-in k3s cluster (Deployment, Service, Ingress, ConfigMap, Secret, HPA, NetworkPolicy).
- **GitHub Actions** CI: lint (ruff) + types (mypy) + tests (pytest) + container scan (Trivy) on every PR.
- **Full auth**: JWT for human users, hashed (Argon2id) per-service API keys stored in DB, scoped permissions.
- **Rate limiting** on POST endpoints to mitigate abuse.

---

## License

MIT (or whatever you prefer for a learning project).
# SignalOps
