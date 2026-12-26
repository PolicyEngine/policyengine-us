from policyengine_us.model_api import *


class wa_wccc_is_in_school_this_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Washington WCCC school attendance this month"
    documentation = (
        "Includes kindergarten and qualifying home-based instruction. "
        "Supply monthly enrollment for changes during the year. Otherwise "
        "use annual K-12 attendance, which defaults to ages five through 17."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003"

    def formula(person, period, parameters):
        return person("is_in_k12_school", period.this_year)
