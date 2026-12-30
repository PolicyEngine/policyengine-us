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
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.va_medicaid_medically_needy_youth_status import (
    va_youth_budget,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    budget_value,
    has_utah_parent_test,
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
    window = np.zeros(person.count, dtype=int)
    elect = person("medicaid_family_medically_needy_elect_six_months", period)
    for code, mask, p in schedules(person, months[0], parameters):
        n = (
            np.where(elect, p.elected_months, p.months)
            if "elected_months" in p
            else p.months
        )
        length = np.where(mask, n, length)
        active = active | mask
        if "retroactive_months" in p:
            window = np.where(mask, p.retroactive_months, window)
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
    wi = state == "WI"
    if wi.any():
        # BadgerCare Plus 17.2.3 and 17.3.2. Keep assistance-group
        # income for entry. Only positive monthly excesses from the
        # narrower deductible unit contribute to the six-month total.
        for i, month in enumerate(months):
            income = person(
                "wi_medicaid_family_medically_needy_deductible_income", month
            )
            limit = budget_value(
                person, month, parameters, medicaid_family_medically_needy_income_limit
            )
            net[i, wi] = np.maximum(income[wi].astype(float) - limit[wi], 0)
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
                | person("ar_medicaid_medically_needy_caretaker", month)
                | person("is_pregnant", period)
            )
            omit = (
                (state == "AR")
                & ~covered
                & person("medicaid_family_medically_needy_retroactive", month)
            )
            net[i] = np.where(omit, 0, net[i])
            bills[i] = np.where(omit, 0, bills[i])
    retro = retroactive_budget(
        person, period, parameters, state, first, window, net, bills
    )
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
        regular = active & (i + 1 >= first)
        if retro is not None:
            selected, retro_due, retro_paid = retro
            regular = regular | selected[i]
            yield (
                regular,
                np.where(selected[i], retro_due[i], due),
                np.where(selected[i], retro_paid[i], np.round(paid, 2)),
                start,
            )
        else:
            yield regular, due, np.round(paid, 2), start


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


def family_coverage(
    person, period, parameters, *, through_month=None, reported_only=False
):
    """Return a month and direct status or annual months, direct and carry-in status."""
    state = person.household("state_code_str", period)
    pregnancy = person("is_pregnant", period)
    annual_parent = person("is_medically_needy_caretaker_for_medicaid", period)
    ar = state == "AR"
    ut = state == "UT"
    monthly_utah = ut.any() and has_utah_parent_test(period, parameters)
    wi = state == "WI"
    wi_met = np.zeros(person.count, dtype=bool)
    va = state == "VA"
    if va.any():
        va_policy = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.VA
        va_remaining = np.zeros(person.count, dtype=int)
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
        parent = annual_parent
        if ar.any():
            parent = np.where(
                ar,
                person("ar_medicaid_medically_needy_caretaker", month),
                annual_parent,
            )
        if monthly_utah:
            # Utah 345 B.2. A single qualifying month cannot open
            # a spenddown in another month with no deprivation.
            parent = np.where(
                ut,
                annual_parent & person("ut_medicaid_deprived_child_parent", month),
                parent,
            )
        pregnant = groups.pregnant[state].astype(bool) & pregnancy
        child = groups.child.child[state].astype(bool) & (
            (person("age_in_month", month) < groups.child.age_limit[state])
            | person("is_medicaid_medically_needy_student", month)
        )
        if va.any():
            youth, _ = va_youth_budget(person, month, parameters)
            child = child | (va & youth)
        category = child | parent | pregnant
        qualifies = np.zeros(person.count, dtype=bool)
        direct = np.zeros(person.count, dtype=bool)
        budget = next(budgets, None)
        if budget is not None:
            active, due, paid, start = budget
            qualifies = (
                category
                & active
                & (paid >= due)
                & person("medicaid_family_medically_needy_financially_eligible", month)
            )
            if wi.any():
                # BadgerCare Plus 17.3.1 protects an admitted child to
                # the end of the deductible period. Retest on renewal.
                wi_met = wi & child & active & (qualifies | (wi_met & ~start))
                qualifies = qualifies | wi_met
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
        if va.any() and va_policy.child_continuous_months:
            # DMAS M0330.803 and M1510.102. The first covered month
            # counts toward the protected year. A later spenddown
            # budget does not restart that clock during protection.
            under_limit = va & (
                person("age_in_month", month) < va_policy.child_continuous_age_limit
            )
            ends = person("va_medicaid_medically_needy_child_protection_ended", month)
            va_remaining = np.where(under_limit & ~ends, va_remaining, 0)
            carried = (va_remaining > 0) | (
                under_limit
                & ~ends
                & person("va_medicaid_medically_needy_child_continuation", month)
            )
            earlier = earlier | carried
            begin = under_limit & child & qualifies & ~carried & ~ends
            va_remaining = np.maximum(
                np.where(begin, va_policy.child_continuous_months, va_remaining) - 1, 0
            )
        any_direct = any_direct | (direct & after_transition & ~protected & ~earlier)
        protected = protected | (pregnant & qualifies)
        covered = (qualifies | protected | earlier) & after_transition
        if through_month is not None and month == through_month:
            return covered, any_direct
        count = count + covered
    return count, any_direct, continued


def retroactive_budget(person, period, parameters, state, first, window, net, bills):
    """Return only the separate pre-application periods within this year."""
    if not ((window > 0) & (first > 1)).any():
        return None
    months = period.get_subperiods(MONTH)
    number = np.arange(1, len(months) + 1)[:, None]
    prior = (number < first) & (number >= first - window)
    selected = prior & np.stack(
        [person("medicaid_family_medically_needy_retroactive", m) for m in months]
    )
    if not selected.any():
        return None

    ia = state == "IA"
    if ia.any():
        # 441 IAC 75.8 and 76.13(3). Start at the first covered service
        # and include the remaining months before application. An adult
        # caretaker alone does not qualify for family retroactive coverage.
        groups = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        eligible = person("is_pregnant", period) | np.stack(
            [person("age_in_month", m) < groups.child.age_limit.IA for m in months]
        )
        started = np.maximum.accumulate(selected & eligible, axis=0)
        selected = np.where(ia, prior & started & eligible, selected)
    # M1330.200 evaluates the entire prior period for a first application
    # when a covered service was received in any of the prior months.
    selected = np.where(state == "VA", prior & selected.any(axis=0), selected)
    # Maryland MA Manual 900.3 considers only months with incurred costs.
    md = state == "MD"
    selected &= ~md | (bills > 0)

    # Georgia PAMMS 2671 budgets each month separately. Washington
    # WAC 182-519-0110(3)–(6) aggregates just the requested months.
    ga = state == "GA"
    total = np.where(selected, net, 0).sum(axis=0)
    due = np.maximum(np.round(np.where(ga, net, total), 2), 0)
    credits = np.where(selected, bills, 0)
    wa = state == "WA"
    if wa.any():
        for i, month in enumerate(months):
            if (wa & selected[i]).any():
                cash = np.maximum(
                    person("medicaid_family_medically_needy_pay_in", month), 0
                )
                credits[i] += np.where(wa & selected[i], cash, 0)
    # Iowa grants the whole certification period once the bills meet
    # the liability. Other multi-month budgets start when bills suffice.
    paid = np.where(ga, credits, np.cumsum(credits, axis=0))
    paid = np.round(np.where(ia, credits.sum(axis=0), paid), 2)
    # COMAR 10.09.24.09B(4)(c),(e) requires expenses strictly above
    # positive excess income only for a retroactive spenddown.
    selected &= ~md | (due == 0) | (paid > due)
    return selected, due, paid
