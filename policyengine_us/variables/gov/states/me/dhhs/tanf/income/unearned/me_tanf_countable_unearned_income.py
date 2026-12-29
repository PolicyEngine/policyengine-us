from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    may_live_with_parent,
    reported_nonparent,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
    chart_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    tax_unit_parent_indices,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.unearned.me_tanf_cash_gifts import (
    cash_gift_receipts,
)


class me_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 22 M.R.S. Section 3762: First $50/month of child support
        # is excluded from income calculations
        p = parameters(period).gov.states.me.dhhs.tanf

        person = spm_unit.members
        support = person("child_support_received", period.this_year) / 12
        gross = person("me_tanf_gross_unearned_income", period)
        # Rule 120A IV E(4): preserve support whoever reports it.
        counted = counts_income(person, period)
        gross_unearned = spm_unit.sum(where(counted, gross, support))
        child_support = spm_unit.sum(support)
        child_support_deduction = min_(child_support, p.child_support_deduction)

        allocated = dependent_allocation(spm_unit, period, parameters)
        # A gift to somebody whose income doesn't count takes no exclusion.
        gifts = counted * cash_gift_receipts(person, period)
        household_gifts = spm_unit.household.sum(gifts)
        preceding_gifts = sum(
            spm_unit.household.sum(
                counted * cash_gift_receipts(person, period.offset(-months))
            )
            for months in (1, 2)
        )
        remaining = max_(p.income.cash_gift_exclusion - preceding_gifts, 0)
        # Share the remaining household exclusion in proportion to current gifts.
        household_exclusion = min_(household_gifts, remaining)
        unit_gifts = spm_unit.sum(gifts)
        gift_exclusion = (
            household_exclusion
            * unit_gifts
            / where(household_gifts > 0, household_gifts, 1)
        )

        # Neither deduction can offset the relative's contribution.
        net = max_(
            gross_unearned - allocated - child_support_deduction - gift_exclusion, 0
        )
        return net + _claim_income(spm_unit, period, parameters(period).gov)


def _claim_income(spm_unit, period, gov):
    """Count a claim only if no parent is present and every filer is a nonparent."""
    tanf = gov.states.me.dhhs.tanf
    rate = tanf.income.claim_rate
    if not rate:
        return 0
    person = spm_unit.members
    year = period.this_year
    excluded = person("me_tanf_excluded_from_assistance_group", period)
    if not np.any(excluded):
        return 0
    # Core can put everyone on one default return when none was supplied.
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    if situation and "people" in situation and not situation.get("tax_units"):
        return 0
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    filer = person("is_tax_unit_head_or_spouse", year)
    claimant = excluded & filer & (person("age", year) >= limit.non_student)
    dependent = (
        person("me_tanf_is_assistance_unit_member", period)
        & person("is_tax_unit_dependent", year)
        & chart_child(person, period, limit)
    )
    first, second = tax_unit_parent_indices(person, year)
    home_first, home_second = co_resident_parent_indices(person, year)
    no_parent = (first < 0) & (second < 0) & (home_first < 0) & (home_second < 0)
    identified = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    all_nonparents = ~person.tax_unit.any(
        filer & ~reported_nonparent(person, year)
    ) & ~may_live_with_parent(person, year, limit)
    claimed = person.tax_unit.any(claimant) & no_parent & (identified | all_nonparents)
    children = spm_unit.sum(dependent & claimed).astype(int)
    return rate * chart_amount(tanf, tanf.standard_of_need, children, True)
