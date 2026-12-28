from policyengine_us.model_api import *


class wa_wccc_authorized_partial_day_units(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    default_value = -1
    label = "Washington WCCC authorized partial day units"
    documentation = (
        "Enter the licensed care schedule by day type. Supplying any count makes omitted counts zero. "
        "Zero is an explicit authorization. The default of -1 means unspecified."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"
