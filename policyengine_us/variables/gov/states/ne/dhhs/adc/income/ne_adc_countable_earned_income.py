from policyengine_us.model_api import *


class ne_adc_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726"
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc.income.earned_income_disregard
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        # Per Neb. Rev. Stat. 68-1726(3)(a):
        # Applicants disregard 20% for the entry test. Approved applicants
        # and ongoing recipients disregard 50% for payment under LB607.
        disregard_rate = where(is_enrolled, p.ongoing, p.initial)
        return gross_earned * (1 - disregard_rate)
