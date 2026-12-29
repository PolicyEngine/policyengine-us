from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.meets_medicaid_medically_needy_limits import (
    meets_limits,
)


class meets_medically_needy_limits_without_part_b_premium(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets Medicaid medically needy limits without the standard Part B premium"
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831#i_5"

    def formula(person, period, parameters):
        return meets_limits_without_premium(person, period, parameters)


def premium_in_expenses(person, period):
    """The standard Part B premium that the State would pay for the person."""
    standard = max_(
        person("base_part_b_premium", period)
        - person("msp_part_b_premium_coverage_before_medicaid", period),
        0,
    )
    premiums = person("medicaid_eligibility_health_insurance_premiums", period)
    return where(
        person("medicare_part_b_enrolled", period), min_(standard, premiums), 0
    )


def meets_limits_without_premium(person, period, parameters, couple_only=False):
    expenses = person("medicaid_medically_needy_medical_expenses", period)
    # Medicaid cannot reimburse an expense used for spenddown. Leave
    # IRMAA in expenses because the buy-in pays only the standard amount.
    remove = premium_in_expenses(person, period)
    return meets_limits(
        person,
        period,
        parameters,
        expenses - remove,
        premium_removed=remove,
        couple_only=couple_only,
    )
