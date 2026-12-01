from policyengine_us.model_api import *


class az_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00207-01.htm",
        # A.A.C. R6-12-705(A)–(C), PDF pages 33–34.
        "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=33",
    )
    defined_for = "az_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("az_tanf_payment_standard", period)
        countable_income = spm_unit("az_tanf_payment_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        # Cap benefit at payment standard to prevent negative income
        # from inflating benefits above the maximum.
        return min_(benefit, payment_standard)

    def formula_1997_07_31(spm_unit, period, parameters):
        benefit = np.floor(az_tanf.formula(spm_unit, period, parameters))
        minimum = parameters(
            period
        ).gov.states.az.hhs.tanf.payment_standard.minimum_payment
        return where(benefit >= minimum, benefit, 0)
