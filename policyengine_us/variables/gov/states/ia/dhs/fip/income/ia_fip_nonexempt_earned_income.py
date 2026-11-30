from policyengine_us.model_api import *


class ia_fip_nonexempt_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP nonexempt earned income"
    documentation = (
        "Uses reported secondary or equivalent schooling for full-time attendance. "
        "Annual age approximates the month of the twentieth birthday."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 10, 25
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=10"
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2025_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states.ia.dhs.fip.income
        age = person("age", period.this_year)
        in_school = person("is_in_secondary_school", period.this_year)
        exempt = in_school & (age < p.student_earnings_age_limit)
        earnings = person("tanf_gross_earned_income", period)
        return spm_unit.sum(where(exempt, 0, earnings))
