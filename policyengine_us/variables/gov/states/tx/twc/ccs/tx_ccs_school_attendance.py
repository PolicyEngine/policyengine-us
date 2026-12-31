from policyengine_us.model_api import *


class TXCCSSchoolAttendance(Enum):
    NONE = "Not attending school"
    SECONDARY = "Attending high school or the equivalent"
    OTHER = "Attending another school"


class tx_ccs_school_attendance(Variable):
    value_type = Enum
    possible_values = TXCCSSchoolAttendance
    default_value = TXCCSSchoolAttendance.NONE
    entity = Person
    definition_period = MONTH
    label = "Texas CCS school attendance"
    documentation = (
        "School attendance in the application month, including attendance "
        "below half time. Annual student indicators supply the default."
    )
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=28"  # 40 TAC §809.44(b)(10)

    def formula(person, period):
        year = period.this_year
        secondary = person("is_in_secondary_school", year)
        other = person("is_full_time_student", year) | person(
            "is_part_time_college_student", year
        )
        return select(
            [secondary, other],
            [TXCCSSchoolAttendance.SECONDARY, TXCCSSchoolAttendance.OTHER],
            default=TXCCSSchoolAttendance.NONE,
        )
