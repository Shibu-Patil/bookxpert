from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int; name: str; email: str; role: str
    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):
    access_token: str; token_type: str = "bearer"; user: UserOut


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class CustomerOut(CustomerIn):
    id: int; created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class ProductIn(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    price: Decimal = Field(ge=0)
    stock: int = Field(ge=0, default=0)
    reorder_level: int = Field(ge=0, default=5)
    is_active: bool = True


class ProductOut(ProductIn):
    id: int; created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class StockAdjustIn(BaseModel):
    delta: int = Field(description="Positive = restock, negative = correction")
    note: Optional[str] = None


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class OrderIn(BaseModel):
    customer_id: int
    items: List[OrderItemIn] = Field(min_length=1)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def merge_duplicates(self):
        merged = {}
        for i in self.items:
            merged[i.product_id] = merged.get(i.product_id, 0) + i.quantity
        self.items = [OrderItemIn(product_id=k, quantity=v) for k, v in merged.items()]
        return self


class RejectIn(BaseModel):
    reason: Optional[str] = None


class OrderItemOut(BaseModel):
    id: int; product_id: int; quantity: int; unit_price: Decimal; line_total: Decimal
    product_name: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class OrderOut(BaseModel):
    id: int; order_no: str; customer_id: int; status: str
    subtotal: Decimal; total: Decimal; notes: Optional[str]
    created_by: int; created_at: Optional[datetime]
    approved_by: Optional[int] = None; approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    customer_name: Optional[str] = None; creator_name: Optional[str] = None
    items: List[OrderItemOut] = []

    @classmethod
    def from_model(cls, o):
        return cls(id=o.id, order_no=o.order_no, customer_id=o.customer_id, status=o.status.value,
                   subtotal=o.subtotal, total=o.total, notes=o.notes, created_by=o.created_by,
                   created_at=o.created_at, approved_by=o.approved_by, approved_at=o.approved_at,
                   rejection_reason=o.rejection_reason,
                   customer_name=o.customer.name if o.customer else None,
                   creator_name=o.creator.name if o.creator else None,
                   items=[OrderItemOut(id=i.id, product_id=i.product_id, quantity=i.quantity,
                                       unit_price=i.unit_price, line_total=i.line_total,
                                       product_name=i.product.name if i.product else None) for i in o.items])


class EmailLogOut(BaseModel):
    id: int; to: str; subject: str; template: str; provider: str; status: str
    attempts: int = 0; next_attempt_at: Optional[datetime] = None
    message_id: Optional[str]; error: Optional[str]; created_at: Optional[datetime]
    model_config = ConfigDict(from_attributes=True)
