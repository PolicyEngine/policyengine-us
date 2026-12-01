from policyengine_us.model_api import *


class ak_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Alaska CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=173",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ccap.income
        countable = spm_unit("ak_ccap_countable_income", period)
        # SPM unit size approximates the parents and minor children in the
        # CCAP family (Manual §4070-4 A.1).
        size = spm_unit("spm_unit_size", period)
        fics_smi = p.fics_smi.calc(size)
        hhs_smi = spm_unit("hhs_smi", period)
        limit = where(
            fics_smi > 0,
            np.floor(fics_smi * p.smi_rate + 0.5),
            hhs_smi * p.smi_rate,
        )
        return countable <= limit
