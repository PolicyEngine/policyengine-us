from policyengine_us.model_api import *


class sc_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=32",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=33",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        return add(spm_unit, period, p.countable_income.sources)

    def formula_2025_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        # Sum annual amounts before dividing so each person's income is
        # not rounded separately to the monthly float precision.
        annual_income = add(
            spm_unit, period.this_year, p.countable_income.sources
        ).astype(np.float32)
        return annual_income / MONTHS_IN_YEAR
