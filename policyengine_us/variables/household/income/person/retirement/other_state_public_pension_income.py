from policyengine_us.model_api import *


class other_state_public_pension_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9"
    label = "Other-state pension included in taxable public pension income"

    def formula(person, period, parameters):
        public = person("taxable_public_pension_income", period)
        reported = person("taxable_other_state_public_pension_income", period)
        return min_(max_(reported, 0), max_(public, 0))
