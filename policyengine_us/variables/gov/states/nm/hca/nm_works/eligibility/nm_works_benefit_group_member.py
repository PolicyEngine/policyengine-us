from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_has_qualifying_caretaker import (
    no_parental_support,
    only_child_at_home,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def participating_size(spm_unit, period):
    """Respect a supplied SPM size unless the roster excludes someone."""
    member = spm_unit.members("nm_works_benefit_group_member", period)
    size = spm_unit("spm_unit_size", period.this_year)
    return where(spm_unit.all(member), size, spm_unit.sum(member).astype(int))


def parents_in_unit(person, year, children):
    first, second = co_resident_parent_indices(person, year)
    units = person.spm_unit.reference_entity.members_entity_id
    parents = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        present = (index >= 0) & (units[index] == units)
        parents[index[children & present]] = True
    return parents


def pregnancy_roster(person, period):
    pregnancy_only = person.spm_unit("nm_works_pregnancy_only", period)
    pregnancy_member = person("nm_works_qualifying_pregnancy", period) | person(
        "nm_works_is_unborn_child_father", period
    )
    return ~pregnancy_only | pregnancy_member


class nm_works_benefit_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the modeled New Mexico Works benefit group"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    documentation = (
        "A linked grandparent and that grandparent's spouse are outside the "
        "case while the child's adult parent lives there. Enter the roster "
        "directly to settle participation in other unresolved homes. "
        "A pregnancy-only "
        "group includes the applicant and the co-resident, attested father "
        "of the unborn child when he is present in the SPM unit. "
        "From July 2024, an undocumented parent named by a child and an "
        "undocumented sibling of an eligible child are outside the case when "
        "the roster is resolved and savings are known to be zero, and a share "
        "of their income counts."
    )

    def formula(person, period):
        return pregnancy_roster(person, period)

    def formula_2024_07_01(person, period):
        year = period.this_year
        child = person("nm_works_dependent_child_eligible", period)
        adult = person("age_in_month", period) >= 18
        parent = parents_in_unit(person, year, child)
        counted_child = child & only_child_at_home(person, period)
        parent |= ~counted_child & person.spm_unit.any(counted_child)
        grandparent = parents_in_unit(person, year, parent & adult)
        # A second generation link does not displace another child's parent.
        unlinked = person("own_children_in_household", year) > linked_child_count(
            person, year
        )
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit
        units = unit.reference_entity.members_entity_id
        linked = ((first >= 0) & (units[first] == units)) | (
            (second >= 0) & (units[second] == units)
        )
        # 27-2B-3(K) NMSA. The spouse of an eligible child's parent is a parent.
        couple = person.marital_unit
        pair = (couple.nb_persons() == 2) & (couple.min(units) == couple.max(units))
        stepparent = pair & couple.any(parent)
        relative = adult & ~parent & ~child & ~unlinked & ~stepparent
        # 8.102.400.11(B) applies to the relative and their spouse together.
        spouse = pair & couple.any(grandparent & relative)
        outside = relative & (grandparent | spouse)
        unresolved = unit.any(
            (child & ~linked & ~counted_child) | (adult & ~parent & ~child & ~outside)
        )

        # 8.102.400.8 NMAC excludes undocumented participants.
        status = person("immigration_status", year)
        no_status = status == status.possible_values.UNDOCUMENTED
        sibling = child & no_status & unit.any(child & ~no_status)
        undocumented = sibling | (parent & adult & no_status)
        if np.any(outside | undocumented):
            cash = add(
                person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
            )
            unit_cash = unit("spm_unit_cash_assets", year).astype(np.float64)
            known_cash = np.rint(unit_cash * 100) == unit.sum(
                np.rint(cash.astype(np.float64) * 100)
            )
            # 8.102.520.13 NMAC deems the income of an ineligible parent to the case,
            # see nm_works_countable_income. No rule was read for their savings, so
            # savings keep the existing case.
            no_savings = (cash == 0) & (
                unit("nm_works_available_real_estate_equity", period) == 0
            )
            # If one of them has savings, only a parent without support leaves.
            saver = unit.any(undocumented & ~no_savings)
            unsupported = parent & adult & no_parental_support(person, period, cash)
            leaves = undocumented & where(saver, unsupported, no_savings)
            outside = ~unresolved & known_cash & (outside | leaves)
        pregnancy_only = person.spm_unit("nm_works_pregnancy_only", period)
        return where(
            pregnancy_only,
            pregnancy_roster(person, period),
            ~outside,
        )
