from policyengine_us.model_api import *


class me_tanf_has_eligible_child(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF unit meets child age and attendance requirements"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula_1997_06_12(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        secondary_student = person("is_in_secondary_school", year)
        full_time_student = person("is_full_time_student", year)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        limit = where(
            secondary_student & full_time_student,
            age_limit.student,
            age_limit.non_student,
        )
        return spm_unit.any(person("age_in_month", period) < limit)
