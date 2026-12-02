class StartPaymentError(Exception):
    code: str
    message: str

    def __init__(self) -> None:
        super().__init__(self.message)


class CartNotFound(StartPaymentError):
    code = "cart_not_found"
    message = "No cart with this id exists."


class CartNotActive(StartPaymentError):
    code = "cart_not_active"
    message = "Only an active cart can be paid for."


class PaymentInProgress(StartPaymentError):
    code = "payment_in_progress"
    message = "This cart already has a payment that is pending or has just succeeded."


class CartEmpty(StartPaymentError):
    code = "cart_empty"
    message = "The cart has no items to pay for."


class NothingToPay(StartPaymentError):
    code = "nothing_to_pay"
    message = "The cart's total is not greater than zero."


class MixedCurrencies(StartPaymentError):
    code = "mixed_currencies"
    message = "The cart has products in more than one currency."


class NoPaymentMethod(StartPaymentError):
    code = "no_payment_method"
    message = "The cart's owner has no default payment method."


class PaymentOutcomeUnknown(StartPaymentError):
    code = "provider_unavailable"
    message = "The payment provider gave no definite answer. The payment is still pending."
