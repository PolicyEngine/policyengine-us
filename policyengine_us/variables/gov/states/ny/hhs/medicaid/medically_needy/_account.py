"""Apply NY Medicaid nonpayable expenses before eligible bills or deposits.

New York Medicaid Reference Guide, Income, PDF pages 200-202 and
96 ADM-15, PDF pages 7-8,13,16-17. A paid amount expires after six months.
An unpaid amount requires continuing liability and coverage (PDF page 6).
"""

from typing import NamedTuple

from policyengine_us.model_api import *


class MonthlyAccount(NamedTuple):
    due: np.ndarray
    satisfied: np.ndarray
    before_claims_credit: np.ndarray
    claims_balance: np.ndarray
    applied_credit: np.ndarray


def covers(available, required):
    """Compare money at cent precision after combining monthly amounts."""
    return np.round(available.astype(float), 2) >= np.round(required.astype(float), 2)


def inside_election(person, period, max_months, *, include_automatic=True):
    """Exclude overlaps with declared periods and automatic full awards."""
    continuing = np.zeros(person.count, dtype=bool)
    # Check starts in chronological order so a bill in an earlier award
    # cannot restart that award. Months without submissions terminate the
    # lookback in the six-month test before it calls this function.
    for offset in reversed(range(1, max_months)):
        start = period.offset(-offset, "month")
        term = person("ny_medicaid_excess_income_budget_months", start)
        continuing = continuing | (term > offset)
        if include_automatic:
            automatic = (term == 0) & person(
                "ny_medicaid_excess_income_six_month_test", start
            )
            continuing = continuing | automatic
    return continuing


def budget_months(person, start, length):
    """Project December's liability when next year's household is missing."""
    for offset in range(length):
        month = start.offset(offset, "month")
        excess = person("ny_medicaid_family_medically_needy_spend_down", month)
        if month.start.year == start.start.year:
            last_excess = excess
            supplied = True
        else:
            supplied = person.household("state_code", month.this_year) == StateCode.NY
            excess = where(supplied, excess, last_excess)
        yield month, excess, supplied


def monthly_account(person, period, parameters):
    """Replay current and preceding calendar years for multi-period bills."""
    p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
    months = (
        period.this_year.offset(-1, "year").get_subperiods(MONTH)
        + period.this_year.get_subperiods(MONTH)[: period.start.month]
    )
    paid = []
    unpaid = np.zeros(person.count)
    reconciled = np.zeros(person.count)
    advance = np.zeros(person.count)
    term = np.zeros(person.count, dtype=int)
    # Reconcile a six-month election once, after all its installments.
    pooled = np.zeros(person.count, dtype=bool)
    pooled_due = np.zeros(person.count)
    pooled_bills = np.zeros(person.count)
    pooled_deposits = np.zeros(person.count)
    provisional = np.zeros(person.count)
    automatic = np.zeros(person.count, dtype=int)
    active = False
    for month in months:
        new_paid = max_(person("ny_medicaid_excess_income_paid_credit", month), 0)
        new_unpaid = max_(person("ny_medicaid_excess_income_unpaid_credit", month), 0)
        reconciled = reconciled + max_(
            person("ny_medicaid_excess_income_reconciliation_credit", month), 0
        )
        deposit = max_(person("ny_medicaid_excess_income_pay_in", month), 0)
        election = person("ny_medicaid_excess_income_budget_months", month)
        bills = max_(person("medicaid_family_medically_needy_expenses", month), 0)
        # Earlier months without bills, credits or an election cannot affect this
        # month's outpatient budget. Avoid computing family income for them.
        if (
            not active
            and month != period
            and not (
                (bills + new_paid + new_unpaid + deposit + reconciled > 0)
                | (election > 0)
            ).any()
        ):
            continue
        active = True
        amount = person("ny_medicaid_family_medically_needy_spend_down", month)
        liable = amount > 0
        # Oldest qualifying payments expire first. A month without coverage
        # ends the use of the unpaid and paid balances.
        paid.append(new_paid)
        paid = paid[-int(p.paid_credit_months) :]
        for i, remaining in enumerate(paid):
            applied = min_(remaining, amount)
            paid[i] = remaining - applied
            amount = amount - applied
        unpaid = unpaid + new_unpaid
        applied = min_(unpaid, amount)
        unpaid = unpaid - applied
        due = amount - applied
        # Unlike a bill credit, an unused claims reconciliation credit
        # survives an interruption. Charge it only when it secures coverage.
        available = min_(reconciled, due)
        due = due - available
        advance = where((term > 0) & (election <= 0), advance, 0) + deposit
        term = where(election > 0, min_(election, p.full_coverage_months), term)
        # A single bill can already cover the whole period. Avoid calling
        # the elected six-month test here, which itself reads this ledger.
        submitted = bills + new_paid + new_unpaid
        candidate = (term == 0) & (automatic == 0) & (submitted > 0)
        if candidate.any():
            liability = sum(
                excess
                for _, excess, _ in budget_months(person, month, p.full_coverage_months)
            )
            award = candidate & (liability > 0) & covers(submitted, liability)
            automatic = where(award, p.full_coverage_months, automatic)
        # Only necessary expenses Medicaid cannot pay reduce a required
        # deposit. Ordinary bills can satisfy the separate expense test.
        satisfied = covers(bills, due) | covers(advance, due)
        continuous = satisfied & person("ny_medicaid_excess_income_category", month)
        # A credit is district money. Only draw the shortfall, preserving
        # money for later if the bills or cash already suffice.
        before_credit = due + available
        opening_balance = reconciled
        shortfall = max_(before_credit - max_(bills, advance), 0)
        used = where(continuous & (automatic == 0), min_(available, shortfall), 0)
        applied_credit = used
        reconciled = reconciled - used
        pooled = where(election > 0, election == p.full_coverage_months, pooled)
        if pooled.any():
            # Reserve monthly draws until closing. Where a pooled bill
            # satisfies the full term, release any excess reservation.
            # Otherwise retain the draws for successful outpatient months.
            first = election == p.full_coverage_months
            provisional = where(first, 0, provisional) + used
            pooled_due = where(first, 0, pooled_due) + before_credit
            pooled_bills = where(first, 0, pooled_bills) + bills
            pooled_deposits = where(first, 0, pooled_deposits) + deposit
            closing = pooled & (term == 1)
            gap = max_(pooled_due - max_(pooled_bills, pooled_deposits), 0)
            funds = reconciled + provisional
            draw = where(covers(funds, gap), min_(gap, funds), provisional)
            reconciled = where(closing, funds - draw, reconciled)
            applied_credit = where(pooled, where(closing, draw, 0), used)
            pooled = pooled & ~closing
        if month == period:
            return MonthlyAccount(
                due,
                satisfied,
                before_credit,
                opening_balance,
                applied_credit,
            )
        paid = [where(continuous, balance, 0) for balance in paid]
        unpaid = where(continuous & liable, unpaid, 0)
        advance = max_(advance - (before_credit - used), 0)
        term = max_(term - 1, 0)
        automatic = max_(automatic - 1, 0)
