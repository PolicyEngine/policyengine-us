from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    full_standard_of_assistance,
    standard_of_need,
)


class hi_tanf_deemed_spouse_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF income deemed from a pregnant applicant's spouse"
    unit = USD
    definition_period = MONTH
    # HAR 17-676, deeming from a spouse who doesn't receive assistance. PDF
    # pages 27-28
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=27"
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf
        person = spm_unit.members
        spouse = person("hi_tanf_deeming_spouse", period)
        earned = person("hi_tanf_gross_earned_income_person", period)
        deduction = np.floor(np.round(earned * p.deductions.standard_rate, 2))
        unearned = person("hi_tanf_gross_unearned_income_person", period)
        available = spm_unit.sum(spouse * (earned - deduction + unearned))
        # The spouse keeps the difference between the standards for two and one.
        one = np.ones(spm_unit.count, dtype=int)
        alone, couple = (
            full_standard_of_assistance(
                standard_of_need(size, p.standard_of_need), p.standard_of_assistance
            )
            for size in (one, 2 * one)
        )
        return max_(available - (couple - alone), 0)
