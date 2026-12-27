from policyengine_us.model_api import *


class fl_tca_has_verified_pregnancy_work_restriction(Variable):
    value_type = bool
    entity = Person
    label = "Has a verified pregnancy work restriction for Florida TCA"
    definition_period = MONTH
    documentation = (
        "Florida DCF has verified that a licensed physician ordered a "
        "restriction from work activities during this pregnancy."
    )
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        # PDF pages 62-63
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=62",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return person.filled_array(False)
