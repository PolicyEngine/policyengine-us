from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    after_earned_income_disregard,
)


class hi_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    # HAR 17-676-54.1(d)
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=37"
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        gross = person("hi_tanf_gross_earned_income_person", period)
        # Children, and adults after month 24, get the applicant's 36%.
        child = (person("age_in_month", period) < 18) & ~person(
            "hi_tanf_independent_minor_parent", period
        )
        month = person.spm_unit("hi_tanf_employed_receipt_month", period)
        higher_rate = ~child & (month <= p.higher_eidr_months)
        rate = where(higher_rate, p.eidr_rate, p.applicant_eidr_rate)
        countable = after_earned_income_disregard(gross, p, rate)
        return where(person("hi_tanf_unit_member", period), countable, 0)
