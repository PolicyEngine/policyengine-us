from policyengine_us.model_api import *


class ut_fep_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah TANF under gross income test"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=152",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126",
    )
    defined_for = StateCode.UT

    def formula_2008_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        size = spm_unit("ut_fep_assistance_unit_size", period)
        size_capped = min_(max_(size, 1), p.payment_standard.max_unit_size)
        snb = p.standard_needs_budget.amount[size_capped]
        gross_income_limit = snb * p.income.gross_income_limit.rate

        # Compare whole cents at the inclusive gross income limit.
        gross_income = spm_unit("ut_fep_gross_income", period)
        gross_cents = np.rint(gross_income.astype(np.float64) * 100)
        limit_cents = np.rint(gross_income_limit.astype(np.float64) * 100)
        return (size > 0) & (gross_cents <= limit_cents)
