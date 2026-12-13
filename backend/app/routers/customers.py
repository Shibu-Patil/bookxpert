from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Customer, User
from ..schemas import CustomerIn, CustomerOut
from ..security import get_current_user

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerOut])
def list_customers(q: str = "", limit: int = 100, offset: int = 0,
                   db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    query = db.query(Customer)
    if q:
        query = query.filter(Customer.name.ilike(f"%{q}%"))
    return query.order_by(Customer.name).limit(min(max(limit, 1), 500)).offset(max(offset, 0)).all()


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(body: CustomerIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = Customer(**body.model_dump(), created_by=user.id)
    db.add(c); db.commit(); db.refresh(c)
    return c


@router.put("/{cid}", response_model=CustomerOut)
def update_customer(cid: int, body: CustomerIn, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    c = db.get(Customer, cid)
    if not c: raise HTTPException(404, "Customer not found")
    for k, v in body.model_dump().items(): setattr(c, k, v)
    db.commit(); db.refresh(c)
    return c


@router.delete("/{cid}", status_code=204)
def delete_customer(cid: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    c = db.get(Customer, cid)
    if not c: raise HTTPException(404, "Customer not found")
    db.delete(c); db.commit()
