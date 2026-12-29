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
            1,
        )
        category = person("medicaid_category", period)
        ecf = category == category.possible_values.TN_ECF_CHOICES_WORKING_DISABLED
        # Where a monthly category is available, its coverage count already
        # includes waiver service months and any reported category switches.
        if (
            ecf.any()
            and "medicaid_category_monthly"
            not in person.simulation.tax_benefit_system.variables
        ):
            months = person("tn_ecf_choices_worker_eligible_months", period)
            share = where(ecf, months / MONTHS_IN_YEAR, share)
        return person("medicaid_cost_if_enrolled", period) * share
