from policyengine_us.model_api import *


class hud_ttp_adjusted_income_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD adjusted income share for total tenant payment"
    unit = USD
    documentation = "HUD adjusted income share for Total Tenant Payment"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-24/section-5.628#p-5.628(a)(2)"

    def formula(spm_unit, period, parameters):
        share = parameters(period).gov.hud.total_tenant_payment.adjusted_income_share
        income = spm_unit("hud_adjusted_income", period)
        return share * income
