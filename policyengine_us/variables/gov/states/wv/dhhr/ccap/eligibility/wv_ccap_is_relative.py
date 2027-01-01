from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# Same imputation as OR TANF (_caretakers.py), not a statutory cutoff.
COUPLE_AGE_GAP = 16


def parent_rows(person, year):
    """Keep only parent links within the child's SPM unit."""
    unit = person.spm_unit.reference_entity.members_entity_id
    return tuple(
        np.where(unit[row] == unit, row, -1)
        for row in co_resident_parent_indices(person, year)
    )


def named_parents(person, rows, children):
    parents = np.zeros(person.count, dtype=bool)
    for row in rows:
        parents[row[children & (row >= 0)]] = True
    return parents


class wv_ccap_is_relative(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the West Virginia CCAP applicant family"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = "https://bfa.wv.gov/media/6766/download?inline#page=56"

    def formula_2024_10_01(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        age = person("age", year)
        adult = age >= 18
        child = ~adult
        rows = parent_rows(person, year)
        unlinked = child & (rows[0] < 0) & (rows[1] < 0)
        filer = person("is_tax_unit_head_or_spouse", year)
        tax = person.tax_unit.reference_entity.members_entity_id
        marital = person.marital_unit.reference_entity.members_entity_id
        applicant = named_parents(person, rows, child)
        applicant |= adult & (
            person("own_children_in_household", year) > linked_child_count(person, year)
        )
        for other in group_member_indices(unit):
            same_return = (other >= 0) & (tax == tax[other])
            applicant |= adult & filer & same_return & unlinked[other]

        def with_spouses(selected):
            result = selected.copy()
            for other in group_member_indices(unit):
                joint = filer & filer[other] & (tax == tax[other])
                result |= (
                    (other >= 0)
                    & selected[other]
                    & ((marital == marital[other]) | joint)
                )
            return result

        applicant = with_spouses(applicant)
        ids = (person("parent_1_id", year), person("parent_2_id", year))
        complete = ~unit.any(child & ((ids[0] == 0) | (ids[1] == 0)))
        # Age gaps impute a grandparent or grown sibling when links are missing.
        older = age >= unit.max(where(applicant, age, 0)) + COUPLE_AGE_GAP
        close = age < unit.max(where(child, age, 0)) + 15
        dependent = person("is_tax_unit_dependent", year)
        relative = complete | older
        for other in group_member_indices(unit):
            candidate = (other >= 0) & applicant[other]
            relative |= candidate & dependent & close & (tax == tax[other])
            for parent in ids:
                shared = (parent == ids[0][other]) | (parent == ids[1][other])
                relative |= candidate & (parent != 0) & shared

        # Follow parent and spouse links until no more adults can be classified.
        other_adult = adult & ~applicant
        relative &= other_adult
        while True:
            known = applicant | relative
            linked = named_parents(person, rows, known)
            for row in rows:
                linked |= (row >= 0) & known[row]
            additional = other_adult & ~relative & (linked | with_spouses(relative))
            if not np.any(additional):
                break
            relative |= additional

        resolved = (
            unit.any(child)
            & unit.any(applicant)
            & ~unit.any(child & applicant)
            & ~unit.any(other_adult & ~relative)
        )
        return relative & resolved
