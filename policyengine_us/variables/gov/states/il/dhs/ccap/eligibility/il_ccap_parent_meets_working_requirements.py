from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_military_retirement_pay import (
    working_parents,
)


def parent_is_working(person, period):
    return (
        add(
            person,
            period,
            [
                "employment_income",
                "self_employment_income",
                "sstb_self_employment_income",
            ],
        )
        > 0
    )


def is_pupil(person, year):
    """In school without college: by entry, or at 5 to 17 without one."""
    # Another person's entry leaves is_in_k12_school false for a pupil without
    # one, so the ages of its formula apply here too.
    age = person("age", year)
    in_k12 = where(
        reported(person, "is_in_k12_school", year),
        person("is_in_k12_school", year),
        (age >= 5) & (age <= 17),
    )
    return in_k12 | person("is_in_secondary_school", year)


def attends_school_full_time(person, year):
    # Another person's entry leaves this false for a student without one.
    blank = ~reported(person, "is_full_time_student", year)
    return person("is_full_time_student", year) | (
        blank & (is_pupil(person, year) | person("is_full_time_college_student", year))
    )


class il_ccap_parent_meets_working_requirements(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent meets Illinois Child Care Assistance Program (CCAP) working requirements"
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=104995"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        parents = working_parents(person, period)
        is_working = parent_is_working(person, period)
        is_full_time_student = attends_school_full_time(person, period.this_year)
        ineligible_parent = parents & ~(is_working | is_full_time_student)
        return spm_unit.sum(ineligible_parent) == 0
