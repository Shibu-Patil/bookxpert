from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db
from ..config import settings
from ..models import EmailLog, InventoryTransaction, Order, OrderStatus, Product, Role, User
from ..schemas import EmailLogOut
from ..email_service import process_pending_emails
from ..security import get_current_user, require_manager

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    # Aggregated in SQL — never load all orders into Python.
    revenue = db.query(func.coalesce(func.sum(Order.total), 0)).filter(Order.status == OrderStatus.confirmed).scalar() or 0
    low = db.query(Product).filter(Product.stock <= Product.reorder_level, Product.is_active == True).count()  # noqa: E712
    total_stock_value = db.query(func.coalesce(func.sum(Product.price * Product.stock), 0)).filter(Product.is_active == True).scalar()  # noqa: E712
    by_status = [(s.value, db.query(Order).filter(Order.status == s).count()) for s in OrderStatus]
    recent = db.query(Order).order_by(Order.created_at.desc()).limit(8).all()
    return {
        "approval_threshold": float(settings.APPROVAL_THRESHOLD),
        "total_revenue": float(revenue),
        "orders_count": db.query(Order).count(),
        "pending_approvals": db.query(Order).filter(Order.status == OrderStatus.pending_approval).count(),
        "low_stock_count": low,
        "products_count": db.query(Product).filter(Product.is_active == True).count(),  # noqa: E712
        "stock_value": float(total_stock_value or 0),
        "orders_by_status": [{"status": k, "count": v} for k, v in by_status],
        "recent_orders": [{"order_no": o.order_no, "customer": o.customer.name if o.customer else "",
                           "total": float(o.total), "status": o.status.value} for o in recent],
    }


@router.get("/email-logs", response_model=list[EmailLogOut])
def email_logs(limit: int = 100, offset: int = 0, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(EmailLog)
    if user.role != Role.manager:  # sales users only see mail addressed to them
        q = q.filter(EmailLog.to == user.email)
    return q.order_by(EmailLog.created_at.desc()).limit(min(max(limit, 1), 500)).offset(max(offset, 0)).all()


@router.post("/email-logs/{lid}/requeue")
def requeue_email(lid: int, db: Session = Depends(get_db), _: User = Depends(require_manager)):
    """Reset a FAILED outbox row (body retained in DB) so the worker retries it."""
    row = db.get(EmailLog, lid)
    if not row:
        raise HTTPException(404, "Email log not found")
    if row.status != "FAILED":
        raise HTTPException(400, f"Only FAILED emails can be requeued (this one is {row.status})")
    row.status, row.attempts, row.next_attempt_at, row.claimed_at, row.error = "PENDING", 0, None, None, None
    db.commit()
    return {"id": row.id, "status": row.status}


@router.get("/inventory-transactions")
def inventory_transactions(limit: int = 100, db: Session = Depends(get_db), _: User = Depends(require_manager)):
    """Stock ledger (manager-only audit trail): every stock movement with before/after."""
    rows = db.query(InventoryTransaction).order_by(InventoryTransaction.created_at.desc()).limit(min(max(limit, 1), 500)).all()
    return [{"id": r.id, "product_id": r.product_id, "order_id": r.order_id, "type": r.type,
             "delta": r.delta, "stock_before": r.stock_before, "stock_after": r.stock_after,
             "note": r.note, "created_at": r.created_at} for r in rows]


@router.post("/email-logs/flush")
def flush_emails(_: User = Depends(require_manager)):
    """Manually drain the outbox now (worker also polls automatically). Manager-only."""
    return process_pending_emails(limit=50)
