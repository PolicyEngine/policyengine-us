from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


class is_irs_child_of_filer(Variable):
    value_type = bool
    entity = Person
    label = "Child of the filer under IRC 152(f)(1)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/152#f_1"
    documentation = """
    A son, daughter, stepchild, adopted child or eligible foster child of
    the filer. Parent IDs include adoptive and step parents. Without IDs,
    assume a related dependent other than a parent or grandparent is the
    filer's child. Supply this relationship explicitly for an eligible
    foster placement or another relationship the IDs do not capture.
    """

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        first, second = tax_unit_parent_indices(person, period)
        names_filer = ((first >= 0) & filer[first]) | ((second >= 0) & filer[second])
        assumed_child = (
            person("is_tax_unit_dependent", period)
            & person("is_related_to_head_or_spouse", period)
            & ~person("is_parent_or_grandparent_of_filer_or_spouse", period)
        )
        return where(has_parent_ids(person, period), names_filer, assumed_child)
