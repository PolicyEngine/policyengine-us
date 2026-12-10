from policyengine_us.model_api import *


class wa_wccc_copay(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC monthly copayment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://lawfilesext.leg.wa.gov/law/wsr/2023/12/23-12-038.htm",
        "https://lawfilesext.leg.wa.gov/law/wsr/2026/20/26-20-064.htm",
    )

    def formula(spm_unit, period, parameters):
        smi_fraction = spm_unit("wa_wccc_smi_fraction", period)
        return _copay(spm_unit, period, parameters, smi_fraction)

    def formula_2023_07_01(spm_unit, period, parameters):
        smi_fraction = _normalized_smi_fraction(spm_unit, period)
        return _copay(spm_unit, period, parameters, smi_fraction, right=True)

    def formula_2026_10_01(spm_unit, period, parameters):
        # ESSB 5752 section 7(2) keeps existing copays until reapplication.
        # The model uses the benefit month as it has no authorization date.
        smi_fraction = _normalized_smi_fraction(spm_unit, period)
        return _copay(spm_unit, period, parameters, smi_fraction)


def _normalized_smi_fraction(spm_unit, period):
    smi_fraction = spm_unit("wa_wccc_smi_fraction", period).astype(np.float64)
    # Remove float32 noise at the whole-percentage cutoffs.
    whole_percent = np.round(smi_fraction, 2)
    at_cutoff = np.isclose(
        smi_fraction, whole_percent, rtol=np.finfo(np.float32).eps, atol=0
    )
    return where(at_cutoff, whole_percent, smi_fraction)


def _copay(spm_unit, period, parameters, smi_fraction, *, right=False):
    p = parameters(period).gov.states.wa.dcyf.wccc.copay
    amount = p.amount.calc(smi_fraction, right=right)
    waived = spm_unit("wa_wccc_copay_waived", period)
    return where(waived, 0, amount)
