from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    after_earned_income_disregard,
)


class hi_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF countable earned income per person"
    definition_period = MONTH
    reference = (
        # PDF pages 36–37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula_2010_02_01(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        gross = person("hi_tanf_gross_earned_income_person", period)
        month = person.spm_unit("hi_tanf_employed_receipt_month", period)
        dependent = (person("age", period.this_year) < 18) & ~person(
            "hi_tanf_independent_minor_parent", period
        )
        higher_rate = ~dependent & (month <= p.higher_eidr_months)
        rate = where(higher_rate, p.eidr_rate, p.applicant_eidr_rate)
        return after_earned_income_disregard(gross, p, rate)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        gross = person("hi_tanf_gross_earned_income_person", period)
        return after_earned_income_disregard(gross, p, p.applicant_eidr_rate)
