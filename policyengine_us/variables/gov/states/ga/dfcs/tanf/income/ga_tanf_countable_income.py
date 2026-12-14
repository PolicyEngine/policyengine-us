from policyengine_us.model_api import *


class ga_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1615/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        earned = person("ga_tanf_earned_income_after_disregard", period) * member
        unearned = person("ga_tanf_gross_unearned_income", period) * member
        childcare = spm_unit("ga_tanf_childcare_deduction", period)
        # Section 1635: a parent or spouse in the unit first meets the needs
        # of an ineligible spouse or child, after the earned income
        # deductions.
        responsible_net = max_(
            spm_unit.sum(earned * head_or_spouse) - childcare, 0
        ) + spm_unit.sum(unearned * head_or_spouse)
        allocation = spm_unit("ga_tanf_ineligible_member_allocation", period)
        other_net = spm_unit.sum((earned + unearned) * ~head_or_spouse)
        # Sections 1626 and 1630: the surplus of an ineligible parent or
        # spouse counts as unearned income of the unit.
        deemed = spm_unit("ga_tanf_deemed_income", period)
        return max_(responsible_net - allocation, 0) + other_net + deemed
