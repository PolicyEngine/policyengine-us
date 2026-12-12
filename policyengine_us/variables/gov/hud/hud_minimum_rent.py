from policyengine_us.model_api import *


class hud_minimum_rent(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD minimum rent"
    unit = USD
    documentation = (
        "The annual minimum rent for HUD programs: the minimum monthly rent "
        "(24 CFR 5.630(a)) for each month of the year. The monthly amount is "
        "the one HUD fixes for Section 8 programs other than vouchers and "
        "moderate rehabilitation, assumed for all programs; housing agencies "
        "set $0 to $50 for public housing, vouchers and moderate "
        "rehabilitation."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-24/section-5.630#p-5.630(a)",
        "https://www.law.cornell.edu/uscode/text/42/1437a#a_3_A",
    )

    def formula(spm_unit, period, parameters):
        # 24 CFR 5.630(a): families pay "no less than a minimum monthly rent".
        # Assume the Section 8 amount for all programs (see the parameter).
        p = parameters(period).gov.hud.total_tenant_payment
        return p.minimum_rent * MONTHS_IN_YEAR
