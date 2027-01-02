from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
)


class ut_homeowner_renter_relief_candidate_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Utah household income for this prospective property relief claimant"
    unit = USD
    definition_period = YEAR
    reference = "https://files.tax.utah.gov/tax/forms/current/tc-90cb.pdf#page=4"
    defined_for = StateCode.UT
    documentation = (
        "Parent IDs can identify ancestors of either spouse across returns. "
        "A count covering every potential child overrides the age assumption. "
        "The parent's own parents and spouse are not potential children. "
        "A flag with no resolved filer link keeps its "
        "household-wide exclusion for other returns. Where siblings remain "
        "possible, retain the exclusion for flagged parents and grandparents."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        household = person.household.reference_entity
        name = "ut_homeowner_renter_relief_household_income"
        entered = reported(household, name, period)
        if np.all(entered):
            return tax_unit.value_from_first_person(person.household(name, period))

        income = person("ut_homeowner_renter_relief_member_income", period)
        total = person.household.sum(income.astype(np.float64))
        for member, excluded in ancestor_exclusions(tax_unit, period, parameters):
            total = total - income[member] * excluded
        return claimant_income(tax_unit, period, entered, total)


def ancestor_exclusions(tax_unit, period, parameters):
    """Yield resident rows and the candidates who exclude each resident."""
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
    parent_flag = person("is_parent_of_filer_or_spouse", period)
    flagged = parent_flag | person("is_grandparent_of_filer_or_spouse", period)
    parents = co_resident_parent_indices(person, period)
    if np.any(flagged | (parents[0] >= 0) | (parents[1] >= 0)):
        # Resolve two generations, keeping missing links out of both steps.
        ancestors = list(parents)
        for parent in parents:
            for slot in parents:
                ancestors.append(where(parent >= 0, slot[parent], -1))
        rows = np.arange(person.count)
        # A two-person marital unit can span returns. Only share links
        # within the home, and never treat a known parent as a spouse.
        homes = person.household.reference_entity.members_entity_id
        marriages = person.marital_unit.reference_entity.members_entity_id
        paired_with_parent = np.any(
            [(p >= 0) & (marriages[p] == marriages) for p in parents], axis=0
        )
        couple = (
            (person.marital_unit.nb_persons() == 2)
            & (person.marital_unit.min(homes) == person.marital_unit.max(homes))
            & ~person.marital_unit.any(paired_with_parent)
        )
        children = person("own_children_in_household", period)
        open_slot = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        # A named grandparent cannot fill a vacant parent slot. For an
        # unrelated resident also rule out the return's filers' parents.
        blocked = ancestors[2:]
        unrelated = ~person("is_related_to_head_or_spouse", period)
        if np.any(unrelated):
            for role in ("is_tax_unit_head", "is_tax_unit_spouse"):
                for slot in parents:
                    named = person.tax_unit.max(where(person(role, period), slot, -1))
                    blocked.append(where(unrelated, named, -1))
        known_children = np.zeros(person.count, dtype=int)
        all_children_known = np.zeros(person.count, dtype=bool)
        if np.any(flagged & (children > 0)):
            age = person("age", period)
            possible_children = np.zeros(person.count, dtype=int)
            younger_children = np.zeros(person.count, dtype=int)
            for member in household_member_indices(person):
                possible = possible_child(
                    rows, member, marriages, couple, parents, open_slot, blocked
                )
                possible_children += possible
                younger_children += possible & (age - age[member] >= PARENT_AGE_GAP)
                known_children += (member >= 0) & (
                    (parents[0][member] == rows) | (parents[1][member] == rows)
                )
            # An adoptive or step parent may be less than 12 years older.
            # Use age only when the count leaves other residents over.
            use_age = children < possible_children
            all_children_known = parent_flag & (
                (children == possible_children) | (children == younger_children)
            )
            # Apply the same restrictions when assigning the children as
            # when counting them, with the parent and child rows reversed.
            for member in household_member_indices(person):
                inferred = (
                    all_children_known[member]
                    & possible_child(
                        member, rows, marriages, couple, parents, open_slot, blocked
                    )
                    & (~use_age[member] | (age[member] - age >= PARENT_AGE_GAP))
                )
                if np.any(inferred):
                    ancestors.append(where(inferred, member, -1))
                    for slot in parents:
                        ancestors.append(where(inferred, slot[member], -1))
        linked = np.isin(rows, np.concatenate([a[filer] for a in ancestors]))
        # Another filer's link alone cannot distinguish siblings from
        # unrelated filers. An absent parent ID leaves a second slot open.
        partial = flagged & np.isin(
            rows, np.concatenate([slot[filer] for slot in parents])
        )
        ambiguous = partial & (
            ~reported(person, "own_children_in_household", period)
            | (children == 0)
            | ((children > known_children) & ~all_children_known)
        )
        for member in household_member_indices(person):
            sibling = (
                ambiguous[member]
                & open_slot
                & possible_child(
                    member, rows, marriages, couple, parents, open_slot, blocked
                )
            )
            if np.any(sibling):
                ancestors.append(where(sibling, member, -1))
                for slot in parents:
                    grandparent = slot[member]
                    ancestors.append(
                        where(sibling & flagged[grandparent], grandparent, -1)
                    )
        units = tax_unit.members_entity_id
        # An older parent can be inferred as head when roles are missing.
        # An owner's income year precedes the claim year by one year.
        p = parameters(period).gov.states.ut.tax.property.homeowner_renter_relief
        dependent = reported(person, "is_tax_unit_dependent", period) & person(
            "is_tax_unit_dependent", period
        )
        alternative = person.tax_unit.any(
            ~flagged & ~dependent & (person("age", period) >= p.age_threshold - 1)
        )
        for member in household_member_indices(person):
            related = np.zeros(person.count, dtype=bool)
            for ancestor in ancestors:
                related = related | (ancestor == member)
            related = related | (couple & person.marital_unit.any(related))
            related = person.tax_unit.any(filer & related)
            same_unit = units == units[member]
            excluded = related | (flagged[member] & (same_unit | ~linked[member]))
            own_filer = same_unit & filer[member] & ~(flagged[member] & alternative)
            yield member, (member >= 0) & excluded & ~own_filer


def possible_child(parent, child, marriages, couple, parents, open_slot, blocked):
    named = (parents[0][child] == parent) | (parents[1][child] == parent)
    possible = (
        open_slot[child]
        & ~(couple[parent] & (marriages[parent] == marriages[child]))
        & (parents[0][parent] != child)
        & (parents[1][parent] != child)
    )
    for relative in blocked:
        possible = possible & (relative[child] != parent)
    return (parent >= 0) & (child >= 0) & (parent != child) & (named | possible)


def claimant_income(tax_unit, period, entered, calculated):
    household = tax_unit.members.household.reference_entity
    name = "ut_homeowner_renter_relief_household_income"
    # A calculated report depends on claimant selection. Read only an input
    # array, keeping the calculated totals for homes with blank entries.
    if np.any(entered):
        calculated = where(
            household.project(entered),
            household.project(household(name, period)),
            calculated,
        )
    return tax_unit.value_from_first_person(calculated)


def payer_income(tax_unit, period, payment):
    # A renter without a prior total must not trigger prior-year calculations
    # for an owner who supplied one, especially before the first modeled year.
    if not np.any(payment > 0):
        return tax_unit.empty_array()
    person = tax_unit.members
    name = "ut_homeowner_renter_relief_household_income"
    household = person.household.reference_entity
    entered = reported(household, name, period)
    supplied = tax_unit.value_from_first_person(household.project(entered))
    if np.all(supplied | (payment <= 0)):
        return tax_unit.value_from_first_person(person.household(name, period))
    return tax_unit("ut_homeowner_renter_relief_candidate_income", period)
