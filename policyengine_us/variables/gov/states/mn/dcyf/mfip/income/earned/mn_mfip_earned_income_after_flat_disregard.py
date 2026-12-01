from policyengine_us.model_api import *


class mn_mfip_earned_income_after_flat_disregard(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP earnings after exclusions and the flat disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.03#stat.256P.03.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
        "https://www.revisor.mn.gov/statutes/cite/645.45",
    )
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.income.earned_income_disregard
        age = person("monthly_age", period)
        attends_school = person("mn_mfip_meets_student_attendance_requirement", period)
        earnings = person("tanf_gross_earned_income", period)
        earnings = where((age < 18) & attends_school, 0, earnings)

        # Each wage earner can use the flat disregard up to their own earnings.
        return earnings - min_(max_(earnings, 0), p.flat_amount)
