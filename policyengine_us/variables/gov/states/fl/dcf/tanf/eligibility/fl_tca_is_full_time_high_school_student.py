from policyengine_us.model_api import *


class fl_tca_is_full_time_high_school_student(Variable):
    value_type = bool
    entity = Person
    label = "Attends high school or its equivalent full time for Florida TCA"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=30",
    )
    documentation = """
    The school decides what full-time attendance is. By default, a person in
    secondary school who is a full-time student counts. Set this input to false
    for a middle school student, whom the yearly inputs can't tell apart. The
    model assumes that a person in secondary school attends full time unless
    is_full_time_student is false. An entry for one person sets everybody
    without an entry to false, so enter it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        in_secondary_school = person("is_in_secondary_school", period.this_year)
        full_time = person("is_full_time_student", period.this_year)
        return in_secondary_school & full_time
