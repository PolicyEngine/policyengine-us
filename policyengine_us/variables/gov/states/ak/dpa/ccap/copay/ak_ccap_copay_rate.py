from policyengine_us.model_api import *


class ak_ccap_copay_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska CCAP family copay rate as share of income"
    definition_period = MONTH
    unit = "/1"
    defined_for = StateCode.AK
    reference = "https://health.alaska.gov/media/okdlx2xm/alaska-fics.pdf#page=1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ccap
        scale = p.copay.sliding_scale
        countable = spm_unit("ak_ccap_countable_income", period)
        monthly_smi = spm_unit("hhs_smi", period)
        smi_ratio = where(monthly_smi > 0, countable / monthly_smi, 0)
        size = spm_unit("spm_unit_size", period)
        fics_smi = p.income.fics_smi.calc(size)
        # Each band starts at the whole-dollar income posted for that family size.
        band_minimums = np.floor(fics_smi[:, None] * scale.thresholds + 0.5)
        band = np.count_nonzero(countable[:, None] >= band_minimums, axis=1)
        rates = np.array([0, *scale.amounts])
        return where(fics_smi > 0, rates[band], scale.calc(smi_ratio))
