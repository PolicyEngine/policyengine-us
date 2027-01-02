from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)

# Someone at least this many years younger may be a person's child. Not
# parameterized because this is an imputation rather than a policy rule.
PARENT_AGE_GAP = 15


def counts_partly_named_child(person, period, covered):
    """Whether a filer's own child count reaches a covered child elsewhere at home.

    A child's ids can name one parent and leave the other out. The filer may be
    the other parent of such a child on another return if they entered more
    own_children_in_household than these explain: the people at home whose ids
    name them, the younger dependents on their return who don't name them and
    have room for another parent, and everyone without ids on another return
    who is young enough to be their child, such as a grown child.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    # A second id that repeats the first names no second parent.
    named_parents = (parent_1 != 0).astype(int) + (
        (parent_2 != 0) & (parent_2 != parent_1)
    )
    partly_named = covered & (named_parents == 1)
    elsewhere = person.household.sum(partly_named) > person.tax_unit.sum(partly_named)
    if not np.any(elsewhere):
        return elsewhere
    first, second = co_resident_parent_indices(person, period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", period)
    filer = person("is_tax_unit_head_or_spouse", period)
    has_room = (
        person("is_tax_unit_dependent", period)
        & (named_parents < 2)
        & (age < person.tax_unit.max(where(filer, age, 0)))
    )
    names_own_filer = ((first >= 0) & (tax_unit[first] == tax_unit)) | (
        (second >= 0) & (tax_unit[second] == tax_unit)
    )
    # A count that also fits people without ids shows nothing about the child.
    couple = person.marital_unit.reference_entity.members_entity_id
    possible_children = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible_children += (
            (member >= 0)
            & (named_parents[member] == 0)
            & (tax_unit[member] != tax_unit)
            & (couple[member] != couple)
            & (age - age[member] >= PARENT_AGE_GAP)
        )
    explained = (
        possible_children
        + linked_child_count(person, period)
        + person.tax_unit.sum(has_room)
        - linked_child_count(person, period, has_room & names_own_filer)
    )
    return elsewhere & (person("own_children_in_household", period) > explained)


def two_parents_can_be_home(person, period):
    """Whether both parents of each child can live in the child's home.

    An id that names somebody elsewhere shows an absent parent. A blank or
    repeated id leaves a parent open. Then somebody else at home must be old
    enough to be that parent.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    first, second = co_resident_parent_indices(person, period)
    elsewhere = ((parent_1 != 0) & (first < 0)) | (
        (parent_2 != 0) & (parent_2 != parent_1) & (second < 0)
    )
    possible = (first >= 0).astype(int) + (second >= 0)
    age = person("age", period)
    for member in household_member_indices(person):
        possible += (
            (member >= 0)
            & (member != first)
            & (member != second)
            & (age[member] - age >= PARENT_AGE_GAP)
        )
    return ~elsewhere & (possible >= 2)


def nh_all_children_not_deprived(person, period, minor):
    """Only a full year of settled decisions can exclude a caretaker."""
    dependent = person("is_medicaid_dependent_child", period)
    first, second = co_resident_parent_indices(person, period)
    both_linked = (first >= 0) & (second >= 0)
    # 42 CFR 435.4 doesn't ask a parent to claim the child. A minor on their own
    # return who names one parent at home is in that parent's care too.
    own_return = minor & ~dependent & ((first >= 0) ^ (second >= 0))
    child = dependent | own_return
    settled = child & two_parents_can_be_home(person, period)
    for month in period.get_subperiods(MONTH):
        if not settled.any():
            return settled
        status = person("nh_medicaid_parental_support_status", month)
        settled &= status == status.possible_values.NOT_DEPRIVED

    # A return can span homes. Count a filer's resident dependents and
    # children naming either spouse, even on another return.
    filer = person("is_tax_unit_head_or_spouse", period) & ~person(
        "is_tax_unit_dependent", period
    )
    unit = person.tax_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    couple = person.marital_unit
    together = (couple.nb_persons() == 2) & (couple.min(home) == couple.max(home))

    def in_care(children):
        cares = linked_child_count(person, period, children) > 0
        for member in household_member_indices(person):
            claimed = (children & dependent)[member] & (unit == unit[member])
            cares |= filer & (member >= 0) & claimed
        return cares | (together & couple.any(cares))

    # An unsettled child with a missing parent link on another return could also
    # be in this parent's care. Keep the annual result when uncertain.
    incomplete = person.household.any(dependent & ~settled & ~both_linked)
    return in_care(settled) & ~in_care(child & ~settled) & ~incomplete


