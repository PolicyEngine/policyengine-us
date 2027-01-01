from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_child_support,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
    support_paid,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    dependent_children,
    may_live_with_parent,
    reported_nonparent,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    tax_unit_parent_indices,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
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
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        income = person("me_tanf_unearned_income_person", period)
        # Rule 120A IV B(4)(b). Apply support once, to its payer only.
        income = max_(income - support_paid(person, period, parameters), 0)
        unearned = spm_unit.sum(where(counts_income(person, period), income, 0))
        allocated = dependent_allocation(spm_unit, period, parameters)
        # Apply the monthly disregard once per unit. An adult's unused
        # allocation cannot offset the child's support.
        support_cents = np.rint(annual_child_support(spm_unit, period) * 100)
        excess = max_(support_cents - 1_200 * p.child_support_deduction, 0)
        net = max_(unearned - allocated, 0) + excess / 1_200
        # Neither deduction can offset the relative's contribution.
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
    adult = person("age_in_month", period) >= limit.non_student
    # The income of a relative whose spouse is in the grant counts already.
    claimant = excluded & filer & adult & ~counts_income(person, period)
    dependent = (
        person("me_tanf_is_assistance_unit_member", period)
        & person("is_tax_unit_dependent", year)
        & dependent_children(person, period, limit)
    )
    first, second = tax_unit_parent_indices(person, year)
    home_first, home_second = co_resident_parent_indices(person, year)
    no_parent = (first < 0) & (second < 0) & (home_first < 0) & (home_second < 0)
    identified = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    all_nonparents = ~person.tax_unit.any(
        filer & ~reported_nonparent(person, year)
    ) & ~may_live_with_parent(person, year, adult)
    claimed = person.tax_unit.any(claimant) & no_parent & (identified | all_nonparents)
    children = spm_unit.sum(dependent & claimed).astype(int)
    return rate * chart_amount(tanf, tanf.standard_of_need, children, True)
