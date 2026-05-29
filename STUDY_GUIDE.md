# SignalOps Study Guide

This guide is for one goal: you should be able to rebuild SignalOps and explain every important choice out loud.

Read it like a friendly walkthrough, not a textbook. If a line of code feels magical, stop and ask: "What problem does this solve?"

---

## Part 0 - The Mindset

Three rules make this project stick:

1. **Do not memorize words. Explain ideas.** If you cannot explain it simply, you do not own it yet.
2. **Know the alternative.** "Why FastAPI?" is stronger when you can also say what Flask, Django, or raw SQL would change.
3. **Break things on purpose.** Comment out a line, run the app, read the error, then put it back. Errors are free teachers.

The interview goal is not "I followed a tutorial." The goal is: "I built a small production-shaped backend and understand the moving parts."

---

## Part 1 - Concepts You Need First

### 1.1 HTTP

HTTP is the language clients and servers use to talk.

A client can be a browser, `curl`, a mobile app, another backend service, or a CI system. A server is your API. The client asks for something. The server answers.

Simple version:

```text
Client: "Please create this event."
Server: "Done. Here is the new event id."
```

#### What An HTTP Request Looks Like

```http
POST /api/v1/events HTTP/1.1
Host: localhost:8000
Content-Type: application/json
X-API-Key: <api-key>

{"service":"billing-api","type":"crash"}
```

Read it top to bottom:

- `POST` means "create something."
- `/api/v1/events` is the path.
- `Host` says which server the request is for.
- `Content-Type` says the body is JSON.
- `X-API-Key` carries a secret used for authentication.
- The blank line separates headers from the body.
- The JSON body is the data being sent.

#### What An HTTP Response Looks Like

```http
HTTP/1.1 201 Created
Content-Type: application/json
Content-Length: 78

{"id":1,"service":"billing-api","type":"crash","severity":"info","message":""}
```

Read this as:

- `201 Created` means the server successfully created something.
- Headers describe the response.
- The body contains the useful data.

#### HTTP Verbs

The verb tells the server what kind of action you want.

- `GET` means read data. It should not change anything.
- `POST` means create something new.
- `PUT` means replace something completely.
- `PATCH` means update part of something.
- `DELETE` means remove something.

Two words interviewers love:

- **Safe** means the request should not change server data. `GET` should be safe.
- **Idempotent** means doing it twice has the same final effect as doing it once. `GET`, `PUT`, and `DELETE` are usually idempotent. `POST` usually is not.

Why this matters: retries.

If a `GET` fails halfway, retrying is fine. If a `POST` fails halfway, you may not know whether the server created the record before the connection died.

#### Status Codes

Status codes are the server's short answer.

- `200 OK` means the request worked.
- `201 Created` means something was created.
- `204 No Content` means it worked, but there is no body.
- `400 Bad Request` means the request was malformed, like broken JSON.
- `401 Unauthorized` means missing or bad credentials.
- `403 Forbidden` means the client is known, but not allowed.
- `404 Not Found` means the path or resource does not exist.
- `409 Conflict` means the request conflicts with existing data, like a duplicate unique value.
- `422 Unprocessable Entity` means the JSON shape was valid, but the fields failed validation.
- `429 Too Many Requests` means rate limit hit.
- `500 Internal Server Error` means the server crashed or hit an unhandled bug.
- `503 Service Unavailable` means the service cannot handle the request right now, often because a dependency is down.

Memory trick:

```text
2xx = success
4xx = client sent something wrong
5xx = server failed
```

Another useful trick:

```text
400 = bad shape
422 = right shape, wrong content
```

#### Headers

Headers are metadata: extra information about the request or response.

- `Content-Type: application/json` means "the body is JSON."
- `Authorization: Bearer <token>` is common for JWT auth.
- `X-API-Key: <api-key>` is a custom API-key header.
- `Content-Length` tells the client how many bytes are coming.

Never log raw authorization headers or API keys. Treat them like passwords.

#### What Happens When You Run `curl http://host:port/path`?

Think of `curl` as a tiny browser with no buttons and no page. It sends a request and prints the response.

1. The hostname becomes an IP address. `localhost` usually becomes `127.0.0.1`, your own machine.
2. Your computer opens a TCP connection to the target port.
3. If the URL is `http://`, there is no encryption. If it is `https://`, TLS happens first.
4. `curl` sends an HTTP request, like "GET this path."
5. The server checks the path and runs the matching code.
6. The server sends back a status code, headers, and maybe a body.
7. The connection closes or is reused briefly.

In easiest words: `curl` asks a server for something, and the server answers.

---

### 1.2 Python Ideas Used In This Project

#### Type Hints

```python
def create_event(payload: EventCreate, db: Session = Depends(get_db)) -> Event:
```

This says:

- `payload` should be an `EventCreate`.
- `db` should be a SQLAlchemy `Session`.
- The function returns an `Event`.

