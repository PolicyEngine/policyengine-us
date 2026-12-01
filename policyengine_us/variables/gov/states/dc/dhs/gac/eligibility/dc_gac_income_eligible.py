from policyengine_us.model_api import *


class dc_gac_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC) due to income"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(3)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.10",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(a)(3)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("dc_gac_countable_income", period)
        standard_payment = spm_unit("dc_gac_standard_payment", period)
        return countable_income <= standard_payment

    def formula_2001_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        gac_child = person("dc_gac_eligible_child", period)
        gross_earnings = person("dc_tanf_gross_earned_income", period)
        gross_income = spm_unit.sum(where(gac_child, gross_earnings, 0))

        countable_income = spm_unit("dc_gac_countable_income", period)
        standard_payment = spm_unit("dc_gac_standard_payment", period)
        return (gross_income <= standard_payment) & (
            countable_income <= standard_payment
        )