class is_parent_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent non-financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-R-37-82-701",
    )

    def formula(person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        p = categories.parent
        state = person.household("state_code_str", period)
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        requires_deprivation = p.requires_deprivation[state].astype(bool)
        is_single_parent = person("is_single_parent_household", period)
        # Georgia's plan also counts a two-parent family as deprived through a
        # parent's unemployment or incapacity, so its own rule applies there.
        has_deprived_child = where(
            state == "GA",
            person("ga_medicaid_has_deprived_child", period),
            is_single_parent,
        )
        qualifies = is_caretaker & (~requires_deprivation | has_deprived_child)
        # NH-13-0017-MM1 S25 retains deprivation from January 2014.
        # The single-parent proxy cannot establish monthly unemployment.
        nh = (state == "NH") & qualifies
        age_limit = p.dependent_child.age_limit[state]
        if nh.any():
            minor = person("age", period) < age_limit
            qualifies &= ~(nh & nh_all_children_not_deprived(person, period, minor))
        # Annual parameters use January 1, so Hawaii's November 10, 2016
        # amendment first affects the 2017 calculation.
        needs_enrollment = (state == "HI") & p.dependent_child.hi_requires_enrollment
        needs_eligibility = state == "MT"
        restricted = needs_enrollment | needs_eligibility
        # A child's own coverage can't be worked out before the first year of the
        # list of covered categories, so the group then stays without this test.
        has_child_coverage = hasattr(categories, "covered")
        if not has_child_coverage or not (qualifies & restricted).any():
            return qualifies

        # Both coverage variables evaluate the parent group for everyone.
        # Hold this test fixed in a private branch. A child's own Medicaid
        # coverage takes priority over the parent group, even for a
        # dependent who is also a caretaker of their own child.
        simulation = person.simulation
        name = f"{simulation.branch_name}_medicaid_parent_child_{period}"
        with temporary_override_branch(
            simulation, name, period, {"is_parent_for_medicaid_nfc": qualifies}
        ) as branch:
            child_person = branch.populations["person"]
            eligible = child_person("is_medicaid_eligible", period)
            if needs_enrollment.any():
                enrolled = child_person("medicaid_enrolled", period)
                eligible = where(needs_enrollment, enrolled, eligible)

        # The same child must meet both the relationship and coverage tests.
        child = person("is_medicaid_dependent_child", period)
        claims_child = person.tax_unit.any(child & eligible)
        # The child can be on another return: 42 CFR 435.4 asks for a child
        # the caretaker lives with and doesn't require them to claim the
        # child. Parent ids name the child's parents, and a parent's spouse
        # at home is a caretaker too (paragraph (2) of the definition).
        covered = eligible & (person("age", period) < age_limit)
        is_parent = (linked_child_count(person, period, covered) > 0) | (
            counts_partly_named_child(person, period, covered)
        )
        home = person.household.reference_entity.members_entity_id
        couple = person.marital_unit
        couple_at_home = (couple.nb_persons() == 2) & (
            couple.min(home) == couple.max(home)
        )
        is_parents_spouse = couple_at_home & couple.any(is_parent)
        # Without ids, a child on another return in the home may be the
        # caretaker's or somebody else's, so the caretaker keeps the group.
        unnamed = covered & ~has_parent_ids(person, period)
        may_be_parent = person.household.sum(unnamed) > person.tax_unit.sum(unnamed)
        has_qualifying_child = (
            claims_child | is_parent | is_parents_spouse | may_be_parent
        )
        return qualifies & (~restricted | has_qualifying_child)
