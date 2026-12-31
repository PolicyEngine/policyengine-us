from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def chart_guideline(spm_unit, period, parameters):
    """The monthly guideline of the year that DESE's chart uses, unrounded."""
    p = parameters(period).gov.states.mo.dese.ccs.income
    size = spm_unit("spm_unit_size", period.this_year)
    state_group = spm_unit.household("state_group_str", period.this_year)
    annual_fpg = fpg(size, state_group, period, parameters, year_lag=p.fpg_year_lag)
    return annual_fpg / MONTHS_IN_YEAR


class mo_ccs_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Missouri Child Care Subsidy monthly federal poverty guideline"
    defined_for = StateCode.MO
    reference = (
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2023/09/October%202023%20Child%20Care%20Subsidy%20Income%20Limits%20and%20Sliding%20Fee%20Chart%20DESE_0.pdf#page=1",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/10/10.2025%20Income%20Eligibility%20Table%20%282%29.pdf#page=1",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2026/07/Income%20Elig%20_Updated%206.29.26.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        return chart_guideline(spm_unit, period, parameters)

    def formula_2023_10_01(spm_unit, period, parameters):
        # The October 2023 chart rounds the monthly guideline before applying
        # each percentage. For two, $19,720 / 12 becomes $1,643.
        monthly_fpg = chart_guideline(spm_unit, period, parameters)
        return np.floor(monthly_fpg + 0.5)

    def formula_2025_11_01(spm_unit, period, parameters):
        # From November 2025 only the resulting dollar limits are rounded.
        return chart_guideline(spm_unit, period, parameters)
