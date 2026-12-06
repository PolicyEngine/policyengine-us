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

    def formula_1999_04_20(spm_unit, period, parameters):
        person = spm_unit.members
        gac_child = person("dc_gac_eligible_child", period)
        wages = max_(person("dc_gac_monthly_wages", period), 0)
        business_receipts = max_(
            person("dc_gac_gross_self_employment_receipts", period), 0
        )
        gross_income = spm_unit.sum(where(gac_child, wages + business_receipts, 0))
        need_standard = spm_unit("dc_gac_need_standard", period)
        return (gross_income <= need_standard) & dc_gac_income_eligible.formula(
            spm_unit, period, parameters
        )
