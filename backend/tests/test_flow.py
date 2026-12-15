"""End-to-end business-flow tests (run against a throwaway SQLite DB)."""
from app.database import SessionLocal
from app.models import EmailLog
from app.security import hash_password
from app.models import Role, User
from conftest import login


def _product(client, headers, sku):
    rows = client.get("/api/v1/products", params={"q": sku}, headers=headers).json()
    return next(p for p in rows if p["sku"] == sku)


def test_login_rejects_bad_password(client):
    assert client.post("/api/v1/auth/login", json={"email": "sales@bookexpert.com", "password": "nope"}).status_code == 401


def test_small_order_confirmed_and_stock_deducted(client, sales):
    before = _product(client, sales, "BK-003")["stock"]
    r = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 3, "quantity": 2}]})
    assert r.status_code == 201 and r.json()["status"] == "confirmed"
    assert _product(client, sales, "BK-003")["stock"] == before - 2


def test_big_order_pending_then_approved_with_outbox(client, sales, manager):
    before = _product(client, sales, "BK-001")["stock"]
    r = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 1, "quantity": 10}]})  # 24990 > 10000
    order = r.json()
    assert r.status_code == 201 and order["status"] == "pending_approval"
    assert _product(client, sales, "BK-001")["stock"] == before  # not deducted yet

    # Outbox: PENDING row queued in the order transaction, body present in DB only.
    db = SessionLocal()
    row = db.query(EmailLog).filter(EmailLog.template == "order_pending_approval").order_by(EmailLog.id.desc()).first()
    assert row.status == "PENDING" and row.body
    db.close()

    assert client.post(f"/api/v1/orders/{order['id']}/approve", headers=sales, json={}).status_code == 403  # sales cannot approve
    r = client.post(f"/api/v1/orders/{order['id']}/approve", headers=manager, json={})
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    assert _product(client, sales, "BK-001")["stock"] == before - 10

    assert client.post("/api/v1/email-logs/flush", headers=manager, json={}).status_code == 200
    db = SessionLocal()
    row = db.query(EmailLog).filter(EmailLog.template == "order_approved").order_by(EmailLog.id.desc()).first()
    assert row.status == "SENT" and row.body is None  # delivered + log is metadata-only again
    db.close()


def test_reject_flow_and_no_stock_change(client, sales, manager):
    before = _product(client, sales, "BK-001")["stock"]
    oid = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 1, "quantity": 5}]}).json()["id"]
    r = client.post(f"/api/v1/orders/{oid}/reject", headers=manager, json={"reason": "Credit hold"})
    assert r.status_code == 200 and r.json()["status"] == "rejected" and r.json()["rejection_reason"] == "Credit hold"
    assert _product(client, sales, "BK-001")["stock"] == before
    assert client.post(f"/api/v1/orders/{oid}/reject", headers=manager, json={}).status_code == 400  # already decided


def test_insufficient_stock_and_idor_guard(client, sales):
    r = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 4, "quantity": 999}]})
    assert r.status_code == 400 and "Insufficient stock" in r.json()["detail"]

    db = SessionLocal()
    other = User(name="Other Sales", email="other@bookexpert.com", password_hash=hash_password("Other@12345"), role=Role.sales)
    db.add(other); db.commit(); db.close()
    other_headers = {"Authorization": f"Bearer {login(client, 'other@bookexpert.com', 'Other@12345')}"}
    oid = client.get("/api/v1/orders", headers=sales).json()[0]["id"]
    assert client.get(f"/api/v1/orders/{oid}", headers=other_headers).status_code == 404  # sales user's own order only


def test_dashboard_and_ledger(client, sales, manager):
    d = client.get("/api/v1/dashboard", headers=manager).json()
    assert d["total_revenue"] > 0 and d["orders_by_status"] and d["recent_orders"]
    assert client.get("/api/v1/inventory-transactions", headers=sales).status_code == 403
    rows = client.get("/api/v1/inventory-transactions", headers=manager).json()
    assert rows and all("stock_before" in r and "stock_after" in r for r in rows)


def test_refresh_rotation_reuse_and_logout(client):
    r = client.post("/api/v1/auth/login", json={"email": "sales@bookexpert.com", "password": "Sales@123"})
    assert r.status_code == 200
    cookie_a = client.cookies.get("sims_refresh")
    assert cookie_a and cookie_a not in client.post("/api/v1/auth/login", json={"email": "x@bookexpert.com", "password": "y"}).text
    r = client.post("/api/v1/auth/refresh")  # rotates A -> B
    assert r.status_code == 200 and r.json()["access_token"]
    cookie_b = client.cookies.get("sims_refresh")
    assert cookie_b and cookie_b != cookie_a
    client.cookies.set("sims_refresh", cookie_a)  # reuse of rotated token = theft signal
    assert client.post("/api/v1/auth/refresh").status_code == 401
    client.cookies.set("sims_refresh", cookie_b)  # whole family revoked
    assert client.post("/api/v1/auth/refresh").status_code == 401
    # fresh login + logout revokes too
    assert client.post("/api/v1/auth/login", json={"email": "sales@bookexpert.com", "password": "Sales@123"}).status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_email_sending_claim_and_stale_reclaim(client, sales, manager):
    from datetime import datetime, timedelta
    oid = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 1, "quantity": 10}]}).json()["id"]
    db = SessionLocal()
    row = db.query(EmailLog).filter(EmailLog.template == "order_pending_approval", EmailLog.status == "PENDING").order_by(EmailLog.id.desc()).first()
    row.status = "SENDING"; row.claimed_at = datetime.utcnow()  # another instance holds it
    db.commit(); target_id, target_attempts = row.id, row.attempts; db.close()
    client.post("/api/v1/email-logs/flush", headers=manager, json={})
    db = SessionLocal()
    row = db.get(EmailLog, target_id)
    assert row.status == "SENDING" and row.attempts == target_attempts  # untouched by other worker
    row.claimed_at = datetime.utcnow() - timedelta(minutes=11)  # stale claim -> reclaimable
    db.commit(); db.close()
    client.post("/api/v1/email-logs/flush", headers=manager, json={})
    db = SessionLocal()
    row = db.get(EmailLog, target_id)
    assert row.status == "SENT" and row.body is None
    db.close()


