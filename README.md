# Sales & Inventory Management System

React (Vite) + FastAPI (Python) + MySQL. Products, customers, sales orders with
stock validation, a manager-approval workflow for large orders, email notifications
(Gmail via Apps Script webhook, or Gmail SMTP), inventory ledger, and a dashboard.

## Approval flow

```
Sales user creates order
  ├─ total ≤ APPROVAL_THRESHOLD (default ₹10,000, env-configurable)
  │    → CONFIRMED · stock deducted + ledger row, same DB transaction
  └─ total > threshold
       → PENDING_APPROVAL · stock NOT deducted · email to every manager
Manager approves → stock re-validated under SELECT … FOR UPDATE → deducted → CONFIRMED → email creator
Manager rejects  → REJECTED + reason → email creator
Creator/manager cancels → CANCELLED (confirmed orders restock, via ledger reversal)
```

## Run locally (quick demo, no MySQL needed)

```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000            # SQLite fallback when DATABASE_URL unset; seeds demo data
cd ../frontend && npm install && npm run dev   # http://localhost:5173
```

Demo logins (seeded on first boot): `manager@bookexpert.com / Manager@123`,
`sales@bookexpert.com / Sales@123`. Try as sales: one book = confirmed instantly;
10 × The Pragmatic Programmer (₹24,990) = pending → manager gets email → Approvals page.

## Online MySQL (for hosting) — edit one line

Copy `backend/.env.example` → `backend/.env` and set your hosted MySQL URL
(Aiven / Railway / Render / Clever Cloud …):

```env
DATABASE_URL=mysql+pymysql://USER:PASSWORD@HOST:PORT/DATABASE?ssl-mode=REQUIRED
```

Tables are created automatically on boot (`Base.metadata.create_all`); `backend/schema.sql`
is the equivalent DDL if you prefer creating them yourself. Or run everything locally:

```bash
docker compose up          # MySQL 8 (schema.sql auto-applied) + backend on :8000
```

## Email — Gmail Apps Script (same pattern as per/hrms)

`backend/app/email_provider.py` mirrors the hrms provider pattern exactly:
`preview` (dev, prints to terminal) · `webhook` (Apps Script) · `smtp` (Gmail App Password) ·
`console`/`noop`. Production boot refuses dev-only providers.

**DB outbox queue:** emails are not sent inline. Business code inserts a `PENDING` row into
`email_logs` *in the same transaction as the order* (transactional outbox — mail can never be
lost between commit and send). A background thread (`app/email_worker.py`, polls every
`EMAIL_POLL_SECONDS`) sends due rows, retries failures with exponential backoff
(`EMAIL_RETRY_BASE_SECONDS` × 2^(attempt−1)) up to `EMAIL_MAX_ATTEMPTS`, then marks `FAILED`.
The body is stored only while `PENDING` and nulled on `SENT`/`FAILED`, so the permanent log
stays metadata-only. Managers can force a drain via `POST /api/v1/email-logs/flush`.

To host with Gmail script:

1. Go to https://script.google.com → new project → **delete all old code** → paste all of
   `backend/scripts/gmail-webhook.gs` (it uses `SIMS_WEBHOOK_SECRET`).
