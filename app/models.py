import enum
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import CHAR, Enum, ForeignKey, Numeric, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def uuid_primary_key() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def defaults_to_now() -> Mapped[datetime]:
    return mapped_column(server_default=text("now()"))


def text_enum(enum_class: type[enum.Enum]) -> Enum:
    return Enum(
        enum_class,
        native_enum=False,
        values_callable=lambda members: [member.value for member in members],
    )


class CartStatus(enum.Enum):
    ACTIVE = "active"
    CHECKED_OUT = "checked_out"
    ABANDONED = "abandoned"


class PaymentStatus(enum.Enum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


ALLOWED_TRANSITIONS: dict[PaymentStatus, set[PaymentStatus]] = {
    PaymentStatus.PENDING: {PaymentStatus.SUCCEEDED, PaymentStatus.FAILED},
    PaymentStatus.SUCCEEDED: set(),
    PaymentStatus.FAILED: set(),
}


class IllegalTransition(Exception):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    email: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    name: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[CartStatus] = mapped_column(text_enum(CartStatus))
    updated_at: Mapped[datetime] = defaults_to_now()

    def check_out(self) -> None:
        self.status = CartStatus.CHECKED_OUT
        self.updated_at = datetime.now(UTC)


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id"))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class PaymentMethod(Base):
    __tablename__ = "user_payment_methods"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    provider_token: Mapped[str] = mapped_column(Text)
    is_default: Mapped[bool]
    created_at: Mapped[datetime] = defaults_to_now()


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = uuid_primary_key()
    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id"))
    payment_method_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_payment_methods.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))
    status: Mapped[PaymentStatus] = mapped_column(text_enum(PaymentStatus))
    provider_reference: Mapped[str | None] = mapped_column(Text)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = defaults_to_now()
    updated_at: Mapped[datetime] = defaults_to_now()

    def mark_succeeded(self, provider_reference: str) -> None:
        self._transition_to(PaymentStatus.SUCCEEDED)
        self.provider_reference = provider_reference

    def mark_failed(self, failure_reason: str) -> None:
        self._transition_to(PaymentStatus.FAILED)
        self.failure_reason = failure_reason

    def _transition_to(self, new_status: PaymentStatus) -> None:
        if new_status not in ALLOWED_TRANSITIONS[self.status]:
            raise IllegalTransition(
                f"a {self.status.value} payment cannot become {new_status.value}"
            )
        self.status = new_status
        self.updated_at = datetime.now(UTC)
