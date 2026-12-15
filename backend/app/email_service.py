"""DB-driven email outbox.

Flow: business code calls queue_email()/notify_*() INSIDE its transaction — the
email row (status=PENDING, body held) commits atomically with the order, so an
email can never be lost between "order saved" and "email sent". The background
worker (app/email_worker.py) polls PENDING rows, sends via the configured
provider, and marks SENT (body nulled) or schedules a retry with exponential
backoff until EMAIL_MAX_ATTEMPTS, then FAILED (body retained in DB only, never
exposed via API, so a manager can requeue it). SENT rows have their body nulled.
"""
import json
import logging
from datetime import datetime, timedelta
from .config import settings
from .database import SessionLocal
from .email_provider import EmailPayload, get_provider
from .models import EmailLog

log = logging.getLogger("mail")


def queue_email(db, *, to, subject, text, template, metadata=None):
    """Insert a PENDING outbox row in the caller's transaction (caller commits)."""
    row = EmailLog(to=to, subject=subject, body=text, template=template,
                   provider=get_provider().name, status="PENDING", attempts=0,
                   meta=json.dumps(metadata or {})[:500])
    db.add(row)
    db.flush()
    return row


def process_pending_emails(limit: int = 10) -> dict:
    """Send up to `limit` due PENDING emails. Returns {sent, failed, retried}.

    Multi-instance safe without Redis/broker: each row is claimed with an atomic
    UPDATE … SET status='SENDING' WHERE status='PENDING' — exactly one worker
    wins (rowcount=1); others skip. Rows stuck in SENDING (crashed claimer)
    are reclaimed after 10 minutes.
    """
    counts = {"sent": 0, "failed": 0, "retried": 0}
    now = datetime.utcnow()
    db = SessionLocal()
    try:
        db.query(EmailLog).filter(EmailLog.status == "SENDING",
                                  EmailLog.claimed_at < now - timedelta(minutes=10)).update(
            {"status": "PENDING", "claimed_at": None}, synchronize_session=False)
        db.commit()
        ids = [r[0] for r in db.query(EmailLog.id).filter(
            EmailLog.status == "PENDING",
            (EmailLog.next_attempt_at.is_(None)) | (EmailLog.next_attempt_at <= now),
        ).order_by(EmailLog.id).limit(limit).all()]
    finally:
        db.close()

    provider = get_provider()
    for eid in ids:
        db = SessionLocal()
        try:
            claimed = db.query(EmailLog).filter(EmailLog.id == eid, EmailLog.status == "PENDING").update(
                {"status": "SENDING", "claimed_at": datetime.utcnow()}, synchronize_session=False)
            db.commit()
            if not claimed:
                continue  # another instance claimed it first
            row = db.get(EmailLog, eid)
            row.attempts += 1
            try:
                message_id, provider_name = provider.send(EmailPayload(
                    row.to, row.subject, row.body or "", row.template,
                    json.loads(row.meta or "{}")))
                row.status, row.message_id, row.provider = "SENT", message_id, provider_name
                row.error = None
                row.claimed_at = None
                row.body = None  # log stays metadata-only once delivered
                counts["sent"] += 1
                log.info(f"[mail:{row.template}] SENT -> {row.to} | {row.subject} (attempt {row.attempts})")
            except Exception as e:  # noqa: BLE001 - worker must survive provider failures
                row.error = str(e)[:500]
                row.claimed_at = None
                if row.attempts >= settings.EMAIL_MAX_ATTEMPTS:
                    row.status = "FAILED"  # body retained (DB-only, never via API) so ops can requeue it
                    counts["failed"] += 1
                    log.error(f"[mail:{row.template}] FAILED -> {row.to} after {row.attempts} attempts: {e}")
                else:
                    row.status = "PENDING"
                    delay = settings.EMAIL_RETRY_BASE_SECONDS * (2 ** (row.attempts - 1))
                    row.next_attempt_at = datetime.utcnow() + timedelta(seconds=delay)
                    counts["retried"] += 1
                    log.warning(f"[mail:{row.template}] attempt {row.attempts} failed -> {row.to}, retry in {delay}s: {e}")
            db.commit()
        finally:
            db.close()
    return counts


def _lines(order):
    return "\n".join(f"  - {i.product.name} x{i.quantity} @ {i.unit_price} = {i.line_total}" for i in order.items)


def notify_manager_approval(db, order, managers):
    """Queue (do NOT send) one PENDING email per manager — caller's transaction commits them."""
    text = (
        f"Hello Manager,\n\nA sales order above the approval threshold "
        f"needs your decision.\n\n"
        f"Order          : {order.order_no}\nCustomer       : {order.customer.name}\n"
        f"Created by     : {order.creator.name} <{order.creator.email}>\n"
        f"Order total    : {order.total}\nItems:\n{_lines(order)}\n\n"
        f"Open the Approvals page in the Sales & Inventory System to approve or reject this order.\n"
    )
    for m in managers:
        queue_email(db, to=m.email, subject=f"[Approval needed] Order {order.order_no} - {order.total}",
                    text=text, template="order_pending_approval",
                    metadata={"order_id": order.id, "order_no": order.order_no})


def notify_decision(db, order, *, approved: bool, reason=None):
    if approved:
        subject = f"[Approved] Order {order.order_no} confirmed"
        body = (f"Hello {order.creator.name},\n\nYour order {order.order_no} for "
                f"{order.customer.name} (total {order.total}) has been APPROVED by your manager "
                f"and confirmed. Inventory has been updated.\n\nItems:\n{_lines(order)}\n")
        template = "order_approved"
    else:
        subject = f"[Rejected] Order {order.order_no}"
        body = (f"Hello {order.creator.name},\n\nYour order {order.order_no} for "
                f"{order.customer.name} (total {order.total}) was REJECTED by your manager."
                + (f"\nReason: {reason}\n" if reason else "\n")
                + f"\nItems:\n{_lines(order)}\n")
        template = "order_rejected"
    queue_email(db, to=order.creator.email, subject=subject, text=body, template=template,
                metadata={"order_id": order.id, "order_no": order.order_no})
    # Customer copy of the decision — a separate outbox row, so it gets the same
    # DB-driven retry/backoff/requeue lifecycle as every other email. Skipped
    # when the customer has no email on record, or it equals the creator's.
    cust = order.customer
    if cust and cust.email and cust.email.lower() != order.creator.email.lower():
        if approved:
            c_subject = f"[Approved] Your order {order.order_no} confirmed"
            c_body = (f"Hello {cust.name},\n\nYour order {order.order_no} (total {order.total}) "
                      f"has been APPROVED and confirmed. Inventory has been updated.\n\nItems:\n{_lines(order)}\n")
            c_template = "order_approved_customer"
        else:
            c_subject = f"[Rejected] Your order {order.order_no}"
            c_body = (f"Hello {cust.name},\n\nYour order {order.order_no} (total {order.total}) "
                      f"was REJECTED by our sales manager."
                      + (f"\nReason: {reason}\n" if reason else "\n")
                      + f"\nItems:\n{_lines(order)}\n")
            c_template = "order_rejected_customer"
        queue_email(db, to=cust.email, subject=c_subject, text=c_body, template=c_template,
                    metadata={"order_id": order.id, "order_no": order.order_no})
