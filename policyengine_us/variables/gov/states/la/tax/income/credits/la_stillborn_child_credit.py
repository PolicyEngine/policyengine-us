from policyengine_us.model_api import *


class la_stillborn_child_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana refundable stillborn child credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=1240474",
        "https://dam.ldr.la.gov/taxforms/IT540i-WEB-2025-Revised-7-26.pdf#page=11",
    )

    def formula_2022(tax_unit, period, parameters):
        amount = parameters(period).gov.states.la.tax.income.credits.stillborn
        return amount * tax_unit("la_stillborn_child_credit_eligible", period)
