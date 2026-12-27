from policyengine_us.model_api import *


class fl_tca_minor_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Florida TCA age limits for a minor child"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.0252.html",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=49",
    )
    documentation = """
    Under 18, or under 19 and a full-time student in secondary school or its
    equivalent. The definition also asks that the child is unmarried and not
    emancipated, which the model doesn't check.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        full_time = person("fl_tca_is_full_time_high_school_student", period)
        age_limit = where(full_time, p.student, p.non_student)
        return person("age_in_month", period) < age_limit
