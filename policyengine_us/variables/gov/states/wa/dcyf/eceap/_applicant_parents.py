import numpy as np

from policyengine_us.model_api import add, max_, min_, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    group_member_indices,
)


def named_parent_income(
    person, income_year, year, parameters, unrelated, related_foster
):
    """Resolve PAO-44 links at application, then total PAO-45 lookback income."""
    parent_1 = person("wa_eceap_parent_or_guardian_1_id", year)
    parent_2 = person("wa_eceap_parent_or_guardian_2_id", year)
    requested = (parent_1 != 0) | (parent_2 != 0)
    if not requested.any():
        return requested, 0, 0

    # Ordinary links identify siblings but never start a separate assessment.
    parent_1 = where(requested, parent_1, person("parent_1_id", year))
    parent_2 = where(requested, parent_2, person("parent_2_id", year))

    person_id = person("person_id", year)
    first = np.full(person.count, -1, dtype=int)
    second = np.full(person.count, -1, dtype=int)
    first_matches = np.zeros(person.count, dtype=int)
    second_matches = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        member_id = person_id[member]
        valid = (member >= 0) & (member_id != 0) & (member_id != person_id)
        names_first = valid & (parent_1 == member_id)
        names_second = valid & (parent_2 == member_id)
        first = where(names_first, member, first)
        second = where(names_second, member, second)
        first_matches += names_first
        second_matches += names_second
    first = where(first_matches == 1, first, -1)
    second = where((second_matches == 1) & (second != first), second, -1)
    named = requested & ((first >= 0) | (second >= 0))
    if not named.any():
        return named, 0, 0

    # PAO-43: in the absence of a reported count, include the applicant,
    # resident parents and dependent siblings linked to either parent.
    size = 1 + (first >= 0).astype(int) + (second >= 0)
    age = person("age", year)
    costs = person("care_and_support_costs", year)
    support = where(costs > 0, costs, person("estimated_care_and_support_costs", year))
    supported = (
        (age <= 18)
        | person("is_tax_unit_dependent", year)
        | person("claimed_as_dependent_on_another_return", year)
        | (person("market_income", year).astype(np.float64) * 2 < support)
    )
    child = supported & ~unrelated
    counts = person("own_children_in_household", year)
    reported = max_(
        where(first >= 0, counts[first], 0), where(second >= 0, counts[second], 0)
    )
    linked = np.zeros(person.count, dtype=int)
    unlinked = np.zeros(person.count, dtype=int)
    rows = np.arange(person.count)
    for member in group_member_indices(person.household):
        sibling = (member >= 0) & (member != rows) & child[member]
        sibling &= (member != first) & (member != second)
        shared_parent = (
            (first >= 0) & ((first == first[member]) | (first == second[member]))
        ) | ((second >= 0) & ((second == first[member]) | (second == second[member])))
        linked += sibling & shared_parent
        size += sibling & (shared_parent | related_foster[member])
        # A count can fill missing links, but cannot reassign another
        # parent's children or turn a co-resident adult host into a child.
        younger = ((first >= 0) & (age[first] - age[member] >= PARENT_AGE_GAP)) | (
            (second >= 0) & (age[second] - age[member] >= PARENT_AGE_GAP)
        )
        unlinked += (
            sibling
            & ~related_foster[member]
            & (parent_1[member] == 0)
            & (parent_2[member] == 0)
            & ((age[member] <= 18) | younger)
        )
    # The reported number includes the applicant.
    size += min_(unlinked, max_(reported - 1 - linked, 0))

    sources = parameters(income_year).gov.states.wa.dcyf.eceap.income_sources
    own = np.zeros(person.count)
    shared = 0
    for name in sources:
        if name != "tanf":
            own += add(person, income_year, [name])
        else:
            # TANF is recorded for the entire applicant's SPM unit.
            shared = shared + add(person.spm_unit, income_year, [name])

    benefit = person("social_security", income_year)
    own += where(person("is_child", income_year), min_(benefit, 0), benefit)
    own -= max_(person("wa_eceap_child_support_paid", income_year), 0)
    # A parent's negative net amount can offset the other parent's income.
    income = where(first >= 0, own[first], 0) + where(second >= 0, own[second], 0)
    return named, max_(income + shared, 0), size
