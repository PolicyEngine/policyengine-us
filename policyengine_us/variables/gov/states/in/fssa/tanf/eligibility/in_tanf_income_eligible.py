from policyengine_us.model_api import *


class in_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Indiana TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4",
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42",
        "https://www.in.gov/townships/fun/files/2019-Eligibility-Standards.pdf#page=45",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        countable_eligible = spm_unit("in_tanf_countable_income_eligible", period)
        payment_eligible = spm_unit("in_tanf_payment_eligible", period)
        return countable_eligible & payment_eligible

    def formula_2011_10_01(spm_unit, period, parameters):
        countable_eligible = spm_unit("in_tanf_countable_income_eligible", period)
        payment_eligible = spm_unit("in_tanf_payment_eligible", period)
        enrolled = spm_unit("in_tanf_enrolled", period)
        gross_income = spm_unit("in_tanf_gross_income", period)
        poverty_limit = spm_unit("in_tanf_fpg", period)

        # Ongoing families below the gross income limit can keep eligibility
        # when their regular grant reaches zero.
        return countable_eligible & (
            payment_eligible | (enrolled & (gross_income < poverty_limit))
        )
