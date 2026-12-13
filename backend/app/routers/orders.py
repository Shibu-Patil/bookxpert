"""
Order + approval workflow (the core business rules):

  create order -> validate customer, products, quantities and AVAILABLE STOCK
    total <= APPROVAL_THRESHOLD : CONFIRMED, stock deducted in the same DB transaction
    total >  APPROVAL_THRESHOLD : PENDING_APPROVAL (stock NOT deducted yet), email every manager
  manager approve -> re-validate stock under row lock -> deduct -> CONFIRMED -> email creator
  manager reject  -> REJECTED + reason -> email creator (no stock change)
  cancel (pending) -> CANCELLED ; cancel (confirmed) -> CANCELLED + stock restored in ledger
"""
from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .. import email_service
from ..config import settings
from ..database import get_db
from ..models import Customer, InventoryTransaction, Order, OrderItem, OrderStatus, Product, Role, User
from ..schemas import OrderIn, OrderOut, RejectIn
from ..security import get_current_user, require_manager

router = APIRouter(prefix="/orders", tags=["orders"])


def _lock_products(db, items):
    """SELECT ... FOR UPDATE each product; fail loudly with product names if short."""
    products = {}
    for item in items:
        p = db.query(Product).filter(Product.id == item.product_id).with_for_update().first()
        if not p or not p.is_active:
            raise HTTPException(400, f"Product {item.product_id} not found or inactive")
        if p.stock < item.quantity:
            raise HTTPException(400, f"Insufficient stock for '{p.name}': have {p.stock}, need {item.quantity}")
        products[p.id] = p
    return products


def _deduct(db, order, user_id):
    for item in order.items:
        p = db.query(Product).filter(Product.id == item.product_id).with_for_update().first()
        if p.stock < item.quantity:  # re-checked at approval time; stock may have moved meanwhile
            raise HTTPException(400, f"Insufficient stock for '{p.name}' at confirmation: have {p.stock}, need {item.quantity}")
        before = p.stock; p.stock -= item.quantity
        db.add(InventoryTransaction(product_id=p.id, order_id=order.id, type="SALE", delta=-item.quantity,
                                    stock_before=before, stock_after=p.stock,
                                    note=f"Order {order.order_no}", created_by=user_id))


def _next_order_no(db):
    today = datetime.utcnow().strftime("%Y%m%d")
    n = db.query(func.count(Order.id)).filter(Order.order_no.like(f"ORD-{today}-%")).scalar() or 0
    return f"ORD-{today}-{n + 1:04d}"


