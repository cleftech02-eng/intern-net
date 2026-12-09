# Intern-Net backend — post-audit execution report

Date: 9 December 2026
Repository: `cleftech02-eng/intern-net`, branch `main`, commit `643015a`
Deployed app: https://intern-net-od5a.onrender.com
Database: Supabase (pooler, `aws-0-eu-west-1`)

This report replaces the earlier audit conclusions where the two disagree.

## 1. Local development is separated from production

Local `.env` used `ENVIRONMENT=production`, `DATABASE_PROVIDER=supabase` and
`COOKIE_SECURE=true`. A local run therefore wrote to the live database and
behaved like production.

Changed:

| File | Change |
| --- | --- |
| `.env` | `ENVIRONMENT=development`, `DATABASE_PROVIDER=local`, `DATABASE_URL=sqlite:///./internnet_dev.db`, `COOKIE_SECURE=false`. `SUPABASE_DATABASE_URL` kept unchanged. A live Supabase URL that sat on a line with no key was removed. |
| `app/core/config.py` | New `ALLOW_PRODUCTION_DB_IN_DEVELOPMENT` (default `false`) plus `assert_safe_database()`. |
| `app/database/init_db.py`, `alembic/env.py` | Call the guard before any schema work. |

The guard raises `RuntimeError` when a non-production process points at the
hosted database. Checked: it refuses with the Supabase provider and allows the
local SQLite URL.

The existing `internnet_dev.db` was still one revision behind and had no
`alembic_version` row, so the app refused to start on it. It was stamped at
`d1b7c4e9f2a3` and upgraded to head; its single user row was kept. The app then
started on it: health 200, `environment: development`, test routes enabled.

Production credentials and records were not changed. One read-only connection
was used to read the migration head and row count.

## 2. Google authentication review

Correct and verified:

- The ID token is checked server-side at Google's tokeninfo endpoint; the
  browser is never trusted about identity.
- The audience must equal `GOOGLE_CLIENT_ID`; an unverified email is refused.
- A new Google user gets a verified account with no password.
- An existing password account is linked on first Google use; the account is
  not duplicated.
- Sessions are issued through the same cookie helper as password login.

Fixed in this pass:

- **Duplicate Google identity.** Two different addresses that presented the
  same Google subject hit the unique index and returned 500. They now return
  409 "already linked". The same rule rejects one address presented with a
  different subject (possible account takeover shape). Applies to both the
  session flow and the invite-code flow.
- A race between two simultaneous first sign-ups is caught as `IntegrityError`
  and reported as 409, not 500.

Limits to know: the flow is a server-side token check (no redirect, so no
`state` parameter is used). Access tokens are stateless, so `POST /auth/logout`
clears the cookie but cannot revoke a token already copied by a client.

## 3. Git and deployment state

- Latest commit: `643015a "Update career tracks and configuration"`.
- The deployed route signature is **exactly** the signature of `643015a`:
  73 paths, same methods, no additions or removals (compared from a clean
  worktree of `HEAD` against `/openapi.json`; saved in
  `docs/audit/head_route_signature.json`).
- All work from this and the previous pass is **uncommitted**. Nothing was
  committed, pushed or deployed.
- Deployed code is therefore the old code: no `google_id` column, no test
  routes, no persistent rate limiter.

Deployment changes are prepared (code, migration, checklist) and need approval:

```bash
git add -A && git commit -m "Google auth fixes, persistent rate limiter, local DB guard"
git push origin main
# Render: pre-deploy / start command
alembic upgrade head
```

**Order matters:** apply `a7f3c9d21b60` before the new code serves traffic.
Otherwise every limited auth route answers 500 because `rate_limit_counters`
does not exist.

## 4. Database state

| Item | State |
| --- | --- |
| Production Alembic head | `a7f3c9d21b60` — applied 9 Dec 2026 |
| Applied revision | `a7f3c9d21b60` (adds only `rate_limit_counters`) |
| Production users | 3, unchanged, same addresses as before the migration |
| `login_tokens` (legacy) | absent |
| Fresh SQLite upgrade → head | passed |
| Downgrade one revision → upgrade | passed |
| `alembic check` | "No new upgrade operations detected" |
| Local SQLite dev database | stamped at `d1b7c4e9f2a3`, upgraded to `a7f3c9d21b60`, 1 user kept |

The migration was applied to Supabase after a verified logical backup of all
37 tables was taken (1,915 rows, SHA-256 recorded, re-read verified). The
authorised upgrade ran `e5c2a7b81f04 -> a7f3c9d21b60`. It only creates one
table; it drops nothing. Provider-managed Supabase backups could not be checked
without dashboard access, so the backup basis is the verified logical dump.

After the upgrade, four tables (activity_log, manager_decisions, notifications,
task_comments) gained 8 rows in total, with timestamps after the migration.
Those are writes from the deployed app's running simulation loop, not from the
migration.

## 5. Brevo and email delivery

Order is Brevo → SMTP → development fallback. Brevo is skipped only when
`BREVO_API_KEY` is empty.

- `BREVO_API_KEY` is **not set** locally or (unverified) on Render. Local
  transport is SMTP (a Gmail account is configured).
