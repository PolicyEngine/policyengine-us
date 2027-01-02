from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.eligibility.wy_power_eligible import (
    qualifying_people,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)
from policyengine_us.variables.gov.states.wy.dfs.power.income.wy_power_student_earnings_exempt import (
    secondary_pupil,
)


def _receives_ssi(person, period):
    return person("ssi", period) > 0


def _dependent_child(person, period, parameters, age=None):
    # W.S. 42-2-104(b), as in wy_power_parent_of_ssi_child.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = secondary_pupil(person, period)
    if age is None:
        age = person("age_in_month", period)
    return age < where(student, p.student, p.non_student)


def _linked_parents(person, first, second, children):
    """Parents named by selected children in their own SPM unit."""
    unit = person.spm_unit.reference_entity.members_entity_id
    parents = np.zeros(person.count, dtype=bool)
    for slot in (first, second):
        same_unit = (slot >= 0) & (unit[slot] == unit)
        parents[slot[children & same_unit]] = True
    return parents


def _minor_parent_at_home(person, period, parameters, member):
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    with_parent = ((first >= 0) & (unit[first] == unit) & member[first]) | (
        (second >= 0) & (unit[second] == unit) & member[second]
    )
    age = person("age_in_month", period)
    dependent = member & _dependent_child(person, period, parameters, age)
    linked = _linked_parents(person, first, second, dependent)
    # A household count alone cannot locate a child across different units.
    # Require just one other dependent, younger and without conflicting IDs.
    unlinked = dependent & ~has_parent_ids(person, year)
    reported = (
        (person("own_children_in_household", year) > 0)
        & (person.household.sum(dependent) == 2)
        & (person.spm_unit.sum(dependent) == 2)
        & (person.spm_unit.min(where(unlinked, age, np.inf)) < age)
    )
    return (
        member
        & (age < 18)
        & with_parent
        & (linked | reported)
        & (person("ssi_co_resident_spouse_index", year) < 0)
        & ~person("wy_power_emancipated", period)
    )


def _budget_grandparent(person, period, parameters):
    """DFS §1101(B) wage budget, before excluding the resident grandparent."""
    unit = person.spm_unit
    possible = unit.nb_persons() == 3
    if period.start < (2026, 1, 1) or not np.any(possible):
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    age = person("age_in_month", period)
    dependent = _dependent_child(person, period, parameters, age)
    ssi = _receives_ssi(person, period)
    minor = _minor_parent_at_home(person, period, parameters, ~ssi)
    first, second = co_resident_parent_indices(person, year)
    grandparent = _linked_parents(person, first, second, minor)
    baby = dependent & ~minor
    competing_claim = grandparent & (
        dependent
        | person("is_pregnant", year)
        | (person("own_children_in_household", year) > 1)
        | _linked_parents(person, first, second, baby)
    )
    separate = (
        possible
        & (unit.sum(minor) == 1)
        & (unit.sum(grandparent) == 1)
        & (unit.sum(baby) == 1)
        & (unit.min(where(baby, age, np.inf)) < unit.max(where(minor, age, -1)))
        & ~unit.any(
            competing_claim | ssi | (person("ssi_co_resident_spouse_index", year) >= 0)
        )
    )
    candidate = grandparent & separate
    if not np.any(candidate):
        return candidate
    # Preserve §506 where deductions for other income are unconfirmed.
    return (
        candidate
        & (
            person("tanf_gross_earned_income", period)
            == person("employment_income_before_lsr", period)
        )
        & (person("wy_power_gross_unearned_income", period) == 0)
        & (person("self_employment_income_before_lsr", period) == 0)
        & (person("sstb_self_employment_income_before_lsr", period) == 0)
    )


