from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    after_earned_income_disregard,
)


class hi_tanf_applicant_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF net income for initial eligibility"
    unit = USD
    definition_period = MONTH
    # HAR 17-676-54.1(c), PDF pages 36-37
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36"
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        person = spm_unit.members
        member = person("hi_tanf_unit_member", period)
        gross = person("hi_tanf_gross_earned_income_person", period)
        earned = after_earned_income_disregard(gross, p, p.applicant_eidr_rate)
        care = spm_unit("hi_tanf_dependent_care_deduction", period)
        unearned = person("hi_tanf_gross_unearned_income_person", period)
        return (
            max_(spm_unit.sum(earned * member) - care, 0)
            + spm_unit.sum(unearned * member)
            + spm_unit("hi_tanf_deemed_spouse_income", period)
        )
