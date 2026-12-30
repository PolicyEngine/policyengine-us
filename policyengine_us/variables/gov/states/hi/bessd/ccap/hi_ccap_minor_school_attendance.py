from policyengine_us.model_api import *


class HICCAPMinorSchoolAttendance(Enum):
    NOT_STATED = "Not stated"
    LESS_THAN_HALF_TIME = "Less than half time, or not in school"
    AT_LEAST_HALF_TIME = "At least half time"


class hi_ccap_minor_school_attendance(Variable):
    value_type = Enum
    possible_values = HICCAPMinorSchoolAttendance
    default_value = HICCAPMinorSchoolAttendance.NOT_STATED
    entity = Person
    label = "Hawaii CCAP school attendance of a child under 18"
    documentation = (
        "Whether a child under 18 with earnings goes to school or college at "
        "least half time. The earnings then don't count as family income, "
        "also during vacations if the child goes back afterwards. Without an "
        "answer, a full-time student and a part-time college student count "
        "as at least half time."
    )
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=30",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=24",
    )
