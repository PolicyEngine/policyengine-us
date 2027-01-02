from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)


class ssi_spousal_deeming_child_allocations(Variable):
    value_type = float
    entity = Person
    label = "SSI ineligible child allocations from an ineligible spouse's income"
    documentation = (
        "The sum of the ineligible child allocations deducted from the "
        "income of this person's ineligible spouse before it is deemed: one "
        "for each ineligible child who lives in their household and is the "
        "child of this person, of their spouse, of this person's parent or "
        "of that parent's spouse (416.1160(d)). A child whose parent ids are "
        "set counts when an id names this person or their co-resident "
        "spouse. For a person with a co-resident spouse, such a child also "
        "counts when one of the child's ids equals one of this person's own "
        "parent ids (a sibling or half-sibling, wherever that parent lives), "
        "or names the co-resident spouse of this person's co-resident parent "
        "(a step-sibling). An id for a parent outside the simulation must "
        "name that parent alone, and each of that parent's children must "
        "carry it. A child without ids counts when they belong to the tax "
        "unit of this person or of their spouse; in a household with parent "
        "links, only when this person or their spouse is a parent some of "
        "whose children no id names. Without ids, a grandchild or other "
        "relative in that tax unit cannot be told apart from a child, and a "
        "sibling in another tax unit cannot be found, so supply parent ids. "
        "Enter a child who is only temporarily absent, such as a child away "
        "at school who is still under parental control, in the household "
        "they remain a member of (416.1167, POMS SI 01310.165)."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(b)",
        "https://www.ecfr.gov/current/title-20/section-416.1160#p-416.1160(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1160#p-416.1160(c)(2)",
        "https://www.ecfr.gov/current/title-20/section-416.1101",
        "https://www.ecfr.gov/current/title-20/section-416.1132#p-416.1132(a)",
        "https://secure.ssa.gov/poms.nsf/lnx/0501310115",
        "https://secure.ssa.gov/poms.nsf/lnx/0501310140",
    )

    def formula(person, period, parameters):
        return ssi_spousal_child_allocation_total(
            person, period, person("ssi_ineligible_child_allocation_monthly", period)
        )


