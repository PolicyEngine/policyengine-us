from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


def annual_adult_income_limit(state, period, parameters):
    # The annual category includes adults eligible for part of the year.
    # Use the closing standard for the two historical midyear launches.
    adult = parameters(period).gov.hhs.medicaid.eligibility.categories.adult
    limit = adult.income_limit[state]
    if period.start.year in (2015, 2016):
        closing = parameters(period.stop).gov.hhs.medicaid.eligibility.categories.adult
        return where(np.isin(state, ["AK", "LA"]), closing.income_limit[state], limit)
    return limit


class is_adult_for_medicaid_fc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid adult financial criteria"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.119"

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        income_limit = annual_adult_income_limit(state, period, parameters)
        return medicaid_income_eligible(person, period, parameters, income_limit)