class wy_power_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Wyoming POWER assistance unit"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-500-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=14",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
    )

    documentation = (
        "Under W.S. 42-2-104(b), enter monthly_age across a birthday. "
        "For an 18-year-old pupil, enter is_in_secondary_school as true "
        "even on a separate return. Zero wages and full-time college attendance "
        "do not establish secondary attendance. Without an entry, a pupil who "
        "turns 18 from September on, or from June on with a yearly age of 17, "
        "stays a dependent child through December. Enter is_full_time_student "
        "or is_in_k12_school as false for a school leaver. False for "
        "is_in_secondary_school counts "
        "as a blank. A pupil who turns 19 before June is no dependent child. "
        "Before 18, a pupil's wages count only if is_full_time_student or "
        "is_in_k12_school is false. "
        "If overriding wy_power_unit_member, enter a value "
        "for every person in the unit for that month. "
        "DFS Section 507 excludes SSI recipients and grown children who are no "
        "longer dependent and live with another adult caretaker. Use "
        "parent_1_id or parent_2_id to identify a grown child at least 13 "
        "years older than the youngest dependent child. A positive "
        "own_children_in_household keeps a young second parent in the unit. "
        "Enter this count for each person because supplying it for one "
        "sets missing entries to zero (false). Under §§506–507, an adult or "
        "emancipated parent and their dependent children form their own unit, "
        "also during secondary school, when both generations are linked and no "
        "other claim appears. Each child "
        "must name the adult or emancipated parent by parent_1_id or "
        "parent_2_id, and that parent must name the grandparent(s). A named "
        "grandparent's spouse also counts. Give two families that both have "
        "dependent children a separate SPM unit each. An emancipated minor "
        "without a dependent child leaves the unit if no dependent child "
        "remains or a qualifying sibling stays with the parent, unless "
        "the minor or their spouse in the unit is pregnant."
        " From 2026, §1101(B) budgets a minor parent and baby separately "
        "from one resident grandparent with wages or no income. Only wages "
        "above the grandparent's disregard and allowance count. Put a "
        "nonmember partner in a separate SPM unit. For a parent on another "
        "return, enter their nonzero person_id as the child's parent_1_id "
        "or parent_2_id. Put spouses in one two-person marital unit. Enter "
        "is_full_time_student as false for part-time attendance and "
        "wy_power_student_earnings_exempt as false if no adult provides care."
    )

    def formula(person, period, parameters):
        excluded = _grown_child_with_other_adult(person, period, parameters)
        member = ~_receives_ssi(person, period) & ~excluded
        grandparents, siblings = _separate_relatives(person, period, parameters)
        return (
            member
            & ~grandparents
            & ~siblings
            & ~_budget_grandparent(person, period, parameters)
        )


def _separate_relatives(person, period, parameters):
    """Section 507 grandparents and emancipated minors outside the unit."""
    # Table II coverage starts in July 2014.
    if period.start < (2014, 7, 1):
        return person.filled_array(False), person.filled_array(False)
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    spouse = person("ssi_co_resident_spouse_index", year)
    married = (spouse >= 0) & (unit[spouse] == unit)

    with_first = (first >= 0) & (unit[first] == unit)
    with_second = (second >= 0) & (unit[second] == unit)

    def names_parent(selected):
        return (with_first & selected[first]) | (with_second & selected[second])

    age = person("age_in_month", period)
    emancipated = (age < 18) & person("wy_power_emancipated", period)
    dependent = _dependent_child(person, period, parameters, age) & ~emancipated
    parent = _linked_parents(person, first, second, dependent)
    # An 18-year-old pupil can also be a parent.
    adult_parent = parent & ((age >= 18) | emancipated) & (with_first | with_second)
    named = _linked_parents(person, first, second, adult_parent)
    grandparent = named | (married & named[spouse])
    children = dependent & ~adult_parent
    competing_claim = grandparent & (
        dependent
        | person("is_pregnant", year)
        | (person("own_children_in_household", year) > 1)
        | _linked_parents(person, first, second, children)
    )
    ssi = _receives_ssi(person, period)
    separate = (
        (person.spm_unit.sum(adult_parent) == 1)
        & (person.spm_unit.sum(grandparent) <= 2)
        & ~person.spm_unit.any(
            competing_claim
            | (~grandparent & (ssi | married))
            | ~(grandparent | adult_parent | (children & names_parent(adult_parent)))
        )
    )
    # Keep a minor with a baby in a mixed family until separate units are given.
    # wy_power_eligible takes the age for the year, so a sibling leaves only if
    # the child who stays still counts there.
    counted = qualifying_people(person, period, parameters)
    staying = dependent & ~ssi & counted
    staying_parent = _linked_parents(person, first, second, staying)
    # POWER Ch. 1 §9(a)(iii) also excludes an emancipated only child.
    sibling = ~married & names_parent(staying_parent & ~ssi)
    # Pregnancy makes the minor or the couple applicants in their own right.
    pregnant = person("is_pregnant", year)
    applicant = pregnant | (married & pregnant[spouse])
    excluded = (
        emancipated & ~parent & ~applicant & (sibling | ~person.spm_unit.any(dependent))
    )
    return grandparent & separate, excluded


def _grown_child_with_other_adult(person, period, parameters):
    year = period.this_year
    age = person("age_in_month", period)
    adult = age >= 18
    child = _dependent_child(person, period, parameters)
    # The 13 years are an estimate, so compare the ages for the year.
    yearly_age = person("age", year)
    youngest = person.spm_unit.min(where(child, yearly_age, np.inf))
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    with_parent = ((first >= 0) & (unit[first] == unit)) | (
        (second >= 0) & (unit[second] == unit)
    )
    # Sections 506 and 507 keep both parents, even on separate returns.
    filer = person("is_tax_unit_head_or_spouse", year)
    grown_child = (
        adult
        & ~child
        & ~person("is_parent", year)
        & (person("ssi_co_resident_spouse_index", year) < 0)
        & ~(filer & person.tax_unit.any(child))
        & person.spm_unit.any(child)
        & (with_parent | (yearly_age - youngest < 13))
    )
    # Keep a sole adult sibling. A caretaker on SSI still counts here.
    other_adult = person.spm_unit.any(adult & ~grown_child)
    return grown_child & other_adult
