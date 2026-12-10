from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_payment_standard import (
    payment_standard_for_size,
)


class wa_sfa_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington payment standard for SFA or a combination TANF/SFA unit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0106",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
    )

    def formula(spm_unit, period, parameters):
        sfa_status = spm_unit.members("wa_sfa_immigration_status_eligible", period)
        tanf_status = spm_unit.members("wa_tanf_immigration_status_eligible", period)
        residency = spm_unit.members("wa_sfa_meets_residency_requirements", period)
        eligible_size = spm_unit.sum((sfa_status | tanf_status) & residency)
        full_size = spm_unit("spm_unit_size", period.this_year)
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        full_standard = spm_unit("wa_tanf_payment_standard", period)
        p = parameters(period).gov.states.wa.dshs.tanf
        return where(
            (eligible_size == full_size) | show_all,
            full_standard,
            payment_standard_for_size(p, eligible_size),
        )
