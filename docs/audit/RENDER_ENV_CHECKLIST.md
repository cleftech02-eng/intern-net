# Render environment checklist

Service: `intern-net-od5a` — https://intern-net-od5a.onrender.com
Database: Supabase (pooler, `aws-0-eu-west-1`)

Values below are names only. Never paste a secret into this file or a ticket.
The Render dashboard can read them; the backend cannot.

## 1. Values that must be present

| Variable | Required value | Purpose | How to check |
| --- | --- | --- | --- |
| `ENVIRONMENT` | `production` | Turns off the test routes and the development email fallback. | `GET /api/health` returns `"environment":"production"` (verified). |
| `DATABASE_PROVIDER` | `supabase` | Selects the hosted database. | App boots and `/api/health` answers. |
| `SUPABASE_DATABASE_URL` | Supabase pooler URL (`...pooler.supabase.com:5432/postgres`) | Primary database. | `alembic current` prints the head revision. |
| `DATABASE_SSL` | `true` | Supabase needs TLS. | Boot fails without it. |
| `JWT_SECRET` | Long random string, at least 32 bytes | Signs every access and refresh token. Changing it signs everybody out. | Tokens issued before a change stop working. |
| `CORS_ORIGINS` | The real frontend origin, e.g. `https://app.example.com` | Browser access. **Production currently echoes `http://localhost:5173`**, which is a development leftover. | `OPTIONS /api/v1/auth/login` with `Origin:` returns that origin. |
| `CORS_ORIGIN_REGEX` | Optional, e.g. `^https://([a-z0-9-]+\.)*vercel\.app$` | Hosted previews only. Leave empty when not needed. | Preflight answers for a preview origin. |
| `FRONTEND_URL` | Public frontend base URL | Links the API builds for the frontend. | Not exposed by any endpoint; check the dashboard. |
| `API_PUBLIC_URL` | `https://intern-net-od5a.onrender.com` | Origin used inside emailed invitation and reset links. | Open an invitation email; the link must reach Render, not `127.0.0.1`. |
| `COOKIE_SECURE` | `true` | The session cookie must only travel over HTTPS. | `Set-Cookie` contains `Secure`. |
| `SESSION_COOKIE_SAMESITE` | `none` if the frontend is on a **different site** than the API, else `lax` | Cross-site cookie delivery. `none` forces `Secure`. | `Set-Cookie` contains `SameSite=none`. |
| `SESSION_COOKIE_NAME` | `internnet_session` (default) | Cookie name the frontend must expect. | `Set-Cookie` name. |
| `SEED_DEMO_DATA` | **`false`** | `true` seeds a demo account with a published password. The production database already contains `demo@internnet.dev`. | Read-only query on `users`, or delete the account. |
| `TEST_ENDPOINTS` | `false` | Production does not register the test routes at all. | `/openapi.json` has 73 paths and no `test-session` route. |

## 2. Google sign-in

| Variable | Required value | Purpose |
| --- | --- | --- |
| `GOOGLE_CLIENT_ID` | `1074791529027-...apps.googleusercontent.com` | Audience check and the public `/auth/google/config` answer. Present today. |
| `GOOGLE_CLIENT_SECRET` | The matching secret | **Not used by the current token flow.** Keep it only if a future server-side code exchange needs it. |
| `GOOGLE_TOKENINFO_URL` | `https://oauth2.googleapis.com/tokeninfo` (default) | The verification call. |

In the Google Cloud console, the OAuth client must list the frontend origin
under **Authorised JavaScript origins**. An origin that is not listed makes the
browser refuse to show the button, before the API is reached.

`/auth/google/config` returns `enabled` plus the client ID. It does not expose a
secret (verified on the deployed app).

## 3. Brevo email

| Variable | Required value | Purpose |
| --- | --- | --- |
| `BREVO_API_KEY` | Brevo API key (`xkeysib-...`) | **Not set today.** Without it the API falls back to SMTP. |
| `MAIL_FROM` | An address verified in Brevo, e.g. `no-reply@internnet.dev` | Brevo rejects an unverified sender with 400. |
| `BREVO_URL` | `https://api.brevo.com/v3/smtp/email` (default) | Endpoint. |
| `SMTP_*` | Optional fallback | Gmail app password. Render may block outbound SMTP ports, so Brevo is tried first. |

Brevo is used only when `BREVO_API_KEY` is set. A send counts as delivered when
Brevo answers with a 2xx status; the final inbox delivery is confirmed in the
Brevo dashboard, not by the API.

## 4. Deployment start command

Render runs the start command on every deploy. The schema change in this pass
must be applied **before** the new code serves traffic:

```
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Current start command is not stored in the repository (no `render.yaml`), so it
must be checked in the Render dashboard. Without `alembic upgrade head` the new
rate-limit table is missing and every limited auth route answers 500.

## 5. Checklist to run after a deploy

1. `GET /api/health` → `{"status":"ok"}`.
2. `/openapi.json` has 73 paths; no `auth/google/test-session` route.
3. `GET /api/v1/auth/google/config` → `enabled: true`, `test_endpoints_enabled: false`.
4. `POST /api/v1/auth/google/session` with a junk token → 400, not 500.
5. `GET /api/v1/users/me` without a token → 401.
6. `alembic current` → `a7f3c9d21b60 (head)`.
7. Sign in with a real Google account and confirm `Set-Cookie` has `Secure`
   and the expected `SameSite`.
8. `python -m scripts.send_test_email <inbox>` against the deployed settings and
   confirm the message arrives.
