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
        countable_income = max_(spm_unit("wa_sfa_countable_income", period), 0)
        return max_(payment_standard.astype(np.float64) - countable_income, 0)

    def formula_1998_09_01(spm_unit, period, parameters):
        grant = wa_sfa.formula(spm_unit, period, parameters)
        # Countable income is stored in single precision, so a grant that comes
        # to whole dollars can fall a storage step short of them. A step grows
        # with the amount: $0.00006 at $600 and $0.00012 above $1,024. Yearly
        # amounts in whole cents, spread over 12 months and halved, never come
        # closer than $0.0004 to the next whole dollar.
        countable_income = max_(spm_unit("wa_sfa_countable_income", period), 0)
        storage_steps = max_(
            1e-4, 1.5 * np.spacing(countable_income.astype(np.float32))
        )
        whole_dollars = np.floor(grant + storage_steps)
        minimum_payment = parameters(period).gov.states.wa.dshs.sfa.minimum_payment
        return where(whole_dollars >= minimum_payment, whole_dollars, 0)
