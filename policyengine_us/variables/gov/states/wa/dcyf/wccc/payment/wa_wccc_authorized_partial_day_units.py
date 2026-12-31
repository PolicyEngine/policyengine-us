from policyengine_us.model_api import *


class wa_wccc_authorized_partial_day_units(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    default_value = -1
    label = "Washington WCCC authorized partial day units"
    documentation = (
        "The partial days of care authorized for the month at a center or family "
        "home. A count stays in force in later months until another number or -1 "
        "is entered. If any of the three day counts is entered, one that was "
        "never entered is zero. Zero is an explicit authorization. The default "
        "of -1 means not entered."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"
