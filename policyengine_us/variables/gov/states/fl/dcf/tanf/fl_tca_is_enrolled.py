from policyengine_us.model_api import *


class fl_tca_is_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Is enrolled in Florida Temporary Cash Assistance"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
    )
    documentation = (
        "Enrollment for the current-participant route. Defaults to the "
        "person's receipt of Florida Temporary Cash Assistance that month."
    )

    def formula(person, period, parameters):
        return person("fl_tca_received_cash_assistance", period)
