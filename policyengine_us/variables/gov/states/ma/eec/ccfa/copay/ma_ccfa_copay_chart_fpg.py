from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_fpg import (
    ccfa_monthly_fpg,
)


class ma_ccfa_copay_chart_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Massachusetts CCFA parent fee chart's monthly poverty guideline anchor"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/fy27-parent-fee-chart/download"

    def formula(spm_unit, period, parameters):
        size = min_(spm_unit("ma_ccfa_family_size", period.this_year), 12)
        fpg = ccfa_monthly_fpg(spm_unit, period, parameters, size)
        return np.floor(fpg + 0.5)
