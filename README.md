# intern-net

FastAPI backend for Intern-Net.

## Local development database

Local work must never write to the hosted Supabase database. `.env` therefore
uses a local provider:

```
ENVIRONMENT=development
DATABASE_PROVIDER=local
DATABASE_URL=sqlite:///./internnet_dev.db
COOKIE_SECURE=false
SUPABASE_DATABASE_URL=<hosted URL, kept for explicit use only>
```

`init_db()` and Alembic refuse to start when `ENVIRONMENT` is not `production`
and the active database is the hosted one. The override is deliberate and loud:

```bash
ALLOW_PRODUCTION_DB_IN_DEVELOPMENT=true   # only for a read-only look
```

To use a local PostgreSQL instead of SQLite, point `DATABASE_URL` at it, e.g.
`postgresql://postgres:postgres@localhost:5432/internnet`.

### Demo data

`SEED_DEMO_DATA` is `false` by default and is ignored when
`ENVIRONMENT=production`, so a production start can never create the demo
account. To explore the workplace locally, set `SEED_DEMO_DATA=true` in `.env`
and start the API. The demo account uses a published password: never enable it
on a public deployment, and delete the account if one already exists there.

## Database migrations

Alembic owns the schema (`alembic/versions`); the models in `app/models` are the
source of truth. Current head: `a7f3c9d21b60`.

```bash
alembic upgrade head     # apply every migration
alembic current          # show the applied revision
alembic downgrade -1     # roll one revision back
```

### Existing databases

`init_db()` runs `Base.metadata.create_all()` at startup, so databases created
that way (this includes the deployed one) have all their tables but no
`alembic_version` row. Running `alembic upgrade head` against them fails with
`table "..." already exists`. Stamp such a database once, then migrate:

```bash
alembic stamp head
alembic upgrade head
```

`create_all()` only ever creates missing tables: it never adds a column or an
index to an existing one. Every schema change after that point needs both a
migration and either a manual `alembic upgrade head` on the deployed database or
an `alembic upgrade head` step in the deployment start command.

## Testing Google sign-in and email without a frontend

`TEST_ENDPOINTS=true` (the default) exposes four development-only routes; all
of them answer 404 when `ENVIRONMENT=production`.

```bash
# Google claims -> account + session, exactly like POST /auth/google/session
POST /api/v1/auth/google/test-session  {"email": "you@example.com", "full_name": "You"}

# Google claims + invite code -> emailed code, exactly like POST /auth/google
POST /api/v1/auth/google/test-signup   {"email": "you@example.com", "track": "frontend", "invite_code": "DILP123"}

# which transport would send mail, and a real send attempt
GET  /api/v1/auth/email/config
POST /api/v1/auth/email/test           {"email": "you@example.com"}
```

Brevo is tried first whenever `BREVO_API_KEY` is set, then SMTP; with neither,
development returns the code in the response instead of sending it.

### Checking the schema

`alembic check` reports the difference between the database and the models; it
should print "No new upgrade operations detected" on a database at head.

## Rate limiting

Sensitive auth routes allow 12 requests per minute per client and route. The
counters live in `rate_limit_counters`, so the limit is shared by every worker
and survives a restart. Each hit is one atomic `UPDATE ... SET hits = hits + 1`.

If the counter store is unavailable the request is allowed and a warning is
logged, so a rate limiter can never block a sign-in on its own.

## Audit scripts

```bash
python -m scripts.probe_api --base-url http://127.0.0.1:8000 --output probe.md
python -m scripts.send_test_email you@example.com   # real send, prints the result
```

`probe_api` calls every route in `/openapi.json` with an empty body and reports
its status; any 5xx is a defect.

## Test suite

`python -m pytest -q` covers registration, login, lockout, invitations, Google
scenarios, session cookies, the rate limiter and email delivery (with the
provider mocked). It uses a temporary SQLite database and sends no email.
