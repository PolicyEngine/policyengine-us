from policyengine_us.model_api import *


class wa_sfa_student_pathway_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington SFA student pathway eligible"
    documentation = (
        "Whether a 19 or 20 year old is a full-time student in secondary "
        "school or in training at an equivalent level, or a student with a "
        "disability in secondary school. Secondary school with a disability "
        "stands in for the special education that the rule names. Attendance, "
        "progress and completion are not tracked: somebody who has completed "
        "the program is no longer in secondary school."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # WAC 388-400-0010(2)(c): SFA pathway for 19-20 year old students.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        # WAC 388-404-0005(3): student definition for the SFA pathway.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
        in_age_range = p.age_eligible.calc(age)
        # Vocational training counts at the secondary level only, and
        # is_in_secondary_school includes it. Attending a technical institution
        # doesn't show the level.
        in_secondary = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year) & ~person(
            "wa_tanf_attends_school_part_time", year
        )
        return in_age_range & in_secondary & (full_time | person("is_disabled", year))
