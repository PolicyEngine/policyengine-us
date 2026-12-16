from policyengine_us.model_api import *


class wa_sfa_receives_special_education(Variable):
    value_type = bool
    entity = Person
    label = "Receives special education that qualifies for WA SFA"
    definition_period = MONTH
    documentation = (
        "Receives special education due to disability under RCW 28A.155.020."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/rcw/default.aspx?cite=28A.155.020",
    )
