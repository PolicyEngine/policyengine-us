from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    after_earned_income_disregard,
)


class hi_tanf_applicant_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF net income for initial eligibility"
    definition_period = MONTH
    reference = (
        # PDF pages 31 and 36–37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula_2010_02_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        person = spm_unit.members
        gross = person("hi_tanf_gross_earned_income_person", period)
        earned = after_earned_income_disregard(gross, p, p.applicant_eidr_rate)
        care = person("hi_tanf_adult_care_expense_by_payer", period)
        unearned = person("hi_tanf_gross_unearned_income_person", period)
        return spm_unit.sum(max_(earned - care, 0) + unearned)
