import numpy as np

from policyengine_us.model_api import add, max_, min_, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def named_parent_income(
    person,
    income_year,
    year,
    parameters,
    unrelated,
    related_foster,
    entered,
    prior_records,
):
    """Resolve PAO-44 links at application, then total PAO-45 lookback income."""
    parent_1 = person("wa_eceap_parent_or_guardian_1_id", year)
    parent_2 = person("wa_eceap_parent_or_guardian_2_id", year)
    requested = (parent_1 != 0) | (parent_2 != 0)
    if not requested.any():
        return requested, 0, 0, requested, requested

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
        return named, 0, 0, named, named

    # PAO-42(1)(a) includes a resident stepparent, whichever return they file.
    # Resolve the spouse before checking ordinary links, family membership or
    # income records.
    dependent = person("is_tax_unit_dependent", year)
    tax = person.tax_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    single_link = (first >= 0) ^ (second >= 0)
    if single_link.any():
        marriage = person.marital_unit
        household = person.household.reference_entity.members_entity_id
        parent = np.maximum(first, second)
        # In a pair, subtracting one's own row leaves the other member.
        partner = where(marriage.nb_persons() == 2, marriage.sum(rows) - rows, -1)
        spouse = partner[parent].astype(int)
        include = (
            single_link
            & (spouse >= 0)
            & (spouse != rows)
            & (household[spouse] == household)
            & ~marriage("is_couple_inferred_from_ages", year)[parent]
            & ~dependent[parent]
            & ~dependent[spouse]
        )
        first = where(include & (first < 0), spouse, first)
        second = where(include & (second < 0), spouse, second)

    ordinary = co_resident_parent_indices(person, year)
    links = (first, second, *ordinary)

    def is_named(index):
        return (index >= 0) & ((index == first) | (index == second))

    # A reported count cannot settle a missing resident guardian's income.
    for parent in ordinary:
        named &= (parent < 0) | is_named(parent)

    # PAO-43 counts earned and unearned income in the application year.
    resources = np.zeros(person.count)
    for source in parameters(year).gov.states.wa.dcyf.eceap.income_sources:
        if source != "tanf":
            resources += np.rint(add(person, year, [source]).astype(np.float64) * 100)
    for source in ("social_security", "railroad_benefits"):
        resources += np.rint(person(source, year).astype(np.float64) * 100)
    claimed = dependent | person("claimed_as_dependent_on_another_return", year)
    costs = person("care_and_support_costs", year)
    support = where(costs > 0, costs, person("estimated_care_and_support_costs", year))
    self_supported = (
        (person("age", year) >= 19)
        & ((costs > 0) | ~claimed)
        & (2 * resources >= np.rint(support.astype(np.float64) * 100))
    )

    unit = person.spm_unit.reference_entity.members_entity_id
    filers = person.tax_unit.sum(~dependent)
    outside = unrelated | (self_supported & ~related_foster)
    outside_filers = person.tax_unit.sum(~dependent & outside)
    received = person("child_support_received", income_year).astype(np.float64)
    support_received = received.copy()
    open_count = np.zeros(person.count, dtype=int)
    open_support = np.zeros(person.count)
    size = 1 + (first >= 0).astype(int) + (second >= 0)
    complete = np.ones(person.count, dtype=bool)
    prior = prior_records.copy()
    for parent in (first, second):
        complete &= (parent < 0) | (unit[parent] == unit)
        prior |= (parent >= 0) & prior_records[parent]
    has_link = np.logical_or.reduce([link >= 0 for link in links])
    for member in group_member_indices(person.household):
        other = (member >= 0) & (member != rows) & ~is_named(member)
        same_unit = unit[member] == unit
        shared_parent = np.logical_or.reduce([is_named(link[member]) for link in links])
        # Only use the return when no link identifies a resident parent.
        named_filers = np.zeros(person.count, dtype=int)
        for parent in (first, second):
            same_return = (
                (parent >= 0) & ~dependent[parent] & (tax[parent] == tax[member])
            )
            named_filers += same_return
        on_return = dependent[member] & ~has_link[member] & (filers[member] > 0)
        all_named = on_return & (named_filers == filers[member])
        all_outside = (
            on_return & (named_filers == 0) & (outside_filers[member] == filers[member])
        )
        linked_outside = has_link[member] & np.logical_and.reduce(
            [(link[member] < 0) | outside[link[member]] for link in links]
        )
        belongs = other & (
            (same_unit & related_foster[member])
            | (~outside[member] & (shared_parent | (same_unit & all_named)))
        )
        size += belongs
        prior |= belongs & prior_records[member]
        support_received += where(belongs, received[member], 0)
        unresolved = (
            other
            & same_unit
            & ~belongs
            & ~outside[member]
            & ~linked_outside
            & ~all_outside
        )
        complete &= ~other | unresolved | (belongs == same_unit)
        open_count += unresolved
        open_support += where(unresolved, received[member], 0)

    named &= (open_count == 0) | (entered > 0)
    # A count filling every remaining place identifies those children's support
    # and settles that the family is the whole unit.
    filled = entered == size + open_count
    support_received += where(filled, open_support, 0)
    complete &= (open_count == 0) | filled

    sources = parameters(income_year).gov.states.wa.dcyf.eceap.income_sources
    own = np.zeros(person.count)
    shared = 0
    for name in sources:
        if name != "tanf":
            own += add(person, income_year, [name])
        else:
            # TANF is recorded for the entire applicant's SPM unit.
            shared = shared + add(person.spm_unit, income_year, [name])

    # A child at application was a child in the income year too.
    child = person("is_child", income_year) | person("is_child", year)
    benefit = person("social_security", income_year)
    own += where(child, min_(benefit, 0), benefit)
    # PAO-45 counts a parent's railroad annuity like Social Security.
    railroad = person("railroad_benefits", income_year)
    own += where(child, min_(railroad, 0), railroad)
    own -= max_(person("wa_eceap_child_support_paid", income_year), 0)
    # A parent's negative net amount can offset the other parent's income.
    income = where(first >= 0, own[first], 0) + where(second >= 0, own[second], 0)
    return named, max_(income + shared + support_received, 0), size, complete, prior