2. Set the same long random secret in the `.gs` file and run `setupSecret()` once.
3. Deploy → New deployment → Web app → Execute as: **Me**, Access: **Anyone** → copy the `/exec` URL.
4. In `backend/.env` (or your host's env dashboard):
   ```env
   ENVIRONMENT=production
   EMAIL_PROVIDER=webhook
   MAIL_WEBHOOK_URL=https://script.google.com/macros/s/<id>/exec
   MAIL_WEBHOOK_SECRET=<same secret as the .gs file>
   APP_BASE_URL=https://<your-frontend-url>
   ```
   The backend POSTs `{secret,to,subject,text,template}` and requires `{ok:true}`.
   Mail is sent from the Gmail account that owns the script (Apps Script daily quota applies).
   Alternative: `EMAIL_PROVIDER=smtp` with `SMTP_HOST=smtp.gmail.com`, port 587, and a
   Gmail App Password in `SMTP_PASS` — no script needed.

## Host on Render (backend + frontend, DB stays on TiDB, mail on Apps Script)

`render.yaml` is a ready Blueprint (backend Docker web service + frontend static site):

1. Push this repo to GitHub, then render.com → **New → Blueprint** → select repo → Apply.
2. When prompted (values are `sync:false` in `render.yaml`), set: `DATABASE_URL` (copy from `backend/.env`),
   `SECRET_KEY` (long random), `MAIL_WEBHOOK_URL`, `MAIL_WEBHOOK_SECRET`. `ENVIRONMENT=production` +
   `EMAIL_PROVIDER=webhook` are preset — production refuses the dev `preview` mail provider.
3. After first deploy, set backend `CORS_ORIGINS` + `APP_BASE_URL` to the frontend URL
   (`https://sims-frontend.onrender.com`) and frontend `VITE_API_URL` to
   `https://sims-backend.onrender.com/api/v1` (your actual URLs), then redeploy both.
4. If TiDB rejects connections from Render IPs: TiDB Cloud → cluster → **Data Portal → Security →
   IP Access List** → add `0.0.0.0/0`.

Free tier notes: web services sleep after ~15 min idle (first hit ~1 min to wake); static frontend never sleeps.
Backend binds `$PORT` (Render-injected, Dockerfile falls back to 8000 locally); health check is `/health`.

## Production hardening & tests

- With `ENVIRONMENT=production` the backend **refuses to boot** on: dev mail providers,
  default/short `SECRET_KEY`, SQLite `DATABASE_URL`, unchanged seed passwords, or `CORS_ORIGINS=*`.
  Swagger/OpenAPI UI is disabled in production; security headers are set on every response.
- Login is rate-limited (10/min/IP) from the `login_attempts` **DB table**; error responses are always
  JSON `{detail}`; sales users can only read their own orders/email-logs (manager sees all);
  stock ledger is manager-only.
- **Auth sessions are DB-driven:** 15-min JWT access token (frontend memory only) + rotating
  refresh token in an httpOnly cookie, stored hashed in `refresh_tokens` (revocable, reuse of a
  rotated token revokes the whole family). `POST /auth/refresh` rotates, `POST /auth/logout` revokes.
  All of this — like the email worker's atomic `PENDING → SENDING` claim (+ stale reclaim) — works
  across multiple backend instances sharing one MySQL, no Redis/broker needed.
- Automated tests: `cd backend && pip install -r requirements-dev.txt && python -m pytest tests/ -q`.

## Operations runbook

- **Health:** `GET /health` (liveness, no DB) · `GET /ready` (deep — runs `SELECT 1`, use for LB checks).
  Every response carries `X-Request-ID`; server logs `METHOD path -> status (ms) rid=…`.
- **Email stuck?** `email_logs` rows: `PENDING` (queued/retrying) → after max attempts `FAILED`
  (body kept in DB only) → manager requeues with `POST /api/v1/email-logs/{id}/requeue`, or drains
  manually with `POST /api/v1/email-logs/flush`. Worker claim is an atomic `PENDING→SENDING` update,
  so N backend instances = no duplicate sends, no Redis needed. Decision emails go to the order
  creator **and** (when the customer record has an email) a separate copy to the customer — each
  copy is its own outbox row with the same retry/backoff/requeue lifecycle.
- **Backup:** `cd backend && python scripts/backup.py` → timestamped SQL in `backups/` (gitignored;
  contains password hashes — store privately). Restore with `mysql < file.sql` or TiDB import.
- **Migrations:** new tables auto-create; the few column additions on `email_logs` are applied
  idempotently at boot. Adopt Alembic before managing multiple environments.
- **Scaling:** all shared state is in MySQL (sessions, rate limits, outbox, ledger) — run as many
  backend instances as you like behind Render/LB; frontend is a static build (`npm run build`).

## API (prefix `/api/v1`, JWT bearer)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login` (sets refresh cookie), `POST /auth/refresh` (rotates), `POST /auth/logout` (revokes), `GET /auth/me` |
| Products (manager writes) | `GET/POST /products`, `PUT /products/{id}`, `POST /products/{id}/adjust-stock`, `DELETE /products/{id}` (soft) |
| Customers | `GET/POST /customers`, `PUT/DELETE /customers/{id}` |
| Orders | `POST /orders`, `GET /orders?status_filter=`, `GET /orders/{id}`, `POST /orders/{id}/approve\|reject\|cancel` |
| Dashboard / mail | `GET /dashboard`, `GET /email-logs` (+`POST /email-logs/flush`, `POST /email-logs/{id}/requeue`), `GET /inventory-transactions` (manager), `GET /health`, `GET /ready` |
| Pagination | List endpoints accept `?limit=&offset=` (clamped 1–500) |

Errors are JSON `{detail}` with correct status codes (400 stock/invalid state, 401, 403 non-manager, 404).

## Structure

```
backend/app/{main,config,database,models,schemas,security,email_provider,email_service}.py
backend/app/routers/{auth,customers,products,orders,dashboard}.py
backend/{schema.sql,Dockerfile,scripts/gmail-webhook.gs}
frontend/src/{App.jsx,api/client.js,pages/{Login,Dashboard,Products,Customers,Orders,Approvals,EmailLogs}.jsx}
docker-compose.yml
```
