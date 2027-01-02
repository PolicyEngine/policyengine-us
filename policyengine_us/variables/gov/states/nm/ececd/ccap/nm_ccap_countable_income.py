from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def _same_unit(person, index):
    unit_id = person.spm_unit.reference_entity.members_entity_id
    return where((index >= 0) & (unit_id[index] == unit_id), index, -1)


def people_who_count(person, period, *, for_family_size=False):
    """Count parents, stepparents and guardians under 8.9.3.11.C(1) and (3).

    Keep a filer who could be a second parent of any eligible child.
    """
    year = period.this_year
    unit, couple = person.spm_unit, person.marital_unit
    filer = person("is_tax_unit_head_or_spouse", year)
    child = person("nm_ccap_eligible_child", period) & ~filer
    ids = person("parent_1_id", year), person("parent_2_id", year)
    household_parents = co_resident_parent_indices(person, year)
    first, second = (_same_unit(person, index) for index in household_parents)
    parent = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        parent[index[child & (index >= 0)]] = True

    both_ids = (ids[0] != 0) & (ids[1] != 0) & (ids[0] != ids[1])
    own = np.arange(person.count)
    # A shared parent ID can represent a stepparent. Another child at
    # home may explain the reported count without a second parent in care.
    age = person("age", year)
    has_parent_home = (household_parents[0] >= 0) | (household_parents[1] >= 0)
    available = ((ids[0] == 0) | (ids[1] == 0)) & ~(child & has_parent_home)
    possible_children = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        possible_children += (
            (member >= 0) & available[member] & (age - age[member] >= PARENT_AGE_GAP)
        )
    unlinked = person("own_children_in_household", year) > (
        linked_child_count(person, year) + possible_children
    )
    may_be_parent = np.zeros(person.count, dtype=bool)
    if for_family_size:
        child_or_sibling = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(unit):
        in_care = (member >= 0) & child[member]
        if for_family_size:
            # Check both parents, even when the child names two at home.
            for home in (first[member], second[member]):
                related = (first == home) | (second == home)
                for mine in ids:
                    related |= (mine != 0) & (
                        (mine == ids[0][home]) | (mine == ids[1][home])
                    )
                child_or_sibling |= in_care & (home >= 0) & related
        # With one known parent at home, rule out that parent's parents,
        # grown children and siblings, along with their spouses.
        home = np.maximum(first[member], second[member])
        kin = (first[home] == own) | (second[home] == own)
        kin |= (first == home) | (second == home)
        for mine in ids:
            shared = (mine != 0) & ((mine == ids[0][home]) | (mine == ids[1][home]))
            kin |= shared & ~unlinked
        kin &= in_care & (home >= 0)
        ruled_out = (home >= 0) & (couple.any(kin) | both_ids[member])
        may_be_parent |= in_care & ~ruled_out

    outside = (
        filer
        & unit.any(child)
        & ~couple.any(parent)
        & ~person("is_grandparent_raising_grandchild", year)
        & ~may_be_parent
    )
    if for_family_size:
        # A non-guardian grandparent counts toward family size even
        # though their income is excluded. Follow both parent slots.
        grandparent = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            grandparent[index[parent & (index >= 0)]] = True
        # 8.9.3.11.C(1) counts the parents' legal dependents, including
        # those who file their own returns.
        return (
            ~outside
            | ~couple.any(child_or_sibling)
            | couple.any(grandparent)
            | ~person("is_adult", year)
            | person("is_tax_unit_dependent", year)
            | person("claimed_as_dependent_on_another_return", year)
            | person.tax_unit.any(parent & filer)
        )
    # A dependent parent can be on the excluded grandparent's return.
    return (filer & ~outside) | (parent & unit.any(outside))


class nm_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NM
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.015.0002.html",
        "https://www.srca.nm.gov/parts/title08/08.009.0003.html",
        # PDF pages 9-10
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nm.ececd.ccap.income.countable_income
        # 8.15.2.11.C(3) (8.9.3.11.C(3) from 2022-11-01; 8.9.3.10.C(3) from
        # 2026-09-09): household income excludes the earned and unearned
        # income of legal dependents and of grandparents who are not legal
        # guardians. SSDI is omitted from the sources list,
        # so it is exempt for everyone (Paragraph (6) of the same subsection).
        person = spm_unit.members
        is_caretaker = people_who_count(person, period)
        person_income = add(person, period, p.sources)
        return spm_unit.sum(person_income * is_caretaker)