Python does not enforce type hints by itself at runtime. But tools use them:

- Type checkers like `mypy` can catch mistakes.
- FastAPI reads them to validate requests and generate `/docs`.
- Editors use them for autocomplete.

Common type hints:

- `list[int]` means a list of integers.
- `dict[str, int]` means a dictionary from string keys to integer values.
- `str | None` means a string or `None`.
- `Literal["debug", "info"]` means only those exact strings are allowed.

#### Decorators

A decorator is a function that wraps or registers another function.

```python
@router.post("/events")
def create_event(...):
    ...
```

This is roughly the same idea as:

```python
def create_event(...):
    ...

create_event = router.post("/events")(create_event)
```

For FastAPI, the important part is registration.

`router.post("/events")` tells FastAPI:

```text
When a POST request arrives at /events, call create_event().
```

So the decorator is not just decoration. It connects a URL to Python code.

#### Generators And `yield`

A normal function returns once. A generator can pause and resume.

```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

FastAPI uses this pattern for setup and cleanup:

1. Create the DB session.
2. `yield db` gives it to the route handler.
3. After the request finishes, continue after `yield`.
4. `finally` closes the session even if the request crashed.

In plain English: "Here is a DB session. When the request is done, clean it up."

#### Context Managers

```python
with open("file.txt") as f:
    data = f.read()
```

The `with` block guarantees cleanup. The file closes automatically.

Your FastAPI lifespan function uses the same idea, but for app startup and shutdown:

- Before `yield`: setup.
- After `yield`: cleanup.

#### Classes And Inheritance

```python
class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
```

`Event` inherits from `Base`, which gives it SQLAlchemy ORM behavior.

Simple version:

```text
Base gives database powers.
Event defines the actual table shape.
```

`Mapped[int]` is the type hint. `mapped_column(...)` is the real column definition.

#### Modules And Packages

- A `.py` file is a **module**.
- A folder with `__init__.py` is a **package**.
- `from app.routes import events` works because Python can treat `app/` and `app/routes/` as packages.

Empty `__init__.py` files are normal. They are like signs saying: "Python, this folder is importable."

---

### 1.3 SQL And Databases

#### Relational Databases

A relational database stores data in tables.

Think of each table like a spreadsheet:

- A row is one record.
- A column is one field.
- A primary key uniquely identifies a row.
- A foreign key links one table to another.

The "relational" part means tables can relate to each other.

#### Your Tables

SignalOps has tables like:

```text
events
- id
- service
- type
- severity
- message
- created_at

incidents
- id
- service
- title
- severity
- status
- opened_at
```

Important terms:

- **Primary key**: unique id for a row.
- **Index**: a helper data structure that makes lookups and sorting faster.

An index is like the index at the back of a book. Without it, the database scans page by page. With it, the database jumps closer to the answer.

Trade-off: indexes speed up reads but slow down writes because the index also has to be updated.

Rule of thumb: index columns you filter or sort by often.

#### The Main SQL Operations

```sql
-- Read
SELECT id, service
FROM events
WHERE service = 'billing'
ORDER BY created_at DESC
LIMIT 50;

-- Create
INSERT INTO events (service, type)
VALUES ('billing', 'crash')
RETURNING id;

-- Modify
UPDATE incidents
SET status = 'resolved'
WHERE id = 1;

-- Remove
DELETE FROM events
WHERE id = 1;

