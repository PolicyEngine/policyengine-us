from policyengine_us.model_api import *


class vt_reach_up_student(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up student for the earnings exclusion"
    documentation = "Full- or part-time enrollment, including less than half-time study and breaks with planned return. Supply monthly status for breaks, withdrawal or changes from annual enrollment. Enter true for a child under 18 who attends part time, because the annual inputs do not show part-time attendance below secondary school. False also ends full-time secondary attendance for the month, unless vt_reach_up_full_time_secondary_student is entered as true. Once anyone has an entry for a month, enter every student for that month, because a missing entry then counts as false."
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=78"

    def formula(person, period, parameters):
        year = period.this_year
        # Full-time status already includes imputed K-12 enrollment.
        # Do not reapply that imputation after an explicit false.
        return (
            person("is_full_time_student", year)
            | person("is_in_secondary_school", year)
            | person("four_year_college_student", year)
            | person("is_part_time_college_student", year)
            | person("technical_institution_student", year)
        )
