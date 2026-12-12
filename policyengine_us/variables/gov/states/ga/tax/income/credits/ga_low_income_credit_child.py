from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


class ga_low_income_credit_child(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Natural or legally adopted dependent child of a Georgia low income credit filer"
    documentation = (
        "Specify this relationship for a stepchild, or when parent identifiers "
        "are missing and the federal qualifying-child age test does not identify "
        "the filer's natural or adopted children."
    )
    reference = (
        "https://law.justia.com/codes/georgia/title-48/chapter-7a/section-48-7a-2/"
    )

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        first, second = tax_unit_parent_indices(person, period)
        filer_is_parent = ((first >= 0) & filer[first]) | (
            (second >= 0) & filer[second]
        )
        child = where(
            has_parent_ids(person, period),
            filer_is_parent,
            person("is_qualifying_child_dependent", period),
        )
        related = person("is_related_to_head_or_spouse", period)
        return person("is_tax_unit_dependent", period) & related & child