def test_login_rate_limit(client):
    codes = [client.post("/api/v1/auth/login", json={"email": "sales@bookexpert.com", "password": "x"}).status_code for _ in range(15)]
    assert 429 in codes


def test_ready_and_request_id(client):
    r = client.get("/ready")
    assert r.status_code == 200 and r.json() == {"ready": True, "database": "ok"}
    assert r.headers.get("x-request-id")
    assert r.headers.get("x-content-type-options") == "nosniff"


def test_pagination(client, sales):
    page1 = client.get("/api/v1/products", params={"limit": 2, "offset": 0}, headers=sales).json()
    page2 = client.get("/api/v1/products", params={"limit": 2, "offset": 2}, headers=sales).json()
    assert len(page1) == 2 and len(page2) == 2
    assert {p["id"] for p in page1}.isdisjoint({p["id"] for p in page2})


def test_customer_gets_decision_email_too(client, sales, manager):
    # Seeded customer 1 (Acme Booksellers) has orders@acmebooks.com.
    order = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 1, "quantity": 10}]}).json()
    client.post(f"/api/v1/orders/{order['id']}/approve", headers=manager, json={})
    db = SessionLocal()
    rows = db.query(EmailLog).filter(EmailLog.subject.contains(order["order_no"])).all()
    by_template = {r.template: r for r in rows}
    assert by_template["order_approved"].to == "sales@bookexpert.com"          # creator copy
    cust_row = by_template["order_approved_customer"]                          # customer copy
    assert cust_row.to == "orders@acmebooks.com" and cust_row.status == "PENDING" and cust_row.body  # queued in DB outbox
    db.close()
    client.post("/api/v1/email-logs/flush", headers=manager, json={})          # worker drains (retry machinery)
    db = SessionLocal()
    cust_row = db.query(EmailLog).filter_by(template="order_approved_customer").order_by(EmailLog.id.desc()).first()
    assert cust_row.status == "SENT" and cust_row.body is None
    db.close()
    # Reject path notifies the customer too, with the reason.
    order2 = client.post("/api/v1/orders", headers=sales, json={"customer_id": 1, "items": [{"product_id": 1, "quantity": 5}]}).json()
    client.post(f"/api/v1/orders/{order2['id']}/reject", headers=manager, json={"reason": "Credit hold"})
    db = SessionLocal()
    rej = db.query(EmailLog).filter(EmailLog.template == "order_rejected_customer", EmailLog.subject.contains(order2["order_no"])).first()
    assert rej and rej.to == "orders@acmebooks.com" and "Credit hold" in rej.body and "Acme" in rej.body
    db.close()


def test_customer_without_email_gets_no_copy(client, sales, manager):
    cust = client.post("/api/v1/customers", headers=sales, json={"name": "No Email Buyer"}).json()
    order = client.post("/api/v1/orders", headers=sales, json={"customer_id": cust["id"], "items": [{"product_id": 1, "quantity": 10}]}).json()
    client.post(f"/api/v1/orders/{order['id']}/approve", headers=manager, json={})
    db = SessionLocal()
    rows = db.query(EmailLog).filter(EmailLog.subject.contains(order["order_no"])).all()
    templates = {r.template for r in rows}
    assert "order_approved" in templates and "order_approved_customer" not in templates  # no email on record -> skipped
    db.close()


def test_requeue_failed_email(client, sales, manager):
    db = SessionLocal()
    row = EmailLog(to="manager@bookexpert.com", subject="[test] requeue me", body="hello body",
                   template="test_requeue", provider="preview", status="FAILED", attempts=5, error="boom")
    db.add(row); db.commit(); lid = row.id; db.close()
    assert client.post(f"/api/v1/email-logs/{lid}/requeue", headers=sales, json={}).status_code == 403
    r = client.post(f"/api/v1/email-logs/{lid}/requeue", headers=manager, json={})
    assert r.status_code == 200 and r.json()["status"] == "PENDING"
    assert client.post(f"/api/v1/email-logs/{lid}/requeue", headers=manager, json={}).status_code == 400  # not FAILED anymore
    client.post("/api/v1/email-logs/flush", headers=manager, json={})
    db = SessionLocal()
    row = db.get(EmailLog, lid)
    assert row.status == "SENT" and row.body is None
    db.close()
