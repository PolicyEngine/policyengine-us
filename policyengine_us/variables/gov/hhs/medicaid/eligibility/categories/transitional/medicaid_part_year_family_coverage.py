from policyengine_us.model_api import *


class medicaid_part_year_family_coverage(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Enrolled in family Medicaid for part of the year only"
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-6/"

    def formula(person, period, parameters):
        fraction = person("medicaid_transitional_coverage_fraction", period)
        part_year = (fraction > 0) & (fraction < 1)
        if not part_year.any():
            return part_year
        retained_chip = person(
            "ri_chip_postpartum_eligible", period.first_month
        ) & person("takes_up_chip_if_eligible", period)
        return (
            part_year
            # An unpurchased Buy-In offer is eligibility without enrollment.
            & ~person("medicaid_enrolled", period)
            & person("is_medicaid_immigration_status_eligible", period)
            & person("takes_up_medicaid_if_eligible", period)
            & ~retained_chip
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
