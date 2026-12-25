from policyengine_us.model_api import *


class hi_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        member = spm_unit.members("hi_tanf_unit_member", period)
        unearned = spm_unit.members("hi_tanf_gross_unearned_income_person", period)
        return (
            spm_unit("hi_tanf_countable_earned_income", period)
            + spm_unit.sum(unearned * member)
            + spm_unit("hi_tanf_deemed_spouse_income", period)
        )
