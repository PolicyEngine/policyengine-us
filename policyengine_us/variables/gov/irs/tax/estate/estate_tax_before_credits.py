from policyengine_us.model_api import *


class estate_tax_before_credits(Variable):
    value_type = float
    entity = Person
    label = "Estate tax before credits"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s2001/#b-1"

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.tax.estate.rate
        taxable_estate_value = person("taxable_estate_value", period)
        return p.calc(taxable_estate_value)
