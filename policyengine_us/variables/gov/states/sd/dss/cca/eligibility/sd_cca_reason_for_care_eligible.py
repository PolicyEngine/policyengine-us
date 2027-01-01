from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _is_pupil(person, year):
    # ARSD 67:47:01:03.01 frees parents in high school from the hours. One
    # person's school entry turns the default off for everybody else, so give
    # people without an entry the default for their age.
    age = person("age", year)
    k12 = where(
        reported(person, "is_in_k12_school", year),
        person("is_in_k12_school", year),
        (age >= 5) & (age < 18),
    )
    student = where(
        reported(person, "is_full_time_student", year),
        person("is_full_time_student", year),
        person("is_full_time_college_student", year) | k12,
    )
    return student | person("is_in_secondary_school", year)


class sd_cca_reason_for_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota CCA reason-for-care eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=21",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:03",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:03.01",
    )

    def formula(person, period, parameters):
        # A child needs care when every caretaker is in an approved activity
        # or when the child receives or needs protective services
        # (ARSD 67:47:01:03), mirroring the federal CCDF reason-for-care
        # pattern.
        parent_activity_eligible = person.spm_unit("sd_cca_activity_eligible", period)
        if period.start.year >= 2025:
            # Manual 7.1. A dependent caretaker may be absent from the
            # head/spouse test. Count only this child's parents in the unit.
            year = period.this_year
            unit = person.spm_unit.reference_entity.members_entity_id
            active = person("sd_cca_parent_in_eligible_activity", period) | _is_pupil(
                person, year
            )
            approved = person.spm_unit("meets_ccdf_activity_test", year)
            for index in co_resident_parent_indices(person, year):
                parent = np.maximum(index, 0)
                in_unit = (index >= 0) & (unit[parent] == unit)
                parent_activity_eligible = parent_activity_eligible & (
                    ~in_unit | active[parent] | approved
                )
        protective_services = person(
            "receives_or_needs_protective_services", period.this_year
        )
        return parent_activity_eligible | protective_services
