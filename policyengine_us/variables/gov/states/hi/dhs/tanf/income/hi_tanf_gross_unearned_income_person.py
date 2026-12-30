from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    whole_dollar_income,
)


class hi_tanf_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    # HAR 17-676-50
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31"
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        counted = person("hi_tanf_unit_member", period) | person(
            "hi_tanf_deeming_spouse", period
        )
        unearned = whole_dollar_income(person, period, parameters, "unearned")
        return where(counted, unearned, 0)
