from policyengine_us.model_api import *


class wy_power_individual_disregard_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Wyoming POWER's individual worker disregard"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/"
    )
    documentation = (
        "DFS §906.B.1 covers eligible workers including caretaker "
        "relatives. Assume adults and parents are participating applicants "
        "or recipients. Supply actual eligibility when those roles "
        "differ."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        return (person("monthly_age", period) >= 18) | person(
            "is_parent", period.this_year
        )
