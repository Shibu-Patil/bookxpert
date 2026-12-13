from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import InventoryTransaction, Product, User
from ..schemas import ProductIn, ProductOut, StockAdjustIn
from ..security import get_current_user, require_manager

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(q: str = "", low: bool = False, limit: int = 100, offset: int = 0,
                  db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    query = db.query(Product)
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%") | Product.sku.ilike(f"%{q}%"))
    if low:
        query = query.filter(Product.stock <= Product.reorder_level)
    return query.order_by(Product.name).limit(min(max(limit, 1), 500)).offset(max(offset, 0)).all()


@router.post("", response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, db: Session = Depends(get_db), user: User = Depends(require_manager)):
    p = Product(**body.model_dump())
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(400, f"SKU '{body.sku}' already exists")
    db.refresh(p)
    if p.stock:
        db.add(InventoryTransaction(product_id=p.id, type="RESTOCK", delta=p.stock,
                                    stock_before=0, stock_after=p.stock, note="Opening stock", created_by=user.id))
        db.commit()
    return p


@router.put("/{pid}", response_model=ProductOut)
def update_product(pid: int, body: ProductIn, db: Session = Depends(get_db), _: User = Depends(require_manager)):
    p = db.get(Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    data = body.model_dump(); data.pop("stock", None)  # stock changes only via adjust endpoint (ledger)
    for k, v in data.items(): setattr(p, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(400, f"SKU '{body.sku}' already exists")
    db.refresh(p)
    return p


@router.post("/{pid}/adjust-stock", response_model=ProductOut)
def adjust_stock(pid: int, body: StockAdjustIn, db: Session = Depends(get_db), user: User = Depends(require_manager)):
    p = db.query(Product).filter(Product.id == pid).with_for_update().first()
    if not p: raise HTTPException(404, "Product not found")
    if p.stock + body.delta < 0:
        raise HTTPException(400, f"Stock would go negative (current {p.stock}, delta {body.delta})")
    before = p.stock; p.stock += body.delta
    db.add(InventoryTransaction(product_id=p.id, type="RESTOCK" if body.delta > 0 else "ADJUSTMENT",
                                delta=body.delta, stock_before=before, stock_after=p.stock,
                                note=body.note or "Manual stock adjustment", created_by=user.id))
    db.commit(); db.refresh(p)
    return p


@router.delete("/{pid}", status_code=204)
def delete_product(pid: int, db: Session = Depends(get_db), _: User = Depends(require_manager)):
    p = db.get(Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    p.is_active = False; db.commit()
