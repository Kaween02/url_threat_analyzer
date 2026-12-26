# URL Threat Analyzer

A full-stack URL checker built with Next.js App Router, React, TypeScript,
FastAPI, SQLAlchemy, and PostgreSQL (or SQLite for local development).

## Features

- Responsive navy-and-white dashboard
- Login and signup screens
- JWT-based API authentication
- Per-user private scan history with pagination, delete, and clear actions
- Per-user scan statistics
- URL analysis endpoint with explainable prototype heuristics
- Rate limiting on signup, login, and scan endpoints
- Health check that also verifies the database
- Docker Compose for PostgreSQL, the API, and the frontend

> **Security note:** The analyzer is a prototype heuristic. It is not a trained
> model and not an integration with a reputation provider. A “Safe” result means
> that no heuristic matched; it does not guarantee safety. Do not use this
> prototype as a production phishing blocker without independent evaluation,
> provider integrations, monitoring, and a security review.

## Requirements

- Docker Desktop, or Node.js 20+ / npm, Python 3.11+, and optionally PostgreSQL 15+

## Run with Docker

1. Copy `.env.example` to `.env`.
2. Change `JWT_SECRET` to a long random value.
3. From this folder run:

   ```bash
   docker compose up --build
   ```

4. Open http://localhost:3000

The API is at http://localhost:8000 and interactive docs at http://localhost:8000/docs.

`NEXT_PUBLIC_API_URL` is built into the frontend image. If you change it, rebuild
the frontend image with `docker compose build frontend`.

## Run locally without Docker

### API

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

By default the API uses `backend/local.db` (SQLite). To use PostgreSQL, set
`DATABASE_URL` in your environment or in `.env`:

```bash
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/url_threat_analyzer
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `frontend/.env.local`.
See `frontend/.env.local.example`.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

The tests use a temporary SQLite database and cover the analyzer rules, auth,
scan lifecycle, statistics, pagination, and validation errors.

## API routes

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/scans`
- `GET /api/scans?limit=20&offset=0`
- `GET /api/scans/stats`
- `DELETE /api/scans/{scan_id}`
- `DELETE /api/scans` (clear the current user's history only)
- `GET /health`

All scan and history routes require a bearer token. Database queries are scoped
to the authenticated user's ID.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | SQLite locally, Postgres in Docker | Database connection |
| `JWT_SECRET` | dev placeholder | Token signing key; required in production |
| `JWT_EXPIRE_MINUTES` | `60` | Access-token lifetime |
| `ENVIRONMENT` | `development` | Set `production` to enforce secrets |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins |
| `RATE_LIMIT_ENABLED` | `true` | Enable the in-process rate limiter |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API URL used by the browser |

Rate limits are 10 requests per minute per IP for signup and login, and 60 per
minute for scans. The limiter runs in one process; for multiple workers or
hosts, move the counters to Redis or the reverse proxy.

## Before production

- Use HTTPS and a managed secret store.
- Add email verification, password reset, and account lockout.
- Move rate limiting to a shared store when running more than one worker.
- Add an audit log and monitoring.
- Add a reputable URL threat-intelligence provider and/or a trained classifier.
- If you fetch target pages, add SSRF protections (block private and reserved
  IPs, revalidate redirects, cap time and bytes, isolate workers).
- Configure CORS to the exact deployed frontend origin.
- Add database migrations (for example Alembic) before the schema changes.
- Replace the placeholder analyzer with a tested, calibrated model.

## Limitations

- The analyzer is a URL-only heuristic.
- There is no email verification or password reset.
- Tokens are stored in `localStorage` and last 60 minutes by default.
- Schema changes currently use `create_all`, not migrations.
