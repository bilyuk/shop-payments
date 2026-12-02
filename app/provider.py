import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ChargeResult:
    succeeded: bool
    reference: str | None = None
    failure_reason: str | None = None


class ProviderUnavailable(Exception):
    pass


class PaymentProvider(Protocol):
    def charge(
        self, provider_token: str, amount: Decimal, currency: str, idempotency_key: str
    ) -> ChargeResult: ...


class MockPaymentProvider:
    def charge(
        self, provider_token: str, amount: Decimal, currency: str, idempotency_key: str
    ) -> ChargeResult:
        if provider_token.startswith("tok_error_"):
            raise ProviderUnavailable("the mock provider timed out")
        if provider_token.startswith("tok_fail_"):
            return ChargeResult(succeeded=False, failure_reason="card_declined")
        return ChargeResult(succeeded=True, reference=f"ch_{uuid.uuid4().hex}")
