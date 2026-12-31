from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)


def annualized_energy_relief(person, year, parameters):
    """Twelve times the lump sum, only for its payee in the month of receipt."""
    received = person("ak_energy_relief_received_in_medicaid_assessment_month", year)
    if not received.any():
        return np.zeros(person.count)
    relief = one_time_energy_relief(person, year, parameters)
    # Restore cents in 64 bits before converting to an annual rate.
    return received * np.round(relief.astype(np.float64), 2) * MONTHS_IN_YEAR


class medicaid_household_income_member(Variable):
    value_type = float
    entity = Person
    label = "Countable person income for Medicaid MAGI household income"
    unit = USD
    documentation = (
        "The person's MAGI-based income including annualized Alaska energy "
        "relief in the indicated receipt month (42 CFR 435.603(e)(1)), as counted in "
        "another member's household, or zero if 42 CFR 435.603(d)(2)(i) "
        "excludes it: for a child, or for a dependent of any age on a "
        "parent's return, who need not file. It can be negative; "
        "medicaid_household_income floors the household's total."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)"

    def formula(person, period, parameters):
        child = person("medicaid_non_filer_child_age_eligible", period)
        # Florida ESS 2230.0403 counts an independent student's income.
        in_florida = person.household("state_code", period) == StateCode.FL
        in_parents_household = child & (
            ~in_florida | person("medicaid_in_parent_household", period)
        )
        # A dependent on a parent's filed return is in that parent's household.
        # Who files can't be worked out before the first modeled year.
        if period.start.year >= FIRST_MODELED_YEAR:
            in_parents_household = in_parents_household | (
                person("medicaid_claimed_by_parent_in_tax_unit", period)
                & person.tax_unit("medicaid_expects_to_file", period)
                & ~person("medicaid_has_known_claiming_tax_unit", period)
            )
        excluded = in_parents_household & ~person(
            "medicaid_person_is_required_to_file", period
        )

        income = person("medicaid_magi_person", period) + annualized_energy_relief(
            person, period, parameters
        )
        return where(excluded, 0, income)
