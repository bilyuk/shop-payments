import uuid

from psycopg.errors import UniqueViolation
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.errors import (
    CartNotActive,
    CartNotFound,
    NoPaymentMethod,
    NothingToPay,
    PaymentInProgress,
    PaymentOutcomeUnknown,
)
from app.models import Cart, CartStatus, Payment, PaymentMethod, PaymentStatus
from app.provider import PaymentProvider
from app.totals import calculate_total


def start_payment(session: Session, provider: PaymentProvider, cart_id: uuid.UUID) -> Payment:
    cart = session.get(Cart, cart_id)
    if cart is None:
        raise CartNotFound()
    if cart.status != CartStatus.ACTIVE:
        raise CartNotActive()

    payment_method = _default_payment_method(session, cart.user_id)
    if payment_method is None:
        raise NoPaymentMethod()

    total = calculate_total(session, cart.id)
    if total.amount <= 0:
        raise NothingToPay()

    payment = Payment(
        cart_id=cart.id,
        payment_method_id=payment_method.id,
        amount=total.amount,
        currency=total.currency,
        status=PaymentStatus.PENDING,
    )
    session.add(payment)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if isinstance(error.orig, UniqueViolation):
            raise PaymentInProgress() from error
        raise

    try:
        result = provider.charge(
            provider_token=payment_method.provider_token,
            amount=payment.amount,
            currency=payment.currency,
            idempotency_key=str(payment.id),
        )
    except Exception as error:
        raise PaymentOutcomeUnknown() from error

    if result.succeeded:
        payment.mark_succeeded(result.reference)
        cart.check_out()
    else:
        payment.mark_failed(result.failure_reason)
    try:
        session.commit()
    except SQLAlchemyError as error:
        session.rollback()
        raise PaymentOutcomeUnknown() from error

    return payment


def _default_payment_method(session: Session, user_id: uuid.UUID) -> PaymentMethod | None:
    return session.scalars(
        select(PaymentMethod)
        .where(PaymentMethod.user_id == user_id, PaymentMethod.is_default)
        .order_by(PaymentMethod.created_at.desc())
        .limit(1)
    ).first()
