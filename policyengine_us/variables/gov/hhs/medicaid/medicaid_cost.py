from policyengine_us.model_api import *


class medicaid_cost(Variable):
    value_type = float
    entity = Person
    label = "Medicaid_cost"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/"
    defined_for = "medicaid_enrolled"

    def formula(person, period, parameters):
        full_year_cost = person("medicaid_cost_if_enrolled", period)
        months = person("medicaid_coverage_months_if_enrolled", period)
        return full_year_cost * (months / MONTHS_IN_YEAR)
