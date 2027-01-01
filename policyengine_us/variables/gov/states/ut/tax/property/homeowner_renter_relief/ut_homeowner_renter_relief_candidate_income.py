from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
        "A flagged parent's children can account for all other residents "
        "except their own parents. A flag with no resolved filer link keeps its "
        "household-wide exclusion for other returns. Without a child count "
        "or claimant parent ID, retain the flagged parent's exclusion."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        household = person.household.reference_entity
        name = "ut_homeowner_renter_relief_household_income"
        entered = reported(household, name, period)
        if np.all(entered):
            return tax_unit.value_from_first_person(person.household(name, period))

        income = person("ut_homeowner_renter_relief_member_income", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        parent_flag = person("is_parent_of_filer_or_spouse", period)
        flagged = parent_flag | person("is_grandparent_of_filer_or_spouse", period)
        parents = co_resident_parent_indices(person, period)
        if not np.any(flagged | (parents[0] >= 0) | (parents[1] >= 0)):
            return claimant_income(
                tax_unit, period, entered, person.household.sum(income)
            )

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
        # The two resolved slots identify distinct residents. Neither
        # can be a child of the person who named them as a parent.
        possible_children = (
            person.household.nb_persons() - 1 - (parents[0] >= 0) - (parents[1] >= 0)
        )
        all_children_known = parent_flag & (
            person("own_children_in_household", period) == possible_children
        )
        # A complete count establishes the same two generations as an ID.
        # Only the parent's own parents and the parent cannot be children.
        if np.any(all_children_known):
            for member in household_member_indices(person):
                inferred = (
                    (member >= 0)
                    & all_children_known[member]
                    & (member != rows)
                    & (parents[0][member] != rows)
                    & (parents[1][member] != rows)
                )
                if np.any(inferred):
                    ancestors.append(where(inferred, member, -1))
                    for slot in parents:
                        ancestors.append(where(inferred, slot[member], -1))
        linked = np.isin(rows, np.concatenate([a[filer] for a in ancestors]))
        # Another filer's link alone cannot distinguish siblings from
        # unrelated filers. Keep the original exclusion until a count or
        # claimant ID supplies more information.
        partial = parent_flag & np.isin(
            rows, np.concatenate([slot[filer] for slot in parents])
        )
        ambiguous = partial & ~reported(person, "own_children_in_household", period)
        no_parent_id = ~has_parent_ids(person, period)
        units = tax_unit.members_entity_id
        total = np.zeros(person.count)
        for member in household_member_indices(person):
            related = np.zeros(person.count, dtype=bool)
            for ancestor in ancestors:
                related = related | (ancestor == member)
            related = related | (
                ambiguous[member]
                & no_parent_id
                & (parents[0][member] != rows)
                & (parents[1][member] != rows)
            )
            related = related | (couple & person.marital_unit.any(related))
            related = person.tax_unit.any(filer & related)
            same_unit = units == units[member]
            excluded = related | (flagged[member] & (same_unit | ~linked[member]))
            own_filer = same_unit & filer[member]
            counted = (member >= 0) & (own_filer | ~excluded)
            total = total + income[member] * counted
        return claimant_income(tax_unit, period, entered, total)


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
