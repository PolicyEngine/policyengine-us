from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.eligibility.sd_tanf_school_attendance import (
    SDTANFSchoolAttendance,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_secondary_attendance import (
    SdTanfSecondaryAttendance,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

# ARSD 67:10:01:01(5) defines both age limits.
NON_STUDENT_AGE_LIMIT = 18
FULL_TIME_SECONDARY_AGE_LIMIT = 19


def is_full_time_secondary(person, period, monthly, *, for_earnings=False):
    year = period.this_year
    annual = person("sd_tanf_secondary_attendance", year)
    full_year = annual == SdTanfSecondaryAttendance.FULL_TIME
    unknown = annual == SdTanfSecondaryAttendance.UNKNOWN
    general = person("is_full_time_student", year) & person(
        "is_in_secondary_school", year
    )
    full_month = monthly == SDTANFSchoolAttendance.FULL_TIME_SECONDARY
    # Wages use the monthly entries if the pupil has any in the year.
    # Dependency uses the annual entry first.
    if for_earnings:
        unspecified = np.all(
            [
                person("sd_tanf_school_attendance", month)
                == SDTANFSchoolAttendance.BELOW_HALF_TIME
                for month in year.get_subperiods(MONTH)
            ],
            axis=0,
        )
        return full_month | (unspecified & (full_year | (unknown & general)))
    return full_year | (unknown & (full_month | general))


class sd_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets South Dakota TANF dependent-child age and enrollment rules"
    definition_period = MONTH
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html"
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        year = period.this_year
        unit = person.spm_unit
        units = unit.reference_entity.members_entity_id
        settled = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        for index in co_resident_parent_indices(person, year):
            settled |= (index >= 0) & (units[index] == units)

        # Without links, graduation can hide a younger child's parent and wages.
        # Ignore monthly attendance for dependency only, preserving annual inputs.
        unresolved = unit.any((age < NON_STUDENT_AGE_LIMIT) & ~settled)
        attendance = person("sd_tanf_school_attendance", period).copy()
        meets_conditions = person("sd_tanf_meets_child_dependency_conditions", period)
        attendance[unresolved | ~meets_conditions] = (
            SDTANFSchoolAttendance.BELOW_HALF_TIME.index
        )
        full_time_secondary = is_full_time_secondary(person, period, attendance)
        return age < where(
            full_time_secondary, FULL_TIME_SECONDARY_AGE_LIMIT, NON_STUDENT_AGE_LIMIT
        )
