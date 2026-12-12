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
    documentation = (
        "Use the school's classification of full-time attendance for the "
        "budget month. High school or an equivalent level qualifies."
    )
