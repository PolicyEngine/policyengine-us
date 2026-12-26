from policyengine_us.model_api import *


class medicaid_transitional_coverage_fraction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of the year covered by reported family Medicaid months"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"
    defined_for = "is_transitional_for_medicaid"

    def formula(person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        if "is_transitional_for_medicaid" not in categories:
            return 0
        months = person("medicaid_transitional_coverage_months", period)
        return np.clip(months, 0, MONTHS_IN_YEAR) / MONTHS_IN_YEAR
