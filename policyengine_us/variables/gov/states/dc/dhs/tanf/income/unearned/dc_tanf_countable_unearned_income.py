from policyengine_us.model_api import *


class dc_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "DC Temporary Assistance for Needy Families (TANF) countable unearned income"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11"  # (a)(8)
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.income
        person = spm_unit.members
        excluded = person("dc_tanf_excluded_student_age_dependent", period)
        gross_unearned_income = person("dc_tanf_gross_unearned_income", period)
        total_unearned_income = spm_unit.sum(gross_unearned_income * ~excluded)
        # dc_tanf_countable_income removes GAC children's gross unearned income,
        # including child support, so their support is excluded from the disregard.
        support_counts = ~(excluded | person("dc_gac_eligible_child", period))
        child_support = spm_unit.sum(
            add(person, period, ["child_support_received"]) * support_counts
        )
        child_support_deduction = min_(child_support, p.deductions.child_support)

        return max_(0, total_unearned_income - child_support_deduction)
