from policyengine_us.model_api import *


class vt_reach_up_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Vermont Reach Up countable earned income for each person"
    unit = USD
    definition_period = MONTH
    reference = (
        # Rule 2276(O), carried forward in Rule 2253(a)(16).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B11-04F.pdf#page=30",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/B23-04.pdf#page=90",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=78",
        "https://legislature.vermont.gov/statutes/section/33/011/01103",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up.income.earned_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        # Entered full-time attendance makes a student, whatever the student input says.
        student = person("vt_reach_up_student", period) | person(
            "vt_reach_up_full_time_secondary_student", period
        )
        dependent_child = person("vt_reach_up_dependent_child", period)
        countable = where(dependent_child & student, 0, gross_earned)
        return max_(countable - p.flat, 0) * (1 - p.rate)
