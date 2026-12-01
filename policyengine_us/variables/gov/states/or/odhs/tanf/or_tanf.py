from policyengine_us.model_api import *


def rounded_or_tanf_grant(spm_unit, period):
    payment_standard = spm_unit("or_tanf_payment_standard", period)
    adjusted_income = spm_unit("or_tanf_adjusted_income", period)
    # Allow one float32 step for noise in adjusted income. Subtract in float64
    # to preserve the remaining fraction before applying the whole-dollar floor.
    income_for_rounding = np.nextafter(adjusted_income, -np.inf)
    calculated_benefit = max_(
        np.subtract(payment_standard, income_for_rounding, dtype=np.float64),
        0,
    )
    capped_benefit = min_(calculated_benefit, payment_standard)
    return np.floor(capped_benefit)


class or_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0030",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0060",
        "https://records.sos.state.or.us/ORSOSCMSearch/Search/DocumentStream.ashx?uri=4800567#page=26",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-165-0060",
    )
    defined_for = "or_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        grant = rounded_or_tanf_grant(spm_unit, period)
        return where(grant >= p.minimum_benefit, grant, 0)