-- Change schema
CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    service VARCHAR(128) NOT NULL
);
```

Your app mostly does `SELECT` and `INSERT`. SQLAlchemy writes the actual SQL for you.

#### Transactions And ACID

A transaction is a group of database work that succeeds or fails as one unit.

```python
db.add(event)
db.commit()
```

Before `commit()`, the change is staged. After `commit()`, it is saved.

If something crashes before `commit()`, the database does not keep half-finished work.

ACID:

- **Atomicity**: all or nothing.
- **Consistency**: rules and constraints stay valid.
- **Isolation**: transactions do not see each other's half-finished changes.
- **Durability**: committed data survives crashes.

Memory trick:

```text
commit = make it real
rollback = pretend it never happened
```

#### Connection Pool

Opening a fresh database connection for every request is wasteful.

SQLAlchemy keeps a small pool of already-open connections. When a request needs the database, it borrows one. When the request finishes, it returns it.

That is much faster than creating and destroying connections constantly.

`pool_pre_ping=True` checks a connection before using it. If Postgres restarted, SQLAlchemy can throw away the dead connection and open a fresh one.

---

### 1.4 Containers

#### Container Vs VM

A VM pretends to be a whole computer. It has its own operating system and kernel. It is powerful but heavy.

A container shares the host machine's kernel and isolates only what the app needs: files, processes, networking, and environment.

Simple version:

```text
VM = whole fake computer
Container = isolated app box
```

Containers start quickly and are smaller. The trade-off is that containers on the same machine share the same kernel.

#### Image Vs Container

- An **image** is the recipe.
- A **container** is the running thing made from the recipe.

Programming analogy:

```text
Image = class
Container = object
```

You can start many containers from the same image.

#### Docker Layers And Cache

Docker builds images in layers. Each `RUN`, `COPY`, or `ADD` creates a layer.

Good Dockerfile order:

```dockerfile
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app
```

Why this is good:

- Dependencies change rarely.
- App code changes often.
- Docker can cache the slow dependency install layer.

If you copy app code first, every code change can force Docker to reinstall dependencies.

#### Dockerfile Instructions

- `FROM`: choose the base image.
- `ENV`: set environment variables.
- `RUN`: run a command while building the image.
- `WORKDIR`: set the working directory.
- `COPY`: copy files into the image.
- `USER`: switch to a safer non-root user.
- `EXPOSE`: document which port the app uses.
- `HEALTHCHECK`: tell Docker how to check if the container is healthy.
- `CMD`: default command when the container starts.

---

## Part 2 - Build SignalOps Step By Step

This section is the rebuild path. Do it once while reading. Then do it again without notes.

---

### Step 1 - Empty Project And Virtual Environment

Create the project:

```bash
mkdir signalops
cd signalops
python3 -m venv .venv
source .venv/bin/activate
```

If your machine has `python` instead of `python3`, this also works:

```bash
python -m venv .venv
```

What happened:

A virtual environment is a private Python world for this project.

It gives the project:

- Its own Python executable.
- Its own installed packages.
- Isolation from other Python projects.

Why it matters:

Project A might need FastAPI `0.100`. Project B might need FastAPI `0.115`. Without virtual environments, one install can break the other.

`source .venv/bin/activate` changes your shell's `PATH`, so pip`python` and `` point to the ones inside `.venv`.

Why `source` matters: activation must modify your current shell. A normal script runs in a child shell, and its environment changes disappear when it exits.

If you delete `.venv`, your code is safe. You only lose installed packages. That is why `.venv/` belongs in `.gitignore`, while `requirements.txt` belongs in git.

---

### Step 2 - Requirements And Install

Create `requirements.txt`:

```text
fastapi>=0.115,<0.120
uvicorn[standard]>=0.32,<0.40
```

Install:

```bash
pip install -r requirements.txt
```

Why versions matter:

If you run `pip install fastapi` with no version range, you get whatever is newest today. That may not be the same version tomorrow.

Useful version styles:

- `==0.115.0` means exactly this version.
- `>=0.115,<0.120` means allow compatible updates, but avoid bigger breaking jumps.
- `~=0.115.0` means stay close to `0.115.x`.

For real production, teams often use lockfiles too, so installs are fully repeatable.

#### What FastAPI Is

FastAPI is the web framework. It helps you define routes, validate data, and return responses.

FastAPI does not directly sit on a port by itself.

#### What Uvicorn Is

Uvicorn is the ASGI server.

It does the network part:

- Listen on a port.
- Accept HTTP connections.
- Pass requests to FastAPI.
- Send responses back.

Simple version:

```text
Uvicorn runs the app.
FastAPI defines the app.
```

#### ASGI Vs WSGI

WSGI is the older Python web standard. It is synchronous.

ASGI is the newer standard. It supports async work, WebSockets, and long-lived connections.

FastAPI uses ASGI because it is built for modern Python web apps.

---

### Step 3 - Hello FastAPI

Create `app/main.py`:

```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
```

Run it:

```bash
uvicorn app.main:app --reload
```

Open:

- `http://localhost:8000/healthz`
- `http://localhost:8000/docs`

What happened:

`@app.get("/healthz")` registers a route.

It tells FastAPI:

```text
GET /healthz -> call healthz()
```

When a request arrives, FastAPI checks the method and path, finds the matching function, runs it, and turns the returned dictionary into JSON.

#### Where `/docs` Comes From

FastAPI reads your routes and type hints. Then it generates an OpenAPI document, which describes your API.

Swagger UI reads that document and creates the interactive `/docs` page.

You wrote no frontend for this. FastAPI gives it to you.

#### What `--reload` Does

`--reload` watches your files and restarts Uvicorn when code changes.

Great for local development. Bad for production.

Do not use it in production because it adds overhead and can behave badly under real traffic.

#### Why `app.main:app`

This string has two sides:

```text
app.main:app
```

- `app.main` means import `main.py` inside the `app` package.
- The second `app` means use the variable named `app` inside that file.

If the variable were named `application`, you would run:

```bash
uvicorn app.main:application
```

---

### Step 4 - Configuration From Environment Variables

Add:

```text
pydantic-settings>=2.6,<3.0
```

