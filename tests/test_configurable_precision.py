"""Regression tests for configurable amount precision (M7, issue #46 and #47).

DECIMAL(13, 4) held at most 999,999,999.9999, so one billion could not be
stored. The precision is configurable: `[database] amount_precision` in
`config.toml` (13 by default, up to 28) and `amount_type()` in
`python_accounting.models.base`. The default stays DECIMAL(13, 4), so
amounts below one billion work as before; raise `amount_precision`
before importing the models to store larger amounts.

Note on SQLite: SQLite does not enforce DECIMAL precision, so the
store-and-read-back test passes on SQLite even with the default type.
The column-type assertions are the gate that fails on pre-fix code; the
round-trip test proves the largest value the default precision holds
survives the Python/SQLite path exactly. One billion needs
`amount_precision` 14, raised before importing the models.
"""
from datetime import datetime
from decimal import Decimal

import pytest

from python_accounting.config import config
from python_accounting.models import (
    Account,
    Assignment,
    Balance,
    Ledger,
    LineItem,
    Tax,
    Transaction,
)
from python_accounting.models.base import amount_type
from python_accounting.transactions import CashSale

AMOUNT_COLUMNS = [
    (Transaction, "main_account_amount"),
    (Balance, "amount"),
    (Ledger, "amount"),
    (LineItem, "quantity"),
    (LineItem, "amount"),
    (Assignment, "amount"),
    (Tax, "rate"),
]


def test_default_precision_is_decimal_13_4():
    """The shipped default is DECIMAL(13, 4) and every amount column reads it."""
    assert config.database["amount_precision"] == 13
    for model, column in AMOUNT_COLUMNS:
        column_type = model.__table__.c[column].type
        assert (column_type.precision, column_type.scale) == (13, 4), (
            model.__name__,
            column,
        )


def test_amount_type_honours_configured_precision():
    """A configured precision is what amount_type() returns.

    Column definitions call amount_type() at import time, so changing
    the global config after import does not rebuild columns that
    already exist (the documented import-order rule); the helper
    itself reads the current setting.
    """
    original = config.database["amount_precision"]
    try:
        config.database["amount_precision"] = 25
        column_type = amount_type()
        assert (column_type.precision, column_type.scale) == (25, 4)
        for bad in (4, 29, True, "25"):
            config.database["amount_precision"] = bad
            with pytest.raises(ValueError):
                amount_type()
    finally:
        config.database["amount_precision"] = original


def test_largest_default_precision_amount_stores_and_reads_back_exactly(
    session, entity, currency, post_document
):
    """The largest amount the default precision holds stores exactly.

    DECIMAL(13, 4) holds at most 999,999,999.9999, so the round trip
    uses that value. One billion needs `amount_precision` 14, raised
    before the models are imported; with the default it overflows on
    MySQL and PostgreSQL, which enforce DECIMAL precision, and passes
    on SQLite only because SQLite does not enforce it.
    """
    bank = Account(
        name="Bank",
        account_type=Account.AccountType.BANK,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    sales = Account(
        name="Sales",
        account_type=Account.AccountType.OPERATING_REVENUE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    session.add_all([bank, sales])
    session.flush()

    document = post_document(
        CashSale, bank, sales, datetime.now(), "999999999.9999"
    )
    assert document.amount == Decimal("999999999.9999")
    amounts = [
        ledger.amount
        for ledger in document.ledgers
        if ledger.post_account_id == bank.id
    ]
    assert amounts == [Decimal("999999999.9999")]
    assert session.get(LineItem, next(iter(document.line_items)).id).amount == Decimal(
        "999999999.9999"
    )
