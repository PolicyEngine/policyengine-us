from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf.income._rounded_income import (
    rounded_income,
)


class hi_tanf_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31"
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        return rounded_income(person, period, "tanf_gross_unearned_income", sources)