Create `app/config.py`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    API_KEY: str
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
```

Create a local `.env` file with your own local values:

```text
DATABASE_URL=postgresql+psycopg2://<user>:<password>@localhost:5432/<db-name>
API_KEY=<local-dev-api-key>
```

Do not commit real `.env` files.

What happened:

Configuration is data that changes between environments:

- Local laptop.
- CI.
- Staging.
- Production.

Code should stay the same. Config changes.

Environment variables are the standard way to pass config into an app.

#### Why Fail Fast

If `API_KEY` is missing, the app should fail on startup.

That is better than starting successfully and then failing when real traffic arrives.

Failing early means CI or deployment catches the problem before users do.

#### Why Not Put Secrets In Code Or Dockerfile

Never hardcode secrets in source code.

A Dockerfile is also not safe for secrets. Docker build layers can preserve values in image history.

For production, use a secrets manager such as AWS Secrets Manager, HashiCorp Vault, or Kubernetes Secrets backed by KMS.

---

### Step 5 - Postgres With Docker Compose

Create `docker-compose.yml`:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER:?required}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?required}
      POSTGRES_DB: ${POSTGRES_DB:?required}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  postgres_data:
```

Put local values in your `.env`:

```text
POSTGRES_USER=<local-user>
POSTGRES_PASSWORD=<local-password>
POSTGRES_DB=<local-db-name>
```

Start Postgres:

```bash
docker compose up postgres
```

#### Why A Volume

A container's filesystem is temporary. If the container is deleted, files inside it can disappear.

Postgres stores data at:

```text
/var/lib/postgresql/data
```

The named volume `postgres_data` keeps that data outside the container's disposable layer.

Important:

- `docker compose down` keeps the volume.
- `docker compose down -v` deletes the volume.

#### `ports` Vs `expose`

`ports` publishes a container port to your laptop.

```yaml
ports:
  - "5432:5432"
```

This means:

```text
localhost:5432 on your laptop -> postgres:5432 in the container
```

`expose` is mostly documentation and only helps other containers on the same Docker network.

#### Compose Networking

Docker Compose creates a private network for the services.

Each service gets a DNS name equal to its service name.

That means another container can reach Postgres using:

```text
postgres:5432
```

Inside a container, `localhost` means "this same container." It does not mean your laptop, and it does not mean the Postgres container.

#### Why `${VAR:?required}`

This syntax tells Compose:

```text
If this variable is missing, stop immediately.
```

That is safer than accidentally starting Postgres with empty credentials.

---

### Step 6 - Connect FastAPI To Postgres

Add:

```text
SQLAlchemy>=2.0,<2.1
psycopg2-binary>=2.9,<3.0
```

Create `app/db.py`:

