import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import CartEmpty, MixedCurrencies
from app.models import CartItem, Product


@dataclass(frozen=True)
class Total:
    amount: Decimal
    currency: str


def calculate_total(session: Session, cart_id: uuid.UUID) -> Total:
    lines = session.execute(
        select(CartItem.quantity, CartItem.unit_price, Product.currency)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.cart_id == cart_id)
    ).all()

    if not lines:
        raise CartEmpty()

    currencies = {line.currency for line in lines}
    if len(currencies) > 1:
        raise MixedCurrencies()

    amount = sum((line.quantity * line.unit_price for line in lines), start=Decimal(0))
    return Total(amount=amount, currency=currencies.pop())
