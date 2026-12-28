from policyengine_us.model_api import *


class wa_wccc_is_in_school_this_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Washington WCCC school attendance this month"
    documentation = (
        "Includes kindergarten and qualifying home-based instruction. "
        "An answer holds for its month only, so a child who starts school during "
        "the year needs wa_wccc_school_start_month or an answer for each month. "
        "Otherwise the annual K-12 attendance counts, which defaults to ages "
        "five through 17."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003"

    def formula(person, period, parameters):
        start = person("wa_wccc_school_start_month", period.this_year)
        month = period.start.year * 100 + period.start.month
        in_school = person("is_in_k12_school", period.this_year)
        return where(start > 0, month >= start, in_school)
