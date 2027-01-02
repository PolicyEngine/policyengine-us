from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
)


class ok_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF gross earned income after the student exclusion"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Oklahoma excludes the earnings of full-time students who are children "
        "in the TANF case. A parent under 18 with a case of their own is the "
        "adult in that case, even when claimed as a tax dependent. "
        "own_children_in_household or the child's parent IDs can identify "
        "the student as a parent."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=40",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/340-10%20Circulation%20AFS%20TANF%20Perm.pdf#page=33",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=36",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=27",
    )
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        earnings = person("tanf_gross_earned_income", period)
        p = parameters(period).gov.states.ok.dhs.tanf.income
        if not p.student_earnings_disregard:
            return earnings

        year = period.this_year
        secondary = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year) | (
            (secondary | person("is_in_k12_school", year))
            & ~reported(person, "is_full_time_student", year)
        )
        full_time_secondary = full_time & secondary
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age", year)
        child = age < where(
            full_time_secondary, age_limit.student, age_limit.non_student
        )
        # The birthday month is the last month of the student exclusion.
        child = child | (
            (age == age_limit.student) & person("ok_tanf_is_dependent_child", period)
        )
        # OAC 340:10-3-40(17) covers a child filing separately too. Keep
        # the tax role proxy when the filer hasn't answered about parenthood.
        dependent = person("is_tax_unit_dependent", year)
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        answered = reported(person, "own_children_in_household", year) | reported(
            person, "is_parent", year
        )
        member = person("ok_tanf_is_assistance_unit_member", period)
        student = child & full_time & (dependent | (member & answered & ~parent))

        # Only two IDs on the same child establish that the other adult
        # is a co-parent rather than a possible caretaker of the student.
        adult = person("age", year) >= age_limit.non_student
        unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        shared = (
            child
            & (first >= 0)
            & (second >= 0)
            & (unit[first] == unit)
            & (unit[second] == unit)
        )
        has_adult_coparent = np.zeros(person.count, dtype=bool)
        has_adult_coparent[first[shared & adult[second]]] = True
        has_adult_coparent[second[shared & adult[first]]] = True
        other_adults = person.spm_unit.sum(adult) - adult
        no_caretaker = (other_adults == 0) | ((other_adults == 1) & has_adult_coparent)

        # An excluded adult in another unit could be the student's parent.
        excluded = adult & ~member
        excluded_elsewhere = person.household.sum(excluded) > person.spm_unit.sum(
            excluded
        )
        own_case = parent & no_caretaker & ~excluded_elsewhere
        return where(student & ~own_case, 0, earnings)
