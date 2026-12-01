from policyengine_us.model_api import *


class dc_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gac_child = person("dc_gac_eligible_child", period)
        person_earned_income = person(
            "dc_tanf_earned_income_after_disregard_person", period
        )
        gac_earned_income = spm_unit.sum(where(gac_child, person_earned_income, 0))

        earned_income = spm_unit("dc_tanf_countable_earned_income", period)
        unearned_income = spm_unit("dc_tanf_countable_unearned_income", period)
        childcare_deduction = spm_unit("dc_tanf_childcare_deduction", period)
        tanf_earnings_after_care = max_(
            earned_income - gac_earned_income - childcare_deduction, 0
        )
        return tanf_earnings_after_care + unearned_income
