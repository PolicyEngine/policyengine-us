from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def outside_unit_by_student_age(person, period, parameters):
    """A dependent of student age who is no qualifying child, parent or applicant.

    dc_tanf_is_assistance_unit_member reads this too, so it can't read a variable
    that asks who is in the unit.
    """
    p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
    age = person("age_in_month", period)
    # A secondary pupil ages out at 19 (§ 4-201.01(5A)(B)). They do
    # not rejoin the unit as an adult on their birthday.
    pupil = (
        person("is_in_k12_school", period.this_year)
        | person("is_in_secondary_school", period.this_year)
        | (person("dc_pap_full_time_secondary_student", period) == 1)
    )
    student_age = (age >= p.minor_child) & (
        (age < p.student_dependent) | ((age == p.student_dependent) & pupil)
    )
    # An is_parent entry in another home stores false for everybody without one.
    # Parent ids and a count of own children still show who is a parent.
    year = period.this_year
    parent = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    return (
        student_age
        & person("is_tax_unit_dependent", period)
        & person("dc_tanf_immigration_status_eligible_person", period)
        & ~person("dc_pap_eligible_child", period)
        & ~person("dc_gac_eligible_child", period)
        & ~person("is_pregnant", period)
        & ~parent
    )


class dc_tanf_excluded_student_age_dependent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Dependent outside the DC TANF assistance unit under the student age rule"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)"
    defined_for = "dc_tanf_immigration_status_eligible_person"

    def formula(person, period, parameters):
        return outside_unit_by_student_age(person, period, parameters)