```python
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

Then create your models and call `init_db()` during app startup.

#### What An ORM Is

ORM means Object-Relational Mapper.

It lets you work with database rows as Python objects.

Instead of writing:

```sql
INSERT INTO events (service, type) VALUES (...);
```

You write something like:

```python
event = Event(service="billing", type="crash")
db.add(event)
db.commit()
```

SQLAlchemy generates safe SQL under the hood.

Benefits:

- Less repetitive SQL.
- Safer parameterized queries.
- Easier model definitions.

Costs:

- You still need to understand SQL.
- Complex queries can be harder to reason about.

#### What A Session Is

A SQLAlchemy session is a unit of work.

It tracks objects you add, change, or delete. It also owns the transaction.

One request should get one session. That keeps each request isolated from the others.

#### `create_all()` Vs Alembic

`create_all()` creates missing tables. It is fine for local learning and fresh databases.

It is not enough for real schema changes.

Example: if you add a column later, `create_all()` will not safely migrate existing tables.

Production projects use Alembic:

- Each schema change becomes a migration file.
- Migrations can be reviewed.
- Migrations run in order.
- Rollbacks are possible when designed carefully.

---

### Step 7 - First Endpoint: `POST /events`

You create:

- `app/schemas.py` with `EventCreate` and `EventOut`.
- `app/routes/events.py` with the POST route.
- Router mounting in `main.py`.

#### What Pydantic Does

When a request body arrives, FastAPI gives the JSON to Pydantic.

Pydantic checks:

- Are required fields present?
- Are types correct?
- Are string lengths valid?
- Are enum or `Literal` values allowed?
- Are unknown fields rejected?

If validation fails, FastAPI returns `422`.

If validation succeeds, your route receives a clean Python object.

This is why route code can stay small. Bad input is rejected before your business logic runs.

#### Why `extra="forbid"`

`extra="forbid"` rejects fields you did not define.

This helps prevent mass assignment bugs.

Mass assignment means a client sends extra fields hoping your app accidentally saves them.

Example attack idea:

```json
{"service":"billing","type":"crash","is_admin":true}
```

If your schema forbids unknown fields, this is rejected immediately.

#### What `Depends(...)` Does

`Depends` means:

```text
Before calling this route, FastAPI should prepare this value.
```

Example:

```python
db: Session = Depends(get_db)
```

FastAPI calls `get_db()`, passes the DB session into your route, and runs cleanup afterward.

Dependencies are useful because they are:

- Reusable.
- Testable.
- Good for cleanup.
- Good for auth checks.

#### Why POST Returns `201`

`201 Created` means "a new resource was created."

That is more precise than `200 OK`.

Good APIs use status codes to communicate clearly.

---

### Step 8 - `GET /events` With Pagination

You add:

- `limit`
- `offset`
- optional `service` filter

#### Why Cap `limit`

Never let clients request unlimited data.

Bad:

```text
GET /events?limit=10000000
```

That could force your app to load and serialize a massive response.

Cap it, for example at `200`.

This protects memory, CPU, database load, and network bandwidth.

#### Offset Pagination

Offset pagination:

```sql
LIMIT 50 OFFSET 10000
```

It is simple and good for admin pages.

Problem: large offsets get slower because the database still has to walk past skipped rows.

#### Cursor Pagination

Cursor pagination:

```sql
WHERE created_at < '2026-05-01T12:00:00Z'
ORDER BY created_at DESC
LIMIT 50
```

The client says: "Give me records after the last one I saw."

This is better for event feeds and timelines.

Trade-off: you cannot easily jump to "page 47."

#### Why `ORDER BY created_at DESC` Needs An Index

Without an index, Postgres may read many rows and sort them.

With an index, it can jump straight to the newest rows and stop after the requested limit.

Use this to inspect real behavior:

```sql
EXPLAIN ANALYZE
SELECT *
FROM events
ORDER BY created_at DESC
LIMIT 50;
```

---

### Step 9 - Add Incidents

You mirror the events pattern:

- Model.
- Schema.
- Routes.
- Database access.

The important lesson is pattern recognition.

When two resources look similar, duplication is acceptable at first. After the third similar resource, consider extracting a repository or shared helper.

Do not abstract too early. Early abstraction often hides the actual shape of the problem.

Memory trick:

```text
First time: write it.
Second time: notice it.
Third time: abstract it.
```

---

### Step 10 - API-Key Authentication

You add a `require_api_key` dependency.

The route should only run if the client sends the correct key.

#### Why Use `hmac.compare_digest`

Do not compare secrets with normal string comparison.

Normal comparison can stop as soon as it finds a different character. That can leak tiny timing differences.

An attacker who sends many guesses may learn which prefixes are correct.

`hmac.compare_digest` compares in constant time, so matching and non-matching values take the same kind of path.

Simple version:

```text
Normal compare: may leak timing clues.
compare_digest: designed for secrets.
```

#### API Keys Vs JWTs

API key:

- Random opaque secret.
- Good for server-to-server calls.
- Simple to implement.
- Harder to revoke per user unless stored in a database.

JWT:

- Signed token with claims inside.
- Good for user auth and scoped access.
- Usually short-lived.
- Needs careful validation and revocation strategy.

For SignalOps, API keys are reasonable because this is machine-to-machine ingestion.

#### Where Secrets Should Live

For local development, use `.env`.

For production, use a secrets manager.

Never commit real keys, tokens, passwords, private keys, or certificates.

#### Key Rotation

Real systems need rotation.

A practical pattern:

1. Accept old and new key for a short window.
2. Update clients to use the new key.
3. Remove the old key.

Your current single-key setup is fine for learning, but production should support per-client keys and rotation.

---

### Step 11 - Structured JSON Logs

You add `structlog` and log events as JSON.

#### Unstructured Logs

```text
User 42 created event 9 from billing-api
```

Humans can read it, but machines need regex hacks.

#### Structured Logs

```json
{"event":"event_created","user_id":42,"event_id":9,"service":"billing-api","level":"info"}
```

Now a log system can search fields directly:

- `event = event_created`
- `service = billing-api`
- `level = error`

#### Log Levels

- `DEBUG`: detailed local debugging.
- `INFO`: normal useful events.
- `WARNING`: unexpected but not fatal.
- `ERROR`: something failed.
- `CRITICAL`: service-level emergency.

Production usually runs at `INFO`.

#### What Never To Log

Never log:

- Passwords.
- API keys.
- JWTs.
- Refresh tokens.
- Private keys.
- Full authorization headers.
- Sensitive personal data unless truly required and protected.

Logs travel widely. Treat logs as semi-public inside a company.

#### Request IDs

A request ID is one unique id attached to all logs for one request.

Example:

```text
X-Request-ID: 3f1b2...
```

When debugging, you search that id and see the whole request story.

This is a great future improvement for SignalOps.

---

### Step 12 - Prometheus Metrics

You expose metrics:

```python
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
```

Then visit:

```text
/metrics
```

Metrics are numbers over time.

#### Counter

A counter only goes up.

Example:

```text
http_requests_total 42
```

Good for:

- requests served
- errors seen
- jobs completed

#### Gauge

A gauge goes up and down.

Good for:

- current memory usage
- queue size
- active DB connections

#### Histogram

A histogram groups observations into buckets.

Good for:

- request duration
- payload sizes
- job runtimes

Histograms let you calculate percentiles like p95 and p99.

#### Pull-Based Scraping

Prometheus pulls metrics from your app.

Every few seconds, Prometheus requests:

```text
GET /metrics
```

The app does not push metrics by default.

#### p99 Latency

p99 means 99% of requests are faster than this value, and 1% are slower.

Why engineers care:

Averages can lie. Your average latency can look fine while a small group of users gets terrible performance.

Tail latency is where unhappy users live.

#### SLI, SLO, Error Budget

- **SLI**: the measurement, like successful request rate.
- **SLO**: the target, like 99.9% success over 28 days.
- **Error budget**: how much unreliability you can spend.

If the error budget is gone, stop risky releases and improve reliability.

---

### Step 13 - Dockerize The API

You write a Dockerfile, build an image, and run the API in a container.

#### Why Layer Order Matters

Put slow, rarely changing steps first.

```dockerfile
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app
```

This lets Docker reuse the dependency layer when only app code changes.

#### Why Run As Non-Root

Containers share the host kernel.

If an attacker gets code execution inside a container running as root, the blast radius is larger.

Running as a non-root user limits what the attacker can do.

Security rule:

```text
If the app does not need root, do not give it root.
```

#### Python Image Choices

- `python:3.12`: large, full Debian image.
- `python:3.12-slim`: smaller Debian image, good default for Python apps.
- `python:3.12-alpine`: very small, but can cause pain with Python packages that need compiled wheels.

For Python web apps, `slim` is often the practical choice.

#### Healthcheck

A Docker healthcheck runs a command periodically.

Exit code meaning:

- `0`: healthy.
- non-zero: unhealthy.

Orchestrators can use this to restart or avoid routing traffic to broken containers.

#### CMD Vs ENTRYPOINT

`CMD` is the default command. Easy to override.

`ENTRYPOINT` is the fixed executable. Arguments are appended to it.

Common simple choice:

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

### Step 14 - Wire API And Postgres In Compose

You add the `api` service to `docker-compose.yml`.

Now Compose runs:

- Postgres container.
- API container.
- Shared network.
- Shared environment configuration.

#### Why The API Uses `postgres:5432`

Inside the Compose network, the Postgres service name becomes a DNS name.

So the API container connects to:

```text
postgres:5432
```

Not:

```text
localhost:5432
```

Inside the API container, `localhost` means the API container itself.

#### Why `depends_on` Helps

Without `depends_on`, the API and Postgres can start at the same time.

Postgres may take a few seconds to become ready. If the API tries to connect too early, it can crash.

With a healthcheck and `condition: service_healthy`, Compose waits until Postgres is actually ready.

#### Restart Policies

- `no`: never restart.
- `on-failure`: restart only when the process exits with an error.
- `always`: restart even after manual stop.
- `unless-stopped`: restart unless you intentionally stopped it.

For local services, `unless-stopped` is often a good default.

---

### Step 15 - README And Smoke Test

Write a README a stranger can follow.

The test:

```text
Can someone clone the repo, follow the README, and get the app running?
```

If they get stuck, improve the README.

A smoke test is a quick "does the main thing work?" check.

Example flow:

1. Start containers.
2. Call the health endpoint.
3. Create an event.
4. List events.
5. Check logs or metrics.

Smoke tests do not prove everything is perfect. They prove the app is alive enough to continue.

---

## Part 3 - Interview Question Bank

Practice these as 30-second answers. Do not recite word-for-word. Use your own voice.

---

### A. Project Pitch

Question:

```text
Tell me about a project you built.
```

Answer:

```text
SignalOps is a small observability backend. Services can POST events and incidents to it through a REST API, and it stores them in Postgres. It uses FastAPI, Pydantic validation, SQLAlchemy, API-key auth, structured JSON logs, Prometheus metrics, and Docker Compose. I built it to understand the same production patterns behind tools like Datadog or PagerDuty, but at a smaller scale.
```

Good follow-ups:

- Most interesting part: input validation with Pydantic and `extra="forbid"`.
- What you would improve: Alembic migrations and tests from day one.
- What surprised you: FastAPI gives OpenAPI docs and validation errors almost for free.

---

### B. Request Path For `POST /events`

Tell it like a story:

1. The client sends an HTTP `POST` request.
2. Uvicorn receives the request on the socket.
3. Uvicorn passes it to FastAPI through ASGI.
4. FastAPI finds the matching route.
5. Auth dependency checks the API key.
6. DB dependency opens a SQLAlchemy session.
7. Pydantic validates the JSON body.
8. The handler creates an ORM object.
9. SQLAlchemy sends a parameterized `INSERT` to Postgres.
10. Postgres saves the row and returns the id.
11. FastAPI serializes the response.
12. Uvicorn sends the HTTP response back.
13. Cleanup runs and the DB session returns to the pool.
14. Logs and metrics record what happened.

Short version:

```text
Socket -> Uvicorn -> FastAPI -> dependencies -> Pydantic -> handler -> SQLAlchemy -> Postgres -> response -> logs/metrics
```

Practice this until it feels natural.

---

### C. FastAPI And Python

#### ASGI Vs WSGI

WSGI is older and synchronous. ASGI is newer and supports async, WebSockets, and long-lived connections.

FastAPI uses ASGI.

#### What `@app.get` Does

It registers a route:

```text
GET /path -> Python function
```

#### `Depends()` Vs Calling A Function

`Depends()` lets FastAPI manage the lifecycle.

That means:

- Resolve before the route runs.
- Reuse during the request when appropriate.
- Run cleanup after the route.
- Allow tests to override it.

#### Sync Vs Async

Sync code is simpler and fine for many APIs.

Async helps when one worker needs to handle many slow I/O operations at the same time.

For this project, sync SQLAlchemy is fine.

#### Middleware

Middleware wraps every request and response.

Use it for cross-cutting behavior:

- request IDs
- timing
- logging
- CORS
- security headers

---

### D. Pydantic

Pydantic validates data at the boundary.

It turns raw JSON into typed Python objects or returns a clear error.

Important ideas:

- `extra="forbid"` rejects unknown fields.
- `Literal[...]` restricts values to a known list.
- `from_attributes=True` lets response models read from ORM objects.
- Pydantic v2 is faster and uses `model_config` instead of the old inner `Config` class.

Interview line:

```text
Pydantic keeps bad input out of my business logic.
```

---

### E. SQLAlchemy And Postgres

#### ORM Vs Raw SQL

ORM:

- Less boilerplate.
- Safer defaults.
- Easier CRUD.

Raw SQL:

- More control.
- Better for complex analytics.
- Easier to tune exactly.

You should know both at a basic level.

#### Connection Pool

The pool keeps database connections ready.

If all connections are busy, new requests wait. If they wait too long, you get a timeout.

#### Transactions

Each request should have its own transaction.

If the request fails before commit, the database should not save partial work.

#### Concurrent POSTs

Multiple clients can POST at the same time.

Each request gets its own session and transaction. Postgres safely handles concurrent inserts.

Race conditions usually appear with read-then-write logic, like:

```text
Check if username exists -> insert username
```

Fix that with unique constraints and duplicate-key handling.

#### Idempotency

Idempotency prevents duplicate work during retries.

Pattern:

```text
Client sends Idempotency-Key.
Server stores the key and response.
Repeated request returns the same response.
```

Useful for payments, event ingestion, and job creation.

#### `EXPLAIN ANALYZE`

`EXPLAIN ANALYZE` makes Postgres show how it ran a query and how long each step took.

It is the database telling you its thought process.

---

### F. Security

#### SQL Injection

SQL injection happens when user input is treated as SQL code.

SQLAlchemy bind parameters prevent this by sending SQL and values separately.

Bad idea:

```python
query = f"SELECT * FROM events WHERE service = '{service}'"
```

Good idea:

```python
query = select(Event).where(Event.service == service)
```

#### Timing Attacks

Use `hmac.compare_digest` for secret comparison.

It avoids leaking how many characters matched.

#### Secrets

Development:

- `.env` is okay.
- Do not commit it.
- Use placeholder examples in docs.

Production:

- Use a secrets manager.
- Rotate secrets.
- Audit access.

#### Single Shared API Key Problems

A single shared key is simple, but limited.

Problems:

- Cannot revoke one client.
- Cannot tell which client made a request.
- Rotation affects everyone.

Better production design:

- One key per client.
- Store only hashed keys.
- Add scopes.
- Support revocation.

#### Non-Root Containers

Running as non-root reduces damage if the app is compromised.

#### Rate Limiting

Rate limiting protects the service from runaway clients or abuse.

Return:

```text
429 Too Many Requests
```

Often include:

```text
Retry-After: <seconds>
```

#### HTTPS

Use HTTPS in production.

Usually TLS terminates at an ingress, load balancer, or reverse proxy. The app should still be written as if traffic and credentials are sensitive.

---

### G. Logging And Observability

Observability answers:

```text
What is the system doing, and why?
```

The three pillars:

- **Logs**: events that happened.
- **Metrics**: numbers over time.
- **Traces**: the path of one request across services.

#### JSON Log Example

```json
{"event":"event_created","id":1,"service":"billing-api","severity":"error","level":"info","timestamp":"2026-05-27T09:00:00Z"}
```

#### Metrics Example

- Counter: requests served.
- Gauge: current active DB connections.
- Histogram: request duration.

#### Tracing

Tracing gives each request a trace id.

As the request moves through services, each service adds spans.

Tools like Jaeger or Tempo reconstruct the full tree.

#### Alert Example

Alert when the 5xx rate is too high:

```promql
rate(http_requests_total{status=~"5.."}[5m])
/
rate(http_requests_total[5m])
> 0.01
```

Plain English:

```text
More than 1% of requests are failing for 5 minutes.
```

---

### H. Docker And Compose

#### What `docker compose up` Does

Compose:

1. Reads the compose file.
2. Builds images if needed.
3. Creates a private network.
4. Creates volumes.
5. Starts services in dependency order.
6. Streams logs.

#### DNS In Compose

Service names become hostnames.

So the API container can use:

```text
postgres
```

to reach the Postgres container.

#### Volumes

Volumes persist data outside the container.

Remember:

```text
down = containers gone, volumes kept
down -v = containers gone, volumes deleted
```

---

### I. Testing And CI

#### Unit Tests

Test one small function in isolation.

Fast, focused, usually with mocks.

#### Integration Tests

Test multiple pieces together.

Example: API plus real database.

#### End-To-End Tests

Test the deployed system like a user or client would.

Slower, but closest to reality.

#### FastAPI TestClient

Example shape:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

response = client.post(
    "/api/v1/events",
    json={"service": "billing-api", "type": "crash"},
    headers={"X-API-Key": "<test-api-key>"},
)
```

