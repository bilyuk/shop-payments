import os

from flask import Flask
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.provider import MockPaymentProvider, PaymentProvider
from app.routes import bp

DEFAULT_DATABASE_URL = "postgresql+psycopg://shop:shop@localhost:5432/shop"


def create_app(
    database_url: str | None = None, payment_provider: PaymentProvider | None = None
) -> Flask:
    app = Flask(__name__)

    engine = create_engine(database_url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))
    app.extensions["session_factory"] = sessionmaker(engine, expire_on_commit=False)
    app.extensions["payment_provider"] = payment_provider or MockPaymentProvider()

    app.register_blueprint(bp)
    return app
