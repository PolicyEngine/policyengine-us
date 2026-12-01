from policyengine_us.model_api import *


class wa_sfa(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-412-0005",
    )
    defined_for = "wa_sfa_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("wa_tanf_payment_standard", period)
        countable_income = max_(spm_unit("wa_tanf_countable_income", period), 0)
        return max_(payment_standard.astype(np.float64) - countable_income, 0)

    def formula_1998_09_01(spm_unit, period, parameters):
        grant = wa_sfa.formula(spm_unit, period, parameters)
        # Recover the precision of annual cents after monthly averaging
        # and halving earned income before flooring the grant.
        units_per_dollar = 100 * MONTHS_IN_YEAR * 2
        grant_units = np.rint(grant * units_per_dollar)
        rounded_grant = np.floor(grant_units / units_per_dollar)
        minimum_payment = parameters(period).gov.states.wa.dshs.sfa.minimum_payment
        return where(rounded_grant >= minimum_payment, rounded_grant, 0)