def ssi_spousal_child_allocation_total(
    person, period, allocation, include_siblings=True
):
    """Sum the children's monthly allocations from an ineligible spouse's income.

    Callers can supply allocations after applying their program's child
    definition, as for ssi_parental_child_allocation_total, while keeping the
    same relationship scope. A state whose rule names only the couple's
    children passes include_siblings=False.
    """
    # In 416.1160(d), SSA defines an ineligible child as a co-resident
    # child, not eligible for SSI, of you, of your spouse, or 'of your
    # parent or of your parent's spouse'. SSA applies that one definition
    # to spouse deemors (416.1160(c)(2), 416.1163(b)); 'you' is the
    # claimant (416.1101) and a household is a place of residence
    # (416.1132(a)). So the claimant's co-resident siblings, half-siblings
    # and step-siblings count, and the spouse's siblings do not. POMS
    # SI 01310.140 A lists only the couple's children; this formula
    # follows the regulation. Parent ids resolve among household members,
    # so a child who lives elsewhere names no co-resident parent.
    first, second = co_resident_parent_indices(person, period)
    spouse = _ssi_spouse_index(person, period)
    has_spouse = spouse >= 0
    safe_spouse = np.maximum(spouse, 0)
    own_index = np.arange(person.count)
    # A sibling carries one of this person's own parent ids, wherever
    # that parent lives. A step-sibling's id names the co-resident spouse
    # of this person's co-resident parent.
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    parent_spouses = [
        np.where(slot >= 0, spouse[np.maximum(slot, 0)], -1) for slot in (first, second)
    ]
    # Without ids, keep the tax-unit grouping, extended to a spouse who
    # files separately. In a household with links, the parent-link
    # contract lets this proxy assign a child only to unlinked parents.
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spouse_tax_unit = np.where(has_spouse, tax_unit[safe_spouse], -1)
    unlinked = unlinked_parent(person, period)
    may_presume = ~household_has_parent_ids(person, period) | (
        unlinked | (has_spouse & unlinked[safe_spouse])
    )
    linked_child = has_parent_ids(person, period)
    if not include_siblings:
        # Mississippi Chapter 400.11: a sibling or stepsibling may also
        # be an adopted child. Include candidates whose income leaves
        # no allocation when checking whether the count identifies them.
        remaining = person(
            "own_children_in_household", period.this_year
        ) - linked_child_count(person, period)
        children = person("is_child", period.this_year) | person(
            "is_ssi_ineligible_child", period
        )
        age = person("age", period.this_year)
        open_slot = (parent_1 == 0) | (parent_2 == 0)
        candidates = np.zeros(person.count, dtype=int)
        minors = np.zeros(person.count, dtype=int)
        younger_adults = np.zeros(person.count, dtype=int)
        grown_full = np.zeros(person.count, dtype=int)
        for member in household_member_indices(person):
            safe = np.maximum(member, 0)
            unassigned = (
                (member >= 0)
                & (member != own_index)
                & (member != spouse)
                & (first[safe] != own_index)
                & (second[safe] != own_index)
            )
            # A stepchild can explain the count even with both parents recorded.
            tied = has_spouse & ((first[safe] == spouse) | (second[safe] == spouse))
            candidates += unassigned & children[safe] & (open_slot[safe] | tied)
            minors += unassigned & children[safe]
            # A grown child can explain the count without an allocation.
            younger_adults += (
                unassigned
                & ~children[safe]
                & (open_slot[safe] | tied)
                & (age - age[safe] >= PARENT_AGE_GAP)
            )
            grown_full += (
                unassigned
                & ~children[safe]
                & ~open_slot[safe]
                & ~tied
                & (age - age[safe] >= PARENT_AGE_GAP)
            )
        covers_all = (younger_adults == 0) & (minors > 0) & (remaining >= minors)
        covers_children = (
            (younger_adults == 0) & (candidates > 0) & (remaining >= candidates)
        )
        unresolved = np.zeros(person.count, dtype=int)
        candidate_cents = []
        common_cents = np.zeros(person.count)
        equal = np.ones(person.count, dtype=bool)
        annual_cents = np.rint(allocation.astype(np.float64) * MONTHS_IN_YEAR * 100)
    total = np.zeros(person.count)
    for child in household_member_indices(person):
        safe = np.maximum(child, 0)
        named = (first[safe] == own_index) | (second[safe] == own_index)
        named_spouse = has_spouse & ((first[safe] == spouse) | (second[safe] == spouse))
        shares_parent = np.zeros(person.count, dtype=bool)
        for child_id in (parent_1[safe], parent_2[safe]):
            shares_parent |= (child_id != 0) & (
                (child_id == parent_1) | (child_id == parent_2)
            )
        names_parent_spouse = np.zeros(person.count, dtype=bool)
        for child_parent in (first[safe], second[safe]):
            for parent_spouse in parent_spouses:
                names_parent_spouse |= (child_parent >= 0) & (
                    child_parent == parent_spouse
                )
        # Only a person with a co-resident spouse has income deemed, so
        # only that person's total takes their siblings.
        sibling = include_siblings & has_spouse & (shares_parent | names_parent_spouse)
        possible = False
        if not include_siblings:
            # The spouse's row refers to the same household member.
            possible = (
                has_spouse
                & (child >= 0)
                & (child != own_index)
                & (child != spouse)
                & children[safe]
                & open_slot[safe]
                & ~named
                & ~named_spouse
            )
            # A full count also identifies a child with no sibling link.
            sibling = possible & (covers_children | covers_children[safe_spouse])
            # Both birth parents may be recorded for an adopted sibling.
            related = shares_parent | names_parent_spouse
            full = (
                has_spouse
                & (child >= 0)
                & (child != own_index)
                & (child != spouse)
                & children[safe]
                & ~open_slot[safe]
                & ~named
                & ~named_spouse
                & (related | related[safe_spouse])
                & (candidates == 0)
            )
            sibling |= (
                has_spouse
                & children[safe]
                & ~open_slot[safe]
                & (shares_parent | names_parent_spouse)
                & (covers_all | covers_all[safe_spouse])
            )
        presumed = may_presume & (
            (tax_unit[safe] == tax_unit) | (tax_unit[safe] == spouse_tax_unit)
        )
        if not include_siblings:
            # A count covering every candidate also reaches another return.
            presumed |= possible & (covers_children | covers_children[safe_spouse])
        counts = (
            (child >= 0)
            & (child != own_index)
            & (child != spouse)
            & where(linked_child[safe], named | named_spouse | sibling, presumed)
        )
        total += where(counts, allocation[safe], 0)
        if not include_siblings:
            # A minor without a sibling link can also fill the reported
            # count. Never allocate again for a child already counted.
            unknown = (possible | full) & ~counts
            equal &= ~unknown | (unresolved == 0) | (common_cents == annual_cents[safe])
            common_cents = where(unknown, annual_cents[safe], common_cents)
            unresolved += unknown
            candidate_cents.append(where(unknown, annual_cents[safe], np.inf))
    if not include_siblings:
        # With one partial count, equal allocations fix the total directly.
        partial = (
            (younger_adults == 0)
            & (remaining > 0)
            & (
                ((remaining < candidates) & (candidates == unresolved))
                | (
                    (candidates == 0)
                    & (grown_full == 0)
                    & (remaining < minors)
                    & (minors == unresolved)
                )
            )
        )
        single = partial & (remaining[safe_spouse] <= 0)
        count = where(single & equal, remaining, 0)
        distinct = count + count[safe_spouse]
        deduction = distinct * common_cents
        # The larger count is guaranteed even if every child of the other
        # parent is shared. Sum that many smallest allocations per family.
        overlap = partial & partial[safe_spouse]
        # A child linked to only one spouse may absorb the other's count.
        # Only a partial count over unresolved children guarantees more.
        worker_sure = where(partial, remaining, 0)
        spouse_sure = where(partial[safe_spouse], remaining[safe_spouse], 0)
        # Without a spouse, safe_spouse would read the first person in the run.
        uncertain = has_spouse & (
            overlap
            | ((single | single[safe_spouse]) & ~equal)
            | (partial & ~partial[safe_spouse] & (remaining[safe_spouse] > 0))
            | (~partial & partial[safe_spouse] & (remaining > 0))
        )
        if np.any(uncertain):
            minimum = np.maximum(worker_sure, spouse_sure)
            guaranteed = np.zeros(person.count)
            for rank, cents in enumerate(np.sort(candidate_cents, axis=0)):
                guaranteed += where(uncertain & (rank < minimum), cents, 0)
            deduction = where(uncertain, guaranteed, deduction)
        total += deduction / (100 * MONTHS_IN_YEAR)
    return total
