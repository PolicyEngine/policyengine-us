from policyengine_us.model_api import *


class ma_eaedc_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=61"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        earned_income = person("ma_eaedc_earned_income_after_disregard_person", period)
        dependent_care = person("ma_eaedc_dependent_care_deduction_person", period)
        total_earnings = spm_unit.sum(where(member, earned_income, 0))
        total_dependent_care = spm_unit.sum(where(member, dependent_care, 0))
        return max_(total_earnings - total_dependent_care, 0)
