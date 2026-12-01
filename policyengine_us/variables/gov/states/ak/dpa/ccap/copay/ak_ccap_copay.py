from policyengine_us.model_api import *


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
    )

    def formula(spm_unit, period, parameters):
        # ATAP-enrolled families (PASS I) have a $0 copay per Manual §4040-3 D.
        # We use `is_tanf_enrolled` (PolicyEngine's family-level TANF/ATAP
        # enrollment flag) to break the circular dependency between
        # ak_ccap_copay -> ak_atap -> childcare_expenses -> ak_ccap.
        on_atap = spm_unit("is_tanf_enrolled", period)
        countable = spm_unit("ak_ccap_countable_income", period)
        rate = spm_unit("ak_ccap_copay_rate", period)
        p = parameters(period).gov.states.ak.dpa.ccap.income
        size = spm_unit("spm_unit_size", period)
        fics_smi = p.fics_smi.calc(size)
        # The schedule posts whole-dollar incomes and copays at each
        # percentage point through the eligibility limit.
        row = np.round(countable / max_(fics_smi, 1), 2)
        row_income = np.floor(fics_smi * row + 0.5)
        on_posted_row = (fics_smi > 0) & (countable == row_income) & (row <= p.smi_rate)
        # Use the whole-percent rate to round half a dollar up.
        posted_copay = np.floor(countable * np.rint(100 * rate) / 100 + 0.5)
        copay = where(on_posted_row, posted_copay, countable * rate)
        return where(on_atap, 0, copay)