#### Fixtures

Pytest fixtures prepare test state.

Examples:

- Create a test database.
- Insert sample rows.
- Provide a test API key.
- Clean up after each test.

#### What CI Catches

CI catches problems your laptop may hide:

- Missing dependencies.
- Tests failing on a clean install.
- Formatting or lint regressions.
- Code that only works because of local state.

---

### J. Curveball Questions

#### "The API Is 10x Slower. What Do You Do?"

Answer path:

1. Check p95 and p99 latency.
2. Find which endpoint is slow.
3. Check DB CPU and connection pool.
4. Look for repeated retries in logs.
5. Run `EXPLAIN ANALYZE` on slow queries.
6. Add an index, reduce payload size, cache, or tune pool settings depending on evidence.

#### "Users See Duplicate Events."

Likely cause: client retries without idempotency.

Fix:

- Add `Idempotency-Key`.
- Store processed keys with TTL.
- Return the original response for repeated keys.

#### "Postgres Is Down."

Current simple behavior: requests fail.

Better behavior:

- Return `503 Service Unavailable`.
- Include `Retry-After`.
- Consider queueing writes in Redis or Kafka if the business requires it.

#### "The Docker Volume Was Deleted."

Restore from backup.

If there is no backup, the data is gone.

Lesson:

```text
No backup = no recovery.
```

