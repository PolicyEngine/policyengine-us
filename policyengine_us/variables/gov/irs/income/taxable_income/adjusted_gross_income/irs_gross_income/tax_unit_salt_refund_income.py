from policyengine_us.model_api import *


class tax_unit_salt_refund_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Taxable state and local income tax refunds on the federal return"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s111/"

    def formula(tax_unit, period, parameters):
        return tax_unit_non_dep_sum("salt_refund_income", tax_unit, period)