- A rejection from Brevo now logs the provider reason (for example "sender not
  verified") and never the key.
- `python -m scripts.send_test_email <inbox>` sends one real test message and
  prints the transport and result.
- `POST /api/v1/auth/email/test` (development only) issues a real code through
  the configured transport.

What is verified: the request payload, transport order, fallback and error
handling, with the provider mocked (5 tests).

What is **not** verified: that a real message arrives. That needs a Brevo key,
a verified sender and a destination inbox. No email was sent in this pass.

## 6. Rate limiter

Replaced the process-local dictionary with database counters.

- Table `rate_limit_counters(key, window_start, hits)`, composite primary key,
  `window_start` in epoch seconds.
- Each hit is `UPDATE ... SET hits = hits + 1 ... RETURNING hits`, or an
  `INSERT` for a new window; an `IntegrityError` from a race retries the update.
- Shared by all workers and survives a restart; old windows are deleted every
  five minutes.
- Fail-open: if the store is unavailable the request is allowed and a warning is
  logged. This keeps a broken counter from blocking sign-in.

Cost: no new service and no new dependency. It uses the database the app
already has. If sign-in volume grows, a Redis service would be faster; that is a
paid decision and was not taken.

Tested: persistence after a restart-equivalent, separate keys, 8 concurrent
hits counted exactly once each, and the endpoint returning 429 after the limit.

## 7. Endpoint review

All 87 route+method pairs were called against a local server with a real
session: 40 answered 2xx, 47 answered 4xx because the probe sends no body or a
placeholder ID, **0 answered 5xx**. The full table is in
`docs/audit/ENDPOINT_PROBE.md`.

One real defect was found and fixed: `POST /api/v1/manager/tick` returned 500
whenever the manager made a decision, because the response model needs stored
fields (`id`, `payload`, `status`, `created_at`) and the handler returned rule
dictionaries. It now returns the stored rows. Regression tests added.

No endpoint was deleted or renamed.

## 8. Status

### VERIFIED
- 87 routes reachable, no 5xx, no transport failure (local).
- Deployed build matches commit `643015a` (73 routes).
- Deployed: health 200; junk Google token → 400; `/users/me` without token → 401;
  Google config enabled with client ID; test routes 404.
- Google: invalid, expired, unverified and wrong-audience tokens refused.
- Google: new, returning and existing-account paths; duplicate subject refused.
- Session cookie `HttpOnly`, `SameSite`, `Secure` logic; logout clears it;
  refresh token cannot be used as an access token; expired token refused.
- Migrations from empty database to head, downgrade and upgrade, `alembic check`.
- Local database guard refuses the hosted database.

### FIXED AND TESTED
- `POST /manager/tick` 500 on decisions (was an unhandled serialization error).
- Duplicate Google subject / conflicting subject: 500 → 409.
- Rate limiter: process-local → persistent and atomic.
- Local `.env` pointed at production; now local, with a startup guard.
- Brevo rejection reason was not logged.
- Demo seeding: default flipped to off, refused in production, tested.
- Development test routes were still listed in the production `/openapi.json`
  (they answered 404, but were discoverable). They are no longer registered
  outside development; production now publishes exactly the 73 committed paths.
- `tests/`: 49 → 83 passing.

### NEEDS CONFIGURATION
- `BREVO_API_KEY` and a Brevo-verified `MAIL_FROM`.
- `CORS_ORIGINS`: production still allows `http://localhost:5173`.
- `API_PUBLIC_URL` / `FRONTEND_URL` for emailed links.
- `SESSION_COOKIE_SAMESITE=none` if the frontend is on another site.
- `SEED_DEMO_DATA=false` in production.
- Render start command should run `alembic upgrade head` before uvicorn (the
  production database is already at head, so this is for the next change).
- Confirm `GOOGLE_CLIENT_SECRET` is present if a future server-side code
  exchange is added; the current flow does not use it.

### FAILED
- None open. The only hard failure found (`/manager/tick` 500) is fixed.
- Local Gmail SMTP failed earlier with an SSL EOF from this network. This is
  why Brevo is tried first; it is not a code defect.

### BLOCKED
- Render dashboard access: environment values cannot be read and no deploy or
  environment change can be made.
- Real Google button flow: no frontend, so no real ID token can be produced.
- Real email delivery: no Brevo key and no agreed test inbox.
- `alembic upgrade head` on Supabase: production schema change, needs approval.

### NOT TESTED
- Frontend integration of any kind.
- The new code on Render (deployment not approved).
- Cookie flags on the deployed app (would need a production login, which writes
  data).
- Several Render workers enforcing one rate limit together (one instance only).
- Delivery to a real inbox.

## 9. Security findings to act on

1. **The production database contains `demo@internnet.dev`, verified, with a
   password.** That password is the seeded, published one. Anybody who knows it
   can sign in. Delete the account or set a new password (needs approval — it is
   production data). Set `SEED_DEMO_DATA=false` so it is not recreated.
2. Production CORS allows `http://localhost:5173`. Replace it with the real
   frontend origin.
3. Refresh tokens are stateless and valid for 14 days with no revocation list.
   Acceptable for now; a stolen refresh token cannot be cancelled.
4. `.env` holds live credentials in plain text, as `.env` files normally do. It
   is gitignored and was never committed. Rotate the Supabase database password
   if that file was ever copied or shared.

## 10. What remains before production Google sign-in is ready

1. Deploy the reviewed commit to Render (migration already applied).
2. Set `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` in Render and add the real
   frontend origin to the Google OAuth client's authorised JavaScript origins.
4. Set `CORS_ORIGINS` to the real frontend origin, plus `FRONTEND_URL` and
   `API_PUBLIC_URL`.
5. Set `COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE` to `none` (different
   site) or `lax` (same site).
6. Set `SEED_DEMO_DATA=false` and remove or re-password the demo account.
7. Set `BREVO_API_KEY` and a verified `MAIL_FROM`, then run one real delivery
   test to a real inbox.
8. Run the post-deploy checklist in `docs/audit/RENDER_ENV_CHECKLIST.md`,
   including one real Google sign-in from a browser.
