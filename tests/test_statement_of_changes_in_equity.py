# tests/test_statement_of_changes_in_equity.py
# Copyright (C) 2024 - present the PythonAccounting authors and contributors
# <see AUTHORS file>
#
# This module is part of PythonAccounting and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""Tests for the Statement of Changes in Equity (M17).

IAS 1.106 and ASC 505-10-50-2 require the movement in equity to be
shown. The figures below are hand-checked: opening balance plus
account movements plus the period's net profit equals the closing
balance, and the closing balance ties to Total Equity on the balance
sheet for the same end date.
"""

from datetime import datetime

from python_accounting.models import Account
from python_accounting.reports import BalanceSheet, StatementOfChangesInEquity
from python_accounting.transactions import (
    CashPurchase,
    CashSale,
    JournalEntry,
    SupplierBill,
)


def _account(session, entity, currency, name, account_type):
    account = Account(
        name=name,
        account_type=account_type,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    session.add(account)
    session.flush()
    return account


def test_statement_of_changes_in_equity(
    session, entity, currency, post_document
):
    """Capital of 500 and retained earnings of 50 are introduced, then
    the period earns net profit of 100 (sales 200, cost of sales 60,
    overhead 40). Opening 0, movements 550, net profit 100, closing
    650, which is Total Equity on the balance sheet."""
    bank = _account(session, entity, currency, "Bank", Account.AccountType.BANK)
    capital = _account(
        session, entity, currency, "Capital", Account.AccountType.EQUITY
    )
    retained = _account(
        session,
        entity,
        currency,
        "Retained Earnings",
        Account.AccountType.RECONCILIATION,
    )
    revenue = _account(
        session,
        entity,
        currency,
        "Sales",
        Account.AccountType.OPERATING_REVENUE,
    )
    supplier = _account(
        session, entity, currency, "Suppliers", Account.AccountType.PAYABLE
    )
    expense = _account(
        session,
        entity,
        currency,
        "Cost of Sales",
        Account.AccountType.OPERATING_EXPENSE,
    )
    overhead = _account(
        session, entity, currency, "Rent", Account.AccountType.OVERHEAD_EXPENSE
    )

    post_document(JournalEntry, capital, bank, datetime.now(), "500")
    post_document(JournalEntry, retained, bank, datetime.now(), "50")
    post_document(CashSale, bank, revenue, datetime.now(), "200")
    post_document(SupplierBill, supplier, expense, datetime.now(), "60")
    post_document(CashPurchase, bank, overhead, datetime.now(), "40")

    statement = StatementOfChangesInEquity(session)
    rows = {row["account"].name: row for row in statement.rows}
    assert rows["Capital"]["opening"] == 0
    assert rows["Capital"]["movement"] == 500
    assert rows["Capital"]["closing"] == 500
    assert rows["Retained Earnings"]["opening"] == 0
    assert rows["Retained Earnings"]["movement"] == 50
    assert rows["Retained Earnings"]["closing"] == 50

    assert statement.result_amounts["OPENING_BALANCE"] == 0
    assert statement.result_amounts["NET_PROFIT"] == 100
    assert statement.result_amounts["CLOSING_BALANCE"] == 650
    assert (
        statement.result_amounts["CLOSING_BALANCE"]
        == BalanceSheet(session).result_amounts["TOTAL_EQUITY"]
    )

    printout = str(statement)
    assert "Statement of Changes in Equity" in printout
    assert "Net profit for the period" in printout


def test_statement_of_changes_in_equity_opening_balance(
    session, entity, currency, post_document
):
    """Capital of 500 introduced in January is the opening balance of
    a February statement. A further 200 is introduced in February and
    February earns net profit of 140 (sales 200, cost of sales 60),
    so the closing balance is 500 + 200 + 140 = 840."""
    year = datetime.now().year
    bank = _account(session, entity, currency, "Bank", Account.AccountType.BANK)
    capital = _account(
        session, entity, currency, "Capital", Account.AccountType.EQUITY
    )
    revenue = _account(
        session,
        entity,
        currency,
        "Sales",
        Account.AccountType.OPERATING_REVENUE,
    )
    supplier = _account(
        session, entity, currency, "Suppliers", Account.AccountType.PAYABLE
    )
    expense = _account(
        session,
        entity,
        currency,
        "Cost of Sales",
        Account.AccountType.OPERATING_EXPENSE,
    )

    post_document(JournalEntry, capital, bank, datetime(year, 1, 5), "500")
    post_document(JournalEntry, capital, bank, datetime(year, 2, 10), "200")
    post_document(CashSale, bank, revenue, datetime(year, 2, 15), "200")
    post_document(SupplierBill, supplier, expense, datetime(year, 2, 16), "60")

    statement = StatementOfChangesInEquity(
        session, datetime(year, 2, 1), datetime(year, 3, 1)
    )
    (row,) = statement.rows
    assert row["account"].name == "Capital"
    assert row["opening"] == 500
    assert row["movement"] == 200
    assert row["closing"] == 700

    assert statement.result_amounts["OPENING_BALANCE"] == 500
    assert statement.result_amounts["NET_PROFIT"] == 140
    assert statement.result_amounts["CLOSING_BALANCE"] == 840
    assert (
        statement.result_amounts["CLOSING_BALANCE"]
        == BalanceSheet(session, datetime(year, 3, 1)).result_amounts[
            "TOTAL_EQUITY"
        ]
    )
