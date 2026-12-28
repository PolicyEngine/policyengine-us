from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class ks_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Caretaker subject to the Kansas CCAP activity test"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410"
    documentation = (
        "Test heads and spouses at any age and other parents aged 18 or older "
        "of an eligible child in the unit, requiring parents inferred from a "
        "child count alone to be younger than the tax unit head. "
        "Set this variable directly when the case composition is known."
    )

    def formula(person, period, parameters):
        year = period.this_year
        filer = person("is_tax_unit_head_or_spouse", year)
        adult = person("age_in_month", period) >= 18
        child = person("ks_ccap_eligible_child", period)
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        linked = linked_child_count(person, year, child) > 0
        younger = person("age", year) < person.tax_unit("age_head", year)
        return filer | (adult & parent & (linked | younger))
