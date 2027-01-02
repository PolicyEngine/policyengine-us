from policyengine_us.model_api import *


class medicaid_enrolled_for_any_month(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Enrolled in Medicaid for at least one month"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"

    def formula(person, period, parameters):
        return person("medicaid_enrolled", period) | person(
            "medicaid_part_year_family_coverage", period
        )
