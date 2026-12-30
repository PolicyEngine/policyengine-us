from policyengine_us.model_api import *


class medicaid_child_home_care_mn_spenddown_met(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota child met a TEFRA spenddown"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://hcopub.dhs.state.mn.us/epm/2_3_6_3.htm",
    )
    documentation = "Report a completed child-only MA-ABD spenddown for the period being assessed. This does not compute the spenddown or the cost of the family contribution."
