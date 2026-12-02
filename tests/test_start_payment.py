import uuid
from decimal import Decimal

from sqlalchemy import select

from app.models import Cart, CartStatus, Payment, PaymentMethod, PaymentStatus


def start_payment(client, cart_id):
    return client.post(f"/carts/{cart_id}/payments")


def payments_of(db, cart) -> list[Payment]:
    query = select(Payment).where(Payment.cart_id == cart.id).order_by(Payment.created_at)
    return list(db.scalars(query.execution_options(populate_existing=True)))


def cart_status(db, cart) -> CartStatus:
    return db.scalar(select(Cart.status).where(Cart.id == cart.id))


def assert_error(response, status_code, code):
    assert response.status_code == status_code
    assert response.json["error"]["code"] == code
    assert response.json["error"]["message"]


def test_payment_succeeds_and_cart_is_checked_out(client, db, provider, make_cart):
    cart = make_cart()

    response = start_payment(client, cart.id)

    assert response.status_code == 201
    [payment] = payments_of(db, cart)
    assert response.json == {
        "id": str(payment.id),
        "cart_id": str(cart.id),
        "payment_method_id": str(payment.payment_method_id),
        "amount": "70.00",
        "currency": "USD",
        "status": "succeeded",
        "failure_reason": None,
        "created_at": payment.created_at.isoformat(),
    }
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.amount == Decimal("70.00")
    assert payment.provider_reference.startswith("ch_")
    assert cart_status(db, cart) == CartStatus.CHECKED_OUT
    assert provider.charges == [
        {
            "provider_token": "tok_test_visa",
            "amount": Decimal("70.00"),
            "currency": "USD",
            "idempotency_key": str(payment.id),
        }
    ]


def test_refused_card_gives_failed_payment_and_cart_stays_active(client, db, make_cart):
    cart = make_cart(token="tok_fail_visa")

    response = start_payment(client, cart.id)

    assert response.status_code == 402
    assert response.json["status"] == "failed"
    assert response.json["failure_reason"] == "card_declined"
    [payment] = payments_of(db, cart)
    assert payment.status == PaymentStatus.FAILED
    assert payment.failure_reason == "card_declined"
    assert payment.provider_reference is None
    assert cart_status(db, cart) == CartStatus.ACTIVE


def test_cart_can_be_paid_after_a_failed_payment(client, db, make_cart):
    cart = make_cart(token="tok_fail_visa")
    assert start_payment(client, cart.id).status_code == 402
    payment_method = db.scalar(select(PaymentMethod))
    payment_method.provider_token = "tok_test_visa"
    db.commit()

    response = start_payment(client, cart.id)

    assert response.status_code == 201
    statuses = [payment.status for payment in payments_of(db, cart)]
    assert statuses == [PaymentStatus.FAILED, PaymentStatus.SUCCEEDED]


def test_newest_default_payment_method_is_charged(client, db, provider, make_cart):
    cart = make_cart(token="tok_old_visa")
    db.add(PaymentMethod(user_id=cart.user_id, provider_token="tok_new_visa", is_default=True))
    db.commit()

    start_payment(client, cart.id)

    assert [charge["provider_token"] for charge in provider.charges] == ["tok_new_visa"]


def test_checked_out_cart_cannot_be_paid_again(client, db, provider, make_cart):
    cart = make_cart()
    assert start_payment(client, cart.id).status_code == 201

    response = start_payment(client, cart.id)

    assert_error(response, 409, "cart_not_active")
    assert len(payments_of(db, cart)) == 1
    assert len(provider.charges) == 1


def test_abandoned_cart_cannot_be_paid(client, db, provider, make_cart):
    cart = make_cart(status=CartStatus.ABANDONED)

    response = start_payment(client, cart.id)

    assert_error(response, 409, "cart_not_active")
    assert payments_of(db, cart) == []
    assert provider.charges == []


def test_cart_with_pending_payment_is_not_charged_again(client, db, provider, make_cart):
    cart = make_cart()
    payment_method = db.scalar(select(PaymentMethod))
    db.add(
        Payment(
            cart_id=cart.id,
            payment_method_id=payment_method.id,
            amount=Decimal("70.00"),
            currency="USD",
            status=PaymentStatus.PENDING,
        )
    )
    db.commit()

    response = start_payment(client, cart.id)

    assert_error(response, 409, "payment_in_progress")
    assert len(payments_of(db, cart)) == 1
    assert provider.charges == []


def test_unknown_provider_outcome_leaves_payment_pending(client, db, make_cart):
    cart = make_cart(token="tok_error_visa")

    response = start_payment(client, cart.id)

    assert_error(response, 502, "provider_unavailable")
    [payment] = payments_of(db, cart)
    assert payment.status == PaymentStatus.PENDING
    assert cart_status(db, cart) == CartStatus.ACTIVE
    assert_error(start_payment(client, cart.id), 409, "payment_in_progress")


def test_empty_cart_cannot_be_paid(client, db, provider, make_cart):
    cart = make_cart(items=())

    response = start_payment(client, cart.id)

    assert_error(response, 422, "cart_empty")
    assert payments_of(db, cart) == []
    assert provider.charges == []


def test_cart_with_mixed_currencies_cannot_be_paid(client, db, provider, make_cart):
    cart = make_cart(items=((1, "45.00", "USD"), (1, "10.00", "EUR")))

    response = start_payment(client, cart.id)

    assert_error(response, 422, "mixed_currencies")
    assert payments_of(db, cart) == []
    assert provider.charges == []


def test_cart_with_zero_total_cannot_be_paid(client, db, provider, make_cart):
    cart = make_cart(items=((1, "0.00", "USD"),))

    response = start_payment(client, cart.id)

    assert_error(response, 422, "nothing_to_pay")
    assert payments_of(db, cart) == []
    assert provider.charges == []


def test_cart_owner_without_payment_method_cannot_pay(client, db, provider, make_cart):
    cart = make_cart(token=None)

    response = start_payment(client, cart.id)

    assert_error(response, 422, "no_payment_method")
    assert payments_of(db, cart) == []
    assert provider.charges == []


def test_unknown_cart_is_not_found(client):
    assert_error(start_payment(client, uuid.uuid4()), 404, "cart_not_found")


def test_malformed_cart_id_is_not_found(client):
    assert_error(start_payment(client, "not-a-uuid"), 404, "cart_not_found")
