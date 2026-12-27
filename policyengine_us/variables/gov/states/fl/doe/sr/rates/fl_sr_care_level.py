from policyengine_us.model_api import *


class FLSRCareLevel(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    TWO_YEAR_OLD = "2 Year Old"
    PRESCHOOL_3 = "Preschool 3"
    PRESCHOOL_4 = "Preschool 4"
    PRESCHOOL_5 = "Preschool 5"
    SCHOOL_AGE = "School Age"


class fl_sr_care_level(Variable):
    value_type = Enum
    possible_values = FLSRCareLevel
    default_value = FLSRCareLevel.SCHOOL_AGE
    entity = Person
    definition_period = MONTH
    label = "Florida School Readiness care level"
    documentation = (
        "Ages in years through 5, then school age. A 5-year-old entered as in "
        "kindergarten or school is school age too: for the year in "
        "is_in_k12_school, or by month in fl_sr_school_enrollment. Without "
        "such an entry a 5-year-old is Preschool 5."
    )
    defined_for = StateCode.FL
    reference = (
        "https://flrules.elaws.us/fac/6m-4.500",
        # Form DEL-SR 20, Exhibit 5 lists Preschool 5 as 60 to under 72 months
        # and School Age as "In School". PDF pages 35-36 and 34-35
        "https://flrules.org/gateway/readRefFile.asp?refId=15178&filename=Form%20DEL-SR%2020.pdf#page=35",
        "https://flrules.org/gateway/readRefFile.asp?refId=19027&filename=Form%20DEL-SR%2020_clean%206M-4.610.pdf#page=34",
    )

    def formula(person, period, parameters):
        # The reimbursement schedule's care levels are single-year age bands
        # (Infant <1, Toddler 1, 2 Year Old 2, Preschool 3/4/5 = ages 3/4/5,
        # School Age 6+). The bracket parameter returns the enum index by age.
        year = period.this_year
        age = person("age", year)
        p = parameters(period).gov.states.fl.doe.sr.rates.care_level_age
        level = p.calc(age)
        enrollment = person("fl_sr_school_enrollment", period)
        in_school = enrollment != enrollment.possible_values.NONE
        # The model assumes that every child of 5 is in school, so only an
        # entered value shows that this one is.
        in_k12_school = person("is_in_k12_school", year)
        if has_input_for_period(person.simulation, "is_in_k12_school", year):
            in_school = in_school | in_k12_school
        return where(
            (level == FLSRCareLevel.PRESCHOOL_5.index) & in_school,
            FLSRCareLevel.SCHOOL_AGE.index,
            level,
        )
