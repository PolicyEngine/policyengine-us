from policyengine_us.model_api import *


class wa_tanf_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Washington TANF full-time minor student earnings exemption"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=74.08A.230",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0070",
    )
    defined_for = StateCode.WA

    def formula(person, period, parameters):
        is_minor = person("is_child", period.this_year)
        full_time_student = person("is_full_time_student", period.this_year)
        return is_minor & full_time_student
