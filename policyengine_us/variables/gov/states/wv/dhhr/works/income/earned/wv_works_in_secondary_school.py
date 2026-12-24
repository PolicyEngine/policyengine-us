from policyengine_us.model_api import *


class wv_works_in_secondary_school(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in secondary school or an equivalent program for WV WORKS"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=583"
    documentation = (
        "Uses annual school enrollment when no monthly value is supplied. Supply "
        "monthly values when the person starts or leaves school during the year."
    )
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        return person("is_in_secondary_school", period.this_year)
