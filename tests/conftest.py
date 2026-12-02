import os
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app import DEFAULT_DATABASE_URL, create_app
from app.models import Cart, CartItem, CartStatus, PaymentMethod, Product, User
from app.provider import MockPaymentProvider

MIGRATIONS_DIR = Path(__file__).parent.parent / "migrations"
SCHEMA_MIGRATIONS = ["001_base_schema.sql", "002_payments.sql"]

DATABASE_URL = make_url(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))
TEST_DATABASE_NAME = "shop_test"
TEST_DATABASE_URL = DATABASE_URL.set(database=TEST_DATABASE_NAME)


class RecordingProvider(MockPaymentProvider):
    def __init__(self) -> None:
        self.charges: list[dict] = []

    def charge(self, **charge):
        self.charges.append(charge)
        return super().charge(**charge)


@pytest.fixture(scope="session")
def engine():
    admin_engine = create_engine(DATABASE_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME}"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE_NAME}"))
    admin_engine.dispose()

    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as connection:
        for migration in SCHEMA_MIGRATIONS:
            connection.exec_driver_sql((MIGRATIONS_DIR / migration).read_text())
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, products CASCADE"))
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def provider():
    return RecordingProvider()


@pytest.fixture
def client(db, provider):
    app = create_app(database_url=TEST_DATABASE_URL, payment_provider=provider)
    return app.test_client()


@pytest.fixture
def make_cart(db):

    def _make_cart(
        status=CartStatus.ACTIVE,
        items=((1, "45.00", "USD"), (2, "12.50", "USD")),
        token="tok_test_visa",
    ) -> Cart:
        user = User(email="alice@example.com", name="Alice")
        db.add(user)
        db.flush()

        cart = Cart(user_id=user.id, status=status)
        db.add(cart)
        db.flush()

        for quantity, unit_price, currency in items:
            product = Product(name="Product", price=Decimal(unit_price), currency=currency)
            db.add(product)
            db.flush()
            db.add(
                CartItem(
                    cart_id=cart.id,
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=Decimal(unit_price),
                )
            )

        if token is not None:
            db.add(PaymentMethod(user_id=user.id, provider_token=token, is_default=True))

        db.commit()
        return cart

    return _make_cart
