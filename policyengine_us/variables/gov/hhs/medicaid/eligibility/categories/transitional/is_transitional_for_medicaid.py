from policyengine_us.model_api import *


class is_transitional_for_medicaid(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Covered by family Medicaid for the full year"
    documentation = "Only twelve qualifying family months establish annual eligibility."
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"

    def formula_2015(person, period, parameters):
        return person("medicaid_transitional_coverage_fraction", period) == 1