@router.post("", response_model=OrderOut, status_code=201)
def create_order(body: OrderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.get(Customer, body.customer_id):
        raise HTTPException(400, "Customer not found")
    # Retry on order_no unique collision (two creations in the same second).
    for _attempt in range(3):
        try:
            products = _lock_products(db, body.items)
            total = Decimal("0")
            lines = []
            for item in body.items:
                p = products[item.product_id]
                line = (p.price * item.quantity).quantize(Decimal("0.01"))
                total += line
                lines.append(OrderItem(product_id=p.id, quantity=item.quantity, unit_price=p.price, line_total=line))

            needs_approval = total > Decimal(str(settings.APPROVAL_THRESHOLD))
            order = Order(order_no=_next_order_no(db), customer_id=body.customer_id, created_by=user.id,
                          status=OrderStatus.pending_approval if needs_approval else OrderStatus.confirmed,
                          subtotal=total, total=total, notes=body.notes, items=lines)
            db.add(order); db.flush()
            if not needs_approval:
                _deduct(db, order, user.id)
            else:
                # Outbox: PENDING email rows commit atomically WITH the order; worker sends async.
                managers = db.query(User).filter(User.role == Role.manager, User.is_active == True).all()  # noqa: E712
                email_service.notify_manager_approval(db, order, managers)
            db.commit()  # <-- single transaction: order + items + stock + ledger + outbox emails
            break
        except HTTPException:
            db.rollback(); raise
        except IntegrityError:
            db.rollback()
            if _attempt == 2:
                raise HTTPException(500, "Could not allocate order number, please retry")

    db.refresh(order)
    return OrderOut.from_model(order)


@router.get("", response_model=list[OrderOut])
def list_orders(status_filter: str = "", customer_id: int = 0, limit: int = 200, offset: int = 0,
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Order)
    if user.role != Role.manager:  # sales users see orders they created + pending ones they may track
        q = q.filter(Order.created_by == user.id)
    if status_filter:
        try:
            q = q.filter(Order.status == OrderStatus(status_filter))
        except ValueError:
            raise HTTPException(400, f"Unknown status '{status_filter}'")
    if customer_id:
        q = q.filter(Order.customer_id == customer_id)
    rows = q.order_by(Order.created_at.desc()).limit(min(max(limit, 1), 500)).offset(max(offset, 0)).all()
    return [OrderOut.from_model(o) for o in rows]


def _get_order(db, oid):
    o = db.get(Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    return o


@router.get("/{oid}", response_model=OrderOut)
def get_order(oid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order = _get_order(db, oid)
    if user.role != Role.manager and order.created_by != user.id:
        raise HTTPException(404, "Order not found")  # don't leak other users' orders
    return OrderOut.from_model(order)


@router.post("/{oid}/approve", response_model=OrderOut)
def approve_order(oid: int, db: Session = Depends(get_db), manager: User = Depends(require_manager)):
    try:
        order = db.query(Order).filter(Order.id == oid).with_for_update().first()
        if not order: raise HTTPException(404, "Order not found")
        if order.status != OrderStatus.pending_approval:
            raise HTTPException(400, f"Order is {order.status.value}, only pending_approval can be approved")
        _deduct(db, order, manager.id)
        order.status = OrderStatus.confirmed
        order.approved_by = manager.id; order.approved_at = datetime.utcnow()
        email_service.notify_decision(db, order, approved=True)  # queued in this txn; worker sends
        db.commit()
    except HTTPException:
        db.rollback(); raise
    db.refresh(order)
    return OrderOut.from_model(order)


@router.post("/{oid}/reject", response_model=OrderOut)
def reject_order(oid: int, body: RejectIn, db: Session = Depends(get_db), manager: User = Depends(require_manager)):
    try:  # row-locked like approve, so approve/reject races serialize correctly
        order = db.query(Order).filter(Order.id == oid).with_for_update().first()
        if not order: raise HTTPException(404, "Order not found")
        if order.status != OrderStatus.pending_approval:
            raise HTTPException(400, f"Order is {order.status.value}, only pending_approval can be rejected")
        order.status = OrderStatus.rejected
        order.rejection_reason = body.reason
        order.approved_by = manager.id; order.approved_at = datetime.utcnow()
        email_service.notify_decision(db, order, approved=False, reason=body.reason)  # queued in this txn
        db.commit()
    except HTTPException:
        db.rollback(); raise
    db.refresh(order)
    return OrderOut.from_model(order)


@router.post("/{oid}/cancel", response_model=OrderOut)
def cancel_order(oid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        order = db.query(Order).filter(Order.id == oid).with_for_update().first()
        if not order: raise HTTPException(404, "Order not found")
        if user.role != Role.manager and order.created_by != user.id:
            raise HTTPException(403, "You can only cancel your own orders")
        if order.status in (OrderStatus.rejected, OrderStatus.cancelled):
            raise HTTPException(400, f"Order is already {order.status.value}")
        if order.status == OrderStatus.confirmed:  # restore stock with ledger reversal
            for item in order.items:
                p = db.query(Product).filter(Product.id == item.product_id).with_for_update().first()
                before = p.stock; p.stock += item.quantity
                db.add(InventoryTransaction(product_id=p.id, order_id=order.id, type="RESTOCK",
                                            delta=item.quantity, stock_before=before, stock_after=p.stock,
                                            note=f"Cancelled order {order.order_no}", created_by=user.id))
        order.status = OrderStatus.cancelled
        db.commit()
    except HTTPException:
        db.rollback(); raise
    db.refresh(order)
    return OrderOut.from_model(order)