#### "How Would You Add Multi-Tenancy?"

Add `tenant_id` everywhere:

- API keys belong to tenants.
- Every table has `tenant_id`.
- Every query filters by tenant.
- Authorization enforces tenant boundaries.

Never trust the client to choose the tenant freely.

---

## Part 4 - Final Exam: Rebuild Without Notes

Do this when you want to prove you own the project:

1. Move the current project somewhere safe or start in a fresh folder.
2. Close this guide.
3. Rebuild from a blank terminal.
4. If stuck for more than 10 minutes, peek once, write a note, and continue.
5. End state: `docker compose up` works and your main `curl` commands return correct responses.

Do it twice.

The first rebuild teaches you where the gaps are. The second rebuild makes it yours.

---

## Part 5 - What To Add Next

For each improvement, be able to say:

```text
I would add X because Y. I have not added it yet because Z.
```

Good next additions:

- **Alembic**: versioned database migrations.
- **pytest + TestClient**: automated regression tests.
- **GitHub Actions CI**: prove the project works on a clean machine.
- **Redis + background workers**: offload slow tasks.
- **OpenTelemetry traces**: see request paths across services.
- **Grafana dashboards**: visualize Prometheus metrics.
- **Alerts**: page when SLOs burn too fast.
- **Kubernetes or k3s**: learn orchestration after Compose.
- **Per-client API keys**: revocable, scoped auth.
- **Rate limiting**: protect public endpoints.
- **JWT or sessions**: human user authentication.

---

## Part 6 - Daily Habit

Spend 15 minutes per day.

1. Pick one question from Part 3.
2. Set a 2-minute timer.
3. Answer out loud.
4. Compare with the guide.
5. If you struggled, read the matching code and write a 3-sentence explanation in your own words.

Five questions a week for four weeks is 20 answers you can give confidently.

Final mindset:

```text
Build it.
Break it.
Rebuild it.
Explain it simply.
```

That is how you turn a project into interview confidence.
