import pytest

from app.models import IllegalTransition, Payment, PaymentStatus


def test_pending_payment_can_succeed():
    payment = Payment(status=PaymentStatus.PENDING)

    payment.mark_succeeded("ch_123")

    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.provider_reference == "ch_123"


def test_pending_payment_can_fail():
    payment = Payment(status=PaymentStatus.PENDING)

    payment.mark_failed("card_declined")

    assert payment.status == PaymentStatus.FAILED
    assert payment.failure_reason == "card_declined"


@pytest.mark.parametrize("settled_status", [PaymentStatus.SUCCEEDED, PaymentStatus.FAILED])
def test_settled_payment_cannot_change(settled_status):
    payment = Payment(status=settled_status)

    with pytest.raises(IllegalTransition):
        payment.mark_succeeded("ch_123")
    with pytest.raises(IllegalTransition):
        payment.mark_failed("card_declined")

    assert payment.status == settled_status
    assert payment.provider_reference is None
    assert payment.failure_reason is None
