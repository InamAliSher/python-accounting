# tests/conftest.py
# Copyright (C) 2024 - 2028 the PythonAccounting authors and contributors
# <see AUTHORS file>
#
# This module is part of PythonAccounting and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

import os
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine

from python_accounting.models import (
    Account,
    Base,
    Currency,
    Entity,
    LineItem,
    Tax,
)
from python_accounting.transactions import CashPurchase
from python_accounting.database.session import get_session
from python_accounting.config import config


@pytest.fixture
def freeze_today(monkeypatch):
    """Returns a function that fixes the date the library takes to be today."""

    def freeze(year, month, day):
        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(year, month, day, 12, tzinfo=tz)

            @classmethod
            def today(cls):
                return cls.now()

        for module in (
            "python_accounting.database.accounting_functions",
            "python_accounting.database.event_listeners",
            "python_accounting.models.reporting_period",
            "python_accounting.utils.dates",
        ):
            monkeypatch.setattr(f"{module}.datetime", FixedDateTime)

    return freeze


@pytest.fixture
def engine():
    # A database URL in the environment overrides the configured one, so
    # the same suite can run against a live MySQL or Postgres database
    # (see the live-mysql and live-postgres CI jobs). Without it, the
    # suite runs against the configured default, an in-memory SQLite
    # database. The URL must point at a scratch database: when one is
    # set, the tables are dropped and recreated for every test, matching
    # the fresh-database-per-test behaviour the in-memory SQLite
    # default gives.
    database = config.database
    url = os.environ.get("DATABASE_URL") or database["url"]
    engine = create_engine(url, echo=database["echo"])
    if os.environ.get("DATABASE_URL"):
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def session(engine):
    with get_session(engine) as session:
        yield session


@pytest.fixture
def entity(session):
    entity = Entity(name="Test Entity")
    session.add(entity)
    session.commit()
    return session.get(Entity, entity.id)


@pytest.fixture
def currency(session, entity):
    currency = Currency(name="US Dollars", code="USD", entity_id=entity.id)
    session.add(currency)
    session.commit()
    return session.get(Currency, currency.id)


@pytest.fixture
def post_document(session):
    """Returns a function that posts a single line document to the given account."""

    def post(document_type, account, line_account, date, amount):
        document = document_type(
            narration="Test document",
            transaction_date=date,
            account_id=account.id,
            entity_id=account.entity_id,
        )
        session.add(document)
        session.flush()
        line = LineItem(
            narration="Test line",
            account_id=line_account.id,
            amount=Decimal(amount),
            entity_id=account.entity_id,
        )
        session.add(line)
        session.flush()
        document.line_items.add(line)
        session.flush()
        document.post(session)
        # Explicit commit: posting no longer commits the session, and
        # the callers of this fixture read the posted state (ledgers,
        # is_posted) right after posting.
        session.commit()
        return document

    return post


@pytest.fixture
def fixed_today(monkeypatch):
    """Freezes today to midday on 31 January of the current year for reports and bulk assignment."""
    year = datetime.now().year

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(year, 1, 31, 12, tzinfo=tz)

        @classmethod
        def today(cls):
            return cls.now()

    monkeypatch.setattr("python_accounting.utils.dates.datetime", FixedDateTime)
    # M9: bulk assignment no longer reads today (it stamps the receipt
    # date), so there is no assigning.datetime to freeze any more.
    return FixedDateTime.today()


@pytest.fixture
def tax_document(session, entity, currency):
    """Create persisted tax documents using the existing accounting session."""
    accounts = [
        Account(
            name=name,
            account_type=kind,
            currency_id=currency.id,
            entity_id=entity.id,
        )
        for name, kind in [
            ("Bank", Account.AccountType.BANK),
            ("Sales", Account.AccountType.OPERATING_REVENUE),
            ("Purchases", Account.AccountType.OPERATING_EXPENSE),
            ("Tax", Account.AccountType.CONTROL),
        ]
    ]
    session.add_all(accounts)
    session.flush()
    bank, sales, purchases, control = accounts

    def create(document_type, lines):
        document = document_type(
            narration="Tax summary test",
            transaction_date=datetime.now(),
            account_id=bank.id,
            entity_id=entity.id,
        )
        session.add(document)
        session.flush()
        taxes = {}
        for amount, quantity, inclusive, code, rate in lines:
            if code is not None and code not in taxes:
                tax = Tax(
                    name=code,
                    code=code,
                    rate=Decimal(rate),
                    account_id=control.id,
                    entity_id=entity.id,
                )
                session.add(tax)
                session.flush()
                taxes[code] = tax
            line = LineItem(
                narration="Tax summary line",
                account_id=(purchases if document_type is CashPurchase else sales).id,
                amount=Decimal(amount),
                quantity=Decimal(quantity),
                tax_inclusive=inclusive,
                tax_id=taxes[code].id if code is not None else None,
                entity_id=entity.id,
            )
            session.add(line)
            session.flush()
            document.line_items.add(line)
        session.flush()
        return document, control

    return create
