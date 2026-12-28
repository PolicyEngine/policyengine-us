from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    ccap_smi,
)


class ak_ccap_copay_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska CCAP family copay rate as share of income"
    definition_period = MONTH
    unit = "/1"
    defined_for = StateCode.AK
    reference = "https://health.alaska.gov/media/okdlx2xm/alaska-fics.pdf#page=1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ccap.copay
        countable = spm_unit("ak_ccap_countable_income", period)
        monthly_smi = ccap_smi(spm_unit, period, parameters)
        smi_ratio = where(monthly_smi > 0, countable / monthly_smi, 0)
        return p.sliding_scale.calc(smi_ratio)
