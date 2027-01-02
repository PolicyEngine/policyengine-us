from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ktap.eligibility.ky_ktap_has_left_school import (
    left_school,
)


class ky_ktap_is_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Full-time secondary school student for Kentucky K-TAP"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=2",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        in_school = person("is_in_secondary_school", period.this_year)
        return in_school & ~left_school(person, period)
