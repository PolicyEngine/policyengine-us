from policyengine_us.model_api import *


class ia_fip_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf"

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            [
                "ia_fip_nonexempt_earned_income",
                "tanf_gross_unearned_income",
            ],
        )

    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        unearned = spm_unit.sum(
            person("ia_fip_income_included", period)
            * person("ia_fip_nonexempt_unearned_income_person", period)
        )
        return spm_unit("ia_fip_nonexempt_earned_income", period) + unearned
