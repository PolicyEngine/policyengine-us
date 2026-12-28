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
        age = person("age_in_month", period)
        secondary_student = person("is_in_secondary_school", year)
        full_time_student = person("is_full_time_student", year)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        # Without an entry, is_full_time_student covers only ages 5 to 17. So
        # the school entry alone counts for a pupil below 19 in the yearly age.
        school_entry_counts = full_time_student | (
            person("age", year) < age_limit.federal_student
        )
        limit = where(
            secondary_student & school_entry_counts,
            age_limit.student,
            age_limit.non_student,
        )
        return spm_unit.any(age < limit)
