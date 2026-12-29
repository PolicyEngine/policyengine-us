from policyengine_us.model_api import *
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
        "Enter the roster directly when links cannot establish participation. "
        "A pregnancy-only "
        "group includes the applicant and the co-resident, attested father "
        "of the unborn child when he is present in the SPM unit."
    )

    def formula(person, period):
        return pregnancy_roster(person, period)

    def formula_2024_07_01(person, period):
        year = period.this_year
        child = person("nm_works_dependent_child_eligible", period)
        adult = person("age_in_month", period) >= 18
        parent = parents_in_unit(person, year, child)
        grandparent = parents_in_unit(person, year, parent & adult)
        # A second generation link does not displace another child's parent.
        unlinked = person("own_children_in_household", year) > linked_child_count(
            person, year
        )
        first, second = co_resident_parent_indices(person, year)
        unresolved = person.spm_unit.any(child & (first < 0) & (second < 0))
        outside = grandparent & adult & ~parent & ~child & ~unlinked & ~unresolved

        # 8.102.400.8 NMAC excludes undocumented participants. Keep the
        # existing case if exclusion could also discard parental support.
        status = person("immigration_status", year)
        undocumented = parent & adult & (status == status.possible_values.UNDOCUMENTED)
        if np.any(outside | undocumented):
            cash = add(
                person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
            )
            unit = person.spm_unit
            known_cash = unit("spm_unit_cash_assets", year) == unit.sum(cash)
            no_support = (
                (person("nm_works_earned_income_person", period) == 0)
                & (person("tanf_gross_unearned_income", period) == 0)
                & (cash == 0)
                & (unit("nm_works_available_real_estate_equity", period) == 0)
            )
            outside = known_cash & (outside | (undocumented & no_support))
        pregnancy_only = person.spm_unit("nm_works_pregnancy_only", period)
        return where(
            pregnancy_only,
            pregnancy_roster(person, period),
            ~outside,
        )
