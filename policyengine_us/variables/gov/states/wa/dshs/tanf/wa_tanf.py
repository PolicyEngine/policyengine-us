from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_payment_standard import (
    payment_standard_for_size,
)


class wa_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
    )
    defined_for = "wa_tanf_eligible"

    def formula(spm_unit, period, parameters):
        full_standard = spm_unit("wa_tanf_payment_standard", period)
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        sfa_status = spm_unit.members("wa_sfa_immigration_status_eligible", period)
        combination = spm_unit.any(sfa_status) & ~show_all
        tanf_status = spm_unit.members("wa_tanf_immigration_status_eligible", period)
        residency = spm_unit.members("wa_sfa_meets_residency_requirements", period)
        p = parameters(period).gov.states.wa.dshs.tanf
        tanf_only_standard = payment_standard_for_size(
            p, spm_unit.sum(tanf_status & residency)
        )
        payment_standard = where(combination, tanf_only_standard, full_standard)
        countable_income = max_(spm_unit("wa_tanf_countable_income", period), 0)
        return max_(payment_standard - countable_income, 0)
