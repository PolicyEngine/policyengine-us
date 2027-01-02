from policyengine_us.model_api import *


class wa_wccc_school_start_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.WA
    default_value = 0
    label = "Washington WCCC month in which the child starts school"
    documentation = (
        "The year and month in which the child starts kindergarten or school, "
        "as one number, such as 202609 for September 2026. The child counts as "
        "out of school before that month and in school from it on. An entry for "
        "one year also counts in the next. The default of 0 means not entered, "
        "and the annual school entry decides."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003"
