from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    reported_false,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    possible_parent,
    unlinked_parent,
)


class ak_atap_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Alaska ATAP assistance unit size"
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/statutes.asp?media=print&secStart=47.27.900&secEnd=47.27.900",
        "https://health.alaska.gov/en/services/alaska-temporary-assistance/",
        # PDF pages 2-3
        "http://dpaweb.hss.state.ak.us/POLICY/PDF/TA-Standards.pdf#page=2",
        "https://www.ecfr.gov/current/title-45/section-260.30",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        child, parent, incapacitated, excluded = _unit_roles(
            spm_unit, period, parameters
        )
        children = spm_unit.sum(child)
        count_both_parents = (spm_unit.sum(parent) >= 2) & spm_unit.any(
            parent & incapacitated
        )

        # A pregnant parent can be the sole assistance unit member even
        # when an excluded 18-year-old pupil lives in the home.
        pregnant_alone = (spm_unit("spm_unit_size", year) == 1) & spm_unit.any(
            person("is_pregnant", period)
        )
        pregnant_with_pupil = (
            spm_unit.any(excluded)
            & (children == 0)
            & spm_unit.any(~excluded & person("is_pregnant", period))
        )
        adult_included = (children > 0) & spm_unit.any(~child)
        return where(
            pregnant_alone | pregnant_with_pupil,
            1,
            where(adult_included, children + 1 + count_both_parents, 0),
        )


def _unit_roles(spm_unit, period, parameters, *, require_evidence=False):
    person = spm_unit.members
    year = period.this_year
    # Use the TANF age test. Pregnancy alone also qualifies an adult
    # for demographic eligibility but does not make her a child.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", year)
    age_eligible_child = person("age", year) < where(student, p.student, p.non_student)
    age = each_age_in_month(person, period)
    full_time = person("is_full_time_student", year)
    part_time = (
        student
        & (age >= p.non_student)
        & reported_false(person, "is_full_time_student", year)
        & ~full_time
    )
    # Count the sibling who preserves eligibility until their birthday.
    age_eligible_child = age_eligible_child | (
        person.spm_unit.any(age_eligible_child & part_time)
        & ((age < p.non_student) | ((age < p.student) & student & full_time))
    )
    # Resolve parental roles before counting qualifying children so an
    # 18-year-old secondary-school student who is a parent or spouse is
    # not counted as an additional child.
    unlinked = (
        possible_parent(person, year)
        if require_evidence
        else unlinked_parent(person, year)
    )
    has_open_parent_slot = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    open_age_child = age_eligible_child & has_open_parent_slot
    other_open_age_child_in_spm = (
        person.spm_unit.sum(open_age_child) - open_age_child > 0
    )
    known_parent = (linked_child_count(person, year, age_eligible_child) > 0) | (
        unlinked & other_open_age_child_in_spm
    )
    # When no parent link or own_children_in_household input identifies a
    # parent, fall back to tax-unit spouse or a tax-unit head with another
    # age-eligible child in their tax unit.
    fallback_caretaker = person("is_tax_unit_spouse", year) | (
        person("is_tax_unit_head", year)
        & (person.tax_unit.sum(age_eligible_child) - age_eligible_child > 0)
    )
    child = age_eligible_child & ~where(
        person.spm_unit.any(known_parent),
        known_parent,
        fallback_caretaker,
    )
    # AS 47.27.900(9)(A)(ii): at 18 only a full-time pupil is a dependent
    # child. Core reads a blank is_full_time_student as false once somebody
    # else has an entry, so only the pupil's own answer counts. A chart can turn
    # that answer into true, so the value itself has to be false too.
    part_time_pupil = child & part_time
    # Preserve the existing treatment of pupil wages outside the monthly
    # sibling rule. A sibling who ages out still matters in the birthday
    # month if a younger child remains in the unit.
    sibling_ages_out = person.spm_unit.any(
        ~student
        & (person("age", year) >= p.non_student)
        & (
            (age < p.non_student)
            | (each_age_in_month(person, year.first_month) < p.non_student)
        )
    )
    pupil_wages = person.spm_unit.any(
        part_time_pupil & (person("tanf_gross_earned_income", period) != 0)
    )
    excluded = part_time_pupil & (sibling_ages_out | ~pupil_wages)
    # Pregnancy can independently qualify the only pupil in the home.
    excluded &= ~person("is_pregnant", period) | person.spm_unit.any(child & ~excluded)
    child = child & ~excluded
    # Identify parents of qualifying children across the SPM unit, keeping
    # unlinked parents when a qualifying child has an omitted parent slot.
    open_child = child & has_open_parent_slot
    if require_evidence:
        # Household links may cross SPM units. Only local children establish
        # two parents for the summer schedule.
        unit = spm_unit.members_entity_id
        linked = person.filled_array(False)
        for index in co_resident_parent_indices(person, year):
            local = child & (index >= 0) & (unit[index] == unit)
            linked[index[local]] = True
    else:
        linked = linked_child_count(person, year, child) > 0
    identified_parent = linked | (
        unlinked & (person.spm_unit.sum(open_child) - open_child > 0)
    )
    parent = ~child & identified_parent
    if not require_evidence:
        parent |= (
            ~child
            & ~person.spm_unit.any(identified_parent)
            & person("is_tax_unit_head_or_spouse", year)
        )
    # Approximate inability to work full time with the available indicators.
    incapacitated = person("is_incapable_of_self_care", year) | person(
        "is_permanently_and_totally_disabled", year
    )
    return child, parent, incapacitated, excluded
