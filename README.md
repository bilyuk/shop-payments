# Shop payments

Python 3.13, Flask, SQLAlchemy, PostgreSQL. The payment provider is a mock.

## Run

```sh
docker compose up -d --wait db
uv run flask run
```

Postgres applies the files in `migrations/` on first start. To reset the database:

```sh
docker compose down -v && docker compose up -d --wait db
```

The app reads `DATABASE_URL`; the default matches `docker-compose.yml`.

## Tests

```sh
docker compose up -d --wait db
uv run pytest
```

Tests use a separate `shop_test` database, recreated on every run.

## Endpoint

`POST /carts/{cart_id}/payments`, no body. Charges the cart owner's default
payment method for the cart total.

```sh
# Alice, succeeds
curl -i -X POST http://localhost:5000/carts/c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1/payments
# Bob, card refused
curl -i -X POST http://localhost:5000/carts/c2c2c2c2-c2c2-c2c2-c2c2-c2c2c2c2c2c2/payments
```

| Outcome | Status | Body |
|---|---|---|
| Payment succeeded, cart is checked out | 201 | the payment |
| Provider refused the card, cart stays active | 402 | the payment |
| No such cart, or the id is not a UUID | 404 | `cart_not_found` |
| Cart is checked out or abandoned | 409 | `cart_not_active` |
| Another payment for the cart is pending or has just succeeded | 409 | `payment_in_progress` |
| Cart is empty | 422 | `cart_empty` |
| Products in more than one currency | 422 | `mixed_currencies` |
| Cart total is zero | 422 | `nothing_to_pay` |
| Owner has no default payment method | 422 | `no_payment_method` |
| Provider gave no definite answer, payment stays pending | 502 | `provider_unavailable` |

Error body:

```json
{"error": {"code": "cart_not_active", "message": "Only an active cart can be paid for."}}
```

The mock provider decides by token prefix: `tok_fail_` refuses the card,
`tok_error_` is unavailable, anything else succeeds.

## Assumptions

- No authentication. Whoever knows the cart id can start its payment.
- The owner's default payment method is charged. If several are marked default, the newest one.
- The total is the sum of `quantity * unit_price` over the cart items. `app/totals.py` stands in for the existing total calculation service.
- A cart has products in one currency only.
- A successful payment checks the cart out. A refused card leaves the cart active, so it can be paid again.
- If the provider gives no definite answer, the payment stays pending and blocks another charge for the cart until it is resolved.
