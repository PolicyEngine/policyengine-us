from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)


class fl_medicaid_family_medically_needy_share_of_cost(Variable):
    value_type = float
    entity = Person
    label = "Florida family-related Medicaid medically needy share of cost"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-707",
        "https://www.myflfamilies.com/documents/30446.pdf#page=1",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=41",
    )

    def formula_2014_01_01(person, period, parameters):
        # Rule 65A-1.707(2), (9) excludes the five-point MAGI disregard.
        income = current_medicaid_household_income(person, period)
        limit = person("fl_medicaid_family_medically_needy_income_limit", period)
        return max_(income - limit, 0)
