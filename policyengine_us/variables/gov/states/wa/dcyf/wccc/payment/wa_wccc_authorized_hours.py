from policyengine_us.model_api import *


class wa_wccc_authorized_hours(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    default_value = -1
    label = "Washington WCCC authorized hours"
    documentation = (
        "Total in-home or relative hours including contingency hours. "
        "Zero is an explicit authorization. The default of -1 means unspecified."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"
