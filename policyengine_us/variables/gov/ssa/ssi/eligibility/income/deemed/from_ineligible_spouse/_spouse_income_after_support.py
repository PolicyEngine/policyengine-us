"""An ineligible spouse's income before child allocations, net of support paid."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    _entered_status,
)


def _prior_wages(person, year):
    """Keep explicit zeroes and recover a single missing paycheck per person."""
    name = "monthly_employment_income"
    pay = np.full((MONTHS_IN_YEAR, person.count), -1.0)
    for i, month in enumerate(year.get_subperiods(MONTH)):
        if has_input_for_period(person.simulation, name, month):
            pay[i] = person(name, month)
    # Situation inputs move to the pre-response wage variable at setup.
    if has_input_for_period(person.simulation, "employment_income", year) or (
        has_input_for_period(person.simulation, "employment_income_before_lsr", year)
    ):
        missing = pay < 0
        total = person("employment_income", year).astype(np.float64)
        reported = np.rint(np.maximum(pay, 0) * 100).sum(axis=0)
        remainder = (np.rint(total * 100) - reported) / 100
        recover = (missing.sum(axis=0) == 1) & (remainder >= 0)
        pay = np.where(missing & recover, remainder, pay)
    return pay


def _monthly_earned_income(person, period, spouse, wage_month=None):
    average = person("ssi_earned_income_after_spousal_loss", period)
    # Read the input for cache invalidation, but ignore carried-over pay.
    person("monthly_employment_income", period)
    if not has_input_for_period(person.simulation, "monthly_employment_income", period):
        return average

    # Replace wages before flooring business losses. SI 00820.102 C.2
    # limits pretax salary reductions to the wages in each budget.
    year = period.this_year
    months = year.get_subperiods(MONTH)
    if not all(
        has_input_for_period(person.simulation, "monthly_employment_income", month)
        for month in months
    ):
        return average
    pay = np.asarray(
        [person("monthly_employment_income", month) for month in months],
        dtype=np.float64,
    )
    complete = np.all(pay >= 0, axis=0)
    # A late peak may be recurring holiday pay. Keep the annual average
    # when the matching prior wage is unknown and October shows no rise.
    last = _prior_wages(person, year.offset(-1))
    late = ((last[-2:] < 0) & (pay[10:] > pay[:10].max(axis=0))).any(axis=0)
    level = (pay[9] > 0) & (pay[9] <= np.maximum(pay[0], pay[1]))
    complete &= ~(late & level)
    index = (wage_month or period).start.month - 1
    earlier_year = wage_month is not None and wage_month.this_year != year
    adjusted = _net_budget_earnings(
        person, year, spouse, pay, 0 if earlier_year else index, year, pay
    )
    if earlier_year:
        # January may have an extra payday. Prefer a lower positive
        # February wage only when the prior budget wage is missing.
        february = _net_budget_earnings(person, year, spouse, pay, 1, year, pay)
        adjusted = where((pay[1] > 0) & (pay[1] < pay[0]), february, adjusted)
        if np.any(last[index] >= 0):
            earlier = _net_budget_earnings(
                person, wage_month.this_year, spouse, last, index, year, pay
            )
            adjusted = where(last[index] >= 0, earlier, adjusted)
    return where((spouse >= 0) & complete, max_(0, adjusted), average)


def _net_budget_earnings(person, year, spouse, pay, index, payment_year, payment_pay):
    # 416.1111(b) allocates annual business earnings within their own year.
    earned = person("ssi_earned_income", year).astype(np.float64)
    annual = person("employment_income", year).astype(np.float64)
    premiums = max_(0, person("pre_tax_health_insurance_premiums", year))
    annual_net = annual - min_(max_(0, annual), premiums)
    monthly_net = pay[index]
    # Recover business income using the actual annual deduction above.
    # If last year's premium is unknown, carry back the payment year's
    # monthly share, even when only two prior wages were entered.
    if year != payment_year:
        own = _entered_status(person, year, "pre_tax_health_insurance_premiums")
        premiums = where(
            own,
            premiums,
            max_(0, person("pre_tax_health_insurance_premiums", payment_year)),
        )
        pay = where(own, pay, payment_pay)
    if np.any(premiums > 0):
        # Settle the lowest wages first. Each capped month leaves its
        # unused share for the remaining months, separately for each person.
        paid = np.maximum(pay, 0)
        remaining = np.minimum(premiums, paid.sum(axis=0))
        for i, amount in enumerate(np.sort(paid, axis=0)):
            share = remaining / (MONTHS_IN_YEAR - i)
            remaining -= np.minimum(amount, share)
        monthly_net = max_(0, monthly_net - share)
    # SI 00820.210 B.2.c also deducts the claimant's excess business loss.
    loss = min_(0, earned[np.maximum(spouse, 0)])
    return monthly_net + (earned - annual_net + loss) / MONTHS_IN_YEAR


def ineligible_spouse_income_after_support(
    person, period, *, unearned=None, earned=None, support=None
):
    """Return the co-resident ineligible spouse's monthly unearned and earned
    income, less the support the spouse pays, for each claimant.

    20 CFR 416.1163(a) determines the ineligible spouse's income "using the
    appropriate exclusions in § 416.1161(a)", before the allocations for
    ineligible children in (b) and the comparison in (d). 416.1161(a)(10)
    excludes "income used to comply with the terms of court-ordered support,
    or support payments enforced under title IV-D of the Act". POMS SI
    01320.145 C.3 deducts the support "first from gross unearned income" and
    uses "any remaining balance to reduce gross earned income".

    The spouse's child support and alimony expenses are treated as such
    payments. A claimant with no ineligible spouse gets zero for both.

    ``unearned``, ``earned`` and ``support`` replace each person's own monthly
    amounts, for a program that needs them unrounded.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[
        safe_spouse
    ]
    if unearned is None:
        unearned = person("ssi_unearned_income", period)
    if earned is None:
        earned = _monthly_earned_income(person, period, spouse)
    if support is None:
        # Annual expenses read for a month come back as a twelfth of the year.
        support = add(person, period, ["child_support_expense", "alimony_expense"])
    unearned, earned = unearned[safe_spouse], earned[safe_spouse]
    support = max_(0, support)[safe_spouse]
    unearned_after_support = max_(0, unearned - support)
    remaining_support = max_(0, support - unearned)
    earned_after_support = max_(0, earned - remaining_support)
    return (
        where(has_ineligible_spouse, unearned_after_support, 0),
        where(has_ineligible_spouse, earned_after_support, 0),
    )
