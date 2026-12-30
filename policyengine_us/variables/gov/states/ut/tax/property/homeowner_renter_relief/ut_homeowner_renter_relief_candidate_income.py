from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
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
        "Parent IDs identify the parents and grandparents of each prospective "
        "claimant or spouse across returns. A flag without a resolved link "
        "retains its household-wide exclusion for other returns. Neither "
        "claimant nor spouse is excluded from their own return."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        income = person("ut_homeowner_renter_relief_member_income", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        flagged = person("is_parent_of_filer_or_spouse", period) | person(
            "is_grandparent_of_filer_or_spouse", period
        )
        parents = co_resident_parent_indices(person, period)
        if not np.any(flagged | (parents[0] >= 0) | (parents[1] >= 0)):
            return tax_unit.value_from_first_person(person.household.sum(income))

        # Resolve two generations, keeping missing links out of both steps.
        ancestors = list(parents)
        for parent in parents:
            for slot in parents:
                ancestors.append(where(parent >= 0, slot[parent], -1))
        rows = np.arange(person.count)
        linked = np.isin(rows, np.concatenate([a[filer] for a in ancestors]))
        units = tax_unit.members_entity_id
        total = np.zeros(person.count)
        for member in household_member_indices(person):
            related = np.zeros(person.count, dtype=bool)
            for ancestor in ancestors:
                related = related | (ancestor == member)
            related = person.tax_unit.any(filer & related)
            same_unit = units == units[member]
            excluded = related | (flagged[member] & (same_unit | ~linked[member]))
            own_filer = same_unit & filer[member]
            counted = (member >= 0) & (own_filer | ~excluded)
            total = total + income[member] * counted
        return tax_unit.value_from_first_person(total)
