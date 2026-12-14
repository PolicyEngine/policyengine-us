from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    round_net_income,
    truncate_monthly_amount,
)


class ga_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to income"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        # PDF pages 29-30,56
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=29",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Section 1645: an applicant's child support counts in both income
        # tests. For an enrolled family, child support up to the Gap is
        # excluded and the amount above the Gap counts in both tests.
        child_support = spm_unit("ga_tanf_countable_child_support", period)
        gross = member * add(
            person,
            period,
            ["ga_tanf_gross_earned_income", "ga_tanf_gross_unearned_income"],
        )
        # Section 1635 Step 3: the allocation to an ineligible spouse or
        # child comes off the responsible member's gross income.
        allocation = spm_unit("ga_tanf_ineligible_member_allocation", period)
        responsible_gross = max_(spm_unit.sum(gross * head_or_spouse) - allocation, 0)
        other_gross = spm_unit.sum(gross * ~head_or_spouse)
        deemed = spm_unit("ga_tanf_deemed_income", period)
        gross_income = truncate_monthly_amount(
            responsible_gross + other_gross + deemed + child_support
        )
        gross_income_ceiling = spm_unit("ga_tanf_gross_income_ceiling", period)
        # Rule 290-2-28-.13(4) and the state plan require income below the ceiling.
        passes_gross_test = gross_income < gross_income_ceiling

        countable_income = spm_unit("ga_tanf_countable_income", period)
        net_income = round_net_income(countable_income + child_support)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        passes_net_test = net_income < standard_of_need

        return passes_gross_test & passes_net_test
