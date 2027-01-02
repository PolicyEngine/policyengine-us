from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def within_child_age_limit(person, period, parameters):
    """Under 18, or under 19 and a full-time secondary student, on any tax return."""
    p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
    age = each_age_in_month(person, period)
    # A monthly input for one person leaves -1 for every omitted row.
    status = person("dc_pap_full_time_secondary_student", period)
    year = period.this_year
    # The policy manual counts an ordinary high school program as full time.
    # So only an entry for the student makes the attendance part time.
    entered = entered_for(person, "is_full_time_student", year)
    if has_input_for_period(person.simulation, "is_full_time_student", year):
        # Without an entry on any person's row, the values come from a chart
        # or were set later, and then they cover everybody.
        entered |= not entered.any()
    full_time = person("is_full_time_student", year) | ~entered
    # is_in_k12_school is worked out only through 17, so at 18 it is an entry.
    in_school = person("is_in_secondary_school", year) | (
        person("is_in_k12_school", year) & (person("age", year) >= p.minor_child)
    )
    annual_status = (
        in_school & full_time & ~person("is_full_time_college_student", year)
    )
    full_time_secondary_student = where(status == -1, annual_status, status == 1)
    graduates_by_19 = person("dc_pap_expected_to_graduate_by_19", period)
    qualifies_for_student_limit = full_time_secondary_student & where(
        p.student_limit_requires_graduation_by_19, graduates_by_19, True
    )
    age_limit = where(qualifies_for_student_limit, p.student_dependent, p.minor_child)
    return age < age_limit


class dc_pap_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for DC Public Assistance Programs based on demographics"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
    )
    defined_for = "dc_tanf_immigration_status_eligible_person"

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        return dependent & within_child_age_limit(person, period, parameters)
