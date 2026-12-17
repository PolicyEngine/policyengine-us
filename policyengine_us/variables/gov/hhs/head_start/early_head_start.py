from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.head_start.head_start_qualifying_months import (
    head_start_share_of_year,
)


class early_head_start(Variable):
    value_type = float
    entity = Person
    label = "Early Head Start"
    unit = USD
    definition_period = YEAR
    defined_for = "is_early_head_start_eligible"
    reference = "https://headstart.gov/program-data/article/head-start-program-facts-fiscal-year-2022"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.head_start.early_head_start
        state = person.household("state_code_str", period)
        spending = p.spending[state]
        enrollment = p.enrollment[state]
        mask = enrollment > 0
        result = np.zeros_like(p.spending[state])
        result[mask] = spending[mask] / enrollment[mask]
        takes_up = person("takes_up_early_head_start_if_eligible", period)
        # Spending per enrolled child covers a year; a family that qualifies
        # partway through the year gets the share from its first month.
        share = head_start_share_of_year(person, period, "is_early_head_start_eligible")
        return result * takes_up * share
