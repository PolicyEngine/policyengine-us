from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class wa_wccc_copay(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC monthly copayment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.804",
        # ESSB 5752, section 7(1)-(2), printed pages 8-9.
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/5752-S.SL.pdf",
        "https://lawfilesext.leg.wa.gov/law/wsr/2026/20/26-20-064.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.wccc.copay
        smi_fraction = spm_unit("wa_wccc_smi_fraction", period)
        amount = p.amount.calc(smi_fraction)
        waived = spm_unit("wa_wccc_copay_waived", period)
        return where(waived, 0, amount)

    def formula_2026_10_01(spm_unit, period, parameters):
        # ESSB 5752 section 7(2) preserves the prior schedule and SMI
        # until reapplication. Enrollment alone can mean reapplication.
        protected = spm_unit("wa_wccc_authorized_before_october_2026", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        old_smi = smi(size, state, "2025-10-01", parameters) / MONTHS_IN_YEAR
        income = spm_unit("wa_wccc_countable_income", period)
        old_fraction = where(old_smi > 0, income / old_smi, 0)
        old_scale = parameters("2026-09-01").gov.states.wa.dcyf.wccc.copay.amount
        current = _current_copay(spm_unit, period, parameters)
        amount = where(protected, old_scale.calc(old_fraction), current)
        return where(spm_unit("wa_wccc_copay_waived", period), 0, amount)

    def formula_2027_10_01(spm_unit, period, parameters):
        # All pre-October 2026 authorizations have run their 12 months.
        amount = _current_copay(spm_unit, period, parameters)
        return where(spm_unit("wa_wccc_copay_waived", period), 0, amount)


def _current_copay(spm_unit, period, parameters):
    fraction = spm_unit("wa_wccc_smi_fraction", period)
    scale = parameters(period).gov.states.wa.dcyf.wccc.copay.amount.copy()
    # Compare like dtypes so an exact float32 share (e.g. 35%) equals
    # its threshold without rounding the share or applying a tolerance.
    scale.thresholds = np.asarray(scale.thresholds, dtype=fraction.dtype)
    return scale.calc(fraction)
