from policyengine_us.model_api import *


class ms_tanf_attends_school_at_least_half_time(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF student enrolled at least half-time"
    documentation = (
        "Monthly enrollment in school or vocational training at least half-time, "
        "including temporary breaks when the student will resume enrollment. "
        "Defaults to the available annual student indicators. An entry for one "
        "person sets everybody without an entry to false, so enter it for each "
        "person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469"

    def formula(person, period, parameters):
        year = period.this_year
        return person("is_full_time_student", year) | person(
            "is_part_time_college_student", year
        )
