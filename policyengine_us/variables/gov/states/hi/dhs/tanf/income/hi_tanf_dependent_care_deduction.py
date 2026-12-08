from policyengine_us.model_api import *


class hi_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF dependent care deduction"
    definition_period = MONTH
    reference = (
        # PDF pages 5–6 and 36–37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=5",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        expenses = person("hi_tanf_adult_care_expense_by_payer", period)
        earnings = person("hi_tanf_countable_earned_income_person", period)
        return spm_unit.sum(min_(expenses, earnings))
