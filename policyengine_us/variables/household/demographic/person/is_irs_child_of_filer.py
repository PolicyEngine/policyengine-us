from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


def linked_filer_relationships(person, period):
    """Resolve both directions of the parent links within each tax unit."""
    filer = person("is_tax_unit_head_or_spouse", period)
    first, second = tax_unit_parent_indices(person, period)
    child = ((first >= 0) & filer[first]) | ((second >= 0) & filer[second])
    parent = np.zeros(person.count, dtype=bool)
    for slot in (first, second):
        parent[slot[filer & (slot >= 0)]] = True
    return child, parent


class is_irs_child_of_filer(Variable):
    value_type = bool
    entity = Person
    label = "Child of the filer under IRC 152(f)(1)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/152#f_1"
    documentation = """
    A son, daughter, stepchild, adopted child or eligible foster child of
    the filer. Parent IDs include adoptive and step parents. Without links,
    infer a child only for related, non-ancestor dependents meeting the
    ordinary age or student test. Disability alone cannot establish kinship.
    Supply this relationship explicitly for an eligible foster placement
    or an older child whose parent links are missing.
    """

    def formula(person, period, parameters):
        names_filer, parent_of_filer = linked_filer_relationships(person, period)
        # Preserve the ordinary age proxy used for IRC 7703(b) when
        # neither side identifies the relationship. An unresolved nonzero
        # parent ID can identify a sibling or another person's child.
        assumed_child = (
            person("is_qualifying_child_dependent", period)
            & person("is_related_to_head_or_spouse", period)
            & ~person("is_parent_or_grandparent_of_filer_or_spouse", period)
        )
        return ~parent_of_filer & where(
            has_parent_ids(person, period), names_filer, assumed_child
        )
