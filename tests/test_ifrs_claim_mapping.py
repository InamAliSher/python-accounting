# tests/test_ifrs_claim_mapping.py
# Copyright (C) 2024 - 2028 the PythonAccounting authors and contributors
# <see AUTHORS file>
#
# This module is part of PythonAccounting and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""Tests for the IFRS presentation mapping (M17).

The mapping itself lives in `docs/ifrs_mapping.md` and is descriptive,
not a claim of compliance: it is built only on the installed IAS 1 and
IAS 7 note (Deloitte IAS Plus secondary summaries), and a binding
standards reading is the maintainer's call. These tests assert the
three mapped rules that are testable in code: no offsetting, cashflow
classification into operating/investing/financing, and cashflow
reconciliation (opening cash plus net cash flow equals closing cash).
"""

from datetime import datetime

from python_accounting.models import Account
from python_accounting.reports import (
    BalanceSheet,
    CashflowStatement,
    IncomeStatement,
)
from python_accounting.transactions import (
    CashPurchase,
    CashSale,
    ClientInvoice,
    JournalEntry,
    SupplierBill,
)


def test_no_offsetting_in_reports(session, entity, currency, post_document):
    """M17 (IAS 1, no offsetting): a 100 receivable and a 100 payable
    stay separate lines. The balance sheet shows assets of 100 and
    liabilities of -100 rather than netting them to zero, and the
    income statement shows revenue of -100 and expense of 100 rather
    than netting them to zero; net profit is 0 either way, so only
    the separate lines prove the rule."""
    client = Account(
        name="Client",
        account_type=Account.AccountType.RECEIVABLE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    supplier = Account(
        name="Supplier",
        account_type=Account.AccountType.PAYABLE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    revenue = Account(
        name="Sales",
        account_type=Account.AccountType.OPERATING_REVENUE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    expense = Account(
        name="Cost of Sales",
        account_type=Account.AccountType.OPERATING_EXPENSE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    session.add_all([client, supplier, revenue, expense])
    session.flush()
    post_document(ClientInvoice, client, revenue, datetime.now(), "100")
    post_document(SupplierBill, supplier, expense, datetime.now(), "100")

    balance_sheet = BalanceSheet(session)
    assert balance_sheet.balances["ASSETS"]["Receivable"] == 100
    assert balance_sheet.balances["LIABILITIES"]["Payable"] == -100
    assert balance_sheet.totals["ASSETS"] == 100
    assert balance_sheet.totals["LIABILITIES"] == -100

    income_statement = IncomeStatement(session)
    assert income_statement.totals["OPERATING_REVENUES"] == -100
    assert income_statement.totals["OPERATING_EXPENSES"] == 100
    assert income_statement.result_amounts["NET_PROFIT"] == 0


def test_cashflow_classification(session, entity, currency, post_document):
    """M17 (IAS 7): cash flows land in the right classification. A 200
    cash sale is operating (net profit 200, no receivables, payables,
    or tax movements); a 100 cash purchase of a non-current asset is
    investing (-100); a 50 journal entry crediting equity is financing
    (+50). The net cash flow is 200 - 100 + 50 = 150."""
    bank = Account(
        name="Bank",
        account_type=Account.AccountType.BANK,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    revenue = Account(
        name="Sales",
        account_type=Account.AccountType.OPERATING_REVENUE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    asset = Account(
        name="Plant",
        account_type=Account.AccountType.NON_CURRENT_ASSET,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    equity = Account(
        name="Capital",
        account_type=Account.AccountType.EQUITY,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    session.add_all([bank, revenue, asset, equity])
    session.flush()
    post_document(CashSale, bank, revenue, datetime.now(), "200")
    post_document(CashPurchase, bank, asset, datetime.now(), "100")
    post_document(JournalEntry, equity, bank, datetime.now(), "50")

    statement = CashflowStatement(session)

    assert statement.totals["OPERATING_CASH_FLOW"] == 200
    assert statement.balances["OPERATING_CASH_FLOW"]["Net Profit"] == 200
    assert statement.totals["INVESTMENT_CASH_FLOW"] == -100
    assert statement.balances["INVESTMENT_CASH_FLOW"]["Non Current Assets"] == -100
    assert statement.totals["FINANCING_CASH_FLOW"] == 50
    assert statement.balances["FINANCING_CASH_FLOW"]["Equity"] == 50
    assert statement.totals["NET_CASH_FLOW"] == 150


def test_cashflow_reconciliation(session, entity, currency, post_document):
    """M17 (IAS 7): the statement reconciles. With no opening cash,
    beginning cash (0) plus net cash flow (150) equals the ending cash
    balance (150), and the ending balance agrees with the cashbook
    balance (the bank account's closing balance of 150)."""
    bank = Account(
        name="Bank",
        account_type=Account.AccountType.BANK,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    revenue = Account(
        name="Sales",
        account_type=Account.AccountType.OPERATING_REVENUE,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    asset = Account(
        name="Plant",
        account_type=Account.AccountType.NON_CURRENT_ASSET,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    equity = Account(
        name="Capital",
        account_type=Account.AccountType.EQUITY,
        currency_id=currency.id,
        entity_id=entity.id,
    )
    session.add_all([bank, revenue, asset, equity])
    session.flush()
    post_document(CashSale, bank, revenue, datetime.now(), "200")
    post_document(CashPurchase, bank, asset, datetime.now(), "100")
    post_document(JournalEntry, equity, bank, datetime.now(), "50")

    statement = CashflowStatement(session)

    beginning = statement.balances["NET_CASH_FLOW"]["Beginning Cash Balance"]
    net = statement.balances["NET_CASH_FLOW"]["Net Cash Flow"]
    assert beginning == 0
    assert net == 150
    assert beginning + net == statement.result_amounts["END_CASH_BALANCE"]
    assert statement.result_amounts["END_CASH_BALANCE"] == 150
    assert (
        statement.result_amounts["CASHBOOK_BALANCE"]
        == statement.result_amounts["END_CASH_BALANCE"]
    )
