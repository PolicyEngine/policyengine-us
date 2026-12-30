"""Count months once, keeping a payment in its assigned budget."""

import numpy as np
from policyengine_us.model_api import MONTH, MONTHS_IN_YEAR, has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.transitional.medicaid_transitional_coverage_fraction import (
    transitional_months,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_income import (
    medicaid_family_medically_needy_income,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_income_limit import (
    medicaid_family_medically_needy_income_limit,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    budget_value,
    schedules,
)


def spenddown_budgets(person, period, parameters):
    """Return required amounts and bill credits for each month of a budget.

    Income is projected over the budget. Costs accrue by month of use.
    If an application starts late in the calendar year, use the last
    projected monthly excess for future months in the same budget.
    """
    months = period.get_subperiods(MONTH)
    state = person.household("state_code_str", period)
    length = np.ones(person.count, dtype=int)
    active = np.zeros(person.count, dtype=bool)
    elect = person("medicaid_family_medically_needy_elect_six_months", period)
    for code, mask, p in schedules(person, months[0], parameters):
        n = (
            np.where(elect, p.elected_months, p.months)
            if "elected_months" in p
            else p.months
        )
        length = np.where(mask, n, length)
        active = active | mask
    if not active.any():
        return
    first = np.maximum(
        person("medicaid_family_medically_needy_budget_start_month", period), 1
    )
    net = np.stack(
        [
            budget_value(
                person, m, parameters, medicaid_family_medically_needy_income
            ).astype(float)
            - budget_value(
                person, m, parameters, medicaid_family_medically_needy_income_limit
            ).astype(float)
            for m in months
        ]
    )
    bills = np.stack(
        [
            np.maximum(person("medicaid_family_medically_needy_expenses", month), 0)
            for month in months
        ]
    ).astype(float)
    if (state == "KY").any():
        # MS 2700 permits any one, two or three requested retroactive months.
        selected = np.stack(
            [
                person("medicaid_family_medically_needy_retroactive", month)
                for month in months
            ]
        )
        omit = (state == "KY") & ~selected
        net = np.where(omit, 0, net)
        bills = np.where(omit, 0, bills)
        # Anchor the quarter at the first selected month, even across March/April.
        first = np.where(
            state == "KY", np.maximum(first, np.argmax(selected, axis=0) + 1), first
        )
    if (state == "AR").any():
        # O-165 and O-740 exclude months before categorical eligibility
        # begins from a retroactive quarter, including the August 2026 change.
        for i, month in enumerate(months):
            groups = parameters(
                month
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
            covered = (
                (person("age_in_month", month) < groups.child.age_limit.AR)
                | person("is_medically_needy_caretaker_for_medicaid", period)
                | person("is_pregnant", period)
            )
            omit = (
                (state == "AR")
                & ~covered
                & person("medicaid_family_medically_needy_retroactive", month)
            )
            net[i] = np.where(omit, 0, net[i])
            bills[i] = np.where(omit, 0, bills[i])
    due = np.zeros(person.count)
    paid = np.zeros(person.count)
    pay_in = np.isin(state, ["KS", "MT", "UT", "WA"]) | ((state == "MN") & ~elect)
    for i, month in enumerate(months):
        start = (i + 1 >= first) & ((i + 1 - first) % length == 0)
        if start.any():
            projected = sum(
                np.where(
                    (length > j) & ((state != "KY") | (i + j < MONTHS_IN_YEAR)),
                    net[min(i + j, MONTHS_IN_YEAR - 1)],
                    0,
                )
                for j in range(int(length.max()))
            )
            # He-W 878.01(i) uses the monthly excess at the election.
            projected = np.where((state == "NH") & elect, length * net[i], projected)
            due = np.where(start, np.maximum(np.round(projected, 2), 0), due)
        # Iowa eligibility begins on the first day of the met certification
        # period even when the last bill is incurred in its second month.
        iowa = state == "IA"
        current = np.where(iowa, 0, bills[i])
        if (start & iowa).any():
            term = int(length[iowa][0])
            current = np.where(start & iowa, bills[i : i + term].sum(axis=0), current)
        cash = np.maximum(person("medicaid_family_medically_needy_pay_in", month), 0)
        if (state == "MT").any():
            # ARM 37.82.1107(3). Only the medical expense option gets the
            # living allowance. A cash payment and the allowance cannot stack.
            allowance = parameters(
                month
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.MT.living_allowance
            credit = np.where(state == "MT", allowance, 0)
            due = np.maximum(due - credit, 0)
            cash = np.maximum(cash - credit, 0)
        paid = np.where(start, 0, paid) + current + np.where(pay_in, cash, 0)
        yield active & (i + 1 >= first), due, np.round(paid, 2)


def reported_budget(person, month, state):
    """Require the applicant's own report for this month and state program."""
    reported = np.zeros(person.count, dtype=bool)
    for mask, name in (
        (state == "TX", "tx_medicaid_family_medically_needy_income"),
        (state == "NY", "ny_medicaid_family_medically_needy_income"),
        (~np.isin(state, ["TX", "NY"]), "medicaid_family_medically_needy_income"),
    ):
        if mask.any() and has_input_for_period(person.simulation, name, month):
            # Flat situations supply the whole array directly. Only
            # per-person situations have sparse input markers.
            marker = f"{name}_entered"
            supplied = (
                person(marker, month)
                if has_input_for_period(person.simulation, marker, month)
                else True
            )
            reported = reported | (mask & supplied)
    return reported


def family_coverage(person, period, parameters, *, reported_only=False):
    """Count qualifying months and identify direct and carried-in coverage."""
    state = person.household("state_code_str", period)
    pregnancy = person("is_pregnant", period)
    parent = person("is_medically_needy_caretaker_for_medicaid", period)
    any_direct = np.zeros(person.count, dtype=bool)
    continued = np.zeros(person.count, dtype=bool)
    protected = np.zeros(person.count, dtype=bool)
    count = np.zeros(person.count, dtype=int)
    fl = state == "FL"
    tx = state == "TX"
    family_months = transitional_months(person, period)
    budgets = spenddown_budgets(person, period, parameters)
    for month in period.get_subperiods(MONTH):
        groups = parameters(
            month
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        pregnant = groups.pregnant[state].astype(bool) & pregnancy
        child = groups.child.child[state].astype(bool) & (
            person("age_in_month", month) < groups.child.age_limit[state]
        )
        category = child | parent | pregnant
        qualifies = np.zeros(person.count, dtype=bool)
        direct = np.zeros(person.count, dtype=bool)
        budget = next(budgets, None)
        if budget is not None:
            active, due, paid = budget
            qualifies = (
                category
                & active
                & (paid >= due)
                & person("medicaid_family_medically_needy_financially_eligible", month)
            )
            direct = qualifies & (due == 0)
        if fl.any():
            qualifies = qualifies | (
                fl
                & category
                & person("fl_medicaid_family_medically_needy_eligible", month)
            )
        if tx.any():
            texas = (
                tx
                & ~person("tx_medicaid_medically_needy_chip_eligible", month)
                & category
                & person("tx_medicaid_family_medically_needy_eligible", month)
            )
            qualifies = qualifies | texas
            direct = direct | (
                texas
                & (person("tx_medicaid_family_medically_needy_spend_down", month) == 0)
            )
        if (state == "NY").any():
            ny = (state == "NY") & person(
                "ny_medicaid_family_medically_needy_eligible", month
            )
            qualifies = qualifies | ny
            direct = direct | (
                ny
                & (person("ny_medicaid_family_medically_needy_spend_down", month) == 0)
            )
        earlier = groups.pregnant[state].astype(bool) & person(
            "medicaid_family_medically_needy_pregnancy_continuation", month
        )
        after_transition = month.start.month > family_months
        qualifies = qualifies & after_transition
        continued = continued | (earlier & after_transition)
        if reported_only:
            # Missing income in a prior year must not create a zero-dollar
            # pregnancy budget for a verified continuation.
            reported = reported_budget(person, month, state)
            direct = direct & reported
            qualifies = qualifies & reported
        any_direct = any_direct | (direct & after_transition & ~protected & ~earlier)
        protected = protected | (pregnant & qualifies)
        count = count + ((qualifies | protected | earlier) & after_transition)
    return count, any_direct, continued
