from policyengine_us.model_api import *


class ia_fip_nonexempt_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP nonexempt earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 10, 25
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=10"
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        return spm_unit.sum(
            person("ia_fip_income_included", period)
            * person("ia_fip_nonexempt_earned_income_person", period)
        )
