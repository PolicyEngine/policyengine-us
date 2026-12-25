from policyengine_us.model_api import *


class in_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Indiana TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4",
        # PDF pages 41-42
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41",
        # IC 12-14-2-5.1(c)
        "https://iga.in.gov/ic/2026/Title_12.html",
        # IC 12-14-2-5.1(b), as reproduced in 2019
        "https://www.in.gov/townships/fun/files/2019-Eligibility-Standards.pdf#page=45",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        # Indiana uses two income tests per 470 IAC 10.3-4:
        # 1. Countable income test (with eligibility disregards)
        # 2. Payment test (with payment disregards)
        # Must pass both tests for fiscal eligibility.
        countable_eligible = spm_unit("in_tanf_countable_income_eligible", period)
        payment_eligible = spm_unit("in_tanf_payment_eligible", period)
        return countable_eligible & payment_eligible

    def formula_2011_10_01(spm_unit, period, parameters):
        countable_eligible = spm_unit("in_tanf_countable_income_eligible", period)
        payment_eligible = spm_unit("in_tanf_payment_eligible", period)
        # An ongoing family keeps eligibility when its regular grant falls to
        # zero while its gross income is below the poverty level.
        enrolled = spm_unit("is_tanf_enrolled", period)
        gross_income = np.round(spm_unit("in_tanf_gross_income", period), 3)
        below_poverty = gross_income < spm_unit("in_tanf_fpg", period)
        return countable_eligible & (payment_eligible | (enrolled & below_poverty))
