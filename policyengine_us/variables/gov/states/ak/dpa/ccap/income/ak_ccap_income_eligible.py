from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap._fics import fics_groups


class ak_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Alaska CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        # PDF pages 195, 250, 288, 290.
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=195",
    )

    def formula(spm_unit, period, parameters):
        smi_rate = parameters.gov.states.ak.dpa.ccap.income.smi_rate
        countable = spm_unit("ak_ccap_countable_income", period)
        hhs_smi = spm_unit("hhs_smi", period)
        eligible = np.empty(countable.shape, dtype=bool)
        for instant, selected, fics_smi in fics_groups(spm_unit, period, parameters):
            rate = smi_rate(instant)
            limit = where(
                fics_smi > 0,
                np.floor(fics_smi * rate + 0.5),
                hhs_smi[selected] * rate,
            )
            eligible[selected] = countable[selected] <= limit
        return eligible
