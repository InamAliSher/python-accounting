"""Regression tests for configurable amount precision (M7, issue #46 and #47).

DECIMAL(13, 4) held at most 999,999,999.9999, so one billion could not be
stored. The default is now DECIMAL(19, 4) and precision/scale are
configurable in config.toml / Config.configure_precision.

Note on SQLite: SQLite does not enforce DECIMAL precision, so the
store-and-read-back test passes on SQLite even with the old type. The
column-type assertions are the gate that fails on pre-fix code; the
round-trip test proves the values survive the Python/SQLite path
exactly at the new capacity.
A round-trip at the full DECIMAL(19, 4) maximum is not asserted here:
SQLite stores a 19-digit decimal as a REAL float, which cannot hold
999999999999999.9999 exactly, so that proof belongs on MySQL/Postgres
(post-merge check, plan section 15).
"""
from datetime import datetime
from decimal import Decimal

from python_accounting.config import Config, amount_decimal, config
from python_accounting.models import (
    Account,
    Assignment,
    Balance,
    Ledger,
    LineItem,
    Tax,
    Transaction,
)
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


def test_default_precision_is_decimal_19_4():
    """The shipped default is DECIMAL(19, 4) and every amount column reads it."""
    assert config.precision == {"precision": 19, "scale": 4}
    for model, column in AMOUNT_COLUMNS:
        column_type = model.__table__.c[column].type
        assert (column_type.precision, column_type.scale) == (19, 4), (
            model.__name__,
            column,
        )


def test_configure_precision_is_honoured_by_amount_decimal(tmp_path):
    """A configured precision/scale is what amount_decimal() returns.

    Column definitions call amount_decimal() at import time, so a fresh
    configuration file is honoured by a fresh Config and by the helper;
    changing the global config after import does not rebuild columns
    that already exist (the documented import-order rule).
    """
    custom = tmp_path / "config.toml"
    custom.write_text(
        '[precision]\nprecision = 25\nscale = 2\n', encoding="utf-8"
    )
    assert Config(config_file=str(custom)).precision == {
        "precision": 25,
        "scale": 2,
    }

    config.configure_precision(precision=25, scale=2)
    try:
        column_type = amount_decimal()
        assert (column_type.precision, column_type.scale) == (25, 2)
    finally:
        config.configure_precision()


def test_one_billion_amount_stores_and_reads_back_exactly(
    session, entity, currency, post_document
):
    """Issue #46: an amount of one billion stores and reads back exactly."""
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
        CashSale, bank, sales, datetime.now(), "1000000000"
    )
    assert document.amount == Decimal("1000000000")
    amounts = [
        ledger.amount
        for ledger in document.ledgers
        if ledger.post_account_id == bank.id
    ]
    assert amounts == [Decimal("1000000000")]
    assert session.get(LineItem, next(iter(document.line_items)).id).amount == Decimal(
        "1000000000"
    )
