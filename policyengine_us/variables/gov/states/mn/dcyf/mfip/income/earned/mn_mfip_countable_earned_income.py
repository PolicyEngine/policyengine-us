from policyengine_us.model_api import *


class mn_mfip_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable earned income for benefit calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.03#stat.256P.03.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.income
        disregard = p.earned_income_disregard

        person = spm_unit.members
        earnings = person("tanf_gross_earned_income", period)
        exempt = (
            p.exempt_full_time_minor_students
            & person("is_child", period.this_year)
            & person("is_full_time_student", period.this_year)
        )
        earnings = where(exempt, 0, earnings)

        # Each wage earner can use the flat disregard up to their own earnings.
        flat_disregard = min_(max_(earnings, 0), disregard.flat_amount)
        after_flat = max_(spm_unit.sum(earnings - flat_disregard), 0)
        return after_flat * (1 - disregard.rate)
