from policyengine_us.model_api import *


class wa_sfa(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
    )
    defined_for = "wa_sfa_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("wa_sfa_payment_standard", period)
        countable_income = max_(spm_unit("wa_tanf_countable_income", period), 0)
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        sfa_status = spm_unit.members("wa_sfa_immigration_status_eligible", period)
        # SFA covers the increase over the TANF-funded portion of a combined grant.
        tanf_share = where(
            spm_unit.any(sfa_status) & ~show_all, spm_unit("wa_tanf", period), 0
        )
        return max_(payment_standard - countable_income - tanf_share, 0)
