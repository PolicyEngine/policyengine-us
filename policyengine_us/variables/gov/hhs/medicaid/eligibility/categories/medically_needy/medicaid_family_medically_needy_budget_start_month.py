from policyengine_us.model_api import *


class medicaid_family_medically_needy_budget_start_month(Variable):
    entity = Person
    value_type = int
    label = "First month of the family spenddown budget in the year"
    definition_period = YEAR
    documentation = (
        "Month of first application or renewal. A January start assumes no open "
        "budget from the previous year."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"
    default_value = 1
