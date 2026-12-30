from policyengine_us.model_api import *


class medicaid_transitional_coverage_fraction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of the year covered by reported family Medicaid months"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"

    def formula_2015(person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        if "is_transitional_for_medicaid" not in categories.covered:
            return 0
        months = person("medicaid_transitional_coverage_months", period)
        state = person.household("state_code_str", period)
        eligible = ~np.isin(state, categories.transitional.ineligible_jurisdictions)
        return eligible * np.clip(months, 0, MONTHS_IN_YEAR) / MONTHS_IN_YEAR


def transitional_months(person, year):
    """Whole family coverage months after applying the state and category gates."""
    fraction = person("medicaid_transitional_coverage_fraction", year)
    return np.rint(fraction * MONTHS_IN_YEAR).astype(int)
