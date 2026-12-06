from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    monthly_income_by_source,
)


class hi_tanf_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF countable gross unearned income per person"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=18",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula_2009_07_01(person, period, parameters):
        gross = monthly_income_by_source(person, period, parameters, "unearned")
        return where(person("hi_tanf_income_member", period), gross, 0)

    def formula(person, period, parameters):
        return person("tanf_gross_unearned_income", period)
