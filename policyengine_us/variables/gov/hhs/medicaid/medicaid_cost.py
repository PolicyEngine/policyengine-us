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
        category = person("medicaid_category", period)
        transitional = category == category.possible_values.TRANSITIONAL
        full_year_state_coverage = (
            person("ca_ffyp_eligible", period)
            | person("il_hbi_eligible", period)
            | person("ri_medicaid_state_funded_postpartum_eligible", period)
        )
        fraction = person("medicaid_transitional_coverage_fraction", period)
        extension_only = (fraction > 0) & person(
            "medicaid_work_requirement_blocks_ordinary_coverage", period
        )
        share = where(
            (transitional | extension_only) & ~full_year_state_coverage,
            fraction,
            1,
        )
        return person("medicaid_cost_if_enrolled", period) * share
