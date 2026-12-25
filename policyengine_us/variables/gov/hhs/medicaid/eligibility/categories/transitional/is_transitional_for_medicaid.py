from policyengine_us.model_api import *


class is_transitional_for_medicaid(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has reported transitional Medicaid coverage in a qualifying jurisdiction"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.transitional
        state = person.household("state_code_str", period)
        months = person("medicaid_transitional_coverage_months", period)
        return (months > 0) & ~np.isin(state, p.ineligible_jurisdictions)
