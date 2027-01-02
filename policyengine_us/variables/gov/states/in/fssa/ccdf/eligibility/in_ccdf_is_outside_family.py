from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# Relationship imputations, not statutory age limits. The first follows
# Oregon TANF's couple age gap.
COUPLE_AGE_GAP = 16
POSSIBLE_PARENT_GAP = 15


def shares_group_in_unit(person, group, selected):
    """Match returns or marriages only among members of the same SPM unit."""
    groups = group.reference_entity.members_entity_id
    matched = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        matched |= (member >= 0) & selected[member] & (groups == groups[member])
    return matched


def family_roles(person, period):
    year = period.this_year
    child = (person("age", year) < 18) | person("in_ccdf_eligible_child", period)
    unit = person.spm_unit.reference_entity.members_entity_id
    parents = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    has_parent = np.zeros(person.count, dtype=bool)
    for parent in parents:
        valid = child & (parent >= 0) & (unit[parent] == unit) & ~child[parent]
        named[parent[valid]] = True
        has_parent |= valid

    # Only a child without a resident adult parent needs a substitute.
    unlinked = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    filer = person("is_tax_unit_head_or_spouse", year)
    substitute = shares_group_in_unit(person, person.tax_unit, child & ~has_parent)
    applicant = (
        ~child & person.spm_unit.any(child) & (named | unlinked | (filer & substitute))
    )
    return (
        child,
        ~child & shares_group_in_unit(person, person.marital_unit, applicant),
        ~child & shares_group_in_unit(person, person.marital_unit, named),
    )


class in_ccdf_is_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Relative outside the Indiana CCDF family"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=8"

    def formula_2015(person, period, parameters):
        year = period.this_year
        child, applicant, _ = family_roles(person, period)
        unit = person.spm_unit
        age = person("age", year)
        other = ~child & ~applicant
        oldest = unit.max(where(applicant, age, 0))
        oldest_child = unit.max(where(child, age, 0))
        dependent = person("is_tax_unit_dependent", year)
        sibling = (
            dependent
            & shares_group_in_unit(person, person.tax_unit, applicant)
            & (age - oldest_child < POSSIBLE_PARENT_GAP)
        )

        # A shared parent can live elsewhere. Zero never establishes a link.
        ids = (person("parent_1_id", year), person("parent_2_id", year))
        for member in group_member_indices(unit):
            for own in ids:
                for theirs in ids:
                    sibling |= (
                        (member >= 0)
                        & applicant[member]
                        & (own != 0)
                        & (own == theirs[member])
                    )

        relative = other & (sibling | (age - oldest >= COUPLE_AGE_GAP))
        parents = co_resident_parent_indices(person, year)
        groups = unit.reference_entity.members_entity_id
        # Follow adult links in either direction until no more relatives
        # can be identified, including spouses on separate returns.
        while True:
            known = applicant | relative
            connected = shares_group_in_unit(person, person.marital_unit, relative)
            for parent in parents:
                local = (parent >= 0) & (groups == groups[parent])
                connected |= local & known[parent]
                connected[parent[local & known]] = True
            new = other & connected & ~relative
            if not np.any(new):
                break
            relative |= new

        # An unidentified adult could be a second parent. Keep the whole
        # unit in that case, or if there is no child or no applicant.
        return (
            relative
            & unit.any(child)
            & unit.any(applicant)
            & ~unit.any(other & ~relative)
        )
