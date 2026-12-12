from policyengine_us.model_api import *


class mi_fip_countable_earned_income_for_eligibility(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP countable earned income for eligibility"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=8",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["mi_fip_earned_income_after_deductions_for_eligibility_person"],
        )

    def formula_2017(spm_unit, period, parameters):
        person = spm_unit.members
        earned_income = person(
            "mi_fip_earned_income_after_deductions_for_eligibility_person", period
        )
        return spm_unit.sum(where(person("ssi", period) > 0, 0, earned_income))
