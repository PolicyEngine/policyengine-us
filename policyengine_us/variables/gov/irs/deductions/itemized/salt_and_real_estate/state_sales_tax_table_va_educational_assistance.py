from policyengine_us.model_api import *


class state_sales_tax_table_va_educational_assistance(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "VA education cash counted in the sales tax tables"
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=5"
    unit = USD

    def formula(person, period, parameters):
        education = person("educational_assistance", period)
        va_cash = person("va_educational_assistance_cash", period)
        return max_(0, min_(education, va_cash))
