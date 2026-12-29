from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_budget_size import (
    medicaid_family_medically_needy_budget_size,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    budget_value,
    schedules,
    standard,
)


class medicaid_family_medically_needy_income_limit(Variable):
    entity = Person
    value_type = float
    label = "Monthly equivalent of the medically needy family income standard"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Shared state schedules only. Florida, New York and Texas use separate "
        "state calculations. Supply the monthly equivalent of a specific "
        "district determination if different."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        size = budget_value(
            person, period, parameters, medicaid_family_medically_needy_budget_size
        )
        result = np.zeros(person.count)
        for code, mask, p in schedules(person, period, parameters):
            result = where(
                mask, standard(person, period, parameters, code, p, size), result
            )
        return result
