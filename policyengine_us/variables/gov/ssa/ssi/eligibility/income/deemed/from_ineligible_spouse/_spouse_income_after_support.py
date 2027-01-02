"""An ineligible spouse's income before child allocations, net of support paid."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _monthly_earned_income(person, period, spouse, wage_month=None):
    average = person("ssi_earned_income_after_spousal_loss", period)
    # Read the input for cache invalidation, but ignore carried-over pay.
    wages = person("monthly_employment_income", period)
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
    earned = person("ssi_earned_income", year).astype(np.float64)
    annual = person("employment_income", year).astype(np.float64)
    premiums = max_(0, person("pre_tax_health_insurance_premiums", year))
    annual_net = annual - min_(max_(0, annual), premiums)
    monthly_net = wages.astype(np.float64)
    if wage_month is not None:
        index = wage_month.start.month - 1 if wage_month.this_year == year else 0
        monthly_net = pay[index]
    if np.any(premiums > 0):
        # Settle the lowest wages first. Each capped month leaves its
        # unused share for the remaining months, separately for each person.
        paid = np.maximum(pay, 0)
        remaining = np.minimum(premiums, paid.sum(axis=0))
        for i, amount in enumerate(np.sort(paid, axis=0)):
            share = remaining / (MONTHS_IN_YEAR - i)
            remaining -= np.minimum(amount, share)
        monthly_net = max_(0, monthly_net - share)
    if wage_month is not None and wage_month.this_year != year:
        # A prior November or December can be entered on its own. Ignore
        # carried values and keep January's net pay for each missing entry.
        prior = person("monthly_employment_income", wage_month)
        if has_input_for_period(
            person.simulation, "monthly_employment_income", wage_month
        ):
            monthly_net = where(prior >= 0, prior, monthly_net)
    # SI 00820.210 B.2.c also deducts the claimant's excess business loss.
    loss = min_(0, earned[np.maximum(spouse, 0)])
    adjusted = monthly_net + (earned - annual_net + loss) / MONTHS_IN_YEAR
    # A missing entry is -1. Explicit zero replaces the average.
    return where((spouse >= 0) & complete, max_(0, adjusted), average)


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
