from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    reported_nonparent,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
    chart_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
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
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331",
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
        gross_unearned = spm_unit.sum(
            where(counts_income(person, period), gross, support)
        )
        child_support = spm_unit.sum(support)
        child_support_deduction = min_(child_support, p.child_support_deduction)

        allocated = dependent_allocation(spm_unit, period, parameters)
        # Child support deductions cannot offset the relative's contribution.
        net = max_(gross_unearned - allocated - child_support_deduction, 0)
        return net + _claim_income(spm_unit, period, parameters(period).gov)


def _claim_income(spm_unit, period, gov):
    """IV D(1) and II F(2)(a): count each claimed child only once."""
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
    filer = (
        excluded
        & person("is_tax_unit_head_or_spouse", year)
        & (person("age", year) >= limit.non_student)
    )
    dependent = (
        person("me_tanf_is_assistance_unit_member", period)
        & person("is_tax_unit_dependent", year)
        & chart_child(person, period, limit)
    )
    first, second = tax_unit_parent_indices(person, year)
    identified = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    nonparent = reported_nonparent(person, year)
    claimed = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.tax_unit):
        claimed |= (
            (row >= 0)
            & filer[row]
            & (first != row)
            & (second != row)
            & (identified | nonparent[row])
        )
    children = spm_unit.sum(dependent & claimed).astype(int)
    return rate * chart_amount(tanf, tanf.standard_of_need, children, True)
