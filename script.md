# BookExpert — Sales & Inventory System · Demo Video Script

**Length:** ~4–5 minutes · **Format:** screen recording + voiceover
**Before recording, start both servers:**

```bash
cd backend && .venv/bin/uvicorn app.main:app --port 8000   # terminal 1
cd frontend && npm run dev                                # terminal 2
```

Open http://localhost:5174 in the browser.

**Logins used in the video**

| Role    | Email                       | Password     |
|---------|-----------------------------|--------------|
| Sales   | `sales@bookexpert.com`      | `Sales@123`  |
| Manager | `manager@bookexpert.com`    | `Manager@123`|

---

## 🎬 Script

### [0:00 — Dashboard screen]

> "Hello everyone, today I'll show you my Sales and Inventory Management System — built with React, Tailwind CSS, FastAPI, Python, and online MySQL on TiDB Cloud. It manages products, customers, sales orders, inventory, and a manager approval workflow — with real email notifications through Gmail."

### [0:25 — Login as sales]

> "Let me log in as a sales user. On the dashboard I can see confirmed revenue, total orders, pending approvals, low-stock alerts, products, and stock value — plus orders grouped by status."

### [0:50 — Click Products]

> "This is the inventory. The manager maintains products and stock. Stock changes are never edited directly — every movement goes through adjustments or sales, and is recorded in a stock ledger. Notice Clean Code and Deep Work are already low-stock."

### [1:10 — Click Customers, add one]

> "Sales can create customers. I'll add a customer with name, email, phone, and address."

### [1:30 — Click Orders, create SMALL order: 1 × Atomic Habits]

> "Now creating a sales order. The system validates the customer, products, quantities, and available stock. This small order is under ten thousand rupees — so it is confirmed instantly, and stock is deducted in the same database transaction."

### [2:00 — Create BIG order: 10 × The Pragmatic Programmer = ₹24,990]

> "Now a big order — twenty-four thousand nine hundred ninety rupees, above our ten-thousand approval limit. The system correctly does NOT confirm it. Status becomes 'pending approval', stock is untouched, and an email goes to the manager automatically."

### [2:35 — Click Email Logs]

> "Here you can see the email queue — this is a database outbox. Emails are stored first, then sent by a background worker with retries if anything fails. See: 'order_pending_approval — SENT'."

### [2:55 — Logout, login as manager → Approvals]

> "Logging in as manager. On the Approvals page I can see the pending order with items and total. I'll approve it — the system re-checks stock, deducts inventory, and confirms the order."

### [3:25 — Show the decision emails sent]

> "On approval, emails go to BOTH the sales user who created the order AND the customer — you can see both here in Email Logs, marked SENT. If a manager rejects instead, both get a rejection email with the reason."

### [3:50 — Products page: stock reduced; Dashboard]

> "Back in Products, stock has dropped from 40 to 30. And the dashboard revenue and counts have updated."

### [4:10 — Closing, dashboard on screen]

> "Under the hood: short-lived JWT access tokens with rotating, revocable refresh tokens in the database, database-backed rate limiting, and a multi-instance-safe email worker — all coordinated through MySQL, no Redis needed. The backend is Docker-ready and one blueprint away from Render deployment, the database is already online on TiDB, and mail goes through a Google Apps Script on Gmail. Twelve automated tests cover the full flow. Thank you!"

---

## Recording tips

- Move the cursor slowly; pause ~1 second after each click (TiDB can take a few seconds on first load — just keep talking).
- If the dashboard shows "Loading…" for a few seconds, that's the online database waking up — normal.
- Keep the browser zoom at 100% and window maximized for a clean recording.
- Optional extra shot: resize the browser to phone width to show the responsive mobile layout.
