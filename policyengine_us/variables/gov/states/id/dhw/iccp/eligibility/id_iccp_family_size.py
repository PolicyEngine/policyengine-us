from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def iccp_family_member(person, period, parameters):
    """Identify family members under IDAPA 16.06.12.104 before the status test."""
    year = period.this_year
    included = ~person("id_iccp_outside_family", period)
    first, second = co_resident_parent_indices(person, period)
    # Match the first effective month of child_earnings_age_threshold.
    current = period.start >= (2025, 7, 1)
    if not np.any((first >= 0) | (second >= 0)):
        return included

    p = parameters(period).gov.states.id.dhw.iccp.income
    age = person("age", year)
    child = (age < p.child_earnings_age_threshold) | person(
        "id_iccp_eligible_child", period
    )
    on_return = person("is_tax_unit_dependent", year)
    dependent = on_return | person("claimed_as_dependent_on_another_return", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    children = person.spm_unit.sum(child)
    counts = np.zeros(person.count, dtype=int)
    local_first = (first >= 0) & (unit[first] == unit)
    local_second = (second >= 0) & (unit[second] == unit)
    links = ((first, local_first), (second, local_second))
    for parent, local in links:
        np.add.at(counts, parent[local & child], 1)
    common_parent = (children > 0) & (counts == children)
    sibling = (local_first & common_parent[first]) | (
        local_second & common_parent[second]
    )

    # A blank second slot can still belong to an unidentified adult.
    # A shared resident grandparent identifies the parent's siblings too.
    grandparent = np.zeros(person.count, dtype=bool)
    for parent, local in links:
        grandparent[parent[local & common_parent]] = True
    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    complete = (one != 0) & (two != 0) & (one != two)
    resident = local_first | local_second
    all_linked = (children > 0) & ~person.spm_unit.any(child & ~resident)
    all_complete = ~person.spm_unit.any(child & ~complete)
    named = counts > 0
    adult = ~child & ~dependent & ~named
    protected = person.tax_unit.any(child | named) | person.marital_unit.any(named)
    linked = linked_child_count(person, year)
    extra_children = person("own_children_in_household", year) > linked
    outside = (
        adult & all_linked & (all_complete | grandparent) & ~protected & ~extra_children
    )

    # A spouse can be identified even when only one grandparent is named.
    filer = person("is_tax_unit_head_or_spouse", year)
    spouse = person.marital_unit.any(outside) | (
        filer & person.tax_unit.any(outside & filer)
    )
    excluded = adult & (sibling | outside | spouse)
    original = included & ~excluded
    if not current:
        return original

    # Also exclude a parent's siblings identified by a shared grandparent.
    relative = np.zeros(person.count, dtype=bool)
    for parent, local in links:
        relative |= local & grandparent[parent]

    # Sections 104.01-03 include the other parent and that parent's
    # spouse. Only assign an open slot when one child can explain the
    # report. A link to either spouse already accounts for that child.
    def couple(mask):
        return person.marital_unit.any(mask) | (
            filer & person.tax_unit.any(filer & mask)
        )

    reports_child = extra_children | ((linked == 0) & person("is_parent", year))
    possible_parent = (
        included
        & adult
        & reports_child
        & (children == 1)
        & all_linked
        & ~all_complete
        & ~couple(named)
    )
    identified = (
        couple(relative)
        & couple(possible_parent)
        & (person.spm_unit.sum(possible_parent) == 1)
    )
    # Section 104.02. With no links to the reporter, someone with two
    # named parents cannot explain the count. If only the children remain,
    # an age gap cannot disprove adoption. Otherwise keep the annual age
    # estimate for ambiguous links, even in a birthday month.
    other_candidate = np.zeros(person.count, dtype=bool)
    younger = np.zeros(person.count, dtype=int)
    rows = np.arange(person.count)
    for member in household_member_indices(person):
        possible = (member >= 0) & (member != rows) & ~complete[member]
        other_candidate |= possible & (~child[member] | (unit[member] != unit))
        younger += possible & (age >= age[member] + PARENT_AGE_GAP)
    oldest = person.spm_unit.max(where(child, age, 0))
    age_match = (younger == children) & (age >= oldest + PARENT_AGE_GAP)
    reporter = included & adult & reports_child & ~couple(named) & ~couple(grandparent)
    second_parent = (
        reporter
        & (person.spm_unit.sum(reporter) == 1)
        & all_linked
        & ~person.spm_unit.any(child & complete)
        & (linked == 0)
        & (person("own_children_in_household", year) >= children)
        & (~other_candidate | age_match)
    )
    both_known = person.spm_unit.any(second_parent)
    identified = identified | couple(second_parent)
    outside |= (
        adult & all_linked & (relative | both_known) & ~protected & ~extra_children
    )
    outside &= ~identified
    spouse = couple(outside)
    excluded = adult & (sibling | outside | spouse)

    # A tax return can span households or SPM units.
    tax_unit = person.tax_unit.reference_entity.members_entity_id

    def on_local_return(mask):
        result = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            result |= (
                (member >= 0)
                & mask[member]
                & (unit[member] == unit)
                & (tax_unit[member] == tax_unit)
            )
        return result

    # For the sibling test alone, one eligible 18-year-old with no IDs
    # can be tied to the younger children's parent by that parent's return.
    blank = child & (on_return | ~filer) & (age == 18) & (one == 0) & (two == 0)
    if blank.any():
        candidate = (
            filer
            & (counts == children - 1)
            & (person.spm_unit.sum(blank) == 1)
            & person.spm_unit.any(child & (age < 18))
        )
        shared = candidate & on_local_return(blank)
        for parent, local in links:
            excluded |= (
                adult
                & ~protected
                & local
                & shared[parent]
                & (age < 18 + PARENT_AGE_GAP)
                & ~extra_children
            )

    # Sections 104-106: a separate filing flag cannot identify a claimant.
    # The dependent's own parent IDs must name an outside adult and
    # must not name anyone staying in the family.
    excluded_filer = filer & (excluded | ~included)
    family_parent = named | person.marital_unit.any(named)
    grown = on_return & ~child & ~family_parent
    if grown.any() and excluded_filer.any():
        staying = included & ~excluded
        outside_parent = np.zeros(person.count, dtype=bool)
        for parent, local in links:
            outside_parent |= local & ~child[parent] & ~staying[parent]
            grown &= ~(local & staying[parent])
        excluded |= grown & outside_parent & on_local_return(excluded_filer)

    # Apply the new exclusions together or keep the original family for
    # this SPM unit if any remaining adult's relationship is unresolved.
    proposed = included & ~excluded
    settled = (
        child
        | family_parent
        | identified
        | on_local_return(family_parent | second_parent)
    )
    for parent, local in links:
        settled |= local & family_parent[parent]
    unresolved = person.spm_unit.any(proposed & ~settled)
    return where(unresolved, original, proposed)


def iccp_guideline(unit, size, state_group, period, parameters):
    """Preserve entered poverty guidelines when family size is unchanged."""
    standard = unit("spm_unit_fpg", period)
    adjusted = fpg(size, state_group, period.this_year, parameters) / MONTHS_IN_YEAR
    return where(
        size == unit("spm_unit_size", period.this_year),
        standard,
        adjusted.astype(standard.dtype),
    )


class id_iccp_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.ID
    label = "Family size for the Idaho Child Care Program"
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.id.dhw.iccp.income
        minor = person("age", year) < p.child_earnings_age_threshold
        status = person("immigration_status", year)
        undocumented = status == status.possible_values.UNDOCUMENTED
        # Section 104.06 affects size only. A separate filer with no known
        # children could be an unrelated partner whose income is still counted.
        known = person.tax_unit.any(minor) | person("is_parent", year)
        member = iccp_family_member(person, period, parameters)
        size = spm_unit.sum(member & ~(undocumented & known))
        entered = spm_unit("spm_unit_size", year)
        adjusted = (entered != 0) & (entered != spm_unit.nb_persons())
        return max_(1, where(adjusted, entered, size))
