from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def _other_parent_active(person, period, active):
    """Whether another parent of the same family is in an approved activity.

    The other parent is the husband or wife on the same return, or somebody
    whom an eligible child names as a parent beside this person. Without tax
    roles, two adults on a return count as a couple unless the entries say
    otherwise: they are relatives, or they aren't married and the child names
    somebody else or the worker is entered as nobody's parent.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    active_filer = filer & active
    beside = filer & (person.tax_unit.sum(active_filer) - active_filer > 0)
    child = person("wi_shares_eligible_child", period)
    units = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    # Without roles on a return, a parent and a grown child can look like a couple.
    returns = person.tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        beside &= ~((parent >= 0) & (returns[parent] == returns) & active_filer[parent])
    # A grown child names this person. Siblings name a common parent,
    # who may live elsewhere and appear in either parent slot.
    row = np.arange(person.count)
    ids = (person("parent_1_id", year), person("parent_2_id", year))
    married = person.marital_unit.nb_persons() >= 2
    no_parent = np.zeros(person.count, dtype=bool)
    if has_input_for_period(person.simulation, "is_parent", year):
        no_parent = entered_by_person(person, "is_parent", year) & ~person(
            "is_parent", year
        )
    for member in group_member_indices(person.tax_unit):
        relative = (first[member] == row) | (second[member] == row)
        relative |= no_parent[member] & ~married
        for own in ids:
            for theirs in ids:
                relative |= (own != 0) & (own == theirs[member])
        worker = (member >= 0) & (member != row) & active_filer[member]
        beside &= ~(worker & relative)
    # A child who names this person and somebody else has no other parent here,
    # unless the pairs below find the second one.
    for own, second_id in ((first, ids[1]), (second, ids[0])):
        named = own[child & (own >= 0) & (second_id != 0)]
        beside[named] &= married[named]
    for own, other in ((first, second), (second, first)):
        pair = child & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        pair = pair & active[other]
        beside[own[pair]] = True
    return beside


class wi_shares_parent_in_approved_activity(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Shares parent in an approved activity or excused from it"
    definition_period = MONTH
    defined_for = StateCode.WI
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=35",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=44",
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/201_252/201.pdf#page=5",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/III/155/1m/a",
    )

    def formula(person, period, parameters):
        # Approved activities include employment and self-employment,
        # education, Wisconsin Works (W-2) participation, and Tribal TANF
        # (Sections 4.8 and 5.1; Wis. Stat. § 49.155(1m)(a)1.-6.). There is
        # no minimum-hours requirement. A self-employment loss still
        # evidences active self-employment. weekly_hours_worked_before_lsr is
        # used instead of weekly_hours_worked to avoid a labor-supply
        # response cycle.
        # This proxy is over-inclusive relative to the statute's closed
        # list: the statutory education pathways are limited (high school
        # or its equivalent for minor/young parents, or courses tied to an
        # employability plan), while is_full_time_student counts any
        # full-time student regardless of age or program, so the variable
        # errs toward eligibility.
        is_employed = (
            (person("weekly_hours_worked_before_lsr", period.this_year) > 0)
            | (person("employment_income", period) > 0)
            | (person("self_employment_income", period) != 0)
            | (person("sstb_self_employment_income", period) != 0)
        )
        is_student = person("is_full_time_student", period.this_year)
        is_tanf_enrolled = person.spm_unit("is_tanf_enrolled", period)
        active = is_employed | is_student | is_tanf_enrolled
        # Wis. Admin. Code DCF 201.039(4)(a), in these words since August 1, 2019,
        # and Handbook section 5.2: a parent is excused beside a parent in an
        # approved activity if a condition rules out both an activity and the care
        # of the child. is_disabled doesn't show that. An only parent isn't excused.
        if (period.start.year, period.start.month) < (2019, 8):
            return active
        excused = person("is_incapable_of_self_care", period.this_year)
        return active | (excused & _other_parent_active(person, period, active))
