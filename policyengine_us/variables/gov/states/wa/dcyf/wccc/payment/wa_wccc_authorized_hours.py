from policyengine_us.model_api import *


class wa_wccc_authorized_hours(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    default_value = -1
    label = "Washington WCCC authorized hours"
    documentation = (
        "All hours authorized for the month with an in-home provider or "
        "relative. The extra hours approved for a school-age child belong in "
        "it. Zero is an explicit authorization. The default of -1 means "
        "not entered."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"
