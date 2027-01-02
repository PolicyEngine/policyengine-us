from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_step_parent_index,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    _entered_or,
    full_time_student,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_member,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_enrollment_status import (
    NHCCAPEnrollmentStatus,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def children_in_care(person, period):
    enrollment = person("nh_ccap_enrollment_status", period)
    expense = person("pre_subsidy_childcare_expenses", period.this_year)
    linked = (enrollment == NHCCAPEnrollmentStatus.LINKED) | (
        (enrollment == NHCCAPEnrollmentStatus.UNKNOWN) & (expense > 0)
    )
    return person("nh_ccap_eligible_child", period) & linked


def reliable_ids(person, year):
    # Generated row numbers and duplicate IDs cannot establish residence.
    if not has_input_for_period(person.simulation, "person_id", year):
        return np.zeros(person.count, dtype=bool)
    ids = person("person_id", year)
    rows = np.arange(person.count)
    invalid = ids == 0
    for member in household_member_indices(person):
        invalid |= (member >= 0) & (member != rows) & (ids == ids[member])
    return ~person.household.any(invalid)


def married_step_parent(person, year):
    """Row of the spouse of the one resident parent someone names, or -1.

    A two-person marital unit shows the marriage on any return. Ages alone
    don't, and spouses who lived apart aren't both parents at home.
    """
    first, second = co_resident_parent_indices(person, year)
    named = np.where(first >= 0, first, second)
    spouse = person("ssi_co_resident_spouse_index", year)[named]
    couple = person.marital_unit
    unproven = couple("is_couple_inferred_from_ages", year) | couple(
        "marital_unit_lived_apart", year
    )
    units = person.spm_unit.reference_entity.members_entity_id
    one_parent = (first >= 0) != (second >= 0)
    found = one_parent & (spouse >= 0) & ~unproven[named] & (units[spouse] == units)
    return np.where(found, spouse, -1)


def shared_child_parent(person, year):
    """Row of the adult who shares a minor with the one resident parent, or -1."""
    first, second = co_resident_parent_indices(person, year)
    shared = (first >= 0) & (second >= 0) & ~person("is_adult", year)
    partner = np.full(person.count, -1)
    partner[first[shared]] = second[shared]
    partner[second[shared]] = first[shared]
    one_parent = (first >= 0) != (second >= 0)
    return np.where(one_parent, partner[np.maximum(first, second)], -1)


def activity_parents(spm_unit, period):
    """He-C 6910.07(q) uses the same parents for activity and hours."""
    person = spm_unit.members
    year = period.this_year
    fallback = person("is_tax_unit_head_or_spouse", year)
    # He-C 6910.07(j): nobody outside the assistance group needs an activity.
    member = assistance_group_member(person, year)
    if year.start.year < 2024:
        return member & fallback
    care = children_in_care(person, period)
    first, second = co_resident_parent_indices(person, year)
    parents = linked_child_count(person, year, care) > 0
    n_parents = (first >= 0).astype(int) + (second >= 0)
    # He-C 6910.03(al) counts a resident stepparent even when the
    # child names an absent natural parent in the other slot.
    step = medicaid_step_parent_index(person, year)
    step = np.where(step < 0, married_step_parent(person, year), step)
    # He-C 6910.07(j) and 6910.10(g)(3): two adults who share a child are one
    # assistance group, and both must qualify, also if that child has no care.
    step = np.where(step < 0, shared_child_parent(person, year), step)
    has_step = care & (step >= 0)
    parents[step[has_step]] = True
    n_parents += has_step
    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    open_slot = (one == 0) | (two == 0) | (one == two)
    other = person.household.any(~parents & (person("is_adult", year) | fallback))
    # A single award cannot express different sets of parents. Require every
    # child to name the entire set, all within the award unit.
    units = spm_unit.members_entity_id
    outside = ((first >= 0) & (units[first] != units)) | (
        (second >= 0) & (units[second] != units)
    )
    outside |= has_step & (units[step] != units)
    settled = (
        reliable_ids(person, year)
        & (n_parents > 0)
        & (n_parents == person.spm_unit.sum(parents))
        & ~outside
        & ~(open_slot & other)
    )
    use_links = spm_unit.any(care) & ~spm_unit.any(care & ~settled)
    parents = where(spm_unit.project(use_links), parents, fallback)
    # He-C 6910.07(s) also requires a guardian to qualify. For a resident
    # parent or child, membership alone does not establish guardianship.
    related = (first >= 0) | (second >= 0) | (linked_child_count(person, year) > 0)
    guardian = (
        fallback
        & ~related
        & _entered_or(person, "nh_ccap_assistance_group_member", year, False)
    )
    return member & (parents | guardian)


class nh_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for New Hampshire CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-C-6910.07"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        parents = activity_parents(spm_unit, period)
        hours_worked = person("weekly_hours_worked", period.this_year)
        is_employed = hours_worked > 0
        is_student = full_time_student(person, period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        individually_eligible = is_employed | is_student | is_disabled
        return spm_unit.sum(parents & ~individually_eligible) == 0
