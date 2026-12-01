from policyengine_us.model_api import *


class ia_fip(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa Family Investment Program (FIP)"
    unit = USD
    definition_period = MONTH
    defined_for = "ia_fip_eligible"
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=20",
        "https://www.legis.iowa.gov/docs/iac/chapter/11-25-2026.441.45.pdf#page=2",
        "https://www.legis.iowa.gov/docs/publications/IACS/802504.pdf#page=207",
    )

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("ia_fip_payment_standard", period)
        countable_income = spm_unit("ia_fip_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_1993_10_01(spm_unit, period, parameters):
        payment_standard = spm_unit("ia_fip_payment_standard", period)
        countable_income = spm_unit("ia_fip_countable_income", period)
        # An exact dollar of countable income can land one float32 step high.
        # Allow for that step and subtract in float64 before flooring.
        countable_income = np.nextafter(countable_income, -np.inf).astype(np.float64)
        benefit = np.floor(
            clip(payment_standard - countable_income, 0, payment_standard)
        )
        minimum_payment = parameters(period).gov.states.ia.dhs.fip.minimum_payment
        return where(benefit >= minimum_payment, benefit, 0)
