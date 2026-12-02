import uuid

from flask import Blueprint, current_app

from app import errors
from app.models import Payment, PaymentStatus
from app.service import start_payment

bp = Blueprint("payments", __name__)

ERROR_STATUS_CODES: dict[type[errors.StartPaymentError], int] = {
    errors.CartNotFound: 404,
    errors.CartNotActive: 409,
    errors.PaymentInProgress: 409,
    errors.CartEmpty: 422,
    errors.MixedCurrencies: 422,
    errors.NothingToPay: 422,
    errors.NoPaymentMethod: 422,
    errors.PaymentOutcomeUnknown: 502,
}


@bp.post("/carts/<cart_id>/payments")
def create_payment(cart_id: str):
    try:
        cart_uuid = uuid.UUID(cart_id)
    except ValueError:
        raise errors.CartNotFound() from None

    with current_app.extensions["session_factory"]() as session:
        payment = start_payment(session, current_app.extensions["payment_provider"], cart_uuid)
        status_code = 201 if payment.status == PaymentStatus.SUCCEEDED else 402
        return payment_to_json(payment), status_code


@bp.errorhandler(errors.StartPaymentError)
def handle_start_payment_error(error: errors.StartPaymentError):
    body = {"error": {"code": error.code, "message": error.message}}
    return body, ERROR_STATUS_CODES[type(error)]


def payment_to_json(payment: Payment) -> dict:
    return {
        "id": str(payment.id),
        "cart_id": str(payment.cart_id),
        "payment_method_id": str(payment.payment_method_id),
        "amount": str(payment.amount),
        "currency": payment.currency,
        "status": payment.status.value,
        "failure_reason": payment.failure_reason,
        "created_at": payment.created_at.isoformat(),
    }
