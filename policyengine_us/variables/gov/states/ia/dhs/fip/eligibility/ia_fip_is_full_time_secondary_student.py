from policyengine_us.model_api import *


class ia_fip_is_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP full-time secondary or equivalent student"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=10"
    )
    documentation = (
        "Supply school-certified full-time attendance when known. Otherwise "
        "use the shared secondary enrollment and full-time student indicators."
    )

    def formula(person, period, parameters):
        year = period.this_year
        return person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
