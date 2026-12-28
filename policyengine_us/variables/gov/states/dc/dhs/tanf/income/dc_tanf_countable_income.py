from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_receives_ssi,
)


# D.C. Code §§ 4-205.11(b), 4-205.22(b)(2), deemed parent's earnings.
DEEMED_PARENT_WORK_EXPENSE = 90


def deemed_parent_wages(person, period, parameters):
    """Check an SSI parent's wages before restoring a grant."""
    if period.start.year < FIRST_MODELED_YEAR:
        return np.zeros(person.count)
    home = person.spm_unit
    member = person("dc_tanf_is_assistance_unit_member", period)
    adult = person("is_tax_unit_head_or_spouse", period)
    child = person("dc_pap_eligible_child", period) & ~person(
        "dc_gac_eligible_child", period
    )
    parent = adult & (
        person.tax_unit.any(child) | person("is_parent", period.this_year)
    )
    hours = person("weekly_hours_worked", period.this_year)
    works = hours > 0
    applicant = ~home("is_tanf_enrolled", period)
    outside = ~member & parent & dc_tanf_receives_ssi(person, period)
    # The applicant can rely on the SSI parent's hours even if the
    # other parent works too few hours to qualify independently.
    required = parameters(period).gov.states.dc.dhs.tanf.work_requirement.required_hours
    youngest = home.min(person("age_in_month", period))
    other_hours = home.sum(member * adult * hours)
    relies_on_hours = applicant & (
        other_hours < required.single_parent.amount.calc(youngest)
    )
    # Removing a separate filer must not replace that person's income
    # with a full grant when the SSI parent has wages to deem.
    separate_filer = home.any(
        adult
        & ~member
        & ~parent
        & person.tax_unit.any(person("dc_gac_eligible_child", period))
    )
    wages = person("dc_tanf_gross_earned_income", period).astype(np.float64)
    allowance = parameters(period).gov.states.dc.dhs.tanf.standard_payment.amount["1"]
    # Apply the allowance once against net wages plus the parent's own
    # income. Support belongs to the children and is handled separately.
    other = person("dc_tanf_gross_unearned_income", period).astype(np.float64)
    support = person("child_support_received", period.this_year).astype(np.float64) / 12
    net_wages = max_(wages - DEEMED_PARENT_WORK_EXPENSE, 0)
    deemed = max_(net_wages + other - support - allowance, 0)
    return where((relies_on_hours | separate_filer) & outside & works, deemed, 0)


class dc_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        income_sources = add(
            spm_unit,
            period,
            [
                "dc_tanf_countable_earned_income",
                "dc_tanf_countable_unearned_income",
            ],
        )
        # The earned income is the TANF unit's own. The unearned income still
        # holds that of unrelated children, who get General Assistance for
        # Children, so take theirs off.
        gac_unearned_income = add(
            spm_unit, period, ["dc_gac_countable_unearned_income_person"]
        )
        childcare_deduction = spm_unit("dc_tanf_childcare_deduction", period)
        deemed = spm_unit.sum(deemed_parent_wages(spm_unit.members, period, parameters))
        return max_(
            income_sources + deemed - gac_unearned_income - childcare_deduction, 0
        )
