from policyengine_us.model_api import *


class medicaid_cost(Variable):
    value_type = float
    entity = Person
    label = "Medicaid_cost"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/"
    defined_for = "medicaid_enrolled_for_any_month"

    def formula(person, period, parameters):
        share = where(
            person("medicaid_part_year_family_coverage", period),
            person("medicaid_transitional_coverage_fraction", period),
            person("medicaid_coverage_months_if_enrolled", period) / MONTHS_IN_YEAR,
        )
        return person("medicaid_cost_if_enrolled", period) * share
