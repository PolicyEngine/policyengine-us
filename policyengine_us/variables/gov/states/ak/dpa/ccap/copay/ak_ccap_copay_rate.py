from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap._fics import (
    contribution_income,
    fics_groups,
)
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
    reference = (
        "https://health.alaska.gov/media/okdlx2xm/alaska-fics.pdf#page=1",
        "https://health.alaska.gov/media/4heb442z/ccap-family-income-contributions-schedule-201908.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        sliding_scale = parameters.gov.states.ak.dpa.ccap.copay.sliding_scale
        countable = contribution_income(spm_unit, period, parameters)
        monthly_smi = ccap_smi(spm_unit, period, parameters)
        smi_ratio = where(monthly_smi > 0, countable / monthly_smi, 0)
        rates = np.empty_like(countable)
        for instant, selected, fics_smi in fics_groups(spm_unit, period, parameters):
            scale = sliding_scale(instant)
            # Each band starts at the whole-dollar income published for that size.
            band_minimums = np.floor(fics_smi[:, None] * scale.thresholds + 0.5)
            bands = np.count_nonzero(countable[selected, None] >= band_minimums, axis=1)
            band_rates = np.array([0, *scale.amounts])
            rates[selected] = where(
                fics_smi > 0, band_rates[bands], scale.calc(smi_ratio[selected])
            )
        return rates
