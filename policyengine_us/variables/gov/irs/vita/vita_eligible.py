from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    individual_gross_income,
)


class vita_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the VITA program"
    definition_period = YEAR

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.vita.eligibility
        income = individual_gross_income(person, period, parameters)
        # Compared to the cent: a stored total can be a fraction of a cent off.
        is_eligible_income = np.round(income - p.income_limit, 2) <= 0
        is_disabled = person("is_disabled", period)
        proficient_in_english = person("is_english_proficient", period)
        return is_eligible_income | is_disabled | ~proficient_in_english
