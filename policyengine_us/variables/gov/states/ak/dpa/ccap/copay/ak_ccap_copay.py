from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap._fics import (
    contribution_income,
    fics_groups,
)


class ak_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska CCAP family monthly copay"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/okdlx2xm/alaska-fics.pdf#page=1",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=203",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=289",
        "https://content.govdelivery.com/attachments/AKDHSS/2026/12/01/file_attachments/3878494/FAMILY%20CCAP%20Policies%20and%20Procedures%20Manual%20eff120126.pdf#page=73",
    )

    def formula(spm_unit, period, parameters):
        # ATAP-enrolled families (PASS I) have a $0 copay per Manual §4040-3 D.
        # We use `is_tanf_enrolled` (PolicyEngine's family-level TANF/ATAP
        # enrollment flag) to break the circular dependency between
        # ak_ccap_copay -> ak_atap -> childcare_expenses -> ak_ccap.
        on_atap = spm_unit("is_tanf_enrolled", period)
        # Manual 2026 §4270-4: a change that would raise the copay during the
        # certification is not worked.
        countable = contribution_income(spm_unit, period, parameters)
        rate = spm_unit("ak_ccap_copay_rate", period)
        copay = countable * rate
        for _, selected, fics_smi in fics_groups(spm_unit, period, parameters):
            # Extend the posted whole-dollar rounding to income between rows.
            amount = copay[selected]
            copay[selected] = where(fics_smi > 0, np.floor(amount + 0.5), amount)
        return where(on_atap, 0, copay)
