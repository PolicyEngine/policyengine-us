from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.basic_health_program._income import (
    income_exceeds,
)


def expanded_months(state, period, parameters):
    """Count months under the expanded ceiling, keeping annual tax facts."""
    count = np.zeros(len(state), dtype=int)
    for month in period.get_subperiods(MONTH):
        p = parameters(month).gov.hhs.basic_health_program.eligibility
        count += np.isin(state, p.expanded_income_limit_states)
    return count


class basic_health_program_eligible_months(Variable):
    value_type = int
    entity = Person
    label = "Months eligible for Basic Health Program coverage"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-600.5",
        "https://healthweb-back.health.ny.gov/press/releases/2024/2024-04-01_affordable_health_insurance.htm",
    )

    def formula(person, period, parameters):
        eligible = person("is_basic_health_program_eligible", period)
        months = eligible * MONTHS_IN_YEAR
        if not eligible.any():
            return months
        expanded = expanded_months(
            person.household("state_code_str", period), period, parameters
        )
        transition = eligible & (expanded > 0) & (expanded < MONTHS_IN_YEAR)
        if not transition.any():
            return months
        p = parameters(period).gov.hhs.basic_health_program.eligibility
        (above_standard,) = income_exceeds(person, period, parameters, p.income_limit)
        return where(transition & above_standard, expanded, months)
