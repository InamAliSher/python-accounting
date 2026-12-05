# IFRS presentation mapping

This page maps the library's reports to the presentation rules in the
installed IAS 1 and IAS 7 note (`references/ifrs-ias1-ias7.md`, Deloitte
IAS Plus secondary summaries of IAS 1 Presentation of Financial
Statements and IAS 7 Statement of Cash Flows). It is a descriptive
mapping, not a claim of standards compliance: the library's reports
follow these presentation shapes, and the gaps are listed below
instead of being papered over.

Source warning, carried over from the note: both sources are secondary
summaries, not the standards themselves. A binding reading — whether a
line item is required or only permitted — needs the IFRS Accounting
Standards themselves, and is the maintainer's call, not this page's.
From 2027, IFRS 18 Presentation and Disclosure in Financial Statements
replaces IAS 1; IFRS 18 presentation is not mixed into statements for
earlier periods.

## Statement of financial position — `BalanceSheet`

IAS 1 requires assets and liabilities to be classified as current or
non-current, unless presenting them in order of liquidity is more
relevant and reliable. The library carries that distinction in its
account types (`NON_CURRENT_ASSET`, `CURRENT_ASSET`,
`NON_CURRENT_LIABILITY`, `CURRENT_LIABILITY`, alongside `INVENTORY`,
`BANK`, `RECEIVABLE`, `CONTROL`, and `PAYABLE`), and the balance sheet
groups them into `ASSETS`, `LIABILITIES`, and `EQUITY` sections.

Gap, stated plainly: the report prints the three sections, not
separate current and non-current subtotals. The data supports the
classification; the presented subtotal does not exist yet.

## Statement of profit or loss — `IncomeStatement`

IAS 1 presents all items of income and expense in profit or loss (or
in a single statement of profit or loss and other comprehensive
income), with expenses by nature or by function. The income statement
presents revenues and expenses in `OPERATING_REVENUES`,
`NON_OPERATING_REVENUES`, `OPERATING_EXPENSES`, and
`NON_OPERATING_EXPENSES` sections, a functional split, and reports
`GROSS_PROFIT`, `TOTAL_REVENUE`, and `NET_PROFIT`.

Gap, stated plainly: the library has no other comprehensive income
concept, so what it produces is profit or loss only — not a statement
of profit or loss and other comprehensive income, and OCI items are
not grouped by reclassification status because there are none.

## Statement of cash flows — `CashflowStatement`

IAS 7 requires cash flows classified as operating, investing, and
financing, and the statement to reconcile opening cash plus net cash
flow to closing cash. The cashflow statement has exactly those three
sections — operating (net profit plus receivables, payables, current
assets and liabilities, and taxation movements), investing
(non-current assets), and financing (non-current liabilities and
equity) — and reports `NET_CASH_FLOW`, `END_CASH_BALANCE`, and
`CASHBOOK_BALANCE`. The reconciliation is tested: beginning cash plus
net cash flow equals the ending cash balance, and the ending balance
agrees with the cashbook balance.

Gap, stated plainly: non-cash investing and financing transactions are
excluded from the statement (there is no cash in them to report) but
the library has no disclosure mechanism for them, so they are not
disclosed either. IAS 7 requires that disclosure.

## No offsetting

IAS 1 forbids offsetting assets against liabilities, or income against
expenses, unless another standard permits or requires it. The reports
do not net: a receivable and an equal payable appear as separate lines
in the assets and liabilities sections, and revenue and an equal
expense appear as separate lines in the income statement. This is
tested (`tests/test_ifrs_claim_mapping.py`).

## What the library does not produce

IAS 1's complete set also comprises a statement of changes in equity,
notes including significant accounting policies, and comparative
information for the prior period (with a third statement of financial
position on a retrospective restatement or reclassification). The
library produces none of those: there is no statement of changes in
equity and no notes, and while any prior period can be re-run from the
ledger (every report takes a start and end date), no comparative column
is printed alongside the current period.

## What changed

Before this mapping, the README and code comments described the reports
as "compatible with both IFRS and GAAP standards" with no trace to any
standard paragraph. That wording is softened wherever it appeared to
describe the report shapes and point here, and the tests assert the
three rules testable in code: no offsetting, cashflow classification,
and cashflow reconciliation.
